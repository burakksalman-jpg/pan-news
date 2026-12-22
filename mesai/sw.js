const A='dm1';
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(clients.claim()));
// önce internet, internet yoksa son indirilen
self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
 e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(A).then(a=>a.put(e.request,c)))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true})))});
