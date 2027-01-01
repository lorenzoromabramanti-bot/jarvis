// Parcourt la maquette en 390×844 et vérifie chaque carte. Usage : node _test_maquette.cjs [dossier_captures]
const assert = require('assert'), path = require('path'), {chromium} = require('playwright');
const shots = process.argv[2];

// Rien ne dépasse, la barre reste entière, aucune ligne de texte coupée, cibles d'au moins 44 px
const defauts = () => {
  const bad = [], W = innerWidth, f = document.querySelector('#form').getBoundingClientRect(), c = document.querySelector('.card.on')?.getBoundingClientRect();
  if (document.documentElement.scrollWidth > W) bad.push('débordement');
  if (f.bottom > innerHeight - 10) bad.push('barre cachée');
  if (c && c.bottom > f.top) bad.push('carte sur la barre');
  if (getComputedStyle(document.body).backgroundColor !== 'rgb(0, 0, 0)') bad.push('fond pas noir');
  for (const e of document.querySelectorAll('.card.on .big,.card.on .sub,.card.on .acts,.card.on pre div,#bub,#sug button,h1')) {
    const r = e.getBoundingClientRect();
    if (getComputedStyle(e).visibility === 'visible' && (r.left < 0 || r.right > W || e.scrollWidth > e.clientWidth + 1)) bad.push('coupé : ' + e.textContent);
  }
  const haut = document.querySelector('.card.on .body'), txt = document.querySelector('.card.on .txt');
  if (haut && haut.getBoundingClientRect().bottom > txt.getBoundingClientRect().top) bad.push('contenu sous le texte');
  for (const b of document.querySelectorAll('button')) if (b.offsetParent && (b.offsetHeight < 44 || b.offsetWidth < 44)) bad.push('petite cible : ' + b.textContent);
  return bad;
};

const parties = {
  async code(p) {
    await p.check('accueil'); await p.shot('accueil');
    const y = await p.barre();
    await p.suggest('Corrige ce bug');
    await p.page.waitForTimeout(300); await p.shot('depart');
    await p.page.waitForTimeout(250); await p.shot('reflexion');
    assert.equal(await p.page.textContent('#bub span'), 'Corrige ce bug');
    assert.equal(await p.page.locator('.wait').count(), 1, 'onde absente');
    await p.page.locator('.card.on').waitFor(); assert.equal(await p.page.locator('.wait').count(), 0, 'onde restée');
    await p.page.waitForTimeout(900); await p.shot('travail');
    await p.tap('Arrêter'); await p.big('Arrêté'); await p.tap('Relancer');
    await p.big('12/12'); await p.page.waitForTimeout(500); await p.check('code'); await p.shot('fini');
    await p.tap('Annuler'); await p.big('Annulé'); await p.tap('Relancer'); await p.big('12/12'); await p.tap('Valider'); await p.big('Validé');
    assert.equal(await p.barre(), y, 'la barre a bougé');
    await p.restart(); await p.shot('retour');
  },
  async minuteur(p) {
    await p.suggest('Minuteur 7 minutes'); await p.page.locator('.card.on').waitFor(); await p.page.waitForTimeout(350); await p.shot('formation');
    await p.big(/6:5\d/); await p.check('minuteur'); await p.page.waitForTimeout(600); await p.shot('fini');
    await p.tap('Pause'); const fige = await p.lire(); await p.page.waitForTimeout(1500);
    assert.equal(await p.lire(), fige, 'la pause ne tient pas');
    await p.tap('Reprendre'); await p.page.waitForTimeout(1500); assert.notEqual(await p.lire(), fige);
    await p.tap('Annuler'); await p.big('Annulé'); await p.settle(); await p.shot('annule');
  },
  async salon(p) {
    await p.suggest('30 % sur 89 €'); await p.big('62,30 €'); await p.settle(); await p.check('calcul'); await p.shot('calcul');
    assert.match(await p.page.textContent('.card.on .sub'), /26,70/);
    await p.send('Éteins le salon'); await p.big('Éteindre le salon ?'); await p.settle(); await p.check('salon'); await p.shot('question');
    await p.tap('Garder allumé'); await p.big('Salon allumé'); await p.tap('Éteindre'); await p.big('Salon éteint'); await p.settle(); await p.shot('eteint');
    await p.tap('Rallumer'); await p.big('Salon allumé');
    await p.restart();
    await p.suggest('Éteins le salon'); await p.page.waitForTimeout(200); await p.page.tap('#again'); await p.settle();
    assert.equal(await p.page.locator('.card').count(), 0, 'Recommencer pendant la réflexion laisse une carte');
  },
  async deploiement(p) {
    await p.suggest('Déploie le site'); await p.page.locator('.card.on').waitFor(); await p.page.waitForTimeout(900); await p.shot('travail');
    await p.tap('Arrêter'); await p.big('Arrêté'); await p.tap('Relancer');
    await p.big('Le site est en ligne.'); await p.page.waitForTimeout(500); await p.check('déploiement'); await p.shot('fini');
    assert.equal(await p.page.locator('.ship li.ok').count(), 4);
    await p.tap('Voir le résultat'); await p.page.waitForTimeout(500); await p.shot('resultat');
  },
  async libre(p) {
    await p.send('Raconte-moi la Lune'); await p.big('384 400 km'); await p.page.waitForTimeout(200); await p.shot('lune-formation'); await p.settle(); await p.check('lune'); await p.shot('lune');
    await p.send('C’est quoi un pointeur en C, et pourquoi tout le monde trouve ça compliqué au début ?'); await p.big('Ici, JARVIS'); await p.settle(); await p.check('libre'); await p.shot('texte');
    await p.send('89,50 euros moins 20 %'); await p.big('71,60 €');
    await p.send('Ouvre le garage'); await p.big('Je ne sais pas'); await p.settle(); await p.check('erreur'); await p.shot('erreur');
    await p.send('<img src=x onerror=alert(1)>'); await p.big('Ici, JARVIS'); assert.equal(await p.page.locator('#bub img').count(), 0);
  },
  async clavier(p) {   // clavier simulé : la fenêtre rétrécit pendant que le champ a le focus
    await p.send('Minuteur 14 s'); await p.big('0:'); await p.page.focus('#q'); await p.page.setViewportSize({width: 390, height: 500}); await p.page.waitForTimeout(900);
    await p.check('clavier'); await p.shot('ouvert');
    await p.page.setViewportSize({width: 390, height: 844}); await p.big('Terminé');
  },
  async tailles(p) {
    for (const [w, h] of [[360, 620], [390, 664], [1280, 800]]) {
      await p.page.setViewportSize({width: w, height: h}); await p.restart(); await p.check(`accueil ${w}`); await p.shot(`accueil-${w}x${h}`);
      await p.suggest('Corrige ce bug'); await p.big('12/12'); await p.page.waitForTimeout(600); await p.check(`code ${w}`); await p.shot(`code-${w}x${h}`);
    }
  },
  async calme(p) {
    await p.suggest('Minuteur'); await p.page.locator('.card.on').waitFor(); await p.page.waitForTimeout(300); await p.check('calme'); await p.shot('bougie');
  }
};

(async () => {
  const browser = await chromium.launch(), noms = Object.keys(parties);
  const jouer = async nom => {
    const erreurs = [], page = await browser.newPage({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, hasTouch: true, isMobile: true, reducedMotion: nom === 'calme' ? 'reduce' : 'no-preference'});
    page.setDefaultTimeout(20000);
    page.on('pageerror', e => erreurs.push(e.message));
    page.on('console', m => m.type() === 'error' && erreurs.push(m.text()));
    await page.goto('file://' + path.join(__dirname, 'jarvis-opencode.html'));
    const p = {
      page, settle: () => page.waitForTimeout(1800),
      shot: async n => { if (shots) await page.screenshot({path: path.join(shots, `${nom}-${n}.png`)}); },
      big: s => page.locator('.card.on .big', {hasText: s}).waitFor(),
      lire: () => page.textContent('.card.on .big'),
      tap: s => page.locator('.card.on .acts button', {hasText: s}).tap(),
      send: async s => { await page.fill('#q', s); await page.tap('#send'); },
      suggest: s => page.locator('#sug button', {hasText: s}).tap(),
      barre: () => page.evaluate(() => document.querySelector('#form').getBoundingClientRect().top),
      check: async ou => assert.deepEqual(await page.evaluate(defauts), [], ou)
    };
    p.restart = async () => { if (await page.locator('.talk').count()) await page.tap('#again'); await p.settle(); assert.equal(await page.locator('.card').count(), 0); };
    await p.settle();
    await parties[nom](p);
    assert.deepEqual(erreurs, [], nom);
    await page.close(); console.log('ok', nom);
  };
  const faits = await Promise.allSettled([0, 1, 2, 3].map(async () => { const ko = []; for (let n; (n = noms.shift());) await jouer(n).catch(e => ko.push(`${n} : ${e.message.slice(0, 600)}`)); return ko; }));
  const ko = faits.flatMap(f => f.value);
  await browser.close();
  console.log(ko.length ? ko.join('\n') : 'OK'); process.exit(ko.length ? 1 : 0);
})();
