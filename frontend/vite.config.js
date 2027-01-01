import { defineConfig } from 'vite';

export default defineConfig({
  root: '.',
  server: {
    port: 5173,
    host: true,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:9999',
        changeOrigin: true,
      },
    },
  },
  // Toutes les pages : sans ca, le build ne contenait que le tableau de bord.
  build: { rollupOptions: { input: ['index.html', 'orbe.html', 'verre.html', 'cartes.html'] } },
  assetsInclude: ['**/*.glb', '**/*.gltf'],
});
