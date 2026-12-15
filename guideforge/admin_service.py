"""Shared management operations for the dashboard and CLI; no rendering UI logic."""
import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
from datetime import datetime,timedelta,timezone
from pathlib import Path
from typing import Any
from uuid import uuid4
from filelock import FileLock
from guideforge.config import Config,merge,redact
from guideforge.db.repo import now
from guideforge.platform_utils import atomic_text,private_file
from guideforge.server.security import ServiceError,safe_path,loopback

SECRET_KEYS=('TELEGRAM_BOT_TOKEN','TELEGRAM_ALLOWED_USER_ID','YOUTUBE_CLIENT_SECRETS_FILE','FACEBOOK_PAGE_ID','FACEBOOK_PAGE_TOKEN','INSTAGRAM_USER_ID','INSTAGRAM_ACCESS_TOKEN','TIKTOK_CLIENT_KEY','TIKTOK_CLIENT_SECRET')

class AdminService:
    def __init__(self,service: Any) -> None:
        self.s=service
        self.started=time.monotonic()
        self.flows: dict[str,dict] = {}
        self.lock=threading.RLock()
        self.revealed=''
        self.telegram_check: tuple[str,float,str] | None = None

    def call(self,action: str,body: dict,peer: str) -> Any:
        methods={'history':self.history,'restore':self.restore,'prompts':self.prompts,'preview':self.preview,'refs':self.refs,'topics':self.topics,'discover-last':self.discover_last,'limits':self.limits,'secrets':self.secrets,'auth':self.auth,'access':self.access,'token':self.token,'restart':self.restart,'backups':self.backups,'usage':self.usage,'disk':self.disk,'reset':self.reset,'music':self.music,'sfx':self.sfx,'health':self.health}
        if action not in methods:raise ServiceError('action','That management action is not available.',404)
        return methods[action](body,peer)

    def local(self,peer: str) -> None:
        if not loopback(peer):raise ServiceError('local_only','Do this on the PC running GuideForge. This action cannot be performed from another device.',403)

    def idle(self) -> None:
        if self.s.runner.current or self.s.runner.busy:raise ServiceError('busy','Wait for the current video to finish.',409)
        db=self.s.db()
        try:busy=db.execute("SELECT 1 FROM jobs WHERE status IN ('running','publishing') LIMIT 1").fetchone()
        finally:db.close()
        if busy:raise ServiceError('busy','Wait for the current video to finish.',409)

    def trash(self,path: Path) -> str:
        target=self.s.data/'trash'/(datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:6])/path.name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.move(str(path),str(target))
        return str(target)

    def file(self,body: dict) -> Path:
        if body.get('kind')=='prompt':return safe_path(self.s.root/'prompts',body['name'] if body['name'].endswith('.md') else body['name']+'.md')
        from guideforge.styles import profile_folder
        if body['file'] not in {'style_guide.md','visual.json','voice.json','topic.json','pronunciation.json','feedback_rules.md'}:raise ServiceError('style_file','Choose an editable style file.')
        return safe_path(profile_folder(self.s.root/'style',body['name']),body['file'])

    def history(self,body: dict,peer: str) -> Any:
        path=self.file(body);folder=path.parent/'.history'
        if body.get('version'):
            old=safe_path(folder,body['version'])
            if not old.name.startswith(path.name+'.'):raise ServiceError('history','Choose a saved version of this file.')
            return {'content':old.read_text(encoding='utf-8')}
        return [{'version':p.name,'time':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat(),'size':p.stat().st_size} for p in sorted(folder.glob(path.name+'.*'),reverse=True) if p.is_file()]

    def restore(self,body: dict,peer: str) -> dict:
        content=self.history(body,peer)['content']
        return self.s.edit_file(body.get('kind','style'),body['name'],body.get('file',''),content)

    def prompts(self,body: dict,peer: str) -> list[dict]:
        contract=json.loads((self.s.root/'config/prompt_variables.json').read_text(encoding='utf-8'))
        return [{'name':p.name,'description':next((line.lstrip('# ') for line in p.read_text(encoding='utf-8').splitlines() if line.strip()),p.stem),'variables':contract.get(p.name,[]),'modified':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat()} for p in sorted((self.s.root/'prompts').glob('*.md'))]

    def refs(self,body: dict,peer: str) -> dict:
        from guideforge.styles import profile_folder
        from guideforge.owner_media import validate_image
        folder=profile_folder(self.s.root/'style',body['name'])/'refs';folder.mkdir(exist_ok=True)
        with FileLock(str(folder.parent/'.refs.lock'),timeout=5):
            current=sorted(p for p in folder.iterdir() if p.suffix.lower() in {'.jpg','.jpeg','.png','.webp'} and p.is_file())
            if body.get('remove'):
                selected=safe_path(folder,body['remove']);self.trash(selected)
            elif 'order' in body:
                order=body['order']
                if sorted(order)!=sorted(p.name for p in current):raise ServiceError('refs','Choose each reference image exactly once.')
                temporary=folder/('.reorder-'+uuid4().hex);temporary.mkdir()
                moved=[]
                try:
                    for index,name in enumerate(order):
                        source=safe_path(folder,name);target=temporary/(f'{index+1:03}'+source.suffix.lower());shutil.copyfile(source,target);moved.append(target)
                    for p in current:self.trash(p)
                    for p in moved:shutil.move(str(p),str(folder/p.name))
                finally:shutil.rmtree(temporary,ignore_errors=True)
            else:
                ids=body.get('upload_ids') or [body['upload_id']]
                if len(current)+len(ids)>12:raise ServiceError('refs','A profile can have at most 12 reference images.')
                for identity in ids:
                    path=self.s.upload_path(identity,'image');validate_image(path,self.s.config)
                    if path.suffix.lower() not in {'.png','.jpg','.jpeg','.webp'}:raise ServiceError('refs','Choose JPG, PNG or WebP.')
                    shutil.copyfile(path,folder/(f'{len(list(folder.iterdir()))+1:03}-'+uuid4().hex[:6]+path.suffix.lower()))
        return self.s.styles(body['name'])

    def preview(self,body: dict,peer: str) -> dict:
        from guideforge.render import renderer_available,render_still
        from guideforge.motion_demo import build_demo
        from guideforge.core.hashing import load_style
        from guideforge.fonts import resolve_font,missing_glyphs
        if not renderer_available(self.s.root):raise ServiceError('renderer','Install Node and the Remotion dependencies with the setup script to preview this look.',503)
        self.idle();folder=self.s.data/'previews'/uuid4().hex;folder.mkdir(parents=True)
        cfg=self.s.config.model_copy(deep=True);cfg.style.active=body.get('name') or cfg.style.active
        self.s.event(None,'style_preview',message='Rendering one preview image...')
        manifest=build_demo(folder,cfg,self.s.root,1)
        manifest['scenes']=manifest['scenes'][:1];scene=manifest['scenes'][0]
        length=cfg.video.fps;scene.update(start_f=0,end_f=length,in_overlap_f=0,out_overlap_f=0)
        manifest['duration_frames']=length;manifest['words']=[w for w in manifest['words'] if w['scene_id']==scene['id'] and w['end_f']<=length];scene['words']=manifest['words']
        visual=load_style(self.s.root/'style',cfg.style.active)[0]['visual.json']
        scene['camera'].update(visual.get('camera',{}))
        scene['camera']['move']=visual.get('camera',{}).get('default_move',scene['camera']['move'])
        missing=[]
        for role in ('heading','body'):
            font=body.get(role)
            if font:
                path=resolve_font(role,{'fonts':{role:font}},root=self.s.root);shutil.copyfile(path,folder/'public/fonts'/path.name);manifest['fonts'][role]='fonts/'+path.name
            else:path=resolve_font(role,visual,root=self.s.root)
            missing.extend(missing_glyphs(path,body.get('text') or 'Best supercar under $2M 0123456789 @'))
        if body.get('glyphs'):manifest['glyph_test']=True
        if body.get('text') and scene['text_stack']:scene['text_stack'][0]['text']=body['text']
        file=folder/'render_manifest.json';atomic_text(file,json.dumps(manifest,ensure_ascii=False));output=folder/'preview.png'
        render_still(file,folder/'public',output,max(0,length//2),.5,config=cfg,root=self.s.root)
        self.s.event(None,'style_preview',level='success',message='Preview ready.')
        return {'url':'/api/previews/'+folder.name+'/preview.png','missing_glyphs':sorted(set(missing))}

    def topics(self,body: dict,peer: str) -> Any:
        db=self.s.db()
        try:
            if body.get('count'):
                channels=self.s.source_action('mychannels');sync={row['key'][11:]:row['value'] for row in db.execute("SELECT key,value FROM kv WHERE key LIKE 'topic-sync:%'")}
                return {'count':db.execute('SELECT COUNT(*) FROM known_topics').fetchone()[0],'channels':[{'url':row['url'],'count':db.execute('SELECT COUNT(*) FROM known_topics WHERE source=?',(row['url'],)).fetchone()[0],'last_sync':sync.get(row['url'])} for row in channels]}
            return [dict(r) for r in db.execute('SELECT * FROM known_topics WHERE title LIKE ? ORDER BY added_at DESC LIMIT 200',('%'+body.get('q','')+'%',))]
        finally:db.close()

    def discover_last(self,body: dict,peer: str) -> dict:
        db=self.s.db()
        try:
            row=db.execute("SELECT value FROM kv WHERE key='discover:last'").fetchone();return json.loads(row[0]) if row else {'candidates':[],'dropped':[]}
        finally:db.close()

    def limits(self,body: dict,peer: str) -> dict:
        from guideforge.config import get_platform_specs,PlatformSpec
        defaults=json.loads((self.s.root/'config/platforms.json').read_text(encoding='utf-8'));name=body['name']
        if name not in defaults:raise ServiceError('platform','Choose an existing platform.')
        file=self.s.root/'config/local_platforms.json'
        with FileLock(str(file)+'.lock',timeout=5):
            local=json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}
            if body.get('reset'):local.pop(name,None)
            else:
                changes=body.get('values',{})
                if any(key in {'enabled','notes'} or key not in defaults[name] or type(value) is not int or value<1 for key,value in changes.items()):raise ServiceError('platform_limits','Limits must be positive whole numbers from the platform’s listed fields.')
                PlatformSpec.model_validate(merge(defaults[name],changes));local[name]=merge(local.get(name,{}),changes)
            atomic_text(file,json.dumps(local,indent=2)+'\n')
        return get_platform_specs(self.s.root)[name]

    def write_env(self,key: str,value: str | None) -> None:
        if value is not None and (not isinstance(value,str) or '\n' in value or '\r' in value or '\x00' in value):raise ServiceError('secret','Use one line for this value.')
        file=self.s.root/'.env'
        with FileLock(str(file)+'.lock',timeout=5):
            lines=file.read_text(encoding='utf-8').splitlines() if file.exists() else []
            pattern=re.compile(r'^\s*(?:export\s+)?'+re.escape(key)+r'\s*=')
            lines=[line for line in lines if not pattern.match(line)]
            if value is not None:lines.append(key+'='+"'"+value.replace('\\','\\\\').replace("'","\\'")+"'")
            atomic_text(file,'\n'.join(lines)+'\n');private_file(file)
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value

    def secrets(self,body: dict,peer: str) -> dict:
        self.local(peer)
        if 'key' in body:
            if body['key'] not in SECRET_KEYS:raise ServiceError('secret_key','That secret is not editable here.')
            self.write_env(body['key'],None if body.get('delete') else body.get('value',''))
        return {key:'set' if os.environ.get(key) else 'not set' for key in SECRET_KEYS}

    def auth(self,body: dict,peer: str) -> Any:
        from guideforge.auth import token_path
        platform=body.get('platform');action=body.get('action','status')
        if platform not in {'youtube','facebook','instagram','tiktok'}:raise ServiceError('platform','Choose a supported platform.')
        if action!='status':self.local(peer)
        if action=='disconnect':
            if body.get('confirm') is not True:raise ServiceError('confirm','Confirm disconnecting this account.')
            file=token_path(platform,self.s.config,self.s.root)
            if file.exists():self.trash(file)
            return {'status':'not configured'}
        if action=='start':
            if platform not in {'youtube','tiktok'}:raise ServiceError('auth','Use the token fields for this platform.')
            with self.lock:
                if self.flows.get(platform,{}).get('status')=='waiting for sign-in':return dict(self.flows[platform])
                flow={'flow_id':uuid4().hex,'status':'waiting for sign-in','last_error':None};self.flows[platform]=flow
            def connect() -> None:
                try:
                    from guideforge.auth import auth_youtube,auth_tiktok
                    (auth_youtube if platform=='youtube' else auth_tiktok)(config=self.s.config,root=self.s.root)
                    with self.lock:flow['status']='connected'
                except Exception:
                    with self.lock:flow.update(status='configured',last_error='Sign-in did not finish. Check the credentials and try Connect again.')
            threading.Thread(target=connect,daemon=True,name='GuideForge-account-signin').start()
            return dict(flow)
        keys={'youtube':['YOUTUBE_CLIENT_SECRETS_FILE'],'tiktok':['TIKTOK_CLIENT_KEY','TIKTOK_CLIENT_SECRET'],'facebook':['FACEBOOK_PAGE_ID','FACEBOOK_PAGE_TOKEN'],'instagram':['INSTAGRAM_USER_ID','INSTAGRAM_ACCESS_TOKEN']}[platform]
        result={'status':'configured' if all(os.environ.get(k) for k in keys) else 'not configured','last_error':None,'expiry':None}
        file=token_path(platform,self.s.config,self.s.root)
        if file.is_file():
            try:
                data=json.loads(file.read_text(encoding='utf-8'));expiry=data.get('expires_at') or data.get('expiry')
                expires=datetime.fromtimestamp(expiry,timezone.utc) if isinstance(expiry,(int,float)) else datetime.fromisoformat(expiry.replace('Z','+00:00')) if expiry else None
                result.update(status='expired' if expires and expires<datetime.now(timezone.utc) else 'connected',expiry=expires.isoformat() if expires else None)
            except (ValueError,OSError):result.update(status='expired',last_error='Saved sign-in could not be read. Connect again.')
        with self.lock:
            flow=self.flows.get(platform)
            if flow and (flow.get('status')=='waiting for sign-in' or flow.get('last_error')):result.update(flow)
        return result

    def access(self,body: dict,peer: str) -> dict:
        self.local(peer)
        if 'remote' in body:
            if type(body['remote']) is not bool:raise ServiceError('access','Choose on or off.')
            if body['remote'] and not os.environ.get('DASHBOARD_TOKEN'):self.write_env('DASHBOARD_TOKEN',secrets.token_urlsafe(32))
            self.s.settings({'dashboard':{'host':'0.0.0.0' if body['remote'] else '127.0.0.1'}})
            if getattr(self.s,'auth_sessions',None):self.s.auth_sessions.replace_token(os.environ.get('DASHBOARD_TOKEN',''))
        from guideforge.platform_utils import network_addresses
        return {'addresses':network_addresses(self.s.config.dashboard.port),'remote':not loopback(self.s.config.dashboard.host),'token_exists':bool(os.environ.get('DASHBOARD_TOKEN')),'restart_required':self.s.config.dashboard.host!=getattr(self.s,'bound_host',self.s.config.dashboard.host)}

    def token(self,body: dict,peer: str) -> dict:
        self.local(peer)
        with self.lock:
            if body.get('rotate'):
                self.write_env('DASHBOARD_TOKEN',secrets.token_urlsafe(32));self.revealed=''
                if getattr(self.s,'auth_sessions',None):self.s.auth_sessions.replace_token(os.environ['DASHBOARD_TOKEN'])
                return {'rotated':True}
            token=os.environ.get('DASHBOARD_TOKEN','');fingerprint=hashlib.sha256(token.encode('utf-8')).hexdigest()
            if not token:raise ServiceError('token','Enable network access to create a dashboard token.')
            if self.revealed==fingerprint:raise ServiceError('token','This token has already been shown. Rotate it to show a new one.',409)
            self.revealed=fingerprint;return {'token':token}

    def restart(self,body: dict,peer: str) -> dict:
        self.local(peer);self.idle()
        def restart() -> None:
            from guideforge.platform_utils import restart_self
            time.sleep(.5);restart_self(self.s.root,mode='serve',dry_run=self.s.dry_run)
        threading.Thread(target=restart,daemon=True,name='GuideForge-restart').start()
        return {'restarting':True}

    def backups(self,body: dict,peer: str) -> list[dict]:
        from guideforge.cleanup import path_size
        folder=self.s.data/'backups';folder.mkdir(exist_ok=True)
        return [{'name':p.name,'date':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat(),'size':path_size(p)} for p in sorted(folder.iterdir(),reverse=True) if p.is_dir()]

    def usage(self,body: dict,peer: str) -> dict:
        from zoneinfo import ZoneInfo
        days=max(1,min(90,int(body.get('days',14))));today=datetime.now(ZoneInfo(self.s.config.app.timezone)).date();db=self.s.db()
        try:values={(r['day'],r['kind']):r['count'] for r in db.execute('SELECT * FROM usage WHERE day>=?',((today-timedelta(days=days-1)).isoformat(),))}
        finally:db.close()
        kinds={'video':self.s.config.limits.max_videos_per_day,'llm_call':self.s.config.limits.max_llm_calls_per_day,'image_call':self.s.config.limits.max_images_per_day,'upload':self.s.config.limits.max_uploads_per_day}
        return {'limits':kinds,'days':[{'day':(today-timedelta(days=i)).isoformat(),**{kind:values.get(((today-timedelta(days=i)).isoformat(),kind),0) for kind in kinds}} for i in reversed(range(days))]}

    def disk(self,body: dict,peer: str) -> dict:
        usage=shutil.disk_usage(self.s.data);return {'free':usage.free,'total':usage.total,'used':usage.used}

    def reset(self,body: dict,peer: str) -> dict:
        path=body['path'].split('.');file=self.s.root/'config/local.json'
        local=json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {};target=local
        for key in path[:-1]:target=target.get(key,{})
        target.pop(path[-1],None);atomic_text(file,json.dumps(local,indent=2)+'\n')
        from guideforge.config import load_config
        previous_data=self.s.config.app.data_dir
        self.s.config=load_config(self.s.root);self.s.config.app.data_dir=previous_data;self.s.runner.config=self.s.config;self.s.scheduler.config=self.s.config
        return self.s.config_schema()

    def music(self,body: dict,peer: str) -> Any:
        from guideforge.music import analyze_tracks,set_music_mood
        if body.get('action')=='mood':return set_music_mood(body['name'],body['mood'],root=self.s.root)
        if body.get('name'):safe_path(self.s.root/'assets/music',body['name'])
        return analyze_tracks(body.get('name'),root=self.s.root)

    def sfx(self,body: dict,peer: str) -> dict:
        slot=body['slot']
        if slot not in {'whoosh','hit','ding','riser'}:raise ServiceError('sfx','Choose whoosh, hit, ding or riser.')
        source=self.s.upload_path(body['upload_id'],'audio')
        from guideforge.assets import add_sfx
        target=self.s.root/'assets/sfx'/(slot+source.suffix.lower())
        if target.exists():self.trash(target)
        result=add_sfx(source,slot,root=self.s.root,force=False)
        return {'file':result.name}

    def health(self,body: dict,peer: str) -> list[dict]:
        from guideforge.health import health
        from guideforge.render import renderer_available
        from guideforge.fonts import resolve_font,missing_glyphs
        rows=health(self.s.config,self.s.root)
        assets=self.s.assets()
        token=os.environ.get('TELEGRAM_BOT_TOKEN','')
        detail='Token is not set'
        if token:
            fingerprint=hashlib.sha256(token.encode('utf-8')).hexdigest()
            if self.s.dry_run:detail='Token is set; reachability is skipped in test mode'
            elif self.telegram_check and self.telegram_check[0]==fingerprint and time.monotonic()-self.telegram_check[1]<300:detail=self.telegram_check[2]
            else:
                try:
                    import requests
                    response=requests.get('https://api.telegram.org/bot'+token+'/getMe',timeout=5)
                    detail='Token is set and Telegram is reachable' if response.ok and response.json().get('ok') else 'Telegram did not accept the token'
                except Exception:detail='Token is set; Telegram could not be reached'
                self.telegram_check=(fingerprint,time.monotonic(),detail)
        rows.append({'name':'Telegram connection','status':'ok' if 'is reachable' in detail else 'warn','detail':detail,'fix_hint':'Save a valid Telegram token in Settings, or check this PC’s connection.','action':'open-settings-telegram'})
        from guideforge.operations import git_status
        git=git_status(self.s.root)
        rows.append({'name':'Git remote','status':'ok' if git.get('remote') else 'warn','detail':'Remote is configured' if git.get('remote') else 'No git remote is configured','fix_hint':'Use a clone of the project repository to receive updates.'})
        rows.append({'name':'Remotion browser','status':'ok' if renderer_available(self.s.root) else 'warn','detail':'Renderer installed' if renderer_available(self.s.root) else 'Renderer is not installed','fix_hint':'Run the setup script, then install the Remotion browser.'})
        for platform in ('youtube','facebook','instagram','tiktok'):
            status=self.auth({'platform':platform},peer)
            rows.append({'name':platform.title()+' account','status':'ok' if status['status']=='connected' else 'warn','detail':status['status'],'fix_hint':'Connect this platform in Settings.','action':'open-settings-platforms'})
        db=self.s.db()
        try:unfinished=db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('failed','queued','running')").fetchone()[0]
        finally:db.close()
        rows.append({'name':'Unfinished videos','status':'warn' if unfinished else 'ok','detail':str(unfinished)+' videos','fix_hint':'Open Jobs to resume or cancel unfinished videos.','action':'open-jobs'})
        rows.append({'name':'Music and effects','status':'warn' if assets.get('warnings') else 'ok','detail':'; '.join(assets.get('warnings',[])) or 'Assets are available','fix_hint':'Add missing music and effects in Assets.','action':'open-assets'})
        try:
            missing=missing_glyphs(resolve_font('heading',{'fonts':assets['selected']},root=self.s.root),'Best supercar under $2M 0123456789 @')
            rows.append({'name':'Font coverage','status':'warn' if missing else 'ok','detail':'Missing: '+''.join(missing) if missing else 'Sample glyphs are available','fix_hint':'Choose a font and run Test 3D glyphs in Assets.','action':'open-assets'})
        except Exception:rows.append({'name':'Font coverage','status':'warn','detail':'A selected font could not be read.','fix_hint':'Choose an installed font in Assets.','action':'open-assets'})
        for row in rows:row['how_to_fix']=row.get('fix_hint','Run doctor on the PC for help.');row['status']=row['status'].lower()
        return rows
