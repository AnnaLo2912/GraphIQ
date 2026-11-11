"""Phase 9 — query the vector index with a natural-language question.

Embeds the question and returns the most similar corpus chunks (traditional
RAG retrieval, no knowledge graph).

Run from the ``backend/`` directory (venv active):

    python -m scripts.query_vector "How does GraphRAG relate to RAG?"

Optional flags:

    --top-k N   number of chunks to return (default 5)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings  # noqa: E402
from app.retrieval.vector_retriever import retrieve_vector  # noqa: E402


def main(question: str, top_k: int) -> None:
    result = retrieve_vector(question, top_k=top_k)
    print(f"\nQuery: {question}\n")
    if result.is_empty:
        print("[!] No hits. Build the index first: python -m scripts.build_vector_index")
        return

    print(f"Top {len(result.hits)} chunks:")
    for rank, hit in enumerate(result.hits, start=1):
        print(f"  {rank}. {hit.chunk_id}  score={hit.score:.3f}  "
              f"{hit.filename} p.{hit.page_number}")
        preview = hit.text[:160].replace("\n", " ")
        print(f"     {preview!r}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query the vector index")
    parser.add_argument("question", help="Natural-language question")
    parser.add_argument("--top-k", type=int, default=settings.default_top_k,
                        help="Number of chunks to return")
    args = parser.parse_args()
    main(args.question, args.top_k)
