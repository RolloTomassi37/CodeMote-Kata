const v='arch-shell-13'
const shell=['./','index.html','app.js?v=13','login-art.js?v=2','login-art.css?v=1','chronicle.js?v=4','chronicle.css?v=3','accounts.css?v=10','style.css?v=6','stylekit-themes.css?v=8','inter-latin.woff2?v=8','icons.js?v=4','mark.svg','app.webmanifest?v=8','lake.webp','icon-180.png?v=4','icon-192.png?v=4','icon-512.png?v=4',
 'tutor-name.js?v=1','study-reader.js?v=8.3','portrait-motion.mjs?v=8.3','study-reader.css?v=8.3',
 'study-companion.js?v=2','study-companion.css?v=2','study-cues.js?v=1','study-player.js?v=1']
const urls=shell.map(path=>new URL(path,self.registration.scope).href)
self.addEventListener('install',e=>e.waitUntil(caches.open(v).then(c=>c.addAll(urls)).then(()=>self.skipWaiting())))
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('arch-shell-')&&k!==v).map(k=>caches.delete(k)))).then(()=>self.clients.claim())))
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET'||!urls.includes(e.request.url))return
 e.respondWith(caches.open(v).then(async c=>{
  let cached=await c.match(e.request)
  if(cached&&!e.request.mode.includes('navigate')) return cached
  try{return await fetch(e.request)}catch{ return cached||Response.error() }
 }))
})
