// Interface « cartes » de Bramio : une sphère, puis une grande carte par réponse. Même pont que orbe.js :
// /api/events (SSE), /api/chat, appelerJarvis. Une carte ne montre que ce que Bramio a vraiment répondu.
// Données externes : textContent uniquement, jamais innerHTML.
import { appelerJarvis } from '../components/appel-jarvis.js';
import { brancherReglages } from '../components/formulaire-reglages.js';
import { calm, drawWave, FONT, paint, shape } from './points.js';
import { anniversaire, ciel, demandeOui, estEchec, fonctionEteinte, lireLampe, lireMeteo, lirePrix, norm, trierDevoirs, veutCarteAnniv, veutDevoirs, veutMusique, veutVoiture } from './comprendre.js';

const $ = (s) => document.querySelector(s);
const app = $('#app'); const deck = $('#deck'); const input = $('#q');
const { max, min, sin } = Math;
const attendre = (ms) => new Promise((f) => setTimeout(f, ms));
const PATIENCE = 90000;          // au-delà, on le dit au lieu de laisser l'onde tourner
const SUITE = 15000;             // un texte qui arrive si vite après le précédent en est la suite

/* ---------- boucle d'affichage ---------- */
const orbe = { obj: shape('orb'), gone: 1, de: 1, vers: 0, t0: 0, ms: 900, vue: true };
let active = null; let vieille = null; let enRoute = null; let reflexion = 0; let image = 0; let avant = 0;
const reveiller = () => { if (!image && !document.hidden) image = requestAnimationFrame(dessiner); };
const bougerOrbe = (vers, ms) => { Object.assign(orbe, { de: orbe.gone, vers, ms, t0: performance.now(), vue: true }); reveiller(); };
function dessiner() {
  // Pas l'heure donnée par requestAnimationFrame : dans une iframe elle retarde du temps mis à la charger, et les cartes restaient vides.
  const t = performance.now(); image = 0;
  const dt = min(50, max(0, t - avant)); const fixe = calm.matches; avant = t;
  if (orbe.vue) {
    const k = fixe ? 1 : min(1, max(0, (t - orbe.t0) / orbe.ms));
    orbe.gone = orbe.de + (orbe.vers - orbe.de) * k;
    const b = $('#orb'); const r = b.offsetWidth / 2;
    paint($('#orbCv'), orbe.obj, { x: b.offsetLeft + r, y: b.offsetTop + r, unit: r, gone: orbe.gone, rot: fixe ? 0.4 : t / 5200, tilt: 0.25, px: 1 });
    if (k === 1 && orbe.vers === 1) orbe.vue = false;
  }
  if (reflexion) drawWave($('#think canvas'), t - reflexion);
  for (const c of [active, vieille]) if (c?.travaille) drawWave(c.onde, t - c.ne);
  if (active?.obj) {
    const c = active; const w = c.el.clientWidth; const texte = c.el.querySelector('.txt').offsetTop;
    c.place = c.place && !fixe ? c.place + (texte - c.place) * min(1, dt / 180) : texte;
    c.t += dt / 1000;
    c.lumiere = fixe ? c.cible : c.lumiere + (c.cible - c.lumiere) * min(1, dt / 160);
    // `haut` : l'objet reste en haut de la carte, au-dessus d'une liste
    const libre = c.haut ? min(c.haut, c.place) : c.place;
    paint(c.toile, c.obj, { x: w / 2, y: libre / 2 + 10, unit: min(libre / 2 * 0.84, w * 0.37) * (c.zoom || 1), t: fixe ? 0 : c.t,
      form: fixe ? 1 : min(1, (t - c.ne) / 950), lit: c.lumiere, ...c.pose(fixe ? 0 : c.t) });
  }
  if (!fixe && (orbe.vue || reflexion || active?.obj || active?.travaille || vieille?.travaille)) reveiller();
}
document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(image); image = 0; } else reveiller(); });
calm.addEventListener('change', reveiller);

/* ---------- cartes ---------- */
const regle = document.createElement('canvas').getContext('2d');
// Sans marques Markdown, et avec les espaces insécables du français : « 384 400 km » ne se coupe pas
const propre = (s) => String(s).replace(/\*\*|__|^#+\s*/gm, '').trim()
  .replace(/(\d) (?=\d{3}\b|(?:km|cm|mm|m|kg|g|h|min|s|°C)\b)| (?=[:;!?»%€])/g, '$1\u00a0').replace(/« /g, '«\u00a0');
function carte({ fond, encre = '#fff', genre = '', obj, pose = () => ({}) }) {
  const el = document.createElement('article');
  el.className = `card ${genre}`; el.style.cssText = `--bg:${fond};--ink:${encre}`;
  el.innerHTML = `${obj ? '<canvas aria-hidden="true"></canvas>' : ''}<div class="body"></div><div class="txt" tabindex="-1"><p class="big"></p><p class="sub"></p></div><div class="acts"></div>`;
  const c = { el, obj, pose, toile: el.firstElementChild, t: 0, lumiere: 1, cible: 1, ne: 0, recu: 0, run };
  c.gros = (s) => {
    const b = el.querySelector('.big'); const ligne = s.length < 15;      // court : une ligne, aussi grand que possible
    b.textContent = s; b.style.whiteSpace = ligne ? 'nowrap' : '';
    el.classList.toggle('long', s.length > 110);
    regle.font = `700 100px ${FONT}`;
    b.style.setProperty('--fs', `${ligne ? min(84, Math.floor((deck.clientWidth - 52) / (regle.measureText(s).width / 100 - 0.035 * s.length)))
      : s.length < 60 ? 36 : s.length <= 110 ? 26 : 18}px`);
  };
  c.dire = (gros, petit = '', ...actions) => {
    c.texte = gros; c.recu = Date.now(); c.gros(gros); el.querySelector('.sub').textContent = petit;
    el.querySelector('.acts').replaceChildren(...actions.map(([nom, faire, classe = '']) => Object.assign(document.createElement('button'), { type: 'button', textContent: nom, onclick: faire, className: classe })));
    if (c === active) { $('#live').textContent = `${gros}. ${petit}`; reveiller(); }
  };
  // Nouveau texte de Bramio alors que cette carte est à l'écran : vrai si elle l'a pris
  c.suite = (texte) => {
    if (Date.now() - c.recu > SUITE) return false;
    c.dire(`${c.texte}\n\n${texte}`); return true;
  };
  return c;
}
const LAVANDE = { fond: '#ddd7f2', encre: '#17132a' };
const CREME = { fond: '#f3ead9', encre: '#1d1913' };
const balance = (a, tilt = 0) => (t) => ({ rot: a * sin(t * 0.5 + 0.6), tilt });

function carteTexte(demande, reponse) {
  const lune = /\blune\b/.test(norm(demande));
  const c = lune ? carte({ ...LAVANDE, obj: shape('moon'), pose: (t) => ({ rot: t * 0.07, tilt: 0.1, amb: 0.13, px: 1.5 }) })
    : carte({ ...LAVANDE, obj: shape('orb', [0.2, 0.15, 0.38], 20000), pose: (t) => ({ rot: t * 0.2, tilt: 0.25, px: 1.3 }) });
  c.dire(reponse);
  return c;
}
function carteErreur(gros, petit, ...actions) {
  const c = carte({ fond: '#f4f4f2', encre: '#16171a', obj: shape('ask'), pose: balance(0.55) });
  c.dire(gros, petit, ...actions); return c;
}
function cartePrix([p, v]) {
  const euros = (n) => `${n.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;
  const gain = Math.round(v * p) / 100;
  const c = carte({ fond: '#ffd9e6', encre: '#1a0a11', obj: shape('tag', `−${String(p).replace('.', ',')} %`), pose: (t) => ({ rot: 0.38 * sin(t * 0.55 + 0.5), swing: 0.045 * sin(t * 0.9), amb: 0.35 }) });
  c.dire(euros(v - gain), `tu économises ${euros(gain)}`); return c;
}

// La lampe ne change qu'avec la réponse de Bramio : s'il échoue, elle reste comme elle était.
const ampoule = () => carte({ ...CREME, obj: shape('bulb'), pose: balance(0.5, 0.12) });
function repondreLampe(c, allumer, reponse) {
  const rate = estEchec(reponse) || demandeOui(reponse);
  c.cible = +(rate ? !allumer : allumer);
  c.dire(reponse, '', ...(demandeOui(reponse) ? ouiNon() : []));
}
function demanderLampe({ allumer, quoi }, phrase) {
  const c = ampoule(); c.lumiere = c.cible = +!allumer;
  c.dire(`${allumer ? 'Allumer' : 'Éteindre'} ${quoi} ?`, 'confirmation avant action',
    [allumer ? 'Allumer' : 'Éteindre', () => {
      c.dire('Un instant…', 'Bramio s’en occupe');
      c.suite = (r) => { c.suite = () => false; repondreLampe(c, allumer, r); return true; };
      envoyerDiscret(phrase, c);
    }],
    [allumer ? 'Garder éteint' : 'Garder allumé', () => c.dire('Je ne touche à rien', 'rien n’a été envoyé')]);
  return c;
}

// Fonction éteinte sur cette installation : on propose de l'allumer, puis on refait la demande
function carteActiver(titre, refaire) {
  const c = carteErreur('L’activer ?', `« ${titre} » est éteint sur ce Bramio`);
  const memeTitre = (x) => x.titre.replace(/\u00a0/g, ' ') === titre;
  const activer = async () => {
    c.dire('Un instant…', 'Bramio s’en occupe');
    try {
      const { capacites = [] } = await appelerJarvis('get_catalogue'); const voulue = capacites.find(memeTitre);
      if (!voulue) throw new Error('fonction introuvable');
      if (voulue.niveau >= 7) { c.dire('À faire sur le PC.', 'c’est une fonction sensible : active-la dans l’assistant d’installation (installeur.py)'); return; }
      const r = await appelerJarvis('set_capacites', { cles: [...capacites.filter((x) => x.activee).map((x) => x.cle), voulue.cle], confirme: true });
      if (!r.retenues?.includes(voulue.cle)) throw new Error((r.refusees || []).join(' ') || 'refusé');
      if (c === active) refaire();
    } catch (e) { c.dire('Pas activé.', e.message); }
  };
  c.dire('L’activer ?', `« ${titre} » est éteint sur ce Bramio`, ['Activer', activer], ['Non merci', recommencer]);
  c.suite = () => false; return c;
}

/* ---------- quiz : Bramio pose, corrige et compte (revisions.py) ; ici on montre et on touche ---------- */
let quiz = null;               // la carte du quiz en cours
function carteQuiz() {
  const c = carte({ fond: '', genre: 'quiz', obj: shape('ask'), pose: (t) => ({ rot: 0.4 * sin(t * 0.7 + 0.4), tilt: 0.05, amb: 0.34, px: 1.3 }) });
  const teinte = (fond, encre, obj) => { c.el.style.setProperty('--bg', fond); c.el.style.setProperty('--ink', encre); c.obj = obj; };
  const arreter = ['Arrêter', () => envoyerDiscret('stop révision', c), 'petit'];
  c.repondre = (texte) => {
    c.el.querySelectorAll('.acts button').forEach((b) => { b.disabled = true; });
    c.el.querySelector('.sub').textContent = 'Bramio corrige…'; envoyerDiscret(texte, c);
  };
  const poser = (d) => {
    teinte('#ffd94d', '#1c1600', shape('relief', String(d.numero), [0.62, 0.34, 0.02]));
    c.dire(d.question, `${d.matiere}, question ${d.numero} sur ${d.total}${d.choix.length ? '' : ' : écris ta réponse en bas'}`,
      ...d.choix.map((x, i) => [`${'ABCD'[i]}. ${x}`, () => c.repondre('ABCD'[i]), 'choix']), ['Indice', () => envoyerDiscret('indice', c), 'petit'], arreter);
    if (d.question.length > 14) c.el.querySelector('.big').style.setProperty('--fs', d.question.length > 90 ? '19px' : '24px');   // la place va aux choix
  };
  const noter = (d) => {
    const reste = d.total - d.score; if (quiz === c) quiz = null;
    teinte('#ffd94d', '#1c1600', shape('relief', String(d.score), [0.62, 0.34, 0.02]));
    c.dire(`${d.score} sur ${d.total}`, reste ? 'Bramio garde tes erreurs pour te les reposer' : 'sans faute, tu es prêt', ...(reste ? [['Revoir mes erreurs', () => envoyer('révise mes erreurs')]] : []));
  };
  c.montrerQuiz = (d) => {
    c.muet = true;                                                        // Bramio dit aussi la question en texte : déjà à l'écran
    if (d.arret) { if (quiz === c) quiz = null; c.dire('À plus tard.', 'ton quiz est gardé', ['Le reprendre', () => envoyer('reprends la révision')]); return; }
    const suite = () => (d.question ? poser(d) : noter(d));
    if (d.cours) { teinte('#ffd94d', '#1c1600', shape('ask')); c.dire(propre(d.cours), '', ['Passer au quiz', suite], arreter); return; }
    if (!d.correction) { suite(); return; }
    const { juste, reponse, explication } = d.correction;
    teinte(juste ? '#bfe8c4' : '#ffc9bd', juste ? '#0c2712' : '#33100a', shape('relief', juste ? 'oui' : 'non', juste ? [0.1, 0.5, 0.22] : [0.82, 0.2, 0.14]));
    c.dire(juste ? 'Juste !' : 'Raté.', `${juste ? '' : `C’était : ${reponse}. `}${explication}`, [d.question ? 'Question suivante' : 'Voir ma note', suite]);
  };
  c.suite = (texte) => {
    if (c.muet) { c.muet = false; return true; }
    if (quiz !== c) return false;
    c.el.querySelector('.sub').textContent = texte; return true;          // un indice
  };
  return c;
}
function recevoirQuiz(d) {
  if (quiz && (quiz === active || quiz === enRoute)) { quiz.montrerQuiz(d); return; }
  if (d.arret) return;
  quiz = carteQuiz(); quiz.montrerQuiz(d);
  const remplace = !reflexion && active?.run === run && Date.now() - active.recu < PATIENCE;   // « je prépare ça… »
  if (!reflexion && !remplace) { run += 1; bulle(''); }
  montrer(quiz, remplace);
}

/* ---------- cartes remplies par des données de Bramio : météo, devoirs, anniversaire ---------- */
// `preparer` lit les données et rend la carte. Ce que Bramio dit pendant ce temps (demande faite au micro) est
// gardé : si la lecture échoue, c'est sa phrase qu'on montre.
let silence = 0; let dite = '';
async function avecDonnees(texte, preparer, auMicro = false) {
  reflechir(texte); const mien = run; silence = mien; dite = ''; let c;
  try { c = await preparer(); c.suite = () => auMicro && Date.now() - c.recu < SUITE; } catch (e) {
    const eteinte = fonctionEteinte(propre(e.message));
    c = eteinte ? carteActiver(eteinte, () => avecDonnees(texte, preparer)) : dite ? carteTexte(texte, dite) : carteErreur('Bramio ne répond pas.', `vérifie qu’il est lancé (${e.message})`, ['Réessayer', () => avecDonnees(texte, preparer)]);
  }
  if (silence === mien) silence = 0;
  if (mien === run) montrer(c);
}

const FONDS = { soleil: ['#8fc4f2', '#0e2235'], eclaircies: ['#8fc4f2', '#0e2235'], nuages: ['#8ea6bd', '#0f1b27'], brume: ['#b9c4ce', '#161d24'], neige: ['#7f97b3', '#0d1722'], pluie: ['#3d5068', '#fff'], orage: ['#2b3048', '#fff'] };
const QUAND = ['Aujourd’hui', 'Demain', 'Après-demain'];
async function carteMeteo({ jour, ville }) {
  const r = await appelerJarvis('get_meteo', ville ? { ville } : {}); const m = r.data ?? r;
  if (m?.temperature == null) return carteErreur('Pas de météo.', ville ? 'je n’arrive pas à la lire pour cette ville' : 'le service ne répond pas, réessaie dans un instant');
  const jours = m.jours || [];
  const c = carte({ fond: '', pose: (t) => ({ rot: 0.22 * sin(t * 0.5), tilt: 0.1, amb: 0.42, px: 1.35 }), obj: shape('sky', ciel(m.code)[0]) });
  const voir = (i) => {
    const j = i ? jours[i] : { ...jours[0], code: m.code }; const [genre, mots] = ciel(j.code);
    c.obj = shape('sky', genre); c.el.style.setProperty('--bg', FONDS[genre][0]); c.el.style.setProperty('--ink', FONDS[genre][1]);
    const suivant = (i + 1) % jours.length;
    const bornes = j.mini == null ? '' : `, ${j.mini}° à ${j.maxi}°`; const pluie = !j.pluie ? '' : /pluie|orage|neige/.test(genre) ? ` (${j.pluie} %)` : `, pluie ${j.pluie} %`;
    c.dire(i ? `${j.mini}° à ${j.maxi}°` : `${m.temperature}°`, `${i ? `${QUAND[i].toLowerCase()} à ` : ''}${m.ville}, ${mots}${i ? '' : bornes}${pluie}`,
      ...(jours.length > 1 ? [[QUAND[suivant], () => voir(suivant)]] : []));
  };
  voir(jours[jour] ? jour : 0); return c;
}

async function carteDevoirs() {
  const r = await appelerJarvis('get_devoirs_notes'); const tout = trierDevoirs(r);
  if (!tout.length && r.raisons?.length) return carteErreur('Devoirs introuvables.', propre(r.raisons[0]));
  const c = carte({ fond: '#cfe3f7', encre: '#10202f', genre: 'liste', obj: shape('pencil'), pose: (t) => ({ rot: 0.5 * sin(t * 0.6), tilt: 0.1, amb: 0.4, px: 1.35 }) });
  const jour = (d) => { const n = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5); return n < 2 ? ['aujourd’hui', 'demain'][n] : d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric' }); };
  c.haut = tout.length ? 150 : 0;
  c.el.querySelector('.body').append(...tout.slice(0, 4).map((x) => {
    const l = document.createElement('div'); l.className = `ligne${x.controle ? ' controle' : ''}`;
    for (const [b, t] of [['b', x.matiere || 'Matière'], ['i', jour(x.date)], ['span', `${x.controle ? 'contrôle : ' : ''}${propre(x.texte)}`]]) l.append(Object.assign(document.createElement(b), { textContent: t }));
    return l;
  }));
  const n = tout.length; const k = tout.filter((x) => x.controle).length;
  c.dire(n ? `${n} à faire` : 'Rien à faire', n ? `${k ? `dont ${k} contrôle${k > 1 ? 's' : ''}` : 'aucun contrôle annoncé'}${n > 4 ? `, les 4 premiers ici` : ''}` : 'tout est coché dans Pronote');
  return c;
}

// La musique de la maison (Home Assistant). Le disque ne tourne que si ça joue vraiment.
async function carteMusique() {
  const r = await appelerJarvis('ha_get_states');
  if (!r.states?.length) return carteErreur('Maison pas reliée.', 'la musique passe par Home Assistant, à régler sur ce Bramio');
  let angle = 0; let avantT = 0; let vitesse = 0; let lecteur = null;
  const c = carte({ fond: '#ffb995', encre: '#2a0f05', genre: 'musique', obj: shape('vinyl'), pose: (t) => {
    vitesse += ((lecteur?.state === 'playing' ? 2.1 : 0) - vitesse) * min(1, (t - avantT) * 2.5); angle -= (t - avantT) * vitesse; avantT = t;
    return { rot: angle, tilt: 0.92, amb: 0.4, px: 1.35 };
  } });
  const choisir = (etats) => etats.filter((x) => x.entity_id.startsWith('media_player.') && ['playing', 'paused'].includes(x.state)).sort((a, b) => (b.state === 'playing') - (a.state === 'playing'))[0] || null;
  const dessiner = () => {
    if (!lecteur) { c.dire('Silence.', 'rien ne joue en ce moment'); return; }
    const { media_title: titre, media_artist: artiste, media_album_name: album, friendly_name: nom } = lecteur.attributes || {};
    const joue = lecteur.state === 'playing';
    c.dire(titre || 'Titre inconnu', [joue ? '' : 'en pause', artiste || album, nom].filter(Boolean).join(', '),
      ['Précédent', () => agir('media_previous_track')], [joue ? 'Pause' : 'Lecture', () => agir('media_play_pause')], ['Suivant', () => agir('media_next_track')]);
  };
  const relire = async () => { const x = (await appelerJarvis('ha_get_states')).states || []; lecteur = x.find((y) => y.entity_id === lecteur?.entity_id) || choisir(x); dessiner(); };
  const agir = async (service) => {
    c.el.querySelectorAll('.acts button').forEach((b) => { b.disabled = true; });
    try {
      const x = await appelerJarvis('ha_call_service', { domain: 'media_player', service, entity_id: lecteur.entity_id });
      if (!x.success) throw new Error('refusé');
      await attendre(900); await relire();                                // le lecteur met un instant à changer de titre
    } catch { dessiner(); c.el.querySelector('.sub').textContent = 'la maison n’a pas répondu, rien n’a changé'; }
  };
  c.maison = (etat) => { if (etat?.entity_id === lecteur?.entity_id && [etat.state, etat.attributes?.media_title].join() !== [lecteur.state, lecteur.attributes?.media_title].join()) { lecteur = etat; dessiner(); } };
  lecteur = choisir(r.states); dessiner(); return c;
}

const PEINTURES = [['rouge', [0.86, 0.1, 0.12]], ['bleue', [0.1, 0.35, 0.9]], ['orange', [1, 0.45, 0.05]], ['blanche', [0.93, 0.93, 0.95]], ['verte', [0.08, 0.5, 0.3]]];
let peinture = 0;
function carteVoiture() {
  const c = carte({ fond: '#e9e6df', encre: '#16150f', obj: shape('car', PEINTURES[peinture][1]), pose: (t) => ({ rot: t * 0.35 - 2.5, tilt: 0.22, amb: 0.28, px: 1.35 }) });
  c.zoom = 1.18;
  const montrerPeinture = () => { c.obj = shape('car', PEINTURES[peinture][1]); c.dire('Vroum.', `${Math.round(c.obj.count / 1000)} 000 points, version ${PEINTURES[peinture][0]}`, ['Changer la couleur', () => { peinture = (peinture + 1) % PEINTURES.length; montrerPeinture(); }]); };
  montrerPeinture(); c.suite = () => false; return c;
}

/* ---------- anniversaire : la date est dans les réglages de Bramio (tools/anniversaire.py) ---------- */
function carteAnniv({ age, cestLeJour, prenom }) {
  const c = carte({ fond: '#35162f', obj: shape('cake', age), pose: (t) => ({ rot: t * 0.16, tilt: 0.34, amb: 0.42, px: 1.25 }) });
  const qui = prenom && prenom !== 'Monsieur' ? `, ${prenom}` : '';
  const allumer = () => { c.cible = 1; c.dire(`${age} an${age > 1 ? 's' : ''}`, `${cestLeJour ? 'joyeux anniversaire' : 'ta carte d’anniversaire'}${qui}`, ['Souffler les bougies', souffler]); };
  const souffler = () => { c.cible = 0; c.dire('Bravo !', 'fais un vœu', ['Rallumer', allumer]); };
  allumer(); c.suite = () => false; return c;
}
async function lireAnniv() {
  const r = await appelerJarvis('get_settings'); const d = r.data ?? r;
  const a = anniversaire(d.anniversaire); return a && a.age > 0 ? { ...a, prenom: d.user_name } : null;
}
async function carteAnnivDemandee() {
  const a = await lireAnniv();
  return a ? carteAnniv(a) : carteErreur('Je ne connais pas ta date.', 'écris par exemple : mon anniversaire est le 3 mai 2012');
}
// Le jour même, la carte s'ouvre toute seule, une fois, si l'écran est à l'accueil
async function feter() {
  const cle = `carte-anniv-${new Date().getFullYear()}`; const vue = () => { try { return localStorage.getItem(cle); } catch { return null; } };
  if (document.hidden || vue()) return;
  try {
    const a = await lireAnniv();
    if (!a?.cestLeJour || vue() || app.classList.contains('talk')) return;
    try { localStorage.setItem(cle, '1'); } catch { /* stockage refusé : elle reviendra à la prochaine ouverture */ }
    run += 1; bulle(''); montrer(carteAnniv(a));
  } catch { /* Bramio pas encore prêt : prochaine ouverture */ }
}
document.addEventListener('visibilitychange', feter);

/* ---------- minuteur : il tourne dans Bramio, ici on l'affiche ---------- */
let minuteur = null;
const reste = () => { const n = max(0, Math.ceil((minuteur.fin - Date.now()) / 1000)); return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`; };
function carteMinuteur(duree) {
  const c = carte({ fond: '#0d2b1d', obj: shape('candle'), pose: (t) => ({ rot: t * 0.12, tilt: 0.2, amb: 0.3 }) });
  clearInterval(minuteur?.iv);
  minuteur = { fin: Date.now() + duree * 1000, c, iv: setInterval(battre, 200) };
  const lance = () => c.dire(reste(), 'déjà lancé', ['+1 minute', () => { c.recu = Date.now(); envoyerDiscret('ajoute 1 minute au minuteur', c); }],
    ['Annuler', () => { c.dire(reste(), 'j’annule…'); envoyerDiscret('annule minuteur', c); }]);
  c.regler = (secondes) => { minuteur.fin = Date.now() + secondes * 1000; lance(); };
  lance();
  c.suite = () => minuteur?.c === c && Date.now() - c.recu < SUITE;      // « minuteur activé » : la carte le montre déjà
  return c;
}
function finirMinuteur(gros, petit) {
  const { c } = minuteur; clearInterval(minuteur.iv); minuteur = null; noter('');
  c.cible = 0; c.dire(gros, petit);
  c.suite = (texte) => { c.dire(gros, texte); c.suite = () => false; return true; };
}
function battre() {
  if (Date.now() >= minuteur.fin) { finirMinuteur('Terminé', 'le temps est écoulé'); return; }
  minuteur.c.gros(reste());
  if (minuteur.c !== active && minuteur.c !== enRoute) noter(`Minuteur ${reste()}`);   // carte partie : le temps reste visible en bas
}

/* ---------- code : proposition de Bramio, travail en cours, puis le diff ---------- */
let codeDemande = false;
function carteCode(genre = '') {
  const c = carte({ fond: '#16233d', genre: `code ${genre}` });
  const barre = document.createElement('div'); barre.className = 'bar';
  barre.append(document.createElement('i'), document.createElement('i'), document.createElement('i'), 'Code');
  c.titre = (s) => { barre.lastChild.textContent = s; };
  c.onde = document.createElement('canvas'); c.onde.className = 'wave';
  c.el.querySelector('.body').append(barre, c.onde);
  return c;
}
function carteResultatCode({ projet, succes, changements = [], diff = '', phrase }) {
  const c = carteCode('idle'); c.titre(`Code · ${projet}`);
  const ligne = (classe, ...x) => { const d = document.createElement('div'); d.className = classe; d.append(...x); return d; };
  const pre = document.createElement('pre');
  for (const l of diff.split('\n').slice(0, 200)) {
    if (/^(diff |index |---|\+\+\+|new file|deleted file|similarity|rename )/.test(l)) continue;
    pre.append(ligne(l[0] === '+' ? 'p' : l[0] === '-' ? 'm' : '', l || ' '));
  }
  c.el.querySelector('.body').append(...changements.slice(0, 3).map(([code, nom]) => {
    const b = document.createElement('b'); b.textContent = { M: 'modifié', '??': 'nouveau', A: 'nouveau', D: 'supprimé' }[code] || code;
    return ligne('file', nom, b);
  }), pre);
  const n = changements.length;
  c.dire(succes ? (n ? `${n} fichier${n > 1 ? 's' : ''}` : 'Rien changé') : 'Échec', propre(phrase));
  c.suite = () => Date.now() - c.recu < SUITE;                            // Bramio dit ensuite la même phrase à voix haute
  return c;
}

/* ---------- réponses de Bramio ---------- */
const ouiNon = () => [['Oui', () => envoyer('oui')], ['Non', () => envoyer('non')]];
function carteReponse(demande, reponse) {
  const eteinte = fonctionEteinte(reponse);
  if (eteinte && demande) return carteActiver(eteinte, () => envoyer(demande));
  if (demandeOui(reponse)) {
    codeDemande = /\bprojet\b/i.test(reponse);
    const c = codeDemande ? carteCode('idle') : carteTexte(demande, reponse);
    c.dire(reponse, '', ...ouiNon()); return c;
  }
  if (codeDemande && /^C'est parti/.test(reponse)) {
    codeDemande = false;
    const c = carteCode(); c.travaille = true; c.dire('En cours', reponse); c.attendCode = true; return c;
  }
  codeDemande = false;
  const lampe = lireLampe(demande);
  if (lampe) { const c = ampoule(); c.lumiere = +!lampe.allumer; repondreLampe(c, lampe.allumer, reponse); return c; }
  return carteTexte(demande, reponse);
}
function recevoir(brut) {
  const texte = propre(brut);
  if (!texte || texte.startsWith('[HUD]') || (!reflexion && !active && /^Révision arrêtée/.test(texte))) return;                        // journal technique, pas une réponse
  if (silence === run) { dite = dite ? `${dite}\n\n${texte}` : texte; return; }   // une carte de données arrive
  if (enRoute) { enRoute.suite(texte); return; }
  if (!reflexion && active?.suite(texte)) return;
  if (!reflexion) { run += 1; bulle(''); }                                // Bramio parle de lui-même
  montrer(carteReponse(reflexion ? demande : '', texte));
}

/* ---------- mise en scène ---------- */
let run = 0; let demande = ''; let dernierEnvoi = ''; let tropLong = 0;
const partir = (c) => { if (!c) return; c.travaille = false; c.el.classList.add('gone'); setTimeout(() => c.el.remove(), 800); };
function bulle(texte) { $('#bub span').textContent = texte; $('#bub').hidden = !texte; }
function ranger() {
  if (!active) return;
  partir(vieille); vieille = active; active = null;
  vieille.el.classList.replace('on', 'old'); vieille.el.inert = true;
}
function reflechir(texte) {
  run += 1; demande = texte; enRoute?.el.remove(); enRoute = null;
  if (!app.classList.contains('talk')) bougerOrbe(1, 600);
  ranger(); bulle(texte); noter('');
  app.classList.add('talk', 'wait'); reflexion = performance.now(); reveiller();
  clearTimeout(tropLong);
  tropLong = setTimeout(() => montrer(carteErreur('Toujours pas de réponse.', 'Bramio n’a rien renvoyé depuis 90 secondes', ['Réessayer', () => envoyer(texte)])), PATIENCE);
}
// remplace : la carte affichée devient celle-ci, sans passer dans la pile
async function montrer(c, remplace = false) {
  const mien = run; clearTimeout(tropLong);
  enRoute?.el.remove(); enRoute = c; c.el.inert = true; $('#think').before(c.el);
  if (reflexion) await attendre(max(60, 450 - (performance.now() - reflexion))); else await attendre(30);
  if (mien !== run || enRoute !== c) { c.el.remove(); return; }
  enRoute = null; reflexion = 0;
  if (!app.classList.contains('talk')) { bougerOrbe(1, 600); app.classList.add('talk'); }
  if (remplace && active) { active.el.remove(); active = null; } else ranger();
  active = c; c.ne = performance.now();
  app.classList.remove('wait'); c.el.inert = false; c.el.classList.add('on');
  $('#live').textContent = c.el.querySelector('.txt').innerText; reveiller();
}
function recommencer() {
  peinture = 0;
  if (quiz) { quiz = null; poster('stop révision').catch(() => {}); }      // sinon Bramio prendrait la suite pour des réponses
  run += 1; reflexion = 0; clearTimeout(tropLong); enRoute?.el.remove(); enRoute = null;
  partir(vieille); partir(active); vieille = active = null;
  app.classList.remove('talk', 'wait'); $('#live').textContent = ''; bougerOrbe(0, 900);
}
let oubli = 0;
function noter(s, ms = 0) { clearTimeout(oubli); $('#etat').textContent = s; if (ms) oubli = setTimeout(() => { $('#etat').textContent = ''; }, ms); }

/* ---------- parler à Bramio ---------- */
async function poster(texte) {
  dernierEnvoi = texte;
  const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: texte }) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
}
async function envoyer(texte) {
  reflechir(texte); const mien = run;
  try { await poster(texte); } catch (e) {
    if (mien === run) montrer(carteErreur('Bramio ne répond pas.', `vérifie qu’il est lancé (${e.message})`, ['Réessayer', () => envoyer(texte)]));
  }
}
async function envoyerDiscret(texte, c) {          // un bouton de la carte : pas de nouvelle carte
  try { await poster(texte); } catch (e) { c.dire('Bramio ne répond pas.', `rien n’a changé (${e.message})`); }
}
function preparerDonnees(texte) {
  const meteo = lireMeteo(texte);
  return meteo ? () => carteMeteo(meteo) : veutDevoirs(texte) ? carteDevoirs : veutMusique(texte) ? carteMusique : veutCarteAnniv(texte) ? carteAnnivDemandee : null;
}
function demander(texte) {
  input.value = ''; input.blur();
  if (quiz && quiz === active) { quiz.repondre(texte); return; }
  const donnees = preparerDonnees(texte);
  if (donnees) { avecDonnees(texte, donnees); return; }
  if (veutVoiture(texte)) { reflechir(texte); montrer(carteVoiture()); return; }
  const prix = lirePrix(texte); const lampe = lireLampe(texte);
  if (!prix && !lampe) { envoyer(texte); return; }
  reflechir(texte); montrer(prix ? cartePrix(prix) : demanderLampe(lampe, texte));
}
$('#form').addEventListener('submit', (e) => { e.preventDefault(); const t = input.value.trim(); if (t) demander(t); });
$('#again').addEventListener('click', recommencer);
// Sur le PC, l'oreille de Bramio prend la prochaine phrase. Ailleurs (téléphone), elle écouterait la maison :
// c'est le navigateur qui écoute, et sinon le micro du clavier.
const surLePC = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
async function ecouterPC() {
  try {
    const r = await appelerJarvis('ecoute_directe');
    noter(r.muted ? 'Mon micro est coupé : réactive-le pour me parler.' : 'Je t’écoute…', 30000);
  } catch (e) { noter(`Je n’arrive pas à t’écouter (${e.message}).`, 8000); }
}
function ecouterTelephone() {
  const auClavier = () => { input.focus(); noter('Appuie sur le micro du clavier et parle.', 8000); };
  const Reconnaissance = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Reconnaissance) { auClavier(); return; }
  const r = new Reconnaissance(); r.lang = 'fr-FR';
  r.onstart = () => noter('Je t’écoute…', 30000);
  r.onresult = (e) => { const t = e.results[0][0].transcript.trim(); if (t) demander(t); };
  r.onerror = (e) => { if (e.error === 'no-speech') noter('Je n’ai rien entendu.', 5000); else auClavier(); };
  try { r.start(); } catch { auClavier(); }
}
const ecouter = surLePC ? ecouterPC : ecouterTelephone;
$('#mic').addEventListener('click', ecouter);

/* ---------- réglages, mode mains, clavier ---------- */
const reglages = brancherReglages($('#reglages'), () => $('#rg').close());
function ouvrirReglages() { if (!$('#rg').open) { $('#rg').showModal(); reglages.lire(); } }
$('#rg').addEventListener('close', reglages.vider);
$('#roue').addEventListener('click', ouvrirReglages);
let mains = null;                                                         // chargé à la première demande seulement
async function modeMains(fermer) {
  if (!fermer) mains ??= await import('../verre/mains.js');
  if (fermer) mains?.fermerMains(); else mains.ouvrirMains({ parler: ecouter });
}
addEventListener('keydown', (e) => {                                      // au clavier : Espace pour parler, une lettre pour écrire
  if (e.ctrlKey || e.metaKey || e.altKey || $('#rg').open || mains?.mainsOuvert() || e.target.closest?.('button,input')) return;
  if (e.key === 'Escape') { if (app.classList.contains('talk')) recommencer(); }
  else if (e.code === 'Space') { e.preventDefault(); ecouter(); }
  else if (e.key.length === 1) input.focus();
});
$('#sug').append(...['Minuteur 7 minutes', 'Éteins le salon', 'Météo', 'Ma musique', 'Une voiture', 'Interroge-moi sur les volcans'].map((s) =>
  Object.assign(document.createElement('button'), { type: 'button', textContent: s, onclick: () => demander(s) })));
$('#jour').textContent = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });

const flux = new EventSource('/api/events');
flux.onerror = () => noter('Bramio ne répond pas, je réessaie…');
flux.onmessage = (message) => {
  let d; try { d = JSON.parse(message.data); } catch { return; }
  if (d.type === 'connected') { if ($('#etat').textContent.startsWith('Bramio ne')) noter(''); return; }
  if (d.type === 'minuteur') {
    if (d.ordre === 'set' && minuteur && minuteur.c === active && !reflexion) { minuteur.c.regler(d.duree); return; }
    if (d.ordre !== 'stop') {                                             // lancé, ou réglé quand sa carte n'est plus là
      const c = carteMinuteur(d.duree);
      if (!reflexion && !(active && active.run === run && Date.now() - active.recu < 3000)) { run += 1; bulle(''); montrer(c); }
      else montrer(c, !reflexion);                                        // la phrase de Bramio est arrivée avant : on la remplace
    } else if (minuteur) finirMinuteur('Annulé', 'minuteur arrêté');
    return;
  }
  if (d.type === 'quiz') { recevoirQuiz(d.quiz); return; }
  if (d.type === 'system') { mains?.systemeMains(d); return; }
  if (d.type === 'open-panel' && d.panel === 'mains') { modeMains(d.sub === 'fermer'); return; }
  if (d.type === 'open-panel' && d.panel === 'reglages') { ouvrirReglages(); return; }
  if (d.type === 'jarvis-event' && d.evenement?.type === 'ha_state_changed') { active?.maison?.(d.evenement.state); return; }
  if (d.type === 'jarvis-event' && d.evenement?.type === 'delegation_resultat') {
    if (!reflexion && !active?.attendCode) { run += 1; bulle(''); }
    montrer(carteResultatCode(d.evenement), !!active?.attendCode); return;
  }
  // Demande entendue au micro : tapée ici, elle est déjà à l'écran (Bramio la coupe à 200 caractères)
  if (d.type === 'open-panel' && d.panel === 'demande') {
    if (d.sub === dernierEnvoi.slice(0, 200) || (quiz && quiz === active)) return;
    const donnees = preparerDonnees(d.sub);
    if (donnees) avecDonnees(d.sub, donnees, true); else reflechir(d.sub);
    return;
  }
  if (typeof d.text === 'string' && d.text && d.role !== 'user') { mains?.direMains(d.text); recevoir(d.text); }
};

/* ---------- taille et clavier du téléphone ---------- */
let haut = 0; let large = 0;
function mesurer() {
  const v = window.visualViewport; const h = v ? v.height : innerHeight;
  if (innerWidth !== large) { large = innerWidth; haut = 0; }
  haut = max(haut, h);
  // Clavier à l'écran : au doigt seulement. Sur un PC, rétrécir la fenêtre coupait le haut de la carte.
  const clavier = matchMedia('(pointer:coarse)').matches && document.activeElement === input && h < haut - 120;
  app.classList.toggle('kb', clavier);
  app.style.setProperty('--vh', `${h}px`); app.style.top = `${v ? v.offsetTop : 0}px`;
  const place = deck.clientHeight;
  app.style.setProperty('--H', `${Math.round(clavier ? place : min(h * 0.62, place - 80))}px`);
  reveiller();
}
window.visualViewport?.addEventListener('resize', mesurer);
window.visualViewport?.addEventListener('scroll', mesurer);
addEventListener('resize', mesurer);
new ResizeObserver(mesurer).observe(deck);   // la place a changé sans « resize » (fenêtre Windows) : la carte suit
input.addEventListener('blur', () => setTimeout(mesurer, 60));
mesurer(); bougerOrbe(0, 900); setTimeout(feter, 1200);
// Préparés d'avance, un par un, pour ne pas figer l'onde à la première demande
(async () => {
  await attendre(1000);
  for (const a of [['bulb'], ['candle'], ['orb', [0.2, 0.15, 0.38], 20000], ['moon'], ['ask'], ['car', PEINTURES[0][1]]]) { await attendre(120); shape(...a); }
})();
