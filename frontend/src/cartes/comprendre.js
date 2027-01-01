// Ce que la page devine, sans rien afficher : quelle carte pour quelle demande. Testé par _test_cartes.mjs.
export const norm = (s) => String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
const num = (s) => parseFloat(s.replace(',', '.'));

// « 30 % sur 89 € », « 89 € moins 30 % » → [30, 89]. « 30 % de 89 » n'est pas une réduction : JARVIS répond.
export function lirePrix(texte) {
  const s = norm(texte); const p = s.match(/(\d+(?:[.,]\d+)?)\s*%/);
  if (!p || !/reduction|remise|solde|promo|moins|%\s*sur\b|[-−]\s*\d+(?:[.,]\d+)?\s*%/.test(s)) return null;
  const prix = s.replace(p[0], '').match(/\d+(?:[.,]\d+)?/g);
  return prix?.length === 1 && num(p[1]) <= 100 ? [num(p[1]), num(prix[0])] : null;
}

// « éteins le salon » → { allumer: false, quoi: 'le salon' }. Le PC, les LED et les écrans ne sont pas des lampes.
export function lireLampe(texte) {
  const m = norm(texte).trim().match(/^(?:jarvis[ ,]+)?(allume|eteins)\s+(?:moi\s+)?(.+?)[ .!]*$/);
  if (!m || /\b(pc|ordi\w*|ecran|tele\w*|tv|rgb|led|musique|chauffage|clim\w*|alarme|camera|console|four|et|puis)\b/.test(m[2])) return null;
  return { allumer: m[1] === 'allume', quoi: texte.trim().replace(/[ .!]+$/, '').slice(-m[2].length) };
}

// JARVIS attend un « oui » : sa phrase cite toujours « oui » entre guillemets (main2.py).
export const demandeOui = (reponse) => /«\s*oui\s*»/i.test(reponse);
export const estEchec = (reponse) => /pas pu|pas réussi|ne répond pas|n'existe pas|introuvable|erreur/i.test(reponse);
