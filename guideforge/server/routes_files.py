"""Allowlisted file delivery and local-only folder opening."""
from typing import Any
from fastapi import APIRouter,Request,Body
from fastapi.responses import FileResponse


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/jobs/{job}/files')
    def files(job: str) -> Any:return service.files(job)
    @api.get('/jobs/{job}/files/{relative:path}')
    def file(job: str,relative: str) -> Any:
        path=service.file(job,relative);inline=path.suffix.lower() in {'.mp4','.webm','.mov','.png','.jpg','.jpeg','.webp','.gif','.wav','.mp3','.txt','.json','.log','.md','.woff','.woff2','.ttf','.otf'}
        return FileResponse(path,filename=path.name,content_disposition_type='inline' if inline else 'attachment',headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-cache'})
    @api.post('/open')
    def open_folder(request: Request,body: dict = Body(...)) -> Any:return service.open_folder(body,request.client.host if request.client else '')
    return api
