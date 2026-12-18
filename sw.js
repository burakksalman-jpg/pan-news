// Önce internetten en yenisi; internet 3 saniyede cevap vermezse ya da yoksa son kayıtlı kopya.
const C = 'pan-news-v1';
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  const key = e.request.url.split('?')[0];
  const net = fetch(e.request).then(r => {
    if (r.ok) { const copy = r.clone(); caches.open(C).then(c => c.put(key, copy)); }
    return r;
  });
  e.respondWith(new Promise(resolve => {
    let done = false;
    const give = r => { if (!done && r) { done = true; resolve(r); } };
    const t = setTimeout(() => caches.match(key).then(give), 3000);
    net.then(r => { clearTimeout(t); give(r); })
       .catch(() => caches.match(key).then(r => { if (r) give(r); else if (!done) { done = true; resolve(Response.error()); } }));
  }));
});
