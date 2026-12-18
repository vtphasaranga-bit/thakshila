const C = "thakshila-v1";
self.addEventListener("install", e => e.waitUntil(caches.open(C).then(c => c.addAll(["/", "/static/icon-192.png"]))));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || e.request.url.includes("/api/")) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
