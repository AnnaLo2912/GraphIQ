"""Tests for the Phase 11 FastAPI routes.

All external services (Neo4j, Ollama, Chroma, the filesystem) are replaced
with fakes, so the suite runs offline in milliseconds.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.api.schemas import IngestRequest, QueryRequest
from app.embeddings.vector_store import VectorHit
from app.generation.generator import GenerationResult
from app.ingestion.chunk_store import ChunkLookup
from app.ingestion.corpus import CorpusDocument
from app.retrieval.hybrid_retriever import HybridRetrievalResult
from app.retrieval.models import ChunkEvidence, GraphRetrievalResult, GraphTriple
from app.retrieval.vector_retriever import VectorRetrievalResult

from app.main import app


# --- fakes ------------------------------------------------------------------


class FakeNeo4j:
    """Async client double (connect/verify/close/query)."""

    def __init__(self, reachable: bool = True):
        self.reachable = reachable
        self.closed = False

    async def connect(self):
        return None

    async def verify_connectivity(self):
        return self.reachable

    async def close(self):
        self.closed = True

    async def run_query(self, query, params=None):
        return []


class FakeChunkStore:
    def load(self):
        return self

    def resolve(self, chunk_id):
        if chunk_id.startswith("g"):
            return ChunkLookup(chunk_id=chunk_id, text=f"Text of {chunk_id}.",
                               page_number=1, filename="paper.pdf")
        return None


def graph_retrieval() -> GraphRetrievalResult:
    return GraphRetrievalResult(
        query="How does GraphRAG relate to RAG?",
        matched_entities=["GraphRAG", "RAG"],
        nodes=["GraphRAG", "RAG"],
        edges=[GraphTriple("GraphRAG", "EXTENDS", "RAG")],
        evidence=[
            ChunkEvidence(chunk_id="g1", page_number=1, filename="graphrag.pdf",
                          entities=["GraphRAG"]),
            ChunkEvidence(chunk_id="g2", page_number=4, filename="rag.pdf",
                          entities=["RAG"]),
        ],
    )


def vector_result() -> VectorRetrievalResult:
    return VectorRetrievalResult(
        query="How does GraphRAG relate to RAG?",
        hits=[
            VectorHit(chunk_id="v1", score=0.91, text="Vector text.",
                      filename="hybrid.pdf", page_number=3),
        ],
    )


def generation() -> GenerationResult:
    return GenerationResult(
        question="How does GraphRAG relate to RAG?",
        answer="GraphRAG extends RAG with a knowledge graph. [Chunk g1]",
        matched_entities=["GraphRAG", "RAG"],
        nodes=["GraphRAG", "RAG"],
        edges=[GraphTriple("GraphRAG", "EXTENDS", "RAG")],
        evidence=graph_retrieval().evidence,
        model="fake-model",
        latency_ms=12.5,
        grounded=True,
    )


@pytest.fixture
def api(monkeypatch):
    """TestClient with every external dependency faked."""
    monkeypatch.setattr(routes, "build_client", lambda **kw: FakeNeo4j())
    monkeypatch.setattr(routes, "retrieve_graph", returns(graph_retrieval()))
    monkeypatch.setattr(routes, "retrieve_hybrid", returns(hybrid_result()))
    monkeypatch.setattr(routes, "retrieve_vector", lambda *a, **k: vector_result())
    monkeypatch.setattr(routes, "generate_answer", returns(generation()))
    monkeypatch.setattr(routes, "get_chunk_store", lambda: FakeChunkStore())
    monkeypatch.setattr(routes, "get_vector_index", lambda: object())
    monkeypatch.setattr(routes, "graph_stats", returns({
        "documents": 3, "chunks": 566, "entities": 3952,
        "relationships": 4126, "entity_relationships": 3451,
        "labels": {"Document": 3, "Chunk": 566, "Entity": 3952},
    }))
    monkeypatch.setattr(routes, "export_graph", returns({
        "nodes": [{"id": "n1", "label": "GraphRAG", "type": "Entity"}],
        "edges": [{"source": "n1", "target": "n2", "relation": "EXTENDS"}],
        "node_count": 1, "edge_count": 1,
        "truncated": False, "focused": False,
    }))
    monkeypatch.setattr(routes, "sample_graph", returns({
        "nodes": [{"id": "n1", "label": "GraphRAG", "type": "Entity"}],
        "edges": [{"source": "n1", "target": "n2", "relation": "EXTENDS"}],
        "node_count": 1, "edge_count": 1,
        "focused": False, "sample": True,
    }))
    monkeypatch.setattr(routes, "focused_graph", returns({
        "nodes": [{"id": "n1", "label": "GraphRAG", "type": "Entity"}],
        "edges": [], "node_count": 1, "edge_count": 0,
        "truncated": False, "focused": True,
        "matched_entities": ["GraphRAG"],
    }))
    monkeypatch.setattr(routes, "list_corpus", lambda: [
        CorpusDocument(document_id="d1", filename="graphrag.pdf", pages=12,
                       chunks=40, status="indexed", bytes=1024),
    ])
    monkeypatch.setattr(routes, "run_pipeline",
                        lambda index_vectors=True: {
                            "status": "ok", "documents_seen": 1, "extracted": 1,
                            "chunked": 1, "chunks": 40, "vector_indexed": 40,
                            "errors": [], "index_vectors": index_vectors,
                        })
    monkeypatch.setattr(routes, "save_upload", _fake_save_upload)
    return TestClient(app)


def returns(value):
    """Build an async function that always resolves to ``value``."""
    async def _inner(*args, **kwargs):
        return value
    return _inner


def _fake_save_upload(filename, content, raw_dir=None):
    return CorpusDocument(document_id="up1", filename=filename,
                          bytes=len(content), status="uploaded")


def hybrid_result() -> HybridRetrievalResult:
    graph = graph_retrieval()
    merged = list(graph.evidence) + [
        ChunkEvidence(chunk_id="v1", page_number=3, filename="hybrid.pdf")
    ]
    return HybridRetrievalResult(
        query=graph.query,
        graph=graph,
        vector=vector_result(),
        matched_entities=graph.matched_entities,
        nodes=graph.nodes,
        edges=graph.edges,
        evidence=merged,
    )


# --- health -----------------------------------------------------------------


def test_health_endpoint_reports_ok(api):
    body = api.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["neo4j_connected"] is True


def test_root_health_alias_still_works(api):
    assert api.get("/health").json()["status"] == "ok"


# --- stats ------------------------------------------------------------------


def test_stats_returns_dashboard_counts(api):
    body = api.get("/api/stats").json()
    assert body["documents"] == 3
    assert body["chunks"] == 566
    assert body["entities"] == 3952
    assert body["relationships"] == 4126
    assert body["neo4j_connected"] is True


def test_stats_degrades_when_neo4j_unreachable(api, monkeypatch):
    monkeypatch.setattr(routes, "build_client", lambda **kw: FakeNeo4j(reachable=False))
    body = api.get("/api/stats").json()
    assert body == {**body, "documents": 0, "neo4j_connected": False}


# --- documents --------------------------------------------------------------


def test_list_documents_returns_corpus(api):
    body = api.get("/api/documents").json()
    assert body["count"] == 1
    doc = body["documents"][0]
    assert doc["filename"] == "graphrag.pdf"
    assert doc["status"] == "indexed"
    assert doc["chunks"] == 40


def test_upload_saves_pdf(api):
    body = api.post(
        "/api/documents/upload",
        files={"file": ("new_paper.pdf", b"%PDF-1.4 fake", "application/pdf")},
    ).json()
    assert body["filename"] == "new_paper.pdf"
    assert body["status"] == "uploaded"
    assert body["bytes"] > 0


def test_upload_rejects_non_pdf(api):
    resp = api.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400
    assert "PDF" in resp.json()["detail"]


def test_ingest_runs_pipeline(api):
    body = api.post("/api/documents/ingest", json={}).json()
    assert body["status"] == "ok"
    assert body["chunked"] == 1
    assert body["vector_indexed"] == 40


def test_ingest_can_skip_vector_indexing(api):
    body = api.post("/api/documents/ingest",
                    json={"index_vectors": False}).json()
    assert body["index_vectors"] is False


# --- query ------------------------------------------------------------------


def test_query_graph_mode_returns_full_payload(api):
    resp = api.post("/api/query", json={
        "question": "How does GraphRAG relate to RAG?",
        "mode": "graph",
        "top_k": 5,
        "hops": 1,
    })
    assert resp.status_code == 200
    body = resp.json()

    assert body["answer"].startswith("GraphRAG extends RAG")
    assert body["grounded"] is True

    # evidence carries text + provenance
    assert [e["chunk_id"] for e in body["evidence"]] == ["g1", "g2"]
    assert body["evidence"][0]["text"] == "Text of g1."
    assert body["evidence"][0]["filename"] == "graphrag.pdf"

    # sources are present (graph mode has no similarity score)
    assert [s["chunk_id"] for s in body["sources"]] == ["g1", "g2"]
    assert body["sources"][0]["score"] is None

    # graph context for the transparency panel
    assert body["graph"]["matched_entities"] == ["GraphRAG", "RAG"]
    assert body["graph"]["edges"][0]["relation"] == "EXTENDS"
    assert {"name": "GraphRAG"} in body["graph"]["entities"]

    stats = body["stats"]
    assert stats["mode"] == "graph"
    assert stats["hops"] == 1
    assert stats["chunks"] == 2
    assert stats["entities"] == 2
    assert stats["edges"] == 1
    assert stats["model"] == "fake-model"
    assert stats["retrieval_ms"] >= 0
    assert stats["generation_ms"] == 12.5
    assert stats["total_ms"] > 0


def test_query_vector_mode_has_scores_and_no_hops(api):
    body = api.post("/api/query", json={
        "question": "what is vector rag", "mode": "vector", "top_k": 3,
    }).json()
    assert body["stats"]["mode"] == "vector"
    assert "hops" not in body["stats"]
    assert body["graph"]["edges"] == []
    assert body["sources"][0]["score"] is None or isinstance(
        body["sources"][0]["score"], (int, float))


def test_query_hybrid_mode_merges_graph_and_vector(api):
    body = api.post("/api/query", json={
        "question": "How does GraphRAG relate to RAG?",
        "mode": "hybrid", "top_k": 5,
    }).json()
    ids = [e["chunk_id"] for e in body["evidence"]]
    assert "g1" in ids and "v1" in ids  # graph evidence + vector-only chunk
    assert body["stats"]["mode"] == "hybrid"
    assert body["graph"]["edges"]


def test_query_rejects_unknown_mode(api):
    resp = api.post("/api/query", json={"question": "hi", "mode": "magic"})
    assert resp.status_code == 422


def test_query_rejects_empty_question(api):
    resp = api.post("/api/query", json={"question": "", "mode": "graph"})
    assert resp.status_code == 422


def test_query_returns_503_when_neo4j_down(api, monkeypatch):
    monkeypatch.setattr(routes, "build_client", lambda **kw: FakeNeo4j(reachable=False))
    resp = api.post("/api/query", json={"question": "q?", "mode": "graph"})
    assert resp.status_code == 503
    assert "Neo4j" in resp.json()["detail"]


def test_query_vector_mode_works_without_neo4j(api, monkeypatch):
    monkeypatch.setattr(routes, "build_client", lambda **kw: FakeNeo4j(reachable=False))
    resp = api.post("/api/query", json={"question": "q?", "mode": "vector"})
    assert resp.status_code == 200  # vector mode never touches Neo4j


# --- graph ------------------------------------------------------------------


def test_graph_full_export(api):
    body = api.get("/api/graph").json()
    assert body["focused"] is False
    assert body["node_count"] == 1
    assert body["edges"][0]["relation"] == "EXTENDS"


def test_graph_focused_export_for_question(api):
    body = api.get("/api/graph", params={"q": "How does GraphRAG work?"}).json()
    assert body["focused"] is True
    assert body["matched_entities"] == ["GraphRAG"]


def test_graph_returns_503_when_neo4j_down(api, monkeypatch):
    monkeypatch.setattr(routes, "build_client", lambda **kw: FakeNeo4j(reachable=False))
    assert api.get("/api/graph").status_code == 503


# --- schemas ----------------------------------------------------------------


def test_query_request_defaults():
    req = QueryRequest(question="What is RAG?")
    assert req.mode == "graph"
    assert req.top_k == 5
    assert req.hops == 1


def test_ingest_request_defaults():
    assert IngestRequest().index_vectors is True


# --- payload caps -----------------------------------------------------------


def test_query_caps_evidence_and_edges(api, monkeypatch):
    from app.config.settings import settings

    big = GraphRetrievalResult(
        query="q?",
        matched_entities=["RAG"],
        nodes=["RAG"],
        edges=[GraphTriple("RAG", "RELATES_TO", f"t{i}") for i in range(500)],
        evidence=[ChunkEvidence(chunk_id=f"g{i}", page_number=1, filename="f.pdf")
                  for i in range(50)],
    )
    monkeypatch.setattr(routes, "retrieve_graph", returns(big))
    body = api.post("/api/query", json={
        "question": "q?", "mode": "graph", "top_k": 5,
    }).json()

    assert len(body["evidence"]) == 5          # top_k cap applied
    assert len(body["graph"]["edges"]) == settings.max_graph_edges
    assert body["stats"]["edges"] == settings.max_graph_edges
    assert body["stats"]["edges_retrieved"] == 500  # honest count is kept
