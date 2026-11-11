"""Phase 7 — GraphRAG generation.

Takes a ``GraphRetrievalResult`` (subgraph + evidence chunks from Phase 6),
formats a grounded prompt (``prompt.py``), and asks the local Ollama model for
an answer. Every answer carries the evidence it was built from so the API and
frontend can show sources, pages, and graph context.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from ..ingestion.chunk_store import ChunkStore
from ..llm.ollama_client import OllamaClient, OllamaError
from ..retrieval.models import ChunkEvidence, GraphRetrievalResult, GraphTriple
from .prompt import build_generation_prompt

logger = logging.getLogger("graphiq.generation")

# Answer returned when retrieval found nothing (no LLM call is made).
NO_EVIDENCE_ANSWER = (
    "I could not find evidence for that question in the knowledge graph. "
    "Try rewording it, or extract more of the corpus so more entities and "
    "relationships exist."
)


@dataclass
class GenerationResult:
    """A grounded answer plus everything it was built from."""

    question: str
    answer: str
    matched_entities: list[str] = field(default_factory=list)
    nodes: list[str] = field(default_factory=list)
    edges: list[GraphTriple] = field(default_factory=list)
    evidence: list[ChunkEvidence] = field(default_factory=list)
    model: str = ""
    latency_ms: float = 0.0
    grounded: bool = True  # False when we answered without any evidence
    error: str | None = None


def _resolve_texts(
    evidence: list[ChunkEvidence], chunk_store: ChunkStore | None
) -> dict[str, str]:
    """chunk_id -> passage text for the evidence chunks."""
    if not evidence:
        return {}
    store = (chunk_store or ChunkStore()).load()
    out: dict[str, str] = {}
    for ev in evidence:
        lookup = store.resolve(ev.chunk_id)
        if lookup is not None:
            out[ev.chunk_id] = lookup.text
    return out


async def generate_answer(
    retrieval: GraphRetrievalResult,
    *,
    llm: OllamaClient | None = None,
    chunk_store: ChunkStore | None = None,
    num_predict: int = 512,
) -> GenerationResult:
    """Generate a grounded answer for an already-retrieved subgraph.

    ``llm`` and ``chunk_store`` are injectable so tests can pass fakes without
    touching the network or the filesystem.
    """
    question = retrieval.query
    result = GenerationResult(
        question=question,
        answer="",
        matched_entities=list(retrieval.matched_entities),
        nodes=list(retrieval.nodes),
        edges=list(retrieval.edges),
        evidence=list(retrieval.evidence),
    )

    if retrieval.is_empty:
        result.answer = NO_EVIDENCE_ANSWER
        result.grounded = False
        return result

    texts = _resolve_texts(retrieval.evidence, chunk_store)
    system_prompt, user_prompt = build_generation_prompt(
        question, retrieval.edges, retrieval.evidence, texts
    )

    client = llm or OllamaClient()
    result.model = client.model
    started = time.perf_counter()
    try:
        answer = await client.generate(
            user_prompt, system=system_prompt, num_predict=num_predict
        )
    except OllamaError as exc:
        logger.error("Generation failed: %s", exc)
        result.error = str(exc)
        result.answer = (
            "The local LLM (Ollama) could not be reached, so no answer was "
            f"generated. Retrieval still found {len(retrieval.evidence)} "
            "evidence chunks and "
            f"{len(retrieval.edges)} relationships."
        )
        result.grounded = False
        return result
    result.latency_ms = (time.perf_counter() - started) * 1000.0
    result.answer = answer or NO_EVIDENCE_ANSWER
    return result
