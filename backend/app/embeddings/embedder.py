"""Phase 8 — text embeddings for the corpus chunks.

Wraps ``sentence-transformers`` behind a small interface. The model is loaded
lazily on first use so importing this module stays cheap (and tests can inject
a fake encoder without ever downloading a model).
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Sequence

from ..config.settings import settings

logger = logging.getLogger("graphiq.embeddings")


class Embedder:
    """Embeds texts with a sentence-transformers model (or a fake encoder)."""

    def __init__(
        self,
        model_name: str | None = None,
        encoder: Any | None = None,
        device: str | None = None,
    ) -> None:
        self.model_name = model_name or settings.embedding_model
        self.device = device
        self._encoder = encoder

    @property
    def encoder(self) -> Any:
        """Lazily construct (and cache) the sentence-transformers model."""
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model %s", self.model_name)
            kwargs = {"device": self.device} if self.device else {}
            self._encoder = SentenceTransformer(self.model_name, **kwargs)
        return self._encoder

    @property
    def dimension(self) -> int:
        """Vector dimensionality of the loaded model."""
        if self._encoder is not None and hasattr(self._encoder, "get_sentence_embedding_dimension"):
            dim = self._encoder.get_sentence_embedding_dimension()
            if dim:
                return int(dim)
        return settings.embedding_dim

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of texts into vectors."""
        if not texts:
            return []
        vectors = self.encoder.encode(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [[float(x) for x in row] for row in vectors]

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        return self.embed_texts([text])[0]


def batched(items: Sequence[Any], size: int) -> Iterable[Sequence[Any]]:
    """Yield fixed-size slices of ``items`` (for bounded-memory indexing)."""
    for start in range(0, len(items), size):
        yield items[start : start + size]
