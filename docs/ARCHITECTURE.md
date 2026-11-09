# GraphIQ — Architecture

This document describes the system architecture of GraphIQ. It grows phase by
phase.

- **Phase 1** populated `graph/` (Neo4j client, schema, builder, live `/health`
  connectivity check).
- **Phase 2** populated `ingestion/` with PDF text extraction (PyMuPDF) and
  page-level provenance, writing to `data/processed/extracted_text/`.
- **Phase 3** added `ingestion/chunker.py` (word-based, overlapping chunks),
  writing to `data/processed/chunks/`.
- **Phase 4** added `llm/` (Ollama client, entity/relationship extraction from
  chunks via local Gemma 3 4B), writing to `data/processed/extractions/`.
- **Phase 5** extended `graph/` to build the extracted Document/Chunk/Entity
  graph in Neo4j from those extractions.
- **Phase 6** added `retrieval/` with graph retrieval: keyword entity linking,
  subgraph/multi-hop expansion, and grounded evidence collection.

Embeddings and evaluation modules are still stubs until their phases.

---

## 1. High-level Architecture

```
                    GraphIQ
                       │
          ┌────────────┴────────────┐
          │                         │
      FRONTEND                  BACKEND
     React/Vite                FastAPI/Python
          │                         │
          │          API            │
          └─────────────────────────┘
                                    │
                       ┌────────────┼────────────┐
                       │            │            │
                      Chroma       Neo4j       Gemma 3 4B
                       │            │            │
                       └────────────┼────────────┘
                                    │
                              Research Data
                               (data/raw)
```

**Core principle:** the frontend and backend are completely separate
applications. The frontend communicates with the backend **only** through HTTP
APIs. The backend owns all direct access to Neo4j, Chroma, Ollama, and the
filesystem.

---

## 2. Why a separate frontend & backend?

- **Clean separation of concerns.** UI concerns (React) live apart from data /
  AI concerns (Python).
- **Independent lifecycles.** Each can be developed, tested, and scaled on its
  own.
- **Backend owns the heavy lifting.** LLM calls, embeddings, graph construction,
  and retrieval all run in Python where the ML ecosystem lives.
- **Security / privacy.** The browser never directly reaches the database or the
  LLM server; all such access goes through controlled API endpoints.
- **Clearer learning boundaries.** For an educational project this makes each
  side easier to understand and explain.

---

## 3. Backend Architecture (`backend/`)

```
backend/
├── app/
│   ├── api/          # FastAPI route definitions (endpoints)
│   ├── ingestion/    # PDF loading, text extraction, chunking
│   ├── graph/        # Neo4j client, schema, builder, graph retrieval
│   ├── llm/          # Ollama client, entity/relation extraction, generation
│   ├── embeddings/   # sentence-transformers embedding wrapper
│   ├── retrieval/    # vector / graph / hybrid retrievers
│   ├── evaluation/   # benchmarking module
│   ├── config/       # central settings (reads .env)
│   └── main.py       # FastAPI app bootstrap (app factory)
├── tests/            # pytest suite
├── requirements.txt  # Python dependencies
└── .env.example      # config template (copy to .env)
```

### Planned data flow (ingestion + query)

```
Research PDFs (data/raw)
        │
        ▼
 ingestion/pdf_loader   → extracted text (per page) → data/processed/extracted_text
        │
        ▼
 ingestion/chunker      → chunks (data/processed/chunks)
        │
        ├──────────────────────────────┐
        ▼                              ▼
 embeddings/embedder            llm/extraction
        │                  (entities + relationships)
        ▼                     → data/processed/extractions
 Chroma index                    │
        │                        ▼
        └──────────┬───────────────────► graph/graph_builder → Neo4j
        │                              │
        └──────────┬───────────────────┘
                   ▼
              /query  (mode: vector | graph | hybrid)
                   ▼
              llm/generation  (Gemma 3 4B)
                   ▼
            grounded answer + sources + evidence
```

Each module is implemented and wired together in later phases (2–11).

---

## 4. Frontend Architecture (`frontend/`)

```
frontend/
├── src/
│   ├── components/
│   │   ├── layout/       # app shell, sidebar, topbar
│   │   ├── ui/           # shadcn/ui primitives
│   │   ├── query/        # research-assistant UI pieces
│   │   ├── graph/        # React Flow knowledge-graph view
│   │   ├── documents/
│   │   ├── evaluation/
│   │   └── common/       # shared placeholders/helpers
│   ├── pages/            # route-level pages
│   │   ├── Dashboard.jsx
│   │   ├── Documents.jsx
│   │   ├── Query.jsx
│   │   ├── KnowledgeGraph.jsx
│   │   └── Evaluation.jsx
│   ├── services/         # API client (services/api.js)
│   ├── hooks/            # reusable React hooks
│   ├── lib/              # utilities
│   ├── App.jsx           # route table
│   ├── main.jsx          # entry point
│   └── index.css         # global styles (Tailwind)
├── public/
├── package.json
└── vite.config.js
```

### Frontend ↔ Backend communication

- The frontend calls the backend via the `services/api.js` client.
- In development, Vite's dev server proxies `/api/*` to the backend at
  `http://localhost:8000` (see `frontend/vite.config.js`). This avoids CORS and
  keeps backend origin details out of browser code.
- Allow-listed origins for CORS are configured in `backend/app/config/settings.py`
  via the `CORS_ORIGINS` environment variable.

---

## 5. Technology Mapping

| Concern            | Backend (Python)                       | Frontend (JS/React)          |
|--------------------|----------------------------------------|------------------------------|
| HTTP/API           | FastAPI + Pydantic routes              | fetch via services/api.js    |
| PDF processing     | PyMuPDF (`ingestion/`)                 | file upload to `/documents`  |
| Embeddings         | sentence-transformers (`embeddings/`)  | —                            |
| Vector search      | Chroma (`retrieval/`)                   | —                            |
| Knowledge graph    | Neo4j + Cypher (`graph/`)              | React Flow visualization     |
| LLM                | Ollama + Gemma 3 4B (`llm/`)             | —                            |
| Benchmarking       | `evaluation/`                          | Evaluation page (charts)     |
| Configuration      | `config/` (reads `.env`)               | `import.meta.env` (Vite)     |

---

## 6. Complete Request/Response Flow (conceptual)

1. User asks a question on the **Research Assistant** page.
2. `services/api.js` POSTs to `/api/query` with `{ question, mode }`.
3. FastAPI route calls the appropriate retriever (`retrieval/`).
4. The retriever gathers vector context (Chroma) and/or graph context (Neo4j).
5. `llm/generation` sends question + evidence to **Gemma 3 4B** (via Ollama).
6. The backend returns a structured response: answer, sources, pages, evidence
   chunks, graph context, and retrieval statistics.
7. The frontend renders the answer and the "how was this answer generated?"
   explainer panel.

(Implemented in later phases; abstracted here for clarity.)

---

## 7. Directory Responsibilities (short reference)

| Path                   | Responsibility                                          |
|------------------------|---------------------------------------------------------|
| `backend/app/api/`     | HTTP endpoints                                          |
| `backend/app/ingestion/`| PDF → text → chunks                                   |
| `backend/app/graph/`   | Neo4j connectivity, schema, builder, graph retrieval    |
| `backend/app/llm/`     | Ollama client, extraction, generation                   |
| `backend/app/embeddings/`| embedding wrapper + Chroma index                     |
| `backend/app/retrieval/`| entity linking + graph traversal (vector/hybrid pending)  |
| `backend/app/evaluation/`| benchmarking module                                  |
| `backend/app/config/`  | central settings (`.env`)                               |
| `frontend/src/pages/`  | route-level UI pages                                    |
| `frontend/src/components/`| reusable UI components                               |
| `frontend/src/services/` | API client                                           |
| `data/raw/`            | input research PDFs (added manually, not committed)     |
| `data/processed/`      | extracted text, chunks, extractions (generated outputs) |
| `docs/`                | learning + project documentation                        |
| `scripts/`             | one-off / CLI scripts                                   |
| `notebooks/experiments/`| exploration notebooks                                  |
