"""Build the Phase 1 example knowledge graph and run teaching queries.

These functions operate against a live Neo4j client so you can see the graph and
its traversal behaviour on the real database.
"""

from __future__ import annotations

from typing import Any

from .neo4j_client import Neo4jClient
from . import graph_schema as schema


async def seed_example_graph(client: Neo4jClient) -> None:
    """Insert (idempotently) the Einstein example graph."""
    await client.run_write(schema.CYPHER_SEED_EXAMPLE)


async def clear_example_graph(client: Neo4jClient) -> None:
    """Remove the Einstein example graph (nodes + their relationships)."""
    await client.run_write(schema.CYPHER_CLEAR_EXAMPLE)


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
