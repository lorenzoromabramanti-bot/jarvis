// L'interface commande le PC. Depuis ce PC (ou « tailscale serve », qui arrive en 127.0.0.1) : ouverte.
// Depuis le Wi-Fi : il faut la clé du lien affiché par Bramio (?cle=…), gardée ensuite dans un cookie.
// Le lien garde sa clé : sur iPhone, l'icône de l'écran d'accueil n'a pas les cookies de Safari.
import { createHash, timingSafeEqual } from 'node:crypto';

const ICI = new Set(['127.0.0.1', '::1', '::ffff:127.0.0.1']);
const empreinte = (s) => createHash('sha256').update(s).digest();
const egale = (a, b) => Boolean(a && b) && timingSafeEqual(empreinte(a), empreinte(b));
const REFUS = `<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Bramio</title>
<body style="background:#000;color:#fff;font:18px/1.5 system-ui;padding:12vh 8vw"><h1>Lien incomplet</h1>
<p>Sur le PC, regarde la fenêtre noire de Bramio et vise son QR code avec l'appareil photo.</p>`;

export function verifier(req, cle = process.env.BRAMIO_CLE_TELEPHONE) {
  if (ICI.has(req.socket.remoteAddress)) return { ok: true };
  const donnee = new URL(req.url, 'http://x').searchParams.get('cle');
  if (egale(donnee, cle)) return { ok: true, poser: true };
  return { ok: egale(/(?:^|;\s*)bramio_cle=([^;]+)/.exec(req.headers.cookie || '')?.[1], cle) };
}

export const accesTelephone = () => ({
  name: 'acces-telephone',
  configureServer(serveur) {
    serveur.middlewares.use((req, res, suite) => {
      const { ok, poser } = verifier(req);
      if (!ok) { res.writeHead(403, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' }); res.end(REFUS); return; }
      res.setHeader('Referrer-Policy', 'no-referrer');
      if (poser) res.setHeader('Set-Cookie', `bramio_cle=${process.env.BRAMIO_CLE_TELEPHONE}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000`);
      suite();
    });
    serveur.httpServer?.prependListener('upgrade', (req, prise) => { if (!verifier(req).ok) prise.destroy(); });
  },
});
