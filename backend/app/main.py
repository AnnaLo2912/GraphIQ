"""GraphIQ backend entry point.

Bootstraps the FastAPI application. Phase 0 exposes the health check at both
``/health`` and ``/api/health`` (the frontend talks to the ``/api`` prefix).
Real API routes (``/api/documents``, ``/api/query``, ``/api/graph``,
``/api/stats``) are added in Phase 11 / per-feature phases via
``app.api.routes.api_router``.

Run from inside ``backend/`` with the virtualenv active:

    uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import API_VERSION, api_router, health_payload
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
    version=API_VERSION,
)

# Allow the Vite dev server (and configured origins) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Canonical API prefix: the frontend only ever calls /api/*.
app.include_router(api_router, prefix="/api")


@app.get("/health")
async def health() -> dict:
    """Backwards-compatible alias for /api/health (root path kept from Phase 0)."""
    return await health_payload()


@app.get("/")
def root() -> dict[str, str]:
    """Simple root response pointing to the docs."""
    return {"message": "GraphIQ API. See /docs for interactive documentation."}
