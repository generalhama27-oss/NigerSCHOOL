// Le service worker ne conserve ni requête API, ni réponse authentifiée.
const files = __FILES__.map(f=>new URL(f,self.registration.scope).href);
const cacheName = "ns-teacher-v1:"+files.join("|");
self.addEventListener("install",event=>event.waitUntil(caches.open(cacheName).then(c=>c.addAll(files))));
self.addEventListener("activate",event=>event.waitUntil((async()=>{
  for (const k of await caches.keys())
    if(k.startsWith("ns-teacher-v1:") && k!==cacheName) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener("fetch",event=>{
  const url = event.request.url;
  if (event.request.method==="GET" && files.includes(url))
    event.respondWith(caches.open(cacheName).then(async c=>await c.match(url) || fetch(event.request)));
});
