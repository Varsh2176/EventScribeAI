from fastapi import APIRouter, Depends

from ..services.access import require_event
from ..services.analytics_service import compute_event_analytics
from ..services.security import get_current_user
from ..services.verify_service import compute_readiness_and_missing

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.post("/{event_id}/compute")
def recompute_analytics(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    analytics = compute_event_analytics(event_id)
    readiness = compute_readiness_and_missing(event_id)
    return {"analytics": analytics, "readiness": readiness}


@router.get("/{event_id}")
def get_analytics(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    return {"analytics": compute_event_analytics(event_id)}
