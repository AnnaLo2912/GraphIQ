"""Chunk store: load chunk text from the on-disk chunk JSON files.

Phase 6 retrieval returns chunk *ids* (and page numbers), but generation and
embeddings need each chunk's *text*. This module loads every chunk JSON file
under ``data/processed/chunks/`` into an in-memory index so callers can look up
chunk text by ``chunk_id``.

The chunk files are gitignored (they contain copyrighted paper text), so this
module only works on a machine that has already run Phase 3 (chunking) and has
the files present.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .models import Chunk

logger = logging.getLogger("graphiq.ingestion")

# <repo root>/data/processed/chunks
DEFAULT_CHUNKS_DIR = Path(__file__).resolve().parents[3] / "data" / "processed" / "chunks"


@dataclass
class ChunkLookup:
    """A resolved chunk with its text and provenance."""

    chunk_id: str
    text: str
    page_number: int = 0
    filename: str = ""


class ChunkStore:
    """In-memory index of ``chunk_id -> Chunk`` loaded from disk."""

    def __init__(self, chunks_dir: Path = DEFAULT_CHUNKS_DIR) -> None:
        self.chunks_dir = Path(chunks_dir)
        self._by_id: dict[str, Chunk] = {}
        self._loaded = False

    def load(self) -> "ChunkStore":
        """Scan the chunks directory and index every chunk by id."""
        if self._loaded:
            return self
        for f in sorted(self.chunks_dir.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Skipping unreadable chunk file %s: %s", f.name, exc)
                continue
            for c in data:
                try:
                    chunk = Chunk(**c)
                except Exception as exc:  # noqa: BLE001 - tolerate one bad record
                    logger.warning("Skipping malformed chunk in %s: %s", f.name, exc)
                    continue
                self._by_id[chunk.chunk_id] = chunk
        self._loaded = True
        logger.info("Loaded %d chunks from %s", len(self._by_id), self.chunks_dir)
        return self

    @property
    def size(self) -> int:
        return len(self._by_id)

    def ids(self) -> list[str]:
        """All known chunk ids in stable (sorted) order."""
        return sorted(self._by_id)

    def __contains__(self, chunk_id: str) -> bool:
        return chunk_id in self._by_id

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)

    def resolve(self, chunk_id: str) -> ChunkLookup | None:
        """Return a lightweight lookup (text + provenance) or ``None``."""
        chunk = self._by_id.get(chunk_id)
        if chunk is None:
            return None
        return ChunkLookup(
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            page_number=chunk.page_number,
            filename=chunk.filename,
        )

    def texts(self, chunk_ids: list[str]) -> dict[str, ChunkLookup]:
        """Resolve a set of chunk ids, skipping any that are unavailable."""
        out: dict[str, ChunkLookup] = {}
        for cid in chunk_ids:
            lookup = self.resolve(cid)
            if lookup is not None:
                out[cid] = lookup
        return out
