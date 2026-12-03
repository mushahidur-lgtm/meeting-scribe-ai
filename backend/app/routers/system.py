from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import security
from ..config import get_settings
from ..db import get_db
from ..models import Meeting
from ..services import jobs
from ..services import prefs as prefs_svc

router = APIRouter(prefix="/api")


class LoginIn(BaseModel):
    password: str


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok"}


@router.get("/auth/me")
def me(request: Request):
    s = get_settings()
    required = bool(s.admin_password)
    ok = True
    if required:
        try:
            security.require_auth(request)
        except HTTPException:
            ok = False
    return {"auth_required": required, "authenticated": ok}


@router.post("/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    key = f"login:{security.client_ip(request)}"
    if security.limiter.blocked(key, 10):
        raise HTTPException(429, "Too many failed attempts. Try again in a minute.")
    s = get_settings()
    if not s.admin_password or not security.check_password(body.password):
        security.limiter.record(key)
        raise HTTPException(401, "Incorrect password")
    response.set_cookie(
        security.COOKIE, security.make_token(), max_age=security.MAX_AGE, httponly=True, samesite="lax", secure=s.cookie_secure, path="/"
    )
    return {"ok": True}


@router.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(security.COOKIE, path="/")
    return {"ok": True}


protected = APIRouter(prefix="/api", dependencies=[Depends(security.require_auth)])


@protected.get("/settings")
def get_settings_view(db: Session = Depends(get_db)):
    s = get_settings()
    return {
        "prefs": prefs_svc.load(db),
        "whisper_models": prefs_svc.WHISPER_MODELS,
        "server": {  # read-only, never includes secrets
            "environment": s.app_env,
            "transcription_engine": s.transcription_engine,
            "whisper_device": s.whisper_device,
            "summary_provider": s.summary_provider,
            "ai_model": s.ai_model,
            "ai_configured": s.ai_configured,
            "email_configured": s.smtp_configured or s.email_backend == "console",
            "sender_email": s.sender_email,
            "max_upload_mb_cap": s.max_upload_mb,
            "external_ai": s.summary_provider in ("anthropic",)
            or (s.summary_provider == "openai_compatible" and "localhost" not in s.ai_base_url and "127.0.0.1" not in s.ai_base_url),
        },
    }


@protected.put("/settings")
def put_settings(body: prefs_svc.Prefs, db: Session = Depends(get_db)):
    try:
        return prefs_svc.save(db, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@protected.delete("/data")
def delete_all(confirm: str = "", db: Session = Depends(get_db)):
    if confirm != "DELETE":
        raise HTTPException(400, "Pass confirm=DELETE to delete all meetings and recordings.")
    n = 0
    for m in list(db.scalars(select(Meeting))):
        jobs.delete_meeting(db, m)
        n += 1
    return {"deleted": n}
