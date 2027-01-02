// « npm run demo » : la page cartes.html, branchée sur un faux Bramio, dans docs/cartes/ pour le site.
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
        .replace(/<link rel="icon"[^>]*>\n/, '<link rel="icon" type="image/svg+xml" href="../images/logo-bramio-icone.svg">\n')
        .replace(/<link rel="apple-touch-icon"[^>]*>\n/, '<link rel="apple-touch-icon" href="../images/icone-180.png">\n')
        .replace('<title>Bramio</title>', '<title>Bramio : démo des cartes</title>')
        .replace('<p id="etat"', '<p class="demo">Démo : réponses inventées, rien n’est envoyé</p>\n  <p id="etat"')
        .replace('<script type="module"', '<script type="module" src="/demo/faux-jarvis.js"></script>\n<script type="module"'),
    },
  }],
});
