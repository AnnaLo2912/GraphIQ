"""Graph traversal helpers and the extracted-graph writer.

Traversal functions (ego graph, multi-hop, dump, counts) run against a live
Neo4j client for exploration/debugging. The ``write_*`` functions build the
Document/Chunk/Entity graph from Phase 4 extraction output.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from .neo4j_client import Neo4jClient
from . import graph_schema as schema
from app.llm.extraction import is_valid_entity

logger = logging.getLogger("graphiq.graph")


async def dump_all(client: Neo4jClient) -> list[dict[str, Any]]:
    """Return every (source, relation, target) triple currently in reach."""
    return await client.run_query(schema.CYPHER_DUMP_ALL)


async def count_labels(client: Neo4jClient) -> list[dict[str, Any]]:
    """Return node counts grouped by label."""
    return await client.run_query(schema.CYPHER_COUNT_LABELS)


async def ego_graph(client: Neo4jClient, name: str) -> list[dict[str, Any]]:
    """1-hop neighbourhood around ``name``: directly connected nodes + relations."""
    return await client.run_query(schema.CYPHER_EGO_GRAPH, {"name": name})


async def multi_hop(client: Neo4jClient, name: str, hops: int) -> list[dict[str, Any]]:
    """Traverse up to ``hops`` relationships from ``name`` and return the paths.

    ``hops`` is an integer we control, so formatting it into the Cypher string is
    safe (Cypher does not allow a bare parameter for path-length bounds).
    """
    query = schema.CYPHER_MULTI_HOP.format(hops=int(hops))
    return await client.run_query(query, {"name": name})


# --- Phase 5: build the extracted Document/Chunk/Entity graph ---


def _chunk_index_from_id(chunk_id: str) -> int | None:
    """Pull the trailing ``-NNNNN`` suffix off a chunk_id as an int, if present."""
    m = re.search(r"-(\d+)$", chunk_id)
    return int(m.group(1)) if m else None


async def write_extraction_record(
    client: Neo4jClient, record: dict[str, Any]
) -> int:
    """Write one extraction record into the graph; return number of relationships.

    ``record`` is a dict from an extraction JSON file:
      {chunk_id, document_id, filename, page_number,
       entities: [str], relationships: [{source, relation, target}]}

    Uses MERGE throughout so the build is idempotent (safe to re-run). Each
    relationship's *type* is validated by :func:`relationship_cypher`; records
    whose relationship type is unsafe are skipped, never interpolated raw.
    """
    chunk_index = record.get("chunk_index") or _chunk_index_from_id(record["chunk_id"])

    # Drop noise entities (single letters, math symbols) before writing so the
    # graph only contains meaningful names even from older extraction runs.
    entities = [e for e in record.get("entities", []) if is_valid_entity(e)]

    write_params = {
        "document_id": record["document_id"],
        "filename": record.get("filename", ""),
        "chunk_id": record["chunk_id"],
        "page_number": record.get("page_number", 0),
        "chunk_index": chunk_index,
        "entities": entities,
    }
    await client.run_write(schema.CYPHER_WRITE_EXTRACTION, write_params)

    written = 0
    for rel in record.get("relationships", []):
        source = rel.get("source", "").strip()
        relation = rel.get("relation", "").strip()
        target = rel.get("target", "").strip()
        if not (source and relation and target):
            continue
        # Skip relationships whose endpoints are noise.
        if not (is_valid_entity(source) and is_valid_entity(target)):
            continue
        try:
            query = schema.relationship_cypher(relation)
        except ValueError:
            # Unsafe/invalid relation type from the model: skip, don't inject.
            logger.warning("Skipping relationship with unsafe type %r", relation)
            continue
        await client.run_write(query, {"source": source, "target": target})
        written += 1
    return written


async def write_extractions(
    client: Neo4jClient, records: list[dict[str, Any]]
) -> dict[str, int]:
    """Write a list of extraction records; return per-record relationship counts.

    Consecutive records are sent to the DB one at a time for clarity, but the
    whole call is idempotent, so re-running after a failure is safe.
    """
    counts: list[int] = []
    for record in records:
        counts.append(await write_extraction_record(client, record))
    return {"chunks": len(records), "relationships": sum(counts)}


async def count_entities(client: Neo4jClient) -> int:
    """Return the number of distinct entities in the graph."""
    rows = await client.run_query(schema.CYPHER_COUNT_ENTITIES)
    return int(rows[0]["entities"]) if rows else 0


async def dump_entity_graph(client: Neo4jClient) -> list[dict[str, Any]]:
    """Return every entity-entity relationship triple in the extracted graph."""
    return await client.run_query(schema.CYPHER_DUMP_ENTITY_GRAPH)


async def relation_types(client: Neo4jClient) -> list[str]:
    """Return the list of distinct relationship types created by extraction."""
    rows = await client.run_query(schema.CYPHER_COUNT_RELATION_TYPES)
    return rows[0]["types"] if rows else []
