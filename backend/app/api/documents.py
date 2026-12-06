"""Document upload, listing, and deletion routes with strict per-user isolation."""

import logging
from pathlib import Path
from typing import List
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.db_models import Document, User
from app.schemas.document import (
    DocumentDeleteResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.pdf_processor import PDFProcessingError, validate_pdf_bytes
from app.services.rag_pipeline import RAGPipeline, get_rag_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])


def _safe_filename(filename: str) -> str:
    """Keep original human-readable basename while stripping any path segments."""
    return Path(filename).name.strip() or "document.pdf"


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index one or more PDF documents",
)
async def upload_documents(
    files: List[UploadFile] = File(..., description="One or more PDF files to upload"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rag: RAGPipeline = Depends(get_rag_pipeline),
):
    settings = get_settings()

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please attach at least one PDF file.",
        )

    if len(files) > settings.max_files_per_upload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can upload up to {settings.max_files_per_upload} files at once.",
        )

    user_upload_dir = Path(settings.upload_dir) / current_user.id
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    processed_docs: List[DocumentResponse] = []

    for upload in files:
        orig_name = _safe_filename(upload.filename or "untitled.pdf")
        content = await upload.read()

        # Strict format, magic header, and size validation before saving to disk
        try:
            validate_pdf_bytes(
                content=content,
                filename=orig_name,
                max_size_bytes=settings.max_file_size_bytes,
            )
        except PDFProcessingError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{orig_name}: {exc}",
            ) from exc

        doc_id = str(uuid.uuid4())
        stored_name = f"{doc_id}.pdf"
        file_path = user_upload_dir / stored_name
        file_path.write_bytes(content)

        doc_record = Document(
            id=doc_id,
            user_id=current_user.id,
            original_filename=orig_name,
            stored_filename=stored_name,
            file_path=str(file_path),
            file_size=len(content),
            page_count=0,
            chunk_count=0,
            status="processing",
        )
        db.add(doc_record)
        db.commit()
        db.refresh(doc_record)

        try:
            result = rag.ingest_pdf(
                file_path=file_path,
                document_id=doc_id,
                user_id=current_user.id,
                filename=orig_name,
                chunk_size=current_user.chunk_size,
                chunk_overlap=current_user.chunk_overlap,
                db=db,
            )
            doc_record.page_count = result.page_count
            doc_record.chunk_count = result.chunk_count
            doc_record.status = "ready"
            doc_record.error_message = None
            db.add(doc_record)
            db.commit()
            db.refresh(doc_record)
        except PDFProcessingError as exc:
            doc_record.status = "failed"
            doc_record.error_message = str(exc)
            db.add(doc_record)
            db.commit()
            db.refresh(doc_record)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Failed to process '{orig_name}': {exc}",
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error indexing PDF %s", orig_name)
            doc_record.status = "failed"
            doc_record.error_message = "Internal processing error."
            db.add(doc_record)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Unexpected error while indexing '{orig_name}'.",
            ) from exc

        processed_docs.append(DocumentResponse.model_validate(doc_record))

    return DocumentUploadResponse(
        uploaded=processed_docs,
        message=f"Successfully uploaded and indexed {len(processed_docs)} PDF document(s).",
    )


@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List all PDF documents belonging to the authenticated user",
)
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )
    items = [DocumentResponse.model_validate(d) for d in docs]
    return DocumentListResponse(
        documents=items,
        total=len(items),
        total_size_bytes=sum(d.file_size for d in docs),
        total_chunks=sum(d.chunk_count for d in docs),
    )


@router.delete(
    "/{document_id}",
    response_model=DocumentDeleteResponse,
    summary="Delete a user-owned document and remove its vectors from FAISS",
)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    rag: RAGPipeline = Depends(get_rag_pipeline),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    # Strict authorization check: prevent cross-user deletion
    if doc.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this document.",
        )

    # Remove vectors from user's isolated FAISS index
    rag.delete_document_vectors(user_id=current_user.id, document_id=doc.id)

    # Remove PDF file from disk
    try:
        path = Path(doc.file_path)
        if path.exists():
            path.unlink()
    except OSError as exc:
        logger.warning("Could not delete file on disk %s: %s", doc.file_path, exc)

    filename = doc.original_filename
    db.delete(doc)
    db.commit()

    return DocumentDeleteResponse(
        id=document_id,
        deleted=True,
        message=f"Document '{filename}' and its vector embeddings have been deleted.",
    )
