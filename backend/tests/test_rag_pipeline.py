"""Tests for real embeddings, FAISS retrieval accuracy, grounding, and user isolation."""

from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from app.services.llm_provider import BaseLLMProvider, LLMGenerationResult
from app.services.rag_pipeline import INSUFFICIENT_CONTEXT_MESSAGE, RAGPipeline
from app.services.vector_store import RetrievedChunk, UserFAISSVectorStore
from tests.conftest import SAMPLE_PDF_DIR


class DeterministicGroundedLLM(BaseLLMProvider):
    """Test LLM double that echoes grounded citations from received chunks."""

    provider_name = "test-llm"
    model_name = "deterministic-v1"
    is_mock = False

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        top = context_chunks[0]
        answer = (
            f"Based on [{top.filename}, p. {top.page_number}], "
            f"the relevant excerpt states: {top.text[:180]}"
        )
        return LLMGenerationResult(
            answer=answer,
            provider=self.provider_name,
            model=self.model_name,
            is_mock=False,
        )


def test_embedding_normalization_and_semantic_similarity(shared_embedding_service):
    vecs = shared_embedding_service.embed_texts(
        [
            "Employees receive 22 days of Paid Time Off per year.",
            "How many PTO vacation days do employees accrue annually?",
            "Quantum chromodynamics describes strong nuclear force interactions.",
        ]
    )
    assert vecs.shape[0] == 3
    assert vecs.shape[1] == 384
    norms = np.linalg.norm(vecs, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-4)

    sim_related = float(np.dot(vecs[0], vecs[1]))
    sim_unrelated = float(np.dot(vecs[0], vecs[2]))
    assert sim_related > 0.55
    assert sim_related > sim_unrelated + 0.35


def test_rag_retrieval_accuracy_citations_and_refusal(tmp_path: Path, shared_embedding_service):
    store = UserFAISSVectorStore(base_dir=tmp_path / "vs")
    pipeline = RAGPipeline(
        embedding_service=shared_embedding_service,
        vector_store=store,
        llm_provider=DeterministicGroundedLLM(),
    )

    handbook = SAMPLE_PDF_DIR / "enterprise_employee_handbook.pdf"
    contract = SAMPLE_PDF_DIR / "commercial_saas_msa_contract.pdf"

    res1 = pipeline.ingest_pdf(
        file_path=handbook,
        document_id="doc-hr",
        user_id="user-alpha",
        filename="enterprise_employee_handbook.pdf",
    )
    res2 = pipeline.ingest_pdf(
        file_path=contract,
        document_id="doc-msa",
        user_id="user-alpha",
        filename="commercial_saas_msa_contract.pdf",
    )
    assert res1.page_count == 3 and res1.chunk_count > 0
    assert res2.page_count == 3 and res2.chunk_count > 0

    # Query 1: Handbook PTO policy -> should retrieve page 2 of employee handbook
    ans_pto = pipeline.answer_question(
        user_id="user-alpha",
        question="How many days of Paid Time Off and parental leave do employees get?",
        similarity_threshold=0.25,
    )
    assert ans_pto.grounded is True
    assert len(ans_pto.retrieved_chunks) >= 1
    top_chunk = ans_pto.retrieved_chunks[0]
    assert top_chunk.filename == "enterprise_employee_handbook.pdf"
    assert top_chunk.page_number == 2
    assert "22 days" in top_chunk.text
    assert "[enterprise_employee_handbook.pdf, p. 2]" in ans_pto.answer

    # Query 2: Contract SLA -> should retrieve page 2 of MSA contract
    ans_sla = pipeline.answer_question(
        user_id="user-alpha",
        question="What is the guaranteed Monthly Uptime Percentage SLA and service credit?",
        similarity_threshold=0.25,
    )
    assert ans_sla.grounded is True
    assert ans_sla.retrieved_chunks[0].filename == "commercial_saas_msa_contract.pdf"
    assert ans_sla.retrieved_chunks[0].page_number == 2
    assert "99.95%" in ans_sla.retrieved_chunks[0].text

    # Query 3: Completely unrelated question with strict threshold -> graceful refusal
    ans_unrelated = pipeline.answer_question(
        user_id="user-alpha",
        question="What is the traditional recipe for sourdough focaccia bread with rosemary?",
        similarity_threshold=0.45,
    )
    assert ans_unrelated.grounded is False
    assert ans_unrelated.retrieved_chunks == []
    assert ans_unrelated.answer == INSUFFICIENT_CONTEXT_MESSAGE

    # User isolation check: user-beta cannot retrieve user-alpha's chunks
    ans_beta = pipeline.answer_question(
        user_id="user-beta",
        question="What is the guaranteed Monthly Uptime Percentage SLA?",
    )
    assert ans_beta.grounded is False
    assert ans_beta.retrieved_chunks == []

    # Deletion removes vectors cleanly
    removed = pipeline.delete_document_vectors(user_id="user-alpha", document_id="doc-msa")
    assert removed == res2.chunk_count
    remaining = store.get_user_chunk_count("user-alpha")
    assert remaining == res1.chunk_count


def test_lightweight_render_free_embedding_retrieval(tmp_path: Path):
    """Verify Render-Free lightweight 384-dim embeddings retrieve accurate citations."""
    from app.services.embeddings import EmbeddingService

    emb = EmbeddingService(provider="lightweight")
    assert emb.provider_name == "lightweight"
    store = UserFAISSVectorStore(base_dir=tmp_path / "vs_lite")
    pipeline = RAGPipeline(
        embedding_service=emb,
        vector_store=store,
        llm_provider=DeterministicGroundedLLM(),
    )

    pipeline.ingest_pdf(
        file_path=SAMPLE_PDF_DIR / "enterprise_employee_handbook.pdf",
        document_id="doc-hr",
        user_id="u-free",
        filename="enterprise_employee_handbook.pdf",
    )
    pipeline.ingest_pdf(
        file_path=SAMPLE_PDF_DIR / "commercial_saas_msa_contract.pdf",
        document_id="doc-msa",
        user_id="u-free",
        filename="commercial_saas_msa_contract.pdf",
    )

    ans = pipeline.answer_question(
        user_id="u-free",
        question="What is the Monthly Uptime Percentage SLA service credit?",
        similarity_threshold=0.25,
    )
    assert ans.grounded is True
    assert ans.retrieved_chunks[0].filename == "commercial_saas_msa_contract.pdf"
    assert ans.retrieved_chunks[0].page_number == 2

    # Summary / overview queries should retrieve representative chunks rather than failing
    summary_ans = pipeline.answer_question(
        user_id="u-free",
        question="Summarize this document",
        similarity_threshold=0.25,
    )
    assert summary_ans.grounded is True
    assert len(summary_ans.retrieved_chunks) >= 2

    # Completely off-topic question should still be refused cleanly
    off_topic = pipeline.answer_question(
        user_id="u-free",
        question="Recipe for chocolate volcano cake with strawberries",
        similarity_threshold=0.25,
    )
    assert off_topic.grounded is False
    assert off_topic.retrieved_chunks == []

    # Friendly chatbot greetings should respond warmly without failing document search
    greet = pipeline.answer_question(
        user_id="u-free",
        question="how are you?",
    )
    assert greet.grounded is True
    assert "doing great" in greet.answer.lower()


def test_gemini_provider_resolution():
    from app.core.config import Settings
    from app.services.llm_provider import GeminiLLMProvider, resolve_llm_provider

    cfg = Settings(llm_provider="auto", gemini_api_key="test-gemini-key", groq_api_key="")
    provider = resolve_llm_provider(cfg)
    assert isinstance(provider, GeminiLLMProvider)
    assert provider.provider_name == "gemini"
    assert provider.is_mock is False


