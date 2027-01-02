// Interface « cartes » de bout en bout : page réelle (Vite) + serveur réel du HUD + faux Bramio sur WebSocket.
// Il faut Playwright (global ou npx). Usage : node _test_cartes.mjs [dossier_captures]. Trois parties en parallèle.
import assert from 'node:assert';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { WebSocketServer } from 'ws';
import { createServer } from 'vite';
import { anniversaire, ciel, demandeOui, estEchec, fonctionEteinte, lireLampe, lireMeteo, lirePrix, trierDevoirs, veutCarteAnniv, veutDevoirs, veutMusique, veutVoiture } from './src/cartes/comprendre.js';

const { chromium } = createRequire(import.meta.url)('playwright');
const ici = path.dirname(fileURLToPath(import.meta.url));
const captures = process.argv[2];
const partie = Number(process.env.PARTIE || 0);
if (!partie) {
  const sorties = await Promise.all([1, 2, 3].map((n) => new Promise((f) => spawn(process.execPath, process.argv.slice(1), { stdio: 'inherit', env: { ...process.env, PARTIE: n } }).on('exit', f))));
  process.exit(sorties.some(Boolean) ? 1 : 0);
}
const [WS, API, WEB] = [18765, 19999, 15173].map((p) => p + partie);

/* ---------- compréhension, sans navigateur ---------- */
assert.deepEqual(lirePrix('−30 % sur 89 €'), [30, 89]);
assert.deepEqual(lirePrix('89,50 euros moins 20%'), [20, 89.5]);
for (const s of ['30 % de 89', 'batterie à 30 %', '130 % sur 89', '20 % sur 3 articles à 15 €', 'quelle heure est-il']) assert.equal(lirePrix(s), null, s);
assert.deepEqual(lireLampe('Éteins le salon.'), { allumer: false, quoi: 'le salon' });
for (const nom of ['Bramio, ', 'jarvis ', '']) { assert.equal(lireLampe(`${nom}éteins le salon`).quoi, 'le salon', nom); assert.ok(veutMusique(`${nom}ma musique`) && veutVoiture(`${nom}montre une voiture`), nom); }
assert.deepEqual(lireLampe('allume la lumière de la chambre'), { allumer: true, quoi: 'la lumière de la chambre' });
for (const s of ['éteins le pc', 'éteins le RGB', 'allume la télé', 'comment on éteint le salon', 'éteins le salon et mets un minuteur']) assert.equal(lireLampe(s), null, s);
assert.deepEqual(anniversaire('2012-05-03', new Date(2027, 4, 2)), { age: 14, cestLeJour: false });
assert.deepEqual(anniversaire('2012-05-03', new Date(2027, 4, 3)), { age: 15, cestLeJour: true });
assert.deepEqual(anniversaire('2012-02-29', new Date(2027, 1, 28)), { age: 15, cestLeJour: true });
assert.equal(anniversaire(undefined), null);
assert.ok(veutCarteAnniv("Montre ma carte d'anniversaire") && !veutCarteAnniv('mon anniversaire est le 3 mai 2012'));
assert.deepEqual(lireMeteo('Météo'), { jour: 0, ville: '' });
assert.deepEqual(lireMeteo('météo de demain à Tokyo ?'), { jour: 1, ville: 'tokyo' });
assert.deepEqual(lireMeteo("quel temps fera-t-il après-demain"), { jour: 2, ville: '' });
assert.deepEqual(lireMeteo('Quel temps fait-il à New York aujourd’hui ?'), { jour: 0, ville: 'new york' });
assert.equal(lireMeteo('météo de samedi'), null);
assert.deepEqual([0, 2, 3, 48, 53, 63, 75, 81, 86, 99].map((c) => ciel(c)[0]), ['soleil', 'eclaircies', 'nuages', 'brume', 'pluie', 'pluie', 'neige', 'pluie', 'neige', 'orage']);
for (const s of ['Mes devoirs', "j'ai quoi comme devoirs", 'montre les contrôles']) assert.ok(veutDevoirs(s), s);
for (const s of ['aide-moi à faire mes devoirs de maths', "c'est quoi les devoirs d'un citoyen", 'ajoute des devoirs']) assert.ok(!veutDevoirs(s), s);
assert.ok(veutVoiture('Une voiture') && veutVoiture('dessine-moi une voiture en 3D !') && !veutVoiture('quelle est la voiture la plus rapide'));
assert.deepEqual(trierDevoirs({ evaluations: [{ date: '2027-01-05', matiere: 'Maths', nom: 'Chapitre 4' }], devoirs: [{ date: '2027-01-05', matiere: 'Anglais', titre: 'Ex 2' }, { date: '2027-01-04', matiere: 'SVT', titre: 'DS' }, { date: '2027-01-04', fait: true }, { date: '2026-12-01' }, { date: '?' }] }, new Date(2027, 0, 1))
  .map((x) => [x.matiere, x.controle]), [['SVT', true], ['Maths', true], ['Anglais', false]]);
for (const s of ['Ma musique', 'montre-moi la musique', "c'est quoi cette chanson ?", 'qu’est-ce qui joue ?']) assert.ok(veutMusique(s), s);
for (const s of ['mets de la musique', 'coupe la musique', 'la musique baroque']) assert.ok(!veutMusique(s), s);
assert.equal(fonctionEteinte("« Maison connectée » n'est pas activé sur cette installation. Vous pouvez l'activer."), 'Maison connectée'); assert.equal(fonctionEteinte('Bonjour'), null);
assert.ok(demandeOui('Dites « oui » pour lancer, ou « non ».') && !demandeOui('Oui, bien sûr.'));
assert.ok(estEchec("Je n'ai pas pu éteindre salon") && !estEchec("J'éteins salon."));

/* ---------- faux Bramio : mêmes messages que main2.py ---------- */
const recus = []; let prise;
const wss = new WebSocketServer({ port: WS });
const dire = (o) => prise.send(JSON.stringify(o));
const texte = (t) => dire({ action: 'jarvis_text', text: t });
const dans = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-'); };
let meteo = { temperature: 27, code: 2, jours: [{ mini: 22, maxi: 30, code: 2, pluie: 20 }, { mini: 21, maxi: 26, code: 63, pluie: 85 }, { mini: 20, maxi: 29, code: 95, pluie: 60 }] };
let devoirs = { raisons: [], evaluations: [{ date: dans(3), matiere: 'Mathématiques', nom: 'Théorème de Pythagore' }], devoirs: [{ date: dans(1), matiere: 'Anglais', titre: 'Apprendre les verbes irréguliers de la page 42 et faire l’exercice 3' }, { date: dans(4), matiere: 'Physique-chimie', titre: 'Exercices 5 et 6 page 88' }, { date: dans(6), matiere: 'Français', titre: '<b>Lire</b> le chapitre 2' }] };
let actives = ['essentiel']; const TITRES = { essentiel: ['Essentiel', 3], revisions: ['Révisions avant une évaluation', 3], agenda_scolaire: ['Emploi du temps', 7] };
const capacites = () => Object.entries(TITRES).map(([cle, [titre, niveau]]) => ({ cle, titre, niveau, activee: actives.includes(cle) }));
let lecteur = null; let maisonMorte = false;
const MORCEAUX = ['Clair de lune', 'Gymnopédie n° 1'];
const QUESTIONS = [['Quelle roche vient d’un volcan ?', ['Le basalte', 'Le calcaire', 'Le grès', 'La craie'], 'A', 'La lave refroidie donne du basalte.'], ['Comment s’appelle la roche fondue sous la terre ?', [], 'magma', 'À l’air libre, elle devient de la lave.']];
let q = -1; let score = 0;
const envoyerQuiz = (plus = {}) => dire({ action: 'quiz', matiere: 'Les volcans', total: 2, score, ...(QUESTIONS[q] ? { numero: q + 1, question: QUESTIONS[q][0], choix: QUESTIONS[q][1] } : {}), ...plus });
const envoyes = []; let reglages = {}; let ampouleMorte = false; let ecoutes = 0;
wss.on('connection', (ws) => {
  prise = ws;
  ws.on('message', async (brut) => {
    const m = JSON.parse(brut);
    if (m.token) { ws.send('{"type":"auth_ok"}'); return; }
    if (m.type === 'ecoute_directe') { ecoutes += 1; dire({ type: 'ecoute_directe_ok', muted: false }); return; }
    if (m.type === 'get_catalogue') { dire({ type: 'catalogue', capacites: capacites() }); return; }
    if (m.type === 'set_capacites') { actives = m.cles; dire({ type: 'capacites_definies', retenues: actives, refusees: [] }); return; }
    if (m.type === 'ha_get_states') { dire({ type: 'ha_states', success: true, states: lecteur ? [{ entity_id: 'light.salon', state: 'on' }, lecteur] : [] }); return; }
    if (m.type === 'ha_call_service') {
      recus.push(`${m.domain}.${m.service} ${m.entity_id}`);
      if (!maisonMorte && m.service === 'media_play_pause') lecteur.state = lecteur.state === 'playing' ? 'paused' : 'playing';
      if (!maisonMorte && m.service === 'media_next_track') lecteur.attributes.media_title = MORCEAUX[1];
      dire({ type: 'ha_service_result', success: !maisonMorte, state: null }); return;
    }
    if (m.type === 'get_meteo') { dire({ type: 'meteo_data', data: meteo && { ...meteo, ville: m.ville ? 'Tokyo' : 'Paris' } }); return; }
    if (m.type === 'get_devoirs_notes' && !devoirs) { dire({ type: 'capacite_desactivee', demande: m.type, message: '« Emploi du temps » n’est pas activé sur cette installation.' }); return; }
    if (m.type === 'get_devoirs_notes') { dire({ type: 'devoirs_notes_data', ...devoirs }); return; }
    if (m.type === 'get_settings') { dire({ type: 'settings_data', data: reglages }); return; }
    if (m.type === 'update_settings') { envoyes.push(m.settings); reglages = { ...reglages, ...m.settings, api_keys: reglages.api_keys }; return; }
    if (m.type !== 'user_input') return;
    recus.push(m.text);
    dire({ action: 'open_panel', panel: 'demande', sub: m.text.slice(0, 200) });
    await new Promise((f) => setTimeout(f, 300));
    if (/volcans|révise mes erreurs/.test(m.text)) {
      if (!actives.includes('revisions')) { texte("« Révisions avant une évaluation » n'est pas activé sur cette installation. Vous pouvez l'activer dans les réglages."); return; }
      q = 0; score = 0; texte('Je prépare ça, quelques secondes.'); setTimeout(() => { envoyerQuiz({ cours: '' }); texte('Mode professeur : 2 questions.'); }, 900); return;
    }
    if (m.text === 'stop révision') { q = -1; dire({ action: 'quiz', arret: true }); texte('Révision arrêtée, Alex.'); return; }
    if (q >= 0) {
      if (m.text === 'indice') { texte('Indice : ce n’est ni B, ni D.'); return; }
      const [, , bonne, explication] = QUESTIONS[q]; const juste = m.text === bonne; score += juste; q += 1; const fini = q === 2;
      envoyerQuiz({ correction: { juste, reponse: bonne === 'A' ? 'Le basalte' : bonne, explication } }); texte(juste ? 'Juste !' : 'Faux.'); if (fini) q = -1; return;
    }
    if (/ajoute 1 minute/.test(m.text)) { dire({ action: 'timer_set', duration: 480 }); texte('Ajouté : il reste 8 minutes.'); }
    else if (/annule minuteur/.test(m.text)) { dire({ action: 'timer_stop' }); texte('Minuteur arrêté.'); }
    else if (/minuteur/i.test(m.text)) { dire({ action: 'timer_start', duration: /2 s/.test(m.text) ? 2 : 420 }); texte('Minuteur de 7 minutes lancé.'); }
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
  env: { ...process.env, PORT: String(API), SERVE_STATIC: 'false', GATEWAY_URL: `ws://127.0.0.1:${WS}`, JARVIS_ACCESS_TOKEN: 'test' } });
const vite = await createServer({ root: ici, logLevel: 'error', server: { port: WEB, strictPort: true, hmr: { port: WEB + 100 }, proxy: { '/api': { target: `http://127.0.0.1:${API}`, changeOrigin: true } } } });
await vite.listen();
const nav = await chromium.launch();
let code = 0;
try {
  for (let i = 0; !prise; i += 1) { assert.ok(i < 100, 'le serveur du HUD ne se connecte pas'); await new Promise((f) => setTimeout(f, 100)); }
  const page = await nav.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
  page.setDefaultTimeout(8000);
  const erreurs = []; page.on('pageerror', (e) => erreurs.push(e.message));
  await page.goto(`http://localhost:${WEB}/cartes.html`); await page.waitForTimeout(3500);
  if (partie === 1) for (const width of [320, 340, 390]) {   // suggestions sur 3 lignes : rien ne doit passer par-dessus l'état
    await page.setViewportSize({ width, height: 844 });
    assert.ok(await page.evaluate(() => [...document.querySelectorAll('#sug button')].every((b) => b.getBoundingClientRect().bottom <= document.querySelector('#etat').getBoundingClientRect().top + 1)), `suggestions par-dessus l'état à ${width} px`);
  }
  let n = 0;
  const photo = async (nom) => { if (captures) { await page.waitForTimeout(1100); n += 1; await page.screenshot({ path: path.join(captures, `${partie}-${String(n).padStart(2, '0')}-${nom}.png`) }); } };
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
  if (partie === 1) {
  await photo('accueil');

  await page.locator('#sug button', { hasText: 'Minuteur' }).tap(); await gros(/^6:5\d/); assert.equal(await page.textContent('#etat'), '', 'le temps ne s’affiche pas en double'); await tient('minuteur'); await photo('minuteur');
  await ecrire('Raconte-moi la lune'); await gros('384 400 km'); assert.doesNotMatch(await page.textContent('.card.on .big'), /\*/);
  await gros('3,8 cm'); await gros('384 400 km'); await tient('lune'); await photo('lune');            // la suite s'ajoute, rien n'est perdu
  assert.match(await page.textContent('#etat'), /Minuteur 6:/, 'le minuteur reste visible');
  await ecrire('minuteur 7 minutes'); await gros(/^6:5\d/); await bouton('+1 minute'); await gros(/^7:5\d/); await petit('déjà lancé'); assert.equal(await page.locator('.card.on, .card.old').count(), 2, 'pas de carte en plus'); await bouton('Annuler'); await gros('Annulé'); await petit('Minuteur arrêté');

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

  // Comme depuis le téléphone : autre nom que localhost, donc jamais le micro du PC
  for (const avecReconnaissance of [true, false]) {
    const tel = await nav.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }); tel.setDefaultTimeout(8000);
    await tel.addInitScript((oui) => {
      window.SpeechRecognition = undefined;
      window.webkitSpeechRecognition = oui ? class { start() { setTimeout(() => this.onresult({ results: [[{ transcript: 'raconte-moi la lune' }]] }), 50); } } : undefined;
    }, avecReconnaissance);
    await tel.goto(`http://iphone.localhost:${WEB}/cartes.html`); await tel.waitForTimeout(800); await tel.tap('#mic');
    if (avecReconnaissance) await tel.locator('.card.on .big', { hasText: '384 400 km' }).waitFor();
    else { await tel.locator('#etat', { hasText: 'micro du clavier' }).waitFor(); assert.equal(await tel.evaluate(() => document.activeElement.id), 'q'); }
    await tel.close();
  }
  assert.equal(ecoutes, 1, 'seul le bouton du PC ouvre le micro du PC');
  const parInternet = (h) => fetch(`http://localhost:${WEB}/api/status`, { headers: h }).then((r) => r.status);
  assert.equal(await parInternet({ 'Tailscale-Funnel-Request': '?1' }), 403); assert.notEqual(await parInternet({ 'Tailscale-User-Login': 'moi' }), 403);

  } else if (partie === 3) {
  // Musique
  await ecrire('ma musique'); await gros('Maison pas reliée');
  lecteur = { entity_id: 'media_player.salon', state: 'playing', attributes: { friendly_name: 'Enceinte du salon', media_title: MORCEAUX[0], media_artist: 'Claude Debussy' } };
  await ecrire('ma musique'); await gros('Clair de lune'); await petit('Claude Debussy, Enceinte du salon'); await tient('musique'); await photo('musique');
  await bouton('Pause'); await petit('en pause'); await bouton('Lecture'); await bouton('Pause'); await petit('en pause'); await bouton('Suivant'); await gros('Gymnopédie');
  assert.ok(recus.every((x) => x.startsWith('media_player.media_') && x.endsWith('media_player.salon')));
  maisonMorte = true; await bouton('Précédent'); await petit('rien n’a changé'); await gros('Gymnopédie');
  dire({ type: 'ha_state_changed', entity_id: 'media_player.salon', state: { ...lecteur, attributes: { ...lecteur.attributes, media_title: 'Boléro' } } }); await gros('Boléro');
  lecteur = { entity_id: 'media_player.salon', state: 'off', attributes: {} }; await ecrire('ma musique'); await gros('Silence');

  // Quiz : d'abord éteint, on l'active depuis la carte, et la demande repart toute seule
  await ecrire('interroge-moi sur les volcans'); await gros('L’activer ?'); await petit('Révisions avant une évaluation'); await photo('activer'); await bouton('Activer');
  await gros('Quelle roche'); assert.deepEqual(actives, ['essentiel', 'revisions']); await petit('question 1 sur 2'); await tient('quiz'); await photo('quiz');
  await bouton('Indice'); await petit('ni B, ni D'); await bouton('Le basalte'); await gros('Juste !'); await petit('basalte'); await tient('quiz juste'); await photo('quiz-juste');
  await bouton('Question suivante'); await gros('roche fondue'); await petit('écris ta réponse'); assert.equal(await page.locator('.card.on .choix').count(), 0);
  await ecrire('météo'); await gros('Raté'); await petit('C’était : magma'); await tient('quiz raté'); await photo('quiz-rate');       // pendant un quiz, tout ce qu'on écrit est une réponse
  await bouton('Voir ma note'); await gros('1 sur 2'); await photo('quiz-note'); assert.equal(await page.locator('.card.on').count(), 1);
  await bouton('Revoir mes erreurs'); await gros('Quelle roche'); await bouton('Arrêter'); await gros('À plus tard');
  await ecrire('interroge-moi sur les volcans'); await gros('Quelle roche'); await page.tap('#again'); await page.waitForTimeout(1300);
  assert.equal(q, -1, 'Recommencer arrête aussi le quiz de Bramio'); assert.equal(await page.locator('.card').count(), 0);
  await ecrire('météo'); await gros('27°');
  } else {
  // Météo, devoirs, voiture
  await ecrire('météo'); await gros('27°'); await petit('Paris, quelques nuages, 22° à 30°, pluie 20 %'); await tient('météo'); await photo('meteo');
  await bouton('Demain'); await gros('21° à 26°'); await petit('demain à Paris, pluie (85 %)'); await photo('meteo-pluie'); await bouton('Après-demain'); await gros('20° à 29°'); await photo('meteo-orage'); await bouton('Aujourd'); await gros('27°');
  await ecrire('météo de demain à Tokyo'); await petit('demain à Tokyo');
  meteo = null; await ecrire('météo'); await gros('Pas de météo');
  await ecrire('mes devoirs'); await gros('4 à faire'); await petit('dont 1 contrôle'); await tient('devoirs');
  assert.deepEqual(await page.locator('.card.on .ligne b').allTextContents(), ['Anglais', 'Mathématiques', 'Physique-chimie', 'Français']);
  assert.equal(await page.locator('.card.on .ligne').first().locator('i').textContent(), 'demain'); assert.equal(await page.locator('.card.on .ligne span b').count(), 0); await photo('devoirs');
  devoirs = { raisons: ['Home Assistant n’est pas configuré.'] }; await ecrire('mes devoirs'); await petit('Home Assistant');
  devoirs = null; await ecrire('mes devoirs'); await gros('L’activer ?'); await petit('Emploi du temps'); await bouton('Activer'); await gros('À faire sur le PC');
  assert.deepEqual(actives, ['essentiel'], 'une fonction sensible ne s’active pas d’ici');
  await page.locator('#again').tap(); await page.waitForTimeout(900); await page.locator('#sug button', { hasText: 'voiture' }).tap(); await gros('Vroum'); await petit('rouge'); await tient('voiture'); await page.waitForTimeout(900); await photo('voiture');
  await bouton('Changer'); await petit('bleue'); await photo('voiture-bleue');
  // Au micro : Bramio répond aussi en texte, une seule carte
  meteo = { temperature: 12, code: 0 }; dire({ action: 'open_panel', panel: 'demande', sub: 'quel temps fait-il' }); texte('Je regarde la météo.'); await gros('12°'); texte('À Paris, il fait 12 degrés.'); await page.waitForTimeout(500); await gros('12°');

  // Anniversaire : date inconnue, puis à la demande, puis toute seule le jour même et une seule fois
  await page.tap('#again'); await page.waitForTimeout(900);
  await ecrire("montre ma carte d'anniversaire"); await gros('Je ne connais pas ta date'); await tient('anniversaire inconnu');
  const J = new Date(); const ilYA = (ans, jours) => { const d = new Date(J.getFullYear() - ans, J.getMonth(), J.getDate() - jours); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-'); };
  reglages = { anniversaire: ilYA(13, 7), user_name: 'Alex' };
  await ecrire("montre ma carte d'anniversaire"); await gros('13 ans'); await petit('Alex'); await tient('anniversaire'); await photo('anniversaire');
  await bouton('Souffler'); await gros('Bravo'); await photo('anniversaire-souffle'); await bouton('Rallumer'); await gros('13 ans');
  reglages = { anniversaire: ilYA(14, 0), user_name: 'Alex' };
  const fete = await nav.newPage({ viewport: { width: 390, height: 844 } }); fete.setDefaultTimeout(8000);
  await fete.goto(`http://localhost:${WEB}/cartes.html`); await fete.locator('.card.on .big', { hasText: '14 ans' }).waitFor();
  assert.match(await fete.textContent('.card.on .sub'), /joyeux anniversaire, Alex/);
  await fete.reload(); await fete.waitForTimeout(2600); assert.equal(await fete.locator('.card').count(), 0); await fete.close();
  // Intégrée dans une page, l'heure de requestAnimationFrame retarde du temps de chargement de l'iframe : la carte ne doit pas rester vide.
  // Et sur un PC, rétrécir la fenêtre pendant qu'on écrit ne coupe pas le haut de la carte.
  const iframe = await nav.newPage({ viewport: { width: 900, height: 900 } }); iframe.setDefaultTimeout(8000);
  await iframe.addInitScript(() => { const r = requestAnimationFrame.bind(window); window.requestAnimationFrame = (f) => r((t) => f(t - 8000)); });
  await iframe.goto(`http://localhost:${WEB}/cartes.html`); await iframe.waitForTimeout(600);
  await iframe.fill('#q', 'une voiture'); await iframe.press('#q', 'Enter'); await iframe.locator('.card.on .big', { hasText: 'Vroum' }).waitFor();
  await iframe.waitForFunction(() => { const c = document.querySelector('.card.on canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n += 1; return n > 3000; });
  await iframe.focus('#q'); await iframe.setViewportSize({ width: 900, height: 600 }); await iframe.waitForTimeout(1000);
  assert.ok((await iframe.locator('.card.on').boundingBox()).y > 40, 'carte coupée en haut'); await iframe.close();
  // Réglages : lus, seul ce qui change part, une clé ne reste pas à l'écran, et on peut changer d'interface
  page.on('dialog', (d) => d.accept());                                  // « autoriser une fois ? » : niveau 9 dans gateway.js
  reglages = { interface_page: 'cartes.html', user_city: 'Paris', voice: 'male', mic_list: [], api_keys: { GEMINI_API_KEY: '••••abcd' } };
  await page.tap('#roue'); await page.locator('#rg[open]').waitFor(); await page.waitForFunction(() => document.querySelector('[name=voice]').value === 'male'); await photo('reglages');
  assert.equal(await page.getAttribute('[data-cle=GEMINI_API_KEY]', 'placeholder'), 'déjà enregistrée');
  await page.fill('[data-cle=GROQ_API_KEY]', 'cle-essai'); await page.selectOption('[name=voice]', 'female'); await page.tap('#reglages .fort');
  await page.locator('#rg-etat', { hasText: 'Enregistré.' }).waitFor();
  assert.deepEqual(envoyes, [{ voice: 'female', api_keys: { GROQ_API_KEY: 'cle-essai' } }]); assert.equal(await page.inputValue('[data-cle=GROQ_API_KEY]'), '');
  await page.tap('#rg-fermer'); assert.equal(await page.locator('#rg[open]').count(), 0);
  dire({ action: 'open_panel', panel: 'reglages', sub: '' }); await page.locator('#rg[open]').waitFor(); await page.waitForTimeout(400);
  await page.locator('#reglages summary', { hasText: 'Interface' }).tap(); await page.selectOption('[name=interface_page]', 'orbe.html'); await page.tap('#reglages .fort');
  await page.waitForURL('**/orbe.html'); await page.waitForTimeout(800); assert.deepEqual(envoyes[1], { interface_page: 'orbe.html' });
  dire({ action: 'open_panel', panel: 'reglages', sub: '' }); await page.waitForFunction(() => !document.querySelector('#reglages').hidden && document.querySelector('[name=voice]').value === 'female');
  await page.goto(`http://localhost:${WEB}/cartes.html`); await page.waitForTimeout(1200); reglages = {};

  }
  prise.close(); wss.close(); await page.waitForTimeout(400);
  await ecrire('tu es là ?'); await gros('Bramio ne répond pas.'); await photo('panne');
  assert.deepEqual(erreurs, []); console.log(`OK ${partie}/3`);
} catch (e) { code = 1; console.error(e); } finally { await nav.close(); serveur.kill(); await vite.close(); process.exit(code); }
