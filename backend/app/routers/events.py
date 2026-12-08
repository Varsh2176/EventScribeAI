import json
import shutil
import uuid

from fastapi import APIRouter, Depends, HTTPException

from ..config import settings
from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from ..models import EventCreate, EventUpdate
from ..services.access import can_access_owner, require_event
from ..services.security import get_current_user
from ..services.seed import seed_demo_data
from ..services.verify_service import compute_readiness_and_missing

router = APIRouter(prefix="/api/events", tags=["events"])


def _hydrate_event(row: dict) -> dict:
    row["branding"] = parse_json_col(row.pop("branding_json", "{}"), {})
    row["analytics"] = parse_json_col(row.pop("analytics_json", "{}"), {})
    row["is_demo"] = bool(row.get("is_demo", 0))
    return row


@router.get("")
def list_events(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        if user.get("role") == "admin":
            rows = conn.execute(
                """
                SELECT e.*,
                       (SELECT COUNT(*) FROM documents d WHERE d.event_id = e.id AND d.is_duplicate = 0) AS doc_count,
                       (SELECT COUNT(*) FROM reports r WHERE r.event_id = e.id) AS report_count
                FROM events e
                ORDER BY e.updated_at DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT e.*,
                       (SELECT COUNT(*) FROM documents d WHERE d.event_id = e.id AND d.is_duplicate = 0) AS doc_count,
                       (SELECT COUNT(*) FROM reports r WHERE r.event_id = e.id) AS report_count
                FROM events e
                WHERE e.owner_user_id = ?
                ORDER BY e.updated_at DESC
                """,
                (user["id"],),
            ).fetchall()
    return {"events": [_hydrate_event(dict(r)) for r in rows if can_access_owner(dict(r).get("owner_user_id"), user)]}


@router.post("")
def create_event(payload: EventCreate, user: dict = Depends(get_current_user)):
    event_id = str(uuid.uuid4())
    now = utcnow_iso()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO events (id, title, category, department, institution, event_date, end_date, venue, mode,
                                organizer_name, coordinator_email, target_audience, objectives, description,
                                status, readiness_score, branding_json, analytics_json, is_demo, owner_user_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 0, ?, '{}', 0, ?, ?, ?)
            """,
            (
                event_id,
                payload.title.strip(),
                payload.category,
                payload.department,
                payload.institution,
                payload.event_date,
                payload.end_date,
                payload.venue,
                payload.mode,
                payload.organizer_name,
                payload.coordinator_email,
                payload.target_audience,
                payload.objectives,
                payload.description,
                payload.branding.model_dump_json(),
                user["id"],
                now,
                now,
            ),
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
        if "owner_id" in cols:
            conn.execute("UPDATE events SET owner_id = ? WHERE id = ?", (user["id"], event_id))
    compute_readiness_and_missing(event_id)
    return get_event(event_id, user)


@router.post("/seed-demo")
def trigger_demo_seed(user: dict = Depends(get_current_user)):
    if not settings.demo_seed_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    res = seed_demo_data(force=True, owner_user_id=user["id"])
    return {"seeded": True, **(res or {})}


@router.get("/{event_id}")
def get_event(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Event not found")
        docs = [
            dict(r)
            for r in conn.execute("SELECT id, filename, file_type, doc_category, classification_confidence, is_duplicate, page_count, char_count, masked_pii_count, created_at FROM documents WHERE event_id = ? ORDER BY created_at DESC", (event_id,)).fetchall()
        ]
        reports = [
            dict(r)
            for r in conn.execute("SELECT id, title, category, writing_style, report_length, deliverable_type, provider_used, model_used, is_mock, status, current_version, created_at, updated_at FROM reports WHERE event_id = ? ORDER BY updated_at DESC", (event_id,)).fetchall()
        ]
    event = _hydrate_event(row)
    readiness = compute_readiness_and_missing(event_id)
    event["documents"] = docs
    event["reports"] = reports
    event["readiness"] = readiness
    return {"event": event}


@router.put("/{event_id}")
def update_event(event_id: str, payload: EventUpdate, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        existing = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        if not existing:
            raise HTTPException(status_code=404, detail="Event not found")

        updates = payload.model_dump(exclude_unset=True)
        if "branding" in updates and updates["branding"] is not None:
            updates["branding_json"] = json.dumps(updates.pop("branding"))
        else:
            updates.pop("branding", None)

        if updates:
            updates["updated_at"] = utcnow_iso()
            cols = ", ".join(f"{k} = ?" for k in updates)
            vals = list(updates.values()) + [event_id]
            conn.execute(f"UPDATE events SET {cols} WHERE id = ?", vals)

    compute_readiness_and_missing(event_id)
    return get_event(event_id, user)


@router.delete("/{event_id}")
def delete_event(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        existing = row_to_dict(conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone())
        if not existing:
            raise HTTPException(status_code=404, detail="Event not found")
        conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
    upload_dir = settings.uploads_dir / event_id
    if upload_dir.exists():
        shutil.rmtree(upload_dir, ignore_errors=True)
    vec_file = settings.vectors_dir / f"{event_id}.faiss"
    if vec_file.exists():
        vec_file.unlink()
    return {"deleted": True, "event_id": event_id}
