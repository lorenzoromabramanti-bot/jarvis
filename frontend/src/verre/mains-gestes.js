// Gestes du mode mains : calculs purs, sans page ni caméra (testés par test-mains.mjs).

// Filtre « 1 euro » (Casiez et al.) : lisse beaucoup quand la main est calme, peu quand elle va vite.
export function creerFiltre({ coupureMin = 1.4, beta = 0.012, coupureVitesse = 1 } = {}) {
  let x = null, v = 0, t = 0;
  const alpha = (coupure, dt) => 1 / (1 + 1 / (2 * Math.PI * coupure * dt));
  return (valeur, instant) => {
    if (x === null) { x = valeur; t = instant; return x; }
    const dt = Math.max((instant - t) / 1000, 0.001);
    t = instant;
    v += alpha(coupureVitesse, dt) * ((valeur - x) / dt - v);
    x += alpha(coupureMin + beta * Math.abs(v), dt) * (valeur - x);
    return x;
  };
}

const ecart = (m, a, b) => Math.hypot(m[a].x - m[b].x, m[a].y - m[b].y, (m[a].z || 0) - (m[b].z || 0));

// Pincement pouce-index rapporté à la taille de la paume, avec deux seuils (pas de clignotement).
// Accepte des points à l'écran ou en mètres (avec z).
export function estPince(main, avant) {
  return ecart(main, 4, 8) / (ecart(main, 0, 9) || 1) < (avant ? 0.58 : 0.38);
}

// Les mains changent parfois d'ordre d'une image à l'autre : chacune garde le numéro de la position la plus proche.
export function suivreMains(points, anciennes, portee = 320) {
  const libres = new Map(anciennes);
  const resultat = points.map((p) => {
    let choix = null, min = portee;
    for (const [id, a] of libres) {
      const d = Math.hypot(p.x - a.x, p.y - a.y);
      if (d < min) { min = d; choix = id; }
    }
    if (choix !== null) libres.delete(choix);
    return { ...p, id: choix };
  });
  const pris = new Set(resultat.map((p) => p.id));
  for (const p of resultat) {
    if (p.id !== null) continue;
    let id = 0;
    while (pris.has(id)) id += 1;
    p.id = id; pris.add(id);
  }
  return resultat;
}

export const CLIC = { distance: 38, duree: 900 };   // pincer-relâcher sans bouger = clic
export const LANCER = 2.2;                          // pixels par milliseconde : au-delà, le panneau est jeté

export const estClic = (depart, fin) =>
  fin.t - depart.t <= CLIC.duree && Math.hypot(fin.x - depart.x, fin.y - depart.y) <= CLIC.distance;

// Vitesse sur les 120 dernières millisecondes de la trace [{x, y, t}].
export function vitesse(trace) {
  if (trace.length < 2) return 0;
  const fin = trace[trace.length - 1];
  const debut = trace.find((p) => fin.t - p.t <= 120) || fin;
  const dt = fin.t - debut.t;
  return dt > 0 ? Math.hypot(fin.x - debut.x, fin.y - debut.y) / dt : 0;
}

export const echelleDeuxMains = (base, distanceDepart, distance) =>
  Math.min(2.4, Math.max(0.6, base * (distance / Math.max(distanceDepart, 40))));
