"""Tests for Phase 3 chunking."""

from __future__ import annotations

from app.ingestion.chunker import (
    _window_chunks,
    chunk_document,
    chunk_page_text,
)
from app.ingestion.models import ExtractedDocument, PageText


def _doc(filename="paper.pdf", pages=("word " * 500, "hello world extra words")):
    doc_id = "doc123"
    extracted = ExtractedDocument(
        document_id=doc_id,
        filename=filename,
        path=str(filename),
        page_count=len(pages),
        total_chars=0,
    )
    for i, p in enumerate(pages):
        extracted.pages.append(
            PageText(document_id=doc_id, filename=filename, page_number=i + 1, text=p, char_count=len(p))
        )
    return extracted


def test_window_chunks_with_overlap():
    words = ["a", "b", "c", "d", "e", "f"]
    windows = _window_chunks(words, window=3, overlap=1)
    # step = 3 - 1 = 2 -> [a,b,c], [c,d,e], [e,f]
    assert windows == [
        ["a", "b", "c"],
        ["c", "d", "e"],
        ["e", "f"],
    ]


def test_window_chunks_no_overlap():
    words = ["a", "b", "c", "d", "e", "f"]
    windows = _window_chunks(words, window=3, overlap=0)
    assert windows == [["a", "b", "c"], ["d", "e", "f"]]


def test_window_chunks_empty():
    assert _window_chunks([], window=5, overlap=1) == []


def test_chunk_page_text_longer_than_window():
    text = " ".join(f"w{i}" for i in range(100))
    chunks = chunk_page_text(text, chunk_size_words=30, overlap_words=5)
    assert len(chunks) >= 3
    # Every chunk has at most 30 words.
    assert all(len(c.split()) <= 30 for c in chunks)
    # Consecutive chunks share overlap content (proves overlap retention).
    words_chunk0 = chunks[0].split()
    words_chunk1 = chunks[1].split()
    assert len(set(words_chunk0) & set(words_chunk1)) > 0


def test_chunk_document_provenance():
    doc = _doc(pages=("a b c d e f g h i j k l m n o p", "second page text here more words"))
    chunks = chunk_document(doc, chunk_size_words=5, overlap_words=1)

    assert chunks
    assert all(c.document_id == "doc123" for c in chunks)
    assert all(c.filename == "paper.pdf" for c in chunks)

    # chunk_id unique and index sequential
    ids = [c.chunk_id for c in chunks]
    assert len(set(ids)) == len(ids)
    idxs = [c.chunk_index for c in chunks]
    assert idxs == sorted(idxs) and len(set(idxs)) == len(idxs)

    # Page provenance preserved: first chunks from page 1, later from page 2
    assert chunks[0].page_number == 1
    assert any(c.page_number == 2 for c in chunks)


def test_chunk_document_short_page_single_chunk():
    doc = _doc(pages=("short text",))
    chunks = chunk_document(doc, chunk_size_words=200, overlap_words=50)
    assert len(chunks) == 1
    assert chunks[0].word_count >= 2


def test_chunk_document_ignores_empty_pages():
    doc = _doc(pages=("some real content here", ""))
    chunks = chunk_document(doc, chunk_size_words=200, overlap_words=0)
    # Only the non-empty page produces a chunk.
    assert len(chunks) == 1
    assert chunks[0].page_number == 1
