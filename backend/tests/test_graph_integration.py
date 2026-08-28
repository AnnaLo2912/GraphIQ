"""Optional live-integration tests for Phase 1 (real Neo4j/AuraDB).

These tests hit the actual configured Neo4j instance, so they are **skipped by
default** unless run with ``--run-integration`` (see the marker registration in
``pytest.ini``). They are useful to confirm the real database behaves as
expected with the configured credentials.
"""

from __future__ import annotations

import pytest

from app.graph.graph_builder import (
    clear_example_graph,
    count_labels,
    dump_all,
    ego_graph,
    multi_hop,
    seed_example_graph,
)
from app.graph.service import build_client

pytestmark = pytest.mark.integration


@pytest.fixture
async def client():
    c = build_client()
    await c.connect()
    if not await c.verify_connectivity():
        pytest.skip("Neo4j not reachable (check backend/.env)")
    yield c
    await c.close()


@pytest.mark.asyncio
async def test_live_seed_traverse_clear(client):
    await clear_example_graph(client)
    await seed_example_graph(client)

    labels = {row["label"][0]: row["count"] for row in await count_labels(client)}
    assert labels.get("Person") == 1
    assert labels.get("Theory") == 1
    assert labels.get("Field") == 1

    triples = {(r["source"], r["relation"], r["target"]) for r in await dump_all(client)}
    assert ("Albert Einstein", "DEVELOPED", "Theory of Relativity") in triples
    assert ("Theory of Relativity", "INFLUENCED", "Modern Physics") in triples

    # Multi-hop (length 2) should include the full two-step path.
    paths = await multi_hop(client, "Albert Einstein", 2)
    names = [p["node_names"] for p in paths]
    assert ["Albert Einstein", "Theory of Relativity", "Modern Physics"] in names

    await clear_example_graph(client)
    # The example graph's labels should be gone. (Other data — e.g. the Phase 5
    # extracted graph — may legitimately still be present, so scope the check.)
    remaining_labels = {row["label"][0]: row["count"] for row in await count_labels(client)}
    assert remaining_labels.get("Person", 0) == 0
    assert remaining_labels.get("Theory", 0) == 0
    assert remaining_labels.get("Field", 0) == 0
