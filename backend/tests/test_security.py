from app.config import get_settings


def test_auth_required_when_password_set(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "pw12345")
    monkeypatch.setenv("SESSION_SECRET", "x" * 40)
    get_settings.cache_clear()
    assert client.get("/api/meetings").status_code == 401
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/auth/login", json={"password": "bad"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "pw12345"}).status_code == 200
    assert client.get("/api/meetings").status_code == 200
    assert client.get("/api/auth/me").json() == {"auth_required": True, "authenticated": True}
    client.post("/api/auth/logout")
    client.cookies.clear()
    assert client.get("/api/meetings").status_code == 401


def test_forged_cookie_rejected(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "pw12345")
    get_settings.cache_clear()
    client.cookies.set("ms_session", "forged.token.value")
    assert client.get("/api/meetings").status_code == 401


def test_settings_never_expose_secrets(client, monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "sk-super-secret")
    monkeypatch.setenv("SMTP_PASSWORD", "smtp-secret")
    get_settings.cache_clear()
    body = client.get("/api/settings").text
    assert "sk-super-secret" not in body and "smtp-secret" not in body


def test_settings_roundtrip_and_validation(client):
    r = client.put("/api/settings", json={"summary_format": "brief", "whisper_model": "small", "max_upload_mb": 100})
    assert r.status_code == 200 and r.json()["whisper_model"] == "small"
    assert client.put("/api/settings", json={"whisper_model": "gigantic"}).status_code == 422
    assert client.put("/api/settings", json={"summary_format": "weird"}).status_code == 422


def test_delete_all_requires_confirmation(client, uploaded):
    assert client.delete("/api/data").status_code == 400
    assert client.delete("/api/data", params={"confirm": "DELETE"}).json() == {"deleted": 1}


def test_rate_limit(client):
    from app.security import limiter

    for _ in range(10):
        client.post("/api/auth/login", json={"password": "x"})
    assert client.post("/api/auth/login", json={"password": "x"}).status_code == 429
    limiter.hits.clear()


def test_unknown_meeting_404_and_no_stacktrace(client):
    r = client.get("/api/meetings/doesnotexist")
    assert r.status_code == 404 and "Traceback" not in r.text


def test_production_requires_secrets(env, monkeypatch):
    import pytest
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError), TestClient(create_app()):
        pass


def test_production_rejects_placeholder_secret_and_fake_providers(env, monkeypatch):
    import pytest
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ADMIN_PASSWORD", "pw12345")
    monkeypatch.setenv("SESSION_SECRET", "change-me-to-a-long-random-string")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="SESSION_SECRET.*SUMMARY_PROVIDER"), TestClient(create_app()):
        pass


def test_rate_limit_uses_forwarded_client_not_proxy(client, monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    get_settings.cache_clear()
    for _ in range(10):
        client.post("/api/auth/login", json={"password": "x"}, headers={"x-forwarded-for": "9.9.9.9"})
    assert client.post("/api/auth/login", json={"password": "x"}, headers={"x-forwarded-for": "9.9.9.9"}).status_code == 429
    # a different real client behind the same proxy is unaffected
    assert client.post("/api/auth/login", json={"password": "x"}, headers={"x-forwarded-for": "8.8.8.8"}).status_code == 401


def test_successful_logins_do_not_consume_the_failure_budget(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "pw12345")
    get_settings.cache_clear()
    for _ in range(15):
        assert client.post("/api/auth/login", json={"password": "pw12345"}).status_code == 200


def test_upload_without_content_length_is_refused(client, wav):

    # chunked transfer (no Content-Length) must not be buffered
    r = client.post("/api/meetings/upload", content=iter([b"x" * 10]), headers={"content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 411


def test_blank_recipients_and_title_rejected(client, wav, uploaded):
    r = client.post(f"/api/meetings/{uploaded['id']}/email", json={"to": [" "], "subject": "s", "body": "b"})
    assert r.status_code == 422
    r = client.post("/api/meetings/upload", data={"title": "   "}, files={"file": ("a.wav", wav.read_bytes())})
    assert r.status_code == 422


def test_unauthenticated_upload_rejected_before_body_is_read(client, wav, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "pw12345")
    get_settings.cache_clear()
    r = client.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.wav", wav.read_bytes())})
    assert r.status_code == 401
    assert not list(get_settings().tmp_dir.glob("up-*"))


def test_guard_rejections_carry_cors_headers(client, wav, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    from fastapi.testclient import TestClient

    from app.main import create_app

    big = wav.read_bytes() + b"\0" * (3 * 1024 * 1024)
    with TestClient(create_app()) as c:
        r = c.post("/api/meetings/upload", data={"title": "x"}, files={"file": ("a.wav", big)}, headers={"origin": "http://localhost:3000"})
    assert r.status_code == 413
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
