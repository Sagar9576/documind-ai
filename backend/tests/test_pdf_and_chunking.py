"""Tests for PDF validation, PyMuPDF text extraction, cleaning, and metadata chunking."""

from pathlib import Path
import pytest

from app.services.pdf_processor import (
    PDFProcessingError,
    chunk_pages,
    clean_extracted_text,
    extract_pages_from_pdf,
    validate_pdf_bytes,
)
from tests.conftest import SAMPLE_PDF_DIR


def test_validate_pdf_bytes_rejects_invalid_inputs():
    with pytest.raises(PDFProcessingError, match="Only PDF"):
        validate_pdf_bytes(b"%PDF-1.4 data", "notes.txt", max_size_bytes=1024 * 1024)

    with pytest.raises(PDFProcessingError, match="empty"):
        validate_pdf_bytes(b"", "empty.pdf", max_size_bytes=1024 * 1024)

    with pytest.raises(PDFProcessingError, match="maximum allowed size"):
        validate_pdf_bytes(b"%PDF-1.4 " + b"a" * 2048, "big.pdf", max_size_bytes=1024)

    with pytest.raises(PDFProcessingError, match="Invalid PDF file signature"):
        validate_pdf_bytes(b"Not a real PDF file", "fake.pdf", max_size_bytes=1024 * 1024)


def test_clean_extracted_text_fixes_hyphens_and_spacing():
    raw = "Retrieval-\naugmented   genera-\ntion\r\n\r\n\r\nwith   clean\x00 text."
    cleaned = clean_extracted_text(raw)
    assert "Retrievalaugmented" in cleaned
    assert "generation" in cleaned
    assert "\x00" not in cleaned
    assert "\n\n\n" not in cleaned


def test_extract_and_chunk_sample_handbook():
    handbook = SAMPLE_PDF_DIR / "enterprise_employee_handbook.pdf"
    assert handbook.exists(), f"Missing sample PDF: {handbook}"

    pages, total_pages = extract_pages_from_pdf(handbook)
    assert total_pages == 3
    assert len(pages) == 3
    assert "$1,500" in pages[0].text
    assert "22 days" in pages[1].text
    assert "security@novatech.example" in pages[2].text

    chunks = chunk_pages(
        pages=pages,
        document_id="doc-handbook-1",
        user_id="user-1",
        filename="enterprise_employee_handbook.pdf",
        chunk_size=400,
        chunk_overlap=80,
    )
    assert len(chunks) >= 5
    for chunk in chunks:
        assert chunk.document_id == "doc-handbook-1"
        assert chunk.user_id == "user-1"
        assert chunk.filename == "enterprise_employee_handbook.pdf"
        assert chunk.page_number in (1, 2, 3)
        assert chunk.chunk_id.startswith("doc-handbook-1_p")
        assert len(chunk.text) <= 400
