"""Schedule, sources and discovery adapters."""
from typing import Any
from fastapi import APIRouter,Body


def router(service: Any) -> APIRouter:
    api=APIRouter(prefix='/api')
    @api.get('/schedule')
    def schedule() -> Any:return service.schedule()
    @api.put('/schedule')
    def set_schedule(body: dict = Body(...)) -> Any:return service.schedule(body)
    @api.post('/schedule/run-now')
    def run_now() -> Any:return service.schedule(action='run-now')
    @api.get('/schedule/history')
    def history() -> Any:return service.schedule(action='history')
    for kind in ('sources','searches','mychannels'):
        def endpoints(kind: str) -> None:
            def listing() -> Any:return service.source_action(kind)
            def add(body: dict = Body(...)) -> Any:return service.source_action(kind,'add',body)
            def edit(index: int,body: dict = Body(...)) -> Any:return service.source_action(kind,'patch',body,index)
            def delete(index: int) -> Any:return service.source_action(kind,'delete',index=index)
            api.add_api_route('/'+kind,listing,methods=['GET'],name=kind+'_list');api.add_api_route('/'+kind,add,methods=['POST'],name=kind+'_add');api.add_api_route('/'+kind+'/{index}',edit,methods=['PATCH'],name=kind+'_edit');api.add_api_route('/'+kind+'/{index}',delete,methods=['DELETE'],name=kind+'_delete')
        endpoints(kind)
    @api.post('/mychannels/sync')
    def sync() -> Any:return service.source_action('mychannels','sync')
    @api.post('/discover')
    def discover(body: dict = Body(default={})) -> Any:return service.discover(body)
    @api.post('/discover/make')
    def make(body: dict = Body(...)) -> Any:return service.create_job(body)
    return api
