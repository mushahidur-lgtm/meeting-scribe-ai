import hmac
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .config import get_settings

COOKIE = "ms_session"
MAX_AGE = 60 * 60 * 12


def _ser() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="session")


def check_password(candidate: str) -> bool:
    return hmac.compare_digest(candidate.encode(), get_settings().admin_password.encode())


def make_token() -> str:
    return _ser().dumps({"u": "admin"})


def require_auth(request: Request) -> None:
    s = get_settings()
    if not s.admin_password:
        return  # auth disabled (development only; refused in production at startup)
    token = request.cookies.get(COOKIE)
    try:
        if not token:
            raise BadSignature("missing")
        _ser().loads(token, max_age=MAX_AGE)
    except BadSignature:
        raise HTTPException(status_code=401, detail="Authentication required") from None


class RateLimiter:
    """Simple in-memory sliding window per client IP (single-process; use a gateway/Redis when scaling)."""

    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window: float = 60.0) -> None:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="Too many requests. Please slow down.")
        q.append(now)

    def blocked(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if not q:
            self.hits.pop(key, None)  # do not keep idle clients forever
            return False
        return len(q) >= limit

    def record(self, key: str) -> None:
        self.hits[key].append(time.monotonic())


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Client address, honouring X-Forwarded-For only for the configured number of trusted proxies."""
    hops = get_settings().trusted_proxy_hops
    xff = request.headers.get("x-forwarded-for", "")
    parts = [p.strip() for p in xff.split(",") if p.strip()]
    if hops > 0 and len(parts) >= hops:
        return parts[-hops]
    return request.client.host if request.client else "unknown"
