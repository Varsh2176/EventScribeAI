import os
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from abc import ABC, abstractmethod
from pathlib import Path
import re
from typing import Any

import numpy as np

from ..config import settings
from .embedder import MODEL_MARK
from ..db import db_session
from .embedder import embedder


SECTION_CATEGORY_WEIGHTS: dict[str, dict[str, float]] = {
    "overview": {"brochure_brief": 0.14, "schedule": 0.04, "attendance": -0.18, "feedback": -0.18},
    "objectives": {"brochure_brief": 0.16, "speaker_bio": 0.04, "attendance": -0.20, "feedback": -0.18},
    "speakers": {"speaker_bio": 0.18, "brochure_brief": 0.15, "attendance": -0.22, "feedback": -0.22},
    "schedule": {"schedule": 0.18, "brochure_brief": 0.12, "attendance": -0.20, "feedback": -0.20},
    "attendance": {"attendance": 0.18, "brochure_brief": 0.08, "feedback": -0.12},
    "feedback": {"feedback": 0.18, "brochure_brief": 0.04, "attendance": -0.12},
    "outcomes": {"brochure_brief": 0.14, "feedback": 0.08, "attendance": -0.12},
    "conclusion": {"brochure_brief": 0.12, "feedback": 0.06, "attendance": -0.10},
}


def _token_set(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


class VectorStore(ABC):
    @abstractmethod
    def rebuild_event_index(self, event_id: str) -> int:
        ...

    @abstractmethod
    def search(self, event_id: str, query: str, top_k: int = 6, section_id: str | None = None) -> list[dict[str, Any]]:
        ...


_faiss = None
_faiss_checked = False


def _faiss_lib():
    """Import FAISS on first retrieval, not while the API process is starting."""
    global _faiss, _faiss_checked
    if not _faiss_checked:
        _faiss_checked = True
        try:
            import faiss as module

            if hasattr(module, "omp_set_num_threads"):
                module.omp_set_num_threads(1)
            _faiss = module
        except Exception:
            _faiss = None
    return _faiss


class FaissVectorStore(VectorStore):
    """Per-event FAISS IndexFlatIP (cosine similarity via normalized vectors), rebuilt from SQLite chunks."""

    def _index_path(self, event_id: str) -> Path:
        return settings.vectors_dir / f"{event_id}.faiss"

    def _mark_path(self, event_id: str) -> Path:
        return settings.vectors_dir / f"{event_id}.model"

    def _index_compatible(self, event_id: str, index) -> bool:
        mark = self._mark_path(event_id)
        if not mark.exists() or mark.read_text(encoding="utf-8").strip() != MODEL_MARK:
            return False
        return int(getattr(index, "d", 0)) == embedder.dimension

    def _write_mark(self, event_id: str) -> None:
        self._mark_path(event_id).write_text(MODEL_MARK, encoding="utf-8")

    def _fetch_event_chunks(self, event_id: str) -> list[dict[str, Any]]:
        with db_session() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.document_id, c.chunk_index, c.source_label, c.page_or_row,
                       c.text, c.masked_text, d.filename, d.doc_category
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.event_id = ? AND d.is_duplicate = 0
                ORDER BY c.created_at ASC, c.chunk_index ASC
                """,
                (event_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def _npy_path(self, event_id: str) -> Path:
        return settings.vectors_dir / f"{event_id}.npy"

    def rebuild_event_index(self, event_id: str) -> int:
        chunks = self._fetch_event_chunks(event_id)
        idx_path = self._index_path(event_id)
        npy_path = self._npy_path(event_id)
        if not chunks:
            for path in (idx_path, npy_path, self._mark_path(event_id)):
                if path.exists():
                    path.unlink()
            return 0

        texts = [c["text"] for c in chunks]
        vectors = embedder.encode(texts)
        faiss_mod = _faiss_lib()
        if faiss_mod is not None:
            dim = vectors.shape[1]
            index = faiss_mod.IndexFlatIP(dim)
            index.add(vectors)
            faiss_mod.write_index(index, str(idx_path))
            self._write_mark(event_id)
        else:
            np.save(str(npy_path), vectors)
            self._write_mark(event_id)
        return len(chunks)

    def search(
        self,
        event_id: str,
        query: str,
        top_k: int = 6,
        section_id: str | None = None,
    ) -> list[dict[str, Any]]:
        chunks = self._fetch_event_chunks(event_id)
        if not chunks:
            return []

        q_vec = embedder.encode([query])
        fetch_k = min(max(top_k * 3, 12), len(chunks))

        faiss_mod = _faiss_lib()
        if faiss_mod is not None:
            idx_path = self._index_path(event_id)
            if not idx_path.exists():
                self.rebuild_event_index(event_id)
            if not idx_path.exists():
                return []
            index = faiss_mod.read_index(str(idx_path))
            if index.ntotal != len(chunks) or not self._index_compatible(event_id, index):
                self.rebuild_event_index(event_id)
                index = faiss_mod.read_index(str(idx_path))
            scores, indices = index.search(q_vec, fetch_k)
            raw_pairs = list(zip(scores[0], indices[0]))
        else:
            npy_path = self._npy_path(event_id)
            if not npy_path.exists():
                self.rebuild_event_index(event_id)
            mark = self._mark_path(event_id)
            mat = np.load(str(npy_path))
            mark_ok = mark.exists() and mark.read_text(encoding="utf-8").strip() == MODEL_MARK
            if len(mat) != len(chunks) or not mark_ok or mat.shape[1] != embedder.dimension:
                self.rebuild_event_index(event_id)
                mat = np.load(str(npy_path))
            sims = (mat @ q_vec[0]).tolist()
            ranked = sorted(enumerate(sims), key=lambda x: x[1], reverse=True)[:fetch_k]
            raw_pairs = [(s, i) for i, s in ranked]

        cat_weights = SECTION_CATEGORY_WEIGHTS.get(section_id or "", {})
        q_low = query.lower()
        # Apply query-intent category adjustments when section_id isn't explicitly passed
        if not cat_weights:
            if any(w in q_low for w in ["speaker", "resource person", "trainer", "keynote", "venue", "date", "objective"]):
                cat_weights = SECTION_CATEGORY_WEIGHTS["speakers"]
            elif any(w in q_low for w in ["feedback", "rating", "sentiment", "comment"]):
                cat_weights = SECTION_CATEGORY_WEIGHTS["feedback"]
            elif any(w in q_low for w in ["attendance", "present", "absent", "registered"]):
                cat_weights = SECTION_CATEGORY_WEIGHTS["attendance"]

        candidates: list[dict[str, Any]] = []
        for raw_score, idx in raw_pairs:
            if idx < 0 or idx >= len(chunks):
                continue
            item = dict(chunks[idx])
            base_score = float(raw_score)
            adj = cat_weights.get(item.get("doc_category", "general"), 0.0)
            final_score = base_score + adj
            item["raw_score"] = round(base_score, 4)
            item["score"] = round(final_score, 4)
            candidates.append(item)

        candidates.sort(key=lambda x: x["score"], reverse=True)

        # Relevance threshold + overlapping/duplicate chunk filtering
        selected: list[dict[str, Any]] = []
        selected_tokens: list[set[str]] = []
        for cand in candidates:
            if selected and cand["raw_score"] < 0.16 and cand["score"] < 0.22:
                continue
            toks = _token_set(cand["text"])
            # Skip near-overlapping chunks (e.g., >80% Jaccard overlap from sliding window or repeated CSV rows)
            is_overlap = False
            for prev_toks in selected_tokens:
                if toks and prev_toks:
                    jaccard = len(toks & prev_toks) / max(1, len(toks | prev_toks))
                    if jaccard >= 0.78:
                        is_overlap = True
                        break
            if is_overlap:
                continue
            selected.append(cand)
            selected_tokens.append(toks)
            if len(selected) >= top_k:
                break

        return selected


vector_store: VectorStore = FaissVectorStore()
