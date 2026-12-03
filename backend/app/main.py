import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import init_db
from .routers import meetings, system
from .security import client_ip, limiter, require_auth


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    if s.app_env == "production":
        problems = []
        if not s.admin_password:
            problems.append("ADMIN_PASSWORD must be set")
        if len(s.session_secret) < 32 or s.session_secret.lower().startswith(("dev-", "change-me")):
            problems.append("SESSION_SECRET must be a random string of at least 32 characters")
        if s.summary_provider == "fake":
            problems.append("SUMMARY_PROVIDER=fake is for tests/demos only")
        if s.transcription_engine == "fake":
            problems.append("TRANSCRIPTION_ENGINE=fake is for tests/demos only")
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems) + ".")
    for d in (s.uploads_dir, s.tmp_dir):
        d.mkdir(parents=True, exist_ok=True)
    for f in s.tmp_dir.glob("up-*"):  # stale partial uploads
        if time.time() - f.stat().st_mtime > 3600:
            f.unlink(missing_ok=True)
    init_db()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="MeetingScribe AI", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        """Request-level limits applied before any body is buffered."""
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            if limiter.blocked(f"api:{client_ip(request)}", s.rate_limit_per_minute):
                return JSONResponse({"detail": "Too many requests. Please slow down."}, status_code=429)
            limiter.record(f"api:{client_ip(request)}")
        if request.method == "POST" and request.url.path == "/api/meetings/upload":
            try:  # authenticate BEFORE any body is read: FastAPI would parse the multipart body before running dependencies
                require_auth(request)
            except HTTPException:
                return JSONResponse({"detail": "Authentication required"}, status_code=401)
            clen = request.headers.get("content-length")
            if not (clen and clen.isdigit()):
                return JSONResponse({"detail": "Content-Length is required for uploads."}, status_code=411)
            if int(clen) > get_settings().max_upload_mb * 1024 * 1024 + 1024 * 1024:
                return JSONResponse({"detail": f"File exceeds the {get_settings().max_upload_mb} MB limit."}, status_code=413)
        return await call_next(request)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    if s.cors_origins:  # added last = outermost, so even guard's 4xx short-circuits carry CORS headers
        app.add_middleware(
            CORSMiddleware, allow_origins=s.cors_origins.split(","), allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
        )

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        logging.getLogger("meetingscribe.api").error("unhandled %s", type(exc).__name__)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    app.include_router(system.router)
    app.include_router(system.protected)
    app.include_router(meetings.router)
    return app


app = create_app()
