/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — tag-editor.js
 * Editor individual y masivo de metadatos (audio/video), búsqueda y descarga de subtítulos online (SubDL/Podnapisi), autocompletado TMDB/Last.fm y gestión de archivos en disco.
 * ============================================================================
 */

function _resolveTagEditorAuth(promptLabel) {
    const isSuper = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    const hdrs = {};
    if (window.krakenAuth && typeof window.krakenAuth.headers === 'function') {
        Object.assign(hdrs, window.krakenAuth.headers());
    }
    if (isSuper) {
        return { ok: true, isSuper: true, pin: '', headers: hdrs };
    }
    const pin = getMasterPin(promptLabel || 'PIN Maestro requerido:');
    if (!pin) return { ok: false, isSuper: false, pin: '', headers: hdrs };
    hdrs['X-Master-Pin'] = pin;
    return { ok: true, isSuper: false, pin, headers: hdrs };
}

function _resolveEditorImgSrc(rawVal, fallbackPath) {
    if (typeof window.normalizeMediaImageUrl === 'function' && rawVal) {
        return window.normalizeMediaImageUrl(rawVal, 'w500') || '';
    }
    const v = String(rawVal || '').trim();
    if (!v) {
        return fallbackPath ? `/caratula/${fallbackPath.replace(/\\/g, '/').split('/').map(p => encodeURIComponent(p)).join('/')}` : '';
    }
    if (v.startsWith('http://') || v.startsWith('https://') || v.startsWith('/')) {
        return v.startsWith('/') && !v.startsWith('/caratula/') && !v.startsWith('/static/')
            ? `https://image.tmdb.org/t/p/w500${v}` : v;
    }
    return `/caratula/${encodeURIComponent(v)}`;
}

function _parseFrameTimestampSec(rawTs) {
    const s = String(rawTs || '').trim();
    if (!s) return 60;
    if (s.includes(':')) {
        const parts = s.split(':').map(n => parseInt(n, 10) || 0);
        if (parts.length === 2) return Math.max(0, parts[0] * 60 + parts[1]);
        if (parts.length === 3) return Math.max(0, parts[0] * 3600 + parts[1] * 60 + parts[2]);
    }
    const num = parseFloat(s);
    return Number.isFinite(num) && num >= 0 ? num : 60;
}

window.setEditorArtworkUrl = function (kind, value) {
    const urlInput = document.getElementById(kind === 'backdrop' ? 'edit-vid-backdrop-url' : 'edit-vid-poster-url');
    const imgEl = document.getElementById(kind === 'backdrop' ? 'edit-vid-backdrop-preview' : 'edit-vid-poster-preview');
    if (urlInput && typeof value === 'string') urlInput.value = value;
    if (imgEl) {
        const src = _resolveEditorImgSrc(urlInput ? urlInput.value : value, '');
        if (src) {
            imgEl.src = src + (src.includes('?') ? '&' : '?') + 't=' + Date.now();
            imgEl.classList.remove('hidden');
        }
    }
};

window.triggerVideoArtworkUpload = function (kind) {
    const inp = document.createElement('input');
    inp.type = 'file';
    inp.accept = 'image/jpeg,image/png,image/webp';
    inp.onchange = async () => {
        const file = inp.files && inp.files[0];
        if (!file) return;
        const auth = _resolveTagEditorAuth('PIN Maestro requerido para subir imagen:');
        if (!auth.ok) return;
        const targetPath = document.getElementById('edit-path')?.value || '';
        const fd = new FormData();
        fd.append('file', file);
        fd.append('path', targetPath);
        fd.append('kind', kind);
        if (auth.pin) fd.append('pin', auth.pin);
        try {
            showToast(`Subiendo ${kind === 'backdrop' ? 'backdrop' : 'póster'}...`, 'info');
            const res = await fetch('/api/video/upload_artwork', {
                method: 'POST',
                headers: auth.headers,
                body: fd
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                if (data.error) clearPinIfInvalid(data.error);
                showToast(data.error || 'Error subiendo imagen', 'error');
                return;
            }
            window.setEditorArtworkUrl(kind, data.filename);
            showToast('✅ Imagen subida al servidor', 'success');
        } catch (e) {
            showToast('Error subiendo imagen', 'error');
        }
    };
    inp.click();
};

window.captureVideoFrameForEditor = async function (kind) {
    const samplePath = document.getElementById('edit-vid-sample-path')?.value || document.getElementById('edit-path')?.value || '';
    if (!samplePath) return;
    const auth = _resolveTagEditorAuth('PIN Maestro requerido para extraer fotograma:');
    if (!auth.ok) return;
    const tsSec = _parseFrameTimestampSec(document.getElementById('edit-vid-frame-ts')?.value || '01:00');
    const hdrs = { ...auth.headers, 'Content-Type': 'application/json' };
    try {
        showToast('Extrayendo fotograma con FFmpeg...', 'info');
        const res = await fetch('/api/video/capture_frame', {
            method: 'POST',
            headers: hdrs,
            body: JSON.stringify({ path: samplePath, timestamp_sec: tsSec, kind, pin: auth.pin })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            if (data.error) clearPinIfInvalid(data.error);
            showToast(data.error || 'No se pudo capturar fotograma', 'error');
            return;
        }
        window.setEditorArtworkUrl(kind, data.filename);
        showToast('🎞️ Fotograma capturado y aplicado', 'success');
    } catch (e) {
        showToast('Error al capturar fotograma', 'error');
    }
};

window._editorTmdbCandidatesCache = [];
window._editorTmdbExtra = null; // datos de la ficha elegida que el formulario no muestra
window.searchTmdbCandidatesForEditor = async function () {
    const q = (document.getElementById('edit-tmdb-search-q')?.value || document.getElementById('edit-tmdb-title')?.value || '').trim();
    const yr = (document.getElementById('edit-tmdb-year')?.value || '').trim();
    const mtype = document.getElementById('edit-vid-is-series')?.value === 'true' ? 'tv' : 'movie';
    const box = document.getElementById('edit-tmdb-candidates-list');
    if (!q || !box) return;
    const auth = _resolveTagEditorAuth('PIN Maestro requerido para consultar TMDB:');
    if (!auth.ok) return;
    box.classList.remove('hidden');
    box.innerHTML = '<div class="text-[11px] text-zinc-400 py-2">Buscando candidatos en TMDB...</div>';
    try {
        const qp = new URLSearchParams({ q, type: mtype });
        if (yr) qp.set('year', yr);
        const res = await fetch(`/api/video/tmdb_search_candidates?${qp.toString()}`, { headers: auth.headers });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            box.innerHTML = `<div class="text-[11px] text-rose-400 py-1">${escapeHtml(data.error || 'Error buscando en TMDB')}</div>`;
            return;
        }
        const cands = Array.isArray(data.candidates) ? data.candidates : [];
        cands.forEach(c => { c.type = c.type || mtype; });
        window._editorTmdbCandidatesCache = cands;
        if (!cands.length) {
            box.innerHTML = '<div class="text-[11px] text-zinc-500 py-1">Sin coincidencias en TMDB para ese término.</div>';
            return;
        }
        const esc = typeof escapeHtml === 'function' ? escapeHtml : s => String(s ?? '');
        box.innerHTML = cands.map((c, idx) => {
            const pPath = c.poster_path || c.poster || '';
            return `
            <div class="flex items-center gap-2.5 p-2 rounded-xl bg-white/[0.04] border border-white/10">
                ${pPath ? `<img src="https://image.tmdb.org/t/p/w154${esc(pPath)}" class="w-9 h-12 rounded object-cover shrink-0 bg-black">` : '<div class="w-9 h-12 rounded bg-white/5 shrink-0"></div>'}
                <div class="min-w-0 flex-1">
                    <div class="text-xs font-bold text-white truncate">${esc(c.title)} ${c.year ? `<span class="text-zinc-400 font-normal">(${esc(c.year)})</span>` : ''}</div>
                    <div class="text-[10px] text-zinc-400 line-clamp-2">${esc(c.overview || '')}</div>
                </div>
                <button type="button" onclick="applyTmdbCandidateToEditor(${idx})"
                    class="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[10px] font-bold shrink-0">
                    Aplicar
                </button>
            </div>
        `;
        }).join('');
    } catch (e) {
        box.innerHTML = '<div class="text-[11px] text-rose-400 py-1">Error de red buscando en TMDB.</div>';
    }
};

window.applyTmdbCandidateToEditor = async function (idx) {
    const c = (window._editorTmdbCandidatesCache || [])[idx];
    if (!c) return;
    const editingPath = document.getElementById('edit-path')?.value || '';
    showToast('Cargando la ficha completa...', 'info');
    let d = null;
    try {
        const res = await fetch(`/api/tmdb/details?id=${encodeURIComponent(c.tmdb_id)}&type=${encodeURIComponent(c.type || 'movie')}`);
        d = res.ok ? await res.json() : null;
    } catch (_) {}
    if (!d || !d.ok) {
        showToast('TMDB no respondió. No se cambió nada; inténtalo de nuevo.', 'error');
        return;
    }
    // El usuario pudo cerrar el editor o abrir otro video mientras respondía
    if ((document.getElementById('edit-path')?.value || '') !== editingPath) return;

    // Se escriben todos los campos, también los vacíos: lo que quedara sería del título anterior
    const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = String(val ?? ''); };
    setVal('edit-tmdb-title', d.title || c.title);
    setVal('edit-tmdb-title-original', c.original_title);
    setVal('edit-tmdb-year', d.year || c.year);
    setVal('edit-tmdb-overview', d.overview || c.overview);
    setVal('edit-tmdb-vote', d.vote_average || c.vote_average || '');
    setVal('edit-tmdb-id', c.tmdb_id);
    setVal('edit-tmdb-genres', (d.genres || []).join(', '));
    setVal('edit-tmdb-collection', d.collection ? d.collection.name : '');
    setVal('edit-tmdb-director', (d.directors || []).join(', '));
    setVal('edit-tmdb-cast', (d.cast || []).map(p => p.name).filter(Boolean).join(', '));
    setVal('edit-tmdb-tagline', d.tagline);
    setVal('edit-tmdb-trailer', d.trailer_key);
    setVal('edit-tmdb-country', d.country);
    const ratingEl = document.getElementById('edit-tmdb-rating');
    if (ratingEl) {
        const rating = String(d.content_rating || '');
        if (rating && !Array.from(ratingEl.options).some(o => o.value === rating)) ratingEl.add(new Option(rating, rating));
        ratingEl.value = rating;
    }
    window._editorTmdbExtra = {
        tmdb_id: String(c.tmdb_id),
        tmdb_keywords: (d.keywords || []).join(', '),
        tmdb_studio: (d.studios || []).join(', ')
    };
    window.setEditorArtworkUrl('poster', c.poster_path || c.poster || '');
    window.setEditorArtworkUrl('backdrop', c.backdrop_path || c.backdrop || '');
    showToast('✅ Ficha cargada desde TMDB. Pulsa Guardar Cambios para confirmar', 'success');
};

/**
 * `abrirEditorMasivo(pathOverride)`
 * Abre el modal de edición de metadatos (ID3/MP4/TMDB) en modo individual o masivo.
 */
function abrirEditorMasivo(pathOverride) {
        if (!(typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin())) {
            if (typeof showToast === 'function') showToast('Solo el administrador puede editar fichas o metadatos', 'warning');
            return;
        }
        const fields = document.getElementById('edit-fields');
        const title = document.getElementById('edit-modal-title');
        const modalCard = document.getElementById('edit-modal-card');
        fields.innerHTML = "";
        window._editorTmdbExtra = null;
        if (modalCard) {
            modalCard.classList.remove('max-w-3xl');
            modalCard.classList.add('max-w-md');
        }

        let paths = pathOverride ? [pathOverride] : Array.from(selectedFiles);

        // --- MODO SINGLE ---
        if (paths.length === 1) {
            const reqPath = paths[0];
            const cleanPath = reqPath.endsWith('/') ? reqPath.slice(0, -1) : reqPath;
            let f = libData.files.find(x => x.path === reqPath || x.path === cleanPath);
            const isVirtualFolder = !f && libData.files.some(x => x.path.startsWith(cleanPath + '/'));
            if (!f && isVirtualFolder) f = libData.files.find(x => x.path.startsWith(cleanPath + '/'));

            if (!f) return;

            // Detectar si es video (o carpeta virtual de video)
            const isVideo = isVirtualFolder || f.type === 'video' || /\.(mkv|mp4|avi|mov|webm|m4v|ts)$/i.test(f.path || '');

            title.innerText = isVideo ? (isVirtualFolder ? "Editar Serie / Carpeta" : "Editor Completo de Video") : "Editar Canción";

            const esc = typeof escapeHtml === 'function' ? escapeHtml : (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
            let fieldsHtml = `
    <input type="hidden" id="edit-mode" value="single">
    <input type="hidden" id="edit-path" value="${esc(cleanPath)}">
    <input type="hidden" id="edit-is-virtual" value="${isVirtualFolder ? 'true' : 'false'}">`;

            if (!isVideo) {
                fieldsHtml += `
    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Título</label>
        <input type="text" id="edit-title" value="${esc(f.title)}"
               class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
    </div>

    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Artista</label>
        <input type="text" id="edit-artist" value="${esc(f.artist)}"
               class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
    </div>

    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Álbum</label>
        <input type="text" id="edit-album" value="${esc(f.album || '')}"
               class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
    </div>

    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Género</label>
        <input type="text" id="edit-genre" value="${esc(f.genre || '')}"
               class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
    </div>

    <hr class="border-white/10">
    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Póster / Carátula (URL opcional)</label>
        <input type="text" id="edit-cover" placeholder="http://... (Reemplaza imagen actual)"
               class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
    </div>`;
            } else {
                if (modalCard) {
                    modalCard.classList.remove('max-w-md');
                    modalCard.classList.add('max-w-3xl');
                }
                const isSeriesVid = isVirtualFolder || f.folder_type === 'series';
                const posterPreview = _resolveEditorImgSrc(f.tmdb_poster || '', f.path);
                const backdropPreview = _resolveEditorImgSrc(f.tmdb_backdrop || '', '');
                const inputCls = 'w-full bg-[#131924] border border-white/15 focus:border-emerald-500 rounded-lg px-3 py-2 text-xs text-white outline-none';
                const lblCls = 'block text-[10px] text-emerald-400 font-bold uppercase mb-1';

                fieldsHtml += `
    <input type="hidden" id="edit-vid-sample-path" value="${esc(f.path || '')}">
    <input type="hidden" id="edit-vid-is-series" value="${isSeriesVid ? 'true' : 'false'}">

    <!-- Buscador TMDB: lo primero, porque rellena todo lo demás -->
    <details open class="rounded-xl bg-black/30 border border-white/10 p-2.5">
        <summary class="text-[11px] font-bold text-sky-300 cursor-pointer select-none flex items-center gap-1.5">
            <i class="fa-solid fa-magnifying-glass"></i> Buscar la ficha en TMDB
        </summary>
        <div class="mt-2 space-y-2">
            <div class="flex gap-2">
                <input type="text" id="edit-tmdb-search-q" value="${esc(f.tmdb_title || f.title || '')}" placeholder="Nombre en TMDB..."
                       class="flex-1 bg-[#131924] border border-white/15 rounded-lg px-2.5 py-1.5 text-xs text-white outline-none">
                <button type="button" onclick="searchTmdbCandidatesForEditor()" class="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold shrink-0">
                    Buscar
                </button>
            </div>
            <div id="edit-tmdb-candidates-list" class="hidden space-y-1.5 max-h-48 overflow-y-auto custom-scroll"></div>
        </div>
    </details>

    <!-- Estudio de Carátulas (Poster 2:3 + Backdrop 16:9 + FFmpeg Frame Capture) -->
    <div class="p-3 rounded-xl bg-black/40 border border-white/10 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-[11px] font-black uppercase tracking-wider text-emerald-400 flex items-center gap-1.5">
                <i class="fa-solid fa-images"></i> Estudio Visual (Póster y Backdrop)
            </span>
            <div class="flex items-center gap-1.5 text-[10px] text-zinc-400">
                <span>Tiempo fotograma:</span>
                <input type="text" id="edit-vid-frame-ts" value="05:00" placeholder="05:00 o seg"
                       class="w-20 bg-[#131924] border border-white/15 rounded px-2 py-1 text-[11px] text-white text-center outline-none">
            </div>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <!-- Poster -->
            <div class="flex gap-3 items-start bg-white/[0.02] p-2.5 rounded-xl border border-white/5">
                <div class="w-16 aspect-[2/3] rounded-lg overflow-hidden bg-zinc-900 border border-white/10 shrink-0 flex items-center justify-center">
                    <img id="edit-vid-poster-preview" src="${esc(posterPreview)}" class="w-full h-full object-cover ${posterPreview ? '' : 'hidden'}" onerror="this.classList.add('hidden')">
                </div>
                <div class="flex-1 min-w-0 space-y-1.5">
                    <div class="text-[10px] font-bold uppercase text-zinc-300">Póster (2:3)</div>
                    <input type="text" id="edit-vid-poster-url" value="${esc(f.tmdb_poster || '')}" placeholder="URL, /path TMDB o custom_..."
                           oninput="window.setEditorArtworkUrl('poster', this.value)"
                           class="w-full bg-[#131924] border border-white/15 rounded px-2 py-1 text-[11px] text-white outline-none">
                    <div class="flex flex-wrap gap-1.5">
                        <button type="button" onclick="triggerVideoArtworkUpload('poster')" class="px-2 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 text-[10px] font-bold">
                            <i class="fa-solid fa-upload mr-1"></i>Subir
                        </button>
                        <button type="button" onclick="captureVideoFrameForEditor('poster')" class="px-2 py-1 rounded bg-cyan-600/20 hover:bg-cyan-600/35 border border-cyan-500/40 text-cyan-300 text-[10px] font-bold">
                            <i class="fa-solid fa-film mr-1"></i>Fotograma
                        </button>
                    </div>
                </div>
            </div>
            <!-- Backdrop -->
            <div class="flex gap-3 items-start bg-white/[0.02] p-2.5 rounded-xl border border-white/5">
                <div class="w-24 aspect-video rounded-lg overflow-hidden bg-zinc-900 border border-white/10 shrink-0 flex items-center justify-center">
                    <img id="edit-vid-backdrop-preview" src="${esc(backdropPreview)}" class="w-full h-full object-cover ${backdropPreview ? '' : 'hidden'}" onerror="this.classList.add('hidden')">
                </div>
                <div class="flex-1 min-w-0 space-y-1.5">
                    <div class="text-[10px] font-bold uppercase text-zinc-300">Backdrop Hero (16:9)</div>
                    <input type="text" id="edit-vid-backdrop-url" value="${esc(f.tmdb_backdrop || '')}" placeholder="URL, /path TMDB o custom_..."
                           oninput="window.setEditorArtworkUrl('backdrop', this.value)"
                           class="w-full bg-[#131924] border border-white/15 rounded px-2 py-1 text-[11px] text-white outline-none">
                    <div class="flex flex-wrap gap-1.5">
                        <button type="button" onclick="triggerVideoArtworkUpload('backdrop')" class="px-2 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 text-[10px] font-bold">
                            <i class="fa-solid fa-upload mr-1"></i>Subir
                        </button>
                        <button type="button" onclick="captureVideoFrameForEditor('backdrop')" class="px-2 py-1 rounded bg-cyan-600/20 hover:bg-cyan-600/35 border border-cyan-500/40 text-cyan-300 text-[10px] font-bold">
                            <i class="fa-solid fa-film mr-1"></i>Fotograma
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Ficha Manual Completa -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div>
            <label class="${lblCls}">Título / Serie</label>
            <input type="text" id="edit-tmdb-title" value="${esc(f.tmdb_title || f.title || '')}" class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">Título Original</label>
            <input type="text" id="edit-tmdb-title-original" value="${esc(f.tmdb_title_original || '')}" placeholder="Opcional" class="${inputCls}">
        </div>
    </div>

    <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <div>
            <label class="${lblCls}">Año</label>
            <input type="text" id="edit-tmdb-year" value="${esc(f.tmdb_year || '')}" placeholder="2024" class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">Rating</label>
            <select id="edit-tmdb-rating" class="${inputCls}">
                <option value="">- Sin clasificar -</option>
                ${f.tmdb_rating && !['G', 'PG', 'PG-13', 'B-15', 'R', 'M', '16', '18', 'R18+', 'NC-17'].includes(f.tmdb_rating) ? `<option value="${esc(f.tmdb_rating)}" selected>${esc(f.tmdb_rating)}</option>` : ''}
                <option value="G" ${f.tmdb_rating == 'G' ? 'selected' : ''}>G</option>
                <option value="PG" ${f.tmdb_rating == 'PG' ? 'selected' : ''}>PG</option>
                <option value="PG-13" ${f.tmdb_rating == 'PG-13' ? 'selected' : ''}>PG-13</option>
                <option value="B-15" ${f.tmdb_rating == 'B-15' ? 'selected' : ''}>B-15</option>
                <option value="R" ${f.tmdb_rating == 'R' ? 'selected' : ''}>R</option>
                <option value="M" ${f.tmdb_rating == 'M' ? 'selected' : ''}>M</option>
                <option value="16" ${f.tmdb_rating == '16' ? 'selected' : ''}>16</option>
                <option value="18" ${f.tmdb_rating == '18' ? 'selected' : ''}>18</option>
                <option value="R18+" ${f.tmdb_rating == 'R18+' ? 'selected' : ''}>R18+</option>
                <option value="NC-17" ${f.tmdb_rating == 'NC-17' ? 'selected' : ''}>NC-17</option>
            </select>
        </div>
        <div>
            <label class="${lblCls}">Score ★ (0-10)</label>
            <input type="number" step="0.1" min="0" max="10" id="edit-tmdb-vote" value="${esc(f.tmdb_vote_average || '')}" placeholder="8.2" class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">País (ISO)</label>
            <input type="text" id="edit-tmdb-country" value="${esc(f.tmdb_country || '')}" placeholder="MX, US, JP" class="${inputCls}">
        </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div>
            <label class="${lblCls}">Géneros</label>
            <input type="text" id="edit-tmdb-genres" value="${esc(f.tmdb_genres || '')}" placeholder="Drama, Terror, Sci-Fi..." class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">Saga / Colección</label>
            <input type="text" id="edit-tmdb-collection" value="${esc(f.tmdb_collection_name || '')}" placeholder="Opcional" class="${inputCls}">
        </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div>
            <label class="${lblCls}">Director / Creador</label>
            <input type="text" id="edit-tmdb-director" value="${esc(f.tmdb_director || '')}" placeholder="Separado por comas" class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">Reparto Principal</label>
            <input type="text" id="edit-tmdb-cast" value="${esc(f.tmdb_cast || '')}" placeholder="Actor 1, Actor 2..." class="${inputCls}">
        </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <div class="sm:col-span-2">
            <label class="${lblCls}">Tagline / Frase</label>
            <input type="text" id="edit-tmdb-tagline" value="${esc(f.tmdb_tagline || '')}" placeholder="Frase promocional opcional" class="${inputCls}">
        </div>
        <div>
            <label class="${lblCls}">Tráiler YouTube / TMDB ID</label>
            <div class="grid grid-cols-2 gap-1.5">
                <input type="text" id="edit-tmdb-trailer" value="${esc(f.tmdb_trailer || '')}" placeholder="ID YT" class="${inputCls}">
                <input type="number" id="edit-tmdb-id" value="${esc(f.tmdb_id || '')}" placeholder="TMDB ID" class="${inputCls}">
            </div>
        </div>
    </div>

    <div>
        <label class="${lblCls}">Sinopsis (Overview)</label>
        <textarea id="edit-tmdb-overview" rows="3" class="${inputCls} resize-y">${esc(f.tmdb_overview || '')}</textarea>
    </div>

    <div class="flex flex-wrap items-center gap-4 px-3 py-2 rounded-xl bg-white/[0.03] border border-white/10 text-xs">
        <label class="inline-flex items-center gap-2 cursor-pointer text-zinc-200 font-semibold">
            <input type="checkbox" id="edit-vid-locked" checked class="accent-emerald-500 rounded">
            <span>🔒 Proteger ficha manual contra Auto-Tag</span>
        </label>
        <label class="inline-flex items-center gap-2 cursor-pointer text-rose-300 font-semibold">
            <input type="checkbox" id="edit-vid-is-adult" ${f.is_adult ? 'checked' : ''} class="accent-rose-500 rounded">
            <span>🔞 Contenido +18</span>
        </label>
    </div>


    <div class="p-2.5 rounded-xl bg-black/30 border border-emerald-800/50">
        <div class="flex items-center justify-between gap-2 mb-1.5">
            <label class="text-[10px] text-emerald-400 font-bold uppercase flex items-center gap-1">💬 Subtítulos Online (.SRT UTF-8)</label>
            <button type="button" onclick="buscarSubtitulosOnline()" id="btn-search-subs-online"
                    class="px-2.5 py-1 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-[10px] transition flex items-center gap-1">
                🔍 Buscar Subtítulos
            </button>
        </div>
        <div id="online-subs-results" class="text-[11px] text-zinc-400 max-h-40 overflow-y-auto space-y-1 hidden"></div>
    </div>`;
            }

            fields.innerHTML = fieldsHtml;
        }

        // --- MODO BATCH ---
        else {
            title.innerText = `Editar ${paths.length} archivos`;

            let fBatch = libData.files.find(x => x.path === paths[0]);
            let isVideoBatch = (fBatch && (fBatch.path.endsWith('.mkv') || fBatch.path.endsWith('.mp4') || fBatch.path.endsWith('.avi')));

            if (isVideoBatch) {
                fields.innerHTML = `
    <input type="hidden" id="edit-mode" value="batch-video">
    <p class="text-[10px] text-emerald-400 mb-3 block">Deja un campo en blanco si NO quieres alterarlo.</p>
    <div class="flex gap-2 mb-2">
        <div class="flex-1">
            <label class="text-[10px] text-emerald-500 font-bold uppercase">Rating</label>
            <select id="edit-tmdb-rating" class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
                <option value="">- No cambiar -</option>
                <option value="VACIO">- Borrar Rating (Vacío) -</option>
                <option value="G">G</option>
                <option value="PG">PG</option>
                <option value="PG-13">PG-13</option>
                <option value="B-15">B-15</option>
                <option value="R">R</option>
                <option value="M">M</option>
                <option value="16">16</option>
                <option value="18">18</option>
                <option value="R18+">R18+</option>
                <option value="NC-17">NC-17</option>
            </select>
        </div>
        <div class="flex-1">
            <label class="text-[10px] text-emerald-500 font-bold uppercase">Año</label>
            <input type="text" id="edit-tmdb-year" placeholder="Ej: 2024" class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
        </div>
    </div>
    <div>
        <label class="text-[10px] text-emerald-500 font-bold uppercase">Título Padre</label>
        <input type="text" id="edit-tmdb-title" placeholder="Ej: The Office..." class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none mb-2">
    </div>
    <p class="text-[9px] text-red-400 mt-2 italic">* Se sobreescribirá en TODOS los videos seleccionados.</p>
`;
            } else {
                fields.innerHTML = `
    <input type="hidden" id="edit-mode" value="batch">
    <input type="hidden" id="batch-target" value="genre">

    <div class="flex gap-2 mb-3">
        <button onclick="setBatchTarget('genre')" id="bt-genre"
                class="flex-1 bg-emerald-700/40 border border-emerald-600 text-[10px] py-1 rounded">
            Género
        </button>
        <button onclick="setBatchTarget('artist')" id="bt-artist"
                class="flex-1 bg-zinc-800 border border-zinc-700 text-[10px] py-1 rounded">
            Artista
        </button>
        <button onclick="setBatchTarget('cover')" id="bt-cover"
                class="flex-1 bg-zinc-800 border border-zinc-700 text-[10px] py-1 rounded">
            Carátula
        </button>
    </div>

    <div id="batch-field"></div>

    <p class="text-[9px] text-emerald-500 mt-2 italic">
        * Se aplicará a todos los seleccionados.
    </p>
`;
                renderBatchField('genre');
            }
        }

        document.getElementById('edit-modal').classList.remove('hidden');
    }

    /**
     * `buscarSubtitulosOnline()`
     * Consulta proveedores externos (SubDL / Podnapisi) desde el modal de edición de video.
     */
    async function buscarSubtitulosOnline() {
        const titleInput = document.getElementById('edit-tmdb-title');
        const yearInput = document.getElementById('edit-tmdb-year');
        const resultsBox = document.getElementById('online-subs-results');
        const btn = document.getElementById('btn-search-subs-online');
        if (!resultsBox || !titleInput) return;

        const q = (titleInput.value || '').trim();
        const y = (yearInput ? yearInput.value : '').trim();
        if (!q) {
            showToast('Escribe primero el título de la película/serie', 'warning');
            return;
        }

        resultsBox.classList.remove('hidden');
        resultsBox.innerHTML = '<div class="text-emerald-400 py-2 text-center animate-pulse">⏳ Buscando subtítulos en Español e Inglés...</div>';
        if (btn) btn.disabled = true;

        try {
            const res = await fetch(`/api/subtitles/search?query=${encodeURIComponent(q)}&year=${encodeURIComponent(y)}`);
            const data = await res.json();
            if (!data.ok || !data.results || data.results.length === 0) {
                const errors = (data.provider_errors || []).map(e => `${e.provider}: ${e.message}`).join(' · ');
                const safeErrors = errors.replace(/</g, '&lt;').replace(/>/g, '&gt;');
                resultsBox.innerHTML = `<div class="text-zinc-300 py-2 text-center">No se encontraron subtítulos para este título. Prueba simplificando el título arriba.${safeErrors ? `<div class="text-amber-300 text-[10px] mt-2">Estado: ${safeErrors}</div>` : ''}</div>`;
                return;
            }
            window._lastOnlineSubResults = data.results;
            const providerNotice = (data.provider_errors || []).map(e => `${e.provider}: ${e.message}`).join(' · ');
            const safeNotice = providerNotice.replace(/</g, '&lt;').replace(/>/g, '&gt;');
            resultsBox.innerHTML = (safeNotice ? `<div class="text-amber-300 text-[10px] px-1 pb-1">Aviso: ${safeNotice}</div>` : '') + data.results.map((item, idx) => {
                const isEs = (item.lang || '').startsWith('es');
                const badgeColor = isEs ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' : 'bg-blue-500/20 text-blue-300 border-blue-500/40';
                const flag = isEs ? '🇪🇸 ES' : '🇺🇸 EN';
                const safeRel = (item.release || item.title || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
                return `
                    <div class="flex items-center justify-between gap-2 p-1.5 rounded bg-white/5 hover:bg-white/10 border border-white/5">
                        <div class="min-w-0 flex-1">
                            <div class="flex items-center gap-1.5">
                                <span class="px-1.5 py-0.5 rounded text-[9px] font-bold border ${badgeColor}">${flag}</span>
                                <span class="text-white font-medium truncate text-[11px]" title="${safeRel}">${safeRel}</span>
                            </div>
                            <div class="text-[9px] text-zinc-400 mt-0.5">${item.provider || 'Proveedor'} • ${item.year ? item.year + ' • ' : ''}⬇️ ${item.downloads || 0} descargas</div>
                        </div>
                        <button type="button" onclick="descargarSubtituloOnline(${idx}, this)"
                                class="px-2 py-1 rounded bg-emerald-500/20 hover:bg-emerald-500 hover:text-black text-emerald-300 font-bold text-[10px] shrink-0 transition">
                            Descargar
                        </button>
                    </div>
                `;
            }).join('');
        } catch (e) {
            resultsBox.innerHTML = '<div class="text-red-400 py-2 text-center">❌ Error de red al buscar subtítulos.</div>';
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    /**
     * `descargarSubtituloOnline(idx, btnEl)`
     * Descarga y guarda en UTF-8 el subtítulo `.srt` seleccionado junto al archivo de video.
     */
    async function descargarSubtituloOnline(idx, btnEl) {
        const item = (window._lastOnlineSubResults || [])[idx];
        const pathInput = document.getElementById('edit-path');
        if (!item || !pathInput) return;

        const origText = btnEl ? btnEl.innerText : 'Descargar';
        if (btnEl) {
            btnEl.disabled = true;
            btnEl.innerText = '⏳...';
        }

        try {
            const res = await fetch('/api/subtitles/download', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    video_path: pathInput.value,
                    download_url: item.download_url,
                    lang: item.lang
                })
            });
            const data = await res.json();
            if (data.ok) {
                if (btnEl) {
                    btnEl.innerText = '✅ Listo';
                    btnEl.className = 'px-2 py-1 rounded bg-emerald-600 text-black font-bold text-[10px] shrink-0';
                }
                showToast(`✅ Subtítulo guardado: ${data.filename}`, 'success');
            } else {
                if (btnEl) {
                    btnEl.disabled = false;
                    btnEl.innerText = origText;
                }
                showToast(`❌ ${data.error || 'No se pudo descargar'}`, 'error');
            }
        } catch (e) {
            if (btnEl) {
                btnEl.disabled = false;
                btnEl.innerText = origText;
            }
            showToast('❌ Error descargando subtítulo', 'error');
        }
    }

    // helpers del batch
    /**
     * `setBatchTarget(t)`
     * Define qué campo de metadatos se aplicará en la edición por lotes.
     */
    function setBatchTarget(t) {
        document.getElementById('batch-target').value = t;

        ['genre', 'artist', 'cover'].forEach(k => {
            const b = document.getElementById('bt-' + k);
            if (!b) return;
            b.className = k === t
                ? 'flex-1 bg-emerald-700/40 border border-emerald-600 text-[10px] py-1 rounded'
                : 'flex-1 bg-zinc-800 border border-zinc-700 text-[10px] py-1 rounded';
        });

        renderBatchField(t);
    }

    /**
     * `renderBatchField(t)`
     * Renderiza dinámicamente el input del campo seleccionado para edición masiva.
     */
    function renderBatchField(t) {
        const box = document.getElementById('batch-field');
        if (!box) return;

        if (t === 'genre') {
            box.innerHTML = `
    <label class="text-[10px] text-emerald-500 font-bold uppercase">Género</label>
    <input type="text" id="edit-genre" placeholder="Ej: Rock, Anime…"
           class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
`;
        }

        if (t === 'artist') {
            box.innerHTML = `
    <label class="text-[10px] text-emerald-500 font-bold uppercase">Artista</label>
    <input type="text" id="edit-artist" placeholder="Nuevo artista…"
           class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
`;
        }

        if (t === 'cover') {
            box.innerHTML = `
    <label class="text-[10px] text-emerald-500 font-bold uppercase">Carátula (URL)</label>
    <input type="text" id="edit-cover" placeholder="http://..."
           class="w-full bg-emerald-900 border border-emerald-700 rounded-lg px-3 py-2 text-xs text-white outline-none">
`;
        }
    }
    /**
     * `guardarCambiosEdicion()`
     * Envía al servidor los cambios de etiquetas, carátulas, TMDB ID o bandera +18.
     */
    async function guardarCambiosEdicion() {
        const mode = document.getElementById('edit-mode')?.value;
        if (!mode) return;

        const auth = _resolveTagEditorAuth("PIN Maestro requerido para modificar metadatos:");
        if (!auth.ok) return;
        const pin = auth.pin || '';
        const jsonHdrs = { ...auth.headers, 'Content-Type': 'application/json' };

        const coverEl = document.getElementById('edit-cover');
        const genreEl = document.getElementById('edit-genre');
        const artistEl = document.getElementById('edit-artist');

        const coverUrl = coverEl?.value || "";
        const genre = genreEl?.value || "";
        const artist = artistEl?.value || "";

        let paths = (mode === 'single')
            ? [document.getElementById('edit-path')?.value]
            : Array.from(selectedFiles);

        let dataTags = {};
        let failed = [];

        if (mode === 'single') {
            dataTags = {
                path: paths[0],
                title: document.getElementById('edit-title')?.value || "",
                artist: artist || document.getElementById('edit-artist')?.value || "",
                album: document.getElementById('edit-album')?.value || "",
                genre: genre || document.getElementById('edit-genre')?.value || ""
            };
        } else {
            dataTags = { paths };
            if (genre) dataTags.genre = genre;
            if (artist) dataTags.artist = artist;
        }

        const isVirtualFolder = document.getElementById('edit-is-virtual')?.value === 'true';
        const isVideo = isVirtualFolder || (paths[0] && /\.(mkv|mp4|avi|mov|webm|m4v|ts)$/i.test(paths[0]));

        if (mode === 'batch-video' || (isVideo && mode === 'single')) {
            const rValue = document.getElementById('edit-tmdb-rating')?.value;
            const rToSend = (rValue === 'VACIO') ? 'VACIO' : (rValue || "");

            const videoTags = {
                path: (mode === 'batch-video') ? null : paths[0],
                paths_array: (mode === 'batch-video') ? paths : [],
                is_virtual: (mode === 'batch-video') ? false : isVirtualFolder,
                tmdb_title: document.getElementById('edit-tmdb-title')?.value || "",
                tmdb_rating: rToSend,
                tmdb_year: document.getElementById('edit-tmdb-year')?.value || "",
                tmdb_genres: document.getElementById('edit-tmdb-genres')?.value || "",
                tmdb_overview: document.getElementById('edit-tmdb-overview')?.value || "",
                pin: pin
            };
            if (mode === 'single') {
                videoTags.tmdb_title_original = document.getElementById('edit-tmdb-title-original')?.value || "";
                videoTags.tmdb_country = document.getElementById('edit-tmdb-country')?.value || "";
                videoTags.tmdb_director = document.getElementById('edit-tmdb-director')?.value || "";
                videoTags.tmdb_cast = document.getElementById('edit-tmdb-cast')?.value || "";
                videoTags.tmdb_collection_name = document.getElementById('edit-tmdb-collection')?.value || "";
                videoTags.tmdb_tagline = document.getElementById('edit-tmdb-tagline')?.value || "";
                videoTags.tmdb_trailer = document.getElementById('edit-tmdb-trailer')?.value || "";
                videoTags.tmdb_vote_average = document.getElementById('edit-tmdb-vote')?.value || "";
                videoTags.tmdb_id = document.getElementById('edit-tmdb-id')?.value || "";
                videoTags.tmdb_poster = document.getElementById('edit-vid-poster-url')?.value || "";
                videoTags.tmdb_backdrop = document.getElementById('edit-vid-backdrop-url')?.value || "";
                videoTags.is_adult = Boolean(document.getElementById('edit-vid-is-adult')?.checked);
                videoTags.metadata_locked = Boolean(document.getElementById('edit-vid-locked')?.checked);
                const extra = window._editorTmdbExtra;
                if (extra && extra.tmdb_id === videoTags.tmdb_id) {
                    videoTags.tmdb_keywords = extra.tmdb_keywords;
                    videoTags.tmdb_studio = extra.tmdb_studio;
                }
            }
            const r = await fetch('/library/update_video_meta', {
                method: 'POST',
                headers: jsonHdrs,
                body: JSON.stringify(videoTags)
            });
            const d = await r.json();
            if (d.error) {
                clearPinIfInvalid(d.error);
                alert(d.error);
                return;
            }
        } else if (!isVideo && (mode === 'single' || genre || artist)) {
            dataTags.pin = pin; // 🔐 inyectar el PIN si aplica
            const r = await fetch('/update_tags', {
                method: 'POST',
                headers: jsonHdrs,
                body: JSON.stringify(dataTags)
            });
            const d = await r.json();
            if (d.error) {
                clearPinIfInvalid(d.error);
                alert(d.error);
                return;
            }
            failed = failed.concat(d.failed || []);
        }

        if (coverUrl) {
            const r2 = await fetch('/update_cover', {
                method: 'POST',
                headers: jsonHdrs,
                body: JSON.stringify({ paths, url: coverUrl, pin })
            });
            const d2 = await r2.json();
            if (d2.error) {
                clearPinIfInvalid(d2.error);
                alert(`La carátula no se cambió: ${d2.error}`);
                return;
            }
            failed = failed.concat(d2.failed || []);
        }

        document.getElementById('edit-modal')?.classList.add('hidden');
        if (mode === 'batch' || mode === 'batch-video') toggleSelectionMode();
        if (failed.length) {
            const names = new Set(failed.map(x => x.path));
            showToast(`Guardado con avisos en ${names.size} archivo(s): ${failed[0].error}`, 'warning');
        } else {
            showToast("✅ Cambios guardados correctamente", "success");
        }
        await cargarLib();
    }
    /**
     * `confirmarBorradoMasivo()`
     * Solicita el PIN Maestro y elimina del disco todos los archivos seleccionados en lote.
     */
    async function confirmarBorradoMasivo() {
        if (!(typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin())) {
            if (typeof showToast === 'function') showToast('Solo el administrador puede eliminar archivos', 'warning');
            return;
        }
        if (!confirm(`⚠️ PELIGRO ⚠️\n\n¿Estás seguro de que quieres BORRAR FÍSICAMENTE ${selectedFiles.size} archivos?\n\nEsta acción NO se puede deshacer.`)) return;
        const pin = getMasterPin("PIN Maestro requerido para borrar contenido masivo del disco:");
        if (!pin) return;
        const res = await fetch('/borrar_masivo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ paths: Array.from(selectedFiles), pin: pin }) });
        const d = await res.json();
        if (d.error) {
            clearPinIfInvalid(d.error);
            alert(d.error);
        }
        else { showToast(`Se eliminaron ${d.count} archivos correctamente.`); toggleSelectionMode(); cargarLib(); }
    }
    /**
     * `abrirMover(path)`
     * Abre el modal con la lista de carpetas destino para mover un archivo.
     */
    function abrirMover(path) {
        if (!(typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin())) {
            if (typeof showToast === 'function') showToast('Solo el administrador puede mover archivos', 'warning');
            return;
        }
        fileToMove = typeof safeDecodePath === 'function' ? safeDecodePath(path) : path;
        const list = document.getElementById('folder-list-modal');
        list.innerHTML = `<button 
        onclick="moverA('Raíz')" 
        class="w-full text-left px-4 py-3 bg-emerald-800 hover:bg-emerald-700 rounded-lg text-xs mb-1 font-bold text-white transition flex items-center gap-2">
        <i class="fa-solid fa-file"></i> Raíz
    </button>`;

        libData.folders.forEach(f => {
            const folderEscaped = typeof escapeStr === 'function' ? escapeStr(f) : f.replace(/'/g, "\\'").replace(/"/g, '&quot;');
            list.innerHTML += `<button 
            onclick="moverA('${folderEscaped}')" 
            class="w-full text-left px-4 py-3 bg-emerald-800 hover:bg-emerald-700 rounded-lg text-xs mb-1 text-emerald-300 transition flex items-center gap-2">
            <i class="fa-solid fa-folder"></i> ${escapeHtml(f)}
        </button>`;
        });

        document.getElementById('move-modal').classList.remove('hidden');
    }
    /**
     * `moverA(d)`
     * Mueve el archivo seleccionado a la carpeta destino utilizando el PIN Maestro.
     */
    async function moverA(d) {
        const pin = getMasterPin("PIN Maestro requerido para mover archivos del disco:");
        if (!pin) return;
        await fetch('/mover_archivo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file: fileToMove, target: d, pin: pin }) }).then(async r => {
            const data = await r.json();
            if (data.error) {
                clearPinIfInvalid(data.error);
                alert(data.error);
            }
        });
        document.getElementById('move-modal').classList.add('hidden');
        cargarLib();
    }
    /**
     * `borrar(path)`
     * Elimina un archivo individual del disco tras validar el PIN Maestro.
     */
    async function borrar(path) {
        if (!(typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin())) {
            if (typeof showToast === 'function') showToast('Solo el administrador puede eliminar archivos', 'warning');
            return;
        }
        const safePath = typeof safeDecodePath === 'function' ? safeDecodePath(path) : path;
        const pin = getMasterPin("Por seguridad, introduce el PIN Maestro para eliminar: " + safePath);
        if (pin) {
            await fetch('/borrar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ file: safePath, pin: pin })
            }).then(async r => {
                const data = await r.json();
                if (data.error) {
                    clearPinIfInvalid(data.error);
                    alert(data.error);
                } else {
                    cargarLib();
                }
            });
        }
    }

// 2. Función para Auto-Completar Géneros (Magia)
/**
 * `autoCompletarGeneros()`
 * Inicia el autotagging de géneros en segundo plano (MusicBrainz + iTunes + Deezer + Last.fm).
 */
async function autoCompletarGeneros() {
    const pin = getMasterPin("PIN Maestro requerido para ejecutar el Auto-Tagger del Servidor:");
    if (!pin) return;

    const existingModal = document.getElementById('genre-autotag-modal');
    if (existingModal) existingModal.remove();

    const overlay = document.createElement('div');
    overlay.id = 'genre-autotag-modal';
    overlay.className = 'fixed inset-0 z-[10000] bg-black/75 backdrop-blur-sm flex items-center justify-center p-4';
    overlay.innerHTML = `<div class="glass rounded-2xl p-5 w-full max-w-xl border border-white/10 shadow-2xl">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-bold text-white flex items-center gap-2"><i class="fa-solid fa-wand-magic-sparkles text-emerald-400"></i>Etiquetado de géneros y carátulas</h3>
        <button id="genre-close-x" class="text-zinc-400 hover:text-white text-sm px-2 py-1" title="Cerrar"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <label class="block text-xs font-semibold text-zinc-300 mb-1.5 uppercase tracking-wider">Modo</label>
      <select id="genre-mode" class="w-full bg-zinc-900 border border-white/10 text-white text-sm rounded-lg p-2.5 mb-3 outline-none focus:border-emerald-500">
        <option value="missing_and_junk">Limpiar basura, duplicados y completar faltantes (Recomendado)</option>
        <option value="normalize_only">Solo unificar géneros duplicados — sin internet</option>
        <option value="full_audit">Re-etiquetar toda la biblioteca</option>
        <option value="repair_covers">🖼️ Reparar carátulas faltantes (iTunes + Deezer · incrusta en MP3/M4A)</option>
      </select>
      <label class="flex items-center gap-2 text-xs text-zinc-300 mb-4 cursor-pointer select-none">
        <input id="genre-write-files" type="checkbox" checked class="accent-emerald-500">
        <span>Escribir también en archivos físicos (.mp3 / .m4a)</span>
      </label>
      <div id="genre-progress" class="hidden text-xs text-zinc-300 mb-4 bg-black/40 border border-white/10 rounded-xl p-3">
        <div class="flex items-center justify-between mb-1.5 gap-2">
          <div id="genre-progress-label" class="font-medium text-white truncate">Iniciando…</div>
          <div id="genre-progress-pct" class="text-emerald-400 font-bold shrink-0">0%</div>
        </div>
        <div class="h-2 bg-zinc-800 rounded-full overflow-hidden">
          <div id="genre-progress-bar" class="h-2 bg-emerald-500 rounded-full transition-all duration-300" style="width:0%"></div>
        </div>
        <div id="genre-progress-extra" class="mt-2 text-[11px] text-zinc-400 leading-relaxed"></div>
        <div id="genre-backup-note" class="hidden mt-1.5 text-[10px] text-emerald-400/90 font-mono truncate"></div>
        <div id="genre-samples-box" class="hidden mt-3 border-t border-white/10 pt-2">
          <div class="text-[10px] uppercase tracking-wider text-zinc-400 font-bold mb-1">Muestra de cambios recientes</div>
          <div id="genre-samples-list" class="max-h-40 overflow-y-auto space-y-1 text-[11px] font-mono"></div>
        </div>
      </div>
      <div class="flex flex-wrap justify-end gap-2">
        <button id="genre-cancel" class="px-3.5 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-semibold transition">Cerrar</button>
        <button id="genre-preview" class="px-3.5 py-2 rounded-lg bg-zinc-700 hover:bg-zinc-600 text-white text-xs font-semibold transition">Vista previa</button>
        <button id="genre-start" class="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition">Iniciar</button>
        <button id="genre-stop" class="hidden px-4 py-2 rounded-lg bg-red-700 hover:bg-red-600 text-white text-xs font-bold transition">Detener</button>
      </div>
    </div>`;
    document.body.appendChild(overlay);

    const $ = id => overlay.querySelector('#' + id);
    let polling = false;
    let closed = false;

    const closeModal = () => {
        closed = true;
        polling = false;
        overlay.remove();
    };
    $('genre-cancel').onclick = closeModal;
    $('genre-close-x').onclick = closeModal;

    const renderStatus = (status) => {
        if (!status || closed) return;
        const pct = Number(status.percent || 0);
        $('genre-progress').classList.remove('hidden');
        $('genre-progress-bar').style.width = `${pct}%`;
        $('genre-progress-pct').textContent = `${pct}%`;
        const artistPart = status.current_artist ? ` · ${status.current_artist}` : '';
        $('genre-progress-label').textContent = `${status.message || 'Procesando'} (${status.processed_artists || 0}/${status.total_artists || 0} artistas${artistPart})`;
        const sourcesText = Object.entries(status.by_source || {}).map(([k, v]) => `${k}: ${v}`).join(' · ') || '—';
        $('genre-progress-extra').textContent = `Archivos: ${status.files_updated || 0} actualizados · ${status.files_skipped || 0} sin cambio · ${status.files_failed || 0} errores | Fuentes: ${sourcesText}`;

        const backupEl = $('genre-backup-note');
        if (status.backup_path) {
            backupEl.textContent = `Respaldo DB: ${status.backup_path}`;
            backupEl.classList.remove('hidden');
        } else if (status.dry_run && !status.active) {
            backupEl.textContent = 'Modo vista previa: no se modificaron archivos ni base de datos.';
            backupEl.classList.remove('hidden');
        } else {
            backupEl.classList.add('hidden');
        }

        const samples = Array.isArray(status.sample_changes) ? status.sample_changes : [];
        const samplesBox = $('genre-samples-box');
        const samplesList = $('genre-samples-list');
        if (samples.length > 0) {
            samplesBox.classList.remove('hidden');
            samplesList.innerHTML = '';
            samples.slice(-25).reverse().forEach((item) => {
                const row = document.createElement('div');
                row.className = 'flex items-center justify-between gap-2 bg-white/5 px-2 py-1 rounded';
                const left = document.createElement('span');
                left.className = 'truncate text-zinc-300';
                left.textContent = `${item.artist || 'Desconocido'} — ${item.title || 'Sin título'}`;
                const right = document.createElement('span');
                right.className = 'shrink-0 text-emerald-300';
                right.textContent = `${item.from || 'Vacío'} → ${item.to} (${item.source || 'Local'})`;
                row.appendChild(left);
                row.appendChild(right);
                samplesList.appendChild(row);
            });
        } else {
            samplesBox.classList.add('hidden');
        }
    };

    const setRunningUi = (running) => {
        if (closed) return;
        $('genre-start').disabled = running;
        $('genre-preview').disabled = running;
        if (running) {
            $('genre-stop').disabled = false;
            $('genre-stop').classList.remove('hidden');
        } else {
            $('genre-stop').classList.add('hidden');
            $('genre-stop').disabled = false;
        }
    };

    const pollLoop = async (isDryRun) => {
        polling = true;
        setRunningUi(true);
        try {
            while (polling && !closed) {
                await new Promise(r => setTimeout(r, 1500));
                if (!polling || closed) break;
                const stRes = await fetch('/api/autotag_library/status');
                if (!stRes.ok) throw new Error(`HTTP ${stRes.status}`);
                const status = await stRes.json();
                renderStatus(status);
                if (!status.active) {
                    polling = false;
                    setRunningUi(false);
                    const dry = isDryRun || !!status.dry_run;
                    if (!dry) {
                        showToast(`✅ Géneros actualizados: ${status.files_updated || 0} pistas`, 'success');
                        if (typeof cargarLib === 'function') cargarLib();
                    } else {
                        showToast(`Vista previa lista: ${status.files_updated || 0} cambios detectados`, 'info');
                    }
                    break;
                }
            }
        } catch (err) {
            if (!closed) {
                showToast('Error consultando progreso de géneros', 'error');
                console.error(err);
                setRunningUi(false);
            }
        } finally {
            polling = false;
        }
    };

    const start = async (dry_run) => {
        if (polling) return;
        setRunningUi(true);
        $('genre-progress').classList.remove('hidden');
        $('genre-progress-label').textContent = dry_run ? 'Preparando vista previa…' : 'Iniciando proceso…';
        $('genre-progress-bar').style.width = '0%';
        $('genre-progress-pct').textContent = '0%';
        try {
            const res = await fetch('/api/autotag_library', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    pin,
                    mode: $('genre-mode').value,
                    write_files: $('genre-write-files').checked,
                    dry_run,
                }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                clearPinIfInvalid(data.error);
                showToast(data.error || 'No se pudo iniciar', 'error');
                setRunningUi(false);
                return;
            }
            await pollLoop(dry_run);
        } catch (err) {
            showToast('Error iniciando auto-etiquetado', 'error');
            console.error(err);
            setRunningUi(false);
        }
    };

    $('genre-start').onclick = () => start(false);
    $('genre-preview').onclick = () => start(true);
    $('genre-stop').onclick = async () => {
        $('genre-stop').disabled = true;
        try {
            const res = await fetch('/api/autotag_library/stop', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ pin }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                clearPinIfInvalid(data.error);
                showToast(data.error || 'No se pudo detener', 'error');
                $('genre-stop').disabled = false;
            }
        } catch (err) {
            $('genre-stop').disabled = false;
            console.error(err);
        }
    };

    // Si ya hay un proceso corriendo al abrir el modal, engancharse al progreso en vivo
    try {
        const curRes = await fetch('/api/autotag_library/status');
        if (curRes.ok) {
            const curStatus = await curRes.json();
            if (curStatus && curStatus.active) {
                if (curStatus.mode) $('genre-mode').value = curStatus.mode;
                renderStatus(curStatus);
                pollLoop(!!curStatus.dry_run);
            }
        }
    } catch (_) { /* ignorar error de consulta inicial */ }
}

// 3. Función para Auto-Tag de Videos (TMDB)
/**
 * `autoCompletarVideos()`
 * Inicia el etiquetado automático de películas y series con metadatos de TMDB y extracción de subtítulos.
 */
async function autoCompletarVideos() {
    if (!confirm("Esto buscará metadata de TMDB para tus videos y descargará carátulas automáticamente. ¿Deseas continuar?")) return;

    const pin = getMasterPin("PIN Maestro requerido para ejecutar el Auto-Tagger de Videos:");
    if (!pin) return;

    // Mostrar barra de progreso
    const progressContainer = document.getElementById('rescan-progress-container');
    const progressBar = document.getElementById('rescan-progress-bar');
    const percentText = document.getElementById('rescan-percent-text');
    const stageText = document.getElementById('rescan-stage-text');
    const messageText = document.getElementById('rescan-message');
    if (progressContainer) progressContainer.classList.remove('hidden');

    showToast("🔍 Buscando en TMDB...", "info");

    const btn = document.getElementById('btn-autotag-video');
    if (btn) btn.disabled = true;

    let pollInterval = null;

    // Polling de progreso
    /**
     * `pollProgress()`
     * Consulta `/estado` periódicamente para actualizar la barra de progreso de tareas en segundo plano.
     */
    async function pollProgress() {
        try {
            const res = await fetch('/estado');
            const data = await res.json();
            const status = data.rescan_status;

            if (status && status.active && (status.stage === 'auto_tag' || status.stage === 'subtitles')) {
                const percent = status.percent || 0;
                if (progressBar) progressBar.style.width = percent + '%';
                if (percentText) percentText.textContent = percent + '%';
                if (stageText) stageText.textContent = status.stage === 'subtitles' ? 'Extrayendo Subtítulos SRT...' : 'Auto-Tag TMDB...';
                if (messageText) messageText.textContent = status.message || '';
            }
        } catch (e) {
            console.error('Error polling progress:', e);
        }
    }

    try {
        // Iniciar polling cada 500ms
        pollInterval = setInterval(pollProgress, 500);

        const res = await fetch('/api/auto_tag_library_videos', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pin: pin })
        });
        const data = await res.json();

        // Detener polling
        if (pollInterval) clearInterval(pollInterval);

        // Consultar progreso final
        await pollProgress();

        if (data.processed !== undefined) {
            showToast(`✅ TMDB: ${data.found || 0}/${data.processed}, Posters: ${data.series_posters || 0}, Subtítulos SRT: ${data.subtitles_extracted || 0}`, "success");
            // Recargar biblioteca para ver los cambios
            setTimeout(() => cargarLib(true), 2000);
        } else if (data.error) {
            clearPinIfInvalid(data.error);
            showToast("Error: " + data.error, "error");
        }
    } catch (e) {
        showToast("Error en auto-tag de videos", "error");
        console.error(e);
    } finally {
        // Detener polling si sigue activo
        if (pollInterval) clearInterval(pollInterval);

        // Ocultar barra de progreso después de un momento
        setTimeout(() => {
            if (progressContainer) progressContainer.classList.add('hidden');
        }, 3000);

        if (btn) btn.disabled = false;
    }
}

window.repararClasificacionesNinos = async function () {
    const isAdmin = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    let pin = null;
    if (!isAdmin) {
        pin = typeof getMasterPin === 'function' ? getMasterPin("PIN Maestro requerido para reparar clasificaciones de Modo Niños:") : null;
        if (!pin) return;
    }

    const progressContainer = document.getElementById('rescan-progress-container');
    const progressBar = document.getElementById('rescan-progress-bar');
    const percentText = document.getElementById('rescan-percent-text');
    const stageText = document.getElementById('rescan-stage-text');
    const messageText = document.getElementById('rescan-message');
    if (progressContainer) progressContainer.classList.remove('hidden');

    showToast("👶 Normalizando y clasificando catálogo para Modo Niños...", "info");
    const btn = document.getElementById('btn-repair-kids');
    const btnModal = document.getElementById('btn-repair-kids-modal');
    if (btn) btn.disabled = true;
    if (btnModal) btnModal.disabled = true;

    let pollInterval = null;
    async function pollKidProgress() {
        try {
            const r = await fetch('/estado');
            const d = await r.json();
            const st = d.rescan_status;
            if (st && st.active && st.stage === 'kid_classify') {
                const pct = st.percent || 0;
                if (progressBar) progressBar.style.width = pct + '%';
                if (percentText) percentText.textContent = pct + '%';
                if (stageText) stageText.textContent = 'Clasificando Modo Niños...';
                if (messageText) messageText.textContent = st.message || '';
            }
        } catch (_) {}
    }

    try {
        pollInterval = setInterval(pollKidProgress, 500);
        const hdrs = Object.assign(
            { 'Content-Type': 'application/json' },
            (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {}
        );
        const res = await fetch('/api/admin/repair_kid_classifications', {
            method: 'POST',
            headers: hdrs,
            body: JSON.stringify(pin ? { pin } : {})
        });
        const data = await res.json();
        if (pollInterval) clearInterval(pollInterval);
        await pollKidProgress();

        if (res.ok && data && data.ok) {
            showToast(
                `👶 Modo Niños listo: ${data.tmdb_updated || 0} de TMDB, ${data.normalized || 0} normalizados · ${data.kid_safe_videos || 0} títulos aptos`,
                "success"
            );
            if (typeof cargarLib === 'function') setTimeout(() => cargarLib(true), 800);
        } else {
            if (typeof clearPinIfInvalid === 'function' && data && data.error) clearPinIfInvalid(data.error);
            showToast((data && data.error) || "Error clasificando Modo Niños", "error");
        }
    } catch (e) {
        console.error(e);
        showToast("Error ejecutando clasificación de Modo Niños", "error");
    } finally {
        if (pollInterval) clearInterval(pollInterval);
        setTimeout(() => {
            if (progressContainer) progressContainer.classList.add('hidden');
        }, 3000);
        if (btn) btn.disabled = false;
        if (btnModal) btnModal.disabled = false;
    }
};
