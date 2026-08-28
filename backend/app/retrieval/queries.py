"""Cypher for Phase 6 graph retrieval.

These queries operate on the Phase 5 Document/Chunk/Entity graph. Entity *names*
and chunk ids are always passed as parameters; the only strings interpolated into
Cypher here are the fixed labels (via ``.format`` with module constants), never
user- or LLM-supplied text.
"""

from __future__ import annotations

from app.graph import graph_schema as schema

# Every entity name currently in the graph (for query->entity matching).
CYPHER_ALL_ENTITY_NAMES = (
    f"MATCH (e:{schema.ENTITY}) RETURN e.name AS name ORDER BY e.name"
)

# 1-hop neighbourhood: for every matched entity, its outgoing relationships to
# other entities, plus the same again for matched entities appearing as a target.
CYPHER_ENTITY_NEIGHBORS = (
    f"""
    MATCH (a:{schema.ENTITY})-[r]->(b:{schema.ENTITY})
    WHERE a.name IN $entities AND type(r) <> '{schema.MENTIONS}'
    RETURN DISTINCT a.name AS source, type(r) AS relation, b.name AS target
    """
)

# Multi-hop expansion up to `hops` from the matched entities. The hop bound is an
# integer we control, so it is interpolated safely (Cypher disallows a bare
# parameter for path-length bounds). We only follow entity-to-entity edges.
CYPHER_ENTITY_EXPANSION = (
    f"""
    MATCH path = (start:{schema.ENTITY})-[r*1..{{hops}}]->(b:{schema.ENTITY})
    WHERE start.name IN $entities
    RETURN b.name AS target
    """
)

# Chunks that mention the matched entities (grounding evidence). Chunk carries no
# filename (the owning Document does); filename is resolved separately via
# CYPHER_DOCUMENT_FOR_CHUNK.
CYPHER_EVIDENCE_CHUNKS = (
    f"""
    MATCH (c:{schema.CHUNK})-[:{schema.MENTIONS}]->(e:{schema.ENTITY})
    WHERE e.name IN $entities
    RETURN DISTINCT c.chunk_id AS chunk_id, c.page_number AS page_number,
                    e.name AS entity
    """
)

# Resolve filenames for a set of chunk ids (Chunk carries no filename; the
# owning Document does). Returned so evidence can be attributed to a source doc.
CYPHER_DOCUMENT_FOR_CHUNK = (
    f"""
    MATCH (d:{schema.DOCUMENT})-[:{schema.HAS_CHUNK}]->(c:{schema.CHUNK})
    WHERE c.chunk_id IN $chunk_ids
    RETURN c.chunk_id AS chunk_id, d.filename AS filename
    """
)
