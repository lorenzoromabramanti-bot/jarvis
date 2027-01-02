// Objets en milliers de points fins (sphère, Lune, bougie, ampoule, étiquette, point d'interrogation) et onde de
// réflexion, pour cartes.js. WebGL natif, aucune librairie. Même moteur que maquettes/jarvis-opencode.html.
export const calm = matchMedia('(prefers-reduced-motion:reduce)');
const DPR = Math.min(devicePixelRatio || 1, 2.5);
const { PI, random: rnd, sin, cos, sqrt, max, min, abs, hypot } = Math;
export const FONT = '"Archivo","Helvetica Neue",Arial,sans-serif';

/* ---------- Nuages de points ----------
   Un point = position, normale, couleur, hasard + genre.
   Genres : 0 surface éclairée (0.4 : sans poussière), 1 flamme, 2 volume (sphère), 3 mat, 4 verre qui s'allume, 5 filament, 6 ce qui tombe */
function cloud(fill) {
  const d = [];
  fill((p, n, c, kind, a = rnd(), h = rnd()) => d.push(...p, ...n, ...c, h, a, rnd(), kind));
  return {data: new Float32Array(d), count: d.length / 13};
}
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
const step = (a, b, x) => { x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
const onBall = () => { const y = rnd() * 2 - 1, a = rnd() * 2 * PI, r = sqrt(1 - y * y); return [r * cos(a), y, r * sin(a)]; };

// Surface de révolution : rayon r(y), couleur col(y, angle)
function lathe(add, r, y0, y1, n, col, kind) {
  for (let i = 0; i < n; i++) {
    const y = y0 + rnd() * (y1 - y0), a = rnd() * 2 * PI, R = r(y, a), s = (r(y + .01, a) - r(y - .01, a)) / .02, l = hypot(1, s);
    add([R * cos(a), y, R * sin(a)], [cos(a) / l, -s / l, sin(a) / l], col(y, a), kind);
  }
}
// Dessin 2D échantillonné en points ; put(x, y, rouge) avec y vers le haut, unité = demi-hauteur
function stencil(w, h, draw, n, put) {
  const cv = Object.assign(document.createElement('canvas'), {width: w, height: h}), g = cv.getContext('2d', {willReadFrequently: true});
  draw(g);
  const px = g.getImageData(0, 0, w, h).data, on = (x, y) => x >= 0 && y >= 0 && x < w && y < h && px[((y | 0) * w + (x | 0)) * 4 + 3] > 127;
  for (let i = 0, guard = 0; i < n && guard < n * 40; guard++) {
    const x = rnd() * w, y = rnd() * h;
    if (!on(x, y)) continue;
    i++;
    put((x - w / 2) / (h / 2), (h / 2 - y) / (h / 2), px[((y | 0) * w + (x | 0)) * 4], on, x, y);
  }
}

const shapes = {
  orb: (c = [1, 1, 1], n = 4200) => cloud(add => {
    for (let i = 0; i < n; i++) {
      const r = i < n * .62 ? .92 * rnd() ** .62 : .8 + .42 * rnd() ** 1.8, p = onBall();   // cœur dense, bord qui s'effiloche
      add(p.map(v => v * r), p, c, 2, r < .9 ? .45 + .55 * rnd() : .35 * rnd() * (1.3 - r) + .05);
    }
  }),
  moon: () => cloud(add => {
    const craters = Array.from({length: 90}, () => [onBall(), .035 + .2 * rnd() ** 3.2]);
    const seas = [[-.45, .45, .75, .42], [.1, .5, .85, .3], [.42, .3, .85, .3], [-.6, .02, .8, .4], [.62, .02, .75, .24], [-.15, -.3, .9, .22]];
    for (let i = 0; i < 140000; i++) {
      const p = onBall(); let n = [...p], g = .7 + .1 * rnd();
      for (const [x, y, z, r] of seas) {
        const l = hypot(x, y, z), d = sqrt((p[0] - x / l) ** 2 + (p[1] - y / l) ** 2 + (p[2] - z / l) ** 2) + .05 * sin(p[0] * 17 + p[1] * 11);
        g -= .27 * (1 - step(r * .6, r, d));
      }
      for (const [c, r] of craters) {
        const v0 = p[0] - c[0], v1 = p[1] - c[1], v2 = p[2] - c[2], d = sqrt(v0 * v0 + v1 * v1 + v2 * v2) / r;
        if (d > 1.25) continue;
        const v = [v0, v1, v2];
        const k = d < 1 ? -d * 1.1 : (1.25 - d) * 2.4;   // cuvette, puis rebord
        n = n.map((x, j) => x + v[j] / r * k);
        g += d < .8 ? -.06 : .09;
      }
      const l = hypot(...n);
      g = max(.26, g);
      add(p.map(x => x * .96), n.map(x => x / l), [g, g, g * 1.02], 0);
    }
  }),
  candle: () => cloud(add => {
    const top = .2, gold = [.93, .68, .24], pale = [1, .88, .55];
    const drips = Array.from({length: 9}, (_, i) => [i / 9 * 2 * PI + rnd() * .4, .12 + rnd() * .5]);
    const bump = (y, a) => { let b = 0; for (const [d, l] of drips) { const u = abs(((a - d + 3 * PI) % (2 * PI)) - PI); if (y > top - l) b = max(b, .04 * (1 - step(.06, .17, u))); } return b; };
    lathe(add, (y, a) => .36 + bump(y, a) + .012 * sin(a * 3 + y * 5), -1, top, 46000, y => mix(mix(gold, [.72, .46, .15], step(.1, -1, y)), pale, step(-.35, top, y)), 0);
    for (let i = 0; i < 6000; i++) { const a = rnd() * 2 * PI, r = .37 * sqrt(rnd()); add([r * cos(a), top - .05 * (1 - (r / .37) ** 2), r * sin(a)], [0, .8, .6], mix([1, .95, .72], pale, r / .37), 3); }
    for (let i = 0; i < 260; i++) add([.02 * rnd() - .01, top - .04 + .16 * rnd(), 0], [0, 0, 1], [.28, .16, .08], 3);
    for (let i = 0; i < 9000; i++) {
      const h = rnd(), w = .155 * sin(PI * h ** .62) ** .85 * (1 - .25 * h), u = sqrt(rnd()), a = rnd() * 2 * PI;
      const core = u * .75 + h * .3;
      add([w * u * cos(a), top + .07 + h * .66, w * u * sin(a)], [0, 0, 1], core < .5 ? mix([1, 1, .9], [1, .9, .45], core * 2) : mix([1, .9, .45], [1, .5, .1], min(1, core * 2 - 1)), 1, h);
    }
  }),
  bulb: () => cloud(add => {
    const glass = y => y > -.08 ? sqrt(max(0, .4 - (y - .3) ** 2)) : .26 + .245 * step(-.5, -.05, y), warm = [1, .7, .1];
    lathe(add, glass, -.46, .932, 34000, y => mix(warm, [1, .84, .36], step(-.1, .7, y)), 4);
    lathe(add, y => .25 + .022 * sin(y * 52), -.84, -.47, 13000, () => [.55, .53, .52], 0);
    lathe(add, y => .25 * sqrt(max(0, 1 - ((y + .84) / .14) ** 2)), -.975, -.84, 3000, () => [.3, .29, .29], 0);
    for (let i = 0; i < 1300; i++) { const u = rnd(); add([-.2 + .4 * u, .3 + .07 * sin(u * 26), .05 * cos(u * 26)], [0, 0, 1], [.95, .38, .02], 5); }
    for (const s of [-1, 1]) for (let i = 0; i < 420; i++) { const u = rnd(); add([s * (.07 + .13 * u), -.46 + .76 * u, 0], [0, 0, 1], [.5, .42, .36], 3); }
  }),
  // Gâteau à deux étages, une bougie par an : 14 au plus en haut, la suite sur le rebord
  cake: age => cloud(add => {
    const pink = [1, .6, .72], cream = [1, .95, .87], TAU = 2 * PI, teinte = [[.55, .8, 1], [1, .82, .4], [.72, .95, .7], [.86, .72, 1]];
    lathe(add, () => .93, -.95, -.9, 3000, () => [.9, .88, .95], 0);
    const etage = (r, y0, y1, n, creme, rose) => {
      const coule = a => y1 - .07 - .05 * (1 + sin(a * 9)) * (.7 + .3 * sin(a * 4 + 1));
      lathe(add, (y, a) => r + (y > coule(a) ? .018 : 0), y0, y1, n, (y, a) => y > coule(a) ? creme : mix(rose, [.8, .36, .5], step(y1, y0, y) * .5), 0);
      for (let i = 0; i < n * .55; i++) { const a = rnd() * TAU, R = r * sqrt(rnd()); add([R * cos(a), y1, R * sin(a)], [0, .85, .5], mix(creme, [.93, .84, .78], .5 * rnd()), 3); }
      for (let i = 0; i < 34; i++) {                                     // petites billes de sucre
        const a = rnd() * TAU, y = y0 + .05 + rnd() * (y1 - y0 - .25), c = teinte[i % 4];
        for (let k = 0; k < 34; k++) { const u = onBall(); add([r * cos(a) + u[0] * .02, y + u[1] * .02, r * sin(a) + u[2] * .02], [cos(a), 0, sin(a)], c, 0); }
      }
    };
    etage(.8, -.9, -.4, 26000, cream, pink);
    etage(.53, -.4, .06, 17000, cream, mix(pink, [1, .78, .55], .35));
    const n = min(40, max(1, age)), haut = min(14, n);
    for (let b = 0; b < n; b++) {
      const enHaut = b < haut, a = (enHaut ? b / haut : (b - haut) / (n - haut)) * TAU + .2, R = n === 1 ? 0 : enHaut ? .41 : .67;
      const x = R * cos(a), z = R * sin(a), y0 = enHaut ? .06 : -.4, c = teinte[b % 4], ici = (p, ...q) => add([p[0] + x, p[1], p[2] + z], ...q);
      lathe(ici, () => .026, y0, y0 + .3, 620, (y, t) => sin(y * 60 + t * 2) > .3 ? [1, 1, 1] : c, 0);
      for (let i = 0; i < 260; i++) {
        const h = rnd(), w = .05 * sin(PI * h ** .62) ** .85, u = sqrt(rnd()), t = rnd() * TAU;
        ici([w * u * cos(t), y0 + .32 + h * .2, w * u * sin(t)], [0, 0, 1], u * .7 + h * .4 < .55 ? [1, .97, .7] : [1, .66, .2], 1, h * .5);
      }
    }
  }),
  // Ciel : 'soleil', 'eclaircies', 'nuages', 'pluie', 'neige', 'orage', 'brume'
  sky: type => cloud(add => {
    const boules = [[-.52, -.06, 0, .3], [-.2, .14, .05, .4], [.22, .22, 0, .46], [.58, 0, 0, .33], [.05, -.1, .22, .36], [.3, -.1, .2, .32], [-.3, -.12, .15, .3]];
    // Rien ne cache rien dans ce rendu : ce qui passe derrière le nuage de devant n'est simplement pas dessiné
    const derriere = (X, Y, e) => (x, y) => (y - Y) / e > -.34 && boules.some(b => hypot((x - X) / e - b[0], (y - Y) / e - b[1]) < b[3] * .97);
    const soleil = (x, y, R, n, devant) => {
      const poser = (p, ...q) => { if (!devant?.(p[0], p[1])) add(p, ...q); };
      for (let i = 0; i < n; i++) { const p = onBall(); poser([x + p[0] * R, y + p[1] * R, p[2] * R], p, mix([1, .62, .1], [1, .86, .3], p[1] * .5 + .5), 3); }
      for (let i = 0; i < n * .5; i++) {                                  // rayons
        const b = Math.floor(rnd() * 12), a = b / 12 * 2 * PI, u = rnd(), d = R * (1.22 + u * (b % 2 ? .28 : .45)), l = (rnd() - .5) * .1 * R * (1.3 - u);
        poser([x + cos(a) * d - sin(a) * l, y + sin(a) * d + cos(a) * l, (rnd() - .5) * .05], [0, 0, 1], [1, .72, .2], 3);
      }
    };
    const nuage = (x, y, e, n, clair, ombre, z0 = .25, devant) => {
      for (let i = 0, garde = 0; i < n && garde < n * 8; garde++) {
        const k = Math.floor(rnd() * boules.length), b = boules[k], u = onBall(), p = [b[0] + u[0] * b[3], b[1] + u[1] * b[3], b[2] + u[2] * b[3]];
        if (p[1] < -.32 || boules.some((c, j) => j !== k && hypot(p[0] - c[0], p[1] - c[1], p[2] - c[2]) < c[3] * .97)) continue;
        i++;
        const q = [x + p[0] * e, y + p[1] * e, p[2] * e + z0];
        if (!devant?.(q[0], q[1])) add(q, u, mix(ombre, clair, step(-.35, .45, p[1])), .4);
      }
    };
    const flocons = () => { for (let g = 0; g < 260; g++) { const x = (rnd() - .5) * 1.6, z = (rnd() - .5) * .5, h = rnd(); for (let j = 0; j < 14; j++) { const u = onBall(); add([x + u[0] * .016, u[1] * .016, z + u[2] * .016], [0, 0, 1], [1, 1, 1], 6, .03, h); } } };
    const blanc = [1, 1, 1], gris = [.72, .78, .86];
    if (type === 'soleil') soleil(0, 0, .58, 30000);
    else if (type === 'eclaircies') { soleil(.38, .36, .4, 20000, derriere(-.12, -.22, .95)); nuage(-.12, -.22, .95, 42000, blanc, gris); }
    else if (type === 'nuages') { nuage(.32, .36, .6, 18000, [.9, .93, .97], [.62, .69, .78], .25, derriere(-.1, -.14, 1.05)); nuage(-.1, -.14, 1.05, 46000, blanc, gris); }
    else if (type === 'brume') { nuage(0, .3, .9, 34000, blanc, gris); for (let i = 0; i < 9000; i++) { const b = Math.floor(rnd() * 4), u = rnd() * 2 - 1; add([u * (.95 - b * .12), -.2 - b * .2 + sin(u * 5 + b) * .035 + (rnd() - .5) * .05, .1], [0, 0, 1], [.55, .6, .68], 2, .9 * (1 - u * u)); } }
    else {
      nuage(0, .34, 1, 44000, type === 'neige' ? blanc : [.86, .9, .96], type === 'neige' ? gris : [.42, .48, .58]);
      if (type === 'neige') flocons(); else gouttes();
      if (type === 'orage') {
        const z = [[.1, .06], [-.14, -.42], [.06, -.4], [-.1, -.95], [.34, -.26], [.12, -.28], [.3, .06]];   // éclair
        const dedans = (x, y) => { let d = false; for (let i = 0, j = z.length - 1; i < z.length; j = i++) if ((z[i][1] > y) !== (z[j][1] > y) && x < (z[j][0] - z[i][0]) * (y - z[i][1]) / (z[j][1] - z[i][1]) + z[i][0]) d = !d; return d; };
        for (let i = 0; i < 9000;) { const x = rnd() * .5 - .15, y = .06 - rnd() * 1.02; if (dedans(x, y)) { add([x, y, .5], [0, 0, 1], mix([1, .7, .1], [1, .92, .45], rnd()), 3); i++; } }
      }
    }
    // De petits traits. Le même hasard pour tout le trait, sinon il se défait en tombant.
    function gouttes() { for (let g = 0; g < 170; g++) { const x = (rnd() - .5) * 1.5, z = (rnd() - .5) * .5, h = rnd(); for (let j = 0; j < 16; j++) add([x, -.02 - j * .007, z], [0, 0, 1], [.5, .76, 1], 6, .6, h); } }
  }),
  // Crayon posé de travers, pour les devoirs
  pencil: () => cloud(add => {
    const a = 1.02, tourne = ([x, y, z]) => [x * cos(a) + y * sin(a), y * cos(a) - x * sin(a), z], ici = (p, n, ...q) => add(tourne(p), tourne(n), ...q);
    lathe(ici, (y, t) => .155 / max(cos((t % (PI / 3)) - PI / 6), .5) * .92, -.62, .62, 24000, (y, t) => Math.floor(t / (PI / 3)) % 2 ? [1, .74, .16] : [1, .82, .3], 0);
    lathe(ici, y => .155 * (1 - (y - .62) / .36), .62, .87, 5000, () => [.95, .8, .6], 0);
    lathe(ici, y => .155 * (1 - (y - .62) / .36), .87, .975, 1200, () => [.2, .2, .24], 0);
    lathe(ici, y => .158 + .006 * sin(y * 120), -.78, -.62, 4000, () => [.75, .78, .82], 0);
    lathe(ici, y => .15 * sqrt(max(0, 1 - ((-.78 - y) / .17) ** 4)), -.95, -.78, 3600, () => [.95, .5, .56], 0);
  }),
  // Voiture de sport, sans marque. x = longueur (l'avant à droite), z = largeur
  car: couleur => cloud(add => {
    const verre = [.1, .13, .18], noir = [.07, .07, .09], roues = [-.6, .61], R = .195, sol = -.36;
    const capot = x => -.02 + .1 * step(.98, .3, x) + .05 * step(-.25, -.8, x) - .05 * step(-.9, -1, x);
    const large = x => .41 - .09 * step(.55, 1, x) - .05 * step(-.7, -1, x) + .02 * sin(x * 5);
    const toit = x => capot(x) + .25 * step(.44, -.02, x) * step(-.78, -.3, x);
    // Coque en tranches : superellipse pour chaque x, normale par différences
    const coque = (x0, x1, bas, haut, demi, e, n, peindre) => {
      const pt = (x, t) => { const b = bas(x), h = (haut(x) - b) / 2, c = cos(t), s = sin(t), k = (abs(c) ** e + abs(s) ** e) ** (-1 / e); return [x, b + h + h * s * k, demi(x) * c * k]; };
      for (let i = 0; i < n; i++) {
        const x = x0 + rnd() * (x1 - x0), t = rnd() * 2 * PI, p = pt(x, t), q = pt(x, t + .02), w = pt(min(x1, x + .012), t), v = pt(max(x0, x - .012), t);
        const u = q.map((k, j) => k - p[j]), d = w.map((k, j) => k - v[j]);
        let m = [u[1] * d[2] - u[2] * d[1], u[2] * d[0] - u[0] * d[2], u[0] * d[1] - u[1] * d[0]];
        const l = hypot(...m) || 1, sens = m[1] * (p[1] - (bas(x) + haut(x)) / 2) + m[2] * p[2] < 0 ? -1 : 1;
        m = m.map(k => k / l * sens);
        const c = peindre(p, m); if (c) add(p, m, c, 0);
      }
    };
    const arche = p => roues.some(r => hypot(p[0] - r, p[1] - sol - R) < R * 1.16) && abs(p[2]) > .2;
    coque(-1, 1, x => sol + .09 + .05 * step(.8, 1, x) + .05 * step(-.85, -1, x), capot, large, 5, 78000, (p, m) => arche(p) && abs(m[2]) > .55 ? noir : p[0] > -.74 && p[0] < .4 && p[1] > capot(p[0]) - .03 && abs(p[2]) < large(p[0]) * .6 ? null   // caché sous l'habitacle
      : p[1] < sol + .15 ? noir : abs(p[1] + .1) < .006 && abs(p[0]) < .5 ? mix(couleur, noir, .6)          // ligne de portière
      : couleur);
    coque(-.78, .44, x => capot(x) - .03, x => max(toit(x), capot(x) - .01), x => large(x) * (.86 - .22 * (toit(x) - capot(x)) / .25), 3.2, 34000, (p, m) => {
      const h = (p[1] - capot(p[0])) / .25;
      return h < .02 ? null : h > .86 || (abs(m[2]) > .5 && abs(p[0] + .17) < .018) ? couleur : verre;       // toit et montant, le reste vitré
    });
    for (let i = 0; i < 16000; i++) {                                    // avant puis arrière : deux nez fermés
      const av = i % 2, x = av ? 1 : -1, z = (rnd() * 2 - 1) * large(x), y = sol + .14 + rnd() * (capot(x) - sol - .15);
      add([x, y, z], [x, 0, 0], y < sol + .2 ? noir : couleur, 0);
    }
    for (const z of [-1, 1]) for (let i = 0; i < 700; i++) {             // phares et feux
      add([.965 + rnd() * .03 - .07 * rnd(), -.1 + rnd() * .045, z * (.17 + rnd() * .15)], [.9, .2, z * .3], [1, .97, .8], 5);
      add([-1.004, -.075 + rnd() * .03, z * (.1 + rnd() * .23)], [-1, .1, 0], [1, .12, .1], 5);
    }
    for (const r of roues) for (const z of [-1, 1]) for (let i = 0; i < 4200; i++) {
      const t = rnd() * 2 * PI, u = sqrt(rnd()), d = u * R, y = sol + R;
      if (i % 5 === 0) { if (sin(t) < -.45) add([r + cos(t) * R, y + sin(t) * R, z * (.27 + rnd() * .13)], [cos(t), sin(t), 0], noir, 0); continue; }   // bande de roulement, sous l'aile
      const jante = u < .7, rayon = abs(sin(t * 2.5)) < .34 || u < .16 || u > .62;
      add([r + cos(t) * d, y + sin(t) * d, z * (jante ? .395 : .405)], [0, .1, z], jante ? (rayon ? [.82, .84, .88] : [.16, .16, .19]) : noir, 0);
    }
    for (let i = 0; i < 7000; i++) { const t = rnd() * 2 * PI, u = sqrt(rnd()); add([cos(t) * u * 1.12, sol - .004, sin(t) * u * .56], [0, 1, 0], [0, 0, 0], 2, .5 * (1 - u)); }
  }),
  // Vinyle posé à plat : les reflets et l'étiquette sont gravés dessus, on le voit donc tourner
  vinyl: () => cloud(add => {
    for (let i = 0; i < 70000; i++) {
      const a = rnd() * 2 * PI, r = sqrt(rnd() * (.96 ** 2)), p = [r * cos(a), 0, r * sin(a)];
      if (r < .025) continue;
      if (r < .32) { const c = r > .295 || (r > .1 && r < .112) ? [.16, .1, .1] : abs(cos(a)) < .3 && r > .14 ? [1, .93, .8] : cos(a) > 0 ? [.93, .25, .3] : [.84, .17, .24]; add(p, [0, 1, 0], c, 3); continue; }
      const plage = [.5, .68, .83].some(x => abs(r - x) < .006), g = sin(r * 210) * .4, l = hypot(1, g), eclat = max(0, cos(2 * a - .9)) ** 9;
      add(p, [g * cos(a) / l, 1 / l, g * sin(a) / l], mix(plage ? [.03, .03, .04] : [.1, .1, .12], [.62, .62, .68], eclat * (.55 + .45 * sin(r * 130))), 3);
    }
    lathe(add, () => .96, -.03, 0, 4000, () => [.09, .09, .1], 0);
  }),
  tag: label => cloud(add => {
    const w = 440, h = 620;
    stencil(w, h, g => {
      g.fillStyle = '#100'; g.beginPath();
      g.moveTo(130, 130); g.lineTo(310, 130); g.lineTo(400, 225); g.arcTo(400, 600, 360, 600, 34); g.arcTo(40, 600, 40, 560, 34); g.lineTo(40, 225); g.closePath(); g.fill();
      g.fillStyle = '#fff'; g.font = `700 ${label.length > 5 ? 96 : 112}px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(label, 220, 405, 320);
      g.globalCompositeOperation = 'destination-out'; g.beginPath(); g.arc(220, 190, 21, 0, 7); g.fill();
    }, 52000, (x, y, red) => {
      const z = .1 * sin(x * 3.2 + .5) + .06 * y * y, s = -.32 * cos(x * 3.2 + .5), l = hypot(s, 1);   // papier un peu courbé
      add([x, y, z], [s / l, -.12 * y, 1 / l], red > 127 ? [1, .97, .98] : [.93, .2, .47], 3);
    });
    for (let i = 0; i < 1500; i++) { const u = rnd(); add([.05 * sin(u * PI) * (1 - u) + .006 * rnd(), .4 + u * 1.6, .03], [0, 0, 1], [.42, .1, .24], 3); }
  }),
  ask: () => shapes.relief('?', [.27, .29, .35]),
  // Une lettre, un nombre, ou 'oui' / 'non' dessinés (une coche, une croix), en relief
  relief: (quoi, ink) => cloud(add => {
    stencil(quoi.length > 1 && quoi !== 'oui' && quoi !== 'non' ? 760 : 560, 560, g => {
      const m = g.canvas.width / 2;
      if (quoi === 'oui' || quoi === 'non') {
        g.lineWidth = 96; g.lineCap = g.lineJoin = 'round'; g.beginPath();
        if (quoi === 'oui') { g.moveTo(m - 190, 300); g.lineTo(m - 50, 440); g.lineTo(m + 200, 130); } else { g.moveTo(m - 150, 130); g.lineTo(m + 150, 430); g.moveTo(m + 150, 130); g.lineTo(m - 150, 430); }
        g.stroke(); return;
      }
      g.font = `700 640px ${FONT}`; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText(quoi, m, 510);
    }, 42000, (x, y, _, on, px, py) => {
      let gx = 0, gy = 0;
      for (let a = 0; a < 8; a++) { const c = cos(a * PI / 4), s = sin(a * PI / 4); if (!on(px + 9 * c, py + 9 * s)) { gx += c; gy -= s; } }
      const edge = hypot(gx, gy);
      if (edge > .5 && rnd() < .75) add([x, y, .17 * (rnd() * 2 - 1)], [gx / edge * .95, gy / edge * .95, .3], ink, 0);
      else add([x, y, .17], [0, 0, 1], ink, 0);
    });
  })
};

// Calculés une seule fois, et d'avance, pour ne pas figer l'onde de réflexion
const made = {};
export const shape = (name, ...a) => made[name + a] ??= shapes[name](...a);

/* ---------- Rendu : un seul WebGL hors écran, recopié dans la toile visible ---------- */
const glCv = document.createElement('canvas'), gl = glCv.getContext('webgl', {alpha: true, antialias: false});
let U, prog;
if (gl) {
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); };
  prog = gl.createProgram();
  sh(gl.VERTEX_SHADER, `
attribute vec3 p,n,c; attribute vec4 r; varying vec4 v;
uniform vec2 size,mid; uniform float unit,t,form,gone,rot,tilt,swing,lit,px,amb;
void main(){
  float k=r.w; vec3 q=p,m=n,col=c; float a=1.;
  float fl=step(.5,k)*step(k,1.5);
  q.x+=fl*(sin(t*5.+p.y*5.)*.035+sin(t*11.+p.y*9.)*.014)*r.y*r.y*2.;
  q.y+=fl*(r.y*.05*sin(t*7.3)+(1.-lit)*(.2+r.x*.5)); q.x+=fl*(1.-lit)*(r.z-.5)*.5; a*=mix(1.,lit,fl);
  float cy=cos(rot),sy=sin(rot),cx=cos(tilt),sx=sin(tilt);
  q=vec3(cy*q.x+sy*q.z,q.y,cy*q.z-sy*q.x); m=vec3(cy*m.x+sy*m.z,m.y,cy*m.z-sy*m.x);
  q=vec3(q.x,cx*q.y-sx*q.z,sx*q.y+cx*q.z); m=vec3(m.x,cx*m.y-sx*m.z,sx*m.y+cx*m.z);
  float cs=cos(swing),ss=sin(swing); q.y-=2.; q.xy=vec2(cs*q.x-ss*q.y,ss*q.x+cs*q.y); q.y+=2.;
  float face=smoothstep(-.02,.22,m.z), lum=amb+(1.08-amb)*max(dot(normalize(m),vec3(-.48,.56,.67)),0.);
  if(k<.5){a*=face;col*=lum;}
  else if(k>1.5&&k<2.5){a*=r.y*(.62+.38*q.z);}
  else if(k>2.5&&k<3.5){col*=.72+.34*lum;}
  else if(k>3.5&&k<4.5){a*=mix(.3,1.,face)*mix(.6,1.,lit);col=mix(vec3(.5,.5,.52),col,lit)*(.5+.6*lum);}
  else if(k>4.5&&k<5.5){a*=face;col=mix(vec3(.4,.37,.35),col,lit);}
  else if(k>5.5){float s=fract(t*(.2+1.1*r.y)+r.x); q.y-=s*1.05; a*=smoothstep(0.,.12,s)*smoothstep(1.,.8,s);}   // pluie, neige
  // Formation : le haut se pose d'abord, le bas reste en poussière plus longtemps, sans tomber sur le texte
  float e=clamp((form-.32*(1.-clamp(p.y*.5+.5,0.,1.))-.16*r.x)/.52,0.,1.), o=pow(1.-e,3.);
  q+=vec3((r.x-.5)*2.,-.1-r.z*.45,(r.z-.5))*o; a*=smoothstep(0.,.45,e);
  // Quelques grains se détachent toujours du bas
  float w=step(.975,r.z)*step(k,.2)*step(0.,-p.y), s=fract(t*.09+r.x); q+=vec3((r.x-.5)*.5,-.55,0.)*w*s; a*=1.-w*s;
  // Départ : poussière vers le haut
  float g=clamp(gone*1.5-r.x*.5,0.,1.); q+=vec3((r.z-.5)*3.4*g+sin(r.x*40.+g*4.)*.3*g,(1.2+r.x*3.6)*g*g+g*.4,0.); a*=pow(1.-g,1.6);
  vec2 at=mid+q.xy*unit*(1.+q.z*.1);
  gl_Position=vec4(at/size*2.-1.,0.,1.); gl_PointSize=px*(.85+.75*r.z); v=vec4(col,a);
}`);
  sh(gl.FRAGMENT_SHADER, `precision mediump float; varying vec4 v;
void main(){float a=v.a*smoothstep(.55,.3,length(gl_PointCoord-.5)); gl_FragColor=vec4(v.rgb*a,a);}`);
  ['p', 'n', 'c', 'r'].forEach((a, i) => gl.bindAttribLocation(prog, i, a));
  gl.linkProgram(prog); gl.useProgram(prog);
  U = Object.fromEntries(['size', 'mid', 'unit', 't', 'form', 'gone', 'rot', 'tilt', 'swing', 'lit', 'px', 'amb'].map(u => [u, gl.getUniformLocation(prog, u)]));
  [0, 1, 2, 3].forEach(i => gl.enableVertexAttribArray(i));
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
}
function fit(cv) {
  const w = Math.round(cv.clientWidth * DPR), h = Math.round(cv.clientHeight * DPR);
  if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  return [w, h];
}
export function paint(cv, obj, o) {
  const [w, h] = fit(cv);
  if (!gl || !w || !h || gl.isContextLost()) return;
  if (glCv.width < w || glCv.height < h) { glCv.width = max(w, glCv.width); glCv.height = max(h, glCv.height); }
  if (!obj.buf) { obj.buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, obj.buf); gl.bufferData(gl.ARRAY_BUFFER, obj.data, gl.STATIC_DRAW); }
  gl.bindBuffer(gl.ARRAY_BUFFER, obj.buf);
  [[3, 0], [3, 12], [3, 24], [4, 36]].forEach(([n, off], i) => gl.vertexAttribPointer(i, n, gl.FLOAT, false, 52, off));
  gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.uniform2f(U.size, w, h); gl.uniform2f(U.mid, o.x * DPR, h - o.y * DPR);
  const u = {t: 0, form: 1, gone: 0, rot: 0, tilt: 0, swing: 0, lit: 1, amb: .2, ...o, unit: o.unit * DPR, px: (o.px || 1.15) * DPR};
  for (const k in U) if (k !== 'size' && k !== 'mid') gl.uniform1f(U[k], u[k]);
  gl.drawArrays(gl.POINTS, 0, obj.count);
  const c = cv.getContext('2d');
  c.clearRect(0, 0, w, h); c.drawImage(glCv, 0, glCv.height - h, w, h, 0, 0, w, h);
}
export function drawWave(cv, t) {
  const [W, H] = fit(cv), c = cv.getContext('2d'), gap = 4.5 * DPR;
  const n = Math.floor(W / gap), head = calm.matches ? .5 : (t / 850) % 1.35 - .12, wide = calm.matches ? .4 : .17;
  c.clearRect(0, 0, W, H);
  for (let i = 0; i < n; i++) {
    const x = i / n, e = Math.exp(-(((x - head) / wide) ** 2)), a = abs(sin(i * 1.73 + t * .011) * .6 + sin(i * .61 - t * .008) * .4);
    const h = max(2 * DPR, H * e * (.25 + .75 * a));
    const rgb = x < .5 ? mix([62, 214, 255], [139, 104, 255], x * 2) : mix([139, 104, 255], [255, 104, 184], x * 2 - 1);
    c.fillStyle = `rgba(${rgb.map(Math.round)},${.16 + .84 * e})`;
    c.fillRect(i * gap, (H - h) / 2, 2 * DPR, h);
  }
}
