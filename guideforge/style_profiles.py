"""Editable video-type topics and one-time, explainable profile selection."""
import json
from pathlib import Path
from typing import Any
from guideforge.config import Config
from guideforge.paths import repo_root
from guideforge.styles import profile_names,profile_folder,effective_files
from guideforge.platform_utils import atomic_text
from guideforge.prompts import wrap_untrusted


def default_topic() -> dict:
    return {'video_kind':'GTA guide','audience':'','structure_hint':'','scene_needs':[],'packaging_wording':'','must_include':[],'avoid':[],'description':''}


def topic(root: Path,name: str = 'default') -> dict:
    root_file=root/'style/topic.json';base=json.loads(root_file.read_text(encoding='utf-8')) if root_file.exists() else default_topic()
    file=profile_folder(root/'style',name)/'topic.json'
    return {**base,**json.loads(file.read_text(encoding='utf-8'))} if file.exists() else base


def profiles(root: Path | None = None) -> list[dict[str,Any]]:
    root=root or repo_root();result=[]
    for name in profile_names(root/'style'):
        folder=profile_folder(root/'style',name);info=topic(root,name);required=['style_guide.md','visual.json','voice.json','topic.json','pronunciation.json','feedback_rules.md']
        result.append({'name':name,**info,'missing':[item for item in required if not (folder/item).is_file()]})
    return result


def show_profile(name: str, *, root: Path | None = None) -> dict:
    root=root or repo_root();files=effective_files(root/'style',name)
    return {'name':name,'topic':topic(root,name),'files':{relative:{'path':path.relative_to(root).as_posix(),'content':path.read_text(encoding='utf-8') if path.suffix.lower() in {'.md','.json','.txt'} else '(reference image)'} for relative,path in files.items()}}


def resolve_style(config: Config, *, root: Path,explicit: str | None = None,source_style: str | None = None,summary: str = '',db: Any = None) -> dict:
    names=profile_names(root/'style');fallback=config.style.default_profile or config.style.active or 'default'
    if fallback not in names:fallback='default'
    if explicit and explicit!='auto':
        profile_folder(root/'style',explicit);return {'name':explicit,'source':'job','reason':'Owner chose this profile for this job.'}
    if source_style and source_style!='auto' and explicit!='auto':
        profile_folder(root/'style',source_style);return {'name':source_style,'source':'source','reason':'Chosen by the discovery source.'}
    auto=explicit=='auto' or source_style=='auto' or config.style.auto_pick
    if not auto:return {'name':fallback,'source':'default','reason':'Configured default profile.'}
    if config.llm.provider=='fake':
        selected='car-guide' if any(word in summary.casefold() for word in ('car','vehicle','supercar')) and 'car-guide' in names else 'update-news' if any(word in summary.casefold() for word in ('update','news')) and 'update-news' in names else fallback
        return {'name':selected,'source':'auto','reason':'Offline topic-based style choice.'}
    from guideforge.providers.registry import get_provider
    from guideforge.core.quota import Quota
    from guideforge.models import effective_model
    kwargs={'config':config,'root':root}
    if db is not None:kwargs['quota']=Quota(db,config)
    template=(root/'prompts/style_pick.md').read_text(encoding='utf-8');choices=[{'profile':name,**topic(root,name)} for name in names]
    prompt=template.replace('{{profiles}}',json.dumps(choices,ensure_ascii=False)).replace('{{source_summary}}',wrap_untrusted('source summary',summary[:1600]))
    schema={'type':'object','properties':{'profile':{'type':'string'},'reason':{'type':'string'}},'required':['profile','reason'],'additionalProperties':False}
    try:
        value=get_provider('llm',config.llm.provider,**kwargs).complete('style_pick',prompt,schema=schema,model=effective_model(config,'style_pick')[0] or None).json
        if value['profile'] not in names:raise ValueError('Unknown profile')
        return {'name':value['profile'],'source':'auto','reason':value['reason']}
    except Exception:return {'name':'default','source':'auto_fallback','reason':'Style selection failed or returned an unknown profile; using default.','warning':True}


def source_summary(source: str,config: Config,root: Path) -> str:
    """Obtain short metadata only when automatic selection needs it; never transcript text."""
    from guideforge.urlnorm import normalize_source
    clean,_,kind=normalize_source(source)
    if kind=='file':return Path(clean).stem[:600]
    if config.providers.download!='ytdlp':return clean
    try:
        import yt_dlp
        options={'quiet':True,'no_warnings':True,'skip_download':True,'extract_flat':True,'noplaylist':True,'socket_timeout':config.download.socket_timeout_sec,'retries':config.download.retries}
        if config.download.cookies_file:options['cookiefile']=str(root/Path(config.download.cookies_file).expanduser())
        elif config.download.cookies_from_browser:options['cookiesfrombrowser']=(config.download.cookies_from_browser,)
        with yt_dlp.YoutubeDL(options) as downloader:metadata=downloader.extract_info(clean,download=False)
        return ((metadata or {}).get('title','')+'\n'+(metadata or {}).get('description',''))[:1600] or clean
    except Exception:return clean
