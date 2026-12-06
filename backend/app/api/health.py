"""Health and runtime diagnostics endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services.embeddings import get_embedding_service
from app.services.llm_provider import resolve_llm_provider

router = APIRouter(tags=["System"])


@router.get("/health", summary="Health check and active AI provider status")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    llm = resolve_llm_provider(settings)
    emb = get_embedding_service()

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": db_status,
        "embedding_provider": emb.provider_name,
        "embedding_model": (
            emb.model_name
            if emb.provider_name != "lightweight"
            else "lightweight-hashed-ngram-384"
        ),
        "embedding_model_loaded": emb.is_loaded,
        "llm_provider": llm.provider_name,
        "llm_model": llm.model_name,
        "is_mock_mode": llm.is_mock,
        "max_file_size_mb": settings.max_file_size_mb,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
