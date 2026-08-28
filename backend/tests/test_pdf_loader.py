"""Tests for Phase 2 PDF ingestion.

PDFs are generated on the fly with PyMuPDF so we test real extraction without
committing any PDF (or copyrighted research) files to the repo.
"""

from __future__ import annotations

import pymupdf

from app.ingestion.models import PageText
from app.ingestion.pdf_loader import (
    document_id_for,
    extract_pdf,
    normalize_text,
)


def _make_pdf(path, pages=("Hello GraphIQ page one", "Multi hop theory page two")):
    doc = pymupdf.open()
    for p in pages:
        page = doc.new_page()
        page.insert_text((72, 72), p)
    doc.save(path)
    doc.close()
    return path


def test_normalize_text_collapses_whitespace():
    raw = "  Alpha   beta \r\n\r\n\r\nGamma   delta  "
    out = normalize_text(raw)
    assert "Alpha beta" in out
    assert "Gamma delta" in out
    assert "\n\n" in out  # one blank line preserved between blocks
    assert "\r" not in out


def test_document_id_is_deterministic():
    assert document_id_for("paper.pdf") == document_id_for("paper.pdf")
    assert document_id_for("paper.pdf") != document_id_for("other.pdf")
    # 16 hex chars
    assert len(document_id_for("x.pdf")) == 16


def test_extract_pdf_multipage_provenance(tmp_path):
    path = _make_pdf(tmp_path / "sample.pdf", ("Page A", "Page B", "Page C"))
    doc = extract_pdf(path)

    assert doc.filename == "sample.pdf"
    assert doc.page_count == 3
    assert len(doc.pages) == 3

    for i, page in enumerate(doc.pages):
        assert isinstance(page, PageText)
        assert page.page_number == i + 1
        assert page.document_id == doc.document_id == document_id_for("sample.pdf")
        assert page.filename == "sample.pdf"
        assert page.text
        assert page.char_count == len(page.text)


def test_extract_pdf_missing_file(tmp_path):
    try:
        extract_pdf(tmp_path / "nope.pdf")
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")


def test_extract_pdf_rejects_non_pdf_extension(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("not a pdf")
    try:
        extract_pdf(f)
    except ValueError:
        return
    raise AssertionError("expected ValueError for non-pdf extension")
