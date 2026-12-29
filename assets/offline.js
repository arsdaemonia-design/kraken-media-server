let offlineDb = null;
let offlinePaths = new Set();
let offlineCount = 0;
let offlineBatchCancel = false;
let offlineIndicatorPending = false;
let offlineStateReady = false;
let _offlineLoaderTimer = null;
let _offlineBatchRunning = false;
const _offlineActiveControllers = new Set();
let _offlineWakeLock = null;
const OFFLINE_DOWNLOAD_CONCURRENCY = 3;
const OFFLINE_AUDIO_TIMEOUT_MS = 45000;
const OFFLINE_COVER_TIMEOUT_MS = 12000;
window.CF_ACCESS_EXPIRED = false;

// ⭐ CLOUDflare ACCESS - Ya no se usa (autenticación local JWT)
async function checkCloudflareAccess() {
    return true;
}

function attachOfflineLifecycleGuards() {
    if (window._krakenOfflineLifecycleBound) return;
    window._krakenOfflineLifecycleBound = true;

    const recoverOnResume = () => {
        if (document.visibilityState === 'hidden') return;
        const loader = document.getElementById('loader');
        const rescanActive = (typeof rescanWatcher !== 'undefined' && rescanWatcher);
        if (loader && !rescanActive && (!loader.classList.contains('hidden') || loader.style.display !== 'none')) {
            hideOfflineLoader();
        }
        const batchModal = document.getElementById('offline-batch-modal');
        if (batchModal && !batchModal.classList.contains('hidden') && !_offlineBatchRunning) {
            closeOfflineBatchModal();
        }
        applyOfflineModeToSw();
        if (_offlineBatchRunning) {
            _acquireOfflineWakeLock();
        }
        if (typeof syncNativeBatchState === 'function') syncNativeBatchState();
    };

    document.addEventListener('visibilitychange', recoverOnResume);
    window.addEventListener('pageshow', recoverOnResume);
    window.addEventListener('focus', recoverOnResume);
}

async function initOfflineBootstrap() {
    attachOfflineLifecycleGuards();

    try {
        // ⭐ PRIMER PASO: Verificar acceso a Cloudflare
        const accessOk = await checkCloudflareAccess();

        // Siempre evaluamos y mostramos barra de sesión (incluso si Access expiró)
        checkSessionStatus();

        if (!accessOk) {
            return;
        }

        updateVersionLabel();
        warnUnsupportedBrowser();
        if (shouldShowOfflineLoader()) {
            showOfflineLoader('Liberando Kraken, nueva version');
        }
        initOfflineModeToggle();
        registerServiceWorker();
        applyOfflineModeToSw();
        await initOfflineDb().catch(() => {});
        await refreshOfflineList().catch(() => {});
        await updateOfflineButtonForCurrent().catch(() => {});
        hookOfflineRender();
        ensurePlaylistDownloadButtons();
        updatePlaylistDownloadButtons();
        attachOfflineAudioLoader();
        if (typeof syncNativeBatchState === 'function') syncNativeBatchState();
        // Si el usuario abrió la app ya sin internet o en modo offline manual, llevarlo directo a sus descargas
        if ((isOfflineModeEnabled() || !navigator.onLine) && typeof window.ver === 'function') {
            window.ver('offline');
        }
    } catch (e) {
        console.warn('[OFFLINE] Bootstrap error recuperado:', e);
    } finally {
        hideOfflineLoader();
    }
}
function initOfflineModeToggle() {
    updateOfflineModeUi();
}

function isOfflineModeEnabled() {
    try {
        return localStorage.getItem('kraken-offline-mode') === '1';
    } catch (_) {
        return false;
    }
}

function setOfflineMode(enabled) {
    const flag = !!enabled;
    try {
        localStorage.setItem('kraken-offline-mode', flag ? '1' : '0');
    } catch (_) {}
    updateOfflineModeUi();
    applyOfflineModeToSw();
    if (flag) {
        if (typeof window.ver === 'function') window.ver('offline');
        if (typeof showToast === 'function') showToast('Modo Offline activado — reproduciendo desde caché local', 'info');
    } else {
        if (typeof showToast === 'function') showToast('Modo Online activado', 'success');
    }
}
window.setOfflineMode = setOfflineMode;

function toggleOfflineMode(e) {
    if (e) {
        e.stopPropagation();
    }
    
    const checkbox = document.getElementById('offline-pill-checkbox');
    if (checkbox) {
        setOfflineMode(checkbox.checked);
    }
}

function updateOfflineModeUi() {
    const checkbox = document.getElementById('offline-pill-checkbox');
    const statusLabel = document.getElementById('offline-pill-status');
    const enabled = isOfflineModeEnabled();
    
    if (checkbox) {
        checkbox.checked = enabled;
    }
    
    if (statusLabel) {
        statusLabel.textContent = enabled ? 'Offline' : 'Online';
    }
}
window.updateOfflineModeUi = updateOfflineModeUi;
window.toggleOfflineMode = toggleOfflineMode;
window.isOfflineModeEnabled = isOfflineModeEnabled;

function applyOfflineModeToSw() {
    const enabled = isOfflineModeEnabled();
    const nativeOffline = _isNativeAndroidOffline();
    const br = _getNativeOfflineBridge();
    if (br && typeof br.setOfflineMode === 'function') {
        try { br.setOfflineMode(enabled); } catch (_) {}
    }
    sendSwMessage({ type: 'SET_OFFLINE_MODE', enabled, nativeOffline }).catch(() => {});
}

function shouldShowOfflineLoader() {
    try {
        const key = 'kraken-offline-version-seen';
        const current = typeof OFFLINE_VERSION !== 'undefined' ? String(OFFLINE_VERSION) : '0';
        const last = localStorage.getItem(key);
        if (last === current) return false;
        localStorage.setItem(key, current);
        return true;
    } catch (_) {
        return true;
    }
}

function showOfflineLoader(text) {
    if (_offlineLoaderTimer) {
        clearTimeout(_offlineLoaderTimer);
        _offlineLoaderTimer = null;
    }
    const loader = document.getElementById('loader');
    if (!loader) return;
    loader.style.display = '';
    loader.classList.remove('hidden');
    const label = document.getElementById('loader-text');
    if (label && text) label.textContent = text;
}

function hideOfflineLoader() {
    if (_offlineLoaderTimer) {
        clearTimeout(_offlineLoaderTimer);
        _offlineLoaderTimer = null;
    }
    const loader = document.getElementById('loader');
    if (!loader) return;
    loader.classList.add('hidden');
    loader.style.display = 'none';
}

function attachOfflineAudioLoader() {
    const mainAudio = document.getElementById('main-audio');
    const crossAudio = document.getElementById('crossfade-audio');
    if (!mainAudio) {
        setTimeout(attachOfflineAudioLoader, 300);
        return;
    }

    // Nunca bloquear toda la pantalla con #loader durante reproducción offline.
    const bindAudio = (el) => {
        if (!el || el.dataset.offlineAudioBound === '1') return;
        el.dataset.offlineAudioBound = '1';
        const hide = () => hideOfflineLoader();
        el.addEventListener('canplay', hide);
        el.addEventListener('playing', hide);
        el.addEventListener('error', () => {
            hideOfflineLoader();
            if (!navigator.onLine || isOfflineModeEnabled()) {
                const cur = getCurrentTrackSafe();
                if (cur && cur.path && !offlinePaths.has(cur.path) && typeof showToast === 'function') {
                    showToast('Esta canción no está descargada para modo offline', 'warning');
                }
            }
        });
    };

    bindAudio(mainAudio);
    bindAudio(crossAudio);
}

function updateVersionLabel() {
    const el = document.getElementById('offline-version');
    if (!el) return;
    const appV = typeof APP_VERSION !== 'undefined' ? APP_VERSION : '0.0';
    const offV = typeof OFFLINE_VERSION !== 'undefined' ? OFFLINE_VERSION : '0.0';
    el.textContent = `Kraken v${appV} · Offline v${offV}`;
}

function isSupportedOfflineBrowser() {
    const hasApis = ('caches' in window) && ('indexedDB' in window) && ('serviceWorker' in navigator);
    if (!hasApis) return false;
    const ua = navigator.userAgent || '';
    const isUnsupportedWebView = false;
    return !isUnsupportedWebView && (
        /Chrome\/|Chromium\/|Edg\/|OPR\/|Firefox\/|Safari\//.test(ua) || hasApis
    );
}

function warnUnsupportedBrowser() {
    if (sessionStorage.getItem('kraken-offline-browser-warning')) return;
    if (!isSupportedOfflineBrowser()) {
        showToast('Este navegador no soporta Cache Storage + Service Worker para modo offline', 'warning');
        sessionStorage.setItem('kraken-offline-browser-warning', '1');
    }
}

function getConnectionInfo() {
    const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (!conn) return null;
    return {
        type: (conn.type || '').toLowerCase(),
        effectiveType: (conn.effectiveType || '').toLowerCase(),
        saveData: !!conn.saveData
    };
}

function _getNativeOfflineBridge() {
    return window.KrakenMobile || window.KrakenTV || null;
}

function _isNativeAndroidOffline() {
    if (window.KrakenMobile && typeof window.KrakenMobile.saveOfflineUrl === 'function') return true;
    return Boolean(window.KRAKEN_MOBILE_APP && window.KrakenTV && typeof window.KrakenTV.saveOfflineUrl === 'function');
}

function getOfflineLimit() {
    if (_isNativeAndroidOffline()) return 1000;
    if (typeof OFFLINE_LIMIT === 'number' && OFFLINE_LIMIT > 0) return OFFLINE_LIMIT;
    return 500;
}

function renderOfflineQuota() {
    const badge = document.getElementById('offline-quota-badge');
    const bar = document.getElementById('offline-quota-bar');
    const saver = document.getElementById('offline-saver-status');
    if (!badge || !bar) return;
    const limit = getOfflineLimit();
    const percent = limit ? Math.min(100, Math.round((offlineCount / limit) * 100)) : 0;
    let color = 'rgb(52, 211, 153)';
    let colorBg = 'rgba(16, 185, 129, 0.25)';
    if (percent >= 90) {
        color = 'rgb(248, 113, 113)';
        colorBg = 'rgba(239, 68, 68, 0.2)';
    } else if (percent >= 70) {
        color = 'rgb(250, 204, 21)';
        colorBg = 'rgba(234, 179, 8, 0.2)';
    }
    badge.className = 'text-xs font-bold px-2 py-1 rounded-full border';
    badge.textContent = `${offlineCount} / ${limit}`;
    badge.style.color = color;
    badge.style.borderColor = color;
    badge.style.backgroundColor = colorBg;
    bar.className = 'h-full transition-all';
    bar.style.backgroundColor = color;
    bar.style.width = `${percent}%`;
    if (saver) {
        const info = getConnectionInfo();
        if (!info) {
            saver.textContent = 'Modo ahorro: estado desconocido';
            saver.style.color = 'rgba(52, 211, 153, 0.7)';
        } else if (info.saveData || ['slow-2g', '2g', '3g'].includes(info.effectiveType)) {
            saver.textContent = 'Modo ahorro activo: descargas bloqueadas en red lenta';
            saver.className = 'text-[10px] mt-2';
            saver.style.color = 'rgba(250, 204, 21, 0.85)';
        } else {
            saver.textContent = 'Modo ahorro: normal';
            saver.className = 'text-[10px] mt-2';
            saver.style.color = 'rgba(52, 211, 153, 0.7)';
        }
    }
}

function canDownloadOffline() {
    if (isOfflineModeEnabled()) return { ok: false, needsConfirm: false, reason: 'manual-offline' };
    const info = getConnectionInfo();
    if (!info) return { ok: true, needsConfirm: true, reason: 'unknown' };

    if (info.saveData) return { ok: false, needsConfirm: false, reason: 'save-data' };

    if (info.type) {
        if (info.type === 'wifi' || info.type === 'ethernet') {
            return { ok: true, needsConfirm: false, reason: 'wifi' };
        }
        if (info.type === 'cellular') {
            return { ok: true, needsConfirm: true, reason: 'cellular' };
        }
    }

    if (info.effectiveType) {
        if (['slow-2g', '2g', '3g'].includes(info.effectiveType)) {
            return { ok: true, needsConfirm: true, reason: 'slow' };
        }
        if (info.effectiveType === '4g') {
            return { ok: true, needsConfirm: true, reason: '4g' };
        }
    }

    return { ok: true, needsConfirm: true, reason: 'unknown' };
}

function registerServiceWorker() {
    if (!('serviceWorker' in navigator)) return;
    const version = (typeof OFFLINE_VERSION !== 'undefined' && OFFLINE_VERSION) ? OFFLINE_VERSION : 'v2';
    const nativeParam = _isNativeAndroidOffline() ? '&native=1' : '';
    navigator.serviceWorker.register(`/sw.js?v=${encodeURIComponent(version)}${nativeParam}`).catch(() => {});
}

function initOfflineDb() {
    return new Promise((resolve, reject) => {
        const req = indexedDB.open('kraken-offline', 2);
        req.onupgradeneeded = () => {
            const db = req.result;
            if (!db.objectStoreNames.contains('tracks')) {
                db.createObjectStore('tracks', { keyPath: 'path' });
            }
            if (!db.objectStoreNames.contains('playlists')) {
                db.createObjectStore('playlists', { keyPath: 'name' });
            }
        };
        req.onsuccess = () => {
            offlineDb = req.result;
            offlineDb.onclose = () => { offlineDb = null; };
            offlineDb.onversionchange = () => {
                try { offlineDb.close(); } catch (_) {}
                offlineDb = null;
            };
            resolve(offlineDb);
        };
        req.onerror = () => reject(req.error);
    });
}

async function ensureOfflineDb() {
    if (offlineDb) return offlineDb;
    return initOfflineDb();
}

async function runIdbTx(storeName, mode, callback, allowRetry = true) {
    const db = await ensureOfflineDb();
    try {
        return await new Promise((resolve, reject) => {
            let tx;
            try {
                tx = db.transaction(storeName, mode);
            } catch (err) {
                return reject(err);
            }
            const store = tx.objectStore(storeName);
            const request = callback(store);
            tx.oncomplete = () => resolve(request ? request.result : undefined);
            tx.onerror = () => reject(tx.error || new Error('IDB transaction error'));
            tx.onabort = () => reject(tx.error || new Error('IDB transaction aborted'));
        });
    } catch (err) {
        const name = (err && err.name) ? err.name : '';
        if (allowRetry && (name === 'InvalidStateError' || name === 'TransactionInactiveError' || name === 'NotFoundError' || /closing|closed|DB not ready/i.test(String(err)))) {
            offlineDb = null;
            return runIdbTx(storeName, mode, callback, false);
        }
        throw err;
    }
}

function withStore(mode, callback) {
    return runIdbTx('tracks', mode, callback);
}

function getOfflineTrack(path) {
    return withStore('readonly', store => store.get(path));
}

function getAllOfflineTracks() {
    return withStore('readonly', store => store.getAll());
}

async function getAllOfflinePlaylists() {
    const res = await runIdbTx('playlists', 'readonly', store => store.getAll());
    return res || [];
}

function saveOfflineTrack(track) {
    return withStore('readwrite', store => store.put(track));
}

/** Une con lo ya guardado: una descarga repetida y cancelada no debe recortar la playlist offline. */
async function saveOfflinePlaylistMerged(playlist) {
    let previous = [];
    try {
        const saved = (await getAllOfflinePlaylists()).find(p => p && p.name === playlist.name);
        previous = saved && Array.isArray(saved.tracks) ? saved.tracks : [];
    } catch (_) {}
    const fresh = new Set(playlist.tracks.map(t => t.path));
    const kept = previous.filter(t => t && t.path && !fresh.has(t.path) && offlinePaths.has(t.path));
    return saveOfflinePlaylist({ ...playlist, tracks: playlist.tracks.concat(kept) });
}

function saveOfflinePlaylist(playlist) {
    return runIdbTx('playlists', 'readwrite', store => store.put(playlist));
}

function removeOfflineTrack(path) {
    return withStore('readwrite', store => store.delete(path));
}

function getCurrentTrackSafe() {
    if (typeof playerQueue !== 'undefined' && playerQueue && playerQueue.length > 0 && typeof currentTrackIndex !== 'undefined') {
        return playerQueue[currentTrackIndex];
    }
    return null;
}

function buildFileUrls(file) {
    const safePath = file.path.split('/').map(p => encodeURIComponent(p)).join('/');
    return {
        audioUrl: new URL('/descargas/' + safePath, location.origin).toString(),
        coverUrl: new URL('/caratula/' + safePath, location.origin).toString()
    };
}

const OFFLINE_MEDIA_CACHE_NAME = 'kraken-offline-media-v1';
const OFFLINE_THUMBS_CACHE_NAME = 'kraken-thumbs-v2';
const _pendingNativeSaves = new Map();
let _nativeSaveSeq = 0;

window._resolveNativeOfflineSave = function (reqId, ok) {
    const entry = _pendingNativeSaves.get(reqId);
    if (!entry) return;
    _pendingNativeSaves.delete(reqId);
    if (entry.timer) clearTimeout(entry.timer);
    entry.resolve(Boolean(ok));
};

function _saveNativeOfflineAsync(nativeBridge, mediaUrl, coverUrl, expectedBytes = -1) {
    return new Promise((resolve) => {
        const reqId = 'ns_' + (++_nativeSaveSeq) + '_' + Date.now();
        const timer = setTimeout(() => {
            if (_pendingNativeSaves.has(reqId)) {
                _pendingNativeSaves.delete(reqId);
                resolve(false);
            }
        }, 75000);
        _pendingNativeSaves.set(reqId, { resolve, timer });
        try {
            const expNum = Number(expectedBytes);
            const safeExpected = (Number.isFinite(expNum) && expNum > 0) ? Math.round(expNum) : -1;
            if (typeof nativeBridge.saveOfflineUrlWithSizeAsync === 'function') {
                nativeBridge.saveOfflineUrlWithSizeAsync(reqId, String(mediaUrl || ''), String(coverUrl || ''), safeExpected);
            } else {
                nativeBridge.saveOfflineUrlAsync(reqId, String(mediaUrl || ''), String(coverUrl || ''));
            }
        } catch (_) {
            clearTimeout(timer);
            _pendingNativeSaves.delete(reqId);
            resolve(false);
        }
    });
}

async function sendSwMessage(message) {
    let worker = navigator.serviceWorker?.controller || null;
    if (!worker && navigator.serviceWorker) {
        try {
            const reg = await navigator.serviceWorker.ready;
            worker = navigator.serviceWorker.controller || reg?.active || null;
        } catch (_) {}
    }
    if (!worker) return null;
    return new Promise((resolve, reject) => {
        const channel = new MessageChannel();
        const timer = setTimeout(() => resolve(null), 15000);
        channel.port1.onmessage = event => { clearTimeout(timer); resolve(event.data); };
        channel.port1.onmessageerror = () => { clearTimeout(timer); reject(new Error('SW message error')); };
        worker.postMessage(message, [channel.port2]);
    });
}

function _getOfflineAuthHeaders() {
    if (window.krakenAuth && typeof window.krakenAuth.headers === 'function') {
        return window.krakenAuth.headers();
    }
    const tok = localStorage.getItem('kraken_auth_token');
    return tok ? { Authorization: 'Bearer ' + tok } : {};
}

async function fetchWithAbortTimeout(url, timeoutMs) {
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    if (ctrl) _offlineActiveControllers.add(ctrl);
    let timedOut = false;
    let timer = null;
    // El límite cuenta tiempo SIN recibir datos: cubre también el contenido, no solo las cabeceras,
    // y no corta una descarga lenta que sigue avanzando.
    const armTimer = () => {
        clearTimeout(timer);
        timer = setTimeout(() => {
            timedOut = true;
            if (ctrl) ctrl.abort();
        }, timeoutMs);
    };
    armTimer();
    try {
        const res = await fetch(url, {
            cache: 'no-store',
            headers: _getOfflineAuthHeaders(),
            signal: ctrl ? ctrl.signal : undefined
        });
        if (!res.ok || !res.body || typeof res.body.getReader !== 'function') return res;
        const reader = res.body.getReader();
        const chunks = [];
        for (;;) {
            armTimer();
            const { done, value } = await reader.read();
            if (done) break;
            chunks.push(value);
        }
        return new Response(new Blob(chunks), { status: res.status, statusText: res.statusText, headers: res.headers });
    } catch (e) {
        if (timedOut) {
            const err = new Error('timeout');
            err.isTimeout = true;
            throw err;
        }
        throw e;
    } finally {
        clearTimeout(timer);
        if (ctrl) _offlineActiveControllers.delete(ctrl);
    }
}

async function isAudioUrlCached(audioUrl) {
    if (!audioUrl) return false;
    if (_isNativeAndroidOffline()) {
        try {
            const nativeBridge = _getNativeOfflineBridge();
            return Boolean(nativeBridge && nativeBridge.isOfflineUrl(String(audioUrl)));
        } catch (_) {
            return false;
        }
    }
    if (typeof caches === 'undefined') return false;
    try {
        const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE_NAME);
        const match = await mediaCache.match(audioUrl, { ignoreSearch: true });
        return Boolean(match && match.ok);
    } catch (_) {
        return false;
    }
}

async function cacheTrackRobust(urls, expectedBytes = -1) {
    if (!urls || !urls.length) return { ok: false, error: 'no-urls' };

    // En APK Móvil Android guardamos directamente en almacenamiento nativo real (hasta 1000 en disco)
    if (_isNativeAndroidOffline()) {
        try {
            const nativeBridge = _getNativeOfflineBridge();
            const savedNative = (typeof nativeBridge.saveOfflineUrlWithSizeAsync === 'function' || typeof nativeBridge.saveOfflineUrlAsync === 'function')
                ? await _saveNativeOfflineAsync(nativeBridge, urls[0], urls[1], expectedBytes)
                : nativeBridge.saveOfflineUrl(String(urls[0] || ''), String(urls[1] || ''));
            if (savedNative) return { ok: true, nativeAndroid: true };
        } catch (e) {
            if (typeof window.krakenRecordError === 'function') {
                window.krakenRecordError('OFFLINE_DOWNLOAD', 'Excepción guardando pista nativa', { url: urls[0], error: String(e) });
            }
        }
        if (typeof window.krakenRecordError === 'function') {
            window.krakenRecordError('OFFLINE_DOWNLOAD', 'Fallo descarga nativa Offline', { url: urls[0], expectedBytes });
        }
        return { ok: false, error: 'native-download-failed' };
    }

    if (typeof caches !== 'undefined') {
        try {
            const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE_NAME);
            const existing = await mediaCache.match(urls[0], { ignoreSearch: true });
            if (existing && existing.ok) {
                if (urls[1]) {
                    mediaCache.match(urls[1], { ignoreSearch: true }).then(async cMatch => {
                        if (!cMatch && !offlineBatchCancel) {
                            try {
                                const cRes = await fetchWithAbortTimeout(urls[1], OFFLINE_COVER_TIMEOUT_MS);
                                if (cRes && cRes.ok) {
                                    await mediaCache.put(urls[1], cRes.clone());
                                    const thumbsCache = await caches.open(OFFLINE_THUMBS_CACHE_NAME);
                                    await thumbsCache.put(urls[1], cRes.clone());
                                }
                            } catch (_) {}
                        }
                    }).catch(() => {});
                }
                return { ok: true, cached: true };
            }

            let audioRes = null;
            let lastErr = null;
            for (let attempt = 0; attempt < 2; attempt++) {
                if (offlineBatchCancel) return { ok: false, cancelled: true, error: 'cancelled' };
                try {
                    audioRes = await fetchWithAbortTimeout(urls[0], OFFLINE_AUDIO_TIMEOUT_MS);
                    if (audioRes && audioRes.ok) break;
                    lastErr = `HTTP ${audioRes ? audioRes.status : 0}`;
                    if (audioRes && audioRes.status >= 400 && audioRes.status < 500) break;
                } catch (err) {
                    if (offlineBatchCancel) return { ok: false, cancelled: true, error: 'cancelled' };
                    lastErr = err && err.isTimeout ? 'timeout' : String(err);
                }
                if (attempt === 0 && navigator.onLine && !offlineBatchCancel) {
                    await new Promise(r => setTimeout(r, 800));
                }
            }

            if (!audioRes || !audioRes.ok) {
                return { ok: false, error: lastErr || 'fetch-failed' };
            }
            const ctype = (audioRes.headers.get('Content-Type') || '').toLowerCase().split(';', 1)[0].trim();
            if (!ctype.startsWith('audio/') && ctype !== 'application/octet-stream') {
                return { ok: false, error: 'invalid-content-type' };
            }
            const lenHeader = audioRes.headers.get('Content-Length');
            const expectedLen = lenHeader ? Number(lenHeader) : 0;
            if (lenHeader && (!Number.isSafeInteger(expectedLen) || expectedLen < 0)) {
                return { ok: false, error: 'invalid-content-length' };
            }
            const blob = await audioRes.blob();
            if (!blob || blob.size < 4096 || (expectedLen > 0 && blob.size !== expectedLen)) {
                return { ok: false, error: 'incomplete-media' };
            }
            const cleanHeaders = new Headers(audioRes.headers);
            cleanHeaders.set('Content-Length', String(blob.size));
            cleanHeaders.set('Accept-Ranges', 'bytes');
            await mediaCache.put(urls[0], new Response(blob, { status: 200, statusText: 'OK', headers: cleanHeaders }));
            // Avisar al service worker para que la use si se cae la red
            sendSwMessage({ type: 'TRACK_CACHED', urls: [urls[0]] }).catch(() => {});

            if (urls[1] && !offlineBatchCancel) {
                try {
                    const coverRes = await fetchWithAbortTimeout(urls[1], OFFLINE_COVER_TIMEOUT_MS);
                    if (coverRes && coverRes.ok) {
                        await mediaCache.put(urls[1], coverRes.clone());
                        const thumbsCache = await caches.open(OFFLINE_THUMBS_CACHE_NAME);
                        await thumbsCache.put(urls[1], coverRes.clone());
                    }
                } catch (_) {}
            }
            return { ok: true };
        } catch (e) {
            return { ok: false, error: String(e) };
        }
    }

    try {
        const swRes = await sendSwMessage({ type: 'CACHE_TRACK', urls });
        if (swRes && swRes.ok) return swRes;
        return { ok: false, error: swRes?.error || 'sw-cache-failed' };
    } catch (e) {
        return { ok: false, error: String(e) };
    }
}

async function removeTrackRobust(urls) {
    if (_isNativeAndroidOffline() && urls && urls[0]) {
        const nativeBridge = _getNativeOfflineBridge();
        if (nativeBridge && typeof nativeBridge.removeOfflineUrl === 'function') {
            try { nativeBridge.removeOfflineUrl(String(urls[0])); } catch (_) {}
        }
    }
    try {
        await sendSwMessage({ type: 'REMOVE_TRACK', urls });
    } catch (_) {}
    if (typeof caches !== 'undefined' && urls && urls.length) {
        try {
            const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE_NAME);
            const thumbsCache = await caches.open(OFFLINE_THUMBS_CACHE_NAME);
            for (const u of urls) {
                if (u) {
                    await mediaCache.delete(u, { ignoreSearch: true });
                    await thumbsCache.delete(u, { ignoreSearch: true });
                }
            }
        } catch (_) {}
    }
}

async function toggleOfflineSave() {
    const file = getCurrentTrackSafe();
    if (!file || !file.path) return;
    if (file.type && file.type !== 'audio') {
        showToast('Solo audio para offline', 'warning');
        return;
    }

    await syncOfflineState();
    const existing = await getOfflineTrack(file.path);
    if (existing) {
        await removeOfflineTrack(file.path);
        const urls = buildFileUrls(file);
        await removeTrackRobust([urls.audioUrl, urls.coverUrl]);
        offlinePaths.delete(file.path);
        offlineCount = Math.max(0, offlineCount - 1);
        updateOfflineButton(false);
        refreshOfflineList();
        scheduleOfflineIndicators();
        showToast('Quitado de Offline', 'info');
        return;
    }

    if (!navigator.onLine) {
        showToast('Sin conexion para guardar', 'warning');
        return;
    }

    if (offlineCount >= getOfflineLimit()) {
        showToast('Limite offline alcanzado', 'warning');
        return;
    }

    const wifiCheck = canDownloadOffline();
    if (!wifiCheck.ok) {
        showToast('Desactiva el Modo Offline antes de descargar', 'warning');
        return;
    }
    if (wifiCheck.needsConfirm) {
        const msg = (wifiCheck.reason === 'cellular' || wifiCheck.reason === 'slow')
            ? 'Estás en red móvil / lenta. ¿Descargar de todas formas para uso offline?'
            : 'Asegúrate de tener buena conexión antes de guardar offline.';
        if (!confirm(msg)) return;
    }

    try {
        if (navigator.storage?.persist) {
            await navigator.storage.persist();
        }
    } catch (_) {}

    const urls = buildFileUrls(file);
    const res = await cacheTrackRobust([urls.audioUrl, urls.coverUrl], Number(file.size_bytes || 0));
    if (!res || !res.ok) {
        showToast(`No se pudo cachear (${res?.error || 'error'})`, 'error');
        return;
    }

    await saveOfflineTrack({
        path: file.path,
        title: file.title || 'Sin titulo',
        artist: file.artist || '',
        album: file.album || '',
        duration: file.duration || '',
        type: file.type || 'audio'
    });
    offlinePaths.add(file.path);
    offlineCount += 1;
    updateOfflineButton(true);
    refreshOfflineList();
    scheduleOfflineIndicators();
    showToast('Guardado offline', 'success');
}

function updateOfflineButton(isSaved) {
    const ids = ['btn-offline-save', 'btn-offline-save-desktop'];
    ids.forEach(id => {
        const btn = document.getElementById(id);
        if (!btn) return;
        const isMenuItem = id === 'btn-offline-save' && btn.classList.contains('w-full');
        btn.classList.remove('text-emerald-400', 'text-zinc-400', 'text-zinc-600', 'text-zinc-200');
        btn.classList.add(isSaved ? 'text-emerald-400' : (isMenuItem ? 'text-zinc-200' : 'text-zinc-400'));
        btn.title = isSaved ? 'Quitar offline' : 'Guardar offline';
    });
    const lbl = document.getElementById('btn-offline-save-label');
    if (lbl) lbl.textContent = isSaved ? 'Guardado offline ✓' : 'Guardar offline';
}

async function updateOfflineButtonForCurrent() {
    const file = getCurrentTrackSafe();
    if (!file || !file.path) return;
    try {
        const existing = await getOfflineTrack(file.path);
        updateOfflineButton(!!existing);
    } catch (_) {}
}

async function refreshOfflineList() {
    const container = document.getElementById('offline-list');
    if (!container) return;
    const tracks = await syncOfflineState();
    if (!tracks || tracks.length === 0) {
        container.innerHTML = '<div class="text-xs text-emerald-500/70">No hay offline.</div>';
        refreshOfflinePlaylists();
        if (typeof window.renderOfflineDiagLogs === 'function') window.renderOfflineDiagLogs();
        return;
    }
    container.innerHTML = '';
    tracks.forEach(track => {
        const row = document.createElement('div');
        row.className = 'list-row';
        row.onclick = () => playOfflineTrack(track);
        const safeTitle = _offEscapeHtml(track.title || '');
        const safeArtist = _offEscapeHtml(track.artist || '');
        row.innerHTML = `
            <div class="min-w-0 flex-1">
                <div class="text-xs text-white font-bold truncate">${safeTitle}</div>
                <div class="text-[10px] text-emerald-500 truncate">${safeArtist}</div>
            </div>
            <button data-off-path="${_offEscapeHtml(track.path || '')}" class="text-red-400 text-[10px] font-bold px-2" onclick="event.stopPropagation(); removeOfflineByPath(this.dataset.offPath)">Quitar</button>
        `;
        container.appendChild(row);
    });
    refreshOfflinePlaylists();
    if (typeof window.renderOfflineDiagLogs === 'function') window.renderOfflineDiagLogs();
}

function _offEscapeHtml(str) {
    return String(str || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function removeOfflinePlaylistStore(name) {
    return runIdbTx('playlists', 'readwrite', store => store.delete(name));
}

async function deleteOfflinePlaylist(name) {
    if (!name) return;
    await removeOfflinePlaylistStore(name).catch(() => {});
    await refreshOfflinePlaylists();
    showToast('Playlist quitada de la lista offline', 'info');
}
window.deleteOfflinePlaylist = deleteOfflinePlaylist;

async function refreshOfflinePlaylists() {
    const container = document.getElementById('offline-playlists');
    const countEl = document.getElementById('offline-playlist-count');
    if (!container || !countEl) return;
    let lists = [];
    try {
        lists = await getAllOfflinePlaylists();
    } catch (_) {
        lists = [];
    }
    countEl.textContent = String(lists.length || 0);
    if (!lists || lists.length === 0) {
        container.innerHTML = '<div class="text-xs text-emerald-500/70">Sin playlists offline.</div>';
        return;
    }
    container.innerHTML = '';
    lists.forEach(pl => {
        const row = document.createElement('div');
        row.className = 'list-row flex flex-wrap items-center justify-between gap-2';
        row.onclick = () => playOfflinePlaylist(pl);
        const total = (pl.tracks && pl.tracks.length) ? pl.tracks.length : 0;
        const encodedName = encodeURIComponent(pl.name || '');
        row.innerHTML = `
            <div class="min-w-0 flex-1">
                <div class="text-xs text-white font-bold truncate">${_offEscapeHtml(pl.name)}</div>
                <div class="text-[10px] text-emerald-500 truncate">${total} canciones</div>
            </div>
            <div class="flex items-center gap-1.5 shrink-0">
                <button class="text-emerald-300 hover:text-emerald-200 text-[10px] font-bold px-2 py-1 rounded bg-emerald-950/60" onclick="event.stopPropagation(); playOfflinePlaylistByName(decodeURIComponent('${encodedName}'))">Reproducir</button>
                <button class="text-emerald-400 hover:text-emerald-300 text-[10px] font-bold px-2 py-1 rounded bg-emerald-950/40" onclick="event.stopPropagation(); enqueueOfflinePlaylist(decodeURIComponent('${encodedName}'))">Encolar</button>
                <button class="text-red-400 hover:text-red-300 text-[10px] font-bold px-2 py-1 rounded bg-red-950/40" onclick="event.stopPropagation(); deleteOfflinePlaylist(decodeURIComponent('${encodedName}'))">Quitar</button>
            </div>
        `;
        container.appendChild(row);
    });
}

async function updateServiceWorker() {
    if (!('serviceWorker' in navigator)) {
        showToast('SW no disponible', 'warning');
        return;
    }
    try {
        const regs = await navigator.serviceWorker.getRegistrations();
        await Promise.all(regs.map(r => r.update()));
        showToast('SW actualizado', 'success');
    } catch (e) {
        showToast('Error actualizando SW', 'error');
    }
}

async function clearOfflineCache() {
    if (_isNativeAndroidOffline()) {
        const nativeBridge = _getNativeOfflineBridge();
        if (nativeBridge && typeof nativeBridge.clearAllOffline === 'function') {
            try { nativeBridge.clearAllOffline(); } catch (_) {}
        }
    }
    try {
        const keys = await caches.keys();
        await Promise.all(keys.map(key => {
            if (key.startsWith('kraken-offline-') || key.startsWith('kraken-thumbs-')) {
                return caches.delete(key);
            }
            return Promise.resolve();
        }));
    } catch (_) {}

    try {
        await new Promise(resolve => {
            const req = indexedDB.deleteDatabase('kraken-offline');
            req.onsuccess = () => resolve();
            req.onerror = () => resolve();
            req.onblocked = () => resolve();
        });
    } catch (_) {}

    offlineDb = null;
    await initOfflineDb().catch(() => {});
    refreshOfflineList();
    updateOfflineButtonForCurrent();
    showToast('Offline limpiado', 'info');
}

async function removeOfflineByPath(path) {
    const track = await getOfflineTrack(path);
    if (!track) return;
    await removeOfflineTrack(path);
    const urls = buildFileUrls(track);
    await removeTrackRobust([urls.audioUrl, urls.coverUrl]);
    offlinePaths.delete(path);
    offlineCount = Math.max(0, offlineCount - 1);
    refreshOfflineList();
    updateOfflineButtonForCurrent();
    scheduleOfflineIndicators();
}

function playOfflineTrack(track) {
    if (!track || !track.path) return;
    window._consecutivePlayErrors = 0;
    const file = {
        path: track.path,
        title: track.title,
        artist: track.artist,
        album: track.album,
        type: 'audio'
    };
    if (typeof playerQueue !== 'undefined') {
        playerQueue = [file];
        currentTrackIndex = 0;
        playTrack(file);
    }
}

function normalizeOfflineTrack(track) {
    return {
        path: track.path,
        title: track.title || 'Sin titulo',
        artist: track.artist || '',
        album: track.album || '',
        type: 'audio'
    };
}

async function playOfflinePlaylist(playlist) {
    if (!playlist || !playlist.tracks || playlist.tracks.length === 0) return;
    window._consecutivePlayErrors = 0;
    const queue = playlist.tracks.map(t => normalizeOfflineTrack(t));
    if (typeof playerQueue !== 'undefined') {
        playerQueue = queue;
        currentTrackIndex = 0;
        playTrack(queue[0]);
    }
}

async function playOfflinePlaylistByName(name) {
    let lists = [];
    try {
        lists = await getAllOfflinePlaylists();
    } catch (_) {
        lists = [];
    }
    const playlist = lists.find(pl => pl.name === name);
    if (!playlist) return;
    playOfflinePlaylist(playlist);
}

async function enqueueOfflinePlaylist(name) {
    let lists = [];
    try {
        lists = await getAllOfflinePlaylists();
    } catch (_) {
        lists = [];
    }
    const playlist = lists.find(pl => pl.name === name);
    if (!playlist || !playlist.tracks || playlist.tracks.length === 0) return;
    const queue = playlist.tracks.map(t => normalizeOfflineTrack(t));
    if (typeof playerQueue !== 'undefined') {
        if (!playerQueue) playerQueue = [];
        playerQueue = playerQueue.concat(queue);
    }
    showToast(`Encoladas ${queue.length} canciones`, 'success');
}

const _origActualizar = window.actualizarInterfazPlayer;
window.actualizarInterfazPlayer = function(file) {
    if (typeof _origActualizar === 'function') {
        _origActualizar(file);
    }
    updateOfflineButtonForCurrent();
    scheduleOfflineIndicators();
};

const _origVer = window.ver;
window.ver = function(view) {
    if (view === 'offline') {
        document.querySelectorAll('[id^="view-"]').forEach(el => el.classList.add('hidden'));
        const target = document.getElementById('view-offline');
        if (target) target.classList.remove('hidden');
        const mobileHeader = document.getElementById('mobile-header');
        const desktopHeader = document.getElementById('desktop-header');
        if (mobileHeader) mobileHeader.style.display = 'none';
        if (desktopHeader) desktopHeader.style.display = 'none';
        document.querySelectorAll('.sidebar-link').forEach(el => el.classList.remove('active'));
        const nav = document.getElementById('nav-offline');
        if (nav) nav.classList.add('active');
        const sidebar = document.getElementById('sidebar-filters');
        if (sidebar) sidebar.classList.add('hidden');
        if (typeof closeSidebar === 'function') closeSidebar();
        refreshOfflineList();
        updatePlaylistDownloadButtons();
        return;
    }
    if (typeof _origVer === 'function') _origVer(view);
    updatePlaylistDownloadButtons();
};

function hookOfflineRender() {
    if (typeof window.renderLib === 'function' && !window.__offlineRenderHooked) {
        const orig = window.renderLib;
        window.renderLib = function() {
            const res = orig.apply(this, arguments);
            ensureOfflineState().then(() => scheduleOfflineIndicators());
            ensurePlaylistDownloadButtons();
            updatePlaylistDownloadButtons();
            return res;
        };
        window.__offlineRenderHooked = true;
    }
}

async function syncOfflineState() {
    const tracks = await getAllOfflineTracks();
    offlinePaths = new Set((tracks || []).map(t => t.path));
    offlineCount = tracks ? tracks.length : 0;
    offlineStateReady = true;
    renderOfflineQuota();
    scheduleOfflineIndicators();
    return tracks || [];
}

async function ensureOfflineState() {
    if (offlineStateReady) return;
    await syncOfflineState().catch(() => {});
}

function scheduleOfflineIndicators() {
    if (offlineIndicatorPending) return;
    offlineIndicatorPending = true;
    requestAnimationFrame(() => {
        offlineIndicatorPending = false;
        updateOfflineIndicators();
        window.krkSyncPlaylistDownload?.();
    });
}

function updateOfflineIndicators() {
    const listRows = Array.from(document.querySelectorAll('div.list-row[data-path]'));
    if (!offlinePaths || offlinePaths.size === 0) {
        if (!offlineStateReady) return;
        document.querySelectorAll('[data-offline-indicator="1"]').forEach(el => el.remove());
        return;
    }
    listRows.forEach(row => {
        const path = normalizeDatasetPath(row.dataset.path);
        const existing = row.querySelector('[data-offline-indicator="1"]');
        if (offlinePaths.has(path)) {
            if (!existing) {
                const title = row.querySelector('.text-white') || row.querySelector('h3');
                if (title) {
                    const badge = document.createElement('span');
                    badge.setAttribute('data-offline-indicator', '1');
                    badge.className = 'inline-flex items-center justify-center mr-2 w-4 h-4 rounded-full bg-emerald-600 text-white text-[8px] shadow';
                    badge.innerHTML = '<i class="fa-solid fa-arrow-down"></i>';
                    title.insertBefore(badge, title.firstChild);
                }
            }
        } else if (existing) {
            existing.remove();
        }
    });

    const cards = Array.from(document.querySelectorAll('div.group[data-path]')).filter(el => !el.classList.contains('list-row'));
    cards.forEach(card => {
        const path = normalizeDatasetPath(card.dataset.path);
        const existing = card.querySelector('[data-offline-indicator="1"]');
        if (offlinePaths.has(path)) {
            if (!existing) {
                const title = card.querySelector('h3');
                if (title) {
                    const badge = document.createElement('span');
                    badge.setAttribute('data-offline-indicator', '1');
                    badge.className = 'inline-flex items-center justify-center mr-2 w-4 h-4 rounded-full bg-emerald-600 text-white text-[8px] shadow';
                    badge.innerHTML = '<i class="fa-solid fa-arrow-down"></i>';
                    title.insertBefore(badge, title.firstChild);
                }
            }
        } else if (existing) {
            existing.remove();
        }
    });
}

function normalizeDatasetPath(value) {
    if (!value) return '';
    if (value.indexOf('&') === -1) return value;
    const txt = document.createElement('textarea');
    txt.innerHTML = value;
    return txt.value;
}

function ensurePlaylistDownloadButtons() {
    const desktopAnchor = document.getElementById('btn-select-mode');
    if (desktopAnchor && !document.getElementById('btn-offline-playlist-desktop')) {
        const btn = document.createElement('button');
        btn.id = 'btn-offline-playlist-desktop';
        btn.className = 'filter-chip shrink-0 hidden';
        btn.onclick = downloadCurrentPlaylistOffline;
        btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-down mr-1"></i> Offline Playlist';
        desktopAnchor.parentElement.insertBefore(btn, desktopAnchor);
    }

    const mobileSelectBtn = document.getElementById('btn-select-mode-mobile');
    if (mobileSelectBtn && !document.getElementById('btn-offline-playlist-mobile')) {
        const btn = document.createElement('button');
        btn.id = 'btn-offline-playlist-mobile';
        btn.className = 'h-9 px-2.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 text-[11px] font-bold flex items-center gap-1 shrink-0 hidden';
        btn.onclick = downloadCurrentPlaylistOffline;
        btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-down text-xs"></i><span>Offline</span>';
        mobileSelectBtn.parentElement.insertBefore(btn, mobileSelectBtn);
    }
}

function updatePlaylistDownloadButtons() {
    const hasPlaylist = !!getCurrentPlaylistName();
    const desktopBtn = document.getElementById('btn-offline-playlist-desktop');
    const mobileBtn = document.getElementById('btn-offline-playlist-mobile');
    if (desktopBtn) desktopBtn.classList.toggle('hidden', !hasPlaylist);
    if (mobileBtn) mobileBtn.classList.toggle('hidden', !hasPlaylist);
}

function getCurrentPlaylistName() {
    if (typeof currentLibrary !== 'undefined' && currentLibrary === 'favorites:audio') {
        return '__FAVORITES__';
    }
    if (typeof currentLibrary !== 'undefined' && currentLibrary && currentLibrary.startsWith('playlist:')) {
        return currentLibrary.slice('playlist:'.length);
    }
    if (typeof filters !== 'undefined' && filters.playlist && filters.playlist !== 'all' && filters.playlist !== 'default') {
        return filters.playlist;
    }
    return null;
}

async function downloadCurrentPlaylistOffline() {
    const name = getCurrentPlaylistName();
    if (!name || typeof libData === 'undefined') {
        showToast('Selecciona una playlist primero', 'warning');
        return;
    }

    let label = name;
    let tracks = [];
    if (name === '__FAVORITES__') {
        label = 'Mis Favoritos';
        tracks = (libData.files || []).filter(f => f && f.type === 'audio' && Number(f.rating) === 1);
    } else {
        if (!libData.playlists) {
            showToast('Selecciona una playlist primero', 'warning');
            return;
        }
        const paths = libData.playlists[name] || [];
        if (paths.length === 0) {
            showToast('Playlist vacia', 'info');
            return;
        }
        const fileMap = new Map((libData.files || []).map(f => [f.path, f]));
        tracks = paths.map(p => fileMap.get(p)).filter(f => f && f.type !== 'video');
    }

    if (tracks.length === 0) {
        showToast('No hay audio para descargar', 'info');
        return;
    }
    if (!navigator.onLine) {
        showToast('Sin conexion para guardar', 'warning');
        return;
    }
    await syncOfflineState();
    if (offlineCount >= getOfflineLimit()) {
        showToast('Limite offline alcanzado', 'warning');
        return;
    }

    const wifiCheck = canDownloadOffline();
    if (!wifiCheck.ok) {
        showToast('Desactiva el Modo Offline antes de descargar', 'warning');
        return;
    }
    if (wifiCheck.needsConfirm) {
        const msg = (wifiCheck.reason === 'cellular' || wifiCheck.reason === 'slow')
            ? 'Estás en red móvil / lenta. ¿Descargar esta playlist de todas formas para uso offline?'
            : 'Asegúrate de tener buena conexión antes de descargar esta playlist offline.';
        if (!confirm(msg)) return;
    }

    try {
        if (navigator.storage?.persist) {
            await navigator.storage.persist();
        }
    } catch (_) {}

    await batchDownloadTracks(tracks, label);
}

async function _acquireOfflineWakeLock() {
    try {
        if (navigator.wakeLock && typeof navigator.wakeLock.request === 'function' && !_offlineWakeLock) {
            _offlineWakeLock = await navigator.wakeLock.request('screen');
            _offlineWakeLock.addEventListener('release', () => { _offlineWakeLock = null; });
        }
    } catch (_) {}
}

function _releaseOfflineWakeLock() {
    try {
        if (_offlineWakeLock) {
            _offlineWakeLock.release().catch(() => {});
            _offlineWakeLock = null;
        }
    } catch (_) {}
}

function openOfflineBatchModal(label, total) {
    window._jsBatch = { id: '__js__', label: String(label || 'Playlist'), total: Number(total || 0), done: 0, failed: 0, current: '' };
    renderBgDownloadStrip();
    const modal = document.getElementById('offline-batch-modal');
    const title = document.getElementById('offline-batch-title');
    const statusEl = document.getElementById('offline-batch-status');
    const count = document.getElementById('offline-batch-count');
    const totalEl = document.getElementById('offline-batch-total');
    if (!modal || !title || !count || !totalEl) return;
    title.textContent = `Descargando ${label}`;
    if (statusEl) statusEl.textContent = `Iniciando descarga (${Math.min(OFFLINE_DOWNLOAD_CONCURRENCY, total || 1)} en paralelo)...`;
    count.textContent = '0';
    totalEl.textContent = String(total || 0);
    updateOfflineBatchQuota();
    updateOfflineBatchBar(0);
}

function updateOfflineBatchStatus(text) {
    if (window._jsBatch && text) {
        window._jsBatch.current = String(text).replace(/^Descargando:\s*/i, '');
        renderBgDownloadStrip();
    }
    const statusEl = document.getElementById('offline-batch-status');
    if (statusEl && text) statusEl.textContent = text;
}

function closeOfflineBatchModal() {
    window._jsBatch = null;
    renderBgDownloadStrip();
    const modal = document.getElementById('offline-batch-modal');
    if (modal) modal.classList.add('hidden');
}

function updateOfflineBatchBar(percent) {
    const bar = document.getElementById('offline-batch-bar');
    if (!bar) return;
    bar.style.width = `${Math.min(100, Math.max(0, percent))}%`;
}

function updateOfflineBatchCount(value) {
    if (window._jsBatch) {
        window._jsBatch.done = Number(value) || 0;
        renderBgDownloadStrip();
    }
    const count = document.getElementById('offline-batch-count');
    if (count) count.textContent = String(value);
    updateOfflineBatchQuota();
}

function updateOfflineBatchQuota() {
    const quota = document.getElementById('offline-batch-quota');
    if (!quota) return;
    quota.textContent = `${offlineCount} / ${getOfflineLimit()}`;
}

function cancelOfflineBatch() {
    offlineBatchCancel = true;
    for (const ctrl of Array.from(_offlineActiveControllers)) {
        try { ctrl.abort(); } catch (_) {}
    }
    _offlineActiveControllers.clear();
    _releaseOfflineWakeLock();
    closeOfflineBatchModal();
}

async function batchDownloadTracks(tracks, label) {
    if (_offlineBatchRunning) {
        if (typeof showToast === 'function') showToast('Ya hay una descarga offline en curso', 'warning');
        return;
    }

    const seen = new Set();
    const uniqueTracks = [];
    for (const track of (tracks || [])) {
        if (!track || !track.path || seen.has(track.path)) continue;
        seen.add(track.path);
        uniqueTracks.push(track);
    }
    if (uniqueTracks.length === 0) {
        if (typeof showToast === 'function') showToast('No hay canciones válidas para descargar', 'info');
        return;
    }

    const nativeBr0 = _getNativeOfflineBridge();
    if (_isNativeAndroidOffline() && nativeBr0 && typeof nativeBr0.startOfflineBatch === 'function') {
        let budget = Math.max(0, getOfflineLimit() - offlineCount);
        const queue = [];
        let skippedQuota = 0;
        for (const t of uniqueTracks) {
            if (offlinePaths.has(t.path)) {
                queue.push(t);
            } else if (budget > 0) {
                queue.push(t);
                budget -= 1;
            } else {
                skippedQuota += 1;
            }
        }
        if (queue.length === 0) {
            if (typeof showToast === 'function') showToast('Límite offline alcanzado', 'warning');
            return;
        }
        const payload = queue.map(t => {
            const u = buildFileUrls(t);
            return {
                path: t.path,
                media_url: u.audioUrl,
                cover_url: u.coverUrl,
                size: Number(t.size_bytes || 0),
                title: t.title || 'Sin titulo',
                artist: t.artist || '',
                album: t.album || '',
                duration: t.duration || ''
            };
        });
        const batchId = 'b_' + Date.now() + '_' + Math.random().toString(36).slice(2, 7);
        let started = false;
        try {
            started = Boolean(nativeBr0.startOfflineBatch(batchId, String(label || 'Playlist'), JSON.stringify(payload)));
        } catch (e) {
            window.krakenRecordError('OFFLINE_DOWNLOAD', 'No se pudo iniciar lote nativo', { error: String(e) });
        }
        if (started) {
            if (typeof showToast === 'function') {
                showToast(`Descargando en segundo plano: ${label} (${queue.length})` + (skippedQuota ? ` · ${skippedQuota} fuera de cupo` : ''), 'success');
            }
            window._dlNativeState = window._dlNativeState || { batches: [] };
            window._dlNativeState.batches = (window._dlNativeState.batches || []).filter(b => b.id !== batchId);
            window._dlNativeState.batches.push({ id: batchId, label: String(label || 'Playlist'), total: queue.length, done: 0, failed: 0, current: '', finished: false, cancelled: false });
            renderBgDownloadStrip();
            return;
        }
    }

    _offlineBatchRunning = true;
    offlineBatchCancel = false;
    openOfflineBatchModal(label, uniqueTracks.length);
    await _acquireOfflineWakeLock();

    let done = 0;
    let failedCount = 0;
    let quotaReached = false;
    let wentOffline = false;
    let savedSinceCheckpoint = 0;
    let cursor = 0;
    let reservedCount = offlineCount;
    const total = uniqueTracks.length;
    const playlistTracksByIndex = new Array(total).fill(null);

    const persistPlaylistCheckpoint = async () => {
        const ready = playlistTracksByIndex.filter(Boolean);
        if (ready.length === 0) return;
        try {
            await saveOfflinePlaylistMerged({
                name: label,
                tracks: ready.map(t => ({
                    path: t.path,
                    title: t.title || 'Sin titulo',
                    artist: t.artist || '',
                    album: t.album || '',
                    duration: t.duration || '',
                    type: t.type || 'audio'
                })),
                updatedAt: Date.now()
            });
        } catch (_) {}
    };

    const worker = async () => {
        while (!offlineBatchCancel) {
            const idx = cursor++;
            if (idx >= total) break;
            const track = uniqueTracks[idx];
            const urls = buildFileUrls(track);
            const wasInDb = offlinePaths.has(track.path);

            if (wasInDb && await isAudioUrlCached(urls.audioUrl)) {
                playlistTracksByIndex[idx] = track;
                done += 1;
                updateOfflineBatchCount(done);
                updateOfflineBatchBar((done / total) * 100);
                continue;
            }

            if (!wasInDb && reservedCount >= getOfflineLimit()) {
                quotaReached = true;
                break;
            }
            if (!navigator.onLine) {
                wentOffline = true;
                break;
            }

            if (!wasInDb) reservedCount += 1;
            updateOfflineBatchStatus(`Descargando: ${track.title || 'Canción'}`);

            const res = await cacheTrackRobust([urls.audioUrl, urls.coverUrl], Number(track.size_bytes || 0));
            if (offlineBatchCancel) {
                if (!wasInDb) reservedCount = Math.max(offlineCount, reservedCount - 1);
                break;
            }

            if (res && res.ok) {
                try {
                    await saveOfflineTrack({
                        path: track.path,
                        title: track.title || 'Sin titulo',
                        artist: track.artist || '',
                        album: track.album || '',
                        duration: track.duration || '',
                        type: track.type || 'audio'
                    });
                } catch (_) {}
                if (!offlinePaths.has(track.path)) {
                    offlinePaths.add(track.path);
                    offlineCount += 1;
                }
                playlistTracksByIndex[idx] = track;
                savedSinceCheckpoint += 1;
                if (savedSinceCheckpoint >= 3) {
                    savedSinceCheckpoint = 0;
                    await persistPlaylistCheckpoint();
                }
            } else {
                if (!wasInDb) reservedCount = Math.max(offlineCount, reservedCount - 1);
                failedCount += 1;
            }

            done += 1;
            updateOfflineBatchCount(done);
            updateOfflineBatchBar((done / total) * 100);
            if (_isNativeAndroidOffline()) {
                await new Promise(r => setTimeout(r, 20));
            }
        }
    };

    try {
        const nativeBr = _getNativeOfflineBridge();
        const hasAsyncNative = _isNativeAndroidOffline() && nativeBr && (typeof nativeBr.saveOfflineUrlWithSizeAsync === 'function' || typeof nativeBr.saveOfflineUrlAsync === 'function');
        const maxConcurrency = _isNativeAndroidOffline() ? (hasAsyncNative ? 2 : 1) : OFFLINE_DOWNLOAD_CONCURRENCY;
        const workerCount = Math.min(maxConcurrency, total);
        await Promise.all(Array.from({ length: workerCount }, () => worker()));
        await persistPlaylistCheckpoint();
    } catch (e) {
        console.warn('[OFFLINE] Batch download interrupted:', e);
        await persistPlaylistCheckpoint().catch(() => {});
    } finally {
        _releaseOfflineWakeLock();
        _offlineBatchRunning = false;
        closeOfflineBatchModal();
        refreshOfflineList().catch(() => {});
        scheduleOfflineIndicators();
    }

    const savedTotal = playlistTracksByIndex.filter(Boolean).length;
    if (offlineBatchCancel) {
        showToast(savedTotal > 0 ? `Descarga cancelada (${savedTotal} guardadas)` : 'Descarga cancelada', 'info');
    } else if (quotaReached) {
        showToast(`Límite offline alcanzado (${savedTotal}/${total} guardadas)`, 'warning');
    } else if (wentOffline) {
        showToast(savedTotal > 0 ? `Sin conexión — progreso guardado (${savedTotal}/${total})` : 'Sin conexion para guardar', 'warning');
    } else if (savedTotal === 0) {
        showToast('No se pudo descargar ninguna canción. Verifica tu conexión o recarga la página.', 'error');
    } else if (failedCount > 0 || savedTotal < total) {
        showToast(`Playlist guardada: ${savedTotal}/${total} canciones`, 'warning');
    } else {
        showToast(`Playlist offline lista (${savedTotal} canciones)`, 'success');
    }
}

window.updatePlaylistDownloadButtons = updatePlaylistDownloadButtons;
window.getCurrentPlaylistName = getCurrentPlaylistName;
window.downloadCurrentPlaylistOffline = downloadCurrentPlaylistOffline;

/* ==========================================
   INDICADOR DE DESCARGAS EN SEGUNDO PLANO (estilo Spotify)
   ========================================== */
function _ensureBgStrip() {
    let el = document.getElementById('dl-bg-strip');
    if (el) return el;
    if (!document.body) return null;
    el = document.createElement('div');
    el.id = 'dl-bg-strip';
    el.style.cssText = 'position:fixed;top:40px;left:0;right:0;z-index:490;display:none;pointer-events:none;';
    el.innerHTML = ''
        + '<div style="height:3px;background:rgba(16,185,129,.15);"><div id="dl-bg-bar" style="height:100%;width:0%;background:linear-gradient(90deg,#059669,#34d399);transition:width .4s;"></div></div>'
        + '<div style="display:flex;justify-content:flex-end;padding:4px 8px 0 8px;">'
        + '<button id="dl-bg-chip" type="button" onclick="toggleBgDownloadPanel()" style="pointer-events:auto;display:flex;align-items:center;gap:6px;max-width:75vw;background:rgba(10,10,10,.92);border:1px solid rgba(16,185,129,.45);color:#6ee7b7;border-radius:999px;padding:3px 10px;font-size:11px;font-weight:700;box-shadow:0 4px 14px rgba(0,0,0,.5);"></button>'
        + '</div>'
        + '<div id="dl-bg-panel" style="display:none;pointer-events:auto;position:absolute;right:8px;top:36px;width:min(92vw,320px);max-height:60vh;overflow:auto;background:#0a0a0a;border:1px solid rgba(16,185,129,.35);border-radius:14px;padding:10px;box-shadow:0 12px 30px rgba(0,0,0,.6);"></div>';
    document.body.appendChild(el);
    return el;
}

function _collectBgItems() {
    const items = [];
    const ns = window._dlNativeState;
    if (ns && Array.isArray(ns.batches)) {
        ns.batches.forEach(b => {
            if (b && !b.finished && !b.cancelled) {
                items.push({ id: b.id, label: b.label, done: Number(b.done || 0), total: Number(b.total || 0), failed: Number(b.failed || 0), current: b.current || '' });
            }
        });
    }
    if (window._jsBatch) {
        const j = window._jsBatch;
        items.push({ id: '__js__', label: j.label, done: Number(j.done || 0), total: Number(j.total || 0), failed: Number(j.failed || 0), current: j.current || '' });
    }
    return items;
}

function renderBgDownloadStrip() {
    const items = _collectBgItems();
    window.krkSyncPlaylistDownload?.();
    const el = items.length ? _ensureBgStrip() : document.getElementById('dl-bg-strip');
    if (!el) return;
    if (!items.length) {
        el.style.display = 'none';
        const p = document.getElementById('dl-bg-panel');
        if (p) p.style.display = 'none';
        return;
    }
    el.style.display = 'block';
    const totalSum = items.reduce((a, b) => a + b.total, 0);
    const doneSum = items.reduce((a, b) => a + b.done, 0);
    const pct = totalSum > 0 ? Math.min(100, Math.round((doneSum / totalSum) * 100)) : 0;
    const bar = document.getElementById('dl-bg-bar');
    if (bar) bar.style.width = pct + '%';
    const first = items[0];
    const extra = items.length > 1 ? ` +${items.length - 1}` : '';
    const chip = document.getElementById('dl-bg-chip');
    if (chip) {
        chip.innerHTML = '<i class="fa-solid fa-arrow-down" style="font-size:10px"></i>'
            + '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:45vw">' + _offEscapeHtml(first.label) + '</span>'
            + '<span style="color:#a7f3d0">' + first.done + '/' + first.total + extra + '</span>';
    }
    const panel = document.getElementById('dl-bg-panel');
    if (panel && panel.style.display !== 'none') {
        panel.innerHTML = items.map(it => {
            const p = it.total > 0 ? Math.round((it.done / it.total) * 100) : 0;
            return '<div style="margin-bottom:10px">'
                + '<div style="display:flex;justify-content:space-between;gap:8px;align-items:center">'
                + '<div style="min-width:0"><div style="color:#fff;font-size:12px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + _offEscapeHtml(it.label) + '</div>'
                + '<div style="color:#6ee7b7;font-size:10px">' + it.done + '/' + it.total + (it.failed ? ' · ' + it.failed + ' fallaron' : '') + '</div></div>'
                + '<button type="button" data-id="' + _offEscapeHtml(it.id) + '" onclick="cancelBgDownload(this.dataset.id)" style="color:#fca5a5;font-size:10px;font-weight:700;border:1px solid rgba(239,68,68,.4);border-radius:8px;padding:2px 8px;background:rgba(127,29,29,.3)">Cancelar</button></div>'
                + '<div style="height:4px;background:rgba(255,255,255,.08);border-radius:4px;margin-top:5px;overflow:hidden"><div style="height:100%;width:' + p + '%;background:#10b981"></div></div>'
                + (it.current ? '<div style="color:#a1a1aa;font-size:10px;margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + _offEscapeHtml(it.current) + '</div>' : '')
                + '</div>';
        }).join('') + '<div style="text-align:right"><button type="button" onclick="if(typeof ver===\'function\') ver(\'offline\'); toggleBgDownloadPanel();" style="color:#6ee7b7;font-size:10px;font-weight:700">Ver Offline Files →</button></div>';
    }
}

function toggleBgDownloadPanel() {
    const panel = document.getElementById('dl-bg-panel');
    if (!panel) return;
    panel.style.display = (panel.style.display === 'none' || !panel.style.display) ? 'block' : 'none';
    renderBgDownloadStrip();
}

function cancelBgDownload(id) {
    if (id === '__js__') {
        cancelOfflineBatch();
        return;
    }
    const br = _getNativeOfflineBridge();
    if (br && typeof br.cancelOfflineBatch === 'function') {
        try { br.cancelOfflineBatch(String(id || '*')); } catch (_) {}
    }
}
window.toggleBgDownloadPanel = toggleBgDownloadPanel;
window.cancelBgDownload = cancelBgDownload;
window.renderBgDownloadStrip = renderBgDownloadStrip;

async function reconcileNativeBatches(state) {
    const br = _getNativeOfflineBridge();
    if (!_isNativeAndroidOffline() || !br || typeof br.getOfflineBatchState !== 'function') return;
    if (window._krkReconciling) return;
    window._krkReconciling = true;
    try {
        let st = state;
        if (!st || !(st.batches || []).some(b => b.finished && Array.isArray(b.finished_tracks))) {
            st = JSON.parse(br.getOfflineBatchState() || '{}');
        }
        let touched = false;
        for (const b of (st.batches || [])) {
            if (!b || !b.finished) continue;
            const tracks = Array.isArray(b.finished_tracks) ? b.finished_tracks : [];
            for (const t of tracks) {
                try {
                    await saveOfflineTrack({
                        path: t.path,
                        title: t.title || 'Sin titulo',
                        artist: t.artist || '',
                        album: t.album || '',
                        duration: t.duration || '',
                        type: 'audio'
                    });
                } catch (_) {}
            }
            if (tracks.length > 0) {
                try {
                    await saveOfflinePlaylistMerged({
                        name: b.label,
                        tracks: tracks.map(t => ({
                            path: t.path,
                            title: t.title || 'Sin titulo',
                            artist: t.artist || '',
                            album: t.album || '',
                            duration: t.duration || '',
                            type: 'audio'
                        })),
                        updatedAt: Date.now()
                    });
                } catch (_) {}
            }
            try { br.ackOfflineBatch(String(b.id)); } catch (_) {}
            touched = true;
            const ok = tracks.length;
            const total = Number(b.total || ok);
            if (Number(b.failed || 0) > 0 && typeof window.krakenRecordError === 'function') {
                window.krakenRecordError('OFFLINE_DOWNLOAD', `Lote "${b.label}": ${b.failed} pistas fallaron`, { failed_paths: (b.failed_paths || []).slice(0, 30) });
            }
            if (typeof showToast === 'function') {
                if (b.cancelled) showToast(`Descarga cancelada (${ok} guardadas)`, 'info');
                else if (ok === total) showToast(`Playlist offline lista: ${b.label} (${ok})`, 'success');
                else showToast(`Playlist guardada: ${b.label} ${ok}/${total}`, 'warning');
            }
        }
        if (window._dlNativeState && Array.isArray(window._dlNativeState.batches)) {
            window._dlNativeState.batches = window._dlNativeState.batches.filter(b => !b.finished);
        }
        if (touched) {
            await syncOfflineState().catch(() => {});
            refreshOfflineList().catch(() => {});
            scheduleOfflineIndicators();
            renderBgDownloadStrip();
        }
    } catch (e) {
        console.warn('[OFFLINE] reconcileNativeBatches:', e);
    } finally {
        window._krkReconciling = false;
    }
}

function syncNativeBatchState() {
    const br = _getNativeOfflineBridge();
    if (!_isNativeAndroidOffline() || !br || typeof br.getOfflineBatchState !== 'function') return;
    try {
        const st = JSON.parse(br.getOfflineBatchState() || '{}');
        window._dlNativeState = st;
        renderBgDownloadStrip();
        if ((st.batches || []).some(b => b.finished)) reconcileNativeBatches(st);
    } catch (_) {}
}

window._onNativeBatchProgress = function (state) {
    window._dlNativeState = state || { batches: [] };
    renderBgDownloadStrip();
    if (((state && state.batches) || []).some(b => b.finished)) {
        reconcileNativeBatches();
    }
};
window.syncNativeBatchState = syncNativeBatchState;

/* ==========================================
   DIAGNÓSTICO DE ERRORES Y VERIFICADOR OFFLINE
   ========================================== */
const KRAKEN_ERR_LOG_KEY = 'kraken_error_log_v1';
const KRAKEN_ERR_UNSENT_KEY = 'kraken_error_log_unsent_v1';
let _krkErrFlushTimer = null;

function _readJsonStorageList(key) {
    try {
        const raw = localStorage.getItem(key);
        const arr = raw ? JSON.parse(raw) : [];
        return Array.isArray(arr) ? arr : [];
    } catch (_) {
        return [];
    }
}

function _writeJsonStorageList(key, arr, limit = 150) {
    try {
        localStorage.setItem(key, JSON.stringify((arr || []).slice(-limit)));
    } catch (_) {}
}

window.krakenRecordError = function (source, message, meta = {}) {
    const now = new Date();
    const pad = n => String(n).padStart(2, '0');
    const iso = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const entry = {
        ts: Date.now(),
        iso,
        version: (typeof OFFLINE_VERSION !== 'undefined' && OFFLINE_VERSION) ? String(OFFLINE_VERSION) : (window.OFFLINE_VERSION || ''),
        online: Boolean(navigator.onLine),
        offlineMode: isOfflineModeEnabled(),
        nativeApk: _isNativeAndroidOffline(),
        user: window.MY_EMAIL || 'anonymous',
        source: String(source || 'APP'),
        message: String(message || 'Error desconocido'),
        meta: (meta && typeof meta === 'object') ? meta : { detail: String(meta || '') }
    };

    const logs = _readJsonStorageList(KRAKEN_ERR_LOG_KEY);
    logs.push(entry);
    _writeJsonStorageList(KRAKEN_ERR_LOG_KEY, logs, 150);

    const unsent = _readJsonStorageList(KRAKEN_ERR_UNSENT_KEY);
    unsent.push(entry);
    _writeJsonStorageList(KRAKEN_ERR_UNSENT_KEY, unsent, 100);

    if (typeof window.renderOfflineDiagLogs === 'function') {
        try { window.renderOfflineDiagLogs(); } catch (_) {}
    }
    if (navigator.onLine && !isOfflineModeEnabled()) {
        if (_krkErrFlushTimer) clearTimeout(_krkErrFlushTimer);
        _krkErrFlushTimer = setTimeout(() => {
            if (typeof window.flushKrakenErrorLogs === 'function') window.flushKrakenErrorLogs();
        }, 1500);
    }
};

window.flushKrakenErrorLogs = async function () {
    if (!navigator.onLine || isOfflineModeEnabled()) return 0;
    const unsent = _readJsonStorageList(KRAKEN_ERR_UNSENT_KEY);
    if (!unsent.length) return 0;
    const batch = unsent.slice(0, 40);
    try {
        const res = await fetch('/api/logs/client-error', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ..._getOfflineAuthHeaders()
            },
            body: JSON.stringify({ entries: batch })
        });
        if (!res.ok) return 0;
        const remaining = _readJsonStorageList(KRAKEN_ERR_UNSENT_KEY).slice(batch.length);
        _writeJsonStorageList(KRAKEN_ERR_UNSENT_KEY, remaining, 100);
        return batch.length;
    } catch (_) {
        return 0;
    }
};

window.getKrakenLocalErrorLogsText = function () {
    const jsLogs = _readJsonStorageList(KRAKEN_ERR_LOG_KEY);
    const lines = jsLogs.map(it => {
        const mode = it.offlineMode ? 'OFFLINE' : 'ONLINE';
        const apk = it.nativeApk ? 'APK' : 'WEB';
        let metaTxt = '';
        try {
            if (it.meta && Object.keys(it.meta).length > 0) {
                metaTxt = ' | ' + JSON.stringify(it.meta);
            }
        } catch (_) {}
        return `[${it.iso || ''}] [${it.source}] [${apk}|${mode}|v${it.version || ''}] ${it.message}${metaTxt}`;
    });

    let nativeTxt = '';
    const br = _getNativeOfflineBridge();
    if (br && typeof br.getNativeErrorLogs === 'function') {
        try { nativeTxt = String(br.getNativeErrorLogs() || '').trim(); } catch (_) {}
    }

    const sections = [];
    if (lines.length) {
        sections.push('=== EVENTOS CLIENTE JS (' + lines.length + ') ===\n' + lines.slice(-80).join('\n'));
    }
    if (nativeTxt) {
        sections.push('=== LOG NATIVO ANDROID (offline_errors.log) ===\n' + nativeTxt);
    }
    return sections.join('\n\n');
};

window.renderOfflineDiagLogs = function () {
    const pre = document.getElementById('offline-diag-log');
    const badge = document.getElementById('offline-err-count');
    const jsCount = _readJsonStorageList(KRAKEN_ERR_LOG_KEY).length;
    let nativeLinesCount = 0;
    const br = _getNativeOfflineBridge();
    if (br && typeof br.getNativeErrorLogs === 'function') {
        try {
            const raw = String(br.getNativeErrorLogs() || '').trim();
            if (raw) nativeLinesCount = raw.split('\n').filter(Boolean).length;
        } catch (_) {}
    }
    if (badge) badge.textContent = String(jsCount + nativeLinesCount);
    if (!pre) return;
    const text = window.getKrakenLocalErrorLogsText();
    pre.textContent = text || 'Sin errores registrados.';
};

window.copyOfflineDiagLogs = async function () {
    const text = window.getKrakenLocalErrorLogsText();
    if (!text) {
        if (typeof showToast === 'function') showToast('No hay errores para copiar', 'info');
        return;
    }
    try {
        await navigator.clipboard.writeText(text);
        if (typeof showToast === 'function') showToast('Log de diagnóstico copiado', 'success');
    } catch (_) {
        if (typeof showToast === 'function') showToast('No se pudo copiar automáticamente', 'warning');
    }
};

window.syncOfflineDiagLogsNow = async function () {
    if (!navigator.onLine || isOfflineModeEnabled()) {
        if (typeof showToast === 'function') showToast('Conéctate a Internet (Online) para enviar el log al servidor', 'warning');
        return;
    }
    const br = _getNativeOfflineBridge();
    if (br && typeof br.getNativeErrorLogs === 'function') {
        try {
            const rawNative = String(br.getNativeErrorLogs() || '').trim();
            if (rawNative) {
                const tailLines = rawNative.split('\n').slice(-25).join('\n');
                const unsent = _readJsonStorageList(KRAKEN_ERR_UNSENT_KEY);
                const already = unsent.some(x => x.source === 'ANDROID_NATIVE_DUMP' && x.message === tailLines);
                if (!already) {
                    window.krakenRecordError('ANDROID_NATIVE_DUMP', tailLines, { count: rawNative.split('\n').length });
                }
            }
        } catch (_) {}
    }
    const sent = await window.flushKrakenErrorLogs();
    if (typeof showToast === 'function') {
        showToast(sent > 0 ? `Enviadas ${sent} entradas al servidor` : 'No había errores pendientes por enviar', sent > 0 ? 'success' : 'info');
    }
};

window.clearOfflineDiagLogs = function () {
    try {
        localStorage.removeItem(KRAKEN_ERR_LOG_KEY);
        localStorage.removeItem(KRAKEN_ERR_UNSENT_KEY);
    } catch (_) {}
    const br = _getNativeOfflineBridge();
    if (br && typeof br.clearNativeErrorLogs === 'function') {
        try { br.clearNativeErrorLogs(); } catch (_) {}
    }
    window.renderOfflineDiagLogs();
    if (typeof showToast === 'function') showToast('Registro de diagnóstico limpiado', 'info');
};

window.verifyOfflineIntegrity = async function () {
    const br = _getNativeOfflineBridge();
    if (_isNativeAndroidOffline() && br && typeof br.verifyAndPurgeCorruptOffline === 'function') {
        try {
            if (typeof showToast === 'function') showToast('Verificando integridad de archivos...', 'info');
            const raw = br.verifyAndPurgeCorruptOffline();
            const res = JSON.parse(raw || '{}');
            const checked = Number(res.checked || 0);
            const removed = Number(res.removed || 0);
            const removedPaths = Array.isArray(res.removed_paths) ? res.removed_paths : [];
            for (const p of removedPaths) {
                await removeOfflineTrack(p).catch(() => {});
                offlinePaths.delete(p);
            }
            if (removed > 0) {
                window.krakenRecordError('OFFLINE_VERIFY', `Purgados ${removed} archivos dañados/truncados de ${checked}`, { removed_paths: removedPaths });
                await refreshOfflineList();
                scheduleOfflineIndicators();
                if (typeof showToast === 'function') {
                    showToast(`Se purgaron ${removed} archivo(s) dañados de ${checked}. Vuelve a descargar tu playlist en Online.`, 'warning');
                }
            } else {
                window.renderOfflineDiagLogs();
                if (typeof showToast === 'function') {
                    showToast(`Las ${checked} canciones en disco están íntegras`, 'success');
                }
            }
            return res;
        } catch (e) {
            window.krakenRecordError('OFFLINE_VERIFY', 'Error verificando archivos nativos', { error: String(e) });
            if (typeof showToast === 'function') showToast('Error al verificar archivos offline', 'error');
            return null;
        }
    }

    if (typeof caches !== 'undefined') {
        try {
            const tracks = await getAllOfflineTracks();
            const mediaCache = await caches.open(OFFLINE_MEDIA_CACHE_NAME);
            let removed = 0;
            for (const t of (tracks || [])) {
                const urls = buildFileUrls(t);
                const m = await mediaCache.match(urls.audioUrl, { ignoreSearch: true });
                if (!m || !m.ok) {
                    await removeOfflineTrack(t.path).catch(() => {});
                    offlinePaths.delete(t.path);
                    removed += 1;
                }
            }
            await refreshOfflineList();
            scheduleOfflineIndicators();
            if (typeof showToast === 'function') {
                showToast(
                    removed > 0 ? `Se limpiaron ${removed} entradas sin caché PWA` : `Las ${(tracks || []).length} pistas en PWA están íntegras`,
                    removed > 0 ? 'warning' : 'success'
                );
            }
        } catch (_) {}
    }
    return null;
};

if (!window._krakenErrListenersBound) {
    window._krakenErrListenersBound = true;
    window.addEventListener('error', (ev) => {
        if (!ev || !ev.message) return;
        window.krakenRecordError('JS_ERROR', ev.message, { file: ev.filename || '', line: ev.lineno || 0 });
    });
    window.addEventListener('unhandledrejection', (ev) => {
        const reason = ev && ev.reason ? (ev.reason.message || String(ev.reason)) : 'Unhandled promise rejection';
        window.krakenRecordError('JS_PROMISE', reason, {});
    });
    window.addEventListener('online', () => {
        setTimeout(() => { window.flushKrakenErrorLogs(); }, 2000);
    });
    setTimeout(() => { window.flushKrakenErrorLogs(); }, 4000);
}

/* ==========================================
   GESTOR DE SESIÓN (LOCAL - JWT)
   ========================================== */
const CF_SESSION_DAYS = 30;
const CF_WARNING_DAYS = 5;

function checkSessionStatus() {
    // Ya no necesitamos verificar con el servidor
    // El token JWT maneja la sesión
    renderSessionBar();
}

// 2. Función que dibuja la barrita (simplificada - JWT maneja su propia sesión)
function renderSessionBar() {
    // No mostramos nada - JWT maneja la sesión internamente
    // El auth screen de Kraken se encarga de la autenticación
}

function showBar(visible) {
    const bar = document.getElementById('session-status-bar');
    const spacer = document.getElementById('top-spacer');
    if(visible) {
        bar.classList.remove('hidden');
        spacer.style.height = bar.offsetHeight + "px";
    } else {
        bar.classList.add('hidden');
        spacer.style.height = "0px";
    }
}
