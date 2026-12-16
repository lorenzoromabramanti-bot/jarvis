// Le vrai orbe de JARVIS (même dessin que frontend/src/orbe/dessin.js), les langues et la démo.
const $ = (id) => document.getElementById(id);
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const borne = (x) => Math.min(1, Math.max(0, x));

/* ---------- langues ---------- */
let langue = "en";
const t = (cle) => T[cle][LANGUES.indexOf(langue)];
const lien = (url, texte) => `<a href="${url}">${texte}</a>`;
function traduire(l) {
  langue = LANGUES.includes(l) ? l : "en";
  document.documentElement.lang = { zh: "zh-CN", pt: "pt-BR" }[langue] || langue;
  document.querySelectorAll("[data-i18n]").forEach((e) => { e.textContent = t(e.dataset.i18n); });
  $("saisie").elements.q.placeholder = t("d_saisie");
  $("voix").textContent = t(voixActive ? "d_voix_on" : "d_voix");
  $("credits").innerHTML = t("credits")
    .replace("{t}", lien("https://techenclair.fr", "J.A.R.V.I.S. v9 — TechEnClair"))
    .replace("{o}", lien("https://github.com/jincocodev/openclaw-jarvis-ui", "openclaw-jarvis-ui"))
    .replace("{f}", lien("https://codepen.io/filipz/pen/yyyRgry", "Three.js Orb Visualizer"));
  $("langue").value = langue;
  $("panneau").replaceChildren();
  $("dit").textContent = t("r_accueil");
  try { localStorage.setItem("jarvis-langue", langue); } catch { /* stockage refusé */ }
}
function langueVoulue() {
  const q = new URLSearchParams(location.search).get("lang");
  if (LANGUES.includes(q)) return q;
  try { const m = localStorage.getItem("jarvis-langue"); if (LANGUES.includes(m)) return m; } catch { /* idem */ }
  const n = (navigator.language || "en").slice(0, 2);
  return LANGUES.includes(n) ? n : "en";
}

/* ---------- démo ---------- */
let voixActive = false;
let etat = "repos";
let minuterie = 0;
const el = (balise, classe, texte) => {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  if (texte !== undefined) e.textContent = texte;
  return e;
};
const tuiles = (paires) => {
  const boite = el("div", "tuiles");
  for (const [grand, petit] of paires) { const x = el("div", "tuile", grand); x.append(el("small", "", petit)); boite.append(x); }
  return boite;
};
function dire(texte, duree = 2200) {
  $("dit").textContent = texte;
  etat = "parle";
  clearTimeout(minuterie);
  minuterie = setTimeout(() => { etat = "repos"; }, duree);
  if (voixActive && window.speechSynthesis) {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(texte);
    u.lang = document.documentElement.lang;
    speechSynthesis.speak(u);
  }
}
const SCENES = {
  meteo() {
    const courbe = document.createElement("div");
    courbe.style.width = "100%";
    courbe.innerHTML = '<svg viewBox="0 0 560 70" width="100%" aria-hidden="true"><defs><linearGradient id="g"><stop stop-color="#8b2cf5"/><stop offset=".55" stop-color="#ff2d7a"/><stop offset="1" stop-color="#ff8a1e"/></linearGradient></defs><path d="M4 58C60 56 70 44 120 42S200 24 260 22S340 8 390 12S470 34 556 48" fill="none" stroke="url(#g)" stroke-width="3" stroke-linecap="round"/></svg>';
    return [[el("div", "enorme", "14°"), courbe, tuiles([["9° / 17°", "min / max"], ["20 %", t("pluie")]])], t("r_meteo")];
  },
  musique() {
    const egal = el("div", "egal");
    for (let i = 0; i < 24; i++) { const b = el("i"); b.style.setProperty("--i", i); egal.append(b); }
    return [[egal, tuiles([[t("morceau"), "JARVIS"]])], t("r_musique")];
  },
  maison() {
    const boite = el("div", "tuiles");
    for (const [cle, on] of [["salon", true], ["volet", false], ["prise", false]]) {
      const b = el("button", "tuile", t(cle));
      const s = el("small", "", t(on ? "r_allume" : "r_eteint"));
      b.type = "button"; b.setAttribute("aria-pressed", on); b.append(s);
      b.onclick = () => {
        const neuf = b.getAttribute("aria-pressed") !== "true";
        b.setAttribute("aria-pressed", neuf);
        s.textContent = t(neuf ? "r_allume" : "r_eteint");
        dire(`${t(cle)} : ${s.textContent}`, 1200);
      };
      boite.append(b);
    }
    return [[boite], t("r_maison")];
  },
  agenda: () => [[tuiles([[t("ev1"), "08:00"], [t("ev2"), "16:30"], [t("ev3"), "18:00"]])], t("r_agenda")],
  heure() {
    const h = new Date().toLocaleTimeString(document.documentElement.lang, { hour: "2-digit", minute: "2-digit" });
    return [[el("div", "enorme", h)], `${t("r_heure")} ${h}`];
  },
  promesse: () => [[tuiles([[t("d_promesse"), "20:00"]])], t("r_promesse")],
  theme() { document.documentElement.classList.toggle("clair"); return [[], t("r_theme")]; },
};
// Mots reconnus quand on écrit, dans les six langues (sans accents).
const MOTS = [
  ["meteo", /meteo|weather|temps fait|tiempo|天气|मौसम|tempo/], ["musique", /musi|音乐|संगीत/],
  ["maison", /appareil|lumiere|light|device|aparato|luz|灯|设备|लाइट|उपकरण|aparelho/], ["agenda", /agenda|devoir|homework|日程|कार्यक्रम/],
  ["heure", /heure|time|hora|几点|बजे/], ["promesse", /je ferai|i'?ll |hare |vou fazer|我今晚|करूँगा/], ["theme", /clair|sombre|light mode|dark|claro|oscuro|escuro/],
];
function calcul(q) {
  const m = q.replace(/,/g, ".").match(/(-?\d+(?:\.\d+)?)\s*([+\-*/x×÷])\s*(\d+(?:\.\d+)?)/);
  if (!m) return null;
  const a = Number(m[1]); const b = Number(m[3]);
  const r = { "+": a + b, "-": a - b, "*": a * b, x: a * b, "×": a * b, "/": a / b, "÷": a / b }[m[2]];
  return Number.isFinite(r) ? [`${m[1]} ${m[2]} ${m[3]}`, String(Math.round(r * 1e6) / 1e6)] : null;
}
function repondre(nom, texte) {
  const somme = texte ? calcul(texte) : null;
  etat = "reflechit";
  clearTimeout(minuterie);
  $("panneau").replaceChildren();
  $("dit").textContent = texte || t("d_" + nom);
  minuterie = setTimeout(() => {
    if (somme) { $("panneau").replaceChildren(el("div", "enorme", somme[1])); dire(`${somme[0]} = ${somme[1]}`); return; }
    if (!nom) { dire(t("r_inconnu")); return; }
    const [contenu, phrase] = SCENES[nom]();
    $("panneau").replaceChildren(...contenu);
    dire(phrase);
  }, 650);
}

document.querySelectorAll("[data-cmd]").forEach((b) => { b.onclick = () => repondre(b.dataset.cmd); });
$("saisie").onsubmit = (ev) => {
  ev.preventDefault();
  const champ = ev.target.elements.q;
  const q = champ.value.trim();
  if (!q) return;
  champ.value = "";
  const simple = q.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  repondre((MOTS.find(([, re]) => re.test(simple)) || [""])[0], q);
};
$("voix").onclick = () => {
  voixActive = !voixActive;
  $("voix").textContent = t(voixActive ? "d_voix_on" : "d_voix");
  $("voix").setAttribute("aria-pressed", voixActive);
  if (voixActive) dire(t("r_accueil")); else window.speechSynthesis?.cancel();
};
$("langue").onchange = (ev) => traduire(ev.target.value);

/* ---------- orbe ---------- */
const gl = $("gl").getContext("webgl");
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
 vec3 fond=vec3(.031,.024,.051)+teinte*(exp(-dehors*5.)*(.5+.18*e)+exp(-dehors*1.5)*.13);
 fond=mix(fond,mix(vec3(.965,.949,.98),teinte,exp(-dehors*5.)*(.28+.1*e)+exp(-dehors*1.5)*.06),clair);
 if(q>=1.06){gl_FragColor=vec4(fond,1.);return;}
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
  for (const [type, src] of [[gl.VERTEX_SHADER, "attribute vec2 a;void main(){gl_Position=vec4(a,0,1);}"], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s));
    gl.attachShader(prog, s);
  }
  gl.linkProgram(prog); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  for (const k of ["res", "c", "r", "t", "e", "clair"]) U[k] = gl.getUniformLocation(prog, k);
} else document.documentElement.classList.add("sans-gl");

const halos = $("halos");
const ctx = halos.getContext("2d");
const ancres = [...document.querySelectorAll(".ancre")];
let x = 0.5, y = 0.3, r = 0.001, e = 0.45, temps = 0, avant = 0;

// L'orbe va se poser sur l'emplacement le plus visible ; sans emplacement à l'écran, il se retire.
function cible() {
  let mieux = null, vu = 0;
  for (const a of ancres) {
    const b = a.getBoundingClientRect();
    const part = borne((Math.min(b.bottom, innerHeight) - Math.max(b.top, 0)) / b.height);
    if (part > vu) { vu = part; mieux = b; }
  }
  if (!mieux) return { x: 0.5, y: -0.2, r: 0.001 };
  return { x: (mieux.left + mieux.width / 2) / innerWidth, y: (mieux.top + mieux.height / 2) / innerHeight, r: (mieux.width * 0.4) / innerHeight };
}
function anneau(cx, cy, R) {
  if (etat === "reflechit") {
    for (let i = 0; i < 22; i++) {
      const a = temps * 4 + i * 0.16;
      ctx.globalAlpha = 1 - i / 23; ctx.fillStyle = i < 11 ? "#ff8a1f" : "#9b2cff";
      ctx.beginPath(); ctx.arc(cx + Math.cos(a) * R * 1.5, cy + Math.sin(a) * 0.34 * R * 1.5, 3.2 - i * 0.11, 0, 7); ctx.fill();
    }
  } else if (etat === "parle") {
    ctx.lineWidth = 3;
    for (let i = 0; i < 64; i++) {
      const a = (i / 64) * Math.PI * 2;
      const h = (0.06 + Math.abs(Math.sin(temps * 8 + i * 0.7) * Math.sin(temps * 3.7 + i * 0.23)) * 0.22) * R;
      ctx.globalAlpha = 0.75; ctx.strokeStyle = ["#9b2cff", "#ff2d78", "#ff8a1f"][i % 3];
      ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * R * 1.16, cy + Math.sin(a) * R * 1.16);
      ctx.lineTo(cx + Math.cos(a) * (R * 1.16 + h), cy + Math.sin(a) * (R * 1.16 + h)); ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}
function dessine(ms) {
  requestAnimationFrame(dessine);
  const c = cible();
  const immobile = etat === "repos" && Math.abs(c.y - y) < 0.002 && Math.abs(c.r - r) < 0.002;
  if (immobile && ms - avant < (r < 0.01 ? 250 : 45)) return;   // au repos : 20 images/s, 4 si l'orbe est hors de vue
  const dt = Math.min(ms - avant, 50) / 1000; avant = ms;
  e += ({ repos: 0.45, reflechit: 0.75, parle: 1 }[etat] - e) * 0.15;
  temps += dt * (calme ? 0.1 : 0.5 + e * 0.8);
  x += (c.x - x) * 0.14; y += (c.y - y) * 0.14; r += (c.r - r) * 0.12;
  const L = halos.clientWidth, H = halos.clientHeight;
  const dpr = Math.min(devicePixelRatio, 1.5, Math.sqrt(2e6 / (L * H)));
  const lw = Math.round(L * dpr), lh = Math.round(H * dpr);
  for (const toile of [$("gl"), halos]) if (toile.width !== lw || toile.height !== lh) { toile.width = lw; toile.height = lh; }
  if (gl) {
    gl.viewport(0, 0, lw, lh);
    gl.uniform2f(U.res, lw, lh); gl.uniform2f(U.c, x, y); gl.uniform1f(U.r, Math.max(r, 0.001));
    gl.uniform1f(U.t, temps); gl.uniform1f(U.e, calme ? 0 : e);
    gl.uniform1f(U.clair, document.documentElement.classList.contains("clair") ? 1 : 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, L, H);
  if (!calme && r > 0.02) anneau(x * L, y * H, r * H);
}

/* ---------- page ---------- */
const sombre = matchMedia("(prefers-color-scheme: light)");
document.documentElement.classList.toggle("clair", sombre.matches);
sombre.addEventListener("change", (ev) => document.documentElement.classList.toggle("clair", ev.matches));
const apparait = new IntersectionObserver((es) => es.forEach((en) => en.isIntersecting && en.target.classList.add("vu")), { threshold: 0.1 });
document.querySelectorAll(".monte").forEach((s) => apparait.observe(s));
addEventListener("scroll", () => {
  $("prog").style.width = `${(100 * scrollY) / Math.max(1, document.documentElement.scrollHeight - innerHeight)}%`;
}, { passive: true });
traduire(langueVoulue());
requestAnimationFrame(dessine);
