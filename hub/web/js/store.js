// IndexedDB: kv (instantané /api/sync) + outbox (actions hors ligne)
let dbp;
function db() {
  if (!dbp) dbp = new Promise((res, rej) => {
    const r = indexedDB.open('sb', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('kv'); r.result.createObjectStore('outbox', { autoIncrement: true }); };
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
  return dbp;
}
async function tx(store, mode, fn) {
  const d = await db();
  return new Promise((res, rej) => {
    const t = d.transaction(store, mode); const out = fn(t.objectStore(store));
    t.oncomplete = () => res(out.result); t.onerror = () => rej(t.error);
  });
}
export const kvGet = (k) => tx('kv', 'readonly', (s) => s.get(k));
export const kvSet = (k, v) => tx('kv', 'readwrite', (s) => s.put(v, k));
export const outboxAdd = (item) => tx('outbox', 'readwrite', (s) => s.add(item));
export const outboxAll = async () => {
  const d = await db();
  return new Promise((res, rej) => {
    const items = []; const c = d.transaction('outbox').objectStore('outbox').openCursor();
    c.onsuccess = () => { const cur = c.result; if (cur) { items.push({ key: cur.key, ...cur.value }); cur.continue(); } else res(items); };
    c.onerror = () => rej(c.error);
  });
};
export const outboxDel = (key) => tx('outbox', 'readwrite', (s) => s.delete(key));
export const outboxClear = () => tx('outbox', 'readwrite', (s) => s.clear());
