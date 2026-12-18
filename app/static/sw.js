// Cache the shell only. Session state always requires a live connection.
const cacheName = "bricksplit-shell-v1";
const files = [
  "/",
  "/logo.svg",
  "/scan.svg",
  "/font.woff2",
  "/style.css",
  "/bundle.js",
  "/manifest.webmanifest",
];
self.addEventListener("install", (e) =>
  e.waitUntil(caches.open(cacheName).then((cache) => cache.addAll(files))),
);
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (
    e.request.method !== "GET" ||
    url.origin !== location.origin ||
    !files.includes(url.pathname)
  )
    return;
  e.respondWith(fetch(e.request).catch(() => caches.match(url.pathname)));
});
