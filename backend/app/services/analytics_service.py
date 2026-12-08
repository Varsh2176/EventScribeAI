from __future__ import annotations

from collections import Counter
import json
import re
from pathlib import Path
from typing import Any

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from ..config import settings
from ..db import db_session, utcnow_iso


_VADER = SentimentIntensityAnalyzer()

THEME_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "very", "was", "were", "are", "from",
    "have", "has", "had", "into", "about", "more", "some", "all", "our", "your", "their",
    "would", "could", "should", "there", "been", "being", "than", "then", "also", "just",
    "really", "good", "great", "excellent", "nice", "helpful", "well", "session", "workshop",
}


def _pandas():
    import pandas as pd
    return pd


def compute_event_analytics(event_id: str) -> dict[str, Any]:
    """Deterministic Python analytics from uploaded CSV/XLSX & schedule documents + matplotlib charts."""
    pd = _pandas()
    with db_session() as conn:
        docs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM documents WHERE event_id = ? AND is_duplicate = 0 ORDER BY created_at ASC",
                (event_id,),
            ).fetchall()
        ]

    attendance_summary: dict[str, Any] | None = None
    feedback_summary: dict[str, Any] | None = None
    timeline_items: list[dict[str, str]] = []
    charts: list[dict[str, str]] = []

    for doc in docs:
        fpath = Path(doc["stored_path"])
        if not fpath.exists():
            continue

        cat = doc["doc_category"]
        ftype = doc["file_type"]

        # 1. Attendance CSV / XLSX
        if ftype in {"csv", "xlsx"} and cat == "attendance":
            df = pd.read_csv(fpath) if ftype == "csv" else pd.read_excel(fpath)
            attendance_summary = _analyze_attendance_df(df, doc["filename"])
            chart_rel = _render_attendance_chart(event_id, attendance_summary)
            if chart_rel:
                charts.append({"id": "attendance_chart", "title": "Department-wise Attendance Distribution", "path": chart_rel})

        # 2. Feedback CSV / XLSX
        elif ftype in {"csv", "xlsx"} and cat == "feedback":
            df = pd.read_csv(fpath) if ftype == "csv" else pd.read_excel(fpath)
            feedback_summary = _analyze_feedback_df(df, doc["filename"])
            chart_rel = _render_feedback_chart(event_id, feedback_summary)
            if chart_rel:
                charts.append({"id": "feedback_chart", "title": "Participant Feedback Sentiment & Rating Distribution", "path": chart_rel})

        # 3. Schedule / Timeline extraction
        if cat in {"schedule", "brochure_brief"} or ("schedule" in doc["filename"].lower()) or ("agenda" in doc["filename"].lower()):
            timeline_items.extend(_extract_timeline(doc.get("extracted_text", ""), doc["filename"]))

    if not timeline_items:
        for doc in docs:
            if doc["file_type"] in {"txt", "md", "pdf", "docx"}:
                timeline_items.extend(_extract_timeline(doc.get("extracted_text", ""), doc["filename"]))

    # Deduplicate timeline items preserving order
    seen_tl: set[tuple[str, str]] = set()
    unique_tl: list[dict[str, str]] = []
    for item in timeline_items:
        key = (item["time"], item["activity"].lower())
        if key not in seen_tl:
            seen_tl.add(key)
            unique_tl.append(item)

    result = {
        "attendance": attendance_summary,
        "feedback": feedback_summary,
        "timeline": unique_tl[:30],
        "charts": charts,
        "computed_at": utcnow_iso(),
    }

    with db_session() as conn:
        conn.execute(
            "UPDATE events SET analytics_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(result), utcnow_iso(), event_id),
        )
    return result


def _analyze_attendance_df(df: pd.DataFrame, filename: str) -> dict[str, Any]:
    df = df.dropna(how="all").copy()
    cols_lower = {str(c).strip().lower(): c for c in df.columns}

    total_registered = int(len(df))
    status_col = next((cols_lower[k] for k in cols_lower if any(w in k for w in ["status", "present", "attend"])), None)
    dept_col = next((cols_lower[k] for k in cols_lower if any(w in k for w in ["dept", "department", "branch", "program"])), None)
    role_col = next((cols_lower[k] for k in cols_lower if any(w in k for w in ["role", "type", "year", "designation"])), None)

    present_count = total_registered
    absent_count = 0
    if status_col is not None:
        vals = df[status_col].astype(str).str.strip().str.lower()
        present_mask = vals.isin({"present", "p", "yes", "1", "true", "attended"})
        absent_mask = vals.isin({"absent", "a", "no", "0", "false", "missed"})
        if present_mask.any() or absent_mask.any():
            present_count = int(present_mask.sum())
            absent_count = int(absent_mask.sum())

    attendance_rate = round((present_count / total_registered) * 100, 1) if total_registered > 0 else 0.0

    by_department: dict[str, int] = {}
    if dept_col is not None:
        if status_col is not None:
            vals = df[status_col].astype(str).str.strip().str.lower()
            sub = df[vals.isin({"present", "p", "yes", "1", "true", "attended"})] if vals.isin({"present", "p", "yes", "1", "true", "attended"}).any() else df
        else:
            sub = df
        counts = sub[dept_col].fillna("Unspecified").astype(str).str.strip().value_counts()
        by_department = {str(k): int(v) for k, v in counts.items()}

    by_role: dict[str, int] = {}
    if role_col is not None:
        counts = df[role_col].fillna("Unspecified").astype(str).str.strip().value_counts()
        by_role = {str(k): int(v) for k, v in counts.items()}

    return {
        "source_file": filename,
        "total_registered": total_registered,
        "present_count": present_count,
        "absent_count": absent_count,
        "attendance_rate_pct": attendance_rate,
        "by_department": by_department,
        "by_role": by_role,
    }


def _extract_common_themes(comments: list[str], top_n: int = 6) -> list[dict[str, Any]]:
    if not comments:
        return []
    phrase_counts: Counter[str] = Counter()
    for text in comments:
        tokens = [
            tok for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9&-]{2,}", text.lower())
            if tok not in THEME_STOPWORDS
        ]
        seen_in_comment: set[str] = set()
        # Capture meaningful bigrams and standalone domain keywords
        for i in range(len(tokens)):
            w1 = tokens[i]
            if w1 not in seen_in_comment:
                phrase_counts[w1] += 1
                seen_in_comment.add(w1)
            if i + 1 < len(tokens):
                bg = f"{w1} {tokens[i + 1]}"
                if bg not in seen_in_comment:
                    phrase_counts[bg] += 1
                    seen_in_comment.add(bg)

    # Prefer bigrams when they occur often; filter subsumed unigrams
    ranked = phrase_counts.most_common(24)
    bigrams = [(p, c) for p, c in ranked if " " in p and c >= 2]
    selected: list[dict[str, Any]] = []
    used_words: set[str] = set()
    for p, c in bigrams:
        selected.append({"theme": p, "mentions": c})
        used_words.update(p.split())
        if len(selected) >= top_n:
            break
    if len(selected) < top_n:
        for p, c in ranked:
            if " " not in p and p not in used_words and c >= 2:
                selected.append({"theme": p, "mentions": c})
                if len(selected) >= top_n:
                    break
    return selected


def _analyze_feedback_df(df: pd.DataFrame, filename: str) -> dict[str, Any]:
    pd = _pandas()
    df = df.dropna(how="all").copy()
    cols_lower = {str(c).strip().lower(): c for c in df.columns}
    response_count = int(len(df))

    rating_col = next((cols_lower[k] for k in cols_lower if any(w in k for w in ["rating", "score", "overall", "satisfaction", "stars"])), None)
    comment_col = next((cols_lower[k] for k in cols_lower if any(w in k for w in ["feedback", "comment", "remark", "suggestion", "review", "response"])), None)

    avg_rating = None
    rating_distribution: dict[str, int] = {}
    if rating_col is not None:
        numeric_ratings = pd.to_numeric(df[rating_col], errors="coerce").dropna()
        if len(numeric_ratings) > 0:
            avg_rating = round(float(numeric_ratings.mean()), 2)
            dist = numeric_ratings.round().astype(int).value_counts().sort_index()
            rating_distribution = {str(k): int(v) for k, v in dist.items()}

    sentiment_counts = {"positive": 0, "neutral": 0, "negative": 0}
    sample_quotes: list[dict[str, str]] = []
    seen_quotes: set[str] = set()
    compound_scores: list[float] = []
    all_comments: list[str] = []

    if comment_col is not None:
        comments = df[comment_col].dropna().astype(str).str.strip()
        for text in comments:
            if not text:
                continue
            all_comments.append(text)
            vs = _VADER.polarity_scores(text)
            c = vs["compound"]
            compound_scores.append(c)
            if c >= 0.05:
                label = "positive"
            elif c <= -0.05:
                label = "negative"
            else:
                label = "neutral"
            sentiment_counts[label] += 1
            norm_q = text.lower()
            if len(sample_quotes) < 5 and norm_q not in seen_quotes:
                seen_quotes.add(norm_q)
                sample_quotes.append({"sentiment": label, "quote": text[:200]})

    total_sent = sum(sentiment_counts.values())
    sentiment_percentages = {
        k: round((v / total_sent) * 100, 1) if total_sent > 0 else 0.0
        for k, v in sentiment_counts.items()
    }
    avg_compound = round(sum(compound_scores) / len(compound_scores), 3) if compound_scores else 0.0
    common_themes = _extract_common_themes(all_comments, top_n=6)

    return {
        "source_file": filename,
        "response_count": response_count,
        "average_rating": avg_rating,
        "rating_scale": "5",
        "rating_distribution": rating_distribution,
        "sentiment_counts": sentiment_counts,
        "sentiment_percentages": sentiment_percentages,
        "average_vader_compound": avg_compound,
        "common_themes": common_themes,
        "sample_quotes": sample_quotes,
    }


def _extract_timeline(text: str, source_file: str) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    line_time_re = re.compile(
        r"(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?(?:\s*[-–to]+\s*\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?)?)\s*[:\-|]\s*(.+)"
    )
    inline_seg_re = re.compile(r"(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?)\s+([^;.\n]+)")

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.lower().startswith("schedule:") or ";" in line:
            body = line.split(":", 1)[1] if line.lower().startswith("schedule:") else line
            segments = [s.strip() for s in body.split(";") if s.strip()]
            matched_inline = False
            for seg in segments:
                m_in = inline_seg_re.match(seg)
                if m_in:
                    matched_inline = True
                    items.append(
                        {
                            "time": m_in.group(1).strip(),
                            "activity": m_in.group(2).strip().rstrip(".")[:160],
                            "source": source_file,
                        }
                    )
            if matched_inline:
                continue

        m = line_time_re.search(line)
        if m:
            items.append(
                {
                    "time": m.group(1).strip(),
                    "activity": m.group(2).strip()[:160],
                    "source": source_file,
                }
            )
    return items


def _pyplot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def _render_attendance_chart(event_id: str, att: dict[str, Any]) -> str | None:
    by_dept = att.get("by_department") or {}
    if by_dept:
        labels = list(by_dept.keys())
        values = list(by_dept.values())
        title = "Participants Present by Department"
        colors = ["#1E3A5F"] * len(labels)
    elif att.get("total_registered"):
        labels = ["Registered", "Attended", "Absent"]
        values = [att.get("total_registered", 0), att.get("present_count", 0), att.get("absent_count", 0)]
        title = f"Participant Attendance Overview ({att.get('attendance_rate_pct', 0)}% Turnout)"
        colors = ["#2B6CB0", "#2F855A", "#C53030"]
    else:
        return None

    plt = _pyplot()
    fig, ax = plt.subplots(figsize=(6.2, 3.1), dpi=160)
    bars = ax.bar(labels, values, color=colors, width=0.5)
    ax.set_title(title, fontsize=11, fontweight="bold", color="#1A202C")
    ax.set_ylabel("Participants", fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{int(h)}", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
    plt.xticks(rotation=12 if len(labels) > 3 else 0, ha="center" if len(labels) <= 3 else "right", fontsize=8.5)
    plt.tight_layout()
    out_file = settings.charts_dir / f"{event_id}_attendance.png"
    fig.savefig(out_file, bbox_inches="tight")
    plt.close(fig)
    return f"charts/{out_file.name}"


def _render_feedback_chart(event_id: str, fb: dict[str, Any]) -> str | None:
    sc = fb.get("sentiment_counts") or {}
    rdist = fb.get("rating_distribution") or {}
    if sum(sc.values()) == 0 and not rdist:
        return None

    plt = _pyplot()
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.1), dpi=160)

    # Panel 1: VADER Sentiment
    ax1 = axes[0]
    s_labels = ["Positive", "Neutral", "Negative"]
    s_values = [sc.get("positive", 0), sc.get("neutral", 0), sc.get("negative", 0)]
    s_colors = ["#2F855A", "#718096", "#C53030"]
    bars1 = ax1.bar(s_labels, s_values, color=s_colors, width=0.48)
    ax1.set_title("Feedback Sentiment (VADER)", fontsize=10.5, fontweight="bold", color="#1A202C")
    ax1.set_ylabel("Responses", fontsize=9)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)
    for b in bars1:
        h = b.get_height()
        ax1.annotate(f"{int(h)}", xy=(b.get_x() + b.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)

    # Panel 2: Rating Distribution
    ax2 = axes[1]
    if rdist:
        r_labels = [f"{k}★" for k in rdist.keys()]
        r_values = list(rdist.values())
        bars2 = ax2.bar(r_labels, r_values, color="#1E3A5F", width=0.48)
        ax2.set_title(f"Rating Distribution (Avg {fb.get('average_rating', 'N/A')}/5)", fontsize=10.5, fontweight="bold", color="#1A202C")
        ax2.set_ylabel("Count", fontsize=9)
        ax2.grid(axis="y", linestyle="--", alpha=0.35)
        ax2.set_axisbelow(True)
        for b in bars2:
            h = b.get_height()
            ax2.annotate(f"{int(h)}", xy=(b.get_x() + b.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
    else:
        ax2.text(0.5, 0.5, "No numeric ratings", ha="center", va="center", fontsize=9, color="#718096")
        ax2.axis("off")

    plt.tight_layout()
    out_file = settings.charts_dir / f"{event_id}_feedback.png"
    fig.savefig(out_file, bbox_inches="tight")
    plt.close(fig)
    return f"charts/{out_file.name}"
