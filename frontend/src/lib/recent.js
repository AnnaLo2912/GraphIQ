// Recent questions: kept in localStorage so the Dashboard can show history
// without needing a backend. Phase 11 may move this server-side later.
const KEY = 'graphiq.recentQuestions'
const MAX = 8

export function getRecentQuestions() {
  try {
    const raw = localStorage.getItem(KEY)
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

export function addRecentQuestion(question, mode) {
  try {
    const list = getRecentQuestions().filter((q) => q.question !== question)
    list.unshift({ question, mode, at: Date.now() })
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX)))
  } catch {
    /* storage unavailable: history is a nicety, never a blocker */
  }
}
