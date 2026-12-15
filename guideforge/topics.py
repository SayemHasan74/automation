"""Known-channel titles and conservative topic-level duplicate filtering."""
import json
import logging
import re
from pathlib import Path
from typing import Any,Callable
from guideforge.config import Config,get_config
from guideforge.db.connection import connect,migrate
from guideforge.db.repo import now
from guideforge.paths import ensure_data,repo_root
from guideforge.providers.base import Candidate
from guideforge.prompts import wrap_untrusted


def tokens(title: str,stop_words: list[str] | None = None) -> set[str]:
    ignored=set(stop_words or 'a an the and or to for of in on with how you your my this that is are it'.split())
    return set(re.findall(r'[a-z0-9]+',title.casefold()))-ignored


def jaccard(left: str,right: str) -> float:
    a,b=tokens(left),tokens(right)
    return len(a&b)/len(a|b) if a|b else 0.0


def record_topic(db: Any,title: str,source: str,url: str = '') -> None:
    title=' '.join(title.split())
    if title:
        with db:db.execute('INSERT OR IGNORE INTO known_topics(title,source,url,added_at) VALUES (?,?,?,?)',(title,source,url,now()))


def topic_duplicates(candidates: list[Candidate],db: Any, *, complete: Callable | None = None,root: Path | None = None) -> tuple[list[Candidate],list[dict],list[str]]:
    all_known=[row['title'] for row in db.execute('SELECT title FROM known_topics ORDER BY added_at DESC')];known=all_known[:200];remaining=[];dropped=[];warnings=[]
    for candidate in candidates:
        match=next((title for title in all_known if jaccard(candidate.title,title)>=.6),None)
        if match:dropped.append({'title':candidate.title,'url':candidate.url,'reason':'Topic duplicate (word overlap ≥ 0.6): '+match})
        else:remaining.append(candidate)
    if complete and remaining and known:
        template=((root or repo_root())/'prompts/topic_dedupe.md').read_text(encoding='utf-8');requested=set()
        schema={'type':'object','properties':{'duplicates':{'type':'array','items':{'type':'object','properties':{'id':{'type':'string'},'matches_title':{'type':'string'}},'required':['id','matches_title'],'additionalProperties':False}}},'required':['duplicates'],'additionalProperties':False}
        for start in range(0,len(remaining),40):
            chunk=remaining[start:start+40];ids={str(start+i+1):item for i,item in enumerate(chunk)}
            prompt=template.replace('{{candidates}}',wrap_untrusted('candidate titles',json.dumps([{'id':key,'title':item.title} for key,item in ids.items()],ensure_ascii=False))).replace('{{known_titles}}',wrap_untrusted('known titles',json.dumps(known,ensure_ascii=False)))
            try:
                for item in complete('topic_dedupe',prompt,schema=schema).json['duplicates']:
                    if item['id'] in ids:requested.add(item['id'])
            except Exception:warnings.append('Topic comparison unavailable; skipped the model duplicate pass')
        limit=int(len(remaining)*.7)
        if len(requested)>limit:warnings.append('Model would drop more than 70 percent; kept the highest-scored candidates')
        # Reject lowest-ranked proposed duplicates first, preserving the best scored candidates.
        drop_ids=set(sorted(requested,key=lambda key:remaining[int(key)-1].score)[:limit]);kept=[]
        for index,candidate in enumerate(remaining,1):
            if str(index) in drop_ids:dropped.append({'title':candidate.title,'url':candidate.url,'reason':'Topic duplicate suggested by the model'})
            else:kept.append(candidate)
        remaining=kept
    return remaining,dropped,warnings


def sync_my_channels(*,config: Config | None = None,root: Path | None = None,extractor: Callable | None = None) -> dict:
    config=config or get_config();root=root or repo_root();from guideforge.discovery import sources
    db=connect(ensure_data(config,root)/'guideforge.db');migrate(db);count=0;warnings=[]
    def fetch(url: str) -> dict:
        import yt_dlp
        options={'quiet':True,'no_warnings':True,'extract_flat':True,'skip_download':True,'playlistend':300,'socket_timeout':config.download.socket_timeout_sec}
        if config.download.cookies_file:options['cookiefile']=str(root/Path(config.download.cookies_file).expanduser())
        elif config.download.cookies_from_browser:options['cookiesfrombrowser']=(config.download.cookies_from_browser,)
        with yt_dlp.YoutubeDL(options) as ydl:return ydl.extract_info(url,download=False)
    try:
        for source in sources(root).get('my_channels',[]):
            try:
                data=(extractor or fetch)(source)
                for entry in list((data or {}).get('entries',[]) or [])[:300]:
                    if entry and entry.get('title'):record_topic(db,entry['title'],source,entry.get('webpage_url') or entry.get('url') or '');count+=1
            except Exception:warnings.append('One owner channel could not be synced')
        return {'titles_read':count,'warnings':warnings}
    finally:db.close()
