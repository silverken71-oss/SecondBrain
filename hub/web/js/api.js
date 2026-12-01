import { kvGet, kvSet, outboxAdd, outboxAll, outboxDel } from './store.js';

const TOKEN = 'sb_token';
export const getToken = () => localStorage.getItem(TOKEN) || '';
export const setToken = (t) => localStorage.setItem(TOKEN, t.trim());
export const logout = () => localStorage.removeItem(TOKEN);

export const state = { offline: !navigator.onLine, stamp: null, me: null, listeners: new Set() };
const emit = () => state.listeners.forEach((f) => f());

export class AuthError extends Error {}

async function raw(method, path, body) {
  const r = await fetch('/api' + path, {
    method,
    headers: { Authorization: 'Bearer ' + getToken(), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (r.status === 401) throw new AuthError('401');
  if (!r.ok) { const e = new Error('HTTP ' + r.status); e.status = r.status; throw e; }
  return r.json();
}

// Extraction d'une route depuis l'instantané /api/sync (clés tolérantes)
function fromSnap(snap, path) {
  if (!snap) return undefined;
  const p = path.split('?')[0];
  const pick = (...ks) => { for (const k of ks) if (snap[k] !== undefined) return snap[k]; };
  const map = {
    '/me': () => snap.me, '/today': () => pick('today'), '/tasks': () => pick('tasks'),
    '/shopping': () => pick('shopping'), '/calendar': () => pick('calendar'), '/mails': () => pick('mails'),
    '/documents': () => pick('documents', 'docs'), '/documents/expiring': () => pick('expiring_docs', 'documents_expiring', 'expiring'),
    '/house/items': () => pick('house_items') ?? snap.house?.items, '/house/maintenance': () => pick('house_maintenance') ?? snap.house?.maintenance,
    '/trips': () => pick('trips'),
  };
  return map[p]?.();
}

export async function saveSnapshot() {
  try { const s = await raw('GET', '/sync'); await kvSet('sync', { data: s, ts: Date.now() }); state.stamp = Date.now(); emit(); } catch (e) { if (e instanceof AuthError) throw e; }
}

async function snapshot() { return (await kvGet('sync')) || null; }

export async function get(path) {
  try {
    const d = await raw('GET', path);
    if (state.offline) { state.offline = false; emit(); }
    return d;
  } catch (e) {
    if (e instanceof AuthError) throw e;
    const snap = await snapshot();
    state.offline = true; state.stamp = snap?.ts || null; emit();
    const v = fromSnap(snap?.data, path);
    if (v === undefined) throw e;
    return v;
  }
}

export async function pendingCount() { return (await outboxAll()).length; }

// POST avec file d'attente hors ligne. Retourne {queued:true} si mis en file.
export async function post(path, body, { queue = true } = {}) {
  if (!navigator.onLine && queue) { await outboxAdd({ path, body }); emit(); return { queued: true }; }
  try { return await raw('POST', path, body); }
  catch (e) {
    if (e instanceof AuthError || e.status || !queue) throw e;
    await outboxAdd({ path, body }); state.offline = true; emit(); return { queued: true };
  }
}

let replaying = false;
export async function replay() {
  if (replaying || !navigator.onLine) return 0;
  replaying = true; let n = 0;
  try {
    for (const it of await outboxAll()) {
      try { await raw('POST', it.path, it.body); await outboxDel(it.key); n++; }
      catch (e) { if (e.status && !(e instanceof AuthError)) { await outboxDel(it.key); } else break; }
    }
  } finally { replaying = false; emit(); }
  return n;
}

// PUT / DELETE : toujours en ligne (pas de file d'attente)
export const put = (path, body) => raw('PUT', path, body);
export const del = (path) => raw('DELETE', path);
