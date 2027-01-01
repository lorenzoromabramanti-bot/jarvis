// Langues et petit compte à rebours. Les points sont dans scene.js, construit depuis frontend/site/scene.js.
const $ = (id) => document.getElementById(id);

let langue = "en";
const t = (cle) => T[cle][LANGUES.indexOf(langue)];
const lien = (url, texte) => `<a href="${url}">${texte}</a>`;
function traduire(l) {
  langue = LANGUES.includes(l) ? l : "en";
  document.documentElement.lang = { zh: "zh-CN", pt: "pt-BR" }[langue] || langue;
  document.querySelectorAll("[data-i18n]").forEach((e) => { e.textContent = t(e.dataset.i18n); });
  $("credits").innerHTML = t("credits")
    .replace("{t}", lien("https://techenclair.fr", "J.A.R.V.I.S. v9, TechEnClair"))
    .replace("{o}", lien("https://github.com/jincocodev/openclaw-jarvis-ui", "openclaw-jarvis-ui"))
    .replace("{f}", lien("https://codepen.io/filipz/pen/yyyRgry", "Three.js Orb Visualizer"));
  $("langue").value = langue;
  try { localStorage.setItem("jarvis-langue", langue); } catch { /* stockage refusé */ }
}
function langueVoulue() {
  const q = new URLSearchParams(location.search).get("lang");
  if (LANGUES.includes(q)) return q;
  try { const m = localStorage.getItem("jarvis-langue"); if (LANGUES.includes(m)) return m; } catch { /* idem */ }
  const n = (navigator.language || "en").slice(0, 2);
  return LANGUES.includes(n) ? n : "en";
}
$("langue").addEventListener("change", (e) => traduire(e.target.value));
traduire(langueVoulue());

let reste = 418;
setInterval(() => { reste = reste > 1 ? reste - 1 : 420; $("compte").textContent = `${Math.floor(reste / 60)}:${String(reste % 60).padStart(2, "0")}`; }, 1000);
