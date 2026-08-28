import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Frontend dev server configuration.
// - Serves the React app in src/
// - Proxies /api requests to the FastAPI backend so the browser never
//   needs to know the backend origin (avoids CORS issues in dev).
export default defineConfig({
  plugins: [react()],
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
