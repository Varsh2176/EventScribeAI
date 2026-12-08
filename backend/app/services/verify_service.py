import json
import uuid
from typing import Any

from rapidfuzz import fuzz

from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from .classifier import normalize_date_str


CATEGORY_REQUIRED_FIELDS: dict[str, list[tuple[str, str]]] = {
    "workshop": [
        ("event_date", "Event Date"),
        ("venue", "Venue / Lab"),
        ("speaker", "Resource Person / Trainer"),
        ("organizer_name", "Coordinator / Organizer"),
        ("objectives", "Learning Objectives"),
        ("attendance_summary", "Participant Attendance Data"),
        ("feedback_summary", "Participant Feedback Data"),
    ],
    "seminar": [
        ("event_date", "Event Date"),
        ("venue", "Venue / Auditorium"),
        ("speaker", "Keynote Speaker"),
        ("organizer_name", "Coordinator / Organizer"),
        ("objectives", "Seminar Objectives"),
        ("attendance_summary", "Attendance Sheet"),
    ],
    "internship": [
        ("event_date", "Internship Start / Period"),
        ("venue", "Host Organization / Location"),
        ("speaker", "Industry Mentor / Guide"),
        ("organizer_name", "Faculty Mentor"),
        ("objectives", "Training Objectives & Scope"),
    ],
    "project": [
        ("event_date", "Project Milestone / Review Date"),
        ("venue", "Department / Lab"),
        ("speaker", "Project Guide / Evaluator"),
        ("organizer_name", "Team Lead / Coordinator"),
        ("objectives", "Problem Statement & Objectives"),
    ],
    "institutional_event": [
        ("event_date", "Event Date"),
        ("venue", "Campus Venue"),
        ("speaker", "Chief Guest / Dignitaries"),
        ("organizer_name", "Organizing Committee / Convener"),
        ("objectives", "Event Purpose & Highlights"),
        ("attendance_summary", "Participant Count / Attendance"),
    ],
}

CONTRADICTION_KEYS = {
    "event_date": "Event Date",
    "venue": "Venue",
    "duration": "Duration",
    "registered_participants": "Registered Participants",
    "attended_participants": "Attended Participants",
}


def detect_contradictions(event_id: str) -> list[dict[str, Any]]:
    """Checks extracted facts AND manual event profile fields for genuine conflicts per distinct metric."""
    now = utcnow_iso()
    with db_session() as conn:
        event = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        if not event:
            return []

        facts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM facts WHERE event_id = ? AND status != 'rejected' ORDER BY created_at ASC",
                (event_id,),
            ).fetchall()
        ]

        # Remove stale open contradictions for deprecated keys like reported_participants
        conn.execute(
            "DELETE FROM contradictions WHERE event_id = ? AND status = 'open' AND field_key NOT IN ('event_date', 'venue', 'duration', 'registered_participants', 'attended_participants')",
            (event_id,),
        )

        by_key: dict[str, list[dict[str, Any]]] = {}
        for f in facts:
            if f["field_key"] in CONTRADICTION_KEYS:
                by_key.setdefault(f["field_key"], []).append(f)

        # Include manually entered event_date and venue so profile vs document conflicts are caught
        if event.get("event_date"):
            manual_date = str(event["event_date"]).strip()
            by_key.setdefault("event_date", []).insert(
                0,
                {
                    "id": "manual-event-date",
                    "field_key": "event_date",
                    "field_label": "Event Date",
                    "value": manual_date,
                    "normalized_value": normalize_date_str(manual_date),
                    "source_doc_id": None,
                    "source_quote": "Entered manually in Event Profile",
                    "confidence": 1.0,
                },
            )
        if event.get("venue"):
            manual_venue = str(event["venue"]).strip()
            by_key.setdefault("venue", []).insert(
                0,
                {
                    "id": "manual-venue",
                    "field_key": "venue",
                    "field_label": "Venue",
                    "value": manual_venue,
                    "normalized_value": manual_venue.lower(),
                    "source_doc_id": None,
                    "source_quote": "Entered manually in Event Profile",
                    "confidence": 1.0,
                },
            )

        existing = {
            r["field_key"]: dict(r)
            for r in conn.execute("SELECT * FROM contradictions WHERE event_id = ?", (event_id,)).fetchall()
        }

        created_or_open: list[dict[str, Any]] = []
        for key, items in by_key.items():
            # If user already resolved this contradiction and no new value arrived outside resolved_value, keep resolved
            ex = existing.get(key)
            if ex and ex["status"] == "resolved":
                ex["candidates"] = parse_json_col(ex.get("candidates_json"), [])
                created_or_open.append(ex)
                continue

            distinct: dict[str, dict[str, Any]] = {}
            for item in items:
                raw_val = str(item["value"]).strip()
                norm = (
                    normalize_date_str(raw_val)
                    if key == "event_date"
                    else (item.get("normalized_value") or raw_val).strip().lower()
                )
                if key == "venue":
                    matched = any(fuzz.token_set_ratio(norm, existing_norm) >= 75 for existing_norm in distinct)
                    if matched:
                        continue
                if norm not in distinct:
                    distinct[norm] = {
                        "fact_id": item["id"],
                        "value": raw_val,
                        "normalized": norm,
                        "source_doc_id": item.get("source_doc_id"),
                        "source_quote": item.get("source_quote", ""),
                        "confidence": item.get("confidence", 0.9),
                    }

            if len(distinct) > 1:
                candidates = list(distinct.values())
                if ex:
                    conn.execute(
                        "UPDATE contradictions SET candidates_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(candidates), now, ex["id"]),
                    )
                    ex["candidates"] = candidates
                    created_or_open.append(ex)
                else:
                    cid = str(uuid.uuid4())
                    label = CONTRADICTION_KEYS.get(key, items[0]["field_label"])
                    conn.execute(
                        """
                        INSERT INTO contradictions (id, event_id, field_key, field_label, candidates_json, status, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, 'open', ?, ?)
                        """,
                        (cid, event_id, key, label, json.dumps(candidates), now, now),
                    )
                    created_or_open.append(
                        {
                            "id": cid,
                            "event_id": event_id,
                            "field_key": key,
                            "field_label": label,
                            "candidates": candidates,
                            "resolved_value": None,
                            "status": "open",
                        }
                    )
            elif ex and ex["status"] == "open":
                conn.execute("DELETE FROM contradictions WHERE id = ?", (ex["id"],))

        return created_or_open


def compute_readiness_and_missing(event_id: str) -> dict[str, Any]:
    """Transparent weighted readiness scoring + rule-based missing info detector per category."""
    with db_session() as conn:
        event = row_to_dict(conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone())
        if not event:
            return {"readiness_score": 0, "missing_fields": [], "open_contradictions": 0, "breakdown": []}

        docs = [
            dict(r)
            for r in conn.execute("SELECT * FROM documents WHERE event_id = ? AND is_duplicate = 0", (event_id,)).fetchall()
        ]
        facts = [
            dict(r)
            for r in conn.execute("SELECT * FROM facts WHERE event_id = ? AND status != 'rejected'", (event_id,)).fetchall()
        ]
        contradictions = [
            dict(r)
            for r in conn.execute("SELECT * FROM contradictions WHERE event_id = ?", (event_id,)).fetchall()
        ]

    analytics = parse_json_col(event.get("analytics_json"), {})
    category = event.get("category", "workshop")
    required = CATEGORY_REQUIRED_FIELDS.get(category, CATEGORY_REQUIRED_FIELDS["workshop"])

    present_keys: set[str] = set()
    if event.get("event_date"):
        present_keys.add("event_date")
    if event.get("venue"):
        present_keys.add("venue")
    if event.get("organizer_name"):
        present_keys.add("organizer_name")
    if event.get("objectives"):
        present_keys.add("objectives")
    for f in facts:
        present_keys.add(f["field_key"])
    if analytics.get("attendance"):
        present_keys.add("attendance_summary")
    if analytics.get("feedback"):
        present_keys.add("feedback_summary")

    missing_fields: list[dict[str, str]] = []
    for key, label in required:
        if key not in present_keys:
            missing_fields.append(
                {
                    "field_key": key,
                    "label": label,
                    "placeholder": f"[Not provided – add {label} in Verification Center]",
                }
            )

    req_ratio = (len(required) - len(missing_fields)) / max(1, len(required))
    profile_pts = round(35 * req_ratio)

    doc_pts = min(25, len(docs) * 7)

    verified_facts = [f for f in facts if f["status"] == "verified"]
    if facts:
        fact_pts = round(20 * (0.4 + 0.6 * (len(verified_facts) / len(facts))))
    else:
        fact_pts = 5 if len(present_keys) >= 3 else 0

    open_contradictions = [c for c in contradictions if c["status"] == "open"]
    if not contradictions or not open_contradictions:
        contra_pts = 10
    else:
        contra_pts = max(0, 10 - len(open_contradictions) * 5)

    has_att = bool(analytics.get("attendance"))
    has_fb = bool(analytics.get("feedback"))
    has_photos = any(d["doc_category"] == "photo" for d in docs)
    analytics_pts = (4 if has_att else 0) + (4 if has_fb else 0) + (2 if has_photos else 0)

    total = min(100, profile_pts + doc_pts + fact_pts + contra_pts + analytics_pts)

    with db_session() as conn:
        conn.execute(
            "UPDATE events SET readiness_score = ?, updated_at = ? WHERE id = ?",
            (total, utcnow_iso(), event_id),
        )

    breakdown = [
        {"criterion": "Required Event Fields", "score": profile_pts, "max": 35},
        {"criterion": "Source Documents Coverage", "score": doc_pts, "max": 25},
        {"criterion": "Fact Verification", "score": fact_pts, "max": 20},
        {"criterion": "Contradiction Resolution", "score": contra_pts, "max": 10},
        {"criterion": "Analytics & Photo Evidence", "score": analytics_pts, "max": 10},
    ]

    return {
        "readiness_score": total,
        "missing_fields": missing_fields,
        "open_contradictions": len(open_contradictions),
        "breakdown": breakdown,
    }
