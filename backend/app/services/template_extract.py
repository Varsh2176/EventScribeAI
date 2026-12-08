"""Read structure and supported formatting from an uploaded college template.

The extracted file is never stored as an event document and its prose is not
returned, so dates, speakers, and counts cannot enter retrieval.
"""

from __future__ import annotations

import io
import re
from html.parser import HTMLParser

from fastapi import HTTPException

MAX_BYTES = 8 * 1024 * 1024
HEADING_RE = re.compile(r"^(#{1,3}\s+|(?:\d{1,2}[\.\)]\s+))(.+)$")


def extract_template_file(filename: str, data: bytes) -> dict:
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Template files must be 8 MB or smaller")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "docx":
        return _from_docx(filename, data)
    if ext == "pdf":
        return _from_pdf(filename, data)
    if ext in {"html", "htm"}:
        return _from_html(filename, data)
    if ext == "txt":
        return _from_text(filename, data)
    raise HTTPException(status_code=400, detail="Upload a DOCX, PDF, HTML, or TXT template")


def _clean_heading(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip(" \t-:#")
    text = re.sub(r"^(#{1,3}\s+|\d{1,2}[\.\)]\s+)", "", text).strip()
    return text[:120]


def _pack(filename: str, kind: str, headings: list[dict], layout: dict, detected: list[str], unsupported: list[str], tables: int = 0, images: int = 0) -> dict:
    unique: list[dict] = []
    seen: set[str] = set()
    for heading in headings:
        title = _clean_heading(heading.get("title") or "")
        if len(title) < 2 or title.lower() in seen:
            continue
        seen.add(title.lower())
        unique.append({"title": title, "level": heading.get("level") or 1})
        if len(unique) >= 20:
            break
    return {
        "filename": filename,
        "file_kind": kind,
        "headings": unique,
        "layout": layout,
        "detected": detected,
        "unsupported": unsupported,
        "tables_found": tables,
        "images_found": images,
        "ignored_prose_note": "Body text, dates, names, and counts from this file are not stored and are not used as event evidence.",
    }


def _from_docx(filename: str, data: bytes) -> dict:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    document = Document(io.BytesIO(data))
    headings = []
    alignments = []
    for paragraph in document.paragraphs:
        style = (paragraph.style.name or "") if paragraph.style is not None else ""
        text = paragraph.text.strip()
        if not text:
            continue
        if style.lower().startswith("heading"):
            level = 1
            digits = re.findall(r"\d+", style)
            if digits:
                level = int(digits[0])
            headings.append({"title": text, "level": level})
        elif HEADING_RE.match(text) and len(text) < 90:
            headings.append({"title": text, "level": 1})
        if paragraph.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
            alignments.append("justify")
        elif paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER:
            alignments.append("center")
        elif paragraph.alignment == WD_ALIGN_PARAGRAPH.LEFT:
            alignments.append("left")

    layout: dict = {}
    detected = []
    unsupported = []
    if headings:
        detected.append("headings")
    else:
        unsupported.append("No heading styles or numbered headings were found")

    section = document.sections[0] if document.sections else None
    if section is not None:
        def inches(value):
            try:
                return round(value.inches, 2)
            except Exception:
                return None

        margins = {
            "margin_top_in": inches(section.top_margin),
            "margin_bottom_in": inches(section.bottom_margin),
            "margin_left_in": inches(section.left_margin),
            "margin_right_in": inches(section.right_margin),
        }
        if any(value is not None for value in margins.values()):
            layout.update({key: value for key, value in margins.items() if value is not None})
            detected.append("margins")
        header = " ".join(p.text.strip() for p in section.header.paragraphs if p.text.strip())[:180]
        footer = " ".join(p.text.strip() for p in section.footer.paragraphs if p.text.strip())[:180]
        if header:
            layout["header_text"] = header
            detected.append("header")
        if footer:
            layout["footer_text"] = footer
            detected.append("footer")
        if section.page_width and section.page_height and section.page_width > section.page_height:
            layout["orientation"] = "landscape"
            detected.append("orientation")

    try:
        font_name = document.styles["Normal"].font.name
        font_size = document.styles["Normal"].font.size
        if font_name:
            layout["font_family"] = font_name
            detected.append("font")
        if font_size is not None:
            layout["font_size_pt"] = round(font_size.pt, 1)
            detected.append("font size")
    except Exception:
        unsupported.append("The normal paragraph font could not be read")

    if alignments:
        layout["body_align"] = max(set(alignments), key=alignments.count)
        if layout["body_align"] == "center":
            layout["body_align"] = "left"
        detected.append("alignment")

    tables = len(document.tables)
    images = 0
    try:
        images = len(document.inline_shapes)
    except Exception:
        images = 0
    if tables:
        detected.append("tables")
    if images:
        detected.append("images")
    unsupported.append("Exact Word pagination, text boxes, and theme colors are not copied")
    return _pack(filename, "docx", headings, layout, detected, unsupported, tables, images)


def _from_pdf(filename: str, data: bytes) -> dict:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    lines: list[str] = []
    for page in reader.pages[:12]:
        text = page.extract_text() or ""
        lines.extend(text.splitlines())
    headings = []
    for line in lines:
        stripped = line.strip()
        if HEADING_RE.match(stripped) and len(stripped) < 90:
            headings.append({"title": stripped, "level": 1})
        elif stripped.isupper() and 4 <= len(stripped) <= 70 and any(ch.isalpha() for ch in stripped):
            headings.append({"title": stripped.title(), "level": 1})
    return _pack(
        filename,
        "pdf",
        headings,
        {},
        ["headings"] if headings else [],
        [
            "PDF extraction recovers heading text only.",
            "Fonts, margins, borders, headers, and exact layout are not reproduced from PDF.",
        ],
    )


class _HeadingParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.headings: list[dict] = []
        self._capture: str | None = None
        self._buffer: list[str] = []
        self.fonts: list[str] = []

    def handle_starttag(self, tag, attrs):
        attr = {key.lower(): value for key, value in attrs}
        if tag in {"h1", "h2", "h3"}:
            self._capture = tag
            self._buffer = []
        style = attr.get("style") or ""
        match = re.search(r"font-family\s*:\s*([^;]+)", style, re.I)
        if match:
            self.fonts.append(match.group(1).split(",")[0].strip(" \"'"))

    def handle_data(self, data):
        if self._capture:
            self._buffer.append(data)

    def handle_endtag(self, tag):
        if self._capture == tag:
            self.headings.append({"title": " ".join(self._buffer), "level": int(tag[1])})
            self._capture = None
            self._buffer = []


def _from_html(filename: str, data: bytes) -> dict:
    raw = data.decode("utf-8", errors="replace")
    if re.search(r"<\s*script|javascript:", raw, re.I):
        raw = re.sub(r"<\s*script[\s\S]*?<\s*/\s*script\s*>", " ", raw, flags=re.I)
        raw = re.sub(r"javascript:", "", raw, flags=re.I)
    parser = _HeadingParser()
    parser.feed(raw)
    layout = {}
    detected = []
    if parser.fonts:
        layout["font_family"] = parser.fonts[0][:40]
        detected.append("font")
    if parser.headings:
        detected.append("headings")
    return _pack(
        filename,
        "html",
        parser.headings,
        layout,
        detected,
        ["HTML margins, borders, and page size are not copied. Scripts are discarded."],
    )


def _from_text(filename: str, data: bytes) -> dict:
    text = data.decode("utf-8", errors="replace")
    headings = []
    for line in text.splitlines():
        stripped = line.strip()
        if HEADING_RE.match(stripped) and len(stripped) < 90:
            headings.append({"title": stripped, "level": 1})
        elif stripped.isupper() and 4 <= len(stripped) <= 70 and any(ch.isalpha() for ch in stripped):
            headings.append({"title": stripped.title(), "level": 1})
    return _pack(
        filename,
        "txt",
        headings,
        {},
        ["headings"] if headings else [],
        ["Plain text has no fonts, margins, borders, headers, or page layout to copy."],
    )
