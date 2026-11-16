# GraphIQ

**Graph-Based Retrieval and Intelligence for Research**

GraphIQ is an educational GraphRAG-based research-paper assistant. It helps you
understand and query a collection of research papers using **Traditional RAG,
Knowledge Graphs, GraphRAG, and Hybrid Retrieval**, and benchmarks these
approaches against one another to investigate **when GraphRAG performs better
than traditional RAG â€” and when it does not.**

> This project is built **phase by phase** for a university seminar on
> *Knowledge Graph Enhanced LLMs (GraphRAG)*. Every phase teaches a concept,
> implements it, tests it, documents it, and creates a git checkpoint.

---

## Status

**All phases (0â€“13) â€” complete.**

- Phase 0: separated frontend/backend scaffold + config.
- Phase 1: knowledge-graph fundamentals in Neo4j (AuraDB) â€” schema, traversal, multi-hop queries.
- Phase 2: PDF text extraction with page-level provenance (PyMuPDF).
- Phase 3: word-based chunking with overlap â†’ `data/processed/chunks/` (566 chunks).
- Phase 4: entity + relationship extraction from chunks via local Gemma 3 4B â†’ `data/processed/extractions/`.
- Phase 5: write extracted entities/relationships into Neo4j (AuraDB) as a Document/Chunk/Entity graph.
- Phase 6: graph retrieval â€” match a question to entities, expand the subgraph, return grounded evidence chunks.
- Phase 7: grounded GraphRAG generation with `[Chunk â€¦]` citations (Ollama gemma3:4b).
- Phase 8: sentence-transformers embeddings â†’ Chroma index over all 566 chunks.
- Phase 9: traditional vector RAG retrieval over the Chroma index.
- Phase 10: hybrid retrieval merging graph evidence with vector hits.
- Phase 11: FastAPI routes â€” health, stats, documents (upload/ingest), query (3 modes), graph export.
- Phase 12: complete React frontend â€” Dashboard, Documents, Query, Knowledge Graph, Evaluation.
- Phase 13: evaluation benchmark — gold question set, Hit@k / recall / faithfulness / latency per mode, results API.
- Phase 14: interactive Benchmark page — mode toggle, question picker, live run with progress, and a scored comparison report (adds Precision@k and MRR; gold set extended to 12 questions).

Run the benchmark locally:

```bash
cd backend
python -m scripts.run_evaluation        # full run (writes data/processed/evaluation/results.json)
pytest tests -m evaluation              # same benchmark as a test
```

Or open the **Benchmark page** in the app (`/benchmark`): toggle the retrieval
modes (vector / graph / hybrid), select any subset of the gold questions, and
run — the page streams progress and then renders the scored comparison
report (Hit@k, Recall, Precision@k, MRR, Faithfulness, latency, per-question
breakdown, and side-by-side answers).

Results are written to `data/processed/evaluation/results.json` and served by
`GET /api/evaluation/results`. No numbers are fabricated — only real
measurements are reported.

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
                       â”‚
          â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
          â”‚                         â”‚
      FRONTEND                  BACKEND
     React/Vite                FastAPI/Python
          â”‚                         â”‚
          â”‚          API            â”‚
          â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                    â”‚
                       â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
                       â”‚            â”‚            â”‚
                      Chroma       Neo4j       Gemma 3 4B
                       â”‚            â”‚            â”‚
                       â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                    â”‚
                              Research Data
```

The frontend **only** talks to the backend through HTTP APIs. It never directly
touches Neo4j, Chroma, Ollama, or the filesystem. The backend owns all of those
responsibilities.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for full detail.

---

## Features

- [x] **Upload research papers (PDF)** â€” files placed in `data/raw/`
- [x] **Extract text with page-level provenance** â€” PyMuPDF â†’ `data/processed/extracted_text/`
- [x] **Chunk documents** â€” word-based chunks with overlap â†’ `data/processed/chunks/`
- [x] **Extract entities & relationships** â€” local Gemma 3 4B â†’ `data/processed/extractions/`
- [x] **Build knowledge graph in Neo4j** â€” Document/Chunk/Entity graph from extractions
- [x] **Graph retrieval** â€” match question to entities, expand subgraph, return evidence
- [x] **Embed chunks â†’ Chroma vector index** â€” sentence-transformers + Chroma (566 chunks)
- [x] **Query modes: Traditional RAG, GraphRAG, Hybrid RAG** â€” `POST /api/query`
- [x] **Grounded answers with sources / pages / evidence / graph context** â€” cited `[Chunk â€¦]` answers
- [x] **Interactive knowledge-graph visualization (React Flow)** â€” focused + full-graph export
- [x] **Benchmarking module comparing the retrieval approaches** â€” gold set, Hit@k/recall/faithfulness/latency

---

## Technology Stack

| Layer        | Technology                                              |
|--------------|---------------------------------------------------------|
| LLM          | **Groq** (`GROQ_API_KEY`, hosted) with local Ollama fallback   |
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
â”œâ”€â”€ backend/            # FastAPI + all Python / AI / data processing
â”‚   â”œâ”€â”€ app/            #   application package
â”‚   â”‚   â”œâ”€â”€ api/
â”‚   â”‚   â”œâ”€â”€ ingestion/
â”‚   â”‚   â”œâ”€â”€ graph/
â”‚   â”‚   â”œâ”€â”€ llm/
â”‚   â”‚   â”œâ”€â”€ embeddings/
â”‚   â”‚   â”œâ”€â”€ retrieval/
â”‚   â”‚   â”œâ”€â”€ evaluation/
â”‚   â”‚   â”œâ”€â”€ config/
â”‚   â”‚   â””â”€â”€ main.py
â”‚   â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ requirements.txt
â”‚   â””â”€â”€ .env.example
â”œâ”€â”€ frontend/           # Separate React/Vite application
â”‚   â”œâ”€â”€ src/
â”‚   â”‚   â”œâ”€â”€ components/
â”‚   â”‚   â”œâ”€â”€ pages/
â”‚   â”‚   â”œâ”€â”€ services/
â”‚   â”‚   â”œâ”€â”€ hooks/
â”‚   â”‚   â”œâ”€â”€ lib/
â”‚   â”‚   â”œâ”€â”€ App.jsx
â”‚   â”‚   â”œâ”€â”€ main.jsx
â”‚   â”‚   â””â”€â”€ index.css
â”‚   â”œâ”€â”€ public/
â”‚   â”œâ”€â”€ package.json
â”‚   â””â”€â”€ vite.config.js
â”œâ”€â”€ data/               # research data (at root, separate from code)
â”‚   â”œâ”€â”€ raw/
â”‚   â””â”€â”€ processed/
â”‚       â”œâ”€â”€ extracted_text/
â”‚       â””â”€â”€ chunks/
â”œâ”€â”€ docs/               # learning & project documentation
â”œâ”€â”€ scripts/
â”œâ”€â”€ notebooks/experiments/
â”œâ”€â”€ .gitignore
â””â”€â”€ README.md
```

---

## Setup

### Prerequisites

- Python 3.12
- Node.js (>= 18)
- A [Groq](https://console.groq.com) API key (`GROQ_API_KEY`) â€” or
  [Ollama](https://ollama.com) with `gemma3:4b` as a local fallback
- [Neo4j](https://neo4j.com) running locally (Desktop or community)

### 1. LLM (Groq, or Ollama as fallback)

```bash
# Preferred: hosted Groq â€” paste your key into backend/.env
#   GROQ_API_KEY=...
#   GROQ_MODEL=openai/gpt-oss-120b

# Fallback: local Ollama (used automatically when GROQ_API_KEY is unset)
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

### 4. Document ingestion

Place PDFs into `data/raw/`, then either press **Ingest** on the Documents
page or run the pipeline from the CLI:

```bash
cd backend
python -m scripts.ingest_documents       # extract + chunk
python -m scripts.build_vector_index     # embed into Chroma
python -m scripts.build_knowledge_graph  # write entities/relationships to Neo4j
```

> Research papers are **added manually**. GraphIQ does not download papers,
> fabricate research content, or commit copyrighted PDFs to git.

---

## Usage

With the LLM reachable (Groq key or Ollama running), Neo4j reachable
(`backend/.env`), and the vector index
built (`python -m scripts.build_vector_index`):

```bash
# terminal 1 â€” backend (Windows: bind 127.0.0.1 if port 8000 is busy)
cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000

# terminal 2 â€” frontend
cd frontend && npm run dev
```

Open <http://localhost:5173>:

- **Documents** â€” see the corpus, upload a PDF, run the ingestion pipeline.
- **Ask** â€” ask a question in vector / graph / hybrid mode; the answer comes
  back grounded with citations, evidence, and the retrieved subgraph.
- **Knowledge Graph** â€” explore the full graph or focus it on a question.

One-off CLI equivalents live in `backend/scripts/` (`ask.py`, `query_vector.py`,
`query_hybrid.py`, `run_evaluation.py`, â€¦).

---

## Evaluation / Benchmarking

The evaluation module compares **Traditional RAG vs GraphRAG vs Hybrid RAG**
over the same documents, questions, LLM, and procedure. It runs from the CLI
(`scripts/run_evaluation.py`), as a pytest marker, and interactively from the
**Benchmark page** (`/benchmark`) — pick modes + questions, run live, and read
the scored report. No results are fabricated — only real measurements are
reported.

```bash
cd backend
python -m scripts.run_evaluation                # full benchmark (Neo4j+Chroma+LLM)
python -m scripts.run_evaluation --skip-generation   # retrieval metrics only (fast)
pytest tests -m evaluation                      # live benchmark as a test
```

Metrics (see `backend/app/evaluation/metrics.py`): **Hit@k**, **Recall**, **Precision@k**, **MRR**,
**Faithfulness**, and **avg latency** per mode over the 12-question gold set in
`backend/app/evaluation/questions.py`. Results are written to
`data/processed/evaluation/results.json` and served by
`GET /api/evaluation/results`.

---

## Documentation

- [`docs/LEARNING_GUIDE.md`](docs/LEARNING_GUIDE.md) â€” concept-by-concept learning
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) â€” system architecture
- [`docs/API.md`](docs/API.md) â€” API reference
- [`docs/LITERATURE_REVIEW.md`](docs/LITERATURE_REVIEW.md) â€” research-paper literature

---

## Privacy

All inference is **local**. Research papers are never sent to external LLM APIs.
Configuration lives in `backend/.env` (gitignored); secrets are never committed.

---

## Development Phases

| Phase | Goal | Status |
|-------|------|--------|
| 0 | Project setup (this phase) | done |
| 1 | Knowledge-graph fundamentals in Neo4j (schema + traversal) | done |
| 2 | PDF ingestion (PyMuPDF) | done |
| 3 | Chunking | done |
| 4 | Entity + relationship extraction (Gemma/Ollama) | done |
| 5 | Build knowledge graph in Neo4j | done |
| 6 | Graph retrieval | done |
| 7 | GraphRAG generation | done |
| 8 | Embeddings + Chroma | done |
| 9 | Traditional vector RAG | done |
| 10 | Hybrid RAG | done |
| 11 | FastAPI routes | done |
| 12 | Complete React frontend | done |
| 13 | Evaluation / benchmarking | done |

---

## Future Work & Limitations

- (To be completed during the project; see `docs/LEARNING_GUIDE.md`.)
