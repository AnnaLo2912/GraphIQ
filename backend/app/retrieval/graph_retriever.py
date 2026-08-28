"""Phase 6 — graph retrieval over the Neo4j knowledge graph.

Given a natural-language question, the retriever:

1. matches candidate entities in the graph (keyword matching, see entity_linker),
2. expands from those entities along entity-to-entity edges (1-hop or multi-hop),
3. collects the chunks that mention the matched entities as grounding evidence,
4. returns a ``GraphRetrievalResult`` that Phase 7 (generation) can hand to the
   LLM together with the question.
"""

from __future__ import annotations

import logging
from typing import Any

from . import queries
from .entity_linker import fetch_entity_names, match_entities
from .models import ChunkEvidence, GraphRetrievalResult, GraphTriple

logger = logging.getLogger("graphiq.retrieval")


async def _collect_edges(client, entities: list[str]) -> list[GraphTriple]:
    """1-hop entity-to-entity edges radiating from the matched entities."""
    rows = await client.run_query(
        queries.CYPHER_ENTITY_NEIGHBORS, {"entities": entities}
    )
    edges: list[GraphTriple] = []
    for r in rows:
        edges.append(
            GraphTriple(
                source=r.get("source", ""),
                relation=r.get("relation", ""),
                target=r.get("target", ""),
            )
        )
    return edges


async def _collect_expansion(client, entities: list[str], hops: int) -> list[str]:
    """Multi-hop reachable target entities (excluding the seeds)."""
    query = queries.CYPHER_ENTITY_EXPANSION.format(hops=int(hops))
    rows = await client.run_query(query, {"entities": entities})
    reached: list[str] = []
    for r in rows:
        name = r.get("target")
        if name and name not in reached and name not in set(entities):
            reached.append(name)
    return reached


async def _collect_evidence(client, entities: list[str]) -> list[ChunkEvidence]:
    """Chunks mentioning the matched entities + their source filenames."""
    rows = await client.run_query(
        queries.CYPHER_EVIDENCE_CHUNKS, {"entities": entities}
    )
    # Group entities per chunk id.
    per_chunk: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for r in rows:
        cid = r.get("chunk_id")
        if not cid:
            continue
        if cid not in per_chunk:
            per_chunk[cid] = {"chunk_id": cid, "page_number": r.get("page_number", 0), "entities": []}
            order.append(cid)
        e = r.get("entity")
        if e and e not in per_chunk[cid]["entities"]:
            per_chunk[cid]["entities"].append(e)

    # Resolve source filenames from the owning Documents.
    filenames: dict[str, str] = {}
    if order:
        drows = await client.run_query(
            queries.CYPHER_DOCUMENT_FOR_CHUNK, {"chunk_ids": order}
        )
        filenames = {r.get("chunk_id"): r.get("filename", "") for r in drows}

    evidence: list[ChunkEvidence] = []
    for cid in order:
        info = per_chunk[cid]
        evidence.append(
            ChunkEvidence(
                chunk_id=cid,
                page_number=info["page_number"],
                filename=filenames.get(cid, ""),
                entities=info["entities"],
            )
        )
    return evidence


async def retrieve_graph(
    client,
    query: str,
    *,
    hops: int = 1,
    max_entities: int = 10,
) -> GraphRetrievalResult:
    """Retrieve a subgraph + evidence relevant to ``query``.

    ``hops``   how many degrees of separation to expand from matched entities
               (1 = direct neighbours, 2 = neighbours of neighbours, ...).
    ``max_entities`` caps how many query-matched entities we expand from.
    """
    result = GraphRetrievalResult(query=query)

    all_entities = await fetch_entity_names(client)
    matched = match_entities(all_entities, query)[:max_entities]
    result.matched_entities = matched
    if not matched:
        return result

    result.edges = await _collect_edges(client, matched)
    result.nodes = list(matched)

    if hops > 1:
        reached = await _collect_expansion(client, matched, hops)
        for name in reached:
            if name not in result.nodes:
                result.nodes.append(name)

    result.evidence = await _collect_evidence(client, matched)
    return result
