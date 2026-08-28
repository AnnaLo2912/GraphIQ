"""API route definitions (Phase 0 scaffold).

In this phase the router is intentionally empty. Endpoints are added
incrementally:

    GET  /health          -> Phase 0 (defined in src/main.py)
    GET  /documents       -> Phase 11
    POST /documents/upload-> Phase 11
    POST /documents/ingest-> Phase 11
    POST /query           -> Phase 11
    GET  /graph           -> Phase 11
    GET  /stats           -> Phase 11

Keeping routes in a separate module keeps main.py small and lets each
feature phase extend routing cleanly.
"""

from __future__ import annotations

from fastapi import APIRouter

api_router = APIRouter()
