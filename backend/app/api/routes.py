"""API route definitions.

The frontend only ever calls ``/api/*`` (Vite proxy → this router):

    GET  /api/health           liveness + config/Neo4j state     (Phase 0)
    GET  /api/stats            graph counts for the Dashboard    (Phase 11)
    GET  /api/documents        list corpus + pipeline state      (Phase 11)
    POST /api/documents/upload save a PDF into data/raw/         (Phase 11)
    POST /api/documents/ingest run extract + chunk (+ re-index)  (Phase 11)
    POST /api/query            answer a question (3 modes)       (Phase 11)
    GET  /api/graph            export/focus the KG for React Flow(Phase 11)
    GET  /api/evaluation/results  benchmark results              (Phase 13)

Heavy work (PDF extraction, vector indexing) runs in a worker thread so the
event loop keeps serving other requests.
"""

from __future__ import annotations

import asyncio
import logging
import time
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config.settings import settings
from ..embeddings.vector_store import VectorIndex
from ..evaluation import load_results
from ..generation import generate_answer
from ..graph.export import export_graph, focused_graph, graph_stats
from ..graph.service import build_client
from ..ingestion.chunk_store import ChunkStore
from ..ingestion.corpus import list_corpus, run_pipeline, save_upload
from ..retrieval.graph_retriever import retrieve_graph
from ..retrieval.hybrid_retriever import retrieve_hybrid
from ..retrieval.models import GraphRetrievalResult
from ..retrieval.vector_retriever import VectorHit, retrieve_vector
from .schemas import IngestRequest, QueryRequest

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
        "model": generation.model or settings.ollama_model,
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
async def api_graph(q: str | None = None, limit: int = 1500) -> dict[str, Any]:
    """Export the knowledge graph for React Flow.

    ``?q=...`` focuses the export on one question's neighbourhood; without a
    question the whole graph is returned (capped at ``limit`` nodes).
    """
    client = await _open_graph_client()
    try:
        if q and q.strip():
            return await focused_graph(client, q.strip())
        return await export_graph(client, node_limit=max(50, min(limit, 5000)))
    finally:
        await client.close()


@api_router.get("/evaluation/results")
async def api_evaluation_results() -> dict[str, Any]:
    """Stored benchmark results (Phase 13) for the Evaluation page.

    Produced by ``python -m scripts.run_evaluation``; when no run exists yet
    the payload is empty (``available: false``) so the UI can show its
    "run the benchmark" hint instead of fake numbers.
    """
    return load_results()
