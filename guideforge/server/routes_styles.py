"""Profiles and editable prompt transport."""
from typing import Any
from fastapi import APIRouter,Body,Request


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/styles')
    def styles() -> Any:return service.styles()
    @api.post('/styles')
    def new(body: dict = Body(...)) -> Any:return service.style_action(None,'new',body)
    @api.post('/styles/from-media')
    async def extract(request: Request) -> Any:
        from guideforge.server.uploads import request_body
        return service.style_action(None,'from-media',await request_body(request,service))
    @api.get('/styles/{name}')
    def style(name: str) -> Any:return service.styles(name)
    @api.delete('/styles/{name}')
    def remove(name: str) -> Any:return service.style_action(name,'delete',{})
    @api.put('/styles/{name}/files/{file}')
    def edit(name: str,file: str,body: dict = Body(...)) -> Any:return service.edit_file('style',name,file,body['content'])
    @api.post('/styles/{name}/activate')
    def activate(name: str) -> Any:return service.style_action(name,'activate',{})
    @api.post('/styles/{name}/refs')
    async def refs(name: str,request: Request) -> Any:
        from guideforge.server.uploads import request_body
        return service.style_action(name,'refs',await request_body(request,service,'image'))
    @api.get('/prompts/{name}')
    def prompt(name: str) -> Any:return service.prompt(name)
    @api.put('/prompts/{name}')
    def save_prompt(name: str,body: dict = Body(...)) -> Any:return service.edit_file('prompt',name,'',body['content'])
    return api
