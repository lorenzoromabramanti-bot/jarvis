// Ce que la page devine, sans rien afficher : quelle carte pour quelle demande. Testé par _test_cartes.mjs.
// Sans accents ni majuscules, et l'apostrophe courbe de l'iPhone redevient droite
export const norm = (s) => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/’/g, "'");
const num = (s) => parseFloat(s.replace(',', '.'));

// « 30 % sur 89 € », « 89 € moins 30 % » → [30, 89]. « 30 % de 89 » n'est pas une réduction : Bramio répond.
export function lirePrix(texte) {
  const s = norm(texte); const p = s.match(/(\d+(?:[.,]\d+)?)\s*%/);
  if (!p || !/reduction|remise|solde|promo|moins|%\s*sur\b|[-−]\s*\d+(?:[.,]\d+)?\s*%/.test(s)) return null;
  const prix = s.replace(p[0], '').match(/\d+(?:[.,]\d+)?/g);
  return prix?.length === 1 && num(p[1]) <= 100 ? [num(p[1]), num(prix[0])] : null;
}

// « éteins le salon » → { allumer: false, quoi: 'le salon' }. Le PC, les LED et les écrans ne sont pas des lampes.
export function lireLampe(texte) {
  const m = norm(texte).trim().match(/^(?:(?:bramio|jarvis)[ ,]+)?(allume|eteins)\s+(?:moi\s+)?(.+?)[ .!]*$/);
  if (!m || /\b(pc|ordi\w*|ecran|tele\w*|tv|rgb|led|musique|chauffage|clim\w*|alarme|camera|console|four|et|puis)\b/.test(m[2])) return null;
  return { allumer: m[1] === 'allume', quoi: texte.trim().replace(/[ .!]+$/, '').slice(-m[2].length) };
}

// « météo de demain », « quel temps fait-il à Tokyo » → { jour: 0|1|2, ville }. Un autre jour : Bramio répond.
export function lireMeteo(texte) {
  const t = norm(texte).replace(/[?!.]/g, ' ').replace(/\s+/g, ' ').trim();
  if (!/\bmeteo\b|\bquel temps (?:il )?(?:fait|fera)\b/.test(t) || /\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|semaine|week|hier|alerte|pourquoi|comment)\b/.test(t)) return null;
  const jour = /\bapres[- ]?demain\b/.test(t) ? 2 : /\bdemain\b/.test(t) ? 1 : 0;
  const reste = t.replace(/\b(?:(?:pour|de|d) )?(?:apres[- ]?)?demain(?: matin| soir| apres[- ]midi)?\b|\baujourd'? ?hui\b|\bce (?:matin|soir)\b|\bmaintenant\b|\bs'?il te plait\b|\bstp\b/g, ' ').replace(/\s+/g, ' ').trim();
  const ville = reste.match(/\b(?:a|au|aux|en|de|pour|sur) ((?!la maison|chez)[a-z][a-z' -]+)$/);
  return { jour, ville: ville ? ville[1].trim() : '' };
}

// Codes météo de l'OMS (open-meteo) → l'objet à dessiner et les mots
export function ciel(code) {
  if (code === 0) return ['soleil', 'ciel dégagé'];
  if (code <= 2) return ['eclaircies', code === 1 ? 'plutôt dégagé' : 'quelques nuages'];
  if (code === 3) return ['nuages', 'couvert'];
  if (code === 45 || code === 48) return ['brume', 'brouillard'];
  if (code >= 95) return ['orage', 'orage'];
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return ['neige', 'neige'];
  if (code >= 80) return ['pluie', 'averses'];
  return ['pluie', code < 60 ? 'bruine' : 'pluie'];
}

export const veutDevoirs = (texte) => { const t = norm(texte);
  return /\b(mes|quels?|les|des|prochains?) (devoirs?|controles?|evaluations?|interros?)\b|\bquoi comme devoirs\b|\bdevoirs? pour demain\b/.test(t) && !/\b(aide|expliqu|corrig|fai[st]-? ?moi|faire mes|revis|ajoute|c'est quoi)/.test(t); };

// Réponse de get_devoirs_notes → à venir et pas fait, du plus proche au plus loin, le contrôle avant le devoir
export function trierDevoirs(r, jour = new Date()) {
  const debut = new Date(jour); debut.setHours(0, 0, 0, 0);
  const date = (x) => { const d = new Date(`${String(x.date || '').slice(0, 10)}T12:00:00`); return Number.isNaN(d.getTime()) || d < debut ? null : d; };
  const controle = (s) => /contr[ôo]le|[ée]valuation|\binterro|\bds\b/i.test(s);
  return [...(r.evaluations || []).map((e) => ({ date: date(e), matiere: e.matiere, texte: e.nom || e.description || 'Évaluation', controle: true })),
    ...(r.devoirs || []).filter((d) => !d.fait).map((d) => ({ date: date(d), matiere: d.matiere, texte: d.titre || d.description || 'Devoir', controle: controle(`${d.titre} ${d.description}`) }))]
    .filter((x) => x.date).sort((a, b) => a.date - b.date || b.controle - a.controle);
}

export const veutVoiture = (texte) => /^(?:(?:bramio|jarvis)[ ,]+)?(?:(?:montre|dessine|affiche|fais)(?:[- ]moi)? )?(?:une|la|ma) (?:belle )?voiture(?: de sport)?(?: en (?:3d|points))?$/.test(norm(texte).replace(/[?!.,]/g, '').trim());

export const veutMusique = (texte) => /^(?:(?:bramio|jarvis)[ ,]+)?(?:(?:montre|affiche)(?:[- ]moi)? )?(?:la |ma )?musique$|\bce qui joue\b|\bqu'?est[- ]ce qui joue\b|\bc'est quoi (?:cette|la) (?:musique|chanson)\b/.test(norm(texte).replace(/[?!.,]/g, '').trim());

// « Maison connectée » n'est pas activé… → le titre de la fonction éteinte (catalogue.refus)
export const fonctionEteinte = (reponse) => /^«\s*(.+?)\s*» n['’]est pas activé/.exec(reponse)?.[1].replace(/\u00a0/g, ' ') || null;

export const veutCarteAnniv = (texte) => /\bcarte\b.*\banniv(ersaire)?\b/.test(norm(texte));

// « 2012-05-03 » → l'âge ce jour-là, et si c'est le jour (un 29 février se fête le 28 les autres années)
export function anniversaire(iso, jour = new Date()) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ''); if (!m) return null;
  const [an, mois, j] = m.slice(1).map(Number); const a = jour.getFullYear();
  const bissextile = new Date(a, 1, 29).getMonth() === 1;
  const ici = (jour.getMonth() + 1) * 100 + jour.getDate(); const fete = mois * 100 + (mois === 2 && j === 29 && !bissextile ? 28 : j);
  return { age: a - an - (ici < fete ? 1 : 0), cestLeJour: ici === fete };
}

// Bramio attend un « oui » : sa phrase cite toujours « oui » entre guillemets (main2.py).
export const demandeOui = (reponse) => /«\s*oui\s*»/i.test(reponse);
export const estEchec = (reponse) => /pas pu|pas réussi|ne répond pas|n'existe pas|introuvable|erreur/i.test(reponse);
