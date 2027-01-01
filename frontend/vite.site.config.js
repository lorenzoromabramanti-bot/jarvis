// « npm run demo » : frontend/site/scene.js (et points.js) en un seul fichier pour le site, docs/scene.js.
import { defineConfig } from 'vite';

export default defineConfig({
  publicDir: false,
  build: { outDir: '../docs', emptyOutDir: false, lib: { entry: 'site/scene.js', formats: ['es'], fileName: () => 'scene.js' } },
});
