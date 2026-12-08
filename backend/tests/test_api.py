import io
import os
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


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("es_data")
    settings.data_dir = str(tmp)
    settings.sqlite_path = str(tmp / "test.db")
    settings.eventscribe_env = "development"
    with TestClient(app) as c:
        login = c.post(
            "/api/auth/login",
            json={"email": "organizer@eventscribe.local", "password": "demo1234", "remember": True},
        )
        assert login.status_code == 200, login.text
        c.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield c


def test_health_and_demo_seed(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "eventscribe_http_requests_total" in metrics.text

    ev_res = client.get("/api/events")
    assert ev_res.status_code == 200
    events = ev_res.json()["events"]
    assert len(events) >= 1
    demo_event = events[0]
    assert demo_event["is_demo"] is True
    assert demo_event["readiness_score"] > 50


def test_full_workflow_create_upload_verify_generate_edit_export(client: TestClient):
    # 1. Create Event
    create_res = client.post(
        "/api/events",
        json={
            "title": "National Seminar on Edge AI",
            "category": "seminar",
            "department": "AI & Data Science",
            "institution": "Institute of Technology",
            "event_date": "2026-11-20",
            "venue": "Main Auditorium",
            "organizer_name": "Prof. Meenakshi Verma",
            "objectives": "Introduce students to quantized edge inference and embedded AI workflows.",
        },
    )
    assert create_res.status_code == 200
    event_id = create_res.json()["event"]["id"]

    # 2. Upload TXT + CSV + duplicate TXT
    brief_content = (
        b"National Seminar on Edge AI\n"
        b"Date: 2026-11-20\n"
        b"Venue: Main Auditorium\n"
        b"Speaker: Dr. Vikramaditya Sen, Principal Scientist\n"
        b"10:00 AM - 11:30 AM: Keynote on TinyML\n"
        b"Contact: testuser@example.edu, +91 98765 43210\n"
    )
    att_content = (
        b"Name,Department,Status\n"
        b"Student A,CSE,Present\n"
        b"Student B,AI&DS,Present\n"
        b"Student C,CSE,Absent\n"
    )
    fb_content = (
        b"Participant,Rating,Comments\n"
        b"P1,5,Very insightful seminar on edge deployment!\n"
        b"P2,4,Clear slides and strong practical examples.\n"
    )

    up_res = client.post(
        f"/api/documents/upload/{event_id}",
        files=[
            ("files", ("seminar_brief.txt", brief_content, "text/plain")),
            ("files", ("attendance_list.csv", att_content, "text/csv")),
            ("files", ("feedback_responses.csv", fb_content, "text/csv")),
            ("files", ("seminar_brief_copy.txt", brief_content, "text/plain")),
        ],
    )
    assert up_res.status_code == 200
    up_data = up_res.json()
    assert len(up_data["uploaded"]) == 4
    dup_flags = [u["is_duplicate"] for u in up_data["uploaded"]]
    assert dup_flags.count(True) == 1
    assert up_data["uploaded"][0]["masked_pii_count"] >= 2
    assert up_data["analytics"]["attendance"]["present_count"] == 2
    assert up_data["analytics"]["feedback"]["response_count"] == 2

    # 3. RAG Search
    rag_res = client.get(f"/api/documents/search/{event_id}", params={"q": "TinyML keynote speaker"})
    assert rag_res.status_code == 200
    assert len(rag_res.json()["results"]) >= 1

    # 4. Verification state & Template Recommendations
    ver_res = client.get(f"/api/verification/{event_id}")
    assert ver_res.status_code == 200
    assert ver_res.json()["readiness"]["readiness_score"] >= 70

    tpl_res = client.get(f"/api/templates/recommend/{event_id}")
    assert tpl_res.status_code == 200
    templates = tpl_res.json()["templates"]
    assert len(templates) >= 15
    top_tpl = templates[0]
    assert "recommendation_score" not in top_tpl
    assert top_tpl["recommendation_reasons"]

    # 5. Generate Report (Mock Mode)
    gen_res = client.post(
        "/api/reports/generate",
        json={
            "event_id": event_id,
            "template_id": top_tpl["id"],
            "writing_style": "academic",
            "report_length": "standard",
            "deliverable_type": "full_report",
        },
    )
    assert gen_res.status_code == 200
    rep = gen_res.json()["report"]
    assert rep["is_mock"] is True
    assert rep["document_model"]["mock_banner"] == "MOCK OUTPUT – NOT AI GENERATED"
    assert len(rep["document_model"]["sections"]) >= 4

    report_id = rep["id"]

    # 6. Edit & Save Report + Section Regeneration
    doc_model = rep["document_model"]
    doc_model["sections"][0]["content"] += "\n\nEdited by coordinator for final review."
    save_res = client.put(
        f"/api/reports/{report_id}",
        json={"status": "reviewed", "document_model": doc_model, "change_note": "Added coordinator note"},
    )
    assert save_res.status_code == 200
    assert save_res.json()["report"]["current_version"] == 2

    regen_res = client.post(
        f"/api/reports/{report_id}/regenerate-section",
        json={"section_id": doc_model["sections"][0]["id"], "instruction": "Emphasize TinyML"},
    )
    assert regen_res.status_code == 200
    assert regen_res.json()["report"]["current_version"] == 3

    # 7. Exports: DOCX, PDF, ZIP, HTML Preview
    html_res = client.get(f"/api/reports/{report_id}/preview-html")
    assert html_res.status_code == 200
    assert "National Seminar on Edge AI" in html_res.text
    assert "width: 210mm;" in html_res.text
    assert "Times New Roman" in html_res.text
    assert "Source References" in html_res.text
    assert "Grounded Sources:" not in html_res.text
    assert "Verification Center]" not in html_res.text

    docx_res = client.get(f"/api/exports/report/{report_id}/docx")
    assert docx_res.status_code == 200
    assert len(docx_res.content) > 1000

    pdf_res = client.get(f"/api/exports/report/{report_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    samples = Path(__file__).resolve().parents[2] / "test-results" / "samples"
    samples.mkdir(parents=True, exist_ok=True)
    (samples / "seminar-edge-ai.pdf").write_bytes(pdf_res.content)
    (samples / "seminar-edge-ai.docx").write_bytes(docx_res.content)

    pdf_text = "\n".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(pdf_res.content)).pages)
    docx_text = "\n".join(paragraph.text for paragraph in Document(io.BytesIO(docx_res.content)).paragraphs)
    for label, text in (("pdf", pdf_text), ("docx", docx_text)):
        assert "National Seminar on Edge AI" in text, f"{label} export did not contain the event title"
        assert "Main Auditorium" in text, f"{label} export did not contain the venue"
        assert len(text.strip()) > 200, f"{label} export had too little extractable text"

    zip_res = client.get(f"/api/exports/event/{event_id}/zip", params={"report_id": report_id})
    assert zip_res.status_code == 200
    assert zip_res.content[:2] == b"PK"


def test_workshop_classification_contradictions_feedback_and_no_prompt_echo(client: TestClient):
    # Create event with manual date 2026-12-02
    ev_res = client.post(
        "/api/events",
        json={
            "title": "Hands-on Workshop on Generative AI and RAG",
            "category": "workshop",
            "department": "Computer Science and Engineering",
            "institution": "PVPSIT",
            "event_date": "2026-12-02",
            "venue": "CSE Seminar Hall, PVPSIT",
        },
    )
    assert ev_res.status_code == 200
    event_id = ev_res.json()["event"]["id"]

    brief_txt = (
        b"Hands-on Workshop on Generative AI and RAG\n"
        b"Institution: Prasad V. Potluri Siddhartha Institute of Technology\n"
        b"Department: Computer Science and Engineering\n"
        b"Date: 04-12-2026\n"
        b"Venue: CSE Seminar Hall, PVPSIT\n"
        b"Coordinator: Dr. Ravi Kumar\n"
        b"Resource Person / Trainer: Mr. Arjun Sharma, AI and Machine Learning Engineer\n"
        b"Registered participants: 130\n"
        b"Attended participants: 120\n"
        b"Objectives: Learn Generative AI, LLMs, prompt engineering, RAG and vector databases.\n"
        b"Schedule: 09:30 inauguration; 10:00 Generative AI; 14:00 chatbot development.\n"
        b"Outcome: Students practiced building document-based chatbots.\n"
    )
    att_rows = ["student_id,name,status,attendance"]
    for i in range(1, 131):
        st = "Present" if i <= 120 else "Absent"
        att_rows.append(f"DEMO{i:03d},Student {i},{st},{st}")
    att_csv = "\n".join(att_rows).encode("utf-8")

    fb_rows = ["student_id,feedback,rating"]
    for i in range(1, 101):
        if i <= 65:
            fb_rows.append(f"DEMO{i:03d},Excellent practical session on RAG,5")
        else:
            fb_rows.append(f"DEMO{i:03d},Very helpful chatbot demonstration,4")
    fb_csv = "\n".join(fb_rows).encode("utf-8")

    up_res = client.post(
        f"/api/documents/upload/{event_id}",
        files=[
            ("files", ("workshop_brief.txt", brief_txt, "text/plain")),
            ("files", ("attendance_sample.csv", att_csv, "text/csv")),
            ("files", ("feedback_sample.csv", fb_csv, "text/csv")),
        ],
    )
    assert up_res.status_code == 200
    uploaded = {u["filename"]: u for u in up_res.json()["uploaded"]}
    assert uploaded["workshop_brief.txt"]["doc_category"] == "brochure_brief"
    assert uploaded["attendance_sample.csv"]["doc_category"] == "attendance"
    assert uploaded["feedback_sample.csv"]["doc_category"] == "feedback"

    analytics = up_res.json()["analytics"]
    assert analytics["attendance"]["total_registered"] == 130
    assert analytics["attendance"]["present_count"] == 120
    assert analytics["attendance"]["absent_count"] == 10
    assert analytics["attendance"]["attendance_rate_pct"] == 92.3
    assert analytics["feedback"]["response_count"] == 100
    assert analytics["feedback"]["average_rating"] == 4.65
    assert analytics["feedback"]["sentiment_percentages"]["positive"] > 0
    assert len(analytics["feedback"]["common_themes"]) > 0
    assert len(analytics["timeline"]) >= 3

    ver = client.get(f"/api/verification/{event_id}").json()
    fact_keys = {f["field_key"]: f["value"] for f in ver["facts"]}
    assert "Mr. Arjun Sharma" in fact_keys.get("speaker", "")
    assert fact_keys.get("registered_participants") == "130"
    assert fact_keys.get("attended_participants") == "120"

    open_contradiction_keys = {c["field_key"] for c in ver["contradictions"] if c["status"] == "open"}
    assert "event_date" in open_contradiction_keys
    assert "reported_participants" not in open_contradiction_keys

    # Test manual category correction endpoint
    brief_id = uploaded["workshop_brief.txt"]["id"]
    cat_res = client.patch(f"/api/documents/{brief_id}/category", json={"doc_category": "brochure_brief"})
    assert cat_res.status_code == 200
    assert cat_res.json()["doc_category"] == "brochure_brief"

    # Test RAG speaker query filters irrelevant feedback rows
    rag_res = client.get(f"/api/documents/search/{event_id}", params={"q": "speaker resource person", "section_id": "speakers"})
    assert rag_res.status_code == 200
    assert rag_res.json()["results"][0]["filename"] == "workshop_brief.txt"

    # Test Mock report does NOT echo custom_instructions
    tpl_id = client.get(f"/api/templates/recommend/{event_id}").json()["templates"][0]["id"]
    secret_instruction = "SECRET_PROMPT_GUIDE_NOT_FOR_PRINT"
    rep = client.post(
        "/api/reports/generate",
        json={
            "event_id": event_id,
            "template_id": tpl_id,
            "writing_style": "academic",
            "report_length": "standard",
            "custom_instructions": secret_instruction,
        },
    ).json()["report"]
    all_text = "\n".join(s["content"] for s in rep["document_model"]["sections"])
    assert secret_instruction not in all_text
    assert "Mr. Arjun Sharma" in all_text
    assert "92.3%" in all_text
    assert "4.65" in all_text

    # Test provider test endpoint (mock) & GroqCloud settings defaults
    test_res = client.post("/api/settings/test-connection", json={"provider": "mock"})
    assert test_res.status_code == 200
    assert test_res.json()["ok"] is True

    settings_res = client.get("/api/settings")
    assert settings_res.status_code == 200
    assert settings_res.json()["groq_model"] == "openai/gpt-oss-120b"
    models_res = client.get("/api/settings/groq-models")
    assert models_res.status_code == 200
    assert any(m["id"] == "openai/gpt-oss-120b" for m in models_res.json()["models"])
    groq_no_key = client.post("/api/settings/test-connection", json={"provider": "groq"})
    assert groq_no_key.status_code == 200
    assert groq_no_key.json()["ok"] is False


def test_registration_login_and_workspace_isolation(client: TestClient):
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "organizer@eventscribe.local"

    organizer_events = client.get("/api/events")
    assert organizer_events.status_code == 200
    owned = organizer_events.json()["events"]
    assert owned
    demo_id = owned[0]["id"]

    weak = client.post(
        "/api/auth/register",
        json={"email": "weak@example.com", "name": "Weak User", "password": "short"},
    )
    assert weak.status_code == 400

    reg = client.post(
        "/api/auth/register",
        json={"email": "new.organizer@example.com", "name": "New Organizer", "password": "Report123", "role": "admin"},
    )
    assert reg.status_code == 200
    assert reg.json()["user"]["role"] == "organizer"
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    duplicate = client.post(
        "/api/auth/register",
        json={"email": "new.organizer@example.com", "name": "New Organizer", "password": "Report123"},
    )
    assert duplicate.status_code == 409

    visible = client.get("/api/events", headers=headers)
    assert visible.status_code == 200
    assert visible.json()["events"] == []
    hidden = client.get(f"/api/events/{demo_id}", headers=headers)
    assert hidden.status_code == 404
    hidden_reports = client.get("/api/reports", headers=headers)
    assert hidden_reports.status_code == 200
    assert hidden_reports.json()["reports"] == []

    with TestClient(app) as anon:
        assert anon.get("/api/events").status_code == 401
        assert anon.get("/api/health").status_code == 200


def test_template_catalog_college_upload_and_owner_privacy(client: TestClient):
    import io

    from docx import Document

    listed = client.get("/api/templates")
    assert listed.status_code == 200
    names = {item["name"] for item in listed.json()["templates"]}
    assert "Hands-on Lab Report" in names
    assert "Accreditation Evidence Report" in names
    assert "Minimal Professional Report" in names

    events = client.get("/api/events").json()["events"]
    event_id = events[0]["id"]
    before = client.get(f"/api/documents/event/{event_id}").json()["documents"]

    document = Document()
    document.add_heading("Laboratory Procedure", level=1)
    document.add_paragraph("Secret speaker count 42 on 1 January 1999 must not be stored")
    document.add_heading("Observations", level=1)
    buffer = io.BytesIO()
    document.save(buffer)
    extracted = client.post(
        "/api/templates/extract",
        files={"file": ("college_template.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert extracted.status_code == 200, extracted.text
    draft = extracted.json()["draft"]
    titles = [heading["title"] for heading in draft["headings"]]
    assert "Laboratory Procedure" in titles
    assert "1999" not in extracted.text
    assert "Secret speaker" not in extracted.text
    after = client.get(f"/api/documents/event/{event_id}").json()["documents"]
    assert len(after) == len(before)

    saved = client.post(
        "/api/templates",
        json={
            "name": "Phase2 College Outline",
            "description": "Saved structure only",
            "categories": ["workshop"],
            "writing_style": "academic",
            "default_length": "standard",
            "sections": [
                {"id": "procedure", "title": "Laboratory Procedure", "query": "procedure", "extras": "none"},
                {"id": "observations", "title": "Observations", "query": "observations", "extras": "schedule"},
            ],
            "layout": {"font_family": "Calibri", "font_size_pt": 12, "body_align": "left"},
            "template_type": "college",
            "source_kind": "college",
        },
    )
    assert saved.status_code == 200, saved.text
    template_id = saved.json()["template"]["id"]

    other = client.post(
        "/api/auth/register",
        json={"email": "phase2.reader@example.com", "name": "Phase Two", "password": "Report123"},
    )
    assert other.status_code == 200
    headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    visible = client.get("/api/templates", headers=headers)
    assert template_id not in {item["id"] for item in visible.json()["templates"]}
    assert client.delete(f"/api/templates/{template_id}", headers=headers).status_code == 404
    assert client.delete(f"/api/templates/{template_id}").status_code == 200


def test_production_rejects_placeholder_jwt_and_hides_demo_seed(client: TestClient):
    from app.config import Settings

    production = Settings(
        eventscribe_env="production",
        jwt_secret="eventscribe-local-dev-secret-change-in-production",
    )
    assert production.demo_seed_enabled is False
    with pytest.raises(RuntimeError):
        production.require_secure_jwt()

    configured = Settings(eventscribe_env="production", jwt_secret="p" * 40)
    configured.require_secure_jwt()
    assert configured.demo_seed_enabled is False

    development = Settings(
        eventscribe_env="development",
        jwt_secret="eventscribe-local-dev-secret-change-in-production",
    )
    development.require_secure_jwt()
    assert development.demo_seed_enabled is True

    previous = settings.eventscribe_env
    settings.eventscribe_env = "production"
    try:
        hidden = client.post("/api/events/seed-demo")
        assert hidden.status_code == 404
        registered = client.post(
            "/api/auth/register",
            json={"email": "prod.user@example.com", "name": "Prod User", "password": "Report123", "role": "admin"},
        )
        assert registered.status_code == 200
        assert registered.json()["user"]["role"] == "organizer"
        logged_in = client.post(
            "/api/auth/login",
            json={"email": "prod.user@example.com", "password": "Report123"},
        )
        assert logged_in.status_code == 200
        assert logged_in.json()["user"]["role"] == "organizer"
    finally:
        settings.eventscribe_env = previous
