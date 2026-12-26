// Card Hunt phone app: works offline with the last pages it saw.
// Site pages: network first, saved copy when offline. App shell and images: saved copy first.
const V = 'cardhunt-v43';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './hunt.js'];
const PAGES = /\/(index\.html|in_review\.html|pipeline\.html)$|\/app\/(hunt|gempire|gradeimg)\.json$/;

self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  if (u.pathname.includes('/money/') || u.pathname.includes('/data/')) return; // never store Money data
  if (PAGES.test(u.pathname)) {
    e.respondWith(fetch(r, { cache: 'no-cache' }).then(res => {
      if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(r, cp)); }
      return res;
    }).catch(() => caches.match(r).then(m => {
      if (!m) throw new Error('offline');
      const h = new Headers(m.headers); h.set('x-offline-copy', '1');
      return m.blob().then(b => new Response(b, { status: 200, headers: h }));
    })));
    return;
  }
  if (/\.(jpg|jpeg|png|webp)$/i.test(u.pathname) || u.pathname.includes('/app/')) {
    e.respondWith(caches.match(r).then(m => m || fetch(r).then(res => {
      if (res.ok) { const cp = res.clone(); caches.open(V).then(c => c.put(r, cp)); }
      return res;
    })));
  }
});
