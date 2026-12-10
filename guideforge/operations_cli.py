"""Part 10 command dispatch: the same services used by Telegram."""
import json
import os
from pathlib import Path
from typing import Any
from guideforge.config import Config
from guideforge.errors import GuideForgeError
from guideforge.paths import repo_root


def command(args: Any,config: Config,console: Any) -> int:
    root=repo_root()
    if args.command=='bot':
        from guideforge.bot.app import run_bot,setup,selftest
        if args.action=='setup':setup(root)
        elif args.selftest:selftest(config,root)
        else:
            if not args.dry_run and not all(os.environ.get(key) for key in ('TELEGRAM_BOT_TOKEN','TELEGRAM_ALLOWED_USER_ID')):console.print('Run python run.py bot setup first.');return 2
            run_bot(config,root,dry_run=args.dry_run)
    elif args.command=='auth':
        from guideforge.auth import auth_status,auth_youtube,auth_tiktok,refresh_access_token
        if args.action=='status':console.print(json.dumps(auth_status(config,root),indent=2))
        elif args.action=='youtube':auth_youtube(config,root)
        elif args.action=='tiktok':auth_tiktok(config,root)
        else:console.print(refresh_access_token(config,root))
    elif args.command=='post':
        if not args.id:console.print('Usage: run.py post JOB [--platform P] [--mode M] [--force]');return 2
        from guideforge.publishing import publish_job,validate_targets
        from guideforge.config import get_platform_specs
        enabled=[p for p in config.platforms.enabled if get_platform_specs(root)[p]['enabled']]
        targets=[{'platform':p,'mode':args.mode or getattr(config.publish.modes,p)} for p in ([args.platform] if args.platform else enabled)];validate_targets(targets,config)
        if any(t['mode']=='api_public' for t in targets):
            console.print('This publishes immediately and cannot be undone by me. Type YES')
            if input().strip()!='YES':console.print('Publishing cancelled.');return 1
        status=publish_job(args.id,targets,config=config,root=root,force=args.force);console.print(status)
        from guideforge.job_runtime import open_job
        with open_job(args.id,config=config,root=root) as ctx:
            for row in ctx.db.execute('SELECT platform,status,url,notes FROM posts WHERE job_id=?',(args.id,)):console.print(dict(row))
    elif args.command=='discover':
        from guideforge.discovery import discover
        for index,item in enumerate(discover(args.limit,config=config,root=root,dry_run=args.dry_run),1):console.print(f'{index}. {item.score:.2f} {item.title}\n{item.url}')
    elif args.command in {'sources','searches'}:
        from guideforge.discovery import sources,edit_sources
        kind='profiles' if args.command=='sources' else 'searches'
        if args.action!='list':edit_sources(kind,args.action,args.value,root=root)
        for index,value in enumerate(sources(root)[kind],1):console.print(f'{index}. {value}')
    elif args.command=='schedule':
        if not args.action:console.print('Usage: run.py schedule status|run-now|on|off|time HH:MM');return 2
        from guideforge.bot.scheduler import schedule_setting,daily_run
        if args.action=='status':console.print(json.dumps(config.schedule.model_dump(),indent=2)+'\nTimezone: '+config.app.timezone)
        elif args.action=='run-now':console.print(daily_run(config,root))
        else:schedule_setting(args.action,args.time or '',root=root);console.print('Schedule settings saved.')
    elif args.command=='backup':
        from guideforge.operations import backup
        console.print(str(backup(config,root)))
    elif args.command=='update':
        from guideforge.operations import update
        if not args.yes:
            console.print('Update dependencies and repository now? Type YES')
            if input().strip()!='YES':console.print('Update cancelled.');return 1
        console.print(update(config,root))
        from guideforge.platform_utils import restart_self
        restart_self(root)
    elif args.command in {'music','sfx'}:
        from guideforge.assets import add_music,add_sfx
        target=add_music(args.path,args.name,root=root,force=args.force) if args.command=='music' else add_sfx(args.path,args.name,root=root,force=args.force);console.print(str(target))
    return 0
