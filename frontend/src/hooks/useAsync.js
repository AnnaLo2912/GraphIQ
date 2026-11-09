import { useCallback, useEffect, useState } from 'react'

// Tiny async data hook: { loading, data, error, run }.
// Re-runs whenever the dependencies change.
export default function useAsync(fn, deps = []) {
  const [state, setState] = useState({ loading: true, data: null, error: null })

  const run = useCallback(async () => {
    setState((s) => ({ ...s, loading: true }))
    try {
      const data = await fn()
      setState({ loading: false, data, error: null })
      return data
    } catch (error) {
      setState({ loading: false, data: null, error })
      return null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    run()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run])

  return { ...state, run }
}
