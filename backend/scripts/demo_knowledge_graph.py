"""Phase 1 demo — build a tiny manual knowledge graph and explore it.

This script connects to your configured Neo4j instance (AuraDB cloud, or local)
and:

  1. Seeds the Einstein example graph (idempotent).
  2. Counts nodes by label.
  3. Dumps every node + relationship.
  4. Runs a 1-hop "ego graph" query from Albert Einstein.
  5. Runs a multi-hop traversal (length 2) from Albert Einstein.

Run from the `backend/` directory (venv active):

    python -m scripts.demo_knowledge_graph

Requires NEO4J_* variables in backend/.env (already set up).
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

# Make `app` importable when running from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import settings  # noqa: E402
from app.graph.graph_builder import (  # noqa: E402
    clear_example_graph,
    count_labels,
    dump_all,
    ego_graph,
    multi_hop,
    seed_example_graph,
)
from app.graph.neo4j_client import Neo4jClient  # noqa: E402


async def main() -> None:
    client = Neo4jClient(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    await client.connect()

    if not await client.verify_connectivity():
        print(f"\n[!] Could not reach Neo4j at {settings.neo4j_uri}")
        print("    Check backend/.env and that the AuraDB instance is running.")
        await client.close()
        sys.exit(1)

    print(f"\nConnected to Neo4j at {settings.neo4j_uri}")

    # Rebuild the example graph fresh so the demo is deterministic.
    await clear_example_graph(client)
    await seed_example_graph(client)
    print("\n[1] Seeded example graph (Einstein).")

    print("\n[2] Node counts by label:")
    for row in await count_labels(client):
        print(f"    {row['label']}: {row['count']}")

    print("\n[3] All nodes and relationships:")
    for row in await dump_all(client):
        print(f"    {row['source']} -[{row['relation']}]-> {row['target']}")

    print("\n[4] 1-hop ego graph around 'Albert Einstein':")
    for row in await ego_graph(client, "Albert Einstein"):
        print(f"    {row['source']} -[{row['relation']}]-> {row['target']} "
              f"({row['target_label']})")

    print("\n[5] Multi-hop (length 2) paths from 'Albert Einstein':")
    for row in await multi_hop(client, "Albert Einstein", 2):
        nodes = " -> ".join(row["node_names"])
        rels = ", ".join(row["rel_names"])
        print(f"    {nodes}  [{rels}]")

    await client.close()
    print("\nDemo complete.")


if __name__ == "__main__":
    asyncio.run(main())
