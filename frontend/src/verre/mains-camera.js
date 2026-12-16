// Caméra et suivi des mains du mode mains : MediaPipe Tasks (HandLandmarker) sur la carte graphique.
const VERSION = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14';
const MODELE = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
// La vraie webcam d'abord : ce PC déclare aussi NVIDIA Broadcast, OBS et une caméra « privacy » d'AMD.
const VIRTUELLE = /broadcast|virtual|privacy|droidcam|iriun/i;

export async function ouvrirCamera() {
  const taille = { width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30 } };
  const vraie = async () => (await navigator.mediaDevices.enumerateDevices())
    .find((d) => d.kind === 'videoinput' && d.label && !VIRTUELLE.test(d.label));
  const demander = (c) => navigator.mediaDevices.getUserMedia({ video: c ? { ...taille, deviceId: { exact: c.deviceId } } : taille });
  let choix = await vraie();
  const flux = await demander(choix);
  if (choix) return flux;
  // Avant la première autorisation les noms sont cachés : on revérifie maintenant qu'on les voit.
  choix = await vraie();
  if (!choix || !VIRTUELLE.test(flux.getVideoTracks()[0].label)) return flux;
  flux.getTracks().forEach((piste) => piste.stop());
  return demander(choix);
}

export async function creerSuivi() {
  const vision = await import(/* @vite-ignore */ `${VERSION}/vision_bundle.mjs`);
  const fichiers = await vision.FilesetResolver.forVisionTasks(`${VERSION}/wasm`);
  const essayer = async (delegate) => ({
    puce: delegate,
    moteur: await vision.HandLandmarker.createFromOptions(fichiers, {
      baseOptions: { modelAssetPath: MODELE, delegate }, runningMode: 'VIDEO', numHands: 2,
      minHandDetectionConfidence: 0.5, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5,
    }),
  });
  try { return await essayer('GPU'); } catch { return essayer('CPU'); }
}

// Analyse chaque nouvelle image de la caméra et tient le compte de ce qui se passe (ligne de diagnostic).
export function boucleSuivi(video, suivi, actif, surMains, surMesure) {
  let images = 0, avecMain = 0, duree = 0, debut = performance.now(), dernierTemps = 0;
  const suite = () => (video.requestVideoFrameCallback ? video.requestVideoFrameCallback(tour) : requestAnimationFrame(tour));
  function tour() {
    if (!actif()) return;
    const t = performance.now();
    if (!document.hidden && video.readyState >= 2 && t > dernierTemps) {
      dernierTemps = t;
      const r = suivi.moteur.detectForVideo(video, t);
      duree += performance.now() - t;
      images += 1;
      if (r.landmarks.length) avecMain += 1;
      surMains(r.landmarks, r.worldLandmarks, t);
    }
    if (t - debut >= 2000) {
      surMesure({ parSeconde: Math.round((images * 1000) / (t - debut)), analyse: images ? Math.round(duree / images) : 0,
        mainVue: images ? Math.round((100 * avecMain) / images) : 0, puce: suivi.puce });
      images = 0; avecMain = 0; duree = 0; debut = t;
    }
    suite();
  }
  suite();
}
