import json
import uuid
from typing import Any

from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from ..models import BrandingConfig, DocumentFormat, EvidenceRef, ReportDocumentModel, ReportSectionBlock
from .analytics_service import compute_event_analytics
from .classifier import normalize_date_str
from ..metrics import GenerationTimer
from .llm_provider import MOCK_WATERMARK, get_active_llm_provider
from .report_formatter import build_source_reference_index, clean_report_text
from .verify_service import compute_readiness_and_missing
from .vector_store import vector_store


def _collect_verified_facts(event: dict[str, Any], event_id: str) -> dict[str, str]:
    """Merges structured event profile fields with verified/extracted facts & resolved contradictions."""
    facts_map: dict[str, str] = {
        "title": event.get("title") or "",
        "category": event.get("category") or "workshop",
        "department": event.get("department") or "",
        "institution": event.get("institution") or "",
        "event_date": event.get("event_date") or "",
        "end_date": event.get("end_date") or "",
        "venue": event.get("venue") or "",
        "mode": event.get("mode") or "",
        "organizer_name": event.get("organizer_name") or "",
        "target_audience": event.get("target_audience") or "",
        "objectives": event.get("objectives") or "",
        "description": event.get("description") or "",
    }

    with db_session() as conn:
        fact_rows = conn.execute(
            """
            SELECT field_key, value, status, confidence
            FROM facts
            WHERE event_id = ? AND status != 'rejected'
            ORDER BY CASE status WHEN 'verified' THEN 0 ELSE 1 END, confidence DESC
            """,
            (event_id,),
        ).fetchall()
        for r in fact_rows:
            k = r["field_key"]
            if not facts_map.get(k):
                facts_map[k] = r["value"]

        # Resolved contradictions override extracted facts
        resolved = conn.execute(
            "SELECT field_key, resolved_value FROM contradictions WHERE event_id = ? AND status = 'resolved' AND resolved_value IS NOT NULL",
            (event_id,),
        ).fetchall()
        for r in resolved:
            facts_map[r["field_key"]] = r["resolved_value"]

    if facts_map.get("event_date"):
        norm_d = normalize_date_str(facts_map["event_date"])
        if norm_d != facts_map["event_date"]:
            facts_map["event_date"] = f"{norm_d} ({facts_map['event_date']})"

    return facts_map


def _build_metadata_table(event: dict[str, Any], facts: dict[str, str], analytics: dict[str, Any]) -> list[dict[str, str]]:
    att = analytics.get("attendance") or {}
    fb = analytics.get("feedback") or {}
    rows = [
        {"field": "Event Title", "value": facts.get("title") or event.get("title", "")},
        {"field": "Category", "value": event.get("category", "").replace("_", " ").title()},
    ]
    dept_inst = " · ".join(x for x in [facts.get("department"), facts.get("institution")] if x)
    if dept_inst:
        rows.append({"field": "Department / Institution", "value": dept_inst})
    if facts.get("event_date"):
        rows.append({"field": "Date(s)", "value": facts["event_date"]})
    if facts.get("venue"):
        rows.append({"field": "Venue & Mode", "value": f"{facts['venue']} ({facts.get('mode') or 'Offline'})"})
    if facts.get("organizer_name"):
        rows.append({"field": "Coordinator / Organizer", "value": facts["organizer_name"]})
    if facts.get("speaker"):
        rows.append({"field": "Speaker / Resource Person", "value": facts["speaker"]})
    if att:
        rows.append(
            {
                "field": "Verified Attendance",
                "value": f"{att.get('present_count', 0)} / {att.get('total_registered', 0)} ({att.get('attendance_rate_pct', 0)}%)",
            }
        )
    if fb and fb.get("average_rating") is not None:
        sp = fb.get("sentiment_percentages") or {}
        rows.append(
            {
                "field": "Feedback Summary",
                "value": f"{fb.get('average_rating')} / {fb.get('rating_scale', '5')} avg ({fb.get('response_count', 0)} respondents · {sp.get('positive', 0)}% positive)",
            }
        )
    return rows


def _build_section_extras(
    sec_id: str,
    analytics: dict[str, Any],
    photo_paths: list[str],
) -> tuple[dict[str, Any] | None, str | None, list[str]]:
    table_data: dict[str, Any] | None = None
    chart_path: str | None = None
    image_paths: list[str] = []

    charts = {c["id"]: c["path"] for c in (analytics.get("charts") or [])}

    if sec_id == "schedule" and analytics.get("timeline"):
        table_data = {
            "headers": ["Time", "Session / Activity", "Source"],
            "rows": [[t["time"], t["activity"], t["source"]] for t in analytics["timeline"][:15]],
        }
    elif sec_id == "attendance" and analytics.get("attendance"):
        att = analytics["attendance"]
        by_dept = att.get("by_department") or {}
        if by_dept:
            table_data = {
                "headers": ["Department / Group", "Participants Present"],
                "rows": [[dept, str(cnt)] for dept, cnt in by_dept.items()],
            }
        else:
            table_data = {
                "headers": ["Attendance Metric", "Verified Value"],
                "rows": [
                    ["Total Registered", str(att.get("total_registered", 0))],
                    ["Attended (Present)", str(att.get("present_count", 0))],
                    ["Absent", str(att.get("absent_count", 0))],
                    ["Attendance Rate", f"{att.get('attendance_rate_pct', 0)}%"],
                ],
            }
        chart_path = charts.get("attendance_chart")
    elif sec_id == "feedback" and analytics.get("feedback"):
        fb = analytics["feedback"]
        sc = fb.get("sentiment_counts") or {}
        sp = fb.get("sentiment_percentages") or {}
        rdist = fb.get("rating_distribution") or {}
        themes = fb.get("common_themes") or []
        rows = [
            ["Total Responses", str(fb.get("response_count", 0))],
            ["Average Rating", f"{fb.get('average_rating', 'N/A')} / {fb.get('rating_scale', '5')}"],
            ["Positive Sentiment", f"{sc.get('positive', 0)} ({sp.get('positive', 0)}%)"],
            ["Neutral Sentiment", f"{sc.get('neutral', 0)} ({sp.get('neutral', 0)}%)"],
            ["Negative Sentiment", f"{sc.get('negative', 0)} ({sp.get('negative', 0)}%)"],
        ]
        if rdist:
            rows.append(["Rating Distribution", ", ".join(f"{k}★: {v}" for k, v in rdist.items())])
        if themes:
            rows.append(["Common Feedback Themes", ", ".join(f"{t['theme']} ({t['mentions']})" for t in themes[:5])])
        table_data = {"headers": ["Feedback Metric", "Computed Result"], "rows": rows}
        chart_path = charts.get("feedback_chart")
    elif sec_id in {"conclusion", "photos"} and photo_paths:
        image_paths = photo_paths[:4]

    return table_data, chart_path, image_paths


def _apply_template_layout(doc_model: ReportDocumentModel, layout: dict[str, Any]) -> None:
    """Copy supported template formatting onto a newly generated report."""
    if not layout:
        return
    current = doc_model.document_format.model_dump()
    for key, value in layout.items():
        if key in current and value is not None:
            current[key] = value
    if doc_model.branding.institution_name:
        current["header_institution"] = doc_model.branding.institution_name
    if layout.get("font_family"):
        doc_model.branding.font_family = str(layout["font_family"])
    if layout.get("accent_color"):
        doc_model.branding.primary_color = str(layout["accent_color"])
        doc_model.branding.accent_color = str(layout["accent_color"])
    if layout.get("include_signatures") is False:
        doc_model.branding.signature_left_label = ""
        doc_model.branding.signature_right_label = ""
    doc_model.document_format = DocumentFormat(**current)


def generate_full_report(
    event_id: str,
    template_id: str,
    writing_style: str = "academic",
    report_length: str = "standard",
    deliverable_type: str = "full_report",
    custom_instructions: str = "",
) -> dict[str, Any]:
    with db_session() as conn:
        event = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        if not event:
            raise ValueError("Event not found")
        tpl = row_to_dict(conn.execute("SELECT * FROM templates WHERE id = ?", (template_id,)).fetchone())
        if not tpl:
            tpl = row_to_dict(conn.execute("SELECT * FROM templates ORDER BY is_builtin DESC LIMIT 1").fetchone())
        if not tpl:
            raise ValueError("No report template available")
        docs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, filename, doc_category, stored_path, page_count FROM documents WHERE event_id = ? AND is_duplicate = 0",
                (event_id,),
            ).fetchall()
        ]

    # Ensure fresh analytics & readiness
    analytics = compute_event_analytics(event_id)
    readiness = compute_readiness_and_missing(event_id)
    facts = _collect_verified_facts(event, event_id)
    missing_placeholders = [m["placeholder"] for m in readiness["missing_fields"]]

    sections_spec = parse_json_col(tpl["sections_json"], [])
    if deliverable_type == "executive_summary":
        sections_spec = [s for s in sections_spec if s["id"] in {"overview", "attendance", "feedback", "conclusion"}][:3]
        if not sections_spec:
            sections_spec = [{"id": "overview", "title": "Executive Summary", "query": "overview objective outcomes attendance feedback"}]

    layout = parse_json_col(tpl.get("layout_json"), {})
    photo_placement = (layout or {}).get("photo_placement") or "end"
    photo_paths = [f"uploads/{event_id}/{d['filename']}" for d in docs if d["doc_category"] == "photo"]
    # Resolve actual relative photo filenames stored on disk
    photo_rel_paths = []
    for d in docs:
        if d["doc_category"] == "photo":
            from pathlib import Path
            p = Path(d["stored_path"])
            photo_rel_paths.append(f"uploads/{p.parent.name}/{p.name}")

    source_ref_map = {d["filename"]: idx for idx, d in enumerate(docs, start=1)}
    analytics_for_gen = {**analytics, "source_ref_map": source_ref_map}

    provider = get_active_llm_provider()
    report_id = str(uuid.uuid4())
    sections_out: list[ReportSectionBlock] = []
    used_model = "mock-deterministic-v1"

    with GenerationTimer():
        for spec in sections_spec:
            query = " ".join(part for part in (spec.get("query"), spec["title"]) if part)
            title_low = spec["title"].lower()
            if any(token in title_low for token in ("summary", "took place", "speaker", "resource", "overview", "introduction", "proceeding")):
                query += " speaker resource person"
            if any(token in title_low for token in ("result", "outcome", "note", "conclusion")):
                query += " outcome attendance"
            retrieved = vector_store.search(event_id, query, top_k=4, section_id=spec["id"])
            gen = provider.generate_section(
                event_id=event_id,
                report_id=report_id,
                section_title=spec["title"],
                category=event["category"],
                writing_style=writing_style,
                report_length=report_length,
                verified_facts=facts,
                analytics=analytics_for_gen,
                evidence_chunks=retrieved,
                missing_placeholders=missing_placeholders,
                custom_instructions=custom_instructions,
            )
            used_model = gen["model"]
            content_text = clean_report_text(gen["content"], source_ref_map, is_final=False)

            ev_refs = [
                EvidenceRef(
                    chunk_id=r["id"],
                    document_id=r["document_id"],
                    filename=r["filename"],
                    page_or_row=r.get("page_or_row", ""),
                    excerpt=r["text"][:280],
                )
                for r in retrieved
            ]
            extra_key = spec.get("extras") or ""
            if extra_key in {"", "none"} and spec["id"] in {"schedule", "attendance", "feedback", "conclusion"}:
                extra_key = spec["id"]
            if photo_placement == "none" and extra_key in {"photos", "conclusion"}:
                extra_key = ""
            table_data, chart_path, img_paths = _build_section_extras(extra_key, analytics, photo_rel_paths)
            sec_missing = [p for p in missing_placeholders if p in content_text]
            sections_out.append(
                ReportSectionBlock(
                    id=spec["id"],
                    title=spec["title"],
                    content=content_text,
                    evidence_refs=ev_refs,
                    missing_placeholders=sec_missing,
                    table_data=table_data,
                    chart_path=chart_path,
                    image_paths=img_paths,
                    word_count=len(content_text.split()),
                )
            )

    branding_dict = parse_json_col(event.get("branding_json"), {})
    tpl_branding = parse_json_col(tpl.get("branding_defaults_json"), {})
    merged_branding = {**tpl_branding, **{k: v for k, v in branding_dict.items() if v}}
    branding = BrandingConfig(**merged_branding)

    sources_appendix = [
        {"document_id": d["id"], "filename": d["filename"], "category": d["doc_category"], "pages": str(d["page_count"])}
        for d in docs
    ]

    doc_model = ReportDocumentModel(
        title=event["title"],
        subtitle=f"{event['category'].replace('_', ' ').title()} Report · {branding.institution_name}",
        category=event["category"],
        writing_style=writing_style,
        report_length=report_length,
        deliverable_type=deliverable_type,
        mock_banner=MOCK_WATERMARK if provider.is_mock else None,
        metadata_table=_build_metadata_table(event, facts, analytics),
        sections=sections_out,
        branding=branding,
        sources_appendix=sources_appendix,
        missing_fields=missing_placeholders,
    )
    _apply_template_layout(doc_model, layout)

    now = utcnow_iso()
    report_title = f"{event['title']} ({'Executive Summary' if deliverable_type == 'executive_summary' else tpl['name']})"

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO reports (id, event_id, template_id, title, category, writing_style, report_length, deliverable_type,
                                 provider_used, model_used, is_mock, status, document_model_json, missing_fields_json,
                                 readiness_snapshot, current_version, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, 1, ?, ?)
            """,
            (
                report_id,
                event_id,
                tpl["id"],
                report_title,
                event["category"],
                writing_style,
                report_length,
                deliverable_type,
                provider.provider_name,
                used_model,
                1 if provider.is_mock else 0,
                doc_model.model_dump_json(),
                json.dumps(missing_placeholders),
                readiness["readiness_score"],
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO report_versions (id, report_id, version_number, change_note, document_model_json, provider_used, created_at)
            VALUES (?, ?, 1, 'Initial report generation', ?, ?, ?)
            """,
            (str(uuid.uuid4()), report_id, doc_model.model_dump_json(), provider.provider_name, now),
        )

    return get_report_by_id(report_id)


def regenerate_report_section(
    report_id: str,
    section_id: str,
    writing_style: str | None = None,
    instruction: str = "",
    preview: bool = False,
) -> dict[str, Any]:
    with db_session() as conn:
        rep = row_to_dict(conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone())
        if not rep:
            raise ValueError("Report not found")
        event = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (rep["event_id"],)).fetchone())

    doc_model = ReportDocumentModel(**parse_json_col(rep["document_model_json"], {}))
    target_sec = next((s for s in doc_model.sections if s.id == section_id), None)
    if not target_sec:
        raise ValueError(f"Section '{section_id}' not found in report")

    analytics = parse_json_col(event.get("analytics_json"), {})
    facts = _collect_verified_facts(event, event["id"])
    readiness = compute_readiness_and_missing(event["id"])
    missing_placeholders = [m["placeholder"] for m in readiness["missing_fields"]]

    retrieved = vector_store.search(event["id"], f"{target_sec.title} {instruction}".strip(), top_k=4, section_id=target_sec.id)
    provider = get_active_llm_provider()
    style = writing_style or doc_model.writing_style

    gen = provider.generate_section(
        event_id=event["id"],
        report_id=report_id,
        section_title=target_sec.title,
        category=event["category"],
        writing_style=style,
        report_length=doc_model.report_length,
        verified_facts=facts,
        analytics=analytics,
        evidence_chunks=retrieved,
        missing_placeholders=missing_placeholders,
        custom_instructions=instruction,
        existing_content=target_sec.content or "",
    )

    preview_refs = [
        EvidenceRef(
            chunk_id=r["id"],
            document_id=r["document_id"],
            filename=r["filename"],
            page_or_row=r.get("page_or_row", ""),
            excerpt=r["text"][:280],
        )
        for r in retrieved
    ]
    if preview:
        return {
            "section_id": section_id,
            "content": gen["content"],
            "evidence_refs": [ref.model_dump() for ref in preview_refs],
            "is_mock": provider.is_mock,
            "model": gen["model"],
        }

    target_sec.content = gen["content"]
    target_sec.word_count = len(gen["content"].split())
    target_sec.evidence_refs = preview_refs
    target_sec.needs_reverify = False

    if provider.is_mock:
        doc_model.mock_banner = MOCK_WATERMARK
    else:
        # Only clear mock banner if all sections lack mock watermark
        if not any(MOCK_WATERMARK in s.content for s in doc_model.sections):
            doc_model.mock_banner = None

    new_version = int(rep["current_version"]) + 1
    now = utcnow_iso()

    with db_session() as conn:
        conn.execute(
            """
            UPDATE reports
            SET document_model_json = ?, provider_used = ?, model_used = ?, is_mock = ?, current_version = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                doc_model.model_dump_json(),
                provider.provider_name,
                gen["model"],
                1 if provider.is_mock else 0,
                new_version,
                now,
                report_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO report_versions (id, report_id, version_number, change_note, document_model_json, provider_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                report_id,
                new_version,
                f"Regenerated section: {target_sec.title}",
                doc_model.model_dump_json(),
                provider.provider_name,
                now,
            ),
        )

    return get_report_by_id(report_id)


def get_report_by_id(report_id: str) -> dict[str, Any]:
    with db_session() as conn:
        rep = row_to_dict(conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone())
        if not rep:
            raise ValueError("Report not found")
        versions = [
            dict(r)
            for r in conn.execute(
                "SELECT id, version_number, change_note, provider_used, created_at FROM report_versions WHERE report_id = ? ORDER BY version_number DESC",
                (report_id,),
            ).fetchall()
        ]
    raw_model = parse_json_col(rep.pop("document_model_json"), {})
    try:
        rep["document_model"] = ReportDocumentModel(**raw_model).model_dump()
    except Exception:
        rep["document_model"] = raw_model
    rep["missing_fields"] = parse_json_col(rep.pop("missing_fields_json"), [])
    rep["is_mock"] = bool(rep["is_mock"])
    rep["versions"] = versions
    return rep
