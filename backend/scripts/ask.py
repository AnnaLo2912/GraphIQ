"""Phase 7 — ask a question: graph retrieval + grounded generation.

Connects to Neo4j, retrieves the relevant subgraph + evidence chunks, then asks
the local Ollama model for a grounded, cited answer.

Run from the ``backend/`` directory (venv active):

    python -m scripts.ask "How does GraphRAG relate to RAG?"

Optional flags:

    --hops N        expansion hops from the matched entities (default 1)
    --top-k N       max evidence chunks given to the model (default 5)
    --show-edges    print the retrieved entity-entity relationships
    --show-evidence print the retrieved evidence chunks
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings  # noqa: E402
from app.generation import generate_answer  # noqa: E402
from app.graph.service import build_client  # noqa: E402
from app.retrieval.graph_retriever import retrieve_graph  # noqa: E402


async def main(question: str, hops: int, top_k: int, show_edges: bool,
               show_evidence: bool) -> None:
    client = build_client()
    await client.connect()
    if not await client.verify_connectivity():
        print("[!] Could not connect to Neo4j. Check backend/.env NEO4J_* values.")
        return
    print(f"Neo4j connected ({client.uri})")

    retrieval = await retrieve_graph(client, question, hops=hops)
    await client.close()
    # Keep the prompt bounded: top_k passages, at most max_graph_edges edges.
    retrieval = retrieval.limit(top_k=top_k, max_edges=settings.max_graph_edges)

    print(f"\nQuery: {question}\n")
    if retrieval.is_empty:
        print("No entities matched — nothing to generate from.")
        return

    print(f"Matched entities ({len(retrieval.matched_entities)}): "
          f"{retrieval.matched_entities!r}")

    if show_edges:
        print(f"\nEntity-entity edges ({len(retrieval.edges)}):")
        for edge in retrieval.edges:
            print(f"  ({edge.source!r}) -[{edge.relation!r}]-> ({edge.target!r})")

    if show_evidence:
        print(f"\nEvidence chunks ({len(retrieval.evidence)}):")
        for ev in retrieval.evidence:
            print(f"  {ev.filename} p.{ev.page_number}  ({ev.chunk_id})")

    result = await generate_answer(retrieval)

    print("\n" + "=" * 72)
    print("ANSWER")
    print("=" * 72)
    print(result.answer)
    if result.error:
        print(f"\n[!] {result.error}")
    else:
        print(f"\n(model: {result.model or 'unknown'}, "
              f"{result.latency_ms:.0f} ms)")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ask a grounded question")
    parser.add_argument("question", help="Natural-language question")
    parser.add_argument("--hops", type=int, default=1, help="Expansion hops")
    parser.add_argument("--top-k", type=int, default=settings.default_top_k,
                        help="Max evidence chunks passed to the model")
    parser.add_argument("--show-edges", action="store_true",
                        help="Print retrieved relationships")
    parser.add_argument("--show-evidence", action="store_true",
                        help="Print retrieved evidence chunks")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    asyncio.run(main(args.question, args.hops, args.top_k, args.show_edges,
                     args.show_evidence))
