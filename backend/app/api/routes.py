"""API route definitions.

Phase 0 ships only the health check, mounted both at the root (backwards
compatible) and under ``/api`` so the frontend has one canonical prefix:

    GET  /api/health          -> Phase 0 (this file)
    GET  /api/documents       -> Phase 11
    POST /api/documents/upload-> Phase 11
    POST /api/documents/ingest-> Phase 11
    POST /api/query           -> Phase 11
    GET  /api/graph           -> Phase 11
    GET  /api/stats           -> Phase 11
    GET  /api/evaluation/results -> Phase 13

Keeping routes in a separate module keeps main.py small and lets each
feature phase extend routing cleanly.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from ..config.settings import settings
from ..graph.service import build_client

API_VERSION = "0.1.0"

api_router = APIRouter()


async def health_payload() -> dict[str, Any]:
    """Liveness payload shared by ``/health`` and ``/api/health``.

    Also performs a lightweight live Neo4j connectivity check so the Dashboard
    can surface whether the knowledge graph is reachable.
    """
    neo4j_client = build_client()
    neo4j_connected = False
    if settings.neo4j_uri:
        await neo4j_client.connect()
        neo4j_connected = await neo4j_client.verify_connectivity()
        await neo4j_client.close()

    return {
        "status": "ok",
        "app": "GraphIQ",
        "version": API_VERSION,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": settings.ollama_model,
        "neo4j_configured": bool(settings.neo4j_password),
        "neo4j_uri": settings.neo4j_uri,
        "neo4j_connected": neo4j_connected,
        "embedding_model": settings.embedding_model,
    }


@api_router.get("/health")
async def api_health() -> dict[str, Any]:
    """Health check under the canonical /api prefix (used by the frontend)."""
    return await health_payload()
