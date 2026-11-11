"""Tests for Phase 7 grounded generation (prompt building + generator).

Uses a fake LLM and an empty/temporary chunk store so no Ollama or Neo4j is
needed.
"""

from __future__ import annotations

import pytest

from app.generation import (
    NO_EVIDENCE_ANSWER,
    build_generation_prompt,
    generate_answer,
)
from app.generation.generator import GenerationResult
from app.llm.ollama_client import OllamaError
from app.retrieval.models import ChunkEvidence, GraphRetrievalResult, GraphTriple


class FakeLLM:
    """Records prompts and returns a canned answer."""

    model = "fake-model"

    def __init__(self, answer: str = "Grounded answer.", error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.calls: list[dict] = []

    async def generate(self, prompt, *, format=None, temperature=0.0,
                       num_predict=512, system=None):
        self.calls.append({"prompt": prompt, "system": system, "num_predict": num_predict})
        if self.error:
            raise self.error
        return self.answer


def _retrieval(**kwargs) -> GraphRetrievalResult:
    defaults = dict(
        query="How does GraphRAG relate to RAG?",
        matched_entities=["GraphRAG", "RAG"],
        nodes=["GraphRAG", "RAG"],
        edges=[GraphTriple("GraphRAG", "IS_A", "RAG")],
        evidence=[ChunkEvidence(chunk_id="c1", page_number=3, filename="paper.pdf",
                                entities=["GraphRAG"])],
    )
    defaults.update(kwargs)
    return GraphRetrievalResult(**defaults)


# --- prompt building -------------------------------------------------------


def test_prompt_contains_question_edges_and_passages():
    system, user = build_generation_prompt(
        "What is GraphRAG?",
        [GraphTriple("GraphRAG", "IS_A", "RAG")],
        [ChunkEvidence(chunk_id="c7", page_number=2, filename="x.pdf")],
        {"c7": "GraphRAG extends RAG with a knowledge graph."},
    )
    assert "What is GraphRAG?" in user
    assert "(GraphRAG) -[IS_A]-> (RAG)" in user
    assert "[Chunk c7 | x.pdf p.2]" in user
    assert "GraphRAG extends RAG" in user
    assert "ONLY" in system and "[Chunk <chunk_id>]" in system


def test_prompt_handles_missing_evidence_and_edges():
    system, user = build_generation_prompt("q?", [], [], {})
    assert "no direct relationships found" in user
    assert "no supporting passages retrieved" in user


# --- generator -------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_answer_calls_llm_with_system_prompt():
    llm = FakeLLM(answer="GraphRAG is a graph-based RAG variant. [Chunk c1]")
    result = await generate_answer(_retrieval(), llm=llm)

    assert isinstance(result, GenerationResult)
    assert result.answer.startswith("GraphRAG is a graph-based RAG variant")
    assert result.model == "fake-model"
    assert result.latency_ms >= 0
    assert result.grounded is True
    assert result.error is None

    assert len(llm.calls) == 1
    call = llm.calls[0]
    assert "How does GraphRAG relate to RAG?" in call["prompt"]
    assert "(GraphRAG) -[IS_A]-> (RAG)" in call["prompt"]
    assert call["system"] is not None


@pytest.mark.asyncio
async def test_generate_answer_passes_retrieval_context_through():
    llm = FakeLLM()
    result = await generate_answer(_retrieval(), llm=llm)
    assert result.matched_entities == ["GraphRAG", "RAG"]
    assert [e.relation for e in result.edges] == ["IS_A"]
    assert [ev.chunk_id for ev in result.evidence] == ["c1"]


@pytest.mark.asyncio
async def test_empty_retrieval_short_circuits_without_llm():
    llm = FakeLLM()
    empty = GraphRetrievalResult(query="nothing here")
    result = await generate_answer(empty, llm=llm)

    assert llm.calls == []  # no LLM call was made
    assert result.answer == NO_EVIDENCE_ANSWER
    assert result.grounded is False


@pytest.mark.asyncio
async def test_ollama_error_is_reported_not_raised():
    llm = FakeLLM(error=OllamaError("connection refused"))
    result = await generate_answer(_retrieval(), llm=llm)

    assert result.error == "connection refused"
    assert result.grounded is False
    assert "could not be reached" in result.answer
    # retrieval context is still preserved for the UI
    assert result.edges and result.evidence
