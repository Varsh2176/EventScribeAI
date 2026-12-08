import uuid

from fastapi import APIRouter, Depends, HTTPException

from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from ..models import ContradictionResolve, FactCreate, FactUpdate
from ..services.access import require_contradiction, require_event, require_fact
from ..services.security import get_current_user
from ..services.verify_service import compute_readiness_and_missing, detect_contradictions

router = APIRouter(prefix="/api/verification", tags=["verification"])


@router.get("/{event_id}")
def get_verification_state(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        if not conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Event not found")
        facts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT f.*, d.filename AS source_filename
                FROM facts f
                LEFT JOIN documents d ON d.id = f.source_doc_id
                WHERE f.event_id = ?
                ORDER BY f.field_key ASC, f.confidence DESC
                """,
                (event_id,),
            ).fetchall()
        ]
        detect_contradictions(event_id)
        contradictions = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM contradictions WHERE event_id = ? ORDER BY status ASC, created_at DESC",
                (event_id,),
            ).fetchall()
        ]
    for c in contradictions:
        c["candidates"] = parse_json_col(c.pop("candidates_json", "[]"), [])
    readiness = compute_readiness_and_missing(event_id)
    return {
        "facts": facts,
        "contradictions": contradictions,
        "readiness": readiness,
    }


@router.post("/{event_id}/facts")
def add_verified_fact(event_id: str, payload: FactCreate, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        if not conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Event not found")
        fid = str(uuid.uuid4())
        now = utcnow_iso()
        conn.execute(
            """
            INSERT INTO facts (id, event_id, field_key, field_label, value, normalized_value, confidence,
                               source_doc_id, source_chunk_id, source_quote, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1.0, NULL, NULL, ?, 'verified', ?, ?)
            """,
            (fid, event_id, payload.field_key, payload.field_label, payload.value.strip(), payload.value.strip().lower(), payload.source_quote, now, now),
        )
        # Sync key fields onto event row if empty
        if payload.field_key in {"event_date", "venue", "organizer_name", "objectives"}:
            conn.execute(f"UPDATE events SET {payload.field_key} = ?, updated_at = ? WHERE id = ?", (payload.value.strip(), now, event_id))
    return get_verification_state(event_id, user)


@router.put("/facts/{fact_id}")
def update_fact(fact_id: str, payload: FactUpdate, user: dict = Depends(get_current_user)):
    fact_row = require_fact(fact_id, user)
    with db_session() as conn:
        fact = row_to_dict(conn.execute("SELECT * FROM facts WHERE id = ?", (fact_id,)).fetchone())
        if not fact:
            raise HTTPException(status_code=404, detail="Fact not found")
        now = utcnow_iso()
        conn.execute(
            "UPDATE facts SET value = ?, normalized_value = ?, status = ?, updated_at = ? WHERE id = ?",
            (payload.value.strip(), payload.value.strip().lower(), payload.status, now, fact_id),
        )
        if payload.status == "verified" and fact["field_key"] in {"event_date", "venue", "organizer_name", "objectives"}:
            conn.execute(
                f"UPDATE events SET {fact['field_key']} = ?, updated_at = ? WHERE id = ?",
                (payload.value.strip(), now, fact["event_id"]),
            )
    return get_verification_state(fact["event_id"], user)


@router.post("/contradictions/{contradiction_id}/resolve")
def resolve_contradiction(contradiction_id: str, payload: ContradictionResolve, user: dict = Depends(get_current_user)):
    require_contradiction(contradiction_id, user)
    with db_session() as conn:
        c = row_to_dict(conn.execute("SELECT * FROM contradictions WHERE id = ?", (contradiction_id,)).fetchone())
        if not c:
            raise HTTPException(status_code=404, detail="Contradiction not found")
        now = utcnow_iso()
        conn.execute(
            "UPDATE contradictions SET resolved_value = ?, status = 'resolved', updated_at = ? WHERE id = ?",
            (payload.resolved_value.strip(), now, contradiction_id),
        )
        if c["field_key"] in {"event_date", "venue", "organizer_name", "objectives"}:
            conn.execute(
                f"UPDATE events SET {c['field_key']} = ?, updated_at = ? WHERE id = ?",
                (payload.resolved_value.strip(), now, c["event_id"]),
            )
    return get_verification_state(c["event_id"], user)
