"""Build the grounded generation prompt for GraphRAG.

Generation gets the question, the retrieved subgraph (entity-entity edges), and
the supporting chunk passages. We format these into a system + user prompt with
citation markers so the model can (a) stay grounded in the evidence and
(b) point to the sources it used.
"""

from __future__ import annotations

from ..retrieval.models import ChunkEvidence, GraphTriple

# System prompt tells the model to answer only from the provided evidence and to
# cite source ids when it uses them.
SYSTEM_PROMPT = (
    "You are a research assistant answering questions about a corpus of papers "
    "on Retrieval-Augmented Generation (RAG) and graph-based RAG. "
    "Answer using ONLY the evidence provided (the knowledge-graph relationships "
    "and the cited passages). "
    "If the evidence does not contain the answer, say so plainly instead of "
    "guessing. "
    "Be specific and concrete: quote or paraphrase the actual findings, methods, "
    "and numbers from the passages rather than giving generic definitions. "
    "When you rely on a specific passage, cite it as [Chunk <chunk_id>]."
)


def _format_edges(edges: list[GraphTriple]) -> str:
    if not edges:
        return "  (no direct relationships found)"
    lines = [
        f"  ({e.source}) -[{e.relation}]-> ({e.target})" for e in edges
    ]
    return "\n".join(lines)


def _format_passages(evidence: list[ChunkEvidence], texts: dict[str, str]) -> str:
    """Format evidence chunks with their resolved text, one per cited block."""
    if not evidence:
        return "  (no supporting passages retrieved)"
    blocks: list[str] = []
    for ev in evidence:
        text = texts.get(ev.chunk_id, "").strip()
        if not text:
            continue
        blocks.append(f"[Chunk {ev.chunk_id} | {ev.filename} p.{ev.page_number}]\n{text}")
    if not blocks:
        return "  (no supporting passage text available)"
    return "\n\n".join(blocks)


def build_generation_prompt(
    question: str,
    edges: list[GraphTriple],
    evidence: list[ChunkEvidence],
    texts: dict[str, str],
) -> tuple[str, str]:
    """Return ``(system_prompt, user_prompt)`` for the generation call."""
    user_prompt = f"""Question: {question}

Relevant knowledge-graph relationships:
{_format_edges(edges)}

Relevant passages from the corpus:
{_format_passages(evidence, texts)}

Answer the question based on the evidence above. Structure your answer:
1. Start with a direct one-sentence answer to the question.
2. Then give 2-5 supporting sentences with the concrete details from the
   passages (methods, findings, comparisons, numbers).
3. Cite each passage you use as [Chunk <chunk_id>].
Do not pad with generic background the evidence does not support."""
    return SYSTEM_PROMPT, user_prompt
