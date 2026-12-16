// Animations qui répondent à ce qu'on demande. Rien ne tourne au repos : chaque effet a une fin et se retire.
// Texte venant de l'extérieur : textContent uniquement.

export const simple = (t) => String(t || '').toLowerCase().replace(/’/g, "'").normalize('NFD').replace(/[̀-ͯ]/g, '').trim();

const HEURE = /\bquelle heure (est[- ]il|il est)\b|\bil est quelle heure\b|^(jarvis[ ,]+)?(l')?heure\s*\??$|\b(donne|montre|affiche|dis)(-moi| moi)? l'?heure\b/;
const DATE = /\bquel jour (on est|sommes[- ]nous|est[- ]on)\b|\bon est quel jour\b|\bquelle date\b|\bla date (d'aujourd'hui|du jour)\b/;
const TEMPS = /\bquel temps (fait[- ]il|il fait)\b|^(jarvis[ ,]+)?(la )?meteo\s*\??$|\bil fait combien\b/;

export function calculer(texte) {
  const t = simple(texte);
  if (!/combien (font|fait)|ca fait combien|\bcalcule\b/.test(t)) return null;
  const nombres = t.match(/\d+(?:[.,]\d+)?/g);
  const m = t.match(/(\d+(?:[.,]\d+)?)\s*(fois|x|\*|×|multiplie par|plus|\+|moins|-|divise par|\/)\s*(\d+(?:[.,]\d+)?)/);
  if (!m || nombres.length !== 2) return null;           // plus de deux nombres : JARVIS s'en charge
  const [a, b] = [m[1], m[3]].map((n) => Number(n.replace(',', '.')));
  const op = /fois|x|\*|×|multiplie/.test(m[2]) ? '×' : /plus|\+/.test(m[2]) ? '+' : /moins|-/.test(m[2]) ? '−' : '÷';
  if (op === '÷' && b === 0) return null;
  const brut = op === '×' ? a * b : op === '+' ? a + b : op === '−' ? a - b : a / b;
  return { a, op, b, resultat: Math.round(brut * 100) / 100 };
}

// La scène à ouvrir pour une question simple (null : JARVIS répond sans scène).
export function deviner(texte) {
  const t = simple(texte);
  if (HEURE.test(t)) return 'heure';
  if (DATE.test(t)) return 'date';
  if (TEMPS.test(t) && !/demain|semaine|week/.test(t)) return 'meteo';   // la scène ne montre qu'aujourd'hui
  return calculer(t) ? 'calcul' : null;
}

console.assert(deviner('Jarvis, quelle heure est-il ?') === 'heure' && deviner('il est quelle heure') === 'heure' && deviner('quel jour on est ?') === 'date', 'heure et date');
console.assert(["à quelle heure j'ai maths", 'dans une heure', "mets un minuteur d'une heure", 'réveille-moi à 7 heures', 'quel temps il fera demain', '2 fois par semaine'].every((p) => deviner(p) === null), 'pas de scène à tort');
console.assert(calculer('combien font 12 fois 7 ?')?.resultat === 84 && calculer('combien font 10 divisé par 0') === null, 'calcul');

/* ---------- scènes (el et roule viennent d'orbe.js) ---------- */
export function scenesEffets({ el, roule }) {
  const chiffre = () => el('div', 'col', ...Array.from({ length: 10 }, (_, n) => el('span', '', String(n))));
  return {
    async heure() {
      const cols = [0, 1, 2, 3].map(chiffre);
      const secondes = el('span', 'unite', '');
      const rail = el('i', '');
      const bloc = el('div', 'halo', el('div', 'gros horloge', cols[0], cols[1], el('span', 'deux', ':'), cols[2], cols[3], secondes));
      let monte = false; let tic = null; let tours = 0;
      const peindre = () => {
        monte ||= bloc.isConnected;
        if (!bloc.isConnected && (monte || ++tours > 3)) { clearInterval(tic); return; }   // retirée, ou jamais affichée
        const d = new Date(); const hm = d.toTimeString().slice(0, 5).replace(':', '');
        cols.forEach((c, i) => { c.style.transitionDelay = `${i * 0.12}s`; c.style.translate = `0 ${-1.15 * hm[i]}em`; });
        secondes.textContent = String(d.getSeconds()).padStart(2, '0');
        rail.style.width = `${(d.getSeconds() / 59) * 100}%`;
      };
      tic = setInterval(peindre, 1000);
      const d = new Date();
      return { vue: 'haut', ile: 'Heure', dit: `Il est ${d.getHours()} h ${String(d.getMinutes()).padStart(2, '0')}.`,
        contenu: [el('div', 'etape', d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })), bloc, el('div', 'rail fin-rail', rail)] };
    },

    async date() {
      const d = new Date();
      const mois = d.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' });
      const jourAn = Math.floor((d - new Date(d.getFullYear(), 0, 0)) / 864e5);
      const rail = el('i', '');
      setTimeout(() => { rail.style.width = `${Math.round((jourAn / 365) * 100)}%`; }, 900);
      return { vue: 'haut', ile: 'Date', dit: `On est le ${d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })}.`,
        contenu: [el('div', 'etape', d.toLocaleDateString('fr-FR', { weekday: 'long' })), roule(d.getDate(), mois), el('div', 'rail fin-rail', rail), el('div', 'artiste', `${jourAn}e jour de l’année`)] };
    },

    async calcul(texte) {
      const c = calculer(texte);
      const fr = (n) => String(n).replace('.', ',');
      if (!c) return { vue: 'haut', ile: 'Calcul', dit: 'Je n’ai pas compris ce calcul.', contenu: [] };
      const entier = Number.isInteger(c.resultat);
      return { vue: 'haut', ile: 'Calcul', dit: `Ça fait ${fr(c.resultat)}.`,
        contenu: [el('div', 'morceau', `${fr(c.a)} ${c.op} ${fr(c.b)}`), entier ? roule(c.resultat, '') : el('div', 'halo', el('div', 'morceau', fr(c.resultat)))] };
    },
  };
}

/* ---------- le ciel de la météo ---------- */
export function ciel(description) {
  const t = simple(description);
  const genre = /neige/.test(t) ? 'neige' : /pluie|averse|bruine|orage/.test(t) ? 'pluie' : /degage|clair|soleil/.test(t) ? 'soleil' : 'nuage';
  const boite = document.createElement('div');
  boite.className = `ciel ${genre}`;
  for (let i = 0; i < (genre === 'soleil' ? 12 : genre === 'nuage' ? 7 : 46); i += 1) {
    const p = document.createElement('i');
    p.style.setProperty('--i', i);
    p.style.setProperty('--h', Math.random().toFixed(3));
    boite.append(p);
  }
  return boite;
}

/* ---------- effets : une réaction à chaque demande ---------- */
const COULEURS = { rouge: '#ff2d3f', bleu: '#2d8bff', vert: '#2dff8a', jaune: '#ffd62d', rose: '#ff5ac8', violet: '#9b2cff', orange: '#ff8a1f', blanc: '#ffffff', cyan: '#2de8ff' };

function jeter(classe, contenu = '', styles = {}) {
  let fx = document.getElementById('fx');
  if (!fx) { fx = document.createElement('div'); fx.id = 'fx'; fx.setAttribute('aria-hidden', 'true'); document.body.append(fx); }
  const n = document.createElement('i');
  n.className = classe;
  n.textContent = contenu;
  for (const [k, v] of Object.entries(styles)) n.style.setProperty(k, v);
  n.addEventListener('animationend', () => n.remove());
  fx.append(n);
}
const pluie = (combien, classe, dessin, teintes) => {
  for (let i = 0; i < combien; i += 1) {
    jeter(classe, dessin(i), { '--x': `${Math.random() * 100}vw`, '--d': `${Math.random() * 0.7}s`, '--c': teintes[i % teintes.length], '--t': `${(Math.random() - 0.5) * 30}vw` });
  }
};
const onde = (c) => [0, 1, 2].forEach((i) => jeter('onde', '', { '--c': c, '--d': `${i * 0.16}s` }));
const voile = (c) => jeter('voile', '', { '--c': c });
const bulle = (texte, part) => jeter(part === undefined ? 'bulle' : 'bulle jauge-v', texte, part === undefined ? {} : { '--p': `${part}%` });

// Mot entendu -> ce qui s'envole depuis le bas. La première ligne qui correspond gagne.
const ENVOLS = [
  [/je t'aime|\bcoeur/, ['❤', '💜', '🧡']],
  [/\b(blague|rigole|drole|mdr)\b/, ['😂', '🤣']],
  [/\bnoel\b/, ['❄', '🎄', '🎁']],
  [/anniversaire/, ['🎂', '🎈', '🎉']],
  [/devoirs|controle|\becole\b|revis|pronote/, ['📚', '✏️', '📐']],
  [/\be?-?mails?\b|courrier|message/, ['✉️', '📨']],
  [/maison|chauffage|volet|portail|garage/, ['🏠', '🔑']],
  [/geometry|\bjeux?\b|\bjouer\b/, ['🎮', '⭐']],
];

export function reagir(texte) {
  const t = simple(texte);
  if (!t) return;
  const couleur = Object.keys(COULEURS).find((c) => new RegExp(`\\b${c}\\b`).test(t));
  const rgb = /\brgb\b|couleur|lumiere|\bled/.test(t) && couleur;
  onde(rgb ? COULEURS[couleur] : '#ff2d78');
  const envol = !rgb && ENVOLS.find(([motif]) => motif.test(t));
  if (envol) pluie(22, 'monte', (i) => envol[1][i % envol[1].length], ['#ff2d78']);
  else if (/bonne nuit|dors bien|\bdodo\b/.test(t)) { jeter('nuit'); pluie(40, 'etoile', () => '✦', ['#ffffff', '#ffd62d', '#9b2cff']); }
  else if (/\b(cherche|recherche|google|youtube|trouve)\b/.test(t)) jeter('radar');
  else if (/\b(ouvre|lance|demarre)\b/.test(t)) jeter('fusee', '🚀');
  else if (/\bphoto\b|capture/.test(t)) voile('#ffffff');
  else if (rgb) voile(COULEURS[couleur]);
  else if (/^(jarvis[ ,]+)?(salut|bonjour|coucou|bonsoir|yo|hello)\b/.test(t)) pluie(26, 'monte', () => '●', ['#9b2cff', '#ff2d78', '#ff8a1f']);
  else if (/\b(bravo|merci|genial|trop bien|bien joue|je t'aime)\b/.test(t)) pluie(70, 'confetti', () => '', ['#9b2cff', '#ff2d78', '#ff8a1f', '#2de8ff', '#ffd62d']);
  else if (/\bvolume\b/.test(t) && /\d+/.test(t)) { const v = Math.min(100, Number(t.match(/\d+/)[0])); bulle(`volume ${v} %`, v); }
  else if (/musique|chanson|morceau|\bjoue\b|playlist|\bson\b/.test(t)) pluie(24, 'monte', (i) => (i % 2 ? '♪' : '♫'), ['#9b2cff', '#ff2d78', '#ff8a1f']);
  else if (/\b(allume|allumer)\b/.test(t)) voile('#ffd27a');
  else if (/\b(eteins|eteindre)\b/.test(t)) jeter('nuit');
  else if (/ajoute .+ (aux courses|a la liste)/.test(t)) bulle(`+ ${t.match(/ajoute (.+?) (aux courses|a la liste)/)[1]}`);
}
