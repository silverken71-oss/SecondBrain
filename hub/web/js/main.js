import * as api from './api.js';
import { SCREENS, TITLES } from './screens.js';
import { h, toast, sheet, timeFr } from './ui.js';

const $ = (id) => document.getElementById(id);
const main = $('main');
const ROUTES = { aujourdhui: 'today', courses: 'courses', taches: 'taches', documents: 'documents', plus: 'plus', agenda: 'agenda', mails: 'mails', maison: 'maison', voyages: 'voyages', reglages: 'reglages' };
const PLUS = [['agenda', 'Agenda', '📅', false], ['mails', 'Mails', '✉️', true], ['maison', 'Maison', '🏠', true], ['voyages', 'Voyages', '✈️', true], ['reglages', 'Réglages', '⚙️', false]];
const NAV = [['aujourdhui', 'Aujourd’hui', '☀️', false], ['courses', 'Courses', '🛒', false], ['taches', 'Tâches', '✅', false], ['documents', 'Documents', '📄', true], ['plus', 'Plus', '⋯', false]];
const isChild = () => api.state.me?.role === 'enfant';
let seq = 0;

function renderNav(cur) {
  const sub = PLUS.some((p) => p[0] === cur);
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
  const key = location.hash.replace(/^#\//, '').split('?')[0] || 'aujourdhui';
  const name = ROUTES[key] || 'today';
  const cur = ROUTES[key] ? key : 'aujourdhui';
  if (!api.getToken()) return welcome();
  document.body.classList.remove('bare');
  if (!api.state.me) { try { api.state.me = await api.get('/me'); } catch (e) { if (e instanceof api.AuthError) return authFail(); api.state.me = { name: '', role: 'adulte' }; } }
  const adultOnly = ['mails', 'documents', 'maison', 'voyages'];
  const eff = isChild() && adultOnly.includes(name) ? 'today' : name;
  renderNav(cur); $('title').textContent = TITLES[eff] || 'SecondBrain';
  document.title = 'SecondBrain · ' + $('title').textContent;
  const el = h('div', { class: 'screen' });
  const rerender = () => route();
  try {
    if (eff === 'plus') {
      el.append(h('ul', { class: 'list grid' }, PLUS.filter((p) => !(p[3] && isChild())).map(([k, l, i]) => h('li', null, h('a', { class: 'tile', href: '#/' + k }, h('span', { 'aria-hidden': 'true' }, i), l)))));
    } else {
      if (PLUS.some((p) => p[0] === eff)) el.append(h('a', { class: 'back', href: '#/plus' }, '← Plus'));
      await SCREENS[eff](el, rerender);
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
if (SR) {
  const mic = $('mic'); mic.hidden = false;
  mic.addEventListener('click', () => {
    const r = new SR(); r.lang = 'fr-FR'; r.interimResults = false; r.maxAlternatives = 1;
    mic.classList.add('on'); mic.setAttribute('aria-pressed', 'true');
    const end = () => { mic.classList.remove('on'); mic.setAttribute('aria-pressed', 'false'); };
    r.onresult = (ev) => { $('cmd-text').value = ev.results[0][0].transcript; $('cmd').requestSubmit(); };
    r.onerror = () => { end(); toast('Micro indisponible. Utilisez la dictée du clavier.'); };
    r.onend = end; try { r.start(); } catch { end(); }
  });
} else $('mic-hint').hidden = false;

if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
api.replay().then(status);
route();
