// Le Wi-Fi n'entre pas sans la clé du lien téléphone. Usage : node _test_acces.mjs (il faut une adresse réseau en plus de localhost)
import assert from 'node:assert';
import os from 'node:os';
import { createServer } from 'vite';

process.env.BRAMIO_CLE_TELEPHONE = 'cle-essai-123456';
const ip = Object.values(os.networkInterfaces()).flat().find((i) => i.family === 'IPv4' && !i.internal)?.address;
assert.ok(ip, 'pas de réseau : essai impossible');
const vite = await createServer({ logLevel: 'error', server: { port: 15999, strictPort: true, hmr: { port: 15998 } } });
await vite.listen();
const voir = async (hote, chemin, headers = {}) => { const r = await fetch(`http://${hote}:15999${chemin}`, { headers }); return [r.status, r.headers.get('set-cookie') || '', await r.text()]; };
try {
  assert.equal((await voir('localhost', '/cartes.html'))[0], 200);
  for (const chemin of ['/cartes.html', '/api/status', '/src/cartes/cartes.js', '/cartes.html?cle=faux', '/cartes.html?cle=']) assert.equal((await voir(ip, chemin))[0], 403, chemin);
  const [code, cookie] = await voir(ip, '/cartes.html?cle=cle-essai-123456');
  assert.equal(code, 200); assert.match(cookie, /^bramio_cle=cle-essai-123456; HttpOnly; SameSite=Strict/);
  assert.equal((await voir(ip, '/src/cartes/cartes.js', { cookie: 'bramio_cle=cle-essai-123456' }))[0], 200);
  assert.equal((await voir(ip, '/src/cartes/cartes.js', { cookie: 'bramio_cle=autre' }))[0], 403);
  delete process.env.BRAMIO_CLE_TELEPHONE;                                // vite lancé à la main : personne n'entre
  for (const chemin of ['/cartes.html', '/cartes.html?cle=undefined', '/cartes.html?cle=']) assert.equal((await voir(ip, chemin))[0], 403);
  console.log('OK accès téléphone');
} catch (e) { console.error(e); process.exitCode = 1; } finally { await vite.close(); }
