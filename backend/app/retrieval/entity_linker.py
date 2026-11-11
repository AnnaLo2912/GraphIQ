"""Map a natural-language question to entity names in the knowledge graph.

Phase 6 retrieval needs to figure out *which* entities in the graph are relevant
to a question. The full GraphRAG pipeline uses embeddings for this (Phase 8);
here we use a simple, transparent **keyword matcher** so we can exercise graph
retrieval end-to-end before vector search is wired in.

Matching rules (explainable, no embeddings):

- Noise entities (single letters, math symbols — see :func:`is_valid_entity`)
  are never matched.
- An entity matches when its name appears in the query on **word boundaries**
  (so "A" does not match inside "GraphRAG"), or when every significant token of
  the entity name appears as a whole token in the query.
- Matches are **ranked by relevance**: whole-name hits beat token hits, longer
  / more specific names rank above short ones, so real concepts surface first.
"""

from __future__ import annotations

import re

# Reuse the noise-entity predicate from extraction so both ends agree.
from app.llm.extraction import is_valid_entity

# Words too common to be meaningful when matching entity names.
_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "with",
    "is", "are", "was", "does", "how", "what", "why", "which", "that", "this",
    "it", "do", "their", "from", "by", "as", "at", "its", "using",
}

_STOPWORD_RE = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, _STOPWORDS)))

# Too generic to be useful as a standalone entity match (they appear in almost
# any technical question). They may still match as part of a multi-word name
# (e.g. "RAG systems").
_GENERIC_ONLY = {
    "system", "systems", "method", "methods", "model", "models",
    "approach", "approaches", "technique", "techniques", "task", "tasks",
    "data", "result", "results", "paper", "papers", "study", "studies",
}


def _normalize(text: str) -> str:
    """Lowercase and collapse runs of non-alphanumeric chars to a space."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _significant_tokens(name: str) -> list[str]:
    """Return the meaningful (non-stopword) tokens of an entity/query."""
    tokens = _normalize(name).split()
    return [t for t in tokens if t not in _STOPWORDS]


def _score_entity(name: str, norm_query: str, query_tokens: set[str]) -> int:
    """Return a relevance score for ``name`` against the query (0 = no match).

    Higher is better. Whole-name word-boundary hits score highest; matching via
    all significant tokens scores lower; longer / more specific names win ties.
    """
    if not is_valid_entity(name):
        return 0

    norm_name = _normalize(name)
    if not norm_name:
        return 0

    name_tokens = _significant_tokens(name)
    if not name_tokens:
        return 0

    # A single generic word ("systems", "models") is not a useful match on its
    # own; only allow it when the entity is multi-word (e.g. "RAG systems").
    if len(name_tokens) == 1 and name_tokens[0] in _GENERIC_ONLY:
        return 0

    # 1) Whole-name match on word boundaries in the normalized query.
    #    (norm_query is space-separated tokens, so pad with spaces.)
    padded_query = f" {norm_query} "
    padded_name = f" {norm_name} "
    if padded_name in padded_query:
        # Longer names are more specific → rank higher.
        return 100 + min(len(norm_name), 50)

    # 2) Every significant token of the name appears as a whole token.
    if all(t in query_tokens for t in name_tokens):
        return 50 + min(sum(len(t) for t in name_tokens), 50)

    return 0


def match_entities(entity_names: list[str], query: str) -> list[str]:
    """Return the subset of ``entity_names`` the ``query`` refers to, ranked.

    Ranking (best first):
      - whole-name word-boundary matches before loose token matches,
      - longer / more specific entity names before short ones,
      - original order as a stable tie-break.
    """
    norm_query = _normalize(query)
    query_tokens = set(_significant_tokens(query))

    scored: list[tuple[int, int, str]] = []
    seen_lower: set[str] = set()
    for idx, name in enumerate(entity_names):
        score = _score_entity(name, norm_query, query_tokens)
        if score > 0:
            # Case-variant dedup: keep only the first (best-ranked) spelling.
            lower = name.lower()
            if lower in seen_lower:
                continue
            seen_lower.add(lower)
            # Negate idx so ties keep the original (alphabetical) order.
            scored.append((-score, idx, name))

    scored.sort()
    return [name for _, _, name in scored]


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
        if name and is_valid_entity(name):
            names.append(name)
    return names
