import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// La API (FastAPI) corre en :8000. En desarrollo, /api se redirige allí: sin CORS ni URLs fijas.
export default defineConfig({
  plugins: [react()],
  // MapLibre carga su worker con una URL relativa: si Vite lo pre-empaqueta, el worker no se encuentra.
  optimizeDeps: { exclude: ['maplibre-gl'] },
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, '') } },
  },
  preview: {
    port: 4173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, '') } },
  },
  build: { chunkSizeWarningLimit: 1600 },
})
