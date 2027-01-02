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
  document.title = t("titre");
  document.querySelectorAll("[data-i18n-alt]").forEach((e) => { e.alt = t(e.dataset.i18nAlt); });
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

// Sur téléphone, le .exe ne se lance pas : le bouton envoie le lien du site, à ouvrir plus tard sur le PC.
// (Un iPad se présente comme un Mac : on le reconnaît à son écran tactile.)
const telephone = /iPhone|iPad|iPod|Android/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
async function envoyerLien(e) {
  e.preventDefault();
  const bouton = e.currentTarget;
  const url = location.origin + location.pathname;
  if (navigator.share) {
    try { await navigator.share({ title: "Bramio", url }); return; } catch (err) { if (err.name === "AbortError") return; }
  }
  // Pas de menu de partage (navigateur intégré à une appli) : on copie, et au pire on affiche le lien.
  try { await navigator.clipboard.writeText(url); bouton.textContent = t("copie"); } catch { prompt(t("envoyer"), url); }
}
if (telephone) document.querySelectorAll("[data-exe]").forEach((a) => { a.dataset.i18n = "envoyer"; a.setAttribute("role", "button"); a.addEventListener("click", envoyerLien); });
traduire(langueVoulue());

// Hors de Windows, le .exe ne sert à rien : la page des versions dit quoi prendre.
if (!/Windows/.test(navigator.userAgent)) document.querySelectorAll("[data-exe]").forEach((a) => { a.href = "https://github.com/bramio-app/bramio/releases/latest"; });

// Barre du haut : transparente sur le grand titre, pleine ensuite
const barre = () => document.body.classList.toggle("apres", scrollY > innerHeight * 0.4);
addEventListener("scroll", barre, { passive: true }); barre();

let reste = 420; let minuteur = 0;
const battre = () => { reste = reste > 1 ? reste - 1 : 420; $("compte").textContent = `${Math.floor(reste / 60)}:${String(reste % 60).padStart(2, "0")}`; };
document.querySelector("[data-lumiere=bougie]").addEventListener("click", () => { clearInterval(minuteur); reste = 421; battre(); minuteur = setInterval(battre, 1000); });
