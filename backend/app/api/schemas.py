"""Pydantic request models for the API (Phase 11)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Body for ``POST /api/query``."""

    question: str = Field(min_length=1, max_length=2000,
                          description="Natural-language question")
    mode: Literal["graph", "vector", "hybrid"] = Field(
        default="graph", description="Retrieval mode"
    )
    top_k: int = Field(default=5, ge=1, le=20,
                       description="Max evidence chunks / vector hits")
    hops: int = Field(default=1, ge=1, le=3,
                      description="Graph expansion hops (graph/hybrid modes)")


class IngestRequest(BaseModel):
    """Body for ``POST /api/documents/ingest``."""

    index_vectors: bool = Field(
        default=True,
        description="Also re-embed chunks into the Chroma index (slower)",
    )


class EvaluationRunRequest(BaseModel):
    """Body for ``POST /api/evaluation/run`` (Benchmark page)."""

    modes: list[Literal["graph", "vector", "hybrid"]] = Field(
        default_factory=lambda: ["vector", "graph", "hybrid"],
        description="Retrieval modes to benchmark (comparison needs 2+)",
    )
    question_ids: list[str] | None = Field(
        default=None,
        description="Subset of gold question ids to run; None = all questions",
    )
    top_k: int = Field(default=5, ge=1, le=20,
                       description="Retrieval depth for every mode")
    generate: bool = Field(
        default=True,
        description="Also generate answers and score faithfulness (slower)",
    )
