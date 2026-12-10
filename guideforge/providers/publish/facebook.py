"""Facebook Page Reels; account-dependent integration requires an owner test."""
import os
from guideforge.config import get_config
from pathlib import Path
from typing import Any
from guideforge.providers.base import PostPackage,PublishResult
from guideforge.providers.registry import register
from guideforge.providers.publish.http import request,poll,upload_url
from guideforge.errors import GuideForgeError

@register('publish','facebook')
class FacebookPublisher:
    def __init__(self,**kwargs: Any) -> None:
        self.page=os.environ.get('FACEBOOK_PAGE_ID','');self.token=os.environ.get('FACEBOOK_PAGE_TOKEN','');self.base='https://graph.facebook.com/'+(kwargs.get('config') or get_config()).publish.meta_api_version
    def publish(self,package: PostPackage,video: Path,cover: Path | None,mode: str) -> PublishResult:
        if mode not in {'api_draft','api_public'}:raise GuideForgeError('Facebook supports export, api_draft and api_public')
        if not self.page or not self.token:raise GuideForgeError('Set Facebook Page credentials in .env')
        headers={'Authorization':'Bearer '+self.token};endpoint=f'{self.base}/{self.page}/video_reels'
        start=request('POST',endpoint,headers=headers,data={'upload_phase':'start'});identifier=start['video_id']
        with video.open('rb') as stream:request('POST',upload_url(start['upload_url'],('facebook.com',)),headers={'Authorization':'OAuth '+self.token,'offset':'0','file_size':str(video.stat().st_size)},data=stream)
        poll(lambda:request('GET',f'{self.base}/{identifier}',headers=headers,params={'fields':'status'}),lambda v:v.get('status',{}).get('video_status')=='ready' or v.get('status',{}).get('processing_phase',{}).get('status')=='completed',lambda v:v.get('status',{}).get('video_status') in {'error','upload_failed','expired'} or any(v.get('status',{}).get(phase,{}).get('error') for phase in ('uploading_phase','processing_phase','publishing_phase')))
        request('POST',endpoint,headers=headers,data={'upload_phase':'finish','video_id':identifier,'video_state':'DRAFT' if mode=='api_draft' else 'PUBLISHED','description':package.caption+'\n'+' '.join(package.hashtags)})
        return PublishResult('ok',identifier,'https://www.facebook.com/reel/'+identifier,'Saved as draft' if mode=='api_draft' else 'Published immediately')
