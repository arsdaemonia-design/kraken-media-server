/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — Service Worker (sw.js)
 * Gestiona el caché de App Shell (incluyendo los módulos CSS/JS) y archivos
 * multimedia para reproducción en modo Offline PWA.
 * ============================================================================
 */
const _SW_PARAMS = new URL(self.location.href).searchParams;
const VERSION = _SW_PARAMS.get('v') || '5.0.2.44.30';
const OFFLINE_MEDIA_CACHE = 'kraken-offline-media-v1';
const APP_CACHE = `kraken-app-${VERSION}`;
const THUMBS_CACHE = 'kraken-thumbs-v2';
const SW_STATE_URL = '/__kraken_sw_state__';
const IS_NATIVE_MOBILE_APK = _SW_PARAMS.get('native') === '1'
  || /KrakenMobile|;\s*wv\)/i.test((self.navigator && self.navigator.userAgent) || '');
let offlineMode = false;
let nativeOffline = false;
let offlineModeLoaded = false;

async function getOfflineMode() {
  if (offlineModeLoaded) return offlineMode;
  try {
    const cache = await caches.open(OFFLINE_MEDIA_CACHE);
    const res = await cache.match(SW_STATE_URL);
    if (res) {
      const data = await res.json();
      offlineMode = !!data.offlineMode;
      nativeOffline = !!data.nativeOffline;
    }
  } catch (_) {}
  offlineModeLoaded = true;
  return offlineMode;
}

async function persistOfflineMode(enabled, isNative = null) {
  offlineMode = !!enabled;
  if (typeof isNative === 'boolean') nativeOffline = isNative;
  offlineModeLoaded = true;
  try {
    const cache = await caches.open(OFFLINE_MEDIA_CACHE);
    await cache.put(
      SW_STATE_URL,
      new Response(JSON.stringify({ offlineMode, nativeOffline }), {
        headers: { 'Content-Type': 'application/json' }
      })
    );
  } catch (_) {}
}

const APP_SHELL = [
  '/',
  '/manifest.json',
  '/static/default_cover.jpg',
  '/assets/kraken.ico',
  '/assets/kraken.svg',
  '/assets/kraken-192.png',
  '/assets/kraken-512.png',
  '/assets/kraken-maskable-512.png',
  '/assets/apple-touch-icon.png',
  '/assets/tailwind.min.js',
  '/assets/fontawesome.min.css',
  '/assets/webfonts/fa-solid-900.woff2',
  '/assets/webfonts/fa-regular-400.woff2',
  '/assets/webfonts/fa-brands-400.woff2',
  '/assets/webfonts/fa-v4compatibility.woff2',
  '/assets/qrcode.min.js',
  '/assets/hls.min.js',
  '/assets/artplayer.js',
  '/assets/artplayer-plugin-chromecast.js',
  '/assets/offline.js',
  '/assets/css/kraken.css',
  '/assets/css/seasonal.css',
  '/assets/js/head-config.js',
  '/assets/js/tv-lite.js',
  '/assets/js/auth.js',
  '/assets/js/account-security.js',
  '/assets/js/seasonal.js',
  '/assets/js/hero_series.js',
  '/assets/js/state.js',
  '/assets/js/video-synapse.js',
  '/assets/js/video-catalog.js',
  '/assets/js/video-collections.js',
  '/assets/js/admin-settings.js',
  '/assets/js/account-menu.js',
  '/assets/js/playlists-batch.js',
  '/assets/js/song-actions.js',
  '/assets/js/folders.js',
  '/assets/js/maintenance.js',
  '/assets/js/cover-fixer.js',
  '/assets/js/tag-editor.js',
  '/assets/js/equalizer.js',
  '/assets/js/audio-player.js',
  '/assets/js/podcasts.js',
  '/assets/js/video-player.js',
  '/assets/js/dynamic-music.js',
  '/assets/js/library-render.js',
  '/assets/js/downloader-tools.js',
  '/assets/js/radar-remote.js',
  '/assets/js/devices.js',
  '/assets/js/lyrics-share.js',
  '/assets/js/app-init.js',
  '/assets/js/console.js',
  '/assets/seasonal/spring_blossom.svg',
  '/assets/seasonal/summer_sunwave.svg',
  '/assets/seasonal/autumn_leaf.svg',
  '/assets/seasonal/halloween_pumpkin.svg',
  '/assets/seasonal/muertos_cempasuchil.svg',
  '/assets/seasonal/snowflake_frost.svg',
  '/assets/seasonal/kraken_winter_hat.svg'
];

// Imágenes: si faltan, la app funciona igual. Todo lo demás es imprescindible para abrir sin red.
const isOptionalShellFile = url => /\.(?:png|svg|ico|jpg)$/i.test(url);

async function addToShell(cache, url, attempts = 3) {
  for (let i = 1; ; i++) {
    try {
      await cache.add(url);
      return;
    } catch (err) {
      if (i >= attempts) throw err;
      await new Promise(resolve => setTimeout(resolve, 400 * i));
    }
  }
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    await caches.open(OFFLINE_MEDIA_CACHE);
    const existedBefore = await caches.has(APP_CACHE);
    const appCache = await caches.open(APP_CACHE);
    const results = await Promise.allSettled(APP_SHELL.map(url => addToShell(appCache, url)));
    const missing = APP_SHELL.filter((url, i) => results[i].status === 'rejected' && !isOptionalShellFile(url));
    if (missing.length) {
      // Versión a medias: no se instala. Sigue activa la anterior con su caché completa y se reintenta después.
      if (!existedBefore) await caches.delete(APP_CACHE);
      throw new Error(`Actualización incompleta (${missing.length} archivos sin descargar)`);
    }
    self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE);
    await Promise.all(keys.map(async key => {
      if (key === OFFLINE_MEDIA_CACHE || key === APP_CACHE || key === THUMBS_CACHE) return;
      // Migrar pistas descargadas de cachés legacy kraken-offline-* antes de borrarlas
      if (key.startsWith('kraken-offline-')) {
        try {
          const oldCache = await caches.open(key);
          const reqs = await oldCache.keys();
          for (const req of reqs) {
            const existing = await mediaCache.match(req.url);
            if (!existing) {
              const res = await oldCache.match(req);
              if (res && res.ok) await mediaCache.put(req.url, res);
            }
          }
        } catch (_) {}
      }
      await caches.delete(key);
    }));
    await self.clients.claim();
  })());
});

async function cacheFirst(request, targetCacheName = OFFLINE_MEDIA_CACHE, fallbackCacheName = null) {
  const cache = await caches.open(targetCacheName);
  let cached = await cache.match(request);
  if (!cached && fallbackCacheName) {
    const fbCache = await caches.open(fallbackCacheName);
    cached = await fbCache.match(request);
  }
  if (cached) return cached;
  const res = await fetch(request);
  if (res.ok) cache.put(request, res.clone());
  return res;
}

async function cacheOnly(request, cacheName, fallbackCacheName = null) {
  const cache = await caches.open(cacheName);
  let cached = await cache.match(request.url, { ignoreSearch: true });
  if (!cached && fallbackCacheName) {
    const fbCache = await caches.open(fallbackCacheName);
    cached = await fbCache.match(request.url, { ignoreSearch: true });
  }
  if (cached) return cached;
  return new Response('', { status: 504, statusText: 'Offline mode' });
}

async function buildRangeResponse(cached, rangeHeader) {
  const blob = await cached.blob();
  const size = blob.size;
  const raw = String(rangeHeader || '');
  const suffixMatch = /bytes=-(\d+)/.exec(raw);
  const stdMatch = /bytes=(\d+)-(\d*)/.exec(raw);
  if ((!suffixMatch && !stdMatch) || size === 0) {
    const headers = new Headers(cached.headers);
    headers.set('Accept-Ranges', 'bytes');
    headers.set('Content-Length', String(size));
    return new Response(blob, { status: 200, headers });
  }
  let start = 0;
  let end = size - 1;
  if (suffixMatch) {
    const suffixLen = Number(suffixMatch[1]);
    if (!Number.isFinite(suffixLen) || suffixLen <= 0) {
      return new Response('', {
        status: 416,
        headers: { 'Content-Range': `bytes */${size}`, 'Accept-Ranges': 'bytes' }
      });
    }
    start = Math.max(0, size - suffixLen);
    end = size - 1;
  } else {
    start = Number(stdMatch[1]);
    end = stdMatch[2] ? Math.min(Number(stdMatch[2]), size - 1) : size - 1;
  }
  if (start < 0 || start >= size || start > end) {
    return new Response('', {
      status: 416,
      headers: { 'Content-Range': `bytes */${size}`, 'Accept-Ranges': 'bytes' }
    });
  }
  const chunk = blob.slice(start, end + 1);
  const headers = new Headers(cached.headers);
  headers.set('Content-Range', `bytes ${start}-${end}/${size}`);
  headers.set('Accept-Ranges', 'bytes');
  headers.set('Content-Length', String(chunk.size));
  return new Response(chunk, { status: 206, statusText: 'Partial Content', headers });
}

// Rutas /descargas/ guardadas para oír sin red. null = todavía no se sabe.
let offlineMediaPaths = null;

async function loadOfflineMediaPaths() {
  try {
    const cache = await caches.open(OFFLINE_MEDIA_CACHE);
    const found = new Set();
    for (const req of await cache.keys()) {
      const path = new URL(req.url).pathname;
      if (path.startsWith('/descargas/')) found.add(path);
    }
    offlineMediaPaths = found;
  } catch (_) {}
}

function noteOfflineMediaUrls(urls, present) {
  if (!offlineMediaPaths) return;
  for (const url of urls || []) {
    if (!url) continue;
    const path = new URL(url, self.location.origin).pathname;
    if (!path.startsWith('/descargas/')) continue;
    if (present) offlineMediaPaths.add(path);
    else offlineMediaPaths.delete(path);
  }
}

async function matchOfflineMedia(request) {
  const cache = await caches.open(OFFLINE_MEDIA_CACHE);
  const cached = await cache.match(request.url, { ignoreSearch: true });
  if (!cached) return null;
  const range = request.headers.get('Range');
  return range ? buildRangeResponse(cached, range) : cached;
}

async function serveMediaRequest(request) {
  const offline = await getOfflineMode();
  if (nativeOffline) return fetch(request);
  if (!offlineMediaPaths) await loadOfflineMediaPaths();
  if (offline) {
    return (await matchOfflineMedia(request)) || new Response('', { status: 504, statusText: 'Offline mode' });
  }

  // Modo Offline apagado: manda la red, pero si falla o tarda se usa la copia descargada
  if (offlineMediaPaths && !offlineMediaPaths.has(new URL(request.url).pathname)) return fetch(request);
  if (self.navigator && self.navigator.onLine === false) {
    const local = await matchOfflineMedia(request);
    if (local) return local;
  }
  const network = fetch(request);
  let timer = null;
  try {
    const res = await Promise.race([
      network,
      new Promise(resolve => { timer = setTimeout(() => resolve(null), 4000); })
    ]);
    if (res && res.status < 500) return res;
  } catch (_) {
  } finally {
    clearTimeout(timer);
  }
  const local = await matchOfflineMedia(request);
  if (local) {
    network.catch(() => {});
    return local;
  }
  return network;
}

self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  // Nunca interceptar /api/status para permitir verificación directa de sesión
  // ni los fragmentos de vista previa, que no deben ocupar sitio en la caché de la app
  if (url.pathname.startsWith('/api/status') || url.pathname.startsWith('/api/video/clip/')) {
    return;
  }

  if (url.pathname.startsWith('/descargas/')) {
    if (IS_NATIVE_MOBILE_APK) return;
    if (offlineModeLoaded && nativeOffline) return;
    // Sin copia guardada no hay nada que ofrecer: el navegador va directo a la red, como siempre
    if (offlineModeLoaded && !offlineMode && offlineMediaPaths && !offlineMediaPaths.has(url.pathname)) return;
    event.respondWith(serveMediaRequest(event.request));
    return;
  }

  if (url.pathname.startsWith('/stream/') || url.pathname.startsWith('/api/hls/') || url.pathname.startsWith('/hls/')) {
    event.respondWith((async () => {
      if (await getOfflineMode()) {
        return new Response('', { status: 504, statusText: 'Offline mode' });
      }
      return fetch(event.request);
    })());
    return;
  }

  if (url.pathname.startsWith('/caratula/')) {
    if (IS_NATIVE_MOBILE_APK) return;
    if (offlineModeLoaded && nativeOffline) return;
    event.respondWith((async () => {
      if (await getOfflineMode()) {
        if (nativeOffline) return fetch(event.request);
        return cacheOnly(event.request, OFFLINE_MEDIA_CACHE, THUMBS_CACHE);
      }
      const cache = await caches.open(THUMBS_CACHE);
      let cached = await cache.match(event.request);
      if (!cached) {
        const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE);
        cached = await mediaCache.match(event.request);
      }
      const netFetch = fetch(event.request).then(netRes => {
        if (netRes && netRes.ok) {
          cache.put(event.request, netRes.clone()).catch(() => {});
        }
        return netRes;
      }).catch(() => null);
      if (cached) {
        event.waitUntil(netFetch);
        return cached;
      }
      return (await netFetch) || new Response('', { status: 404 });
    })());
    return;
  }

  if (url.pathname.startsWith('/assets/webfonts/')) {
    event.respondWith(cacheFirst(event.request, APP_CACHE));
    return;
  }

  if (APP_SHELL.includes(url.pathname)) {
    if (url.pathname !== '/') {
      event.respondWith((async () => {
        const wanted = url.searchParams.get('v');
        if (wanted && wanted !== VERSION && !(await getOfflineMode())) {
          // La página ya es de otra versión: sus archivos se piden al servidor, no a la copia de la anterior
          const fresh = await fetch(event.request).catch(() => null);
          if (fresh && fresh.ok) return fresh;
        }
        const cache = await caches.open(APP_CACHE);
        const cached = await cache.match(url.pathname, { ignoreSearch: true })
          || await cache.match(event.request, { ignoreSearch: true });
        const netFetch = fetch(event.request).then(netRes => {
          if (netRes && netRes.ok) {
            cache.put(url.pathname, netRes.clone()).catch(() => {});
          }
          return netRes;
        }).catch(() => null);
        if (cached) {
          event.waitUntil(netFetch);
          return cached;
        }
        return (await netFetch) || new Response('', { status: 504, statusText: 'Offline' });
      })());
      return;
    }

    event.respondWith((async () => {
      const cache = await caches.open(APP_CACHE);
      const cached = await cache.match(url.pathname, { ignoreSearch: true })
        || await cache.match(event.request, { ignoreSearch: true });
      if ((await getOfflineMode()) && cached) return cached;

      const netFetchPromise = (async () => {
        const netRes = await fetch(event.request);
        if (netRes && netRes.ok) {
          cache.put(url.pathname, netRes.clone()).catch(() => {});
        }
        return netRes;
      })();

      if (cached) {
        try {
          const raceRes = await Promise.race([
            netFetchPromise,
            new Promise(resolve => setTimeout(() => resolve(null), 1800))
          ]);
          if (raceRes && raceRes.ok) return raceRes;
          return cached;
        } catch (_) {
          return cached;
        }
      }

      try {
        const netRes = await netFetchPromise;
        return netRes || new Response('', { status: 504, statusText: 'Offline' });
      } catch (_) {
        return new Response('', { status: 504, statusText: 'Offline' });
      }
    })());
    return;
  }
});

self.addEventListener('message', event => {
  const data = event.data || {};
  const port = event.ports && event.ports[0];

  if (data.type === 'SET_OFFLINE_MODE') {
    event.waitUntil((async () => {
      const nextNative = (typeof data.nativeOffline === 'boolean') ? data.nativeOffline : null;
      await persistOfflineMode(!!data.enabled, nextNative);
      if (port) port.postMessage({ ok: true, offlineMode, nativeOffline });
    })());
    return;
  }

  if (data.type === 'TRACK_CACHED') {
    // La página guardó la pista por su cuenta
    noteOfflineMediaUrls(data.urls, true);
    if (port) port.postMessage({ ok: true });
    return;
  }

  if (data.type === 'CACHE_TRACK') {
    event.waitUntil((async () => {
      try {
        if (await getOfflineMode()) {
          if (port) port.postMessage({ ok: false, error: 'offline-mode' });
          return;
        }
        const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE);
        const thumbsCache = await caches.open(THUMBS_CACHE);
        const urls = data.urls || [];
        if (!urls.length) {
          if (port) port.postMessage({ ok: false, error: 'no-urls' });
          return;
        }
        // URL principal (audio): obligatoria
        const audioRes = await fetch(urls[0], { cache: 'no-store' });
        if (!audioRes || !audioRes.ok) {
          if (port) port.postMessage({ ok: false, error: `HTTP ${audioRes ? audioRes.status : 0}` });
          return;
        }
        await mediaCache.put(urls[0], audioRes.clone());
        noteOfflineMediaUrls([urls[0]], true);

        // URLs secundarias (carátula): best-effort
        for (let i = 1; i < urls.length; i++) {
          try {
            const extraRes = await fetch(urls[i], { cache: 'no-store' });
            if (extraRes && extraRes.ok) {
              await mediaCache.put(urls[i], extraRes.clone());
              await thumbsCache.put(urls[i], extraRes.clone());
            }
          } catch (_) {}
        }
        if (port) port.postMessage({ ok: true });
      } catch (e) {
        if (port) port.postMessage({ ok: false, error: String(e) });
      }
    })());
  }

  if (data.type === 'REMOVE_TRACK') {
    event.waitUntil((async () => {
      try {
        const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE);
        const thumbsCache = await caches.open(THUMBS_CACHE);
        const urls = data.urls || [];
        noteOfflineMediaUrls(urls, false);
        for (const url of urls) {
          if (url) {
            await mediaCache.delete(url, { ignoreSearch: true });
            await thumbsCache.delete(url, { ignoreSearch: true });
          }
        }
        if (port) port.postMessage({ ok: true });
      } catch (e) {
        if (port) port.postMessage({ ok: false, error: String(e) });
      }
    })());
  }
});
