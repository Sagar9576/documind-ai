"""Per-user isolated, persistent FAISS vector store with metadata tracking."""

from dataclasses import asdict, dataclass
import json
import logging
from pathlib import Path
import threading
from typing import Dict, List, Optional, Sequence

import faiss
import numpy as np

from app.core.config import get_settings
from app.services.pdf_processor import DocumentChunk

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    user_id: str
    filename: str
    page_number: int
    text: str
    similarity_score: float


class UserFAISSVectorStore:
    """Manages strictly isolated FAISS indexes on disk, one directory per user_id.

    Uses IndexFlatIP on L2-normalized vectors so inner product equals exact cosine similarity.
    Because each user's vectors and metadata live in a dedicated directory keyed by user_id,
    cross-user document leakage is structurally prevented.
    """

    def __init__(self, base_dir: Optional[str | Path] = None) -> None:
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.vector_store_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._locks_guard = threading.Lock()
        self._user_locks: Dict[str, threading.Lock] = {}

    def _get_lock(self, user_id: str) -> threading.Lock:
        with self._locks_guard:
            if user_id not in self._user_locks:
                self._user_locks[user_id] = threading.Lock()
            return self._user_locks[user_id]

    def _user_dir(self, user_id: str) -> Path:
        # Sanitize user_id to prevent path traversal
        safe_id = "".join(c for c in user_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid user_id for vector store.")
        path = self.base_dir / safe_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _index_path(self, user_id: str) -> Path:
        return self._user_dir(user_id) / "index.faiss"

    def _metadata_path(self, user_id: str) -> Path:
        return self._user_dir(user_id) / "metadata.json"

    def _load_user_store(
        self, user_id: str
    ) -> tuple[Optional[faiss.Index], List[Dict]]:
        idx_path = self._index_path(user_id)
        meta_path = self._metadata_path(user_id)
        if not idx_path.exists() or not meta_path.exists():
            return None, []
        index = faiss.read_index(str(idx_path))
        with meta_path.open("r", encoding="utf-8") as f:
            metadata = json.load(f)
        return index, metadata

    def _save_user_store(
        self, user_id: str, index: Optional[faiss.Index], metadata: List[Dict]
    ) -> None:
        idx_path = self._index_path(user_id)
        meta_path = self._metadata_path(user_id)
        if index is None or not metadata:
            if idx_path.exists():
                idx_path.unlink()
            if meta_path.exists():
                meta_path.unlink()
            return
        faiss.write_index(index, str(idx_path))
        with meta_path.open("w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

    def add_chunks(
        self,
        user_id: str,
        chunks: Sequence[DocumentChunk],
        embeddings: np.ndarray,
    ) -> int:
        """Add document chunks and their L2-normalized embeddings to the user's FAISS index."""
        if not chunks or embeddings.shape[0] == 0:
            return 0
        if len(chunks) != embeddings.shape[0]:
            raise ValueError("Number of chunks must match number of embedding vectors.")

        vectors = np.ascontiguousarray(embeddings, dtype=np.float32)
        dim = vectors.shape[1]

        with self._get_lock(user_id):
            index, metadata = self._load_user_store(user_id)
            if index is None:
                index = faiss.IndexFlatIP(dim)
                metadata = []
            elif index.d != dim:
                raise ValueError(
                    f"Embedding dimension mismatch: index={index.d}, new={dim}"
                )

            index.add(vectors)
            for chunk in chunks:
                if chunk.user_id != user_id:
                    raise ValueError("Chunk user_id does not match target user store.")
                metadata.append(asdict(chunk))

            self._save_user_store(user_id, index, metadata)
            return len(chunks)

    def delete_document(self, user_id: str, document_id: str) -> int:
        """Remove all chunks belonging to document_id from the user's FAISS index."""
        with self._get_lock(user_id):
            index, metadata = self._load_user_store(user_id)
            if index is None or not metadata:
                return 0

            keep_indices = [
                i for i, item in enumerate(metadata) if item.get("document_id") != document_id
            ]
            removed_count = len(metadata) - len(keep_indices)
            if removed_count == 0:
                return 0

            if not keep_indices:
                self._save_user_store(user_id, None, [])
                return removed_count

            # Reconstruct retained vectors from IndexFlatIP and rebuild compact index
            dim = index.d
            retained_vectors = np.vstack(
                [index.reconstruct(i) for i in keep_indices]
            ).astype(np.float32)
            new_index = faiss.IndexFlatIP(dim)
            new_index.add(np.ascontiguousarray(retained_vectors))
            new_metadata = [metadata[i] for i in keep_indices]

            self._save_user_store(user_id, new_index, new_metadata)
            return removed_count

    def search(
        self,
        user_id: str,
        query_embedding: np.ndarray,
        top_k: int = 5,
        similarity_threshold: float = 0.25,
        document_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievedChunk]:
        """Search only the given user's FAISS index, with optional document filtering."""
        query_vec = np.ascontiguousarray(query_embedding, dtype=np.float32)
        if query_vec.ndim == 1:
            query_vec = query_vec.reshape(1, -1)

        allowed_docs = set(document_ids) if document_ids else None

        with self._get_lock(user_id):
            index, metadata = self._load_user_store(user_id)
            if index is None or not metadata or index.ntotal == 0:
                return []

            # Fetch extra candidates when filtering by a subset of documents
            search_k = index.ntotal if allowed_docs is not None else min(top_k * 2, index.ntotal)
            scores, indices = index.search(query_vec, search_k)

            results: List[RetrievedChunk] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(metadata):
                    continue
                item = metadata[idx]
                # Defense-in-depth user isolation check
                if item.get("user_id") != user_id:
                    continue
                if allowed_docs is not None and item.get("document_id") not in allowed_docs:
                    continue
                score_val = float(score)
                if score_val < similarity_threshold:
                    continue

                results.append(
                    RetrievedChunk(
                        chunk_id=item["chunk_id"],
                        document_id=item["document_id"],
                        user_id=item["user_id"],
                        filename=item["filename"],
                        page_number=int(item["page_number"]),
                        text=item["text"],
                        similarity_score=round(score_val, 4),
                    )
                )
                if len(results) >= top_k:
                    break

            return results

    def get_user_chunk_count(self, user_id: str) -> int:
        with self._get_lock(user_id):
            _, metadata = self._load_user_store(user_id)
            return len(metadata)

    def get_representative_chunks(
        self,
        user_id: str,
        top_k: int = 5,
        document_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievedChunk]:
        """Return evenly sampled leading chunks for broad document summary/overview queries."""
        allowed_docs = set(document_ids) if document_ids else None
        with self._get_lock(user_id):
            _, metadata = self._load_user_store(user_id)
            if not metadata:
                return []

            filtered = [
                item
                for item in metadata
                if item.get("user_id") == user_id
                and (allowed_docs is None or item.get("document_id") in allowed_docs)
            ]
            if not filtered:
                return []

            if len(filtered) <= top_k:
                selected = filtered
            else:
                # Sample evenly across the document(s) so opening & middle/end sections are represented
                step = len(filtered) / float(top_k)
                selected = [filtered[int(i * step)] for i in range(top_k)]

            return [
                RetrievedChunk(
                    chunk_id=item["chunk_id"],
                    document_id=item["document_id"],
                    user_id=item["user_id"],
                    filename=item["filename"],
                    page_number=int(item["page_number"]),
                    text=item["text"],
                    similarity_score=0.75,
                )
                for item in selected
            ]

    def keyword_fallback_search(
        self,
        user_id: str,
        query_text: str,
        top_k: int = 5,
        document_ids: Optional[Sequence[str]] = None,
    ) -> List[RetrievedChunk]:
        """Fast lexical token-overlap search used alongside FAISS for high recall on short queries."""
        import re

        stopwords = {
            "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
            "for", "from", "has", "have", "how", "i", "in", "is", "it", "me", "my",
            "of", "on", "or", "please", "tell", "that", "the", "their", "this", "to",
            "was", "what", "when", "where", "which", "who", "why", "with", "you",
            "your", "about", "document", "pdf", "file",
        }
        q_tokens = [
            t for t in re.findall(r"[a-z0-9]+", query_text.lower())
            if len(t) >= 3 and t not in stopwords
        ]
        if not q_tokens:
            return []

        allowed_docs = set(document_ids) if document_ids else None
        q_stems = {t[:5] if len(t) >= 5 else t for t in q_tokens}

        with self._get_lock(user_id):
            _, metadata = self._load_user_store(user_id)
            if not metadata:
                return []

            scored: List[tuple[float, Dict]] = []
            for item in metadata:
                if item.get("user_id") != user_id:
                    continue
                if allowed_docs is not None and item.get("document_id") not in allowed_docs:
                    continue

                doc_tokens = set(re.findall(r"[a-z0-9]+", item["text"].lower()))
                doc_stems = {t[:5] if len(t) >= 5 else t for t in doc_tokens if len(t) >= 3}

                exact_hits = sum(1 for t in q_tokens if t in doc_tokens)
                stem_hits = sum(1 for s in q_stems if s in doc_stems)
                if exact_hits == 0 and stem_hits == 0:
                    continue

                coverage = (exact_hits * 1.0 + stem_hits * 0.5) / (len(q_tokens) * 1.5)
                score = min(0.85, round(0.18 + coverage * 0.62, 4))
                scored.append((score, item))

            scored.sort(key=lambda pair: pair[0], reverse=True)
            return [
                RetrievedChunk(
                    chunk_id=item["chunk_id"],
                    document_id=item["document_id"],
                    user_id=item["user_id"],
                    filename=item["filename"],
                    page_number=int(item["page_number"]),
                    text=item["text"],
                    similarity_score=score,
                )
                for score, item in scored[:top_k]
            ]


_vector_store_instance: Optional[UserFAISSVectorStore] = None
_vs_lock = threading.Lock()


def get_vector_store() -> UserFAISSVectorStore:
    global _vector_store_instance
    if _vector_store_instance is None:
        with _vs_lock:
            if _vector_store_instance is None:
                _vector_store_instance = UserFAISSVectorStore()
    return _vector_store_instance
