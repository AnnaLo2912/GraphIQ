"""Phase 10 — hybrid query: knowledge graph + vector search in one answer.

Runs graph retrieval and vector retrieval for the question, merges the
evidence, then asks the local LLM for a grounded, cited answer.

Run from the ``backend/`` directory (venv active):

    python -m scripts.query_hybrid "How does GraphRAG relate to RAG?"

Optional flags:

    --top-k N     max evidence chunks in the merged result (default 5)
    --hops N      graph expansion hops (default 1)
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
from app.retrieval.hybrid_retriever import retrieve_hybrid  # noqa: E402


async def main(question: str, hops: int, top_k: int) -> None:
    client = build_client()
    await client.connect()
    if not await client.verify_connectivity():
        print("[!] Could not connect to Neo4j. Check backend/.env NEO4J_* values.")
        return
    print(f"Neo4j connected ({client.uri})")

    result = await retrieve_hybrid(question, client=client, hops=hops, top_k=top_k)
    await client.close()

    print(f"\nQuery: {question}\n")
    print(f"Matched entities ({len(result.matched_entities)}): "
          f"{result.matched_entities!r}")
    print(f"Relationships: {len(result.edges)}")
    print(f"Evidence chunks: {len(result.evidence)} "
          f"({result.vector_only_count} from vector search only)")

    if result.is_empty:
        print("\nNothing retrieved — build the graph/index first.")
        return

    # Hub entities contribute hundreds of edges; cap them for the prompt.
    graph_for_gen = result.as_graph_result().limit(
        top_k=top_k, max_edges=settings.max_graph_edges
    )
    gen = await generate_answer(graph_for_gen)
    print("\n" + "=" * 72)
    print("ANSWER")
    print("=" * 72)
    print(gen.answer)
    if gen.error:
        print(f"\n[!] {gen.error}")
    else:
        print(f"\n(model: {gen.model or 'unknown'}, {gen.latency_ms:.0f} ms)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Hybrid (graph + vector) query")
    parser.add_argument("question", help="Natural-language question")
    parser.add_argument("--hops", type=int, default=1, help="Graph expansion hops")
    parser.add_argument("--top-k", type=int, default=5, help="Max evidence chunks")
    args = parser.parse_args()
    asyncio.run(main(args.question, args.hops, args.top_k))
