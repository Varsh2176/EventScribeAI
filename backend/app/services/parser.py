import hashlib
import io
from pathlib import Path
from typing import Any

import docx
import imagehash
import pandas as pd
from PIL import ExifTags, Image
from pypdf import PdfReader


SUPPORTED_TEXT_EXTS = {".txt", ".md", ".csv", ".xlsx", ".xls", ".pdf", ".docx"}
SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def chunk_text(text: str, page_or_row: str = "", chunk_size: int = 750, overlap: int = 120) -> list[dict[str, str]]:
    cleaned = "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
    if not cleaned:
        return []
    chunks: list[dict[str, str]] = []
    start = 0
    n = len(cleaned)
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            # Try to break at sentence or newline boundary
            boundary = max(cleaned.rfind("\n", start, end), cleaned.rfind(". ", start, end))
            if boundary > start + chunk_size // 2:
                end = boundary + 1
        snippet = cleaned[start:end].strip()
        if snippet:
            chunks.append({"text": snippet, "page_or_row": page_or_row})
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks


def extract_document_content(file_path: Path, filename: str) -> dict[str, Any]:
    ext = Path(filename).suffix.lower()
    raw_bytes = file_path.read_bytes()
    file_hash = sha256_bytes(raw_bytes)

    if ext in SUPPORTED_IMAGE_EXTS:
        return _extract_image(file_path, filename, file_hash)
    if ext == ".pdf":
        return _extract_pdf(file_path, filename, file_hash)
    if ext == ".docx":
        return _extract_docx(file_path, filename, file_hash)
    if ext == ".csv":
        return _extract_table(file_path, filename, file_hash, is_csv=True)
    if ext in {".xlsx", ".xls"}:
        return _extract_table(file_path, filename, file_hash, is_csv=False)
    if ext in {".txt", ".md"}:
        text = raw_bytes.decode("utf-8", errors="replace")
        chunks = chunk_text(text, page_or_row="Document")
        return {
            "file_type": ext.lstrip("."),
            "file_hash": file_hash,
            "phash": "",
            "page_count": 1,
            "extracted_text": text,
            "chunks": chunks,
            "metadata": {"encoding": "utf-8"},
        }

    raise ValueError(f"Unsupported file extension: {ext}")


def _extract_pdf(file_path: Path, filename: str, file_hash: str) -> dict[str, Any]:
    reader = PdfReader(str(file_path))
    pages_text: list[str] = []
    chunks: list[dict[str, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages_text.append(f"[Page {idx}]\n{txt}")
            chunks.extend(chunk_text(txt, page_or_row=f"Page {idx}"))
    full_text = "\n\n".join(pages_text)
    if not full_text:
        full_text = f"[Scanned or empty PDF: {filename}. No embedded text layer detected.]"
        chunks = [{"text": full_text, "page_or_row": "Page 1"}]
    return {
        "file_type": "pdf",
        "file_hash": file_hash,
        "phash": "",
        "page_count": max(1, len(reader.pages)),
        "extracted_text": full_text,
        "chunks": chunks,
        "metadata": {"pages": len(reader.pages)},
    }


def _extract_docx(file_path: Path, filename: str, file_hash: str) -> dict[str, Any]:
    doc = docx.Document(str(file_path))
    parts: list[str] = []
    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            parts.append(t)
    for t_idx, table in enumerate(doc.tables, start=1):
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            parts.append(f"[Table {t_idx}]\n" + "\n".join(rows_txt))
    full_text = "\n".join(parts)
    chunks = chunk_text(full_text, page_or_row="DOCX Body")
    return {
        "file_type": "docx",
        "file_hash": file_hash,
        "phash": "",
        "page_count": max(1, len(parts) // 25 + 1),
        "extracted_text": full_text,
        "chunks": chunks,
        "metadata": {"paragraphs": len(doc.paragraphs), "tables": len(doc.tables)},
    }


def _extract_table(file_path: Path, filename: str, file_hash: str, is_csv: bool) -> dict[str, Any]:
    if is_csv:
        df = pd.read_csv(file_path)
    else:
        df = pd.read_excel(file_path)
    df = df.dropna(how="all")
    cols = [str(c).strip() for c in df.columns]
    lines = ["Columns: " + ", ".join(cols)]
    chunks: list[dict[str, str]] = []

    batch_size = 20
    for start in range(0, len(df), batch_size):
        sub = df.iloc[start : start + batch_size]
        batch_lines = []
        for row_idx, (_, row) in enumerate(sub.iterrows(), start=start + 1):
            vals = [f"{col}={str(row.iloc[i]).strip()}" for i, col in enumerate(cols) if pd.notna(row.iloc[i])]
            if vals:
                line = f"Row {row_idx}: " + "; ".join(vals)
                batch_lines.append(line)
                lines.append(line)
        if batch_lines:
            chunks.append(
                {
                    "text": f"{filename} ({', '.join(cols)}):\n" + "\n".join(batch_lines),
                    "page_or_row": f"Rows {start + 1}-{min(start + batch_size, len(df))}",
                }
            )
    full_text = "\n".join(lines)
    return {
        "file_type": "csv" if is_csv else "xlsx",
        "file_hash": file_hash,
        "phash": "",
        "page_count": max(1, len(df)),
        "extracted_text": full_text,
        "chunks": chunks or [{"text": full_text, "page_or_row": "Header"}],
        "metadata": {"row_count": int(len(df)), "columns": cols},
    }


def _extract_image(file_path: Path, filename: str, file_hash: str) -> dict[str, Any]:
    with Image.open(file_path) as img:
        width, height = img.size
        img_format = img.format or "IMAGE"
        phash = str(imagehash.phash(img))
        exif_summary: dict[str, str] = {}
        try:
            raw_exif = img.getexif()
            for tag_id, val in raw_exif.items():
                tag = ExifTags.TAGS.get(tag_id, str(tag_id))
                if tag in {"DateTime", "DateTimeOriginal", "Make", "Model"}:
                    exif_summary[tag] = str(val)
        except Exception:
            pass

    desc = f"Event Photograph: {filename} ({width}x{height} {img_format})."
    if exif_summary:
        desc += " EXIF metadata: " + ", ".join(f"{k}={v}" for k, v in exif_summary.items()) + "."
    return {
        "file_type": "image",
        "file_hash": file_hash,
        "phash": phash,
        "page_count": 1,
        "extracted_text": desc,
        "chunks": [{"text": desc, "page_or_row": "Photo"}],
        "metadata": {"width": width, "height": height, "format": img_format, "exif": exif_summary},
    }
