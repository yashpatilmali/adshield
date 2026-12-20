import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The dev server forwards /api to FastAPI, so no CORS setup is needed.
const proxy = { '/api': 'http://127.0.0.1:8000' }

// GitHub Pages serves this repo at /adshield/. Local/FastAPI builds stay at /.
const base = process.env.VITE_BASE_PATH || '/'

export default defineConfig({
  base,
  plugins: [react(), tailwindcss()],
  css: { postcss: { plugins: [] } },
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
})
