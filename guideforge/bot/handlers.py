"""Plain command functions; only the Messenger boundary knows how to send messages."""
import json
import logging
import shutil
from contextlib import contextmanager
from dataclasses import dataclass,field
from datetime import datetime
from pathlib import Path
from typing import Any,Iterator,Callable
from uuid import uuid4
from zoneinfo import ZoneInfo
from guideforge.config import Config,redact
from guideforge.core.jobs import create_job
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import now,set_status
from guideforge.errors import GuideForgeError
from guideforge.paths import ensure_data,sanitize_name
from guideforge.platform_utils import atomic_text
from guideforge.bot.messenger import Messenger
from guideforge.bot.formatting import HELP,review_text
from guideforge.bot import drafts
from guideforge.urlnorm import normalize_source

@dataclass
class BotContext:
    config: Config
    root: Path
    messenger: Messenger
    allowed_user: int
    dry_run: bool = False
    runner: Any = None
    ignored: int = 0
    pending_redo: str | None = None
    pending_public: tuple[str,list[dict]] | None = None
    approval_targets: dict[str,list[dict]] = field(default_factory=dict)
    rules: dict[str,str] = field(default_factory=dict)
    service: Any = None

@contextmanager
def database(ctx: BotContext) -> Iterator[Any]:
    db=connect(ensure_data(ctx.config,ctx.root)/'guideforge.db');migrate(db)
    try:yield db
    finally:db.close()


def authorized(ctx: BotContext,user: int) -> bool:
    if user==ctx.allowed_user:return True
    ctx.ignored+=1;logging.getLogger('guideforge.bot').info('Ignored unauthorized update count=%s',ctx.ignored);return False


def action(ctx: BotContext,callback: Callable[[],None]) -> None:
    if ctx.runner:ctx.runner.submit(callback);ctx.messenger.send_text('Queued your request.')
    else:callback()


def save_idea(ctx: BotContext,source: str,note: str = '') -> int | None:
    clean,key,kind=normalize_source(source)
    with database(ctx) as db:
        previous=db.execute('SELECT id,created_at FROM jobs WHERE source_key=? ORDER BY created_at LIMIT 1',(key,)).fetchone()
        if previous:ctx.messenger.send_text(f"Already used on {previous['created_at'][:10]}: {previous['id']}");return None
        seen=db.execute('SELECT first_seen FROM seen_sources WHERE source_key=?',(key,)).fetchone()
        if seen:ctx.messenger.send_text('Already used on '+str(seen['first_seen'])[:10]);return None
        existing=db.execute('SELECT id FROM ideas WHERE url_key=?',(key,)).fetchone()
        if existing:ctx.messenger.send_text('Already saved as idea #'+str(existing['id']));return existing['id']
        with db:cursor=db.execute("INSERT INTO ideas(url,url_key,source,note,status,created_at) VALUES (?,?,?,?,?,?)",(clean,key,'telegram',note,'new',now()))
        identifier=cursor.lastrowid
    ctx.messenger.ask_buttons(f'Saved as idea #{identifier}',[[('Make now',f'make:{identifier}'),('Dismiss',f'dismiss:{identifier}')]]);return identifier


def make(ctx: BotContext,value: str,notes: str = '') -> str:
    from guideforge.service import for_bot
    job=for_bot(ctx).make_source(value,notes)['id'];ctx.messenger.send_text('Queued job '+job);return job


def go(ctx: BotContext) -> str:
    from guideforge.service import for_bot
    job=for_bot(ctx).go_draft()['id'];ctx.messenger.send_text('Queued job '+job);return job


def review_job(ctx: BotContext,job: str) -> None:
    from guideforge.job_runtime import open_job
    from guideforge.media import tool
    from guideforge.subprocess_utils import run_command
    with open_job(job,config=ctx.config,root=ctx.root) as runtime:
        render=runtime.previous('render');video=runtime.stage_dir('render')/render.files['video'];qc=runtime.previous('qc');package=runtime.results.get('packaging');packages=package.data['packages'] if package else []
        if video.stat().st_size>ctx.config.bot.send_video_max_mb*1024*1024:
            copy=runtime.job_dir/'review_720p.mp4'
            run_command([tool('ffmpeg'),'-y','-i',str(video),'-vf','scale=-2:720','-c:v','libx264','-crf','28','-c:a','aac','-b:a','96k',str(copy)],timeout=600)
            if copy.stat().st_size<=ctx.config.bot.send_video_max_mb*1024*1024:ctx.messenger.send_video(copy,'Review copy; original remains on your computer')
            else:ctx.messenger.send_text('The review copy is still too large. Open the original on the computer: '+str(video))
        else:ctx.messenger.send_video(video)
        if 'cover_1' in qc.files:ctx.messenger.send_photo(runtime.stage_dir('qc')/qc.files['cover_1'])
        elif 'cover' in runtime.previous('visuals').files:ctx.messenger.send_photo(runtime.stage_dir('visuals')/runtime.previous('visuals').files['cover'])
        hook=runtime.previous('script').data['hook'];title=next((p['title'] for p in packages if p['platform']=='youtube'),'');duration=render.data.get('duration',runtime.previous('voice').data.get('duration_ms',0)/1000)
        ctx.messenger.ask_buttons(review_text(job,duration,qc.data.get('status','unknown'),qc.warnings,hook,title),[[('Approve','approve:'+job),('Redo','redo:'+job)],[('Texts','texts:'+job),('Versions','versions:'+job)],[('Cancel job','cancel:'+job)]])


def send_texts(ctx: BotContext,job: str) -> None:
    from guideforge.job_runtime import open_job
    with open_job(job,config=ctx.config,root=ctx.root) as runtime:
        data=runtime.previous('packaging').data
        for package in data['packages']:
            ctx.messenger.send_text(package['platform'])
            for label in ('title','caption','description','keywords','hashtags'):
                value=package[label];value=' '.join(value) if isinstance(value,list) else value
                if value:ctx.messenger.send_text(label+':');ctx.messenger.send_text(value,code=True)
        ctx.messenger.send_text('Pinned comment:');ctx.messenger.send_text(data['pinned_comment'],code=True)


def versions(ctx: BotContext,job: str) -> None:
    from guideforge.versions import list_versions
    rows=list_versions(job,config=ctx.config,root=ctx.root)
    ctx.messenger.send_text('\n'.join(f"{r['stage']} v{r['version']} {'DONE' if r['done'] else 'incomplete'} {'PINNED' if r['pinned'] else ''} {'patched' if r['patched'] else ''}" for r in rows))


def redo_feedback(ctx: BotContext,job: str,text: str) -> None:
    from guideforge.service import for_bot
    result=for_bot(ctx).redo_feedback(job,text,'telegram');ctx.messenger.send_text(result['summary'])
    for change in result.get('changes',{}).values():
        if change['changed']:ctx.messenger.send_text('Changes: '+change['stage']+'\n'+'\n'.join(f"{item['item']}: {str(item['before'])[:100]} → {str(item['after'])[:100]}" for item in change['items'][:4]))
    if not result['error']:
        review_job(ctx,job)
        for rule in result['suggested_rules']:
            key=uuid4().hex[:12];ctx.rules[key]=rule;ctx.messenger.ask_buttons('Suggested rule: '+rule,[[('Save rule','rule:'+key)]])


def show_approval(ctx: BotContext,job: str) -> None:
    from guideforge.config import get_platform_specs
    specs=get_platform_specs(ctx.root);targets=[{'platform':p,'mode':getattr(ctx.config.publish.modes,p)} for p in ctx.config.platforms.enabled if specs[p]['enabled']];ctx.approval_targets[job]=targets
    buttons=[[(p['platform']+' · '+p['mode'],f'target:{job}:{p["platform"]}')] for p in targets]
    ctx.messenger.ask_buttons('Choose targets. Tap a platform to remove/add it, then Confirm.',buttons+[[('Export only','export:'+job),('Confirm','confirm:'+job)]])


def confirm_approval(ctx: BotContext,job: str) -> None:
    from guideforge.publishing import validate_targets
    targets=validate_targets(ctx.approval_targets.get(job,[]),ctx.config)
    if ctx.dry_run:targets=[{'platform':t['platform'],'mode':'export'} for t in targets]
    if any(t['mode']=='api_public' for t in targets):
        ctx.pending_public=(job,targets);ctx.messenger.send_text('This publishes immediately and cannot be undone by me. Type YES');return
    publish(ctx,job,targets)


def publish(ctx: BotContext,job: str,targets: list[dict]) -> None:
    from guideforge.publishing import publish_job
    def execute() -> None:
        from guideforge.service import for_bot
        for_bot(ctx).publish_now(job,targets,confirm_text='YES')
        with database(ctx) as db:
            for row in db.execute('SELECT platform,status,url,notes FROM posts WHERE job_id=?',(job,)):ctx.messenger.send_text(f"{row['platform']}: {row['status']} {row['url'] or ''}\n{row['notes'] or ''}")
    action(ctx,execute)


def handle_callback(ctx: BotContext,user: int,data: str) -> None:
    if not authorized(ctx,user):return
    try:
        command,_,value=data.partition(':')
        if command=='make':make(ctx,value)
        elif command=='dismiss':dismiss(ctx,int(value))
        elif command=='texts':send_texts(ctx,value)
        elif command=='versions':versions(ctx,value)
        elif command=='approve':show_approval(ctx,value)
        elif command=='export':
            from guideforge.config import get_platform_specs
            specs=get_platform_specs(ctx.root)
            ctx.approval_targets[value]=[{'platform':p,'mode':'export'} for p in ctx.config.platforms.enabled if specs[p]['enabled']];confirm_approval(ctx,value)
        elif command=='target':
            job,platform=value.rsplit(':',1);targets=ctx.approval_targets.get(job,[])
            if any(t['platform']==platform for t in targets):targets=[t for t in targets if t['platform']!=platform]
            else:targets.append({'platform':platform,'mode':getattr(ctx.config.publish.modes,platform)})
            ctx.approval_targets[job]=targets;ctx.messenger.send_text('Selected: '+', '.join(t['platform']+' '+t['mode'] for t in targets))
        elif command=='confirm':confirm_approval(ctx,value)
        elif command=='redo':ctx.pending_redo=value;ctx.messenger.send_text('Send the feedback for this video. /cancelredo aborts.')
        elif command=='cancel':
            if ctx.service:ctx.service.job_action(value,'cancel');ctx.messenger.send_text('Job cancelled.');return
            with database(ctx) as db:set_status(db,value,'cancelled')
            ctx.messenger.send_text('Job cancelled.')
        elif command=='retry':
            with database(ctx) as db:set_status(db,value,'queued')
            ctx.messenger.send_text('Queued for retry.')
        elif command=='details':
            path=ensure_data(ctx.config,ctx.root)/'jobs'/sanitize_name(value)/'job.log';ctx.messenger.send_text(str(redact('\n'.join(path.read_text(encoding='utf-8').splitlines()[-25:]))) if path.exists() else 'No log yet.')
        elif command=='rule':
            from guideforge.feedback import add_feedback_rule
            ctx.messenger.send_text(add_feedback_rule(None,ctx.rules[value],config=ctx.config,root=ctx.root))
        elif command=='model':
            from guideforge.models import update_local
            choices=ctx.config.llm.model_choices;index=int(value);name=choices[index];update_local(ctx.config,task='default',name=name,root=ctx.root);ctx.messenger.send_text('Default model updated.')
        elif command=='style':style(ctx,value)
        elif command=='bg':
            from guideforge.draft_inputs import draft_override
            with database(ctx) as db:
                if drafts.get_draft(db):draft_override(db,bg=value);ctx.messenger.send_text('Draft background set.');return
            from guideforge.assets import set_background
            set_background(value,root=ctx.root);ctx.messenger.send_text('Background updated.')
        elif command=='update':perform_update(ctx)
        else:raise GuideForgeError('That button is no longer available')
    except Exception as exc:show_error(ctx,exc)


def dismiss(ctx: BotContext,identifier: int) -> None:
    with database(ctx) as db:
        with db:db.execute("UPDATE ideas SET status='dismissed' WHERE id=?",(identifier,))
    ctx.messenger.send_text('Idea dismissed.')


def show_error(ctx: BotContext,error: Exception) -> None:
    logging.getLogger('guideforge.bot').exception('Command failed',exc_info=error)
    message=str(redact(str(error)))[:400] if isinstance(error,GuideForgeError) else 'That did not work. Check the logs or try again.'
    ctx.messenger.send_text(message)


def perform_update(ctx: BotContext) -> None:
    from guideforge.operations import update
    from guideforge.platform_utils import restart_self
    if ctx.runner and (ctx.runner.current or getattr(ctx.runner,'busy',False)):raise GuideForgeError('A job is running. Finish or cancel it before updating.')
    was_paused=ctx.runner.paused if ctx.runner else False
    if ctx.runner:ctx.runner.paused=True
    try:
        ctx.messenger.send_text(update(ctx.config,ctx.root));restart_self(ctx.root)
    finally:
        if ctx.runner:ctx.runner.paused=was_paused


def handle_text(ctx: BotContext,user: int,text: str) -> None:
    if not authorized(ctx,user):return
    try:_handle_text(ctx,text.strip())
    except Exception as exc:show_error(ctx,exc)


def _handle_text(ctx: BotContext,text: str) -> None:
    command,_,argument=text.partition(' ');command=command.split('@')[0]
    from guideforge.bot.part11 import command as part11_command
    if part11_command(ctx,command,argument):return
    if command=='/cancelredo':ctx.pending_redo=None;ctx.messenger.send_text('Redo cancelled.');return
    if ctx.pending_public:
        job,targets=ctx.pending_public;ctx.pending_public=None
        if text=='YES':publish(ctx,job,targets)
        else:ctx.messenger.send_text('Publishing confirmation cancelled.')
        return
    if ctx.pending_redo and not text.startswith('/'):
        job=ctx.pending_redo;ctx.pending_redo=None;action(ctx,lambda:redo_feedback(ctx,job,text));return
    if command in {'/start','/help'}:ctx.messenger.send_text(HELP)
    elif command=='/make':
        value,_,notes=argument.partition(' ');make(ctx,value,notes)
    elif command=='/ideas':
        with database(ctx) as db:ctx.messenger.send_text('\n'.join(f"#{r['id']} {r['url']} {r['note'] or ''}" for r in db.execute("SELECT * FROM ideas WHERE status='new' ORDER BY id")) or 'No saved ideas.')
    elif command=='/dismiss':dismiss(ctx,int(argument))
    elif command=='/new':
        with database(ctx) as db:drafts.start(db)
        ctx.messenger.send_text('Draft started. Send a link, /notes, /script, /style or /jobmodel; /go starts it.')
    elif command in {'/notes','/script','/jobmodel'}:
        from guideforge.inputs import bounded_text
        field={'/notes':'notes','/script':'script','/jobmodel':'model_override'}[command]
        with database(ctx) as db:
            draft=drafts.get_draft(db)
            if not draft:raise GuideForgeError('Start a draft with /new first')
            value=(draft['notes']+'\n'+argument).strip() if field=='notes' else argument
            if field in {'notes','script'}:value=bounded_text(value,4000 if field=='notes' else 6000,field)
            drafts.set_fields(db,**{field:value})
        ctx.messenger.send_text('Draft updated.')
    elif command=='/draft':
        with database(ctx) as db:ctx.messenger.send_text(json.dumps(drafts.get_draft(db),indent=2,ensure_ascii=False))
    elif command=='/dropdraft':
        with database(ctx) as db:drafts.drop(db)
        ctx.messenger.send_text('Draft discarded.')
    elif command=='/go':go(ctx)
    elif command in {'/pause','/resume'}:
        from guideforge.service import for_bot
        for_bot(ctx).queue_action('pause' if command=='/pause' else 'resume')
        ctx.messenger.send_text('Queue paused.' if command=='/pause' else 'Queue resumed.')
    elif command=='/stop':
        if ctx.runner:ctx.runner.cancel()
        ctx.messenger.send_text('Cancellation requested; it stops between steps.')
    elif command in {'/status','/queue','/limits'}:status(ctx,command)
    elif command=='/versions':versions(ctx,argument)
    elif command=='/use':
        from guideforge.versions import use_version
        job,stage,version=argument.split();later=use_version(job,stage,int(version),config=ctx.config,root=ctx.root);ctx.messenger.send_text('Pinned. Later stages stale: '+', '.join(later))
    elif command=='/remember':
        from guideforge.feedback import add_feedback_rule
        ctx.messenger.send_text(add_feedback_rule(None,argument,config=ctx.config,root=ctx.root))
    elif command=='/redo':
        job,_,feedback=argument.partition(' ')
        if not feedback:raise GuideForgeError('Use /redo JOB your feedback')
        action(ctx,lambda:redo_feedback(ctx,job,feedback))
    elif command=='/dashboard':ctx.messenger.send_text(f'http://{ctx.config.dashboard.host}:{ctx.config.dashboard.port}/live — '+('token required for other devices; find it in .env' if ctx.config.dashboard.host not in {'127.0.0.1','localhost','::1'} else 'local computer only'))
    elif command=='/models':models(ctx,argument)
    elif command=='/style':style(ctx,argument)
    elif command=='/stylefrom':
        from guideforge.stylefrom import stylefrom
        def extract() -> None:
            folder=stylefrom(argument,config=ctx.config,root=ctx.root);ctx.messenger.send_document(folder/'STYLEFROM_REPORT.md');ctx.messenger.send_text('Use /style '+folder.name+' in a draft.')
        action(ctx,extract)
    elif command=='/preview':preview(ctx,argument)
    elif command=='/bg':
        from guideforge.assets import list_backgrounds,set_background
        if argument.startswith('set '):set_background(argument[4:],root=ctx.root);ctx.messenger.send_text('Background updated.')
        else:ctx.messenger.ask_buttons('Choose a background',[[('none','bg:none')]]+[[(item['file'],'bg:'+item['file'])] for item in list_backgrounds(ctx.config.style.active,root=ctx.root)])
    elif command=='/font':
        from guideforge.fonts import set_font
        role,name=argument.split(' ',1);set_font(role,name,root=ctx.root);ctx.messenger.send_text('Font updated.')
    elif command=='/assets':
        from guideforge.assets import asset_files,music_inventory
        from guideforge.motion_vocab import load_vocab
        vocab=load_vocab(ctx.root);music=music_inventory(ctx.root);effects=asset_files('sfx',ctx.root)
        missing_sfx=[name for name in vocab['sfx'] if name!='none' and not any(path.stem==name for path in effects)]
        missing_moods=[name for name in vocab['music_moods'] if name!='none' and not any(name in item['moods'] for item in music)]
        fonts=[p for p in (ctx.root/'assets/fonts').glob('*') if p.suffix.lower() in {'.ttf','.otf','.woff'}]
        ctx.messenger.send_text('; '.join(f'{kind}: {len(asset_files(kind,ctx.root))}' for kind in ('backgrounds','music','sfx'))+f'; fonts: {len(fonts)}\nMissing SFX: '+', '.join(missing_sfx)+'\nMissing music moods: '+', '.join(missing_moods))
    elif command=='/schedule':schedule(ctx,argument)
    elif command in {'/sources','/source','/search'}:source_command(ctx,command,argument)
    elif command=='/discover':
        from guideforge.discovery import discover
        def find() -> None:
            candidates=discover(config=ctx.config,root=ctx.root)
            for candidate in candidates:
                identifier=save_idea(ctx,candidate.url,candidate.title)
            if not candidates:ctx.messenger.send_text('No new matching candidates.')
        action(ctx,find)
    elif command=='/version':
        from guideforge.operations import git_status
        ctx.messenger.send_text(json.dumps(git_status(ctx.root),indent=2))
    elif command=='/update':
        if ctx.runner and (ctx.runner.current or getattr(ctx.runner,'busy',False)):raise GuideForgeError('A job is running. Finish or cancel it before updating.')
        ctx.messenger.ask_buttons('Update GuideForge and restart the bot?',[[('Confirm update','update:confirm')]])
    elif text.startswith(('https://','http://')):
        parts=text.split(maxsplit=1);source=parts[0];note=parts[1] if len(parts)>1 else ''
        with database(ctx) as db:
            if drafts.get_draft(db):drafts.set_fields(db,source=normalize_source(source)[0],source_kind='url');ctx.messenger.send_text('Draft source set.');return
        save_idea(ctx,source,note)
    else:ctx.messenger.send_text('Send a link or use /help for commands.')


def status(ctx: BotContext,command: str) -> None:
    day=datetime.now(ZoneInfo(ctx.config.app.timezone)).date().isoformat()
    with database(ctx) as db:
        queued=[dict(row) for row in db.execute("SELECT id,current_stage FROM jobs WHERE status='queued' ORDER BY created_at")];usage={row['kind']:row['count'] for row in db.execute('SELECT kind,count FROM usage WHERE day=?',(day,))}
    if command=='/queue':ctx.messenger.send_text('\n'.join(row['id'] for row in queued) or 'Queue empty.');return
    limits={'video':ctx.config.limits.max_videos_per_day,'llm_call':ctx.config.limits.max_llm_calls_per_day,'image_call':ctx.config.limits.max_images_per_day,'upload':ctx.config.limits.max_uploads_per_day}
    text='\n'.join(f'{kind}: {usage.get(kind,0)}/{limit}' for kind,limit in limits.items())
    if command=='/status':text=f"Current: {ctx.runner.current if ctx.runner else 'none'}; step: {ctx.runner.step if ctx.runner else '-'}\nQueue: {len(queued)}\nFree disk: {shutil.disk_usage(ensure_data(ctx.config,ctx.root)).free/1024**3:.1f} GB\n"+text
    if command=='/status' and ctx.runner and ctx.runner.current:
        from guideforge.activity import latest
        text+='\n'+'\n'.join(r['message'] for r in latest(ctx.runner.current,config=ctx.config,root=ctx.root,limit=5))
    ctx.messenger.send_text(text)


def models(ctx: BotContext,argument: str) -> None:
    from guideforge.models import update_local,effective_model
    if argument.startswith('set '):
        task,name=argument[4:].split(' ',1);update_local(ctx.config,task=task,name=name,root=ctx.root);ctx.messenger.send_text('Model saved; applies to new jobs.')
    elif argument=='choices':ctx.messenger.ask_buttons('Choose a default model',[[ (name,'model:'+str(index)) ] for index,name in enumerate(ctx.config.llm.model_choices)])
    else:ctx.messenger.send_text('\n'.join(f'{task}: {effective_model(ctx.config,task)[0] or "Codex default"}' for task in type(ctx.config.llm.models).model_fields))


def style(ctx: BotContext,argument: str) -> None:
    from guideforge.styles import profile_names,profile_folder
    from guideforge.settings import set_local
    if not argument:
        from guideforge.style_profiles import profiles
        ctx.messenger.ask_buttons('Choose a style for your open draft',[[ (row['name']+' · '+row['video_kind'],'style:'+row['name']) ] for row in profiles(ctx.root)]+[[('Auto','style:auto')]]);return
    if argument.startswith('default '):
        name=argument[8:].strip();profile_folder(ctx.root/'style',name);set_local({'style':{'active':name,'default_profile':name}},root=ctx.root);ctx.messenger.send_text('Default style saved for new jobs.');return
    if argument!='auto':profile_folder(ctx.root/'style',argument)
    with database(ctx) as db:drafts.set_fields(db,style=argument)
    ctx.messenger.send_text('Draft style set.')


def schedule(ctx: BotContext,argument: str) -> None:
    from guideforge.bot.scheduler import daily_run,schedule_setting
    if argument=='now':action(ctx,lambda:daily_run(ctx.config,ctx.root,messenger=ctx.messenger))
    elif argument:
        command,_,value=argument.partition(' ');schedule_setting(command,value,root=ctx.root);ctx.messenger.send_text('Schedule saved; the bot refreshes settings within one minute.')
    else:ctx.messenger.send_text(json.dumps(ctx.config.schedule.model_dump(),indent=2)+'\nTimezone: '+ctx.config.app.timezone)


def source_command(ctx: BotContext,command: str,argument: str) -> None:
    from guideforge.discovery import sources,edit_sources
    kind='searches' if command=='/search' else 'profiles'
    if argument:
        operation,_,value=argument.partition(' ')
        from guideforge.discovery import set_source_style
        if operation=='style':
            index,name=value.split(' ',1);set_source_style(kind,int(index),name,root=ctx.root)
        else:
            from guideforge.styles import profile_names
            words=value.rsplit(' ',1);chosen=words[-1] if len(words)==2 and words[-1] in [*profile_names(ctx.root/'style'),'auto'] else 'auto'
            edit_sources(kind,operation,words[0] if chosen!='auto' or (len(words)==2 and words[-1]=='auto') else value,style=chosen,root=ctx.root)
    data=sources(ctx.root)
    ctx.messenger.send_text('\n'.join(f'{key}:\n'+'\n'.join(f'{i}. {item}' for i,item in enumerate(values,1)) for key,values in data.items()))


def preview(ctx: BotContext,argument: str) -> None:
    from guideforge.motion_cli import preview_context
    from guideforge.render_manifest import build_manifest
    from guideforge.render import render_still,render_video
    job,*scene=argument.split();folder=ensure_data(ctx.config,ctx.root)/'cache/render_preview'/uuid4().hex;folder.mkdir(parents=True)
    def execute() -> None:
        runtime=preview_context(job,ctx.config,ctx.root,folder)
        try:
            manifest=build_manifest(runtime);path=folder/'render_manifest.json'
            if scene:
                selected=next((item for item in manifest['scenes'] if item['id']==scene[0]),None)
                if selected is None:raise GuideForgeError('Unknown scene')
                output=folder/'preview.jpg';render_still(path,folder/'public',output,(selected['start_f']+selected['end_f'])//2,.5,config=runtime.config,root=ctx.root);ctx.messenger.send_photo(output)
            else:
                output=folder/'preview.mp4';render_video(path,folder/'public',output,.5,frames=(0,min(manifest['duration_frames']-1,5*manifest['fps']-1)),config=runtime.config,root=ctx.root);ctx.messenger.send_video(output)
        finally:runtime.db.close()
    action(ctx,execute)


def handle_upload(ctx: BotContext,user: int,path: Path,caption: str = '', *, original_name: str | None = None) -> None:
    if not authorized(ctx,user):return
    try:
        if path.stat().st_size>ctx.config.bot.max_upload_mb*1024*1024:raise GuideForgeError('File too large for Telegram bot download. Send a link or run the make command on the computer instead.')
        from guideforge.bot.part11 import uploaded
        if uploaded(ctx,[path],caption):return
        command,_,name=caption.partition(' ')
        from guideforge.assets import add_background,add_music,add_sfx,add_font
        if command in {'/bgadd','/musicadd','/sfxadd','/fontadd'}:
            if command=='/bgadd':target=add_background(path,name or None,root=ctx.root)
            elif command=='/musicadd':target=add_music(path,name,root=ctx.root)
            elif command=='/sfxadd':target=add_sfx(path,name,root=ctx.root)
            else:target=add_font(path,name or None,root=ctx.root)
            ctx.messenger.send_text('Added asset '+target.name);return
        if command=='/script':
            from guideforge.inputs import bounded_text
            if path.suffix.lower()!='.txt':raise GuideForgeError('Send a .txt document with caption /script')
            text=bounded_text(path.read_text(encoding='utf-8'),6000,'Owner script')
            with database(ctx) as db:drafts.set_fields(db,script=text)
            ctx.messenger.send_text('Owner script set in the draft.');return
        if path.suffix.lower() not in {'.mp4','.mov','.webm'}:raise GuideForgeError('Send a video file or an asset command caption')
        destination=ensure_data(ctx.config,ctx.root)/'uploads'/(uuid4().hex+'-'+sanitize_name(Path(original_name or path.name).name));shutil.copyfile(path,destination)
        with database(ctx) as db:
            if drafts.get_draft(db):drafts.set_fields(db,source=str(destination.resolve()),source_kind='file');ctx.messenger.send_text('Draft video source set.');return
        save_idea(ctx,str(destination),caption)
    except Exception as exc:show_error(ctx,exc)
