"""PDF text extraction using PyMuPDF (``pymupdf``).

The loader reads a PDF and returns an :class:`ExtractedDocument` containing one
:class:`PageText` per page, each with **page-level provenance** (document id,
filename, page number). This provenance is preserved end-to-end so that in the
final GraphIQ UI we can always point back to the exact document and page a
retrieved chunk or entity came from.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import pymupdf
from pymupdf import Document as PdfDocument

from .models import ExtractedDocument, PageText

logger = logging.getLogger("graphiq.ingestion")


def document_id_for(filename: str) -> str:
    """Return a stable document id (SHA-256 of the filename).

    Being deterministic means re-ingesting the same file produces the same id,
    which keeps provenance consistent across runs.
    """
    return hashlib.sha256(filename.encode("utf-8")).hexdigest()[:16]


def normalize_text(text: str) -> str:
    """Normalise extracted text for consistent downstream processing."""
    if not text:
        return text
    # Collapse Windows/Unix line endings and multiple blank lines.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Replace runs of 2+ newlines with a single blank line.
    text = "\n\n".join(line.strip() for line in text.split("\n\n") if line.strip())
    # Collapse multiple spaces within a line.
    text = "\n".join(" ".join(line.split()) if line.strip() else "" for line in text.split("\n"))
    return text.strip()


def extract_pdf(path: str | Path) -> ExtractedDocument:
    """Extract every page of ``path`` into a provenance-rich document."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a PDF file: {path.name}")

    filename = path.name
    document_id = document_id_for(filename)

    pdf: PdfDocument = pymupdf.open(path)
    try:
        page_count = pdf.page_count
        if page_count == 0:
            raise ValueError(f"PDF has no pages: {filename}")

        metadata = {k: v for k, v in pdf.metadata.items() if v}

        pages: list[PageText] = []
        total_chars = 0
        for idx in range(page_count):
            page = pdf.load_page(idx)
            raw = page.get_text("text") or ""
            text = normalize_text(raw)
            total_chars += len(text)
            pages.append(
                PageText(
                    document_id=document_id,
                    filename=filename,
                    page_number=idx + 1,  # 1-based
                    text=text,
                    char_count=len(text),
                )
            )

        if pages and all(not p.text for p in pages):
            logger.warning("No extractable text in any page of %s", filename)
    finally:
        pdf.close()

    return ExtractedDocument(
        document_id=document_id,
        filename=filename,
        path=str(path),
        page_count=page_count,
        total_chars=total_chars,
        metadata=metadata,
        pages=pages,
    )
