"""Retrieval and answer-quality metrics (Phase 13).

All functions here are pure so the benchmark is reproducible and testable:

- ``score_retrieval``  — Hit@k and recall of gold items for one question,
- ``score_ranking``    — Precision@k and MRR of the returned items,
- ``faithfulness``     — fraction of answer content words supported by the
  retrieved context (lexical grounding; no external LLM judge),
- ``aggregate``        — means over per-question rows for one mode.

Definitions (also shown in the UI):

- **Hit@k**    1.0 if *any* gold item was found in the top-k retrieval, else 0.
- **Recall**   fraction of gold items found in the top-k retrieval.
- **Precision@k** fraction of the *returned* top-k items that hit a gold
  target. The denominator is the number of items actually returned (capped at
  k), so a mode returning fewer than k items is not penalised for it.
- **MRR**      reciprocal rank of the first relevant returned item (1/rank);
  0 when nothing relevant was returned. Rewards putting gold evidence first.
- **Faithfulness** fraction of the answer's content words that also appear in
  the retrieved context. 1.0 means every content word is grounded in evidence.
"""

from __future__ import annotations

import re
from typing import Iterable, Sequence

# Small stopword set: function words are not claims, so they neither help nor
# hurt a faithfulness score.
_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "than", "that", "this",
    "these", "those", "is", "are", "was", "were", "be", "been", "being", "do",
    "does", "did", "has", "have", "had", "will", "would", "can", "could",
    "should", "may", "might", "must", "not", "no", "so", "as", "of", "to",
    "in", "on", "at", "by", "for", "with", "from", "into", "about", "it",
    "its", "their", "there", "here", "when", "where", "which", "who", "whom",
    "what", "how", "why", "all", "any", "each", "every", "some", "such",
    "only", "also", "more", "most", "other", "others", "between", "through",
    "during", "before", "after", "above", "below", "up", "down", "out", "off",
    "over", "under", "again", "further", "once", "because", "until", "while",
    "you", "your", "we", "our", "us", "they", "them", "he", "she", "his",
    "her", "i", "me", "my", "mine", "who", "whom", "own", "same", "too",
    "very", "just", "against", "above", "both", "whether", "yet", "within",
    "without", "per", "via", "among", "amongst", "along", "across", "one",
    "two", "first", "second", "new", "used", "using", "use", "based",
}

_WORD_RE = re.compile(r"[a-z0-9]+")

# Minimum content-word length;1-char tokens are noise from hyphenation.
_MIN_TOKEN_LEN = 3


def _content_words(text: str) -> list[str]:
    return [
        w for w in _WORD_RE.findall(text.lower())
        if len(w) >= _MIN_TOKEN_LEN and w not in _STOPWORDS
    ]


def _finds(gold: str, retrieved: str) -> bool:
    """True when ``gold`` is found inside ``retrieved`` (case-insensitive).

    Accepts containment in either direction so "RAG" matches "RAG systems"
    and vice versa.
    """
    g = gold.strip().lower()
    r = retrieved.strip().lower()
    if not g or not r:
        return False
    return g in r or r in g


def score_retrieval(
    gold_items: Sequence[str],
    retrieved_items: Sequence[str],
) -> tuple[float, float]:
    """Return ``(hit_at_k, recall)`` for one question.

    ``gold_items``   what should have been retrieved (entities or terms).
    ``retrieved_items`` what the mode actually returned for top-k.
    """
    if not gold_items:
        return 0.0, 0.0
    found = sum(
        1 for gold in gold_items
        if any(_finds(gold, got) for got in retrieved_items)
    )
    hit = 1.0 if found else 0.0
    recall = found / len(gold_items)
    return hit, recall


def score_ranking(
    gold_items: Sequence[str],
    retrieved_items: Sequence[str],
    k: int | None = None,
) -> tuple[float, float]:
    """Return ``(precision_at_k, mrr)`` for one question.

    ``gold_items``     what should have been retrieved (entities or terms).
    ``retrieved_items`` what the mode actually returned, best-ranked first.
    ``k``              only the first ``k`` returned items are considered
                       (``None`` = all of them).

    - Precision@k = relevant returned items / items actually returned
      (denominator capped at ``k`` — see the module docstring).
    - MRR = 1 / rank of the first relevant returned item, else 0.
    """
    if not gold_items:
        return 0.0, 0.0
    considered = list(retrieved_items) if k is None else list(retrieved_items[:k])
    if not considered:
        return 0.0, 0.0
    relevant = [
        1 if any(_finds(gold, item) for gold in gold_items) else 0
        for item in considered
    ]
    precision = sum(relevant) / len(considered)
    mrr = 0.0
    for rank, is_relevant in enumerate(relevant, start=1):
        if is_relevant:
            mrr = 1.0 / rank
            break
    return precision, mrr


def faithfulness(answer: str, context_texts: Iterable[str]) -> float:
    """Fraction of the answer's content words present in the retrieved context.

    Returns 0.0 for an empty answer. An empty context can never support an
    answer, so that is 0.0 as well (unless the answer has no content words).
    """
    answer_words = _content_words(answer or "")
    if not answer_words:
        return 0.0
    context_words: set[str] = set()
    for text in context_texts:
        context_words.update(_content_words(text))
    if not context_words:
        return 0.0
    supported = sum(1 for w in answer_words if w in context_words)
    return supported / len(answer_words)


def _optional_mean(rows: Sequence[dict], key: str) -> float | None:
    """Mean of ``key`` over rows that carry it; ``None`` when none do.

    Keeps ``aggregate`` backward-compatible with result files written before
    precision/MRR existed (their rows simply lack the keys).
    """
    values = [r[key] for r in rows if r.get(key) is not None]
    return sum(values) / len(values) if values else None


def aggregate(rows: Sequence[dict]) -> dict:
    """Aggregate per-question rows for a single mode into run-level metrics.

    Each row needs ``hit``, ``recall``, ``latency_ms`` and may carry
    ``precision``, ``mrr`` and ``faithfulness`` (``None`` when generation was
    skipped → excluded from the mean instead of dragged to zero).
    """
    if not rows:
        return {
            "hit_at_k": 0.0,
            "recall": 0.0,
            "precision": None,
            "mrr": None,
            "faithfulness": None,
            "avg_latency_ms": 0.0,
            "n_questions": 0,
        }
    n = len(rows)
    faith_values = [r["faithfulness"] for r in rows if r.get("faithfulness") is not None]
    return {
        "hit_at_k": sum(r["hit"] for r in rows) / n,
        "recall": sum(r["recall"] for r in rows) / n,
        "precision": _optional_mean(rows, "precision"),
        "mrr": _optional_mean(rows, "mrr"),
        "faithfulness": (
            sum(faith_values) / len(faith_values) if faith_values else None
        ),
        "avg_latency_ms": sum(r["latency_ms"] for r in rows) / n,
        "n_questions": n,
    }
