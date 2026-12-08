import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse

from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from ..models import ReportDocumentModel, ReportGenerateRequest, ReportSaveRequest, SectionRegenerateRequest
from ..services.access import require_event, require_report
from ..services.html_renderer import render_report_html
from ..services.report_generator import generate_full_report, get_report_by_id, regenerate_report_section
from ..services.security import get_current_user

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("")
def list_reports(event_id: str | None = None, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        if user.get("role") == "admin":
            owner_sql = ""
            params: list = []
        else:
            owner_sql = " AND e.owner_user_id = ?"
            params = [user["id"]]
        if event_id:
            require_event(event_id, user)
            rows = conn.execute(
                f"""
                SELECT r.id, r.event_id, r.template_id, r.title, r.category, r.writing_style, r.report_length,
                       r.deliverable_type, r.provider_used, r.model_used, r.is_mock, r.status, r.readiness_snapshot,
                       r.current_version, r.created_at, r.updated_at, e.title AS event_title
                FROM reports r
                JOIN events e ON e.id = r.event_id
                WHERE r.event_id = ?{owner_sql}
                ORDER BY r.updated_at DESC
                """,
                (event_id, *params),
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT r.id, r.event_id, r.template_id, r.title, r.category, r.writing_style, r.report_length,
                       r.deliverable_type, r.provider_used, r.model_used, r.is_mock, r.status, r.readiness_snapshot,
                       r.current_version, r.created_at, r.updated_at, e.title AS event_title
                FROM reports r
                JOIN events e ON e.id = r.event_id
                WHERE 1 = 1{owner_sql}
                ORDER BY r.updated_at DESC
                """,
                params,
            ).fetchall()
    res = []
    for r in rows:
        d = dict(r)
        d["is_mock"] = bool(d["is_mock"])
        res.append(d)
    return {"reports": res}


@router.post("/generate")
def generate_report(payload: ReportGenerateRequest, user: dict = Depends(get_current_user)):
    require_event(payload.event_id, user)
    try:
        report = generate_full_report(
            event_id=payload.event_id,
            template_id=payload.template_id,
            writing_style=payload.writing_style,
            report_length=payload.report_length,
            deliverable_type=payload.deliverable_type,
            custom_instructions=payload.custom_instructions,
        )
        return {"report": report}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/{report_id}")
def get_report(report_id: str, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    try:
        return {"report": get_report_by_id(report_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{report_id}/preview-html", response_class=HTMLResponse)
def preview_report_html(report_id: str, audit: bool = False, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    try:
        rep = get_report_by_id(report_id)
        model = ReportDocumentModel(**rep["document_model"])
        return HTMLResponse(
            content=render_report_html(
                model,
                embed_base64=True,
                report_status=rep.get("status", "draft"),
                include_audit_appendix=audit,
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/{report_id}")
def save_report(report_id: str, payload: ReportSaveRequest, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    with db_session() as conn:
        existing = row_to_dict(conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone())
        if not existing:
            raise HTTPException(status_code=404, detail="Report not found")

        new_ver = int(existing["current_version"]) + 1
        now = utcnow_iso()
        new_title = payload.title or existing["title"]
        new_status = payload.status or existing["status"]

        for sec in payload.document_model.sections:
            sec.word_count = len(sec.content.split())

        doc_json = payload.document_model.model_dump_json()
        conn.execute(
            """
            UPDATE reports
            SET title = ?, status = ?, document_model_json = ?, current_version = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_title, new_status, doc_json, new_ver, now, report_id),
        )
        conn.execute(
            """
            INSERT INTO report_versions (id, report_id, version_number, change_note, document_model_json, provider_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), report_id, new_ver, payload.change_note, doc_json, existing["provider_used"], now),
        )
    return {"report": get_report_by_id(report_id)}


@router.post("/{report_id}/regenerate-section")
def regenerate_section(report_id: str, payload: SectionRegenerateRequest, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    try:
        rep = regenerate_report_section(
            report_id=report_id,
            section_id=payload.section_id,
            writing_style=payload.writing_style,
            instruction=payload.instruction,
            preview=payload.preview,
        )
        if payload.preview:
            return {"preview": rep}
        return {"report": rep}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/{report_id}/restore-version/{version_number}")
def restore_version(report_id: str, version_number: int, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    with db_session() as conn:
        ver = row_to_dict(
            conn.execute(
                "SELECT * FROM report_versions WHERE report_id = ? AND version_number = ?",
                (report_id, version_number),
            ).fetchone()
        )
        if not ver:
            raise HTTPException(status_code=404, detail="Version not found")
        rep = row_to_dict(conn.execute("SELECT current_version, provider_used FROM reports WHERE id = ?", (report_id,)).fetchone())
        new_ver = int(rep["current_version"]) + 1
        now = utcnow_iso()
        conn.execute(
            "UPDATE reports SET document_model_json = ?, current_version = ?, updated_at = ? WHERE id = ?",
            (ver["document_model_json"], new_ver, now, report_id),
        )
        conn.execute(
            """
            INSERT INTO report_versions (id, report_id, version_number, change_note, document_model_json, provider_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), report_id, new_ver, f"Restored from v{version_number}", ver["document_model_json"], rep["provider_used"], now),
        )
    return {"report": get_report_by_id(report_id)}


@router.delete("/{report_id}")
def delete_report(report_id: str, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    with db_session() as conn:
        if not conn.execute("SELECT id FROM reports WHERE id = ?", (report_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Report not found")
        conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    return {"deleted": True}
