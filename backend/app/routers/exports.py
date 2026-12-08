from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..services.access import require_event, require_report
from ..services.security import get_current_user
from ..services.export_service import (
    create_workspace_backup_zip,
    export_complete_documentation_zip,
    export_report_docx,
    export_report_pdf,
    restore_workspace_backup_zip,
)

router = APIRouter(prefix="/api/exports", tags=["exports"])


@router.get("/report/{report_id}/docx")
def download_docx(report_id: str, audit: bool = False, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    try:
        path = export_report_docx(report_id, include_audit_appendix=audit)
        return FileResponse(
            path=str(path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=f"EventScribe_Report_{report_id[:8]}.docx",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/report/{report_id}/pdf")
def download_pdf(report_id: str, audit: bool = False, user: dict = Depends(get_current_user)):
    require_report(report_id, user)
    try:
        path = export_report_pdf(report_id, include_audit_appendix=audit)
        return FileResponse(
            path=str(path),
            media_type="application/pdf",
            filename=f"EventScribe_Report_{report_id[:8]}.pdf",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/event/{event_id}/zip")
def download_complete_zip(event_id: str, report_id: str | None = None, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    if report_id:
        require_report(report_id, user)
    try:
        path = export_complete_documentation_zip(event_id, report_id)
        return FileResponse(
            path=str(path),
            media_type="application/zip",
            filename=f"EventScribe_Bundle_{event_id[:8]}.zip",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/backup")
def download_workspace_backup(user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only an administrator can download the full workspace backup")
    path = create_workspace_backup_zip()
    return FileResponse(
        path=str(path),
        media_type="application/zip",
        filename="eventscribe_workspace_backup.zip",
    )


@router.post("/restore")
async def upload_workspace_restore(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only an administrator can restore a workspace backup")
    content = await file.read()
    res = restore_workspace_backup_zip(content)
    return {"restored": True, **res}
