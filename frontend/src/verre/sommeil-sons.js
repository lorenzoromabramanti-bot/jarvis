// ── Sommeil de l'orbe et petits sons ─────────────────────────────────────────
//
// Idée venue de Capri (un compagnon de bureau), réécrite ici : rien n'est copié.
// Deux morceaux sans DOM, pour les tester avec `node test-sommeil-sons.mjs` sans attendre dix minutes :
//   - creerSommeil : au repos depuis un moment, l'orbe s'endort ; la moindre activité la réveille ;
//   - sonPourTransition / peutJouer / notesPour / creerSons : trois petits sons (écoute, compris, erreur)
//     synthétisés avec WebAudio (aucun fichier audio), volume bas, un seul toutes les 2 s par son.
// Le branchement (clavier, flux SSE, boutons) est dans verre.js.

export const DELAI_SOMMEIL_MIN = 10;     // minutes ; réglage « verre-sommeil-min », 0 = jamais
export const INTERVALLE_SON_MS = 2000;
export const VOLUME_DEFAUT = 0.12;       // crête de chaque note (0 à 1) : bas exprès

const nombre = (texte) => (
  texte !== null && texte !== undefined && String(texte).trim() !== '' && Number.isFinite(Number(texte)) && Number(texte) >= 0
    ? Number(texte) : null
);

// Délai avant sommeil, en millisecondes : ?sommeil=<secondes> (essais) > réglage enregistré (minutes) > 10 minutes.
export function delaiSommeilMs(recherche = '', enregistre = null) {
  const secondes = nombre(new URLSearchParams(recherche).get('sommeil'));
  if (secondes !== null) return Math.round(secondes * 1000);
  const minutes = nombre(enregistre);
  return Math.round((minutes !== null ? minutes : DELAI_SOMMEIL_MIN) * 60000);
}

// L'orbe dort quand JARVIS est au repos (« idle ») depuis `delaiMs` sans activité.
// Activité = touche, clic, message, ou JARVIS qui réfléchit / parle / se déconnecte (tout sauf « idle »).
// Un « idle » du flux ne réveille pas : le micro de JARVIS repasse par là sans cesse.
// `surChangement(true)` quand elle s'endort, `surChangement(false)` quand elle se réveille.
export function creerSommeil({ delaiMs, maintenant = Date.now, planifier = setTimeout, annuler = clearTimeout, surChangement = () => {} }) {
  let derniere = maintenant();
  let etatHud = 'idle';
  let endormi = false;
  let minuteur = null;

  function armer(ms) {
    if (minuteur !== null) annuler(minuteur);
    minuteur = delaiMs > 0 ? planifier(verifier, ms) : null;
  }
  // Un seul minuteur : au réveil il regarde l'heure de la dernière activité et se redonne le temps qui reste.
  function verifier() {
    minuteur = null;
    if (endormi || delaiMs <= 0) return;
    const reste = delaiMs - (maintenant() - derniere);
    if (reste <= 0 && etatHud === 'idle') { endormi = true; surChangement(true); return; }
    armer(reste > 0 ? reste : delaiMs);
  }
  function activite() {
    derniere = maintenant();
    if (endormi) { endormi = false; surChangement(false); armer(delaiMs); }
  }
  function etat(e) {
    const avant = etatHud;
    etatHud = e;
    if (e !== 'idle' || avant !== 'idle') activite();   // revenir à « idle » relance le décompte
  }
  return {
    activite,
    etat,
    endormi: () => endormi,
    etatHud: () => etatHud,
    demarrer() { derniere = maintenant(); armer(delaiMs); },
    arreter() { if (minuteur !== null) annuler(minuteur); minuteur = null; },
  };
}

// Quel son pour ce changement d'état ? null = aucun. « écoute » : le micro s'ouvre ; « compris » : la phrase est partie
// et JARVIS réfléchit. Pas de son pour « hors » : JARVIS qui redémarre ne doit pas faire sonner le HUD en boucle.
export function sonPourTransition(avant, apres) {
  if (avant === apres) return null;
  const ecoute = (e) => e === 'ecoute' || e === 'listening';
  if (ecoute(apres) && !ecoute(avant)) return 'ecoute';
  if (apres === 'thinking' && (avant === 'idle' || avant === 'sommeil' || ecoute(avant))) return 'compris';
  return null;
}

// Muet, ou le même son il y a moins de 2 s : on ne le rejoue pas.
export function peutJouer(son, { muet = false, derniers = {}, maintenant = Date.now(), intervalleMs = INTERVALLE_SON_MS } = {}) {
  if (muet || !son) return false;
  const dernier = derniers[son];
  return !(typeof dernier === 'number' && maintenant - dernier < intervalleMs);
}

// Les notes de chaque son : fréquence (Hz), début et durée (s). Courtes et douces, comme des gouttes.
const NOTES = {
  ecoute: [[880, 0, 0.09]],
  compris: [[659.25, 0, 0.08], [987.77, 0.09, 0.12]],
  erreur: [[311.13, 0, 0.12], [233.08, 0.13, 0.18]],
};
export function notesPour(son) {
  return (NOTES[son] || []).map(([freq, debut, duree]) => ({ freq, debut, duree }));
}

// `creerContexte` et `volume` sont injectables : dans le navigateur, un vrai AudioContext ; dans le test, un faux.
export function creerSons({ creerContexte = () => new AudioContext(), volume = () => VOLUME_DEFAUT } = {}) {
  let ctx = null;
  const contexte = () => { if (!ctx) ctx = creerContexte(); return ctx; };
  return {
    // À appeler au premier geste de l'utilisateur : le navigateur interdit les sons avant.
    reprendre() {
      try { const c = contexte(); if (c.state === 'suspended') c.resume().catch(() => {}); } catch { /* pas d'audio ici */ }
    },
    // true si le son part. Silence (false) tant que le contexte n'est pas « running » : pas de rafale en retard.
    jouer(son) {
      const notes = notesPour(son);
      if (!notes.length) return false;
      try {
        const c = contexte();
        if (c.state !== 'running') { c.resume().catch(() => {}); return false; }
        const crete = Math.min(0.3, Math.max(0.0002, Number(volume()) || 0));
        const t0 = c.currentTime + 0.01;
        for (const n of notes) {
          const osc = c.createOscillator();
          const gain = c.createGain();
          osc.type = 'sine';
          osc.frequency.value = n.freq;
          const d = t0 + n.debut;
          gain.gain.setValueAtTime(0.0001, d);
          gain.gain.exponentialRampToValueAtTime(crete, d + 0.012);
          gain.gain.exponentialRampToValueAtTime(0.0001, d + n.duree);
          osc.connect(gain).connect(c.destination);
          osc.start(d);
          osc.stop(d + n.duree + 0.02);
        }
        return true;
      } catch { return false; }
    },
  };
}
