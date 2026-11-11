# GraphIQ — API Reference

**Base URL (local):** `http://127.0.0.1:8000`
**Interactive docs:** FastAPI auto-generates Swagger UI at `/docs` and ReDoc at
`/redoc`.

The frontend only ever calls `/api/*` (Vite dev server proxies that prefix to
the backend). `/health` and `/` are root-level aliases kept from Phase 0.

> **Windows note:** bind uvicorn to `127.0.0.1` (not `0.0.0.0`) if another
> process already owns port 8000:
> `uvicorn app.main:app --host 127.0.0.1 --port 8000`

---

## Endpoint summary

| Method | Path                          | Purpose                                        | Phase |
|--------|-------------------------------|------------------------------------------------|-------|
| GET    | `/api/health`                 | Liveness + config/Neo4j state                  | 0/11  |
| GET    | `/api/stats`                  | Aggregated graph counts (Dashboard)            | 11    |
| GET    | `/api/documents`              | List corpus + pipeline state                   | 11    |
| POST   | `/api/documents/upload`       | Save a PDF into `data/raw/`                    | 11    |
| POST   | `/api/documents/ingest`       | Run extract + chunk (+ re-index)               | 11    |
| POST   | `/api/query`                  | Answer a question (vector / graph / hybrid)    | 11    |
| GET    | `/api/graph`                  | Export/focus the KG for React Flow             | 11    |
| GET    | `/api/evaluation/results`     | Stored benchmark results (Phase 13)            | 13    |
| GET    | `/health`                     | Alias of `/api/health`                         | 0     |
| GET    | `/`                           | Root greeting                                  | 0     |

---

## `GET /api/health`

Liveness plus config state; performs a lightweight live Neo4j connectivity
check.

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

Always `200`; if Neo4j is down, `neo4j_connected` is `false`.

---

## `GET /api/stats`

Aggregate graph counts for the Dashboard stat cards.

```json
{
  "documents": 6, "chunks": 566, "entities": 3952,
  "relationships": 11614, "entity_relationships": 3451,
  "labels": {"Document": 6, "Chunk": 566, "Entity": 3952},
  "neo4j_connected": true
}
```

Degrades gracefully: when Neo4j is unreachable all counts are `0` and
`neo4j_connected` is `false` (still `200`).

---

## `GET /api/documents`

Lists every paper in the corpus with its pipeline state.

```json
{
  "documents": [
    {
      "document_id": "…", "filename": "GraphRAG.pdf",
      "pages": 14, "chunks": 63, "bytes": 1024000, "status": "indexed"
    }
  ],
  "count": 6
}
```

`status` ∈ `raw | extracted | chunked | indexed`.

---

## `POST /api/documents/upload`

Multipart PDF upload; the file is saved into `data/raw/` (extraction happens
on ingest).

```bash
curl -F "file=@paper.pdf" http://127.0.0.1:8000/api/documents/upload
```

**Errors:** `400` for non-PDF files or when the filename is missing.

---

## `POST /api/documents/ingest`

Runs the ingestion pipeline (extract → chunk → optional vector re-index).
Body (optional):

```json
{ "index_vectors": true }
```

```json
{
  "status": "ok", "documents_seen": 6, "extracted": 6,
  "chunked": 6, "chunks": 566, "vector_indexed": 566,
  "errors": [], "index_vectors": true
}
```

---

## `POST /api/query`

Answer a question with the selected retrieval mode. The answer is grounded in
retrieved evidence and cites chunks as `[Chunk <id>]`.

**Request**

```json
{
  "question": "How does GraphRAG relate to RAG?",
  "mode": "graph",
  "top_k": 5,
  "hops": 1
}
```

| Field      | Type   | Default  | Notes                                   |
|------------|--------|----------|-----------------------------------------|
| `question` | string | —        | required, non-empty                     |
| `mode`     | string | `graph`  | `vector` \| `graph` \| `hybrid`         |
| `top_k`    | int    | `5`      | evidence chunks given to the model      |
| `hops`     | int    | `1`      | graph expansion depth (graph/hybrid)    |

**Response `200 OK`** (abbreviated)

```json
{
  "question": "How does GraphRAG relate to RAG?",
  "answer": "GraphRAG extends RAG … [Chunk 1b38e711…-00000]",
  "sources": [
    {"chunk_id": "…", "filename": "GraphRAG.pdf", "page_number": 3, "score": 0.81}
  ],
  "evidence": [
    {"chunk_id": "…", "filename": "GraphRAG.pdf", "page_number": 3,
     "text": "…", "entities": ["GraphRAG"]}
  ],
  "graph": {
    "entities": [{"name": "GraphRAG"}],
    "nodes": ["GraphRAG", "RAG"],
    "edges": [{"source": "GraphRAG", "relation": "EXTENDS", "target": "RAG"}],
    "matched_entities": ["GraphRAG", "RAG"]
  },
  "stats": {
    "mode": "graph", "top_k": 5, "chunks": 5, "entities": 12,
    "edges": 100, "edges_retrieved": 184, "matched_entities": 3,
    "model": "gemma3:4b", "retrieval_ms": 1400.0,
    "generation_ms": 8200.0, "total_ms": 9600.0, "hops": 1
  },
  "grounded": true,
  "error": null
}
```

`sources[].score` is `null` in pure graph mode (no similarity score); vector
and hybrid hits carry cosine scores. `stats.edges` is capped at
`MAX_GRAPH_EDGES` (default 100) while `stats.edges_retrieved` reports the
honest pre-cap count.

**Errors:** `400` empty question, `422` invalid mode/body, `503` Neo4j
unreachable (graph/hybrid only — vector mode works without Neo4j).

---

## `GET /api/graph`

Export the knowledge graph for React Flow.

- `GET /api/graph?limit=600` — whole graph, capped at `limit` nodes
  (50–5000, default 1500).
- `GET /api/graph?q=How+does+GraphRAG+work%3F` — focused subgraph around the
  question's matched entities (returns `matched_entities`).

```json
{
  "nodes": [{"id": "…", "label": "GraphRAG", "type": "Entity"}],
  "edges": [{"source": "…", "target": "…", "relation": "EXTENDS"}],
  "node_count": 600, "edge_count": 65,
  "truncated": true, "focused": false
}
```

**Errors:** `503` when Neo4j is unreachable.

---

## `GET /api/evaluation/results`

Stored benchmark results produced by the Phase 13 runner (Phase 13). Serves
whatever is in `data/processed/evaluation/results.json`.

**Response before the first run**

```json
{ "runs": [], "per_question": [], "generated_at": null,
  "top_k": null, "n_questions": 0, "available": false }
```

**Response after a run** (real local measurements)

```json
{
  "generated_at": "2026-11-11T16:26:27+00:00",
  "top_k": 5, "generate": true, "n_questions": 6, "available": true,
  "runs": [
    { "mode": "vector", "hit_at_k": 1.0, "recall": 0.917,
      "faithfulness": 0.626, "avg_latency_ms": 36412.0, "n_questions": 6 },
    { "mode": "graph", "hit_at_k": 1.0, "recall": 1.0,
      "faithfulness": 0.497, "avg_latency_ms": 55013.0, "n_questions": 6 },
    { "mode": "hybrid", "hit_at_k": 1.0, "recall": 1.0,
      "faithfulness": 0.541, "avg_latency_ms": 14341.0, "n_questions": 6 }
  ],
  "per_question": [ { "mode": "vector", "question_id": "q1", "hit": 1.0,
                      "recall": 1.0, "faithfulness": 0.7, "…": "…" } ]
}
```

Metrics are documented in `backend/app/evaluation/metrics.py`: **Hit@k**
(any gold item in top-k), **Recall** (fraction of gold items found),
**Faithfulness** (fraction of answer content words supported by the retrieved
context), **avg latency** (retrieval + generation ms per question).

Produce/refresh results with:

```bash
cd backend
python -m scripts.run_evaluation                 # full run (LLM answers)
python -m scripts.run_evaluation --skip-generation   # retrieval metrics only
pytest tests -m evaluation                       # live benchmark as a test
```

---

## `GET /health` and `GET /`

Root aliases from Phase 0: `/health` mirrors `/api/health`; `/` returns a
greeting pointing at `/docs`.
