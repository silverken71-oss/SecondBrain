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
  for (const [h, t] of [['courses', 'Lait'], ['taches', 'Nettoyer'], ['documents', 'Passeport'], ['agenda', real ? 'pédiatre' : 'Dentiste'], ['mails', 'Devis'], ['maison', 'chaudière'], ['voyages', real ? 'Lisbonne' : 'Bretagne'], ['stocks', 'Couches'], ['reglages', 'Connexion'], ['plus', 'Réglages']]) {
    await p.goto(`${BASE}/#/${h}`); await p.waitForSelector(`text=${t}`, { timeout: 4000 }); ok(true, 'écran ' + h);
  }
  await p.goto(`${BASE}/#/documents`); await p.waitForSelector('text=🔒'); ok(true, 'badge sensible');
  await p.goto(`${BASE}/#/mails`); await p.click('text=Préparer une réponse'); await p.waitForSelector('text=Rien n’est envoyé');
  ok(true, 'brouillon + mention');
  await p.screenshot({ path: SHOTS + '/mails.png' });
  if (!real) {
    // --- mails et administratif (mock) ---
    await p.goto(`${BASE}/#/decisions`); await p.waitForSelector('text=Réunion de jeudi');
    ok(/7 décisions/.test(await p.textContent('.dcount')), 'décisions : en-tête ' + await p.textContent('.dcount'));
    ok(await p.locator('.dstat').textContent() === 'Cette semaine : 131 mails triés pour vous · ~95 min gagnées', 'décisions : ligne de statistiques');
    ok(await p.locator('text=🔒 IA locale').count() === 1, 'décisions : badge sensible');
    ok((await p.locator('.dgroup').evaluateAll((n) => n.map((x) => x.dataset.cat).join())) === 'repondre,facture,rdv,tache,papier,info,pub', 'décisions : ordre des catégories');
    await p.screenshot({ path: SHOTS + '/decisions.png' });
    await p.click('text=Valider et envoyer'); await p.waitForSelector('#sheet:not([hidden])');
    ok(/Envoyer ce mail à Mme Martin \?/.test(await p.textContent('#sheet-intent')), 'envoi : confirmation ' + await p.textContent('#sheet-intent'));
    await p.click('#sheet-ok'); await p.waitForSelector('#toast.show:has-text("Mail envoyé")'); ok(true, 'envoi : toast de succès');
    await p.waitForTimeout(500); ok(await p.locator('.dcard[data-cat=repondre]').count() === 0, 'envoi : carte retirée');
    await p.click('text=Ajouter aux factures'); await p.waitForTimeout(500);
    ok(/5 décisions/.test(await p.textContent('.dcount')), 'facture acceptée, compteur à jour');
    await p.goto(`${BASE}/#/factures`); await p.waitForSelector('text=Assurance habitation');
    ok(await p.locator('.due.late').count() === 1, 'factures : retard en rouge');
    await p.click('li:has-text("Assurance habitation") >> text=Payée'); await p.waitForSelector('#toast.show:has-text("payée")');
    await p.waitForTimeout(400); ok(await p.locator('text=Assurance habitation').count() === 0, 'facture payée retirée');
    await p.goto(`${BASE}/#/pro`); await p.waitForSelector('text=Consultations');
    await p.click('section[aria-label=Mardi] >> text=+ Plage'); await p.fill('section[aria-label=Mardi] input[type=text]', 'Garde');
    await p.click('text=Enregistrer la semaine'); await p.waitForSelector('#toast.show:has-text("Planning enregistré")'); ok(true, 'planning pro enregistré');
    await p.waitForSelector('text=Dépose impossible'); ok(true, 'conflits listés (écran pro)');
    await p.goto(`${BASE}/#/tableau`); await p.waitForSelector('.conf'); ok(/⚠/.test(await p.textContent('.conf')), 'conflit visible sur le tableau');
    ok(await p.locator('.index.bills li').count() >= 1 && /€/.test(await p.textContent('.index.bills')), 'tableau : carte factures');
    ok(/décision\(s\) mail à prendre/.test(await p.textContent('.envelope')), 'tableau : décisions à prendre');
    await p.screenshot({ path: SHOTS + '/board-mobile.png' });
    await p.evaluate(() => localStorage.setItem('sb_kiosk', '1')); await p.reload();
    await p.setViewportSize({ width: 1920, height: 1080 }); await p.waitForSelector('.conf'); await p.waitForTimeout(500);
    const over = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    ok(over <= 0, 'tableau 1920x1080 sans défilement (excédent ' + over + ' px)');
    await p.screenshot({ path: SHOTS + '/board-1080.png' });
    await p.evaluate(() => localStorage.removeItem('sb_kiosk')); await p.setViewportSize({ width: 390, height: 844 });
  }
  // --- étape 2 : météo, menu, stocks ---
  await p.goto(`${BASE}/#/tableau`); await p.reload(); await p.waitForSelector('.wx'); ok(/4°/.test(await p.textContent('.wx')) && await p.locator('.wx svg').count() === 1, 'tableau : météo (icône + température)');
  ok(/Parapluie/.test(await p.textContent('.wxadv')), 'tableau : premier conseil de tenue');
  ok(await p.locator('.index.menu li').count() === 3 && await p.locator('.mlink').count() === 1, 'tableau : carte Menu + lien Table & Panier');
  ok(await p.locator('.stocks-low .slchip').count() >= 1, 'tableau : stocks bas sur le bloc-notes');
  await p.goto(`${BASE}/#/stocks`); await p.waitForSelector('.stk');
  ok(await p.locator('.stk').count() >= 3 && await p.locator('.lvl').count() >= 9, 'stocks : 3 gros boutons par article');
  await p.click('.stk:has-text("Lait de croissance") >> .lvl[data-k=ok]'); await p.waitForTimeout(500); // état de départ connu (base persistante)
  await p.click('.stk:has-text("Lait de croissance") >> .lvl[data-k=vide]'); await p.waitForSelector('#toast.show:has-text("Lait de croissance")');
  await p.waitForTimeout(400); ok(await p.locator('.stk:has-text("Lait de croissance") >> .lvl[data-k=vide][aria-pressed=true]').count() === 1, 'stocks : niveau « vide » enregistré');
  await p.goto(`${BASE}/#/courses`); await p.waitForSelector('text=Lait de croissance'); ok(true, 'stocks : article vide ajouté aux courses');
  await p.goto(`${BASE}/#/aujourdhui`); await p.waitForSelector('#toast.show', { state: 'hidden', timeout: 8000 }).catch(() => {});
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
