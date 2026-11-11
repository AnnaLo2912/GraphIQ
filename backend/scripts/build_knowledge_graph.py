"""Phase 5 — build the knowledge graph in Neo4j from extraction output.

Reads the Phase 4 extraction JSON files from ``data/processed/extractions/`` and
writes each chunk's document, chunk, entities, and relationships into the Neo4j
knowledge graph (AuraDB). The build is idempotent (MERGE-based), so re-running it
is safe.

Run from the ``backend/`` directory (venv active):

    python -m scripts.build_knowledge_graph

Optional flags:

    --limit N     only process the first N extraction records
    --clear       delete the extracted Document/Chunk/Entity graph first
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.graph import graph_schema as schema  # noqa: E402
from app.graph.graph_builder import (  # noqa: E402
    count_entities,
    dump_entity_graph,
    relation_types,
    write_extractions,
)
from app.graph.service import build_client  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXTRACTIONS_DIR = PROJECT_ROOT / "data" / "processed" / "extractions"


def _load_extraction_records(limit: int) -> list[dict]:
    records: list[dict] = []
    for f in sorted(EXTRACTIONS_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(data, list):
            records.extend(data)
        else:
            records.append(data)
    if limit and limit > 0:
        records = records[:limit]
    return records


async def _clear_graph(client) -> None:
    await client.run_write(
        f"MATCH (n:{schema.DOCUMENT}) DETACH DELETE n",
        {},
    )
    # Chunks and entities attached to documents are removed by DETACH; orphaned
    # nodes are removed explicitly for a clean slate.
    await client.run_write(
        f"MATCH (n:{schema.CHUNK}) DETACH DELETE n",
        {},
    )
    await client.run_write(
        f"MATCH (n:{schema.ENTITY}) DETACH DELETE n",
        {},
    )


async def main(limit: int, clear: bool) -> None:
    client = build_client()
    await client.connect()
    if not await client.verify_connectivity():
        print("[!] Could not connect to Neo4j. Check backend/.env NEO4J_* values.")
        return
    print(f"Neo4j connected ({client.uri})")

    if clear:
        print("Clearing existing extracted graph...")
        await _clear_graph(client)

    records = _load_extraction_records(limit)
    print(f"Writing {len(records)} extraction records to graph...")

    stats = await write_extractions(client, records)
    print(
        f"Done: {stats['chunks']} chunks, {stats['relationships']} relationships "
        f"written."
    )

    entities = await count_entities(client)
    types = await relation_types(client)
    print(f"Distinct entities in graph: {entities}")
    print(f"Relationship types: {sorted(types)}")

    triples = await dump_entity_graph(client)
    print(f"Entity-entity triples in graph: {len(triples)}")
    for t in triples[:10]:
        # repr() keeps non-ASCII (math symbols) safe on Windows cp1252 consoles.
        print(f"  ({t['source']!r}) -[{t['relation']!r}]-> ({t['target']!r})")

    await client.close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Neo4j knowledge graph")
    parser.add_argument("--limit", type=int, default=0, help="Max records (0 = all)")
    parser.add_argument(
        "--clear", action="store_true", help="Clear the extracted graph first"
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(main(args.limit, args.clear))
