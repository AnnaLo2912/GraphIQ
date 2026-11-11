"""Phase 8 — build the Chroma vector index from the chunk files.

Loads every chunk from ``data/processed/chunks/``, embeds it with the
sentence-transformers model from settings, and upserts it into the persistent
Chroma index at ``data/processed/vector_store/``.

Run from the ``backend/`` directory (venv active):

    python -m scripts.build_vector_index

Optional flags:

    --clear        drop the existing index first (full rebuild)
    --batch-size N records embedded/indexed per batch (default 64)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.embeddings import VectorIndex  # noqa: E402
from app.ingestion.chunk_store import ChunkStore  # noqa: E402


def main(clear: bool, batch_size: int) -> None:
    store = ChunkStore().load()
    if store.size == 0:
        print("[!] No chunks found. Run Phase 3 (scripts.chunk_documents) first.")
        return
    print(f"Loaded {store.size} chunks from {store.chunks_dir}")

    index = VectorIndex()
    if clear:
        index.clear()
        print("Cleared existing vector index")

    started = time.perf_counter()
    records = []
    for chunk in _iter_chunks(store):
        records.append(
            (
                chunk.chunk_id,
                chunk.text,
                {
                    "filename": chunk.filename,
                    "page_number": int(chunk.page_number),
                    "document_id": chunk.document_id,
                },
            )
        )
    indexed = index.index_chunks(records, batch_size=batch_size)
    elapsed = time.perf_counter() - started

    print(f"Indexed {indexed} chunks in {elapsed:.1f}s "
          f"(collection now holds {index.count()})")


def _iter_chunks(store: ChunkStore):
    for cid in store.ids():
        chunk = store.get(cid)
        if chunk is not None:
            yield chunk


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the Chroma vector index")
    parser.add_argument("--clear", action="store_true", help="Rebuild from scratch")
    parser.add_argument("--batch-size", type=int, default=64,
                        help="Records per embedding batch")
    args = parser.parse_args()
    main(args.clear, args.batch_size)
