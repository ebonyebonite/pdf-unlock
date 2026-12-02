/* サービスワーカー: 一度開いたら、以後はネットにつながっていなくても起動できるようにする。
 * 保存してある版をすぐ返し、つながっているときは裏で最新版を取って次回に備える。
 * 中身を変えたら VERSION を上げる (古い保存を消すため)。 */
"use strict";
const VERSION = "1.0.0";
const CACHE = `pdf-unlock-${VERSION}`;
const FILES = ["./", "index.html", "manifest.webmanifest", "icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) if (key.startsWith("pdf-unlock-") && key !== CACHE) await caches.delete(key);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req, { ignoreSearch: true });
    const update = fetch(req).then((res) => {
      if (res.ok) cache.put(req, res.clone());
      return res;
    }).catch(() => null);
    if (hit) { event.waitUntil(update); return hit; }
    return (await update) || new Response("オフラインのため読み込めません", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  })());
});
