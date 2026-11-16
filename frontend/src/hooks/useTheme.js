import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'graphiq-theme'

function readTheme() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    return stored === 'light' || stored === 'dark' ? stored : 'dark'
  } catch {
    return 'dark'
  }
}

/**
 * Light/dark theme state persisted to localStorage.
 *
 * The initial class is applied by an inline script in index.html (before
 * first paint); this hook keeps <html> in sync as the user toggles.
 */
export default function useTheme() {
  const [theme, setTheme] = useState(readTheme)

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    root.style.colorScheme = theme
    try {
      localStorage.setItem(STORAGE_KEY, theme)
    } catch {
      /* private mode — theme still applies for this session */
    }
  }, [theme])

  const toggle = useCallback(() => {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }, [])

  return { theme, toggle }
}
