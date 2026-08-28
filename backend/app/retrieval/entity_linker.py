"""Map a natural-language question to entity names in the knowledge graph.

Phase 6 retrieval needs to figure out *which* entities in the graph are relevant
to a question. The full GraphRAG pipeline uses embeddings for this (Phase 8);
here we use a simple, transparent **keyword matcher** so we can exercise graph
retrieval end-to-end before vector search is wired in.

Matching is intentionally conservative and explainable: an entity is considered
present in the query if the whole (lower-cased) entity name appears as part of
the query, or if every significant token of the entity name appears in the query.
"""

from __future__ import annotations

import re

# Words too common to be meaningful when matching entity names.
_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "with",
    "is", "are", "was", "does", "how", "what", "why", "which", "that", "this",
    "it", "do", "their", "from", "by", "as", "at", "its", "using",
}

_STOPWORD_RE = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, _STOPWORDS)))


def _normalize(text: str) -> str:
    """Lowercase and collapse runs of non-alphanumeric chars to a space."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _significant_tokens(name: str) -> list[str]:
    """Return the meaningful (non-stopword) tokens of an entity/query."""
    tokens = _normalize(name).split()
    return [t for t in tokens if t not in _STOPWORDS]


def match_entities(entity_names: list[str], query: str) -> list[str]:
    """Return the subset of ``entity_names`` the ``query`` refers to.

    An entity matches if either:
      - its normalized name is a substring of the normalized query, or
      - every significant token of the entity name appears in the query
        (so "knowledge graph" matches a query containing the words
        "knowledge" and "graph" even if not adjacent).

    Results are returned in original, stable order.
    """
    norm_query = _normalize(query)
    query_tokens = set(_significant_tokens(query))

    matched: list[str] = []
    for name in entity_names:
        norm_name = _normalize(name)
        if not norm_name:
            continue
        if norm_name in norm_query:
            matched.append(name)
            continue
        name_tokens = _significant_tokens(name)
        if name_tokens and all(t in query_tokens for t in name_tokens):
            matched.append(name)
    return matched


async def fetch_entity_names(client) -> list[str]:
    """Return the distinct entity names currently in the graph.

    ``client`` is a graph client exposing ``run_query``; the query is defined in
    :mod:`app.retrieval.queries` so the Cypher stays out of this module.
    """
    from .queries import CYPHER_ALL_ENTITY_NAMES  # local import avoids cycles

    rows = await client.run_query(CYPHER_ALL_ENTITY_NAMES)
    names: list[str] = []
    for row in rows:
        name = row.get("name")
        if name:
            names.append(name)
    return names
