"""Pydantic schemas for RAG chat, citations, and history."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CitationItem(BaseModel):
    document_id: str
    filename: str
    page_number: int
    chunk_id: str
    similarity_score: float
    excerpt: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    document_ids: Optional[List[str]] = Field(
        default=None,
        description="Optional subset of the user's document IDs to restrict retrieval.",
    )
    top_k: Optional[int] = Field(default=None, ge=1, le=15)
    similarity_threshold: Optional[float] = Field(default=None, ge=0.0, le=0.95)


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    citations: List[CitationItem] = []
    provider_used: Optional[str] = None
    model_used: Optional[str] = None
    is_mock_mode: bool = False
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: str
    session_title: str
    answer: str
    citations: List[CitationItem]
    retrieved_chunks_count: int
    grounded: bool
    provider_used: str
    model_used: str
    is_mock_mode: bool
    message_id: str
    created_at: datetime


class ChatSessionSummary(BaseModel):
    id: str
    title: str
    message_count: int
    last_message_preview: str
    created_at: datetime
    updated_at: datetime


class ChatHistoryResponse(BaseModel):
    sessions: List[ChatSessionSummary]
    active_session_id: Optional[str] = None
    messages: List[ChatMessageResponse] = []
