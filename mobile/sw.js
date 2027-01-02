const scope='nd-shell-'+self.registration.scope+'-'; const version=scope+'49.0'
const assets=['./','index.html','style.css','app.mjs','contacts.mjs','brief.mjs','workspace.mjs','meeting.mjs','relations.mjs','newprofile.mjs','recall.mjs','profile.mjs','export.mjs','skills/networker-recall/scripts/prepare.mjs','atlas.mjs','icon.png','manifest.webmanifest']
self.addEventListener('install',event=>event.waitUntil(caches.open(version).then(cache=>cache.addAll(assets)).then(()=>self.skipWaiting())))
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for(const key of await caches.keys()) if(key.startsWith(scope) && key!==version) await caches.delete(key)
  await self.clients.claim()
})()))
self.addEventListener('fetch',event=>{
  // Prefer the installed Mac release while connected, retaining offline fallback.
  if(self.location.hostname==='127.0.0.1' && assets.some(asset=>new URL(asset,self.registration.scope).href===event.request.url)){
    event.respondWith(fetch(event.request,{cache:'no-store'}).catch(()=>caches.match(event.request)))
    return
  }
  if(assets.some(asset=>new URL(asset,self.registration.scope).href===event.request.url))
    event.respondWith(caches.open(version).then(cache=>cache.match(event.request)).then(hit=>hit || fetch(event.request)))
})
