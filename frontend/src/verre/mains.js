// Mode mains de l'Orbe de verre : la webcam en plein écran, une rangée de boutons ronds, des fenêtres qu'on ouvre
// et qu'on attrape en pinçant. Rien ne tourne tant qu'il est fermé (ni caméra, ni bibliothèque).
import { creerFiltre, estPince, suivreMains, estClic, vitesse, echelleDeuxMains, CLIC, LANCER } from './mains-gestes.js';
import { ouvrirCamera, creerSuivi, boucleSuivi } from './mains-camera.js';
import { el, bouton, ICONES, fenetreSysteme, fenetreHeure, fenetreHolo, chargerMeteo, chargerDevoirs, maison } from './mains-contenu.js';
import './mains.css';

const OS = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13],
  [13, 14], [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]];
const OUBLI = 3 * 60 * 1000;
const GAIN = 1.08;       // image à peine agrandie : les bords restent à portée de main
const AIMANT = 30;       // pixels : un bouton tout proche du doigt compte comme visé
const MAINTIEN = 1000;   // rester une seconde sur un bouton rond (ou un ×) l'active sans pincer

let session = null;
export const mainsOuvert = () => session !== null;

// La réponse de JARVIS reste lisible par-dessus la caméra.
export function direMains(texte) {
  if (!session) return;
  const zone = session.reponse;
  zone.textContent = texte;
  zone.hidden = !texte;
  clearTimeout(session.finReponse);
  session.finReponse = setTimeout(() => { zone.hidden = true; }, Math.min(25000, 6000 + texte.length * 55));
}

// Les mesures du PC arrivent toutes les 3 s par le même flux que le reste (évènement « system »).
export function systemeMains(d) { session?.mesurePC?.(d); }

export function fermerMains() {
  const s = session;
  if (!s) return;
  session = null;
  s.stop.abort();
  s.minuteurs.forEach(clearInterval);
  cancelAnimationFrame(s.dessin);
  s.video.srcObject?.getTracks().forEach((t) => t.stop());
  s.suivi?.moteur.close();
  s.racine.remove();
}

function ecranDemarrage() {
  const boot = el('div', 'm-boot');
  boot.innerHTML = '<div class="m-reacteur" aria-hidden="true"><i></i><i></i><i></i></div><h2>J.A.R.V.I.S</h2>';
  const journal = el('ul');
  boot.append(journal);
  return { boot, noter: (texte) => journal.append(el('li', '', texte)) };
}

export async function ouvrirMains({ parler } = {}) {
  if (session) return;
  const racine = el('div', 'mains');
  const video = Object.assign(el('video'), { autoplay: true, muted: true, playsInline: true });
  const toile = el('canvas', 'm-squelette'), encre = el('canvas', 'm-encre'), scene = el('div', 'm-scene');
  const dock = el('nav', 'm-dock'), info = el('div', 'm-info'), mesure = el('div', 'm-mesure');
  const reponse = Object.assign(el('div', 'm-reponse'), { hidden: true });
  const { boot, noter } = ecranDemarrage();
  info.setAttribute('role', 'status');
  reponse.setAttribute('aria-live', 'polite');
  racine.append(video, encre, scene, dock, reponse, info, mesure, boot, toile);
  document.body.append(racine);
  const s = session = {
    racine, video, toile, scene, encre, reponse, dessine: false, finReponse: 0, stop: new AbortController(), minuteurs: [],
    widgets: new Map(), prises: new Map(), mains: [], filtres: new Map(), pinces: new Map(), vues: new Map(),
    survol: new Map(), dessin: 0, suivi: null, actif: Date.now(), z: 10,
  };
  const o = { signal: s.stop.signal };

  // ── Fenêtres ──────────────────────────────────────────────────────────────
  const borner = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));
  const placer = (w) => { w.boite.style.transform = `translate(${w.x}px, ${w.y}px) scale(${w.k})`; };
  function ranger(w) {
    const l = w.boite.offsetWidth || 300, h = w.boite.offsetHeight || 180;
    w.bouge = false;
    w.k = borner(Math.min(innerWidth / 1600, innerHeight / 900), 0.7, 1.15);
    w.x = borner(w.depart.x * innerWidth, (l * w.k) / 2 + 8, innerWidth - (l * w.k) / 2 - 8) - l / 2;
    w.y = borner(w.depart.y * innerHeight, (h * w.k) / 2 + 8, innerHeight - (h * w.k) / 2 - 8) - h / 2;
    placer(w);
  }
  const rempli = (w) => { if (!w.bouge && w.visible) ranger(w); };   // le contenu arrive après coup et change la hauteur
  function fenetre(nom, titre, x, y) {
    const boite = el('section', `m-w m-w-${nom}`), tete = el('header'), corps = el('div', 'm-corps');
    boite.dataset.nom = nom;
    const croix = bouton('×', () => montrer(nom, false), `Fermer ${titre}`);
    croix.className = 'm-croix';
    croix.dataset.maintien = '1';
    tete.append(el('h3', '', titre), croix);
    boite.append(tete, corps);
    boite.hidden = true;
    scene.append(boite);
    const w = { nom, boite, corps, depart: { x, y }, x: 0, y: 0, k: 1, visible: false };
    s.widgets.set(nom, w);
    return w;
  }
  function montrer(nom, oui) {
    const w = s.widgets.get(nom);
    w.visible = oui;
    w.boite.classList.remove('jete', 'pris');
    w.boite.hidden = !oui;
    if (oui) { ranger(w); w.boite.style.zIndex = ++s.z; w.charger?.(); }
    dock.querySelector(`[data-panneau="${nom}"]`)?.setAttribute('aria-pressed', String(oui));
  }

  const heure = fenetre('heure', 'Heure', 0.16, 0.18);
  const tic = fenetreHeure(heure.corps);
  const systeme = fenetre('systeme', 'Système', 0.82, 0.2);
  s.mesurePC = fenetreSysteme(systeme.corps);
  const meteo = fenetre('meteo', 'Météo', 0.45, 0.17);
  meteo.charger = async () => { await chargerMeteo(meteo.corps); rempli(meteo); };
  const devoirs = fenetre('devoirs', 'Devoirs et contrôles', 0.15, 0.4);
  devoirs.charger = async () => { await chargerDevoirs(devoirs.corps); rempli(devoirs); };
  const musique = fenetre('musique', 'Musique', 0.8, 0.4);
  const lumieres = fenetre('lumieres', 'Lumières', 0.66, 0.2);
  const relire = maison(musique.corps, lumieres.corps, (m) => { info.textContent = m; }, () => session === s);
  musique.charger = lumieres.charger = async () => { await relire(); rempli(musique); rempli(lumieres); };
  const holo = fenetre('holo', 'Hologramme', 0.5, 0.34);
  const rotation = { x: -0.35, y: 0 };
  const tourner = fenetreHolo(holo.corps, rotation, () => [...s.prises.values()].some((p) => p.mode === 'tourner'));
  tic(); s.minuteurs.push(setInterval(tic, 1000), setInterval(() => { if (musique.visible || lumieres.visible) relire(); }, 8000));

  // ── Barre ronde ───────────────────────────────────────────────────────────
  function rond(nom, libelle, action) {
    const b = bouton('', action, libelle);
    b.className = 'm-rond';
    b.dataset.maintien = '1';
    b.innerHTML = `<span>${ICONES[nom]}</span>`;
    b.append(el('small', '', libelle));
    dock.append(b);
    return b;
  }
  for (const [nom, libelle] of [['heure', 'Heure'], ['systeme', 'Système'], ['meteo', 'Météo'], ['devoirs', 'Devoirs'],
    ['musique', 'Musique'], ['lumieres', 'Lumières'], ['holo', 'Globe']]) {
    const b = rond(nom, libelle, () => montrer(nom, !s.widgets.get(nom).visible));
    b.dataset.panneau = nom;
    b.setAttribute('aria-pressed', 'false');
  }
  const dessin = rond('dessin', 'Dessin', () => {
    s.dessine = !s.dessine;
    dessin.setAttribute('aria-pressed', String(s.dessine));
    if (!s.dessine) encre.getContext('2d').clearRect(0, 0, encre.width, encre.height);
    info.textContent = s.dessine ? 'Pince dans le vide et trace. Retouche « Dessin » pour effacer.' : '';
  });
  dessin.setAttribute('aria-pressed', 'false');
  rond('parler', 'Parler', () => { info.textContent = 'Je t’écoute…'; parler?.(); });
  rond('fermer', 'Fermer', fermerMains).classList.add('m-rouge');

  const trait = (a, b, id) => {
    const g = encre.getContext('2d');
    g.strokeStyle = g.shadowColor = id === 1 ? '#ffb020' : '#46d7ff';
    g.lineWidth = 7; g.lineCap = 'round'; g.shadowBlur = 18;
    g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke();
  };
  const tailleEncre = () => { if (encre.width !== innerWidth || encre.height !== innerHeight) { encre.width = innerWidth; encre.height = innerHeight; } };
  tailleEncre();
  addEventListener('resize', () => { tailleEncre(); s.widgets.forEach((w) => { if (w.visible) ranger(w); }); }, o);
  addEventListener('keydown', (ev) => { if (ev.key === 'Escape') fermerMains(); }, o);
  addEventListener('pointerdown', () => { s.actif = Date.now(); }, o);

  // Le bouton sous le doigt, ou tout proche (aimant).
  function viser(x, y) {
    const direct = document.elementFromPoint(x, y)?.closest('.mains button');
    if (direct) return direct;
    let choix = null, min = AIMANT;
    for (const b of racine.querySelectorAll('button')) {
      const r = b.getBoundingClientRect();
      if (!r.width) continue;
      const d = Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
      if (d < min) { min = d; choix = b; }
    }
    return choix;
  }

  // ── Prises : la même logique pour une main pincée et pour la souris ──────
  function saisir(id, x, y, t, parSouris = false) {
    const cible = document.elementFromPoint(x, y);
    const touche = parSouris ? cible?.closest('.mains button') : viser(x, y);
    if (parSouris && touche) return;                       // la souris clique toute seule
    const boite = (touche || cible)?.closest('.m-w');
    const w = boite ? s.widgets.get(boite.dataset.nom) : null;
    if (!touche && !w) {
      if (s.dessine && !cible?.closest('.m-dock')) s.prises.set(id, { mode: 'trait', ici: { x, y }, depart: { x, y, t }, trace: [] });
      return;
    }
    const prise = { w, bouton: touche, depart: { x, y, t }, ici: { x, y }, base: w && { x: w.x, y: w.y }, trace: [{ x, y, t }] };
    prise.mode = touche ? 'bouton' : (cible.closest('.m-globe') ? 'tourner' : 'deplacer');
    const autre = w && [...s.prises.values()].find((p) => p.w === w && p.mode !== 'bouton');
    if (!touche && autre) {
      const echelle = { distance: Math.hypot(x - autre.ici.x, y - autre.ici.y), base: w.k };
      prise.mode = autre.mode = 'echelle';
      prise.echelle = autre.echelle = echelle;
    }
    if (w) { w.boite.style.zIndex = ++s.z; w.boite.classList.add('pris'); }
    s.prises.set(id, prise);
  }
  function deplacer(id, x, y, t) {
    const p = s.prises.get(id);
    if (!p) return;
    const avant = p.ici;
    p.ici = { x, y };
    if (p.mode === 'trait') { trait(avant, p.ici, id); return; }
    p.trace.push({ x, y, t });
    if (p.trace.length > 20) p.trace.shift();
    if (p.mode === 'bouton' && p.w && Math.hypot(x - p.depart.x, y - p.depart.y) > CLIC.distance * 1.6) p.mode = 'deplacer';
    if (p.mode === 'deplacer') {
      p.w.bouge = true;
      p.w.x = p.base.x + x - p.depart.x; p.w.y = p.base.y + y - p.depart.y; placer(p.w);
    } else if (p.mode === 'tourner') {
      rotation.y += (x - avant.x) * 0.012; rotation.x += (y - avant.y) * 0.012;
    } else if (p.mode === 'echelle') {
      const autre = [...s.prises.values()].find((q) => q !== p && q.w === p.w && q.mode === 'echelle');
      if (autre) {
        p.w.bouge = true;
        p.w.k = Math.min(echelleDeuxMains(p.echelle.base, p.echelle.distance, Math.hypot(x - autre.ici.x, y - autre.ici.y)),
          (innerHeight - 20) / (p.w.boite.offsetHeight || 180));   // jamais plus haut que l'écran
        const l = p.w.boite.offsetWidth, h = p.w.boite.offsetHeight, k = p.w.k;   // l'agrandie reste dans l'écran
        p.w.x = borner(p.w.x, (l * k - l) / 2, innerWidth - (l * k + l) / 2);
        p.w.y = borner(p.w.y, (h * k - h) / 2, innerHeight - (h * k + h) / 2);
        placer(p.w);
      }
    }
  }
  function lacher(id, t, perdu = false) {
    const p = s.prises.get(id);
    if (!p) return;
    s.prises.delete(id);
    if (p.mode === 'echelle') {   // l'autre main reprend le déplacement là où elle est
      for (const q of s.prises.values()) {
        if (q.w === p.w && q.mode === 'echelle') { q.mode = 'deplacer'; q.base = { x: q.w.x, y: q.w.y }; q.depart = { ...q.ici, t }; q.trace = []; }
      }
    }
    if (p.w && ![...s.prises.values()].some((q) => q.w === p.w)) p.w.boite.classList.remove('pris');
    if (perdu) return;
    if (p.mode === 'bouton' && estClic(p.depart, { ...p.ici, t })) p.bouton.click();
    else if (p.mode === 'deplacer' && vitesse(p.trace) > LANCER) {
      p.w.boite.classList.add('jete');
      const a = p.trace[0];
      p.w.x += (p.ici.x - a.x) * 6; p.w.y += (p.ici.y - a.y) * 6; placer(p.w);
      setTimeout(() => { if (session === s && p.w.boite.classList.contains('jete')) montrer(p.w.nom, false); }, 320);
    }
  }
  racine.addEventListener('pointerdown', (ev) => saisir('souris', ev.clientX, ev.clientY, ev.timeStamp, true), o);
  addEventListener('pointermove', (ev) => deplacer('souris', ev.clientX, ev.clientY, ev.timeStamp), o);
  addEventListener('pointerup', (ev) => lacher('souris', ev.timeStamp), o);

  // Rester sur un bouton rond ou une croix, main ouverte : un anneau se remplit puis le bouton s'active.
  function maintenir(main, cible, t) {
    const etat = s.survol.get(main.id);
    if (!cible?.dataset.maintien || main.pince) { s.survol.delete(main.id); main.part = 0; return; }
    if (etat?.cible !== cible) { s.survol.set(main.id, { cible, debut: t, fait: false }); main.part = 0; return; }
    main.part = etat.fait ? 0 : Math.min(1, (t - etat.debut) / MAINTIEN);
    if (main.part >= 1) { etat.fait = true; main.part = 0; cible.click(); }
  }

  // ── Une image de la caméra ──────────────────────────────────────────────
  function cadrage() {
    const vw = video.videoWidth || 1280, vh = video.videoHeight || 720;
    const k = Math.max(innerWidth / vw, innerHeight / vh) * GAIN;
    return { l: vw * k, h: vh * k, x: (innerWidth - vw * k) / 2, y: (innerHeight - vh * k) / 2 };
  }
  function image(listes, mondes = [], t = performance.now()) {
    if (session !== s) return;
    const c = cadrage();
    Object.assign(video.style, { width: `${c.l}px`, height: `${c.h}px`, left: `${c.x}px`, top: `${c.y}px` });
    const centres = listes.map((m, i) => {
      const points = m.map((p) => ({ x: innerWidth - (c.x + p.x * c.l), y: c.y + p.y * c.h }));
      return { x: (points[4].x + points[8].x) / 2, y: (points[4].y + points[8].y) / 2, points, monde: mondes[i] };
    });
    s.mains = suivreMains(centres, s.vues);
    if (s.mains.length) s.actif = Date.now();
    const presentes = new Set();
    racine.querySelectorAll('.vise').forEach((b) => b.classList.remove('vise'));
    for (const main of s.mains) {
      presentes.add(main.id);
      s.vues.set(main.id, { x: main.x, y: main.y, t });
      if (!s.filtres.has(main.id)) s.filtres.set(main.id, [creerFiltre(), creerFiltre()]);
      const [fx, fy] = s.filtres.get(main.id);
      main.cx = fx(main.x, t); main.cy = fy(main.y, t);
      const avant = s.pinces.get(main.id) || false;
      // Distances en mètres quand le moteur les donne : le pincement ne dépend plus de l'angle ni de la distance.
      const pince = estPince(main.monde || main.points, avant);
      s.pinces.set(main.id, pince);
      main.pince = pince;
      if (pince && !avant) saisir(main.id, main.cx, main.cy, t);
      else if (pince) deplacer(main.id, main.cx, main.cy, t);
      else if (avant) lacher(main.id, t);
      if (session !== s) return;
      const cible = viser(main.cx, main.cy);
      cible?.classList.add('vise');
      maintenir(main, cible, t);
      if (session !== s) return;
    }
    for (const [id, v] of s.vues) {       // main sortie de l'image depuis un quart de seconde : on lâche
      if (!presentes.has(id) && t - v.t > 250) { lacher(id, t, true); s.vues.delete(id); s.filtres.delete(id); s.pinces.delete(id); s.survol.delete(id); }
    }
  }

  // ── Dessin : repères des mains et globe ─────────────────────────────────
  function dessiner(t) {
    if (session !== s) return;
    s.dessin = requestAnimationFrame(dessiner);
    if (toile.width !== innerWidth || toile.height !== innerHeight) { toile.width = innerWidth; toile.height = innerHeight; }
    const g = toile.getContext('2d');
    g.clearRect(0, 0, toile.width, toile.height);
    for (const main of s.mains) {
      const couleur = main.pince ? '#ffb020' : '#46d7ff';
      g.shadowBlur = 0; g.strokeStyle = 'rgba(120, 220, 255, 0.3)'; g.lineWidth = 1.5;
      g.beginPath();
      for (const [a, b] of OS) { g.moveTo(main.points[a].x, main.points[a].y); g.lineTo(main.points[b].x, main.points[b].y); }
      g.stroke();
      g.strokeStyle = g.fillStyle = g.shadowColor = couleur; g.shadowBlur = 18;
      g.lineWidth = 3; g.beginPath(); g.arc(main.cx, main.cy, main.pince ? 13 : 19, 0, 7); g.stroke();
      g.beginPath(); g.arc(main.cx, main.cy, main.pince ? 9 : 6, 0, 7); g.fill();
      if (main.part) { g.lineWidth = 5; g.beginPath(); g.arc(main.cx, main.cy, 29, -Math.PI / 2, -Math.PI / 2 + main.part * Math.PI * 2); g.stroke(); }
    }
    if (holo.visible) tourner(t);
  }
  s.dessin = requestAnimationFrame(dessiner);
  if (new URLSearchParams(location.search).has('mains-essai')) window.__mains = { image, dire: direMains, session: s };   // essais sans main

  // ── Caméra et suivi ─────────────────────────────────────────────────────
  const finDemarrage = () => { boot.classList.add('fini'); setTimeout(() => boot.remove(), 700); };
  try {
    noter('Caméra…');
    let flux = null;
    while (!flux) {   // caméra tenue par un autre programme : on le dit, et on reprend dès qu'elle se libère
      try { flux = await ouvrirCamera(); } catch (e) {
        if (session !== s) return;
        if (e.name !== 'NotReadableError') throw e;
        info.textContent = 'Caméra déjà prise par un autre programme (autre onglet, OBS, mode juge…). Ferme-le : je réessaie tout seul.';
        boot.classList.add('fini');
        await new Promise((suite) => setTimeout(suite, 3000));
        if (session !== s) return;
      }
    }
    if (session !== s) { flux.getTracks().forEach((piste) => piste.stop()); return; }
    video.srcObject = flux;
    await video.play();
    noter(`Caméra prête : ${flux.getVideoTracks()[0].label.replace(/\s*\(.*\)/, '')}`);
    noter('Suivi des mains…');
    const suivi = await creerSuivi();
    if (session !== s) { suivi.moteur.close(); return; }
    s.suivi = suivi;
    noter(`Suivi prêt (${suivi.puce === 'GPU' ? 'carte graphique' : 'processeur'})`);
    s.actif = Date.now();
    s.minuteurs.push(setInterval(() => { if (Date.now() - s.actif > OUBLI) fermerMains(); }, 5000));   // caméra oubliée
    info.textContent = 'Pince pour attraper. Reste une seconde sur un bouton rond pour l’ouvrir. Lance une fenêtre pour la fermer.';
    boucleSuivi(video, suivi, () => session === s, image, (m) => {
      mesure.textContent = `${m.parSeconde} images/s · analyse ${m.analyse} ms · main vue ${m.mainVue} % · ${m.puce}`;
    });
    setTimeout(finDemarrage, 900);
  } catch (e) {
    if (session !== s) return;
    finDemarrage();
    info.textContent = `Caméra ou suivi indisponible (${e.message}). La souris marche quand même.`;
  }
}
