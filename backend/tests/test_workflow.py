from tests.conftest import run_worker


def test_transcription_workflow(client, uploaded):
    mid = uploaded["id"]
    run_worker()
    assert client.get(f"/api/meetings/{mid}/status").json()["status"] == "transcribed"
    t = client.get(f"/api/meetings/{mid}/transcript").json()
    assert len(t["segments"]) == 5 and t["speakers"]["SPEAKER_00"] == "Speaker 1"
    assert t["segments"][0]["start"] == 0 and t["diarization"] == "applied"


def test_transcript_edit_and_restore(client, transcribed):
    t = client.get(f"/api/meetings/{transcribed}/transcript").json()
    t["segments"][0]["text"] = "EDITED"
    t["speakers"]["SPEAKER_00"] = "Alice"
    r = client.put(f"/api/meetings/{transcribed}/transcript", json={"segments": t["segments"], "speakers": t["speakers"]})
    assert r.json()["segments"][0]["text"] == "EDITED" and r.json()["edited"] is True
    r = client.post(f"/api/meetings/{transcribed}/transcript/restore").json()
    assert r["segments"][0]["text"].startswith("We need to review") and r["edited"] is False


def test_summary_generation_fidelity_and_edit(client, transcribed):
    r = client.post(f"/api/meetings/{transcribed}/summarize", json={"format": "detailed"})
    assert r.status_code == 200, r.text
    s = r.json()
    names = {a["assignee"] for a in s["action_items"]}
    assert "Alice" in names  # stated in transcript
    for a in s["action_items"]:
        assert a["deadline"] in ("Friday", "Not specified")
    assert client.get(f"/api/meetings/{transcribed}").json()["processing_status"] == "completed"
    s["executive_summary"] = "Edited summary"
    assert client.put(f"/api/meetings/{transcribed}/summary", json=s).json()["executive_summary"] == "Edited summary"


def test_fidelity_strips_invented_assignees():
    from app.services.summarize.fidelity import enforce_fidelity
    from app.services.summarize.schema import ActionItem, SummaryData

    d = SummaryData(action_items=[ActionItem(task="t", assignee="Zed Invented", deadline="Tomorrow 5pm")])
    out = enforce_fidelity(d, "Alice will do it by Friday", ["Alice"])
    assert out.action_items[0].assignee == "Not specified" and out.action_items[0].deadline == "Not specified"


def test_summarize_requires_transcript_and_empty_rejected(client, uploaded):
    assert client.post(f"/api/meetings/{uploaded['id']}/summarize", json={}).status_code == 409


def test_failed_job_can_be_retried(client, uploaded, monkeypatch):
    from app.services import media

    def boom(*a, **k):
        raise media.MediaError("Audio extraction failed; the file may be corrupted.")

    monkeypatch.setattr(media, "extract_audio", boom)
    run_worker()
    st = client.get(f"/api/meetings/{uploaded['id']}/status").json()
    assert st["status"] == "failed" and "corrupted" in st["detail"]
    monkeypatch.undo()
    assert client.post(f"/api/meetings/{uploaded['id']}/transcribe").status_code == 202
    run_worker()
    assert client.get(f"/api/meetings/{uploaded['id']}/status").json()["status"] == "transcribed"


def test_delete_removes_everything(client, transcribed):
    client.post(f"/api/meetings/{transcribed}/summarize", json={})
    from app.config import get_settings

    assert list(get_settings().uploads_dir.iterdir())
    assert client.delete(f"/api/meetings/{transcribed}").status_code == 204
    assert client.get(f"/api/meetings/{transcribed}").status_code == 404
    assert not list(get_settings().uploads_dir.iterdir())
    from app.db import session_factory
    from app.models import MeetingSummary, Transcript

    with session_factory()() as db:
        assert db.query(Transcript).count() == 0 and db.query(MeetingSummary).count() == 0


def test_list_filters_and_stats(client, transcribed):
    assert client.get("/api/meetings", params={"q": "weekly"}).json()["total"] == 1
    assert client.get("/api/meetings", params={"q": "zzz"}).json()["total"] == 0
    assert client.get("/api/meetings", params={"status": "failed"}).json()["total"] == 0
    st = client.get("/api/stats").json()
    assert st["total_meetings"] == 1 and st["total_duration"] > 0


def test_stale_running_job_is_requeued(client, uploaded):
    from datetime import UTC, datetime, timedelta

    from app.db import session_factory
    from app.models import Job
    from app.services import jobs

    with session_factory()() as db:
        j = db.query(Job).one()
        j.status, j.heartbeat_at = "running", datetime.now(UTC) - timedelta(minutes=30)
        db.commit()
        assert jobs.claim_next(db).id == j.id


def test_worker_survives_meeting_deleted_while_running(client, uploaded, monkeypatch):
    from app.db import session_factory
    from app.models import Meeting
    from app.services import media

    def delete_then_fail(*a, **k):
        with session_factory()() as other:
            other.delete(other.get(Meeting, uploaded["id"]))
            other.commit()
        raise media.MediaError("gone")

    monkeypatch.setattr(media, "extract_audio", delete_then_fail)
    run_worker()  # must not raise AttributeError


def test_retranscribe_requires_force_when_edited(client, transcribed):
    t = client.get(f"/api/meetings/{transcribed}/transcript").json()
    t["segments"][0]["text"] = "mine"
    client.put(f"/api/meetings/{transcribed}/transcript", json={"segments": t["segments"], "speakers": t["speakers"]})
    assert client.post(f"/api/meetings/{transcribed}/transcribe").status_code == 409
    assert client.post(f"/api/meetings/{transcribed}/transcribe", params={"force": "true"}).status_code == 202


def test_docx_survives_control_characters(client, transcribed):
    t = client.get(f"/api/meetings/{transcribed}/transcript").json()
    t["segments"][0]["text"] = "bad\x00text\x0bhere"
    client.put(f"/api/meetings/{transcribed}/transcript", json={"segments": t["segments"], "speakers": t["speakers"]})
    assert client.get(f"/api/meetings/{transcribed}/export/transcript").status_code == 200


def test_fidelity_uses_word_boundaries():
    from app.services.summarize.fidelity import enforce_fidelity
    from app.services.summarize.schema import ActionItem, SummaryData

    out = enforce_fidelity(SummaryData(action_items=[ActionItem(task="t", assignee="Al")]), "Alice will do it", [])
    assert out.action_items[0].assignee == "Not specified"


def test_migrations_create_all_tables(env):
    from sqlalchemy import inspect

    from app.db import get_engine, init_db

    init_db()
    names = set(inspect(get_engine()).get_table_names())
    assert {"meetings", "transcripts", "meeting_summaries", "email_logs", "jobs", "app_settings", "alembic_version"} <= names


def test_models_match_migrations(env):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.db import Base, get_engine, init_db

    init_db()
    with get_engine().connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"models changed without a migration: {diff}"


def test_delete_allowed_while_queued(client, uploaded):
    assert client.delete(f"/api/meetings/{uploaded['id']}").status_code == 204
    run_worker_noop = __import__("app.worker", fromlist=["run_once"]).run_once()
    assert run_worker_noop is False  # job vanished with the meeting
