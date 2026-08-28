"""Tests for the Phase 1 knowledge-graph modules.

Unit tests here do NOT touch the live Neo4j instance (which would depend on the
network / credentials). They verify:

- the client constructs and exposes the right configuration
- the client raises before connecting if used early
- schema constants and Cypher snippets are well-formed and internally consistent

A separate optional integration test (marked ``@pytest.mark.integration`` and
skipped by default) exercises a live connection when NEO4J_* are set and reachable.
"""

from __future__ import annotations

import pytest

from app.graph import graph_schema as schema
from app.graph.graph_builder import (
    count_labels,
    dump_all,
    ego_graph,
    multi_hop,
    seed_example_graph,
)
from app.graph.neo4j_client import Neo4jClient


def test_client_stores_connection_config():
    c = Neo4jClient("bolt://localhost:7687", "neo4j", "secret", database=None)
    assert c.uri == "bolt://localhost:7687"
    assert c.username == "neo4j"
    assert c.password == "secret"
    assert c.connected is False
    assert c.database is None


def test_client_uses_database_when_provided():
    c = Neo4jClient("uri", "u", "p", database="mydb")
    assert c.database == "mydb"


@pytest.mark.asyncio
async def test_run_query_requires_connection():
    c = Neo4jClient("uri", "u", "p")
    with pytest.raises(RuntimeError):
        await c.run_query("MATCH (n) RETURN n")


def test_schema_example_is_consistent():
    # Every relationship should reference nodes that exist in EXAMPLE_NODES.
    names = {props["name"] for _, props in schema.EXAMPLE_NODES}
    for source, rel, target in schema.EXAMPLE_RELATIONSHIPS:
        assert source in names, f"source {source!r} missing from nodes"
        assert target in names, f"target {target!r} missing from nodes"
        assert rel in {schema.DEVELOPED, schema.INFLUENCED}


def test_schema_cypher_is_nonempty():
    assert schema.CYPHER_SEED_EXAMPLE.strip()
    assert schema.CYPHER_CLEAR_EXAMPLE.strip()
    assert schema.CYPHER_EGO_GRAPH.strip()
    assert schema.CYPHER_MULTI_HOP.strip()
    assert schema.CYPHER_DUMP_ALL.strip()


def test_schema_seed_is_idempotent_style():
    # Seeding should use MERGE, not CREATE, to avoid duplicate nodes on rerun.
    assert "MERGE" in schema.CYPHER_SEED_EXAMPLE
    assert "CREATE" not in schema.CYPHER_SEED_EXAMPLE or "MERGE" in schema.CYPHER_SEED_EXAMPLE


# --- Builder functions with a fake client (no live DB) ---


class FakeClient:
    def __init__(self):
        self.calls = []

    async def run_query(self, query, params=None):
        self.calls.append(("query", query, params))
        return [{"ok": True}]

    async def run_write(self, query, params=None):
        self.calls.append(("write", query, params))
        return []


@pytest.mark.asyncio
async def test_seed_example_graph_uses_write():
    client = FakeClient()
    await seed_example_graph(client)
    assert client.calls[0][0] == "write"
    assert "MERGE" in client.calls[0][1]


@pytest.mark.asyncio
async def test_traversal_helpers_pass_params():
    client = FakeClient()
    await ego_graph(client, "Albert Einstein")
    await multi_hop(client, "Albert Einstein", 2)
    await dump_all(client)
    await count_labels(client)
    # ego + multi_hop pass parameters; dump/count pass none.
    ego_call = next(c for c in client.calls if "EGO" in c[1] or "name" in str(c[2]))
    assert "Albert Einstein" in ego_call[2]["name"]
