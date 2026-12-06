"""Interchangeable embedding service supporting local Sentence-Transformers,
Hugging Face Inference API (for Render Free 512 MB RAM), and lightweight n-gram fallback.
"""

import hashlib
import logging
import re
import threading
from typing import List, Optional

import numpy as np

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

LIGHTWEIGHT_DIM = 384
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "did", "do", "does", "for", "from", "had", "has", "have", "he",
    "her", "here", "him", "his", "how", "i", "if", "in", "into", "is", "it",
    "its", "me", "my", "no", "not", "of", "on", "or", "our", "please", "she",
    "should", "so", "some", "tell", "than", "that", "the", "their", "them",
    "then", "there", "these", "they", "this", "those", "to", "us", "was",
    "we", "were", "what", "when", "where", "which", "who", "whom", "why",
    "will", "with", "would", "you", "your", "about", "document", "documents",
    "pdf", "file", "files", "page", "pages", "text", "info", "information",
})


def _has_sentence_transformers() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


def _lightweight_embed_texts(texts: List[str], dim: int = LIGHTWEIGHT_DIM) -> np.ndarray:
    """Fast, ~0 MB RAM deterministic stopword-filtered word+trigram hashed embeddings.

    Used ONLY when neither local SentenceTransformer nor HUGGINGFACE_API_KEY is available
    (e.g., Render Free 512 MB RAM without an HF token). Focuses on content words and
    subword n-grams so cosine similarity in FAISS IndexFlatIP accurately ranks relevant chunks.
    """
    if not texts:
        return np.empty((0, dim), dtype=np.float32)

    matrix = np.zeros((len(texts), dim), dtype=np.float32)
    for row_idx, text in enumerate(texts):
        raw_tokens = _TOKEN_RE.findall((text or "").lower())
        tokens = [t for t in raw_tokens if len(t) >= 2 and t not in _STOPWORDS]
        if not tokens:
            tokens = [t for t in raw_tokens if len(t) >= 2]
        if not tokens:
            continue

        features: List[tuple[str, float]] = []
        for tok in tokens:
            # Exact word + light stem prefix (first 5 chars) + char 4-grams
            features.append((f"w:{tok}", 2.5))
            if len(tok) >= 5:
                features.append((f"s:{tok[:5]}", 1.2))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i:i+4]}", 0.45))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.2))

        vec = matrix[row_idx]
        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            h_int = int.from_bytes(digest, "little")
            bucket = h_int % dim
            sign = 1.0 if ((h_int >> 63) & 1) == 0 else -1.0
            vec[bucket] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm

    return matrix


class EmbeddingService:
    """Thread-safe embedding service with automatic Render-Free / local-dev resolution."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.model_name = model_name or self.settings.embedding_model_name
        self.provider_name = self._resolve_provider(
            provider or self.settings.embedding_provider
        )
        self._model = None
        self._lock = threading.Lock()

    def _resolve_provider(self, requested: str) -> str:
        mode = (requested or "auto").strip().lower()
        has_local = _has_sentence_transformers()
        has_hf_key = bool(self.settings.huggingface_api_key)

        if mode == "local":
            if has_local:
                return "local"
            logger.warning(
                "EMBEDDING_PROVIDER=local requested but sentence-transformers is not installed; "
                "falling back to %s.",
                "huggingface_api" if has_hf_key else "lightweight",
            )
            return "huggingface_api" if has_hf_key else "lightweight"

        if mode == "huggingface_api":
            if has_hf_key:
                return "huggingface_api"
            logger.warning(
                "EMBEDDING_PROVIDER=huggingface_api requested without HUGGINGFACE_API_KEY; "
                "falling back to %s.",
                "local" if has_local else "lightweight",
            )
            return "local" if has_local else "lightweight"

        if mode == "lightweight":
            return "lightweight"

        # Auto mode:
        # 1. Local Sentence-Transformers if installed (dev / Docker / paid host)
        # 2. Hugging Face Inference API if key is set (Render Free neural embeddings)
        # 3. Lightweight hashed n-gram embeddings (Render Free zero-key fallback)
        if has_local:
            return "local"
        if has_hf_key:
            return "huggingface_api"
        return "lightweight"

    def _load_local_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info("Loading local embedding model: %s", self.model_name)
                    self._model = SentenceTransformer(self.model_name)
                    dim_fn = getattr(
                        self._model,
                        "get_embedding_dimension",
                        self._model.get_sentence_embedding_dimension,
                    )
                    logger.info("Embedding model loaded (dim=%s)", dim_fn())
        return self._model

    def _embed_via_hf_api(self, texts: List[str]) -> np.ndarray:
        from huggingface_hub import InferenceClient

        client = InferenceClient(
            model=self.model_name,
            token=self.settings.huggingface_api_key,
        )
        raw = client.feature_extraction(texts)
        arr = np.asarray(raw, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        elif arr.ndim == 3:
            # Mean-pool token embeddings if model returns (batch, seq_len, dim)
            arr = arr.mean(axis=1)

        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (arr / norms).astype(np.float32)

    @property
    def is_loaded(self) -> bool:
        if self.provider_name == "local":
            return self._model is not None
        return True

    @property
    def dimension(self) -> int:
        if self.provider_name == "local":
            model = self._load_local_model()
            dim_fn = getattr(
                model, "get_embedding_dimension", model.get_sentence_embedding_dimension
            )
            dim = dim_fn()
            return int(dim) if dim is not None else 384
        return LIGHTWEIGHT_DIM

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Encode a list of texts into L2-normalized float32 embeddings."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        if self.provider_name == "local":
            model = self._load_local_model()
            vectors = model.encode(
                texts,
                batch_size=32,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            return np.asarray(vectors, dtype=np.float32)

        if self.provider_name == "huggingface_api":
            try:
                return self._embed_via_hf_api(texts)
            except Exception as exc:
                logger.error(
                    "Hugging Face embedding API failed (%s); using lightweight fallback.",
                    exc,
                )
                return _lightweight_embed_texts(texts)

        return _lightweight_embed_texts(texts)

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
