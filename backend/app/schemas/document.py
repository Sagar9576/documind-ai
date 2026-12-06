"""Pydantic schemas for PDF documents."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class DocumentResponse(BaseModel):
    id: str
    original_filename: str
    file_size: int
    page_count: int
    chunk_count: int
    status: str
    error_message: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]
    total: int
    total_size_bytes: int
    total_chunks: int


class DocumentUploadResponse(BaseModel):
    uploaded: List[DocumentResponse]
    message: str


class DocumentDeleteResponse(BaseModel):
    id: str
    deleted: bool
    message: str
