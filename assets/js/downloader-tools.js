/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — downloader-tools.js
 * Descargador multimedia (YouTube/Spotify), historial, estadísticas, escáner de duplicados, reescaneo de biblioteca, favoritos y notificaciones.
 * ============================================================================
 */

function switchDownloaderTab(tab) {
    const mode = (tab === 'spotify' || tab === 'history' || tab === 'party') ? tab : 'downloader';
    const dlPanel = document.getElementById('dl-panel-downloader');
    const spPanel = document.getElementById('dl-panel-spotify');
    const hiPanel = document.getElementById('dl-panel-history');
    const ptPanel = document.getElementById('dl-panel-party');
    const dlBtn = document.getElementById('dl-tab-downloader');
    const spBtn = document.getElementById('dl-tab-spotify');
    const hiBtn = document.getElementById('dl-tab-history');
    const ptBtn = document.getElementById('dl-tab-party');

    if (dlPanel) dlPanel.classList.toggle('hidden', mode !== 'downloader');
    if (spPanel) spPanel.classList.toggle('hidden', mode !== 'spotify');
    if (hiPanel) hiPanel.classList.toggle('hidden', mode !== 'history');
    if (ptPanel) ptPanel.classList.toggle('hidden', mode !== 'party');

    const activeCls = 'dl-tab is-active';
    const inactiveCls = 'dl-tab';

    if (dlBtn) dlBtn.className = (mode === 'downloader') ? activeCls : inactiveCls;
    if (spBtn) spBtn.className = (mode === 'spotify') ? activeCls : inactiveCls;
    if (hiBtn) hiBtn.className = (mode === 'history') ? activeCls : inactiveCls;
    if (ptBtn) ptBtn.className = (mode === 'party') ? activeCls : inactiveCls;

    if (mode === 'downloader') {
        if (typeof loadDownloaderFolders === 'function') loadDownloaderFolders();
        if (typeof syncSpotifyApiConnectionBadge === 'function') syncSpotifyApiConnectionBadge();
    } else if (mode === 'spotify' && typeof syncSpotifyApiConnectionBadge === 'function') {
        syncSpotifyApiConnectionBadge();
    } else if (mode === 'history' && typeof cargarHistorial === 'function') {
        cargarHistorial();
    } else if (mode === 'party' && typeof cargarHistorialFiesta === 'function') {
        cargarHistorialFiesta();
    }
}

function saveDownloaderQualityPref(val) {
    if (!val) return;
    try { localStorage.setItem('kraken_dl_quality', val); } catch (_) {}
}

function _isAudioQualityOption(val) {
    const v = String(val || '').toLowerCase();
    return v.startsWith('m4a') || v.startsWith('mp3') || v === 'audio';
}

function syncDownloaderQualityPref(forceAudioIfVideo = false) {
    const sel = document.getElementById('dl-quality');
    if (!sel) return;
    try {
        if (!localStorage.getItem('kraken_dl_m4a_default_v1')) {
            const oldQ = localStorage.getItem('kraken_dl_quality');
            if (!oldQ || oldQ === 'mp3_320') localStorage.setItem('kraken_dl_quality', 'm4a_native');
            const oldA = localStorage.getItem('kraken_dl_audio_quality');
            if (!oldA || oldA === 'mp3_320') localStorage.setItem('kraken_dl_audio_quality', 'm4a_native');
            localStorage.setItem('kraken_dl_m4a_default_v1', '1');
        }
        const saved = localStorage.getItem('kraken_dl_quality');
        if (saved && Array.from(sel.options).some(o => o.value === saved)) {
            sel.value = saved;
        }
    } catch (_) {}
    if (forceAudioIfVideo && !_isAudioQualityOption(sel.value)) {
        let fallbackAudio = 'm4a_native';
        try {
            const savedAudio = localStorage.getItem('kraken_dl_audio_quality');
            if (savedAudio && Array.from(sel.options).some(o => o.value === savedAudio)) {
                fallbackAudio = savedAudio;
            }
        } catch (_) {}
        sel.value = fallbackAudio;
    }
    if (_isAudioQualityOption(sel.value)) {
        try { localStorage.setItem('kraken_dl_audio_quality', sel.value); } catch (_) {}
    }
}

function saveDownloaderFolderPref(val) {
    try { localStorage.setItem('kraken_dl_target_folder', String(val || '')); } catch (_) {}
}

async function loadDownloaderFolders(preferredOverride = null) {
    const sel = document.getElementById('dl-target-folder');
    if (!sel) return;
    let folders = [];
    try {
        const res = await fetch('/api/download/folders');
        const data = await res.json();
        if (data && Array.isArray(data.folders)) {
            folders = data.folders;
        }
    } catch (_) {
        if (typeof libData !== 'undefined' && Array.isArray(libData.folders)) {
            folders = libData.folders.slice();
        }
    }

    let savedPref = '';
    if (preferredOverride !== null && preferredOverride !== undefined) {
        savedPref = String(preferredOverride);
    } else {
        try { savedPref = localStorage.getItem('kraken_dl_target_folder') || ''; } catch (_) {}
    }

    sel.innerHTML = '';
    const rootOpt = document.createElement('option');
    rootOpt.value = '';
    rootOpt.textContent = 'Raíz (Kraken Media)';
    sel.appendChild(rootOpt);

    const seen = new Set(['']);
    folders.forEach(folder => {
        const clean = String(folder || '').trim();
        if (!clean || seen.has(clean)) return;
        seen.add(clean);
        const opt = document.createElement('option');
        opt.value = clean;
        opt.textContent = clean;
        sel.appendChild(opt);
    });

    if (savedPref && seen.has(savedPref)) {
        sel.value = savedPref;
    } else {
        sel.value = '';
    }
}

async function createDownloaderFolder() {
    const sel = document.getElementById('dl-target-folder');
    const cur = sel ? String(sel.value || '').trim() : '';
    const suggested = cur ? `${cur}/` : 'Musica/';
    const rawName = prompt('Nombre de la subcarpeta dentro de Kraken Media (ej. Musica/Metal):', suggested);
    if (rawName === null) return;
    const cleanName = String(rawName || '').trim().replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
    if (!cleanName) return;

    if (!ensureAdmin()) return;

    try {
        const res = await fetch('/crear_carpeta', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: cleanName })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            clearPinIfInvalid(data && data.error);
            showToast((data && data.error) || 'No se pudo crear la carpeta destino', 'error');
            return;
        }
        const finalFolder = data.folder || cleanName;
        saveDownloaderFolderPref(finalFolder);
        await loadDownloaderFolders(finalFolder);
        showToast(`Carpeta lista: ${finalFolder}`, 'success');
    } catch (e) {
        showToast('Error creando carpeta destino', 'error');
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        syncDownloaderQualityPref(false);
        loadDownloaderFolders();
    });
} else {
    syncDownloaderQualityPref(false);
    loadDownloaderFolders();
}

/**
 * `analizarClipboard()`
 * Pega automáticamente el enlace del portapapeles en el buscador de descargas y lo analiza.
 */
async function analizarClipboard() { try { const t = await navigator.clipboard.readText(); if (t) { document.getElementById('url-input').value = t; analizar(); } } catch (e) { showToast('El navegador no dejó leer el portapapeles. Pega el enlace en el cuadro.', 'info'); document.getElementById('url-input')?.focus(); } }
async function syncSpotifyApiConnectionBadge(forceRefresh = false) {
    const targets = [
        document.getElementById('dl-url-spotify-api-badge'),
        document.getElementById('dl-spotify-api-badge'),
        document.getElementById('user-spotify-api-badge')
    ].filter(Boolean);
    if (!targets.length) return;

    const now = Date.now();
    let status = (!forceRefresh && window._spStatusCache && (now - window._spStatusCache.ts < 30000))
        ? window._spStatusCache.data
        : null;

    if (!status) {
        try {
            const hdrs = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
                ? window.krakenAuth.headers()
                : {};
            const res = await fetch('/api/setup/status', { headers: hdrs });
            if (res.ok) {
                status = await res.json();
                window._spStatusCache = { ts: now, data: status };
            }
        } catch (_) {}
    }
    if (!status) return;

    let label = 'Modo Público (máx. 100)';
    let cls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-zinc-700/60 border border-white/10 text-zinc-300';
    if (status.has_spotify_api && status.has_spotify_oauth) {
        label = 'Spotify API Conectada ✓';
        cls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 border border-emerald-500/35 text-emerald-300';
    } else if (status.has_spotify_api) {
        label = 'Spotify API (Falta OAuth)';
        cls = 'px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 border border-amber-500/35 text-amber-300';
    }

    targets.forEach(el => {
        el.textContent = label;
        el.className = cls;
    });
}
window.syncSpotifyApiConnectionBadge = syncSpotifyApiConnectionBadge;

function _buildSpotifyCap100NoteHtml(data) {
    if (!data || !data.possibly_truncated_100) return '';
    let cap100Message = 'Los enlaces públicos de Spotify muestran hasta <strong>100 canciones</strong> sin API. Para listas más grandes, configura <strong>Spotify Web API</strong> en <em>Configuración → Servidor</em> o pega la lista en texto / CSV abajo.';
    let boxCls = 'px-3 py-2.5 rounded-lg bg-amber-950/35 border border-amber-500/35 text-[11px] text-amber-300 flex items-start gap-2 leading-relaxed';
    let iconCls = 'fa-solid fa-circle-info text-amber-400 shrink-0 mt-0.5';

    if (data.spotify_api_note === 'foreign_playlist') {
        const totalHintVal = Number(data.spotify_total_hint || 0);
        const totalHintTxt = totalHintVal > 100 ? ` de <strong>${totalHintVal}</strong>` : '';
        const ownerTxt = escapeHtml(data.spotify_owner_name || 'otro usuario');
        boxCls = 'px-3 py-2.5 rounded-lg bg-cyan-950/35 border border-cyan-500/35 text-[11px] text-cyan-200 flex items-start gap-2 leading-relaxed';
        iconCls = 'fa-brands fa-spotify text-emerald-400 shrink-0 mt-0.5 text-sm';
        cap100Message = `<strong>Spotify API Conectada ✓</strong> · Se leyeron las primeras <strong>100</strong> canciones${totalHintTxt} porque esta playlist pertenece a <strong>${ownerTxt}</strong> y Spotify (Feb 2026) limita la lectura API &gt;100 en Development Mode a playlists propias o colaborativas.<br>💡 <strong>Cómo leerla completa en segundos:</strong> en la app de Spotify toca <strong>⋯ → Agregar a otra playlist → Nueva playlist</strong> y pega ese link (al ser tuya cargará completa vía API), o en PC usa <code>Ctrl+A → Ctrl+C</code> y pega las canciones abajo.`;
    } else if (data.spotify_api_note === 'needs_oauth') {
        cap100Message = 'Tus claves de Spotify están guardadas, pero Spotify 2026 requiere autorizar tu cuenta una vez: ve a <em>Configuración → Servidor → APIs Externas</em> y pulsa <strong>"Conectar Cuenta de Spotify"</strong> (o pega texto/CSV abajo).';
    } else if (data.spotify_api_note === 'api_forbidden') {
        cap100Message = 'Spotify rechazó la lectura API (401/403). Verifica en Spotify Developer Dashboard que la app tenga tu usuario agregado en <em>User Management</em> (y Premium activo en Development Mode) o reconecta OAuth en <em>Configuración → Servidor</em>.';
    }
    return `
        <div class="${boxCls}">
            <i class="${iconCls}"></i>
            <span>${cap100Message}</span>
        </div>`;
}

/**
 * `analizar()`
 * Envía una URL o búsqueda (YouTube/Spotify) a `/analizar` para listar las pistas descargables.
 */
async function analizar() {
    const urlEl = document.getElementById('url-input');
    const url = urlEl ? urlEl.value.trim() : '';
    if (!url) return;

    syncDownloaderQualityPref(false);
    loadDownloaderFolders();
    const seq = (window._dlAnalyzeSeq = (window._dlAnalyzeSeq || 0) + 1);
    const goBtn = document.getElementById('btn-dl-analyze');
    if (goBtn) { goBtn.disabled = true; goBtn.textContent = 'Analizando…'; }
    downloadList = [];
    selectedDownloadIndices = new Set();
    _syncDownloadSelectionUI();
    const searchEl = document.getElementById('dl-search');
    if (searchEl) searchEl.value = '';
    document.getElementById('download-area').classList.remove('hidden');
    document.getElementById('download-list').innerHTML = '<div class="dl-empty"><i class="fa-solid fa-spinner fa-spin"></i><p>Buscando qué hay en el enlace…</p></div>';

    const sumEl = document.getElementById('dl-summary-badges');
    if (sumEl) sumEl.innerText = '';
    const noteEl = document.getElementById('dl-spotify-note');
    if (noteEl) {
        noteEl.classList.add('hidden');
        noteEl.innerHTML = '';
    }

    const chkAll = document.getElementById('check-all');
    if (chkAll) chkAll.checked = false;

    try {
        const res = await fetch('/analizar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url })
        });

        const data = await res.json();
        if (seq !== window._dlAnalyzeSeq) return;
        downloadList = Array.isArray(data.entries) ? data.entries : [];

        // Limpiar selección previa y paginación
        selectedDownloadIndices = new Set();
        currentLoadedCount = 20;
        // Un solo resultado que aún no está: ya queda listo para descargar
        if (downloadList.length === 1 && !downloadList[0].in_library && !downloadList[0].is_downloaded) selectedDownloadIndices.add(0);

        if (sumEl) {
            const total = downloadList.length;
            const owned = downloadList.filter(e => e.in_library || e.is_downloaded).length;
            const pending = total - owned;
            const dupCount = downloadList.filter(e => e.is_duplicate_in_list).length;
            const uniqueOwned = downloadList.filter(e => (e.in_library || e.is_downloaded) && !e.is_duplicate_in_list).length;
            const uniquePending = downloadList.filter(e => !e.in_library && !e.is_downloaded && !e.is_duplicate_in_list).length;
            let sumTxt = '';
            if (total > 0) {
                sumTxt = dupCount > 0
                    ? `${uniquePending} faltantes · ${uniqueOwned} ya en Kraken · ${dupCount} repetidas`
                    : `${pending} faltantes · ${owned} ya en Kraken`;
                if (data.spotify_api_used) {
                    sumTxt += ' · Spotify API ✓';
                }
            }
            sumEl.innerText = sumTxt;
        }

        if (noteEl) {
            const capHtml = _buildSpotifyCap100NoteHtml(data);
            if (capHtml) {
                noteEl.innerHTML = capHtml;
                noteEl.classList.remove('hidden');
            } else {
                noteEl.classList.add('hidden');
                noteEl.innerHTML = '';
            }
        }

        if (!downloadList.length && data.error) {
            document.getElementById('download-list').innerHTML = `<div class="dl-empty is-error"><i class="fa-solid fa-circle-exclamation"></i><p>${escapeHtml(data.error)}</p></div>`;
            return;
        }

        renderDownloadList();
    } catch (e) {
        if (seq !== window._dlAnalyzeSeq) return;
        downloadList = [];
        document.getElementById('download-list').innerHTML = '<div class="dl-empty is-error"><i class="fa-solid fa-circle-exclamation"></i><p>No se pudo analizar el enlace. Revisa la conexión e inténtalo otra vez.</p></div>';
    } finally {
        if (goBtn && seq === window._dlAnalyzeSeq) { goBtn.disabled = false; goBtn.textContent = 'Analizar'; }
    }
}

/** Mantiene al día el contador, el botón Descargar y la casilla general según lo seleccionado. */
function _syncDownloadSelectionUI() {
    const n = selectedDownloadIndices.size;
    const countEl = document.getElementById('dl-selected-count');
    if (countEl) countEl.textContent = !n ? 'Nada seleccionado' : (n === 1 ? '1 seleccionada' : `${n} seleccionadas`);
    countEl?.classList.toggle('has-some', n > 0);
    const startBtn = document.getElementById('btn-dl-start');
    if (startBtn) {
        startBtn.disabled = !n || Boolean(window._dlRunning);
        const label = startBtn.querySelector('span');
        if (label) label.textContent = window._dlRunning ? 'Descargando…' : (n > 1 ? `Descargar ${n}` : 'Descargar');
    }
    document.getElementById('btn-dl-clear')?.classList.toggle('hidden', !n);
    const missing = downloadList.map((v, i) => i).filter(i => downloadList[i]._dlStatus !== 'done' && !downloadList[i].is_downloaded && !downloadList[i].in_library && !downloadList[i].is_duplicate_in_list);
    const chkAll = document.getElementById('check-all');
    if (chkAll) {
        const picked = missing.filter(i => selectedDownloadIndices.has(i)).length;
        chkAll.checked = missing.length > 0 && picked === missing.length;
        chkAll.indeterminate = picked > 0 && picked < missing.length;
        chkAll.disabled = !missing.length;
    }
}

function _buildDownloadRowBadgesHtml(v) {
    const badges = [];
    if (v.is_duplicate_in_list) badges.push('<span class="dl-badge is-warn" title="Aparece más de una vez en la lista">Repetida</span>');
    if (v.in_library && v.library_match) {
        const lm = v.library_match;
        const kbps = Number(lm.bitrate_kbps || 0);
        badges.push(`<span class="dl-badge is-ok" title="${escapeHtml(lm.filename || lm.path || '')}">En biblioteca${kbps > 0 ? ` · ${kbps}k` : ''}</span>`);
    } else if (v.is_downloaded) {
        badges.push('<span class="dl-badge">Ya descargada</span>');
    }
    return badges.join('');
}

const _DL_ICONS = {
    done: '<i class="fa-solid fa-circle-check" title="Descargada"></i>',
    error: '<i class="fa-solid fa-circle-xmark" title="No se descargó"></i>',
    active: '<i class="fa-solid fa-spinner fa-spin" title="Descargando"></i>'
};

/** Cambia el estado visible de una fila: '', 'active', 'done' o 'error'. */
function _setDownloadRowState(i, st, err = '') {
    const v = downloadList[i];
    if (v) { v._dlStatus = st; v._dlError = err; }
    const row = document.getElementById(`row-${i}`);
    if (!row || (row.dataset.state === st && st !== 'error')) return;
    row.dataset.state = st;
    document.getElementById(`status-${i}`).innerHTML = _DL_ICONS[st] || '';
    const errEl = document.getElementById(`dl-err-${i}`);
    errEl.textContent = err;
    errEl.classList.toggle('hidden', !err);
}

function _buildDownloadRowHtml(v, i) {
    const st = v._dlStatus || '';
    const err = st === 'error' ? (v._dlError || 'Error al descargar') : '';
    const by = v.artist || v.uploader || '';
    const owned = Boolean(v.in_library || v.is_downloaded);
    return `
<div class="dl-row${owned ? ' is-owned' : ''}" id="row-${i}" data-state="${st}">
    <label class="dl-check"><input type="checkbox" class="chk-dl" value="${i}" aria-label="Seleccionar ${escapeHtml(v.title)}" ${selectedDownloadIndices.has(i) ? 'checked' : ''} onchange="toggleDownloadSelection(${i}, this.checked)"></label>
    <img src="${escapeHtml(v.thumbnail || '/assets/kraken-512.png')}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src='/assets/kraken-512.png'">
    <div class="dl-row-main">
        <input type="text" id="title-${i}" value="${escapeHtml(v.title)}" title="Puedes cambiar el nombre antes de descargar" aria-label="Nombre del archivo" oninput="if(downloadList[${i}]) downloadList[${i}].title = this.value;">
        <div class="dl-row-meta">${by ? `<span class="dl-by">${escapeHtml(by)}</span>` : ''}${_buildDownloadRowBadgesHtml(v)}</div>
        <div id="dl-err-${i}" class="dl-row-err${err ? '' : ' hidden'}">${escapeHtml(err)}</div>
    </div>
    <div class="dl-row-status" id="status-${i}">${_DL_ICONS[st] || ''}</div>
</div>`;
}

/**
 * `renderDownloadList()`
 * Renderiza los resultados obtenidos del analizador de descargas con casillas de selección.
 */
function renderDownloadList() {
    const container = document.getElementById('download-list');
    container.innerHTML = "";
    const term = (document.getElementById('dl-search')?.value || '').toLowerCase();
    const filteredIndices = downloadList.map((v, i) => ({ v, i })).filter(item => (item.v.title || '').toLowerCase().includes(term));

    _syncDownloadSelectionUI();
    if (!filteredIndices.length) {
        container.innerHTML = `<div class="dl-empty"><p>${downloadList.length ? 'Nada coincide con el filtro.' : 'No se encontró nada en ese enlace.'}</p></div>`;
        return;
    }

    const limit = Math.max(20, currentLoadedCount || 20);
    const itemsToShow = filteredIndices.slice(0, limit);
    const rowsHtml = itemsToShow.map(item => _buildDownloadRowHtml(item.v, item.i)).join('');
    const moreBtnHtml = filteredIndices.length > limit
        ? `<button onclick="loadMoreResults(${filteredIndices.length})" class="dl-ghost dl-more">Mostrar más (${filteredIndices.length - limit} restantes)</button>`
        : '';
    container.innerHTML = rowsHtml + moreBtnHtml;
}

/**
 * `loadMoreResults(total)`
 * Muestra más elementos en la lista de resultados de análisis de descarga.
 */
function loadMoreResults(total) {
    const container = document.getElementById('download-list');
    const lastBtn = container.querySelector('button');
    if (lastBtn) lastBtn.remove();

    const term = (document.getElementById('dl-search')?.value || '').toLowerCase();
    const filteredIndices = downloadList.map((v, i) => ({ v, i })).filter(item => (item.v.title || '').toLowerCase().includes(term));

    const newItems = filteredIndices.slice(currentLoadedCount, currentLoadedCount + 20);
    const rowsHtml = newItems.map(item => _buildDownloadRowHtml(item.v, item.i)).join('');
    container.insertAdjacentHTML('beforeend', rowsHtml);

    currentLoadedCount += 20;

    if (currentLoadedCount < filteredIndices.length) {
        container.insertAdjacentHTML('beforeend', `<button onclick="loadMoreResults(${total})" class="dl-ghost dl-more">Mostrar más (${filteredIndices.length - currentLoadedCount} restantes)</button>`);
    }
}

function clearDownloadSelection() {
    selectedDownloadIndices.clear();
    renderDownloadList();
}

/**
 * `filterDownloadList()`
 * Filtra en tiempo real los elementos de una lista de descarga analizada.
 */
function filterDownloadList() {
    currentLoadedCount = 20;
    renderDownloadList();
}

/**
 * `iniciarDescarga()`
 * Envía las pistas o videos seleccionados a `/descargar` con el formato y calidad elegidos.
 */
async function iniciarDescarga() {
    let dlStopped = false;

    // 1. Validar usando el Set (la memoria), no el HTML
    if (selectedDownloadIndices.size === 0) {
        showToast("¿Y las canciones? Selecciona algo 😒😒", "warning");
        return;
    }

    if (!ensureAdmin()) return;

    // 2. Construir la lista de items desde la memoria y limpiar errores previos de filas seleccionadas
    const items = Array.from(selectedDownloadIndices).map(idx => {
        const entry = downloadList[idx] || {};
        entry._dlStatus = '';
        entry._dlError = '';
        const inputEl = document.getElementById(`title-${idx}`);
        const customTitle = inputEl ? inputEl.value.trim() : entry.title;

        _setDownloadRowState(idx, '');

        return {
            url: entry.url,
            title: customTitle || entry.title,
            index: idx,
            id: entry.id || entry.source_id || entry.uid,
            source_id: entry.source_id || null,
            uid: entry.uid || null,
            source: entry.source || 'generic',
            artist: entry.artist || '',
            track_title: entry.track_title || '',
            thumbnail: entry.thumbnail || '',
            uploader: entry.uploader || ''
        };
    });

    const typeEl = document.getElementById('dl-quality');
    const type = typeEl ? typeEl.value : 'm4a_native';
    saveDownloaderQualityPref(type);
    if (_isAudioQualityOption(type)) {
        try { localStorage.setItem('kraken_dl_audio_quality', type); } catch (_) {}
    }
    const audioBitrate = type === 'mp3_320' ? '320' : (type === 'mp3_128' ? '128' : (type === 'mp3_192' ? '192' : ''));
    const folderEl = document.getElementById('dl-target-folder');
    const targetFolder = folderEl ? String(folderEl.value || '').trim() : '';
    saveDownloaderFolderPref(targetFolder);

    // 3. Enviar primero la orden al servidor y validar permisos/inicio antes de activar polling
    let startRes;
    let startData = {};
    try {
        startRes = await fetch('/descargar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ items, type, audio_bitrate: audioBitrate, target_folder: targetFolder })
        });
        startData = await startRes.json();
    } catch (netErr) {
        showToast('No se pudo conectar con el servidor para iniciar la descarga.', 'error');
        return;
    }

    if (!startRes.ok || !startData.ok) {
        clearPinIfInvalid(startData && startData.error);
        showToast((startData && startData.error) || 'No se pudo iniciar la descarga', 'error');
        return;
    }

    document.getElementById('dl-percent').innerText = '0%';
    document.getElementById('dl-filename').innerText = 'Preparando descarga...';
    document.getElementById('dl-bar').style.width = '0%';
    document.getElementById('dl-details').innerText = '';
    document.getElementById('dl-progress').classList.remove('hidden');

    const listAtStart = downloadList;
    window._dlRunning = true;
    _syncDownloadSelectionUI();

    const syncRowStates = (d) => {
        const completedSet = new Set(Array.isArray(d.completed_indices) ? d.completed_indices : []);
        const failedSet = new Set(Array.isArray(d.failed_indices) ? d.failed_indices : []);
        const failedItemsMap = (d.failed_items && typeof d.failed_items === 'object') ? d.failed_items : {};

        if (downloadList !== listAtStart) return { completedSet, failedSet };
        completedSet.forEach(n => { if (items[n]) _setDownloadRowState(items[n].index, 'done'); });
        failedSet.forEach(n => { if (items[n]) _setDownloadRowState(items[n].index, 'error', failedItemsMap[String(n)] || 'Error al descargar'); });
        if (d.active && items[d.current_index] && !completedSet.has(d.current_index) && !failedSet.has(d.current_index)) {
            _setDownloadRowState(items[d.current_index].index, 'active');
        }
        return { completedSet, failedSet };
    };

    // 4. Loop de progreso
    const loop = setInterval(async () => {
        if (dlStopped) return;

        let d;
        try {
            const res = await fetch('/status');
            d = await res.json();
        } catch (_) {
            return;
        }

        document.getElementById('dl-percent').innerText = d.percent || '0%';
        document.getElementById('dl-filename').innerText = d.filename || '';
        document.getElementById('dl-bar').style.width = d.percent || '0%';
        const doneN = (d.completed_indices || []).length + (d.failed_indices || []).length;
        const posTxt = items.length > 1 && d.active ? `${Math.min(items.length, doneN + 1)} de ${items.length}` : '';
        document.getElementById('dl-details').innerText = [posTxt, d.details].filter(Boolean).join(' · ');

        const { completedSet, failedSet } = syncRowStates(d);

        if (!d.active) {
            dlStopped = true;
            clearInterval(loop);
            window._dlRunning = false;

            document.getElementById('dl-progress').classList.add('hidden');

            const completedCount = completedSet.size;
            const failedCount = failedSet.size;

            // Desmarcar completadas y conservar marcadas únicamente las fallidas para facilitar reintento
            if (downloadList === listAtStart) {
                selectedDownloadIndices = new Set(Array.from(failedSet).filter(n => items[n]).map(n => items[n].index));
                items.forEach(it => { if (downloadList[it.index]?._dlStatus === 'active') _setDownloadRowState(it.index, ''); });
                document.querySelectorAll('.chk-dl').forEach(chk => { chk.checked = selectedDownloadIndices.has(parseInt(chk.value, 10)); });
            }
            _syncDownloadSelectionUI();

            if (d.cancelled) {
                showStickyToast(d.details || 'Descarga cancelada.', 'warning');
            } else if (completedCount > 0 && failedCount > 0) {
                const destTxt = targetFolder ? ` en ${targetFolder}` : '';
                showStickyToast(`Descarga finalizada${destTxt}: ${completedCount} descargadas · ${failedCount} con error (marcadas en rojo).`, 'warning');
            } else if (d.failed || (completedCount === 0 && failedCount > 0)) {
                showStickyToast(d.details || 'No se pudo descargar ninguna pista.', 'error');
            } else if (completedCount > 0) {
                showStickyToast(targetFolder ? `¡Descarga finalizada en ${targetFolder}!` : '¡Descarga finalizada con éxito!', 'success');
            } else {
                showToast(d.details || 'No se descargaron elementos.', 'info');
            }

            if (d.engines_outdated) {
                setTimeout(() => showStickyToast('Los motores de descarga se quedaron atrás y pueden bajar menos calidad. Pulsa Actualizar motores en el Descargador.', 'warning'), 2500);
            }

            if (completedCount > 0) {
                setTimeout(() => {
                    cargarLib();
                    cargarHistorial();
                }, 300);
            }
        }

    }, 500);
}
/**
 * `detener()`
 * Solicita al servidor cancelar el proceso de descarga en curso.
 */
async function detener() {
    if (!ensureAdmin()) return;
    try {
        const res = await fetch('/stop', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            clearPinIfInvalid(data && data.error);
            showToast((data && data.error) || 'No se pudo cancelar la descarga', 'error');
        }
    } catch (_) {}
}

/**
 * `cargarHistorial()`
 * Consulta y muestra el historial reciente de reproducción del usuario.
 */
async function cargarHistorial() {
    const div = document.getElementById('history-container');
    if (!div) return;
    let data;
    try {
        const res = await fetch('/historial?limit=200');
        if (!res.ok) throw new Error();
        data = await res.json();
    } catch (_) {
        div.innerHTML = '<div class="dl-empty is-error"><p>No se pudo cargar el historial.</p></div>';
        return;
    }
    const ids = Object.keys(data).reverse();
    div.innerHTML = ids.length ? ids.map(id => {
        const it = data[id] || {};
        const when = it.date ? new Date(it.date * 1000).toLocaleString('es-MX', { dateStyle: 'medium', timeStyle: 'short' }) : '';
        const name = String(it.filename || '');
        const ext = name.includes('.') ? name.split('.').pop().toUpperCase() : '';
        return `<div class="dl-row"><div class="dl-row-main"><div class="dl-hist-title">${escapeHtml(it.title || name || 'Sin título')}</div><div class="dl-row-meta"><span>${escapeHtml(when)}</span>${ext ? `<span class="dl-badge">${escapeHtml(ext)}</span>` : ''}</div></div><button type="button" data-id="${escapeHtml(id)}" onclick="borrarHistorial(this.dataset.id)" class="dl-link" title="Quitar del historial. No borra el archivo">Olvidar</button></div>`;
    }).join('') : '<div class="dl-empty"><p>Todavía no has descargado nada.</p></div>';
}
/**
 * `borrarHistorial(id)`
 * Elimina una entrada del historial de reproducción.
 */
async function borrarHistorial(id) { if (!confirm("¿Quitar esta descarga del historial? El archivo no se borra.")) return; await fetch('/borrar_historial', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) }); cargarHistorial(); }
/**
 * `cargarEstadisticas()`
 * Obtiene de `/api/stats` y renderiza el resumen de escuchas, top artistas y top canciones.
 */
window._currentStatsTab = 'audio';
window._statsCacheData = null;

async function cargarEstadisticas(forceTab) {
    if (forceTab) window._currentStatsTab = forceTab;
    try {
        const res = await fetch('/api/stats');
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Error al cargar estadísticas');
        window._statsCacheData = data;
        renderStatsContent();
    } catch (e) {
        console.error("Error cargando estadísticas:", e);
        const area = document.getElementById('stats-content-area');
        if (area) area.innerHTML = `<div class="p-8 text-center text-zinc-400">No se pudieron cargar las estadísticas.</div>`;
    }
}

window.cambiarPestanaStats = function (tab) {
    window._currentStatsTab = tab;
    ['audio', 'video', 'global'].forEach(t => {
        const btn = document.getElementById(`stats-tab-${t}`);
        if (!btn) return;
        if (t === tab) {
            btn.className = 'px-3.5 py-1.5 rounded-lg text-xs font-bold transition bg-emerald-500 text-black shadow';
        } else {
            btn.className = 'px-3.5 py-1.5 rounded-lg text-xs font-bold transition text-zinc-400 hover:text-white';
        }
    });
    renderStatsContent();
};

function renderStatsContent() {
    const data = window._statsCacheData;
    const area = document.getElementById('stats-content-area');
    if (!data || !area) return;

    const tab = window._currentStatsTab || 'audio';

    if (tab === 'audio') {
        const a = data.audio || {};
        const totalSecs = a.total_time_sec || 0;
        const hours = Math.floor(totalSecs / 3600);
        const mins = Math.floor((totalSecs % 3600) / 60);
        const timeStr = hours > 0 ? `${hours}h ${mins}m` : `${mins}m`;

        const topArtistsHtml = (a.top_artists || []).length ? a.top_artists.map((art, idx) => {
            const maxPlays = Math.max(...a.top_artists.map(x => x.plays));
            const pct = maxPlays > 0 ? Math.round((art.plays / maxPlays) * 100) : 0;
            return `
                <div class="flex items-center gap-3">
                    <span class="text-xs font-bold text-amber-400/80 w-5">#${idx + 1}</span>
                    <div class="flex-1 min-w-0">
                        <div class="flex justify-between text-xs mb-1">
                            <span class="text-white font-semibold truncate">${escapeHtml(art.artist || 'Desconocido')}</span>
                            <span class="text-zinc-400 text-[10px] font-mono">${art.plays} plays</span>
                        </div>
                        <div class="h-1.5 bg-white/10 rounded-full overflow-hidden">
                            <div class="h-full bg-gradient-to-r from-amber-500 to-emerald-400 rounded-full" style="width: ${pct}%"></div>
                        </div>
                    </div>
                </div>
            `;
        }).join('') : '<div class="text-xs text-zinc-500 text-center py-6">Sin historial suficiente</div>';

        const topTracksHtml = (a.top_tracks || []).length ? a.top_tracks.map((trk, idx) => {
            const maxPlays = Math.max(...a.top_tracks.map(x => x.plays));
            const pct = maxPlays > 0 ? Math.round((trk.plays / maxPlays) * 100) : 0;
            return `
                <div class="flex items-center gap-3">
                    <span class="text-xs font-bold text-pink-400/80 w-5">#${idx + 1}</span>
                    <div class="flex-1 min-w-0">
                        <div class="flex justify-between text-xs mb-1">
                            <span class="text-white font-semibold truncate">${escapeHtml(trk.title || 'Desconocido')}</span>
                            <span class="text-zinc-400 text-[10px] font-mono">${trk.plays} plays</span>
                        </div>
                        <div class="h-1.5 bg-white/10 rounded-full overflow-hidden">
                            <div class="h-full bg-gradient-to-r from-pink-500 to-purple-400 rounded-full" style="width: ${pct}%"></div>
                        </div>
                    </div>
                </div>
            `;
        }).join('') : '<div class="text-xs text-zinc-500 text-center py-6">Sin historial suficiente</div>';

        const genresHtml = (a.top_genres || []).map(g => `
            <span class="px-3 py-1.5 rounded-xl bg-white/[0.04] border border-white/5 text-xs text-zinc-200 font-medium flex items-center justify-between gap-2">
                <span>${escapeHtml(g.genre)}</span>
                <span class="text-emerald-400 font-mono text-[10px]">${g.count}</span>
            </span>
        `).join('');

        area.innerHTML = `
            <!-- TARJETAS METRICAS AUDIO -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-emerald-400">${a.total_plays || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Reproducciones</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-purple-400">${timeStr}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Tiempo de Escucha</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-amber-400 truncate">${escapeHtml(a.top_artists?.[0]?.artist || '-')}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Artista Más Escuchado</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-pink-400 truncate">${escapeHtml(a.top_tracks?.[0]?.title || '-')}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Canción Favorita</div>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
                <div class="glass p-5 rounded-2xl border border-white/5">
                    <h3 class="text-sm font-black text-amber-400 mb-4 flex items-center gap-2 uppercase tracking-wider">
                        <i class="fa-solid fa-microphone"></i> Top Artistas
                    </h3>
                    <div class="space-y-3 max-h-80 overflow-y-auto no-scrollbar">${topArtistsHtml}</div>
                </div>
                <div class="glass p-5 rounded-2xl border border-white/5">
                    <h3 class="text-sm font-black text-pink-400 mb-4 flex items-center gap-2 uppercase tracking-wider">
                        <i class="fa-solid fa-music"></i> Top Canciones
                    </h3>
                    <div class="space-y-3 max-h-80 overflow-y-auto no-scrollbar">${topTracksHtml}</div>
                </div>
            </div>

            ${genresHtml ? `
                <div class="glass p-5 rounded-2xl border border-white/5">
                    <h3 class="text-xs uppercase tracking-wider text-zinc-400 font-bold mb-3">Géneros Musicales Más Frecuentes</h3>
                    <div class="flex flex-wrap gap-2">${genresHtml}</div>
                </div>
            ` : ''}
        `;
    } else if (tab === 'video') {
        const v = data.video || {};
        const hours = Math.round((v.total_watch_hours || 0) * 10) / 10;

        const topDirsHtml = (v.top_directors || []).map(d => `
            <span class="px-3 py-1.5 rounded-xl bg-white/[0.04] border border-white/5 text-xs text-zinc-200 font-medium flex items-center justify-between gap-2">
                <span>${escapeHtml(d.director)}</span>
                <span class="text-emerald-400 font-mono text-[10px]">${d.count} títulos</span>
            </span>
        `).join('');

        const topGenresHtml = (v.top_genres || []).map(g => `
            <span class="px-3 py-1.5 rounded-xl bg-white/[0.04] border border-white/5 text-xs text-zinc-200 font-medium flex items-center justify-between gap-2">
                <span>${escapeHtml(g.genre)}</span>
                <span class="text-cyan-400 font-mono text-[10px]">${g.count}</span>
            </span>
        `).join('');

        area.innerHTML = `
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-cyan-400">${v.watched_videos || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Videos en Progreso</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-emerald-400">${hours}h</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Horas Vistas</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-indigo-400">${v.completed_videos || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Completados al 100%</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-amber-400">${v.total_movies || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Películas Disponibles</div>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div class="glass p-5 rounded-2xl border border-white/5">
                    <h3 class="text-xs uppercase tracking-wider text-cyan-400 font-black mb-3 flex items-center gap-2">
                        <i class="fa-solid fa-clapperboard"></i> Géneros de Video Más Vistos
                    </h3>
                    <div class="flex flex-wrap gap-2">${topGenresHtml || '<span class="text-xs text-zinc-500">Sin datos</span>'}</div>
                </div>
                <div class="glass p-5 rounded-2xl border border-white/5">
                    <h3 class="text-xs uppercase tracking-wider text-emerald-400 font-black mb-3 flex items-center gap-2">
                        <i class="fa-solid fa-bullhorn"></i> Directores Más Frecuentes
                    </h3>
                    <div class="flex flex-wrap gap-2">${topDirsHtml || '<span class="text-xs text-zinc-500">Sin datos</span>'}</div>
                </div>
            </div>
        `;
    } else if (tab === 'global') {
        const g = data.global || {};
        area.innerHTML = `
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-emerald-400">${g.audio_count || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Pistas de Música</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-cyan-400">${g.video_count || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Archivos de Video</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-purple-400">${g.distinct_artists || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Artistas Únicos</div>
                </div>
                <div class="glass p-4 rounded-2xl text-center border border-white/5 shadow-lg">
                    <div class="text-3xl font-black text-amber-400">${g.distinct_albums || 0}</div>
                    <div class="text-[10px] text-zinc-400 uppercase tracking-wider mt-1 font-bold">Álbumes Únicos</div>
                </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div class="glass p-5 rounded-2xl border border-white/5 flex items-center justify-between">
                    <div>
                        <div class="text-xs text-zinc-400 uppercase tracking-wider font-bold">Almacenamiento Total Música</div>
                        <div class="text-2xl font-black text-white mt-1">${g.audio_bytes_gb || 0} GB</div>
                    </div>
                    <div class="w-12 h-12 rounded-2xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center text-xl">
                        <i class="fa-solid fa-hard-drive"></i>
                    </div>
                </div>
                <div class="glass p-5 rounded-2xl border border-white/5 flex items-center justify-between">
                    <div>
                        <div class="text-xs text-zinc-400 uppercase tracking-wider font-bold">Almacenamiento Total Video</div>
                        <div class="text-2xl font-black text-white mt-1">${g.video_bytes_gb || 0} GB</div>
                    </div>
                    <div class="w-12 h-12 rounded-2xl bg-cyan-500/10 text-cyan-400 flex items-center justify-center text-xl">
                        <i class="fa-solid fa-server"></i>
                    </div>
                </div>
                <div class="glass p-5 rounded-2xl border border-white/5 flex items-center justify-between">
                    <div>
                        <div class="text-xs text-zinc-400 uppercase tracking-wider font-bold">Favoritos Musicales</div>
                        <div class="text-2xl font-black text-pink-400 mt-1">❤️ ${g.audio_favs || 0}</div>
                    </div>
                    <div class="w-12 h-12 rounded-2xl bg-pink-500/10 text-pink-400 flex items-center justify-center text-xl">
                        <i class="fa-solid fa-heart"></i>
                    </div>
                </div>
                <div class="glass p-5 rounded-2xl border border-white/5 flex items-center justify-between">
                    <div>
                        <div class="text-xs text-zinc-400 uppercase tracking-wider font-bold">Favoritos en Video</div>
                        <div class="text-2xl font-black text-amber-400 mt-1">⭐ ${g.video_favs || 0}</div>
                    </div>
                    <div class="w-12 h-12 rounded-2xl bg-amber-500/10 text-amber-400 flex items-center justify-center text-xl">
                        <i class="fa-solid fa-star"></i>
                    </div>
                </div>
            </div>
        `;
    }
}

// ============================================================================
// 🍾 MODO FIESTA (PARTY MODE - HOST VIEW & BACKGROUND SYNC)
// ============================================================================
window._krkPartyActive = false;
window._krkPartyPollTimer = null;
window._krkPartyCursor = 0;
window._krkPartyHostSid = '';
window._krkPartyHostName = '';

window._getDesiredPartyHost = function () {
    const mySid = (typeof MY_SESSION_ID !== 'undefined' && MY_SESSION_ID) ? MY_SESSION_ID : '';
    const remoteTarget = (typeof getActiveRemotePlaybackTarget === 'function')
        ? getActiveRemotePlaybackTarget()
        : (window.KRAKEN_PLAYBACK_TARGET || window.KRAKEN_CONTROL_TARGET || null);

    if (remoteTarget && remoteTarget.session_id && remoteTarget.session_id !== mySid) {
        const remoteName = (typeof getDeviceDisplayName === 'function')
            ? getDeviceDisplayName(remoteTarget)
            : (remoteTarget.device_name || remoteTarget.name || 'Dispositivo remoto');
        return { sid: remoteTarget.session_id, name: remoteName, isRemote: true };
    }

    const localUser = (typeof LAST_USERS_DATA !== 'undefined' && Array.isArray(LAST_USERS_DATA))
        ? LAST_USERS_DATA.find(u => u && u.session_id === mySid)
        : null;
    const localName = (localUser && typeof getDeviceDisplayName === 'function')
        ? getDeviceDisplayName(localUser)
        : 'Este dispositivo';
    return { sid: mySid, name: localName, isRemote: false };
};

window._isThisDevicePartyHost = function (hostSid) {
    const mySid = (typeof MY_SESSION_ID !== 'undefined' && MY_SESSION_ID) ? MY_SESSION_ID : '';
    const effectiveHostSid = (hostSid !== undefined && hostSid !== null)
        ? String(hostSid).trim()
        : String(window._krkPartyHostSid || '').trim();

    if (effectiveHostSid) {
        return Boolean(mySid && effectiveHostSid === mySid);
    }

    const remoteTarget = (typeof getActiveRemotePlaybackTarget === 'function')
        ? getActiveRemotePlaybackTarget()
        : (window.KRAKEN_PLAYBACK_TARGET || window.KRAKEN_CONTROL_TARGET || null);
    return !(remoteTarget && remoteTarget.session_id && remoteTarget.session_id !== mySid);
};

window.switchPartyHostToTarget = async function (targetSid, targetName, silent = false) {
    if (!window._krkPartyActive || !targetSid) return;
    try {
        const prevHostSid = String(window._krkPartyHostSid || '').trim();
        const res = await fetch('/api/party/set-host', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ host_sid: targetSid, host_name: targetName || '' })
        });
        if (!res.ok) return;
        const data = await res.json();
        window._krkPartyHostSid = data.host_sid || targetSid;
        window._krkPartyHostName = data.host_name || targetName || '';
        window._krkPartyCursor = data.sync_cursor ?? window._krkPartyCursor;

        if (prevHostSid && prevHostSid !== window._krkPartyHostSid) {
            if (prevHostSid === MY_SESSION_ID && typeof window.stopPartyHostSyncFromRemote === 'function') {
                window.stopPartyHostSyncFromRemote();
            } else if (prevHostSid !== MY_SESSION_ID && typeof sendCommand === 'function') {
                sendCommand(prevHostSid, 'party_sync_stop');
            }
        }

        if (window._krkPartyHostSid === MY_SESSION_ID) {
            syncPartyQueueToPlayer(data.queue || [], window._krkPartyHostSid);
            iniciarPartySyncLoop();
        } else if (typeof sendCommand === 'function') {
            sendCommand(window._krkPartyHostSid, 'party_sync_start');
        }

        const modal = document.getElementById('krk-party-host-modal');
        if (modal && !modal.classList.contains('hidden')) {
            renderPartyModalContent(data);
        }
        if (!silent && typeof showToast === 'function') {
            showToast(`🔊 Modo Fiesta ahora reproduce en: ${window._krkPartyHostName || 'otro dispositivo'}`, 'success');
        }
    } catch (e) {
        console.warn('Error cambiando dispositivo anfitrión de Modo Fiesta:', e);
    }
};

window.forcePartyHostSyncNow = async function (startLoop = true) {
    try {
        const res = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        if (!res.ok) return;
        const st = await res.json();
        window._krkPartyActive = Boolean(st.active);
        window._krkPartyHostSid = st.host_sid || '';
        window._krkPartyHostName = st.host_name || '';
        window._krkPartyCursor = st.sync_cursor ?? window._krkPartyCursor;
        updatePartyTopBarButtons(window._krkPartyActive);
        if (window._krkPartyActive) {
            syncPartyQueueToPlayer(st.queue || [], st.host_sid);
            if (startLoop) iniciarPartySyncLoop();
        } else {
            detenerPartySyncLoop();
        }
        const modal = document.getElementById('krk-party-host-modal');
        if (modal && !modal.classList.contains('hidden')) {
            renderPartyModalContent(st);
        }
    } catch (e) {}
};

window.stopPartyHostSyncFromRemote = function () {
    if (typeof playerQueue !== 'undefined' && Array.isArray(playerQueue)) {
        const splitAt = (typeof currentTrackIndex !== 'undefined' && currentTrackIndex >= 0) ? (currentTrackIndex + 1) : 0;
        const head = playerQueue.slice(0, splitAt);
        const tail = playerQueue.slice(splitAt).filter(t => t && !t._isPartyTrack);
        playerQueue = [...head, ...tail];
        if (typeof updateQueueUI === 'function') updateQueueUI();
    }
    if (!window._krkPartyActive) {
        detenerPartySyncLoop();
    }
};

window.openPartyModal = async function () {
    let modal = document.getElementById('krk-party-host-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'krk-party-host-modal';
        modal.className = 'fixed inset-0 z-[1400] p-4 md:p-8 flex items-center justify-center';
        document.body.appendChild(modal);
    }

    try {
        const res = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        const st = await res.json();
        window._krkPartyActive = Boolean(st.active);
        window._krkPartyHostSid = st.host_sid || '';
        window._krkPartyHostName = st.host_name || '';
        window._krkPartyCursor = st.sync_cursor ?? window._krkPartyCursor;
        if (window._krkPartyActive) {
            iniciarPartySyncLoop();
            syncPartyQueueToPlayer(st.queue || [], st.host_sid);
        }
        renderPartyModalContent(st);
    } catch (e) {
        console.error('Error abriendo modo fiesta:', e);
        showToast('No se pudo conectar con el Modo Fiesta', 'error');
    }
};

function updatePartyTopBarButtons(isActive) {
    const badgeDsk = document.getElementById('party-badge-desktop');
    const badgeMob = document.getElementById('party-badge-mobile');
    const btnDsk = document.getElementById('btn-party-desktop');
    const btnMob = document.getElementById('btn-party-mobile');
    if (badgeDsk) badgeDsk.classList.toggle('hidden', !isActive);
    if (badgeMob) badgeMob.classList.toggle('hidden', !isActive);
    if (btnDsk) {
        btnDsk.classList.toggle('bg-amber-500/20', isActive);
        btnDsk.classList.toggle('border-emerald-400/60', isActive);
    }
    if (btnMob) {
        btnMob.classList.toggle('bg-amber-500/30', isActive);
        btnMob.classList.toggle('border-emerald-400/70', isActive);
    }
}

function renderPartyModalContent(st) {
    const modal = document.getElementById('krk-party-host-modal');
    if (!modal) return;

    const guestUrl = st.guest_url || `${window.location.origin}/fiesta`;
    const qrUrl = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&margin=8&data=${encodeURIComponent(guestUrl)}`;
    const isActive = Boolean(st.active);
    const desiredHost = window._getDesiredPartyHost();
    const activeHostSid = String(st.host_sid || window._krkPartyHostSid || '').trim();
    const activeHostName = st.host_name || window._krkPartyHostName || (desiredHost.isRemote ? desiredHost.name : 'Este dispositivo');
    const canSwitchHere = isActive && desiredHost.sid && activeHostSid && desiredHost.sid !== activeHostSid;
    updatePartyTopBarButtons(isActive);

    const queueItems = (st.queue || []).map((it, idx) => `
        <div class="flex items-center justify-between p-3 rounded-xl bg-white/[0.04] border border-white/5 gap-2">
            <div class="flex items-center gap-3 min-w-0">
                <span class="text-xs font-bold text-amber-400 w-4 shrink-0">${idx + 1}</span>
                <div class="min-w-0">
                    <div class="text-xs font-bold text-white truncate">${escapeHtml(it.title)}</div>
                    <div class="text-[10px] text-zinc-400 truncate">${escapeHtml(it.artist)} · <span class="text-amber-300">👤 ${escapeHtml(it.guest_name)}</span>${(it.source && it.source !== 'local') ? (it.status === 'error' ? ' · <span class="text-rose-400">⚠️ Error</span>' : (it.status === 'preparing' ? ' · <span class="text-cyan-300">⏳ Preparando…</span>' : ' · <span class="text-cyan-300">🌐 Web</span>')) : ''}</div>
                </div>
            </div>
            <div class="flex items-center gap-1.5 sm:gap-2 shrink-0">
                <span class="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 text-[10px] font-bold">🔥 ${it.votes || 0}</span>
                <button onclick="playPartySongNow('${it.id}')" class="w-7 h-7 rounded-full bg-emerald-500/20 hover:bg-emerald-500 text-emerald-400 hover:text-black flex items-center justify-center transition" title="Reproducir ahora">
                    <i class="fa-solid fa-play text-[10px] ml-0.5"></i>
                </button>
                <button onclick="skipPartySong('${it.id}')" class="w-7 h-7 rounded-full bg-white/10 hover:bg-red-500/20 hover:text-red-400 text-zinc-400 flex items-center justify-center transition" title="Quitar de cola">
                    <i class="fa-solid fa-xmark text-xs"></i>
                </button>
            </div>
        </div>
    `).join('');

    modal.innerHTML = `
        <div class="absolute inset-0 bg-black/85 backdrop-blur-md" onclick="closePartyModal()"></div>
        <div class="relative z-10 w-full max-w-2xl bg-[#121317] border border-white/10 rounded-3xl shadow-2xl p-4 sm:p-6 md:p-8 flex flex-col gap-4 sm:gap-5 text-white max-h-[90vh] overflow-y-auto no-scrollbar">
            <!-- HEADER -->
            <div class="flex items-center justify-between border-b border-white/10 pb-3.5 sm:pb-4 gap-2">
                <div class="flex items-center gap-3 min-w-0">
                    <div class="w-10 h-10 sm:w-12 sm:h-12 rounded-2xl bg-gradient-to-tr from-amber-500 to-orange-500 flex items-center justify-center text-black shadow-lg shadow-amber-500/30 shrink-0">
                        <i class="fa-solid fa-champagne-glasses text-lg sm:text-xl"></i>
                    </div>
                    <div class="min-w-0">
                        <h2 class="text-base sm:text-xl md:text-2xl font-black text-white flex flex-wrap items-center gap-2 leading-tight">
                            <span>Modo Fiesta Colaborativo</span>
                            ${isActive ? '<span class="px-2 py-0.5 rounded-full bg-emerald-500 text-black text-[10px] font-black uppercase">EN VIVO</span>' : '<span class="px-2 py-0.5 rounded-full bg-zinc-700 text-zinc-300 text-[10px] font-black uppercase">INACTIVO</span>'}
                        </h2>
                        <p class="text-[11px] sm:text-xs text-zinc-400 mt-0.5">Tus invitados agregan canciones a tu fila en tiempo real</p>
                    </div>
                </div>
                <button onclick="closePartyModal()" class="w-8 h-8 sm:w-9 sm:h-9 rounded-full bg-white/10 hover:bg-white/20 text-white flex items-center justify-center transition shrink-0">
                    <i class="fa-solid fa-xmark text-sm"></i>
                </button>
            </div>

            <!-- TOGGLE ACTIVO / INACTIVO -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 sm:p-4 rounded-2xl bg-white/[0.03] border border-white/5">
                <div class="min-w-0">
                    <div class="text-sm font-bold text-white">Estado del Modo Fiesta</div>
                    <div class="text-xs text-zinc-400">${isActive ? 'La sala está abierta y recibiendo canciones' : 'Actívalo para permitir que los invitados se conecten'}</div>
                    <div class="text-[11px] text-amber-300 font-semibold mt-1 flex flex-wrap items-center gap-2">
                        <span>🔊 ${isActive ? 'Reproduciendo en' : 'Se reproducirá en'}: <strong>${escapeHtml(isActive ? activeHostName : desiredHost.name)}</strong></span>
                        ${canSwitchHere ? `<button onclick="switchPartyHostToTarget('${escapeStr(desiredHost.sid)}', '${escapeStr(desiredHost.name)}')" class="px-2 py-0.5 rounded-full bg-amber-500/20 hover:bg-amber-500/35 text-amber-200 border border-amber-500/40 text-[10px] font-bold transition">Cambiar a ${escapeHtml(desiredHost.name)}</button>` : ''}
                    </div>
                </div>
                <button onclick="togglePartyModeHost()" class="w-full sm:w-auto px-6 py-2.5 rounded-full font-black text-xs transition shadow-lg shrink-0 ${isActive ? 'bg-red-600 hover:bg-red-500 text-white' : 'bg-emerald-500 hover:bg-emerald-400 text-black'}">
                    ${isActive ? 'Desactivar Modo Fiesta' : 'Activar Modo Fiesta'}
                </button>
            </div>

            ${isActive ? `
                <!-- LINK Y QR -->
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center bg-white/[0.02] p-4 sm:p-5 rounded-2xl border border-white/5">
                    <div class="flex flex-col items-center justify-center bg-white p-3 rounded-2xl shadow-xl mx-auto sm:mx-0">
                        <img src="${qrUrl}" alt="QR Modo Fiesta" class="w-36 h-36 sm:w-44 sm:h-44 object-contain">
                        <div class="text-black text-[11px] font-black mt-1">Escanea para pedir canciones</div>
                    </div>
                    <div class="flex flex-col gap-3">
                        <div class="text-xs font-bold text-zinc-300">Enlace directo para invitados:</div>
                        <div class="p-3 bg-black/60 rounded-xl border border-white/10 font-mono text-xs text-amber-300 break-all select-all">
                            ${guestUrl}
                        </div>
                        <div class="flex gap-2">
                            <button onclick="copiarLinkFiesta('${escapeStr(guestUrl)}')" class="flex-1 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white font-bold text-xs flex items-center justify-center gap-2 border border-white/10 transition">
                                <i class="fa-solid fa-copy"></i> Copiar Enlace
                            </button>
                            <a href="${guestUrl}" target="_blank" class="px-3.5 py-2.5 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 font-bold text-xs flex items-center justify-center gap-1.5 border border-amber-500/30 transition" title="Abrir vista de invitado">
                                <i class="fa-solid fa-up-right-from-square"></i>
                            </a>
                        </div>
                        <div class="text-[11px] text-zinc-400 flex items-center gap-2">
                            <i class="fa-solid fa-users text-amber-400"></i>
                            <span>${st.guest_count || 0} invitados conectados</span>
                        </div>
                    </div>
                </div>

                <!-- COLA DE CANCIONES -->
                <div>
                    <div class="flex items-center justify-between mb-2">
                        <div class="text-xs uppercase tracking-wider text-zinc-400 font-bold">Cola de Canciones de la Fiesta (${(st.queue || []).length})</div>
                        ${(st.queue || []).length > 0 ? `<button onclick="limpiarColaFiesta()" class="text-[11px] text-red-400 hover:text-red-300 font-bold">Limpiar cola</button>` : ''}
                    </div>
                    <div class="space-y-2 max-h-56 overflow-y-auto no-scrollbar">
                        ${queueItems || '<div class="text-xs text-zinc-500 text-center py-6">Aún no hay canciones en la cola de fiesta</div>'}
                    </div>
                </div>
            ` : ''}
        </div>
    `;

    modal.classList.remove('hidden');
    document.body.classList.add('overflow-hidden');
}

window.closePartyModal = function () {
    const modal = document.getElementById('krk-party-host-modal');
    if (modal) modal.classList.add('hidden');
    document.body.classList.remove('overflow-hidden');
};

window.copiarLinkFiesta = function (url) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(url).then(() => {
            showToast('📋 ¡Enlace del Modo Fiesta copiado!', 'success');
        }).catch(() => {
            _fallbackCopyText(url);
        });
    } else {
        _fallbackCopyText(url);
    }
};

function _fallbackCopyText(text) {
    try {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showToast('📋 ¡Enlace del Modo Fiesta copiado!', 'success');
    } catch (e) {
        showToast('Enlace: ' + text, 'info');
    }
}

window.togglePartyModeHost = async function () {
    try {
        const nextState = !Boolean(window._krkPartyActive);
        const prevHostSid = String(window._krkPartyHostSid || '').trim();
        const desired = window._getDesiredPartyHost();
        const res = await fetch('/api/party/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                active: nextState,
                host_sid: nextState ? desired.sid : '',
                host_name: nextState ? desired.name : ''
            })
        });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const data = await res.json();
        window._krkPartyActive = Boolean(data.active);
        window._krkPartyHostSid = data.host_sid || '';
        window._krkPartyHostName = data.host_name || '';
        window._krkPartyCursor = data.sync_cursor ?? window._krkPartyCursor;
        updatePartyTopBarButtons(window._krkPartyActive);
        if (data.active) {
            if (desired.isRemote && desired.sid && typeof sendCommand === 'function') {
                sendCommand(desired.sid, 'party_sync_start');
                showToast(`🎉 ¡Modo Fiesta activado en ${desired.name}!`, 'success');
            } else {
                showToast('🎉 ¡Modo Fiesta activado!', 'success');
                syncPartyQueueToPlayer(data.queue || [], data.host_sid);
            }
            iniciarPartySyncLoop();
        } else {
            detenerPartySyncLoop();
            if (prevHostSid && prevHostSid !== MY_SESSION_ID && typeof sendCommand === 'function') {
                sendCommand(prevHostSid, 'party_sync_stop');
            }
            showToast('Modo Fiesta desactivado', 'info');
        }
        renderPartyModalContent(data);
    } catch (e) {
        console.error('Error al cambiar Modo Fiesta:', e);
        showToast('Error al cambiar Modo Fiesta', 'error');
    }
};

window._krkSeenPartyIds = window._krkSeenPartyIds || new Set();

function _buildPartyTrackObj(song) {
    const normSongPath = String(song.path || '').replace(/\\/g, '/');
    const matchFile = (typeof libData !== 'undefined' && libData && Array.isArray(libData.files))
        ? libData.files.find(f => String(f.path || '').replace(/\\/g, '/') === normSongPath)
        : null;
    const base = matchFile ? { ...matchFile } : {
        path: normSongPath,
        title: song.title || 'Canción',
        artist: song.artist || 'Desconocido',
        album: song.album || '',
        duration_sec: song.duration_sec || 0,
        type: 'audio',
        cover: song.cover
    };
    base._isPartyTrack = true;
    base._partyItemId = song.id;
    base._partyGuestName = song.guest_name || 'Invitado';
    base._partyVotes = song.votes || 1;
    base.source = song.source || 'local';
    base.yt_id = song.yt_id || '';
    base.party_status = song.status || 'ready';
    if (song.stream_url) {
        base.stream_url = song.stream_url;
    } else if (normSongPath.startsWith('party_ext://')) {
        const ytId = song.yt_id || normSongPath.slice('party_ext://'.length);
        base.stream_url = '/api/party/cache-stream/' + encodeURIComponent(ytId);
    }
    return base;
}

function syncPartyQueueToPlayer(partyQueue, hostSid) {
    const queueArr = Array.isArray(partyQueue) ? partyQueue : [];

    // Notificar canciones recién pedidas
    queueArr.forEach(song => {
        if (song && song.id && !window._krkSeenPartyIds.has(song.id)) {
            window._krkSeenPartyIds.add(song.id);
            if (typeof showToast === 'function') {
                const extTag = (song.source && song.source !== 'local') ? ' 🌐' : '';
                showToast(`🎉 ${song.guest_name || 'Invitado'} pidió: ${song.title}${extTag}`, 'success');
            }
        }
    });

    // CRÍTICO: solo el dispositivo anfitrión designado modifica su propia playerQueue o consume canciones
    if (!window._isThisDevicePartyHost(hostSid)) return;
    if (typeof playerQueue === 'undefined' || !Array.isArray(playerQueue)) return;

    const readyQueue = queueArr.filter(s => s && s.status !== 'preparing' && s.status !== 'error');
    const partyTracks = readyQueue.map(_buildPartyTrackObj);
    const partyPaths = new Set(partyTracks.map(t => t.path));

    const isIdle = playerQueue.length === 0 || typeof currentTrackIndex === 'undefined' || currentTrackIndex < 0;

    if (isIdle) {
        if (partyTracks.length === 0) return;
        playerQueue = [...partyTracks];
        currentTrackIndex = 0;
        if (typeof updateQueueUI === 'function') updateQueueUI();
        if (typeof playTrack === 'function') {
            playTrack(playerQueue[0]);
        }
        return;
    }

    // Si ya hay reproducción activa, colocamos las canciones de la fiesta inmediatamente después de la pista actual (en orden de votos 🔥)
    const head = playerQueue.slice(0, currentTrackIndex + 1);
    const currentPlayingPath = head[head.length - 1]?.path;
    const filteredPartyTracks = partyTracks.filter(t => t.path !== currentPlayingPath);

    const tail = playerQueue.slice(currentTrackIndex + 1).filter(t => {
        if (!t) return false;
        if (t._isPartyTrack) return false; // Reemplazamos las de fiesta pendientes por el nuevo orden votado
        if (partyPaths.has(t.path)) return false; // Evitamos duplicados con la cola normal
        return true;
    });

    playerQueue = [...head, ...filteredPartyTracks, ...tail];
    if (typeof updateQueueUI === 'function') updateQueueUI();
}

window.playPartySongNow = async function (itemId, options = {}) {
    try {
        const res = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        const st = await res.json();
        window._krkPartyHostSid = st.host_sid || window._krkPartyHostSid || '';
        window._krkPartyHostName = st.host_name || window._krkPartyHostName || '';

        if (!options.forceLocal && !window._isThisDevicePartyHost(st.host_sid)) {
            const targetSid = st.host_sid || window._getDesiredPartyHost().sid;
            if (targetSid && targetSid !== MY_SESSION_ID && typeof sendCommand === 'function') {
                await sendCommand(targetSid, 'party_play_now_' + itemId);
                showToast(`📡 Reproduciendo en ${st.host_name || window._getDesiredPartyHost().name}`, 'success');
            }
            return;
        }

        const target = (st.queue || []).find(q => q.id === itemId);
        if (!target) return;
        if (target.status === 'error') {
            showToast('Esa canción web falló al prepararse', 'error');
            return;
        }
        if (target.status === 'preparing') {
            showToast('Preparando audio web…', 'info');
        }
        const trackObj = _buildPartyTrackObj(target);

        if (typeof playerQueue !== 'undefined' && Array.isArray(playerQueue)) {
            if (playerQueue.length === 0 || currentTrackIndex < 0) {
                playerQueue = [trackObj];
                currentTrackIndex = 0;
            } else {
                // Insertar justo después de la actual y saltar a ella
                playerQueue.splice(currentTrackIndex + 1, 0, trackObj);
                currentTrackIndex = currentTrackIndex + 1;
            }
            if (typeof updateQueueUI === 'function') updateQueueUI();
            if (typeof playTrack === 'function') playTrack(trackObj);
        }
    } catch (e) {}
};

// Sincronizar estado inicial del Modo Fiesta al cargar la app
setTimeout(async () => {
    try {
        const r = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        if (r.ok) {
            const st = await r.json();
            window._krkPartyActive = Boolean(st.active);
            window._krkPartyHostSid = st.host_sid || '';
            window._krkPartyHostName = st.host_name || '';
            window._krkPartyCursor = st.sync_cursor ?? window._krkPartyCursor;
            updatePartyTopBarButtons(window._krkPartyActive);
            if (window._krkPartyActive) {
                (st.queue || []).forEach(q => { if (q && q.id) window._krkSeenPartyIds.add(q.id); });
                syncPartyQueueToPlayer(st.queue || [], st.host_sid);
                iniciarPartySyncLoop();
            }
        }
    } catch (e) {}
}, 1500);

window.skipPartySong = async function (itemId) {
    try {
        await fetch('/api/party/mark-consumed', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item_id: itemId })
        });
        const res = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        const st = await res.json();
        window._krkPartyHostSid = st.host_sid || '';
        window._krkPartyHostName = st.host_name || '';
        syncPartyQueueToPlayer(st.queue || [], st.host_sid);
        if (!window._isThisDevicePartyHost(st.host_sid) && st.host_sid && typeof sendCommand === 'function') {
            sendCommand(st.host_sid, 'party_sync_now');
        }
        renderPartyModalContent(st);
        showToast('Canción retirada de la fiesta', 'info');
    } catch (e) {}
};

window.limpiarColaFiesta = async function () {
    try {
        await fetch('/api/party/clear', { method: 'POST' });
        const res = await fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' });
        const st = await res.json();
        window._krkPartyHostSid = st.host_sid || '';
        window._krkPartyHostName = st.host_name || '';
        syncPartyQueueToPlayer(st.queue || [], st.host_sid);
        if (!window._isThisDevicePartyHost(st.host_sid) && st.host_sid && typeof sendCommand === 'function') {
            sendCommand(st.host_sid, 'party_sync_now');
        }
        renderPartyModalContent(st);
        showToast('Cola de fiesta vaciada', 'info');
    } catch (e) {}
};

function iniciarPartySyncLoop() {
    if (window._krkPartyPollTimer) clearInterval(window._krkPartyPollTimer);
    window._krkPartyPollTimer = setInterval(async () => {
        if (!window._krkPartyActive) return;
        try {
            const res = await fetch(`/api/party/host-sync?cursor=${window._krkPartyCursor}&_t=${Date.now()}`, { cache: 'no-store' });
            if (!res.ok) return;
            const data = await res.json();
            if (!data.active) {
                window._krkPartyActive = false;
                window._krkPartyHostSid = '';
                window._krkPartyHostName = '';
                updatePartyTopBarButtons(false);
                detenerPartySyncLoop();
                return;
            }
            window._krkPartyHostSid = data.host_sid || '';
            window._krkPartyHostName = data.host_name || '';
            const prevCursor = window._krkPartyCursor;
            window._krkPartyCursor = data.sync_cursor ?? window._krkPartyCursor;

            if (data.has_changes || window._krkPartyCursor !== prevCursor) {
                syncPartyQueueToPlayer(data.queue || [], data.host_sid);
                const modal = document.getElementById('krk-party-host-modal');
                if (modal && !modal.classList.contains('hidden')) {
                    fetch('/api/party/status?_t=' + Date.now(), { cache: 'no-store' }).then(r => r.json()).then(renderPartyModalContent).catch(() => {});
                }
            }
        } catch (e) {}
    }, 3000);
}

function detenerPartySyncLoop() {
    if (window._krkPartyPollTimer) {
        clearInterval(window._krkPartyPollTimer);
        window._krkPartyPollTimer = null;
    }
}

async function cargarHistorialFiesta() {
    const listEl = document.getElementById('dl-party-list');
    const badgeEl = document.getElementById('dl-party-badge');
    if (listEl) {
        listEl.innerHTML = '<div class="p-6 text-center text-zinc-400 text-xs"><i class="fa-solid fa-circle-notch fa-spin text-emerald-400 mr-2"></i>Cargando sugerencias de fiesta...</div>';
    }
    try {
        const hdrs = (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {};
        const res = await fetch('/api/party/external-requests?_t=' + Date.now(), { headers: hdrs, cache: 'no-store' });
        const data = await res.json();
        const items = (data && Array.isArray(data.items)) ? data.items : [];
        if (badgeEl) {
            badgeEl.textContent = String(items.length);
            badgeEl.classList.toggle('hidden', items.length === 0);
        }
        if (!listEl) return;
        if (!items.length) {
            listEl.innerHTML = '<div class="p-8 text-center text-zinc-500 text-xs">No hay canciones externas pedidas en Modo Fiesta todavía.</div>';
            return;
        }
        listEl.innerHTML = items.map(it => {
            const safeTitle = escapeHtml(it.title || 'Canción');
            const safeArtist = escapeHtml(it.artist || 'Desconocido');
            const safeGuest = escapeHtml(it.guest_name || 'Invitado');
            const safeUrl = escapeHtml(it.source_url || '');
            const safeId = escapeHtml(it.id || '');
            const safeCover = escapeHtml(it.cover || '/assets/kraken-512.png');
            const srcBadge = it.source === 'spotify'
                ? '<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[9px] font-bold">Spotify</span>'
                : '<span class="px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 text-[9px] font-bold">YouTube</span>';
            return `
                <div class="flex items-center gap-3 p-3 rounded-xl bg-black/40 border border-white/5 hover:border-emerald-500/30 transition">
                    <img src="${safeCover}" class="w-11 h-11 rounded-lg object-cover bg-zinc-900 shrink-0" onerror="this.src='/assets/kraken-512.png'">
                    <div class="min-w-0 flex-1">
                        <div class="text-xs font-bold text-white truncate">${safeTitle}</div>
                        <div class="text-[11px] text-zinc-400 truncate">${safeArtist}</div>
                        <div class="flex flex-wrap items-center gap-1.5 text-[10px] text-zinc-500 mt-0.5">
                            ${srcBadge}
                            <span>Pedida por <b class="text-zinc-300">${safeGuest}</b></span>
                            ${Number(it.request_count) > 1 ? `<span class="text-amber-400 font-bold">×${Number(it.request_count)}</span>` : ''}
                        </div>
                    </div>
                    <div class="flex items-center gap-1.5 shrink-0">
                        <button type="button" data-url="${safeUrl}" data-req-id="${safeId}"
                            onclick="descargarDesdeFiesta(this.dataset.url, this.dataset.reqId)"
                            class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[11px] font-bold flex items-center gap-1 transition">
                            <i class="fa-solid fa-download"></i><span>Descargar</span>
                        </button>
                        <button type="button" data-req-id="${safeId}"
                            onclick="descartarPedidoFiesta(this.dataset.reqId, false)"
                            title="Quitar de la lista"
                            class="w-8 h-8 rounded-lg bg-white/5 hover:bg-red-500/20 text-zinc-400 hover:text-red-300 flex items-center justify-center transition">
                            <i class="fa-solid fa-trash text-[11px]"></i>
                        </button>
                    </div>
                </div>`;
        }).join('');
    } catch (e) {
        if (listEl) listEl.innerHTML = '<div class="p-6 text-center text-red-400 text-xs">No se pudo cargar el historial de fiesta.</div>';
    }
}

window.descargarDesdeFiesta = function (sourceUrl, reqId) {
    if (!sourceUrl) return;
    switchDownloaderTab('downloader');
    const urlInput = document.getElementById('url-input');
    if (urlInput) {
        urlInput.value = sourceUrl;
    }
    if (typeof analizar === 'function') {
        analizar();
    }
    if (reqId && typeof showToast === 'function') {
        showToast('Analizando canción de la fiesta para descargar...', 'info');
    }
};

window.descartarPedidoFiesta = async function (reqId, clearAll = false) {
    try {
        const hdrs = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
            ? { ...window.krakenAuth.headers(), 'Content-Type': 'application/json' }
            : { 'Content-Type': 'application/json' };
        await fetch('/api/party/external-requests/dismiss', {
            method: 'POST',
            headers: hdrs,
            body: JSON.stringify({ id: reqId || '', clear_all: Boolean(clearAll) })
        });
        cargarHistorialFiesta();
    } catch (_) {}
};
// (cargarEstadisticas antigua eliminada - se usa la version con pestanas definida arriba)

/**
 * `formatDuration(secs)`
 * Convierte segundos totales en una cadena legible de horas y minutos.
 */
function formatDuration(secs) {
    if (!secs) return '0m';
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    return h > 0 ? `${h}h ${m}m` : `${m}m`;
}
/**
 * `resetFilters()`
 * Limpia todos los filtros de búsqueda y recarga la vista principal de biblioteca.
 */
function resetFilters() {
    filters = { folder: 'all', artist: 'all', album: 'all', rating: 'all', playlist: 'all', genre: 'all', sort: 'default' };

    const titleDesktop = document.getElementById('lib-title-desktop');
    const titleMobile = document.getElementById('lib-title-mobile');
    const newTitle = getCurrentLibraryTitle();

    if (titleDesktop) titleDesktop.innerText = newTitle;
    if (titleMobile) titleMobile.innerText = newTitle;

    renderLib();
    renderSidebarLists();
}
/**
 * `toggleSelectAll(source)`
 * Marca o desmarca todos los ítems en la lista del descargador.
 */
function toggleSelectAll(source) {
    const isChecked = source.checked;
    const term = (document.getElementById('dl-search')?.value || '').toLowerCase();

    const visibleNotOwned = downloadList
        .map((v, i) => ({ v, i }))
        .filter(item =>
            (item.v.title || '').toLowerCase().includes(term) &&
            item.v._dlStatus !== 'done' &&
            !item.v.is_downloaded &&
            !item.v.in_library &&
            !item.v.is_duplicate_in_list
        )
        .map(item => item.i);

    if (isChecked) {
        visibleNotOwned.forEach(i => selectedDownloadIndices.add(i));
    } else {
        visibleNotOwned.forEach(i => selectedDownloadIndices.delete(i));
    }

    renderDownloadList();
}

/**
 * `openSidebar()`
 * Abre el cajón de navegación lateral (drawer) y activa el fondo oscuro.
 */
function openSidebar() {
    const sb = document.getElementById('main-sidebar');
    const bd = document.getElementById('sidebar-backdrop');
    if (!sb || !bd) return;
    sb.classList.remove('hidden');
    sb.classList.add('sidebar-open');
    bd.classList.add('show');
    document.body.classList.add('sidebar-open');
}

/**
 * `closeSidebar()`
 * Cierra el cajón de navegación lateral.
 */
function closeSidebar() {
    const sb = document.getElementById('main-sidebar');
    const bd = document.getElementById('sidebar-backdrop');
    if (!sb || !bd) return;
    sb.classList.remove('sidebar-open');
    bd.classList.remove('show');
    document.body.classList.remove('sidebar-open');
}

/**
 * `toggleSidebar()`
 * Alterna la visibilidad de la barra lateral de navegación.
 */
function toggleSidebar() {
    const sb = document.getElementById('main-sidebar');
    if (!sb) return;
    if (sb.classList.contains('sidebar-open')) closeSidebar();
    else openSidebar();
}

/**
 * `borrarArchivo(path)`
 * Elimina un archivo multimedia desde su tarjeta o fila (solo administrador).
 */
async function borrarArchivo(path) {
    const safePath = typeof safeDecodePath === 'function' ? safeDecodePath(path) : path;
    if (!confirm("¿Enviar este archivo a la Papelera?")) return;
    if (!ensureAdmin()) return;

    const res = await fetch('/borrar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file: safePath })
    });

    const data = await res.json();
    if (data.ok) {
        // ESTO ES CLAVE: Recargar la librería para ver que ya no está
        await cargarLib();
        showToast("Archivo eliminado", "success");
    } else {
        clearPinIfInvalid(data && data.error);
        showToast((data && data.error) || "Error al eliminar", "error");
    }
}
/**
 * `cleanGhosts()`
 * Ejecuta la limpieza de entradas huérfanas en la base de datos cuyos archivos ya no existen en disco.
 */
async function cleanGhosts() {
    // Usamos comillas dobles normales para evitar errores
    if (!confirm("Esto revisará todo tu historial y borrará las entradas de archivos que ya no existen en el disco. ¿Continuar?")) return;

    const btn = document.activeElement;
    if (btn) btn.disabled = true;

    try {
        const res = await fetch('/clean_ghosts', { method: 'POST' });
        const data = await res.json();

        if (data.ok) {
            if (data.count > 0) {
                var msg = "✨ ¡Listo!\nSe eliminaron " + data.count + " fantasmas del historial.";

                if (data.names.length > 0) {
                    msg += "\n\nAlgunos eliminados:\n- " + data.names.slice(0, 5).join('\n- ');
                }

                if (data.names.length > 5) {
                    msg += "\n... y más.";
                }

                showToast(msg);

                if (typeof cargarLib === 'function') await cargarLib();

            } else {
                showToast("Tu historial está limpio. No se encontraron fantasmas.", "info");
            }
        } else {
            showToast("Hubo un error al intentar limpiar.", "error");
        }
    } catch (e) {
        showToast("Error de conexión: " + e);
    }

    if (btn) btn.disabled = false;
}
/**
 * `removeFromPlaylist(plName, filePath, e)`
 * Elimina una pista de la playlist activa.
 */
async function removeFromPlaylist(plName, filePath, e) {
    // Detener la propagación para que no reproduzca la canción al borrar
    if (e) e.stopPropagation();

    // Confirmación simple
    if (!confirm("¿Quitar esta canción de la lista?")) return;

    const res = await fetch('/playlist/remove_item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ playlist: plName, file: filePath, owner: window.MY_EMAIL })
    });

    const data = await res.json();

    if (data.ok) {
        await cargarLib(); // Recargar visualmente
    } else {
        showToast("Error al quitar la canción.", "error");
    }
}

// Función EXCLUSIVA para el botón naranja de la fila (Nombre único)
/**
 * `quitarDeListaRow(plName, filePath, e)`
 * Elimina inmediatamente una canción de la playlist actual desde el botón de su fila.
 */
async function quitarDeListaRow(plName, filePath, e) {
    // Evita que se reproduzca la canción al dar clic
    if (e) e.stopPropagation();

    if (!confirm("¿Sacar esta canción de la lista?")) return;

    const res = await fetch('/playlist/remove_item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ playlist: plName, file: filePath, owner: window.MY_EMAIL })
    });

    const data = await res.json();
    if (data.ok) {
        await cargarLib(); // Recargar para ver que desaparece
    } else {
        showToast("Error al quitar la canción.", "error");
    }
}

/**
 * `closeDuplicatesPanel()`
 * Cierra el modal del escáner de archivos duplicados.
 */
function closeDuplicatesPanel() {
    const panel = document.getElementById('duplicates-panel-overlay');
    if (panel) panel.remove();
}

/**
 * `duplicateSize(bytes)`
 * Formatea el tamaño en bytes a MB o GB para el panel de duplicados.
 */
function duplicateSize(bytes) {
    const value = Number(bytes || 0);
    if (!value) return 'Tamaño desconocido';
    if (value >= 1073741824) return (value / 1073741824).toFixed(2) + ' GB';
    return (value / 1048576).toFixed(1) + ' MB';
}

/**
 * `showDuplicatesPanel()`
 * Construye y muestra la interfaz de detección y gestión de archivos duplicados.
 */
function showDuplicatesPanel() {
                closeDuplicatesPanel();
                const overlay = document.createElement('div');
                overlay.id = 'duplicates-panel-overlay';
                overlay.className = 'fixed inset-0 z-[2147483000] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4';
                overlay.innerHTML = `
                    <div class="w-full max-w-5xl max-h-[90vh] overflow-hidden rounded-2xl bg-[#101113] border border-amber-500/20 shadow-2xl flex flex-col">
                        <div class="flex items-center justify-between gap-4 p-5 border-b border-white/10">
                            <div>
                                <h2 class="text-white text-lg font-bold flex items-center gap-2"><i class="fa-solid fa-copy text-amber-400"></i> Posibles duplicados</h2>
                                <p class="text-zinc-400 text-xs mt-1">Solo analiza música, no video. Son sugerencias: nada se borra sin que tú lo decidas, y lo borrado va a la Papelera.</p>
                            </div>
                            <div class="flex items-center gap-2">
                                <button onclick="startDuplicateScan()" class="px-3 py-2 rounded-lg bg-amber-500/15 hover:bg-amber-500 text-amber-300 hover:text-black border border-amber-500/30 text-xs font-bold transition"><i class="fa-solid fa-magnifying-glass mr-1"></i> Analizar biblioteca</button>
                                <button onclick="closeDuplicatesPanel()" class="w-9 h-9 rounded-lg bg-white/5 hover:bg-white/10 text-zinc-300"><i class="fa-solid fa-xmark"></i></button>
                            </div>
                        </div>
                        <div id="duplicates-panel-status" class="hidden px-5 py-3 text-xs text-amber-300 bg-amber-500/5 border-b border-amber-500/10"></div>
                        <div id="duplicates-panel-result" class="hidden px-5 py-3 text-xs border-b border-white/10" style="flex:0 0 auto;max-height:9rem;overflow-y:auto;color:#d4d4d8;"></div>
                        <div id="duplicates-panel-content" style="min-height:0;flex:1;overflow:hidden;padding:1.25rem;display:flex;flex-direction:column;gap:1rem;"><div style="text-align:center;padding:3rem 0;color:#71717a;"><i class="fa-solid fa-spinner fa-spin" style="margin-right:0.5rem;"></i>Cargando...</div></div>
                    </div>`;
                overlay.addEventListener('click', e => { if (e.target === overlay) closeDuplicatesPanel(); });
                document.body.appendChild(overlay);
                loadDuplicateCandidates();
            }

            const duplicateGroups = [];
            const duplicateKeepers = new Map(); // grupo -> copia que eligió el usuario

            /**
             * `duplicateCategory(group)`
             * Solo lo idéntico byte a byte puede seleccionarse en lote; con álbumes distintos se revisa a mano.
             */
            function duplicateCategory(group) {
                const albums = new Set(group.items.map(item => String(item.album || '').trim().toLowerCase()).filter(Boolean));
                return group.kind === 'exact' && albums.size <= 1 ? 'exact' : 'review';
            }

            function duplicateItemInfo(item) {
                const secs = Math.round(Number(item.duration_sec || 0));
                const length = secs ? `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}` : 'Duración desconocida';
                const quality = [item.format, item.bitrate_kbps ? `${item.bitrate_kbps} kbps` : '', item.lossless ? 'Sin pérdida' : ''].filter(Boolean).join(' · ');
                return `
                    <div style="display:flex;align-items:flex-start;gap:0.6rem;min-width:0;">
                        <img src="/caratula/${encodeURIComponent(item.path)}" onerror="this.onerror=null; this.src='/static/default_cover.jpg'" style="width:2.5rem;height:2.5rem;border-radius:0.4rem;object-fit:cover;background:#000;flex-shrink:0;">
                        <div style="min-width:0;flex:1;">
                            <div style="font-size:0.75rem;color:#fff;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(item.title || item.filename || 'Sin título')}</div>
                            <div style="font-size:0.6875rem;color:#34d399;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(item.artist || 'Artista desconocido')}</div>
                            <div style="font-size:0.65rem;color:#d4d4d8;font-weight:700;">${escapeHtml(quality)}${item.is_hidden ? ' · Oculta' : ''}${item.exists ? '' : ' · <span style="color:#fca5a5;">No está en el disco</span>'}</div>
                            <div style="font-size:0.6rem;color:#71717a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(item.album || 'Sin álbum')} · ${length} · ${duplicateSize(item.size_bytes)}</div>
                            <div style="font-size:0.58rem;color:#52525b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${escapeHtml(item.path || '')}">${escapeHtml(item.path || '')}</div>
                        </div>
                    </div>`;
            }

            /**
             * `duplicateGroupHtml(index)`
             * Dibuja un grupo: la copia que se conserva a la izquierda y las demás a la derecha.
             */
            function duplicateGroupHtml(index) {
                const group = duplicateGroups[index];
                const isExact = group.kind === 'exact';
                const origin = group.items.find(item => item.id === group.keep_id) || group.items[0];
                const duplicates = group.items.filter(item => item !== origin);
                group.items.forEach(item => duplicateSelectedItems.set(String(item.id), { item, index }));
                const small = 'padding:0.3rem 0.45rem;border-radius:0.4rem;font-size:0.6rem;font-weight:700;cursor:pointer;';
                return `
                    <section class="duplicate-group" id="duplicate-group-${index}" data-duplicate-category="${duplicateCategory(group)}" style="flex:0 0 auto;min-height:8rem;border:1px solid rgba(255,255,255,0.1);border-radius:0.75rem;background:rgba(255,255,255,0.025);overflow:hidden;">
                        <div style="padding:0.65rem 0.8rem;background:rgba(245,158,11,0.08);border-bottom:1px solid rgba(255,255,255,0.08);display:flex;align-items:center;gap:0.6rem;flex-wrap:wrap;">
                            <span style="color:${isExact ? '#fca5a5' : '#fcd34d'};font-size:0.7rem;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;"><i class="fa-solid ${isExact ? 'fa-clone' : 'fa-copy'}" style="margin-right:0.4rem;"></i>${isExact ? 'Mismo contenido' : 'Posible duplicado'}</span>
                            <span style="color:#71717a;font-size:0.65rem;">${escapeHtml(group.reason || '')}</span>
                            <button onclick="duplicateDismiss(${index})" title="No volver a sugerir este grupo mientras los archivos no cambien" style="${small}margin-left:auto;background:rgba(255,255,255,0.06);color:#d4d4d8;border:1px solid rgba(255,255,255,0.1);">Descartar sugerencia</button>
                        </div>
                        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:0.75rem;padding:0.75rem;align-items:start;">
                            <div style="border:1px solid rgba(52,211,153,0.25);border-radius:0.65rem;padding:0.75rem;background:rgba(16,185,129,0.06);min-width:0;">
                                <div style="font-size:0.6rem;color:#34d399;font-weight:800;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.55rem;"><i class="fa-solid fa-star" style="margin-right:0.3rem;"></i>Se conserva</div>
                                ${duplicateItemInfo(origin)}
                            </div>
                            <div style="min-width:0;">
                                <div style="font-size:0.6rem;color:#a1a1aa;font-weight:800;text-transform:uppercase;letter-spacing:0.08em;margin:0.15rem 0 0.45rem;">${duplicates.length} ${isExact ? 'copia' : 'archivo'}${duplicates.length === 1 ? '' : 's'} para revisar</div>
                                <div style="display:flex;flex-direction:column;gap:0.4rem;">
                                    ${duplicates.map(item => {
                                        const deletable = item.exists && origin.exists && !item.kept;
                                        return `
                                        <div class="duplicate-item-row" style="display:grid;grid-template-columns:${isExact ? '2rem ' : ''}minmax(0,1fr);gap:0.5rem;align-items:center;padding:0.5rem;border:1px solid rgba(255,255,255,0.08);border-radius:0.55rem;background:rgba(0,0,0,0.16);${item.is_hidden ? 'opacity:0.55;' : ''}">
                                            ${isExact ? `<input type="checkbox" class="dup-check" data-id="${item.id}" ${deletable ? '' : 'disabled'} ${duplicateSelectedIds.has(String(item.id)) ? 'checked' : ''} onchange="duplicateUpdateCounter()" aria-label="Seleccionar para borrar" style="accent-color:#fbbf24;width:1rem;height:1rem;justify-self:center;">` : ''}
                                            <div style="min-width:0;">
                                                ${duplicateItemInfo(item)}
                                                <div style="display:flex;align-items:center;gap:0.25rem;flex-wrap:wrap;margin-top:0.4rem;">
                                                    ${item.exists ? `<button onclick="duplicateKeep(${index}, ${item.id})" title="Conservar esta copia en lugar de la otra" style="${small}background:rgba(16,185,129,0.1);color:#6ee7b7;border:1px solid rgba(52,211,153,0.25);"><i class="fa-solid fa-star" style="margin-right:0.3rem;"></i>Conservar esta</button>` : ''}
                                                    <button onclick="duplicateAction('${item.is_hidden ? 'restore' : 'hide'}', ${item.id})" title="${item.is_hidden ? 'Restaurar' : 'Ocultar'}" style="${small}background:rgba(255,255,255,0.06);color:#d4d4d8;border:1px solid rgba(255,255,255,0.1);"><i class="fa-solid ${item.is_hidden ? 'fa-eye' : 'fa-eye-slash'}"></i></button>
                                                    ${deletable ? `<button onclick="duplicateAction('delete', ${item.id})" title="Enviar a la Papelera" style="${small}background:rgba(239,68,68,0.1);color:#fca5a5;border:1px solid rgba(239,68,68,0.25);"><i class="fa-solid fa-trash"></i></button>` : ''}
                                                </div>
                                            </div>
                                        </div>`;
                                    }).join('')}
                                </div>
                            </div>
                        </div>
                    </section>`;
            }

            /**
             * `duplicateKeep(index, mediaId)`
             * Cambia qué copia se conserva. Quita la selección del grupo para no borrar algo por error.
             */
            function duplicateKeep(index, mediaId) {
                const group = duplicateGroups[index];
                if (!group) return;
                group.keep_id = mediaId;
                duplicateKeepers.set(group.key, mediaId);
                group.items.forEach(item => duplicateSelectedIds.delete(String(item.id)));
                const section = document.getElementById(`duplicate-group-${index}`);
                if (section) section.outerHTML = duplicateGroupHtml(index);
                duplicateUpdateCounter();
            }

            /**
             * `duplicateDismiss(index)`
             * Guarda que el grupo no interesa; no se vuelve a sugerir mientras sus archivos no cambien.
             */
            async function duplicateDismiss(index) {
                const group = duplicateGroups[index];
                if (!group || !ensureAdmin()) return;
                for (const item of group.items) {
                    const res = await fetch('/api/duplicates/decision', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ media_id: item.id, group_key: group.key, decision: 'dismiss' })
                    });
                    const d = await res.json().catch(() => ({}));
                    if (!d.ok) { showToast(d.error || 'No se pudo guardar', 'error'); break; }
                }
                await loadDuplicateCandidates();
            }

            /**
             * `duplicateDelete(groups, allowDifferent)`
             * Pide al servidor que mande copias a la Papelera, grupo por grupo, y enseña qué pasó con cada archivo.
             */
            async function duplicateDelete(groups, allowDifferent = false) {
                const status = document.getElementById('duplicates-panel-status');
                const nameOf = id => duplicateSelectedItems.get(String(id))?.item?.path || `Archivo ${id}`;
                const results = [];
                let stopped = '';
                for (let i = 0; i < groups.length; i++) {
                    if (stopped) {
                        groups[i].delete_ids.forEach(id => results.push({ path: nameOf(id), ok: false, message: `No se procesó: ${stopped}` }));
                        continue;
                    }
                    if (status) status.textContent = `Comprobando y borrando... grupo ${i + 1} de ${groups.length}`;
                    try {
                        const res = await fetch('/api/duplicates/delete', {
                            method: 'POST', headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ groups: [groups[i]], allow_different: allowDifferent })
                        });
                        const d = await res.json().catch(() => ({}));
                        if (!d.ok) {
                            clearPinIfInvalid(d.error);
                            if (res.status === 401 || res.status === 403) stopped = d.error || 'sin permiso';
                            throw new Error(d.error || 'El servidor no respondió bien; vuelve a analizar para ver el estado');
                        }
                        results.push(...d.results);
                    } catch (error) {
                        groups[i].delete_ids.forEach(id => results.push({ path: nameOf(id), ok: false, message: error.message }));
                    }
                }
                duplicateSelectedIds.clear();
                const deleted = results.filter(r => r.ok).length;
                const box = document.getElementById('duplicates-panel-result');
                if (box) {
                    box.classList.remove('hidden');
                    box.innerHTML = `<div style="font-weight:800;margin-bottom:0.35rem;">${deleted} en la Papelera · ${results.length - deleted} sin borrar</div>`
                        + results.slice().sort((a, b) => Number(a.ok) - Number(b.ok)).map(r =>
                            `<div style="color:${r.ok ? '#6ee7b7' : '#fca5a5'};overflow-wrap:anywhere;"><i class="fa-solid ${r.ok ? 'fa-check' : 'fa-triangle-exclamation'}" style="margin-right:0.35rem;"></i>${escapeHtml(r.path || 'Archivo')}: ${escapeHtml(r.message || '')}</div>`).join('');
                }
                await loadDuplicateCandidates();
                if (deleted) cargarLib();
            }

            /**
             * `loadDuplicateCandidates(offset = 0)`
             * Consulta `/api/duplicates` y renderiza los grupos de duplicados exactos y posibles variantes.
             */
            async function loadDuplicateCandidates(offset = 0) {
                const content = document.getElementById('duplicates-panel-content');
                if (!content) return;
                try {
                    const res = await fetch(`/api/duplicates?limit=60&offset=${offset}`);
                    const data = await res.json();
                    if (!data.ok) throw new Error(data.error || 'No se pudo leer el informe');
                    const status = document.getElementById('duplicates-panel-status');
                    if (status) {
                        status.classList.remove('hidden');
                        status.textContent = data.group_count
                            ? `${data.group_count} grupos y ${data.item_count} archivos para revisar.`
                            : 'No hay candidatos todavía. Pulsa Analizar biblioteca para buscar.';
                    }
                    if (!data.groups?.length && offset === 0) {
                        content.innerHTML = '<div style="text-align:center;padding:4rem 0;color:#71717a;"><i class="fa-solid fa-circle-check" style="color:#34d399;font-size:2rem;margin-bottom:0.75rem;"></i><div>No se encontraron duplicados pendientes.</div><div style="font-size:0.75rem;margin-top:0.5rem;">Las versiones marcadas como Live, Acoustic, Remix o similares se mantienen separadas.</div></div>';
                        return;
                    }
                    if (offset === 0) {
                        duplicateSelectedIds.clear();
                        duplicateSelectedItems.clear();
                        duplicateGroups.length = 0;
                    }
                    const renderedGroups = data.groups.map(group => {
                        const chosen = duplicateKeepers.get(group.key);
                        if (group.items.some(item => item.id === chosen && item.exists)) group.keep_id = chosen;
                        const index = duplicateGroups.push(group) - 1;
                        return { category: duplicateCategory(group), html: duplicateGroupHtml(index) };
                    });
                    const exactGroupsHtml = renderedGroups.filter(group => group.category === 'exact').map(group => group.html).join('');
                    const reviewGroupsHtml = renderedGroups.filter(group => group.category === 'review').map(group => group.html).join('');
                    const groupsHtml = `
                        <div class="duplicate-section-stack" style="flex:0 0 auto;display:flex;flex-direction:column;gap:0.75rem;">
                            ${exactGroupsHtml}
                        </div>
                        ${reviewGroupsHtml ? `<details style="flex:0 0 auto;border:1px solid rgba(251,191,36,0.18);border-radius:0.75rem;background:rgba(251,191,36,0.03);overflow:hidden;"><summary style="cursor:pointer;padding:0.75rem 0.9rem;color:#fcd34d;font-size:0.7rem;font-weight:800;list-style:none;"><i class="fa-solid fa-chevron-right" style="margin-right:0.45rem;"></i>Revisar a mano: álbum distinto o posible duplicado (${renderedGroups.filter(group => group.category === 'review').length} grupos)</summary><div class="duplicate-section-stack" style="flex:0 0 auto;display:flex;flex-direction:column;gap:0.75rem;padding:0.75rem;border-top:1px solid rgba(251,191,36,0.12);">${reviewGroupsHtml}</div></details>` : ''}`;
                    const oldMore = document.getElementById('duplicates-load-more');
                    if (oldMore) oldMore.remove();
                    if (offset === 0) {
                        content.innerHTML = `<div id="duplicates-scroll-area" style="flex:1 1 auto;min-height:0;overflow-y:auto;overflow-x:hidden;display:flex;flex-direction:column;gap:0.75rem;">${groupsHtml}</div><div id="duplicate-global-actions" style="flex:0 0 auto;display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:0.75rem;padding:0.75rem 0;border-top:1px solid rgba(255,255,255,0.08);color:#a1a1aa;font-size:0.7rem;"><span id="duplicate-selected-count">0 seleccionados</span><button onclick="duplicateToggleVisible(true)" style="padding:0.5rem 0.75rem;border-radius:0.5rem;font-size:0.6875rem;font-weight:700;background:rgba(251,191,36,0.1);color:#fcd34d;border:1px solid rgba(251,191,36,0.25);cursor:pointer;"><i class="fa-solid fa-check-double" style="margin-right:0.35rem;"></i>Seleccionar copias idénticas</button><button onclick="duplicateToggleVisible(false)" style="padding:0.5rem 0.75rem;border-radius:0.5rem;font-size:0.6875rem;font-weight:700;background:rgba(255,255,255,0.05);color:#d4d4d8;border:1px solid rgba(255,255,255,0.1);cursor:pointer;">Limpiar selección</button><button onclick="duplicateBulkDelete()" style="padding:0.5rem 0.875rem;border-radius:0.5rem;font-size:0.6875rem;font-weight:700;background:rgba(239,68,68,0.12);color:#fca5a5;border:1px solid rgba(239,68,68,0.3);cursor:pointer;"><i class="fa-solid fa-trash-can" style="margin-right:0.35rem;"></i>Enviar a la Papelera</button></div>`;
                    } else {
                        document.getElementById('duplicates-scroll-area')?.insertAdjacentHTML('beforeend', groupsHtml);
                    }
                    if (data.has_more) {
                        document.getElementById('duplicates-scroll-area')?.insertAdjacentHTML('beforeend', `<div id="duplicates-load-more" style="display:flex;justify-content:center;padding:0.75rem 0;"><button onclick="loadDuplicateCandidates(${offset + data.groups.length})" style="padding:0.5rem 1rem;border-radius:0.5rem;background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.1);color:#d4d4d8;font-size:0.75rem;font-weight:700;cursor:pointer;"><i class="fa-solid fa-chevron-down" style="margin-right:0.5rem;"></i>Cargar más grupos</button></div>`);
                    }
                } catch (error) {
                    content.innerHTML = `<div style="text-align:center;padding:3rem 0;color:#f87171;">${escapeHtml(error.message || 'Error al cargar duplicados')}</div>`;
                }
            }

            /**
             * `startDuplicateScan()`
             * Inicia en el servidor el escaneo de hashes y nombres para detectar duplicados.
             */
            async function startDuplicateScan() {
                if (!ensureAdmin()) return;
                const status = document.getElementById('duplicates-panel-status');
                if (status) { status.classList.remove('hidden'); status.textContent = 'Analizando archivos candidatos. Esto puede tardar un poco...'; }
                try {
                    const response = await fetch('/api/duplicates/scan', {
                        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({})
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || 'No se pudo iniciar el análisis');
                    const poll = async () => {
                        const result = await fetch('/api/duplicates/status').then(r => r.json());
                        const scan = result.status || {};
                        if (status) status.textContent = scan.active ? `Analizando biblioteca... ${scan.percent || 0}%` : (scan.error ? `Error: ${scan.error}` : 'Análisis terminado.');
                        if (scan.active) setTimeout(poll, 1200);
                        else {
                            await loadDuplicateCandidates();
                            const box = document.getElementById('duplicates-panel-result');
                            if (box) {
                                const lines = [];
                                if (scan.error) lines.push(`No se terminó el análisis: ${scan.error}`);
                                if (scan.unreadable) lines.push(`${scan.unreadable} archivo(s) no se pudieron leer y no se compararon.`);
                                if (scan.missing) lines.push(`${scan.missing} archivo(s) de la biblioteca ya no están en el disco.`);
                                box.classList.toggle('hidden', !lines.length);
                                box.innerHTML = lines.concat(scan.problems || []).map((line, i) =>
                                    `<div style="overflow-wrap:anywhere;color:${i < lines.length ? '#fcd34d' : '#a1a1aa'};">${escapeHtml(line)}</div>`).join('');
                            }
                            if (!scan.error) cargarLib();
                        }
                    };
                    poll();
                } catch (error) {
                    if (status) status.textContent = error.message || 'No se pudo iniciar el análisis.';
                }
            }

            /**
             * `duplicateAction(action, mediaId)`
             * Envía a la Papelera, oculta o restaura un archivo del panel.
             */
            async function duplicateAction(action, mediaId) {
                if (action === 'delete') {
                    const entry = duplicateSelectedItems.get(String(mediaId));
                    const group = entry && duplicateGroups[entry.index];
                    const keeper = group?.items.find(item => item.id === group.keep_id);
                    if (!keeper) return;
                    const isExact = group.kind === 'exact';
                    const warning = isExact ? '' : 'Estos dos archivos NO son idénticos. Escúchalos antes si tienes dudas.\n\n';
                    if (!confirm(`${warning}Se enviará a la Papelera:\n${entry.item.path}\n\nSe conserva:\n${keeper.path}`)) return;
                    if (!ensureAdmin()) return;
                    await duplicateDelete([{ keep_id: keeper.id, delete_ids: [mediaId] }], !isExact);
                    return;
                }
                if (!ensureAdmin()) return;
                const res = await fetch('/api/duplicates/hide', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ media_id: mediaId, hidden: action === 'hide' })
                });
                const d = await res.json().catch(() => ({}));
                if (!d.ok) { clearPinIfInvalid(d.error); showToast(d.error || 'No se pudo cambiar', 'error'); return; }
                await loadDuplicateCandidates();
                cargarLib();
            }

            /**
             * `duplicateToggleVisible(checked)`
             * Selecciona o deselecciona todos los duplicados sugeridos en pantalla.
             */
            function duplicateToggleVisible(checked) {
                const selector = checked
                    ? '.duplicate-group[data-duplicate-category="exact"] .dup-check:not(:disabled)'
                    : '.duplicate-group .dup-check';
                document.querySelectorAll(selector).forEach(cb => {
                    cb.checked = checked;
                    const id = String(cb.dataset.id);
                    if (checked) duplicateSelectedIds.add(id);
                    else duplicateSelectedIds.delete(id);
                });
                duplicateUpdateCounter();
            }

            /**
             * `duplicateUpdateCounter()`
             * Actualiza el contador de archivos seleccionados para eliminación en el panel de duplicados.
             */
            function duplicateUpdateCounter() {
                document.querySelectorAll('.duplicate-group .dup-check').forEach(cb => {
                    const id = String(cb.dataset.id);
                    if (cb.checked) duplicateSelectedIds.add(id);
                    else duplicateSelectedIds.delete(id);
                });
                const counter = document.getElementById('duplicate-selected-count');
                if (counter) counter.textContent = `${duplicateSelectedIds.size} seleccionados`;
            }

            /**
             * `duplicateBulkDelete()`
             * Envía a la Papelera las copias idénticas marcadas por el usuario.
             */
            async function duplicateBulkDelete() {
                if (!duplicateSelectedIds.size) { showToast('Selecciona al menos un duplicado', 'error'); return; }
                const byGroup = new Map();
                for (const id of duplicateSelectedIds) {
                    const entry = duplicateSelectedItems.get(id);
                    const group = entry && duplicateGroups[entry.index];
                    if (!group || group.kind !== 'exact' || entry.item.id === group.keep_id) continue;
                    if (!byGroup.has(entry.index)) byGroup.set(entry.index, { keep_id: group.keep_id, delete_ids: [] });
                    byGroup.get(entry.index).delete_ids.push(entry.item.id);
                }
                const groups = Array.from(byGroup.values());
                const total = groups.reduce((sum, group) => sum + group.delete_ids.length, 0);
                if (!total) { showToast('No hay copias idénticas seleccionadas', 'error'); return; }
                if (!confirm(`¿Enviar ${total} archivo(s) a la Papelera? Antes de borrar cada uno, Kraken comprueba que la copia que se conserva es idéntica.`)) return;
                if (!ensureAdmin()) return;
                await duplicateDelete(groups);
            }

            window._rescanPollState = window._rescanPollState || {
                timer: null,
                hideTimer: null,
                inFlight: false,
                seenActive: false,
                runDoctor: false,
                waitTicks: 0,
                maxWaitTicks: 6,
                lastStage: '',
                dismissedStartTime: null
            };

            function _formatScanElapsed(startTimeSec) {
                if (!startTimeSec || Number(startTimeSec) <= 0) return '';
                const secs = Math.max(0, Math.floor((Date.now() / 1000) - Number(startTimeSec)));
                return secs >= 60 ? `${Math.floor(secs / 60)}m ${secs % 60}s` : `${secs}s`;
            }

            window.dismissScanBanner = function () {
                const st = window._rescanPollState;
                const banner = document.getElementById('kraken-global-scan-banner');
                if (banner) banner.classList.add('hidden');
                if (st) st.dismissedStartTime = banner?.dataset?.startTime || 'dismissed';
            };

            function _ensureGlobalScanBanner() {
                let banner = document.getElementById('kraken-global-scan-banner');
                if (banner) return banner;

                banner = document.createElement('div');
                banner.id = 'kraken-global-scan-banner';
                banner.className = 'hidden fixed bottom-24 right-4 z-[9500] w-80 max-w-[92vw] bg-[#0c1210]/95 backdrop-blur-xl border border-emerald-500/40 rounded-2xl p-3.5 shadow-[0_12px_40px_rgba(0,0,0,0.75)] text-white transition-all duration-300';
                banner.innerHTML = `
                    <div class="flex items-center justify-between gap-2">
                        <div class="flex items-center gap-2 min-w-0">
                            <i id="krk-scan-banner-icon" class="fa-solid fa-compact-disc fa-spin text-emerald-400 text-sm shrink-0"></i>
                            <span id="krk-scan-banner-stage" class="text-xs font-bold text-emerald-300 truncate">Indexando biblioteca...</span>
                        </div>
                        <div class="flex items-center gap-2 shrink-0">
                            <span id="krk-scan-banner-percent" class="text-[11px] font-black font-mono px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">0%</span>
                            <button type="button" onclick="window.dismissScanBanner()" class="w-5 h-5 rounded-full hover:bg-white/10 text-zinc-400 hover:text-white flex items-center justify-center transition" title="Ocultar aviso (seguirá en el menú lateral)">
                                <i class="fa-solid fa-xmark text-[11px]"></i>
                            </button>
                        </div>
                    </div>
                    <div class="w-full h-2 bg-zinc-800/90 rounded-full overflow-hidden my-2 border border-emerald-500/20">
                        <div id="krk-scan-banner-bar" class="h-full bg-gradient-to-r from-emerald-600 via-emerald-400 to-teal-300 transition-all duration-300 rounded-full relative" style="width: 0%">
                            <div class="absolute inset-0 bg-gradient-to-r from-transparent via-white/25 to-transparent animate-shimmer"></div>
                        </div>
                    </div>
                    <div class="flex items-center justify-between gap-2 text-[10px] text-zinc-300">
                        <span id="krk-scan-banner-detail" class="truncate flex-1 font-medium text-zinc-300">Preparando escaneo...</span>
                        <span id="krk-scan-banner-elapsed" class="font-mono text-emerald-400/80 shrink-0"></span>
                    </div>
                `;
                document.body.appendChild(banner);
                return banner;
            }

            /**
             * `syncRescanProgressUI(status)`
             * Actualiza simultáneamente la barra lateral y el banner flotante global con el progreso del escaneo.
             */
            window.syncRescanProgressUI = function (status) {
                if (!status || typeof status !== 'object') return;
                const st = window._rescanPollState;

                const btn = document.getElementById('btn-rescan');
                const progressContainer = document.getElementById('rescan-progress-container');
                const progressBar = document.getElementById('rescan-progress-bar');
                const percentText = document.getElementById('rescan-percent-text');
                const stageText = document.getElementById('rescan-stage-text');
                const messageText = document.getElementById('rescan-message');

                const stages = {
                    counting: 'Contando archivos...',
                    scanning: 'Indexando biblioteca...',
                    cleaning: 'Limpiando índice...',
                    auto_tag: 'Completando películas y series...',
                    kid_classify: 'Clasificando para niños...',
                    subtitles: 'Extrayendo subtítulos...',
                    done: 'Completado',
                    error: 'Error en escaneo',
                    idle: 'Listo'
                };

                const isActive = Boolean(status.active);
                const isDone = !isActive && status.stage === 'done';
                const isError = !isActive && status.stage === 'error';
                const isCounting = isActive && status.stage === 'counting';
                const percent = Math.max(0, Math.min(100, Number(status.percent || 0)));
                const barWidth = isCounting ? '18%' : (isActive ? `${Math.max(2, percent)}%` : `${percent}%`);
                const stageLabel = stages[status.stage] || status.stage || 'Procesando...';
                const countPrefix = (Number(status.total) > 0)
                    ? `${Number(status.processed || 0)}/${Number(status.total)}`
                    : (Number(status.processed) > 0 ? `${Number(status.processed)}` : '');
                const detailText = status.current_file
                    ? `${countPrefix ? countPrefix + ' · ' : ''}${status.current_file}`
                    : (status.message || stageLabel);
                const elapsedLabel = isActive ? _formatScanElapsed(status.start_time) : '';

                const authEl = document.getElementById('kraken-auth-screen');
                const authVisible = Boolean(authEl && window.getComputedStyle(authEl).display !== 'none');

                if (isActive) {
                    if (st.hideTimer) {
                        clearTimeout(st.hideTimer);
                        st.hideTimer = null;
                    }

                    if (progressContainer) progressContainer.classList.remove('hidden');
                    if (progressBar) {
                        progressBar.style.width = barWidth;
                        progressBar.classList.toggle('animate-pulse', isCounting);
                    }
                    if (percentText) percentText.textContent = isCounting ? '...' : `${percent}%`;
                    if (stageText) stageText.textContent = stageLabel;
                    if (messageText) messageText.textContent = status.message || detailText;

                    if (btn) {
                        btn.disabled = true;
                        btn.innerHTML = '<i class="fa-solid fa-spin fa-rotate"></i> <span>Escaneando...</span>';
                    }

                    const startKey = String(status.start_time || 'active');
                    if (!authVisible && st.dismissedStartTime !== startKey) {
                        const banner = _ensureGlobalScanBanner();
                        banner.dataset.startTime = startKey;
                        banner.classList.remove('hidden');
                        const bIcon = document.getElementById('krk-scan-banner-icon');
                        const bStage = document.getElementById('krk-scan-banner-stage');
                        const bPct = document.getElementById('krk-scan-banner-percent');
                        const bBar = document.getElementById('krk-scan-banner-bar');
                        const bDetail = document.getElementById('krk-scan-banner-detail');
                        const bElapsed = document.getElementById('krk-scan-banner-elapsed');

                        if (bIcon) bIcon.className = 'fa-solid fa-compact-disc fa-spin text-emerald-400 text-sm shrink-0';
                        if (bStage) bStage.textContent = stageLabel;
                        if (bPct) bPct.textContent = isCounting ? '...' : `${percent}%`;
                        if (bBar) {
                            bBar.style.width = barWidth;
                            bBar.classList.toggle('animate-pulse', isCounting);
                        }
                        if (bDetail) bDetail.textContent = detailText;
                        if (bElapsed) bElapsed.textContent = elapsedLabel ? `⏱ ${elapsedLabel}` : '';
                    }
                    return;
                }

                // Escaneo inactivo (finalizado o idle)
                if (btn && btn.disabled) {
                    btn.disabled = false;
                    btn.innerHTML = '<i class="fa-solid fa-rotate group-hover:rotate-180 transition-transform duration-500"></i> <span>Sincronizar</span>';
                }

                const existingBanner = document.getElementById('kraken-global-scan-banner');
                const sidebarVisible = Boolean(progressContainer && !progressContainer.classList.contains('hidden'));
                const bannerVisible = Boolean(existingBanner && !existingBanner.classList.contains('hidden'));

                if ((isDone || isError) && (sidebarVisible || bannerVisible || st.seenActive)) {
                    const finalPercent = isDone ? 100 : percent;
                    if (progressContainer) progressContainer.classList.remove('hidden');
                    if (progressBar) {
                        progressBar.classList.remove('animate-pulse');
                        progressBar.style.width = `${finalPercent}%`;
                    }
                    if (percentText) percentText.textContent = `${finalPercent}%`;
                    if (stageText) stageText.textContent = stageLabel;
                    if (messageText) messageText.textContent = status.message || stageLabel;

                    if (existingBanner && !authVisible && st.dismissedStartTime !== String(status.start_time || 'active')) {
                        existingBanner.classList.remove('hidden');
                        const bIcon = document.getElementById('krk-scan-banner-icon');
                        const bStage = document.getElementById('krk-scan-banner-stage');
                        const bPct = document.getElementById('krk-scan-banner-percent');
                        const bBar = document.getElementById('krk-scan-banner-bar');
                        const bDetail = document.getElementById('krk-scan-banner-detail');
                        const bElapsed = document.getElementById('krk-scan-banner-elapsed');

                        if (bIcon) {
                            bIcon.className = isError
                                ? 'fa-solid fa-triangle-exclamation text-red-400 text-sm shrink-0'
                                : 'fa-solid fa-circle-check text-emerald-400 text-sm shrink-0';
                        }
                        if (bStage) bStage.textContent = stageLabel;
                        if (bPct) bPct.textContent = `${finalPercent}%`;
                        if (bBar) {
                            bBar.classList.remove('animate-pulse');
                            bBar.style.width = `${finalPercent}%`;
                        }
                        if (bDetail) bDetail.textContent = status.message || stageLabel;
                        if (bElapsed) bElapsed.textContent = '';
                    }

                    if (!st.hideTimer) {
                        st.hideTimer = setTimeout(() => {
                            st.hideTimer = null;
                            if (progressContainer) progressContainer.classList.add('hidden');
                            const b = document.getElementById('kraken-global-scan-banner');
                            if (b) b.classList.add('hidden');
                        }, 2600);
                    }
                }
            };

            /**
             * `ensureRescanPolling(options)`
             * Inicia un observador único cada 600ms sobre `/estado` y recarga la biblioteca al terminar.
             */
            window.ensureRescanPolling = function (options = {}) {
                const st = window._rescanPollState;
                if (options.runDoctor) st.runDoctor = true;
                if (options.seenActive) st.seenActive = true;

                if (!st.timer) {
                    st.waitTicks = 0;
                    st.maxWaitTicks = options.expectStart ? 6 : 2;
                } else if (options.expectStart) {
                    st.waitTicks = 0;
                    st.maxWaitTicks = Math.max(st.maxWaitTicks, 6);
                }

                if (st.timer) return;

                const pollOnce = async () => {
                    if (st.inFlight) return;
                    st.inFlight = true;
                    try {
                        const res = await fetch('/estado', { cache: 'no-store' });
                        if (!res.ok) return;
                        const data = await res.json();
                        const status = data?.rescan_status;
                        if (!status) return;

                        if (status.active) {
                            st.seenActive = true;
                            st.waitTicks = 0;
                            st.lastStage = status.stage || st.lastStage;
                            window.syncRescanProgressUI(status);
                        } else {
                            if (st.seenActive) {
                                clearInterval(st.timer);
                                st.timer = null;
                                const shouldRunDoctor = st.runDoctor;
                                st.runDoctor = false;
                                st.lastStage = '';

                                window.syncRescanProgressUI(status);
                                st.seenActive = false;

                                // El panel "Poner al día" encadena varios pasos y recarga una sola vez al final
                                const autoTagRunning = Boolean(document.getElementById('maintenance-panel'));

                                if (!autoTagRunning) {
                                    if (typeof cargarLib === 'function') {
                                        try { await cargarLib(true); } catch (_) {}
                                    }
                                    if (shouldRunDoctor && typeof repairPlaylists === 'function') {
                                        showToast("🚑 Verificando salud de playlists...", "info");
                                        repairPlaylists(true);
                                    }
                                    if (status.stage === 'error') {
                                        showToast("❌ " + (status.message || "Error en la sincronización"), "error");
                                    } else {
                                        showToast("✅ " + (status.message || "Biblioteca sincronizada"), "success");
                                    }
                                }
                            } else {
                                st.waitTicks += 1;
                                if (st.waitTicks >= st.maxWaitTicks) {
                                    clearInterval(st.timer);
                                    st.timer = null;
                                    st.runDoctor = false;
                                    window.syncRescanProgressUI(status);
                                }
                            }
                        }
                    } catch (e) {
                        console.error('Error polling rescan status:', e);
                    } finally {
                        st.inFlight = false;
                    }
                };

                st.timer = setInterval(pollOnce, 600);
                pollOnce();
            };

            /**
             * `rescanLibrary()`
             * Inicia la sincronización/reescaneo de la biblioteca en disco mostrando el progreso en tiempo real.
             */
            async function rescanLibrary() {
                if (!ensureAdmin()) return;

                const btn = document.getElementById('btn-rescan');
                if (btn) {
                    btn.disabled = true;
                    btn.innerHTML = '<i class="fa-solid fa-spin fa-rotate"></i> <span>Escaneando...</span>';
                }

                window._rescanPollState.dismissedStartTime = null;
                window.syncRescanProgressUI({
                    active: true,
                    stage: 'counting',
                    total: 0,
                    processed: 0,
                    percent: 0,
                    message: 'Iniciando escaneo de disco...',
                    start_time: Date.now() / 1000
                });

                try {
                    const res = await fetch('/actualizar_cache');
                    const data = await res.json();

                    if (data.error) {
                        clearPinIfInvalid(data.error);
                        if (btn) {
                            btn.disabled = false;
                            btn.innerHTML = '<i class="fa-solid fa-rotate group-hover:rotate-180 transition-transform duration-500"></i> <span>Sincronizar</span>';
                        }
                        const pc = document.getElementById('rescan-progress-container');
                        if (pc) pc.classList.add('hidden');
                        const gb = document.getElementById('kraken-global-scan-banner');
                        if (gb) gb.classList.add('hidden');
                        alert(data.error);
                        return;
                    }

                    if (data.already_running) {
                        showToast("🔄 Ya hay un escaneo en curso. Mostrando progreso en vivo...", "info");
                        if (data.rescan_status) window.syncRescanProgressUI(data.rescan_status);
                        window.ensureRescanPolling({ runDoctor: true, seenActive: true, expectStart: true });
                        return;
                    }

                    if (data.ok) {
                        if (data.rescan_status && !data.rescan_status.active && data.rescan_status.stage === 'done') {
                            window._rescanPollState.seenActive = true;
                            window.syncRescanProgressUI(data.rescan_status);
                            window._rescanPollState.seenActive = false;
                            await cargarLib(true);
                            showToast("🚑 Verificando salud de playlists...", "info");
                            repairPlaylists(true);
                            showToast("✅ " + (data.rescan_status.message || "Biblioteca Sincronizada y Reparada"), "success");
                        } else {
                            showToast("💿 Escaneando disco duro...", "info");
                            if (data.rescan_status) window.syncRescanProgressUI(data.rescan_status);
                            window.ensureRescanPolling({
                                runDoctor: true,
                                seenActive: Boolean(data.rescan_status && data.rescan_status.active),
                                expectStart: true
                            });
                        }
                    }
                } catch (e) {
                    console.error(e);
                    if (btn) {
                        btn.disabled = false;
                        btn.innerHTML = '<i class="fa-solid fa-rotate group-hover:rotate-180 transition-transform duration-500"></i> <span>Sincronizar</span>';
                    }
                    showToast("❌ Error en la sincronización", "error");
                }
            }

            /**
             * `abrirPlaylist(nombre)`
             * Activa el filtro de una playlist específica y cierra el menú móvil.
             */
            function abrirPlaylist(nombre) {
                if (!libData.playlists[nombre]) {
                    showToast("Esta playlist no existe", "error");
                    return;
                }

                window.currentPlaylistName = nombre;
                window.krkResetSearchInputs();
                currentView = 'library';
                audioExploreActive = false;
                if (['podcasts', 'audiobooks'].includes(currentAudioSection)) currentAudioSection = 'general';

                // 1. Resetear TODO antes de aplicar
                filters = { ...defaults }; // ← Limpiar primero
                filters.playlist = nombre;

                // 2. Cambiar modo visual
                currentLibrary = 'playlist:' + nombre;
                currentPath = "";

                // 3. UI: Cambiar título DESKTOP Y MÓVIL
                const titleDesktop = document.getElementById('lib-title-desktop');
                const titleMobile = document.getElementById('lib-title-mobile');
                const playlistTitle = nombre;

                if (titleDesktop) titleDesktop.innerText = playlistTitle;
                if (titleMobile) titleMobile.innerText = playlistTitle;

                // 4. Resetear límite de renderizado y cerrar drawer en móvil
                renderLimit = renderStep;
                if (typeof closeSidebar === 'function') closeSidebar();

                // 5. Recargar vista (también si se abrió desde el descargador o las estadísticas).
                // Sin espera: un toque en ese instante caía sobre las canciones de la vista anterior.
                ver('library');
                renderLib(0);
                renderSidebarLists();
                if (typeof window.updatePlaylistDownloadButtons === 'function') {
                    window.updatePlaylistDownloadButtons();
                }
            }

            /**
             * `toggleDownloadSelection(idx, checked)`
             * Agrega o quita un índice del conjunto de descargas seleccionadas.
             */
            function toggleDownloadSelection(idx, checked) {
                if (checked) selectedDownloadIndices.add(idx);
                else selectedDownloadIndices.delete(idx);
                _syncDownloadSelectionUI();
            }

/**
 * `detectKrakenDeviceType()`
 * Clasifica el dispositivo actual en 'desktop', 'tablet' o 'mobile'.
 */
function detectKrakenDeviceType() {
    const ua = navigator.userAgent || '';
    const isNativeTvBridge = Boolean(!window.KRAKEN_MOBILE_APP && window.KrakenTV && (typeof window.KrakenTV.isTvDevice !== 'function' || window.KrakenTV.isTvDevice()));
    if (isNativeTvBridge || document.body?.classList?.contains('tv-mode') || /Android TV|SmartTV|HbbTV|GoogleTV|CrKey|Xbox|PlayStation|Nintendo|Web0S|Tizen|Viera|NetCast|Roku|AFT[ABKMR]/i.test(ua)) return 'tv';
    if (/ipad|tablet/i.test(ua)) return 'tablet';
    if (/mobi|android|iphone/i.test(ua)) return 'mobile';
    return 'desktop';
}

/**
 * `getKrakenDeviceName()`
 * Obtiene o infiere el nombre descriptivo del dispositivo actual para el radar.
 */
function getKrakenDeviceName() {
    let saved = localStorage.getItem('kraken_device_name');
    if (detectKrakenDeviceType() === 'tv' && (!saved || saved === 'PC Linux' || saved === 'Movil Kraken' || saved === 'tv')) {
        localStorage.setItem('kraken_device_name', 'Smart TV Kraken');
        return 'Smart TV Kraken';
    }
    if (saved) return saved;

    const ua = navigator.userAgent || '';
    const isNativeTvBridge = Boolean(!window.KRAKEN_MOBILE_APP && window.KrakenTV && (typeof window.KrakenTV.isTvDevice !== 'function' || window.KrakenTV.isTvDevice()));
    if (isNativeTvBridge || document.body?.classList?.contains('tv-mode') || /Android TV|SmartTV|HbbTV|GoogleTV|CrKey|Xbox|PlayStation|Nintendo|Web0S|Tizen|Viera|NetCast|Roku|AFT[ABKMR]/i.test(ua)) return 'tv';
    const type = detectKrakenDeviceType();
    const platform = navigator.platform || '';
    let inferred = type === 'tv' ? 'Smart TV Kraken' : (type === 'desktop' ? 'PC Kraken' : (type === 'tablet' ? 'Tablet Kraken' : 'Movil Kraken'));
    if (type === 'tv') {
        localStorage.setItem('kraken_device_name', inferred);
        return inferred;
    }

    if (/Win/i.test(platform)) inferred = 'PC Windows';
    else if (/Mac/i.test(platform)) inferred = 'Mac Kraken';
    else if (/Linux/i.test(platform)) inferred = 'PC Linux';
    else if (/iPhone/i.test(ua)) inferred = 'iPhone';
    else if (/iPad/i.test(ua)) inferred = 'iPad';

    localStorage.setItem('kraken_device_name', inferred);
    return inferred;
}

/**
 * `getKrakenPlaybackSnapshot()`
 * Genera el estado actual de reproducción (pista, volumen, modo) para reportarlo al radar del servidor.
 */
function getKrakenPlaybackSnapshot() {
    const activeVideo = document.querySelector('#cine-screen video, #artplayer-container video, #main-video');
    const isVideoPlaying = !!(activeVideo && !activeVideo.paused && !activeVideo.ended && activeVideo.currentTime > 0);
    const isAudioPlaying = !!(audioElement && audioElement.src && !audioElement.paused && !audioElement.ended);
    const currentTrack = playerQueue[currentTrackIndex];
    const isVideoTrack = !!(currentTrack && (currentTrack.type === 'video' || (currentTrack.path && /\.(mp4|mkv|avi|webm|m4v)$/i.test(currentTrack.path))));

    let resolvedMediaType = 'audio';
    if (isVideoPlaying) {
        resolvedMediaType = 'video';
    } else if (isAudioPlaying) {
        resolvedMediaType = 'audio';
    } else if (isVideoTrack && !isAudioPlaying) {
        resolvedMediaType = 'video';
    }

    const currentMode = (currentLibrary === 'video' || resolvedMediaType === 'video') ? 'video' : 'audio';

    return {
        is_playing: isVideoPlaying || isAudioPlaying,
        volume: audioElement ? Number(audioElement.volume || 0) : 0,
        queue_length: playerQueue.length || 0,
        current_index: currentTrackIndex >= 0 ? currentTrackIndex : 0,
        library_mode: currentMode,
        device_name: getKrakenDeviceName(),
        device_type: detectKrakenDeviceType(),
        media_type: resolvedMediaType
    };
}

/**
 * `showAppLoader(text)` / `hideAppLoader()` / `setLoaderText(text)`
 * Muestra, actualiza u oculta la pantalla de carga inicial según el progreso real de la biblioteca.
 */
function setLoaderText(text) {
    const el = document.getElementById('loader-text');
    if (el && text) el.textContent = text;
}

function showAppLoader(text) {
    const loader = document.getElementById('loader');
    if (!loader) return;
    if (text) setLoaderText(text);
    const slowBox = document.getElementById('loader-slow-actions');
    if (slowBox) slowBox.classList.add('hidden');
    loader.classList.remove('hidden');
    loader.style.display = 'flex';
}

function hideAppLoader() {
    const loader = document.getElementById('loader');
    if (!loader) return;
    loader.classList.add('hidden');
    loader.style.display = 'none';
    const slowBox = document.getElementById('loader-slow-actions');
    if (slowBox) slowBox.classList.add('hidden');
}

window.setLoaderText = setLoaderText;
window.showAppLoader = showAppLoader;
window.hideAppLoader = hideAppLoader;

/**
 * `watchRescan()`
 * Supervisa en segundo plano si hay un reescaneo activo en el servidor.
 */
function watchRescan() {
            if (rescanWatcher) return;

            rescanWatcher = setInterval(async () => {
                try {
                    const r = await fetch('/estado');
                    const j = await r.json();

                    const loader = document.getElementById('loader');

                    if (j.rescan) {
                        loader.classList.remove('hidden');
                        setLoaderText("Reorganizando tu biblioteca…");
                    } else {
                        loader.classList.add('hidden');
                        clearInterval(rescanWatcher);
                        rescanWatcher = null;
                        cargarLib(); // refresca cuando ya terminó
                    }
                } catch { }
            }, 1000);
        }

        /**
         * `hashLib(data)`
         * Calcula una huella ligera del catálogo para detectar cambios remotos.
         */
        function hashLib(data) {
            try {
                const files = Array.isArray(data?.files) ? data.files : [];
                const plKeys = data?.playlists ? Object.keys(data.playlists) : [];
                let plTotal = 0;
                for (let i = 0; i < plKeys.length; i++) {
                    plTotal += (data.playlists[plKeys[i]] || []).length;
                }
                const first = files[0];
                const mid = files[files.length >> 1];
                const last = files[files.length - 1];
                const edgeSig = [first, mid, last]
                    .filter(Boolean)
                    .map(f => `${f.id || 0}:${f.rating || 0}:${Math.round(f.progress_seconds || 0)}:${f.title || ''}`)
                    .join(',');
                return `${files.length}|${plKeys.length}:${plTotal}|${(data?.genres || []).length}|${data?.total_size || ''}|${edgeSig}`;
            } catch {
                return '0';
            }
        }

        /**
         * `refreshLibrary()`
         * Sincroniza silenciosamente el catálogo en memoria si el servidor reporta cambios.
         */
        async function refreshLibrary() {
            try {
                const ownerParam = window.MY_EMAIL ? ('owner=' + encodeURIComponent(window.MY_EMAIL) + '&') : '';
                const res = await fetch('/biblioteca?fresh=1&' + ownerParam + '_t=' + Date.now(), { cache: 'no-store' });
                const newData = await res.json();

                if (!window.libData) {
                    if (typeof window.indexLibrarySearchFields === 'function') {
                        window.indexLibrarySearchFields(newData);
                    }
                    window.libData = newData;
                    libData = newData;           // 🔗 sincroniza
                    renderSidebarLists();
                    renderLib();
                    return;
                }

                const oldHash = hashLib(window.libData);
                const newHash = hashLib(newData);

                if (oldHash !== newHash) {
                    if (typeof window.indexLibrarySearchFields === 'function') {
                        window.indexLibrarySearchFields(newData);
                    }
                    window.libData = newData;
                    libData = newData;           // 🔗 sincroniza
                    renderSidebarLists();
                    renderLib();
                }
            } catch (e) {
                console.warn('Error refrescando biblioteca:', e);
            }
        }

        /**
         * `showToast(message, type = 'info')`
         * Muestra una notificación flotante temporal (`info`, `success`, `warning`, `error`).
         */
        window.showToast = function (message, type = 'info') {
            const colors = {
                success: 'text-emerald-400',
                error: 'text-red-400',
                warning: 'text-amber-300',
                info: 'text-emerald-300'
            };

            // 1. Buscamos (o creamos) el CONTENEDOR DE NOTIFICACIONES
            // Este div invisible se encarga de apilar los mensajes en el centro
            let container = document.getElementById('toast-notification-center');

            if (!container) {
                container = document.createElement('div');
                container.id = 'toast-notification-center';
                // Posición fija en el centro, apila en columna (flex-col), permite clicks a través (pointer-events-none)
                container.className = 'fixed top-20 left-1/2 -translate-x-1/2 z-[100100] flex flex-col items-center gap-3 pointer-events-none w-max max-w-[calc(100vw-24px)]';
                document.body.appendChild(container);
            }

            // 2. Creamos la NOTIFICACIÓN individual
            const toast = document.createElement('div');

            // NOTA: Quitamos 'fixed top-24 left-1/2' porque el contenedor ya se encarga de eso.
            // Agregamos 'pointer-events-auto' para que puedas cerrarlo si quisieras.
            toast.className = `bg-[#12161c]/95 backdrop-blur-xl border border-white/10 text-white px-4 sm:px-5 py-2.5 rounded-full shadow-2xl flex items-center gap-2.5 text-xs sm:text-sm font-semibold animate-slide-in pointer-events-auto transition-all duration-300 max-w-full`;

            toast.innerHTML = `
    <i class="fa-solid fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : type === 'warning' ? 'triangle-exclamation' : 'info-circle'} ${colors[type] || colors.info} text-base"></i>
    <span>${message}</span>
`;

            // Máximo dos avisos a la vez para no tapar la pantalla
            while (container.children.length >= 2) container.firstElementChild.remove();

            // 3. Agregamos al contenedor (se pondrá debajo del anterior automáticamente)
            container.appendChild(toast);

            // 4. Temporizador de eliminación
            setTimeout(() => {
                toast.style.opacity = '0';
                toast.style.transform = 'translateY(-20px)'; // Se va hacia arriba al morir
                setTimeout(() => {
                    if (toast.isConnected) toast.remove();

                    // Limpieza: Si el contenedor se queda vacío, lo borramos (opcional, pero limpio)
                    if (container.children.length === 0) container.remove();
                }, 300);
            }, 4000); // Bajé un poco el tiempo a 4s para que sea más dinámico
        };

        /**
         * `showStickyToast(text, type = "info")`
         * Muestra una notificación persistente con botones de acción.
         */
        function showStickyToast(text, type = "info") {
            let box = document.getElementById('sticky-toast');

            if (!box) {
                box = document.createElement('div');
                box.id = 'sticky-toast';
                box.className = 'fixed bottom-6 right-6 z-50 max-w-sm w-[90%] md:w-auto bg-emerald-900 border rounded-xl shadow-2xl p-4 text-sm';
                document.body.appendChild(box);
            }

            const color = type === "success" ? "border-emerald-500 text-emerald-400"
                : type === "error" ? "border-red-500 text-red-400"
                    : "border-emerald-600 text-emerald-300";

            const icon = type === "success" ? "fa-circle-check"
                : type === "error" ? "fa-circle-xmark"
                    : "fa-circle-info";

            box.className = `fixed bottom-6 right-6 z-50 max-w-sm w-[90%] md:w-auto bg-emerald-900 border ${color} rounded-xl shadow-2xl p-4`;

            box.innerHTML = `
    <div class="flex items-start gap-3">
        <i class="fa-solid ${icon} text-xl mt-0.5"></i>
        <div class="flex-1 whitespace-pre-wrap">${text}</div>
        <button onclick="document.getElementById('sticky-toast').remove()" 
                class="ml-2 text-emerald-500 hover:text-white">
            <i class="fa-solid fa-xmark"></i>
        </button>
    </div>
`;
        }

        /**
         * `renderLibraryStats()`
         * Actualiza los contadores totales de pistas, artistas y videos en la interfaz.
         */
        function renderLibraryStats() {
            const box = document.getElementById('lib-stats');
            if (!box || !libData) return;

            const allFiles = libData.files || [];
            const totalSongs = allFiles.filter(f => f.type === 'audio').length;
            const artistCount = libData.artist_tree ? Object.keys(libData.artist_tree).length : 0;
            const videoFiles = allFiles.filter(f => f.type === 'video');
            const totalVideos = videoFiles.length;

            // Desglose películas vs series
            const movieSet = new Set();
            const seriesSet = new Set();
            videoFiles.forEach(f => {
                const parts = (f.path || '').replace(/\\/g, '/').split('/');
                if (f.folder_type === 'movie' || parts.length <= 3) {
                    movieSet.add(parts.slice(0, 3).join('/'));
                } else {
                    seriesSet.add(parts.slice(0, 3).join('/'));
                }
            });
            // Una sola línea contextual para que el destacado quede arriba; se oculta dentro de una serie o carpeta.
            const inVideo = currentLibrary === 'video';
            const insideFolder = Boolean(inVideo && currentPath);
            box.parentElement?.classList.toggle('hidden', insideFolder);
            if (insideFolder) return;
            const stat = (n, one, many) => `<span class="whitespace-nowrap"><b class="text-zinc-100 font-extrabold">${n.toLocaleString()}</b> ${n === 1 ? one : many}</span>`;
            const items = inVideo
                ? [stat(movieSet.size, 'película', 'películas'), stat(seriesSet.size, 'serie', 'series'), stat(totalVideos, 'video', 'videos')]
                : [stat(totalSongs, 'canción', 'canciones'), stat(artistCount, 'artista', 'artistas')];
            box.innerHTML = `
    <div class="flex flex-wrap items-center gap-x-4 gap-y-2 px-1 text-xs text-zinc-400">
        ${items.join('<span class="w-1 h-1 rounded-full bg-emerald-500/70"></span>')}
        <button type="button" onclick="ver('stats')" class="ml-auto px-3 py-1.5 rounded-full bg-white/5 hover:bg-emerald-500/15 border border-white/10 hover:border-emerald-500/40 text-zinc-200 text-[11px] font-bold transition tv-focusable">
            <i class="fa-solid fa-chart-simple text-emerald-400 mr-1.5"></i>Mis estadísticas
        </button>
    </div>`;
        }

/**
 * `toggleSortMenuMobile()`
 * Muestra u oculta el menú de ordenamiento en móvil.
 */
function toggleSortMenuMobile() {
    const m = document.getElementById('sort-menu-mobile');
    if (m) m.classList.toggle('hidden');
}

/**
 * `toggleSortMenuDesktop()`
 * Muestra u oculta el menú de ordenamiento en escritorio.
 */
function toggleSortMenuDesktop() {
    const m = document.getElementById('sort-menu-desktop');
    if (m) m.classList.toggle('hidden');
}

/**
 * `setSortMobile(type)`
 * Aplica un criterio de ordenamiento desde la interfaz móvil.
 */
function setSortMobile(type) {
    setFilter('sort', type);
    const m = document.getElementById('sort-menu-mobile');
    if (m) m.classList.add('hidden');
}

/**
 * `setSortDesktop(type)`
 * Aplica un criterio de ordenamiento desde la interfaz de escritorio.
 */
function setSortDesktop(type) {
    setFilter('sort', type);
    const m = document.getElementById('sort-menu-desktop');
    if (m) m.classList.add('hidden');
}


/* ==========================================
   ❤️ SISTEMA MAESTRO DE FAVORITOS (V5 - UNIFICADO)
   ========================================== */


// 1. Entrada desde las TARJETAS o LISTA (Recibe ruta codificada tipo "Musica/Rock/My%20Song.mp3")
/**
 * `toggleCardFavorite(encodedPath)`
 * Alterna el estado de favorito (corazón) desde una tarjeta o fila de la biblioteca.
 */
async function toggleCardFavorite(encodedPath) {
    const path = typeof safeDecodePath === 'function' ? safeDecodePath(encodedPath) : encodedPath;
    await procesarFavorito(path);
}

// 2. Entrada desde el REPRODUCTOR PRINCIPAL
/**
 * `toggleFavorite()`
 * Alterna el estado de favorito de la pista que está sonando actualmente.
 */
async function toggleFavorite() {
    if (!playerQueue.length || currentTrackIndex === -1) return;
    const track = playerQueue[currentTrackIndex];
    await procesarFavorito(track.path);
}

// 3. CEREBRO CENTRAL (Aquí ocurre la magia)
/**
 * `procesarFavorito(filePath)`
 * Envía el cambio de calificación/favorito a `/rate` y sincroniza toda la interfaz.
 */
async function procesarFavorito(filePath) {
    // Buscar archivo en memoria
    const file = libData.files.find(f => f.path === filePath);
    if (!file) return;

    const wasFavorite = file.rating === 1;
    const newRating = wasFavorite ? 0 : 1;

    // A) Actualización Optimista (Inmediata)
    file.rating = newRating;
    actualizarVisuales(filePath, newRating === 1);

    // B) Petición al Servidor
    try {
        const res = await fetch('/api/favorite/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: filePath })
        });

        const data = await res.json();

        if (!data.success) {
            // Si falla, revertimos
            file.rating = wasFavorite ? 1 : 0;
            actualizarVisuales(filePath, wasFavorite);
            showToast("Error al guardar favorito", "error");
        } else {
            // Si estamos en la playlist de "Mis Favoritos" y quitamos uno, recargar la vista
            if (wasFavorite && (filters.playlist === 'smart_favorites' || currentLibrary === 'playlist:smart_favorites')) {
                setTimeout(() => renderLib(), 500);
            }
        }
    } catch (e) {
        console.error("Error red like:", e);
        // Revertir por error de red
        file.rating = wasFavorite ? 1 : 0;
        actualizarVisuales(filePath, wasFavorite);
    }
}

// 4. EL PINTOR (Actualiza TODOS los botones visibles de esa canción a la vez)
/**
 * `actualizarVisuales(filePath, isFav)`
 * Actualiza los iconos de corazón en el reproductor y en las filas/tarjetas del DOM.
 */
function actualizarVisuales(filePath, isFav) {
    // --- A. Actualizar Reproductor (Si es la canción actual) ---
    if (playerQueue[currentTrackIndex]?.path === filePath) {
        const playerIds = ['btn-like-player', 'btn-like-player-desktop', 'fp-like'];
        playerIds.forEach(id => {
            const btn = document.getElementById(id);
            if (btn) {
                if (isFav) {
                    btn.className = "ml-2 text-emerald-400 drop-shadow-[0_0_8px_rgba(16,185,129,0.8)] transition transform scale-110 p-1";
                    btn.innerHTML = '<i class="fa-solid fa-heart"></i>';
                } else {
                    btn.className = "ml-2 text-zinc-600 hover:text-emerald-500 hover:shadow-[0_0_10px_rgba(16,185,129,0.5)] transition p-1";
                    btn.innerHTML = '<i class="fa-regular fa-heart"></i>';
                }
            }
        });
    }

    // --- B. Actualizar Botones en Listas y Tarjetas ---
    // Buscamos botones que usen data-path en lugar de onclick
    const safePath = encodeURIComponent(filePath);

    // Buscar por data-path es más confiable que por onclick
    const botonesEnPantalla = document.querySelectorAll(`button[data-path="${CSS.escape(filePath)}"]`);

    botonesEnPantalla.forEach(btn => {
        // Solo tocamos si parece un botón de corazón (tiene la clase fa-heart o similar)
        if (btn.innerHTML.includes('heart')) {
            if (isFav) {
                // Estilo "Activado" (Verde brillante)
                btn.classList.remove('text-zinc-500', 'hover:text-emerald-400');
                btn.classList.add('text-emerald-400', 'drop-shadow-[0_0_5px_rgba(16,185,129,0.8)]');
                btn.innerHTML = '<i class="fa-solid fa-heart text-xs"></i>';
                btn.title = "Quitar de favoritos";
            } else {
                // Estilo "Desactivado" (Gris)
                btn.classList.remove('text-emerald-400', 'drop-shadow-[0_0_5px_rgba(16,185,129,0.8)]');
                btn.classList.add('text-zinc-500', 'hover:text-emerald-400');
                btn.innerHTML = '<i class="fa-regular fa-heart text-xs"></i>';
                btn.title = "Añadir a favoritos";
            }
        }
    });
}

/**
 * `updateYTDLP()`
 * Solicita al servidor actualizar motores (yt-dlp, yt-dlp-ejs, spotdl y Deno) y consulta el estado real.
 */
function updateYTDLP() {
    const btn = document.getElementById('btn-ytdlp');
    if (!btn) return;
    if (!ensureAdmin()) return;

    btn.disabled = true;
    const labelSpan = btn.querySelector('span');
    const setLabel = (txt) => {
        if (labelSpan) labelSpan.innerText = txt;
        else btn.innerText = txt;
    };
    setLabel('Actualizando…');

    const restoreBtn = () => {
        btn.disabled = false;
        setLabel('Actualizar motores');
    };

    fetch('/update_ytdlp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
    })
        .then(async r => ({ status: r.status, data: await r.json().catch(() => ({})) }))
        .then(({ status, data: d }) => {
            if (status === 401 || !d || (!d.ok && !d.running)) {
                clearPinIfInvalid(d && (d.error || d.message));
                restoreBtn();
                if (typeof showToast === 'function') {
                    showToast((d && (d.message || d.error)) || 'No se pudo actualizar yt-dlp', status === 401 ? 'error' : 'warning');
                }
                return;
            }
            if (typeof showToast === 'function') {
                showToast(d.message || 'Actualizando motores...', 'info');
            }

            let attempts = 0;
            const pollUpdater = setInterval(async () => {
                attempts += 1;
                try {
                    const sr = await fetch('/api/updater/status', { cache: 'no-store' });
                    const st = await sr.json();
                    if (!st.running || attempts >= 90) {
                        clearInterval(pollUpdater);
                        restoreBtn();
                        if (typeof showToast === 'function' && st.message) {
                            showToast(st.message, st.ok ? 'success' : 'error');
                        }
                    }
                } catch (_) {
                    if (attempts >= 90) {
                        clearInterval(pollUpdater);
                        restoreBtn();
                    }
                }
            }, 900);
        })
        .catch(() => {
            btn.disabled = false;
            setLabel('ERROR');
        });
}

// ========================================
// COMPARADOR DE PLAYLISTS SPOTIFY (EN PANEL DESCARGAS)
// ========================================
window._spotifyMatchData = window._spotifyMatchData || null;
window._spotifyFilterMode = window._spotifyFilterMode || 'all';
window._spotifySelectedMissing = window._spotifySelectedMissing || new Set();
window._spotifyResultsHostId = window._spotifyResultsHostId || 'spotify-match-results';

async function checkSpotifyPlaylist(opts = {}) {
    const isUserMode = Boolean(opts && opts.source === 'user');
    const urlInput = document.getElementById(isUserMode ? 'user-spotify-url' : 'spotify-check-url');
    const rawInput = document.getElementById(isUserMode ? 'user-spotify-raw' : 'spotify-check-raw');
    const btn = document.getElementById(isUserMode ? 'btn-user-spotify-check' : 'btn-spotify-check');
    const hostId = isUserMode ? 'user-spotify-match-results' : 'spotify-match-results';
    const host = document.getElementById(hostId);
    window._spotifyResultsHostId = hostId;

    const url = (urlInput ? urlInput.value : '').trim();
    const rawText = (rawInput ? rawInput.value : '').trim();

    if (!url && !rawText) {
        showToast('Pega el enlace de una playlist de Spotify o la lista en texto', 'error');
        return;
    }

    const prevBtnHtml = btn ? btn.innerHTML : '';
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-1.5"></i> Analizando...';
    }
    if (host) {
        const rawLinesCount = rawText
            ? rawText.split(/\r?\n/).filter(l => l.trim().length > 0).length
            : 0;
        const waitHint = rawLinesCount > 60
            ? 'Consultando canciones en Spotify con control de velocidad (listas grandes pueden tardar ~1–2 min la primera vez; después quedan en caché)...'
            : 'Extrayendo canciones y comparando con la biblioteca de Kraken...';
        host.classList.remove('hidden');
        host.innerHTML = `<div class="p-6 text-center text-xs text-zinc-400 bg-black/40 border border-white/10 rounded-xl"><i class="fa-solid fa-spinner fa-spin text-emerald-400 text-lg mb-2 block"></i>${waitHint}</div>`;
    }

    try {
        const res = await fetch('/api/spotify/check_playlist', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url, raw_text: rawText })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            if (host) {
                host.innerHTML = `<div class="p-4 rounded-xl bg-red-950/30 border border-red-500/30 text-xs text-red-300">${escapeHtml(data.error || 'No se pudo analizar la playlist')}</div>`;
            }
            return;
        }
        window._spotifyMatchData = data;
        window._spotifyFilterMode = 'all';
        window._spotifySelectedMissing = new Set();
        renderSpotifyMatchResults();
    } catch (e) {
        if (host) {
            host.innerHTML = '<div class="p-4 rounded-xl bg-red-950/30 border border-red-500/30 text-xs text-red-300">Error de conexión al comparar la playlist.</div>';
        }
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = prevBtnHtml || '<i class="fa-solid fa-magnifying-glass mr-1.5"></i> Comparar';
        }
    }
}

function filterSpotifyMatchResults(mode) {
    window._spotifyFilterMode = mode || 'all';
    renderSpotifyMatchResults();
}

function toggleSpotifyMissingSelect(trackIdx, checked) {
    if (!window._spotifySelectedMissing) window._spotifySelectedMissing = new Set();
    if (checked) window._spotifySelectedMissing.add(trackIdx);
    else window._spotifySelectedMissing.delete(trackIdx);
    renderSpotifyMatchResults();
}

function selectAllMissingSpotifyTracks() {
    const data = window._spotifyMatchData;
    if (!data || !Array.isArray(data.tracks)) return;
    if (!window._spotifySelectedMissing) window._spotifySelectedMissing = new Set();

    const missingIndices = data.tracks
        .map((t, idx) => (!t.found && !t.is_duplicate_in_playlist ? idx : -1))
        .filter(idx => idx !== -1);
    const allSelected = missingIndices.length > 0 && missingIndices.every(idx => window._spotifySelectedMissing.has(idx));

    if (allSelected) {
        window._spotifySelectedMissing.clear();
    } else {
        missingIndices.forEach(idx => window._spotifySelectedMissing.add(idx));
    }
    renderSpotifyMatchResults();
}

function renderSpotifyMatchResults() {
    const activeHostId = window._spotifyResultsHostId || 'spotify-match-results';
    const host = document.getElementById(activeHostId) || document.getElementById('spotify-match-results');
    const data = window._spotifyMatchData;
    if (!host || !data) return;

    const canUseServerDownloader = Boolean(
        typeof window.isCurrentUserSuperAdmin === 'function' &&
        window.isCurrentUserSuperAdmin() &&
        activeHostId !== 'user-spotify-match-results'
    );

    const mode = window._spotifyFilterMode || 'all';
    const allTracks = Array.isArray(data.tracks) ? data.tracks : [];
    const selMissing = window._spotifySelectedMissing || new Set();
    const visibleItems = allTracks
        .map((t, idx) => ({ t, idx }))
        .filter(({ t }) => {
            if (mode === 'found') return t.found;
            if (mode === 'missing') return !t.found;
            return true;
        });

    const missingCount = Number(data.missing_count || 0);
    const uniqueMissingCount = Number(
        data.unique_missing_count ?? allTracks.filter(t => !t.found && !t.is_duplicate_in_playlist).length
    );
    const dupMissingCount = Math.max(0, missingCount - uniqueMissingCount);
    const selectedCount = selMissing.size;
    const sendCount = selectedCount > 0 ? selectedCount : uniqueMissingCount;

    const rowsHtml = visibleItems.map(({ t, idx }) => {
        const targetLink = t.spotify_url || (t.query ? `ytsearch1:${t.query}` : '');
        const targetEncoded = targetLink ? encodeURIComponent(targetLink) : '';
        const linkEncoded = t.spotify_url ? encodeURIComponent(t.spotify_url) : '';
        const linkBtnHtml = linkEncoded ? `
            <button type="button" onclick="copyTextQuick(decodeURIComponent('${linkEncoded}'), 'Link de Spotify')"
                    class="px-2 py-1 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/40 border border-emerald-500/30 text-emerald-300 text-[10px] font-bold shrink-0 transition"
                    title="Copiar link de Spotify de esta canción">
                <i class="fa-brands fa-spotify mr-1"></i>Link
            </button>` : '';
        const dupBadge = t.is_duplicate_in_playlist
            ? `<span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300">Repetida en Spotify</span>`
            : '';
        if (t.found && t.match) {
            const mKbps = Number(t.match.bitrate_kbps || 0);
            const qBadge = mKbps > 0
                ? `<span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/25 text-emerald-300">${mKbps} kbps</span>`
                : '';
            return `
                <div class="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-emerald-950/20 border border-emerald-500/20">
                    <div class="flex items-center gap-2.5 min-w-0">
                        <span class="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center text-[10px] shrink-0">
                            <i class="fa-solid fa-check"></i>
                        </span>
                        <div class="min-w-0">
                            <div class="text-xs font-semibold text-white truncate">${escapeHtml(t.title)} <span class="text-zinc-400 font-normal">· ${escapeHtml(t.artist || '')}</span></div>
                            <div class="text-[10px] text-emerald-400/90 truncate font-mono">${escapeHtml(t.match.filename || t.match.path)}</div>
                        </div>
                    </div>
                    <div class="flex items-center gap-2 shrink-0">
                        ${dupBadge}
                        ${qBadge}
                        ${linkBtnHtml}
                        <span class="text-[10px] font-mono text-emerald-300">${Math.round((t.match.score || 1) * 100)}%</span>
                    </div>
                </div>`;
        }
        const isChecked = selMissing.has(idx) ? 'checked' : '';
        return `
            <div class="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-black/40 border border-white/5">
                <div class="flex items-center gap-2.5 min-w-0">
                    ${canUseServerDownloader ? `<input type="checkbox" ${isChecked} onchange="toggleSpotifyMissingSelect(${idx}, this.checked)"
                           class="w-4 h-4 accent-emerald-500 cursor-pointer shrink-0" title="Seleccionar para enviar al descargador">` : `<span class="w-5 h-5 rounded-full bg-red-500/15 text-red-400 flex items-center justify-center text-[10px] shrink-0"><i class="fa-solid fa-xmark"></i></span>`}
                    <div class="min-w-0">
                        <div class="text-xs font-semibold text-zinc-200 truncate">${escapeHtml(t.title)}</div>
                        <div class="text-[10px] text-zinc-500 truncate">${escapeHtml(t.artist || 'Artista desconocido')}</div>
                    </div>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                    ${dupBadge}
                    ${linkBtnHtml}
                    ${canUseServerDownloader ? `<button type="button" onclick="sendMissingTrackToDownloader(decodeURIComponent('${targetEncoded}'))"
                            class="px-2.5 py-1 rounded-lg bg-blue-600/25 hover:bg-blue-600/45 border border-blue-500/30 text-blue-300 text-[10px] font-bold shrink-0 transition"
                            title="Mandar enlace directo al Descargador de Kraken">
                        <i class="fa-solid fa-download mr-1"></i>Descargar
                    </button>` : ''}
                </div>
            </div>`;
    }).join('');

    const unresolvedNote = Number(data.unresolved_count) > 0 ? `
        <div class="px-3 py-2 rounded-lg bg-amber-950/35 border border-amber-500/35 text-[11px] text-amber-300 flex items-center gap-2">
            <i class="fa-solid fa-triangle-exclamation text-amber-400 shrink-0"></i>
            <span>${Number(data.unresolved_count)} enlace(s) no se pudieron consultar en Spotify (límite de 600 por lote o bloqueo temporal). Las consultadas ya quedaron en caché: espera ~1 min y pulsa Comparar de nuevo para completar las faltantes.</span>
        </div>` : '';

    const cap100Note = _buildSpotifyCap100NoteHtml(data);

    const apiUsedBadge = data.spotify_api_used
        ? `<span class="px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-500/30 text-[10px] font-bold text-emerald-300">Spotify API ✓</span>`
        : '';

    const uniqueFoundCount = Number(data.unique_found_count ?? data.found_count ?? 0);
    const dupFoundCount = Number(data.duplicate_found_count || 0);
    const uniqueInfoHtml = dupFoundCount > 0
        ? ` · <strong class="text-cyan-300">${uniqueFoundCount} únicas</strong> <span class="text-amber-300/90">(${dupFoundCount} repetidas en la playlist)</span>`
        : '';
    const uniqueMissingInfoHtml = dupMissingCount > 0
        ? ` <span class="text-amber-300/90">(${uniqueMissingCount} únicas)</span>`
        : '';

    host.classList.remove('hidden');
    host.innerHTML = `
        <div class="p-4 rounded-xl bg-black/50 border border-white/10 space-y-3">
            <div class="flex items-start justify-between gap-3 flex-wrap">
                <div>
                    <div class="flex items-center gap-2 flex-wrap">
                        <div class="text-sm font-bold text-white">${escapeHtml(data.playlist_name || 'Playlist')}</div>
                        ${apiUsedBadge}
                    </div>
                    <div class="text-xs text-zinc-400 mt-0.5">
                        Tienes <strong class="text-emerald-400">${data.found_count}</strong> de <strong>${data.total}</strong> canciones
                        (<strong class="text-emerald-300">${data.match_percent}%</strong>)${uniqueInfoHtml} ·
                        Faltan <strong class="text-red-400">${missingCount}</strong>${uniqueMissingInfoHtml}
                    </div>
                </div>
                <div class="flex items-center gap-2 flex-wrap">
                    <button type="button" onclick="createKrakenPlaylistFromSpotify()" id="${escapeHtml(activeHostId)}-create-pl" data-spotify-create-pl="1"
                            ${data.found_count > 0 ? '' : 'disabled'}
                            class="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-bold transition shadow">
                        <i class="fa-solid fa-plus mr-1"></i> ${canUseServerDownloader ? `Crear Playlist (${uniqueFoundCount})` : `Crear Playlist en Mi Cuenta (${uniqueFoundCount})`}
                    </button>
                    ${canUseServerDownloader ? `
                    <button type="button" onclick="selectAllMissingSpotifyTracks()"
                            ${uniqueMissingCount > 0 ? '' : 'disabled'}
                            class="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 text-zinc-200 text-xs font-bold transition">
                        <i class="fa-regular fa-square-check mr-1"></i> ${selectedCount > 0 && selectedCount === uniqueMissingCount ? 'Quitar selección' : 'Seleccionar faltantes'}
                    </button>
                    <button type="button" onclick="sendSelectedMissingSpotifyToDownloader()"
                            ${sendCount > 0 ? '' : 'disabled'}
                            class="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-xs font-bold transition shadow">
                        <i class="fa-solid fa-paper-plane mr-1"></i> Enviar al Descargador (${sendCount})
                    </button>` : ''}
                    <button type="button" onclick="copyMissingSpotifyTracks('links')"
                            ${uniqueMissingCount > 0 ? '' : 'disabled'}
                            class="px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 text-zinc-200 text-xs font-bold transition"
                            title="Copiar links de Spotify de las canciones faltantes">
                        <i class="fa-solid fa-link mr-1"></i> Copiar links (${uniqueMissingCount})
                    </button>
                    <button type="button" onclick="copyMissingSpotifyTracks('names')"
                            ${uniqueMissingCount > 0 ? '' : 'disabled'}
                            class="px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 disabled:opacity-40 text-zinc-300 text-xs font-semibold transition"
                            title="Copiar nombres de las canciones faltantes">
                        <i class="fa-regular fa-copy mr-1"></i> Nombres
                    </button>
                </div>
            </div>

            <div class="w-full h-2 bg-zinc-800 rounded-full overflow-hidden">
                <div class="h-full bg-gradient-to-r from-emerald-500 to-teal-400 transition-all" style="width: ${data.match_percent || 0}%"></div>
            </div>
            ${unresolvedNote}
            ${cap100Note}

            <div class="flex gap-1.5 flex-wrap">
                <button type="button" onclick="filterSpotifyMatchResults('all')"
                        class="px-3 py-1 rounded-full text-[11px] font-bold transition ${mode === 'all' ? 'bg-emerald-600 text-white' : 'bg-white/5 text-zinc-400 hover:text-white'}">
                    Todas (${data.total})
                </button>
                <button type="button" onclick="filterSpotifyMatchResults('found')"
                        class="px-3 py-1 rounded-full text-[11px] font-bold transition ${mode === 'found' ? 'bg-emerald-600 text-white' : 'bg-white/5 text-zinc-400 hover:text-white'}">
                    ✅ En Biblioteca (${data.found_count})
                </button>
                <button type="button" onclick="filterSpotifyMatchResults('missing')"
                        class="px-3 py-1 rounded-full text-[11px] font-bold transition ${mode === 'missing' ? 'bg-red-600 text-white' : 'bg-white/5 text-zinc-400 hover:text-white'}">
                    ❌ Faltantes (${missingCount})
                </button>
            </div>

            <div class="space-y-1.5 max-h-80 overflow-y-auto custom-scroll pr-1">
                ${rowsHtml || '<div class="text-center text-xs text-zinc-500 py-4">Sin elementos en este filtro</div>'}
            </div>
        </div>
    `;
}

async function createKrakenPlaylistFromSpotify() {
    const data = window._spotifyMatchData;
    if (!data || !Array.isArray(data.tracks)) return;
    const foundPaths = data.tracks.filter(t => t.found && t.match && t.match.path).map(t => t.match.path);
    if (!foundPaths.length) {
        showToast('No hay canciones encontradas para crear la playlist', 'error');
        return;
    }

    const defaultName = data.playlist_name || 'Spotify Import';
    const finalName = prompt('Nombre para la playlist en Kraken:', defaultName);
    if (!finalName || !finalName.trim()) return;

    const activeHost = document.getElementById(window._spotifyResultsHostId || 'spotify-match-results');
    const btn = (activeHost && activeHost.querySelector('[data-spotify-create-pl]')) || document.querySelector('[data-spotify-create-pl]');
    if (btn) btn.disabled = true;

    try {
        const res = await fetch('/api/spotify/create_playlist', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                name: finalName.trim(),
                paths: foundPaths,
                owner: window.MY_EMAIL || 'public'
            })
        });
        const resp = await res.json();
        if (resp.ok) {
            const msg = Number(resp.ignored || 0) > 0
                ? `Playlist "${resp.name}" creada con ${resp.count} canciones únicas (${resp.ignored} repetidas omitidas)`
                : `Playlist "${resp.name}" creada con ${resp.count} canciones`;
            showToast(msg, 'success');
            if (typeof cargarLib === 'function') cargarLib();
        } else {
            showToast(resp.error || 'Error creando playlist', 'error');
        }
    } catch (_) {
        showToast('Error de conexión creando playlist', 'error');
    } finally {
        if (btn) btn.disabled = false;
    }
}

function copyMissingSpotifyTracks(mode = 'links') {
    const data = window._spotifyMatchData;
    if (!data || !Array.isArray(data.tracks)) return;
    const missing = data.tracks.filter(t => !t.found && !t.is_duplicate_in_playlist);
    if (!missing.length) {
        showToast('¡Ya tienes todas las canciones!', 'success');
        return;
    }
    if (mode === 'names') {
        const names = Array.from(new Set(missing.map(t => t.query || t.title).filter(Boolean)));
        copyTextQuick(names.join('\n'), `${names.length} nombres de canciones`);
        return;
    }
    let hasLinks = false;
    const lines = Array.from(new Set(missing.map(t => {
        if (t.spotify_url) {
            hasLinks = true;
            return t.spotify_url;
        }
        return t.query || t.title;
    }).filter(Boolean)));
    copyTextQuick(lines.join('\n'), hasLinks ? `${lines.length} links de Spotify` : `${lines.length} canciones faltantes`);
}

function sendSpotifyTracksToDownloader(urlsList) {
    const cleanUrls = (urlsList || []).map(u => String(u || '').trim()).filter(Boolean);
    if (!cleanUrls.length) return;
    document.getElementById('kraken-settings-modal')?.remove();
    if (typeof ver === 'function') ver('downloader');
    switchDownloaderTab('downloader');
    syncDownloaderQualityPref(true);
    const input = document.getElementById('url-input');
    if (input) {
        input.value = cleanUrls.join('\n');
        analizar();
    }
}

function sendSelectedMissingSpotifyToDownloader() {
    const data = window._spotifyMatchData;
    if (!data || !Array.isArray(data.tracks)) return;
    const sel = window._spotifySelectedMissing || new Set();
    let targets = [];
    if (sel.size > 0) {
        targets = Array.from(sel).sort((a, b) => a - b).map(idx => data.tracks[idx]).filter(t => t && !t.found);
    } else {
        targets = data.tracks.filter(t => !t.found && !t.is_duplicate_in_playlist);
    }
    const urls = Array.from(new Set(targets.map(t => t.spotify_url || (t.query ? `ytsearch1:${t.query}` : '')).filter(Boolean)));
    if (!urls.length) {
        showToast('No hay canciones faltantes para enviar', 'warning');
        return;
    }
    sendSpotifyTracksToDownloader(urls);
}

function sendMissingTrackToDownloader(targetOrQuery) {
    if (!targetOrQuery) return;
    const raw = String(targetOrQuery).trim();
    const isUrlOrSearch = raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('spotify:') || raw.startsWith('ytsearch');
    sendSpotifyTracksToDownloader([isUrlOrSearch ? raw : `ytsearch1:${raw}`]);
}
