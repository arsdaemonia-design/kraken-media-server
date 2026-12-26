/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — lyrics-share.js
 * Motor Karaoke (.lrc + offset + buscador/editor), Story Cards HD (Canvas 2D 1080x1920 JPG)
 * y controlador de enlaces compartidos (/share/<token>).
 * ============================================================================
 */

window._lyricsTrackOffsets = window._lyricsTrackOffsets || {};
window._lyricsSearchCandidates = [];
window._liveLyricsCache = window._liveLyricsCache || {};
window._liveBarLyricsState = { path: '', lines: [], currentIndex: -1, reqSeq: 0 };

window.isLiveBarLyricsEnabled = function () {
    try {
        return localStorage.getItem('kraken_live_bar_lyrics') !== 'false';
    } catch (_) {
        return true;
    }
};

window.setLiveBarLyricsEnabled = function (enabled) {
    const on = Boolean(enabled);
    try {
        localStorage.setItem('kraken_live_bar_lyrics', on ? 'true' : 'false');
    } catch (_) {}
    if (!on) {
        window.clearLiveBarLyrics();
    } else {
        const cur = _getActiveAudioTrack();
        if (cur) window.loadLiveBarLyrics(cur);
    }
};

function _setLiveBarLyricText(text) {
    const els = [
        document.getElementById('player-live-lyric-mobile'),
        document.getElementById('player-live-lyric-desktop')
    ];
    const clean = String(text || '').trim();
    els.forEach(el => {
        if (!el) return;
        if (!clean) {
            el.classList.add('hidden');
            el.classList.remove('block');
            el.style.opacity = '0';
            el.textContent = '';
            return;
        }
        el.textContent = clean;
        el.classList.remove('hidden', 'opacity-0');
        el.classList.add('block');
        el.style.opacity = '1';
    });
}

window.clearLiveBarLyrics = function () {
    window._liveBarLyricsState.path = '';
    window._liveBarLyricsState.lines = [];
    window._liveBarLyricsState.currentIndex = -1;
    window._liveBarLyricsState.reqSeq += 1;
    _setLiveBarLyricText('');
};

window.updateLiveBarLyric = function (currentTimeSec) {
    if (!window.isLiveBarLyricsEnabled()) return;
    const st = window._liveBarLyricsState;
    if (!st || !Array.isArray(st.lines) || !st.lines.length) return;
    const offset = Number((st.path && window._lyricsTrackOffsets && window._lyricsTrackOffsets[st.path]) || 0);
    const now = Number(currentTimeSec || 0) - offset;
    let idx = st.currentIndex;
    if (idx < 0) idx = 0;
    while (idx + 1 < st.lines.length && st.lines[idx + 1].time <= now) idx += 1;
    while (idx > 0 && st.lines[idx].time > now) idx -= 1;
    if (idx === 0 && st.lines[0].time > now) idx = -1;

    if (idx === st.currentIndex) return;
    st.currentIndex = idx;
    _setLiveBarLyricText(idx >= 0 && st.lines[idx] ? st.lines[idx].text : '');
};

window.loadLiveBarLyrics = async function (track) {
    if (!window.isLiveBarLyricsEnabled()) {
        window.clearLiveBarLyrics();
        return;
    }
    if (!track || !track.path || track.isPodcast || track.type === 'video' || String(track.path).startsWith('party_ext://')) {
        window.clearLiveBarLyrics();
        return;
    }
    const pathKey = String(track.path);
    const st = window._liveBarLyricsState;
    if (st.path === pathKey && Array.isArray(st.lines) && st.lines.length > 0) {
        return;
    }
    window.clearLiveBarLyrics();
    st.path = pathKey;
    const mySeq = ++st.reqSeq;

    if (Object.prototype.hasOwnProperty.call(window._liveLyricsCache, pathKey)) {
        st.lines = window._liveLyricsCache[pathKey] || [];
        st.currentIndex = -1;
        if (st.lines.length && typeof audioElement !== 'undefined' && audioElement) {
            window.updateLiveBarLyric(audioElement.currentTime || 0);
        }
        return;
    }

    const safePath = _encodeMediaRelPath(pathKey);
    const params = new URLSearchParams();
    if (track.artist) params.set('artist', track.artist);
    if (track.title) params.set('title', track.title);
    const qs = params.toString() ? `?${params.toString()}` : '';

    try {
        const res = await fetch(`/lyrics/${safePath}${qs}`);
        if (!res.ok) return;
        const data = await res.json();
        const parsed = (data && data.found && data.has_sync && data.synced_text)
            ? parseSyncedLyrics(data.synced_text)
            : [];
        const cacheKeys = Object.keys(window._liveLyricsCache);
        if (cacheKeys.length >= 60) delete window._liveLyricsCache[cacheKeys[0]];
        window._liveLyricsCache[pathKey] = parsed;

        if (mySeq !== st.reqSeq || st.path !== pathKey) return;
        st.lines = parsed;
        st.currentIndex = -1;
        if (parsed.length && typeof audioElement !== 'undefined' && audioElement) {
            window.updateLiveBarLyric(audioElement.currentTime || 0);
        }
    } catch (_) {
        // Silencioso: la barra sigue funcionando sin letra si no hay red/caché
    }
};

function _fmtLyricTime(seconds) {
    const sNum = Number(seconds);
    if (!Number.isFinite(sNum) || sNum < 0) return '0:00';
    const m = Math.floor(sNum / 60);
    const s = Math.floor(sNum % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
}

function _encodeMediaRelPath(relPath) {
    return String(relPath || '')
        .replace(/\\/g, '/')
        .replace(/^\/+/, '')
        .split('/')
        .map(p => encodeURIComponent(p))
        .join('/');
}

function _resolveTrackCoverUrl(track) {
    if (track && track.path) {
        return `/caratula/${_encodeMediaRelPath(track.path)}`;
    }
    if (track && track.id) {
        return `/api/cover/${track.id}`;
    }
    const candidates = [
        document.getElementById('fp-cover')?.getAttribute('src'),
        document.getElementById('player-cover-desktop')?.getAttribute('src'),
        document.getElementById('player-cover')?.getAttribute('src')
    ];
    for (const src of candidates) {
        if (src && !src.includes('data:') && !src.endsWith('/')) {
            return src;
        }
    }
    return '/static/default_cover.jpg';
}

function _getActiveAudioTrack() {
    if (typeof playerQueue !== 'undefined' && Array.isArray(playerQueue) && typeof currentTrackIndex === 'number' && playerQueue[currentTrackIndex]) {
        return playerQueue[currentTrackIndex];
    }
    if (window._currentAudioTrackObj) return window._currentAudioTrackObj;
    const title = document.getElementById('player-title')?.innerText || document.getElementById('player-title-desktop')?.innerText || '';
    const artist = document.getElementById('player-artist')?.innerText || document.getElementById('player-artist-desktop')?.innerText || '';
    if (title && title !== 'Sin título' && title !== 'KRAKEN SYSTEM') {
        return { title, artist, path: '' };
    }
    return null;
}

// ============================================================================
// 1. MOTOR DE LETRAS KARAOKE, BUSCADOR LRCLIB Y EDITOR
// ============================================================================

function parseSyncedLyrics(raw) {
    if (!raw || typeof raw !== 'string') return [];

    const out = [];
    const rows = String(raw)
        .split(/\r?\n/);
    const tagRegex = /\[([0-9]{1,2}):([0-9]{2})(?:[.:]([0-9]{1,3}))?\]/g;

    for (const row of rows) {
        if (!row || !row.includes('[')) continue;

        const text = row.replace(tagRegex, '').trim();
        if (!text) continue;

        tagRegex.lastIndex = 0;
        let match;
        while ((match = tagRegex.exec(row)) !== null) {
            const mm = Number.parseInt(match[1], 10) || 0;
            const ss = Number.parseInt(match[2], 10) || 0;
            const fracRaw = match[3] || '';

            let frac = 0;
            if (fracRaw.length === 1) frac = Number.parseInt(fracRaw, 10) / 10;
            else if (fracRaw.length === 2) frac = Number.parseInt(fracRaw, 10) / 100;
            else if (fracRaw.length >= 3) frac = Number.parseInt(fracRaw.slice(0, 3), 10) / 1000;

            out.push({
                time: mm * 60 + ss + frac,
                text
            });
        }
    }

    out.sort((a, b) => a.time - b.time);

    const dedup = [];
    const seen = new Set();
    for (const item of out) {
        const k = `${item.time.toFixed(3)}|${item.text}`;
        if (seen.has(k)) continue;
        seen.add(k);
        dedup.push(item);
    }

    return dedup;
}

function stopLyricsSync() {
    if (typeof audioElement !== 'undefined' && audioElement) {
        audioElement.removeEventListener('timeupdate', updateSyncedLyricsView);
        audioElement.removeEventListener('play', syncLyricsMobilePlayerBar);
        audioElement.removeEventListener('pause', syncLyricsMobilePlayerBar);
    }
    if (lyricsSyncState && lyricsSyncState.scrollTimeout) {
        clearTimeout(lyricsSyncState.scrollTimeout);
    }
    lyricsSyncState = {
        lines: [],
        elements: [],
        currentIndex: -1,
        listEl: null,
        containerEl: null,
        track: null,
        isSynced: false,
        rawSynced: '',
        rawPlain: '',
        source: '',
        offsetSec: 0,
        userScrolled: false,
        scrollTimeout: null
    };
}

function syncLyricsMobilePlayerBar() {
    if (typeof audioElement === 'undefined' || !audioElement) return;
    const prog = document.getElementById('lyrics-mobile-prog');
    const curEl = document.getElementById('lyrics-mobile-cur');
    const totEl = document.getElementById('lyrics-mobile-tot');
    const icon = document.getElementById('lyrics-mobile-play-icon');

    const dur = Number.isFinite(audioElement.duration) ? audioElement.duration : 0;
    const cur = Number.isFinite(audioElement.currentTime) ? audioElement.currentTime : 0;

    if (prog) {
        prog.max = dur > 0 ? dur : 100;
        if (!prog.dataset.scrubbing) prog.value = cur;
    }
    if (curEl) curEl.textContent = _fmtLyricTime(cur);
    if (totEl) totEl.textContent = _fmtLyricTime(dur);
    if (icon) {
        icon.className = audioElement.paused ? 'fa-solid fa-play ml-0.5 text-xs' : 'fa-solid fa-pause text-xs';
    }
}

function _applyLyricsLineClasses(els, idx) {
    if (!Array.isArray(els)) return;
    for (let i = 0; i < els.length; i++) {
        const el = els[i];
        if (!el) continue;
        if (i === idx) {
            el.className = 'text-emerald-300 text-lg md:text-xl font-extrabold leading-relaxed drop-shadow-[0_0_12px_rgba(16,185,129,0.5)] bg-emerald-500/10 border border-emerald-500/25 rounded-xl px-3 py-2 cursor-pointer transition-all duration-200';
        } else if (idx >= 0 && Math.abs(i - idx) === 1) {
            el.className = 'text-white/75 text-sm md:text-base leading-relaxed px-3 py-1.5 rounded-xl border border-transparent hover:text-white cursor-pointer transition-all duration-200';
        } else {
            el.className = 'text-white/35 text-sm md:text-base leading-relaxed px-3 py-1.5 rounded-xl border border-transparent hover:text-white/70 cursor-pointer transition-all duration-200';
        }
    }
}

function updateSyncedLyricsView(forceScroll = false) {
    syncLyricsMobilePlayerBar();
    const lines = lyricsSyncState.lines;
    if (!lines || !lines.length || typeof audioElement === 'undefined' || !audioElement) return;

    const offset = Number(lyricsSyncState.offsetSec || 0);
    const now = (audioElement.currentTime || 0) - offset;
    let idx = lyricsSyncState.currentIndex;

    if (idx < 0) idx = 0;
    while (idx + 1 < lines.length && lines[idx + 1].time <= now) idx += 1;
    while (idx > 0 && lines[idx].time > now) idx -= 1;
    if (idx === 0 && lines[0].time > now) idx = -1;

    if (idx === lyricsSyncState.currentIndex && !forceScroll) return;

    lyricsSyncState.currentIndex = idx;
    _applyLyricsLineClasses(lyricsSyncState.elements, idx);

    const listEl = lyricsSyncState.listEl;
    const containerEl = lyricsSyncState.containerEl;
    const activeEl = idx >= 0 ? lyricsSyncState.elements[idx] : null;
    if (listEl && containerEl && activeEl && (!lyricsSyncState.userScrolled || forceScroll === true)) {
        const target = Math.max(0, activeEl.offsetTop - containerEl.clientHeight * 0.34);
        containerEl.scrollTo({ top: target, behavior: forceScroll ? 'auto' : 'smooth' });
    }
}

function resyncLyricsScroll() {
    lyricsSyncState.userScrolled = false;
    if (lyricsSyncState.scrollTimeout) {
        clearTimeout(lyricsSyncState.scrollTimeout);
        lyricsSyncState.scrollTimeout = null;
    }
    const pill = document.getElementById('lyrics-resync-pill');
    if (pill) pill.classList.add('hidden');
    updateSyncedLyricsView(true);
}

function _bindLyricsContainerScrollPause(container) {
    if (!container || container.dataset.scrollBound === '1') return;
    container.dataset.scrollBound = '1';
    const markUserScrolled = () => {
        if (!lyricsSyncState || !lyricsSyncState.isSynced) return;
        lyricsSyncState.userScrolled = true;
        const pill = document.getElementById('lyrics-resync-pill');
        if (pill) pill.classList.remove('hidden');
        if (lyricsSyncState.scrollTimeout) clearTimeout(lyricsSyncState.scrollTimeout);
        lyricsSyncState.scrollTimeout = setTimeout(() => {
            lyricsSyncState.userScrolled = false;
            const p = document.getElementById('lyrics-resync-pill');
            if (p) p.classList.add('hidden');
        }, 4500);
    };
    container.addEventListener('wheel', markUserScrolled, { passive: true });
    container.addEventListener('touchmove', markUserScrolled, { passive: true });
}

function adjustLyricsOffset(deltaSec) {
    const track = lyricsSyncState.track || _getActiveAudioTrack();
    const cur = Number(lyricsSyncState.offsetSec || 0);
    const next = deltaSec === 0 ? 0 : Math.round((cur + deltaSec) * 10) / 10;
    lyricsSyncState.offsetSec = next;
    if (track && track.path) {
        window._lyricsTrackOffsets[track.path] = next;
    }
    if (typeof window.updateLiveBarLyric === 'function' && typeof audioElement !== 'undefined' && audioElement) {
        if (window._liveBarLyricsState) window._liveBarLyricsState.currentIndex = -1;
        window.updateLiveBarLyric(audioElement.currentTime || 0);
    }
    const lbl = document.getElementById('lyrics-offset-val');
    if (lbl) {
        lbl.textContent = next === 0 ? '0.0s' : `${next > 0 ? '+' : ''}${next.toFixed(1)}s`;
    }
    updateSyncedLyricsView(true);
}

function setupSyncedLyrics(track, syncedLines, container, meta = {}) {
    stopLyricsSync();

    const list = document.createElement('div');
    list.id = 'lyrics-sync-list';
    list.className = 'flex flex-col space-y-2 pb-32 px-1';

    const elements = syncedLines.map((item, idx) => {
        const row = document.createElement('p');
        row.textContent = item.text;
        row.onclick = () => {
            if (typeof audioElement !== 'undefined' && audioElement) {
                const offset = Number(lyricsSyncState.offsetSec || 0);
                audioElement.currentTime = Math.max(0, item.time + offset);
                if (audioElement.paused) audioElement.play().catch(() => {});
                resyncLyricsScroll();
            }
        };
        list.appendChild(row);
        return row;
    });

    container.innerHTML = '';
    container.classList.remove('text-center');
    container.classList.add('text-left');
    container.appendChild(list);
    _bindLyricsContainerScrollPause(container);

    const savedOffset = (track && track.path && Number.isFinite(window._lyricsTrackOffsets[track.path]))
        ? window._lyricsTrackOffsets[track.path]
        : 0;

    lyricsSyncState = {
        lines: syncedLines,
        elements,
        currentIndex: -1,
        listEl: list,
        containerEl: container,
        track,
        isSynced: true,
        rawSynced: meta.rawSynced || '',
        rawPlain: meta.rawPlain || syncedLines.map(l => l.text).join('\n'),
        source: meta.source || '',
        offsetSec: savedOffset,
        userScrolled: false,
        scrollTimeout: null
    };

    const offsetBar = document.getElementById('lyrics-offset-bar');
    if (offsetBar) offsetBar.classList.remove('hidden');
    const lbl = document.getElementById('lyrics-offset-val');
    if (lbl) lbl.textContent = savedOffset === 0 ? '0.0s' : `${savedOffset > 0 ? '+' : ''}${savedOffset.toFixed(1)}s`;

    if (typeof audioElement !== 'undefined' && audioElement) {
        audioElement.addEventListener('timeupdate', updateSyncedLyricsView);
        audioElement.addEventListener('play', syncLyricsMobilePlayerBar);
        audioElement.addEventListener('pause', syncLyricsMobilePlayerBar);
    }
    updateSyncedLyricsView(true);
}

function _renderPlainLyricsIntoContainer(track, plainText, container, meta = {}) {
    stopLyricsSync();
    const lines = String(plainText || '').split(/\r?\n/);
    container.innerHTML = '';
    container.classList.remove('text-left');
    container.classList.add('text-center');

    const wrap = document.createElement('div');
    wrap.className = 'space-y-2 pb-28 px-2';
    lines.forEach(line => {
        const trimmed = line.trim();
        if (!trimmed) {
            const spacer = document.createElement('div');
            spacer.className = 'h-3';
            wrap.appendChild(spacer);
            return;
        }
        const p = document.createElement('p');
        p.className = 'text-white/85 text-base md:text-lg leading-relaxed font-medium';
        p.textContent = trimmed;
        wrap.appendChild(p);
    });
    container.appendChild(wrap);

    lyricsSyncState = {
        lines: [],
        elements: [],
        currentIndex: -1,
        listEl: wrap,
        containerEl: container,
        track,
        isSynced: false,
        rawSynced: meta.rawSynced || '',
        rawPlain: String(plainText || '').trim(),
        source: meta.source || '',
        offsetSec: 0,
        userScrolled: false,
        scrollTimeout: null
    };

    const offsetBar = document.getElementById('lyrics-offset-bar');
    if (offsetBar) offsetBar.classList.add('hidden');
    if (typeof audioElement !== 'undefined' && audioElement) {
        audioElement.addEventListener('timeupdate', syncLyricsMobilePlayerBar);
        audioElement.addEventListener('play', syncLyricsMobilePlayerBar);
        audioElement.addEventListener('pause', syncLyricsMobilePlayerBar);
    }
    syncLyricsMobilePlayerBar();
}

function _renderEmptyLyricsState(track, container) {
    stopLyricsSync();
    lyricsSyncState.track = track;
    const offsetBar = document.getElementById('lyrics-offset-bar');
    if (offsetBar) offsetBar.classList.add('hidden');

    container.innerHTML = `
        <div class="flex flex-col items-center justify-center text-center py-12 px-4 space-y-4">
            <div class="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center text-emerald-400 text-2xl">
                <i class="fa-solid fa-microphone-lines-slash"></i>
            </div>
            <div>
                <h4 class="text-base font-bold text-white">No encontramos letra automática</h4>
                <p class="text-xs text-zinc-400 mt-1 max-w-xs">Puedes buscar manualmente en LRCLIB con otro título o pegar tu propia letra (incluso en formato .lrc).</p>
            </div>
            <div class="flex flex-wrap items-center justify-center gap-2">
                <button type="button" onclick="openLyricsToolDrawer('search')"
                    class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5 transition">
                    <i class="fa-solid fa-magnifying-glass"></i> Buscar en LRCLIB
                </button>
                <button type="button" onclick="openLyricsToolDrawer('edit')"
                    class="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-zinc-200 text-xs font-bold flex items-center gap-1.5 transition">
                    <i class="fa-solid fa-pen"></i> Pegar / Editar letra
                </button>
            </div>
        </div>
    `;
    syncLyricsMobilePlayerBar();
}

function _updateLyricsHeaderAndSaveButton(overlay, track, data, allowSaveOverride = false) {
    if (!overlay || !track) return;
    const titleEl = overlay.querySelector('#lyrics-header-title');
    const artistEl = overlay.querySelector('#lyrics-header-artist');
    const badgeEl = overlay.querySelector('#lyrics-source-badge');
    const coverEl = overlay.querySelector('#lyrics-header-cover');
    const saveWrap = overlay.querySelector('#lyrics-save-wrap');
    const saveBtn = overlay.querySelector('#btn-save-lyrics');

    if (titleEl) titleEl.textContent = track.title || 'Sin título';
    if (artistEl) artistEl.textContent = track.artist || 'Artista desconocido';
    if (coverEl) coverEl.src = _resolveTrackCoverUrl(track);

    let badgeLabel = 'Sin letra';
    let badgeCls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-zinc-700/60 text-zinc-300 border border-white/10';
    if (data && data.found) {
        if (data.source === 'local_lrc') {
            badgeLabel = 'Archivo .LRC';
            badgeCls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/35';
        } else if (data.source === 'local') {
            badgeLabel = data.has_sync ? 'Incrustada Sync' : 'Incrustada';
            badgeCls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-cyan-500/20 text-cyan-300 border border-cyan-500/35';
        } else if (data.source === 'manual') {
            badgeLabel = data.has_sync ? 'Editada Sync' : 'Editada';
            badgeCls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/35';
        } else {
            badgeLabel = data.has_sync ? 'LRCLIB Sync' : 'LRCLIB Texto';
            badgeCls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/35';
        }
    }
    if (badgeEl) {
        badgeEl.textContent = badgeLabel;
        badgeEl.className = badgeCls;
    }

    const canSave = Boolean(data && data.found && (allowSaveOverride || data.source === 'cloud' || data.source === 'manual'));
    if (saveWrap) saveWrap.classList.toggle('hidden', !canSave);
    if (saveBtn) {
        saveBtn.dataset.path = track.path || '';
        saveBtn.disabled = false;
        saveBtn.className = 'w-full bg-emerald-900/35 hover:bg-emerald-600 border border-emerald-500/35 text-emerald-300 hover:text-white py-2.5 rounded-xl transition font-bold text-xs flex items-center justify-center gap-2 group';
        saveBtn.innerHTML = '<i class="fa-solid fa-floppy-disk group-hover:scale-110 transition"></i> GUARDAR EN ARCHIVO';
    }
}

function _applyLyricsDataToOverlay(overlay, track, data, allowSaveOverride = false) {
    const container = overlay?.querySelector('#lyrics-text-container');
    if (!container) return;

    _updateLyricsHeaderAndSaveButton(overlay, track, data, allowSaveOverride);

    if (!data || !data.found) {
        _renderEmptyLyricsState(track, container);
        return;
    }

    const rawSynced = (data.synced_text || '').trim();
    const rawPlain = (data.plain_text || data.text || '').trim();
    let syncedLines = parseSyncedLyrics(rawSynced);
    if (!syncedLines.length) {
        syncedLines = parseSyncedLyrics(data.text || '');
    }

    if (syncedLines.length >= 2) {
        setupSyncedLyrics(track, syncedLines, container, {
            rawSynced: rawSynced || data.text || '',
            rawPlain,
            source: data.source || 'cloud'
        });
    } else {
        _renderPlainLyricsIntoContainer(track, rawPlain || rawSynced, container, {
            rawSynced,
            rawPlain: rawPlain || rawSynced,
            source: data.source || 'cloud'
        });
    }
}

function openLyricsToolDrawer(mode = 'search') {
    const drawer = document.getElementById('lyrics-tool-drawer');
    const searchPanel = document.getElementById('lyrics-drawer-search');
    const editPanel = document.getElementById('lyrics-drawer-edit');
    const tabSearch = document.getElementById('lyrics-drawer-tab-search');
    const tabEdit = document.getElementById('lyrics-drawer-tab-edit');
    if (!drawer) return;

    drawer.classList.remove('hidden');
    const isEdit = mode === 'edit';
    if (searchPanel) searchPanel.classList.toggle('hidden', isEdit);
    if (editPanel) editPanel.classList.toggle('hidden', !isEdit);
    if (tabSearch) tabSearch.className = !isEdit ? 'px-3 py-1 rounded-lg text-[11px] font-bold bg-emerald-600 text-white' : 'px-3 py-1 rounded-lg text-[11px] font-bold text-zinc-400 hover:text-white';
    if (tabEdit) tabEdit.className = isEdit ? 'px-3 py-1 rounded-lg text-[11px] font-bold bg-emerald-600 text-white' : 'px-3 py-1 rounded-lg text-[11px] font-bold text-zinc-400 hover:text-white';

    const track = lyricsSyncState.track || _getActiveAudioTrack();
    if (!isEdit) {
        const qInput = document.getElementById('lyrics-search-query');
        if (qInput && !qInput.value.trim() && track) {
            qInput.value = `${track.artist && track.artist !== 'Artista desconocido' ? track.artist + ' ' : ''}${track.title || ''}`.trim();
        }
    } else {
        const ta = document.getElementById('lyrics-manual-textarea');
        if (ta) {
            ta.value = lyricsSyncState.rawSynced || lyricsSyncState.rawPlain || '';
        }
    }
}

function toggleLyricsToolDrawer() {
    const drawer = document.getElementById('lyrics-tool-drawer');
    if (!drawer) return;
    if (drawer.classList.contains('hidden')) {
        openLyricsToolDrawer('search');
    } else {
        drawer.classList.add('hidden');
    }
}

async function searchLyricsOnline() {
    const qInput = document.getElementById('lyrics-search-query');
    const resultsEl = document.getElementById('lyrics-search-results');
    const query = qInput ? qInput.value.trim() : '';
    if (!query || !resultsEl) return;

    resultsEl.innerHTML = '<div class="text-center py-3 text-xs text-zinc-400"><i class="fa-solid fa-spinner fa-spin mr-1.5 text-emerald-400"></i>Buscando en LRCLIB...</div>';
    try {
        const headers = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
            ? window.krakenAuth.headers()
            : {};
        const res = await fetch(`/api/lyrics/search?q=${encodeURIComponent(query)}`, { headers });
        const data = await res.json();
        const items = Array.isArray(data.items) ? data.items : [];
        window._lyricsSearchCandidates = items;

        if (!items.length) {
            resultsEl.innerHTML = '<div class="text-center py-3 text-xs text-zinc-500">Sin resultados para esa búsqueda.</div>';
            return;
        }

        resultsEl.innerHTML = items.map((it, idx) => `
            <div class="flex items-center justify-between gap-2 p-2 rounded-lg bg-black/45 border border-white/10">
                <div class="min-w-0">
                    <div class="text-xs font-bold text-white truncate">${escapeHtml(it.title || 'Sin título')}</div>
                    <div class="text-[10px] text-zinc-400 truncate">${escapeHtml(it.artist || '')}${it.album ? ' · ' + escapeHtml(it.album) : ''}</div>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                    <span class="px-1.5 py-0.5 rounded text-[9px] font-bold ${it.has_sync ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-zinc-700/60 text-zinc-300'}">${it.has_sync ? 'Sync' : 'Texto'}</span>
                    <button type="button" onclick="applySearchLyricCandidate(${idx})"
                        class="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[10px] font-bold transition">
                        Usar
                    </button>
                </div>
            </div>
        `).join('');
    } catch (e) {
        resultsEl.innerHTML = '<div class="text-center py-3 text-xs text-red-400">Error consultando LRCLIB.</div>';
    }
}

function applySearchLyricCandidate(idx) {
    const item = window._lyricsSearchCandidates[idx];
    const overlay = document.getElementById('lyrics-overlay');
    const track = lyricsSyncState.track || _getActiveAudioTrack();
    if (!item || !overlay || !track) return;

    _applyLyricsDataToOverlay(overlay, track, {
        found: true,
        source: 'cloud',
        has_sync: Boolean(item.has_sync),
        synced_text: item.synced_text || '',
        plain_text: item.plain_text || '',
        text: item.synced_text || item.plain_text || ''
    }, true);

    const drawer = document.getElementById('lyrics-tool-drawer');
    if (drawer) drawer.classList.add('hidden');
    if (typeof showToast === 'function') showToast('🎤 Letra aplicada. Pulsa "GUARDAR EN ARCHIVO" si deseas conservarla.', 'success');
}

function applyManualLyricsText(andSave = false) {
    const ta = document.getElementById('lyrics-manual-textarea');
    const overlay = document.getElementById('lyrics-overlay');
    const track = lyricsSyncState.track || _getActiveAudioTrack();
    if (!ta || !overlay || !track) return;

    const raw = ta.value.trim();
    if (!raw) {
        if (typeof showToast === 'function') showToast('Escribe o pega la letra primero', 'warning');
        return;
    }

    const hasSync = /\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]/.test(raw);
    _applyLyricsDataToOverlay(overlay, track, {
        found: true,
        source: 'manual',
        has_sync: hasSync,
        synced_text: hasSync ? raw : '',
        plain_text: hasSync ? raw.replace(/\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]/g, '').trim() : raw,
        text: raw
    }, true);

    const drawer = document.getElementById('lyrics-tool-drawer');
    if (drawer) drawer.classList.add('hidden');

    if (andSave && track.path) {
        saveLyrics(track.path);
    }
}

async function refreshLyricsPanel(track) {
    const overlay = document.getElementById('lyrics-overlay');
    if (!overlay || !track || !track.path) return;

    const reqId = (window._lyricsRefreshSeq = (window._lyricsRefreshSeq || 0) + 1);
    const qInput = document.getElementById('lyrics-search-query');
    const qRes = document.getElementById('lyrics-search-results');
    const drawer = document.getElementById('lyrics-tool-drawer');
    if (qInput) qInput.value = '';
    if (qRes) qRes.innerHTML = '';
    if (drawer) drawer.classList.add('hidden');

    const safePath = _encodeMediaRelPath(track.path);
    const params = new URLSearchParams();
    if (track.artist) params.set('artist', track.artist);
    if (track.title) params.set('title', track.title);
    const qs = params.toString() ? `?${params.toString()}` : '';

    try {
        const res = await fetch(`/lyrics/${safePath}${qs}`);
        const data = await res.json();
        if (reqId !== window._lyricsRefreshSeq) return;
        const curOverlay = document.getElementById('lyrics-overlay');
        if (curOverlay) _applyLyricsDataToOverlay(curOverlay, track, data);
    } catch (e) {
        console.error('Error refreshing lyrics:', e);
    }
}

async function toggleLyrics() {
    if (typeof playerQueue === 'undefined' || !playerQueue || playerQueue.length === 0 || typeof currentTrackIndex === 'undefined' || currentTrackIndex < 0) {
        if (typeof showToast === 'function') showToast("No hay música sonando", "error");
        return;
    }

    const track = playerQueue[currentTrackIndex];
    const btnBar = document.getElementById('btn-lyrics-bar');

    const existingOverlay = document.getElementById('lyrics-overlay');
    if (existingOverlay) {
        stopLyricsSync();
        existingOverlay.classList.remove('translate-x-0');
        existingOverlay.classList.add('translate-x-full');
        setTimeout(() => existingOverlay.remove(), 300);

        if (btnBar) btnBar.classList.remove('text-emerald-400', 'animate-pulse');
        return;
    }

    if (window._lyricsOpening) return;
    window._lyricsOpening = true;
    if (btnBar) btnBar.classList.add('animate-pulse', 'text-emerald-400');

    const safePath = _encodeMediaRelPath(track.path);
    const params = new URLSearchParams();
    if (track.artist) params.set('artist', track.artist);
    if (track.title) params.set('title', track.title);
    const qs = params.toString() ? `?${params.toString()}` : '';

    try {
        const res = await fetch(`/lyrics/${safePath}${qs}`);
        const data = await res.json();

        if (btnBar) btnBar.classList.remove('animate-pulse');
        document.getElementById('lyrics-overlay')?.remove();

        const overlay = document.createElement('div');
        overlay.id = 'lyrics-overlay';
        overlay.className = 'fixed top-0 right-0 h-full w-full md:w-[460px] z-[10020] bg-[#0a0c12]/95 backdrop-blur-2xl border-l border-white/10 shadow-2xl flex flex-col transform translate-x-full transition-transform duration-300 ease-out';

        overlay.innerHTML = `
    <div class="flex items-center justify-between gap-2 px-4 py-3.5 border-b border-white/10 bg-black/35 shrink-0">
        <div class="flex items-center gap-3 min-w-0">
            <img id="lyrics-header-cover" src="${escapeHtml(_resolveTrackCoverUrl(track))}" class="w-10 h-10 rounded-lg object-cover border border-white/15 shrink-0 bg-zinc-900" onerror="this.onerror=null;this.src='/static/default_cover.jpg'">
            <div class="min-w-0">
                <h3 id="lyrics-header-title" class="text-white font-bold text-sm truncate">${escapeHtml(track.title || 'Sin título')}</h3>
                <div class="flex items-center gap-1.5 mt-0.5 flex-wrap">
                    <span id="lyrics-header-artist" class="text-emerald-400/90 text-[11px] truncate max-w-[140px]">${escapeHtml(track.artist || 'Artista')}</span>
                    <span id="lyrics-source-badge" class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-zinc-700/60 text-zinc-300">...</span>
                </div>
            </div>
        </div>
        <div class="flex items-center gap-1.5 shrink-0">
            <button type="button" onclick="shareCurrentLyricCard()" class="w-8 h-8 rounded-full bg-pink-500/20 hover:bg-pink-500/40 border border-pink-500/30 flex items-center justify-center text-pink-300 transition" title="Crear Story JPG con letra">
                <i class="fa-brands fa-instagram text-sm"></i>
            </button>
            <button type="button" onclick="toggleLyricsToolDrawer()" class="w-8 h-8 rounded-full bg-white/5 hover:bg-white/15 flex items-center justify-center text-zinc-200 transition" title="Buscar o editar letra">
                <i class="fa-solid fa-magnifying-glass text-xs"></i>
            </button>
            <button type="button" onclick="toggleLyrics()" class="w-8 h-8 rounded-full bg-white/5 hover:bg-white/15 flex items-center justify-center text-white transition" title="Cerrar">
                <i class="fa-solid fa-xmark"></i>
            </button>
        </div>
    </div>

    <!-- Barra de sincronización (offset +/-) -->
    <div id="lyrics-offset-bar" class="hidden flex items-center justify-between px-4 py-2 bg-black/30 border-b border-white/5 text-[11px] shrink-0">
        <span class="text-zinc-400 flex items-center gap-1.5"><i class="fa-solid fa-clock text-emerald-400"></i> Desfase Karaoke</span>
        <div class="flex items-center gap-1.5">
            <button type="button" onclick="adjustLyricsOffset(-0.5)" class="px-2 py-0.5 rounded-lg bg-white/10 hover:bg-white/20 text-white font-mono font-bold">-0.5s</button>
            <button type="button" onclick="adjustLyricsOffset(0)" id="lyrics-offset-val" class="px-2 py-0.5 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 font-mono font-bold min-w-[46px] text-center" title="Tocar para reiniciar">0.0s</button>
            <button type="button" onclick="adjustLyricsOffset(0.5)" class="px-2 py-0.5 rounded-lg bg-white/10 hover:bg-white/20 text-white font-mono font-bold">+0.5s</button>
        </div>
    </div>

    <!-- Cajón Buscar / Editar Letra -->
    <div id="lyrics-tool-drawer" class="hidden p-3.5 bg-black/55 border-b border-white/10 space-y-2.5 shrink-0">
        <div class="flex items-center justify-between">
            <div class="flex items-center gap-1 bg-black/50 p-0.5 rounded-lg border border-white/10">
                <button type="button" id="lyrics-drawer-tab-search" onclick="openLyricsToolDrawer('search')" class="px-3 py-1 rounded-lg text-[11px] font-bold bg-emerald-600 text-white">🔍 Buscar LRCLIB</button>
                <button type="button" id="lyrics-drawer-tab-edit" onclick="openLyricsToolDrawer('edit')" class="px-3 py-1 rounded-lg text-[11px] font-bold text-zinc-400 hover:text-white">✏️ Pegar / Editar</button>
            </div>
            <button type="button" onclick="toggleLyricsToolDrawer()" class="text-xs text-zinc-400 hover:text-white px-2">Ocultar</button>
        </div>
        <div id="lyrics-drawer-search" class="space-y-2">
            <div class="flex gap-1.5">
                <input type="text" id="lyrics-search-query" onkeydown="if(event.key==='Enter'){event.preventDefault();searchLyricsOnline();}"
                    placeholder="Artista y título..." class="flex-1 bg-black/60 border border-white/15 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-500">
                <button type="button" onclick="searchLyricsOnline()" class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold shrink-0">Buscar</button>
            </div>
            <div id="lyrics-search-results" class="space-y-1.5 max-h-44 overflow-y-auto custom-scroll"></div>
        </div>
        <div id="lyrics-drawer-edit" class="hidden space-y-2">
            <textarea id="lyrics-manual-textarea" rows="5" placeholder="Pega aquí la letra o formato [00:12.34] ..."
                class="w-full bg-black/60 border border-white/15 rounded-lg p-2.5 text-xs font-mono text-white focus:outline-none focus:border-emerald-500"></textarea>
            <div class="flex gap-2">
                <button type="button" onclick="applyManualLyricsText(false)" class="flex-1 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-bold">Previsualizar</button>
                <button type="button" onclick="applyManualLyricsText(true)" class="flex-1 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold">Aplicar y Guardar</button>
            </div>
        </div>
    </div>

    <div class="relative flex-1 overflow-hidden flex flex-col">
        <div class="flex-1 overflow-y-auto custom-scroll p-5 text-center" id="lyrics-text-container"></div>
        <button type="button" id="lyrics-resync-pill" onclick="resyncLyricsScroll()"
            class="hidden absolute bottom-4 left-1/2 -translate-x-1/2 px-3.5 py-1.5 rounded-full bg-emerald-500 text-black font-bold text-xs shadow-lg flex items-center gap-1.5 z-20">
            <i class="fa-solid fa-crosshairs"></i> Sincronizar verso
        </button>
    </div>

    <div id="lyrics-save-wrap" class="hidden p-3 border-t border-white/10 bg-black/45 shrink-0 text-center">
        <button id="btn-save-lyrics" data-path="${escapeHtml(track.path || '')}" onclick="saveLyricsFromButton(this)"
            class="w-full bg-emerald-900/35 hover:bg-emerald-600 border border-emerald-500/35 text-emerald-300 hover:text-white py-2.5 rounded-xl transition font-bold text-xs flex items-center justify-center gap-2 group">
            <i class="fa-solid fa-floppy-disk group-hover:scale-110 transition"></i> GUARDAR EN ARCHIVO
        </button>
    </div>

    <!-- Mini-controles en móvil -->
    <div class="md:hidden px-4 pt-2 pb-[calc(0.75rem+env(safe-area-inset-bottom,0px))] border-t border-white/10 bg-[#07090e]/95 shrink-0 space-y-2">
        <div class="flex items-center gap-2">
            <span id="lyrics-mobile-cur" class="text-[10px] font-mono text-emerald-400 w-8 text-right">0:00</span>
            <input type="range" id="lyrics-mobile-prog" min="0" max="100" step="0.1" value="0"
                oninput="if(typeof audioElement!=='undefined'&&audioElement&&Number.isFinite(audioElement.duration)){this.dataset.scrubbing='1';audioElement.currentTime=parseFloat(this.value)||0;}"
                onchange="delete this.dataset.scrubbing;"
                class="flex-1 h-1 bg-zinc-800 rounded-lg appearance-none cursor-pointer accent-emerald-500">
            <span id="lyrics-mobile-tot" class="text-[10px] font-mono text-zinc-400 w-8">0:00</span>
        </div>
        <div class="flex items-center justify-center gap-8">
            <button type="button" onclick="if(typeof playPrevious==='function') playPrevious()" class="text-zinc-300 hover:text-white p-1"><i class="fa-solid fa-backward-step text-base"></i></button>
            <button type="button" onclick="if(typeof togglePlay==='function') togglePlay()" class="w-9 h-9 rounded-full bg-emerald-500 text-black flex items-center justify-center shadow-lg"><i id="lyrics-mobile-play-icon" class="fa-solid fa-play ml-0.5 text-xs"></i></button>
            <button type="button" onclick="if(typeof playNext==='function') playNext()" class="text-zinc-300 hover:text-white p-1"><i class="fa-solid fa-forward-step text-base"></i></button>
        </div>
    </div>
`;

        document.body.appendChild(overlay);
        _applyLyricsDataToOverlay(overlay, track, data);

        setTimeout(() => {
            overlay.classList.remove('translate-x-full');
            overlay.classList.add('translate-x-0');
        }, 10);

        if (btnBar) btnBar.classList.add('text-emerald-400');
    } catch (e) {
        console.error(e);
        if (typeof showToast === 'function') showToast("Error de conexión", "error");
        if (btnBar) btnBar.classList.remove('animate-pulse', 'text-emerald-400');
    } finally {
        window._lyricsOpening = false;
    }
}

async function saveLyricsFromButton(button) {
    const path = button?.dataset?.path;
    await saveLyrics(path);
}

async function saveLyrics(pathOrEncoded) {
    const container = document.getElementById('lyrics-text-container');
    const btn = document.getElementById('btn-save-lyrics');

    if (!container) return;
    const rawSynced = (lyricsSyncState && lyricsSyncState.rawSynced) ? lyricsSyncState.rawSynced : '';
    const plainFallback = (lyricsSyncState && lyricsSyncState.rawPlain) ? lyricsSyncState.rawPlain : container.innerText;
    const textToSend = (rawSynced || plainFallback || '').trim();
    if (!textToSend) {
        if (typeof showToast === 'function') showToast('No hay letra para guardar', 'warning');
        return;
    }

    const originalText = btn ? btn.innerHTML : '';
    if (btn) {
        btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Guardando...';
        btn.disabled = true;
    }

    try {
        let path = pathOrEncoded;
        try {
            const decoded = decodeURIComponent(pathOrEncoded);
            if (decoded !== pathOrEncoded) path = decoded;
        } catch (e) {}

        const authHeaders = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
            ? window.krakenAuth.headers()
            : {};

        const res = await fetch('/save_lyrics_to_file', {
            method: 'POST',
            headers: {
                ...authHeaders,
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                path: path,
                text: plainFallback || textToSend,
                synced_text: rawSynced || ''
            })
        });
        const d = await res.json();

        if (d.ok) {
            const msg = d.lrc_written
                ? '✅ ¡Guardado con sincronización (.lrc + archivo)!'
                : '✅ ¡Guardado! Ahora es parte del archivo.';
            if (typeof showToast === 'function') showToast(msg, 'success');

            if (btn) {
                btn.className = "w-full bg-emerald-500 text-black border border-emerald-500 py-2.5 rounded-xl font-bold text-xs flex items-center justify-center gap-2";
                btn.innerHTML = '<i class="fa-solid fa-check"></i> GUARDADO';
            }
            const badgeEl = document.getElementById('lyrics-source-badge');
            if (badgeEl) {
                badgeEl.textContent = d.lrc_written ? 'Archivo .LRC' : 'Incrustada';
                badgeEl.className = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/35';
            }
        } else {
            if (typeof showToast === 'function') showToast("❌ Error: " + (d.error || "Desconocido"), "error");
            if (btn) {
                btn.innerHTML = originalText;
                btn.disabled = false;
            }
        }
    } catch (e) {
        if (typeof showToast === 'function') showToast("Error de red", "error");
        if (btn) {
            btn.innerHTML = originalText;
            btn.disabled = false;
        }
    }
}

function updateHeartButton(isFav) {
    if (typeof currentTrackIndex !== 'undefined' && currentTrackIndex !== -1 && playerQueue[currentTrackIndex]) {
        actualizarVisuales(playerQueue[currentTrackIndex].path, isFav);
    }
}

// ============================================================================
// 2. GENERADOR NATIVO STORY CARD HD (CANVAS 2D 1080x1920 -> JPG)
// ============================================================================

const _storyState = {
    track: null,
    coverUrl: '/static/default_cover.jpg',
    coverImg: null,
    mode: 'cover', // 'cover' | 'lyrics'
    theme: 'blur', // 'blur' | 'oled' | 'neon'
    allLines: [],
    startIdx: 0,
    lineCount: 3,
    activeLineOffset: 1,
    isPlaying: false,
    progressRatio: 0,
    currentTimeLabel: '',
    durationLabel: '',
    accent: '#10b981',
    openSeq: 0
};

/** `true` solo si `track` es la canción que está cargada en el reproductor de audio. */
function _isTrackInPlayer(track) {
    const active = _getActiveAudioTrack();
    if (!track || !active) return false;
    if (track.path || active.path) return track.path === active.path;
    return Boolean(track.title) && track.title === active.title;
}

/** Color vivo dominante de la portada, aclarado para que se lea sobre fondo oscuro. */
function _accentFromCover(img) {
    const fallback = '#10b981';
    if (!img) return fallback;
    try {
        const c = document.createElement('canvas');
        c.width = c.height = 32;
        const cx = c.getContext('2d');
        cx.drawImage(img, 0, 0, 32, 32);
        const px = cx.getImageData(0, 0, 32, 32).data;
        const bins = {};
        for (let i = 0; i < px.length; i += 4) {
            const r = px[i], g = px[i + 1], b = px[i + 2];
            const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
            if (d < 40 || max < 60) continue;
            let h = max === r ? ((g - b) / d) % 6 : (max === g ? (b - r) / d + 2 : (r - g) / d + 4);
            h = Math.round(((h * 60 + 360) % 360) / 30) % 12;
            const bin = bins[h] || (bins[h] = { w: 0, x: 0, y: 0 });
            const w = d / 255;
            const rad = Math.atan2(Math.sqrt(3) * (g - b), 2 * r - g - b);
            bin.w += w; bin.x += Math.cos(rad) * w; bin.y += Math.sin(rad) * w;
        }
        const best = Object.values(bins).sort((a, b) => b.w - a.w)[0];
        if (!best || best.w < 4) return fallback;
        const hue = Math.round((Math.atan2(best.y, best.x) * 180 / Math.PI + 360) % 360);
        return `hsl(${hue}, 78%, 66%)`;
    } catch (_) {
        return fallback;
    }
}

function _loadImageWithFallback(url) {
    return new Promise((resolve) => {
        const tryUrl = (src, isFallback) => {
            const img = new Image();
            img.crossOrigin = 'anonymous';
            img.onload = () => resolve(img);
            img.onerror = () => {
                if (src.endsWith('?size=lg')) {
                    tryUrl(src.replace('?size=lg', ''), false);
                } else if (!isFallback && src !== '/static/default_cover.jpg') {
                    tryUrl('/static/default_cover.jpg', true);
                } else {
                    resolve(null);
                }
            };
            img.src = src;
        };
        tryUrl(url || '/static/default_cover.jpg', false);
    });
}

function _drawRoundedRect(ctx, x, y, w, h, r) {
    const rad = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.arcTo(x + w, y, x + w, y + h, rad);
    ctx.arcTo(x + w, y + h, x, y + h, rad);
    ctx.arcTo(x, y + h, x, y, rad);
    ctx.arcTo(x, y, x + w, y, rad);
    ctx.closePath();
}

function _wrapCanvasLines(ctx, text, maxWidth, maxLines = 4) {
    const words = String(text || '').trim().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    const lines = [];
    let current = '';

    for (const word of words) {
        const candidate = current ? `${current} ${word}` : word;
        if (ctx.measureText(candidate).width <= maxWidth) {
            current = candidate;
        } else {
            if (current) {
                lines.push(current);
                if (lines.length >= maxLines) break;
                current = word;
            } else {
                // Palabra larga suelta
                let cut = word;
                while (cut.length > 3 && ctx.measureText(cut + '…').width > maxWidth) {
                    cut = cut.slice(0, -1);
                }
                lines.push(cut + '…');
                if (lines.length >= maxLines) break;
                current = '';
            }
        }
    }
    if (current && lines.length < maxLines) {
        lines.push(current);
    } else if (current && lines.length === maxLines) {
        let last = lines[maxLines - 1];
        while (last.length > 3 && ctx.measureText(last + '…').width > maxWidth) {
            last = last.slice(0, -1);
        }
        lines[maxLines - 1] = last.replace(/[.,;:\s]+$/, '') + '…';
    }
    return lines;
}

function _drawImageCoverCrop(ctx, img, dx, dy, dw, dh) {
    if (!img || !img.width || !img.height) return;
    const iw = img.width;
    const ih = img.height;
    const scale = Math.max(dw / iw, dh / ih);
    const sw = dw / scale;
    const sh = dh / scale;
    const sx = (iw - sw) / 2;
    const sy = (ih - sh) / 2;
    ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
}

function _drawBlurredBackground(ctx, img, w, h) {
    ctx.fillStyle = '#07090f';
    ctx.fillRect(0, 0, w, h);
    if (!img) return;

    // Multi-pass downsample blur (funciona en iOS Safari, Android y Desktop aunque ctx.filter no aplique)
    const tmp = document.createElement('canvas');
    tmp.width = 54;
    tmp.height = 96;
    const tctx = tmp.getContext('2d');
    if (tctx) {
        tctx.imageSmoothingEnabled = true;
        tctx.imageSmoothingQuality = 'high';
        _drawImageCoverCrop(tctx, img, 0, 0, tmp.width, tmp.height);
        ctx.save();
        ctx.globalAlpha = 0.62;
        if (typeof ctx.filter === 'string') {
            ctx.filter = 'blur(26px)';
        }
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = 'high';
        ctx.drawImage(tmp, -60, -60, w + 120, h + 120);
        ctx.restore();
    }
}

function buildLyricWindowData(lines, centerIndex, maxLines = 5, linesBefore = 1) {
    if (!Array.isArray(lines) || !lines.length) {
        return { lines: [], activeIndex: 0 };
    }
    const normalized = lines
        .map(line => (typeof line === 'string' ? line : line?.text || '').trim())
        .filter(Boolean);
    if (!normalized.length) {
        return { lines: [], activeIndex: 0 };
    }
    const safeCenter = Math.max(0, Math.min(centerIndex, normalized.length - 1));
    let start = Math.max(0, safeCenter - Math.max(0, linesBefore));
    let end = Math.min(normalized.length, start + Math.max(1, maxLines));
    if (end - start < maxLines) {
        start = Math.max(0, end - maxLines);
    }
    return {
        lines: normalized.slice(start, end),
        activeIndex: Math.max(0, safeCenter - start)
    };
}

function getCurrentLyricSnapshot() {
    const track = (lyricsSyncState && lyricsSyncState.track) || _getActiveAudioTrack();
    if (!track) return null;

    const cover = _resolveTrackCoverUrl(track);
    if (lyricsSyncState && Array.isArray(lyricsSyncState.lines) && lyricsSyncState.lines.length) {
        const idx = Math.max(0, lyricsSyncState.currentIndex || 0);
        const allTexts = lyricsSyncState.lines.map(l => l.text).filter(Boolean);
        const excerpt = buildLyricWindowData(allTexts, idx, 3, 1);
        return {
            track,
            title: track.title,
            artist: track.artist,
            cover,
            allLines: allTexts,
            centerIndex: idx,
            current: excerpt.lines.join('\n'),
            currentLines: excerpt.lines,
            activeLineIndex: excerpt.activeIndex,
            timeLabel: `LYRICS ${_fmtLyricTime(audioElement?.currentTime || 0)}`
        };
    }

    const plainText = (lyricsSyncState && lyricsSyncState.rawPlain)
        || document.getElementById('lyrics-text-container')?.innerText
        || '';
    const plainLines = String(plainText).split(/\r?\n/).map(v => v.trim()).filter(Boolean);
    if (!plainLines.length) return null;

    const plainCenter = plainLines.length > 1 ? 1 : 0;
    const plainExcerpt = buildLyricWindowData(plainLines, plainCenter, 3, 1);
    return {
        track,
        title: track.title,
        artist: track.artist,
        cover,
        allLines: plainLines,
        centerIndex: plainCenter,
        current: plainExcerpt.lines.join('\n'),
        currentLines: plainExcerpt.lines,
        activeLineIndex: plainExcerpt.activeIndex,
        timeLabel: `LYRICS ${_fmtLyricTime(audioElement?.currentTime || 0)}`
    };
}

function renderStoryCardCanvas() {
    const canvas = document.getElementById('kraken-story-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const W = 1080;
    const H = 1920;
    const theme = _storyState.theme || 'blur';
    const isLyricsMode = _storyState.mode === 'lyrics';
    const track = _storyState.track || { title: 'Sin título', artist: 'Kraken Audio' };
    const title = track.title || 'Sin título';
    const artist = track.artist || 'Artista desconocido';
    const album = String(track.album || '').trim();
    const accentColor = theme === 'neon' ? '#e879f9' : (theme === 'blur' ? _storyState.accent : '#10b981');

    ctx.clearRect(0, 0, W, H);

    // 1. Fondo según estilo
    if (theme === 'oled') {
        ctx.fillStyle = '#030508';
        ctx.fillRect(0, 0, W, H);
        const rad = ctx.createRadialGradient(W * 0.5, H * 0.3, 60, W * 0.5, H * 0.35, 900);
        rad.addColorStop(0, 'rgba(16, 185, 129, 0.20)');
        rad.addColorStop(1, 'rgba(3, 5, 8, 0)');
        ctx.fillStyle = rad;
        ctx.fillRect(0, 0, W, H);
    } else if (theme === 'neon') {
        _drawBlurredBackground(ctx, _storyState.coverImg, W, H);
        const neonGrad = ctx.createLinearGradient(0, 0, W, H);
        neonGrad.addColorStop(0, 'rgba(88, 28, 135, 0.55)');
        neonGrad.addColorStop(0.5, 'rgba(6, 12, 22, 0.72)');
        neonGrad.addColorStop(1, 'rgba(16, 185, 129, 0.38)');
        ctx.fillStyle = neonGrad;
        ctx.fillRect(0, 0, W, H);
    } else {
        _drawBlurredBackground(ctx, _storyState.coverImg, W, H);
        const darkGrad = ctx.createLinearGradient(0, 0, 0, H);
        darkGrad.addColorStop(0, 'rgba(5, 8, 13, 0.45)');
        darkGrad.addColorStop(0.5, 'rgba(5, 8, 13, 0.68)');
        darkGrad.addColorStop(1, 'rgba(4, 6, 10, 0.94)');
        ctx.fillStyle = darkGrad;
        ctx.fillRect(0, 0, W, H);
    }

    // Sello superior
    ctx.save();
    ctx.font = '700 30px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = accentColor;
    ctx.fillText(_storyState.isPlaying ? 'SONANDO AHORA' : 'DESDE MI COLECCIÓN', W / 2, 148);
    ctx.restore();

    if (!isLyricsMode) {
        // ========== MODO PORTADA (CARÁTULA PROTAGONISTA) ==========
        const artSize = 720;
        const artX = (W - artSize) / 2;
        const artY = 260;

        ctx.save();
        ctx.shadowColor = 'rgba(0,0,0,0.75)';
        ctx.shadowBlur = 70;
        ctx.shadowOffsetY = 30;
        _drawRoundedRect(ctx, artX, artY, artSize, artSize, 42);
        ctx.fillStyle = '#0f172a';
        ctx.fill();
        ctx.restore();

        ctx.save();
        _drawRoundedRect(ctx, artX, artY, artSize, artSize, 42);
        ctx.clip();
        if (_storyState.coverImg) {
            _drawImageCoverCrop(ctx, _storyState.coverImg, artX, artY, artSize, artSize);
        } else {
            ctx.fillStyle = '#111827';
            ctx.fillRect(artX, artY, artSize, artSize);
        }
        ctx.restore();

        ctx.save();
        _drawRoundedRect(ctx, artX, artY, artSize, artSize, 42);
        ctx.lineWidth = 3;
        ctx.strokeStyle = 'rgba(255,255,255,0.16)';
        ctx.stroke();
        ctx.restore();

        // Título y artista
        ctx.textAlign = 'center';
        ctx.font = '900 64px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
        ctx.fillStyle = '#ffffff';
        const titleLines = _wrapCanvasLines(ctx, title, 860, 2);
        let textY = 1110;
        titleLines.forEach(line => {
            ctx.fillText(line, W / 2, textY);
            textY += 80;
        });

        ctx.font = '600 42px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
        ctx.fillStyle = accentColor;
        const artistLines = _wrapCanvasLines(ctx, artist, 820, 1);
        if (artistLines[0]) {
            ctx.fillText(artistLines[0], W / 2, textY + 18);
        }
        if (album && album.toLowerCase() !== title.toLowerCase()) {
            ctx.font = '500 34px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
            ctx.fillStyle = 'rgba(255,255,255,0.62)';
            const albumLines = _wrapCanvasLines(ctx, album, 820, 1);
            if (albumLines[0]) ctx.fillText(albumLines[0], W / 2, textY + 74);
        }
    } else {
        // ========== MODO LYRIC STORY ==========
        const cardX = 96;
        const cardY = 230;
        const cardW = W - 192;
        const cardH = 260;

        ctx.save();
        _drawRoundedRect(ctx, cardX, cardY, cardW, cardH, 32);
        ctx.fillStyle = 'rgba(10, 14, 22, 0.72)';
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = 'rgba(255,255,255,0.14)';
        ctx.stroke();
        ctx.restore();

        const thumbSize = 196;
        const thumbX = cardX + 32;
        const thumbY = cardY + 32;
        ctx.save();
        _drawRoundedRect(ctx, thumbX, thumbY, thumbSize, thumbSize, 22);
        ctx.clip();
        if (_storyState.coverImg) {
            _drawImageCoverCrop(ctx, _storyState.coverImg, thumbX, thumbY, thumbSize, thumbSize);
        } else {
            ctx.fillStyle = '#18181b';
            ctx.fillRect(thumbX, thumbY, thumbSize, thumbSize);
        }
        ctx.restore();

        ctx.save();
        ctx.textAlign = 'left';
        const metaX = thumbX + thumbSize + 32;
        const metaMaxW = cardX + cardW - metaX - 30;
        ctx.font = '800 44px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
        ctx.fillStyle = '#ffffff';
        const tLines = _wrapCanvasLines(ctx, title, metaMaxW, 2);
        let ty = thumbY + 64;
        tLines.forEach(l => {
            ctx.fillText(l, metaX, ty);
            ty += 52;
        });
        ctx.font = '600 32px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
        ctx.fillStyle = accentColor;
        const aLines = _wrapCanvasLines(ctx, artist, metaMaxW, 1);
        if (aLines[0]) ctx.fillText(aLines[0], metaX, ty + 14);
        ctx.restore();

        // Bloque principal de versos
        const boxX = 96;
        const boxY = 548;
        const boxW = W - 192;
        const boxH = 920;
        ctx.save();
        _drawRoundedRect(ctx, boxX, boxY, boxW, boxH, 38);
        ctx.fillStyle = theme === 'oled' ? 'rgba(18, 24, 38, 0.85)' : 'rgba(6, 9, 15, 0.72)';
        ctx.fill();
        ctx.lineWidth = 2.5;
        ctx.globalAlpha = 0.35;
        ctx.strokeStyle = accentColor;
        ctx.stroke();
        ctx.restore();

        const selectedVerses = _storyState.allLines.slice(
            _storyState.startIdx,
            _storyState.startIdx + _storyState.lineCount
        );
        const versesToDraw = selectedVerses.length ? selectedVerses : ['Esta canción no tiene letra disponible'];

        // Precalcular bloques de líneas envueltas
        ctx.textAlign = 'left';
        const textMaxW = boxW - 112;
        const layoutVerses = (scale) => versesToDraw.map((v, idx) => {
            const isActive = versesToDraw.length === 1 || idx === Math.min(_storyState.activeLineOffset, versesToDraw.length - 1);
            const size = Math.round((isActive ? 54 : 44) * scale);
            const font = `${isActive ? 800 : 600} ${size}px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;
            ctx.font = font;
            return { isActive, font, wrapped: _wrapCanvasLines(ctx, v, textMaxW, 14), lineHeight: Math.round(size * 1.3) };
        });
        const contentHeight = (list) => list.reduce((acc, b, idx) => acc + b.wrapped.length * b.lineHeight + (idx > 0 ? 34 : 0), 0);

        // El texto crece o se achica para ocupar el recuadro sin cortar versos
        let blocks = [];
        for (let scale = 1.35; scale >= 0.6; scale -= 0.05) {
            blocks = layoutVerses(scale);
            if (contentHeight(blocks) <= boxH - 150) break;
        }

        const totalContentH = contentHeight(blocks);
        let curY = boxY + Math.max(85, (boxH - totalContentH) / 2) + 46;

        blocks.forEach((b, idx) => {
            if (idx > 0) curY += 34;
            ctx.save();
            ctx.font = b.font;
            ctx.fillStyle = b.isActive ? '#ffffff' : 'rgba(228, 228, 231, 0.56)';
            if (b.isActive) {
                ctx.shadowColor = accentColor;
                ctx.shadowBlur = 16;
            }
            b.wrapped.forEach(line => {
                ctx.fillText(line, boxX + 56, curY);
                curY += b.lineHeight;
            });
            ctx.restore();
        });
    }

    // Barra de progreso y footer
    const barX = 128;
    const barW = W - 256;
    const barY = 1600;
    const ratio = Math.max(0.02, Math.min(1, Number(_storyState.progressRatio) || 0));

    // Solo la canción que está sonando tiene un minuto que mostrar
    if (_storyState.isPlaying) {
    ctx.save();
    _drawRoundedRect(ctx, barX, barY, barW, 12, 6);
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.fill();

    _drawRoundedRect(ctx, barX, barY, barW * ratio, 12, 6);
    ctx.fillStyle = accentColor;
    ctx.shadowColor = accentColor;
    ctx.shadowBlur = 18;
    ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.font = '600 26px ui-monospace, SFMono-Regular, Menlo, monospace';
    ctx.fillStyle = 'rgba(255,255,255,0.65)';
    ctx.textAlign = 'left';
    ctx.fillText(_storyState.currentTimeLabel, barX, barY + 52);
    ctx.textAlign = 'right';
    ctx.fillText(_storyState.durationLabel, barX + barW, barY + 52);
    ctx.restore();
    }

    ctx.save();
    ctx.textAlign = 'center';
    ctx.font = '700 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
    ctx.fillStyle = 'rgba(255,255,255,0.85)';
    ctx.fillText('🐙  KRAKEN MEDIA SERVER', W / 2, 1800);
    ctx.restore();

    _syncStoryVerseList();

    // Hint del fragmento actual
    const hint = document.getElementById('story-lyric-preview-hint');
    if (hint) {
        if (isLyricsMode && _storyState.allLines.length) {
            const first = _storyState.allLines[_storyState.startIdx] || '';
            hint.textContent = `Mostrando ${_storyState.startIdx + 1}–${Math.min(_storyState.allLines.length, _storyState.startIdx + _storyState.lineCount)} de ${_storyState.allLines.length}: "${first}"`;
        } else {
            hint.textContent = isLyricsMode ? 'Sin líneas disponibles' : '';
        }
    }
}

/** Lista de versos para elegir tocando desde cuál empieza la tarjeta. */
function _syncStoryVerseList() {
    const list = document.getElementById('story-verse-list');
    if (!list) return;
    const lines = _storyState.allLines;
    if (list._lines !== lines) {
        list._lines = lines;
        list.textContent = '';
        lines.forEach((text, idx) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = text;
            b.addEventListener('click', () => pickStoryVerse(idx));
            list.appendChild(b);
        });
    }
    list.classList.toggle('hidden', !lines.length);
    let first = null;
    Array.from(list.children).forEach((b, idx) => {
        const on = idx >= _storyState.startIdx && idx < _storyState.startIdx + _storyState.lineCount;
        b.className = `block w-full text-left px-2.5 py-2 rounded-lg text-xs truncate transition ${on ? 'bg-emerald-500/20 text-emerald-200 font-bold' : 'text-zinc-300 hover:bg-white/10'}`;
        if (on && !first) first = b;
    });
    if (first && (first.offsetTop < list.scrollTop || first.offsetTop + first.offsetHeight > list.scrollTop + list.clientHeight)) {
        list.scrollTop = Math.max(0, first.offsetTop - 8);
    }
}

function pickStoryVerse(idx) {
    const maxStart = Math.max(0, _storyState.allLines.length - _storyState.lineCount);
    _storyState.startIdx = Math.max(0, Math.min(maxStart, idx));
    _storyState.activeLineOffset = Math.max(0, idx - _storyState.startIdx);
    renderStoryCardCanvas();
}

function _syncStoryModalButtons() {
    const isLyrics = _storyState.mode === 'lyrics';
    const btnCover = document.getElementById('story-mode-cover');
    const btnLyrics = document.getElementById('story-mode-lyrics');
    const lyrCtrls = document.getElementById('story-lyrics-controls');

    if (btnCover) {
        btnCover.className = !isLyrics
            ? 'px-3 py-2 rounded-xl text-xs font-bold border transition bg-emerald-600 text-white border-emerald-500'
            : 'px-3 py-2 rounded-xl text-xs font-bold border transition bg-white/5 text-zinc-300 border-white/10 hover:bg-white/10';
    }
    if (btnLyrics) {
        btnLyrics.className = isLyrics
            ? 'px-3 py-2 rounded-xl text-xs font-bold border transition bg-emerald-600 text-white border-emerald-500'
            : 'px-3 py-2 rounded-xl text-xs font-bold border transition bg-white/5 text-zinc-300 border-white/10 hover:bg-white/10';
    }
    if (lyrCtrls) lyrCtrls.classList.toggle('hidden', !isLyrics);

    document.querySelectorAll('[data-story-theme]').forEach(b => {
        const active = b.dataset.storyTheme === _storyState.theme;
        b.className = active
            ? 'px-2 py-2 rounded-xl text-[11px] font-bold border transition bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
            : 'px-2 py-2 rounded-xl text-[11px] font-bold border transition bg-white/5 text-zinc-300 border-white/10 hover:bg-white/10';
    });

    document.querySelectorAll('[data-story-lines]').forEach(b => {
        const active = Number(b.dataset.storyLines) === _storyState.lineCount;
        b.className = active
            ? 'px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500 text-black'
            : 'px-2 py-0.5 rounded text-[10px] font-bold bg-white/10 text-zinc-300';
    });
}

async function _ensureStoryLyricsLoaded() {
    if (_storyState.allLines && _storyState.allLines.length) return;
    const track = _storyState.track;
    // La letra abierta en el panel solo sirve si es de esta misma canción
    const snap = getCurrentLyricSnapshot();
    const sameTrack = snap && snap.track && track && (snap.track === track || (track.path && snap.track.path === track.path));
    if (sameTrack && Array.isArray(snap.allLines) && snap.allLines.length) {
        _storyState.allLines = snap.allLines;
        _storyState.startIdx = Math.max(0, Math.min(snap.centerIndex - 1, snap.allLines.length - _storyState.lineCount));
        _storyState.activeLineOffset = Math.max(0, snap.centerIndex - _storyState.startIdx);
        return;
    }

    if (!track || !track.path) return;
    try {
        const safePath = _encodeMediaRelPath(track.path);
        const params = new URLSearchParams();
        if (track.artist) params.set('artist', track.artist);
        if (track.title) params.set('title', track.title);
        const res = await fetch(`/lyrics/${safePath}?${params.toString()}`);
        const data = await res.json();
        if (_storyState.track !== track) return;
        if (data && data.found) {
            const parsed = parseSyncedLyrics(data.synced_text || data.text || '');
            if (parsed.length) {
                _storyState.allLines = parsed.map(x => x.text).filter(Boolean);
                const now = (_storyState.isPlaying && typeof audioElement !== 'undefined' && audioElement) ? (audioElement.currentTime || 0) : 0;
                let center = 0;
                for (let i = 0; i < parsed.length; i++) {
                    if (parsed[i].time <= now) center = i;
                    else break;
                }
                _storyState.startIdx = Math.max(0, Math.min(center - 1, Math.max(0, _storyState.allLines.length - _storyState.lineCount)));
                _storyState.activeLineOffset = Math.max(0, center - _storyState.startIdx);
            } else {
                const plain = String(data.plain_text || data.text || '').split(/\r?\n/).map(v => v.trim()).filter(Boolean);
                _storyState.allLines = plain;
                _storyState.startIdx = 0;
                _storyState.activeLineOffset = 0;
            }
        }
    } catch (_) {}
}

async function openStoryCardModal(opts = {}) {
    const track = opts.track || _getActiveAudioTrack();
    if (!track) {
        if (typeof showToast === 'function') showToast('Reproduce una canción primero', 'warning');
        return;
    }

    const modal = document.getElementById('story-card-modal');
    if (!modal) return;

    // Portada grande: la normal (360 px) se veía borrosa al ampliarla en la tarjeta
    let coverUrl = opts.cover || _resolveTrackCoverUrl(track);
    if (coverUrl.startsWith('/caratula/') && !coverUrl.includes('?')) coverUrl += '?size=lg';
    const seq = ++_storyState.openSeq;
    _storyState.track = track;
    _storyState.coverUrl = coverUrl;
    _storyState.mode = opts.mode === 'lyrics' ? 'lyrics' : 'cover';
    _storyState.lineCount = opts.lineCount || 3;
    _storyState.allLines = Array.isArray(opts.allLines) ? opts.allLines : [];
    _storyState.startIdx = Number.isFinite(opts.startIdx) ? opts.startIdx : 0;
    _storyState.activeLineOffset = Number.isFinite(opts.activeLineOffset) ? opts.activeLineOffset : 1;

    const curSec = (typeof audioElement !== 'undefined' && audioElement && Number.isFinite(audioElement.currentTime)) ? audioElement.currentTime : 0;
    const durSec = (typeof audioElement !== 'undefined' && audioElement && Number.isFinite(audioElement.duration)) ? audioElement.duration : 0;
    _storyState.isPlaying = durSec > 0 && _isTrackInPlayer(track);
    _storyState.progressRatio = _storyState.isPlaying ? Math.min(1, curSec / durSec) : 0;
    _storyState.currentTimeLabel = _storyState.isPlaying ? _fmtLyricTime(curSec) : '';
    _storyState.durationLabel = _storyState.isPlaying ? _fmtLyricTime(durSec) : '';

    const subEl = document.getElementById('story-modal-subtitle');
    if (subEl) subEl.textContent = `${track.title || 'Canción'} — ${track.artist || 'Kraken'}`;

    _syncStoryModalButtons();
    modal.classList.remove('hidden');

    const coverImg = await _loadImageWithFallback(coverUrl);
    if (seq !== _storyState.openSeq) return; // se abrió otra tarjeta mientras cargaba esta
    _storyState.coverImg = coverImg;
    _storyState.accent = _accentFromCover(coverImg);
    if (_storyState.mode === 'lyrics') {
        await _ensureStoryLyricsLoaded();
        if (seq !== _storyState.openSeq) return;
    }
    renderStoryCardCanvas();
}

function closeStoryCardModal() {
    const modal = document.getElementById('story-card-modal');
    if (modal) modal.classList.add('hidden');
}

async function setStoryCardMode(mode) {
    _storyState.mode = mode === 'lyrics' ? 'lyrics' : 'cover';
    _syncStoryModalButtons();
    if (_storyState.mode === 'lyrics') {
        await _ensureStoryLyricsLoaded();
    }
    renderStoryCardCanvas();
}

function setStoryCardTheme(theme) {
    _storyState.theme = ['blur', 'oled', 'neon'].includes(theme) ? theme : 'blur';
    _syncStoryModalButtons();
    renderStoryCardCanvas();
}

function setStoryLyricLineCount(count) {
    _storyState.lineCount = Math.max(1, Math.min(4, Number(count) || 3));
    if (_storyState.startIdx + _storyState.lineCount > _storyState.allLines.length) {
        _storyState.startIdx = Math.max(0, _storyState.allLines.length - _storyState.lineCount);
    }
    _syncStoryModalButtons();
    renderStoryCardCanvas();
}

function shiftStoryLyricWindow(delta) {
    if (!_storyState.allLines.length) return;
    const maxStart = Math.max(0, _storyState.allLines.length - _storyState.lineCount);
    _storyState.startIdx = Math.max(0, Math.min(maxStart, _storyState.startIdx + delta));
    _storyState.activeLineOffset = _storyState.lineCount > 2 ? 1 : 0;
    renderStoryCardCanvas();
}

function _storyCanvasToJpgBlob() {
    return new Promise((resolve) => {
        const canvas = document.getElementById('kraken-story-canvas');
        if (!canvas) {
            resolve(null);
            return;
        }
        canvas.toBlob(blob => resolve(blob), 'image/jpeg', 0.94);
    });
}

async function downloadStoryCardJpg() {
    const blob = await _storyCanvasToJpgBlob();
    if (!blob) {
        if (typeof showToast === 'function') showToast('No se pudo generar el JPG', 'error');
        return;
    }
    const safeName = (_storyState.track?.title || 'track').replace(/[^\w\-]+/g, '_').slice(0, 40);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Kraken_Story_${safeName}_${Date.now()}.jpg`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
    if (typeof showToast === 'function') showToast('✨ ¡Historia JPG (1080×1920) descargada!', 'success');
}

async function shareStoryCardJpg() {
    const safeName = (_storyState.track?.title || 'track').replace(/[^\w\-]+/g, '_').slice(0, 40);
    const shareTitle = `${_storyState.track?.title || 'Canción'} — Kraken`;
    const shareText = `${_storyState.isPlaying ? 'Escuchando ' : ''}"${_storyState.track?.title || ''}" de ${_storyState.track?.artist || 'Kraken'}`;
    const fileName = `Kraken_Story_${safeName}.jpg`;

    const nativeBridge = window.KrakenMobile || window.KrakenTV;
    if (nativeBridge && typeof nativeBridge.shareImageBase64 === 'function') {
        const canvas = document.getElementById('kraken-story-canvas');
        if (canvas) {
            try {
                const dataUrl = canvas.toDataURL('image/jpeg', 0.94);
                if (nativeBridge.shareImageBase64(dataUrl, fileName, shareTitle, shareText)) return;
            } catch (_) {}
        }
    }

    const blob = await _storyCanvasToJpgBlob();
    if (!blob) {
        if (typeof showToast === 'function') showToast('No se pudo generar el JPG', 'error');
        return;
    }
    const file = new File([blob], fileName, { type: 'image/jpeg' });

    if (navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
        try {
            await navigator.share({
                files: [file],
                title: shareTitle,
                text: shareText
            });
            return;
        } catch (err) {
            if (err && err.name === 'AbortError') return;
        }
    }
    // Fallback en PC / navegadores sin file share
    await downloadStoryCardJpg();
}

function generarTarjeta() {
    const track = _getActiveAudioTrack();
    openStoryCardModal({ track, mode: 'cover' });
}

function generarTarjetaLyric(payload) {
    const track = payload?.track || _getActiveAudioTrack() || {
        title: payload?.title || 'Sin título',
        artist: payload?.artist || 'Artista desconocido',
        path: ''
    };
    const lines = Array.isArray(payload?.allLines)
        ? payload.allLines
        : (Array.isArray(payload?.currentLines) ? payload.currentLines : []);
    const centerIdx = Number.isFinite(payload?.centerIndex) ? payload.centerIndex : 1;
    const lineCount = 3;
    const startIdx = Math.max(0, Math.min(centerIdx - 1, Math.max(0, lines.length - lineCount)));
    openStoryCardModal({
        track,
        cover: payload?.cover || _resolveTrackCoverUrl(track),
        mode: 'lyrics',
        allLines: lines,
        startIdx,
        lineCount,
        activeLineOffset: Math.max(0, centerIdx - startIdx)
    });
}

function shareCurrentLyricCard() {
    const snap = getCurrentLyricSnapshot();
    if (!snap || !snap.current) {
        const track = (lyricsSyncState && lyricsSyncState.track) || _getActiveAudioTrack();
        if (track) {
            openStoryCardModal({ track, mode: 'cover' });
        } else if (typeof showToast === 'function') {
            showToast('No hay canción activa para crear historia', 'warning');
        }
        return;
    }
    generarTarjetaLyric(snap);
}

// ============================================================================
// 3. SECURE EPHEMERAL SHARE MODAL & CONTROLLER (/share/<token>)
// ============================================================================

window._pendingShareTrack = null;

function switchShareModalTab(tab) {
    const mode = tab === 'list' ? 'list' : 'create';
    const createPanel = document.getElementById('share-panel-create');
    const listPanel = document.getElementById('share-panel-list');
    const createBtn = document.getElementById('share-tab-create');
    const listBtn = document.getElementById('share-tab-list');

    if (createPanel) createPanel.classList.toggle('hidden', mode !== 'create');
    if (listPanel) listPanel.classList.toggle('hidden', mode !== 'list');

    const activeCls = 'flex-1 px-2.5 py-2 rounded-lg text-[11px] font-bold transition bg-emerald-600 text-white shadow';
    const inactiveCls = 'flex-1 px-2.5 py-2 rounded-lg text-[11px] font-bold transition text-zinc-300 hover:text-white hover:bg-white/5';
    if (createBtn) createBtn.className = mode === 'create' ? activeCls : inactiveCls;
    if (listBtn) listBtn.className = mode === 'list' ? activeCls : inactiveCls;

    if (mode === 'list') {
        loadActiveShareLinks();
    }
}

function openStoryFromShareModal() {
    const track = window._pendingShareTrack || _getActiveAudioTrack();
    closeShareModal();
    openStoryCardModal({ track, mode: 'cover' });
}

function _isVideoShareTrack(track) {
    if (!track) return false;
    const t = String(track.type || track.media_type || '').toLowerCase();
    if (t === 'video') return true;
    const p = String(track.path || track.rel_path || track.filename || '').toLowerCase();
    return /\.(mp4|mkv|webm|m4v|mov|avi)$/.test(p);
}

function openShareModal(trackOrPath) {
    let track = null;
    if (trackOrPath && typeof trackOrPath === 'object') {
        track = trackOrPath;
    } else if (typeof trackOrPath === 'string') {
        if (typeof libData !== 'undefined' && libData && Array.isArray(libData.files)) {
            track = libData.files.find(f => f.path === trackOrPath);
        }
        if (!track) {
            track = { path: trackOrPath, title: trackOrPath.split('/').pop().replace(/\.[^/.]+$/, ''), artist: 'Kraken Audio' };
        }
    } else {
        track = _getActiveAudioTrack();
    }

    if (!track || (!track.path && !track.id)) {
        if (typeof showToast === 'function') {
            showToast('Selecciona o reproduce un archivo para compartir', 'warning');
        }
        return;
    }

    window._pendingShareTrack = track;
    const isVid = _isVideoShareTrack(track);

    const modal = document.getElementById('share-modal');
    if (!modal) return;

    const titleEl = document.getElementById('share-modal-title');
    const artistEl = document.getElementById('share-modal-artist');
    const coverEl = document.getElementById('share-modal-cover');
    const storyTab = document.getElementById('share-tab-story');

    if (storyTab) storyTab.classList.toggle('hidden', isVid);
    if (titleEl) titleEl.textContent = (isVid ? (track.tmdb_title || track.title || track.filename) : (track.title || track.filename)) || 'Archivo Multimedia';
    if (artistEl) {
        artistEl.textContent = isVid
            ? (track.folder || (track.tmdb_year ? `Cine · ${track.tmdb_year}` : 'Kraken Cine'))
            : (track.artist || 'Kraken');
    }
    if (coverEl) {
        coverEl.className = isVid
            ? 'w-12 h-16 rounded-lg object-cover bg-zinc-800 shrink-0'
            : 'w-12 h-12 rounded-lg object-cover bg-zinc-800 shrink-0';
        coverEl.src = _resolveTrackCoverUrl(track);
    }

    const resultBox = document.getElementById('share-result-box');
    if (resultBox) resultBox.classList.add('hidden');
    const qrBox = document.getElementById('share-result-qr');
    if (qrBox) {
        qrBox.innerHTML = '';
        qrBox.classList.add('hidden');
    }
    const qrHint = document.getElementById('share-qr-hint');
    if (qrHint) qrHint.textContent = '';

    const btnDo = document.getElementById('btn-do-share');
    if (btnDo) {
        btnDo.disabled = false;
        btnDo.innerHTML = '<i class="fa-solid fa-link"></i> Generar Enlace Temporal';
    }

    switchShareModalTab('create');
    modal.classList.remove('hidden');
}

function closeShareModal() {
    const modal = document.getElementById('share-modal');
    if (modal) modal.classList.add('hidden');
    window._pendingShareTrack = null;
}

function _getShareAuthHeaders(includeJson = false) {
    const hdrs = Object.assign(
        includeJson ? { 'Content-Type': 'application/json' } : {},
        (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {}
    );
    const tok = (window.krakenAuth && typeof window.krakenAuth.getToken === 'function' ? window.krakenAuth.getToken() : '') || localStorage.getItem('kraken_auth_token') || '';
    if (tok && !hdrs['Authorization']) {
        hdrs['Authorization'] = 'Bearer ' + tok;
    }
    return hdrs;
}

async function submitCreateShareLink() {
    const track = window._pendingShareTrack;
    if (!track) return;

    const durationSelect = document.getElementById('share-modal-duration');
    const hours = parseFloat(durationSelect ? durationSelect.value : '24') || 24;

    const btn = document.getElementById('btn-do-share');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generando Enlace Cifrado...';
    }

    try {
        const payload = {
            expires_in_hours: hours,
            media_id: track.id || undefined,
            path: track.path || undefined
        };

        const res = await fetch('/api/share/create', {
            method: 'POST',
            headers: _getShareAuthHeaders(true),
            body: JSON.stringify(payload)
        });

        const data = await res.json();
        if (data.ok && data.share_url) {
            const urlInput = document.getElementById('share-result-url');
            if (urlInput) urlInput.value = data.share_url;

            const expDate = new Date(data.expires_at * 1000);
            const expLabel = document.getElementById('share-expiry-label');
            if (expLabel) {
                expLabel.textContent = `Válido hasta: ${expDate.toLocaleDateString()} ${expDate.toLocaleTimeString()}`;
            }

            const qrBox = document.getElementById('share-result-qr');
            const qrHint = document.getElementById('share-qr-hint');
            if (qrBox && typeof QRCode !== 'undefined') {
                qrBox.innerHTML = '';
                try {
                    new QRCode(qrBox, {
                        text: data.share_url,
                        width: 132,
                        height: 132,
                        colorDark: '#05070b',
                        colorLight: '#ffffff'
                    });
                    qrBox.classList.remove('hidden');
                    if (qrHint) qrHint.textContent = data.media_type === 'video' ? 'Escanea con otro celular para ver en Cine Share' : 'Escanea con otro celular para escuchar directo';
                } catch (_) {}
            }

            const nativeBtnWrap = document.getElementById('share-native-share-btn-wrap');
            if (nativeBtnWrap) {
                const nativeBridge = window.KrakenMobile || window.KrakenTV;
                const canNativeShare = Boolean(navigator.share || (nativeBridge && typeof nativeBridge.shareText === 'function'));
                nativeBtnWrap.classList.toggle('hidden', !canNativeShare);
            }

            const resultBox = document.getElementById('share-result-box');
            if (resultBox) resultBox.classList.remove('hidden');

            if (btn) btn.innerHTML = '<i class="fa-solid fa-check"></i> Enlace Listo';
            copyShareResultUrl();
        } else {
            if (typeof showToast === 'function') showToast(data.error || 'Error generando enlace', 'error');
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = '<i class="fa-solid fa-link"></i> Reintentar';
            }
        }
    } catch (e) {
        console.error('Error creating share link:', e);
        if (typeof showToast === 'function') showToast('Error al contactar con el servidor', 'error');
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-link"></i> Reintentar';
        }
    }
}

async function loadActiveShareLinks() {
    const container = document.getElementById('share-active-list-container');
    if (!container) return;
    container.innerHTML = '<div class="py-6 text-center text-xs text-zinc-400"><i class="fa-solid fa-spinner fa-spin text-emerald-400 mr-1.5"></i>Cargando enlaces...</div>';

    try {
        const res = await fetch('/api/share/list', {
            headers: _getShareAuthHeaders(false)
        });
        const data = await res.json();
        const items = Array.isArray(data.items) ? data.items : [];
        if (!items.length) {
            container.innerHTML = '<div class="py-8 text-center text-xs text-zinc-500">Aún no has creado enlaces compartidos.</div>';
            return;
        }

        container.innerHTML = items.map(it => {
            const exp = new Date((it.expires_at || 0) * 1000);
            const statusBadge = it.is_expired
                ? '<span class="px-1.5 py-0.5 rounded bg-red-500/15 border border-red-500/30 text-red-300 text-[9px] font-bold">Expirado</span>'
                : '<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-[9px] font-bold">Activo</span>';
            const encUrl = encodeURIComponent(it.share_url || '');
            const encTok = encodeURIComponent(it.token || '');
            const kindIcon = String(it.media_type || '').toLowerCase() === 'video' ? '🎬' : '🎵';
            const epTag = it.episode_label ? ` · ${escapeHtml(it.episode_label)}` : '';
            return `
                <div class="p-3 rounded-xl bg-black/45 border border-white/10 text-left space-y-2">
                    <div class="flex items-start justify-between gap-2">
                        <div class="min-w-0">
                            <div class="text-xs font-bold text-white truncate">${kindIcon} ${escapeHtml(it.title || 'Archivo')}${epTag}</div>
                            <div class="text-[10px] text-zinc-400 truncate">${escapeHtml(it.artist || '')} · 👁️ ${Number(it.views_count || 0)} · Expira ${exp.toLocaleDateString()}</div>
                        </div>
                        ${statusBadge}
                    </div>
                    <div class="flex items-center gap-1.5">
                        <button type="button" onclick="copyShareUrlDirect(decodeURIComponent('${encUrl}'))"
                            class="flex-1 py-1.5 rounded-lg bg-emerald-600/25 hover:bg-emerald-600/45 border border-emerald-500/30 text-emerald-300 text-[10px] font-bold transition">
                            <i class="fa-regular fa-copy mr-1"></i>Copiar enlace
                        </button>
                        <button type="button" onclick="revokeShareLink(decodeURIComponent('${encTok}'))"
                            class="px-3 py-1.5 rounded-lg bg-red-600/20 hover:bg-red-600/40 border border-red-500/30 text-red-300 text-[10px] font-bold transition">
                            <i class="fa-solid fa-trash-can mr-1"></i>Revocar
                        </button>
                    </div>
                </div>
            `;
        }).join('');
    } catch (e) {
        container.innerHTML = '<div class="py-6 text-center text-xs text-red-400">No se pudieron cargar los enlaces.</div>';
    }
}

async function copyShareUrlDirect(url) {
    if (!url) return;
    try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(url);
            if (typeof showToast === 'function') showToast('¡Enlace copiado!', 'success');
            return;
        }
    } catch (_) {}
    const tmp = document.createElement('input');
    tmp.value = url;
    document.body.appendChild(tmp);
    tmp.select();
    try { document.execCommand('copy'); } catch (_) {}
    tmp.remove();
    if (typeof showToast === 'function') showToast('¡Enlace copiado!', 'success');
}

async function revokeShareLink(token) {
    if (!token) return;
    try {
        const res = await fetch(`/api/share/${encodeURIComponent(token)}`, {
            method: 'DELETE',
            headers: _getShareAuthHeaders(false)
        });
        const data = await res.json();
        if (data.ok) {
            if (typeof showToast === 'function') showToast('Enlace revocado', 'info');
            loadActiveShareLinks();
        }
    } catch (e) {
        if (typeof showToast === 'function') showToast('Error revocando enlace', 'error');
    }
}

function copyShareResultUrl() {
    const urlInput = document.getElementById('share-result-url');
    if (!urlInput || !urlInput.value) return;

    const copyText = document.getElementById('share-copy-text');
    const copyIcon = document.getElementById('share-copy-icon');

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(urlInput.value).then(() => {
            if (copyText) copyText.textContent = '¡Copiado!';
            if (copyIcon) copyIcon.className = 'fa-solid fa-check';
            if (typeof showToast === 'function') {
                showToast('¡Enlace seguro copiado al portapapeles!', 'success');
            }
            setTimeout(() => {
                if (copyText) copyText.textContent = 'Copiar';
                if (copyIcon) copyIcon.className = 'fa-regular fa-copy';
            }, 2500);
        }).catch(() => fallbackCopy(urlInput, copyText, copyIcon));
    } else {
        fallbackCopy(urlInput, copyText, copyIcon);
    }
}

function fallbackCopy(input, textEl, iconEl) {
    input.select();
    input.setSelectionRange(0, 99999);
    try {
        document.execCommand('copy');
        if (textEl) textEl.textContent = '¡Copiado!';
        if (iconEl) iconEl.className = 'fa-solid fa-check';
        if (typeof showToast === 'function') showToast('¡Enlace copiado!', 'success');
        setTimeout(() => {
            if (textEl) textEl.textContent = 'Copiar';
            if (iconEl) iconEl.className = 'fa-regular fa-copy';
        }, 2500);
    } catch (e) {}
}

function nativeShareUrl() {
    const urlInput = document.getElementById('share-result-url');
    const track = window._pendingShareTrack;
    if (!urlInput || !urlInput.value) return;

    const isVid = _isVideoShareTrack(track);
    const title = track?.title || 'Compartido desde Kraken';
    const text = isVid ? `Mira "${track?.title || 'este video'}" en Kraken Cine:` : `Escucha "${track?.title || 'esta canción'}" en Kraken:`;
    const nativeBridge = window.KrakenMobile || window.KrakenTV;
    if (nativeBridge && typeof nativeBridge.shareText === 'function') {
        try {
            if (nativeBridge.shareText(title, text, urlInput.value)) return;
        } catch (_) {}
    }

    if (navigator.share) {
        navigator.share({
            title,
            text,
            url: urlInput.value
        }).catch(() => {});
    }
}
