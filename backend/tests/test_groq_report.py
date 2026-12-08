"""One complete GroqCloud report on an isolated database.

The live database is opened read-only for the existing key and model.
The production model stays openai/gpt-oss-120b.
"""
import re
import sqlite3
from pathlib import Path
import sys

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.main import app

LIVE_DB = BACKEND_DIR / "data" / "eventscribe.db"
MODEL = "openai/gpt-oss-120b"
SAMPLES = BACKEND_DIR.parent / "test-results" / "samples"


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
    settings.sqlite_path = str(tmp_path / "groq-report.db")
    settings.eventscribe_env = "development"
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "organizer@eventscribe.local", "password": "demo1234", "remember": False},
        )
        assert login.status_code == 200, _redact(login.text)
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield client


def test_complete_groq_report(isolated_client: TestClient):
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
        "Coastal Sensor Seminar\n"
        "Date: 2026-04-18\n"
        "Venue: Harbour Hall\n"
        "Speaker: Dr. Lila Menon, coastal instrumentation researcher\n"
        "The session demonstrated a tide gauge.\n"
        "Outcome: students compared one gauge reading with the harbour log.\n"
    )
    uploaded = isolated_client.post(
        f"/api/documents/upload/{event_id}",
        files=[("files", ("coastal_brief.txt", brief.encode(), "text/plain"))],
    )
    assert uploaded.status_code == 200, _redact(uploaded.text)
    templates = isolated_client.get("/api/templates").json()["templates"]
    minimal = next(item for item in templates if item["name"] == "Minimal Professional Report")
    switched = isolated_client.put(
        "/api/settings",
        json={"llm_provider": "groq", "groq_api_key": key, "groq_model": MODEL},
    )
    assert switched.status_code == 200, _redact(switched.text)
    try:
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
    finally:
        isolated_client.put("/api/settings", json={"llm_provider": "mock"})

    after = _live_settings()
    assert after.get("llm_provider") == before.get("llm_provider")
    assert after.get("groq_model") == MODEL
    assert after.get("groq_api_key") == before.get("groq_api_key")
    assert generated.status_code == 200, _redact(generated.text)[:500]
    report = generated.json()["report"]
    assert report["is_mock"] is False
    assert MODEL in (report.get("model_used") or "")
    sections = report["document_model"]["sections"]
    text = "\n".join(section["content"] for section in sections)
    SAMPLES.mkdir(parents=True, exist_ok=True)
    (SAMPLES / "groq-coastal.txt").write_text(text, encoding="utf-8")
    lowered = text.lower()
    assert "mock output" not in lowered
    assert "lila menon" in lowered
    assert "tide gauge" in lowered
    assert "harbour" in lowered
    pdf = isolated_client.get(f"/api/exports/report/{report['id']}/pdf")
    docx = isolated_client.get(f"/api/exports/report/{report['id']}/docx")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert docx.status_code == 200 and docx.content.startswith(b"PK")
    pdf_path = SAMPLES / "groq-coastal.pdf"
    docx_path = SAMPLES / "groq-coastal.docx"
    pdf_path.write_bytes(pdf.content)
    docx_path.write_bytes(docx.content)
    pdf_text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages)
    docx_text = "\n".join(p.text for p in Document(str(docx_path)).paragraphs)
    assert "Coastal Sensor Seminar" in pdf_text
    assert "Coastal Sensor Seminar" in docx_text
    assert "Lila Menon" in pdf_text or "Lila Menon" in docx_text
