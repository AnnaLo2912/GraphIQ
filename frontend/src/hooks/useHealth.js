import { useCallback, useEffect, useState } from 'react'
import { health as fetchHealth } from '../services/api.js'

// Polls GET /api/health so the header badge and Dashboard always reflect the
// backend + Neo4j + Ollama state. Retries every 20 seconds.
const POLL_MS = 20000

export default function useHealth() {
  const [state, setState] = useState({ loading: true, data: null, error: null })

  const load = useCallback(async () => {
    try {
      const data = await fetchHealth()
      setState({ loading: false, data, error: null })
    } catch (error) {
      setState({ loading: false, data: null, error })
    }
  }, [])

  useEffect(() => {
    load()
    const id = setInterval(load, POLL_MS)
    return () => clearInterval(id)
  }, [load])

  return { ...state, refresh: load }
}
