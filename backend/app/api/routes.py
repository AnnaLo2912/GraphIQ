"""API route definitions.

The frontend only ever calls ``/api/*`` (Vite proxy → this router):

    GET  /api/health           liveness + config/Neo4j state     (Phase 0)
    GET  /api/stats            graph counts for the Dashboard    (Phase 11)
    GET  /api/documents        list corpus + pipeline state      (Phase 11)
    POST /api/documents/upload save a PDF into data/raw/         (Phase 11)
    POST /api/documents/ingest run extract + chunk (+ re-index)  (Phase 11)
    POST /api/query            answer a question (3 modes)       (Phase 11)
    GET  /api/graph            export/focus the KG for React Flow(Phase 11)
    GET  /api/evaluation/results  stored benchmark results       (Phase 13)
    GET  /api/evaluation/questions gold question set for the page (Phase 14)
    POST /api/evaluation/run   start a benchmark run (subset)    (Phase 14)
    GET  /api/evaluation/status live progress of the current run (Phase 14)

Heavy work (PDF extraction, vector indexing) runs in a worker thread so the
event loop keeps serving other requests.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config.settings import settings
from ..embeddings.vector_store import VectorIndex
from ..evaluation import load_results, run_benchmark
from ..evaluation.questions import get_questions
from ..generation import generate_answer
from ..graph.export import export_graph, focused_graph, graph_stats, sample_graph
from ..graph.service import build_client
from ..ingestion.chunk_store import ChunkStore
from ..ingestion.corpus import list_corpus, run_pipeline, save_upload
from ..llm import get_llm, llm_provider_name
from ..retrieval.graph_retriever import retrieve_graph
from ..retrieval.hybrid_retriever import retrieve_hybrid
from ..retrieval.models import ChunkEvidence, GraphRetrievalResult
from ..retrieval.vector_retriever import VectorHit, retrieve_vector
from .schemas import EvaluationRunRequest, IngestRequest, QueryRequest

logger = logging.getLogger("graphiq.api")

API_VERSION = "0.1.0"
GRAPH_MODES = ("graph", "hybrid")

api_router = APIRouter()


# --- shared state (loaded once, reused across requests) ---------------------


@lru_cache(maxsize=1)
def get_chunk_store() -> ChunkStore:
    """Process-wide chunk store (reading 500+ JSON files per request would be
    wasteful)."""
    return ChunkStore().load()


@lru_cache(maxsize=1)
def get_vector_index() -> VectorIndex:
    """Process-wide Chroma index handle."""
    return VectorIndex()


# --- benchmark run state (Phase 14) -----------------------------------------
#
# One run at a time: POST /evaluation/run spawns a background task that
# updates _EVAL_RUN via the runner's progress callback; GET /evaluation/status
# is polled by the frontend while it runs.

_EVAL_RUN: dict[str, Any] = {
    "state": "idle",  # idle | running | done | error
    "running": False,
    "started_at": None,
    "finished_at": None,
    "done": 0,
    "total": 0,
    "current_mode": None,
    "current_question": None,
    "modes": [],
    "question_ids": [],
    "top_k": None,
    "generate": None,
    "error": None,
}
_EVAL_TASK: asyncio.Task | None = None


# --- helpers ----------------------------------------------------------------


async def health_payload() -> dict[str, Any]:
    """Liveness payload shared by ``/health`` and ``/api/health``.

    Also performs a lightweight live Neo4j connectivity check so the Dashboard
    can surface whether the knowledge graph is reachable.
    """
    neo4j_client = build_client()
    neo4j_connected = False
    if settings.neo4j_uri:
        await neo4j_client.connect()
        neo4j_connected = await neo4j_client.verify_connectivity()
        await neo4j_client.close()

    return {
        "status": "ok",
        "app": "GraphIQ",
        "version": API_VERSION,
        "llm_provider": llm_provider_name(),
        "llm_model": get_llm().model,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": settings.ollama_model,
        "neo4j_configured": bool(settings.neo4j_password),
        "neo4j_uri": settings.neo4j_uri,
        "neo4j_connected": neo4j_connected,
        "embedding_model": settings.embedding_model,
    }


async def _open_graph_client():
    """Open a Neo4j client and verify it, or raise a 503 for the caller."""
    client = build_client()
    await client.connect()
    if not await client.verify_connectivity():
        await client.close()
        raise HTTPException(
            status_code=503,
            detail="Neo4j is unreachable. Check NEO4J_* values in backend/.env.",
        )
    return client


def _evidence_payload(
    retrieval: GraphRetrievalResult, vector_hits: list[VectorHit]
) -> tuple[list[dict], list[dict]]:
    """Build ``evidence`` (with chunk text) and ``sources`` (with scores)."""
    store = get_chunk_store()
    hit_text = {h.chunk_id: h.text for h in vector_hits}
    hit_score = {h.chunk_id: h.score for h in vector_hits}

    evidence: list[dict] = []
    sources: list[dict] = []
    for ev in retrieval.evidence:
        lookup = store.resolve(ev.chunk_id)
        text = lookup.text if lookup else hit_text.get(ev.chunk_id, "")
        filename = ev.filename or (lookup.filename if lookup else "")
        page = ev.page_number or (lookup.page_number if lookup else 0)
        evidence.append({
            "chunk_id": ev.chunk_id,
            "filename": filename,
            "page_number": page,
            "text": text,
            "entities": ev.entities,
        })
        sources.append({
            "chunk_id": ev.chunk_id,
            "filename": filename,
            "page_number": page,
            "score": hit_score.get(ev.chunk_id),
        })
    return evidence, sources


# --- routes -----------------------------------------------------------------


@api_router.get("/health")
async def api_health() -> dict[str, Any]:
    """Health check under the canonical /api prefix (used by the frontend)."""
    return await health_payload()


@api_router.get("/stats")
async def api_stats() -> dict[str, Any]:
    """Aggregate graph counts for the Dashboard stat cards."""
    try:
        client = await _open_graph_client()
    except HTTPException:
        # The Dashboard degrades gracefully: zeros + unreachable flag.
        return {
            "documents": 0, "chunks": 0, "entities": 0, "relationships": 0,
            "entity_relationships": 0, "labels": {}, "neo4j_connected": False,
        }
    try:
        stats = await graph_stats(client)
    finally:
        await client.close()
    stats["neo4j_connected"] = True
    return stats


@api_router.get("/documents")
async def api_documents() -> dict[str, Any]:
    """List every paper in the corpus with its pipeline state."""
    docs = await asyncio.to_thread(list_corpus)
    return {"documents": [d.as_dict() for d in docs], "count": len(docs)}


@api_router.post("/documents/upload")
async def api_upload(file: UploadFile = File(...)) -> dict[str, Any]:
    """Save an uploaded PDF into ``data/raw/`` (extraction happens on ingest)."""
    if file.filename and not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    content = await file.read()
    try:
        doc = await asyncio.to_thread(save_upload, file.filename or "upload.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**doc.as_dict(), "status": "uploaded"}


@api_router.post("/documents/ingest")
async def api_ingest(payload: IngestRequest | None = None) -> dict[str, Any]:
    """Run the ingestion pipeline: extract text, chunk, and re-index vectors."""
    options = payload or IngestRequest()
    result = await asyncio.to_thread(run_pipeline, index_vectors=options.index_vectors)
    return result


def _is_corpus_wide_summary(q: str) -> bool:
    """Check if question asks for an overview or summary of all/every paper in the corpus."""
    patterns = [
        r"\bevery\s+(?:research\s+)?paper\b",
        r"\beach\s+(?:research\s+)?paper\b",
        r"\ball\s+(?:the\s+)?(?:research\s+)?papers\b",
        r"\bwhat\s+all\s+each\s+paper\b",
        r"\bsummarize\s+(?:all|the|every)\s+paper",
        r"\boverview\s+of\s+(?:all|each|every)\s+paper",
        r"\bexplain\s+what\s+(?:all\s+)?each\s+paper\b",
        r"\bexplain\s+the\s+work\s+done\s+in\s+every\b",
    ]
    import re
    return any(re.search(p, q.lower()) for p in patterns)


def _corpus_overview_evidence() -> tuple[list[ChunkEvidence], list[VectorHit]]:
    """Pull opening abstract/introduction chunks from every ingested paper in the corpus."""
    docs = list_corpus()
    store = get_chunk_store()
    evidence: list[ChunkEvidence] = []
    vector_hits: list[VectorHit] = []

    for d in docs:
        c = store.resolve(f"{d.document_id}-00001") or store.resolve(f"{d.document_id}-00000")
        if c:
            evidence.append(
                ChunkEvidence(
                    chunk_id=c.chunk_id,
                    page_number=c.page_number,
                    filename=d.filename,
                    entities=[],
                )
            )
            vector_hits.append(
                VectorHit(
                    chunk_id=c.chunk_id,
                    score=1.0,
                    text=c.text,
                    page_number=c.page_number,
                    filename=d.filename,
                )
            )
    return evidence, vector_hits


@api_router.post("/query")
async def api_query(payload: QueryRequest) -> dict[str, Any]:
    """Answer a question with the selected retrieval mode (grounded + cited)."""
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question must not be empty")
    mode = payload.mode
    top_k = payload.top_k
    hops = payload.hops

    client = None
    retrieval = GraphRetrievalResult(query=question)
    vector_hits: list[VectorHit] = []

    started = time.perf_counter()
    if _is_corpus_wide_summary(question):
        # Special handling: user is asking for an overview of all papers in the corpus.
        # Fetch the opening abstract/introduction chunk of every ingested paper.
        ov_evidence, ov_hits = _corpus_overview_evidence()
        retrieval = GraphRetrievalResult(query=question, evidence=ov_evidence)
        vector_hits = ov_hits
    else:
        try:
            if mode == "vector":
                result = retrieve_vector(question, index=get_vector_index(), top_k=top_k)
                vector_hits = result.hits
                retrieval = result.as_graph_result()
            else:
                client = await _open_graph_client()
                if mode == "graph":
                    retrieval = await retrieve_graph(client, question, hops=hops)
                else:  # hybrid
                    hybrid = await retrieve_hybrid(
                        question, client=client, hops=hops, top_k=top_k
                    )
                    # Keep vector hits (for scores/text) alongside the merged result.
                    vector_hits = hybrid.vector.hits
                    retrieval = hybrid.as_graph_result()
        finally:
            if client is not None:
                await client.close()
    retrieval_ms = (time.perf_counter() - started) * 1000.0

    # Cap what goes to the model + the UI: top_k evidence chunks and at most
    # max_graph_edges relationships (hub entities have hundreds of edges).
    full_edge_count = len(retrieval.edges)
    retrieval = retrieval.limit(top_k=top_k, max_edges=settings.max_graph_edges)

    generation = await generate_answer(retrieval, chunk_store=get_chunk_store())

    evidence, sources = _evidence_payload(retrieval, vector_hits)
    entity_nodes = sorted(set(retrieval.nodes) | set(retrieval.matched_entities))

    stats: dict[str, Any] = {
        "mode": mode,
        "top_k": top_k,
        "chunks": len(evidence),
        "entities": len(entity_nodes),
        "edges": len(retrieval.edges),
        "edges_retrieved": full_edge_count,
        "matched_entities": len(retrieval.matched_entities),
        "model": generation.model or get_llm().model,
        "llm_provider": llm_provider_name(),
        "retrieval_ms": round(retrieval_ms, 1),
        "generation_ms": round(generation.latency_ms, 1),
        "total_ms": round(retrieval_ms + generation.latency_ms, 1),
    }
    if mode != "vector":
        stats["hops"] = hops

    return {
        "question": question,
        "answer": generation.answer,
        "sources": sources,
        "evidence": evidence,
        "graph": {
            "entities": [{"name": n} for n in entity_nodes],
            "nodes": entity_nodes,
            "edges": [
                {"source": e.source, "relation": e.relation, "target": e.target}
                for e in retrieval.edges
            ],
            "matched_entities": retrieval.matched_entities,
        },
        "stats": stats,
        "grounded": generation.grounded,
        "error": generation.error,
    }


@api_router.get("/graph")
async def api_graph(
    q: str | None = None,
    limit: int = 25,
    sample: bool = True,
) -> dict[str, Any]:
    """Export the knowledge graph for visualization.

    - ``?q=...`` focuses the export on one question's neighbourhood (subgraph).
    - If ``sample=true`` (default) and no ``q`` is passed, returns a clean 25-relation
      connected subgraph like Neo4j's `RETURN p LIMIT 25`.
    - If ``sample=false``, exports up to ``limit`` nodes across the whole database.
    """
    client = await _open_graph_client()
    try:
        if q and q.strip():
            return await focused_graph(client, q.strip())
        if sample:
            return await sample_graph(client, limit=max(10, min(limit, 100)))
        return await export_graph(client, node_limit=max(50, min(limit, 5000)))
    finally:
        await client.close()


@api_router.get("/evaluation/results")
async def api_evaluation_results() -> dict[str, Any]:
    """Stored benchmark results (Phase 13) for the Evaluation page.

    Produced by ``python -m scripts.run_evaluation`` or ``POST
    /api/evaluation/run``; when no run exists yet the payload is empty
    (``available: false``) so the UI can show its "run the benchmark" hint
    instead of fake numbers.
    """
    return load_results()


@api_router.get("/evaluation/questions")
async def api_evaluation_questions() -> dict[str, Any]:
    """The gold question set the Benchmark page lets you select from."""
    questions = get_questions()
    return {
        "count": len(questions),
        "questions": [
            {
                "id": q.id,
                "question": q.question,
                "gold_entities": q.gold_entities,
                "gold_terms": q.gold_terms,
            }
            for q in questions
        ],
    }


async def _execute_benchmark_run(payload: EvaluationRunRequest, questions, modes) -> None:
    """Background task: run the benchmark, then publish done/error state."""

    def progress(info: dict[str, Any]) -> None:
        _EVAL_RUN.update(info)

    try:
        # index/store are built lazily inside the runner (keeps this module's
        # import surface — and tests — free of Chroma/Neo4j handles).
        await run_benchmark(
            modes=modes,
            top_k=payload.top_k,
            generate=payload.generate,
            questions=questions,
            progress=progress,
        )
        _EVAL_RUN.update(state="done", current_mode=None, current_question=None)
        logger.info("Benchmark run finished: %s", modes)
    except Exception as exc:  # noqa: BLE001 — surfaced to the UI as run.error
        logger.exception("Benchmark run failed")
        _EVAL_RUN.update(state="error", error=str(exc),
                         current_mode=None, current_question=None)
    finally:
        _EVAL_RUN["running"] = False
        _EVAL_RUN["finished_at"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )


@api_router.post("/evaluation/run")
async def api_evaluation_run(payload: EvaluationRunRequest) -> dict[str, Any]:
    """Start a benchmark run over the selected modes × questions.

    Runs as a background task so the request returns immediately; the page
    polls ``GET /api/evaluation/status`` for progress. Only one run may be in
    flight (409 otherwise). Results are persisted to the standard results
    file and replace the previous run.
    """
    global _EVAL_TASK

    if _EVAL_TASK is not None and not _EVAL_TASK.done():
        raise HTTPException(
            status_code=409, detail="A benchmark run is already in progress."
        )

    # Preserve order, drop duplicates (list[str] allows them).
    modes = list(dict.fromkeys(payload.modes))
    if not modes:
        raise HTTPException(status_code=400, detail="Select at least one mode.")

    by_id = {q.id: q for q in get_questions()}
    if payload.question_ids is None:
        selected_ids = list(by_id)
    else:
        selected_ids = list(dict.fromkeys(payload.question_ids))
        unknown = [qid for qid in selected_ids if qid not in by_id]
        if unknown:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown question ids: {', '.join(unknown)}",
            )
    if not selected_ids:
        raise HTTPException(status_code=400, detail="Select at least one question.")
    questions = [by_id[qid] for qid in selected_ids]

    _EVAL_RUN.update({
        "state": "running",
        "running": True,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "finished_at": None,
        "done": 0,
        "total": len(modes) * len(questions),
        "current_mode": None,
        "current_question": None,
        "modes": modes,
        "question_ids": selected_ids,
        "top_k": payload.top_k,
        "generate": payload.generate,
        "error": None,
    })
    _EVAL_TASK = asyncio.create_task(
        _execute_benchmark_run(payload, questions, modes)
    )
    return dict(_EVAL_RUN)


@api_router.get("/evaluation/status")
async def api_evaluation_status() -> dict[str, Any]:
    """Live progress of the current (or last) benchmark run."""
    return dict(_EVAL_RUN)
