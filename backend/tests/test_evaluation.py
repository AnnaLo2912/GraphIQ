"""Tests for the Phase 13 evaluation module.

The unit tests run offline (pure metrics + fake retrievers/LLM). The live
benchmark is marked ``evaluation`` and excluded by default — run it with::

    pytest tests -m evaluation
"""

from __future__ import annotations

import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.evaluation.metrics import (
    aggregate,
    faithfulness,
    score_ranking,
    score_retrieval,
)
from app.evaluation.questions import GOLD_QUESTIONS, get_questions
from app.evaluation.runner import load_results, run_benchmark, save_results
from app.generation.generator import GenerationResult
from app.ingestion.chunk_store import ChunkLookup
from app.embeddings.vector_store import VectorHit
from app.retrieval.hybrid_retriever import HybridRetrievalResult
from app.retrieval.models import ChunkEvidence, GraphRetrievalResult, GraphTriple
from app.retrieval.vector_retriever import VectorRetrievalResult

from app.main import app


# --- pure metrics ------------------------------------------------------------


def test_score_retrieval_perfect_match():
    hit, recall = score_retrieval(
        ["GraphRAG", "RAG"], ["GraphRAG extends RAG with a knowledge graph."]
    )
    assert hit == 1.0
    assert recall == 1.0


def test_score_retrieval_miss():
    hit, recall = score_retrieval(["GraphRAG"], ["totally unrelated text"])
    assert hit == 0.0
    assert recall == 0.0


def test_score_retrieval_partial_recall():
    hit, recall = score_retrieval(["GraphRAG", "LightRAG"], ["GraphRAG only"])
    assert hit == 1.0
    assert recall == 0.5


def test_score_retrieval_containment_either_direction():
    # gold inside retrieved
    assert score_retrieval(["RAG"], ["RAG systems are limited"])[0] == 1.0
    # retrieved inside gold
    assert score_retrieval(["RAG systems"], ["RAG"])[0] == 1.0


def test_score_retrieval_empty_gold_is_zero():
    assert score_retrieval([], ["anything"]) == (0.0, 0.0)


def test_score_ranking_all_relevant():
    precision, mrr = score_ranking(
        ["GraphRAG"],
        ["GraphRAG extends RAG", "unrelated", "more noise"],
        k=3,
    )
    assert precision == pytest.approx(1 / 3)
    assert mrr == 1.0  # first item is relevant


def test_score_ranking_first_relevant_at_rank_3():
    precision, mrr = score_ranking(
        ["LightRAG"],
        ["noise one", "noise two", "LightRAG improves RAG"],
        k=3,
    )
    assert precision == pytest.approx(1 / 3)
    assert mrr == pytest.approx(1 / 3)


def test_score_ranking_no_relevant():
    precision, mrr = score_ranking(["GraphRAG"], ["nothing here"], k=5)
    assert precision == 0.0
    assert mrr == 0.0


def test_score_ranking_empty_inputs():
    assert score_ranking([], ["anything"]) == (0.0, 0.0)
    assert score_ranking(["GraphRAG"], []) == (0.0, 0.0)


def test_score_ranking_caps_considered_items_at_k():
    # 5 returned items, only 1 relevant, k=2 → only first 2 count.
    precision, mrr = score_ranking(
        ["GraphRAG"],
        ["GraphRAG", "noise", "noise", "noise", "noise"],
        k=2,
    )
    assert precision == pytest.approx(0.5)
    assert mrr == 1.0


def test_score_ranking_precision_denominator_is_returned_count():
    # Fewer items returned than k → denominator is what was actually
    # returned, so the mode is not penalised for a short list.
    precision, _ = score_ranking(
        ["GraphRAG", "LightRAG"],
        ["GraphRAG", "LightRAG"],
        k=5,
    )
    assert precision == 1.0


def test_faithfulness_fully_supported():
    answer = "GraphRAG extends RAG using a knowledge graph."
    context = ["GraphRAG extends RAG with a knowledge graph for retrieval."]
    assert faithfulness(answer, context) == 1.0


def test_faithfulness_partially_supported():
    answer = "GraphRAG extends RAG using a knowledge graph."
    context = ["GraphRAG extends RAG only."]
    score = faithfulness(answer, context)
    # "knowledge" and "graph" are unsupported → 3/5
    assert score == pytest.approx(0.6)


def test_faithfulness_empty_answer_or_context():
    assert faithfulness("", ["context"]) == 0.0
    assert faithfulness("GraphRAG extends RAG", []) == 0.0


def test_aggregate_means_and_none_faithfulness_excluded():
    rows = [
        {"hit": 1.0, "recall": 1.0, "faithfulness": 0.8, "latency_ms": 100.0},
        {"hit": 0.0, "recall": 0.5, "faithfulness": None, "latency_ms": 300.0},
    ]
    out = aggregate(rows)
    assert out["hit_at_k"] == 0.5
    assert out["recall"] == 0.75
    assert out["faithfulness"] == 0.8  # None row excluded, not zeroed
    assert out["avg_latency_ms"] == 200.0
    assert out["n_questions"] == 2


def test_aggregate_empty_rows():
    out = aggregate([])
    assert out["n_questions"] == 0
    assert out["faithfulness"] is None
    assert out["precision"] is None
    assert out["mrr"] is None


def test_aggregate_precision_and_mrr_means():
    rows = [
        {"hit": 1.0, "recall": 1.0, "precision": 0.8, "mrr": 1.0,
         "faithfulness": 0.5, "latency_ms": 10.0},
        {"hit": 1.0, "recall": 1.0, "precision": 0.4, "mrr": 0.5,
         "faithfulness": 0.7, "latency_ms": 20.0},
    ]
    out = aggregate(rows)
    assert out["precision"] == pytest.approx(0.6)
    assert out["mrr"] == pytest.approx(0.75)


def test_aggregate_precision_mrr_absent_from_old_rows():
    # Result files written before precision/MRR existed lack the keys.
    rows = [
        {"hit": 1.0, "recall": 1.0, "faithfulness": 0.5, "latency_ms": 10.0},
        {"hit": 0.0, "recall": 0.5, "faithfulness": None, "latency_ms": 20.0},
    ]
    out = aggregate(rows)
    assert out["precision"] is None
    assert out["mrr"] is None


# --- gold dataset -------------------------------------------------------------


def test_gold_questions_have_targets():
    assert len(GOLD_QUESTIONS) >= 5
    for q in GOLD_QUESTIONS:
        assert q.question.strip()
        assert q.gold_entities or q.gold_terms, f"{q.id} has no gold targets"


def test_get_questions_returns_copy():
    first = get_questions()
    first.clear()
    assert len(get_questions()) == len(GOLD_QUESTIONS)


# --- fakes for the runner ------------------------------------------------------


class FakeNeo4j:
    def __init__(self):
        self.closed = False

    async def connect(self):
        return None

    async def verify_connectivity(self):
        return True

    async def close(self):
        self.closed = True

    async def run_query(self, query, params=None):
        return []


class FakeChunkStore:
    TEXT = (
        "GraphRAG extends RAG using a knowledge graph. LightRAG improves "
        "traditional RAG. Community summaries and embeddings support "
        "retrieval-augmented generation."
    )

    def load(self):
        return self

    def resolve(self, chunk_id):
        return ChunkLookup(chunk_id=chunk_id, text=self.TEXT,
                           page_number=1, filename="paper.pdf")


def _all_gold_entities() -> list[str]:
    seen: list[str] = []
    for q in GOLD_QUESTIONS:
        for e in q.gold_entities:
            if e not in seen:
                seen.append(e)
    return seen


def _all_gold_terms() -> list[str]:
    seen: list[str] = []
    for q in GOLD_QUESTIONS:
        for t in q.gold_terms:
            if t not in seen:
                seen.append(t)
    return seen


def _fake_vector(query, *, index=None, top_k=5):
    text = (" ".join(_all_gold_entities() + _all_gold_terms())
            + " " + FakeChunkStore.TEXT)
    return VectorRetrievalResult(
        query=query,
        hits=[VectorHit(chunk_id="v1", score=0.9, text=text,
                        filename="paper.pdf", page_number=1)],
    )


def _gold_for(question: str) -> list[str]:
    """Gold entities for the asked question (fakes rank them first)."""
    for g in GOLD_QUESTIONS:
        if g.question == question:
            return list(g.gold_entities) or list(g.gold_terms)
    return _all_gold_entities()


async def _fake_graph(client, question, *, hops=1):
    golds = _gold_for(question)
    # Golds first (so top-k scoring finds them), then noise beyond the cap —
    # this exercises the runner's top-k slice the same way the real linker
    # ranks question-matched entities ahead of irrelevant ones.
    noise = [e for e in _all_gold_entities() if e not in golds][:10]
    return GraphRetrievalResult(
        query=question,
        matched_entities=[*golds, *noise],
        nodes=[*golds, *noise],
        edges=[GraphTriple("GraphRAG", "EXTENDS", "RAG")],
        evidence=[
            ChunkEvidence(chunk_id="g1", page_number=1, filename="paper.pdf",
                          entities=["GraphRAG"]),
        ],
    )


async def _fake_hybrid(query, *, client, index=None, hops=1, top_k=5, **kw):
    graph = await _fake_graph(client, query)
    vector = _fake_vector(query, index=index, top_k=top_k)
    merged = list(graph.evidence) + [
        ChunkEvidence(chunk_id="v1", page_number=1, filename="paper.pdf")
    ]
    return HybridRetrievalResult(
        query=query, graph=graph, vector=vector,
        matched_entities=graph.matched_entities, nodes=graph.nodes,
        edges=graph.edges, evidence=merged,
    )


async def _fake_generate(retrieval, *, llm=None, chunk_store=None, **kw):
    return GenerationResult(
        question=retrieval.query,
        answer="GraphRAG extends RAG using a knowledge graph. [Chunk g1]",
        matched_entities=retrieval.matched_entities,
        nodes=retrieval.nodes,
        edges=retrieval.edges,
        evidence=retrieval.evidence,
        model="fake-model",
        latency_ms=5.0,
        grounded=True,
    )


@pytest.fixture
def fakes(monkeypatch):
    monkeypatch.setattr("app.retrieval.vector_retriever.retrieve_vector",
                        _fake_vector)
    monkeypatch.setattr("app.retrieval.graph_retriever.retrieve_graph",
                        _fake_graph)
    monkeypatch.setattr("app.retrieval.hybrid_retriever.retrieve_hybrid",
                        _fake_hybrid)
    monkeypatch.setattr("app.generation.generate_answer", _fake_generate)
    return True


# --- runner -------------------------------------------------------------------


async def test_run_benchmark_scores_every_mode(fakes, tmp_path):
    out = tmp_path / "results.json"
    payload = await run_benchmark(
        modes=("vector", "graph", "hybrid"),
        top_k=5,
        generate=True,
        client=FakeNeo4j(),
        index=object(),
        store=FakeChunkStore(),
        path=out,
        close_client=False,
    )

    assert [r["mode"] for r in payload["runs"]] == ["vector", "graph", "hybrid"]
    for run in payload["runs"]:
        assert run["hit_at_k"] == 1.0      # fakes surface every gold item
        assert run["recall"] == 1.0
        assert run["precision"] is not None and run["precision"] > 0
        assert run["mrr"] is not None and run["mrr"] > 0
        assert run["faithfulness"] is not None and run["faithfulness"] > 0
        assert run["avg_latency_ms"] >= 0
        assert run["n_questions"] == len(GOLD_QUESTIONS)

    for row in payload["per_question"]:
        for key in ("precision", "mrr", "hit", "recall", "latency_ms"):
            assert key in row

    # persisted + reloadable (what the API serves)
    assert out.exists()
    stored = load_results(out)
    assert stored["available"] is True
    assert len(stored["runs"]) == 3
    assert stored["n_questions"] == len(GOLD_QUESTIONS)
    assert stored["per_question"][0]["mode"] == "vector"


async def test_run_benchmark_scores_only_top_k(fakes, tmp_path):
    # The fake graph returns golds + 10 noise entities; scoring must consider
    # only the first top_k so graph/hybrid recall isn't inflated vs vector.
    payload = await run_benchmark(
        modes=("graph",),
        top_k=5,
        generate=False,
        client=FakeNeo4j(),
        index=object(),
        store=FakeChunkStore(),
        path=tmp_path / "k.json",
        close_client=False,
    )
    for row in payload["per_question"]:
        assert row["retrieved"] <= 5
        assert row["hit"] == 1.0
        assert row["recall"] == 1.0
        # precision denominator is the capped list, not golds + noise
        assert row["precision"] > 0.3


async def test_run_benchmark_reports_progress(fakes, tmp_path):
    updates: list[dict] = []
    payload = await run_benchmark(
        modes=("vector", "graph"),
        generate=False,
        client=FakeNeo4j(),
        index=object(),
        store=FakeChunkStore(),
        path=tmp_path / "p.json",
        close_client=False,
        progress=updates.append,
    )
    expected = 2 * len(GOLD_QUESTIONS)
    assert payload["n_questions"] == len(GOLD_QUESTIONS)
    assert len(updates) == expected
    assert updates[-1]["done"] == expected
    assert updates[-1]["total"] == expected
    assert updates[-1]["current_mode"] == "graph"
    assert updates[0]["current_question"] == GOLD_QUESTIONS[0].question


async def test_run_benchmark_skip_generation_leaves_faithfulness_none(fakes,
                                                                      tmp_path):
    payload = await run_benchmark(
        modes=("vector",),
        generate=False,
        client=FakeNeo4j(),
        index=object(),
        store=FakeChunkStore(),
        path=tmp_path / "r.json",
        close_client=False,
    )
    run = payload["runs"][0]
    assert run["hit_at_k"] == 1.0
    assert run["faithfulness"] is None
    assert all(row["answer"] is None for row in payload["per_question"])


async def test_run_benchmark_rejects_unknown_modes(fakes):
    with pytest.raises(ValueError, match="Nothing to run"):
        await run_benchmark(modes=("magic",), generate=False)


def test_load_results_missing_file(tmp_path):
    out = load_results(tmp_path / "absent.json")
    assert out["available"] is False
    assert out["runs"] == []


def test_save_results_roundtrip(tmp_path):
    path = save_results({"runs": [{"mode": "graph"}]}, tmp_path / "nested" / "r.json")
    assert path.exists()
    assert load_results(path)["runs"][0]["mode"] == "graph"


# --- API endpoint ---------------------------------------------------------------


@pytest.fixture
def api(monkeypatch, tmp_path):
    payload = {
        "runs": [{
            "mode": "hybrid", "hit_at_k": 0.83, "recall": 0.72,
            "faithfulness": 0.91, "avg_latency_ms": 4200.0, "n_questions": 6,
        }],
        "per_question": [], "generated_at": "2026-11-11T00:00:00+00:00",
        "top_k": 5, "n_questions": 6, "available": True,
    }
    monkeypatch.setattr(routes, "load_results", lambda: payload)
    return TestClient(app)


def test_evaluation_results_serves_frontend_contract(api):
    body = api.get("/api/evaluation/results").json()
    assert body["available"] is True
    run = body["runs"][0]
    # exactly the keys Evaluation.jsx reads
    for key in ("mode", "hit_at_k", "recall", "faithfulness",
                "avg_latency_ms", "n_questions"):
        assert key in run


def test_evaluation_results_empty_before_first_run(monkeypatch, tmp_path):
    from app.evaluation.runner import load_results as real_load
    monkeypatch.setattr(routes, "load_results",
                        lambda: real_load(tmp_path / "none.json"))
    client = TestClient(app)
    body = client.get("/api/evaluation/results").json()
    assert body["runs"] == []
    assert body["available"] is False


# --- benchmark run endpoints (Phase 14) --------------------------------------


@pytest.fixture
def eval_state():
    """Reset the module-level run state before/after each test."""
    def _reset():
        routes._EVAL_RUN.update(
            state="idle", running=False, started_at=None, finished_at=None,
            done=0, total=0, current_mode=None, current_question=None,
            modes=[], question_ids=[], top_k=None, generate=None, error=None,
        )
        routes._EVAL_TASK = None

    _reset()
    yield routes._EVAL_RUN
    _reset()


def _wait_for_terminal_state(client, attempts: int = 200) -> dict:
    status: dict = {}
    for _ in range(attempts):
        status = client.get("/api/evaluation/status").json()
        if not status.get("running") and status.get("state") in ("done", "error"):
            return status
        time.sleep(0.02)
    return status


def test_evaluation_questions_lists_gold_set(eval_state):
    client = TestClient(app)
    body = client.get("/api/evaluation/questions").json()
    assert body["count"] == len(GOLD_QUESTIONS)
    assert body["count"] >= 12  # extended set (Phase 14)
    ids = [q["id"] for q in body["questions"]]
    assert ids == [q.id for q in GOLD_QUESTIONS]
    for q in body["questions"]:
        assert q["question"].strip()
        assert q["gold_entities"] or q["gold_terms"]


def test_evaluation_status_idle_by_default(eval_state):
    client = TestClient(app)
    body = client.get("/api/evaluation/status").json()
    assert body["state"] == "idle"
    assert body["running"] is False


def test_evaluation_run_completes_in_background(monkeypatch, eval_state):
    seen: dict = {}

    async def fake_run_benchmark(**kwargs):
        seen.update(kwargs)
        kwargs["progress"]({
            "done": 1, "total": 1,
            "current_mode": "vector", "current_question": "q1",
        })
        return {"available": True, "runs": [], "per_question": []}

    monkeypatch.setattr(routes, "run_benchmark", fake_run_benchmark)

    with TestClient(app) as client:
        res = client.post("/api/evaluation/run", json={
            "modes": ["vector"], "question_ids": ["q1"], "generate": False,
            "top_k": 3,
        })
        assert res.status_code == 200
        assert res.json()["state"] in ("running", "done")

        status = _wait_for_terminal_state(client)
        assert status["state"] == "done"
        assert status["running"] is False
        assert status["done"] == 1
        assert status["total"] == 1
        assert status["top_k"] == 3
        assert status["generate"] is False
        assert status["finished_at"] is not None

    # the runner got resolved GoldQuestion objects, not raw ids
    assert [q.id for q in seen["questions"]] == ["q1"]
    assert seen["modes"] == ["vector"]
    assert seen["top_k"] == 3
    assert callable(seen["progress"])


def test_evaluation_run_conflicts_with_active_run(monkeypatch, eval_state):
    gate = asyncio.Event()

    async def fake_run_benchmark(**kwargs):
        await gate.wait()
        return {"available": True, "runs": [], "per_question": []}

    monkeypatch.setattr(routes, "run_benchmark", fake_run_benchmark)

    with TestClient(app) as client:
        first = client.post("/api/evaluation/run", json={"modes": ["vector"]})
        assert first.status_code == 200

        second = client.post("/api/evaluation/run", json={"modes": ["vector"]})
        assert second.status_code == 409

        gate.set()
        status = _wait_for_terminal_state(client)
        assert status["state"] == "done"


def test_evaluation_run_rejects_unknown_question_id(eval_state):
    with TestClient(app) as client:
        res = client.post("/api/evaluation/run", json={
            "modes": ["vector"], "question_ids": ["q999"],
        })
    assert res.status_code == 400
    assert "q999" in res.json()["detail"]


def test_evaluation_run_rejects_empty_mode_list(eval_state):
    with TestClient(app) as client:
        res = client.post("/api/evaluation/run", json={"modes": []})
    assert res.status_code == 400


def test_evaluation_run_rejects_empty_question_list(eval_state):
    with TestClient(app) as client:
        res = client.post("/api/evaluation/run", json={
            "modes": ["graph"], "question_ids": [],
        })
    assert res.status_code == 400


def test_evaluation_run_error_is_surfaced(monkeypatch, eval_state):
    async def fake_run_benchmark(**kwargs):
        raise RuntimeError("Neo4j is unreachable")

    monkeypatch.setattr(routes, "run_benchmark", fake_run_benchmark)

    with TestClient(app) as client:
        res = client.post("/api/evaluation/run", json={"modes": ["graph"]})
        assert res.status_code == 200
        status = _wait_for_terminal_state(client)
        assert status["state"] == "error"
        assert "Neo4j" in status["error"]
        assert status["running"] is False


# --- live benchmark (excluded by default; run with -m evaluation) --------------


@pytest.mark.evaluation
async def test_live_benchmark_persists_real_results(tmp_path):
    """Full live run: Neo4j + Chroma + Ollama over the gold set.

    Writes a real results file the Evaluation page can serve. Takes minutes
    (18 LLM generations on gemma3:4b) — run it explicitly:

        pytest tests -m evaluation
    """
    out = tmp_path / "live-results.json"
    payload = await run_benchmark(generate=True, path=out, close_client=True)

    assert out.exists()
    assert [r["mode"] for r in payload["runs"]] == ["vector", "graph", "hybrid"]
    for run in payload["runs"]:
        assert 0.0 <= run["hit_at_k"] <= 1.0
        assert 0.0 <= run["recall"] <= 1.0
        assert run["n_questions"] == len(GOLD_QUESTIONS)
        assert run["avg_latency_ms"] > 0
        # faithfulness is measured, never fabricated
        if run["faithfulness"] is not None:
            assert 0.0 <= run["faithfulness"] <= 1.0
