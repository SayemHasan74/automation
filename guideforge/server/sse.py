"""Database/file polling SSE: replay first, durable cursors and heartbeat comments."""
import asyncio
import json
import time
from typing import Any,AsyncIterator
from fastapi import Request
from fastapi.responses import StreamingResponse


def cursor(request: Request,default: int = 0) -> int:
    value=request.query_params.get('after',request.headers.get('last-event-id',str(default)))
    try:return max(default,int(value))
    except ValueError:
        from guideforge.server.security import ServiceError
        raise ServiceError('cursor','The log position must be a whole number.')


async def stream(request: Request,service: Any,job: str | None,terminal: bool = False,plain: bool = False,global_feed: bool = False) -> AsyncIterator[str]:
    after=cursor(request,-1 if terminal else 0);last=time.monotonic()
    while not await request.is_disconnected():
        values=await asyncio.to_thread(service.terminal,job,after,1000,plain) if terminal else await asyncio.to_thread(service.log_events,job,after,1000,global_feed)
        for value in values:
            if value['id']<=after:continue
            after=value['id'];yield 'id: '+str(after)+'\nevent: '+('terminal' if terminal else 'human')+'\ndata: '+json.dumps(value,ensure_ascii=False)+'\n\n';last=time.monotonic()
        if time.monotonic()-last>=service.config.dashboard.sse_heartbeat_sec:yield ': heartbeat\n\n';last=time.monotonic()
        await asyncio.sleep(service.config.dashboard.sse_poll_ms/1000)


def response(request: Request,service: Any,job: str | None = None,terminal: bool = False,plain: bool = False,global_feed: bool = False) -> StreamingResponse:
    if job:service.job_dir(job)
    cursor(request,-1 if terminal else 0)
    return StreamingResponse(stream(request,service,job,terminal,plain,global_feed),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
