"""Reusable asset adapters."""
from typing import Any
from fastapi import APIRouter,Body,Request


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/assets')
    def assets() -> Any:return service.assets()
    @api.get('/assets/files/{kind}/{file}')
    def asset_file(kind: str,file: str) -> Any:
        from fastapi.responses import FileResponse
        from guideforge.server.security import safe_path,ServiceError
        if kind not in {'backgrounds','fonts','music','sfx'}:raise ServiceError('asset_kind','Choose an asset kind.')
        return FileResponse(safe_path(service.root/'assets'/kind,file))
    @api.get('/music-moods')
    def moods() -> Any:
        from guideforge.motion_vocab import load_vocab
        return load_vocab(service.root)['music_moods']
    @api.put('/assets/selection')
    def selection(body: dict = Body(...)) -> Any:return service.asset_action('','selection',body)
    @api.post('/assets/{kind}')
    async def add(kind: str,request: Request) -> Any:
        from guideforge.server.uploads import request_body
        return service.asset_action(kind,'add',await request_body(request,service))
    @api.patch('/assets/music/{file}')
    def mood(file: str,body: dict = Body(...)) -> Any:return service.asset_action('music','mood',{**body,'file':file})
    @api.delete('/assets/{kind}/{file}')
    def delete(kind: str,file: str) -> Any:return service.asset_action(kind,'delete',{'file':file})
    return api
