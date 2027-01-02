const ot = matchMedia("(prefers-reduced-motion:reduce)"), { PI: R, random: a, sin: y, cos: k, sqrt: M, max: O, min: st, abs: j, hypot: N } = Math, bt = '"Archivo","Helvetica Neue",Arial,sans-serif';
function C(t) {
  const s = [];
  return t((i, o, n, f, c = a(), u = a()) => s.push(...i, ...o, ...n, u, c, a(), f)), { data: new Float32Array(s), count: s.length / 13 };
}
const F = (t, s, i) => t.map((o, n) => o + (s[n] - o) * i), P = (t, s, i) => (i = st(1, O(0, (i - t) / (s - t))), i * i * (3 - 2 * i)), X = () => {
  const t = a() * 2 - 1, s = a() * 2 * R, i = M(1 - t * t);
  return [i * k(s), t, i * y(s)];
};
function L(t, s, i, o, n, f, c) {
  for (let u = 0; u < n; u++) {
    const l = i + a() * (o - i), m = a() * 2 * R, r = s(l, m), p = (s(l + 0.01, m) - s(l - 0.01, m)) / 0.02, e = N(1, p);
    t([r * k(m), l, r * y(m)], [k(m) / e, -p / e, y(m) / e], f(l, m), c);
  }
}
function dt(t, s, i, o, n) {
  const f = Object.assign(document.createElement("canvas"), { width: t, height: s }), c = f.getContext("2d", { willReadFrequently: !0 });
  i(c);
  const u = c.getImageData(0, 0, t, s).data, l = (m, r) => m >= 0 && r >= 0 && m < t && r < s && u[((r | 0) * t + (m | 0)) * 4 + 3] > 127;
  for (let m = 0, r = 0; m < o && r < o * 40; r++) {
    const p = a() * t, e = a() * s;
    l(p, e) && (m++, n((p - t / 2) / (s / 2), (s / 2 - e) / (s / 2), u[((e | 0) * t + (p | 0)) * 4], l, p, e));
  }
}
const qt = {
  orb: (t = [1, 1, 1], s = 4200) => C((i) => {
    for (let o = 0; o < s; o++) {
      const n = o < s * 0.62 ? 0.92 * a() ** 0.62 : 0.8 + 0.42 * a() ** 1.8, f = X();
      i(f.map((c) => c * n), f, t, 2, n < 0.9 ? 0.45 + 0.55 * a() : 0.35 * a() * (1.3 - n) + 0.05);
    }
  }),
  moon: () => C((t) => {
    const s = Array.from({ length: 90 }, () => [X(), 0.035 + 0.2 * a() ** 3.2]), i = [[-0.45, 0.45, 0.75, 0.42], [0.1, 0.5, 0.85, 0.3], [0.42, 0.3, 0.85, 0.3], [-0.6, 0.02, 0.8, 0.4], [0.62, 0.02, 0.75, 0.24], [-0.15, -0.3, 0.9, 0.22]];
    for (let o = 0; o < 14e4; o++) {
      const n = X();
      let f = [...n], c = 0.7 + 0.1 * a();
      for (const [l, m, r, p] of i) {
        const e = N(l, m, r), v = M((n[0] - l / e) ** 2 + (n[1] - m / e) ** 2 + (n[2] - r / e) ** 2) + 0.05 * y(n[0] * 17 + n[1] * 11);
        c -= 0.27 * (1 - P(p * 0.6, p, v));
      }
      for (const [l, m] of s) {
        const r = n[0] - l[0], p = n[1] - l[1], e = n[2] - l[2], v = M(r * r + p * p + e * e) / m;
        if (v > 1.25) continue;
        const h = [r, p, e], b = v < 1 ? -v * 1.1 : (1.25 - v) * 2.4;
        f = f.map((g, x) => g + h[x] / m * b), c += v < 0.8 ? -0.06 : 0.09;
      }
      const u = N(...f);
      c = O(0.26, c), t(n.map((l) => l * 0.96), f.map((l) => l / u), [c, c, c * 1.02], 0);
    }
  }),
  candle: () => C((t) => {
    const i = [0.93, 0.68, 0.24], o = [1, 0.88, 0.55], n = Array.from({ length: 9 }, (c, u) => [u / 9 * 2 * R + a() * 0.4, 0.12 + a() * 0.5]), f = (c, u) => {
      let l = 0;
      for (const [m, r] of n) {
        const p = j((u - m + 3 * R) % (2 * R) - R);
        c > 0.2 - r && (l = O(l, 0.04 * (1 - P(0.06, 0.17, p))));
      }
      return l;
    };
    L(t, (c, u) => 0.36 + f(c, u) + 0.012 * y(u * 3 + c * 5), -1, 0.2, 46e3, (c) => F(F(i, [0.72, 0.46, 0.15], P(0.1, -1, c)), o, P(-0.35, 0.2, c)), 0);
    for (let c = 0; c < 6e3; c++) {
      const u = a() * 2 * R, l = 0.37 * M(a());
      t([l * k(u), 0.2 - 0.05 * (1 - (l / 0.37) ** 2), l * y(u)], [0, 0.8, 0.6], F([1, 0.95, 0.72], o, l / 0.37), 3);
    }
    for (let c = 0; c < 260; c++) t([0.02 * a() - 0.01, 0.2 - 0.04 + 0.16 * a(), 0], [0, 0, 1], [0.28, 0.16, 0.08], 3);
    for (let c = 0; c < 9e3; c++) {
      const u = a(), l = 0.155 * y(R * u ** 0.62) ** 0.85 * (1 - 0.25 * u), m = M(a()), r = a() * 2 * R, p = m * 0.75 + u * 0.3;
      t([l * m * k(r), 0.2 + 0.07 + u * 0.66, l * m * y(r)], [0, 0, 1], p < 0.5 ? F([1, 1, 0.9], [1, 0.9, 0.45], p * 2) : F([1, 0.9, 0.45], [1, 0.5, 0.1], st(1, p * 2 - 1)), 1, u);
    }
  }),
  bulb: () => C((t) => {
    const s = (o) => o > -0.08 ? M(O(0, 0.4 - (o - 0.3) ** 2)) : 0.26 + 0.245 * P(-0.5, -0.05, o), i = [1, 0.7, 0.1];
    L(t, s, -0.46, 0.932, 34e3, (o) => F(i, [1, 0.84, 0.36], P(-0.1, 0.7, o)), 4), L(t, (o) => 0.25 + 0.022 * y(o * 52), -0.84, -0.47, 13e3, () => [0.55, 0.53, 0.52], 0), L(t, (o) => 0.25 * M(O(0, 1 - ((o + 0.84) / 0.14) ** 2)), -0.975, -0.84, 3e3, () => [0.3, 0.29, 0.29], 0);
    for (let o = 0; o < 1300; o++) {
      const n = a();
      t([-0.2 + 0.4 * n, 0.3 + 0.07 * y(n * 26), 0.05 * k(n * 26)], [0, 0, 1], [0.95, 0.38, 0.02], 5);
    }
    for (const o of [-1, 1]) for (let n = 0; n < 420; n++) {
      const f = a();
      t([o * (0.07 + 0.13 * f), -0.46 + 0.76 * f, 0], [0, 0, 1], [0.5, 0.42, 0.36], 3);
    }
  }),
  // Gâteau à deux étages, une bougie par an : 14 au plus en haut, la suite sur le rebord
  cake: (t) => C((s) => {
    const i = [1, 0.6, 0.72], o = [1, 0.95, 0.87], n = 2 * R, f = [[0.55, 0.8, 1], [1, 0.82, 0.4], [0.72, 0.95, 0.7], [0.86, 0.72, 1]];
    L(s, () => 0.93, -0.95, -0.9, 3e3, () => [0.9, 0.88, 0.95], 0);
    const c = (m, r, p, e, v, h) => {
      const b = (g) => p - 0.07 - 0.05 * (1 + y(g * 9)) * (0.7 + 0.3 * y(g * 4 + 1));
      L(s, (g, x) => m + (g > b(x) ? 0.018 : 0), r, p, e, (g, x) => g > b(x) ? v : F(h, [0.8, 0.36, 0.5], P(p, r, g) * 0.5), 0);
      for (let g = 0; g < e * 0.55; g++) {
        const x = a() * n, q = m * M(a());
        s([q * k(x), p, q * y(x)], [0, 0.85, 0.5], F(v, [0.93, 0.84, 0.78], 0.5 * a()), 3);
      }
      for (let g = 0; g < 34; g++) {
        const x = a() * n, q = r + 0.05 + a() * (p - r - 0.25), E = f[g % 4];
        for (let S = 0; S < 34; S++) {
          const z = X();
          s([m * k(x) + z[0] * 0.02, q + z[1] * 0.02, m * y(x) + z[2] * 0.02], [k(x), 0, y(x)], E, 0);
        }
      }
    };
    c(0.8, -0.9, -0.4, 26e3, o, i), c(0.53, -0.4, 0.06, 17e3, o, F(i, [1, 0.78, 0.55], 0.35));
    const u = st(40, O(1, t)), l = st(14, u);
    for (let m = 0; m < u; m++) {
      const r = m < l, p = (r ? m / l : (m - l) / (u - l)) * n + 0.2, e = u === 1 ? 0 : r ? 0.41 : 0.67, v = e * k(p), h = e * y(p), b = r ? 0.06 : -0.4, g = f[m % 4], x = (q, ...E) => s([q[0] + v, q[1], q[2] + h], ...E);
      L(x, () => 0.026, b, b + 0.3, 620, (q, E) => y(q * 60 + E * 2) > 0.3 ? [1, 1, 1] : g, 0);
      for (let q = 0; q < 260; q++) {
        const E = a(), S = 0.05 * y(R * E ** 0.62) ** 0.85, z = M(a()), w = a() * n;
        x([S * z * k(w), b + 0.32 + E * 0.2, S * z * y(w)], [0, 0, 1], z * 0.7 + E * 0.4 < 0.55 ? [1, 0.97, 0.7] : [1, 0.66, 0.2], 1, E * 0.5);
      }
    }
  }),
  // Ciel : 'soleil', 'eclaircies', 'nuages', 'pluie', 'neige', 'orage', 'brume'
  sky: (t) => C((s) => {
    const i = [[-0.52, -0.06, 0, 0.3], [-0.2, 0.14, 0.05, 0.4], [0.22, 0.22, 0, 0.46], [0.58, 0, 0, 0.33], [0.05, -0.1, 0.22, 0.36], [0.3, -0.1, 0.2, 0.32], [-0.3, -0.12, 0.15, 0.3]], o = (r, p, e) => (v, h) => (h - p) / e > -0.34 && i.some((b) => N((v - r) / e - b[0], (h - p) / e - b[1]) < b[3] * 0.97), n = (r, p, e, v, h) => {
      const b = (g, ...x) => {
        h?.(g[0], g[1]) || s(g, ...x);
      };
      for (let g = 0; g < v; g++) {
        const x = X();
        b([r + x[0] * e, p + x[1] * e, x[2] * e], x, F([1, 0.62, 0.1], [1, 0.86, 0.3], x[1] * 0.5 + 0.5), 3);
      }
      for (let g = 0; g < v * 0.5; g++) {
        const x = Math.floor(a() * 12), q = x / 12 * 2 * R, E = a(), S = e * (1.22 + E * (x % 2 ? 0.28 : 0.45)), z = (a() - 0.5) * 0.1 * e * (1.3 - E);
        b([r + k(q) * S - y(q) * z, p + y(q) * S + k(q) * z, (a() - 0.5) * 0.05], [0, 0, 1], [1, 0.72, 0.2], 3);
      }
    }, f = (r, p, e, v, h, b, g = 0.25, x) => {
      for (let q = 0, E = 0; q < v && E < v * 8; E++) {
        const S = Math.floor(a() * i.length), z = i[S], w = X(), A = [z[0] + w[0] * z[3], z[1] + w[1] * z[3], z[2] + w[2] * z[3]];
        if (A[1] < -0.32 || i.some((B, U) => U !== S && N(A[0] - B[0], A[1] - B[1], A[2] - B[2]) < B[3] * 0.97)) continue;
        q++;
        const T = [r + A[0] * e, p + A[1] * e, A[2] * e + g];
        x?.(T[0], T[1]) || s(T, w, F(b, h, P(-0.35, 0.45, A[1])), 0.4);
      }
    }, c = () => {
      for (let r = 0; r < 260; r++) {
        const p = (a() - 0.5) * 1.6, e = (a() - 0.5) * 0.5, v = a();
        for (let h = 0; h < 14; h++) {
          const b = X();
          s([p + b[0] * 0.016, b[1] * 0.016, e + b[2] * 0.016], [0, 0, 1], [1, 1, 1], 6, 0.03, v);
        }
      }
    }, u = [1, 1, 1], l = [0.72, 0.78, 0.86];
    if (t === "soleil") n(0, 0, 0.58, 3e4);
    else if (t === "eclaircies")
      n(0.38, 0.36, 0.4, 2e4, o(-0.12, -0.22, 0.95)), f(-0.12, -0.22, 0.95, 42e3, u, l);
    else if (t === "nuages")
      f(0.32, 0.36, 0.6, 18e3, [0.9, 0.93, 0.97], [0.62, 0.69, 0.78], 0.25, o(-0.1, -0.14, 1.05)), f(-0.1, -0.14, 1.05, 46e3, u, l);
    else if (t === "brume") {
      f(0, 0.3, 0.9, 34e3, u, l);
      for (let r = 0; r < 9e3; r++) {
        const p = Math.floor(a() * 4), e = a() * 2 - 1;
        s([e * (0.95 - p * 0.12), -0.2 - p * 0.2 + y(e * 5 + p) * 0.035 + (a() - 0.5) * 0.05, 0.1], [0, 0, 1], [0.55, 0.6, 0.68], 2, 0.9 * (1 - e * e));
      }
    } else if (f(0, 0.34, 1, 44e3, t === "neige" ? u : [0.86, 0.9, 0.96], t === "neige" ? l : [0.42, 0.48, 0.58]), t === "neige" ? c() : m(), t === "orage") {
      const r = [[0.1, 0.06], [-0.14, -0.42], [0.06, -0.4], [-0.1, -0.95], [0.34, -0.26], [0.12, -0.28], [0.3, 0.06]], p = (e, v) => {
        let h = !1;
        for (let b = 0, g = r.length - 1; b < r.length; g = b++) r[b][1] > v != r[g][1] > v && e < (r[g][0] - r[b][0]) * (v - r[b][1]) / (r[g][1] - r[b][1]) + r[b][0] && (h = !h);
        return h;
      };
      for (let e = 0; e < 9e3; ) {
        const v = a() * 0.5 - 0.15, h = 0.06 - a() * 1.02;
        p(v, h) && (s([v, h, 0.5], [0, 0, 1], F([1, 0.7, 0.1], [1, 0.92, 0.45], a()), 3), e++);
      }
    }
    function m() {
      for (let r = 0; r < 170; r++) {
        const p = (a() - 0.5) * 1.5, e = (a() - 0.5) * 0.5, v = a();
        for (let h = 0; h < 16; h++) s([p, -0.02 - h * 7e-3, e], [0, 0, 1], [0.5, 0.76, 1], 6, 0.6, v);
      }
    }
  }),
  // Crayon posé de travers, pour les devoirs
  pencil: () => C((t) => {
    const i = ([n, f, c]) => [n * k(1.02) + f * y(1.02), f * k(1.02) - n * y(1.02), c], o = (n, f, ...c) => t(i(n), i(f), ...c);
    L(o, (n, f) => 0.155 / O(k(f % (R / 3) - R / 6), 0.5) * 0.92, -0.62, 0.62, 24e3, (n, f) => Math.floor(f / (R / 3)) % 2 ? [1, 0.74, 0.16] : [1, 0.82, 0.3], 0), L(o, (n) => 0.155 * (1 - (n - 0.62) / 0.36), 0.62, 0.87, 5e3, () => [0.95, 0.8, 0.6], 0), L(o, (n) => 0.155 * (1 - (n - 0.62) / 0.36), 0.87, 0.975, 1200, () => [0.2, 0.2, 0.24], 0), L(o, (n) => 0.158 + 6e-3 * y(n * 120), -0.78, -0.62, 4e3, () => [0.75, 0.78, 0.82], 0), L(o, (n) => 0.15 * M(O(0, 1 - ((-0.78 - n) / 0.17) ** 4)), -0.95, -0.78, 3600, () => [0.95, 0.5, 0.56], 0);
  }),
  // Voiture de sport, sans marque. x = longueur (l'avant à droite), z = largeur
  car: (t) => C((s) => {
    const i = [0.1, 0.13, 0.18], o = [0.07, 0.07, 0.09], n = [-0.6, 0.61], f = 0.195, c = -0.36, u = (e) => -0.02 + 0.1 * P(0.98, 0.3, e) + 0.05 * P(-0.25, -0.8, e) - 0.05 * P(-0.9, -1, e), l = (e) => 0.41 - 0.09 * P(0.55, 1, e) - 0.05 * P(-0.7, -1, e) + 0.02 * y(e * 5), m = (e) => u(e) + 0.25 * P(0.44, -0.02, e) * P(-0.78, -0.3, e), r = (e, v, h, b, g, x, q, E) => {
      const S = (z, w) => {
        const A = h(z), T = (b(z) - A) / 2, B = k(w), U = y(w), Q = (j(B) ** x + j(U) ** x) ** (-1 / x);
        return [z, A + T + T * U * Q, g(z) * B * Q];
      };
      for (let z = 0; z < q; z++) {
        const w = e + a() * (v - e), A = a() * 2 * R, T = S(w, A), B = S(w, A + 0.02), U = S(st(v, w + 0.012), A), Q = S(O(e, w - 0.012), A), I = B.map((et, at) => et - T[at]), K = U.map((et, at) => et - Q[at]);
        let G = [I[1] * K[2] - I[2] * K[1], I[2] * K[0] - I[0] * K[2], I[0] * K[1] - I[1] * K[0]];
        const Et = N(...G) || 1, At = G[1] * (T[1] - (h(w) + b(w)) / 2) + G[2] * T[2] < 0 ? -1 : 1;
        G = G.map((et) => et / Et * At);
        const gt = E(T, G);
        gt && s(T, G, gt, 0);
      }
    }, p = (e) => n.some((v) => N(e[0] - v, e[1] - c - f) < f * 1.16) && j(e[2]) > 0.2;
    r(-1, 1, (e) => c + 0.09 + 0.05 * P(0.8, 1, e) + 0.05 * P(-0.85, -1, e), u, l, 5, 78e3, (e, v) => p(e) && j(v[2]) > 0.55 ? o : e[0] > -0.74 && e[0] < 0.4 && e[1] > u(e[0]) - 0.03 && j(e[2]) < l(e[0]) * 0.6 ? null : e[1] < c + 0.15 ? o : j(e[1] + 0.1) < 6e-3 && j(e[0]) < 0.5 ? F(t, o, 0.6) : t), r(-0.78, 0.44, (e) => u(e) - 0.03, (e) => O(m(e), u(e) - 0.01), (e) => l(e) * (0.86 - 0.22 * (m(e) - u(e)) / 0.25), 3.2, 34e3, (e, v) => {
      const h = (e[1] - u(e[0])) / 0.25;
      return h < 0.02 ? null : h > 0.86 || j(v[2]) > 0.5 && j(e[0] + 0.17) < 0.018 ? t : i;
    });
    for (let e = 0; e < 16e3; e++) {
      const v = e % 2, h = v ? 1 : -1, b = (a() * 2 - 1) * l(h), g = c + 0.14 + a() * (u(h) - c - 0.15);
      s([h, g, b], [h, 0, 0], g < c + 0.2 ? o : t, 0);
    }
    for (const e of [-1, 1]) for (let v = 0; v < 700; v++)
      s([0.965 + a() * 0.03 - 0.07 * a(), -0.1 + a() * 0.045, e * (0.17 + a() * 0.15)], [0.9, 0.2, e * 0.3], [1, 0.97, 0.8], 5), s([-1.004, -0.075 + a() * 0.03, e * (0.1 + a() * 0.23)], [-1, 0.1, 0], [1, 0.12, 0.1], 5);
    for (const e of n) for (const v of [-1, 1]) for (let h = 0; h < 4200; h++) {
      const b = a() * 2 * R, g = M(a()), x = g * f, q = c + f;
      if (h % 5 === 0) {
        y(b) < -0.45 && s([e + k(b) * f, q + y(b) * f, v * (0.27 + a() * 0.13)], [k(b), y(b), 0], o, 0);
        continue;
      }
      const E = g < 0.7, S = j(y(b * 2.5)) < 0.34 || g < 0.16 || g > 0.62;
      s([e + k(b) * x, q + y(b) * x, v * (E ? 0.395 : 0.405)], [0, 0.1, v], E ? S ? [0.82, 0.84, 0.88] : [0.16, 0.16, 0.19] : o, 0);
    }
    for (let e = 0; e < 7e3; e++) {
      const v = a() * 2 * R, h = M(a());
      s([k(v) * h * 1.12, c - 4e-3, y(v) * h * 0.56], [0, 1, 0], [0, 0, 0], 2, 0.5 * (1 - h));
    }
  }),
  // Vinyle posé à plat : les reflets et l'étiquette sont gravés dessus, on le voit donc tourner
  vinyl: () => C((t) => {
    for (let s = 0; s < 7e4; s++) {
      const i = a() * 2 * R, o = M(a() * 0.96 ** 2), n = [o * k(i), 0, o * y(i)];
      if (o < 0.025) continue;
      if (o < 0.32) {
        const m = o > 0.295 || o > 0.1 && o < 0.112 ? [0.16, 0.1, 0.1] : j(k(i)) < 0.3 && o > 0.14 ? [1, 0.93, 0.8] : k(i) > 0 ? [0.93, 0.25, 0.3] : [0.84, 0.17, 0.24];
        t(n, [0, 1, 0], m, 3);
        continue;
      }
      const f = [0.5, 0.68, 0.83].some((m) => j(o - m) < 6e-3), c = y(o * 210) * 0.4, u = N(1, c), l = O(0, k(2 * i - 0.9)) ** 9;
      t(n, [c * k(i) / u, 1 / u, c * y(i) / u], F(f ? [0.03, 0.03, 0.04] : [0.1, 0.1, 0.12], [0.62, 0.62, 0.68], l * (0.55 + 0.45 * y(o * 130))), 3);
    }
    L(t, () => 0.96, -0.03, 0, 4e3, () => [0.09, 0.09, 0.1], 0);
  }),
  tag: (t) => C((s) => {
    dt(440, 620, (n) => {
      n.fillStyle = "#100", n.beginPath(), n.moveTo(130, 130), n.lineTo(310, 130), n.lineTo(400, 225), n.arcTo(400, 600, 360, 600, 34), n.arcTo(40, 600, 40, 560, 34), n.lineTo(40, 225), n.closePath(), n.fill(), n.fillStyle = "#fff", n.font = `700 ${t.length > 5 ? 96 : 112}px ${bt}`, n.textAlign = "center", n.textBaseline = "middle", n.fillText(t, 220, 405, 320), n.globalCompositeOperation = "destination-out", n.beginPath(), n.arc(220, 190, 21, 0, 7), n.fill();
    }, 52e3, (n, f, c) => {
      const u = 0.1 * y(n * 3.2 + 0.5) + 0.06 * f * f, l = -0.32 * k(n * 3.2 + 0.5), m = N(l, 1);
      s([n, f, u], [l / m, -0.12 * f, 1 / m], c > 127 ? [1, 0.97, 0.98] : [0.93, 0.2, 0.47], 3);
    });
    for (let n = 0; n < 1500; n++) {
      const f = a();
      s([0.05 * y(f * R) * (1 - f) + 6e-3 * a(), 0.4 + f * 1.6, 0.03], [0, 0, 1], [0.42, 0.1, 0.24], 3);
    }
  }),
  ask: () => qt.relief("?", [0.27, 0.29, 0.35]),
  // Une lettre, un nombre, ou 'oui' / 'non' dessinés (une coche, une croix), en relief
  relief: (t, s) => C((i) => {
    dt(t.length > 1 && t !== "oui" && t !== "non" ? 760 : 560, 560, (o) => {
      const n = o.canvas.width / 2;
      if (t === "oui" || t === "non") {
        o.lineWidth = 96, o.lineCap = o.lineJoin = "round", o.beginPath(), t === "oui" ? (o.moveTo(n - 190, 300), o.lineTo(n - 50, 440), o.lineTo(n + 200, 130)) : (o.moveTo(n - 150, 130), o.lineTo(n + 150, 430), o.moveTo(n + 150, 130), o.lineTo(n - 150, 430)), o.stroke();
        return;
      }
      o.font = `700 640px ${bt}`, o.textAlign = "center", o.textBaseline = "alphabetic", o.fillText(t, n, 510);
    }, 42e3, (o, n, f, c, u, l) => {
      let m = 0, r = 0;
      for (let e = 0; e < 8; e++) {
        const v = k(e * R / 4), h = y(e * R / 4);
        c(u + 9 * v, l + 9 * h) || (m += v, r -= h);
      }
      const p = N(m, r);
      p > 0.5 && a() < 0.75 ? i([o, n, 0.17 * (a() * 2 - 1)], [m / p * 0.95, r / p * 0.95, 0.3], s, 0) : i([o, n, 0.17], [0, 0, 1], s, 0);
    });
  })
}, wt = {}, Rt = (t, ...s) => wt[t + s] ??= qt[t](...s), Tt = document.createElement("canvas"), _ = Tt.getContext("webgl", { alpha: !0, antialias: !1 });
let Z;
if (_) {
  const t = (s, i) => {
    const o = _.createShader(s);
    _.shaderSource(o, i), _.compileShader(o), _.attachShader(Z, o);
  };
  Z = _.createProgram(), t(_.VERTEX_SHADER, `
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
}`), t(_.FRAGMENT_SHADER, `precision mediump float; varying vec4 v;
void main(){float a=v.a*smoothstep(.55,.3,length(gl_PointCoord-.5)); gl_FragColor=vec4(v.rgb*a,a);}`), ["p", "n", "c", "r"].forEach((s, i) => _.bindAttribLocation(Z, i, s)), _.linkProgram(Z), _.useProgram(Z), Object.fromEntries(["size", "mid", "unit", "t", "form", "gone", "rot", "tilt", "swing", "lit", "px", "amb"].map((s) => [s, _.getUniformLocation(Z, s)])), [0, 1, 2, 3].forEach((s) => _.enableVertexAttribArray(s)), _.enable(_.BLEND), _.blendFunc(_.ONE, _.ONE_MINUS_SRC_ALPHA);
}
const { min: J, max: lt, sin: St, sqrt: _t } = Math, ht = (t) => document.querySelector(t), W = ht("#points"), zt = ht("#pile"), Pt = ht(".fin"), ft = [...zt.children], d = W.getContext("webgl", { alpha: !0, antialias: !1 }), it = matchMedia("(max-width:800px)"), tt = it.matches ? 52e3 : 11e4, $ = J(devicePixelRatio || 1, 2), nt = (t, s = 0.1) => (i) => [t * St(i * 0.45), s], rt = {
  sphere: { a: ["orb", [1, 1, 1], 6e4], taille: 1.5, zoom: 1, pose: (t) => [t * 0.16, 0.25] },
  bougie: { a: ["candle"], taille: 2.9, zoom: 1.05, amb: 0.3, pose: (t) => [t * 0.12, 0.2] },
  ampoule: { a: ["bulb"], taille: 3.1, zoom: 1.05, pose: nt(0.5, 0.12) },
  question: { a: ["ask"], taille: 3, zoom: 0.95, pose: nt(0.5) },
  code: { a: ["relief", "{}", [0.5, 0.72, 1]], taille: 3.4, zoom: 0.95, amb: 0.3, pose: nt(0.5) },
  crayon: { a: ["pencil"], taille: 2.4, zoom: 1.15, amb: 0.4, pose: nt(0.5) },
  lune: { a: ["moon"], taille: 4, zoom: 1, amb: 0.06, pose: (t) => [t * 0.06, 0.1] },
  voiture: { a: ["car", [0.86, 0.1, 0.12]], taille: 3, zoom: 1.25, amb: 0.28, pose: (t) => [t * 0.3 - 2.5, 0.22] },
  orage: { a: ["sky", "orage"], taille: 3.2, zoom: 1.1, amb: 0.42, pose: nt(0.25) },
  vinyle: { a: ["vinyl"], taille: 3.6, zoom: 1.1, amb: 0.4, pose: (t) => [-t * 1.6, 0.92] },
  gateau: { a: ["cake", 8], taille: 3.1, zoom: 1.1, amb: 0.42, pose: (t) => [t * 0.16, 0.34] }
}, ut = ["sphere", "bougie", "ampoule", "question", "code", "crayon", "lune", "voiture"], pt = { bougie: [1, 1], ampoule: [1, 1] }, Ft = `
attribute vec3 pa,na,ca,pb,nb,cb; attribute vec4 ra,rb; varying vec4 v;
uniform vec4 oa,ob; uniform vec3 souris; uniform vec2 ecran,mid; uniform float t,u,unit,px;
void pose(vec3 p,vec3 n,vec3 c,vec4 r,vec4 o,out vec3 q,out vec4 col){
  float k=r.w,a=1.,lit=o.z,fl=step(.5,k)*step(k,1.5); q=p; vec3 m=n;
  q.x+=fl*(sin(t*5.+p.y*5.)*.035+sin(t*11.+p.y*9.)*.014)*r.y*r.y*2.; q.y+=fl*(r.y*.05*sin(t*7.3)+(1.-lit)*(.2+r.x*.5)); q.x+=fl*(1.-lit)*(r.z-.5)*.5; a*=mix(1.,lit,fl);
  float cy=cos(o.x),sy=sin(o.x),cx=cos(o.y),sx=sin(o.y);
  q=vec3(cy*q.x+sy*q.z,q.y,cy*q.z-sy*q.x); m=vec3(cy*m.x+sy*m.z,m.y,cy*m.z-sy*m.x);
  q=vec3(q.x,cx*q.y-sx*q.z,sx*q.y+cx*q.z); m=vec3(m.x,cx*m.y-sx*m.z,sx*m.y+cx*m.z);
  float face=smoothstep(-.02,.22,m.z),lum=o.w+(1.08-o.w)*max(dot(normalize(m),vec3(-.48,.56,.67)),0.);
  if(k<.5){a*=face;c*=lum;} else if(k>1.5&&k<2.5)a*=r.y*(.62+.38*q.z); else if(k>2.5&&k<3.5)c*=.72+.34*lum;
  else if(k>3.5&&k<4.5){a*=mix(.3,1.,face)*mix(.6,1.,lit);c=mix(vec3(.5,.5,.52),c,lit)*(.5+.6*lum);}
  else if(k>4.5&&k<5.5){a*=face;c=mix(vec3(.4,.37,.35),c,lit);}
  else if(k>5.5){float s=fract(t*(.2+1.1*r.y)+r.x);q.y-=s*1.05;a*=smoothstep(0.,.12,s)*smoothstep(1.,.8,s);}
  float w=step(.975,r.z)*step(k,.2)*step(0.,-p.y),s=fract(t*.09+r.x); q+=vec3((r.x-.5)*.5,-.55,0.)*w*s; a*=1.-w*s;
  col=vec4(c,a);
}
void main(){
  vec3 qa,qb; vec4 ka,kb; pose(pa,na,ca,ra,oa,qa,ka); pose(pb,nb,cb,rb,ob,qb,kb);
  float g=ra.z, e=smoothstep(0.,1.,clamp(u*1.55-g*.55,0.,1.)), arc=sin(3.14159*e);
  // En route, chaque grain fait un détour : le nuage s'ouvre puis se referme sur le nouvel objet
  vec3 d=vec3(fract(g*17.31)-.5,fract(g*91.7)-.5,fract(g*43.1)-.5);
  float w=arc*2.4; vec3 q=mix(qa,qb,e)+d*arc*1.9; q.xz=mat2(cos(w),sin(w),-sin(w),cos(w))*q.xz;
  vec4 col=mix(ka,kb,e); if(ka.a<.02)col.rgb=kb.rgb; else if(kb.a<.02)col.rgb=ka.rgb; col.a*=1.-.3*arc;
  vec2 at=mid+q.xy*unit*(1.+q.z*.1), ec=at-souris.xy; float l=length(ec)+1.;
  at+=ec/l*souris.z*exp(-l*l/(unit*unit*.09));
  gl_Position=vec4(at/ecran*2.-1.,0.,1.); gl_PointSize=px*(.8+.75*rb.z)*(1.+q.z*.18); v=col;
}`, jt = `precision mediump float; varying vec4 v;
void main(){float a=v.a*smoothstep(.55,.3,length(gl_PointCoord-.5)); gl_FragColor=vec4(v.rgb*a,a);}`, mt = {};
function kt(t) {
  if (mt[t]) return mt[t];
  const { data: s, count: i } = Rt(...rt[t].a), o = new Float32Array(tt * 13), n = i / tt;
  for (let c = 0; c < tt; c += 1) {
    const u = (n >= 1 ? Math.floor(c * n) : c % i) * 13;
    o.set(s.subarray(u, u + 13), c * 13);
  }
  for (let c = tt - 1; c > 0; c -= 1) {
    const u = Math.floor(Math.random() * (c + 1)) * 13, l = c * 13;
    for (let m = 0; m < 13; m += 1) {
      const r = o[l + m];
      o[l + m] = o[u + m], o[u + m] = r;
    }
  }
  const f = d.createBuffer();
  return d.bindBuffer(d.ARRAY_BUFFER, f), d.bufferData(d.ARRAY_BUFFER, o, d.STATIC_DRAW), mt[t] = f;
}
let D;
if (d) {
  const t = d.createProgram();
  for (const [s, i] of [[d.VERTEX_SHADER, Ft], [d.FRAGMENT_SHADER, jt]]) {
    const o = d.createShader(s);
    d.shaderSource(o, i), d.compileShader(o), d.attachShader(t, o);
  }
  ["pa", "na", "ca", "ra", "pb", "nb", "cb", "rb"].forEach((s, i) => d.bindAttribLocation(t, i, s)), d.linkProgram(t), d.useProgram(t), D = Object.fromEntries(["oa", "ob", "souris", "ecran", "mid", "t", "u", "unit", "px"].map((s) => [s, d.getUniformLocation(t, s)]));
  for (let s = 0; s < 8; s += 1) d.enableVertexAttribArray(s);
  d.enable(d.BLEND), d.blendFunc(d.ONE, d.ONE_MINUS_SRC_ALPHA);
}
const xt = (t, s) => {
  d.bindBuffer(d.ARRAY_BUFFER, kt(t)), [[3, 0], [3, 12], [3, 24], [4, 36]].forEach(([i, o], n) => d.vertexAttribPointer(s + n, i, d.FLOAT, !1, 52, o));
}, H = { x: -9999, y: -9999, force: 0, voulue: 0 }, Y = { de: "voiture", vers: "voiture", t0: -9999 }, ct = (t, s, i) => t + (s - t) * i;
function yt(t, s) {
  const i = innerWidth, o = innerHeight, n = rt[t], f = i <= 800;
  return s === 0 ? { x: i / 2, y: o * (f ? 0.43 : 0.47), unit: J(i * (f ? 0.36 : 0.2), o * 0.3) } : f ? { x: i / 2, y: o * 0.32, unit: J(i * 0.36, o * 0.2) * n.zoom } : { x: i * 0.7, y: o * 0.48, unit: J(i * 0.19, o * 0.35) * n.zoom };
}
let vt = 0;
function Lt(t) {
  vt = 0;
  const s = innerHeight, i = zt.getBoundingClientRect().bottom, o = Pt.getBoundingClientRect(), n = i < 0 && o.top < s;
  if (W.hidden = i < 0 && !n, W.hidden || document.hidden) return;
  const f = ot.matches ? 2 : t / 1e3;
  let c = 0;
  for (; c < ft.length - 1 && ft[c + 1].getBoundingClientRect().top <= 1; ) c += 1;
  const u = ft[c + 1];
  let l = u ? lt(0, J(1, (1 - u.getBoundingClientRect().top / s - 0.06) / 0.88)) : 0;
  const m = (T) => T === ut.length - 1 ? Y.vers : ut[T];
  let r = m(c), p = u ? m(c + 1) : r, e = c, v = u ? c + 1 : c;
  const h = ot.matches ? 1 : J(1, (t - Y.t0) / 1100);
  !u && h < 1 && (r = Y.de, p = Y.vers, l = h), ot.matches && (l = l < 0.5 ? 0 : 1), n && (r = p = "sphere", l = 0);
  const b = n ? { x: innerWidth * (it.matches ? 0.5 : 0.76), y: o.top + o.height * (it.matches ? 0.8 : 0.5), unit: J(innerWidth * (it.matches ? 0.5 : 0.24), s * 0.36) } : yt(r, e), g = n ? b : yt(p, v), x = l * l * (3 - 2 * l), q = [rt[r], rt[p]], E = ct(b.x, g.x, x), S = ct(b.y, g.y, x) - (n ? 0 : lt(0, s - i)), z = ct(b.unit, g.unit, x);
  for (const T of Object.values(pt)) T[0] += (T[1] - T[0]) * (ot.matches ? 1 : 0.09);
  H.force += (H.voulue - H.force) * 0.12;
  const w = Math.round(innerWidth * $), A = Math.round(s * $);
  (W.width !== w || W.height !== A) && (W.width = w, W.height = A), W.classList.toggle("inverse", !n && c === 0 && l < 0.1), xt(r, 0), xt(p, 4), d.viewport(0, 0, w, A), d.clearColor(0, 0, 0, 0), d.clear(d.COLOR_BUFFER_BIT), [[D.oa, r, q[0]], [D.ob, p, q[1]]].forEach(([T, B, U]) => {
    const [Q, I] = U.pose(f);
    d.uniform4f(T, Q, I, pt[B]?.[0] ?? 1, U.amb ?? 0.2);
  }), d.uniform2f(D.ecran, w, A), d.uniform2f(D.mid, E * $, A - S * $), d.uniform3f(D.souris, H.x * $, A - H.y * $, H.force * z * 0.28 * $), d.uniform1f(D.t, f % 1e3), d.uniform1f(D.u, l), d.uniform1f(D.unit, z * $), d.uniform1f(D.px, lt(1, z / _t(tt) * ct(q[0].taille, q[1].taille, x)) * $), d.drawArrays(d.POINTS, 0, tt), ot.matches || V();
}
const V = () => {
  vt || (vt = requestAnimationFrame(Lt));
};
d ? (addEventListener("scroll", V, { passive: !0 }), addEventListener("resize", V), document.addEventListener("visibilitychange", V), addEventListener("pointermove", (t) => {
  t.pointerType === "mouse" && (H.x = t.clientX, H.y = t.clientY, H.voulue = 1);
}, { passive: !0 }), document.documentElement.addEventListener("pointerleave", () => {
  H.voulue = 0;
}), document.querySelectorAll("[data-lumiere]").forEach((t) => t.addEventListener("click", () => {
  const s = pt[t.dataset.lumiere];
  t.dataset.lumiere === "bougie" ? (s[1] = 0, setTimeout(() => {
    s[1] = 1, V();
  }, 450)) : (s[1] = 1 - s[1], t.setAttribute("aria-pressed", String(!s[1]))), V();
})), document.querySelectorAll("[data-objet]").forEach((t) => t.addEventListener("click", () => {
  t.dataset.objet !== Y.vers && (Object.assign(Y, { de: Y.vers, vers: t.dataset.objet, t0: performance.now() }), t.closest("section").dataset.fond = t.dataset.objet, document.querySelectorAll("[data-objet]").forEach((s) => s.setAttribute("aria-pressed", String(s === t))), V());
})), V(), (async () => {
  for (const t of [...ut, "orage", "vinyle", "gateau"])
    await new Promise((s) => setTimeout(s, 140)), kt(t);
})()) : document.documentElement.classList.add("sans-gl");
