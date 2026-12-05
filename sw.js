/* Service worker: app shell offline + cache delle tile già viste */
const WEB = '75d21066';
const VERSION = 'dp-v0.7.0-' + WEB;
const W = './mobile/www/';
const SHELL = ['./', './index.html', './admin.html', './app.css', './admin.js', './config.js', './manifest.json', './icons/icon-192.png', './icons/icon-512.png',
  W + 'app.js?v=' + WEB, W + 'dizionario.js?v=' + WEB, W + 'i18n.js?v=' + WEB, W + 'app.css?v=' + WEB, W + 'chiavi.js?v=' + WEB, W + 'vendor/maplibre-gl.js?v=' + WEB, W + 'vendor/maplibre-gl.css?v=' + WEB, W + 'vendor/atkinson-400.woff2', W + 'vendor/atkinson-700.woff2'];
const TILE_CACHE = 'dp-tiles'; const TILE_MAX = 1500;

self.addEventListener('install', (e) => { e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
const TENGO = [TILE_CACHE, 'dp-zone', 'dp-poi']; // tessere viste, zone scaricate per l'uso senza rete, luoghi per tipo: non si cancellano a ogni versione
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION && !TENGO.includes(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });

self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET') return;
  if (/supabase\.co|nominatim|photon|tomtom|openstreetmap\.de|challenges\.cloudflare\.com/.test(u.hostname)) return; // sempre in rete
  const isTile = /tile\.openstreetmap\.org|arcgisonline\.com|tiles\.openfreemap\.org/.test(u.hostname);
  if (isTile) {
    e.respondWith(caches.open(TILE_CACHE).then(async (c) => {
      const hit = await c.match(e.request); if (hit) return hit;
      try { const r = await fetch(e.request); if (r.ok) { c.put(e.request, r.clone()); trimTiles(c); } return r; }
      catch (err) { const z = await caches.open('dp-zone').then((zc) => zc.match(e.request)).catch(() => null); return z || new Response('', { status: 503 }); } // senza rete: le tessere delle zone scaricate
    }));
    return;
  }
  // shell: rete prima (per avere aggiornamenti), cache se offline
  e.respondWith(fetch(e.request).then((r) => { if (r.ok && (u.origin === location.origin || SHELL.includes(e.request.url))) caches.open(VERSION).then((c) => c.put(e.request, r.clone())); return r; })
    .catch(() => caches.match(e.request).then((h) => h || caches.match('./index.html'))));
});
async function trimTiles(c) { const ks = await c.keys(); if (ks.length > TILE_MAX) for (const k of ks.slice(0, ks.length - TILE_MAX)) c.delete(k); }
