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


class GeminiLLMProvider(BaseLLMProvider):
    """Google Gemini API provider using native REST generateContent with auto model discovery."""

    provider_name = "gemini"
    is_mock = False
    _discovered_model: Optional[str] = None

    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int) -> None:
        self.api_key = api_key.strip()
        self.model_name = (model or "gemini-3.5-flash-lite").strip()
        self.temperature = temperature
        self.max_tokens = max_tokens

    def _discover_available_models(self) -> List[str]:
        """Query Gemini ListModels API to find live generateContent-capable models for this key."""
        import re

        url = "https://generativelanguage.googleapis.com/v1beta/models"
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.get(
                    url,
                    headers={"x-goog-api-key": self.api_key},
                    params={"pageSize": 100},
                )
                resp.raise_for_status()
                models = resp.json().get("models") or []
        except Exception as exc:
            logger.warning("Gemini model discovery failed: %s", exc)
            return []

        eligible: List[str] = []
        for item in models:
            methods = item.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = (item.get("name") or "").replace("models/", "").strip()
            if not name or not name.startswith("gemini"):
                continue
            # Skip specialized audio/image/embedding/tts/robotics models
            if any(
                skip in name.lower()
                for skip in ("embedding", "imagen", "veo", "tts", "audio", "robotics", "computer-use")
            ):
                continue
            eligible.append(name)

        # Prefer NEWEST flash models first (higher version number first!)
        def _rank(m: str) -> tuple[float, int, str]:
            ml = m.lower()
            ver_match = re.search(r"gemini-(\d+(?:\.\d+)?)", ml)
            version = float(ver_match.group(1)) if ver_match else 0.0
            if "flash-lite" in ml:
                tier = 0
            elif "flash" in ml and "preview" not in ml and "exp" not in ml:
                tier = 1
            elif "flash" in ml:
                tier = 2
            elif "pro" in ml:
                tier = 3
            else:
                tier = 4
            return (-version, tier, m)

        eligible.sort(key=_rank)
        return eligible

    def _call_model(
        self,
        model_id: str,
        system_instruction: str,
        contents: List[Dict],
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_tokens,
            },
        }
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                url,
                headers={
                    "x-goog-api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            if resp.status_code >= 400:
                detail = resp.text[:260].replace("\n", " ")
                raise LLMProviderError(
                    f"HTTP {resp.status_code} on {model_id}: {detail}"
                )
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMProviderError(f"Gemini ({model_id}) returned no response candidates.")
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                raise LLMProviderError(f"Gemini ({model_id}) returned an empty answer.")
            return text

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        messages = build_rag_messages(question, context_chunks, conversation_history)
        system_instruction = messages[0]["content"]
        contents: List[Dict] = []
        for m in messages[1:]:
            gemini_role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": gemini_role, "parts": [{"text": m["content"]}]})

        models_to_try: List[str] = []
        if GeminiLLMProvider._discovered_model:
            models_to_try.append(GeminiLLMProvider._discovered_model)
        for candidate in (
            self.model_name,
            "gemini-3.5-flash-lite",
            "gemini-3.5-flash",
            "gemini-flash-latest",
            "gemini-2.5-flash",
        ):
            if candidate and candidate not in models_to_try:
                models_to_try.append(candidate)

        errors: List[str] = []
        for model_id in models_to_try:
            try:
                text = self._call_model(model_id, system_instruction, contents)
                GeminiLLMProvider._discovered_model = model_id
                return LLMGenerationResult(
                    answer=text,
                    provider=self.provider_name,
                    model=model_id,
                    is_mock=False,
                )
            except Exception as exc:
                errors.append(str(exc))
                logger.warning("Gemini model '%s' failed: %s", model_id, exc)

        # Auto-discover live models available for this exact API key (newest versions first)
        for discovered in self._discover_available_models()[:10]:
            if discovered in models_to_try:
                continue
            try:
                text = self._call_model(discovered, system_instruction, contents)
                GeminiLLMProvider._discovered_model = discovered
                return LLMGenerationResult(
                    answer=text,
                    provider=self.provider_name,
                    model=discovered,
                    is_mock=False,
                )
            except Exception as exc:
                errors.append(str(exc))
                logger.warning("Discovered Gemini model '%s' failed: %s", discovered, exc)

        summary_err = errors[0] if errors else "No compatible Gemini models available."
        raise LLMProviderError(f"Google Gemini API error: {summary_err}")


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

    NEVER pretends to be a live LLM. Clearly discloses Mock Mode while presenting
    clean, readable, sentence-level extractive answers directly from the retrieved
    FAISS passages with inline page citations.
    """

    provider_name = "mock"
    model_name = "extractive-dev-mock"
    is_mock = True

    @staticmethod
    def _extract_best_sentences(
        question: str,
        context_chunks: List[RetrievedChunk],
        max_sentences: int = 4,
    ) -> List[tuple[str, str, int]]:
        import re

        stopwords = {
            "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
            "for", "from", "has", "have", "how", "i", "in", "is", "it", "me", "my",
            "of", "on", "or", "please", "tell", "that", "the", "their", "this", "to",
            "was", "what", "when", "where", "which", "who", "why", "with", "you",
            "your", "about", "document", "pdf", "file", "explain", "define",
        }
        q_tokens = [
            t for t in re.findall(r"[a-z0-9]+", question.lower())
            if len(t) >= 3 and t not in stopwords
        ]
        is_definition_q = bool(re.search(r"\b(what\s+is|what\s+are|define|meaning\s+of|explain)\b", question.lower()))

        candidates: List[tuple[float, int, str, str, int]] = []
        seen = set()
        order = 0

        for chunk_rank, chunk in enumerate(context_chunks[:4]):
            # Clean running headers like "Page 1 of 6" and collapse whitespace
            cleaned = re.sub(r"\bPage\s+\d+\s+of\s+\d+\b", "", chunk.text, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            # Split into clean complete sentences
            raw_sents = re.split(r"(?<=[.!?])\s+", cleaned)

            for sent in raw_sents:
                sent = sent.strip()
                # Strip leading title/banner prefix before a numbered heading or real sentence
                sent = re.sub(
                    r"^.*?(\d+\.\s+[A-Z][A-Za-z0-9\s\-&]{2,55}\s+)(?=[A-Z][a-z])",
                    "",
                    sent,
                ).strip()
                # Skip fragments, headers, or overly short lines
                if len(sent) < 35 or not re.search(r"[.!?]$", sent):
                    continue
                norm_key = sent.lower()[:80]
                if norm_key in seen:
                    continue
                seen.add(norm_key)

                s_low = sent.lower()
                term_hits = sum(1 for t in q_tokens if t in s_low)
                score = (chunk.similarity_score * 2.0) + (term_hits * 1.4) - (chunk_rank * 0.15)
                if is_definition_q and re.search(
                    r"\b(is\s+a|is\s+an|is\s+the|are\s+|refers\s+to|means|measures|consists\s+of)\b",
                    s_low,
                ):
                    score += 1.5
                candidates.append((score, order, sent, chunk.filename, chunk.page_number))
                order += 1

        candidates.sort(key=lambda x: x[0], reverse=True)
        picked = candidates[:max_sentences]
        # Re-order picked sentences naturally by document order for smooth reading
        picked.sort(key=lambda x: x[1])
        return [(s, fn, pg) for _, _, s, fn, pg in picked]

    def generate_answer(
        self,
        question: str,
        context_chunks: List[RetrievedChunk],
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> LLMGenerationResult:
        picked = self._extract_best_sentences(question, context_chunks, max_sentences=4)

        lines: List[str] = ["Here is what your uploaded document says in simple, direct points:", ""]

        if picked:
            for sent, filename, page_num in picked:
                lines.append(f"- {sent} **[{filename}, p. {page_num}]**")
        else:
            top = context_chunks[0]
            snippet = " ".join(top.text.split())
            if len(snippet) > 420:
                snippet = snippet[:417].rsplit(" ", 1)[0] + "."
            lines.append(f"- {snippet} **[{top.filename}, p. {top.page_number}]**")

        lines.extend(
            [
                "",
                "*Note: Running in Mock Mode (no LLM API key configured yet), so these are direct extracted sentences rather than AI-rewritten explanations. Add a free `GEMINI_API_KEY` on Render to enable full conversational AI answers.*",
            ]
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

    if mode == "gemini":
        if not cfg.gemini_api_key:
            logger.warning("LLM_PROVIDER=gemini requested without GEMINI_API_KEY; falling back to MockDevLLMProvider.")
            return MockDevLLMProvider()
        return GeminiLLMProvider(cfg.gemini_api_key, cfg.gemini_model, cfg.llm_temperature, cfg.llm_max_tokens)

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

    # Auto-resolution priority: Gemini -> Groq -> OpenAI-Compatible -> HuggingFace -> Mock
    if cfg.gemini_api_key:
        return GeminiLLMProvider(cfg.gemini_api_key, cfg.gemini_model, cfg.llm_temperature, cfg.llm_max_tokens)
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
