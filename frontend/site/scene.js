// Le site : un seul nuage de points qui passe d'un objet à l'autre pendant qu'on défile. Mêmes objets que
// l'interface « cartes » (src/cartes/points.js). Construit par « npm run demo » dans docs/scene.js.
import { calm, shape } from '../src/cartes/points.js';

const { min, max, sin, sqrt, exp } = Math;
const $ = (s) => document.querySelector(s);
const toile = $('#points'); const pile = $('#pile'); const adieu = $('.fin'); const cartes = [...pile.children];
const gl = toile.getContext('webgl', { alpha: true, antialias: false });
const petit = matchMedia('(max-width:800px)'); const N = petit.matches ? 52000 : 110000;
const DPR = min(devicePixelRatio || 1, 2);

// taille = grosseur des points, zoom = place prise, pose = [rotation, bascule] selon le temps
const lent = (a, b = 0.1) => (t) => [a * sin(t * 0.45), b];
const OBJETS = {
  sphere: { a: ['orb', [1, 1, 1], 60000], taille: 1.5, zoom: 1, pose: (t) => [t * 0.16, 0.25] },
  bougie: { a: ['candle'], taille: 2.9, zoom: 1.05, amb: 0.3, pose: (t) => [t * 0.12, 0.2] },
  ampoule: { a: ['bulb'], taille: 3.1, zoom: 1.05, pose: lent(0.5, 0.12) },
  question: { a: ['ask'], taille: 3, zoom: 0.95, pose: lent(0.5) },
  code: { a: ['relief', '{}', [0.5, 0.72, 1]], taille: 3.4, zoom: 0.95, amb: 0.3, pose: lent(0.5) },
  crayon: { a: ['pencil'], taille: 2.4, zoom: 1.15, amb: 0.4, pose: lent(0.5) },
  lune: { a: ['moon'], taille: 4, zoom: 1, amb: 0.06, pose: (t) => [t * 0.06, 0.1] },
  voiture: { a: ['car', [0.86, 0.1, 0.12]], taille: 3, zoom: 1.25, amb: 0.28, pose: (t) => [t * 0.3 - 2.5, 0.22] },
  orage: { a: ['sky', 'orage'], taille: 3.2, zoom: 1.1, amb: 0.42, pose: lent(0.25) },
  vinyle: { a: ['vinyl'], taille: 3.6, zoom: 1.1, amb: 0.4, pose: (t) => [-t * 1.6, 0.92] },
  gateau: { a: ['cake', 8], taille: 3.1, zoom: 1.1, amb: 0.42, pose: (t) => [t * 0.16, 0.34] },
};
const ORDRE = ['sphere', 'bougie', 'ampoule', 'question', 'code', 'crayon', 'lune', 'voiture'];
const lumieres = { bougie: [1, 1], ampoule: [1, 1] };       // [maintenant, voulu] : touchables

const SOMMET = `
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
}`;
const FRAGMENT = `precision mediump float; varying vec4 v;
void main(){float a=v.a*smoothstep(.55,.3,length(gl_PointCoord-.5)); gl_FragColor=vec4(v.rgb*a,a);}`;

/* ---------- préparation ---------- */
// Chaque objet est ramené à N points : le même grain existe donc dans tous les objets
const tampons = {};
function tampon(nom) {
  if (tampons[nom]) return tampons[nom];
  const { data, count } = shape(...OBJETS[nom].a); const d = new Float32Array(N * 13);
  const pas = count / N;
  for (let i = 0; i < N; i += 1) { const j = (pas >= 1 ? Math.floor(i * pas) : i % count) * 13; d.set(data.subarray(j, j + 13), i * 13); }
  for (let i = N - 1; i > 0; i -= 1) {                       // mélange : sinon le haut d'un objet devient toujours le haut du suivant
    const j = Math.floor(Math.random() * (i + 1)) * 13; const k = i * 13;
    for (let x = 0; x < 13; x += 1) { const y = d[k + x]; d[k + x] = d[j + x]; d[j + x] = y; }
  }
  const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW);
  return (tampons[nom] = b);
}
let U;
if (gl) {
  const prog = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, SOMMET], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); }
  ['pa', 'na', 'ca', 'ra', 'pb', 'nb', 'cb', 'rb'].forEach((a, i) => gl.bindAttribLocation(prog, i, a));
  gl.linkProgram(prog); gl.useProgram(prog);
  U = Object.fromEntries(['oa', 'ob', 'souris', 'ecran', 'mid', 't', 'u', 'unit', 'px'].map((x) => [x, gl.getUniformLocation(prog, x)]));
  for (let i = 0; i < 8; i += 1) gl.enableVertexAttribArray(i);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
}
const brancher = (nom, base) => {
  gl.bindBuffer(gl.ARRAY_BUFFER, tampon(nom));
  [[3, 0], [3, 12], [3, 24], [4, 36]].forEach(([n, o], i) => gl.vertexAttribPointer(base + i, n, gl.FLOAT, false, 52, o));
};

/* ---------- où l'on en est dans la page ---------- */
const souris = { x: -9999, y: -9999, force: 0, voulue: 0 };
const jeu = { de: 'voiture', vers: 'voiture', t0: -9999 };
const mixer = (a, b, k) => a + (b - a) * k;
function place(nom, i) {
  const L = innerWidth; const H = innerHeight; const o = OBJETS[nom]; const tel = L <= 800;
  if (i === 0) return { x: L / 2, y: H * (tel ? 0.43 : 0.47), unit: min(L * (tel ? 0.36 : 0.2), H * 0.3) };
  return tel ? { x: L / 2, y: H * 0.32, unit: min(L * 0.36, H * 0.2) * o.zoom } : { x: L * 0.7, y: H * 0.48, unit: min(L * 0.19, H * 0.35) * o.zoom };
}
let image = 0;
function dessiner(ms) {
  image = 0; const H = innerHeight; const fin = pile.getBoundingClientRect().bottom;
  // Après la pile, la toile se cache, puis la sphère revient pour la dernière section
  const bout = adieu.getBoundingClientRect(); const final = fin < 0 && bout.top < H;
  toile.hidden = fin < 0 && !final;
  if (toile.hidden || document.hidden) return;
  const t = calm.matches ? 2 : ms / 1000;
  let i = 0; while (i < cartes.length - 1 && cartes[i + 1].getBoundingClientRect().top <= 1) i += 1;
  const suivante = cartes[i + 1];
  let u = suivante ? max(0, min(1, (1 - suivante.getBoundingClientRect().top / H - 0.06) / 0.88)) : 0;
  const nomDe = (k) => (k === ORDRE.length - 1 ? jeu.vers : ORDRE[k]);
  let A = nomDe(i); let B = suivante ? nomDe(i + 1) : A; let ia = i; let ib = suivante ? i + 1 : i;
  const kj = calm.matches ? 1 : min(1, (ms - jeu.t0) / 1100);
  if (!suivante && kj < 1) { A = jeu.de; B = jeu.vers; u = kj; }
  if (calm.matches) u = u < 0.5 ? 0 : 1;
  if (final) { A = B = 'sphere'; u = 0; }
  const a = final ? { x: innerWidth * (petit.matches ? 0.5 : 0.76), y: bout.top + bout.height * (petit.matches ? 0.8 : 0.5), unit: min(innerWidth * (petit.matches ? 0.5 : 0.24), H * 0.36) } : place(A, ia); const b = final ? a : place(B, ib); const s = u * u * (3 - 2 * u); const o = [OBJETS[A], OBJETS[B]];
  const x = mixer(a.x, b.x, s); const y = mixer(a.y, b.y, s) - (final ? 0 : max(0, H - fin)); const unit = mixer(a.unit, b.unit, s);
  for (const l of Object.values(lumieres)) l[0] += (l[1] - l[0]) * (calm.matches ? 1 : 0.09);
  souris.force += (souris.voulue - souris.force) * 0.12;
  const w = Math.round(innerWidth * DPR); const h = Math.round(H * DPR);
  if (toile.width !== w || toile.height !== h) { toile.width = w; toile.height = h; }
  toile.classList.toggle('inverse', !final && i === 0 && u < 0.1);
  brancher(A, 0); brancher(B, 4);
  gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
  [[U.oa, A, o[0]], [U.ob, B, o[1]]].forEach(([loc, nom, c]) => { const [rot, tilt] = c.pose(t); gl.uniform4f(loc, rot, tilt, lumieres[nom]?.[0] ?? 1, c.amb ?? 0.2); });
  gl.uniform2f(U.ecran, w, h); gl.uniform2f(U.mid, x * DPR, h - y * DPR); gl.uniform3f(U.souris, souris.x * DPR, h - souris.y * DPR, souris.force * unit * 0.28 * DPR);
  gl.uniform1f(U.t, t % 1000); gl.uniform1f(U.u, u); gl.uniform1f(U.unit, unit * DPR);
  gl.uniform1f(U.px, max(1, unit / sqrt(N) * mixer(o[0].taille, o[1].taille, s)) * DPR);
  gl.drawArrays(gl.POINTS, 0, N);
  if (!calm.matches) relancer();
}
const relancer = () => { if (!image) image = requestAnimationFrame(dessiner); };

/* ---------- gestes ---------- */
if (gl) {
  addEventListener('scroll', relancer, { passive: true }); addEventListener('resize', relancer); document.addEventListener('visibilitychange', relancer);
  addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse') { souris.x = e.clientX; souris.y = e.clientY; souris.voulue = 1; } }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { souris.voulue = 0; });
  document.querySelectorAll('[data-lumiere]').forEach((b) => b.addEventListener('click', () => {
    const l = lumieres[b.dataset.lumiere];
    if (b.dataset.lumiere === 'bougie') { l[1] = 0; setTimeout(() => { l[1] = 1; relancer(); }, 450); }   // le minuteur repart : la flamme aussi
    else { l[1] = 1 - l[1]; b.setAttribute('aria-pressed', String(!l[1])); }
    relancer();
  }));
  document.querySelectorAll('[data-objet]').forEach((b) => b.addEventListener('click', () => {
    if (b.dataset.objet === jeu.vers) return;
    Object.assign(jeu, { de: jeu.vers, vers: b.dataset.objet, t0: performance.now() });
    b.closest('section').dataset.fond = b.dataset.objet;
    document.querySelectorAll('[data-objet]').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); relancer();
  }));
  relancer();
  // Les objets suivants, un par un, quand le navigateur souffle
  (async () => { for (const nom of [...ORDRE, 'orage', 'vinyle', 'gateau']) { await new Promise((f) => setTimeout(f, 140)); tampon(nom); } })();
} else document.documentElement.classList.add('sans-gl');
