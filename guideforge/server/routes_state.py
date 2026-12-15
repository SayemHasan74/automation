"""State, queue, ideas and the shared owner draft."""
from typing import Any
from fastapi import APIRouter,Body


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/state')
    def state() -> Any:return service.state()
    @api.get('/queue')
    def queue() -> Any:return service.queue()
    @api.post('/queue/pause')
    def pause() -> Any:return service.queue_action('pause')
    @api.post('/queue/resume')
    def resume() -> Any:return service.queue_action('resume')
    @api.get('/ideas')
    def ideas() -> Any:return service.ideas()
    @api.post('/ideas')
    def idea(body: dict = Body(...)) -> Any:return service.ideas('add',body)
    @api.delete('/ideas/{identity}')
    def dismiss(identity: int) -> Any:return service.ideas('delete',identity=identity)
    @api.post('/ideas/{identity}/draft')
    def idea_draft(identity: int,body: dict = Body(default={})) -> Any:return service.ideas('draft',body,identity)
    @api.patch('/ideas/{identity}')
    def edit_idea(identity: int,body: dict = Body(...)) -> Any:return service.ideas('patch',body,identity)
    @api.post('/ideas/{identity}/make')
    def make(identity: int,body: dict = Body(default={})) -> Any:return service.ideas('make',body,identity)
    @api.get('/draft')
    def draft() -> Any:return service.draft()
    @api.put('/draft')
    def save_draft(body: dict = Body(...)) -> Any:return service.draft(body)
    return api
