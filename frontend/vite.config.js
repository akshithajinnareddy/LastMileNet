import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const proxy = {
    '/backend': {
      target: env.VITE_BACKEND_URL || 'http://127.0.0.1:8000',
      changeOrigin: true,
      rewrite: path => path.replace(/^\/backend/, ''),
    },
  }

  return {
    plugins: [react()],
    server: { proxy },
    preview: { proxy },
  }
})
