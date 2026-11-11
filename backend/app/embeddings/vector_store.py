"""Phase 8 — Chroma vector index for chunk embeddings.

Stores one record per chunk (id, text, provenance metadata) and answers
similarity queries for Phase 9 (traditional vector RAG). The index persists on
disk under ``data/processed/vector_store/`` (gitignored — it is derived data).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from ..config.settings import settings
from .embedder import Embedder

logger = logging.getLogger("graphiq.embeddings")

# <repo root>/data/processed/vector_store
DEFAULT_VECTOR_DIR = (
    Path(__file__).resolve().parents[3] / "data" / "processed" / "vector_store"
)
COLLECTION_NAME = "chunks"


@dataclass
class VectorHit:
    """A single vector-similarity match."""

    chunk_id: str
    score: float  # cosine similarity (1 = identical direction)
    text: str = ""
    filename: str = ""
    page_number: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


def _client(path: Path | None):
    """Build a persistent Chroma client (or an in-memory one for ``None``)."""
    import chromadb

    if path is None:
        return chromadb.EphemeralClient()
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


class VectorIndex:
    """Chroma-backed index of corpus chunks."""

    def __init__(
        self,
        *,
        path: Path | None = DEFAULT_VECTOR_DIR,
        collection_name: str = COLLECTION_NAME,
        embedder: Embedder | None = None,
        client: Any | None = None,
    ) -> None:
        self.path = Path(path) if path is not None else None
        self.collection_name = collection_name
        self.embedder = embedder or Embedder()
        self._client = client
        self._collection = None

    @property
    def collection(self):
        """Lazily open (and create) the collection."""
        if self._collection is None:
            client = self._client or _client(self.path)
            self._client = client
            self._collection = client.get_or_create_collection(
                self.collection_name, metadata={"hnsw:space": "cosine"}
            )
        return self._collection

    def count(self) -> int:
        return int(self.collection.count())

    def clear(self) -> None:
        """Drop every record from the collection (keeps the collection)."""
        try:
            self._client.delete_collection(self.collection_name)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
        self._collection = None

    def index_chunks(
        self,
        chunks: Sequence[tuple[str, str, dict[str, Any]]],
        *,
        batch_size: int = 64,
    ) -> int:
        """Add ``(chunk_id, text, metadata)`` records. Returns indexed count.

        Existing ids are updated in place (Chroma ``upsert``), so re-running
        the build is idempotent.
        """
        if not chunks:
            return 0
        total = 0
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            ids = [c[0] for c in batch]
            texts = [c[1] for c in batch]
            metadatas = [c[2] or {} for c in batch]
            embeddings = self.embedder.embed_texts(texts)
            self.collection.upsert(
                ids=ids,
                documents=texts,
                metadatas=metadatas,
                embeddings=embeddings,
            )
            total += len(batch)
        logger.info("Indexed %d chunks into %s", total, self.collection_name)
        return total

    def query(self, text: str, top_k: int = 5) -> list[VectorHit]:
        """Return the ``top_k`` most similar chunks for a query string."""
        if self.count() == 0:
            return []
        embedding = self.embedder.embed_query(text)
        return self.query_by_vector(embedding, top_k=top_k)

    def query_by_vector(
        self, vector: Sequence[float], top_k: int = 5
    ) -> list[VectorHit]:
        """Same as :meth:`query` but with a precomputed embedding."""
        if self.count() == 0:
            return []
        k = min(int(top_k), self.count())
        res = self.collection.query(
            query_embeddings=[list(vector)],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        hits: list[VectorHit] = []
        ids = res.get("ids", [[]])[0]
        distances = res.get("distances", [[]])[0]
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        for cid, dist, doc, meta in zip(ids, distances, docs, metas):
            meta = meta or {}
            hits.append(
                VectorHit(
                    chunk_id=cid,
                    score=1.0 - float(dist),  # cosine distance -> similarity
                    text=doc or "",
                    filename=str(meta.get("filename", "")),
                    page_number=int(meta.get("page_number", 0) or 0),
                    metadata=dict(meta),
                )
            )
        return hits
