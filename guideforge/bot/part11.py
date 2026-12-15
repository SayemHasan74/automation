"""Telegram adapters; draft/media/music services hold the engine logic."""
import json
from pathlib import Path
from typing import Any
from guideforge.errors import GuideForgeError


def command(ctx: Any,name: str,argument: str) -> bool:
    from guideforge.bot.handlers import database
    from guideforge.bot import drafts
    from guideforge.draft_inputs import draft_inputs,draft_override,edit_draft_media
    if name=='/media':
        with database(ctx) as db:
            parts=argument.split();data=edit_draft_media(db,parts[0],int(parts[1]),parts[2] if len(parts)>2 else '') if parts else draft_inputs(db)
        ctx.messenger.send_text('\n'.join(f"{i}. {Path(row['file']).name} · {row['mode']} · scene {row.get('scene') or 'auto'}" for i,row in enumerate(data['media'],1)) or 'No attached media.');return True
    if name=='/draft':
        with database(ctx) as db:
            draft=drafts.get_draft(db)
            if not draft:raise GuideForgeError('Start a draft with /new first')
            data=draft_inputs(db)
        ctx.messenger.send_text('Draft\nSource: '+(draft['source'] or 'not set')+'\nStyle: '+(draft['style'] or 'default')+'\nModel: '+(draft['model_override'] or 'configured default')+f"\nAttached media: {len(data['media'])}"+'\nNotes: '+(draft['notes'] or 'none')+'\nScript: '+('provided' if draft['script'] else 'generated')+'\n'+ '\n'.join(key.replace('_',' ')+': '+str(value) for key,value in data['overrides'].items()));return True
    if name=='/mychannel':
        from guideforge.discovery import sources,edit_sources
        from guideforge.topics import sync_my_channels
        operation,_,value=argument.partition(' ')
        result=sync_my_channels(config=ctx.config,root=ctx.root) if operation=='sync' else edit_sources('my_channels',operation,value,root=ctx.root)['my_channels'] if operation in {'add','remove'} else sources(ctx.root)['my_channels']
        ctx.messenger.send_text(json.dumps(result,ensure_ascii=False));return True
    if name in {'/bg','/voice','/music','/font'}:
        with database(ctx) as db:has_draft=drafts.get_draft(db) is not None
        if not argument and name=='/music':
            from guideforge.music import music_list
            ctx.messenger.send_text(json.dumps(music_list(ctx.root),ensure_ascii=False));return True
        if has_draft and argument:
            value=argument.removeprefix('set ')
            if name=='/font':
                role,value=value.split(' ',1)
                if role not in {'heading','body'}:raise GuideForgeError('Font role is heading or body')
                key='font_'+role
            else:key={'/bg':'bg','/voice':'voice','/music':'music'}[name]
            values={key:value}
            if name=='/voice':
                pieces=value.split();values={'voice':pieces[0]}
                if len(pieces)>1:values['rate']=pieces[1]
                if len(pieces)>2:values['pitch']=pieces[2]
                if len(pieces)>3:raise GuideForgeError('Use /voice NAME [RATE] [PITCH]')
            with database(ctx) as db:draft_override(db,**values)
            ctx.messenger.send_text('Draft '+key+' set.');return True
        if name=='/voice':ctx.messenger.send_text('Start /new, then /voice NAME to choose a voice for the draft.');return True
        if name=='/music':raise GuideForgeError('Start a draft with /new first')
    return False


def uploaded(ctx: Any,paths: list[Path],caption: str) -> bool:
    from guideforge.bot.handlers import database
    from guideforge.draft_inputs import attach_draft_media,draft_frames
    name,_,value=caption.partition(' ')
    if name=='/stylefrom':
        from guideforge.stylefrom import style_from_inputs
        if not value:raise GuideForgeError('Use caption /stylefrom NAME')
        result=style_from_inputs(value,paths,config=ctx.config,root=ctx.root)
        if result['changed']:
            ctx.messenger.send_document(Path(result['report']));ctx.messenger.send_photo(Path(result['swatch']))
        ctx.messenger.send_text(result.get('message','Activate with /style '+result['profile']+' in a draft, or /style default '+result['profile']));return True
    if len(paths)==1 and name=='/frames':
        with database(ctx) as db:result=draft_frames(db,paths[0],config=ctx.config,root=ctx.root,count=int(value) if value else None)
        ctx.messenger.send_photo(Path(result['sheet']));ctx.messenger.send_text('Attached source frames in restyle mode. '+' '.join(result['warnings']));return True
    from guideforge.owner_media import IMAGE_EXTENSIONS
    if all(path.suffix.lower() in IMAGE_EXTENSIONS for path in paths) and name not in {'/bgadd','/fontadd'}:
        with database(ctx) as db:data=attach_draft_media(db,paths,config=ctx.config,root=ctx.root,mode={'/restyle':'restyle','/reference':'reference'}.get(name,'as_is'))
        ctx.messenger.send_text(f"Draft now has {len(data['media'])} attached images.");return True
    return False
