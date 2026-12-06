"""PDF validation, PyMuPDF text extraction, cleaning, and metadata-preserving chunking."""

from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata
from typing import List, Tuple

import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be validated, opened, or extracted."""


@dataclass
class PageText:
    page_number: int
    text: str


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: str
    user_id: str
    filename: str
    page_number: int
    text: str
    chunk_index: int


def validate_pdf_bytes(
    content: bytes,
    filename: str,
    max_size_bytes: int,
) -> None:
    """Validate file extension, size, non-emptiness, and PDF magic header."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise PDFProcessingError("Invalid file type. Only PDF (.pdf) files are allowed.")

    if not content:
        raise PDFProcessingError("Uploaded PDF file is empty.")

    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise PDFProcessingError(
            f"File exceeds the maximum allowed size of {max_mb:.1f} MB."
        )

    # Check PDF signature within first 1024 bytes (per PDF spec)
    if b"%PDF-" not in content[:1024]:
        raise PDFProcessingError(
            "Invalid PDF file signature. The uploaded file does not appear to be a valid PDF."
        )


def clean_extracted_text(raw_text: str) -> str:
    """Clean extracted PDF text while preserving meaningful sentence/paragraph structure."""
    if not raw_text:
        return ""

    # Normalize Unicode compatibility characters (ligatures like fi/fl, smart quotes, etc.)
    text = unicodedata.normalize("NFKC", raw_text)

    # Remove null bytes and non-printable control chars except newline/tab
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Join words split across line breaks with a hyphen (e.g., "infor-\nmation" -> "information")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)

    # Collapse spaces/tabs within each line and strip trailing spaces
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)

    # Collapse 3+ consecutive newlines into a clean paragraph break
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_pages_from_pdf(file_path: str | Path) -> Tuple[List[PageText], int]:
    """Extract and clean text page-by-page using PyMuPDF.

    Returns:
        Tuple of (list of non-empty PageText objects, total_page_count)
    """
    path = Path(file_path)
    if not path.exists():
        raise PDFProcessingError(f"PDF file not found: {path}")

    try:
        doc = fitz.open(str(path))
    except Exception as exc:
        raise PDFProcessingError(f"Failed to open PDF file: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise PDFProcessingError(
                "Encrypted or password-protected PDFs are not supported."
            )

        total_pages = len(doc)
        if total_pages == 0:
            raise PDFProcessingError("PDF contains zero pages.")

        extracted_pages: List[PageText] = []
        for idx in range(total_pages):
            page = doc.load_page(idx)
            raw = page.get_text("text")
            cleaned = clean_extracted_text(raw)
            if cleaned:
                extracted_pages.append(PageText(page_number=idx + 1, text=cleaned))

        if not extracted_pages:
            raise PDFProcessingError(
                "No extractable text was found in this PDF. "
                "Scanned image-only PDFs require OCR before indexing."
            )

        return extracted_pages, total_pages
    finally:
        doc.close()


def chunk_pages(
    pages: List[PageText],
    document_id: str,
    user_id: str,
    filename: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> List[DocumentChunk]:
    """Split extracted pages into overlapping metadata-tagged chunks via LangChain."""
    safe_overlap = min(max(chunk_overlap, 0), max(chunk_size - 50, 0))
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=safe_overlap,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""],
        length_function=len,
    )

    chunks: List[DocumentChunk] = []
    global_idx = 0

    for page in pages:
        split_texts = splitter.split_text(page.text)
        for text_segment in split_texts:
            cleaned_segment = text_segment.strip()
            if not cleaned_segment:
                continue
            chunk_id = f"{document_id}_p{page.page_number}_c{global_idx}"
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    user_id=user_id,
                    filename=filename,
                    page_number=page.page_number,
                    text=cleaned_segment,
                    chunk_index=global_idx,
                )
            )
            global_idx += 1

    return chunks
