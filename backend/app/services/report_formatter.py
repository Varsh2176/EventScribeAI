import html
import re
from typing import Any

from ..models import ReportDocumentModel


def build_source_reference_index(model: ReportDocumentModel) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Builds a deduplicated numbered source reference list [1], [2], ... and filename->index lookup."""
    refs_by_file: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for s in model.sources_appendix or []:
        fname = (s.get("filename") or "").strip()
        if not fname:
            continue
        if fname not in refs_by_file:
            refs_by_file[fname] = {
                "filename": fname,
                "category": (s.get("category") or "general").replace("_", " "),
                "pages": str(s.get("pages") or "1"),
                "locators": set(),
            }
            order.append(fname)

    for sec in model.sections or []:
        for ev in sec.evidence_refs or []:
            fname = (ev.filename or "").strip()
            if not fname:
                continue
            if fname not in refs_by_file:
                refs_by_file[fname] = {
                    "filename": fname,
                    "category": "source",
                    "pages": "1",
                    "locators": set(),
                }
                order.append(fname)
            loc = (ev.page_or_row or "").strip()
            if loc:
                refs_by_file[fname]["locators"].add(loc)

    indexed: list[dict[str, str]] = []
    name_to_num: dict[str, int] = {}
    for idx, fname in enumerate(order, start=1):
        entry = refs_by_file[fname]
        name_to_num[fname] = idx
        locs = sorted(entry["locators"])
        locator_str = ", ".join(locs[:5]) if locs else f"{entry['pages']} page(s)/row(s)"
        indexed.append(
            {
                "num": str(idx),
                "filename": fname,
                "category": entry["category"],
                "locators": locator_str,
            }
        )
    return indexed, name_to_num


def normalize_inline_citations(text: str, name_to_num: dict[str, int]) -> str:
    """Replaces raw filenames like [workshop_brief.txt], (feedback_sample.csv), or 【2】 with [1], [2], ..."""
    if not text:
        return ""
    out = text
    out = re.sub(r"【\s*(\d+)\s*】", r"[\1]", out)

    for fname, num in sorted(name_to_num.items(), key=lambda x: len(x[0]), reverse=True):
        esc_name = re.escape(fname)
        # Match [filename], (filename), 【filename】, or [filename · Page 1]
        out = re.sub(rf"[\[\(【]\s*{esc_name}(?:\s*[·,|]\s*[^\]\)】]*)?\s*[\]\)】]", f"[{num}]", out)
        out = re.sub(rf"\b{esc_name}\b", f"[{num}]", out)

    out = re.sub(r"(\[\d+\])(?:\s*\1)+", r"\1", out)
    return out


def sanitize_missing_placeholders(text: str, is_final: bool = True) -> str:
    """Removes internal UI instructions such as '[Not provided – add in Verification Center]' from report prose."""
    if not text:
        return ""
    cleaned = re.sub(
        r"\s*\[Not provided\s*[–-]\s*add[^\]]*\]",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\s*\[Not provided\s*[–-]\s*upload[^\]]*\]",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*\[Not provided\]", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+\.", ".", cleaned)
    lines = [
        ln for ln in cleaned.splitlines()
        if not ln.strip().startswith("Verification Advisory —")
        and not ln.strip().startswith("Missing Information Notice:")
    ]
    return "\n".join(lines).strip()


def clean_report_text(text: str, name_to_num: dict[str, int], is_final: bool = True) -> str:
    step1 = sanitize_missing_placeholders(text, is_final=is_final)
    return normalize_inline_citations(step1, name_to_num)


def _inline_md_to_html(escaped_line: str) -> str:
    """Converts **bold**, *italic*, `code`, and [1] citations on already HTML-escaped text."""
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped_line)
    s = re.sub(r"__(.+?)__", r"<u>\1</u>", s)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[(\d+)\]", r'<sup class="cite-ref">[\1]</sup>', s)
    return s


def markdown_to_safe_html(text: str) -> str:
    """Safely converts Markdown paragraphs, headings, lists, and tables into sanitized HTML."""
    if not text:
        return ""

    lines = text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i].rstrip()
        stripped = raw.strip()
        if not stripped:
            i += 1
            continue

        # Markdown headings (###, ##, #)
        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            lvl = min(4, len(hm.group(1)) + 1)
            out.append(f"<h{lvl} class=\"md-subhead\">{_inline_md_to_html(html.escape(hm.group(2)))}</h{lvl}>")
            i += 1
            continue

        # Markdown table (| col1 | col2 |)
        if stripped.startswith("|") and "|" in stripped[1:]:
            tbl_lines = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            if len(tbl_lines) >= 2:
                headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
                start_row = 2 if re.match(r"^\|?[\s:\-|]+\|?$", tbl_lines[1]) else 1
                ths = "".join(f"<th>{_inline_md_to_html(html.escape(h))}</th>" for h in headers)
                body_rows = []
                for row_line in tbl_lines[start_row:]:
                    cells = [c.strip() for c in row_line.strip("|").split("|")]
                    tds = "".join(f"<td>{_inline_md_to_html(html.escape(c))}</td>" for c in cells)
                    body_rows.append(f"<tr>{tds}</tr>")
                out.append(f'<table class="data-table"><thead><tr>{ths}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>')
                continue

        # Unordered list (- , * , • ) — allow single blank lines between items
        if re.match(r"^(?:[-*•])\s+(.+)$", stripped):
            items = []
            while i < n:
                cur = lines[i].strip()
                if not cur and i + 1 < n and re.match(r"^(?:[-*•])\s+(.+)$", lines[i + 1].strip()):
                    i += 1
                    continue
                m = re.match(r"^(?:[-*•])\s+(.+)$", cur)
                if not m:
                    break
                items.append(f"<li>{_inline_md_to_html(html.escape(m.group(1)))}</li>")
                i += 1
            out.append(f'<ul class="md-list">{"".join(items)}</ul>')
            continue

        # Ordered list (1. , 2. ) — allow single blank lines between items so numbering never resets
        if re.match(r"^\d+\.\s+(.+)$", stripped):
            items = []
            while i < n:
                cur = lines[i].strip()
                if not cur and i + 1 < n and re.match(r"^\d+\.\s+(.+)$", lines[i + 1].strip()):
                    i += 1
                    continue
                m = re.match(r"^\d+\.\s+(.+)$", cur)
                if not m:
                    break
                items.append(f"<li>{_inline_md_to_html(html.escape(m.group(1)))}</li>")
                i += 1
            out.append(f'<ol class="md-list">{"".join(items)}</ol>')
            continue

        # Normal paragraph (collect consecutive non-special lines)
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or re.match(r"^(#{1,4})\s+", nxt)
                or re.match(r"^(?:[-*•])\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
                or (nxt.startswith("|") and "|" in nxt[1:])
            ):
                break
            para_lines.append(nxt)
            i += 1
        joined = " ".join(para_lines)
        out.append(f"<p>{_inline_md_to_html(html.escape(joined))}</p>")

    return "\n".join(out)


def parse_markdown_blocks(text: str) -> list[dict[str, Any]]:
    """Parses Markdown into structured blocks (heading, ul, ol, table, paragraph) for DOCX & ReportLab."""
    if not text:
        return []

    lines = text.splitlines()
    blocks: list[dict[str, Any]] = []
    i = 0
    n = len(lines)

    while i < n:
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue

        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            blocks.append({"type": "heading", "level": len(hm.group(1)), "text": hm.group(2).strip()})
            i += 1
            continue

        if stripped.startswith("|") and "|" in stripped[1:]:
            tbl_lines = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            if len(tbl_lines) >= 2:
                headers = [c.strip() for c in tbl_lines[0].strip("|").split("|")]
                start_row = 2 if re.match(r"^\|?[\s:\-|]+\|?$", tbl_lines[1]) else 1
                rows = [[c.strip() for c in rl.strip("|").split("|")] for rl in tbl_lines[start_row:]]
                blocks.append({"type": "table", "headers": headers, "rows": rows})
                continue

        if re.match(r"^(?:[-*•])\s+(.+)$", stripped):
            items = []
            while i < n:
                cur = lines[i].strip()
                if not cur and i + 1 < n and re.match(r"^(?:[-*•])\s+(.+)$", lines[i + 1].strip()):
                    i += 1
                    continue
                m = re.match(r"^(?:[-*•])\s+(.+)$", cur)
                if not m:
                    break
                items.append(m.group(1).strip())
                i += 1
            blocks.append({"type": "ul", "items": items})
            continue

        if re.match(r"^\d+\.\s+(.+)$", stripped):
            items = []
            while i < n:
                cur = lines[i].strip()
                if not cur and i + 1 < n and re.match(r"^\d+\.\s+(.+)$", lines[i + 1].strip()):
                    i += 1
                    continue
                m = re.match(r"^\d+\.\s+(.+)$", cur)
                if not m:
                    break
                items.append(m.group(1).strip())
                i += 1
            blocks.append({"type": "ol", "items": items})
            continue

        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or re.match(r"^(#{1,4})\s+", nxt)
                or re.match(r"^(?:[-*•])\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
                or (nxt.startswith("|") and "|" in nxt[1:])
            ):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append({"type": "paragraph", "text": " ".join(para_lines)})

    return blocks


def tokenize_inline_markdown(text: str) -> list[tuple[str, str]]:
    """Splits a text string into [('normal'|'bold'|'italic'|'underline'|'code', segment), ...] for DOCX runs."""
    tokens: list[tuple[str, str]] = []
    pattern = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|`[^`]+`)")
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            tokens.append(("normal", text[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            tokens.append(("bold", tok[2:-2]))
        elif tok.startswith("__") and tok.endswith("__"):
            tokens.append(("underline", tok[2:-2]))
        elif tok.startswith("*") and tok.endswith("*"):
            tokens.append(("italic", tok[1:-1]))
        elif tok.startswith("`") and tok.endswith("`"):
            tokens.append(("code", tok[1:-1]))
        pos = m.end()
    if pos < len(text):
        tokens.append(("normal", text[pos:]))
    return tokens or [("normal", text)]
