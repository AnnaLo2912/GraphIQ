"""Output models for LLM-based entity/relationship extraction."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ExtractedRelationship(BaseModel):
    """A single (source, relation, target) triple from the LLM."""

    source: str = Field(description="Subject entity")
    relation: str = Field(description="Relationship type between source and target")
    target: str = Field(description="Object entity")


class ChunkExtraction(BaseModel):
    """Entities and relationships extracted from one chunk, with provenance."""

    chunk_id: str = Field(description="Which chunk this extraction came from")
    document_id: str = Field(description="Source document id")
    page_number: int = Field(ge=1, description="Source page number")
    entities: list[str] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
