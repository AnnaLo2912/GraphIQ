"""Word-based document chunking with overlap.

Splitting a long document into smaller **chunks** is required for retrieval:
LLM context windows are limited, and embedding models work far better on small,
self-contained passages. Each chunk retains its provenance (document id,
page number) so it can be traced back precisely.

Chunks are built **within a single page**, so every chunk maps to exactly one
page — this keeps page-level provenance clean and simple.
"""

from __future__ import annotations

from .models import Chunk, ExtractedDocument


def _words(text: str) -> list[str]:
    """Split text into whitespace-separated words (keeps punctuation attached)."""
    return text.split()


def _window_chunks(words: list[str], window: int, overlap: int) -> list[list[str]]:
    """Slide a window over ``words`` yielding overlapping windows of size ``window``."""
    if not words:
        return []
    step = max(1, window - overlap)
    windows: list[list[str]] = []
    start = 0
    while start < len(words):
        windows.append(words[start : start + window])
        start += step
    return windows


def chunk_page_text(
    text: str,
    chunk_size_words: int,
    overlap_words: int,
) -> list[str]:
    """Return the list of chunk-texts for a single page's text."""
    words = _words(text)
    return [" ".join(w) for w in _window_chunks(words, chunk_size_words, overlap_words)]


def chunk_document(
    doc: ExtractedDocument,
    chunk_size_words: int = 200,
    overlap_words: int = 50,
) -> list[Chunk]:
    """Convert an extracted document into a list of provenance-rich chunks."""
    chunks: list[Chunk] = []
    global_index = 0

    # Keep pages in natural order. Only pages with text produce chunks, but we
    # preserve each chunk's own page_number from the source page.
    for page in doc.pages:
        for text in chunk_page_text(page.text, chunk_size_words, overlap_words):
            chunk = Chunk(
                chunk_id=f"{doc.document_id}-{global_index:05d}",
                document_id=doc.document_id,
                filename=doc.filename,
                page_number=page.page_number,
                chunk_index=global_index,
                text=text,
                word_count=len(_words(text)),
            )
            chunks.append(chunk)
            global_index += 1

    return chunks
