// Orbe WebGL et constellation, repris d'une maquette.
const $ = (id) => document.getElementById(id);
// Les animations restent actives même si Windows les coupe (« Afficher les animations » désactivé sur ce PC) :
// Elles restent voulues pour l'orbe. Pour suivre Windows à nouveau : matchMedia('(prefers-reduced-motion: reduce)').matches
const calme = false;

// nom, couleur, routine : jours (0 = dimanche), heure, minute
export const BOTS = [
  ['Brief du matin','#ff8a1f',[1,2,3,4,5],7,15],
  ['Coach révisions','#ff5a3d',[1,2,3,4],17,0],
  ['Atelier code','#ff2d78'],
  ['Atelier sites','#e32bb4',[0],18,0],
  ['Anglais','#b62ce8',[3],18,0],
  ['Veille IA','#9b2cff',[6],10,0],
  ['Idées de projets','#6b6cff'],
  ['Chef d’orchestre','#3fd0c9',[0,1,2,3,4,5,6],19,0],
];
/* ---------- orbe (WebGL) ---------- */
const gl = $('gl').getContext('webgl');
const fs = `precision highp float;uniform vec2 res,c;uniform float r,t,e,clair;
float h(vec3 p){return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453);}
float n(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
float f(vec3 p){return .65*n(p)+.35*n(p*2.2+7.);}
void main(){
 vec2 p=(gl_FragCoord.xy-vec2(c.x*res.x,(1.-c.y)*res.y))/(r*res.y);
 float a=atan(p.y,p.x), d=length(p);
 vec2 u=vec2(cos(a),sin(a));
 float bord=1.+e*((n(vec3(u*1.8,t*1.7))-.5)*.17+(n(vec3(u*4.,t*2.6))-.5)*.05);
 float q=d/bord;
 float dehors=max(q-1.,0.);
 vec3 teinte=mix(vec3(.62,.1,.95),vec3(1.,.14,.4),.5+.5*sin(a*1.+t*.8));
 vec3 fond=vec3(.031,.024,.047)+teinte*(exp(-dehors*5.)*(.5+.18*e)+exp(-dehors*1.5)*.13);
 fond=mix(fond,mix(vec3(.965,.95,.98),teinte,exp(-dehors*5.)*(.28+.1*e)+exp(-dehors*1.5)*.06),clair);
 if(q>=1.06){gl_FragColor=vec4(fond,1.);return;}  // hors de l'orbe : le mélange final donne exactement ce fond, on évite tout le bruit
 float z=sqrt(max(0.,1.-q*q));
 vec3 s=vec3(p/bord,z)*.72;
 vec3 w=vec3(f(s+vec3(0,t*.55,0)),f(s+vec3(5,0,t*.45)),f(s+vec3(t*.4,9,0)))-.5;
 float m=f(s*1.1+w*1.5+t*.22), k=f(s*1.3-w*1.2-t*.3), l=f(s*.9+w*1.1+vec3(3,t*.35,1));
 vec3 col=vec3(1.,.18,.56);
 col=mix(col,vec3(.55,.07,.86),smoothstep(.44,.62,m));
 col=mix(col,vec3(.96,.07,.27),smoothstep(.52,.72,k));
 col=mix(col,vec3(1.,.54,.14),smoothstep(.6,.78,l));
 col+=vec3(.22,.1,.18)*pow(max(0.,1.-length(p/bord-vec2(-.25,.3))),2.);
 col+=vec3(.25,.05,.2)*pow(1.-z,3.);
 gl_FragColor=vec4(mix(col,fond,smoothstep(.93,1.06,q)),1.);
}`;
const U = {};
if (gl) {
  const prog = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0,1);}'],[gl.FRAGMENT_SHADER,fs]]) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s));
    gl.attachShader(prog, s);
  }
  gl.linkProgram(prog); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,3,-1,-1,3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
  for (const k of ['res','c','r','t','e','clair']) U[k] = gl.getUniformLocation(prog, k);
}

/* ---------- boucle : l'orbe et la constellation ---------- */
export const VUES = {repos:{y:.45, r:.075, net:0}, grand:{y:.45, r:.14, net:0}, reseau:{y:.49, r:.1, net:1}, haut:{y:.11, r:.052, net:0}};
const net = $('net'), ctx = net.getContext('2d');
export const anim = {vue: VUES.repos, etat: 'repos', mot: 0, naissance: 0, actif: 0};
let y = .45, r = .004, vr = 0, e = .4, reseau = 0, temps = 0, avant = 0;
const borne = x => Math.min(1, Math.max(0, x));
const bez = (p0, p1, p2, p3, t) => { const s = 1-t; return s*s*s*p0 + 3*s*s*t*p1 + 3*s*t*t*p2 + t*t*t*p3; };

// un fil qui pousse de (x0,y0) à (x1,y1), un peu ondulant
function fil(x0, y0, x1, y1, p, phase) {
  const dx = x1-x0, dy = y1-y0, v = Math.sin(temps*1.4 + phase)*.14;
  const ax = x0 + dx*.35 - dy*(.16+v), ay = y0 + dy*.35 + dx*(.16+v), bx = x0 + dx*.7 + dy*(.1+v), by = y0 + dy*.7 - dx*(.1+v);
  let px = x0, py = y0;
  ctx.beginPath(); ctx.moveTo(x0, y0);
  for (let i = 1; i <= 18; i++) { px = bez(x0,ax,bx,x1,p*i/18); py = bez(y0,ay,by,y1,p*i/18); ctx.lineTo(px, py); }
  ctx.stroke();
  return [px, py];
}
const point = (x, y, rayon, coul) => { ctx.fillStyle = coul; ctx.shadowColor = coul; ctx.shadowBlur = 12; ctx.beginPath(); ctx.arc(x, y, rayon, 0, 7); ctx.fill(); ctx.shadowBlur = 0; };

function constellation(cx, cy, R, W, H) {
  const age = (performance.now() - anim.naissance) / 1000, ecart = 1 + (1-reseau)*.5;
  const rx = Math.min(W*.3, H*.42), ry = H*.27;
  ctx.font = '700 11px "Segoe UI",sans-serif'; ctx.letterSpacing = '1.6px';
  BOTS.forEach(([nom, coul], i) => {
    const a = i / BOTS.length * Math.PI*2 - Math.PI/2 + .2 + Math.sin(temps*.4+i)*.03;
    const apparu = borne(age*2.6 - i*.75), pousse = borne(age*1.5 - i*.42 - .2);
    const bx = cx + Math.cos(a)*rx*ecart, by = cy + Math.sin(a)*ry*ecart;
    ctx.globalAlpha = reseau * apparu;
    ctx.fillStyle = coul; ctx.textAlign = Math.cos(a) > .3 ? 'left' : Math.cos(a) < -.3 ? 'right' : 'center';
    ctx.fillText(nom.toUpperCase(), bx + Math.cos(a)*16, by + Math.sin(a)*18 + 4);
    if (!pousse) return;
    ctx.strokeStyle = coul + '99'; ctx.lineWidth = 1;
    for (let j = -1; j <= 1; j++) { // trois pointes en éventail
      const ang = a + j*.17, k = j ? .76 : .9;
      const tx = cx + Math.cos(ang)*rx*k*ecart, ty = cy + Math.sin(ang)*ry*k*ecart;
      const [px, py] = fil(cx + Math.cos(a)*R*.96, cy + Math.sin(a)*R*.96, tx, ty, pousse, i*2 + j);
      point(px, py, (j ? 1.9 : 3) + anim.mot*1.4*pousse, coul);
      if (pousse === 1) { // une impulsion remonte vers l'orbe
        const f = 1 - (temps*.45 + i*.13 + j*.2) % 1;
        point(cx + (tx-cx)*f, cy + (ty-cy)*f, 1, '#ffffffaa');
      }
    }
  });
  ctx.globalAlpha = 1;
}

// ce que fait JARVIS se voit autour de l'orbe : il écoute (ondes), réfléchit (points qui tournent), parle (barres)
function halos(cx, cy, R) {
  ctx.lineCap = 'round';
  if (anim.etat === 'ecoute') {
    for (let i = 0; i < 3; i++) {
      const p = (temps*.45 + i/3) % 1;
      ctx.globalAlpha = (1-p)*.55; ctx.strokeStyle = '#ff2d78'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(cx, cy, R*(1.12 + p*1.1), 0, 7); ctx.stroke();
    }
  } else if (anim.etat === 'reflechit') {
    for (let i = 0; i < 22; i++) {
      const a = temps*2.2 + i*.16, pente = Math.sin(a)*.34;
      ctx.globalAlpha = 1 - i/23;
      point(cx + Math.cos(a)*R*1.5, cy + pente*R*1.5, 3.2 - i*.11, i < 11 ? '#ff8a1f' : '#9b2cff');
    }
  } else {
    ctx.lineWidth = 3;
    for (let i = 0; i < 64; i++) {
      const a = i/64*Math.PI*2, h = (.06 + Math.abs(Math.sin(temps*5 + i*.7)*Math.sin(temps*2.3 + i*.23)) * (.12 + anim.mot*.35)) * R;
      ctx.globalAlpha = .7; ctx.strokeStyle = i % 3 === 0 ? '#9b2cff' : i % 3 === 1 ? '#ff2d78' : '#ff8a1f';
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a)*R*1.16, cy + Math.sin(a)*R*1.16); ctx.lineTo(cx + Math.cos(a)*(R*1.16 + h), cy + Math.sin(a)*(R*1.16 + h)); ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

function dessine(ms) {
  // au repos : 20 images/s, puis 8 après 3 min, pour laisser la carte graphique au jeu
  if (anim.vue === VUES.repos && anim.etat === 'repos' && ms - avant < (ms - anim.actif > 180000 ? 125 : 50)) return requestAnimationFrame(dessine);
  const dt = Math.min(ms - avant, 50) / 1000; avant = ms;
  e += ({repos:.45, ecoute:.9, reflechit:.75, parle:1}[anim.etat] + anim.mot*1.1 - e) * .18; anim.mot *= .9;
  temps += dt * (calme ? .2 : .5 + e*.8);
  y += (anim.vue.y - y) * .065; reseau += (anim.vue.net - reseau) * .06;
  vr += (anim.vue.r*(1 + anim.mot*.13) - r) * .085; vr *= .79; r += vr; // ressort
  const W = innerWidth, H = innerHeight, dpr = Math.min(devicePixelRatio, 1.5, Math.sqrt(3e6 / (W * H)));   // 3 millions de pixels au plus : l'écran 4K ne coûte plus 4 fois plus
  const lw = Math.round(W*dpr), lh = Math.round(H*dpr);
  for (const c of [$('gl'), net]) if (c.width !== lw || c.height !== lh) { c.width = lw; c.height = lh; }
  const x = .5 + (calme ? 0 : Math.sin(temps*.8)*.004), yy = y + (calme ? 0 : Math.sin(temps*1.2)*.008);
  if (gl) {
    gl.viewport(0,0,lw,lh);
    gl.uniform2f(U.res, lw, lh); gl.uniform2f(U.c, x, yy); gl.uniform1f(U.r, Math.max(r,.001));
    gl.uniform1f(U.t, temps); gl.uniform1f(U.e, calme ? 0 : e);
    gl.uniform1f(U.clair, document.documentElement.classList.contains('clair') ? 1 : 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  ctx.setTransform(dpr,0,0,dpr,0,0); ctx.clearRect(0,0,W,H);
  if (reseau > .02) constellation(x*W, yy*H, r*H, W, H);
  if (!calme && anim.etat !== 'repos') halos(x*W, yy*H, r*H);
  requestAnimationFrame(dessine);
}
requestAnimationFrame(dessine);

