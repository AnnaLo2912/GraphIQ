// API client for the GraphIQ backend.
//
// In dev mode the Vite proxy forwards /api/* to http://localhost:8000, so the
// browser only ever sees relative URLs (no CORS headaches).
//
// Endpoints beyond /health land in Phase 11 (routes) and Phase 13
// (evaluation). Until then the backend answers 404, which we surface as an
// `ApiNotReady` error so the UI can show a friendly "not available yet"
// state instead of a scary failure.

const BASE = '/api'

export class ApiNotReady extends Error {
  constructor(path, status) {
    super(`Endpoint ${path} is not available yet (HTTP ${status})`)
    this.name = 'ApiNotReady'
    this.path = path
    this.status = status
  }
}

async function request(path, options = {}) {
  // FormData bodies must NOT get a JSON content type — the browser sets the
  // multipart boundary itself.
  const isForm = options.body instanceof FormData
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      ...(isForm ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers || {}),
    },
  })
  if (res.status === 404 || res.status === 405) {
    throw new ApiNotReady(path, res.status)
  }
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body && body.detail) detail = body.detail
    } catch {
      /* non-JSON error body: keep generic detail */
    }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body: JSON.stringify(body) }),
  upload: (path, formData) => request(path, { method: 'POST', body: formData }),
}

// --- Endpoint wrappers (contract for Phase 11 / 13) -------------------------
//
// GET  /health        -> { status, app, version, ollama_model, neo4j_connected, ... }
// GET  /stats         -> { documents, chunks, entities, relationships, ... }
// GET  /documents     -> { documents: [{ document_id, filename, pages, chunks }] }
// POST /documents/upload   (multipart form: file) -> { document_id, filename }
// POST /documents/ingest   -> { status, ingested, ... }
// POST /query          -> { answer, sources, evidence, graph, stats }
// GET  /graph          -> { nodes: [{id,label,type}], edges: [{source,target,relation}] }
// GET  /evaluation/results -> { runs: [{mode, hit_at_k, recall, faithfulness, avg_latency_ms}] }

export const health = () => api.get('/health')
export const stats = () => api.get('/stats')
export const listDocuments = () => api.get('/documents')
export const uploadDocument = (file) => {
  const form = new FormData()
  form.append('file', file)
  return api.upload('/documents/upload', form)
}
export const ingestDocuments = () => api.post('/documents/ingest', {})
export const query = (question, mode, topK = 5) =>
  api.post('/query', { question, mode, top_k: topK })
export const fetchGraph = (question) =>
  api.get(question ? `/graph?q=${encodeURIComponent(question)}` : '/graph')
export const evaluationResults = () => api.get('/evaluation/results')
