const V = 'sb-shell-v7';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'css/app.css', 'js/main.js', 'js/api.js', 'js/store.js', 'js/ui.js', 'js/screens.js', 'js/dashboard.js', 'js/decisions.js', 'js/admin.js', 'fonts/caveat-latin-400-normal.woff2', 'fonts/caveat-latin-700-normal.woff2', 'icons/icon.svg', 'icons/icon-192.png', 'icons/icon-512.png'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(V).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== V).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });

function idbGet(key) {
  return new Promise((res) => {
    const r = indexedDB.open('sb', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('kv'); r.result.createObjectStore('outbox', { autoIncrement: true }); };
    r.onerror = () => res(undefined);
    r.onsuccess = () => { const q = r.result.transaction('kv').objectStore('kv').get(key); q.onsuccess = () => res(q.result); q.onerror = () => res(undefined); };
  });
}
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { 'Content-Type': 'application/json' } });

self.addEventListener('fetch', (e) => {
  const req = e.request, url = new URL(req.url);
  if (url.origin !== location.origin || req.method !== 'GET') return;
  if (url.pathname.startsWith('/api/')) {
    // Réseau d'abord ; hors ligne : dernier instantané /api/sync (IndexedDB)
    e.respondWith(fetch(req).catch(async () => {
      if (url.pathname === '/api/sync') { const s = await idbGet('sync'); if (s) return json(s.data); }
      return json({ offline: true }, 503);
    }));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then((hit) => hit || fetch(req).then((r) => {
    if (r.ok) { const c = r.clone(); caches.open(V).then((ca) => ca.put(req, c)); }
    return r;
  })));
});
