// Contenu des fenêtres du mode mains, icônes de la barre ronde et jauges du système.
import { appelerJarvis } from '../components/appel-jarvis.js';

export const el = (balise, classe, texte) => Object.assign(document.createElement(balise), { className: classe || '', textContent: texte ?? '' });
export function bouton(texte, action, etiquette) {
  const b = el('button', '', texte);
  b.type = 'button';
  if (etiquette) b.setAttribute('aria-label', etiquette);
  b.addEventListener('click', action);
  return b;
}

const svg = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
export const ICONES = {
  heure: svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>'),
  systeme: svg('<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>'),
  meteo: svg('<path d="M7 18h10a4 4 0 0 0 .5-8A6 6 0 0 0 6 11a3.5 3.5 0 0 0 1 7z"/>'),
  devoirs: svg('<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11M9 8h6"/>'),
  musique: svg('<path d="M9 18V6l10-2v12"/><circle cx="7" cy="18" r="2.2"/><circle cx="17" cy="16" r="2.2"/>'),
  lumieres: svg('<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.5.4.8 1 .8 1.6h5.4c0-.6.3-1.2.8-1.6A6 6 0 0 0 12 3z"/>'),
  holo: svg('<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c3 3 3 14 0 17M12 3.5c-3 3-3 14 0 17"/>'),
  dessin: svg('<path d="M4 20l4-1L19 8a2.1 2.1 0 0 0-3-3L5 16z"/><path d="M14 7l3 3"/>'),
  parler: svg('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'),
  fermer: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
};

function jauge(nom) {
  const bloc = el('div', 'm-jauge');
  bloc.innerHTML = '<svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="32"/><circle class="arc" cx="40" cy="40" r="32" pathLength="100" stroke-dasharray="0 100"/></svg>';
  const valeur = el('b', '', '--'), legende = el('span', '', nom);
  bloc.append(valeur, legende);
  return {
    bloc,
    regler(pour) {
      bloc.querySelector('.arc').setAttribute('stroke-dasharray', `${Math.min(100, Math.max(0, pour))} 100`);
      valeur.textContent = `${Math.round(pour)}%`;
      bloc.classList.toggle('haut', pour >= 85);
    },
  };
}

export function fenetreSysteme(corps) {
  const rangee = el('div', 'm-jauges'), cpu = jauge('PROCESSEUR'), ram = jauge('MÉMOIRE'), detail = el('div', 'm-doux', 'Mesure en cours…');
  rangee.append(cpu.bloc, ram.bloc);
  corps.append(rangee, detail);
  return (d) => {
    if (!d?.mem?.total) return;
    cpu.regler(d.cpu || 0);
    ram.regler((100 * d.mem.used) / d.mem.total);
    detail.textContent = `${d.mem.used} Go utilisés sur ${d.mem.total}`;
  };
}

export function fenetreHeure(corps) {
  const heure = el('div', 'm-grand'), jour = el('div', 'm-doux');
  corps.append(heure, jour);
  return () => {
    const d = new Date();
    heure.textContent = d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    jour.textContent = d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' });
  };
}

export async function chargerMeteo(corps) {
  try {
    const r = await appelerJarvis('get_meteo');
    const m = r.data ?? r;
    corps.replaceChildren(el('div', 'm-grand', `${m.temperature}°`), el('div', 'm-doux', [m.ville, m.description].filter(Boolean).join(' · ')),
      el('div', 'm-doux', m.mini != null ? `${m.mini}° à ${m.maxi}° · pluie ${m.pluie ?? '--'} %` : ''));
  } catch (e) { corps.replaceChildren(el('div', 'm-doux', `Météo indisponible : ${e.message}`)); }
}

export async function chargerDevoirs(corps) {
  try {
    const r = await appelerJarvis('get_devoirs_notes');
    const minuit = new Date().setHours(0, 0, 0, 0);
    const liste = [...(r.evaluations || []).map((x) => ({ ...x, texte: x.nom || x.description || 'Évaluation' })),
      ...(r.devoirs || []).filter((x) => !x.fait).map((x) => ({ ...x, texte: x.description || 'Devoir' }))]
      .map((x) => ({ ...x, d: new Date(`${String(x.date || '').slice(0, 10)}T12:00:00`) }))
      .filter((x) => x.d >= minuit).sort((a, b) => a.d - b.d).slice(0, 4)
      .map((x) => {
        const ligne = el('div', 'm-ligne');
        ligne.append(el('b', '', `${x.d.toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric' })} · ${x.matiere || ''}`),
          el('span', 'm-doux', x.texte.slice(0, 70)));
        return ligne;
      });
    corps.replaceChildren(...(liste.length ? liste : [el('div', 'm-doux', 'Rien de prévu.')]));
  } catch (e) { corps.replaceChildren(el('div', 'm-doux', `Pronote indisponible : ${e.message}`)); }
}

// Musique et lumières lisent le même état de la maison ; `vivant` évite d'écrire dans un mode déjà fermé.
export function maison(musique, lumieres, signaler, vivant) {
  let entites = [];
  const nomDe = (e) => e.attributes?.friendly_name || e.entity_id;
  async function relire() {
    try { entites = (await appelerJarvis('ha_get_states')).states || []; } catch { entites = []; }
    if (!vivant()) return;
    dessinerMusique(); dessinerLumieres();
  }
  async function ordre(domain, service, entity_id) {
    try { await appelerJarvis('ha_call_service', { domain, service, entity_id }); } catch (e) { signaler(`La maison n'a pas répondu (${e.message}).`); }
    setTimeout(relire, 1200);
  }
  function dessinerMusique() {
    const l = entites.filter((e) => e.entity_id.startsWith('media_player.') && ['playing', 'paused'].includes(e.state))
      .sort((a) => (a.state === 'playing' ? -1 : 1))[0];
    if (!l) { musique.replaceChildren(el('div', 'm-doux', 'Rien en lecture.')); return; }
    const commandes = el('div', 'm-rangee');
    commandes.append(bouton('⏮', () => ordre('media_player', 'media_previous_track', l.entity_id), 'Précédent'),
      bouton(l.state === 'playing' ? '⏸' : '▶', () => ordre('media_player', 'media_play_pause', l.entity_id), 'Lecture ou pause'),
      bouton('⏭', () => ordre('media_player', 'media_next_track', l.entity_id), 'Suivant'));
    musique.replaceChildren(el('b', '', l.attributes?.media_title || nomDe(l)), el('div', 'm-doux', l.attributes?.media_artist || nomDe(l)), commandes);
  }
  function dessinerLumieres() {
    const lampes = entites.filter((e) => e.entity_id.startsWith('light.') && ['on', 'off'].includes(e.state)).slice(0, 6);
    const grille = el('div', 'm-grille');
    grille.append(...lampes.map((l) => {
      const b = bouton(nomDe(l), () => { l.state = l.state === 'on' ? 'off' : 'on'; dessinerLumieres(); ordre('light', 'toggle', l.entity_id); });
      b.setAttribute('aria-pressed', String(l.state === 'on'));
      return b;
    }));
    lumieres.replaceChildren(lampes.length ? grille : el('div', 'm-doux', 'Aucune lumière joignable.'));
  }
  return relire;
}

export function fenetreHolo(corps, rotation, enTrain) {
  const globe = Object.assign(el('canvas', 'm-globe'), { width: 520, height: 520 });
  corps.append(globe);
  return (t) => {
    const g = globe.getContext('2d'), R = 190, C = globe.width / 2;
    if (!enTrain()) rotation.y += 0.004;
    const { x: rx, y: ry } = rotation;
    const projeter = (lat, lon, r = R) => {
      let x = Math.cos(lat) * Math.sin(lon + ry), y = Math.sin(lat), z = Math.cos(lat) * Math.cos(lon + ry);
      [y, z] = [y * Math.cos(rx) - z * Math.sin(rx), y * Math.sin(rx) + z * Math.cos(rx)];
      const p = 1 + z * 0.18;
      return [C + x * r * p, C + y * r * p, z];
    };
    g.clearRect(0, 0, globe.width, globe.height);
    const ligne = (points, alpha) => {
      for (let i = 1; i < points.length; i += 1) {
        const [x1, y1, z1] = points[i - 1], [x2, y2] = points[i];
        g.strokeStyle = `rgba(94, 231, 255, ${alpha * (z1 > 0 ? 1 : 0.28)})`;
        g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
      }
    };
    g.lineWidth = 1.8;
    for (let a = -60; a <= 60; a += 30) ligne(Array.from({ length: 49 }, (_, i) => projeter(a * Math.PI / 180, i / 48 * Math.PI * 2)), 0.8);
    for (let m = 0; m < 180; m += 30) ligne(Array.from({ length: 49 }, (_, i) => projeter(i / 48 * Math.PI * 2, m * Math.PI / 180)), 0.65);
    g.lineWidth = 3.5;
    ligne(Array.from({ length: 65 }, (_, i) => projeter(0.32 * Math.sin(i / 64 * Math.PI * 2 + t / 900), i / 64 * Math.PI * 2, R * 1.24)), 0.95);
  };
}
