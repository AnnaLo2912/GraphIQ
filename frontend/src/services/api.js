// API client foundation.
//
// Central place to talk to the GraphIQ backend. In dev mode the Vite proxy
// forwards /api/* to http://localhost:8000, so the browser only ever sees
// relative URLs (no CORS headaches).
//
// The backend uses a leading "/api" prefix for its routes, which the proxy
// preserves. Specific endpoints (documents, query, graph, stats) are wired
// up in later phases.

const BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body && body.detail) detail = body.detail
    } catch {
      /* non-JSON error body; keep default detail */
    }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body: JSON.stringify(body) }),
}

// Convenience wrapper allowing early smoke tests from the console.
export async function health() {
  return api.get('/health')
}
