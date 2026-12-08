import json
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
import imagehash

from ..config import settings
from ..db import db_session, parse_json_col, row_to_dict, utcnow_iso
from ..services.access import require_chunk, require_document, require_event
from ..services.analytics_service import compute_event_analytics
from ..services.classifier import classify_document, extract_facts_from_text
from ..services.parser import SUPPORTED_IMAGE_EXTS, SUPPORTED_TEXT_EXTS, extract_document_content
from ..services.security import get_current_user, mask_sensitive_text
from ..services.verify_service import compute_readiness_and_missing, detect_contradictions
from ..services.embedder import embedder
from ..services.vector_store import vector_store

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("/event/{event_id}")
def list_event_documents(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM documents WHERE event_id = ? ORDER BY created_at DESC",
                (event_id,),
            ).fetchall()
        ]
    for r in rows:
        r["metadata"] = parse_json_col(r.pop("metadata_json", "{}"), {})
        r["is_duplicate"] = bool(r["is_duplicate"])
        p = Path(r["stored_path"])
        r["asset_url"] = f"/api/data/uploads/{p.parent.name}/{p.name}" if r["file_type"] == "image" else None
    return {"documents": rows}


@router.post("/upload/{event_id}")
async def upload_documents(event_id: str, files: list[UploadFile] = File(...), user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    with db_session() as conn:
        if not conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Event not found")
        existing_docs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, filename, file_hash, phash FROM documents WHERE event_id = ?",
                (event_id,),
            ).fetchall()
        ]

    event_dir = settings.uploads_dir / event_id
    event_dir.mkdir(parents=True, exist_ok=True)
    uploaded_results = []

    for upload in files:
        fname = Path(upload.filename or "document.txt").name
        ext = Path(fname).suffix.lower()
        if ext not in SUPPORTED_TEXT_EXTS and ext not in SUPPORTED_IMAGE_EXTS:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {fname}")

        doc_id = str(uuid.uuid4())
        safe_name = f"{doc_id[:8]}_{fname}"
        dest = event_dir / safe_name
        content_bytes = await upload.read()
        if len(content_bytes) > 20 * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"{fname} is larger than 20 MB")
        dest.write_bytes(content_bytes)

        parsed = extract_document_content(dest, fname)
        doc_cat, conf = classify_document(fname, parsed["extracted_text"], parsed["file_type"])

        # Duplicate detection (exact SHA-256 or near-identical image phash)
        is_dup = 0
        dup_of = None
        for ex in existing_docs:
            if ex["file_hash"] == parsed["file_hash"]:
                is_dup = 1
                dup_of = ex["filename"]
                break
            if parsed["phash"] and ex.get("phash"):
                try:
                    dist = imagehash.hex_to_hash(parsed["phash"]) - imagehash.hex_to_hash(ex["phash"])
                    if dist <= 4:
                        is_dup = 1
                        dup_of = ex["filename"]
                        break
                except Exception:
                    pass

        now = utcnow_iso()
        _, pii_count = mask_sensitive_text(parsed["extracted_text"])

        with db_session() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, event_id, filename, stored_path, file_type, doc_category, classification_confidence,
                                       file_hash, phash, is_duplicate, duplicate_of, page_count, char_count, masked_pii_count,
                                       extracted_text, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    event_id,
                    fname,
                    str(dest),
                    parsed["file_type"],
                    doc_cat,
                    conf,
                    parsed["file_hash"],
                    parsed["phash"],
                    is_dup,
                    dup_of,
                    parsed["page_count"],
                    len(parsed["extracted_text"]),
                    pii_count,
                    parsed["extracted_text"],
                    json.dumps(parsed["metadata"]),
                    now,
                ),
            )

            first_chunk_id = None
            if not is_dup:
                for idx, ch in enumerate(parsed["chunks"]):
                    cid = str(uuid.uuid4())
                    if first_chunk_id is None:
                        first_chunk_id = cid
                    masked_txt, _ = mask_sensitive_text(ch["text"])
                    conn.execute(
                        """
                        INSERT INTO chunks (id, event_id, document_id, chunk_index, source_label, page_or_row, text, masked_text, token_estimate, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (cid, event_id, doc_id, idx, fname, ch.get("page_or_row", ""), ch["text"], masked_txt, len(ch["text"].split()), now),
                    )

                facts = extract_facts_from_text(parsed["extracted_text"], fname, doc_id, first_chunk_id)
                for f in facts:
                    conn.execute(
                        """
                        INSERT INTO facts (id, event_id, field_key, field_label, value, normalized_value, confidence,
                                           source_doc_id, source_chunk_id, source_quote, status, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'extracted', ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            event_id,
                            f["field_key"],
                            f["field_label"],
                            f["value"],
                            f["normalized_value"],
                            f["confidence"],
                            f["source_doc_id"],
                            f["source_chunk_id"],
                            f["source_quote"],
                            now,
                            now,
                        ),
                    )

        existing_docs.append({"id": doc_id, "filename": fname, "file_hash": parsed["file_hash"], "phash": parsed["phash"]})
        uploaded_results.append(
            {
                "id": doc_id,
                "filename": fname,
                "doc_category": doc_cat,
                "confidence": conf,
                "is_duplicate": bool(is_dup),
                "duplicate_of": dup_of,
                "chunks_created": 0 if is_dup else len(parsed["chunks"]),
                "masked_pii_count": pii_count,
            }
        )

    vector_store.rebuild_event_index(event_id)
    analytics = compute_event_analytics(event_id)
    contradictions = detect_contradictions(event_id)
    readiness = compute_readiness_and_missing(event_id)

    return {
        "uploaded": uploaded_results,
        "analytics": analytics,
        "contradictions_found": len([c for c in contradictions if c["status"] == "open"]),
        "readiness": readiness,
    }


@router.get("/search/{event_id}")
def rag_search(event_id: str, q: str = Query(..., min_length=2), top_k: int = 6, section_id: str | None = None, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    results = vector_store.search(event_id, q, top_k=top_k, section_id=section_id)
    return {"query": q, "embedding_mode": embedder.status, "results": results}


@router.get("/chunk/{chunk_id}")
def get_chunk(chunk_id: str, user: dict = Depends(get_current_user)):
    require_chunk(chunk_id, user)
    with db_session() as conn:
        row = row_to_dict(
            conn.execute(
                """
                SELECT c.*, d.filename, d.doc_category, d.file_type, d.stored_path
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.id = ?
                """,
                (chunk_id,),
            ).fetchone()
        )
    if not row:
        raise HTTPException(status_code=404, detail="Evidence chunk not found")
    return {"chunk": row}


@router.delete("/{doc_id}")
def delete_document(doc_id: str, user: dict = Depends(get_current_user)):
    require_document(doc_id, user)
    with db_session() as conn:
        doc = row_to_dict(conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        event_id = doc["event_id"]
        conn.execute("DELETE FROM facts WHERE source_doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    p = Path(doc["stored_path"])
    if p.exists():
        p.unlink()
    vector_store.rebuild_event_index(event_id)
    compute_event_analytics(event_id)
    readiness = compute_readiness_and_missing(event_id)
    return {"deleted": True, "readiness": readiness}


class DocCategoryUpdate(BaseModel):
    doc_category: str


@router.patch("/{doc_id}/category")
def update_document_category(doc_id: str, payload: DocCategoryUpdate, user: dict = Depends(get_current_user)):
    require_document(doc_id, user)
    allowed = {"brochure_brief", "attendance", "feedback", "schedule", "speaker_bio", "certificate_list", "photo", "general"}
    cat = payload.doc_category.strip().lower()
    if cat not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid category: {cat}")
    with db_session() as conn:
        doc = row_to_dict(conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone())
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        event_id = doc["event_id"]
        conn.execute(
            "UPDATE documents SET doc_category = ?, classification_confidence = 1.0 WHERE id = ?",
            (cat, doc_id),
        )
    vector_store.rebuild_event_index(event_id)
    analytics = compute_event_analytics(event_id)
    contradictions = detect_contradictions(event_id)
    readiness = compute_readiness_and_missing(event_id)
    return {
        "updated": True,
        "doc_id": doc_id,
        "doc_category": cat,
        "analytics": analytics,
        "contradictions_found": len([c for c in contradictions if c["status"] == "open"]),
        "readiness": readiness,
    }


@router.post("/reprocess/{event_id}")
def reprocess_event_documents(event_id: str, user: dict = Depends(get_current_user)):
    require_event(event_id, user)
    """Re-runs classification, fact extraction, FAISS indexing, analytics, and verification for an event."""
    with db_session() as conn:
        if not conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Event not found")
        docs = [
            dict(r)
            for r in conn.execute("SELECT * FROM documents WHERE event_id = ? AND is_duplicate = 0", (event_id,)).fetchall()
        ]
        # Clear auto-extracted (non-rejected, non-manual) facts before re-extracting cleanly
        conn.execute("DELETE FROM facts WHERE event_id = ? AND source_doc_id IS NOT NULL AND status = 'extracted'", (event_id,))

        now = utcnow_iso()
        for d in docs:
            new_cat, new_conf = classify_document(d["filename"], d["extracted_text"], d["file_type"])
            conn.execute(
                "UPDATE documents SET doc_category = ?, classification_confidence = ? WHERE id = ?",
                (new_cat, new_conf, d["id"]),
            )
            first_chunk = conn.execute(
                "SELECT id FROM chunks WHERE document_id = ? ORDER BY chunk_index ASC LIMIT 1",
                (d["id"],),
            ).fetchone()
            first_cid = first_chunk["id"] if first_chunk else None
            existing_verified = {
                (r["field_key"], r["normalized_value"])
                for r in conn.execute(
                    "SELECT field_key, normalized_value FROM facts WHERE event_id = ? AND status = 'verified'",
                    (event_id,),
                ).fetchall()
            }
            for f in extract_facts_from_text(d["extracted_text"], d["filename"], d["id"], first_cid):
                if (f["field_key"], f["normalized_value"]) in existing_verified:
                    continue
                conn.execute(
                    """
                    INSERT INTO facts (id, event_id, field_key, field_label, value, normalized_value, confidence,
                                       source_doc_id, source_chunk_id, source_quote, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'extracted', ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        event_id,
                        f["field_key"],
                        f["field_label"],
                        f["value"],
                        f["normalized_value"],
                        f["confidence"],
                        f["source_doc_id"],
                        f["source_chunk_id"],
                        f["source_quote"],
                        now,
                        now,
                    ),
                )

    vector_store.rebuild_event_index(event_id)
    analytics = compute_event_analytics(event_id)
    contradictions = detect_contradictions(event_id)
    readiness = compute_readiness_and_missing(event_id)
    return {
        "reprocessed": len(docs),
        "analytics": analytics,
        "contradictions_found": len([c for c in contradictions if c["status"] == "open"]),
        "readiness": readiness,
    }
