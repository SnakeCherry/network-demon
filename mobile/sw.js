const version='nd-shell-13.2'
const assets=['./','index.html','style.css','app.mjs','recall.mjs','icon.png','manifest.webmanifest']
self.addEventListener('install',event=>event.waitUntil(caches.open(version).then(cache=>cache.addAll(assets))))
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const key of await caches.keys()) if(key.startsWith('nd-shell-') && key!==version) await caches.delete(key)
  await self.clients.claim()
})()))
self.addEventListener('fetch',event=>{
  if(assets.some(asset=>new URL(asset,self.registration.scope).href===event.request.url))
    event.respondWith(caches.open(version).then(cache=>cache.match(event.request)).then(hit=>hit || fetch(event.request)))
})
