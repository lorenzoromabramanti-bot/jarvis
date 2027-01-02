// Les réglages de Bramio (get_settings / update_settings), partagés par l'orbe et les cartes : chaque page a son style,
// les champs et l'enregistrement sont ici. `name` = clé de jarvis_config.json ; `data-cle` = clé du .env, jamais relue.
import { appelerJarvis } from './appel-jarvis.js';

const CHAMPS = `
  <h2>Réglages</h2>
  <details name="rg" open><summary>Voix et cerveau</summary>
    <label>Cerveau<select name="preferred_brain"><option value="gemini">Gemini</option><option value="groq">Groq</option><option value="omniroute">Nemotron</option></select></label>
    <label>Clé Gemini<input data-cle="GEMINI_API_KEY" type="password" spellcheck="false" autocomplete="new-password"></label>
    <label>Clé Groq<input data-cle="GROQ_API_KEY" type="password" spellcheck="false" autocomplete="new-password"></label>
    <label>Voix<select name="voice"><option value="fish">Fish (avec ta clé)</option><option value="male">Homme (Edge)</option><option value="female">Femme (Edge)</option></select></label>
    <label>Clé Fish<input data-cle="FISH_API_KEY" type="password" spellcheck="false" autocomplete="new-password"></label>
  </details>
  <details name="rg"><summary>Micro et oreille</summary>
    <label>Micro<button type="button" id="rg-micro">Couper ou réactiver</button></label>
    <label>Quel micro<select id="rg-mic" name="mic_device_index"></select></label>
    <label>Sensibilité<input type="range" name="mic_sensitivity" min="0" max="100"></label>
    <label>Sensibilité automatique<input type="checkbox" name="mic_dynamic_sensitivity"></label>
    <label>Mot d’éveil<input name="wake_word"></label>
    <label>M’écouter pendant les jeux<input type="checkbox" name="oreille_en_jeu"></label>
  </details>
  <details name="rg"><summary>Moi et la maison</summary>
    <label>Ville<input name="user_city"></label>
    <label>Lien de ma musique<input name="musique_lien"></label>
    <label>Résumé au démarrage<input type="checkbox" name="startup_briefing"></label>
    <label>Démarrer avec Windows<input type="checkbox" name="launch_on_startup"></label>
  </details>
  <details name="rg"><summary>Interface</summary>
    <label>Écran de Bramio<select name="interface_page"><option value="cartes.html">Cartes</option><option value="orbe.html">Orbe Néa</option><option value="verre.html">Orbe de verre</option><option value="index.html">Tableau de bord</option></select></label>
  </details>
  <details name="rg"><summary>Alertes et extras</summary>
    <label>Prévenir des avions<input type="checkbox" name="sky_watch"></label>
    <label>Prévenir des fusées<input type="checkbox" name="rocket_watch"></label>
    <label>Le juge<input type="checkbox" name="juge_actif"></label>
  </details>
  <p id="rg-etat" role="status"></p>
  <div class="actions"><button type="button" id="rg-fermer">Fermer</button><button type="submit" class="fort">Enregistrer</button></div>`;
// 44 entrées sur un PC : on cache les doublons et les micros virtuels, sauf celui qui est choisi.
const FAUX = /mappeur|patchd|loopback|mixage|stereo mix|virtual|vb-audio|voicemeeter|obs|output|sortie|speaker|haut-parleur|hdmi|spdif|pilote de capture/i;

export function brancherReglages(form, fermer) {
  form.innerHTML = CHAMPS;
  const $ = (s) => form.querySelector(s);
  const noter = (texte) => { $('#rg-etat').textContent = texte; };
  const champs = () => [...form.elements].filter((c) => c.name);
  const cles = [...form.querySelectorAll('[data-cle]')];
  const valeur = (c) => (c.type === 'checkbox' ? c.checked : c.type === 'range' || c.name === 'mic_device_index' ? Number(c.value) : c.value.trim());
  const vider = () => cles.forEach((c) => { c.value = ''; });
  let lus = {};                                                        // seul ce qui a changé est envoyé

  async function lire() {
    noter('Lecture…'); vider();
    try {
      const r = await appelerJarvis('get_settings'); const d = r.data ?? r; const vus = new Set();
      $('#rg-mic').replaceChildren(...(d.mic_list || []).filter((m) => m.index === d.mic_device_index || (!FAUX.test(m.name) && !vus.has(m.name) && vus.add(m.name)))
        .map((m) => new Option(m.name, m.index)));
      lus = {};
      for (const champ of champs()) {
        const v = d[champ.name];
        if (v === undefined || v === null) continue;
        if (champ.tagName === 'SELECT' && ![...champ.options].some((o) => o.value === String(v))) champ.add(new Option(`Actuel (${v})`, v));
        if (champ.type === 'checkbox') champ.checked = !!v; else champ.value = v;
        lus[champ.name] = valeur(champ);
      }
      for (const c of cles) c.placeholder = d.api_keys?.[c.dataset.cle] ? 'déjà enregistrée' : 'colle ta clé ici';
      noter('');
    } catch (e) { noter(`Bramio ne répond pas (${e.message}).`); }
  }
  $('#rg-fermer').onclick = fermer;
  $('#rg-micro').onclick = async () => {
    try { const r = await appelerJarvis('toggle_mic'); noter(r.muted ? 'Micro coupé.' : 'Micro activé.'); } catch (e) { noter(e.message); }
  };
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const settings = Object.fromEntries(champs().map((c) => [c.name, valeur(c)]).filter(([nom, v]) => nom in lus && v !== '' && v !== lus[nom]));   // jamais un champ pas encore lu
    const nouvelles = cles.filter((c) => c.value.trim()).map((c) => [c.dataset.cle, c.value.trim()]);
    if (nouvelles.length) settings.api_keys = Object.fromEntries(nouvelles);
    if (!Object.keys(settings).length) { noter('Rien n’a changé.'); return; }
    try {
      await appelerJarvis('update_settings', { settings });
      for (const c of cles) if (c.value.trim()) c.placeholder = 'déjà enregistrée';
      vider();
      for (const c of champs()) if (c.name in lus) lus[c.name] = valeur(c);
      noter('Enregistré.');
      if (settings.interface_page) setTimeout(() => { location.href = `/${settings.interface_page}`; }, 500);
    } catch (e) { noter(`Pas enregistré : ${e.message}`); }
  };
  return { lire, vider };
}
