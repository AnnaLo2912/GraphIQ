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
def health() -> dict[str, Any]:
    """Liveness probe: confirms the API is up and reports key config state."""
    return {
        "status": "ok",
        "app": "GraphIQ",
        "version": app.version,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_model": settings.ollama_model,
        "neo4j_configured": bool(settings.neo4j_password),
        "embedding_model": settings.embedding_model,
    }


@app.get("/")
def root() -> dict[str, str]:
    """Simple root response pointing to the docs."""
    return {"message": "GraphIQ API. See /docs for interactive documentation."}
