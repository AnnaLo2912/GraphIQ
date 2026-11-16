"""Phase 4 — entity & relationship extraction from chunks via local Gemma 3 4B.

Reads chunks from ``data/processed/chunks/`` and uses the local Ollama + Gemma
3 4B model to extract entities and relationships from each chunk. Results are
written (one JSON per document) to ``data/processed/extractions/``.

**Resume support (default):** chunks whose ``chunk_id`` already has a record in
that document's extraction file are skipped, so an interrupted run can simply be
re-run and continues where it left off. Failed chunks are *not* saved, so they
are retried on the next run too. Use ``--force`` to redo everything from
scratch.

Output is flushed to disk while the run progresses, so Ctrl+C loses at most the
chunk currently being processed.

Run from the ``backend/`` directory (venv active):

    python -m scripts.extract_entities              # resume / extract all pending
    python -m scripts.extract_entities --limit 30   # cap chunks this run
    python -m scripts.extract_entities --force      # redo everything
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

# Make `app` importable when running from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings  # noqa: E402
from app.ingestion.models import Chunk  # noqa: E402
from app.llm import LLMError, get_llm, llm_provider_name  # noqa: E402
from app.llm.extraction import extract_from_text  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHUNKS_DIR = PROJECT_ROOT / "data" / "processed" / "chunks"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "extractions"

# Flush pending document files to disk every N processed chunks (and always on
# exit), so an interrupted run keeps everything it already finished.
FLUSH_EVERY = 10


def _load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for f in sorted(CHUNKS_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        for c in data:
            chunks.append(Chunk(**c))
    return chunks


def _load_existing(doc_id: str) -> list[dict]:
    """Return previously extracted records for ``doc_id`` (empty if none)."""
    path = OUT_DIR / f"{doc_id}.extractions.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  [!] Unreadable extraction file {path.name} ({exc}); treating as empty")
        return []
    return data if isinstance(data, list) else [data]


def _write_doc(doc_id: str, records: list[dict]) -> None:
    out = OUT_DIR / f"{doc_id}.extractions.json"
    out.write_text(json.dumps(records, indent=2), encoding="utf-8")


def _record_for(chunk: Chunk, entities: list, relationships: list) -> dict:
    return {
        "chunk_id": chunk.chunk_id,
        "document_id": chunk.document_id,
        "filename": chunk.filename,
        "page_number": chunk.page_number,
        "entities": entities,
        "relationships": [
            {"source": r.source, "relation": r.relation, "target": r.target}
            for r in relationships
        ],
    }


async def run(limit: int, force: bool, only_doc: str | None) -> None:
    if not await _llm_ready():
        return
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    all_chunks = _load_chunks()
    if only_doc:
        all_chunks = [c for c in all_chunks if c.document_id == only_doc]
        if not all_chunks:
            print(f"[!] No chunks found for document {only_doc}")
            return

    # Group chunks by document, preserving file order.
    by_doc_chunks: dict[str, list[Chunk]] = {}
    for c in all_chunks:
        by_doc_chunks.setdefault(c.document_id, []).append(c)

    # Existing (already extracted) records per document, keyed by chunk_id.
    records: dict[str, list[dict]] = {}
    done_ids: set[str] = set()
    for doc_id in by_doc_chunks:
        existing = _load_existing(doc_id) if not force else []
        if force and (OUT_DIR / f"{doc_id}.extractions.json").exists():
            print(f"  [--force] discarding previous extractions for {doc_id}")
        records[doc_id] = existing
        done_ids.update(r["chunk_id"] for r in existing)

    pending = [c for chunks in by_doc_chunks.values() for c in chunks
               if c.chunk_id not in done_ids]
    total = len(all_chunks)
    already = len(done_ids & {c.chunk_id for c in all_chunks})
    if limit and limit > 0:
        pending = pending[:limit]

    print(
        f"Chunks: {total} total | {already} already extracted "
        f"| {len(pending)} to do"
    )
    if not pending:
        print("Nothing to do — all selected chunks are already extracted.")
        return

    client = get_llm()
    ok = failed = 0
    failed_ids: list[str] = []
    dirty: set[str] = set()
    t0 = time.time()

    try:
        for i, chunk in enumerate(pending, start=1):
            try:
                entities, relationships = await extract_from_text(client, chunk.text)
                ok += 1
                records.setdefault(chunk.document_id, []).append(
                    _record_for(chunk, entities, relationships)
                )
                dirty.add(chunk.document_id)
            except LLMError as exc:
                print(f"  [!] LLM error on chunk {chunk.chunk_id}: {exc}")
                failed += 1
                failed_ids.append(chunk.chunk_id)
                # Failed chunks are NOT recorded, so resume retries them later.

            if i % FLUSH_EVERY == 0:
                for doc_id in dirty:
                    _write_doc(doc_id, records[doc_id])
                dirty.clear()

            if i % 5 == 0 or i == len(pending):
                elapsed = time.time() - t0
                print(
                    f"  [{i}/{len(pending)}] ok={ok} failed={failed} "
                    f"elapsed={elapsed:.0f}s"
                )
    finally:
        # Always persist the docs changed since the last flush (Ctrl+C safe).
        for doc_id in dirty:
            _write_doc(doc_id, records[doc_id])

    print(f"\nDone. {ok} chunks extracted, {failed} failed -> {OUT_DIR}")
    if failed_ids:
        print(
            f"  Failed chunks (kept pending, will retry on next run): "
            f"{', '.join(failed_ids)}"
        )


async def _llm_ready() -> bool:
    client = get_llm()
    if not await client.health():
        if llm_provider_name() == "groq":
            print(f"[!] Groq not available: check GROQ_API_KEY / GROQ_MODEL "
                  f"in backend/.env (model: {client.model}).")
        else:
            print(f"[!] Ollama/model not available at {settings.ollama_base_url} "
                  f"({settings.ollama_model}). Start Ollama and pull the model.")
        return False
    print(f"LLM OK ({llm_provider_name()}: {client.model})")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract entities/relationships")
    parser.add_argument("--limit", type=int, default=settings.max_extract_chunks,
                        help="Max chunks to process this run (0 = all pending)")
    parser.add_argument("--force", action="store_true",
                        help="Discard existing extractions and redo them")
    parser.add_argument("--doc", type=str, default=None,
                        help="Only process chunks of this document_id")
    args = parser.parse_args()
    asyncio.run(run(args.limit, args.force, args.doc))


if __name__ == "__main__":
    main()
