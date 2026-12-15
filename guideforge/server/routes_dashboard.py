"""Part 13A endpoints; business logic stays in the service adapter."""
from typing import Any
from fastapi import APIRouter, Body
from fastapi.responses import FileResponse
from guideforge.dashboard_service import DashboardService
from guideforge.server.security import safe_path


def router(service: Any) -> APIRouter:
    api = APIRouter(prefix='/api')
    dashboard = DashboardService(service)

    @api.get('/jobs/counts')
    def counts() -> Any:
        return dashboard.counts()

    @api.get('/voices')
    def voices(lang: str = '') -> Any:
        return dashboard.voices(lang)

    @api.post('/voices/preview')
    def preview(body: dict = Body(...)) -> Any:
        return dashboard.voice_preview(body)

    @api.get('/voice-previews/{file}')
    def preview_file(file: str) -> Any:
        from guideforge.server.security import ServiceError
        if not file.endswith('.wav'):
            raise ServiceError('voice_preview','That voice preview was not found.',404)
        return FileResponse(safe_path(service.data/'previews',file),media_type='audio/wav')

    @api.get('/platforms')
    def platforms() -> Any:
        return dashboard.platforms()

    @api.get('/check-link')
    def check_link(url: str) -> Any:
        return dashboard.check_link(url)

    @api.put('/jobs/{job}/voice-override')
    def voice(job: str, body: dict = Body(...)) -> Any:
        return dashboard.override(job,'voice',body)

    @api.put('/jobs/{job}/audio-override')
    def audio(job: str, body: dict = Body(...)) -> Any:
        return dashboard.override(job,'audio',body)

    @api.post('/rules')
    def rule(body: dict = Body(...)) -> Any:
        return dashboard.rule(body)

    @api.get('/jobs/{job}/live-preview')
    def live(job: str) -> Any:
        return dashboard.live_preview(job)

    return api
