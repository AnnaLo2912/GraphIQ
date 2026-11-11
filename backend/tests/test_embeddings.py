"""Tests for Phase 8 embeddings + Chroma vector index.

Uses a deterministic fake encoder (bag-of-words) and an in-memory Chroma
client, so no model download and no on-disk index is needed.
"""

from __future__ import annotations

import math
import re
from uuid import uuid4

import numpy as np

from app.embeddings import Embedder, VectorIndex, batched

VOCAB = [
    "graphrag",
    "rag",
    "knowledge",
    "graph",
    "retrieval",
    "chunk",
    "embedding",
    "vector",
    "database",
]


class FakeEncoder:
    """Deterministic bag-of-words encoder over a tiny vocabulary."""

    def get_sentence_embedding_dimension(self) -> int:
        return len(VOCAB)

    def encode(self, texts, convert_to_numpy=True, normalize_embeddings=True,
               show_progress_bar=False):
        rows = []
        for text in texts:
            tokens = re.findall(r"[a-z]+", text.lower())
            vec = np.array([float(tokens.count(w)) for w in VOCAB], dtype=np.float32)
            if normalize_embeddings:
                norm = float(np.linalg.norm(vec))
                if norm > 0:
                    vec = vec / norm
            rows.append(vec)
        return np.array(rows, dtype=np.float32)


def make_index() -> VectorIndex:
    # A unique collection name per call: Chroma's in-memory client is shared
    # for the whole process, so tests must not see each other's records.
    return VectorIndex(
        path=None,
        collection_name=f"test_chunks_{uuid4().hex}",
        embedder=Embedder(encoder=FakeEncoder()),
    )


CHUNKS = [
    ("c1", "GraphRAG builds a knowledge graph over the corpus for retrieval.",
     {"filename": "graphrag.pdf", "page_number": 2, "document_id": "d1"}),
    ("c2", "Traditional RAG retrieves vector chunks by embedding similarity.",
     {"filename": "rag.pdf", "page_number": 5, "document_id": "d2"}),
    ("c3", "Neo4j stores the knowledge graph as entities and relationships.",
     {"filename": "neo4j.pdf", "page_number": 9, "document_id": "d3"}),
]


# --- embedder --------------------------------------------------------------


def test_embed_texts_returns_one_normalized_vector_per_text():
    emb = Embedder(encoder=FakeEncoder())
    vecs = emb.embed_texts(["knowledge graph", "rag retrieval"])
    assert len(vecs) == 2
    assert len(vecs[0]) == len(VOCAB)
    assert math.isclose(sum(x * x for x in vecs[0]), 1.0, rel_tol=1e-5)


def test_embed_texts_empty_batch_is_empty():
    assert Embedder(encoder=FakeEncoder()).embed_texts([]) == []


def test_embed_query_matches_batch_embedding():
    emb = Embedder(encoder=FakeEncoder())
    single = emb.embed_query("knowledge graph retrieval")
    batched_vec = emb.embed_texts(["knowledge graph retrieval"])[0]
    assert single == batched_vec


def test_dimension_uses_encoder_when_available():
    assert Embedder(encoder=FakeEncoder()).dimension == len(VOCAB)


def test_batched_slices():
    assert [list(b) for b in batched([1, 2, 3, 4, 5], 2)] == [[1, 2], [3, 4], [5]]


# --- vector index ----------------------------------------------------------


def test_index_and_count():
    index = make_index()
    assert index.count() == 0
    assert index.index_chunks(CHUNKS) == 3
    assert index.count() == 3


def test_query_returns_most_similar_chunk_first():
    index = make_index()
    index.index_chunks(CHUNKS)
    hits = index.query("knowledge graph retrieval", top_k=2)
    assert len(hits) == 2
    # c1 shares both "knowledge" and "graph" with the query → best match
    assert hits[0].chunk_id == "c1"
    assert hits[0].score >= hits[1].score
    assert hits[0].score > 0


def test_query_returns_provenance_metadata():
    index = make_index()
    index.index_chunks(CHUNKS)
    hit = index.query("embedding similarity vector", top_k=1)[0]
    assert hit.chunk_id == "c2"
    assert hit.filename == "rag.pdf"
    assert hit.page_number == 5
    assert hit.text.startswith("Traditional RAG")


def test_query_on_empty_index_returns_no_hits():
    assert make_index().query("anything", top_k=5) == []


def test_indexing_same_chunk_twice_is_idempotent():
    index = make_index()
    index.index_chunks(CHUNKS)
    index.index_chunks([CHUNKS[0]])
    assert index.count() == 3


def test_top_k_is_clamped_to_collection_size():
    index = make_index()
    index.index_chunks(CHUNKS)
    assert len(index.query("graph", top_k=99)) == 3


def test_clear_empties_the_index():
    index = make_index()
    index.index_chunks(CHUNKS)
    index.clear()
    assert index.count() == 0
    assert index.query("graph") == []
