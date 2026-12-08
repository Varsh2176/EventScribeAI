import re
from typing import Any

import dateparser
import numpy as np

from .embedder import embedder


CATEGORY_EXEMPLARS = {
    "attendance": "attendance sheet participant list roll number student_id student name present absent status",
    "feedback": "feedback survey rating satisfaction Likert comments suggestions review student_id feedback rating",
    "schedule": "time-by-time schedule agenda itinerary timeline inauguration valedictory lunch break",
    "brochure_brief": "workshop brief event brochure circular invitation institution department date venue coordinator resource person trainer objectives outcome",
    "speaker_bio": "resource person speaker biography designation professor company experience keynote profile",
    "certificate_list": "certificate issued eligible participants completion merit certificate serial number",
    "photo": "event photograph image banner stage audience group photo EXIF",
}

CATEGORY_KEYWORDS = {
    "attendance": ["attendance", "present", "absent", "roll", "reg_no", "student_id", "status"],
    "feedback": ["feedback", "rating", "satisfaction", "survey", "recommend", "review", "comments", "remark"],
    "schedule": ["agenda", "itinerary", "timetable", "inauguration", "valedictory", "lunch break"],
    "brochure_brief": [
        "brief",
        "brochure",
        "circular",
        "invitation",
        "institution:",
        "department:",
        "venue:",
        "resource person",
        "coordinator:",
        "objectives:",
        "outcome:",
    ],
    "speaker_bio": ["biography", "keynote speaker", "chief guest", "profile", "designation"],
    "certificate_list": ["certificate", "eligible", "issued", "completion"],
}

_EXEMPLAR_CACHE: dict[str, np.ndarray] = {}


def _extract_csv_columns(text: str) -> set[str]:
    first_line = text.splitlines()[0] if text else ""
    if first_line.lower().startswith("columns:"):
        cols_part = first_line.split(":", 1)[1]
        return {c.strip().lower() for c in cols_part.split(",") if c.strip()}
    return set()


def classify_document(filename: str, text: str, file_type: str) -> tuple[str, float]:
    """Rule + structural + embedding classifier with CSV column and brief-header awareness."""
    if file_type == "image":
        return "photo", 0.98

    fname_low = filename.lower()
    text_sample = text[:2500]
    text_low = text_sample.lower()

    # 1. Explicit tabular CSV/XLSX column inspection
    if file_type in {"csv", "xlsx"}:
        cols = _extract_csv_columns(text)
        joined_cols = " ".join(cols)
        if any(k in joined_cols for k in ["feedback", "rating", "comment", "review", "satisfaction", "remark", "suggestion"]):
            return "feedback", 0.96
        if any(k in joined_cols for k in ["attendance", "present", "absent", "status", "roll"]) or "feedback" in fname_low:
            if "feedback" in fname_low and "attendance" not in joined_cols:
                return "feedback", 0.94
            return "attendance", 0.96
        if "feedback" in fname_low:
            return "feedback", 0.92
        if "attendance" in fname_low or "participant" in fname_low:
            return "attendance", 0.92

    # 2. Filename + structured header cues for event briefs / brochures
    brief_headers = [
        r"(?m)^\s*(?:institution|department|date|venue|coordinator|resource person|speaker|trainer|objectives?|outcome)\s*(?:/[^:\n]*)?:",
    ]
    header_hits = len(re.findall(brief_headers[0], text_sample, flags=re.IGNORECASE))
    if ("brief" in fname_low or "brochure" in fname_low or "circular" in fname_low or header_hits >= 3) and file_type in {"txt", "md", "pdf", "docx"}:
        return "brochure_brief", round(min(0.97, 0.78 + header_hits * 0.03), 2)

    # 3. Dedicated schedule document check (filename or majority timestamped lines)
    lines = [ln.strip() for ln in text_sample.splitlines() if ln.strip()]
    time_lines = sum(1 for ln in lines if re.match(r"^(?:\d{1,2}[:.]\d{2}|session\s+\d|day\s+\d)", ln, flags=re.IGNORECASE))
    if ("schedule" in fname_low or "agenda" in fname_low or "itinerary" in fname_low) or (len(lines) >= 3 and time_lines / len(lines) >= 0.45):
        return "schedule", 0.91

    # 4. General weighted keyword + embedding similarity fallback
    haystack = f"{fname_low} {text_low}"
    rule_scores: dict[str, float] = {}
    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in haystack)
        if cat == "schedule":
            hits += min(2, len(re.findall(r"\b\d{1,2}:\d{2}\b", haystack)) // 2)
        rule_scores[cat] = min(1.0, hits / 3.0)

    if not _EXEMPLAR_CACHE:
        cats = list(CATEGORY_EXEMPLARS.keys())
        vecs = embedder.encode([CATEGORY_EXEMPLARS[c] for c in cats])
        for c, v in zip(cats, vecs):
            _EXEMPLAR_CACHE[c] = v

    doc_vec = embedder.encode([f"{filename} {text[:1200]}"])[0]
    best_cat = "general"
    best_score = 0.0
    for cat in CATEGORY_KEYWORDS:
        emb_sim = float(np.dot(doc_vec, _EXEMPLAR_CACHE[cat]))
        combined = 0.65 * rule_scores.get(cat, 0.0) + 0.35 * max(0.0, emb_sim)
        if combined > best_score:
            best_score = combined
            best_cat = cat

    confidence = round(min(0.99, max(0.35, best_score)), 2)
    if best_score < 0.28:
        return "general", confidence
    return best_cat, confidence


def normalize_date_str(raw: str) -> str:
    cleaned = raw.strip().rstrip(".,;")
    # Keep ISO YYYY-MM-DD exact
    if re.match(r"^\d{4}-\d{2}-\d{2}$", cleaned):
        return cleaned
    # Parse DD-MM-YYYY / DD/MM/YYYY in DMY order so 04-12-2026 -> 2026-12-04
    dt = dateparser.parse(cleaned, settings={"DATE_ORDER": "DMY"})
    if dt:
        return dt.strftime("%Y-%m-%d")
    return cleaned.lower()


def extract_facts_from_text(
    text: str,
    filename: str,
    doc_id: str,
    first_chunk_id: str | None,
) -> list[dict[str, Any]]:
    """Deterministic regex + pattern extractor for structured event facts with source quote & confidence."""
    facts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add_fact(key: str, label: str, value: str, norm: str, conf: float, quote: str) -> None:
        v = value.strip()
        if not v or (key, norm) in seen:
            return
        seen.add((key, norm))
        facts.append(
            {
                "field_key": key,
                "field_label": label,
                "value": v,
                "normalized_value": norm,
                "confidence": conf,
                "source_doc_id": doc_id,
                "source_chunk_id": first_chunk_id,
                "source_quote": quote.strip()[:280],
            }
        )

    # 1. Dates
    date_patterns = [
        r"(?:^|\n)\s*(?:Date|Event Date|Held on|Conducted on|Schedule Date)\s*[:\-]\s*([A-Za-z0-9,.\-\/\s]{6,35})",
        r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{2}-\d{2}-\d{4})\b",
    ]
    for pat in date_patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            raw = m.group(1).strip().rstrip(".,;")
            norm = normalize_date_str(raw)
            if re.match(r"^\d{4}-\d{2}-\d{2}$", norm):
                add_fact("event_date", "Event Date", raw, norm, 0.92, m.group(0))

    # 2. Venue / Location
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Venue|Location|Auditorium|Hall|Room)(?:\s*/\s*[^\n:]{1,25})?\s*[:\-]\s*([^\n;]{3,100})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("venue", "Venue", val, val.lower(), 0.88, m.group(0))

    # 3. Speaker / Resource Person / Trainer (supports combined labels like "Resource Person / Trainer:")
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Resource Person|Keynote Speaker|Speaker|Trainer|Chief Guest|Mentor|Instructor|Facilitator)(?:\s*/\s*(?:Trainer|Speaker|Resource Person|Mentor|Facilitator))*\s*[:\-]\s*([^\n;]{3,140})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("speaker", "Speaker / Resource Person", val, val.lower(), 0.93, m.group(0))

    # 4. Organizer / Coordinator / Department
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Coordinator|Organizer|Convener|Organized by|Faculty Coordinator)(?:\s*/\s*[^\n:]{1,25})?\s*[:\-]\s*([^\n;]{3,100})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("organizer_name", "Coordinator / Organizer", val, val.lower(), 0.88, m.group(0))

    # 5. Separate Registered vs Attended participant counts (never conflate!)
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Registered Participants?|Total Registered|Registrations?)\s*[:\-]\s*(\d{1,5})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("registered_participants", "Registered Participants", val, val, 0.92, m.group(0))

    for m in re.finditer(
        r"(?:^|\n)\s*(?:Attended Participants?|Students Attended|Total Attended|Actual Attendance|Attendees)\s*[:\-]\s*(\d{1,5})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("attended_participants", "Attended Participants", val, val, 0.92, m.group(0))

    # 6. Objectives & Outcomes
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Objective|Objectives|Aim)\s*[:\-]\s*([^\n]{10,260})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("objectives", "Event Objectives", val, val.lower()[:80], 0.88, m.group(0))

    for m in re.finditer(
        r"(?:^|\n)\s*(?:Outcome|Outcomes|Learning Outcomes?)\s*[:\-]\s*([^\n]{8,260})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("outcomes", "Learning Outcomes", val, val.lower()[:80], 0.86, m.group(0))

    # 7. Duration / Hours
    for m in re.finditer(
        r"(?:^|\n)\s*(?:Duration|Total Hours)\s*[:\-]\s*([^\n.;]{2,40})",
        text,
        flags=re.IGNORECASE,
    ):
        val = m.group(1).strip()
        add_fact("duration", "Duration", val, val.lower(), 0.85, m.group(0))

    return facts
