"""TikTok inbox uploads only: the owner finishes publishing in the TikTok app."""
from pathlib import Path
from typing import Any
from guideforge.config import Config,get_config
from guideforge.paths import repo_root
from guideforge.auth import tiktok_token
from guideforge.providers.base import PostPackage,PublishResult
from guideforge.providers.registry import register
from guideforge.providers.publish.http import request,upload_url
from guideforge.errors import GuideForgeError


def chunks(size: int) -> tuple[int,int]:
    # TikTok permits 5–64 MB chunks and a final merged remainder up to 128 MB.
    if size<=0:raise GuideForgeError('Video file is empty')
    chunk=min(size,32*1024*1024);return chunk,max(1,size//chunk)

@register('publish','tiktok')
class TikTokPublisher:
    def __init__(self,*,config: Config | None = None,root: Path | None = None,**kwargs: Any) -> None:self.config=config or get_config();self.root=root or repo_root()
    def publish(self,package: PostPackage,video: Path,cover: Path | None,mode: str) -> PublishResult:
        if mode!='api_draft':raise GuideForgeError('TikTok supports export and api_draft only')
        token=tiktok_token(self.config,self.root)['access_token'];headers={'Authorization':'Bearer '+token};size=video.stat().st_size;chunk,count=chunks(size)
        result=request('POST','https://open.tiktokapis.com/v2/post/publish/inbox/video/init/',headers=headers,json={'source_info':{'source':'FILE_UPLOAD','video_size':size,'chunk_size':chunk,'total_chunk_count':count}})['data']
        uri=upload_url(result['upload_url'],('tiktokapis.com',));offset=0
        with video.open('rb') as stream:
            for index in range(count):
                data=stream.read(size-offset if index==count-1 else chunk);end=offset+len(data)-1
                request('PUT',uri,headers={'Content-Type':'video/mp4','Content-Length':str(len(data)),'Content-Range':f'bytes {offset}-{end}/{size}'},data=data);offset=end+1
        return PublishResult('ok',result['publish_id'],'','Draft sent to TikTok inbox. Open TikTok to edit and post; nothing was published automatically.')
