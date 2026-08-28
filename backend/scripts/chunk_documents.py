"""Phase 3 — chunking: split extracted text into overlapping, provenance-rich chunks.

Reads each document JSON from ``data/processed/extracted_text/`` and writes one
chunks JSON file per document to ``data/processed/chunks/``.

Run from the ``backend/`` directory (venv active):

    python -m scripts.chunk_documents
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Make `app` importable when running from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings  # noqa: E402
from app.ingestion.chunker import chunk_document  # noqa: E402
from app.ingestion.models import ExtractedDocument  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # .../GraphIQ
EXTRACTED_DIR = PROJECT_ROOT / "data" / "processed" / "extracted_text"
CHUNKS_DIR = PROJECT_ROOT / "data" / "processed" / "chunks"


def main() -> None:
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    size = settings.chunk_size_words
    overlap = settings.chunk_overlap_words
    print(f"Chunk size : {size} words, overlap: {overlap} words")
    print(f"Reading from : {EXTRACTED_DIR}")
    print(f"Writing to   : {CHUNKS_DIR}")

    files = sorted(EXTRACTED_DIR.glob("*.json"))
    if not files:
        print("No extracted text found. Run Phase 2 first (scripts.ingest_documents).")
        return

    total_chunks = 0
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        doc = ExtractedDocument(**data)
        chunks = chunk_document(doc, size, overlap)
        out = CHUNKS_DIR / f"{doc.document_id}.chunks.json"
        out.write_text(
            json.dumps([c.model_dump() for c in chunks], indent=2),
            encoding="utf-8",
        )
        total_chunks += len(chunks)
        print(f"  [+] {doc.filename}: {doc.page_count} pages -> "
              f"{len(chunks)} chunks -> {out.name}")

    print(f"\nDone. Total chunks: {total_chunks}")


if __name__ == "__main__":
    main()
