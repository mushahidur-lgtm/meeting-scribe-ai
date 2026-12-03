import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import init_db
from .routers import meetings, system


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    if s.app_env == "production" and (not s.admin_password or s.session_secret.startswith("dev-")):
        raise RuntimeError("Production requires ADMIN_PASSWORD and a strong SESSION_SECRET.")
    for d in (s.uploads_dir, s.tmp_dir):
        d.mkdir(parents=True, exist_ok=True)
    for f in s.tmp_dir.glob("up-*"):  # stale partial uploads
        if time.time() - f.stat().st_mtime > 3600:
            f.unlink(missing_ok=True)
    init_db()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="MeetingScribe AI", version="1.0.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    if s.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins.split(","), allow_credentials=True,
                           allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        logging.getLogger("meetingscribe.api").error("unhandled %s", type(exc).__name__)
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    app.include_router(system.router)
    app.include_router(system.protected)
    app.include_router(meetings.router)
    return app


app = create_app()
