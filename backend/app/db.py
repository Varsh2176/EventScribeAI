import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

from .config import settings


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session() -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'organizer',
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    department TEXT DEFAULT '',
    institution TEXT DEFAULT '',
    event_date TEXT DEFAULT '',
    end_date TEXT DEFAULT '',
    venue TEXT DEFAULT '',
    mode TEXT DEFAULT 'Offline',
    organizer_name TEXT DEFAULT '',
    coordinator_email TEXT DEFAULT '',
    target_audience TEXT DEFAULT '',
    objectives TEXT DEFAULT '',
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    readiness_score INTEGER NOT NULL DEFAULT 0,
    branding_json TEXT NOT NULL DEFAULT '{}',
    analytics_json TEXT NOT NULL DEFAULT '{}',
    is_demo INTEGER NOT NULL DEFAULT 0,
    owner_user_id TEXT DEFAULT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    doc_category TEXT NOT NULL DEFAULT 'general',
    classification_confidence REAL NOT NULL DEFAULT 0.0,
    file_hash TEXT NOT NULL,
    phash TEXT DEFAULT '',
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    duplicate_of TEXT DEFAULT NULL,
    page_count INTEGER NOT NULL DEFAULT 1,
    char_count INTEGER NOT NULL DEFAULT 0,
    masked_pii_count INTEGER NOT NULL DEFAULT 0,
    extracted_text TEXT DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    source_label TEXT NOT NULL,
    page_or_row TEXT DEFAULT '',
    text TEXT NOT NULL,
    masked_text TEXT NOT NULL,
    token_estimate INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    field_label TEXT NOT NULL,
    value TEXT NOT NULL,
    normalized_value TEXT DEFAULT '',
    confidence REAL NOT NULL DEFAULT 0.0,
    source_doc_id TEXT DEFAULT NULL,
    source_chunk_id TEXT DEFAULT NULL,
    source_quote TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'extracted',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contradictions (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    field_label TEXT NOT NULL,
    candidates_json TEXT NOT NULL,
    resolved_value TEXT DEFAULT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS templates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    description TEXT NOT NULL,
    categories_json TEXT NOT NULL,
    writing_style TEXT NOT NULL DEFAULT 'academic',
    default_length TEXT NOT NULL DEFAULT 'standard',
    sections_json TEXT NOT NULL,
    branding_defaults_json TEXT NOT NULL DEFAULT '{}',
    is_builtin INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS template_favorites (
    user_id TEXT NOT NULL,
    template_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, template_id)
);

CREATE TABLE IF NOT EXISTS template_selections (
    user_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    template_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, event_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    template_id TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    writing_style TEXT NOT NULL DEFAULT 'academic',
    report_length TEXT NOT NULL DEFAULT 'standard',
    deliverable_type TEXT NOT NULL DEFAULT 'full_report',
    provider_used TEXT NOT NULL DEFAULT 'mock',
    model_used TEXT NOT NULL DEFAULT 'mock-deterministic-v1',
    is_mock INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'draft',
    document_model_json TEXT NOT NULL,
    missing_fields_json TEXT NOT NULL DEFAULT '[]',
    readiness_snapshot INTEGER NOT NULL DEFAULT 0,
    current_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS report_versions (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    change_note TEXT NOT NULL DEFAULT 'Saved draft',
    document_model_json TEXT NOT NULL,
    provider_used TEXT NOT NULL DEFAULT 'mock',
    created_at TEXT NOT NULL,
    FOREIGN KEY (report_id) REFERENCES reports(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS usage_logs (
    id TEXT PRIMARY KEY,
    event_id TEXT DEFAULT NULL,
    report_id TEXT DEFAULT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    operation TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ok',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    event_id TEXT DEFAULT NULL,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    progress INTEGER NOT NULL DEFAULT 0,
    message TEXT DEFAULT '',
    result_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def init_db() -> None:
    settings.data_path
    settings.uploads_dir
    settings.exports_dir
    settings.vectors_dir
    settings.charts_dir
    with db_session() as conn:
        conn.executescript(SCHEMA_SQL)
        event_cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
        if "owner_user_id" not in event_cols:
            conn.execute("ALTER TABLE events ADD COLUMN owner_user_id TEXT")
        template_cols = {row[1] for row in conn.execute("PRAGMA table_info(templates)").fetchall()}
        for column, declaration in (
            ("owner_user_id", "TEXT"),
            ("source_kind", "TEXT DEFAULT 'standard'"),
            ("layout_json", "TEXT DEFAULT '{}'"),
            ("sample_json", "TEXT DEFAULT '{}'"),
        ):
            if column not in template_cols:
                conn.execute(f"ALTER TABLE templates ADD COLUMN {column} {declaration}")
        # Ensure default app settings exist
        defaults = {
            "llm_provider": settings.llm_provider,
            "groq_model": settings.groq_model,
            "ollama_base_url": settings.ollama_base_url,
            "ollama_model": settings.ollama_model,
            "institution_name": "Department of Computer Science & Engineering",
            "header_text": "Official Institutional Event Documentation",
            "footer_text": "Generated with EventScribe AI — Evidence-Grounded Report",
            "primary_color": "#1E3A5F",
            "accent_color": "#2B6CB0",
        }
        now = utcnow_iso()
        for k, v in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (k, v, now),
            )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def parse_json_col(val: str | None, fallback: Any) -> Any:
    if not val:
        return fallback
    try:
        return json.loads(val)
    except Exception:
        return fallback
