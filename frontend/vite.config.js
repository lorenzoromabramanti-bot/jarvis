import { defineConfig } from 'vite';
import { accesTelephone } from './server/acces-telephone.js';

export default defineConfig({
  root: '.',
  plugins: [accesTelephone()],
  server: {
    port: 5173,
    host: true,
    // Les adresses IP et localhost passent toujours ; un site piégé qui viserait ce PC par son nom, non.
    allowedHosts: ['.ts.net', '.local', ...(process.env.JARVIS_ORIGINES || '').split(',').map((h) => h.trim()).filter(Boolean)],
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
