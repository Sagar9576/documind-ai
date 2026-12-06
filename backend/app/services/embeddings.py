"""Sentence-Transformers embedding service with normalized cosine-ready vectors."""

import logging
import threading
from typing import List, Optional

import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Lazy-loaded, thread-safe wrapper around SentenceTransformer."""

    def __init__(self, model_name: Optional[str] = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model_name
        self._model: Optional[SentenceTransformer] = None
        self._lock = threading.Lock()

    def _load_model(self) -> SentenceTransformer:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    logger.info("Loading embedding model: %s", self.model_name)
                    self._model = SentenceTransformer(self.model_name)
                    dim_fn = getattr(
                        self._model,
                        "get_embedding_dimension",
                        self._model.get_sentence_embedding_dimension,
                    )
                    logger.info("Embedding model loaded (dim=%s)", dim_fn())
        return self._model

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def dimension(self) -> int:
        model = self._load_model()
        dim_fn = getattr(
            model, "get_embedding_dimension", model.get_sentence_embedding_dimension
        )
        dim = dim_fn()
        return int(dim) if dim is not None else 384

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Encode a list of texts into L2-normalized float32 embeddings."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        model = self._load_model()
        vectors = model.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        """Encode a single query string into an L2-normalized (1, D) float32 array."""
        return self.embed_texts([query])


_embedding_service_instance: Optional[EmbeddingService] = None
_instance_lock = threading.Lock()


def get_embedding_service() -> EmbeddingService:
    global _embedding_service_instance
    if _embedding_service_instance is None:
        with _instance_lock:
            if _embedding_service_instance is None:
                _embedding_service_instance = EmbeddingService()
    return _embedding_service_instance
