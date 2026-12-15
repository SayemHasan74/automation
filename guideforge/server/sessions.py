"""In-memory, expiring dashboard sessions; the secret never leaves the server."""
import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from guideforge.server.security import ServiceError

COOKIE = 'guideforge_session'

class Sessions:
    def __init__(self, token: str) -> None:
        self.token = token
        self._sessions: dict[str, float] = {}
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def login(self, peer: str, token: str) -> str:
        now = time.monotonic()
        with self._lock:
            self._attempts = {key: values for key, values in self._attempts.items() if values and now-values[-1]<60}
            tries = self._attempts.setdefault(peer, deque())
            while tries and now-tries[0]>=60:
                tries.popleft()
            if len(tries)>=10:
                raise ServiceError('login_rate', 'Too many login attempts. Wait a minute and try again.', 429)
            tries.append(now)
            if not self.token or not hmac.compare_digest(token.encode('utf-8'), self.token.encode('utf-8')):
                raise ServiceError('authentication', 'That dashboard token is not correct.', 401)
            value = secrets.token_urlsafe(32)
            self._sessions = {key: expiry for key, expiry in self._sessions.items() if expiry>now}
            self._sessions[hashlib.sha256(value.encode('utf-8')).hexdigest()] = now+86400
            return value

    def valid(self, value: str) -> bool:
        with self._lock:
            return self._sessions.get(hashlib.sha256(value.encode('utf-8')).hexdigest(), 0)>time.monotonic()

    def logout(self, value: str) -> None:
        with self._lock:
            self._sessions.pop(hashlib.sha256(value.encode('utf-8')).hexdigest(), None)

    def replace_token(self,token: str) -> None:
        with self._lock:
            self.token=token;self._sessions.clear()
