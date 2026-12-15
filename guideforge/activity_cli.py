"""CLI adapters for the local service and replayable logs."""
import time
from typing import Any
from guideforge.service import AppService


def command(args: Any,config: Any,console: Any) -> int:
    if args.command=='serve':
        config=config.model_copy(deep=True)
        if args.host:config.dashboard.host=args.host
        if args.port:config.dashboard.port=args.port
        from guideforge.server.app import serve
        service=AppService(config,dry_run=args.dry_run);serve(service,open_browser=args.open);return 0
    service=AppService(config);terminal=args.command in {'terminal','logs'};job=getattr(args,'id',None);after=-1 if terminal else 0
    try:
        while True:
            rows=service.terminal(job,after,10000,getattr(args,'plain',False)) if terminal else service.log_events(job,after,10000)
            for row in rows:console.print(row['line'] if terminal else row['ts']+' '+row['level']+' '+row['message'],markup=False);after=row['id']
            if not args.follow:return 0
            time.sleep(config.dashboard.sse_poll_ms/1000)
    except KeyboardInterrupt:return 0
