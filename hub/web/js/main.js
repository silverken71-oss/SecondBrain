import * as api from './api.js';
import { SCREENS, TITLES } from './screens.js';
import { h, toast, sheet, timeFr } from './ui.js';
import { dashboard } from './dashboard.js';
import { decisions } from './decisions.js';
import { factures, pro } from './admin.js';

const $ = (id) => document.getElementById(id);
const main = $('main');
const ROUTES = { aujourdhui: 'today', courses: 'courses', taches: 'taches', documents: 'documents', plus: 'plus', tableau: 'tableau', agenda: 'agenda', mails: 'mails', decisions: 'decisions', factures: 'factures', pro: 'pro', maison: 'maison', voyages: 'voyages', stocks: 'stocks', reglages: 'reglages' };
const PLUS = [['tableau', 'Tableau de bord', '🗂️', false], ['agenda', 'Agenda', '📅', false], ['documents', 'Documents', '📄', true], ['mails', 'Mails', '✉️', true], ['factures', 'Factures', '🧾', false], ['pro', 'Planning pro', '🩺', true], ['maison', 'Maison', '🏠', true], ['voyages', 'Voyages', '✈️', true], ['stocks', 'Stocks', '📦', false], ['reglages', 'Réglages', '⚙️', false]];
const NAV = [['aujourdhui', 'Aujourd’hui', '☀️', false], ['courses', 'Courses', '🛒', false], ['taches', 'Tâches', '✅', false], ['decisions', 'Décisions', '📬', true], ['plus', 'Plus', '⋯', false]];
const isChild = () => ['enfant', 'ecran'].includes(api.state.me?.role);

// Mode kiosque (écran de l'iMac) : #/aujourdhui?kiosk=1&token=… — le jeton est stocké puis retiré de l'adresse.
(() => {
  const [path, qs] = location.hash.split('?');
  const p = new URLSearchParams(qs || '');
  if (!p.has('token') && !p.has('kiosk')) return;
  if (p.get('token')) api.setToken(p.get('token'));
  const kioskOn = p.get('kiosk') === '1';
  if (kioskOn) localStorage.setItem('sb_kiosk', '1');
  if (p.get('kiosk') === '0') localStorage.removeItem('sb_kiosk');
  p.delete('token'); p.delete('kiosk');
  const dest = kioskOn ? '#/tableau' : (path || '#/aujourdhui'); // l'écran de l'iMac ouvre le tableau de bord
  history.replaceState(null, '', location.pathname + dest + (p.toString() ? '?' + p : ''));
})();
const KIOSK = localStorage.getItem('sb_kiosk') === '1';
if (KIOSK) NAV[0] = ['tableau', 'Tableau', '🗂️', false];
const HOME = KIOSK ? 'tableau' : 'aujourdhui';
if (KIOSK) {
  document.body.classList.add('kiosk');
  const clock = h('span', { class: 'clock', 'aria-hidden': 'true' });
  document.querySelector('header.top').append(clock);
  const tick = () => { clock.textContent = new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }); };
  tick(); setInterval(tick, 15000);
  // Rafraîchit l'écran toutes les 5 minutes, et revient à « Aujourd'hui » après 3 minutes sans activité.
  let idle = 0;
  ['pointerdown', 'keydown', 'mousemove'].forEach((ev) => addEventListener(ev, () => { idle = 0; }, { passive: true }));
  setInterval(() => {
    idle += 1;
    if (idle >= 3 && !location.hash.startsWith('#/tableau')) location.hash = '#/tableau';
  }, 60000);
  setInterval(() => { if (location.hash.startsWith('#/tableau') || !location.hash) route(); }, 300000);
}
let seq = 0;

function renderNav(cur) {
  const sub = !NAV.some((n) => n[0] === cur) && PLUS.some((p) => p[0] === cur);
  $('nav').replaceChildren(...NAV.filter((n) => !(n[3] && isChild())).map(([k, l, i]) =>
    h('a', { href: '#/' + k, 'aria-current': (k === cur || (k === 'plus' && sub)) ? 'page' : null }, h('span', { 'aria-hidden': 'true', class: 'ico' }, i), l)));
}

function welcome() {
  document.body.classList.add('bare');
  const t = h('input', { type: 'password', id: 'tok0', autocomplete: 'off' });
  main.replaceChildren(h('section', { class: 'card welcome' }, h('h2', null, 'Bienvenue'), h('p', null, 'Entrez votre jeton d’accès pour commencer.'),
    h('p', { class: 'muted' }, 'En mode démo, le jeton est « demo ».'),
    h('form', { class: 'addform', onsubmit: (e) => { e.preventDefault(); if (!t.value.trim()) return; api.setToken(t.value); location.hash = '#/aujourdhui'; location.reload(); } },
      h('label', { class: 'field' }, h('span', null, 'Jeton d’accès'), t), h('button', { class: 'btn', type: 'submit' }, 'Continuer'))));
  $('title').textContent = 'SecondBrain';
}

async function route() {
  const my = ++seq;
  const key = location.hash.replace(/^#\//, '').split('?')[0] || HOME;
  const name = ROUTES[key] || 'today';
  const cur = ROUTES[key] ? key : HOME;
  if (!api.getToken()) return welcome();
  document.body.classList.remove('bare');
  if (!api.state.me) { try { api.state.me = await api.get('/me'); } catch (e) { if (e instanceof api.AuthError) return authFail(); api.state.me = { name: '', role: 'adulte' }; } }
  const adultOnly = ['mails', 'decisions', 'pro', 'documents', 'maison', 'voyages'];
  const eff = isChild() && adultOnly.includes(name) ? 'today' : name;
  if (eff !== 'tableau') document.querySelectorAll('header.top .legend, header.top .load, header.top .wx').forEach((n) => n.remove());
  renderNav(cur); $('title').textContent = TITLES[eff] || 'SecondBrain';
  if (KIOSK && eff === 'tableau') $('title').textContent = new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' }).replace(/^./, (c) => c.toUpperCase());
  document.title = 'SecondBrain · ' + $('title').textContent;
  const el = h('div', { class: 'screen', 'data-screen': eff });
  const rerender = () => route();
  try {
    if (eff === 'plus') {
      el.append(h('ul', { class: 'list grid' }, PLUS.filter((p) => !(p[3] && isChild())).map(([k, l, i]) => h('li', null, h('a', { class: 'tile', href: '#/' + k }, h('span', { 'aria-hidden': 'true' }, i), l)))));
    } else {
      if (PLUS.some((p) => p[0] === eff) && !NAV.some((n) => ROUTES[n[0]] === eff)) el.append(h('a', { class: 'back', href: '#/plus' }, '← Plus'));
      await ({ tableau: dashboard, decisions, factures, pro }[eff] || SCREENS[eff])(el, rerender);
    }
  } catch (e) {
    if (e instanceof api.AuthError) return authFail();
    el.append(h('p', { class: 'warn', role: 'alert' }, 'Impossible de charger cet écran. Réessayez plus tard.'));
  }
  if (my !== seq) return;
  const keepScroll = main.dataset.k === eff ? window.scrollY : 0;
  main.replaceChildren(el); main.dataset.k = eff; window.scrollTo(0, keepScroll);
  if (!keepScroll) main.focus({ preventScroll: true });
  if (!api.state.offline) api.saveSnapshot().catch(() => {});
}

function authFail() {
  sessionStorage.setItem('sb_auth_msg', '1');
  if (location.hash !== '#/reglages') location.hash = '#/reglages'; else route();
}

function status() {
  const off = $('offline');
  off.hidden = !api.state.offline;
  if (api.state.offline) off.textContent = 'Hors ligne — données du ' + (api.state.stamp ? timeFr(new Date(api.state.stamp)) : '--:--');
  api.pendingCount().then((n) => { const p = $('pending'); p.hidden = !n; p.textContent = n + (n > 1 ? ' actions en attente' : ' action en attente'); });
}
api.state.listeners.add(status);
window.addEventListener('offline', () => { api.state.offline = true; status(); });
window.addEventListener('online', async () => { const n = await api.replay(); api.state.offline = false; status(); if (n) { toast(n + ' action(s) envoyée(s).'); route(); } });
window.addEventListener('hashchange', route);

// Barre de consigne
const INTENTS = { 'courses.ajouter': 'Ajouter aux courses', 'rappel.creer': 'Créer un rappel', 'tache.creer': 'Créer une tâche', 'note.creer': 'Enregistrer une note', inconnu: 'Consigne non comprise' };
$('cmd').addEventListener('submit', async (e) => {
  e.preventDefault();
  const inp = $('cmd-text'); const text = inp.value.trim(); if (!text) return;
  try {
    if (!navigator.onLine) { await api.post('/commands', { text, dry_run: false }); inp.value = ''; return toast('Consigne gardée. Elle partira au retour du réseau.'); }
    const r = await api.post('/commands', { text, dry_run: true }, { queue: false });
    if (r.executed) { inp.value = ''; toast(r.preview || 'C’est fait.'); return route(); }
    if (r.intent === 'inconnu') return toast('Je n’ai pas compris. ' + (r.preview || 'Essayez : « Ajoute du lait aux courses ».'));
    const ok = await sheet(INTENTS[r.intent] || r.intent, r.preview || text);
    if (!ok) return toast('Annulé.');
    const r2 = await api.post('/commands', { text, dry_run: false }); inp.value = '';
    toast(r2.queued ? 'Consigne gardée. Elle partira au retour du réseau.' : (r2.preview || 'C’est fait.')); route();
  } catch (err) { if (err instanceof api.AuthError) return authFail(); toast('Échec de la consigne. Réessayez.'); }
});
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SR && !KIOSK) {
  const mic = $('mic'); mic.hidden = false;
  mic.addEventListener('click', () => {
    const r = new SR(); r.lang = 'fr-FR'; r.interimResults = false; r.maxAlternatives = 1;
    mic.classList.add('on'); mic.setAttribute('aria-pressed', 'true');
    const end = () => { mic.classList.remove('on'); mic.setAttribute('aria-pressed', 'false'); };
    r.onresult = (ev) => { $('cmd-text').value = ev.results[0][0].transcript; $('cmd').requestSubmit(); };
    r.onerror = () => { end(); toast('Micro indisponible. Utilisez la dictée du clavier.'); };
    r.onend = end; try { r.start(); } catch { end(); }
  });
} else if (!KIOSK) $('mic-hint').hidden = false;

if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
api.replay().then(status);
route();
