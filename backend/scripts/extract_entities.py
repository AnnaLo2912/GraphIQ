"""Phase 4 — entity & relationship extraction from chunks via local Gemma.

Reads chunks from ``data/processed/chunks/`` and uses the local Ollama + Gemma
7B model to extract entities and relationships from each chunk. Results are
written (one JSON per document) to ``data/processed/extractions/``.

The default limit comes from ``MAX_EXTRACT_CHUNKS`` (0 = all). Use a small
limit while developing because local LLM calls are slow; later phases will call
this code programmatically for the full corpus.

Run from the ``backend/`` directory (venv active):

    python -m scripts.extract_entities --limit 30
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
from app.llm.extraction import extract_from_text  # noqa: E402
from app.llm.ollama_client import OllamaClient, OllamaError  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHUNKS_DIR = PROJECT_ROOT / "data" / "processed" / "chunks"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "extractions"


def _load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for f in sorted(CHUNKS_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        for c in data:
            chunks.append(Chunk(**c))
    return chunks


async def run(limit: int) -> None:
    if not await _llm_ready():
        return
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    all_chunks = _load_chunks()
    if limit and limit > 0:
        chunks = all_chunks[:limit]
    else:
        chunks = all_chunks

    print(f"Extracting from {len(chunks)} chunks (out of {len(all_chunks)} total)...")

    client = OllamaClient()
    by_doc: dict[str, list] = {}
    ok = failed = 0
    t0 = time.time()
    for i, chunk in enumerate(chunks, start=1):
        try:
            entities, relationships = await extract_from_text(client, chunk.text)
            ok += 1
        except OllamaError as exc:
            print(f"  [!] Ollama error on chunk {chunk.chunk_id}: {exc}")
            failed += 1
            entities, relationships = [], []

        record = {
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
        by_doc.setdefault(chunk.document_id, []).append(record)

        if i % 5 == 0 or i == len(chunks):
            elapsed = time.time() - t0
            print(
                f"  [{i}/{len(chunks)}] ok={ok} failed={failed} "
                f"elapsed={elapsed:.0f}s"
            )

    for doc_id, records in by_doc.items():
        out = OUT_DIR / f"{doc_id}.extractions.json"
        out.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\nDone. {ok} chunks extracted, {failed} failed -> {OUT_DIR}")


async def _llm_ready() -> bool:
    client = OllamaClient()
    if not await client.health():
        print(f"[!] Ollama/model not available at {settings.ollama_base_url} "
              f"({settings.ollama_model}). Start Ollama and pull the model.")
        return False
    print(f"Ollama OK ({settings.ollama_model})")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract entities/relationships")
    parser.add_argument("--limit", type=int, default=settings.max_extract_chunks,
                        help="Max chunks to process (0 = all)")
    args = parser.parse_args()
    asyncio.run(run(args.limit))


if __name__ == "__main__":
    main()
