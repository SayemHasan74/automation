"""Bounded requests, safe errors and retryable binary upload bodies."""
import time
from typing import Any
from urllib.parse import urlparse
import requests
from guideforge.errors import GuideForgeError


def request(method: str,url: str,*,attempts: int = 3,**kwargs: Any) -> Any:
    for attempt in range(attempts):
        body=kwargs.get('data')
        if hasattr(body,'seek'):body.seek(0)
        try:
            response=requests.request(method,url,timeout=60,**kwargs)
            if response.status_code==429 or response.status_code>=500:
                if attempt+1<attempts:time.sleep(2**attempt);continue
            if not response.ok:raise GuideForgeError(f'Platform request failed (HTTP {response.status_code}); check account permissions and auth status')
            value=response.json() if response.content and 'json' in response.headers.get('Content-Type','') else {}
            if value.get('error') and (not isinstance(value['error'],dict) or value['error'].get('code')!='ok'):raise GuideForgeError('Platform rejected the request; check credentials, scope and account limits')
            return value
        except (requests.Timeout,requests.ConnectionError):
            if attempt+1>=attempts:raise GuideForgeError('Platform network request timed out; retry later') from None
            time.sleep(2**attempt)
    raise GuideForgeError('Platform request did not complete')


def upload_url(url: str, suffixes: tuple[str,...]) -> str:
    parsed=urlparse(url);host=parsed.hostname or ''
    if parsed.scheme!='https' or not any(host==suffix or host.endswith('.'+suffix) for suffix in suffixes):raise GuideForgeError('Platform returned an unexpected upload host')
    return url


def poll(fetch: Any, ready: Any, failed: Any, *, timeout: float = 600, interval: float = 5) -> Any:
    deadline=time.monotonic()+timeout
    while True:
        value=fetch()
        if ready(value):return value
        if failed(value):raise GuideForgeError('Video processing failed on the platform')
        if time.monotonic()>=deadline:raise GuideForgeError('Platform processing timed out; inspect the platform before retrying')
        time.sleep(interval)
