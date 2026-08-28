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
  search (FAISS), the LLM (Ollama/Gemma), and file/data processing. It exposes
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

*(Next section added in Phase 1 — Understanding Knowledge Graphs.)*
