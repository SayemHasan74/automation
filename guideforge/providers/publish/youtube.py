"""Scoped, resumable YouTube uploads with real returned privacy reporting."""
from pathlib import Path
from typing import Any,Callable
from guideforge.config import Config,get_config
from guideforge.paths import repo_root
from guideforge.auth import youtube_credentials
from guideforge.providers.base import PostPackage,PublishResult
from guideforge.providers.registry import register
from guideforge.errors import GuideForgeError


class RequestsHttp:
    """Google SDK's httplib2-shaped boundary, transported with bounded requests."""
    def __init__(self,credentials: Any) -> None:
        from google.auth.transport.requests import AuthorizedSession
        self.session=AuthorizedSession(credentials)
    def request(self,uri: str,method: str = 'GET',body: Any = None,headers: dict | None = None,**kwargs: Any) -> tuple:
        import httplib2
        import requests
        import time
        payload=body.read() if hasattr(body,'read') else body
        for attempt in range(3):
            try:
                response=self.session.request(method,uri,data=payload,headers=headers,timeout=60)
                return httplib2.Response({'status':str(response.status_code),**response.headers}),response.content
            except (requests.Timeout,requests.ConnectionError):
                if attempt==2:raise GuideForgeError('YouTube network request timed out; inspect upload status before retrying') from None
                time.sleep(2**attempt)
        raise GuideForgeError('YouTube request did not complete')

@register('publish','youtube')
class YouTubePublisher:
    def __init__(self,*,config: Config | None = None,root: Path | None = None,progress: Callable[[str],None] | None = None,service: Any = None) -> None:
        self.config=config or get_config();self.root=root or repo_root();self.progress=progress or (lambda text:None);self.service=service
    def publish(self,package: PostPackage,video: Path,cover: Path | None,mode: str) -> PublishResult:
        if mode not in {'api_private','api_public'}:raise GuideForgeError('YouTube supports export, api_private and api_public')
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        if self.service is None:
            self.service=build('youtube','v3',http=RequestsHttp(youtube_credentials(self.config,self.root)),cache_discovery=False)
        privacy='private' if mode=='api_private' else 'public';cfg=self.config.publish.youtube
        body={'snippet':{'title':package.title,'description':package.description+'\n'+' '.join(package.hashtags),'tags':package.keywords,'categoryId':cfg.category_id,'defaultLanguage':package.language},'status':{'privacyStatus':privacy,'selfDeclaredMadeForKids':False,'containsSyntheticMedia':cfg.contains_synthetic_media}}
        upload=self.service.videos().insert(part='snippet,status',body=body,notifySubscribers=cfg.notify_subscribers,media_body=MediaFileUpload(str(video),mimetype='video/mp4',chunksize=8*1024*1024,resumable=True));response=None
        while response is None:
            status,response=upload.next_chunk(num_retries=2)
            if status:self.progress(f'YouTube upload: {status.progress():.0%}')
        actual=response.get('status',{}).get('privacyStatus')
        if actual is None:
            # upload-only scope can omit a follow-up read; never claim public without evidence.
            actual='unknown'
        notes=f'Uploaded as {actual.upper()}'
        if actual=='private' and privacy=='public':notes+='; Google can force private for unaudited projects. Publish it in YouTube Studio.'
        if cover:
            try:self.service.thumbnails().set(videoId=response['id'],media_body=MediaFileUpload(str(cover))).execute(num_retries=2)
            except Exception:notes+='; cover upload unavailable; set the cover in YouTube Studio.'
        return PublishResult('ok',response['id'],'https://youtu.be/'+response['id'],notes)
