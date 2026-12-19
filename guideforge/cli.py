"""Argparse commands shared by the portable entry point."""
import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any
from rich.console import Console
from rich.table import Table
from guideforge.config import Config, config_snapshot, get_config, redact
from guideforge.core.jobs import approve_job, create_job, dry_config
from guideforge.core.pipeline import run_job
from guideforge.db.connection import connect, migrate
from guideforge.db.repo import get_job, list_jobs, now, set_status
from guideforge.errors import GuideForgeError, ToolError
from guideforge.paths import ensure_data, repo_root
from guideforge.platform_utils import install_command, gpu_label, env_fix, disk_fix
from guideforge.subprocess_utils import run_command
from guideforge.urlnorm import normalize_url


def doctor(config: Config, console: Console, *, root: Path | None = None,checks: list[dict] | None = None) -> int:
    explicit_root=root is not None;root=root or repo_root()
    table = Table(title="GuideForge doctor")
    for column in ["Status","Check","Details / exact fix"]:
        table.add_column(column)
    failures = 0
    def row(status: str, check: str, detail: str) -> None:
        nonlocal failures
        failures += status=='FAIL'
        table.add_row(status,check,detail)
        if checks is not None:checks.append({'name':check,'status':{'PASS':'ok','WARN':'warn','FAIL':'fail'}[status],'detail':detail,'fix_hint':detail if status!='PASS' else ''})
    row('PASS' if sys.version_info >= (3,11) else 'FAIL','Python',sys.version.split()[0] if sys.version_info >= (3,11) else install_command('python'))
    data = (root/config.app.data_dir)
    try:
        ensure_data(config,root) if explicit_root else ensure_data(config)
        probe = data / '.doctor-write-test'
        probe.write_text('ok',encoding='utf-8')
        probe.unlink()
        row('PASS','Data directory','Writable')
    except OSError:
        row('FAIL','Data directory','Set GUIDEFORGE__APP__DATA_DIR to a writable directory')
    try:
        db = connect(data/'guideforge.db')
        db.execute('SELECT 1')
        db.close()
        row('PASS','Database','SQLite opens with WAL and foreign keys')
    except Exception:
        row('FAIL','Database','python run.py db migrate (check directory write permissions)')
    for tool, install in [('node','node'),('ffmpeg','ffmpeg'),('ffprobe','ffmpeg'),('git','git'),('codex','codex')]:
        executable = shutil.which(tool)
        if not executable:
            row('WARN',tool,install_command(install))
            continue
        if tool in {'node','codex'}:
            try:
                version = run_command([executable,'--version'],timeout=5).stdout.strip()
                if tool=='node' and int(version.lstrip('v').split('.')[0]) < 20:
                    row('WARN',tool,install_command('node'))
                else:
                    row('PASS',tool,version)
                if tool=='codex':
                    run_command([executable,'login','status'],timeout=5)
                    row('PASS','Codex login','Authenticated')
            except (ToolError,ValueError):
                row('WARN',tool,'codex login' if tool=='codex' else install_command('node'))
        else:
            row('PASS',tool,'Available on PATH')
    try:
        from importlib.metadata import version
        row('PASS','yt-dlp',version('yt-dlp'))
    except Exception:
        row('WARN','yt-dlp','python -m pip install -U yt-dlp')
    from guideforge.providers.tts.preflight import status as tts_status
    tts=tts_status(config)
    row('PASS' if tts['available'] else 'WARN','Local TTS',str(tts))
    from guideforge.platform_utils import prepare_cuda_dlls
    dll_handles = prepare_cuda_dlls()
    try:
        import faster_whisper
        row('PASS','faster_whisper','Imports successfully')
    except Exception as exc:
        row('WARN','faster_whisper',f'{exc}; python -m pip install faster-whisper')
    from guideforge.providers.transcribe.faster_whisper import cuda_count, selection
    count = cuda_count()
    model,device,compute = selection(config,count)
    row('PASS' if count>0 else 'WARN','CUDA',f'{count} usable CUDA devices; see docs/GPU.md' if count>0 else 'CUDA unavailable; CPU is supported. See docs/GPU.md')
    row('PASS','Whisper auto',f'model={model}; device={device}; compute_type={compute}')
    gpu = shutil.which('nvidia-smi')
    if gpu_label():
        row('PASS','GPU',gpu_label())
    elif gpu:
        try:
            row('PASS','GPU',run_command([gpu,'--query-gpu=name','--format=csv,noheader'],timeout=5).stdout.strip())
        except ToolError:
            row('WARN','GPU',install_command('gpu'))
    else:
        row('WARN','GPU',install_command('gpu'))
    try:
        free = shutil.disk_usage(data if data.exists() else root).free/(1024**3)
        row('PASS' if free>=20 else 'WARN','Disk',f'{free:.1f} GB free' if free>=20 else disk_fix())
    except OSError:
        row('WARN','Disk','Check data directory permissions')
    from dotenv import dotenv_values
    values = dotenv_values(root/'.env',encoding='utf-8')
    missing = [k for k in ['TELEGRAM_BOT_TOKEN','TELEGRAM_ALLOWED_USER_ID','YOUTUBE_CLIENT_SECRETS_FILE','ELEVENLABS_API_KEY','OPENAI_API_KEY'] if not values.get(k)]
    row('WARN' if missing else 'PASS','.env',env_fix()+'; set '+', '.join(missing) if missing else 'Configured')
    for module in ('torch','diffusers'):
        try:
            __import__(module)
            row('PASS',module,'Imports successfully')
        except Exception:
            optional=module=='diffusers' and config.providers.image!='diffusers_local'
            row('PASS' if optional else 'WARN',module,('Optional, not installed' if optional else f'python -m pip install {module}; see docs/GPU.md'))
    from guideforge.core.gpu import device_info
    device,vram=device_info()
    row('PASS' if device!='unavailable' else 'WARN','Torch device',f'{device}; '+('shared/unified memory' if device=='mps' else f'VRAM {vram:.2f} GB'))
    image_detail=config.providers.image
    if config.providers.image=='codex_imagegen':
        try:
            from guideforge.providers.image.codex_imagegen import CodexImagegen
            provider=CodexImagegen(config=config)
            work=provider.work_directory()
            try:
                provider._preflight(provider.executable(),work,provider._environment())
            finally:
                shutil.rmtree(work)
            image_detail+='; saved Codex login ready'
        except Exception:
            row('WARN','Image provider',image_detail+'; run codex login')
        else:
            row('PASS','Image provider',image_detail)
    else:
        row('PASS','Image provider',image_detail)
    from guideforge.render import cli_path,find_node
    remotion=root/'remotion'
    row('PASS' if (remotion/'node_modules').is_dir() else 'WARN','Remotion packages','Installed' if (remotion/'node_modules').is_dir() else 'cd remotion && npm ci')
    try:
        node=find_node();cli=cli_path(root)
        row('PASS','Remotion CLI',f'{cli.name} (package bin)')
        try:
            result=run_command([node,str(remotion/'scripts/browser-status.mjs')],timeout=10,cwd=remotion)
            row('PASS','Remotion browser','Ensured Chrome Headless Shell')
        except Exception:
            row('WARN','Remotion browser','cd remotion && node node_modules/@remotion/cli/remotion-cli.js browser ensure')
    except Exception:
        row('WARN','Remotion CLI','cd remotion && npm ci')
        row('WARN','Remotion browser','cd remotion && node node_modules/@remotion/cli/remotion-cli.js browser ensure')
    from guideforge.assets import asset_files
    row('PASS','Assets','; '.join(f'{kind}: {len(asset_files(kind,root))}' for kind in ('backgrounds','music','sfx')))
    import os
    for label,keys in {'Telegram bot':['TELEGRAM_BOT_TOKEN'],'Allowed owner':['TELEGRAM_ALLOWED_USER_ID'],'YouTube credentials':['YOUTUBE_CLIENT_SECRETS_FILE'],'Facebook credentials':['FACEBOOK_PAGE_ID','FACEBOOK_PAGE_TOKEN'],'Instagram credentials':['INSTAGRAM_USER_ID','INSTAGRAM_ACCESS_TOKEN'],'TikTok credentials':['TIKTOK_CLIENT_KEY','TIKTOK_CLIENT_SECRET']}.items():
        configured=all(os.environ.get(key) for key in keys);row('PASS' if configured else 'WARN',label,'Configured' if configured else 'Not configured; see docs/PUBLISHING.md or run bot setup')
    try:
        import telegram
        row('PASS','python-telegram-bot',telegram.__version__)
    except ImportError:row('WARN','python-telegram-bot','python -m pip install -r requirements.txt')
    for module in ('cv2','PIL','numpy'):
        try:__import__(module);row('PASS',module,'Importable')
        except ImportError:row('WARN',module,'python -m pip install -r requirements.txt')
    from guideforge.style_profiles import profiles
    for profile in profiles(root):row('WARN' if profile['missing'] else 'PASS','Style '+profile['name'],'Missing: '+', '.join(profile['missing']) if profile['missing'] else profile['video_kind'])
    from guideforge.operations import git_status
    status=git_status(root);row('PASS' if status.get('available') and status.get('remote') else 'WARN','Git remote','Configured' if status.get('remote') else 'Clone the GitHub repository and configure its remote')
    from guideforge.health import dashboard_checks
    for check in dashboard_checks(config):row({'ok':'PASS','warn':'WARN','fail':'FAIL'}[check['status']],check['name'],check['detail']+(' — '+check['fix_hint'] if check['status']!='ok' else ''))
    console.print(table)
    return 1 if failures else 0


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog='run.py',description='GuideForge Part 1: human-reviewed, export-only pipeline')
    commands = result.add_subparsers(dest='command',required=True)
    commands.add_parser('doctor')
    serve=commands.add_parser('serve');serve.add_argument('--host');serve.add_argument('--port',type=int);serve.add_argument('--open',action='store_true');serve.add_argument('--dry-run',action='store_true')
    for name in ('events','terminal'):
        log=commands.add_parser(name);log.add_argument('id');log.add_argument('--follow',action='store_true');log.add_argument('--plain',action='store_true')
    logs=commands.add_parser('logs');logs.add_argument('target',choices=['app']);logs.add_argument('--follow',action='store_true');logs.add_argument('--plain',action='store_true')
    fonts=commands.add_parser('fonts').add_subparsers(dest='action',required=True)
    fonts.add_parser('list')
    font_add=fonts.add_parser('add');font_add.add_argument('path',type=Path);font_add.add_argument('--name');font_add.add_argument('--force',action='store_true')
    font_set=fonts.add_parser('set');font_set.add_argument('role',choices=['heading','body']);font_set.add_argument('name');font_set.add_argument('--style')
    font_test=fonts.add_parser('test');font_test.add_argument('--font')
    motion=commands.add_parser('motion').add_subparsers(dest='action',required=True)
    demo=motion.add_parser('demo');demo.add_argument('--scene-seconds',type=float,default=2.5);demo.add_argument('--scale',type=float,default=0.5);demo.add_argument('--out',type=Path);demo.add_argument('--captions',choices=['pop3d','flat','off'])
    render=commands.add_parser('render');render.add_argument('id');render.add_argument('--scale',type=float,default=1.0)
    preview_job=commands.add_parser('preview');preview_job.add_argument('id',nargs='?');preview_job.add_argument('--scene');preview_job.add_argument('--frame',type=int);preview_job.add_argument('--seconds',type=float,default=5);preview_job.add_argument('--scale',type=float);preview_job.add_argument('--out',type=Path)
    images=commands.add_parser('images').add_subparsers(dest='action',required=True)
    images.add_parser('setup')
    image_test=images.add_parser('test');image_test.add_argument('prompt');image_test.add_argument('--style');image_test.add_argument('--seed',type=int,default=0);image_test.add_argument('--reference',type=Path);image_test.add_argument('--strength',type=float)
    commands.add_parser('assets').add_subparsers(dest='action',required=True).add_parser('check')
    backgrounds=commands.add_parser('bg').add_subparsers(dest='action',required=True)
    backgrounds.add_parser('list')
    background_add=backgrounds.add_parser('add');background_add.add_argument('path',type=Path);background_add.add_argument('--name');background_add.add_argument('--force',action='store_true')
    background_set=backgrounds.add_parser('set');background_set.add_argument('name');background_set.add_argument('--style','--profile',dest='style')
    styles=commands.add_parser('styles').add_subparsers(dest='action',required=True)
    styles.add_parser('list')
    styles.add_parser('show').add_argument('name')
    use_style=styles.add_parser('use');use_style.add_argument('id');use_style.add_argument('name')
    new=styles.add_parser('new');new.add_argument('name');new.add_argument('--from',dest='copy_source',default='default')
    voices=commands.add_parser('voices').add_subparsers(dest='action')
    voices.add_parser('prepare')
    listing=voices.add_parser('list');listing.add_argument('--lang');listing.add_argument('--gender',choices=['Male','Female'])
    preview=voices.add_parser('preview');preview.add_argument('voice');preview.add_argument('--text',default='Here is the secret spot most players miss in GTA six.');preview.add_argument('--rate',default='+0%');preview.add_argument('--pitch',default='+0Hz')
    setting=voices.add_parser('set');setting.add_argument('voice');setting.add_argument('--style')
    commands.add_parser('vocab').add_subparsers(dest='action',required=True).add_parser('show')
    commands.add_parser('script').add_subparsers(dest='action',required=True).add_parser('check').add_argument('id')
    cleanup = commands.add_parser('cleanup')
    cleanup.add_argument('--older-than-days',type=int)
    cleanup.add_argument('--dry-run',action='store_true')
    transcribe = commands.add_parser('tools').add_subparsers(dest='action',required=True).add_parser('transcribe')
    transcribe.add_argument('file')
    models = commands.add_parser('models').add_subparsers(dest='action',required=True)
    models.add_parser('show')
    model_set = models.add_parser('set')
    model_set.add_argument('task')
    model_set.add_argument('name')
    model_test = models.add_parser('test')
    model_test.add_argument('--model')
    choices = models.add_parser('choices').add_subparsers(dest='choice_action',required=True)
    for action in ['add','remove']:
        choices.add_parser(action).add_argument('name')
    ask = commands.add_parser('llm').add_subparsers(dest='action',required=True).add_parser('ask')
    ask.add_argument('text')
    ask.add_argument('--model')
    ask.add_argument('--task',default='debug')
    cfg = commands.add_parser('config').add_subparsers(dest='action',required=True)
    cfg.add_parser('show')
    commands.add_parser('db').add_subparsers(dest='action',required=True).add_parser('migrate')
    make = commands.add_parser('make')
    make.add_argument('url',nargs='?')
    make.add_argument('--notes')
    make.add_argument('--notes-file',type=Path)
    make.add_argument('--script-file',type=Path)
    make.add_argument('--model')
    make.add_argument('--model-for',action='append',default=[])
    make.add_argument('--choose-model',action='store_true')
    make.add_argument('--style')
    for flag in ('voice','rate','pitch','bg','music','font-heading','font-body'):make.add_argument('--'+flag)
    make.add_argument('--media',type=Path,action='append',default=[])
    make.add_argument('--media-mode',choices=['as_is','restyle','reference'],default='as_is')
    make.add_argument('--from-stage')
    make.add_argument('--up-to')
    make.add_argument('--dry-run',action='store_true')
    make.add_argument('--force',action='store_true')
    make.add_argument('--queue',action='store_true')
    jobs = commands.add_parser('jobs').add_subparsers(dest='action',required=True)
    jobs.add_parser('list')
    for name in ['show','resume','approve','cancel','notes','script']:
        command = jobs.add_parser(name)
        command.add_argument('id')
        if name=='notes':
            command.add_argument('text');command.add_argument('--append',action='store_true')
        if name=='script':
            command.add_argument('--file',type=Path,required=True)
        if name=='show':
            command.add_argument('--stage',choices=['understand','research_factcheck','script','scene_plan','voice','visuals','render','qc','packaging'])
        if name=='resume':
            command.add_argument('--up-to')
            command.add_argument('--from-stage')
            command.add_argument('--dry-run',action='store_true')
    diff=jobs.add_parser('diff');diff.add_argument('id');diff.add_argument('stage');diff.add_argument('v1',type=int);diff.add_argument('v2',type=int)
    versions=jobs.add_parser('versions');versions.add_argument('id')
    use=jobs.add_parser('use');use.add_argument('id');use.add_argument('stage');use.add_argument('version',type=int)
    unpin=jobs.add_parser('unpin');unpin.add_argument('id');unpin.add_argument('stage')
    redo=commands.add_parser('redo');redo.add_argument('id',nargs='?');redo.add_argument('target',nargs='?',choices=['script','scene_plan','scene','voice','audio','visuals','packaging']);redo.add_argument('scene_id',nargs='?');redo.add_argument('--feedback',default='');redo.add_argument('--through');redo.add_argument('--reroll',action='store_true');redo.add_argument('--rate',default='');redo.add_argument('--voice',default='');redo.add_argument('--from-stage');redo.add_argument('--explain',action='store_true')
    manage=commands.add_parser('manage');manage.add_argument('operation');manage.add_argument('--body-file',type=Path)
    ui=commands.add_parser('ui');ui.add_argument('action',choices=['test'])
    remember=commands.add_parser('remember');remember.add_argument('rule');remember.add_argument('--style')
    extract=commands.add_parser('stylefrom');extract.add_argument('source',nargs='?');extract.add_argument('inputs',nargs='*');extract.add_argument('--name');extract.add_argument('--overwrite',action='store_true')
    ideas = commands.add_parser('ideas').add_subparsers(dest='action',required=True)
    add = ideas.add_parser('add')
    add.add_argument('url')
    add.add_argument('--note',default='')
    ideas.add_parser('list')
    ideas.add_parser('dismiss').add_argument('id',type=int)
    bot=commands.add_parser('bot');bot.add_argument('action',nargs='?',choices=['setup']);bot.add_argument('--dry-run',action='store_true');bot.add_argument('--selftest',action='store_true')
    commands.add_parser('auth').add_argument('action',choices=['status','youtube','tiktok','instagram-refresh'])
    post=commands.add_parser('post');post.add_argument('id',nargs='?');post.add_argument('--platform',choices=['youtube','facebook','instagram','tiktok']);post.add_argument('--mode',choices=['export','api_private','api_draft','api_public']);post.add_argument('--force',action='store_true')
    discover=commands.add_parser('discover');discover.add_argument('--limit',type=int);discover.add_argument('--dry-run',action='store_true');discover.add_argument('--show-dropped',action='store_true')
    for name in ['sources','searches']:
        subs=commands.add_parser(name).add_subparsers(dest='action',required=True);subs.add_parser('list');add_source=subs.add_parser('add');add_source.add_argument('value');add_source.add_argument('style',nargs='?',default='auto');subs.add_parser('remove').add_argument('value',type=int);source_style=subs.add_parser('style');source_style.add_argument('index',type=int);source_style.add_argument('name')
    schedule=commands.add_parser('schedule');schedule.add_argument('action',nargs='?',choices=['status','run-now','on','off','time']);schedule.add_argument('time',nargs='?')
    commands.add_parser('backup');update=commands.add_parser('update');update.add_argument('--yes',action='store_true')
    for name in ['music','sfx']:
        asset_commands=commands.add_parser(name).add_subparsers(dest='action',required=True)
        if name=='music':
            asset_commands.add_parser('list');asset_commands.add_parser('analyze').add_argument('file',nargs='?');mood=asset_commands.add_parser('mood');mood.add_argument('file');mood.add_argument('mood')
        add=asset_commands.add_parser('add');add.add_argument('path',type=Path);add.add_argument('--mood' if name=='music' else '--name',dest='name',required=True);add.add_argument('--force',action='store_true')
    channels=commands.add_parser('mychannel').add_subparsers(dest='action',required=True)
    channels.add_parser('list');channels.add_parser('sync');channels.add_parser('add').add_argument('value');channels.add_parser('remove').add_argument('value',type=int)
    media=commands.add_parser('media').add_subparsers(dest='action',required=True)
    for name in ('add','list','remove','assign','mode','frames'):
        sub=media.add_parser(name);sub.add_argument('id')
        if name=='add':
            sub.add_argument('files',type=Path,nargs='+');sub.add_argument('--mode',choices=['as_is','restyle','reference'],default='as_is');sub.add_argument('--scene');sub.add_argument('--own',action='store_true',default=None)
        if name in ('remove','assign','mode'):sub.add_argument('file')
        if name=='assign':sub.add_argument('--scene',required=True)
        if name=='mode':sub.add_argument('mode',choices=['as_is','restyle','reference']);sub.add_argument('--own',action='store_true')
        if name=='frames':
            sub.add_argument('video',nargs='?');sub.add_argument('--count',type=int);sub.add_argument('--every',type=float);sub.add_argument('--pick',choices=['auto','none'],default='auto');sub.add_argument('--scenes')
    return result


def choose_model(config: Config, requested: bool, console: Console) -> str | None:
    if not sys.stdin.isatty() or not (requested or config.llm.ask_before_start):
        return None
    from guideforge.models import smoke_test
    while True:
        console.print('0 = Codex default')
        for i,name in enumerate(config.llm.model_choices,1):
            console.print(f'{i} = {name}',markup=False)
        console.print('Type another name, or enter a number:')
        value = input().strip()
        if value=='0' or value=='':
            selected = ''
        elif value.isdigit() and 1<=int(value)<=len(config.llm.model_choices):
            selected = config.llm.model_choices[int(value)-1]
        else:
            selected = value
        console.print('Run models test for this choice? [y/N]')
        if input().strip().lower() not in {'y','yes'} or smoke_test(config,selected,console):
            return selected
        console.print('Choose a model again.')


def main(argv: list[str] | None = None) -> int:
    values=list(sys.argv[1:] if argv is None else argv)
    # argparse interprets a negative percentage as an option; keep the documented syntax.
    for index in range(len(values)-1,0,-1):
        if values[index-1]=='--rate' and values[index].startswith('-'):
            values[index-1:index+1]=['--rate='+values[index]]
    args = parser().parse_args(values)
    console = Console(markup=False)
    reserved: dict[str,int] = {}
    if args.command in reserved:
        console.print(f'Built in Part {reserved[args.command]}')
        return 2
    try:
        config = get_config()
        if args.command=='manage':
            from guideforge.service import AppService
            body=json.loads(args.body_file.read_text(encoding='utf-8')) if args.body_file else {}
            console.print_json(data=AppService(config).admin(args.operation,body))
            return 0
        if args.command=='ui':
            from guideforge.subprocess_utils import run_command
            from guideforge.paths import repo_root
            import shutil
            node=shutil.which('node')
            if not node:raise GuideForgeError('Install Node 20 or newer to run UI tests.')
            result=run_command([node,'--test',str(repo_root()/'tests/ui/unit.test.mjs')],timeout=120)
            console.print(result.stdout,markup=False)
            return 0
        if args.command in {'serve','events','terminal','logs'}:
            from guideforge.activity_cli import command as activity_command
            return activity_command(args,config,console)
        from guideforge.part11_cli import command as part11_command
        handled=part11_command(args,config,console)
        if handled is not None:return handled
        if args.command in {'bot','auth','post','discover','sources','searches','schedule','backup','update','music','sfx'}:
            from guideforge.operations_cli import command
            return command(args,config,console)
        if args.command=='remember':
            from guideforge.feedback import add_feedback_rule
            console.print(add_feedback_rule(args.style,args.rule,config=config));return 0
        if args.command=='stylefrom':
            if not args.source:console.print('Usage: run.py stylefrom <url-or-file> [--name NAME]');return 2
            from guideforge.stylefrom import stylefrom
            folder=stylefrom(args.source,args.name,config=config)
            console.print(str(folder/'STYLEFROM_REPORT.md'));console.print(f'Use: python run.py make <url> --style {folder.name}');return 0
        if args.command=='redo':
            if not args.id:console.print('Usage: run.py redo <job_id> --feedback TEXT');return 2
            from guideforge.redo import redo_job
            result=redo_job(args.id,args.target,feedback=args.feedback,scene_id=args.scene_id,rate=args.rate,voice=args.voice,reroll=args.reroll,from_stage=args.from_stage,through=args.through,config=config,explain=args.explain,on_explain=(lambda route:console.print(json.dumps(route,indent=2,ensure_ascii=False))) if args.explain else None)
            console.print('Changes: '+json.dumps(result.get('changes',{}),ensure_ascii=False,indent=2))
            console.print('Parsed actions: '+json.dumps(result['understood'],ensure_ascii=False));console.print(result['summary'])
            if result['suggested_rules']:console.print('Suggested rules (not saved): '+json.dumps(result['suggested_rules']))
            return 1 if result['error'] else 0
        if args.command=='jobs' and args.action in {'versions','use','unpin'}:
            from guideforge.versions import list_versions,use_version,unpin
            if args.action=='use':
                later=use_version(args.id,args.stage,args.version,config=config);console.print('Pinned. Later stages stale: '+', '.join(later))
            elif args.action=='unpin':unpin(args.id,args.stage,config=config);console.print('Pin removed; the next run uses the highest finished version.')
            else:
                table=Table(title='Stage versions')
                for column in ['Stage','Version','Created','Done','Input hash','Pinned','Patched']:table.add_column(column)
                for row in list_versions(args.id,config=config):table.add_row(row['stage'],str(row['version']),row['created'],str(row['done']),row['input_hash'][:12],str(row['pinned']),str(row['patched']))
                console.print(table)
            return 0
        if args.command=='fonts':
            from guideforge.font_cli import fonts_command
            return fonts_command(args,config,console)
        if args.command in {'motion','preview','render'}:
            from guideforge.motion_cli import motion_command
            return motion_command(args,config,console)
        if args.command=='images':
            from guideforge.image_cli import image_command
            return image_command(args,config,console)
        if args.command=='assets':
            from guideforge.assets import check_assets
            return check_assets(console)
        if args.command=='bg':
            from guideforge.assets import list_backgrounds,add_background,set_background
            if args.action=='list':
                for item in list_backgrounds(config.style.active):
                    console.print(f"{'*' if item['active'] else ' '} {item['file']}")
            elif args.action=='add':
                console.print(str(add_background(args.path,args.name,force=args.force)))
            else:
                console.print(str(set_background(args.name,args.style)))
            return 0
        if args.command=='styles':
            from guideforge.styles import list_profiles,new_profile
            if args.action=='list':
                for name,files in list_profiles().items(): console.print(f"{name}: {', '.join(files) or '(inherits all root files)'}")
            else:console.print(str(new_profile(args.name,args.copy_source)))
            return 0
        if args.command=='voices':
            from guideforge.voice_cli import voices_command
            return voices_command(args,config,console)
        if args.command=='jobs' and args.action in {'notes','script'}:
            from guideforge.inputs import add_notes,set_owner_script
            if args.action=='notes':
                add_notes(args.id,args.text,append=args.append,config=config)
                console.print(f'Earlier input users script and scene_plan are stale; next run: jobs resume {args.id} --from-stage script')
            else:
                set_owner_script(args.id,args.file,config=config)
                console.print('Owner script saved; resume from script to apply it')
            return 0
        if args.command=='vocab':
            from guideforge.motion_vocab import load_vocab
            console.print(json.dumps(load_vocab(),indent=2))
            return 0
        if args.command=='script':
            from guideforge.script_inspect import inspect_script
            try:
                return inspect_script(args.id,config,console)
            except (ValueError,KeyError,TypeError,AttributeError) as exc:
                console.print(f'FAIL: {redact(str(exc))}')
                return 1
        if args.command=='models':
            from guideforge.models import effective_model, show_models, smoke_test, update_local
            if args.action=='show':
                show_models(config,console)
            elif args.action=='set':
                update_local(config,task=args.task,name=args.name)
                console.print(f'Model setting saved for {args.task}')
            elif args.action=='choices':
                update_local(config,choice_action=args.choice_action,name=args.name)
                console.print('Model choices saved')
            elif args.action=='test':
                selected = args.model if args.model is not None else effective_model(config,'smoke')[0]
                return 0 if smoke_test(config,selected,console) else 1
            return 0
        if args.command=='llm':
            from guideforge.models import effective_model
            from guideforge.providers.registry import get_provider
            selected = args.model if args.model is not None else effective_model(config,args.task)[0]
            kwargs = {"config":config} if config.llm.provider=='codex_cli' else {}
            result = get_provider('llm',config.llm.provider,**kwargs).complete(args.task,args.text,model=selected)
            console.print(result.text)
            return 0
        if args.command=='tools':
            from guideforge.providers.registry import get_provider
            from guideforge.stages.s02_transcribe import format_transcript
            kwargs = {"config":config} if config.providers.transcribe=='faster_whisper' else {}
            transcript = get_provider('transcribe',config.providers.transcribe,**kwargs).transcribe(Path(args.file).expanduser().resolve(),config.transcribe.language or None)
            console.print(format_transcript(transcript),end='')
            return 0
        if args.command=='doctor':
            return doctor(config,console)
        if args.command=='config':
            console.print(json.dumps(redact(config_snapshot(config)),indent=2,ensure_ascii=False))
            return 0
        if args.command=='make':
            overrides: dict[str,str] = {}
            selected = choose_model(config,args.choose_model,console)
            if selected is not None:
                overrides['default'] = selected
            if args.model is not None:
                overrides['default'] = args.model
            for item in args.model_for:
                if '=' not in item:
                    raise GuideForgeError('--model-for requires task=NAME')
                task,name = item.split('=',1)
                overrides[task] = name
            job_id = create_job(args.url,config=dry_config(config) if args.dry_run else config,model_overrides=overrides,style=args.style,force=args.force,notes=args.notes,notes_file=args.notes_file,script_file=args.script_file,overrides={key:getattr(args,key) for key in ('voice','rate','pitch','bg','music','font_heading','font_body') if getattr(args,key) is not None},media=args.media,media_mode=args.media_mode)
            console.print(f'Created job {job_id}')
            if args.queue:
                from filelock import FileLock,Timeout
                try:
                    with FileLock(ensure_data(config)/'app.lock',timeout=0):console.print('Queued; start the app to run it: python run.py serve')
                except Timeout:console.print('Queued; the running app will pick it up.')
                return 0
            status = run_job(job_id,args.from_stage,up_to=args.up_to,config=config,dry_run=args.dry_run)
            console.print(f'{job_id}: {status}')
            return 0
        if args.command=='jobs' and args.action=='resume':
            status = run_job(args.id,args.from_stage,up_to=args.up_to,config=config,dry_run=args.dry_run)
            console.print(f'{args.id}: {status}')
            return 0
        if args.command=='jobs' and args.action=='approve':
            approve_job(args.id,config=config)
            console.print(f'{args.id}: approved')
            return 0
        data = ensure_data(config)
        db = connect(data/'guideforge.db')
        try:
            migrate(db)
            if args.command=='cleanup':
                from guideforge.cleanup import cleanup
                from guideforge.locking import pipeline_lock
                days = config.cleanup.keep_source_days if args.older_than_days is None else args.older_than_days
                with pipeline_lock(data):
                    files,size = cleanup(data,db,days,dry_run=args.dry_run,keep_job_days=config.cleanup.keep_job_days)
                for path in files:
                    console.print(str(path))
                console.print(f"{'Would free' if args.dry_run else 'Freed'} {size} bytes ({size/(1024*1024):.2f} MB); {len(files)} entries")
            elif args.command=='db':
                console.print('Database migrations applied')
            elif args.command=='jobs':
                if args.action=='list':
                    for job in list_jobs(db):
                        console.print(f"{job['id']} {job['status']} {job['current_stage'] or '-'}")
                elif args.action=='show':
                    from guideforge.job_display import show_job
                    show_job(db,args.id,data,console,args.stage)
                elif args.action=='cancel':
                    get_job(db,args.id)
                    set_status(db,args.id,'cancelled')
                    from guideforge.activity import emit
                    emit(args.id,'job_cancelled',config=config)
                    console.print(f'{args.id}: cancelled')
            elif args.command=='ideas':
                if args.action=='add':
                    clean,key = normalize_url(args.url)
                    with db:
                        db.execute("INSERT INTO ideas(url,url_key,source,note,status,created_at) VALUES (?,?,?,?,?,?) ON CONFLICT(url_key) DO NOTHING",(clean,key,key.split(':')[0],args.note,'new',now()))
                    console.print('Idea saved (existing URLs are kept once)')
                elif args.action=='list':
                    for idea in db.execute('SELECT * FROM ideas ORDER BY id'):
                        console.print(f"{idea['id']} {idea['status']} {idea['url']} {idea['note']}")
                elif args.action=='dismiss':
                    with db:
                        cursor = db.execute("UPDATE ideas SET status='dismissed' WHERE id=?",(args.id,))
                    if cursor.rowcount==0:
                        raise GuideForgeError('Unknown idea')
                    console.print('Idea dismissed')
        finally:
            db.close()
        return 0
    except NotImplementedError as exc:
        console.print(str(exc))
        return 2
    except Exception as exc:
        console.print(f'Error: {redact(str(exc))}')
        return 1
