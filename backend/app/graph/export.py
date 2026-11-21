"""Graph statistics + graph export for the API (Phase 11).

Three queries power the Dashboard and the Knowledge Graph page:

- :func:`graph_stats`     — node/relationship counts for the stat cards,
- :func:`export_graph`    — the whole Document/Chunk/Entity graph (capped) for
  React Flow,
- :func:`focused_graph`   — the neighbourhood around one question (used by the
  "Focus" box on the Knowledge Graph page).

Cypher here only ever returns existing graph structure; no user text is
interpolated into any query.
"""

from __future__ import annotations

import logging
from typing import Any

from app.graph import graph_schema as schema

from ..retrieval.graph_retriever import retrieve_graph
from ..retrieval.models import GraphRetrievalResult

logger = logging.getLogger("graphiq.graph")

# Counts by label + total relationships, in one round trip each.
CYPHER_LABEL_COUNTS = """
MATCH (n)
WITH coalesce(labels(n)[0], 'Unknown') AS label, count(*) AS count
RETURN label, count
"""

CYPHER_COUNT_RELATIONSHIPS = """
MATCH ()-[r]->()
RETURN count(r) AS relationships
"""

# Entity-to-entity relationships only (the "knowledge" edges, excluding
# Document->Chunk->Entity provenance edges).
CYPHER_COUNT_ENTITY_RELATIONSHIPS = """
MATCH (a:{ENTITY})-[r]->(b:{ENTITY})
WHERE type(r) <> '{MENTIONS}'
RETURN count(r) AS relationships
""".format(ENTITY=schema.ENTITY, MENTIONS=schema.MENTIONS)

# Graph nodes capped so the browser can render them. Ordered Document ->
# Entity -> Chunk so the cap always keeps the papers and the entity network
# (the interesting part of the KG) before the bulkier chunk provenance nodes.
CYPHER_ALL_NODES = """
MATCH (n)
WHERE n:{DOCUMENT} OR n:{CHUNK} OR n:{ENTITY}
RETURN elementId(n) AS eid,
       labels(n)[0] AS type,
       coalesce(n.name, n.filename, n.chunk_id, elementId(n)) AS label
ORDER BY CASE labels(n)[0]
             WHEN '{DOCUMENT}' THEN 0
             WHEN '{ENTITY}' THEN 1
             ELSE 2
         END, label
LIMIT $limit
""".format(DOCUMENT=schema.DOCUMENT, CHUNK=schema.CHUNK, ENTITY=schema.ENTITY)

CYPHER_ALL_EDGES = """
MATCH (a)-[r]->(b)
WHERE elementId(a) IN $eids AND elementId(b) IN $eids
RETURN elementId(a) AS source_eid, elementId(b) AS target_eid, type(r) AS relation
ORDER BY CASE WHEN a:{ENTITY} AND b:{ENTITY} THEN 0 ELSE 1 END, relation
LIMIT $limit
""".format(ENTITY=schema.ENTITY)

# Named nodes for the focused export (entities by name, chunks by id).
CYPHER_NAMED_NODES = """
MATCH (n)
WHERE (n:{ENTITY} AND n.name IN $entity_names)
   OR (n:{CHUNK} AND n.chunk_id IN $chunk_ids)
RETURN elementId(n) AS eid, labels(n)[0] AS type,
       coalesce(n.name, n.chunk_id) AS label
""".format(ENTITY=schema.ENTITY, CHUNK=schema.CHUNK)

CYPHER_DOCUMENT_NODES_FOR_CHUNKS = """
MATCH (d:{DOCUMENT})-[:{HAS_CHUNK}]->(c:{CHUNK})
WHERE c.chunk_id IN $chunk_ids
RETURN elementId(d) AS eid, d.filename AS label, c.chunk_id AS chunk_id
""".format(DOCUMENT=schema.DOCUMENT, CHUNK=schema.CHUNK, HAS_CHUNK=schema.HAS_CHUNK)

CYPHER_PROVENANCE_EDGES = """
MATCH (d:{DOCUMENT})-[:{HAS_CHUNK}]->(c:{CHUNK})
WHERE c.chunk_id IN $chunk_ids
RETURN elementId(d) AS source_eid, elementId(c) AS target_eid, '{HAS_CHUNK}' AS relation
""".format(DOCUMENT=schema.DOCUMENT, CHUNK=schema.CHUNK, HAS_CHUNK=schema.HAS_CHUNK)

CYPHER_MENTIONS_EDGES = """
MATCH (c:{CHUNK})-[:{MENTIONS}]->(e:{ENTITY})
WHERE c.chunk_id IN $chunk_ids
RETURN elementId(c) AS source_eid, elementId(e) AS target_eid, '{MENTIONS}' AS relation
""".format(CHUNK=schema.CHUNK, ENTITY=schema.ENTITY, MENTIONS=schema.MENTIONS)


# Sample of 25 connected relationships for clean default visualization (Neo4j Bloom style)
CYPHER_SAMPLE_CONNECTED = """
MATCH (a)-[r]->(b)
WHERE NOT type(r) = '{HAS_CHUNK}'
RETURN elementId(a) AS s_id,
       coalesce(a.name, a.filename, a.chunk_id, elementId(a)) AS s_label,
       labels(a)[0] AS s_type,
       properties(a) AS s_props,
       elementId(b) AS t_id,
       coalesce(b.name, b.filename, b.chunk_id, elementId(b)) AS t_label,
       labels(b)[0] AS t_type,
       properties(b) AS t_props,
       type(r) AS relation
LIMIT $limit
""".format(HAS_CHUNK=schema.HAS_CHUNK)


async def sample_graph(client, limit: int = 25) -> dict[str, Any]:
    """Return a clean sample of ~25 connected nodes and their relationships,
    matching the Neo4j query browser experience (MATCH p=()-[]->() RETURN p LIMIT 25).
    """
    rows = await client.run_query(CYPHER_SAMPLE_CONNECTED, {"limit": int(limit)})
    node_map = {}
    edges = []
    seen_edges = set()

    for row in rows:
        s_id = row.get("s_id")
        t_id = row.get("t_id")
        if s_id and s_id not in node_map:
            node_map[s_id] = {
                "id": s_id,
                "label": row.get("s_label"),
                "type": row.get("s_type"),
                "properties": row.get("s_props", {}),
            }
        if t_id and t_id not in node_map:
            node_map[t_id] = {
                "id": t_id,
                "label": row.get("t_label"),
                "type": row.get("t_type"),
                "properties": row.get("t_props", {}),
            }
        rel = row.get("relation")
        key = (s_id, t_id, rel)
        if key not in seen_edges and s_id and t_id:
            seen_edges.add(key)
            edges.append({
                "source": s_id,
                "target": t_id,
                "relation": rel,
            })

    nodes = list(node_map.values())
    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "focused": False,
        "sample": True,
    }


async def graph_stats(client) -> dict[str, Any]:
    """Aggregate counts for the Dashboard stat cards."""
    label_rows = await client.run_query(CYPHER_LABEL_COUNTS)
    counts = {row.get("label"): int(row.get("count", 0)) for row in label_rows}

    rel_rows = await client.run_query(CYPHER_COUNT_RELATIONSHIPS)
    entity_rel_rows = await client.run_query(CYPHER_COUNT_ENTITY_RELATIONSHIPS)

    return {
        "documents": counts.get(schema.DOCUMENT, 0),
        "chunks": counts.get(schema.CHUNK, 0),
        "entities": counts.get(schema.ENTITY, 0),
        "relationships": int(rel_rows[0].get("relationships", 0)) if rel_rows else 0,
        "entity_relationships": (
            int(entity_rel_rows[0].get("relationships", 0)) if entity_rel_rows else 0
        ),
        "labels": counts,
    }


async def export_graph(client, *, node_limit: int = 1500) -> dict[str, Any]:
    """Export the Document/Chunk/Entity graph for visualization.

    Nodes are capped at ``node_limit`` (entities and chunks are truncated
    first); edges are only returned between nodes that made the cut, so the
    payload is always renderable.
    """
    node_rows = await client.run_query(CYPHER_ALL_NODES, {"limit": int(node_limit)})
    nodes = [
        {"id": row.get("eid"), "label": row.get("label"), "type": row.get("type")}
        for row in node_rows
    ]
    known = [n["id"] for n in nodes]

    edge_rows = await client.run_query(
        CYPHER_ALL_EDGES, {"eids": known, "limit": int(node_limit) * 6}
    )
    edges = []
    seen: set[tuple[str, str, str]] = set()
    for row in edge_rows:
        key = (row.get("source_eid"), row.get("target_eid"), row.get("relation"))
        if key in seen:
            continue
        seen.add(key)
        edges.append({
            "source": row.get("source_eid"),
            "target": row.get("target_eid"),
            "relation": row.get("relation"),
        })

    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "truncated": len(nodes) >= int(node_limit),
        "focused": False,
    }


def _entity_node_names(result: GraphRetrievalResult) -> list[str]:
    names: list[str] = []
    for name in [*result.matched_entities, *result.nodes]:
        if name and name not in names:
            names.append(name)
    for edge in result.edges:
        for name in (edge.source, edge.target):
            if name and name not in names:
                names.append(name)
    return names


async def focused_graph(
    client,
    question: str,
    *,
    hops: int = 1,
    max_entities: int = 10,
    max_edges: int = 200,
    max_chunks: int = 30,
) -> dict[str, Any]:
    """Neighbourhood around ``question``: matched entities, their edges, the
    evidence chunks mentioning them, and the owning documents.

    Hub entities can pull in thousands of edges (``RAG`` alone has ~700), so
    both entity-entity edges and the evidence chunks used for provenance edges
    are capped — the result stays renderable in React Flow.
    """
    result = await retrieve_graph(client, question, hops=hops,
                                  max_entities=max_entities)
    entity_names = _entity_node_names(result.limit(max_edges=max_edges))
    chunk_ids = [ev.chunk_id for ev in result.evidence[:max_chunks]]
    entity_edges = result.edges[:max_edges]

    nodes: list[dict[str, Any]] = []
    eid_by_key: dict[str, str] = {}

    if entity_names:
        for row in await client.run_query(
            CYPHER_NAMED_NODES,
            {"entity_names": entity_names, "chunk_ids": chunk_ids},
        ):
            eid = row.get("eid")
            eid_by_key[f"{row.get('type')}:{row.get('label')}"] = eid
            nodes.append({"id": eid, "label": row.get("label"), "type": row.get("type")})

    doc_eids: dict[str, str] = {}
    if chunk_ids:
        for row in await client.run_query(
            CYPHER_DOCUMENT_NODES_FOR_CHUNKS, {"chunk_ids": chunk_ids}
        ):
            eid = row.get("eid")
            if eid in {n["id"] for n in nodes}:
                continue
            nodes.append({"id": eid, "label": row.get("label"), "type": "Document"})
            doc_eids[row.get("chunk_id")] = eid

    edges: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def add_edge(source: str, target: str, relation: str) -> None:
        if not source or not target:
            return
        key = (source, target, relation)
        if key in seen:
            return
        seen.add(key)
        edges.append({"source": source, "target": target, "relation": relation})

    # Entity-to-entity relationships from the retrieval (source/target are
    # entity *names*, which is how the graph stores them too).
    for edge in entity_edges:
        add_edge(
            eid_by_key.get(f"{schema.ENTITY}:{edge.source}", ""),
            eid_by_key.get(f"{schema.ENTITY}:{edge.target}", ""),
            edge.relation,
        )

    if chunk_ids:
        for row in await client.run_query(CYPHER_MENTIONS_EDGES, {"chunk_ids": chunk_ids}):
            add_edge(row.get("source_eid"), row.get("target_eid"),
                     row.get("relation", schema.MENTIONS))
        for row in await client.run_query(CYPHER_PROVENANCE_EDGES, {"chunk_ids": chunk_ids}):
            add_edge(row.get("source_eid"), row.get("target_eid"),
                     row.get("relation", schema.HAS_CHUNK))

    # Drop edges whose endpoints did not survive the caps — React Flow can
    # only render edges between nodes we actually returned.
    node_ids = {n["id"] for n in nodes}
    edges = [e for e in edges if e["source"] in node_ids and e["target"] in node_ids]

    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "truncated": False,
        "focused": True,
        "matched_entities": list(result.matched_entities),
    }
