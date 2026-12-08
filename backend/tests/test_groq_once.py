"""One real GroqCloud section regeneration against an isolated database.

The live application database is opened read-only to reuse the existing key.
Nothing in that database is updated, and the configured model is not changed.
"""
import re
import sqlite3
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import app

LIVE_DB = BACKEND_DIR / "data" / "eventscribe.db"
MODEL = "openai/gpt-oss-120b"


def _redact(text: str) -> str:
    return re.sub(r"gsk_[A-Za-z0-9_\-]+", "gsk_[redacted]", text or "")


def _live_settings() -> dict[str, str]:
    if not LIVE_DB.exists():
        return {}
    uri = LIVE_DB.resolve().as_posix()
    conn = sqlite3.connect(f"file:{uri}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('llm_provider', 'groq_model', 'groq_api_key')"
        ).fetchall()
    finally:
        conn.close()
    return {key: value or "" for key, value in rows}


@pytest.fixture()
def isolated_client(tmp_path):
    settings.data_dir = str(tmp_path)
    settings.sqlite_path = str(tmp_path / "groq-once.db")
    settings.eventscribe_env = "development"
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "organizer@eventscribe.local", "password": "demo1234", "remember": False},
        )
        assert login.status_code == 200, _redact(login.text)
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield client


def test_one_groq_section_regeneration(isolated_client: TestClient):
    before = _live_settings()
    key = before.get("groq_api_key", "").strip()
    if not key:
        pytest.skip("No GroqCloud API key is stored in the local database.")

    created = isolated_client.post(
        "/api/events",
        json={
            "title": "Coastal Sensor Seminar",
            "category": "seminar",
            "department": "Electronics",
            "institution": "Harbour Institute",
            "event_date": "2026-04-18",
            "venue": "Harbour Hall",
            "organizer_name": "Dr. Meera Das",
        },
    )
    assert created.status_code == 200, _redact(created.text)
    event_id = created.json()["event"]["id"]
    brief = (
        b"Coastal Sensor Seminar\n"
        b"Date: 2026-04-18\n"
        b"Venue: Harbour Hall\n"
        b"Speaker: Dr. Lila Menon, coastal instrumentation researcher\n"
        b"The session demonstrated a tide gauge.\n"
    )
    uploaded = isolated_client.post(
        f"/api/documents/upload/{event_id}",
        files=[("files", ("coastal_brief.txt", brief, "text/plain"))],
    )
    assert uploaded.status_code == 200, _redact(uploaded.text)

    templates = isolated_client.get("/api/templates").json()["templates"]
    minimal = next(item for item in templates if item["name"] == "Minimal Professional Report")
    generated = isolated_client.post(
        "/api/reports/generate",
        json={
            "event_id": event_id,
            "template_id": minimal["id"],
            "writing_style": "academic",
            "report_length": "concise",
            "deliverable_type": "full_report",
        },
    )
    assert generated.status_code == 200, _redact(generated.text)
    report = generated.json()["report"]
    assert report["is_mock"] is True

    switched = isolated_client.put(
        "/api/settings",
        json={"llm_provider": "groq", "groq_api_key": key, "groq_model": MODEL},
    )
    assert switched.status_code == 200, _redact(switched.text)
    assert switched.json()["llm_provider"] == "groq"
    assert switched.json()["groq_model"] == MODEL
    assert switched.json()["has_api_key"] is True

    section_id = report["document_model"]["sections"][0]["id"]
    try:
        regenerated = isolated_client.post(
            f"/api/reports/{report['id']}/regenerate-section",
            json={
                "section_id": section_id,
                "instruction": "Mention the speaker named in the brief.",
                "preview": True,
            },
        )
    finally:
        isolated_client.put("/api/settings", json={"llm_provider": "mock"})

    after = _live_settings()
    assert after.get("llm_provider") == before.get("llm_provider")
    assert after.get("groq_model") == before.get("groq_model")
    assert after.get("groq_api_key") == before.get("groq_api_key")

    detail = _redact(regenerated.text)
    assert regenerated.status_code == 200, detail[:400]
    body = regenerated.json()["preview"]
    assert body["is_mock"] is False
    assert MODEL in (body.get("model") or "")
    content = body.get("content") or ""
    assert "MOCK OUTPUT" not in content
    assert len(content.split()) > 20
    lowered = content.lower()
    assert "lila menon" in lowered or "tide gauge" in lowered or "harbour" in lowered
