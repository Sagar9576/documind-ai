"""End-to-end RAG orchestration service: ingestion, retrieval, grounding, and answering."""

from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
from typing import Dict, List, Optional, Sequence

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.db_models import DocumentChunkRecord
from app.services.embeddings import EmbeddingService, get_embedding_service
from app.services.llm_provider import (
    BaseLLMProvider,
    LLMProviderError,
    MockDevLLMProvider,
    resolve_llm_provider,
)
from app.services.pdf_processor import DocumentChunk, chunk_pages, extract_pages_from_pdf
from app.services.vector_store import (
    RetrievedChunk,
    UserFAISSVectorStore,
    get_vector_store,
)

logger = logging.getLogger(__name__)

INSUFFICIENT_CONTEXT_MESSAGE = (
    "I could not find sufficiently relevant information in your uploaded documents "
    "to answer this question accurately. Try rephrasing your question, uploading "
    "the relevant PDF, or adjusting the similarity threshold in Settings."
)

NO_DOCUMENTS_MESSAGE = (
    "You do not have any indexed PDF documents yet. "
    "Please upload at least one PDF document before asking questions."
)


@dataclass
class IngestionResult:
    page_count: int
    chunk_count: int


@dataclass
class RAGAnswerResult:
    answer: str
    retrieved_chunks: List[RetrievedChunk]
    grounded: bool
    provider_used: str
    model_used: str
    is_mock_mode: bool


class RAGPipeline:
    """Coordinates PDF extraction, chunking, embedding, FAISS search, and LLM generation."""

    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[UserFAISSVectorStore] = None,
        llm_provider: Optional[BaseLLMProvider] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embeddings = embedding_service or get_embedding_service()
        self.vector_store = vector_store or get_vector_store()
        self._explicit_llm = llm_provider

    def _get_llm(self) -> BaseLLMProvider:
        if self._explicit_llm is not None:
            return self._explicit_llm
        return resolve_llm_provider(self.settings)

    def ingest_pdf(
        self,
        file_path: str | Path,
        document_id: str,
        user_id: str,
        filename: str,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        db: Optional[Session] = None,
    ) -> IngestionResult:
        """Run: PDF -> PyMuPDF Extraction -> Cleaning -> Chunking -> Embeddings -> User FAISS (+ SQL backup)."""
        effective_chunk_size = chunk_size or self.settings.chunk_size
        effective_overlap = (
            chunk_overlap if chunk_overlap is not None else self.settings.chunk_overlap
        )

        pages, total_pages = extract_pages_from_pdf(file_path)
        chunks = chunk_pages(
            pages=pages,
            document_id=document_id,
            user_id=user_id,
            filename=filename,
            chunk_size=effective_chunk_size,
            chunk_overlap=effective_overlap,
        )

        if not chunks:
            return IngestionResult(page_count=total_pages, chunk_count=0)

        vectors = self.embeddings.embed_texts([c.text for c in chunks])
        added = self.vector_store.add_chunks(
            user_id=user_id,
            chunks=chunks,
            embeddings=vectors,
        )

        # Persist chunks & vectors in SQL so ephemeral hosts (like Render Free) can
        # seamlessly restore the user's FAISS index after container restarts.
        if db is not None:
            records = [
                DocumentChunkRecord(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    user_id=chunk.user_id,
                    filename=chunk.filename,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    embedding_json=json.dumps(vectors[i].tolist()),
                )
                for i, chunk in enumerate(chunks)
            ]
            db.add_all(records)
            db.commit()

        return IngestionResult(page_count=total_pages, chunk_count=added)

    def _hydrate_user_vectors_from_db(self, user_id: str, db: Optional[Session]) -> int:
        """Rebuild a user's local FAISS index from SQL chunk records if ephemeral disk was wiped."""
        if db is None:
            return 0
        rows = (
            db.query(DocumentChunkRecord)
            .filter(DocumentChunkRecord.user_id == user_id)
            .order_by(DocumentChunkRecord.created_at.asc(), DocumentChunkRecord.chunk_index.asc())
            .all()
        )
        if not rows:
            return 0

        chunks: List[DocumentChunk] = []
        vectors: List[List[float]] = []
        for r in rows:
            chunks.append(
                DocumentChunk(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    user_id=r.user_id,
                    filename=r.filename,
                    page_number=r.page_number,
                    text=r.text,
                    chunk_index=r.chunk_index,
                )
            )
            vectors.append(json.loads(r.embedding_json))

        arr = np.asarray(vectors, dtype=np.float32)
        restored = self.vector_store.add_chunks(user_id=user_id, chunks=chunks, embeddings=arr)
        logger.info("Hydrated %d FAISS chunks from SQL for user %s", restored, user_id)
        return restored

    def delete_document_vectors(self, user_id: str, document_id: str) -> int:
        """Delete all vectors belonging to a user's document."""
        return self.vector_store.delete_document(user_id=user_id, document_id=document_id)

    def _build_retrieval_query(
        self,
        question: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """Augment short follow-up questions with the previous user turn for better recall."""
        if not conversation_history:
            return question

        words = question.strip().split()
        pronouns = {"it", "they", "them", "that", "those", "this", "these", "its", "their"}
        has_followup_cue = len(words) <= 8 or any(w.lower().strip("?.,!") in pronouns for w in words)

        if not has_followup_cue:
            return question

        previous_user_turns = [
            t["content"].strip()
            for t in conversation_history
            if t.get("role") == "user" and t.get("content")
        ]
        if not previous_user_turns:
            return question

        return f"{previous_user_turns[-1]} {question}"

    @staticmethod
    def _conversational_reply(question: str) -> Optional[str]:
        """Handle friendly greetings and small talk naturally without failing document lookup."""
        q = re.sub(r"[^\w\s']", "", question.strip().lower()).strip()
        if not q or len(q.split()) > 8:
            return None

        if re.fullmatch(r"(hi|hello|hey|hii+|heyy+|good\s+(morning|afternoon|evening)|namaste)", q):
            return (
                "Hello! I'm doing great and ready to help. "
                "Ask me anything about your uploaded PDFs and I'll explain it in simple, clear words with page references."
            )

        if re.search(r"\b(how\s+are\s+you|how\s+r\s+u|how's\s+it\s+going|are\s+you\s+good|u\s+good)\b", q):
            return (
                "Yes, I'm doing great—thanks for asking! "
                "How can I help you with your uploaded documents today?"
            )

        if re.search(r"\b(thank\s*you|thanks|thx|appreciate\s+it)\b", q):
            return "You're very welcome! Let me know if you have any more questions about your documents."

        if re.search(r"\b(who\s+are\s+you|what\s+can\s+you\s+do|help\s+me)\b", q):
            return (
                "I'm DocuMind AI, your document assistant. Upload any PDF and ask questions in plain language—"
                "I'll find the right passages and explain the answer in easy words with exact page numbers."
            )

        if re.fullmatch(r"(bye|goodbye|see\s+you|take\s+care)", q):
            return "Goodbye! Feel free to come back anytime you want to explore your PDFs."

        return None

    @staticmethod
    def _is_overview_or_summary_query(question: str) -> bool:
        q = question.strip().lower()
        patterns = (
            r"\bsummar(y|ize|ise)\b",
            r"\boverview\b",
            r"\bkey\s+(points?|takeaways?|highlights?|topics?)\b",
            r"\bmain\s+(points?|ideas?|topics?|purpose|goal)\b",
            r"\bwhat\s+is\s+(this|the)\s+(pdf|doc|document|file|project)(\s+work)?\s*(about)?\b",
            r"\bexplain\s+(this|the)\s+(pdf|doc|document|file|project)\b",
            r"\btell\s+me\s+about\s+(this|the)\s+(pdf|doc|document|file|project)\b",
            r"\bdescribe\s+(this|the)\s+(pdf|doc|document|file|project)\b",
        )
        return any(re.search(p, q) for p in patterns)

    def answer_question(
        self,
        user_id: str,
        question: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        document_ids: Optional[Sequence[str]] = None,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
        db: Optional[Session] = None,
    ) -> RAGAnswerResult:
        """Retrieve relevant user-owned passages and synthesize a cited, grounded answer."""
        llm = self._get_llm()

        # Respond naturally to greetings / small talk (e.g. "hi", "how are you?")
        small_talk = self._conversational_reply(question)
        if small_talk is not None:
            return RAGAnswerResult(
                answer=small_talk,
                retrieved_chunks=[],
                grounded=True,
                provider_used=llm.provider_name,
                model_used=llm.model_name,
                is_mock_mode=llm.is_mock,
            )

        if self.vector_store.get_user_chunk_count(user_id) == 0:
            self._hydrate_user_vectors_from_db(user_id=user_id, db=db)

        if self.vector_store.get_user_chunk_count(user_id) == 0:
            return RAGAnswerResult(
                answer=NO_DOCUMENTS_MESSAGE,
                retrieved_chunks=[],
                grounded=False,
                provider_used=llm.provider_name,
                model_used=llm.model_name,
                is_mock_mode=llm.is_mock,
            )

        effective_top_k = top_k or self.settings.top_k_results
        raw_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else self.settings.similarity_threshold
        )

        # Lightweight hashed embeddings naturally produce smaller raw cosine values
        # than dense transformer embeddings; calibrate threshold so real matches aren't dropped.
        if getattr(self.embeddings, "provider_name", "local") == "lightweight":
            effective_threshold = min(raw_threshold, 0.16)
        else:
            effective_threshold = raw_threshold

        retrieval_query = self._build_retrieval_query(question, conversation_history)

        if self._is_overview_or_summary_query(question):
            retrieved = self.vector_store.get_representative_chunks(
                user_id=user_id,
                top_k=effective_top_k,
                document_ids=document_ids,
            )
        else:
            query_vector = self.embeddings.embed_query(retrieval_query)
            retrieved = self.vector_store.search(
                user_id=user_id,
                query_embedding=query_vector,
                top_k=effective_top_k,
                similarity_threshold=effective_threshold,
                document_ids=document_ids,
            )

            # Hybrid lexical rescue when vector threshold filters out valid exact-keyword matches
            # (only active for lightweight mode or moderate thresholds <= 0.35 so strict anti-hallucination thresholds stay strict)
            if not retrieved and (
                getattr(self.embeddings, "provider_name", "local") == "lightweight"
                or raw_threshold <= 0.35
            ):
                retrieved = self.vector_store.keyword_fallback_search(
                    user_id=user_id,
                    query_text=retrieval_query,
                    top_k=effective_top_k,
                    document_ids=document_ids,
                )

        # Anti-hallucination guardrail: refuse gracefully if no passages clear threshold
        if not retrieved:
            return RAGAnswerResult(
                answer=INSUFFICIENT_CONTEXT_MESSAGE,
                retrieved_chunks=[],
                grounded=False,
                provider_used=llm.provider_name,
                model_used=llm.model_name,
                is_mock_mode=llm.is_mock,
            )

        try:
            llm_result = llm.generate_answer(
                question=question,
                context_chunks=retrieved,
                conversation_history=conversation_history,
            )
            return RAGAnswerResult(
                answer=llm_result.answer,
                retrieved_chunks=retrieved,
                grounded=True,
                provider_used=llm_result.provider,
                model_used=llm_result.model,
                is_mock_mode=llm_result.is_mock,
            )
        except LLMProviderError as exc:
            logger.error("LLM provider '%s' failed: %s", llm.provider_name, exc)
            # Fall back transparently to MockDevLLMProvider with error notice
            fallback = MockDevLLMProvider().generate_answer(
                question=question,
                context_chunks=retrieved,
                conversation_history=conversation_history,
            )
            error_banner = (
                f"**[Provider Fallback Notice]** Configured provider `{llm.provider_name}` "
                f"encountered an error (`{exc}`). Showing retrieved passages in Mock Mode.\n\n"
            )
            return RAGAnswerResult(
                answer=error_banner + fallback.answer,
                retrieved_chunks=retrieved,
                grounded=True,
                provider_used="mock",
                model_used=fallback.model,
                is_mock_mode=True,
            )


def get_rag_pipeline() -> RAGPipeline:
    return RAGPipeline()
