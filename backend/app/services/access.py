from fastapi import HTTPException

from ..db import db_session, row_to_dict


def can_access_owner(owner_user_id: str | None, user: dict) -> bool:
    if user.get("role") == "admin":
        return True
    return bool(owner_user_id) and owner_user_id == user["id"]


def require_event(event_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
    if not row or not can_access_owner(row.get("owner_user_id"), user):
        raise HTTPException(status_code=404, detail="Event not found")
    return row


def require_report(report_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(
            conn.execute(
                """
                SELECT r.id, r.event_id, e.owner_user_id
                FROM reports r
                JOIN events e ON e.id = r.event_id
                WHERE r.id = ?
                """,
                (report_id,),
            ).fetchone()
        )
    if not row or not can_access_owner(row.get("owner_user_id"), user):
        raise HTTPException(status_code=404, detail="Report not found")
    return row


def require_document(doc_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(
            conn.execute(
                """
                SELECT d.*, e.owner_user_id
                FROM documents d
                JOIN events e ON e.id = d.event_id
                WHERE d.id = ?
                """,
                (doc_id,),
            ).fetchone()
        )
    if not row or not can_access_owner(row.get("owner_user_id"), user):
        raise HTTPException(status_code=404, detail="Document not found")
    return row


def require_chunk(chunk_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, event_id FROM chunks WHERE id = ?", (chunk_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Evidence chunk not found")
    require_event(row["event_id"], user)
    return row


def require_fact(fact_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM facts WHERE id = ?", (fact_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Fact not found")
    require_event(row["event_id"], user)
    return row


def require_contradiction(contradiction_id: str, user: dict) -> dict:
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM contradictions WHERE id = ?", (contradiction_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Contradiction not found")
    require_event(row["event_id"], user)
    return row
