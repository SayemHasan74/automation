"""Local owner-authorized OAuth setup, token refresh and non-secret status."""
import hashlib
import base64
import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlencode,urlparse,parse_qs
from guideforge.config import Config,get_config
from guideforge.paths import ensure_data,repo_root
from guideforge.platform_utils import atomic_text,private_file,open_browser
from guideforge.providers.publish.http import request
from guideforge.errors import GuideForgeError


def token_path(platform: str,config: Config | None = None,root: Path | None = None) -> Path:
    return ensure_data(config or get_config(),root)/'secrets'/f'{platform}_token.json'

def save_token(path: Path,data: dict) -> None:
    atomic_text(path,json.dumps(data,indent=2));private_file(path)

def youtube_credentials(config: Config,root: Path) -> Any:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    path=token_path('youtube',config,root)
    if not path.is_file():raise GuideForgeError('Run python run.py auth youtube first')
    credentials=Credentials.from_authorized_user_file(str(path),['https://www.googleapis.com/auth/youtube.upload'])
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request());save_token(path,json.loads(credentials.to_json()))
    if not credentials.valid:raise GuideForgeError('YouTube authorization expired; run auth youtube')
    return credentials

def auth_youtube(config: Config | None = None,root: Path | None = None) -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow
    config=config or get_config();root=root or repo_root();name=os.environ.get('YOUTUBE_CLIENT_SECRETS_FILE','')
    if not name:raise GuideForgeError('Set YOUTUBE_CLIENT_SECRETS_FILE in .env')
    source=Path(name).expanduser();source=source if source.is_absolute() else root/source
    flow=InstalledAppFlow.from_client_secrets_file(str(source),['https://www.googleapis.com/auth/youtube.upload'])
    original_request=flow.oauth2session.request
    def timed_request(method: str,url: str,**kwargs: Any) -> Any:
        kwargs.setdefault('timeout',60)
        return original_request(method,url,**kwargs)
    flow.oauth2session.request=timed_request
    credentials=flow.run_local_server(port=0,timeout_seconds=300)
    save_token(token_path('youtube',config,root),json.loads(credentials.to_json()))

def tiktok_token(config: Config,root: Path) -> dict:
    path=token_path('tiktok',config,root)
    if not path.exists():raise GuideForgeError('Run python run.py auth tiktok first')
    token=json.loads(path.read_text(encoding='utf-8'))
    if token.get('expires_at',0)<time.time()+60:
        token=request('POST','https://open.tiktokapis.com/v2/oauth/token/',data={'client_key':os.environ.get('TIKTOK_CLIENT_KEY',''),'client_secret':os.environ.get('TIKTOK_CLIENT_SECRET',''),'grant_type':'refresh_token','refresh_token':token['refresh_token']})
        token['expires_at']=time.time()+token['expires_in'];save_token(path,token)
    return token

def auth_tiktok(config: Config | None = None,root: Path | None = None) -> None:
    config=config or get_config();root=root or repo_root();key=os.environ.get('TIKTOK_CLIENT_KEY','');secret=os.environ.get('TIKTOK_CLIENT_SECRET','')
    if not key or not secret:raise GuideForgeError('Set TikTok client key and secret in .env')
    verifier=secrets.token_urlsafe(64);challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('utf-8')).digest()).decode('ascii').rstrip('=');state=secrets.token_urlsafe(24);received={};redirect='http://localhost:8902/'
    class Callback(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            query=parse_qs(urlparse(self.path).query)
            if query.get('state',[''])[0]!=state:self.send_error(400);return
            received.update(query);self.send_response(200);self.end_headers();self.wfile.write(b'Authorization received. Return to GuideForge.')
        def log_message(self,format: str,*args: Any) -> None:pass
    with HTTPServer(('localhost',8902),Callback) as server:
        server.timeout=1;open_browser('https://www.tiktok.com/v2/auth/authorize/?'+urlencode({'client_key':key,'scope':'video.upload','response_type':'code','redirect_uri':redirect,'state':state,'code_challenge':challenge,'code_challenge_method':'S256'}));deadline=time.monotonic()+300
        while not received and time.monotonic()<deadline:server.handle_request()
    if 'code' not in received:raise GuideForgeError('TikTok authorization did not complete')
    token=request('POST','https://open.tiktokapis.com/v2/oauth/token/',data={'client_key':key,'client_secret':secret,'grant_type':'authorization_code','code':received['code'][0],'redirect_uri':redirect,'code_verifier':verifier});token['expires_at']=time.time()+token['expires_in'];save_token(token_path('tiktok',config,root),token)

def refresh_access_token(config: Config | None = None,root: Path | None = None) -> dict:
    from dotenv import set_key
    root=root or repo_root();token=os.environ.get('INSTAGRAM_ACCESS_TOKEN','')
    if not token:raise GuideForgeError('Set INSTAGRAM_ACCESS_TOKEN in .env')
    refreshed=request('GET','https://graph.instagram.com/refresh_access_token',params={'grant_type':'ig_refresh_token','access_token':token});set_key(str(root/'.env'),'INSTAGRAM_ACCESS_TOKEN',refreshed['access_token'],encoding='utf-8');os.environ['INSTAGRAM_ACCESS_TOKEN']=refreshed['access_token']
    return {'refreshed':True,'expires_in':refreshed.get('expires_in')}

def auth_status(config: Config | None = None,root: Path | None = None) -> dict[str,str]:
    config=config or get_config();root=root or repo_root();result={}
    for platform,keys in {'youtube':['YOUTUBE_CLIENT_SECRETS_FILE'],'facebook':['FACEBOOK_PAGE_ID','FACEBOOK_PAGE_TOKEN'],'instagram':['INSTAGRAM_USER_ID','INSTAGRAM_ACCESS_TOKEN'],'tiktok':['TIKTOK_CLIENT_KEY','TIKTOK_CLIENT_SECRET']}.items():
        configured=all(os.environ.get(key) for key in keys);result[platform]='configured' if configured else 'not configured'
        if platform in {'youtube','tiktok'} and token_path(platform,config,root).exists():
            try:
                credentials=youtube_credentials(config,root) if platform=='youtube' else tiktok_token(config,root);result[platform]='token valid'
            except Exception:result[platform]='token needs authorization'
    if os.environ.get('INSTAGRAM_ACCESS_TOKEN'):
        try:
            info=request('GET','https://graph.instagram.com/debug_access_token',params={'input_token':os.environ['INSTAGRAM_ACCESS_TOKEN']},headers={'Authorization':'Bearer '+os.environ['INSTAGRAM_ACCESS_TOKEN']}).get('data',{})
            expires=info.get('expires_at',0);result['instagram']='token valid' if info.get('is_valid') else 'token needs authorization'
            if expires and expires-time.time()<10*86400:result['instagram']+='; expires within 10 days: run auth instagram-refresh'
        except GuideForgeError:result['instagram']+='; expiry could not be checked'
    return result
