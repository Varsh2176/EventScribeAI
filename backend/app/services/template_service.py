"""Standard, college, and custom templates. Recommendations use category and evidence, not a match score."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from fastapi import HTTPException

from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from .template_catalog import BUILTIN_TEMPLATES

CATALOG_SLUGS = {tpl["slug"] for tpl in BUILTIN_TEMPLATES}

ALLOWED_EXTRAS = {"none", "schedule", "attendance", "feedback", "photos"}
ALLOWED_FONTS = {"Times New Roman", "Georgia", "Calibri", "Cambria", "Arial", "Helvetica"}
ALLOWED_STYLES = {"academic", "technical", "executive"}
ALLOWED_LENGTHS = {"concise", "standard", "detailed"}
FORMAT_KEYS = {
    "theme",
    "font_family",
    "font_size_pt",
    "text_color",
    "body_align",
    "line_spacing",
    "space_after_pt",
    "page_size",
    "orientation",
    "margin_top_in",
    "margin_bottom_in",
    "margin_left_in",
    "margin_right_in",
    "border",
    "border_color",
    "border_width_pt",
    "border_line",
    "accent_color",
    "heading1_size_pt",
    "heading2_size_pt",
    "title_size_pt",
    "title_align",
    "header_institution",
    "header_department",
    "header_text",
    "footer_text",
    "show_page_numbers",
    "page_number_align",
}


def seed_builtin_templates() -> None:
    now = utcnow_iso()
    with db_session() as conn:
        for tpl in BUILTIN_TEMPLATES:
            payload = (
                tpl["name"],
                tpl["description"],
                json.dumps(tpl["categories"]),
                tpl["writing_style"],
                tpl["default_length"],
                json.dumps(tpl["sections"]),
                json.dumps(tpl["branding_defaults"]),
                json.dumps(tpl["layout"]),
                json.dumps(tpl["sample"]),
                tpl["slug"],
            )
            existing = conn.execute("SELECT id FROM templates WHERE slug = ?", (tpl["slug"],)).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO templates (
                        id, name, slug, description, categories_json, writing_style, default_length,
                        sections_json, branding_defaults_json, is_builtin, created_at,
                        owner_user_id, source_kind, layout_json, sample_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, NULL, 'standard', ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        tpl["name"],
                        tpl["slug"],
                        tpl["description"],
                        json.dumps(tpl["categories"]),
                        tpl["writing_style"],
                        tpl["default_length"],
                        json.dumps(tpl["sections"]),
                        json.dumps(tpl["branding_defaults"]),
                        now,
                        json.dumps(tpl["layout"]),
                        json.dumps(tpl["sample"]),
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE templates
                    SET name = ?, description = ?, categories_json = ?, writing_style = ?, default_length = ?,
                        sections_json = ?, branding_defaults_json = ?, layout_json = ?, sample_json = ?,
                        source_kind = 'standard'
                    WHERE slug = ? AND is_builtin = 1
                    """,
                    payload,
                )
        slugs = tuple(tpl["slug"] for tpl in BUILTIN_TEMPLATES)
        placeholders = ",".join("?" for _ in slugs)
        conn.execute(
            f"""
            DELETE FROM templates
            WHERE is_builtin = 1
              AND slug NOT IN ({placeholders})
              AND id NOT IN (SELECT template_id FROM reports WHERE template_id IS NOT NULL)
            """,
            slugs,
        )


def _visible_clause() -> str:
    return "(is_builtin = 1 OR owner_user_id = ?)"


def _hydrate(row: dict[str, Any], favorite_ids: set[str], selected_id: str | None = None) -> dict[str, Any]:
    item = dict(row)
    item["categories"] = parse_json_col(item.pop("categories_json", None), [])
    item["sections"] = parse_json_col(item.pop("sections_json", None), [])
    item["branding_defaults"] = parse_json_col(item.pop("branding_defaults_json", None), {})
    item["layout"] = parse_json_col(item.pop("layout_json", None), {})
    item["sample"] = parse_json_col(item.pop("sample_json", None), {})
    item["is_builtin"] = bool(item.get("is_builtin"))
    item["is_favorite"] = item["id"] in favorite_ids
    item["previously_selected"] = bool(selected_id and item["id"] == selected_id)
    item["template_type"] = (item["layout"] or {}).get("template_type") or item.get("source_kind") or "standard"
    item["source_kind"] = item.get("source_kind") or ("standard" if item["is_builtin"] else "custom")
    return item


def _favorites(conn, user_id: str) -> set[str]:
    rows = conn.execute("SELECT template_id FROM template_favorites WHERE user_id = ?", (user_id,)).fetchall()
    return {row["template_id"] for row in rows}


def _load_visible(user_id: str, template_id: str | None = None) -> dict[str, Any] | None:
    with db_session() as conn:
        favorites = _favorites(conn, user_id)
        if template_id:
            row = row_to_dict(
                conn.execute(
                    f"SELECT * FROM templates WHERE id = ? AND {_visible_clause()}",
                    (template_id, user_id),
                ).fetchone()
            )
            return _hydrate(row, favorites) if row else None
        rows = conn.execute(
            f"SELECT * FROM templates WHERE {_visible_clause()} ORDER BY is_builtin DESC, name ASC",
            (user_id,),
        ).fetchall()
        visible = []
        for row in rows:
            item = dict(row)
            if item.get("is_builtin") and item.get("slug") not in CATALOG_SLUGS:
                continue
            visible.append(_hydrate(item, favorites))
        return visible


def list_templates(user_id: str) -> list[dict[str, Any]]:
    listed = _load_visible(user_id)
    return listed if isinstance(listed, list) else []


def recommend_templates_for_event(event_id: str, user_id: str) -> list[dict[str, Any]]:
    templates = list_templates(user_id)
    with db_session() as conn:
        event = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        docs = [
            dict(row)
            for row in conn.execute(
                "SELECT doc_category FROM documents WHERE event_id = ? AND is_duplicate = 0",
                (event_id,),
            ).fetchall()
        ]
        selected = conn.execute(
            "SELECT template_id FROM template_selections WHERE user_id = ? AND event_id = ?",
            (user_id, event_id),
        ).fetchone()
    if not event:
        return templates

    category = event.get("category") or "workshop"
    category_label = category.replace("_", " ")
    analytics = parse_json_col(event.get("analytics_json"), {})
    doc_cats = {doc["doc_category"] for doc in docs}
    selected_id = selected["template_id"] if selected else None

    ranked: list[dict[str, Any]] = []
    for tpl in templates:
        reasons: list[str] = []
        sec_keys = set()
        for section in tpl["sections"]:
            sec_keys.add(section.get("id"))
            extra = section.get("extras") or section.get("id")
            if extra and extra != "none":
                sec_keys.add(extra)

        matched: list[str] = []
        if analytics.get("attendance") and "attendance" in sec_keys:
            matched.append("attendance")
        if analytics.get("feedback") and "feedback" in sec_keys:
            matched.append("feedback")
        if (analytics.get("timeline") or "schedule" in doc_cats) and "schedule" in sec_keys:
            matched.append("schedule")
        if any(section.get("extras") == "photos" or section.get("id") == "conclusion" for section in tpl["sections"]):
            if "photo" in doc_cats and (tpl.get("layout") or {}).get("photo_placement") != "none":
                matched.append("photographs")

        cats = tpl["categories"] or []
        cat_rank = cats.index(category) if category in cats else 100
        if category in cats:
            reasons.append(f"Fits {category_label} events")
        if matched:
            reasons.append("Can display verified " + ", ".join(matched))
        if tpl.get("source_kind") == "college":
            reasons.append("Saved from your college template")
        elif tpl.get("source_kind") == "custom":
            reasons.append("Your custom template")
        if tpl["id"] in {item["id"] for item in templates if item.get("is_favorite")} and tpl.get("is_favorite"):
            reasons.append("Saved as a favorite")
        if selected_id and tpl["id"] == selected_id:
            reasons.append("Previously selected for this event")
            tpl["previously_selected"] = True
        if not reasons:
            reasons.append(f"Does not match this {category_label} event")

        copy = dict(tpl)
        copy["recommendation_reasons"] = reasons
        copy["matched_evidence"] = matched
        copy["_cat_rank"] = cat_rank
        copy["_evidence"] = len(matched)
        copy["_used"] = 0 if selected_id and tpl["id"] == selected_id else 1
        ranked.append(copy)

    ranked.sort(key=lambda item: (item["_cat_rank"], -item["_evidence"], item["_used"], item["name"].lower()))
    for item in ranked:
        item.pop("_cat_rank", None)
        item.pop("_evidence", None)
        item.pop("_used", None)
    return ranked


def get_selection(user_id: str, event_id: str) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT template_id, updated_at FROM template_selections WHERE user_id = ? AND event_id = ?",
            (user_id, event_id),
        ).fetchone()
    if not row:
        return {"template_id": None}
    visible = _load_visible(user_id, row["template_id"])
    if not visible:
        return {"template_id": None}
    return {"template_id": row["template_id"], "updated_at": row["updated_at"], "template": visible}


def select_template(user_id: str, event_id: str, template_id: str) -> dict[str, Any]:
    visible = _load_visible(user_id, template_id)
    if not visible:
        raise HTTPException(status_code=404, detail="Template not found")
    now = utcnow_iso()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO template_selections (user_id, event_id, template_id, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, event_id) DO UPDATE SET template_id = excluded.template_id, updated_at = excluded.updated_at
            """,
            (user_id, event_id, template_id, now),
        )
    return {"template_id": template_id, "updated_at": now}


def set_favorite(user_id: str, template_id: str, favorite: bool) -> dict[str, Any]:
    visible = _load_visible(user_id, template_id)
    if not visible:
        raise HTTPException(status_code=404, detail="Template not found")
    with db_session() as conn:
        if favorite:
            conn.execute(
                "INSERT OR IGNORE INTO template_favorites (user_id, template_id, created_at) VALUES (?, ?, ?)",
                (user_id, template_id, utcnow_iso()),
            )
        else:
            conn.execute(
                "DELETE FROM template_favorites WHERE user_id = ? AND template_id = ?",
                (user_id, template_id),
            )
    return {"template_id": template_id, "is_favorite": favorite}


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "template"
    return f"{base[:40]}-{uuid.uuid4().hex[:8]}"


def _clean_sections(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not sections or len(sections) > 20:
        raise HTTPException(status_code=400, detail="A template needs between 1 and 20 sections")
    cleaned = []
    used_ids: set[str] = set()
    for index, section in enumerate(sections, start=1):
        title = str(section.get("title") or "").strip()
        if len(title) < 2 or len(title) > 120:
            raise HTTPException(status_code=400, detail="Each section needs a title")
        raw_id = str(section.get("id") or title)
        sid = re.sub(r"[^a-z0-9]+", "-", raw_id.lower()).strip("-") or f"section-{index}"
        sid = sid[:40]
        if sid in used_ids:
            sid = f"{sid}-{index}"
        used_ids.add(sid)
        extras = str(section.get("extras") or "none")
        if extras not in ALLOWED_EXTRAS:
            extras = "none"
        query = str(section.get("query") or title).strip()[:240]
        cleaned.append({"id": sid, "title": title, "query": query, "extras": extras})
    return cleaned


def _clean_layout(layout: dict[str, Any] | None, template_type: str) -> dict[str, Any]:
    incoming = dict(layout or {})
    cleaned: dict[str, Any] = {"template_type": template_type or incoming.get("template_type") or "custom"}
    for key in FORMAT_KEYS:
        if key not in incoming or incoming[key] is None:
            continue
        cleaned[key] = incoming[key]
    if "font_family" in cleaned:
        font_key = str(cleaned["font_family"]).strip().lower()
        font_map = {
            "calibri": "Calibri",
            "calibri light": "Calibri",
            "arial": "Arial",
            "helvetica": "Helvetica",
            "georgia": "Georgia",
            "cambria": "Cambria",
            "times": "Times New Roman",
            "times new roman": "Times New Roman",
        }
        cleaned["font_family"] = font_map.get(font_key, cleaned["font_family"] if cleaned["font_family"] in ALLOWED_FONTS else "Times New Roman")
    for key in ("margin_top_in", "margin_bottom_in", "margin_left_in", "margin_right_in"):
        if key in cleaned:
            try:
                cleaned[key] = min(1.75, max(0.5, float(cleaned[key])))
            except (TypeError, ValueError):
                cleaned.pop(key, None)
    if "font_size_pt" in cleaned:
        try:
            cleaned["font_size_pt"] = min(16, max(10, float(cleaned["font_size_pt"])))
        except (TypeError, ValueError):
            cleaned.pop("font_size_pt", None)
    if cleaned.get("body_align") not in {None, "left", "justify", "center"}:
        cleaned["body_align"] = "justify"
    if cleaned.get("border") not in {None, "none", "page"}:
        cleaned["border"] = "none"
    for key in ("cover", "photo_placement", "include_signatures", "header_department", "institution_name"):
        if key in incoming:
            cleaned[key] = incoming[key]
    if cleaned.get("photo_placement") not in {None, "end", "inline", "none"}:
        cleaned["photo_placement"] = "end"
    return cleaned


def _sample_from_sections(name: str, sections: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "notice": "Demonstration preview only. These sentences are not facts about any event.",
        "title": f"Demonstration — {name}",
        "sections": [
            {
                "title": section["title"],
                "body": (
                    f"Demonstration text for “{section['title']}”. "
                    "A generated report replaces this with verified facts from the selected event."
                ),
            }
            for section in sections
        ],
    }


def _require_owned(user_id: str, template_id: str) -> dict[str, Any]:
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone())
    if not row or row.get("owner_user_id") != user_id or row.get("is_builtin"):
        raise HTTPException(status_code=404, detail="Template not found")
    return row


def create_template(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if len(name) < 2 or len(name) > 120:
        raise HTTPException(status_code=400, detail="Template name must be 2 to 120 characters")
    source_kind = payload.get("source_kind") or "custom"
    if source_kind not in {"custom", "college"}:
        source_kind = "custom"
    style = payload.get("writing_style") or "academic"
    if style not in ALLOWED_STYLES:
        style = "academic"
    length = payload.get("default_length") or "standard"
    if length not in ALLOWED_LENGTHS:
        length = "standard"
    categories = payload.get("categories") or ["workshop"]
    if isinstance(categories, str):
        categories = [categories]
    categories = [str(item).strip()[:40] for item in categories if str(item).strip()][:8] or ["workshop"]
    sections = _clean_sections(payload.get("sections") or [])
    layout = _clean_layout(payload.get("layout") or {}, payload.get("template_type") or source_kind)
    description = str(payload.get("description") or "").strip()[:500]
    if not description:
        description = "College template" if source_kind == "college" else "Custom template"
    branding = {
        "primary_color": layout.get("accent_color") or "#1E3A5F",
        "accent_color": layout.get("accent_color") or "#1E3A5F",
        "font_family": layout.get("font_family") or "Times New Roman",
        "header_text": layout.get("header_text") or "",
        "footer_text": layout.get("footer_text") or "",
        "institution_name": layout.get("institution_name") or "",
    }
    if layout.get("header_department"):
        branding["header_text"] = layout["header_department"]
    sample = _sample_from_sections(name, sections)
    now = utcnow_iso()
    template_id = str(uuid.uuid4())
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO templates (
                id, name, slug, description, categories_json, writing_style, default_length,
                sections_json, branding_defaults_json, is_builtin, created_at,
                owner_user_id, source_kind, layout_json, sample_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                template_id,
                name,
                _slugify(name),
                description,
                json.dumps(categories),
                style,
                length,
                json.dumps(sections),
                json.dumps(branding),
                now,
                user_id,
                source_kind,
                json.dumps(layout),
                json.dumps(sample),
            ),
        )
    created = _load_visible(user_id, template_id)
    if not created:
        raise HTTPException(status_code=500, detail="Template could not be saved")
    return created


def update_template(user_id: str, template_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    _require_owned(user_id, template_id)
    current = _load_visible(user_id, template_id)
    if not current:
        raise HTTPException(status_code=404, detail="Template not found")
    merged = {
        "name": payload.get("name") or current["name"],
        "description": payload.get("description") if payload.get("description") is not None else current["description"],
        "categories": payload.get("categories") or current["categories"],
        "writing_style": payload.get("writing_style") or current["writing_style"],
        "default_length": payload.get("default_length") or current["default_length"],
        "sections": payload.get("sections") or current["sections"],
        "layout": payload.get("layout") or current["layout"],
        "template_type": (payload.get("layout") or current.get("layout") or {}).get("template_type") or current.get("template_type"),
        "source_kind": current["source_kind"],
    }
    name = str(merged["name"]).strip()
    sections = _clean_sections(merged["sections"])
    layout = _clean_layout(merged["layout"], merged["template_type"] or "custom")
    style = merged["writing_style"] if merged["writing_style"] in ALLOWED_STYLES else "academic"
    length = merged["default_length"] if merged["default_length"] in ALLOWED_LENGTHS else "standard"
    categories = merged["categories"] if isinstance(merged["categories"], list) else ["workshop"]
    sample = _sample_from_sections(name, sections)
    branding = {
        "primary_color": layout.get("accent_color") or "#1E3A5F",
        "accent_color": layout.get("accent_color") or "#1E3A5F",
        "font_family": layout.get("font_family") or "Times New Roman",
        "header_text": layout.get("header_text") or "",
        "footer_text": layout.get("footer_text") or "",
    }
    with db_session() as conn:
        conn.execute(
            """
            UPDATE templates
            SET name = ?, description = ?, categories_json = ?, writing_style = ?, default_length = ?,
                sections_json = ?, branding_defaults_json = ?, layout_json = ?, sample_json = ?
            WHERE id = ? AND owner_user_id = ? AND is_builtin = 0
            """,
            (
                name,
                str(merged["description"] or "")[:500],
                json.dumps(categories),
                style,
                length,
                json.dumps(sections),
                json.dumps(branding),
                json.dumps(layout),
                json.dumps(sample),
                template_id,
                user_id,
            ),
        )
    updated = _load_visible(user_id, template_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Template not found")
    return updated


def duplicate_template(user_id: str, template_id: str) -> dict[str, Any]:
    source = _load_visible(user_id, template_id)
    if not source:
        raise HTTPException(status_code=404, detail="Template not found")
    return create_template(
        user_id,
        {
            "name": f"Copy of {source['name']}"[:120],
            "description": source.get("description") or "",
            "categories": source.get("categories") or ["workshop"],
            "writing_style": source.get("writing_style") or "academic",
            "default_length": source.get("default_length") or "standard",
            "sections": source.get("sections") or [],
            "layout": source.get("layout") or {},
            "template_type": source.get("template_type") or "custom",
            "source_kind": "custom",
        },
    )


def delete_template(user_id: str, template_id: str) -> None:
    _require_owned(user_id, template_id)
    with db_session() as conn:
        used = conn.execute("SELECT id FROM reports WHERE template_id = ? LIMIT 1", (template_id,)).fetchone()
        if used:
            raise HTTPException(status_code=400, detail="This template is used by a report and cannot be deleted")
        conn.execute("DELETE FROM template_favorites WHERE template_id = ?", (template_id,))
        conn.execute("DELETE FROM template_selections WHERE template_id = ?", (template_id,))
        conn.execute("DELETE FROM templates WHERE id = ? AND owner_user_id = ? AND is_builtin = 0", (template_id, user_id))
