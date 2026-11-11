"""Entity and relationship extraction using the local LLM (Gemma 3 4B / Ollama).

For each chunk we ask the model to identify the entities (concepts, methods,
papers, people) and the relationships between them, returned as JSON. This is
the content that later gets written into the Neo4j knowledge graph (Phase 5).

We deliberately handle the messy realities of LLM output:

- structured prompting with a clear JSON schema
- robust JSON parsing (code fences / surrounding text)
- validation and coercion into Pydantic models
- re-prompt once if the output is malformed
- entity/relationship normalization
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from pydantic import ValidationError

from .models import ChunkExtraction, ExtractedRelationship
from .ollama_client import OllamaClient, OllamaError

logger = logging.getLogger("graphiq.llm")

SYSTEM_PROMPT = (
    "You are a precise information-extraction engine for research papers. "
    "You extract named entities (concepts, methods, models, papers, authors, "
    "datasets) and the relationships between them. "
    "Return ONLY valid JSON. No explanations, no markdown, no code fences."
)

EXAMPLE_JSON = (
    '{"entities": ["GraphRAG", "Knowledge Graph", "RAG"], '
    '"relationships": ['
    '{"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"}, '
    '{"source": "GraphRAG", "relation": "USES", "target": "Knowledge Graph"}]}'
)

USER_TEMPLATE = """Extract entities and relationships from the research-paper text below.

Rules:
- "entities" must be an array of unique entity names (strings).
- "relationships" must be an array of objects with exactly "source", "relation", "target".
- Every source/target in a relationship must also appear as an entity.
- Only extract what is actually stated in the text. Do not invent facts.
- Extract only meaningful multi-character names: concepts, methods, models,
  datasets, papers, metrics, organizations.
- Do NOT extract single letters, math symbols/variables (A, x, phi, E*),
  punctuation-only strings, or sentence fragments as entities.

Respond with JSON in exactly this shape:
{example}

TEXT:
"{chunk}"
"""


def build_user_prompt(chunk: str) -> str:
    return USER_TEMPLATE.format(example=EXAMPLE_JSON, chunk=chunk)


def normalize_entity(name: str) -> str:
    """Normalise an entity name: collapse whitespace and trim quotes."""
    name = name.strip().strip("\"'\u201c\u201d")
    name = re.sub(r"\s+", " ", name)
    return name


def is_valid_entity(name: str) -> bool:
    """Reject noise entities the LLM often emits from math-heavy paper text.

    Drops single letters (``A``, ``x``), pure-symbol / math fragments
    (``#{ a | \u03d5}``, ``E*``, ``D(\u00b7)``), and other too-short tokens that
    match almost any query as a substring. Keeps meaningful multi-character
    names (concepts, methods, models, datasets) and legitimate short acronyms
    of 2+ alphanumeric characters (``RAG``, ``EM``, ``AR``).
    """
    if not name or not name.strip():
        return False
    stripped = name.strip()
    # Must contain at least one alphanumeric character.
    if not any(c.isalnum() for c in stripped):
        return False
    # Count alphanumeric characters; require at least 2.
    alnum = sum(1 for c in stripped if c.isalnum())
    if alnum < 2:
        return False
    # Mostly punctuation/symbols (e.g. "#{ a | \u03d5}", "D(\u00b7)", "E\u2217"): keep only
    # if alphanumeric characters dominate or the name is a short clean token.
    non_alnum = sum(1 for c in stripped if not c.isalnum() and not c.isspace())
    if non_alnum > 0 and alnum < 3 and non_alnum >= alnum:
        return False
    # Multi-token names where every token is a single letter ("A B") are noise.
    tokens = re.findall(r"[A-Za-z0-9]+", stripped)
    if tokens and all(len(t) == 1 for t in tokens) and len(tokens) <= 3:
        return False
    return True


def normalize_relation(relation: str) -> str:
    """Normalise a relationship type: uppercase, spaces -> underscores."""
    relation = relation.strip().upper()
    relation = re.sub(r"\s+", "_", relation)
    # collapse any accidental double underscores or leading/trailing
    relation = re.sub(r"_+", "_", relation).strip("_")
    return relation


def _parse_json_object(response: str) -> dict[str, Any]:
    """Extract a JSON object from the model response.

    Tries direct parsing first; falls back to grabbing the region between the
    first ``{`` and last ``}`` (handles prose/code fences around the JSON).
    """
    text = response.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text)
    text = text.strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fall back to the largest {...} span.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    raise ValueError("No valid JSON object found in model output")


def _validate(data: dict[str, Any]) -> tuple[list[str], list[ExtractedRelationship]]:
    """Coerce the parsed dict into entities + relationships, skipping junk."""
    raw_entities = data.get("entities", [])
    raw_relationships = data.get("relationships", [])

    entities: list[str] = []
    seen: set[str] = set()
    for e in raw_entities:
        if isinstance(e, str):
            name = normalize_entity(e)
            if name and name.lower() not in seen and is_valid_entity(name):
                entities.append(name)
                seen.add(name.lower())

    relationships: list[ExtractedRelationship] = []
    for r in raw_relationships:
        if not isinstance(r, dict):
            continue
        try:
            rel = ExtractedRelationship(
                source=normalize_entity(str(r.get("source", ""))),
                relation=normalize_relation(str(r.get("relation", ""))),
                target=normalize_entity(str(r.get("target", ""))),
            )
        except (ValidationError, TypeError, ValueError):
            logger.warning("Skipping malformed relationship: %r", r)
            continue
        # Drop relationships whose endpoints are noise (single letters, math).
        if not (is_valid_entity(rel.source) and is_valid_entity(rel.target)):
            continue
        if rel.source and rel.relation and rel.target:
            # ensure endpoint entities are in the list
            for name in (rel.source, rel.target):
                n = normalize_entity(name)
                if n and n.lower() not in seen and is_valid_entity(n):
                    entities.append(n)
                    seen.add(n.lower())
            relationships.append(rel)

    # Deduplicate relationships (same triple).
    unique_rels: list[ExtractedRelationship] = []
    rel_key: set[str] = set()
    for r in relationships:
        key = (r.source.lower(), r.relation, r.target.lower())
        if key not in rel_key:
            rel_key.add(key)
            unique_rels.append(r)

    return entities, unique_rels


async def extract_from_text(
    client: OllamaClient,
    chunk_text: str,
    *,
    retries: int = 1,
    temperature: float = 0.0,
) -> tuple[list[str], list[ExtractedRelationship]]:
    """Ask the LLM to extract entities/relationships from ``chunk_text``.

    Returns ``(entities, relationships)``. If the model returns unusable output
    after retries, returns empty lists (the caller may log/record the failure).
    """
    response = await client.generate(
        build_user_prompt(chunk_text),
        format="json",
        temperature=temperature,
        num_predict=512,
        system=SYSTEM_PROMPT,
    )

    for attempt in range(retries + 1):
        try:
            data = _parse_json_object(response)
            entities, relationships = _validate(data)
            return entities, relationships
        except (ValueError, ValidationError) as exc:
            logger.warning("Malformed LLM JSON (attempt %d): %s", attempt, exc)
            if attempt < retries:
                # Re-prompt asking strictly for JSON.
                response = await client.generate(
                    f'Output ONLY the JSON. Fix any issue. Response so far: "{response[:500]}"',
                    format="json",
                    temperature=0.0,
                    num_predict=512,
                    system="Return ONLY a single valid JSON object. No extra text.",
                )
            else:
                return [], []

    return [], []


async def extract_chunk(client: OllamaClient, chunk: Any) -> ChunkExtraction:
    """Extract from an existing ``Chunk`` model and attach provenance."""
    entities, relationships = await extract_from_text(client, chunk.text)
    return ChunkExtraction(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        page_number=chunk.page_number,
        entities=entities,
        relationships=relationships,
    )


# Re-export for convenience / error type used by callers.
__all__ = [
    "OllamaClient",
    "OllamaError",
    "build_user_prompt",
    "extract_from_text",
    "extract_chunk",
    "is_valid_entity",
    "normalize_entity",
    "normalize_relation",
    "SYSTEM_PROMPT",
    "EXAMPLE_JSON",
]
