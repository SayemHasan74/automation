"""Durable history and live streams for both logs."""
from typing import Any
from fastapi import APIRouter,Request
from guideforge.server.sse import response


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/jobs/{job}/events')
    def events(job: str,after: int = 0,limit: int = 1000) -> Any:return service.log_events(job,after,limit)
    @api.get('/jobs/{job}/events/stream')
    def events_stream(job: str,request: Request) -> Any:return response(request,service,job)
    @api.get('/jobs/{job}/terminal')
    def terminal(job: str,after: int = -1,limit: int = 2000,plain: bool = False,before: int | None = None) -> Any:
        if before is not None:
            from guideforge.terminal import lines_before
            return lines_before(service.job_dir(job)/'terminal.log',before,limit)
        return service.terminal(job,after,limit,plain)
    @api.get('/jobs/{job}/terminal/stream')
    def terminal_stream(job: str,request: Request,plain: bool = False) -> Any:return response(request,service,job,True,plain)
    @api.get('/events')
    def global_events(after: int = 0,limit: int = 1000) -> Any:return service.log_events(None,after,limit,True)
    @api.get('/events/stream')
    def global_stream(request: Request) -> Any:return response(request,service,global_feed=True)
    @api.get('/logs/app')
    def app_log(after: int = -1,limit: int = 2000,plain: bool = False,before: int | None = None) -> Any:
        if before is not None:
            from guideforge.terminal import lines_before
            return lines_before(service.data/'logs/app.log',before,limit)
        return service.terminal(None,after,limit,plain)
    @api.get('/logs/app/stream')
    def app_stream(request: Request,plain: bool = False) -> Any:return response(request,service,terminal=True,plain=plain)
    return api
