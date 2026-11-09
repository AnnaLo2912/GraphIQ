# GraphIQ

**Graph-Based Retrieval and Intelligence for Research**

GraphIQ is an educational GraphRAG-based research-paper assistant. It helps you
understand and query a collection of research papers using **Traditional RAG,
Knowledge Graphs, GraphRAG, and Hybrid Retrieval**, and benchmarks these
approaches against one another to investigate **when GraphRAG performs better
than traditional RAG — and when it does not.**

> This project is built **phase by phase** for a university seminar on
> *Knowledge Graph Enhanced LLMs (GraphRAG)*. Every phase teaches a concept,
> implements it, tests it, documents it, and creates a git checkpoint.

---

## Status

**Phase 6 — Graph Retrieval — complete.**

- Phase 0: separated frontend/backend scaffold + config.
- Phase 1: knowledge-graph fundamentals in Neo4j (AuraDB) — schema, traversal, multi-hop queries.
- Phase 2: PDF text extraction with page-level provenance (PyMuPDF).
- Phase 3: word-based chunking with overlap → `data/processed/chunks/` (566 chunks).
- Phase 4: entity + relationship extraction from chunks via local Gemma 3 4B → `data/processed/extractions/`.
- Phase 5: write extracted entities/relationships into Neo4j (AuraDB) as a Document/Chunk/Entity graph.
- Phase 6: graph retrieval — match a question to entities, expand the subgraph, return grounded evidence chunks.
- Next: GraphRAG generation (Phase 7). No embeddings / generation yet.

---

## Problem Statement & Motivation

Retrieval-Augmented Generation (RAG) lets an LLM answer questions grounded in a
private document collection. Traditional RAG converts documents into chunks,
embeds them, and retrieves relevant chunks by vector similarity. It does not
explicitly model relationships between concepts.

Knowledge graphs (KGs) represent entities and the relationships between them.
**GraphRAG** combines LLMs with knowledge graphs so that retrieval can follow
relationships and answer multi-hop, relationship-intensive questions.

**Research question:** *Does GraphRAG provide better retrieval and answer
quality than traditional RAG for relationship-intensive, multi-hop, and
cross-document questions?*

We do **not** assume GraphRAG is always better. The benchmarking module reveals
where each approach performs best.

---

## Architecture Overview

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
```

The frontend **only** talks to the backend through HTTP APIs. It never directly
touches Neo4j, Chroma, Ollama, or the filesystem. The backend owns all of those
responsibilities.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for full detail.

---

## Features

- [x] **Upload research papers (PDF)** — files placed in `data/raw/`
- [x] **Extract text with page-level provenance** — PyMuPDF → `data/processed/extracted_text/`
- [x] **Chunk documents** — word-based chunks with overlap → `data/processed/chunks/`
- [x] **Extract entities & relationships** — local Gemma 3 4B → `data/processed/extractions/`
- [x] **Build knowledge graph in Neo4j** — Document/Chunk/Entity graph from extractions
- [x] **Graph retrieval** — match question to entities, expand subgraph, return evidence
- [ ] Embed chunks → Chroma vector index
- [ ] Query modes: Traditional RAG, GraphRAG, Hybrid RAG
- [ ] Grounded answers with sources / pages / evidence / graph context
- [ ] Interactive knowledge-graph visualization (React Flow)
- [ ] A "how was this answer generated?" explanation panel
- [ ] Benchmarking module comparing the retrieval approaches

---

## Technology Stack

| Layer        | Technology                                              |
|--------------|---------------------------------------------------------|
| LLM          | Ollama + **Gemma 3 4B** (local inference)                 |
| Backend      | Python 3.12, FastAPI, Pydantic, python-dotenv           |
| PDF          | PyMuPDF                                                 |
| Embeddings   | sentence-transformers                                   |
| Vector DB    | Chroma                                                  |
| Knowledge DB | Neo4j (Cypher)                                          |
| Frontend     | React + Vite + JavaScript, Tailwind CSS, shadcn/ui, React Flow, Motion, Lucide |

---

## Project Layout

```
GraphIQ/
├── backend/            # FastAPI + all Python / AI / data processing
│   ├── app/            #   application package
│   │   ├── api/
│   │   ├── ingestion/
│   │   ├── graph/
│   │   ├── llm/
│   │   ├── embeddings/
│   │   ├── retrieval/
│   │   ├── evaluation/
│   │   ├── config/
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/           # Separate React/Vite application
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── public/
│   ├── package.json
│   └── vite.config.js
├── data/               # research data (at root, separate from code)
│   ├── raw/
│   └── processed/
│       ├── extracted_text/
│       └── chunks/
├── docs/               # learning & project documentation
├── scripts/
├── notebooks/experiments/
├── .gitignore
└── README.md
```

---

## Setup

### Prerequisites

- Python 3.12
- Node.js (>= 18)
- [Ollama](https://ollama.com) with `gemma3:4b`
- [Neo4j](https://neo4j.com) running locally (Desktop or community)

### 1. Ollama / Gemma

```bash
ollama pull gemma3:4b
ollama run gemma3:4b   # quick sanity check
```

### 2. Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate          # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
Copy-Item .env.example .env       # then edit .env (Neo4j password, etc.)
uvicorn app.main:app --reload
```

Check the API at <http://localhost:8000/docs> and liveness at
<http://localhost:8000/health>.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to the backend
on port 8000.

### 4. Document ingestion (later phases)

Place PDFs into `data/raw/`, then run the ingestion pipeline (implemented in a
later phase).

> Research papers are **added manually**. GraphIQ does not download papers,
> fabricate research content, or commit copyrighted PDFs to git.

---

## Usage

(See README updates in later phases as features land.)

---

## Evaluation / Benchmarking

The evaluation module compares **Traditional RAG vs GraphRAG vs Hybrid RAG**
over the same documents, questions, LLM, and procedure. Results are shown as
tables and charts on the Evaluation page. No results are fabricated — only real
measurements are reported. (Implemented in later phases.)

---

## Documentation

- [`docs/LEARNING_GUIDE.md`](docs/LEARNING_GUIDE.md) — concept-by-concept learning
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — system architecture
- [`docs/API.md`](docs/API.md) — API reference
- [`docs/LITERATURE_REVIEW.md`](docs/LITERATURE_REVIEW.md) — research-paper literature

---

## Privacy

All inference is **local**. Research papers are never sent to external LLM APIs.
Configuration lives in `backend/.env` (gitignored); secrets are never committed.

---

## Development Phases

| Phase | Goal |
|-------|------|
| 0 | Project setup (this phase) |
| 1 | Knowledge-graph fundamentals in Neo4j (schema + traversal) |
| 2 | PDF ingestion (PyMuPDF) |
| 3 | Chunking |
| 4 | Entity + relationship extraction (Gemma/Ollama) |
| 5 | Build knowledge graph in Neo4j |
| 6 | Graph retrieval |
| 7 | GraphRAG generation |
| 8 | Embeddings + Chroma |
| 9 | Traditional vector RAG |
| 10 | Hybrid RAG |
| 11 | FastAPI routes |
| 12 | Complete React frontend |
| 13 | Evaluation / benchmarking |

---

## Future Work & Limitations

- (To be completed during the project; see `docs/LEARNING_GUIDE.md`.)
