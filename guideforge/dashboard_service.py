"""Dashboard-specific adapters over existing engine operations."""
import asyncio
import json
import math
import re
import threading
import time
from typing import Any
from uuid import uuid4
from guideforge.platform_utils import atomic_text
from guideforge.server.security import ServiceError

STATUSES = ('queued','running','awaiting_review','approved','publishing','published','failed','cancelled')

class DashboardService:
    def __init__(self, service: Any) -> None:
        self.service = service
        self._voices: tuple[float, list[dict[str,str]]] = (0, [])
        self._voice_lock = threading.Lock()

    def counts(self) -> dict[str,int]:
        db = self.service.db()
        try:
            counts = {status:0 for status in STATUSES}
            counts.update({row['status']:row['n'] for row in db.execute('SELECT status,COUNT(*) AS n FROM jobs GROUP BY status')})
            return {**counts,'total':sum(counts.values())}
        finally:
            db.close()

    def voices(self, lang: str = '') -> list[dict[str,str]]:
        with self._voice_lock:
            if time.monotonic()-self._voices[0]>=3600 or not self._voices[1]:
                from guideforge.providers.tts.edge_tts import list_edge_voices
                try:
                    values = asyncio.run(list_edge_voices())
                except Exception as exc:
                    raise ServiceError('voices_unavailable','Voice listing is unavailable. Check the connection and retry.',503) from exc
                self._voices = (time.monotonic(), [{'name':v['ShortName'],'locale':v['Locale'],'gender':v['Gender']} for v in values])
            return [dict(v) for v in self._voices[1] if v['locale'].lower().startswith(lang.lower())]

    def voice_preview(self, body: dict) -> dict:
        voice = body.get('voice')
        rate, pitch = body.get('rate','+0%'), body.get('pitch','+0Hz')
        if not isinstance(voice,str) or not voice.strip() or not isinstance(rate,str) or not re.fullmatch(r'[+-]\d{1,3}%',rate) or not isinstance(pitch,str) or not re.fullmatch(r'[+-]\d{1,3}Hz',pitch):
            raise ServiceError('voice_settings','Choose a voice, a rate such as +0%, and a pitch such as +0Hz.')
        from guideforge.providers.registry import get_provider
        path = self.service.data/'previews'/(uuid4().hex+'.wav')
        path.parent.mkdir(parents=True,exist_ok=True)
        provider = get_provider('tts',self.service.config.providers.tts,config=self.service.config)
        text=body.get('text') or 'Here is a preview of your GuideForge voice.'
        if not isinstance(text,str) or len(text)>500:raise ServiceError('voice_preview','Use a sample of 500 characters or fewer.')
        result = provider.synthesize(text,path,voice=voice,rate=rate,pitch=pitch,**({'volume':body['volume']} if body.get('volume') else {}))
        return {'url':'/api/voice-previews/'+path.name,'duration_ms':result.duration_ms,'fake':self.service.config.providers.tts=='fake'}

    def platforms(self) -> dict:
        import os
        from guideforge.auth import token_path
        from guideforge.config import get_platform_specs
        service = self.service
        modes = {'youtube':['export','api_private','api_public'],'facebook':['export','api_draft','api_public'],'instagram':['export','api_public'],'tiktok':['export','api_draft']}
        keys = {'youtube':['YOUTUBE_CLIENT_SECRETS_FILE'],'facebook':['FACEBOOK_PAGE_ID','FACEBOOK_PAGE_TOKEN'],'instagram':['INSTAGRAM_USER_ID','INSTAGRAM_ACCESS_TOKEN'],'tiktok':['TIKTOK_CLIENT_KEY','TIKTOK_CLIENT_SECRET']}
        result = {}
        for name, spec in get_platform_specs(service.root).items():
            configured = all(bool(os.environ.get(key)) for key in keys.get(name,[]))
            if name in {'youtube','tiktok'}:
                configured = configured and token_path(name,service.config,service.root).is_file()
            result[name] = {'enabled':spec['enabled'] and name in service.config.platforms.enabled,'limits':{key:value for key,value in spec.items() if key not in {'enabled','notes'}},'modes':modes.get(name,['export']),'default_mode':getattr(service.config.publish.modes,name,'export'),'configured':configured}
        return result

    def check_link(self, url: str) -> dict:
        from guideforge.urlnorm import normalize_url
        if not url.startswith(('https://','http://')):
            raise ServiceError('video_link','Paste a full video link beginning with https:// or http://.')
        clean,key = normalize_url(url)
        db = self.service.db()
        try:
            job = db.execute('SELECT id,created_at FROM jobs WHERE source_key=? ORDER BY created_at DESC LIMIT 1',(key,)).fetchone()
            topic = db.execute('SELECT title FROM known_topics WHERE url=? LIMIT 1',(clean,)).fetchone()
            return {'url':clean,'source_key':key,'duplicate':dict(job) if job else None,'topic_warning':'This topic may already be covered: '+topic['title'] if topic else None}
        finally:
            db.close()

    def override(self, job: str, kind: str, body: dict) -> dict:
        from guideforge.job_overrides import set_job_overrides
        service = self.service
        folder = service.job_dir(job)
        if kind=='voice':
            if set(body)-{'voice','rate_pct','pitch_hz'} or not body:
                raise ServiceError('voice_settings','Choose a voice, rate or pitch to change.')
            values = {}
            if 'voice' in body:
                if not isinstance(body['voice'],str) or not body['voice'].strip():
                    raise ServiceError('voice_settings','Voice must be a nonempty name.')
                values['voice'] = body['voice']
            for field, suffix, target in [('rate_pct','%','rate'),('pitch_hz','Hz','pitch')]:
                if field in body:
                    value = body[field]
                    if type(value) is not int or not -100<=value<=100:
                        raise ServiceError('voice_settings','Rate and pitch must be whole numbers from -100 to 100.')
                    values[target] = f'{value:+d}'+suffix
            set_job_overrides(job,config=service.config,root=service.root,**values)
            return {'saved':True,'from_stage':'voice'}
        if set(body)-{'music_track','music_mood','music_gain_db','sfx_gain_db'} or not body or ('music_track' in body and 'music_mood' in body):
            raise ServiceError('audio_settings','Choose one music track or mood, and valid mix levels.')
        gains = {}
        for field,target in [('music_gain_db','music_volume_db'),('sfx_gain_db','sfx_volume_db')]:
            if field in body:
                value = body[field]
                if type(value) not in {int,float} or not math.isfinite(value) or not -60<=value<=12:
                    raise ServiceError('audio_settings','Audio gains must be numbers from -60 to 12 dB.')
                gains[target] = value
        music = body.get('music_track',body.get('music_mood'))
        if music is not None:
            if not isinstance(music,str) or not music:
                raise ServiceError('audio_settings','Choose an installed music track or a supported mood.')
            set_job_overrides(job,config=service.config,root=service.root,music=music)
        if gains:
            path = folder/'audio_override.json'
            saved = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
            atomic_text(path,json.dumps({**saved,**gains},indent=2))
        return {'saved':True,'from_stage':'render'}

    def rule(self, body: dict) -> dict:
        from guideforge.feedback import add_feedback_rule
        text = body.get('text')
        if not isinstance(text,str):
            raise ServiceError('rule','Write the rule as one short line.')
        style = body.get('style') or self.service.config.style.active
        if not isinstance(style,str):
            raise ServiceError('rule','Choose a style name.')
        from guideforge.styles import profile_folder
        from guideforge.server.security import safe_path
        safe_path(self.service.root/'style',profile_folder(self.service.root/'style',style).relative_to(self.service.root/'style').as_posix())
        message = add_feedback_rule(style,text,config=self.service.config,root=self.service.root)
        return {'saved':message.startswith('Remembered:') or message=='Rule already remembered.','message':message}

    def live_preview(self, job: str) -> dict:
        folder = self.service.job_dir(job)
        candidates: list[tuple[int,int,str]] = []
        for file in self.service.files(job):
            if file['type'] not in {'jpg','jpeg','png','webp'}:
                continue
            path = folder/file['path']
            rank = 3 if '/08_visuals/' in '/'+file['path'] and path.name=='image.png' else 2 if 'cover' in path.name else 1 if '/09_render/' in '/'+file['path'] else 0
            if rank:
                candidates.append((rank,path.stat().st_mtime_ns,file['url']))
        return {'url':max(candidates)[2] if candidates else None}
