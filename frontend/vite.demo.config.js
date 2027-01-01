// « npm run demo » : la page cartes.html, branchée sur un faux JARVIS, dans docs/cartes/ pour le site.
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  publicDir: false,
  build: { outDir: '../docs/cartes', emptyOutDir: true, rollupOptions: { input: 'cartes.html' } },
  plugins: [{
    name: 'demo',
    transformIndexHtml: {
      order: 'pre',
      handler: (html) => html
        .replace(/<link rel="(?:icon|apple-touch-icon)"[^>]*>\n/g, '')
        .replace('<title>JARVIS</title>', '<title>JARVIS : démo des cartes</title>')
        .replace('<p id="etat"', '<p class="demo">Démo : réponses inventées, rien n’est envoyé</p>\n  <p id="etat"')
        .replace('<script type="module"', '<script type="module" src="/demo/faux-jarvis.js"></script>\n<script type="module"'),
    },
  }],
});
