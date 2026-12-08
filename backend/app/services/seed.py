import json
from pathlib import Path
import uuid

from PIL import Image, ImageDraw

from ..config import settings
from ..db import db_session, utcnow_iso
from .analytics_service import compute_event_analytics
from .classifier import classify_document, extract_facts_from_text
from .parser import extract_document_content
from .security import hash_password, mask_sensitive_text
from .verify_service import compute_readiness_and_missing, detect_contradictions
from .vector_store import vector_store


def assign_unowned_events() -> None:
    """Keeps older owner_id values, then gives still-unowned events to the original organizer."""
    with db_session() as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
        if "owner_id" in cols:
            conn.execute(
                """
                UPDATE events
                SET owner_user_id = owner_id
                WHERE owner_id IS NOT NULL AND trim(owner_id) != ''
                  AND (owner_user_id IS NULL OR trim(owner_user_id) = '' OR owner_user_id != owner_id)
                """
            )
        org = conn.execute("SELECT id FROM users WHERE email = ?", ("organizer@eventscribe.local",)).fetchone()
        if not org:
            return
        conn.execute(
            "UPDATE events SET owner_user_id = ? WHERE owner_user_id IS NULL OR trim(owner_user_id) = ''",
            (org["id"],),
        )
        if "owner_id" in cols:
            conn.execute(
                "UPDATE events SET owner_id = owner_user_id WHERE owner_user_id IS NOT NULL AND (owner_id IS NULL OR trim(owner_id) = '')",
            )


def seed_demo_data(force: bool = False, owner_user_id: str | None = None) -> dict[str, str] | None:
    """Seeds default Organizer/Admin accounts and one complete synthetic Workshop event on first launch."""
    now = utcnow_iso()
    with db_session() as conn:
        # 1. Seed default users
        if not conn.execute("SELECT id FROM users WHERE email = 'organizer@eventscribe.local'").fetchone():
            conn.execute(
                "INSERT INTO users (id, email, name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), "organizer@eventscribe.local", "Dr. Ananya Rao", "organizer", hash_password("demo1234"), now),
            )
        if not conn.execute("SELECT id FROM users WHERE email = 'admin@eventscribe.local'").fetchone():
            conn.execute(
                "INSERT INTO users (id, email, name, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), "admin@eventscribe.local", "Institutional Admin", "admin", hash_password("admin1234"), now),
            )

        if not force:
            existing_event = conn.execute("SELECT id FROM events LIMIT 1").fetchone()
            if existing_event:
                return None

    event_id = str(uuid.uuid4())
    event_upload_dir = settings.uploads_dir / event_id
    event_upload_dir.mkdir(parents=True, exist_ok=True)

    # Create synthetic demo source files
    brief_path = event_upload_dir / "workshop_brochure_brief.txt"
    brief_path.write_text(
        "DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING\n"
        "Two-Day Hands-On Workshop on Applied Machine Learning & RAG Systems\n"
        "Event Date: 2026-10-15\n"
        "Venue: Turing Innovation Lab, Block C\n"
        "Coordinator: Dr. Ananya Rao\n"
        "Speaker: Mr. Rohan Deshmukh, Senior ML Architect, OpenCompute Labs\n"
        "Duration: 12 Hours (2 Days)\n"
        "Objective: Equip undergraduate and postgraduate engineering students with practical skills in vector embeddings, FAISS retrieval, and verifiable document intelligence.\n"
        "Target Audience: Third-year and final-year B.Tech CSE & AI/DS students.\n",
        encoding="utf-8",
    )

    schedule_path = event_upload_dir / "session_schedule.txt"
    schedule_path.write_text(
        "Workshop Schedule - 2026-10-15 & 2026-10-16\n"
        "09:30 AM - 10:15 AM: Inauguration and Keynote on Retrieval-Augmented Generation\n"
        "10:15 AM - 12:30 PM: Lab 1 - Document Chunking, Embeddings, and FAISS Indexing\n"
        "01:30 PM - 04:00 PM: Lab 2 - Building Citation-Grounded Report Pipelines\n"
        "10:00 AM - 01:00 PM: Day 2 Capstone Mini-Project & Evaluation\n"
        "02:00 PM - 03:30 PM: Feedback Collection, Certificate Distribution, and Valedictory\n",
        encoding="utf-8",
    )

    attendance_path = event_upload_dir / "attendance_sheet.csv"
    attendance_path.write_text(
        "RollNo,Name,Department,Year,Status\n"
        "CS2101,Aarav Sharma,CSE,3rd Year,Present\n"
        "CS2102,Diya Patel,CSE,3rd Year,Present\n"
        "CS2103,Kabir Verma,CSE,4th Year,Present\n"
        "AI2201,Meera Nair,AI&DS,3rd Year,Present\n"
        "AI2202,Siddharth Joshi,AI&DS,3rd Year,Present\n"
        "IT2104,Neha Kulkarni,IT,4th Year,Present\n"
        "IT2105,Vikram Singh,IT,3rd Year,Absent\n"
        "EC2108,Priya Menon,ECE,4th Year,Present\n"
        "CS2109,Ritesh Gupta,CSE,3rd Year,Present\n"
        "AI2205,Tanvi Iyer,AI&DS,4th Year,Present\n",
        encoding="utf-8",
    )

    feedback_path = event_upload_dir / "participant_feedback.csv"
    feedback_path.write_text(
        "Participant,Rating,Comments\n"
        "P1,5,Excellent hands-on FAISS lab and clear explanation of citation grounding.\n"
        "P2,5,Very practical workshop! Loved building a real RAG pipeline without fabricated outputs.\n"
        "P3,4,Good pacing and helpful mentors. Would appreciate 30 more minutes for debugging.\n"
        "P4,5,Best technical session this semester. Resource person answered every architecture question.\n"
        "P5,4,Informative slides and clean datasets. Lab Wi-Fi was slightly slow at the start.\n"
        "P6,5,Loved how Python analytics and VADER sentiment were demonstrated clearly.\n",
        encoding="utf-8",
    )

    # Generate a clean synthetic event photo
    photo_path = event_upload_dir / "workshop_session_photo.png"
    img = Image.new("RGB", (800, 450), color=(240, 244, 248))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 760, 410], outline=(30, 58, 95), width=4)
    draw.rectangle([40, 40, 760, 120], fill=(30, 58, 95))
    draw.text((70, 70), "Applied ML & RAG Systems Workshop - Turing Lab", fill=(255, 255, 255))
    draw.text((70, 180), "Synthetic Demo Event Evidence Image (EventScribe AI)", fill=(45, 55, 72))
    draw.text((70, 220), "Date: 2026-10-15  |  Verified Present: 9 / 10 Participants", fill=(45, 55, 72))
    img.save(photo_path)

    branding = {
        "institution_name": "Department of Computer Science & Engineering",
        "primary_color": "#1E3A5F",
        "accent_color": "#2B6CB0",
        "font_family": "Georgia",
        "header_text": "Official Institutional Event Report",
        "footer_text": "Verified Event Documentation · EventScribe AI",
        "signature_left_label": "Event Coordinator",
        "signature_left_name": "Dr. Ananya Rao",
        "signature_right_label": "Head of Department",
        "signature_right_name": "Prof. S. Krishnan",
    }

    with db_session() as conn:
        owner = owner_user_id
        if not owner:
            org = conn.execute("SELECT id FROM users WHERE email = ?", ("organizer@eventscribe.local",)).fetchone()
            owner = org["id"] if org else None
        conn.execute(
            """
            INSERT INTO events (id, title, category, department, institution, event_date, end_date, venue, mode,
                                organizer_name, coordinator_email, target_audience, objectives, description,
                                status, readiness_score, branding_json, analytics_json, is_demo, owner_user_id, created_at, updated_at)
            VALUES (?, ?, 'workshop', ?, ?, '2026-10-15', '2026-10-16', ?, 'Offline', ?, ?, ?, ?, ?, 'ready', 0, ?, '{}', 1, ?, ?, ?)
            """,
            (
                event_id,
                "Hands-On Workshop on Applied Machine Learning & RAG Systems",
                "Computer Science & Engineering",
                "National Institute of Technology (Demo Campus)",
                "Turing Innovation Lab, Block C",
                "Dr. Ananya Rao",
                "organizer@eventscribe.local",
                "3rd & 4th Year B.Tech CSE, AI&DS, IT Students",
                "Equip students with practical skills in vector embeddings, FAISS retrieval, and verifiable document intelligence.",
                "Two-day intensive workshop combining lectures and lab implementation with live participant datasets.",
                json.dumps(branding),
                owner,
                now,
                now,
            ),
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
        if owner and "owner_id" in cols:
            conn.execute("UPDATE events SET owner_id = ? WHERE id = ?", (owner, event_id))

    for fpath in [brief_path, schedule_path, attendance_path, feedback_path, photo_path]:
        _ingest_seeded_file(event_id, fpath)

    vector_store.rebuild_event_index(event_id)
    compute_event_analytics(event_id)
    detect_contradictions(event_id)
    compute_readiness_and_missing(event_id)
    return {"event_id": event_id}


def _ingest_seeded_file(event_id: str, fpath: Path) -> None:
    parsed = extract_document_content(fpath, fpath.name)
    doc_cat, conf = classify_document(fpath.name, parsed["extracted_text"], parsed["file_type"])
    doc_id = str(uuid.uuid4())
    now = utcnow_iso()
    _, total_pii = mask_sensitive_text(parsed["extracted_text"])

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO documents (id, event_id, filename, stored_path, file_type, doc_category, classification_confidence,
                                   file_hash, phash, is_duplicate, duplicate_of, page_count, char_count, masked_pii_count,
                                   extracted_text, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                event_id,
                fpath.name,
                str(fpath),
                parsed["file_type"],
                doc_cat,
                conf,
                parsed["file_hash"],
                parsed["phash"],
                parsed["page_count"],
                len(parsed["extracted_text"]),
                total_pii,
                parsed["extracted_text"],
                json.dumps(parsed["metadata"]),
                now,
            ),
        )
        first_chunk_id = None
        for idx, ch in enumerate(parsed["chunks"]):
            cid = str(uuid.uuid4())
            if first_chunk_id is None:
                first_chunk_id = cid
            masked_txt, _ = mask_sensitive_text(ch["text"])
            conn.execute(
                """
                INSERT INTO chunks (id, event_id, document_id, chunk_index, source_label, page_or_row, text, masked_text, token_estimate, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (cid, event_id, doc_id, idx, fpath.name, ch.get("page_or_row", ""), ch["text"], masked_txt, len(ch["text"].split()), now),
            )

        facts = extract_facts_from_text(parsed["extracted_text"], fpath.name, doc_id, first_chunk_id)
        for f in facts:
            conn.execute(
                """
                INSERT INTO facts (id, event_id, field_key, field_label, value, normalized_value, confidence,
                                   source_doc_id, source_chunk_id, source_quote, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'verified', ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    event_id,
                    f["field_key"],
                    f["field_label"],
                    f["value"],
                    f["normalized_value"],
                    f["confidence"],
                    f["source_doc_id"],
                    f["source_chunk_id"],
                    f["source_quote"],
                    now,
                    now,
                ),
            )
