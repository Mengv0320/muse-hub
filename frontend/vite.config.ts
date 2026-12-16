import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api/ws': {
        target: 'ws://127.0.0.1:8910',
        ws: true,
      },
      '/api': {
        target: 'http://127.0.0.1:8910',
        changeOrigin: true,
      },
      '/mcp': {
        target: 'http://127.0.0.1:8910',
        changeOrigin: true,
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 800,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('lucide-vue-next')) return 'icons'
            if (id.includes('@vue') || id.includes('vue') || id.includes('pinia')) return 'vue-vendor'
            return 'vendor'
          }
          if (id.includes('/i18n/locales/') || id.includes('\\i18n\\locales\\')) return 'i18n-locales'
        },
      },
    },
  },
})
