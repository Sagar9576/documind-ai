"""RAG chat and conversation history API routes."""

from datetime import datetime, timezone
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.db_models import ChatMessage, ChatSession, Document, User
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionSummary,
    CitationItem,
)
from app.services.rag_pipeline import RAGPipeline, get_rag_pipeline

router = APIRouter(prefix="/chat", tags=["AI Chat & History"])


def _parse_citations(citations_json: Optional[str]) -> List[CitationItem]:
    if not citations_json:
        return []
    try:
        raw = json.loads(citations_json)
        return [CitationItem(**item) for item in raw]
    except Exception:
        return []


def _to_message_response(msg: ChatMessage) -> ChatMessageResponse:
    return ChatMessageResponse(
        id=msg.id,
        session_id=msg.session_id,
        role=msg.role,
        content=msg.content,
        citations=_parse_citations(msg.citations_json),
        provider_used=msg.provider_used,
        model_used=msg.model_used,
        is_mock_mode=bool(msg.is_mock_mode),
        created_at=msg.created_at,
    )


def _derive_session_title(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    if len(cleaned) <= 58:
        return cleaned
    return cleaned[:55].rsplit(" ", 1)[0] + "..."


@router.post(
    "",
    response_model=ChatResponse,
    summary="Ask a natural-language question grounded in the user's uploaded PDFs",
)
def chat_with_documents(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rag: RAGPipeline = Depends(get_rag_pipeline),
):
    question = payload.question.strip()
    if not question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be empty.",
        )

    # Validate optional document_ids belong strictly to the current user
    validated_doc_ids: Optional[List[str]] = None
    if payload.document_ids:
        owned_docs = (
            db.query(Document.id)
            .filter(
                Document.user_id == current_user.id,
                Document.id.in_(payload.document_ids),
            )
            .all()
        )
        owned_ids = {row[0] for row in owned_docs}
        unauthorized = [d for d in payload.document_ids if d not in owned_ids]
        if unauthorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="One or more requested documents do not exist or do not belong to you.",
            )
        validated_doc_ids = list(owned_ids)

    # Resolve or create chat session (with strict user ownership check)
    session: Optional[ChatSession] = None
    if payload.session_id:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == payload.session_id)
            .first()
        )
        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
        if session.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this chat session.",
            )
    else:
        session = ChatSession(
            user_id=current_user.id,
            title=_derive_session_title(question),
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    # Gather prior messages in this session for follow-up question awareness
    prior_messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history_payload = [
        {"role": m.role, "content": m.content} for m in prior_messages[-8:]
    ]

    # Store user message
    user_msg = ChatMessage(
        session_id=session.id,
        user_id=current_user.id,
        role="user",
        content=question,
    )
    db.add(user_msg)
    db.commit()

    # Execute RAG retrieval + answer generation
    result = rag.answer_question(
        user_id=current_user.id,
        question=question,
        conversation_history=history_payload,
        document_ids=validated_doc_ids,
        top_k=payload.top_k or current_user.top_k,
        similarity_threshold=(
            payload.similarity_threshold
            if payload.similarity_threshold is not None
            else current_user.similarity_threshold
        ),
        db=db,
    )

    citations = [
        CitationItem(
            document_id=chunk.document_id,
            filename=chunk.filename,
            page_number=chunk.page_number,
            chunk_id=chunk.chunk_id,
            similarity_score=chunk.similarity_score,
            excerpt=chunk.text,
        )
        for chunk in result.retrieved_chunks
    ]

    assistant_msg = ChatMessage(
        session_id=session.id,
        user_id=current_user.id,
        role="assistant",
        content=result.answer,
        citations_json=json.dumps([c.model_dump() for c in citations], ensure_ascii=False),
        provider_used=result.provider_used,
        model_used=result.model_used,
        is_mock_mode=1 if result.is_mock_mode else 0,
    )
    session.updated_at = datetime.now(timezone.utc)
    db.add(assistant_msg)
    db.add(session)
    db.commit()
    db.refresh(assistant_msg)

    return ChatResponse(
        session_id=session.id,
        session_title=session.title,
        answer=result.answer,
        citations=citations,
        retrieved_chunks_count=len(citations),
        grounded=result.grounded,
        provider_used=result.provider_used,
        model_used=result.model_used,
        is_mock_mode=result.is_mock_mode,
        message_id=assistant_msg.id,
        created_at=assistant_msg.created_at,
    )


@router.get(
    "/history",
    response_model=ChatHistoryResponse,
    summary="Retrieve user's chat sessions and messages",
)
def get_chat_history(
    session_id: Optional[str] = Query(
        default=None, description="Optional session ID to fetch full message transcript"
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )

    summaries: List[ChatSessionSummary] = []
    for s in sessions:
        msgs = s.messages
        last_preview = ""
        if msgs:
            raw_last = msgs[-1].content.replace("\n", " ").strip()
            last_preview = raw_last[:110] + ("..." if len(raw_last) > 110 else "")
        summaries.append(
            ChatSessionSummary(
                id=s.id,
                title=s.title,
                message_count=len(msgs),
                last_message_preview=last_preview,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
        )

    active_id = session_id
    active_messages: List[ChatMessageResponse] = []

    if active_id:
        target = db.query(ChatSession).filter(ChatSession.id == active_id).first()
        if target is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
        if target.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this chat session.",
            )
        active_messages = [_to_message_response(m) for m in target.messages]
    elif sessions:
        active_id = sessions[0].id
        active_messages = [_to_message_response(m) for m in sessions[0].messages]

    return ChatHistoryResponse(
        sessions=summaries,
        active_session_id=active_id,
        messages=active_messages,
    )


@router.delete(
    "/history/{session_id}",
    summary="Delete a user-owned chat session",
)
def delete_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this chat session.",
        )
    db.delete(session)
    db.commit()
    return {"id": session_id, "deleted": True, "message": "Chat session deleted."}
