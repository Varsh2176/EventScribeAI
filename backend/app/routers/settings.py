from fastapi import APIRouter, Depends

from ..config import settings
from ..db import db_session, utcnow_iso
from ..models import ProviderTestRequest, SettingsUpdate
from ..services.embedder import embedder
from ..services.security import get_current_user
from ..services.llm_provider import check_ollama_status, fetch_groq_models, test_provider_connection

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        s_map = {r["key"]: r["value"] for r in rows}

        usage_rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM usage_logs ORDER BY created_at DESC LIMIT 50").fetchall()
        ]
        agg = conn.execute(
            """
            SELECT COUNT(*) AS total_calls,
                   COALESCE(SUM(input_tokens), 0) AS total_input_tokens,
                   COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                   COALESCE(SUM(estimated_cost_usd), 0.0) AS total_cost_usd
            FROM usage_logs
            WHERE provider IN ('groq', 'ollama')
            """
        ).fetchone()

    raw_key = (s_map.get("groq_api_key") or settings.groq_api_key).strip()
    has_key = bool(raw_key)
    masked_key = ""
    if raw_key:
        masked_key = raw_key[:6] + "..." + raw_key[-4:] if len(raw_key) > 10 else "***configured***"

    available_models, models_source = fetch_groq_models(raw_key)
    ollama_url = s_map.get("ollama_base_url", settings.ollama_base_url)
    ollama_status = check_ollama_status(ollama_url)

    active_provider = s_map.get("llm_provider", settings.llm_provider)
    if active_provider == "grok":
        active_provider = "groq"

    return {
        "llm_provider": active_provider,
        "groq_model": s_map.get("groq_model", settings.groq_model),
        "has_api_key": has_key,
        "masked_api_key": masked_key,
        "models_source": models_source,
        "available_models": available_models,
        "ollama_base_url": ollama_url,
        "ollama_model": s_map.get("ollama_model", settings.ollama_model),
        "ollama_status": ollama_status,
        "branding": {
            "institution_name": s_map.get("institution_name", ""),
            "header_text": s_map.get("header_text", ""),
            "footer_text": s_map.get("footer_text", ""),
            "primary_color": s_map.get("primary_color", "#1E3A5F"),
            "accent_color": s_map.get("accent_color", "#2B6CB0"),
        },
        "embedding_mode": embedder.status,
        "ai_usage_summary": dict(agg) if agg else {},
        "recent_usage_logs": usage_rows,
    }


@router.get("/groq-models")
def get_groq_models(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = 'groq_api_key'").fetchone()
    raw_key = ((row["value"] if row else "") or settings.groq_api_key).strip()
    models, source = fetch_groq_models(raw_key)
    return {"models": models, "source": source}


@router.get("/ollama-status")
def get_ollama_status(base_url: str | None = None, user: dict = Depends(get_current_user)):
    return check_ollama_status(base_url)


@router.post("/test-connection")
def test_connection(payload: ProviderTestRequest, user: dict = Depends(get_current_user)):
    return test_provider_connection(
        provider=payload.provider,
        groq_api_key=payload.groq_api_key,
        groq_model=payload.groq_model,
        ollama_base_url=payload.ollama_base_url,
        ollama_model=payload.ollama_model,
    )


@router.put("")
def update_settings(payload: SettingsUpdate, user: dict = Depends(get_current_user)):
    now = utcnow_iso()
    updates = payload.model_dump(exclude_unset=True)
    with db_session() as conn:
        for k, v in updates.items():
            if v is None:
                continue
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (k, str(v), now),
            )
    return get_settings()
