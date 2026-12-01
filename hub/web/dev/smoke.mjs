// Usage: node dev/smoke.mjs  (lance le mock server, teste avec Chromium 390x844)
import { createRequire } from 'module';
import { spawn } from 'child_process';
import { fileURLToPath } from 'url';
import path from 'path';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const here = path.dirname(fileURLToPath(import.meta.url));
const PORT = 8765, BASE = `http://127.0.0.1:${PORT}`, SHOTS = '/tmp/claude-0/shots';
// SB_BACKEND=real : teste le vrai backend FastAPI en mode démo (au lieu du mock)
const real = process.env.SB_BACKEND === 'real';
const srv = real
  ? spawn(path.join(here, '..', '..', '.venv', 'bin', 'uvicorn'), ['app.main:app', '--port', String(PORT)],
      { cwd: path.join(here, '..', '..'), stdio: 'ignore', env: { ...process.env, SB_DEMO: '1', SB_SCHEDULER: '0', SB_DATA_DIR: '/tmp/claude-0/sbdata' } })
  : spawn('python3', [path.join(here, 'mock_server.py'), String(PORT)], { stdio: 'ignore' });
await new Promise((r) => setTimeout(r, 800));
const errors = []; let fail = 0;
const ok = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) fail++; };
try {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, locale: 'fr-FR' });
  const p = await ctx.newPage();
  p.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  p.on('pageerror', (e) => errors.push(String(e)));
  await p.goto(BASE);
  ok(await p.locator('text=le jeton est « demo »').isVisible(), 'écran de premier lancement');
  await p.fill('#tok0', 'demo'); await p.click('text=Continuer');
  await p.waitForSelector('text=Agenda du jour');
  ok(true, 'Aujourd’hui chargé');
  await p.screenshot({ path: SHOTS + '/today.png' });
  for (const [h, t] of [['courses', 'Lait'], ['taches', 'Nettoyer'], ['documents', 'Passeport'], ['agenda', real ? 'pédiatre' : 'Dentiste'], ['mails', 'Devis'], ['maison', 'chaudière'], ['voyages', real ? 'Lisbonne' : 'Bretagne'], ['reglages', 'Connexion'], ['plus', 'Réglages']]) {
    await p.goto(`${BASE}/#/${h}`); await p.waitForSelector(`text=${t}`, { timeout: 4000 }); ok(true, 'écran ' + h);
  }
  await p.goto(`${BASE}/#/documents`); await p.waitForSelector('text=🔒'); ok(true, 'badge sensible');
  await p.goto(`${BASE}/#/mails`); await p.click('text=Préparer une réponse'); await p.waitForSelector('text=Rien n’est envoyé');
  ok(true, 'brouillon + mention');
  await p.screenshot({ path: SHOTS + '/mails.png' });
  await p.goto(`${BASE}/#/aujourdhui`);
  await p.fill('#cmd-text', 'ajoute du pain aux courses'); await p.press('#cmd-text', 'Enter');
  await p.waitForSelector('#toast.show');
  ok(/pain/i.test(await p.textContent('#toast')), 'consigne courses exécutée : ' + (await p.textContent('#toast')));
  await p.fill('#cmd-text', 'rappelle-moi demain d’appeler le garage'); await p.press('#cmd-text', 'Enter');
  await p.waitForSelector('#sheet:not([hidden])'); await p.waitForTimeout(400); await p.screenshot({ path: SHOTS + '/sheet.png' });
  await p.click('#sheet-ok'); await p.waitForSelector('#sheet', { state: 'hidden' }); ok(true, 'aperçu puis validation');
  await p.goto(`${BASE}/#/courses`); await p.waitForSelector('text=pain');
  await p.screenshot({ path: SHOTS + '/courses.png' });
  // hors ligne
  await ctx.setOffline(true); await p.evaluate(() => window.dispatchEvent(new Event('offline')));
  await p.fill('#new-item', 'beurre'); await p.click('text=Ajouter >> nth=-1').catch(() => {});
  await p.fill('#cmd-text', 'ajoute du thé aux courses'); await p.press('#cmd-text', 'Enter');
  await p.waitForSelector('#offline:not([hidden])'); ok(true, 'bandeau hors ligne : ' + await p.textContent('#offline'));
  await ctx.setOffline(false); await p.evaluate(() => window.dispatchEvent(new Event('online')));
  await p.waitForTimeout(1000);
  ok(!(await p.locator('#pending').isVisible()), 'file d’attente rejouée');
  const bad = errors.filter((e) => !/Failed to load resource|net::ERR/.test(e));
  ok(bad.length === 0, 'aucune erreur console ' + JSON.stringify(bad));
  await b.close();
} catch (e) { console.log('FAIL', e.message); fail++; }
srv.kill(); process.exit(fail ? 1 : 0);
