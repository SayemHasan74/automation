"""Instagram professional Reels: explicit immediate-public approval required."""
import os
from guideforge.config import get_config
from pathlib import Path
from typing import Any
from guideforge.providers.base import PostPackage,PublishResult
from guideforge.providers.registry import register
from guideforge.providers.publish.http import request,poll,upload_url
from guideforge.errors import GuideForgeError

@register('publish','instagram')
class InstagramPublisher:
    def __init__(self,**kwargs: Any) -> None:
        self.user=os.environ.get('INSTAGRAM_USER_ID','');self.token=os.environ.get('INSTAGRAM_ACCESS_TOKEN','');self.base='https://graph.instagram.com/'+(kwargs.get('config') or get_config()).publish.meta_api_version
    def publish(self,package: PostPackage,video: Path,cover: Path | None,mode: str) -> PublishResult:
        if mode!='api_public':raise GuideForgeError('Instagram supports export and api_public only; API publishing is immediate')
        if not self.user or not self.token:raise GuideForgeError('Set Instagram professional-account credentials in .env')
        headers={'Authorization':'Bearer '+self.token}
        created=request('POST',f'{self.base}/{self.user}/media',headers=headers,data={'media_type':'REELS','upload_type':'resumable','caption':package.caption+'\n'+' '.join(package.hashtags),'share_to_feed':'true'})
        identifier=created['id'];uri=created.get('uri') or created.get('upload_uri')
        if not uri:raise GuideForgeError('Instagram did not offer a resumable upload URI for this login; use export and see docs/PUBLISHING.md')
        with video.open('rb') as stream:request('POST',upload_url(uri,('facebook.com','instagram.com')),headers={'Authorization':'OAuth '+self.token,'offset':'0','file_size':str(video.stat().st_size)},data=stream)
        poll(lambda:request('GET',f'{self.base}/{identifier}',headers=headers,params={'fields':'status_code'}),lambda v:v.get('status_code')=='FINISHED',lambda v:v.get('status_code') in {'ERROR','EXPIRED'})
        published=request('POST',f'{self.base}/{self.user}/media_publish',headers=headers,data={'creation_id':identifier})
        return PublishResult('ok',published['id'],'','Published immediately; open Instagram to view the Reel')
