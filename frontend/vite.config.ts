import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  build: {
    // PrimeVue's theme engine sits in the entry chunk (~145 kB gzipped); screens are split out.
    chunkSizeWarningLimit: 700,
  },
  server: {
    port: 5173,
    // The browser only ever talks to :5173; Vite forwards /api to FastAPI. Same origin in dev
    // means the refresh-token cookie behaves exactly as it will behind nginx in production.
    proxy: {
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/docs': 'http://localhost:8000',
    },
  },
})
