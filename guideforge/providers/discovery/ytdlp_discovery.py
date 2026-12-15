"""Flat source extraction; failures stay isolated to one editable source."""
import logging
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.discovery import sources
from guideforge.providers.base import Candidate
from guideforge.providers.registry import register
from guideforge.paths import repo_root

@register('discovery','ytdlp')
class YtdlpDiscovery:
    def __init__(self,*,config: Config | None = None,root: Path | None = None,logger: logging.Logger | None = None) -> None:self.config=config or get_config();self.root=root or repo_root();self.logger=logger or logging.getLogger('guideforge.discovery')
    def find(self,limit: int) -> list[Candidate]:
        import yt_dlp
        cfg=self.config;listing=sources(self.root);result=[]
        options={'quiet':True,'no_warnings':True,'extract_flat':True,'skip_download':True,'playlistend':cfg.discovery.per_source_limit,'socket_timeout':cfg.download.socket_timeout_sec,'retries':cfg.download.retries}
        if cfg.download.cookies_file:options['cookiefile']=str(self.root/Path(cfg.download.cookies_file).expanduser())
        elif cfg.download.cookies_from_browser:options['cookiesfrombrowser']=(cfg.download.cookies_from_browser,)
        for item in [*listing['profiles'],*[{'url':f"ytsearchdate{cfg.discovery.per_source_limit}:{query['query']}",'style':query['style']} for query in listing['searches']]]:
            source=item['url']
            try:
                with yt_dlp.YoutubeDL(options) as downloader:info=downloader.extract_info(source,download=False)
                for entry in (info or {}).get('entries',[]) or []:
                    if not entry:continue
                    url=entry.get('webpage_url') or entry.get('url')
                    if not url:continue
                    if not url.startswith(('http://','https://')):url='https://www.youtube.com/watch?v='+url
                    meta={key:entry.get(key) for key in ('uploader','view_count','like_count','duration','upload_date','description')};meta['source']=source;meta['source_style']=item.get('style','auto')
                    result.append(Candidate(url,entry.get('title') or '',0,meta))
            except Exception:self.logger.warning('One discovery source failed; continuing with the others')
        return result
