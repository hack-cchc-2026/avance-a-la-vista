import { defineConfig } from 'vite'
const target = 'http://127.0.0.1:8771'
export default defineConfig({
  base: '/',
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    fs: { allow: ['.', '../pruebas/cortes-semanales'] },
    cors: false,
    proxy: Object.fromEntries(
      [
        '/api',
        '/operacion',
        '/gestion.js',
        '/cchc.js',
        '/gestion.css',
        '/semanal.js',
        '/agentes.js',
        '/ejecutivo.js',
        '/tema.js',
        '/ejemplos',
        '/odinia.html',
        '/chat.js',
        '/app.js',
        '/marca.svg',
        '/style.css',
        '/DMMono.woff',
        '/DMSans.woff',
        '/DMSans-Bold.woff',
      ].map((ruta) => [
        ruta,
        {
          target,
          changeOrigin: true,
          headers: { Origin: target },
          bypass(req: { headers: { origin?: string } }) {
            const origen = req.headers.origin
            if (origen && origen !== 'http://127.0.0.1:5173') return false
            return undefined
          },
        },
      ])
    ),
  },
})
