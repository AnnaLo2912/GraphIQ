"""Phase 6 — query the knowledge graph with a natural-language question.

Connects to the Neo4j knowledge graph and retrieves the subgraph + supporting
chunks relevant to a question.

Run from the ``backend/`` directory (venv active):

    python -m scripts.query_graph "How does GraphRAG relate to RAG?"

Optional flags:

    --hops N   expand N degrees of separation from the matched entities
               (default 1 = direct neighbours)
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.graph_retriever import retrieve_graph  # noqa: E402
from app.graph.service import build_client  # noqa: E402


async def main(question: str, hops: int) -> None:
    client = build_client()
    await client.connect()
    if not await client.verify_connectivity():
        print("[!] Could not connect to Neo4j. Check backend/.env NEO4J_* values.")
        return
    print(f"Neo4j connected ({client.uri})")

    result = await retrieve_graph(client, question, hops=hops)
    print(f"\nQuery: {question}\n")

    if result.is_empty:
        print("No entities matched. Try rewording the question, or extract more")
        print("chunks so the graph contains more of the corpus.")
        await client.close()
        return

    print(f"Matched entities ({len(result.matched_entities)}):")
    for e in result.matched_entities:
        print(f"  - {e!r}")

    print(f"\nEntity-entity edges ({len(result.edges)}):")
    for edge in result.edges:
        print(f"  ({edge.source!r}) -[{edge.relation!r}]-> ({edge.target!r})")

    if hops > 1:
        extra = [n for n in result.nodes if n not in result.matched_entities]
        print(f"\nReached via {hops}-hop expansion: {sorted(set(extra))!r}")

    print(f"\nEvidence chunks ({len(result.evidence)}):")
    for ev in result.evidence:
        print(f"  {ev.filename} p.{ev.page_number}  ({ev.chunk_id})  mentions {ev.entities!r}")

    await client.close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Query the knowledge graph")
    parser.add_argument("question", help="Natural-language question")
    parser.add_argument("--hops", type=int, default=1, help="Expansion hops")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(main(args.question, args.hops))
