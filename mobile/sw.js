const scope='nd-shell-'+self.registration.scope+'-'; const version=scope+'20.1'
const assets=['./','index.html','style.css','app.mjs','workspace.mjs','recall.mjs','profile.mjs','atlas.mjs','icon.png','manifest.webmanifest']
self.addEventListener('install',event=>event.waitUntil(caches.open(version).then(cache=>cache.addAll(assets)).then(()=>self.skipWaiting())))
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const key of await caches.keys()) if(key.startsWith(scope) && key!==version) await caches.delete(key)
  await self.clients.claim()
})()))
self.addEventListener('fetch',event=>{
  if(assets.some(asset=>new URL(asset,self.registration.scope).href===event.request.url))
    event.respondWith(caches.open(version).then(cache=>cache.match(event.request)).then(hit=>hit || fetch(event.request)))
})
