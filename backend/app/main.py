"""GraphIQ backend entry point.

Bootstrap the FastAPI application. In Phase 0 this only exposes
``/health`` so we can verify the scaffold boots correctly. Real API routes
(``/documents``, ``/query``, ``/graph``, ``/stats``) are added in
Phase 11 (FastAPI) / per-feature phases.

Run from the project root:

    uvicorn app.main:app --reload

(run from inside ``backend/``, with the virtualenv active)
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config.settings import settings
from .graph.service import build_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("graphiq")

app = FastAPI(
    title="GraphIQ API",
    description=(
        "Graph-Based Retrieval and Intelligence for Research. "
        "Traditional RAG, GraphRAG, and Hybrid retrieval over research papers."
    ),
    version="0.1.0",
)

# Allow the Vite dev server (and configured origins) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, Any]:
    """Liveness probe: confirms the API is up and reports key config state.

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
        "version": app.version,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": settings.ollama_model,
        "neo4j_configured": bool(settings.neo4j_password),
        "neo4j_uri": settings.neo4j_uri,
        "neo4j_connected": neo4j_connected,
        "embedding_model": settings.embedding_model,
    }


@app.get("/")
def root() -> dict[str, str]:
    """Simple root response pointing to the docs."""
    return {"message": "GraphIQ API. See /docs for interactive documentation."}
