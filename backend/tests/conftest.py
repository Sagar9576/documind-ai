"""Shared pytest fixtures: isolated temp DB, temp uploads/FAISS, and TestClient."""

from pathlib import Path
from typing import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import create_app
from app.services.embeddings import get_embedding_service
from app.services.llm_provider import MockDevLLMProvider
from app.services.rag_pipeline import RAGPipeline, get_rag_pipeline
from app.services.vector_store import UserFAISSVectorStore

SAMPLE_PDF_DIR = Path(__file__).resolve().parents[2] / "sample_pdfs"


@pytest.fixture(scope="session")
def shared_embedding_service():
    """Load SentenceTransformer once per test session for speed."""
    return get_embedding_service()


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch, shared_embedding_service):
    """Provide an isolated SQLite DB, upload dir, and FAISS vector store per test."""
    db_path = tmp_path / "test_documind.db"
    upload_dir = tmp_path / "uploads"
    vector_dir = tmp_path / "vectors"
    upload_dir.mkdir(parents=True, exist_ok=True)
    vector_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("VECTOR_STORE_DIR", str(vector_dir))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("MAX_FILE_SIZE_MB", "5")
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    vector_store = UserFAISSVectorStore(base_dir=vector_dir)
    pipeline = RAGPipeline(
        embedding_service=shared_embedding_service,
        vector_store=vector_store,
        llm_provider=MockDevLLMProvider(),
        settings=get_settings(),
    )

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_rag_pipeline] = lambda: pipeline

    with TestClient(app) as client:
        yield {
            "client": client,
            "vector_store": vector_store,
            "pipeline": pipeline,
            "tmp_path": tmp_path,
        }

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    get_settings.cache_clear()
