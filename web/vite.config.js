import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

export default defineConfig({
  plugins: [vue(), vuetify({ autoImport: true })],
  // Só localhost; /api vai para o servidor Python, que corre a guarda de VPN.
  server: { host: '127.0.0.1', proxy: { '/api': 'http://127.0.0.1:8000' }, fs: { allow: ['..'] } },
})
