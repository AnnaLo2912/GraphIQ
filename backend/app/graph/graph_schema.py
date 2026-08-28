"""GraphIQ knowledge-graph schema definitions.

Phase 1 uses a tiny *manually constructed* knowledge graph to teach the core
concepts (nodes, relationships, properties, traversal, multi-hop) **before** any
AI or PDF processing is introduced.

The example graph:

    (:Person {name:"Albert Einstein"})
        -[:DEVELOPED]->
    (:Theory {name:"Theory of Relativity"})
        -[:INFLUENCED]->
    (:Field {name:"Modern Physics"})

Entity extraction (Phase 4) and the full Document/Chunk/Entity schema (Phase 5)
are layered on top later. Keeping the schema in one module makes it easy to
reason about and reuse.
"""

from __future__ import annotations

import re

# --- Node labels (Phase 1 teaching graph) ---
PERSON = "Person"
THEORY = "Theory"
FIELD = "Field"

# --- Relationship types ---
DEVELOPED = "DEVELOPED"
INFLUENCED = "INFLUENCED"

# A compact, declarative description of the example graph.
# Each node: (label, {properties}).
# Each relationship: (start key, rel type, end key).
EXAMPLE_NODES = [
    ("Person", {"name": "Albert Einstein"}),
    ("Theory", {"name": "Theory of Relativity"}),
    ("Field", {"name": "Modern Physics"}),
]

EXAMPLE_RELATIONSHIPS = [
    ("Albert Einstein", DEVELOPED, "Theory of Relativity"),
    ("Theory of Relativity", INFLUENCED, "Modern Physics"),
]

# Cypher to (re)create the example graph unconditionally.
# Using MERGE on the name property makes this idempotent: running it repeatedly
# does not create duplicate nodes/relationships.
CYPHER_SEED_EXAMPLE = """
MERGE (e:Person {name: 'Albert Einstein'})
MERGE (t:Theory {name: 'Theory of Relativity'})
MERGE (f:Field {name: 'Modern Physics'})
MERGE (e)-[:DEVELOPED]->(t)
MERGE (t)-[:INFLUENCED]->(f)
"""

# Cypher to remove only the Phase 1 example graph (by label + name).
CYPHER_CLEAR_EXAMPLE = """
MATCH (n)
WHERE (n:Person AND n.name = 'Albert Einstein')
   OR (n:Theory AND n.name = 'Theory of Relativity')
   OR (n:Field AND n.name = 'Modern Physics')
DETACH DELETE n
"""

# --- Phase 5: Document / Chunk / Entity graph ---
#
# Phase 4 extracts entities + relationships from each chunk. Phase 5 writes
# that into Neo4j as:
#
#   (:Document {document_id, filename})
#       -[:HAS_CHUNK]->
#   (:Chunk {chunk_id, page_number, chunk_index})
#       -[:MENTIONS]->
#   (:Entity {name})
#
# and, between entities, relationships whose *type* is the extracted relation
# (e.g. `-[:EXTENDS]->`, `-[:USES]->`). Using real relationship types keeps the
# graph idiomatic so Phase 6 retrieval can pattern-match on the type.
#
# NOTE ON SAFETY: relationship types are injected into the Cypher string (Cypher
# does not allow a relationship type as a bare parameter). We therefore **never**
# inject raw LLM text; `safe_relation_type()` validates the string against a
# strict pattern before it is formatted into any query.

DOCUMENT = "Document"
CHUNK = "Chunk"
ENTITY = "Entity"

HAS_CHUNK = "HAS_CHUNK"
MENTIONS = "MENTIONS"

# A relation label is only reusable if it is a safe Cypher relationship type:
# starts with a letter and contains only letters, digits and underscores.
RELATION_TYPE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def safe_relation_type(relation: str) -> str | None:
    """Return ``relation`` if it is safe to use as a Cypher relationship type.

    Returns ``None`` for anything that could not form a valid, injectable type
    (empty, contains spaces/punctuation, or starts with a digit). Callers must
    skip relationships that return ``None`` rather than fall back to raw input.
    """
    rel = relation.strip()
    if len(rel) > 64:
        return None
    if not RELATION_TYPE_RE.match(rel):
        return None
    return rel


# Write one chunk's extraction (document, chunk, entities, relationships) as an
# idempotent set of MERGE statements. Every entity name is passed as a
# parameter, never interpolated.
CYPHER_WRITE_EXTRACTION = """
MERGE (d:{DOCUMENT} {{document_id: $document_id}})
SET d.filename = $filename
MERGE (c:{CHUNK} {{chunk_id: $chunk_id}})
SET c.page_number = $page_number,
    c.chunk_index = $chunk_index
MERGE (d)-[:{HAS_CHUNK}]->(c)
WITH d, c
UNWIND $entities AS ename
MERGE (e:{ENTITY} {{name: ename}})
MERGE (c)-[:{MENTIONS}]->(e)
""".format(DOCUMENT=DOCUMENT, CHUNK=CHUNK, ENTITY=ENTITY, HAS_CHUNK=HAS_CHUNK, MENTIONS=MENTIONS)


def relationship_cypher(relation: str) -> str:
    """Return a Cypher query that MERGEs a ``relation`` between two entities.

    ``relation`` is the *relationship type* (e.g. ``EXTENDS``). It is formatted
    into the query only after passing :func:`safe_relation_type` — the raw value
    is never a string we don't trust. Raise ``ValueError`` on any unsafe value.
    """
    rel = safe_relation_type(relation)
    if rel is None:
        raise ValueError(f"Unsafe relationship type: {relation!r}")
    return (
        f"MERGE (src:{ENTITY} {{name: $source}})\n"
        f"MERGE (tgt:{ENTITY} {{name: $target}})\n"
        f"MERGE (src)-[:{rel}]->(tgt)"
    )


# --- Common teaching queries (Phase 1) ---

# Find all nodes and relationships radiating from a named entity (1 hop).
CYPHER_EGO_GRAPH = """
MATCH (a {name: $name})-[r]->(b)
RETURN a.name AS source, type(r) AS relation, b.name AS target, labels(b) AS target_label
"""

# Multi-hop traversal: paths of exactly length `hops` from a starting node.
# NOTE: Cypher does NOT allow a bare parameter for the variable-length hop
# count, so the integer bound is injected into the query string (safe here
# because the builder only ever inserts an int it controls). A variable-length
# relationship with no type is written `-[*1..2]->` (no colon before `*`).
CYPHER_MULTI_HOP = """
MATCH path = (a {{name: $name}})-[*1..{hops}]->(b)
RETURN [n IN nodes(path) | n.name] AS node_names,
       [r IN relationships(path) | type(r)] AS rel_names
"""

# Convenience: return every node and relationship in the graph as a flat list.
CYPHER_DUMP_ALL = """
MATCH (a)-[r]->(b)
RETURN a.name AS source, type(r) AS relation, b.name AS target
ORDER BY source
"""

# Count nodes by label.
CYPHER_COUNT_LABELS = """
MATCH (n)
RETURN labels(n) AS label, count(*) AS count
"""


# --- Phase 5 verification queries ---

# Every entity-to-entity relationship with its extracted type.
CYPHER_DUMP_ENTITY_GRAPH = """
MATCH (a:{ENTITY})-[r]->(b:{ENTITY})
WHERE type(r) <> '{MENTIONS}'
RETURN a.name AS source, type(r) AS relation, b.name AS target
ORDER BY source
""".format(ENTITY=ENTITY, MENTIONS=MENTIONS)

# Fold the entity-entity relationships into an undirected edge list so we can
# report distinct connections (regardless of direction) for stats.
CYPHER_ENTITY_EDGE_STATS = """
MATCH (a:{ENTITY})-[r]->(b:{ENTITY})
WHERE type(r) <> '{MENTIONS}'
WITH toLower(a.name) AS x, toLower(b.name) AS y
RETURN count(*) AS edges
""".format(ENTITY=ENTITY, MENTIONS=MENTIONS)

# Count how many distinct entities appear in the graph.
CYPHER_COUNT_ENTITIES = """
MATCH (e:{ENTITY})
RETURN count(e) AS entities
""".format(ENTITY=ENTITY)

# Count how many distinct relationship types were created (e.g. EXTENDS, USES).
CYPHER_COUNT_RELATION_TYPES = """
MATCH ()-[r]->(:{ENTITY})
WHERE type(r) <> '{MENTIONS}'
RETURN collect(DISTINCT type(r)) AS types
""".format(ENTITY=ENTITY, MENTIONS=MENTIONS)
