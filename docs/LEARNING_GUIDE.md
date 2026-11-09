# GraphIQ — Learning Guide

> This is the **most important project file**. It exists so you genuinely learn
> GraphRAG while building GraphIQ. It grows **phase by phase**, and every phase
> adds the concepts it taught.
>
> Each major concept is explained using the same framework:
>
> - **Simple Definition**
> - **Real-world Analogy**
> - **Technical Explanation**
> - **Small Example**
> - **How GraphIQ Implements It**
> - **Important Code**
> - **Why We Need It**
> - **What Happens Without It**
> - **Common Mistakes**
> - **Viva Questions**

---

## Table of Contents

- [Phase 0 — Project Setup](#phase-0--project-setup)
  - [Why a separate frontend and backend?](#why-a-separate-frontend-and-backend)
  - [HTTP and the client–server model](#http-and-the-client-server-model)
  - [API / REST](#api--rest)
  - [CORS (Cross-Origin Resource Sharing)](#cors)
  - [Environment variables and `.env`](#environment-variables-and-env)
  - [Virtual environments](#virtual-environments)
  - [Why "no functionality yet"?](#why-no-functionality-yet)
  - [JavaScript foundations (frontend)](#javascript-foundations-frontend)

*(Future phases add sections for RAG, embeddings, knowledge graphs, GraphRAG,
hybrid retrieval, evaluation, and viva prep — each on its own row in the TOC.)*

---

## Phase 0 — Project Setup

In Phase 0 we only build the **foundation**: two separate applications (backend +
frontend), their configuration, and their directory structures. No AI
functionality exists yet.

### Why a separate frontend and backend?

**Simple Definition**

We split the project into two programs: a *backend* (Python/FastAPI) that does
all the heavy data + AI work, and a *frontend* (React) that is the user
interface the browser shows.

**Real-world Analogy**

A restaurant: the *frontend* is the dining room and menu (what customers see),
the *backend* is the kitchen (where the cooking happens). Waiters pass orders
between them — that's the **API**.

**Technical Explanation**

- **Backend** runs on a server process, owns the database (Neo4j), the vector
  search (Chroma), the LLM (Ollama/Gemma), and file/data processing. It exposes
  **HTTP endpoints**.
- **Frontend** runs in the browser (a *client*). It renders the UI and calls the
  backend endpoints to get data. It never touches the database or LLM directly.

**Small Example**

You click "Ask" on the Research Assistant page. The frontend sends your question
to the backend's `/query` endpoint. The backend retrieves context, calls Gemma,
and sends back an answer. The frontend just displays it.

**How GraphIQ Implements It**

- `backend/` — FastAPI application with all Python/AI logic.
- `frontend/` — React/Vite application; only talks to the backend over HTTP.
- They stay independent: you could replace the frontend and keep the backend.

**Important Code**

- `backend/app/main.py` — creates the FastAPI app and `GET /health`.
- `frontend/src/services/api.js` — the frontend's HTTP client.
- `frontend/vite.config.js` — proxies `/api` to the backend in dev.

**Why We Need It**

It keeps UI concerns separate from data/AI concerns, so each part is easier to
build, test, explain — and less likely to break the other.

**What Happens Without It**

You get one tangled program where browser code reaches straight into the
database, making it insecure, hard to maintain, and hard to explain.

**Common Mistakes**

- Letting the browser connect directly to Neo4j/Ollama (bypass the backend).
- Storing secrets on the frontend.
- Confusing which process "owns" the data.

**Viva Questions**

- Q: Why not connect the frontend straight to Neo4j?
  A: Neo4j creds would live in the browser, the DB would be exposed, and we lose
  a single controlled point for retrieval + generation logic.

---

### HTTP and the client–server model

**Simple Definition**

HTTP is the language browsers and servers use to exchange messages. A *client*
sends a *request*; a *server* sends back a *response*.

**Real-world Analogy**

Ordering food by phone: you (client) call the restaurant (server), say your
order (request), and the restaurant confirms and delivers (response).

**Technical Explanation**

A request has a **method** (`GET`, `POST`, ...), a **URL/path**, optional
**headers** and a **body**. A response has a **status code** (`200` OK, `404`
Not Found, ...) and a **body** (often JSON).

**Small Example**

```
GET /health
→ 200 {"status": "ok", ...}
```

**How GraphIQ Implements It**

- Backend defines routes (`@app.get("/health")`).
- Frontend calls them with `fetch` (in `services/api.js`).

**Important Code**

- `backend/app/main.py`: `@app.get("/health")`
- `frontend/src/services/api.js`: `fetch(...)`

**Why We Need It**

It's the mechanism for frontend↔backend communication.

**What Happens Without It**

The two applications cannot talk to each other.

**Common Mistakes**

- Using the wrong HTTP method (e.g., `GET` for an upload).
- Not handling non-`2xx` status codes.

**Viva Questions**

- Q: What is HTTP?
  A: The request/response protocol clients and servers use to communicate.

---

### API / REST

**Simple Definition**

An **API** (Application Programming Interface) is a defined set of endpoints a
program exposes for others to use. **REST** is a common style of designing APIs
around resources and HTTP methods.

**Real-world Analogy**

The waiter at a restaurant is the "API" between you and the kitchen: a standard,
defined way to request dishes.

**Technical Explanation**

Endpoints map to resources (`/documents`, `/query`). `GET` reads, `POST`
creates/triggers, etc. Responses are usually JSON. FastAPI builds REST-style
APIs from Python functions and Pydantic models.

**Small Example**

```
GET  /documents   → list documents
POST /query       → ask a question, get an answer
```

**How GraphIQ Implements It**

`backend/app/api/routes.py` will hold the endpoint definitions (filled in later
phases).

**Why We Need It**

A clean, documented contract between frontend and backend.

**What Happens Without It**

Ad-hoc, inconsistent data exchange that is hard to debug or extend.

**Common Mistakes**

- Returning unstructured/undocumented responses.
- Not validating request bodies.

**Viva Questions**

- Q: What is an endpoint?
  A: A URL+method pair that triggers a server action, e.g. `POST /query`.

---

### CORS

**Simple Definition**

CORS is a browser security mechanism controlling whether a web page at one
origin may call an API at another origin.

**Real-world Analogy**

A bouncer checking your ID before letting you into a club only if you're on the
guest list.

**Technical Explanation**

The browser blocks cross-origin requests unless the server responds with
`Access-Control-Allow-Origin`. FastAPI's `CORSMiddleware` sets these headers for
the allow-listed origins.

**How GraphIQ Implements It**

`backend/app/main.py` adds `CORSMiddleware` with origins from
`CORS_ORIGINS` (config). The dev frontend origin `http://localhost:5173` is
approved. The Vite proxy also avoids CORS by making same-origin requests.

**Why We Need It**

Without it, the browser may refuse to talk to the backend.

**What Happens Without It**

Blank/failed requests in the browser console, even though the backend works.

**Common Mistakes**

- Forgetting to include the frontend origin.
- Opening up CORS to `*` (all origins) in production.

**Viva Questions**

- Q: What does CORS stand for and why do we need it?
  A: Cross-Origin Resource Sharing; it lets a browser page call an API on a
  different origin. We configure the backend to allow our frontend origin.

---

### Environment variables and `.env`

**Simple Definition**

Configuration values (like Neo4j password, model names) stored outside the code
so they are not hard-coded or committed.

**Real-world Analogy**

A guest list kept at the door rather than printed on every invitation.

**Technical Explanation**

`.env` holds `KEY=VALUE` lines. `python-dotenv` loads them into the process.
Secrets are never committed; only `.env.example` (a template) is committed.

**How GraphIQ Implements It**

- `backend/.env.example` — template with defaults.
- Copy to `backend/.env`, fill in real values.
- `backend/app/config/settings.py` reads them via `load_dotenv()` and exposes
  a `settings` object.

**Important Code**

- `backend/app/config/settings.py`

**Why We Need It**

Separation of config from code; keeps secrets private; easy to change per
machine.

**What Happens Without It**

Secrets get hard-coded and may be committed to git.

**Common Mistakes**

- Committing the real `.env`.
- Hard-coding secrets in source.

**Viva Questions**

- Q: Why keep `.env` out of git?
  A: It contains secrets; `.gitignore` + `.env.example` keep config shareable
  while secrets stay local.

---

### Virtual environments

**Simple Definition**

An isolated folder containing this project's Python interpreter and packages.

**Real-world Analogy**

A dedicated toolbox per project, so nails for one project don't end up in
another.

**Technical Explanation**

`python -m venv .venv` creates an isolated environment. `pip install -r
requirements.txt` installs project deps there, separate from other projects.

**How GraphIQ Implements It**

`backend/.venv` (gitignored). Dependencies in `backend/requirements.txt`.

**Why We Need It**

Different projects need different package versions without conflicts.

**What Happens Without It**

Package version conflicts across projects; environment drift.

**Common Mistakes**

- Installing packages globally.
- Committing the virtualenv.

**Viva Questions**

- Q: What is a virtual environment?
  A: An isolated Python environment per project so dependencies don't clash.

---

### Why "no functionality yet"?

This phase deliberately implements no RAG/PDF/embedding/Neo4j logic. We scaffold
correctly and **prove the foundation works** (backend boots, frontend builds)
before layering complexity. Each later phase adds one concept, then commits.

---

### JavaScript foundations (frontend)

The frontend uses **JavaScript with JSX**. Fundamentals we'll use throughout:

**Component:** a function returning UI (e.g. a page). Files use `.jsx`.

```jsx
export default function Dashboard() {
  return <h1>Dashboard</h1>
}
```

**Props:** inputs passed to a component (`<PagePlaceholder title="Dashboard" />`).

**State & hooks:** `useState` holds data that changes; `useEffect` runs code on
render. **`async/await`** handles API calls; **`fetch`** performs them.

**Conditional rendering / loading / error states:** show different UI depending
on whether data is loading, loaded, or failed.

We will dive into each of these in detail in Phase 12 when the full frontend is
built. For now, the foundation:

**Important Code**

- `frontend/src/main.jsx` — React entry point.
- `frontend/src/App.jsx` — route table.
- `frontend/src/pages/*.jsx` — placeholder pages.
- `frontend/src/services/api.js` — API client.

---

## Running the project

**Backend**

```bash
cd backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

---

## Phase 1 — Knowledge Graphs in Neo4j

Phase 1 established the Neo4j connection and the generic traversal helpers used
to explore the graph. The graph itself is built from the research papers
(Phases 4–5) — there is no hand-written example data.

**What lives in the code:**

- `app/graph/neo4j_client.py` — async driver wrapper (connect, query, write).
- `app/graph/graph_schema.py` — the Document/Chunk/Entity schema plus generic
  queries: `CYPHER_EGO_GRAPH` (1-hop around an entity), `CYPHER_MULTI_HOP`
  (paths of length 1..N), `CYPHER_DUMP_ALL`, `CYPHER_COUNT_LABELS`.
- `app/graph/graph_builder.py` — `ego_graph()`, `multi_hop()`, `dump_all()`,
  `count_labels()` helpers for exploration and debugging.

**Core model:**

```
(:Document {document_id, filename})
    -[:HAS_CHUNK]->
(:Chunk {chunk_id, page_number, chunk_index})
    -[:MENTIONS]->
(:Entity {name})
```

Entity-to-entity relationships created by extraction carry the extracted
relation as their type (e.g. `-[:EXTENDS]->`); graph retrieval in Phase 6
traverses exactly those edges.

---

## Phase 2 — PDF Ingestion

In Phase 2 we extract the **text** from your research PDFs **before** any AI is
involved. The goal is to get clean, machine-readable text with **page-level
provenance** — every piece of text knows which document and which page it came
from.

### PDF extraction

**Simple Definition**

PDF extraction reads the text out of a PDF file so we can work with it as
plain text.

**Real-world Analogy**

Like OCR/typing a printed page into a Word document — you end up with the words,
not the pictures.

**Technical Explanation**

A PDF stores *rendering instructions* (glyphs, positions), not simple text. A
library like **PyMuPDF** interprets those instructions and returns the text per
page (and can render images, tables, etc.).

**Small Example**

```python
import pymupdf
pdf = pymupdf.open("paper.pdf")
page = pdf.load_page(0)
text = page.get_text("text")
```

**How GraphIQ Implements It**

`pdf_loader.extract_pdf()` opens the file with PyMuPDF and reads text from every
page, one at a time.

**Important Code**

`backend/app/ingestion/pdf_loader.py` — `extract_pdf()`.

**Why We Need It**

It is the first step of the whole pipeline; without text we have nothing to
chunk or embed.

**What Happens Without It**

We can only retrieve from whole unprocessed files (no per-page search).

**Common Mistakes**

- Assuming PDFs always contain extractable text (scanned PDFs need OCR).
- Forgetting that `get_text` may return empty for image-only or
  scanned pages.

**Viva Questions**

- Q: Why can't we just open a PDF like a text file?
  A: Because a PDF stores glyphs/positions, not necessarily structured text, so
  a library must interpret it.

---

### Page-level provenance

**Simple Definition**

Provenance means knowing exactly **where** a piece of information came from. Here
it means: for each extracted page, we remember the document id, filename, and
page number.

**Real-world Analogy**

A citation in an essay — a footnote that says "source, page 27".

**Technical Explanation**

Each `PageText` record carries `document_id`, `filename`, and `page_number`, so
at retrieval time we can trace any text back to its source.

**How GraphIQ Implements It**

`models.PageText` and `models.ExtractedDocument` store this metadata; the loader
fills it in from the PDF.

**Important Code**

`backend/app/ingestion/models.py` — `PageText`, `ExtractedDocument`.

**Why We Need It**

It is the foundation of GraphIQ's evidence/source display: the UI can tell the
user *which paper and which page* an answer came from.

**What Happens Without It**

We could retrieve text but not tell the user where it came from (bad for
trust and for the seminar demo).

**Common Mistakes**

- Losing the page number when joining text across pages.
- Using a random id each run so the same document gets a different id (breaks
  provenance). We hash the filename instead.

**Viva Questions**

- Q: What is provenance and why is it important?
  A: It records where each fact came from (document + page), enabling
  source-grounded, verifiable answers.

---

### Document metadata

**Simple Definition**

Metadata is information *about* the document rather than its body text (e.g.
title, author, page count).

**Technical Explanation**

We capture the page count and the PDF's embedded metadata fields (title,
author, etc.) when present. Some PDFs (like `Microsoft_GraphRag.pdf`) have no
embedded metadata, so we handle that gracefully.

**How GraphIQ Implements It**

`ExtractedDocument.page_count` and `ExtractedDocument.metadata`.

**Why We Need It**

Useful for the Documents page and for filtering during evaluation.

**What Happens Without It**

Less context about each document; cannot show page counts in the UI.

**Common Mistakes**

- Assuming every PDF has title/author metadata (most academic PDFs do not).

---

### Text normalization

**Simple Definition**

Cleaning raw extracted text so it is consistent (line endings, spacing, blanks).

**Technical Explanation**

We collapse line endings, trim whitespace, collapse multiple spaces, and remove
excess blank lines so downstream chunking/embedding sees tidy text.

**How GraphIQ Implements It**

`pdf_loader.normalize_text()`.

**Why We Need It**

Raw extracted text can have odd spacing/line breaks; clean text chunks better
and embeds more consistently.

**What Happens Without It**

Messy text → noisy chunks → worse retrieval.

**Common Mistakes**

- Destroying meaningful paragraph breaks by over-normalising.
- Normalising too little so whitespace varies.

---

## Running Phase 2 ingestion

From `backend/` (venv active):

```bash
python -m scripts.ingest_documents
```

Output (for your corpus):

```
[+] Microsoft_GraphRag.pdf: 26 pages, 89555 chars -> 116f038157e3123f.json
... (all 6 extracted)
Done. 6 extracted, 0 failed, 6 total.
```

Extracted JSON is written to `data/processed/extracted_text/` and is **gitignored**
(contains copyrighted research content). Re-running is idempotent because the
document id is a hash of the filename.

---

## Phase 3 — Chunking

In Phase 3 we split each document into smaller, overlapping **chunks**. This is a
foundational step for both embedding (Phase 8) and LLM-based extraction
(Phase 4).

### Why chunking is required

**Simple Definition**

Chunking means cutting a long document into smaller, self-contained pieces that
we can process, embed, and retrieve individually.

**Real-world Analogy**

Like splitting a long book into chapters, then paragraphs: you can reference a
specific paragraph without carrying the whole book around.

**Technical Explanation**

Two reasons we chunk:
1. **LLM context windows are limited** — Gemma 3 4B only "sees" a fixed number of
   tokens. A whole paper is too big to fit.
2. **Retrieval precision** — embedding/retrieving a small, focused passage is far
   more accurate than a giant blob that mixes many topics.

**Small Example**

A 2000-word paper split into chunks of 200 words gives ~10 retrievable units
instead of one huge unit.

**How GraphIQ Implements It**

`ingestion/chunker.py` splits each page's text into word-windows.

**Important Code**

`chunk_page_text()` and `chunk_document()` in `chunker.py`.

**Why We Need It**

Without chunks, we cannot fit documents into the model or retrieve precise
evidence.

**What Happens Without It**

We'd have to feed entire papers to the model (too big) or match whole documents
(imprecise).

**Common Mistakes**

- Chunking **across** page boundaries and losing page provenance (we chunk
  **within** each page so every chunk maps to one page).
- Making chunks too large (dilutes recall) or too small (breaks context).

**Viva Questions**

- Q: Why can't we just feed the whole document to the LLM?
  A: Context-window limits and retrieval precision both demand smaller units.

---

### Chunk size and overlap

**Simple Definition**

- **Chunk size** = how much text each chunk holds (e.g. 200 words).
- **Overlap** = how much of a chunk is repeated in its neighbour (e.g. 50 words).

**Real-world Analogy**

Feeding a long string through your hands with a bit of overlap so you don't drop
information where chunks meet.

**Technical Explanation**

We slide a fixed-size window over the words with a step of `size - overlap`,
so consecutive chunks share `overlap` words. This keeps context that straddles
a boundary from being lost.

```
chunk0: [words 0..199]
chunk1: [words 150..349]   (50-word overlap with chunk0)
chunk2: [words 300..499]
```

**How GraphIQ Implements It**

`_window_chunks(words, window, overlap)`; defaults `CHUNK_SIZE_WORDS=200`,
`CHUNK_OVERLAP_WORDS=50` in `settings`.

**Important Code**

`_window_chunks()` in `chunker.py`; config in `app/config/settings.py`.

**Why We Need It**

Overlap prevents important context from being cut in half at a boundary.

**What Happens Without It**

A sentence split across two chunks is incomplete in each, hurting retrieval and
the answer.

**Common Mistakes**

- Overlap ≥ size (degenerates to no movement).
- Not tuning size to the model's typical token-per-chunk comfort.

**Viva Questions**

- Q: Why use overlap?
  A: So context spanning a chunk boundary is preserved in both neighbouring
  chunks.

---

### Chunk quality and trade-offs

**Simple Definition**

Good chunks are small enough to be precise and large enough to be
self-contained.

**Trade-offs**

| Chunk size | Pros                    | Cons                    |
|------------|-------------------------|-------------------------|
| Too small  | precise, high recall    | context split, many chunks |
| Too large  | self-contained context  | diluted relevance, may overflow context |

**How GraphIQ Implements It**

Word-count-based chunking with a configurable size/overlap you can tune per
corpus.

**Common Mistakes**

- Copy-pasting "optimal" numbers without testing them on your own documents.

**Viva Questions**

- Q: What's the trade-off of a large chunk size?
  A: More self-contained context but lower retrieval precision.

---

## Running Phase 3 chunking

From `backend/` (venv active):

```bash
python -m scripts.chunk_documents
```

Output:

```
Microsoft_GraphRag.pdf: 26 pages -> 101 chunks
... (all 6)
Done. Total chunks: 566
```

Chunk JSON is written to `data/processed/chunks/` and is **gitignored** (contains
copyrighted paper text).

---

## Phase 4 — Entity & Relationship Extraction

Now that our papers are split into clean, overlapping chunks, we ask a local LLM
to read each chunk and pull out the **entities** (concepts, methods, models,
papers) and the **relationships** between them. These triples are the raw
material that later gets written into the Neo4j knowledge graph (Phase 5).

Phase 4 uses the local **Gemma 3 4B** model via **Ollama**. All inference happens
on this machine, so research-paper content never leaves it.

### Why entity extraction is required

**Simple Definition**

From each chunk we identify the important named things (entities) and the
labelled connections between them (relationships), like `GraphRAG -[USES]->
Knowledge Graph`.

**Real-world Analogy**

Like an underlining exercise: a reader highlights the key terms in a paragraph,
then draws arrows between terms that relate to each other.

**Technical Explanation**

GraphRAG moves from a document-centric view (a paper is a blob of text) to an
**entity-centric view** (a paper is a network of concepts and their links).
Search then reasons over that network instead of raw words.

**Small Example**

From *"GraphRAG extends RAG by using a Knowledge Graph"* we extract:

- entities: `GraphRAG`, `RAG`, `Knowledge Graph`
- relationships: `GraphRAG -[EXTENDS]-> RAG`, `GraphRAG -[USES]-> Knowledge Graph`

**How GraphIQ Implements It**

`llm/ollama_client.py` wraps Ollama's `/api/generate`; `llm/extraction.py` builds
a structured prompt, sends each chunk, and parses/validates the returned JSON;
`llm/models.py` defines the Pydantic output models.

**Important Code**

`extract_from_text()` and `extract_chunk()` in `llm/extraction.py`, plus
`OllamaClient` in `llm/ollama_client.py`.

**Why We Need It**

Entity extraction is what turns chunks into a queryable **graph**. Without it we
only have text, not structure.

**What Happens Without It**

The knowledge graph (and graph-powered retrieval in later phases) would have
nothing to store or query.

### Structured prompting and JSON output

Asking a small local model for reliable JSON requires three tricks:

1. **`format="json"`** — Ollama constrains output to a JSON object, eliminating
   most prose.
2. **A strict schema in the prompt** — we give the model an exact example to
   mirror (`EXAMPLE_JSON`).
3. **Robust parsing** — `_parse_json_object()` still handles stray code fences or
   surrounding prose if the model ignores `format`.

**Important Code**

`build_user_prompt()`, `_parse_json_object()`, `_validate()` in
`llm/extraction.py`.

### Normalization

Raw model output is inconsistent, so we tidy it:

- **Entities** — `normalize_entity()` collapses whitespace and trims quotes.
- **Relations** — `normalize_relation()` uppercases and converts spaces to
  underscores (`"is a part of"` → `"IS_A_PART_OF"`).

This makes graph edges consistent and mergable later.

### Handling dirty LLM output

`extract_from_text()` validates the parsed JSON against the Pydantic models. If
the model returns unusable output it is re-prompted once ("Output ONLY the
JSON..."); if that still fails, we return empty lists so the pipeline continues.

**Why We Need It**

Small local models occasionally emit malformed JSON. Without repair we'd lose
whole chunks to one bad token.

### Running Phase 4 extraction

From `backend/` (venv active):

```bash
python -m scripts.extract_entities --limit 2   # small test run
python -m scripts.extract_entities             # resume: process all pending chunks
python -m scripts.extract_entities --force     # discard and redo everything
python -m scripts.extract_entities --doc <id>  # only one document
```

Extraction **resumes by default**: chunks that already have a record in
`data/processed/extractions/<doc>.extractions.json` are skipped, failed chunks
are *not* saved (so the next run retries them), and output is flushed while the
run progresses — interrupting with Ctrl+C loses at most the current chunk.
`--limit` caps how many chunks are processed *this run* (0 = all pending, or
the `MAX_EXTRACT_CHUNKS` default). Start small — each call takes ~15-20s on
Gemma 3 4B.

Sample output:

```
Ollama OK (gemma3:4b)
Chunks: 566 total | 20 already extracted | 2 to do
  [2/2] ok=2 failed=0 elapsed=39s
Done. 2 chunks extracted, 0 failed -> .../data/processed/extractions
```

Extraction JSON is written to `data/processed/extractions/` (one file per
document) and is **gitignored** along with the rest of `data/processed/*`
(copyrighted paper text).

### Summary

- Chunks → entities + relationships with a local Gemma 3 4B model.
- Structured prompting + `format="json"` + robust parsing makes output usable.
- Normalization gives consistent, mergable triples.
- 42 tests across Phases 0-4 pass (`pytest -q`).

---

## Phase 5 — Writing the Knowledge Graph into Neo4j

Phase 4 gave us entities + relationships per chunk, sitting in JSON files. Phase 5
moves that data into the **Neo4j knowledge graph**, turning a pile of extracted
triples into a real, queryable graph. This is the heart of the *graph* in
GraphRAG.

### Why we build the graph

**Simple Definition**

We store each chunk's entities and relationships as labeled nodes and edges in
Neo4j, alongside the document and chunk they came from.

**Real-world Analogy**

From the underlined notes of Phase 4, we now write index cards (entities) and
draw arrows between them (relationships), then file the cards under the
document that produced them.

**Technical Explanation**

Retrieval in later phases (Phase 6) will traverse this graph — starting at an
entity and following relationships across documents. Storing extraction output
in Neo4j (instead of only in JSON) is what makes that traversal possible.

**Small Example**

`GraphRAG -[EXTENDS]-> RAG` becomes a `(:Entity {name:'GraphRAG'})` node and a
`(:Entity {name:'RAG'})` node joined by an `EXTENDS` edge.

**How GraphIQ Implements It**

`graph/graph_schema.py` defines the Document/Chunk/Entity schema and the Cypher;
`graph/graph_builder.py` writes each extraction record; `scripts/build_knowledge_graph.py`
runs the whole build over the extractions folder.

**Why We Need It**

Without a built graph, GraphRAG's graph traversal has nothing to traverse.

### The Phase 5 graph schema

```
(:Document {document_id, filename})
    -[:HAS_CHUNK]->
(:Chunk {chunk_id, page_number, chunk_index})
    -[:MENTIONS]->
(:Entity {name})
```

Between entities, the relationship **type** is the extracted relation
(`-[:EXTENDS]->`, `-[:USES]->`). Using real relationship types keeps the graph
idiomatic so Phase 6 retrieval can pattern-match on the type.

### Safety: dynamic relationship types

Extracted relationship types are arbitrary LLM strings. Cypher does **not** allow
a relationship type as a bare parameter, so the type must be formatted into the
query string. To avoid Cypher injection, `safe_relation_type()` validates the
string against a strict pattern (`^[A-Za-z][A-Za-z0-9_]*$`, max 64 chars) before
it is ever interpolated; anything unsafe is **skipped**, never used raw.
Entity names are always passed as parameters.

**Important Code**

`safe_relation_type()` and `relationship_cypher()` in `graph/graph_schema.py`.

### Idempotent writes with MERGE

All writes use `MERGE`, so re-running the build never duplicates nodes or edges.
This makes the build safe to run repeatedly and to resume after a failure.

### Running the Phase 5 build

From `backend/` (venv active):

```bash
python -m scripts.build_knowledge_graph
```

`--clear` removes the previously built Document/Chunk/Entity graph first.
`--limit N` restricts the number of records.

Output (for 20 chunks of the flagship paper):

```
Neo4j connected (neo4j+s://5769583e.databases.neo4j.io)
Done: 20 chunks, 38 relationships written.
Distinct entities in graph: 12
Relationship types: ['EXTENDS', 'USES']
  (GraphRAG) -[EXTENDS]-> (RAG)
  (GraphRAG) -[USES]-> (Knowledge Graph)
```

Note that 38 relationships written map to only 4 distinct triples — `MERGE`
deduplicates the same triple extracted from many overlapping chunks.

### A caution about extraction noise

The build is only as good as the extraction. In our run, a spurious entity
`NeoChip` appeared in the graph — a likely confusion by the small local model
when glossing a chunk. This is expected noise when using a 7B model; later phases
may add deduplication/curation heuristics (e.g. merging near-duplicate entity
names).

### Summary

- Extraction output is written to Neo4j as Document → Chunk → Entity nodes with
  extracted relationship types between entities.
- `MERGE` makes the build idempotent.
- Dynamic relationship types are validated before injection (no Cypher
  injection).
- 62 unit tests + 2 live integration tests pass across Phases 0-5.

---

## Phase 6 — Graph Retrieval

With the knowledge graph built, we can finally *use* it. Phase 6 answers the
question: given a natural-language question, **which part of the graph is
relevant**, and **which chunks support the answer**? That retrieved subgraph +
evidence is exactly what the generation step (Phase 7) will feed to the LLM.

### Why graph retrieval is required

**Simple Definition**

Retrieval turns a question into a small, relevant slice of the graph — the
entities it mentions, their relationships, and the source chunks they came from.

**Real-world Analogy**

Like a librarian who, given a question, walks to the right section of the
catalogue, pulls the relevant index cards, and hands you the source books that
support them.

**Technical Explanation**

A graph is only useful if we can *find* things in it. Retrieval is the bridge
between "a question in plain English" and "the subgraph + evidence the model
should reason over." In full GraphRAG, retrieval also prunes the graph down to a
manageable context window.

**Small Example**

For *"How does GraphRAG relate to RAG?"* retrieval returns:

- matched entities: `GraphRAG`, `RAG`
- edges: `GraphRAG -[EXTENDS]-> RAG`, `GraphRAG -[USES]-> Knowledge Graph`
- evidence: the chunks that mention those entities

**How GraphIQ Implements It**

`retrieval/entity_linker.py` matches the question to entity names;
`retrieval/graph_retriever.py` traverses from those entities (1-hop or multi-hop)
and collects evidence chunks; `retrieval/queries.py` holds the Cypher;
`scripts/query_graph.py` is the CLI to try it.

**Why We Need It**

Without retrieval, we cannot find the relevant subgraph, and the LLM would get
either nothing or the entire graph.

### Step 1 — Matching the question to entities (no embeddings yet)

The full GraphRAG pipeline uses embeddings (Phase 8) to map a question to graph
entities. Until then we use a simple, transparent **keyword matcher**
(`match_entities`):

- An entity matches if its lower-cased name appears as a substring of the query
  (e.g. `RAG` in "how does GraphRAG extend RAG?").
- Or if every significant (non-stopword) token of the entity name appears in the
  query, so "Knowledge Graph" matches "what is graph knowledge?".

Stopwords (`the`, `of`, `and`, …) are ignored. This is deliberately imprecise,
but it lets us exercise the whole retrieval → evidence pipeline now and swap in
embeddings later without redesigning anything.

**Important Code**

`match_entities()` in `retrieval/entity_linker.py`.

### Step 2 — Traversing the graph from matched entities

Once we have seed entities, we expand:

- **1-hop (ego)** — direct neighbours and the relationships between them (the
  `CYPHER_ENTITY_NEIGHBORS` query).
- **multi-hop** — up to `hops` degrees of separation via variable-length
  traversal (`CYPHER_ENTITY_EXPANSION`). The hop count is an integer we control,
  so it is interpolated safely (Cypher disallows a bare parameter for path
  bounds).

**Important Code**

`_collect_edges()` and `_collect_expansion()` in `retrieval/graph_retriever.py`.

### Step 3 — Collecting grounded evidence

Retrieval isn't just the graph — it must tie back to the source. For each matched
entity we look up the chunks that `MENTION` it, then resolve each chunk's source
filename from its owning Document. This gives the model **grounded, traceable
evidence** with page numbers (which the frontend later displays as citations).

**Important Code**

`_collect_evidence()` in `retrieval/graph_retriever.py`.

### Running Phase 6 retrieval

From `backend/` (venv active):

```bash
python -m scripts.query_graph "How does GraphRAG relate to RAG?"
```

Output (live, on the current graph):

```
Matched entities (2):
  - GraphRAG
  - RAG

Entity-entity edges (2):
  (GraphRAG) -[EXTENDS]-> (RAG)
  (GraphRAG) -[USES]-> (Knowledge Graph)

Evidence chunks (19):
  Microsoft_GraphRag.pdf p.1  (116f038157e3123f-00000)  mentions ['GraphRAG', 'RAG']
  ...
```

`--hops 2` expands to two degrees of separation (e.g. adding `Knowledge Graph`).

### Honest limitations

- **Keyword matching is crude**: it misses synonyms and paraphrase, and can over-match.
  Embeddings (Phase 8) will replace it for better entity linking.
- **Small graph right now**: only 20 chunks of the flagship paper are extracted, so
  most questions outside that paper's scope will match nothing. Extracting more
  chunks fixes this (slow on local Gemma 3 4B).
- **LLM extraction noise** (e.g. the spurious `NeoChip`) propagates into
  retrieval results.

### Summary

- Retrieval maps a question to entities, expands the subgraph, and returns
  grounded evidence chunks.
- A transparent keyword linker stands in for embeddings until Phase 8.
- Multi-hop expansion enables relationship-following queries.
- The unit test suite passes across Phases 0-6.

*(Next section added in Phase 7 — GraphRAG Generation.)*
