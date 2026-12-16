// Interface « orbe » de JARVIS. Même pont que verre.js : /api/events (SSE), /api/chat, appelerJarvis.
// UNE SEULE VOIX : quand JARVIS répond, lui seul parle ; la voix du navigateur ne lit que le rapport local,
// qui ne passe pas par lui. Données externes : textContent uniquement, jamais innerHTML.
import { appelerJarvis } from '../components/appel-jarvis.js';
import { BOTS, VUES, anim } from './dessin.js';
import { deviner, reagir, scenesEffets, ciel } from './effets.js';
// Le mode mains de l'Orbe de verre, tel quel : il se pose par-dessus et se charge de sa propre feuille de style.
import { ouvrirMains, fermerMains, direMains, systemeMains, mainsOuvert } from '../verre/mains.js';

const $ = (id) => document.getElementById(id);
const AIDE = $('sub').textContent;
const pause = (ms) => new Promise((f) => setTimeout(f, ms));

/* ---------- petites briques DOM ---------- */
function el(balise, classe, ...enfants) {
  const n = document.createElement(balise);
  if (classe) n.className = classe;
  n.append(...enfants.filter((x) => x !== null && x !== undefined));
  return n;
}
function svg(nom, attributs, texte) {
  const n = document.createElementNS('http://www.w3.org/2000/svg', nom);
  for (const [k, v] of Object.entries(attributs)) n.setAttribute(k, v);
  if (texte !== undefined) n.textContent = texte;
  return n;
}
const ETAPES = ['météo', 'école', 'maison', 'agents'];
const etape = (i) => el('div', 'etape', `0${i + 1} · ${ETAPES[i]}`, el('span', '', ...ETAPES.map((_, k) => el('i', k === i ? 'ici' : ''))));

function roule(valeur, unite) {          // compteur : une colonne 0-9 par chiffre
  const cols = [...String(Math.abs(Math.round(valeur)))].map((c) => {
    const col = el('div', 'col', ...Array.from({ length: 10 }, (_, n) => el('span', '', String(n))));
    col.dataset.c = c;
    return col;
  });
  return el('div', 'halo', el('div', 'gros', valeur < 0 ? '−' : null, ...cols, el('span', 'unite', unite)));
}
const rouler = () => requestAnimationFrame(() => requestAnimationFrame(() =>
  document.querySelectorAll('.col').forEach((c, i) => { c.style.transitionDelay = `${i * 0.14}s`; c.style.translate = `0 ${-1.15 * c.dataset.c}em`; })));

function carte(nom, info, i) {
  const c = el('div', 'carte', el('span', 'num', `0${i + 1}`), el('span', 'nom', nom), el('small', '', info));
  c.style.animationDelay = `${i * 0.14}s,${0.8 + i * 0.55}s`;
  return c;
}
function puce(valeur, nom, i) {
  const p = el('div', 'puce', el('b', '', String(valeur)), el('small', '', nom));
  p.style.animationDelay = `${0.9 + i * 0.15}s`;
  return p;
}
function courbe(heures) {
  if (heures.length < 2) return null;
  const W = 700; const H = 110; const t = heures.map((p) => p.t); const mini = Math.min(...t); const maxi = Math.max(...t);
  const pts = heures.map((p, i) => [(i * W) / (heures.length - 1), maxi === mini ? H / 2 : H - 14 - ((p.t - mini) / (maxi - mini)) * (H - 34)]);
  let d = `M${pts[0]}`;
  for (let i = 1; i < pts.length; i += 1) { const mx = (pts[i - 1][0] + pts[i][0]) / 2; d += `C${mx},${pts[i - 1][1]} ${mx},${pts[i][1]} ${pts[i]}`; }
  const s = svg('svg', { viewBox: `0 0 ${W} ${H + 18}` });
  const degrade = (id, stops, vertical) => {
    const g = svg('linearGradient', vertical ? { id, x1: 0, y1: 0, x2: 0, y2: 1 } : { id });
    g.append(...stops.map(([offset, c, o]) => svg('stop', { offset, 'stop-color': c, 'stop-opacity': o })));
    return g;
  };
  const defs = svg('defs', {});
  defs.append(degrade('g', [[0, '#9b2cff', 1], [0.6, '#ff2d78', 1], [1, '#ff8a1f', 1]]), degrade('a', [[0, '#ff2d78', 0.28], [1, '#ff2d78', 0]], true));
  s.append(defs, svg('path', { class: 'aire', d: `${d}L${W},${H}L0,${H}Z` }), svg('path', { class: 'trait', pathLength: 1, d }),
    svg('text', { x: 0, y: H + 16 }, `${heures[0].h} h`), svg('text', { x: W, y: H + 16, 'text-anchor': 'end' }, `${heures.at(-1).h} h`));
  return s;
}

/* ---------- données en direct ---------- */
const enDate = (t) => { const d = new Date(`${String(t || '').slice(0, 10)}T12:00:00`); return Number.isNaN(d.getTime()) ? null : d; };
const jourCourt = (d) => d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric' });

// Même tri que verre.js : à venir seulement, contrôles d'abord (Pronote les range souvent dans les devoirs).
function trierEcole(r, maintenant = new Date()) {
  const debut = new Date(maintenant); debut.setHours(0, 0, 0, 0);
  const avenir = (x) => { const d = enDate(x.date); return d && d >= debut; };
  const estEval = (x) => /contr[ôo]le|[ée]valuation|\binterro|\bds\b/i.test(`${x.nom || ''} ${x.description || ''}`);
  return [
    ...(r.evaluations || []).filter(avenir).map((e) => ({ date: enDate(e.date), matiere: e.matiere, texte: e.nom || e.description || 'Évaluation', eval: true })),
    ...(r.devoirs || []).filter((d) => !d.fait && avenir(d)).map((d) => ({ date: enDate(d.date), matiere: d.matiere, texte: d.description || 'Devoir', eval: estEval(d) })),
  ].sort((a, b) => Number(b.eval) - Number(a.eval) || a.date - b.date);
}
console.assert(trierEcole({ devoirs: [{ date: '2026-01-02', description: 'ex 3' }, { date: '2026-01-05', description: 'Contrôle' }, { date: '2025-12-01' }] }, new Date(2026, 0, 1))
  .map((x) => x.eval).join() === 'true,false', 'contrôles en tête, passé écarté');

function prochaine(jours, h, m, depuis) {
  for (let i = 0; i <= 7; i += 1) {
    const d = new Date(depuis); d.setDate(d.getDate() + i); d.setHours(h, m, 0, 0);
    if (d > depuis && jours.includes(d.getDay())) return d;
  }
  return null;
}

const indisponible = (quoi, e) => ({ vue: 'haut', ile: quoi, dit: `Je n'arrive pas à lire ${quoi} pour le moment.`, contenu: [el('div', 'etape', e.message)] });

const SCENES = {
  intro: async () => ({ vue: 'grand', titre: true, dit: 'Salut. Voici ton rapport du jour.' }),
  fin: async () => ({ vue: 'grand', dit: 'Voilà. Par quoi tu veux commencer ?' }),

  async meteo() {
    try {
      const r = await appelerJarvis('get_meteo'); const m = r.data ?? r;
      if (m?.temperature == null) throw new Error('réponse vide');
      const puces = el('div', 'puces', ...[[m.mini != null ? `${m.mini}° / ${m.maxi}°` : null, 'mini / maxi'], [m.pluie != null ? `${m.pluie} %` : null, 'pluie'], [m.vent != null ? `${m.vent} km/h` : null, 'vent']]
        .filter(([v]) => v !== null).map(([v, n], i) => puce(v, n, i)));
      return { vue: 'haut', ile: `Météo · ${m.ville || ''}`, dit: `Il fait ${Math.round(m.temperature)} degré${Math.abs(Math.round(m.temperature)) > 1 ? 's' : ''}, ${m.description || ''}.`,
        contenu: [ciel(m.description), etape(0), roule(m.temperature, '°C'), courbe(m.heures || []), puces] };
    } catch (e) { return indisponible('la météo', e); }
  },

  async devoirs() {
    try {
      const r = await appelerJarvis('get_devoirs_notes'); const tout = trierEcole(r);
      const ctrl = tout.filter((x) => x.eval).length;
      const dit = tout.length
        ? `Tu as ${tout.length} choses à venir${ctrl ? `, dont ${ctrl} contrôle${ctrl > 1 ? 's' : ''}` : ''}.`
        : (r.raisons || []).join(' ') || 'Rien de prévu dans Pronote.';
      return { vue: 'haut', ile: 'Pronote', dit,
        contenu: [etape(1), ...tout.slice(0, 5).map((x, i) => carte(`${x.matiere || 'Matière'} · ${x.texte.length > 60 ? `${x.texte.slice(0, 60).replace(/\s+\S*$/, '')}…` : x.texte}`, `${x.eval ? 'contrôle · ' : ''}${jourCourt(x.date)}`, i))] };
    } catch (e) { return indisponible('Pronote', e); }
  },

  async maison() {
    try {
      const r = await appelerJarvis('ha_get_states');
      const e = (r.states || []).filter((x) => x.state !== 'unavailable' && x.state !== 'unknown');
      const de = (domaine) => e.filter((x) => x.entity_id.startsWith(`${domaine}.`));
      const allumees = de('light').filter((x) => x.state === 'on');
      const chauffage = de('climate')[0]; const volets = de('cover'); const alarme = de('alarm_control_panel')[0];
      const t = chauffage?.attributes?.current_temperature;
      const puces = [[t != null ? `${t} °C` : null, 'à l’intérieur'], [volets.length ? volets.filter((v) => v.state === 'open').length : null, 'volets ouverts'], [alarme ? (alarme.state === 'disarmed' ? 'coupée' : 'activée') : null, 'alarme']]
        .filter(([v]) => v !== null).map(([v, n], i) => puce(v, n, i));
      const s = allumees.length > 1 ? 's' : '';
      return { vue: 'haut', ile: 'Maison', dit: allumees.length ? `${allumees.length} lumière${s} allumée${s} à la maison.` : 'Toutes les lumières sont éteintes.',
        contenu: [etape(2), roule(allumees.length, `lumière${s}`), el('div', 'puces', ...puces),
          ...allumees.slice(0, 3).map((x, i) => carte(x.attributes?.friendly_name || x.entity_id, 'allumée', i))] };
    } catch (e) { return indisponible('la maison', e); }
  },

  async equipe() {
    const n = BOTS.filter((b) => b[2]).length;
    return { vue: 'reseau', titre: true, ile: 'Agents', dit: `Tu as ${BOTS.length} agents. ${n} d’entre eux ont une routine.` };
  },

  async planning() {
    const now = new Date();
    const file = BOTS.filter((b) => b[2]).map((b) => ({ nom: b[0], d: prochaine(b[2], b[3], b[4], now) })).sort((a, b) => a.d - b.d);
    const quand = (d) => `${d.toLocaleDateString('fr-FR', { weekday: 'long' })} à ${d.getHours()} h${d.getMinutes() ? ` ${d.getMinutes()}` : ''}`;
    return { vue: 'haut', ile: 'Planning des agents', dit: `La prochaine routine, c’est ${file[0].nom}, ${quand(file[0].d)}.`,
      contenu: [etape(3), ...file.slice(0, 5).map((r, i) => carte(r.nom, quand(r.d), i))] };
  },

  musique: () => sceneLecteurs('Musique', dessinMusique),
  appareils: () => sceneLecteurs('Appareils', dessinAppareils),

  async pc() {
    const jauge = (nom) => {
      const barre = el('i', ''); const val = el('b', '', '…');
      return { bloc: el('div', 'jauge', el('small', '', nom), val, el('div', 'rail', barre)), regler: (p) => { val.textContent = `${Math.round(p)} %`; barre.style.width = `${p}%`; } };
    };
    const cpu = jauge('Processeur'); const ram = jauge('Mémoire'); const detail = el('div', 'artiste', 'Mesure en cours…');
    const maj = (d) => {
      if (d.type !== 'system' || !d.mem?.total) return;
      cpu.regler(d.cpu || 0); ram.regler((100 * d.mem.used) / d.mem.total); detail.textContent = `${d.mem.used} Go utilisés sur ${d.mem.total}`;
    };
    if (dernierPC) maj(dernierPC);
    const dit = dernierPC?.mem?.total ? `Processeur à ${Math.round(dernierPC.cpu || 0)} %, mémoire à ${Math.round((100 * dernierPC.mem.used) / dernierPC.mem.total)} %.` : 'Voici ton PC.';
    return { vue: 'haut', ile: 'PC', dit, maj, contenu: [el('div', 'etape', 'ton pc'), cpu.bloc, ram.bloc, detail] };
  },

  async courses() {
    try {
      const r = await appelerJarvis('get_shopping_list');
      const articles = (r.items || []).map((a) => (typeof a === 'string' ? a : a.nom || a.item || '')).filter(Boolean);
      const s = articles.length > 1 ? 's' : '';
      return { vue: 'haut', ile: 'Courses', dit: articles.length ? `${articles.length} article${s} sur la liste de courses.` : 'La liste de courses est vide.',
        contenu: [el('div', 'etape', 'liste de courses'), roule(articles.length, `article${s}`), ...articles.slice(0, 4).map((a, i) => carte(a, '', i))] };
    } catch (e) { return indisponible('les courses', e); }
  },

  async agenda() {
    try {
      const r = await appelerJarvis('get_agenda_scolaire');
      const avenir = (r.cours || []).filter((c) => !c.annule && new Date(c.fin) > new Date()).sort((a, b) => new Date(a.debut) - new Date(b.debut));
      if (!avenir.length) return { vue: 'haut', ile: 'Agenda', dit: r.erreur || 'Aucun cours à venir.', contenu: [el('div', 'etape', 'agenda')] };
      const jour = new Date(avenir[0].debut); const duJour = avenir.filter((c) => new Date(c.debut).toDateString() === jour.toDateString());
      const h = (c) => new Date(c.debut).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
      return { vue: 'haut', ile: 'Agenda', dit: `Prochain cours : ${duJour[0].matiere}, ${jourCourt(jour)} à ${h(duJour[0])}.`,
        contenu: [el('div', 'etape', jourCourt(jour)), ...duJour.slice(0, 6).map((c, i) => carte(c.matiere || 'Cours', `${h(c)}${c.salle ? ` · ${c.salle}` : ''}`, i))] };
    } catch (e) { return indisponible('l’agenda', e); }
  },

  async mails() {
    try {
      if (!courrierLu) sousTitre('Je regarde tes mails…');   // les comptes mettent parfois une minute à répondre
      const r = courrierLu || await lireCourrier();
      const utiles = Object.entries(r.groupes || {}).filter(([nom]) => nom !== 'publicite').flatMap(([, liste]) => liste);
      const s = utiles.length > 1 ? 's' : '';
      return { vue: 'haut', ile: 'Mails', dit: utiles.length ? `${utiles.length} mail${s} hors publicité.` : 'Aucun mail hors publicité.',
        contenu: [el('div', 'etape', 'derniers mails'), ...utiles.slice(0, 5).map((m, i) => carte(m.sujet || '(sans sujet)', String(m.de || '').split('<')[0].slice(0, 30), i))] };
    } catch (e) { return indisponible('les mails', e); }
  },

  async carnet() {
    try {
      const notes = ((await appelerJarvis('get_obsidian_notes')).notes || []).sort((a, b) => b.mtime - a.mtime);
      return { vue: 'haut', ile: 'Carnet', dit: notes.length ? `${notes.length} note${notes.length > 1 ? 's' : ''} dans le carnet.` : 'Le carnet est vide.',
        contenu: [el('div', 'etape', 'carnet'), ...notes.slice(0, 5).map((n, i) => carte(n.titre, jourCourt(new Date(n.mtime * 1000)), i))] };
    } catch (e) { return indisponible('le carnet', e); }
  },
};

/* ---------- lecteurs Home Assistant, tenus à jour tant que la scène est ouverte ---------- */
const PANNEAUX = ['musique', 'appareils', 'pc', 'courses'];   // ceux que main2.py peut demander (voix)

// Les mails sont lents (jusqu'à une minute) : lus à l'avance, une seule lecture à la fois, redemander ne repart pas de zéro.
var courrierLu = null; var courrierEnCours = null;
function lireCourrier() {
  courrierEnCours ||= appelerJarvis('get_courrier', { limite: 20 })
    .then((r) => { courrierLu = r; return r; })
    .finally(() => { courrierEnCours = null; });
  return courrierEnCours;
}
// Lus seulement quand tu les demandes (la lecture coûte un appel au modèle) ; gardés 5 minutes.
setInterval(() => { courrierLu = null; }, 5 * 60 * 1000);
const nomDe = (x) => x.attributes?.friendly_name || x.entity_id;
const enJeuDabord = (a, b) => Number(b.state === 'playing') - Number(a.state === 'playing');
const ETATS_APPAREIL = { playing: 'en lecture', paused: 'en pause', idle: 'en veille', standby: 'en veille', on: 'allumé', buffering: 'chargement' };

async function sceneLecteurs(ile, dessiner) {
  try {
    const lecteurs = ((await appelerJarvis('ha_get_states')).states || []).filter((x) => x.entity_id.startsWith('media_player.'));
    const zone = el('div', '');
    const [contenu, dit] = dessiner(lecteurs);
    zone.replaceChildren(...contenu);
    // La position de lecture change sans arrêt : on ne repeint que si ce qui s'affiche change.
    const vu = (x) => [x.state, x.attributes?.media_title, x.attributes?.media_artist].join('|');
    const maj = (d) => {
      const n = d.evenement?.type === 'ha_state_changed' && d.evenement.state;
      const i = n ? lecteurs.findIndex((x) => x.entity_id === n.entity_id) : -1;
      if (i < 0 || vu(lecteurs[i]) === vu(n)) return;
      lecteurs[i] = n; zone.replaceChildren(...dessiner(lecteurs)[0]); rouler();
    };
    return { vue: 'haut', ile, dit, maj, contenu: [zone] };
  } catch (e) { return indisponible('la maison', e); }
}

function dessinMusique(lecteurs) {
  const l = lecteurs.filter((x) => x.state === 'playing' || x.state === 'paused').sort(enJeuDabord)[0];
  if (!l) return [[el('div', 'etape', 'musique'), el('div', 'morceau', 'Silence')], 'Rien en lecture pour le moment.'];
  const joue = l.state === 'playing';
  const titre = l.attributes?.media_title || 'Titre inconnu';
  const artiste = l.attributes?.media_artist || l.attributes?.media_album_name || '';
  const barres = el('div', joue ? 'barres joue' : 'barres', ...Array.from({ length: 32 }, (_, i) => { const b = el('i', ''); b.style.setProperty('--i', i); return b; }));
  return [[el('div', 'etape', `${joue ? 'en lecture' : 'en pause'} · ${nomDe(l)}`), el('div', 'halo', el('div', 'morceau', titre)), el('div', 'artiste', artiste), barres],
    `${joue ? '' : 'En pause : '}${titre}${artiste ? `, de ${artiste}` : ''}.`];
}

function dessinAppareils(lecteurs) {
  const vus = new Set();   // Home Assistant compte souvent deux entités par appareil : une seule par nom
  const allumes = lecteurs.filter((x) => !['off', 'unavailable', 'unknown'].includes(x.state)).sort(enJeuDabord)
    .filter((x) => !vus.has(nomDe(x)) && vus.add(nomDe(x)));
  const s = allumes.length > 1 ? 's' : '';
  return [[el('div', 'etape', 'appareils allumés'), roule(allumes.length, `appareil${s}`), ...allumes.slice(0, 4).map((x, i) => carte(nomDe(x), ETATS_APPAREIL[x.state] || x.state, i))],
    allumes.length ? `${allumes.length} appareil${s} allumé${s}.` : 'Aucun appareil allumé.'];
}

/* ---------- ce qui s'ouvre ici (le reste part à JARVIS) ---------- */
function comprendre(texte) {
  const t = texte.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  if (/^\s*(jarvis[ ,]+)?(ferme|stop)\s*[.!]?\s*$/.test(t)) return 'fermer';   // « ferme les volets » va à JARVIS
  if (/rapport (du|de la) (jour|journee)|fais.*\brapport\b/.test(t)) return 'rapport';
  if (/\b(ouvre|montre|affiche).*(reglage|parametre)/.test(t)) return 'reglages';
  const question = deviner(texte);                                              // heure, date, météo, calcul
  if (question) return question;
  if (!/\b(ouvre|montre|affiche)/.test(t)) return null;
  if (/volet|porte|garage|fenetre/.test(t)) return null;                        // une action : à JARVIS
  if (/meteo/.test(t)) return 'meteo';
  if (/devoir|controle|pronote/.test(t)) return 'devoirs';
  if (/\b(montre|affiche)/.test(t)) {          // pas « ouvre » : là, JARVIS lance l'application
    if (/musique|ce qui joue/.test(t)) return 'musique';
    if (/appareil/.test(t)) return 'appareils';
    if (/\b(pc|ordinateur)\b/.test(t)) return 'pc';
    if (/\bcourses\b/.test(t)) return 'courses';
    if (/agenda|emploi du temps|mes cours\b/.test(t)) return 'agenda';
    if (/\be?-?mails?\b|courrier/.test(t)) return 'mails';
    if (/carnet|obsidian|memos?\b/.test(t)) return 'carnet';
  }
  if (/maison|lumiere/.test(t)) return 'maison';
  if (/planning|routine/.test(t)) return 'planning';
  if (/equipe|agents?\b|bots?\b/.test(t)) return 'equipe';
  return null;
}
console.assert(comprendre('Jarvis, fais-moi le rapport du jour') === 'rapport' && comprendre('ouvre mes devoirs') === 'devoirs');
console.assert(comprendre('éteins la lumière du salon') === null && comprendre('ferme les volets') === null && comprendre('ouvre les volets de la maison') === null, 'les actions vont à JARVIS');
console.assert(comprendre('montre la musique') === 'musique' && comprendre('affiche mon PC') === 'pc' && comprendre('montre-moi ma liste de courses') === 'courses' && comprendre('montre les appareils de la maison') === 'appareils', 'nouveaux panneaux');
console.assert(['mets pause', 'joue de la musique', 'ouvre la musique', 'ajoute du lait aux courses', 'éteins le pc'].every((p) => comprendre(p) === null), 'musique, courses et PC : les actions vont à JARVIS');

/* ---------- état, sous-titres, voix ---------- */
function etat(e) { anim.etat = e; anim.actif = performance.now(); }
setInterval(() => { if (anim.etat === 'parle') anim.mot = 0.45 + Math.random() * 0.55; }, 300);

let tour = 0; let horloge = null;
let ouverte = null; let maj = null; let dernierPC = null;   // la scène à l'écran, et ce qui la tient à jour
function sousTitre(texte) {               // la phrase en gris devient blanche mot à mot
  clearInterval(horloge);
  const mots = String(texte).split(' ').map((m) => el('b', /\d/.test(m) ? 'cle' : '', `${m} `));
  $('sub').replaceChildren(...mots);
  let n = 0;
  horloge = setInterval(() => { if (n < mots.length) mots[n++].classList.add('dit'); else clearInterval(horloge); }, Math.min(300, 9000 / mots.length));
}
function lire(texte) {                     // voix du navigateur : rapport local seulement
  etat('parle'); sousTitre(texte);
  return new Promise((fin) => {
    const mini = pause(texte.split(' ').length * 300 + 300);
    const u = new SpeechSynthesisUtterance(texte); u.lang = 'fr-FR'; u.rate = 1.05;
    let fait = false;
    const stop = () => { if (!fait) { fait = true; etat('repos'); fin(); } };
    u.onend = () => mini.then(stop); u.onerror = () => mini.then(stop);
    setTimeout(stop, texte.length * 120 + 2000);
    speechSynthesis.speak(u);
  });
}

function fermer() {
  tour += 1; speechSynthesis.cancel(); clearInterval(horloge); $('reglages').hidden = true; $('rg-cle').value = '';
  ouverte = null; maj = null; fermerMains();
  anim.vue = VUES.repos; $('titre').classList.remove('on'); $('scene').replaceChildren(); $('sub').textContent = AIDE; etat('repos');
}

Object.assign(SCENES, scenesEffets({ el, roule }));

// avecVoix = false quand c'est JARVIS qui a entendu la demande : il répond lui-même.
async function jouer(quoi, avecVoix, texte) {
  if (quoi === 'fermer') { fermer(); return; }
  if (quoi === 'reglages') { ouvrirReglages(); return; }
  $('reglages').hidden = true;
  ouverte = quoi; maj = null;
  tour += 1; const mien = tour; speechSynthesis.cancel(); anim.actif = performance.now();
  const suite = quoi === 'rapport' ? ['intro', 'meteo', 'devoirs', 'maison', 'equipe', 'planning', 'fin'] : [quoi];
  for (const nom of suite) {
    const s = await SCENES[nom](texte);
    if (mien !== tour) return;
    $('scene').classList.add('off'); $('titre').classList.toggle('on', !!s.titre);
    if (s.vue === 'reseau') anim.naissance = performance.now();
    anim.vue = VUES[s.vue];
    await pause(380);
    if (mien !== tour) return;
    $('scene').replaceChildren(...(s.contenu || []).filter(Boolean)); $('scene').classList.remove('off'); rouler(); maj = s.maj || null;
    if (avecVoix) await lire(s.dit); else { sousTitre(s.dit); await pause(4000); }
    if (mien !== tour) return;
    if (suite.length > 1) await pause(nom === 'intro' ? 500 : 2100);
    if (mien !== tour) return;
  }
  if (['heure', 'date', 'calcul'].includes(quoi)) { await pause(12000); if (mien === tour) fermer(); }   // une réponse courte ne reste pas
}

/* ---------- réglages : ceux de JARVIS (get_settings / update_settings) ---------- */
async function ouvrirReglages() {
  tour += 1; speechSynthesis.cancel(); $('scene').replaceChildren(); $('titre').classList.remove('on'); ouverte = null; maj = null;
  anim.vue = VUES.haut; $('reglages').hidden = false; $('rg-etat').textContent = 'Lecture…';
  sousTitre('Voilà tes réglages.');
  try {
    const r = await appelerJarvis('get_settings'); const d = r.data ?? r;
    // 44 entrées sur ce PC : on cache les doublons et les micros virtuels, sauf celui qui est choisi.
    const faux = /mappeur|patchd|loopback|mixage|stereo mix|virtual|vb-audio|voicemeeter|obs|output|sortie|speaker|haut-parleur|hdmi|spdif|pilote de capture/i;
    const vus = new Set();
    $('rg-mic').replaceChildren(...(d.mic_list || []).filter((m) => m.index === d.mic_device_index || (!faux.test(m.name) && !vus.has(m.name) && vus.add(m.name)))
      .map((m) => new Option(m.name, m.index)));
    lus = {};
    for (const champ of champsRg()) {
      const v = d[champ.name];
      if (v === undefined || v === null) continue;
      if (champ.tagName === 'SELECT' && ![...champ.options].some((o) => o.value === String(v))) champ.add(new Option(`Actuel (${v})`, v));
      if (champ.type === 'checkbox') champ.checked = !!v; else champ.value = v;
      lus[champ.name] = valeurRg(champ);
    }
    $('rg-etat').textContent = '';
  } catch (e) { $('rg-etat').textContent = `JARVIS ne répond pas (${e.message}).`; }
}
// Chaque champ porte en `name` la clé de jarvis_config.json ; seul ce qui a changé est envoyé.
let lus = {};
const champsRg = () => [...$('reglages').elements].filter((c) => c.name);
const valeurRg = (c) => (c.type === 'checkbox' ? c.checked : c.type === 'range' || c.name === 'mic_device_index' ? Number(c.value) : c.value.trim());
$('rg-fermer').onclick = fermer;
$('rg-micro').onclick = async () => {
  try { const r = await appelerJarvis('toggle_mic'); $('rg-etat').textContent = r.muted ? 'Micro coupé.' : 'Micro activé.'; }
  catch (e) { $('rg-etat').textContent = e.message; }
};
$('reglages').onsubmit = async (ev) => {
  ev.preventDefault();
  const cle = $('rg-cle').value.trim();
  const settings = Object.fromEntries(champsRg().map((c) => [c.name, valeurRg(c)]).filter(([nom, v]) => nom in lus && v !== '' && v !== lus[nom]));   // jamais un champ pas encore lu
  if (cle) settings.api_keys = { FISH_API_KEY: cle };
  if (!Object.keys(settings).length) { $('rg-etat').textContent = 'Rien n’a changé.'; return; }
  try {
    await appelerJarvis('update_settings', { settings });
    $('rg-cle').value = '';
    for (const c of champsRg()) lus[c.name] = valeurRg(c);
    $('rg-etat').textContent = 'Enregistré.';
  } catch (e) { $('rg-etat').textContent = `Pas enregistré : ${e.message}`; }
};

/* ---------- parler à JARVIS ---------- */
let dernierEnvoi = '';
async function envoyer(texte) {
  reagir(texte);
  const quoi = comprendre(texte);
  if (quoi) { jouer(quoi, true, texte); return; }
  tour += 1; speechSynthesis.cancel(); dernierEnvoi = texte; sousTitre(texte); etat('reflechit');
  try {
    const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: texte }) });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
  } catch (e) { sousTitre(`Je n'ai pas pu joindre JARVIS (${e.message}).`); etat('repos'); }
}

async function ecouter() {                 // l'oreille de JARVIS prend la prochaine phrase, sans le mot d'éveil
  speechSynthesis.cancel(); tour += 1;
  if (anim.vue === VUES.repos) anim.vue = VUES.grand;
  try {
    const r = await appelerJarvis('ecoute_directe');
    if (r.muted) { sousTitre('Mon micro est coupé : réactive-le pour me parler.'); return; }
    etat('ecoute'); $('sub').textContent = 'Je t’écoute…';
    setTimeout(() => { if (anim.etat === 'ecoute') { etat('repos'); $('sub').textContent = AIDE; } }, 30000);
  } catch (e) { sousTitre(`Je n'arrive pas à t'écouter (${e.message}).`); }
}

/* ---------- thème : sombre (défaut), clair, ou auto (clair de 8 h à 20 h) ---------- */
function choisirTheme(t) {
  if (!['sombre', 'clair', 'auto'].includes(t)) return;
  try { localStorage.setItem('orbe-theme', t); } catch { /* stockage refusé : valable jusqu'à la fermeture */ }
  const h = new Date().getHours();
  document.documentElement.classList.toggle('clair', t === 'clair' || (t === 'auto' && h >= 8 && h < 20));
}
choisirTheme((() => { try { return localStorage.getItem('orbe-theme') || 'sombre'; } catch { return 'sombre'; } })());
setInterval(() => { try { if (localStorage.getItem('orbe-theme') === 'auto') choisirTheme('auto'); } catch { /* idem */ } }, 600000);

const flux = new EventSource('/api/events');
flux.onerror = () => { $('sub').textContent = 'JARVIS ne répond pas, je réessaie.'; };
flux.onmessage = (message) => {
  let d;
  try { d = JSON.parse(message.data); } catch { return; }
  if (d.type === 'connected') { if ($('sub').textContent.startsWith('JARVIS ne')) $('sub').textContent = AIDE; return; }
  if (typeof d.type === 'string' && d.type.startsWith('agent-state:')) {
    const e = d.type.slice('agent-state:'.length);
    const connu = /respon|speak/.test(e) ? 'parle' : /think|search/.test(e) ? 'reflechit' : /listen|ecoute/.test(e) ? 'ecoute' : 'repos';
    if (connu === 'repos' && anim.etat === 'ecoute') return;      // le micro repasse par « idle » entre deux sons
    if (connu !== 'repos' && anim.vue === VUES.repos) anim.vue = VUES.grand;
    etat(connu);
    return;
  }
  if (d.type === 'system') { dernierPC = d; maj?.(d); systemeMains(d); return; }
  if (d.type === 'jarvis-event') { maj?.(d); return; }
  if (d.type === 'set-theme') { choisirTheme(d.theme); return; }   // « mets le mode clair »
  if (d.type === 'open-panel') {
    if (d.panel === 'demande') {          // JARVIS a reçu une demande (micro, mode direct) : l'écran y réagit
      if (d.sub === dernierEnvoi) return;                      // tapée ici : déjà animée
      reagir(d.sub);
      const voulu = comprendre(d.sub || '');
      if (voulu && voulu !== 'reglages' && voulu !== ouverte) jouer(voulu, false, d.sub);   // les réglages, JARVIS les ouvre lui-même
      return;
    }
    if (d.panel === 'mains') { if (d.sub === 'fermer') fermerMains(); else ouvrirMains({ parler: ecouter }); return; }
    if (PANNEAUX.includes(d.panel)) { if (d.panel !== ouverte) jouer(d.panel, false); return; }
    const panneau = `${d.panel || ''} ${d.sub || ''}`;
    if (/scolaire|pronote/i.test(panneau)) jouer('devoirs', false);
    else if (/reglage|settings|param/i.test(panneau)) ouvrirReglages();
    return;
  }
  if (typeof d.text !== 'string' || !d.text) return;
  if (d.role === 'user') {
    if (d.text === dernierEnvoi) return;   // notre propre phrase tapée qui revient
    reagir(d.text);
    const quoi = comprendre(d.text);
    if (quoi) jouer(quoi, false, d.text); else { tour += 1; sousTitre(d.text); }
    return;
  }
  if (anim.vue === VUES.repos) anim.vue = VUES.grand;
  sousTitre(d.text); direMains(d.text);
};

/* ---------- clavier ---------- */
let saisie = '';
$('jour').textContent = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
$('gl').onclick = ecouter;
addEventListener('keydown', (ev) => {
  if (ev.ctrlKey || ev.metaKey || ev.altKey || mainsOuvert()) return;   // le mode mains a ses touches
  // dans les réglages, les touches restent dans le champ : une clé tapée ne doit jamais s'afficher en sous-titre
  if (!$('reglages').hidden) { if (ev.key === 'Escape') fermer(); return; }
  if (ev.key === 'Escape') { saisie = ''; fermer(); }
  else if (ev.key === 'Enter') { if (saisie.trim()) envoyer(saisie.trim()); saisie = ''; }
  else if (ev.code === 'Space' && !saisie) { ev.preventDefault(); ecouter(); }
  else if (ev.key.length === 1 || ev.key === 'Backspace') {
    tour += 1; speechSynthesis.cancel(); clearInterval(horloge);
    saisie = ev.key === 'Backspace' ? saisie.slice(0, -1) : saisie + ev.key;
    $('sub').textContent = saisie; anim.mot = 0.5; anim.actif = performance.now();
  }
});
