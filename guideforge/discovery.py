"""Editable source lists, deterministic ranking, dedupe and optional LLM choice."""
import json
import math
from dataclasses import asdict
from datetime import datetime,timezone
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.core.context import JobContext
from guideforge.core.hashing import load_style
from guideforge.core.quota import Quota
from guideforge.db.connection import connect,migrate
from guideforge.errors import GuideForgeError
from guideforge.logging_setup import setup_logging
from guideforge.paths import ensure_data,repo_root
from guideforge.platform_utils import atomic_text
from guideforge.prompts import render_prompt,wrap_untrusted
from guideforge.providers.base import Candidate
from guideforge.providers.registry import get_provider
from guideforge.urlnorm import normalize_url


def sources(root: Path | None = None) -> dict[str,list]:
    root=root or repo_root();result={'profiles':[],'searches':[],'my_channels':[]}
    for name in ('discovery.json','local_discovery.json'):
        path=root/'config'/name
        if path.exists():
            value=json.loads(path.read_text(encoding='utf-8'))
            if set(value)-set(result) or any(not isinstance(v,list) for v in value.values()):raise GuideForgeError('Discovery sources must be lists')
            result.update(value)
    for kind,field in [('profiles','url'),('searches','query')]:
        rows=[]
        for value in result[kind]:
            item={field:value,'style':'auto'} if isinstance(value,str) else dict(value)
            if not isinstance(item.get(field),str) or not isinstance(item.get('style','auto'),str):raise GuideForgeError('Each source needs its URL/query and a style')
            item.setdefault('style','auto');rows.append(item)
        result[kind]=rows
    if any(not isinstance(value,str) for value in result['my_channels']):raise GuideForgeError('Owner channel entries must be URLs')
    return result


def edit_sources(kind: str,action: str,value: str | int, *, style: str = 'auto',root: Path | None = None) -> dict:
    root=root or repo_root();data=sources(root)
    if kind not in data:raise GuideForgeError('Unknown source list')
    if style!='auto':
        from guideforge.styles import profile_folder
        profile_folder(root/'style',style)
    if action=='add':
        text=str(value).strip()
        if kind in {'profiles','my_channels'}:text=normalize_url(text)[0]
        if not text:raise GuideForgeError('Source cannot be empty')
        item=text if kind=='my_channels' else {('url' if kind=='profiles' else 'query'):text,'style':style}
        if item not in data[kind]:data[kind].append(item)
    elif action=='remove':
        index=int(value)-1
        if not 0<=index<len(data[kind]):raise GuideForgeError('No source with that number')
        data[kind].pop(index)
    else:raise GuideForgeError('Use add or remove')
    atomic_text(root/'config/local_discovery.json',json.dumps(data,indent=2,ensure_ascii=False)+'\n');return data


def set_source_style(kind: str,index: int,name: str, *, root: Path | None = None) -> dict:
    root=root or repo_root();data=sources(root)
    if kind not in {'profiles','searches'} or not 1<=index<=len(data[kind]):raise GuideForgeError('Unknown source number')
    if name!='auto':
        from guideforge.styles import profile_folder
        profile_folder(root/'style',name)
    data[kind][index-1]['style']=name;atomic_text(root/'config/local_discovery.json',json.dumps(data,indent=2)+'\n');return data


def known(db: Any,key: str) -> bool:
    return db.execute('SELECT 1 FROM seen_sources WHERE source_key=? UNION SELECT 1 FROM jobs WHERE source_key=? UNION SELECT 1 FROM ideas WHERE url_key=? LIMIT 1',(key,key,key)).fetchone() is not None


def rank(candidates: list[Candidate],config: Config,db: Any, *, now: datetime | None = None) -> list[Candidate]:
    current=now or datetime.now(timezone.utc);result=[];keys=set()
    for candidate in candidates:
        try:clean,key=normalize_url(candidate.url)
        except GuideForgeError:continue
        meta=candidate.meta;text=(candidate.title+' '+str(meta.get('description',''))).casefold();views=int(meta.get('view_count') or 0)
        try:uploaded=datetime.strptime(str(meta.get('upload_date') or ''),'%Y%m%d').replace(tzinfo=timezone.utc);age=max(0,(current-uploaded).total_seconds()/86400)
        except ValueError:age=None
        if age is not None and age>config.discovery.max_age_days:continue
        if float(meta.get('duration') or 0)>config.download.max_duration_sec or views<config.discovery.min_views:continue
        if not any(word.casefold() in text for word in config.discovery.keywords) or any(word.casefold() in text for word in config.discovery.exclude):continue
        if key in keys or known(db,key):continue
        score=2*math.log10(views+1)+(3 if age is not None and age<=1 else 2 if age is not None and age<=3 else 1 if age is not None and age<=7 else 0)
        if views and meta.get('like_count') is not None and meta['like_count']/views>.03:score+=1
        result.append(Candidate(clean,candidate.title,score,{**meta,'source_key':key}));keys.add(key)
    return sorted(result,key=lambda candidate:candidate.score,reverse=True)[:config.discovery.top_n]


def discover(limit: int | None = None, *, config: Config | None = None,root: Path | None = None,dry_run: bool = False,dropped: list[dict] | None = None) -> list[Candidate]:
    from guideforge.core.jobs import dry_config
    config=(config or get_config()).model_copy(deep=True);config=dry_config(config) if dry_run else config;root=root or repo_root();data=ensure_data(config,root);db=connect(data/'guideforge.db');migrate(db);logger=setup_logging(data)
    try:
        provider=get_provider('discovery',config.providers.discovery,**({'config':config,'root':root,'logger':logger} if config.providers.discovery=='ytdlp' else {}));ranked=rank(provider.find(config.discovery.top_n),config,db);count=limit if limit is not None else config.discovery.top_n
        if count<0:raise GuideForgeError('Discovery limit must be nonnegative')
        if config.discovery.use_llm_pick and ranked and config.llm.provider!='fake':
            try:
                style,_=load_style(root/'style',config.style.active);kwargs={'config':config,'root':root,'quota':Quota(db,config)} if config.llm.provider=='codex_cli' else {};ctx=JobContext('discovery',data,config,style,{'llm':get_provider('llm',config.llm.provider,**kwargs)},db,logger,root=root)
                candidates=[{'id':str(i),'title':candidate.title,'score':candidate.score,'meta':candidate.meta} for i,candidate in enumerate(ranked,1)]
                prompt=render_prompt('discovery_pick',ctx,n=count,candidates=wrap_untrusted('candidates',json.dumps(candidates,ensure_ascii=False)))
                schema={'type':'object','properties':{'picks':{'type':'array','items':{'type':'object','properties':{'id':{'type':'string'},'reason':{'type':'string'}},'required':['id','reason'],'additionalProperties':False}}},'required':['picks'],'additionalProperties':False}
                picked=ctx.complete('discovery_pick',prompt,schema=schema).json['picks'];indices=[]
                for item in picked:
                    index=int(item['id'])-1
                    if index<0 or index>=len(ranked) or index in indices:raise ValueError('Invalid discovery pick')
                    indices.append(index)
                if indices:ranked=[ranked[index] for index in indices]
            except Exception:logger.warning('Discovery model selection unavailable; using score order')
        from guideforge.topics import topic_duplicates
        complete=None
        if config.llm.provider!='fake':
            style,_=load_style(root/'style',config.style.active);kwargs={'config':config,'root':root,'quota':Quota(db,config)} if config.llm.provider=='codex_cli' else {};ctx=JobContext('topic-dedupe',data,config,style,{'llm':get_provider('llm',config.llm.provider,**kwargs)},db,logger,root=root);complete=ctx.complete
        ranked,excluded,warnings=topic_duplicates(ranked,db,complete=complete,root=root)
        if dropped is not None:dropped.extend(excluded)
        for warning in warnings:logger.warning(warning)
        return ranked[:count]
    finally:
        db.close()
        for handler in logger.handlers[:]:logger.removeHandler(handler);handler.close()


def discover_report(limit: int | None = None, *, config: Config | None = None,root: Path | None = None,dry_run: bool = False) -> dict:
    dropped=[];candidates=discover(limit,config=config,root=root,dry_run=dry_run,dropped=dropped)
    return {'candidates':[asdict(item) for item in candidates],'dropped':dropped}
