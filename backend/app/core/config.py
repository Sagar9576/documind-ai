"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "DocuMind AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Security & JWT
    jwt_secret_key: str = Field(
        default="documind-dev-secret-change-in-production-min-32-chars",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440  # 24 hours

    # Database (SQLite default; PostgreSQL supported via DATABASE_URL)
    database_url: str = "sqlite:///./data/documind.db"

    # Storage & Uploads
    data_dir: str = "./data"
    upload_dir: str = "./data/uploads"
    vector_store_dir: str = "./data/vector_stores"
    max_file_size_mb: int = 25
    max_files_per_upload: int = 10

    # Embeddings & RAG Pipeline
    # Options: auto | local | huggingface_api | lightweight
    embedding_provider: str = "auto"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k_results: int = 5
    similarity_threshold: float = 0.25

    # LLM Provider Configuration
    # Options: auto | gemini | groq | openai_compatible | huggingface | ollama | mock
    llm_provider: str = "auto"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    huggingface_api_key: str = ""
    huggingface_model: str = "mistralai/Mistral-7B-Instruct-v0.3"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    llm_temperature: float = 0.1
    llm_max_tokens: int = 1024

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    def ensure_directories(self) -> None:
        for path_str in (self.data_dir, self.upload_dir, self.vector_store_dir):
            Path(path_str).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
