"""Polling wiring, owner setup, settings reload and an offline executable selftest."""
import asyncio
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any
from guideforge.bot.handlers import BotContext,handle_text,handle_callback,handle_upload,review_job,database
from guideforge.bot.messenger import FakeMessenger
from guideforge.bot.runner import JobRunner
from guideforge.bot.scheduler import Scheduler
from guideforge.config import Config,get_config,load_config
from guideforge.core.jobs import dry_config
from guideforge.paths import repo_root,ensure_data,sanitize_name
from guideforge.platform_utils import hostname
from guideforge.errors import GuideForgeError

CONFLICT='Another copy of the bot is running with this token. Run the bot on only one computer (use a second bot token on the Mac for testing).'


def notify_start(ctx: BotContext) -> None:
    if not ctx.config.bot.notify_start:return
    with database(ctx) as db:
        ideas=db.execute("SELECT COUNT(*) FROM ideas WHERE status='new'").fetchone()[0];queued=db.execute("SELECT COUNT(*) FROM jobs WHERE status='queued'").fetchone()[0]
    ctx.messenger.send_text(f'Online on {ctx.config.bot.machine_name or hostname()}\nSaved ideas: {ideas}; queued jobs: {queued}')


def setup(root: Path | None = None) -> None:
    from getpass import getpass
    from dotenv import set_key
    from guideforge.providers.publish.http import request
    root=root or repo_root();token=getpass('Telegram token from BotFather (hidden): ').strip()
    import re
    if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+',token):raise GuideForgeError('That does not look like a BotFather token; copy it again')
    base='https://api.telegram.org/bot'+token
    me=request('GET',base+'/getMe')
    if not me.get('ok'):raise GuideForgeError('Telegram did not accept that bot token')
    print('Send /start to your bot in Telegram now. Waiting up to five minutes.')
    deadline=time.monotonic()+300;user=None;offset=0
    while time.monotonic()<deadline and user is None:
        updates=request('GET',base+'/getUpdates',params={'timeout':20,'offset':offset})
        for update in updates.get('result',[]):
            offset=update['update_id']+1;message=update.get('message',{})
            if message.get('text')=='/start' and message.get('chat',{}).get('type')=='private':user=message['from']['id'];break
    if user is None:raise GuideForgeError('No /start received; run bot setup again')
    path=root/'.env';path.touch(exist_ok=True);set_key(str(path),'TELEGRAM_BOT_TOKEN',token,encoding='utf-8');set_key(str(path),'TELEGRAM_ALLOWED_USER_ID',str(user),encoding='utf-8')
    print('Bot token and allowed user saved to .env. Run python run.py bot.')


def selftest(config: Config | None = None,root: Path | None = None) -> list[dict]:
    root=root or repo_root();cfg=dry_config(config or get_config());cfg.app.data_dir=str(Path(cfg.app.data_dir)/'part10_selftest');cfg.limits.max_videos_per_day=100;cfg.limits.max_llm_calls_per_day=1000
    cfg.video.vertical.width=320;cfg.video.vertical.height=568;cfg.images.gen_vertical=(128,224)
    messenger=FakeMessenger();ctx=BotContext(cfg,root,messenger,1,dry_run=True);handle_text(ctx,99,'this must be silently ignored');assert not messenger.events
    unique='https://www.instagram.com/reel/SELFTEST'+str(time.time_ns())+'/'
    handle_text(ctx,1,unique+' check the approach');handle_text(ctx,1,'/make '+unique+' preserve the facts')
    with database(ctx) as db:job=db.execute('SELECT id FROM jobs ORDER BY created_at DESC LIMIT 1').fetchone()[0]
    runner=JobRunner(cfg,root,messenger,lambda identifier:review_job(ctx,identifier));runner.run_once()
    handle_callback(ctx,1,'texts:'+job);handle_callback(ctx,1,'approve:'+job);handle_callback(ctx,1,'export:'+job)
    handle_callback(ctx,1,'redo:'+job);handle_text(ctx,1,'Make the hook clearer.');assert ctx.pending_redo is None
    with database(ctx) as db:assert db.execute('SELECT status FROM jobs WHERE id=?',(job,)).fetchone()[0]=='awaiting_review'
    from PIL import Image,ImageDraw
    from guideforge.bot.handlers import handle_upload
    sample=ensure_data(cfg,root)/'uploads/selftest-photo.png';pic=Image.new('RGB',(320,200),'#762F8E');ImageDraw.Draw(pic).rectangle((30,40,200,150),fill='#FAC032');pic.save(sample)
    handle_text(ctx,1,'/new');handle_text(ctx,1,'/style');handle_callback(ctx,1,'style:car-guide');handle_upload(ctx,1,sample);handle_text(ctx,1,'/media');handle_text(ctx,1,'/bg none');handle_text(ctx,1,'/music energetic')
    from guideforge.media import tool
    from guideforge.subprocess_utils import run_command
    video=sample.with_suffix('.mp4')
    run_command([tool('ffmpeg'),'-y','-f','lavfi','-i','testsrc2=size=320x240:rate=10:duration=3','-c:v','libx264','-pix_fmt','yuv420p',str(video)],timeout=30)
    handle_upload(ctx,1,video,'/frames 3');handle_text(ctx,1,'/media');handle_text(ctx,1,'/draft')
    assert any('attached images' in event.get('text','') for event in messenger.events)
    assert any('Attached source frames' in event.get('text','') for event in messenger.events)
    assert any('Changes:' in event.get('text','') for event in messenger.events)
    for event in messenger.events:print(json.dumps(event,ensure_ascii=False))
    return messenger.events


def _run_bot(config: Config | None = None,root: Path | None = None, *, dry_run: bool = False) -> None:
    config=config or get_config();root=root or repo_root();config=dry_config(config) if dry_run else config
    from guideforge.logging_setup import setup_logging
    logger=setup_logging(ensure_data(config,root))
    bot_logger=logging.getLogger('guideforge.bot');bot_logger.handlers=logger.handlers[:];bot_logger.setLevel(logging.INFO);bot_logger.propagate=False
    if not config.bot.enabled:raise GuideForgeError('Bot is disabled in config')
    token=os.environ.get('TELEGRAM_BOT_TOKEN','');owner=os.environ.get('TELEGRAM_ALLOWED_USER_ID','')
    if dry_run and not token:
        messenger=FakeMessenger();ctx=BotContext(config,root,messenger,int(owner or 1),dry_run=True);notify_start(ctx)
        print('Dry-run bot started with FakeMessenger; use python run.py bot --selftest for a scripted session.')
        return
    if not token or not owner:raise GuideForgeError('Run python run.py bot setup first')
    from telegram.ext import Application,MessageHandler,CallbackQueryHandler,filters
    from telegram.error import Conflict,NetworkError
    from guideforge.bot.telegram_adapter import TelegramMessenger
    application=Application.builder().token(token).build();state={};shutdown=threading.Event()
    async def startup(app: Any) -> None:
        loop=asyncio.get_running_loop();messenger=TelegramMessenger(app.bot,int(owner),loop);ctx=BotContext(config,root,messenger,int(owner),dry_run=dry_run)
        from guideforge.service import AppService
        service=AppService(config,root,dry_run=dry_run);service.messenger=messenger;service.runner.messenger=messenger;service.runner.review=lambda job:review_job(ctx,job);service.scheduler.messenger=messenger;service.bot_connected=True;ctx.service=service;runner=service.runner;ctx.runner=runner;state.update(ctx=ctx,runner=runner,service=service)
        # The notification and synchronous Messenger methods execute outside the async loop.
        try:await asyncio.to_thread(notify_start,ctx)
        except Exception:logging.getLogger('guideforge.bot').warning('Startup notification unavailable; polling will retry')
        service.start();service.event(None,'bot_started')
        if config.dashboard.enabled:
            from guideforge.server.app import serve
            serve(service,background=True)
        def pending_reviews() -> None:
            with database(ctx) as db:jobs=[row['id'] for row in db.execute("SELECT id FROM jobs WHERE status='awaiting_review' ORDER BY created_at")]
            for job in jobs:runner.submit(lambda identifier=job:review_job(ctx,identifier))
        await asyncio.to_thread(pending_reviews)
        def maintenance() -> None:
            scheduler=Scheduler(config,root,messenger);last_reload=0.0;last_update=0.0
            while not shutdown.wait(30):
                try:
                    if time.monotonic()-last_reload>=60:
                        fresh=load_config(root);fresh=dry_config(fresh) if dry_run else fresh;ctx.config=fresh;runner.config=fresh;scheduler.config=fresh;last_reload=time.monotonic()
                    # The service owns the single scheduler loop.
                    if time.monotonic()-last_update>=ctx.config.bot.update_check_hours*3600:
                        from guideforge.operations import git_status
                        status=git_status(root,fetch=True)
                        if status.get('updates',0):service.event(None,'update_available');messenger.send_text(f"Update available: {status['updates']} commits, send /update")
                        last_update=time.monotonic()
                except Exception:logging.getLogger('guideforge.bot').exception('Bot maintenance failed')
        threading.Thread(target=maintenance,name='GuideForge-maintenance',daemon=True).start()
    albums: dict[str,dict[str,Any]]={}
    async def flush_album(group: str) -> None:
        await asyncio.sleep(.8)
        batch=albums.pop(group,None)
        if not batch:return
        from guideforge.bot.part11 import uploaded
        try:await asyncio.to_thread(uploaded,batch['ctx'],batch['paths'],batch['caption'])
        except Exception as exc:
            from guideforge.bot.handlers import show_error
            await asyncio.to_thread(show_error,batch['ctx'],exc)
        finally:
            for path in batch['paths']:path.unlink(missing_ok=True)
    async def message(update: Any,telegram_context: Any) -> None:
        ctx=state.get('ctx')
        if ctx is None:return
        user=update.effective_user.id
        # Check authorization before inspecting text or downloading any attachment.
        from guideforge.bot.handlers import authorized
        if not authorized(ctx,user):return
        incoming=update.effective_message
        media=incoming.video or incoming.document or (incoming.photo[-1] if incoming.photo else None)
        if media:
            if (media.file_size or 0)>ctx.config.bot.max_upload_mb*1024*1024:
                await asyncio.to_thread(ctx.messenger.send_text,'File too large for Telegram bot download. Send a link or run make on the computer instead.');return
            name=sanitize_name(Path(getattr(media,'file_name',None) or ('photo.jpg' if incoming.photo else 'video.mp4')).name)
            folder=ensure_data(ctx.config,root)/'uploads';path=folder/(str(update.update_id)+'-'+name)
            remote=await media.get_file();await remote.download_to_drive(path)
            if incoming.media_group_id:
                group=str(incoming.media_group_id);batch=albums.setdefault(group,{'ctx':ctx,'paths':[],'caption':''})
                batch['paths'].append(path)
                if incoming.caption:batch['caption']=incoming.caption
                task=batch.get('task')
                if task:task.cancel()
                batch['task']=asyncio.create_task(flush_album(group));return
            try:await asyncio.to_thread(handle_upload,ctx,user,path,incoming.caption or '',original_name=name)
            finally:path.unlink(missing_ok=True)
        elif incoming.text:await asyncio.to_thread(handle_text,ctx,user,incoming.text)
    async def callback(update: Any,telegram_context: Any) -> None:
        ctx=state.get('ctx')
        if ctx is None:return
        if update.effective_user.id!=ctx.allowed_user:
            from guideforge.bot.handlers import authorized
            authorized(ctx,update.effective_user.id);return
        await update.callback_query.answer();await asyncio.to_thread(handle_callback,ctx,update.effective_user.id,update.callback_query.data)
    async def error(update: Any,context: Any) -> None:
        if isinstance(context.error,Conflict):print(CONFLICT);application.stop_running()
        elif isinstance(context.error,NetworkError):logging.getLogger('guideforge.bot').warning('Telegram network unavailable; polling retries with backoff')
        else:logging.getLogger('guideforge.bot').error('Telegram handler failed; see local diagnostics')
    async def stopped(app: Any) -> None:
        shutdown.set()
        if state.get('service'):state['service'].stop()
    application.post_init=startup;application.post_stop=stopped;application.add_handler(CallbackQueryHandler(callback));application.add_handler(MessageHandler(filters.ALL,message));application.add_error_handler(error)
    # PTB/HTTPX URLs include bot tokens: do not enable verbose HTTP request logging.
    logging.getLogger('httpx').setLevel(logging.CRITICAL);logging.getLogger('telegram').setLevel(logging.CRITICAL)
    application.run_polling(drop_pending_updates=False,timeout=config.bot.poll_timeout_sec,bootstrap_retries=-1)


def run_bot(config: Config | None = None,root: Path | None = None, *, dry_run: bool = False) -> None:
    from filelock import FileLock,Timeout
    config=config or get_config();root=root or repo_root();data=ensure_data(config,root)
    try:
        with FileLock(data/'bot.lock',timeout=0):_run_bot(config,root,dry_run=dry_run)
    except Timeout:print(CONFLICT)
