// Démo du site : l'interface « cartes » telle quelle, avec un faux Bramio dans le navigateur. Rien n'est envoyé.
// Construite par « npm run demo » dans docs/cartes/. Mêmes messages que server/gateway.js.
const pause = (ms) => new Promise((f) => setTimeout(f, ms));
const flux = new Set();
const dire = (o) => flux.forEach((f) => f.onmessage?.({ data: JSON.stringify(o) }));
const texte = (t) => dire({ text: t, role: 'assistant', state: 'final' });
window.EventSource = class { constructor() { flux.add(this); setTimeout(() => dire({ type: 'connected' }), 0); } };

const dans = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-'); };
const MOIS = ['janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre'];
const MORCEAUX = [['Clair de lune', 'Claude Debussy'], ['Gymnopédie n° 1', 'Erik Satie'], ['Le Carnaval des animaux', 'Camille Saint-Saëns']];
const QUESTIONS = [
  ['Quelle roche vient d’un volcan ?', ['Le calcaire', 'Le basalte', 'Le grès', 'La craie'], 'B', 'La lave refroidie donne du basalte.'],
  ['Comment s’appelle la roche fondue, tant qu’elle est sous la terre ?', ['La lave', 'La cendre', 'Le magma', 'Le geyser'], 'C', 'À l’air libre, le magma prend le nom de lave.'],
  ['Le Vésuve a détruit quelle ville romaine ?', ['Pompéi', 'Rome', 'Marseille', 'Carthage'], 'A', 'C’était en l’an 79.'],
];
const meteo = { ville: 'Paris', temperature: 24, code: 2, jours: [{ mini: 18, maxi: 26, code: 2, pluie: 10 }, { mini: 16, maxi: 21, code: 63, pluie: 80 }, { mini: 15, maxi: 22, code: 95, pluie: 60 }] };
const devoirs = { raisons: [], evaluations: [{ date: dans(3), matiere: 'Mathématiques', nom: 'Théorème de Pythagore' }],
  devoirs: [{ date: dans(1), matiere: 'Anglais', titre: 'Verbes irréguliers, page 42' }, { date: dans(4), matiere: 'Physique-chimie', titre: 'Exercices 5 et 6' }] };
let morceau = 0; let joue = true; let question = -1; let score = 0; let anniversaire;
const lecteur = () => ({ entity_id: 'media_player.demo', state: joue ? 'playing' : 'paused', attributes: { friendly_name: 'Enceinte du salon', media_title: MORCEAUX[morceau][0], media_artist: MORCEAUX[morceau][1] } });
const quiz = (plus = {}) => dire({ type: 'quiz', quiz: { matiere: 'Les volcans', total: QUESTIONS.length, score,
  ...(QUESTIONS[question] ? { numero: question + 1, question: QUESTIONS[question][0], choix: QUESTIONS[question][1] } : {}), ...plus } });

async function repondre(message) {
  const t = message.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); const nombre = Number(t.match(/\d+/)?.[0] || 7);
  await pause(700);
  if (/stop revision/.test(t)) { question = -1; dire({ type: 'quiz', quiz: { arret: true } }); texte('Révision arrêtée.'); return; }
  if (/interroge|quiz|mes erreurs|reprends/.test(t)) { question = 0; score = 0; quiz(); texte('Quiz.'); return; }
  if (question >= 0) {
    const [, choix, bonne, explication] = QUESTIONS[question]; const i = 'ABCD'.indexOf(bonne);
    if (t === 'indice') { texte(`Indice : ce n’est pas la réponse ${'ABCD'[(i + 2) % 4]}.`); return; }
    const juste = message.trim().toUpperCase() === bonne || t === choix[i].toLowerCase(); score += juste; question += 1;
    quiz({ correction: { juste, reponse: choix[i], explication } }); texte('Corrigé.'); if (!QUESTIONS[question]) question = -1;
    return;
  }
  if (/annule minuteur/.test(t)) { dire({ type: 'minuteur', ordre: 'stop' }); texte('Minuteur arrêté.'); return; }
  if (/ajoute .*minute/.test(t)) { fin += nombre * 60000; dire({ type: 'minuteur', ordre: 'set', duree: Math.round((fin - Date.now()) / 1000) }); texte('Ajouté.'); return; }
  if (/minuteur/.test(t)) { const s = nombre * (/sec/.test(t) ? 1 : 60); fin = Date.now() + s * 1000; dire({ type: 'minuteur', ordre: 'start', duree: s }); texte('Minuteur lancé.'); return; }
  const ne = t.match(/anniv\w* .*?(\d{1,2})(?:er)? (\w+) (\d{4})/);
  if (ne && MOIS.includes(ne[2])) { anniversaire = `${ne[3]}-${String(MOIS.indexOf(ne[2]) + 1).padStart(2, '0')}-${ne[1].padStart(2, '0')}`; texte('C’est noté, seulement dans cette page. Écris : montre ma carte d’anniversaire.'); return; }
  const lampe = t.match(/^(allume|eteins) (.+)/);
  if (lampe) { texte(`${lampe[1] === 'allume' ? 'J’allume' : 'J’éteins'} ${message.slice(-lampe[2].length)}.`); return; }
  if (/\blune\b/.test(t)) { texte('La Lune est à 384 400 km de la Terre, en moyenne.'); return; }
  texte('Ici, c’est une démo. Le vrai Bramio, lui, te répondrait.');
}
let fin = 0;
const donnees = {
  get_meteo: (d) => ({ data: { ...meteo, ville: d.ville ? d.ville[0].toUpperCase() + d.ville.slice(1) : meteo.ville } }), get_devoirs_notes: () => devoirs, get_settings: () => ({ data: { anniversaire, preferred_brain: 'gemini', voice: 'female', wake_word: 'jarvis', user_city: 'Paris', interface_page: 'cartes.html' } }),
  ha_get_states: () => ({ states: [lecteur()] }),
  ha_call_service: (d) => { const n = MORCEAUX.length; if (/play_pause/.test(d.service)) joue = !joue; else { morceau = (morceau + (/next/.test(d.service) ? 1 : n - 1)) % n; joue = true; } return { success: true }; },
};
window.fetch = async (url, { body } = {}) => {
  const charge = body ? JSON.parse(body) : {}; const nom = String(url).split('/').pop(); let rep = { ok: true };
  if (nom === 'chat') repondre(charge.message); else { await pause(450); rep = donnees[nom] ? donnees[nom](charge) : { error: 'pas dans la démo' }; }
  return new Response(JSON.stringify(rep), { status: rep.error ? 404 : 200, headers: { 'Content-Type': 'application/json' } });
};
