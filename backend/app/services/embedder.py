"""One shared INT8 ONNX MiniLM embedder.

The vectors match sentence-transformers/all-MiniLM-L6-v2: 384 dimensions,
mean pooling over the attention mask, then L2 normalization. FAISS indexes
built with a different runtime are rebuilt by the vector store.
"""
import logging
import os
import threading
import urllib.request
from pathlib import Path
from typing import Sequence

import numpy as np

from ..config import settings

logger = logging.getLogger(__name__)

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_MARK = "all-MiniLM-L6-v2-int8-mean-384"
MODE_LABEL = f"onnxruntime:{MODEL_ID}-int8"
MAX_LENGTH = 256
BATCH_SIZE = 4
DIMENSION = 384

_MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "models" / "all-MiniLM-L6-v2"
_FILES = {
    "model_quint8_avx2.onnx": (
        "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model_quint8_avx2.onnx"
    ),
    "tokenizer.json": (
        "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json"
    ),
}


class EmbeddingError(RuntimeError):
    """Raised when the real embedding model cannot run. No hash substitute is used."""


class LazyEmbedder:
    def __init__(self) -> None:
        self.model_name = MODEL_ID
        self.dimension = DIMENSION
        self._session = None
        self._tokenizer = None
        self._loaded = False
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def status(self) -> str:
        """Runtime label. Reading it does not load the model."""
        return MODE_LABEL

    @property
    def mode(self) -> str:
        return self.status

    def _ensure_files(self) -> None:
        _MODEL_DIR.mkdir(parents=True, exist_ok=True)
        for name, url in _FILES.items():
            path = _MODEL_DIR / name
            if path.exists() and path.stat().st_size > 0:
                continue
            logger.info("Downloading %s", name)
            try:
                urllib.request.urlretrieve(url, path)
            except Exception as exc:
                if path.exists():
                    path.unlink()
                raise EmbeddingError(f"Could not download the embedding model ({name}): {exc}") from exc

    def _load(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            configured = (settings.embedding_model or MODEL_ID).strip()
            if configured not in {MODEL_ID, "all-MiniLM-L6-v2"}:
                raise EmbeddingError(
                    f"Only {MODEL_ID} is available in this deployment. EMBEDDING_MODEL is {configured}."
                )
            self._ensure_files()
            try:
                import onnxruntime as ort
                from tokenizers import Tokenizer
            except Exception as exc:
                raise EmbeddingError(f"The ONNX embedding runtime is not installed: {exc}") from exc

            options = ort.SessionOptions()
            options.intra_op_num_threads = 1
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            try:
                tokenizer = Tokenizer.from_file(str(_MODEL_DIR / "tokenizer.json"))
                tokenizer.enable_truncation(max_length=MAX_LENGTH)
                tokenizer.enable_padding(length=None, pad_id=0, pad_token="[PAD]")
                session = ort.InferenceSession(
                    str(_MODEL_DIR / "model_quint8_avx2.onnx"),
                    sess_options=options,
                    providers=["CPUExecutionProvider"],
                )
            except Exception as exc:
                raise EmbeddingError(f"Could not start the embedding model: {exc}") from exc
            self._tokenizer = tokenizer
            self._session = session
            self._loaded = True
            logger.info("Embedding model ready: %s", MODE_LABEL)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        self._load()
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        rows = []
        with self._lock:
            for start in range(0, len(texts), BATCH_SIZE):
                rows.append(self._encode_batch(list(texts[start:start + BATCH_SIZE])))
        return np.ascontiguousarray(np.vstack(rows), dtype=np.float32)

    def _encode_batch(self, texts: list[str]) -> np.ndarray:
        encoded = self._tokenizer.encode_batch([text if text and text.strip() else " " for text in texts])
        input_ids = np.asarray([item.ids for item in encoded], dtype=np.int64)
        attention_mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
        token_type_ids = np.zeros_like(input_ids)
        hidden = self._session.run(
            None,
            {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "token_type_ids": token_type_ids,
            },
        )[0]
        mask = attention_mask.astype(np.float32)[..., None]
        pooled = (hidden * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        pooled = pooled / np.clip(norms, 1e-9, None)
        return pooled.astype(np.float32)


embedder = LazyEmbedder()
