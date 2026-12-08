from fastapi import APIRouter, Depends, File, UploadFile

from ..models import TemplateSelectRequest, TemplateWriteRequest
from ..services.access import require_event
from ..services.security import get_current_user
from ..services.template_extract import extract_template_file
from ..services.template_service import (
    create_template,
    delete_template,
    duplicate_template,
    get_selection,
    list_templates,
    recommend_templates_for_event,
    select_template,
    set_favorite,
    update_template,
)

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("")
def get_all_templates(user: dict = Depends(get_current_user)):
    return {"templates": list_templates(user["id"])}


@router.get("/recommend/{event_id}")
def get_recommended_templates(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    return {"templates": recommend_templates_for_event(event_id, user["id"])}


@router.get("/selection/{event_id}")
def read_selection(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    return get_selection(user["id"], event_id)


@router.post("/select")
def choose_template(payload: TemplateSelectRequest, user: dict = Depends(get_current_user)):
    require_event(payload.event_id, user)
    return select_template(user["id"], payload.event_id, payload.template_id)


@router.post("/extract")
async def extract_college_template(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    data = await file.read()
    draft = extract_template_file(file.filename or "template.docx", data)
    draft["owner_user_id"] = user["id"]
    return {"draft": draft}


@router.post("")
def save_template(payload: TemplateWriteRequest, user: dict = Depends(get_current_user)):
    return {"template": create_template(user["id"], payload.model_dump())}


@router.put("/{template_id}")
def edit_template(template_id: str, payload: TemplateWriteRequest, user: dict = Depends(get_current_user)):
    return {"template": update_template(user["id"], template_id, payload.model_dump())}


@router.post("/{template_id}/duplicate")
def copy_template(template_id: str, user: dict = Depends(get_current_user)):
    return {"template": duplicate_template(user["id"], template_id)}


@router.delete("/{template_id}")
def remove_template(template_id: str, user: dict = Depends(get_current_user)):
    delete_template(user["id"], template_id)
    return {"deleted": True}


@router.post("/{template_id}/favorite")
def favorite_template(template_id: str, user: dict = Depends(get_current_user)):
    return set_favorite(user["id"], template_id, True)


@router.delete("/{template_id}/favorite")
def unfavorite_template(template_id: str, user: dict = Depends(get_current_user)):
    return set_favorite(user["id"], template_id, False)
