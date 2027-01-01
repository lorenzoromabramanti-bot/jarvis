// Interface « cartes » de bout en bout : page réelle (Vite) + serveur réel du HUD + faux JARVIS sur WebSocket.
// Il faut Playwright (global ou npx). Usage : node _test_cartes.mjs [dossier_captures]
import assert from 'node:assert';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { WebSocketServer } from 'ws';
import { createServer } from 'vite';
import { anniversaire, demandeOui, estEchec, lireLampe, lirePrix, veutCarteAnniv } from './src/cartes/comprendre.js';

const { chromium } = createRequire(import.meta.url)('playwright');
const ici = path.dirname(fileURLToPath(import.meta.url));
const captures = process.argv[2];

/* ---------- compréhension, sans navigateur ---------- */
assert.deepEqual(lirePrix('−30 % sur 89 €'), [30, 89]);
assert.deepEqual(lirePrix('89,50 euros moins 20%'), [20, 89.5]);
for (const s of ['30 % de 89', 'batterie à 30 %', '130 % sur 89', '20 % sur 3 articles à 15 €', 'quelle heure est-il']) assert.equal(lirePrix(s), null, s);
assert.deepEqual(lireLampe('Éteins le salon.'), { allumer: false, quoi: 'le salon' });
assert.deepEqual(lireLampe('allume la lumière de la chambre'), { allumer: true, quoi: 'la lumière de la chambre' });
for (const s of ['éteins le pc', 'éteins le RGB', 'allume la télé', 'comment on éteint le salon', 'éteins le salon et mets un minuteur']) assert.equal(lireLampe(s), null, s);
assert.deepEqual(anniversaire('2012-05-03', new Date(2027, 4, 2)), { age: 14, cestLeJour: false });
assert.deepEqual(anniversaire('2012-05-03', new Date(2027, 4, 3)), { age: 15, cestLeJour: true });
assert.deepEqual(anniversaire('2012-02-29', new Date(2027, 1, 28)), { age: 15, cestLeJour: true });
assert.equal(anniversaire(undefined), null);
assert.ok(veutCarteAnniv("Montre ma carte d'anniversaire") && !veutCarteAnniv('mon anniversaire est le 3 mai 2012'));
assert.ok(demandeOui('Dites « oui » pour lancer, ou « non ».') && !demandeOui('Oui, bien sûr.'));
assert.ok(estEchec("Je n'ai pas pu éteindre salon") && !estEchec("J'éteins salon."));

/* ---------- faux JARVIS : mêmes messages que main2.py ---------- */
const recus = []; let prise;
const wss = new WebSocketServer({ port: 18765 });
const dire = (o) => prise.send(JSON.stringify(o));
const texte = (t) => dire({ action: 'jarvis_text', text: t });
let reglages = {}; let ampouleMorte = false; let ecoutes = 0;
wss.on('connection', (ws) => {
  prise = ws;
  ws.on('message', async (brut) => {
    const m = JSON.parse(brut);
    if (m.token) { ws.send('{"type":"auth_ok"}'); return; }
    if (m.type === 'ecoute_directe') { ecoutes += 1; dire({ type: 'ecoute_directe_ok', muted: false }); return; }
    if (m.type === 'get_settings') { dire({ type: 'settings_data', data: reglages }); return; }
    if (m.type !== 'user_input') return;
    recus.push(m.text);
    dire({ action: 'open_panel', panel: 'demande', sub: m.text.slice(0, 200) });
    await new Promise((f) => setTimeout(f, 300));
    if (/annule minuteur/.test(m.text)) { dire({ action: 'timer_stop' }); texte('Minuteur arrêté.'); }
    else if (/minuteur/i.test(m.text)) { dire({ action: 'timer_start', duration: /2 s/.test(m.text) ? 2 : 420 }); texte('Minuteur de 7 minutes activé. Affichage HUD en cours.'); }
    else if (/salon/.test(m.text)) texte(ampouleMorte ? "Je n'ai pas pu éteindre salon : l'appareil ne répond pas." : "J'éteins salon.");
    else if (/lune/i.test(m.text)) { texte('La Lune est à **384 400 km** de la Terre.'); setTimeout(() => texte('Elle s’éloigne d’environ 3,8 cm par an.'), 900); }
    else if (/long/.test(m.text)) texte('Une phrase de réponse assez longue pour remplir la carte. '.repeat(30));
    else if (/code/.test(m.text)) texte('Je peux confier ça à OpenCode sur le projet boutique. Il pourra lire et modifier des fichiers du dossier. Dites « oui » pour lancer, ou « non ».');
    else if (m.text === 'oui') {
      texte("C'est parti. Je te préviens quand c'est fini.");
      setTimeout(() => {
        const phrase = "OpenCode a terminé sur le projet boutique : 2 fichier(s) touché(s), panier.js, panier.test.js. Rien n'est enregistré dans git et personne n'a testé le résultat — relis le diff avant de valider.";
        dire({ type: 'delegation_resultat', projet: 'boutique', outil: 'opencode', succes: true, erreur: null, changements: [['M', 'panier.js'], ['??', 'panier.test.js']],
          diff: 'diff --git a/panier.js b/panier.js\nindex 1..2 100644\n--- a/panier.js\n+++ b/panier.js\n@@ -12,3 +12,3 @@\n const total = articles\n-  .reduce((s, a) => s + a.prix)\n+  .reduce((s, a) => s + a.prix, 0)\n return total.toFixed(2)\n', phrase });
        texte(phrase);
      }, 2500);
    } else if (!/silence/.test(m.text)) texte('<img src=x onerror=alert(1)> Réponse courte.');
  });
});

/* ---------- serveur du HUD et page ---------- */
const serveur = spawn(process.execPath, ['server/index.js'], { cwd: ici, stdio: ['ignore', 'ignore', 'inherit'],
  env: { ...process.env, PORT: '19999', SERVE_STATIC: 'false', GATEWAY_URL: 'ws://127.0.0.1:18765', JARVIS_ACCESS_TOKEN: 'test' } });
const vite = await createServer({ root: ici, logLevel: 'error', server: { port: 15173, strictPort: true, proxy: { '/api': { target: 'http://127.0.0.1:19999', changeOrigin: true } } } });
await vite.listen();
const nav = await chromium.launch();
let code = 0;
try {
  for (let i = 0; !prise; i += 1) { assert.ok(i < 100, 'le serveur du HUD ne se connecte pas'); await new Promise((f) => setTimeout(f, 100)); }
  const page = await nav.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
  page.setDefaultTimeout(8000);
  const erreurs = []; page.on('pageerror', (e) => erreurs.push(e.message));
  await page.goto('http://localhost:15173/cartes.html'); await page.waitForTimeout(3500);
  let n = 0;
  const photo = async (nom) => { if (captures) { await page.waitForTimeout(1100); n += 1; await page.screenshot({ path: path.join(captures, `${String(n).padStart(2, '0')}-${nom}.png`) }); } };
  const gros = (s) => page.locator('.card.on .big', { hasText: s }).waitFor();
  const petit = (s) => page.locator('.card.on .sub', { hasText: s }).waitFor();
  const ecrire = async (s) => { await page.fill('#q', s); await page.tap('#send'); };
  const bouton = (s) => page.locator('.card.on .acts button', { hasText: s }).tap();
  const tient = async (ou) => assert.deepEqual(await page.evaluate(() => {
    const t = document.querySelector('.card.on .txt')?.getBoundingClientRect(); const c = document.querySelector('.card.on')?.getBoundingClientRect(); const mal = [];
    if (document.documentElement.scrollWidth > innerWidth) mal.push('débordement');
    if (t && (t.top < c.top || t.bottom > c.bottom)) mal.push('texte hors de la carte');
    for (const e of document.querySelectorAll('.card.on .big,.card.on .acts')) if (e.scrollWidth > e.clientWidth + 1) mal.push(`coupé : ${e.textContent}`);
    return mal;
  }), [], ou);
  await photo('accueil');

  await page.locator('#sug button', { hasText: 'Minuteur' }).tap(); await gros(/^6:5\d/); assert.equal(await page.textContent('#etat'), '', 'le temps ne s’affiche pas en double'); await tient('minuteur'); await photo('minuteur');
  await ecrire('Raconte-moi la lune'); await gros('384 400 km'); assert.doesNotMatch(await page.textContent('.card.on .big'), /\*/);
  await gros('3,8 cm'); await gros('384 400 km'); await tient('lune'); await photo('lune');            // la suite s'ajoute, rien n'est perdu
  assert.match(await page.textContent('#etat'), /Minuteur 6:/, 'le minuteur reste visible');
  await ecrire('minuteur 7 minutes'); await gros(/^6:5\d/); await bouton('Annuler'); await gros('Annulé'); await petit('Minuteur arrêté');

  await ecrire('minuteur 2 s'); await gros('Terminé'); await page.waitForTimeout(300);
  assert.equal(await page.textContent('#etat'), '');

  const avant = recus.length;
  await ecrire('Éteins le salon'); await gros('Éteindre le salon ?'); await photo('salon-question'); await bouton('Garder allumé'); await gros('Je ne touche à rien');
  assert.equal(recus.length, avant, 'rien ne part sans confirmation');
  await ecrire('Éteins le salon'); await bouton('Éteindre'); await gros("J'éteins salon."); await photo('salon-eteint'); assert.equal(recus.at(-1), 'Éteins le salon');
  ampouleMorte = true;
  await ecrire('Éteins le salon'); await bouton('Éteindre'); await gros("Je n'ai pas pu"); await photo('salon-echec');

  await ecrire('−30 % sur 89 €'); await gros('62,30 €'); await petit('26,70'); await tient('prix');
  await ecrire('code un panier dans le projet boutique'); await gros('Je peux confier'); await tient('code question'); await photo('code-question');
  await bouton('Oui'); await gros('En cours'); await photo('code-travail');
  await gros('2 fichiers'); await tient('code'); assert.equal(await page.locator('.card.on pre .p').count(), 1); await photo('code-fini');

  await ecrire('réponse long'); await gros('Une phrase'); await tient('long'); await photo('long');
  await ecrire('<b>salut</b>'); await gros('<img'); assert.equal(await page.locator('#deck img, #bub b').count(), 0, 'texte externe jamais interprété');

  dire({ action: 'open_panel', panel: 'demande', sub: 'il est quelle heure' }); await page.locator('.wait').waitFor();   // dit au micro
  assert.equal(await page.textContent('#bub span'), 'il est quelle heure'); texte('Il est 18 heures.'); await gros('Il est 18 heures.');
  await page.tap('#mic'); await page.locator('#etat', { hasText: 'Je t’écoute' }).waitFor();

  await ecrire('silence'); await page.locator('.wait').waitFor(); await page.tap('#again'); await page.waitForTimeout(1200);
  assert.equal(await page.locator('.card, .talk').count(), 0);
  texte('Rappel : tes devoirs de maths.'); await gros('Rappel'); assert.equal(await page.locator('#bub').isVisible(), false);

  // Anniversaire : date inconnue, puis à la demande, puis toute seule le jour même et une seule fois
  await page.tap('#again'); await page.waitForTimeout(900);
  await ecrire("montre ma carte d'anniversaire"); await gros('Je ne connais pas ta date'); await tient('anniversaire inconnu');
  const J = new Date(); const ilYA = (ans, jours) => { const d = new Date(J.getFullYear() - ans, J.getMonth(), J.getDate() - jours); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-'); };
  reglages = { anniversaire: ilYA(13, 7), user_name: 'Alex' };
  await ecrire("montre ma carte d'anniversaire"); await gros('13 ans'); await petit('Alex'); await tient('anniversaire'); await photo('anniversaire');
  await bouton('Souffler'); await gros('Bravo'); await photo('anniversaire-souffle'); await bouton('Rallumer'); await gros('13 ans');
  reglages = { anniversaire: ilYA(14, 0), user_name: 'Alex' };
  const fete = await nav.newPage({ viewport: { width: 390, height: 844 } }); fete.setDefaultTimeout(8000);
  await fete.goto('http://localhost:15173/cartes.html'); await fete.locator('.card.on .big', { hasText: '14 ans' }).waitFor();
  assert.match(await fete.textContent('.card.on .sub'), /joyeux anniversaire, Alex/);
  await fete.reload(); await fete.waitForTimeout(2600); assert.equal(await fete.locator('.card').count(), 0); await fete.close();
  reglages = {};

  // Comme depuis le téléphone : autre nom que localhost, donc jamais le micro du PC
  for (const avecReconnaissance of [true, false]) {
    const tel = await nav.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }); tel.setDefaultTimeout(8000);
    await tel.addInitScript((oui) => {
      window.SpeechRecognition = undefined;
      window.webkitSpeechRecognition = oui ? class { start() { setTimeout(() => this.onresult({ results: [[{ transcript: 'raconte-moi la lune' }]] }), 50); } } : undefined;
    }, avecReconnaissance);
    await tel.goto('http://iphone.localhost:15173/cartes.html'); await tel.waitForTimeout(800); await tel.tap('#mic');
    if (avecReconnaissance) await tel.locator('.card.on .big', { hasText: '384 400 km' }).waitFor();
    else { await tel.locator('#etat', { hasText: 'micro du clavier' }).waitFor(); assert.equal(await tel.evaluate(() => document.activeElement.id), 'q'); }
    await tel.close();
  }
  assert.equal(ecoutes, 1, 'seul le bouton du PC ouvre le micro du PC');
  const parInternet = (h) => fetch('http://localhost:15173/api/status', { headers: h }).then((r) => r.status);
  assert.equal(await parInternet({ 'Tailscale-Funnel-Request': '?1' }), 403); assert.notEqual(await parInternet({ 'Tailscale-User-Login': 'moi' }), 403);

  prise.close(); wss.close(); await page.waitForTimeout(400);
  await ecrire('tu es là ?'); await gros('JARVIS ne répond pas.'); await photo('panne');
  assert.deepEqual(erreurs, []); console.log('OK');
} catch (e) { code = 1; console.error(e); } finally { await nav.close(); serveur.kill(); await vite.close(); process.exit(code); }
