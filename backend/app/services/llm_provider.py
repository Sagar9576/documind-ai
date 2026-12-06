"""Interchangeable LLM provider interface (Groq, OpenAI-compatible, HuggingFace, Ollama, Mock)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import logging
from typing import Dict, List, Optional

import httpx

from app.core.config import Settings, get_settings
from app.services.vector_store import RetrievedChunk

logger = logging.getLogger(__name__)


@dataclass
class LLMGenerationResult:
    answer: str
    provider: str
    model: str
    is_mock: bool = False


class LLMProviderError(Exception):
    """Raised when an upstream LLM provider call fails."""


class BaseLLMProvider(ABC):
    provider_name: str
    model_name: str
    is_mock: bool = False

    @abstractmethod
    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        """Generate a grounded answer strictly from the retrieved document context."""


def build_rag_messages(
    question: str,
    context_chunks: List[RetrievedChunk],
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, str]]:
    """Construct strict grounded RAG chat messages with inline citation instructions."""
    system_prompt = (
        "You are DocuMind AI, a calm, patient, and friendly chatbot assistant. "
        "Explain every answer in super-simple, everyday words—as calmly and clearly as if you were "
        "explaining it to a curious 10-year-old—while relying ONLY on the provided document excerpts below.\n"
        "Strict rules:\n"
        "1. Keep your tone warm, calm, and reassuring. Use short sentences, simple everyday words, "
        "and easy bullet points or small examples whenever helpful. Break down any hard terms into plain words.\n"
        "2. Do NOT invent, guess, or add facts that are not supported by the excerpts.\n"
        "3. If the excerpts do not contain enough information to answer the question, "
        "calmly say: 'I looked carefully through your uploaded documents, and I could not find enough information to answer that clearly.'\n"
        "4. Include inline source citations for factual answers using the format [Filename, p. X]."
    )

    context_blocks = []
    for i, chunk in enumerate(context_chunks, start=1):
        context_blocks.append(
            f"[Source {i} | File: {chunk.filename} | Page: {chunk.page_number} | "
            f"Relevance: {chunk.similarity_score:.2f}]\n{chunk.text}"
        )
    formatted_context = "\n\n---\n\n".join(context_blocks)

    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    # Include recent conversation turns for natural follow-up questions
    if conversation_history:
        for turn in conversation_history[-6:]:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    user_prompt = (
        f"Retrieved Document Excerpts:\n\n{formatted_context}\n\n"
        f"Question: {question}\n\n"
        "Provide a well-grounded answer with inline citations [Filename, p. X]."
    )
    messages.append({"role": "user", "content": user_prompt})
    return messages


class GroqLLMProvider(BaseLLMProvider):
    provider_name = "groq"
    is_mock = False

    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int) -> None:
        self.api_key = api_key
        self.model_name = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        messages = build_rag_messages(question, context_chunks, conversation_history)
        try:
            from groq import Groq

            client = Groq(api_key=self.api_key)
            completion = client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            text = (completion.choices[0].message.content or "").strip()
            return LLMGenerationResult(
                answer=text,
                provider=self.provider_name,
                model=self.model_name,
                is_mock=False,
            )
        except Exception as exc:
            raise LLMProviderError(f"Groq API error: {exc}") from exc


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    provider_name = "openai_compatible"
    is_mock = False

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model_name = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        messages = build_rag_messages(question, context_chunks, conversation_history)
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model_name,
                        "messages": messages,
                        "temperature": self.temperature,
                        "max_tokens": self.max_tokens,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"].strip()
                return LLMGenerationResult(
                    answer=text,
                    provider=self.provider_name,
                    model=self.model_name,
                    is_mock=False,
                )
        except Exception as exc:
            raise LLMProviderError(f"OpenAI-compatible API error: {exc}") from exc


class HuggingFaceLLMProvider(BaseLLMProvider):
    provider_name = "huggingface"
    is_mock = False

    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int) -> None:
        self.api_key = api_key
        self.model_name = model
        self.temperature = max(temperature, 0.01)
        self.max_tokens = max_tokens

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        messages = build_rag_messages(question, context_chunks, conversation_history)
        try:
            from huggingface_hub import InferenceClient

            client = InferenceClient(model=self.model_name, token=self.api_key)
            completion = client.chat_completion(
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            text = (completion.choices[0].message.content or "").strip()
            return LLMGenerationResult(
                answer=text,
                provider=self.provider_name,
                model=self.model_name,
                is_mock=False,
            )
        except Exception as exc:
            raise LLMProviderError(f"Hugging Face Inference API error: {exc}") from exc


class OllamaLLMProvider(BaseLLMProvider):
    provider_name = "ollama"
    is_mock = False

    def __init__(self, base_url: str, model: str, temperature: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model
        self.temperature = temperature

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        messages = build_rag_messages(question, context_chunks, conversation_history)
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model_name,
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": self.temperature},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["message"]["content"].strip()
                return LLMGenerationResult(
                    answer=text,
                    provider=self.provider_name,
                    model=self.model_name,
                    is_mock=False,
                )
        except Exception as exc:
            raise LLMProviderError(f"Ollama local LLM error: {exc}") from exc


class MockDevLLMProvider(BaseLLMProvider):
    """Transparent development fallback when no external LLM API key is configured.

    NEVER pretends to be a live LLM. Clearly discloses Mock Development Mode and
    presents the genuine vector-retrieved passages and citations produced by the
    real Sentence-Transformers + FAISS retrieval pipeline.
    """

    provider_name = "mock"
    model_name = "extractive-dev-mock"
    is_mock = True

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        top_chunks = context_chunks[:3]
        lines = [
            "**[Development Mock Mode — No LLM API Key Configured]**",
            "",
            "Vector retrieval succeeded using real local embeddings and FAISS search, "
            "but natural-language synthesis is running in **Mock Mode**. "
            "To enable live AI synthesis, add `GROQ_API_KEY`, `OPENAI_API_KEY`, or "
            "`HUGGINGFACE_API_KEY` to your backend `.env` file.",
            "",
            f"**Top retrieved passages matching your question** (*\"{question}\"*):",
        ]
        for idx, chunk in enumerate(top_chunks, start=1):
            snippet = chunk.text.replace("\n", " ").strip()
            if len(snippet) > 360:
                snippet = snippet[:357].rsplit(" ", 1)[0] + "..."
            lines.append(
                f"\n{idx}. **[{chunk.filename}, p. {chunk.page_number}]** "
                f"(similarity: {chunk.similarity_score:.2f}):\n"
                f"> {snippet}"
            )

        return LLMGenerationResult(
            answer="\n".join(lines),
            provider=self.provider_name,
            model=self.model_name,
            is_mock=True,
        )


def resolve_llm_provider(settings: Optional[Settings] = None) -> BaseLLMProvider:
    """Instantiate the configured LLM provider or auto-select based on available keys."""
    cfg = settings or get_settings()
    mode = (cfg.llm_provider or "auto").strip().lower()

    if mode == "groq":
        if not cfg.groq_api_key:
            logger.warning("LLM_PROVIDER=groq requested without GROQ_API_KEY; falling back to MockDevLLMProvider.")
            return MockDevLLMProvider()
        return GroqLLMProvider(cfg.groq_api_key, cfg.groq_model, cfg.llm_temperature, cfg.llm_max_tokens)

    if mode == "openai_compatible":
        if not cfg.openai_api_key:
            logger.warning("LLM_PROVIDER=openai_compatible requested without OPENAI_API_KEY; falling back to MockDevLLMProvider.")
            return MockDevLLMProvider()
        return OpenAICompatibleLLMProvider(
            cfg.openai_api_key, cfg.openai_base_url, cfg.openai_model, cfg.llm_temperature, cfg.llm_max_tokens
        )

    if mode == "huggingface":
        if not cfg.huggingface_api_key:
            logger.warning("LLM_PROVIDER=huggingface requested without HUGGINGFACE_API_KEY; falling back to MockDevLLMProvider.")
            return MockDevLLMProvider()
        return HuggingFaceLLMProvider(
            cfg.huggingface_api_key, cfg.huggingface_model, cfg.llm_temperature, cfg.llm_max_tokens
        )

    if mode == "ollama":
        return OllamaLLMProvider(cfg.ollama_base_url, cfg.ollama_model, cfg.llm_temperature)

    if mode == "mock":
        return MockDevLLMProvider()

    # Auto-resolution priority: Groq -> OpenAI-Compatible -> HuggingFace -> Mock
    if cfg.groq_api_key:
        return GroqLLMProvider(cfg.groq_api_key, cfg.groq_model, cfg.llm_temperature, cfg.llm_max_tokens)
    if cfg.openai_api_key:
        return OpenAICompatibleLLMProvider(
            cfg.openai_api_key, cfg.openai_base_url, cfg.openai_model, cfg.llm_temperature, cfg.llm_max_tokens
        )
    if cfg.huggingface_api_key:
        return HuggingFaceLLMProvider(
            cfg.huggingface_api_key, cfg.huggingface_model, cfg.llm_temperature, cfg.llm_max_tokens
        )

    return MockDevLLMProvider()
