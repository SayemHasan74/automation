"""Job and artifact HTTP adapters; all operations delegate to the service."""
from typing import Any
from fastapi import APIRouter,Body


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/jobs')
    def jobs(status: str | None = None,style: str | None = None,q: str = '',limit: int = 50,offset: int = 0) -> Any:return service.list_jobs(status,style,q,limit,offset)
    @api.post('/jobs')
    def create(body: dict = Body(...)) -> Any:return service.create_job(body)
    @api.get('/jobs/{job}')
    def job(job: str) -> Any:return service.job_summary(job)
    for action in ('cancel','retry','resume','run-next','approve','redo'):
        def endpoint(action_name: str) -> Any:
            def call(job: str,body: dict = Body(default={})) -> Any:return service.job_action(job,action_name,body)
            return call
        api.add_api_route('/jobs/{job}/'+action,endpoint(action),methods=['POST'],name='job_'+action)
    @api.get('/jobs/{job}/stages/{stage}')
    def artifact(job: str,stage: str) -> Any:return service.artifact(job,stage)
    @api.get('/jobs/{job}/versions')
    def versions(job: str) -> Any:return service.versions(job)
    @api.get('/jobs/{job}/diff')
    def diff(job: str,stage: str,a: int,b: int) -> Any:return service.diff(job,stage,a,b)
    @api.post('/jobs/{job}/use')
    def use(job: str,body: dict = Body(...)) -> Any:return service.use_version(job,body)
    @api.patch('/jobs/{job}/script')
    def script(job: str,body: dict = Body(...)) -> Any:return service.edit_job(job,'script',body)
    @api.patch('/jobs/{job}/packaging')
    def packaging(job: str,body: dict = Body(...)) -> Any:return service.edit_job(job,'packaging',body)
    for action in ('preview','regenerate','prompt','use-image'):
        def scene_endpoint(action_name: str) -> Any:
            def call(job: str,scene: str,body: dict = Body(default={})) -> Any:return service.scene(job,scene,action_name,body)
            return call
        api.add_api_route('/jobs/{job}/scenes/{scene}/'+action,scene_endpoint(action),methods=['PATCH' if action=='prompt' else 'POST'],name='scene_'+action)
    return api
