"""FastAPI factory and local-server lifecycle; no dashboard screens."""
import importlib
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any,AsyncIterator
from fastapi import FastAPI,Request,Body
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from guideforge.server.security import ServiceError,loopback,dashboard_token,check_token
from guideforge.config import redact


def create_app(service: Any = None, *, manage_service: bool = False) -> FastAPI:
    if service is None:
        from guideforge.service import AppService
        service=AppService()
    token=dashboard_token(service.config.dashboard.host,service.root)
    from guideforge.server.sessions import Sessions,COOKIE
    sessions=Sessions(token);service.auth_sessions=sessions;service.bound_host=service.config.dashboard.host
    from guideforge.platform_utils import network_hosts
    allowed_hosts=network_hosts() if service.bound_host in {'0.0.0.0','::'} else set()
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if manage_service:service.start()
        try:yield
        finally:
            if manage_service:service.stop()
    app=FastAPI(title='GuideForge local engine',docs_url='/api/docs',openapi_url='/api/openapi.json',redoc_url=None,lifespan=lifespan);app.state.service=service
    @app.middleware('http')
    async def boundary(request: Request,call_next: Any) -> Any:
        from urllib.parse import urlsplit
        try:host=urlsplit('http://'+request.headers.get('host','')).hostname
        except ValueError:host=None
        origin=request.headers.get('origin')
        if origin and origin!=str(request.base_url).rstrip('/'):
            return JSONResponse({'error':{'code':'origin','message':'Use the dashboard from its own address.'}},status_code=403)
        if '@' in request.headers.get('host','') or host not in {'127.0.0.1','localhost','::1',service.bound_host.lower(),*allowed_hosts}:
            return JSONResponse({'error':{'code':'host','message':'This host name is not allowed.'}},status_code=403)
        if request.url.path in {'/api/docs','/api/openapi.json'} and not loopback(request.client.host if request.client else ''):return JSONResponse({'error':{'code':'local_docs','message':'API documentation is available on this computer only.'}},status_code=403)
        local=loopback(service.bound_host) and loopback(request.client.host if request.client else '')
        if request.url.path.startswith('/api/') and request.url.path not in {'/api/login','/api/logout'} and sessions.token and not local and not check_token(request.headers.get('authorization',''),sessions.token) and not sessions.valid(request.cookies.get(COOKIE,'')):return JSONResponse({'error':{'code':'authentication','message':'Enter the dashboard token to continue.'}},status_code=401)
        from guideforge.activity import scope
        pieces=request.url.path.split('/');job_id=pieces[3] if len(pieces)>3 and pieces[1:3]==['api','jobs'] else None
        from guideforge.paths import sanitize_name
        if job_id and sanitize_name(job_id)!=job_id:job_id=None
        with scope(service.config,service.root,job_id):response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff';response.headers['Cache-Control']='no-cache';return response
    @app.middleware('http')
    async def security_headers(request: Request,call_next: Any) -> Any:
        response=await call_next(request)
        response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'"
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Cache-Control']='no-cache'
        return response
    from guideforge.errors import GuideForgeError
    from pydantic import ValidationError
    @app.exception_handler(ServiceError)
    @app.exception_handler(GuideForgeError)
    @app.exception_handler(ValueError)
    @app.exception_handler(KeyError)
    @app.exception_handler(ValidationError)
    @app.exception_handler(Exception)
    async def exception(request: Request,error: Exception) -> JSONResponse:
        from guideforge.errors import GuideForgeError
        from pydantic import ValidationError
        from guideforge.errors import DuplicateSource
        if isinstance(error,ServiceError):code,message,status=error.code,str(error),error.status
        elif isinstance(error,DuplicateSource):code,message,status='duplicate_source','This video was used before. Confirm Make another version to remake it.',409
        elif isinstance(error,(ValueError,KeyError,ValidationError,GuideForgeError)):
            code='invalid_request';message=str(error) if isinstance(error,GuideForgeError) else 'Some values are missing or invalid. Check the request.';status=404 if 'Unknown job' in str(error) else 400
        else:
            logging.getLogger('guideforge.app').exception('Dashboard request failed');code='server_error';message='That action could not finish. Check the app log.';status=500
        return JSONResponse({'error':{'code':code,'message':redact(message)}},status_code=status)
    @app.exception_handler(RequestValidationError)
    async def validation(request: Request,error: RequestValidationError) -> JSONResponse:return JSONResponse({'error':{'code':'validation','message':'The request has missing or invalid fields.'}},status_code=422)
    @app.exception_handler(HTTPException)
    async def http_error(request: Request,error: HTTPException) -> JSONResponse:return JSONResponse({'error':{'code':'not_found' if error.status_code==404 else 'http_error','message':'That address was not found.' if error.status_code==404 else str(error.detail)}},status_code=error.status_code)
    @app.get('/api/session')
    def session_info(request: Request) -> Any:
        return {'required':bool(sessions.token) and not (loopback(service.bound_host) and loopback(request.client.host if request.client else '')),'local':loopback(request.client.host if request.client else '')}
    @app.post('/api/login')
    def login(request: Request,body: dict = Body(...)) -> Any:
        value=body.get('token')
        session=sessions.login(request.client.host if request.client else '',value if isinstance(value,str) else '')
        response=JSONResponse({'ok':True})
        response.set_cookie(COOKIE,session,httponly=True,samesite='strict',secure=request.url.scheme=='https',max_age=86400)
        return response
    @app.post('/api/logout')
    def logout(request: Request) -> Any:
        sessions.logout(request.cookies.get(COOKIE,''))
        response=JSONResponse({'ok':True});response.delete_cookie(COOKIE,httponly=True,samesite='strict');return response
    app.include_router(importlib.import_module('guideforge.server.routes_dashboard').router(service))
    app.include_router(importlib.import_module('guideforge.server.routes_admin').router(service))
    for area in ('state','jobs','events','styles','assets','schedule','settings','media','files'):app.include_router(importlib.import_module('guideforge.server.routes_'+area).router(service))
    @app.get('/live',include_in_schema=False)
    def live() -> Any:return FileResponse(Path(__file__).resolve().parents[2]/'web_builtin/live.html',media_type='text/html')
    web=service.root/'web'
    if (web/'index.html').is_file():app.mount('/',StaticFiles(directory=web,html=True),name='web')
    return app


def serve(service: Any, *, background: bool = False,open_browser: bool = False) -> None:
    import uvicorn
    import threading
    from guideforge.activity import scope
    from guideforge.logging_setup import setup_logging
    from guideforge.paths import ensure_data
    with scope(service.config,service.root):logger=setup_logging(ensure_data(service.config,service.root))
    for name in ('uvicorn.error','uvicorn.access'):
        target=logging.getLogger(name);target.handlers=logger.handlers[:];target.propagate=False;target.setLevel(logging.INFO)
    settings=service.config.dashboard;app=create_app(service,manage_service=not background);service.server=uvicorn.Server(uvicorn.Config(app,host=settings.host,port=settings.port,log_config=None,access_log=False,timeout_graceful_shutdown=2));host_label='['+settings.host+']' if ':' in settings.host else settings.host;address=f'http://{host_label}:{settings.port}/';print('GuideForge dashboard: '+address)
    if open_browser or settings.open_browser_on_start:
        import webbrowser
        webbrowser.open(address)
    if background:threading.Thread(target=service.server.run,name='GuideForge-dashboard',daemon=True).start()
    else:service.server.run()
