"""Reuse the existing doctor table as structured checks, with dashboard checks."""
import importlib.util
import os
import socket
from io import StringIO
from pathlib import Path
from typing import Any
from guideforge.config import Config


def dashboard_checks(config: Config) -> list[dict]:
    from guideforge.server.security import loopback
    checks=[]
    for name in ('fastapi','uvicorn'):
        checks.append({'name':name,'status':'ok' if importlib.util.find_spec(name) else 'warn','detail':'Importable' if importlib.util.find_spec(name) else 'Not installed','fix_hint':'python -m pip install -r requirements.txt'})
    try:
        with socket.socket() as probe:probe.bind((config.dashboard.host,config.dashboard.port))
        detail='Port is free'
    except OSError:detail='Port is in use (expected when the app is running)'
    checks.append({'name':'Dashboard port','status':'ok' if detail=='Port is free' else 'warn','detail':detail,'fix_hint':'Choose another dashboard.port if another program is using it.'})
    required=not loopback(config.dashboard.host);present=bool(os.environ.get('DASHBOARD_TOKEN'));checks.append({'name':'Dashboard token','status':'warn' if required and not present else 'ok','detail':'Required and set' if required and present else 'Generated on first network start' if required else 'Optional on loopback','fix_hint':'Start serve to generate DASHBOARD_TOKEN in .env.'})
    return checks


def health(config: Config,root: Path) -> list[dict]:
    from rich.console import Console
    from guideforge.cli import doctor
    rows=[]
    try:doctor(config,Console(file=StringIO()),root=root,checks=rows)
    except Exception:rows.append({'name':'Doctor','status':'warn','detail':'Some optional tools could not be checked.','fix_hint':'Run python run.py doctor on this computer.'})
    return rows or dashboard_checks(config)
