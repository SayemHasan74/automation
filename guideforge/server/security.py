"""Host, token and real-path boundaries for the local dashboard."""
import hmac
import ipaddress
import os
import secrets
from pathlib import Path,PureWindowsPath
from urllib.parse import urlsplit
from dotenv import set_key,load_dotenv
from guideforge.errors import GuideForgeError

class ServiceError(GuideForgeError):
    def __init__(self,code: str,message: str,status: int = 400) -> None:super().__init__(message);self.code=code;self.status=status


def loopback(host: str) -> bool:
    if host.casefold().rstrip('.')=='localhost':return True
    try:return ipaddress.ip_address(host).is_loopback
    except ValueError:return False


def dashboard_token(host: str,root: Path) -> str:
    load_dotenv(root/'.env',override=False,encoding='utf-8');token=os.environ.get('DASHBOARD_TOKEN','')
    if not loopback(host) and not token:
        token=secrets.token_urlsafe(32);file=root/'.env';file.touch(exist_ok=True);set_key(str(file),'DASHBOARD_TOKEN',token,encoding='utf-8');os.environ['DASHBOARD_TOKEN']=token
        import sys
        if sys.stdout.isatty():print('Dashboard token (shown once): '+token)
        else:print('Dashboard token generated and saved in .env; omitted from redirected output.')
    return token


def check_token(header: str,token: str) -> bool:
    return hmac.compare_digest(header.encode('utf-8'),('Bearer '+token).encode('utf-8'))


def safe_path(root: Path,relative: str, *, must_exist: bool = True) -> Path:
    try:relative.encode('utf-8')
    except UnicodeError:raise ServiceError('unsafe_path','That file name is not valid UTF-8.',400)
    if '\ufffd' in relative:raise ServiceError('unsafe_path','That file name is not valid UTF-8.')
    path=Path(relative)
    if path.is_absolute() or PureWindowsPath(relative).drive or '\\' in relative or '..' in path.parts or '\x00' in relative:raise ServiceError('unsafe_path','That file path is not allowed.',403)
    base=root.resolve();target=(base/path).resolve()
    if not target.is_relative_to(base):raise ServiceError('unsafe_path','That file is outside the allowed folder.',403)
    if any(part in {'.env','local.json','secrets'} for part in path.parts) or target.suffix.lower() in {'.db','.sqlite','.sqlite3'}:raise ServiceError('private_file','That file is private.',403)
    for parent in [base/path,*list((base/path).parents)]:
        if parent==base:break
        if parent.is_symlink():raise ServiceError('unsafe_path','Linked files are not allowed.',403)
    if must_exist and not target.exists():raise ServiceError('not_found','That file was not found.',404)
    return target
