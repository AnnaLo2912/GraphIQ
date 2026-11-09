import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

// Frontend dev server configuration.
// - Serves the React app in src/
// - Proxies /api requests to the FastAPI backend so the browser never
//   needs to know the backend origin (avoids CORS issues in dev).
// - "@" resolves to src/ so shadcn/ui-style imports work.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
