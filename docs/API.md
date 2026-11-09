# GraphIQ — API Reference

This document describes the GraphIQ backend API. It grows as endpoints are added
in later phases.

**Base URL (local):** `http://localhost:8000`
**Interactive docs:** FastAPI auto-generates Swagger UI at `/docs` and ReDoc at
`/redoc`.

Frontend routes hit the backend through the Vite proxy prefix `/api` (which maps
to the backend), but the backend itself currently serves routes **without** an
`/api` prefix. This is reconciled when the full route set lands in Phase 11.

---

## Current Endpoints

### `GET /health`

Returns liveness and basic configuration state. It also performs a lightweight
live Neo4j connectivity check, so the Dashboard can surface whether the
knowledge graph is reachable.

**Response `200 OK`**

```json
{
  "status": "ok",
  "app": "GraphIQ",
  "version": "0.1.0",
  "ollama_base_url": "http://localhost:11434",
  "ollama_model": "gemma3:4b",
  "neo4j_configured": true,
  "neo4j_uri": "neo4j+s://<instance>.databases.neo4j.io",
  "neo4j_connected": true,
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2"
}
```

**Errors:** none for this endpoint. If Neo4j is unreachable, `neo4j_connected`
will be `false` (the API still returns `200`).

---

### `GET /`

Root greeting.

**Response `200 OK`**

```json
{
  "message": "GraphIQ API. See /docs for interactive documentation."
}
```

---

## Planned Endpoints (later phases)

| Method | Path                 | Purpose                                            | Phase |
|--------|----------------------|----------------------------------------------------|-------|
| GET    | `/documents`         | List ingested documents                            | 11    |
| POST   | `/documents/upload`  | Upload a PDF                                       | 2/11  |
| POST   | `/documents/ingest`  | Trigger ingestion pipeline                          | 2/11  |
| POST   | `/query`             | Ask a question (mode: vector/graph/hybrid)         | 6–11  |
| GET    | `/graph`             | Export knowledge graph for visualization           | 5–11  |
| GET    | `/stats`             | Aggregated counts for the Dashboard                | 11    |

Details and examples for each are added in the phase that implements them.
