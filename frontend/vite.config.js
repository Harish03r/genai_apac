import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Crime Intelligence Platform frontend.
// The backend FastAPI gateway runs separately on http://localhost:8000
// (see backend/README / root README for how to start it).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
})
