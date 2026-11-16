"""Benchmark runner (Phase 13): retrieve + score every mode on the gold set.

For each mode (vector / graph / hybrid) and each gold question we:

1. run the mode's retrieval with the same ``top_k``,
2. score Hit@k / recall against the gold items,
3. (optionally) generate a grounded answer and score faithfulness,
4. record end-to-end latency,

then persist per-question rows and per-mode aggregates to
``data/processed/evaluation/results.json``, which ``GET /api/evaluation/results``
serves to the Evaluation page.

Everything the runner calls is injectable (client, index, store, LLM) so tests
exercise the full scoring path without Neo4j, Chroma, or Ollama.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from ..retrieval.models import GraphRetrievalResult
from .metrics import aggregate, faithfulness, score_ranking, score_retrieval
from .questions import GoldQuestion, get_questions

logger = logging.getLogger("graphiq.evaluation")

# <repo root>/data/processed/evaluation/results.json
DEFAULT_RESULTS_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "processed"
    / "evaluation"
    / "results.json"
)

MODES = ("vector", "graph", "hybrid")


# --- persistence ------------------------------------------------------------


def save_results(payload: dict[str, Any], path: Path | None = None) -> Path:
    """Write the benchmark payload to disk (creates parent dirs)."""
    out = Path(path) if path is not None else DEFAULT_RESULTS_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Evaluation results written to %s", out)
    return out


def load_results(path: Path | None = None) -> dict[str, Any]:
    """Read the stored benchmark payload, or an empty result set if absent."""
    src = Path(path) if path is not None else DEFAULT_RESULTS_PATH
    if not src.exists():
        return {
            "runs": [],
            "per_question": [],
            "generated_at": None,
            "top_k": None,
            "n_questions": 0,
            "available": False,
        }
    try:
        payload = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read evaluation results: %s", exc)
        return {
            "runs": [],
            "per_question": [],
            "generated_at": None,
            "top_k": None,
            "n_questions": 0,
            "available": False,
        }
    payload.setdefault("runs", [])
    payload.setdefault("available", True)
    return payload


# --- helpers ----------------------------------------------------------------


def _context_texts(
    retrieval: GraphRetrievalResult,
    store,
    vector_texts: dict[str, str] | None = None,
) -> list[str]:
    """Resolve evidence chunks to text (chunk store first, vector hit text as
    fallback for chunks not present on disk)."""
    texts: list[str] = []
    for ev in retrieval.evidence:
        text = ""
        if store is not None:
            lookup = store.resolve(ev.chunk_id)
            if lookup is not None:
                text = lookup.text
        if not text and vector_texts:
            text = vector_texts.get(ev.chunk_id, "")
        if text:
            texts.append(text)
    return texts


def _gold_retrieved(
    mode: str,
    question: GoldQuestion,
    retrieval: GraphRetrievalResult,
    vector_hits,
) -> tuple[list[str], list[str]]:
    """Return ``(gold_items, retrieved_items)`` scored for this mode.

    Graph/hybrid score against matched entity names; vector scores against the
    text of its top-k chunks. Hybrid scores *both* sets (union), so a question
    is credited when either half of the pipeline surfaced the gold item.
    """
    if mode == "vector":
        gold = list(question.gold_terms) or list(question.gold_entities)
        retrieved = [h.text for h in vector_hits]
        return gold, retrieved

    gold = list(question.gold_entities) or list(question.gold_terms)
    retrieved = list(retrieval.matched_entities)
    if mode == "hybrid":
        # union: entities from the graph half + text from the vector half
        retrieved = [*retrieved, *(h.text for h in vector_hits)]
    return gold, retrieved


# --- runner -----------------------------------------------------------------


async def run_benchmark(
    *,
    modes: Sequence[str] = MODES,
    top_k: int = 5,
    generate: bool = True,
    questions: Sequence[GoldQuestion] | None = None,
    client=None,
    index=None,
    store=None,
    llm=None,
    path: Path | None = None,
    close_client: bool = True,
    progress=None,
) -> dict[str, Any]:
    """Run the benchmark and persist the results. Returns the payload.

    ``client`` (Neo4j), ``index`` (Chroma), ``store`` (chunks) and ``llm``
    default to the real implementations; tests pass fakes. The client is opened
    lazily (only graph/hybrid modes need it) and closed afterwards when
    ``close_client`` is True.

    ``progress`` is an optional ``callable(dict)`` invoked after every
    question with ``{done, total, current_mode, current_question}`` so the
    API can stream live status to the Benchmark page.
    """
    from ..generation import generate_answer
    from ..retrieval.graph_retriever import retrieve_graph
    from ..retrieval.hybrid_retriever import retrieve_hybrid
    from ..retrieval.vector_retriever import retrieve_vector

    questions = list(questions) if questions is not None else get_questions()
    modes = [m for m in modes if m in MODES]
    if not modes:
        raise ValueError(f"Nothing to run: modes must be one of {MODES}")

    needs_graph = any(m in ("graph", "hybrid") for m in modes)
    if needs_graph and client is None:
        from ..graph.service import build_client

        client = build_client()
        await client.connect()
        if not await client.verify_connectivity():
            if close_client:
                await client.close()
            raise RuntimeError(
                "Neo4j is unreachable — cannot benchmark graph/hybrid modes."
            )

    # Lazily construct the real index only if a mode needs it.
    if index is None and any(m in ("vector", "hybrid") for m in modes):
        from ..embeddings.vector_store import VectorIndex

        index = VectorIndex()
    if store is None:
        from ..ingestion.chunk_store import ChunkStore

        store = ChunkStore().load()

    per_question: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    total = len(modes) * len(questions)
    done = 0

    try:
        for mode in modes:
            rows: list[dict[str, Any]] = []
            for q in questions:
                started = time.perf_counter()
                vector_hits: list = []
                retrieval = GraphRetrievalResult(query=q.question)

                if mode == "vector":
                    vres = retrieve_vector(q.question, index=index, top_k=top_k)
                    vector_hits = vres.hits
                    retrieval = vres.as_graph_result()
                elif mode == "graph":
                    retrieval = await retrieve_graph(client, q.question, hops=1)
                    retrieval = retrieval.limit(top_k=top_k, max_edges=100)
                else:  # hybrid
                    hres = await retrieve_hybrid(
                        q.question, client=client, index=index, top_k=top_k
                    )
                    vector_hits = hres.vector.hits
                    retrieval = hres.as_graph_result().limit(top_k=top_k, max_edges=100)
                retrieval_ms = (time.perf_counter() - started) * 1000.0

                gold, retrieved = _gold_retrieved(mode, q, retrieval, vector_hits)
                # Every mode is scored on its top-k items only: vector already
                # returns k hits, but graph/hybrid can surface more matched
                # entities — without the cap their recall would be inflated
                # relative to vector.
                retrieved = retrieved[:top_k]
                hit, recall = score_retrieval(gold, retrieved)
                precision, mrr = score_ranking(gold, retrieved, k=top_k)

                vector_texts = {h.chunk_id: h.text for h in vector_hits}
                context = _context_texts(retrieval, store, vector_texts)

                answer = None
                faith = None
                generation_ms = 0.0
                if generate:
                    gen_started = time.perf_counter()
                    gen = await generate_answer(retrieval, llm=llm, chunk_store=store)
                    generation_ms = (time.perf_counter() - gen_started) * 1000.0
                    answer = gen.answer
                    faith = faithfulness(answer, context)

                row = {
                    "mode": mode,
                    "question_id": q.id,
                    "question": q.question,
                    "hit": hit,
                    "recall": recall,
                    "precision": precision,
                    "mrr": mrr,
                    "faithfulness": faith,
                    "retrieval_ms": round(retrieval_ms, 1),
                    "generation_ms": round(generation_ms, 1),
                    "latency_ms": round(retrieval_ms + generation_ms, 1),
                    "n_gold": len(gold),
                    "retrieved": len(retrieved),
                    "answer": answer,
                }
                rows.append(row)
                per_question.append(row)
                logger.info(
                    "[%s] %s hit=%.0f recall=%.2f precision=%.2f mrr=%.2f faith=%s",
                    mode, q.id, hit, recall, precision, mrr,
                    "n/a" if faith is None else f"{faith:.2f}",
                )

                done += 1
                if progress is not None:
                    progress({
                        "done": done,
                        "total": total,
                        "current_mode": mode,
                        "current_question": q.question,
                    })

            summary = {"mode": mode, **aggregate(rows)}
            runs.append(summary)
    finally:
        if client is not None and close_client:
            await client.close()

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "top_k": top_k,
        "generate": generate,
        "modes": list(modes),
        "n_questions": len(questions),
        "runs": runs,
        "per_question": per_question,
        "available": True,
    }
    save_results(payload, path)
    return payload
