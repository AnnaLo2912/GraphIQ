"""Data models for the ingestion pipeline.

These carry provenance (which document, which page, which chunk) through every
stage so that any retrieved piece of information can be traced back to its
source.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class PageText(BaseModel):
    """Text extracted from a single PDF page, with full provenance."""

    document_id: str = Field(description="Stable id for the source document")
    filename: str = Field(description="Original PDF filename")
    page_number: int = Field(ge=1, description="1-based page number in the PDF")
    text: str = Field(description="Normalised text of the page")
    char_count: int = Field(description="Length of the extracted text")


class ExtractedDocument(BaseModel):
    """Result of extracting all pages from one PDF."""

    document_id: str
    filename: str
    path: str = Field(description="Path the PDF was read from")
    page_count: int
    total_chars: int
    metadata: dict = Field(default_factory=dict, description="PDF metadata if any")
    pages: list[PageText] = Field(default_factory=list)


class Chunk(BaseModel):
    """A retrievable piece of text with full provenance."""

    chunk_id: str = Field(description="Unique id for this chunk")
    document_id: str = Field(description="Stable id for the source document")
    filename: str = Field(description="Original PDF filename")
    page_number: int = Field(ge=1, description="1-based page this chunk came from")
    chunk_index: int = Field(ge=0, description="Chunk's position within the document")
    text: str = Field(description="The chunk text")
    word_count: int = Field(description="Approximate number of words in the chunk")
