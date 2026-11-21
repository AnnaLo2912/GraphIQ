// API client for the GraphIQ backend.
//
// In dev mode the Vite proxy forwards /api/* to http://localhost:8000, so the
// browser only ever sees relative URLs (no CORS headaches).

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

// --- Endpoint wrappers -----------------------------------------------------
//
// GET  /documents     -> { documents: [{ document_id, filename, pages, chunks }] }
// POST /documents/upload   (multipart form: file) -> { document_id, filename }
// POST /documents/ingest   -> { status, ingested, ... }
// POST /query          -> { answer, sources, evidence, graph, stats }
// GET  /graph          -> { nodes: [{id,label,type}], edges: [{source,target,relation}] }

export const listDocuments = () => api.get('/documents')
export const uploadDocument = (file) => {
  const form = new FormData()
  form.append('file', file)
  return api.upload('/documents/upload', form)
}
export const ingestDocuments = () => api.post('/documents/ingest', {})
export const query = (question, mode, topK = 5) =>
  api.post('/query', { question, mode, top_k: topK })
export const fetchGraph = (question, sample = true) => {
  const params = new URLSearchParams()
  if (question) params.set('q', question)
  if (!question && !sample) params.set('sample', 'false')
  const qs = params.toString()
  return api.get(qs ? `/graph?${qs}` : '/graph')
}

// Benchmark (Phase 14)
// GET  /evaluation/questions -> { count, questions: [{ id, question, gold_entities, gold_terms }] }
// GET  /evaluation/results   -> { available, runs: [...], per_question: [...] }
// POST /evaluation/run       -> { state: 'running', done, total, ... }
// GET  /evaluation/status    -> { state, running, done, total, current_mode, ... }
export const evaluationQuestions = () => api.get('/evaluation/questions')
export const evaluationResults = () => api.get('/evaluation/results')
export const evaluationStatus = () => api.get('/evaluation/status')
export const startEvaluation = ({ modes, questionIds, topK = 5, generate = true }) =>
  api.post('/evaluation/run', {
    modes,
    question_ids: questionIds,
    top_k: topK,
    generate,
  })
