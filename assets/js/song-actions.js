/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — song-actions.js
 * Menú de canción, selección múltiple y playlists (elegir, crear, menú, cabecera y fila de Inicio).
 * ============================================================================
 */
(function () {
    const esc = v => escapeHtml(String(v ?? ''));
    const isAdmin = () => typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    const plain = t => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    const RECENT_KEY = 'kraken_recent_playlists';

    // Las playlists antiguas guardan rutas con %20 o barras invertidas
    const cleanPath = p => {
        const s = String(p || '');
        try { return decodeURIComponent(s).replace(/\\/g, '/'); } catch (_) { return s.replace(/\\/g, '/'); }
    };

    let mapSource = null, mapSize = 0, pathMap = new Map();
    function fileFor(path) {
        const files = libData?.files || [];
        if (mapSource !== files || mapSize !== files.length) {
            pathMap = new Map(files.map(f => [cleanPath(f.path), f]));
            mapSource = files;
            mapSize = files.length;
        }
        return pathMap.get(cleanPath(path)) || null;
    }

    function count(files) {
        const videos = files.filter(f => f?.type === 'video').length, n = files.length;
        if (videos && videos < n) return `${n} elementos`;
        if (videos) return `${n} ${n === 1 ? 'video' : 'videos'}`;
        return `${n} ${n === 1 ? 'canción' : 'canciones'}`;
    }

    function duration(files) {
        const min = Math.round(files.reduce((s, f) => s + Number(f.duration_sec || 0), 0) / 60);
        if (!min) return '';
        return min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${min % 60} min`;
    }

    async function post(url, body) {
        const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...body, owner: window.MY_EMAIL }) });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) throw new Error(data.error || 'No se pudo guardar el cambio');
        return data;
    }

    // ── Portadas ──
    function covers(files) {
        const seen = new Set(), out = [];
        for (const f of files) {
            const key = `${f.album || ''}|${f.artist || ''}`;
            if (seen.has(key)) continue;
            seen.add(key);
            out.push(getCoverUrl(f));
            if (out.length === 4) break;
        }
        return out.length === 4 ? out : out.slice(0, 1);
    }
    function mosaic(files) {
        const imgs = covers(files);
        return `<span class="pl-art ${imgs.length === 4 ? 'is-four' : ''}"><i class="fa-solid fa-music"></i>${imgs.map(u => `<img src="${esc(u)}" alt="" loading="lazy" onerror="this.remove()">`).join('')}</span>`;
    }

    // ── Hoja: sube desde abajo en el teléfono, ventana centrada en escritorio ──
    function sheet(id, html, onClose) {
        document.getElementById('kraken-menu-overlay')?.remove();
        const overlay = document.createElement('div');
        const before = document.activeElement;
        overlay.id = 'kraken-menu-overlay'; // la app de Android busca este id para cerrar con el botón atrás
        overlay.className = 'krk-sheet';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.innerHTML = `<div id="${id}" class="krk-sheet-box custom-scroll" tabindex="-1">${html}</div>`;
        const onKey = e => {
            if (e.key !== 'Escape' || document.querySelector('#playlist-create, #playlist-rename, #playlist-delete')) return;
            e.stopPropagation();
            close();
        };
        const close = () => {
            if (!overlay.isConnected) return;
            document.removeEventListener('keydown', onKey, true);
            Element.prototype.remove.call(overlay);
            before?.focus?.({ preventScroll: true });
            if (onClose) onClose();
        };
        overlay.remove = close;
        overlay.addEventListener('click', e => { if (e.target === overlay || e.target.closest('[data-close]')) close(); });
        document.addEventListener('keydown', onKey, true);
        document.body.appendChild(overlay);
        overlay.firstElementChild.focus({ preventScroll: true });
        return { box: overlay.firstElementChild, close };
    }
    const tile = (act, icon, label, on) => `<button type="button" data-act="${act}" class="sheet-tile ${on ? 'is-on' : ''}"><i class="${icon}"></i><span>${label}</span></button>`;
    const row = (act, icon, label, cls) => `<button type="button" data-act="${act}" class="sheet-row ${cls || ''}"><i class="${icon}"></i><span>${label}</span></button>`;

    // ── Cola ──
    function queueTracks(files, next) {
        const list = files.filter(Boolean);
        if (!list.length) return;
        const remote = _getActiveRemoteTarget();
        if (remote) {
            list.slice(0, 200).forEach(f => sendCommand(remote.session_id, `enqueue_media_${JSON.stringify({ id: f.id || -1, path: f.path, title: f.title || '', artist: f.artist || '', type: f.type || 'audio', cover: f.cover || '' })}`, { silent: true }));
            showToast(`${count(list.slice(0, 200))} en la cola de ${getDeviceDisplayName(remote)}`, 'success');
            return;
        }
        if (!playerQueue.length) {
            window.krkPlayTracks(list);
            return;
        }
        const current = playerQueue[currentTrackIndex];
        if (next) {
            const moving = new Set(list.filter(f => f !== current).map(f => f.path));
            for (let i = playerQueue.length - 1; i >= 0; i--) {
                if (i === currentTrackIndex || !moving.has(playerQueue[i]?.path)) continue;
                playerQueue.splice(i, 1);
                if (i < currentTrackIndex) currentTrackIndex--;
            }
            const add = list.filter(f => f !== current);
            playerQueue.splice(currentTrackIndex + 1, 0, ...add);
            window._krkUpNext = add.concat(window._krkUpNext || []).slice(0, 200);
            showToast('Sonará a continuación', 'success');
        } else {
            const have = new Set(playerQueue.map(t => t?.path));
            const fresh = list.filter(f => !have.has(f.path));
            playerQueue.push(...fresh);
            showToast(fresh.length ? `${count(fresh)} en la cola` : 'Ya estaba en la cola', fresh.length ? 'success' : 'info');
        }
        updateQueueUI();
    }

    // ── Selección múltiple: marca sobre la vista actual, sin volver a pintarla ──
    let observer = null, painting = 0, anchor = null, swallowClick = false, hold = null;

    function itemOf(target) {
        if (!target?.closest?.('#main-scroll')) return null;
        let el = target.closest('[data-path]'), item = null;
        while (el) {
            if (el.tagName !== 'BUTTON' && fileFor(el.dataset.path)) item = el;
            el = el.parentElement?.closest('[data-path]');
        }
        return item;
    }

    function paint() {
        painting = 0;
        if (!selectionMode) return;
        document.querySelectorAll('#main-scroll [data-path]').forEach(el => {
            if (el.tagName === 'BUTTON') return;
            const file = fileFor(el.dataset.path);
            if (!file || itemOf(el) !== el) return;
            const picked = selectedFiles.has(file.path);
            el.classList.add('krk-pick');
            el.classList.toggle('is-row', el.classList.contains('items-center'));
            el.classList.toggle('krk-picked', picked);
        });
    }

    function applySelection(on) {
        selectionMode = on;
        document.body.classList.toggle('krk-selecting', on);
        ['btn-select-mode', 'btn-select-mode-mobile'].forEach(id => {
            const btn = document.getElementById(id);
            btn?.classList.toggle('active', on);
            btn?.setAttribute('aria-pressed', String(on));
        });
        const root = document.getElementById('main-scroll');
        if (on) {
            if (!observer) observer = new MutationObserver(() => { if (!painting) painting = requestAnimationFrame(paint); });
            if (root) observer.observe(root, { childList: true, subtree: true });
            paint();
        } else {
            observer?.disconnect();
            selectedFiles.clear();
            anchor = null;
            document.querySelectorAll('.krk-pick').forEach(el => el.classList.remove('krk-pick', 'krk-picked', 'is-row'));
        }
        drawBar();
    }

    window.toggleSelectionMode = () => applySelection(!selectionMode);
    window.cancelSelection = () => { if (selectionMode) applySelection(false); };
    window.krkExitSelectionMode = () => { if (selectionMode || selectedFiles.size) applySelection(false); };
    window.selectRow = function (path) {
        const file = selectionMode && fileFor(path);
        if (!file) return;
        if (selectedFiles.has(file.path)) selectedFiles.delete(file.path); else selectedFiles.add(file.path);
        paint();
        updateBar();
    };

    /** Lo que marca "Todas": la vista completa, salvo en Inicio, donde solo cuenta lo que se ve. */
    function tracksInView() {
        if (currentView === 'folders') return (libData.files || []).filter(f => !currentExplorerPath || f.path.startsWith(currentExplorerPath + '/'));
        if (currentView === 'artist') return currentArtistTracks || [];
        const onHome = document.querySelector('#lib-container .krk-dynamic-shelf, #lib-container #krk-cine-mixes-section');
        if (onHome && !window._audioFullLibraryExpanded) {
            return [...new Set([...document.querySelectorAll('#lib-container .krk-pick')].map(el => fileFor(el.dataset.path)))].filter(Boolean);
        }
        return getFilteredTracks().filter(f => f.path && fileFor(f.path));
    }

    window.selectAllVisible = function () {
        if (!selectionMode) applySelection(true);
        const tracks = tracksInView();
        const all = tracks.length > 0 && tracks.every(t => selectedFiles.has(t.path));
        tracks.forEach(t => { if (all) selectedFiles.delete(t.path); else selectedFiles.add(t.path); });
        paint();
        updateBar();
    };

    const picked = () => [...selectedFiles].map(fileFor).filter(Boolean);

    function drawBar() {
        const bar = document.getElementById('batch-bar');
        if (!bar) return;
        bar.classList.toggle('hidden', !selectionMode);
        if (!selectionMode) return;
        const act = (a, icon, label, cls) => `<button type="button" data-batch="${a}" class="bb-act ${cls || ''}"><i class="fa-solid ${icon}"></i><span>${label}</span></button>`;
        bar.innerHTML = `
            <div class="bb-head">
                <button type="button" data-batch="close" class="bb-round" aria-label="Salir de la selección"><i class="fa-solid fa-xmark"></i></button>
                <div class="bb-count" aria-live="polite"><b></b><small></small></div>
                <button type="button" data-batch="all" class="bb-all">Todas</button>
            </div>
            <div class="bb-acts">
                ${act('play', 'fa-play', 'Reproducir')}
                ${act('queue', 'fa-list', 'A la cola')}
                ${act('playlist', 'fa-circle-plus', 'Playlist')}
                ${act('favorite', 'fa-heart', 'Favoritas')}
                ${currentPlaylist() ? act('remove', 'fa-circle-minus', 'Quitar') : ''}
                ${isAdmin() ? act('edit', 'fa-pen', 'Editar') + act('covers', 'fa-image', 'Portadas') + act('delete', 'fa-trash', 'Eliminar', 'is-danger') : ''}
            </div>`;
        updateBar();
    }

    function updateBar() {
        const bar = document.getElementById('batch-bar');
        if (!bar || !selectionMode || !bar.firstElementChild) return;
        const files = picked();
        bar.querySelector('.bb-count b').textContent = files.length ? count(files) : 'Selecciona';
        bar.querySelector('.bb-count small').textContent = files.length ? duration(files) : 'Toca lo que quieras marcar';
        bar.querySelectorAll('.bb-act').forEach(b => { b.disabled = !files.length; });
    }
    window.updateBatchUI = updateBar;

    async function favoriteAll(files) {
        const pending = files.filter(f => Number(f.rating) !== 1);
        applySelection(false);
        for (const f of pending) await procesarFavorito(f.path);
        showToast(pending.length ? `${count(pending)} en favoritos` : 'Ya estaban en favoritos', 'success');
    }

    async function removeFrom(name, files) {
        let removed = 0;
        for (const f of files) {
            try {
                await post('/playlist/remove_item', { playlist: name, file: f.path, name, path: f.path });
                forget(name, f);
                removed++;
            } catch (_) { }
        }
        refreshPlaylists(name);
        const failed = files.length - removed;
        showToast(failed ? `No se pudieron quitar ${failed}` : `${removed === 1 ? 'Quitada' : `Quitadas ${removed}`} de "${name}"`, failed ? 'error' : 'info');
    }

    document.addEventListener('click', e => {
        const btn = e.target.closest?.('#batch-bar [data-batch]');
        if (!btn) return;
        const act = btn.dataset.batch, files = picked();
        if (act === 'close') return applySelection(false);
        if (act === 'all') return window.selectAllVisible();
        if (!files.length) return;
        if (act === 'play') {
            applySelection(false);
            const remote = _getActiveRemoteTarget();
            if (remote) { playNow(files[0].path); if (files.length > 1) queueTracks(files.slice(1)); }
            else window.krkPlayTracks(files);
        }
        else if (act === 'queue') { applySelection(false); queueTracks(files); }
        else if (act === 'playlist') openPlaylistModal(null, 'add');
        else if (act === 'favorite') favoriteAll(files);
        else if (act === 'remove') { const name = currentPlaylist(); applySelection(false); removeFrom(name, files); }
        else if (act === 'edit') abrirEditorMasivo();
        else if (act === 'covers') { const songs = files.filter(f => f.type !== 'video').map(f => f.path); if (songs.length) { applySelection(false); window.krkFixCovers(songs); } else showToast('Marca canciones, no videos', 'info'); }
        else if (act === 'delete') confirmarBorradoMasivo();
    });

    // En captura: así funciona igual en tarjetas, listas, artistas, carpetas y filas de Inicio
    document.addEventListener('click', e => {
        if (swallowClick) {
            swallowClick = false;
            e.preventDefault();
            e.stopPropagation();
            return;
        }
        const item = selectionMode && itemOf(e.target);
        if (!item) return;
        e.preventDefault();
        e.stopPropagation();
        const items = [...document.querySelectorAll('#main-scroll .krk-pick')];
        const at = items.indexOf(item), from = items.indexOf(anchor);
        if (e.shiftKey && from >= 0) {
            items.slice(Math.min(at, from), Math.max(at, from) + 1).forEach(el => { const f = fileFor(el.dataset.path); if (f) selectedFiles.add(f.path); });
            paint();
            updateBar();
        } else {
            window.selectRow(item.dataset.path);
        }
        anchor = item;
    }, true);

    // Mantener pulsado (táctil) empieza a seleccionar; clic derecho (ratón) abre el menú
    const dropHold = () => { clearTimeout(hold?.timer); hold = null; };
    document.addEventListener('pointerdown', e => {
        swallowClick = false;
        dropHold();
        if (e.pointerType !== 'touch' || selectionMode) return;
        const item = itemOf(e.target);
        if (!item) return;
        hold = { x: e.clientX, y: e.clientY, timer: setTimeout(() => {
            hold = null;
            swallowClick = true;
            applySelection(true);
            window.selectRow(item.dataset.path);
            navigator.vibrate?.(15);
        }, 480) };
    }, { passive: true });
    document.addEventListener('pointermove', e => { if (hold && Math.hypot(e.clientX - hold.x, e.clientY - hold.y) > 10) dropHold(); }, { passive: true });
    document.addEventListener('pointerup', dropHold, { passive: true });
    document.addEventListener('pointercancel', dropHold, { passive: true });
    document.addEventListener('contextmenu', e => {
        const item = itemOf(e.target);
        if (!item) return;
        e.preventDefault();
        if (selectionMode || swallowClick || hold) return;
        openContextMenu(e, item.dataset.path);
    });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape' && selectionMode && !document.querySelector('.krk-sheet, [aria-modal="true"]')) applySelection(false);
    });

    // ── Menú de una canción o video ──
    window.openContextMenu = function (event, path) {
        event?.preventDefault?.();
        event?.stopPropagation?.();
        currentContextPath = path;
        const file = fileFor(path);
        const audio = file?.type === 'audio';
        const shown = file || { title: String(path || '').split('/').filter(Boolean).pop(), artist: '', path };
        const remote = _getActiveRemoteTarget();
        const name = currentPlaylist();
        const hasArtist = audio && file.artist && !/^(desconocido|unknown)$/i.test(file.artist);
        const saved = Boolean(file?.in_watchlist);
        const s = sheet('song-menu', `
            <div class="sheet-head">
                <span class="pl-art"><i class="fa-solid ${audio ? 'fa-music' : 'fa-film'}"></i><img src="${esc(getCoverUrl(shown))}" alt="" onerror="this.remove()"></span>
                <div><b>${esc(shown.clean_title || shown.title)}</b><small>${esc(audio ? [file.artist, file.album].filter(Boolean).join(' · ') : (shown.tmdb_year || ''))}</small></div>
                <button type="button" data-close class="bb-round" aria-label="Cerrar"><i class="fa-solid fa-xmark"></i></button>
            </div>
            ${file ? `<div class="sheet-tiles">
                ${tile('queue', 'fa-solid fa-list', 'A la cola')}
                ${tile('playlist', 'fa-solid fa-circle-plus', 'Playlist')}
                ${tile('favorite', `fa-${Number(file.rating) === 1 ? 'solid' : 'regular'} fa-heart`, 'Favorita', Number(file.rating) === 1)}
                ${tile('select', 'fa-regular fa-square-check', 'Seleccionar')}
            </div>` : ''}
            <div class="sheet-list">
                ${file && remote ? row('remote', 'fa-solid fa-tower-broadcast', `Reproducir en ${esc(getDeviceDisplayName(remote))}`) : ''}
                ${file && !remote ? row('next', 'fa-solid fa-forward-step', 'Reproducir a continuación') : ''}
                ${file && !audio && typeof toggleVideoWatchlist === 'function' ? row('watch', `fa-${saved ? 'solid' : 'regular'} fa-bookmark`, saved ? 'Quitar de Por ver' : 'Guardar en Por ver') : ''}
                ${hasArtist ? row('artist', 'fa-solid fa-user', `Ver a ${esc(file.artist)}`) + row('radio', 'fa-solid fa-tower-cell', 'Radio del artista') : ''}
                ${file && name ? row('unlist', 'fa-solid fa-circle-minus', 'Quitar de esta playlist') : ''}
                ${row('share', 'fa-solid fa-share-nodes', 'Compartir enlace')}
                ${isAdmin() ? `<hr>${row('edit', 'fa-solid fa-pen', 'Editar etiquetas')}${file.type === 'video' ? '' : row('cover', 'fa-solid fa-image', 'Corregir portada')}${row('move', 'fa-solid fa-folder-tree', 'Mover archivo')}${row('delete', 'fa-solid fa-trash', 'Eliminar archivo', 'is-danger')}` : ''}
            </div>`);
        s.box.addEventListener('click', e => {
            const act = e.target.closest('[data-act]')?.dataset.act;
            if (!act) return;
            s.close();
            if (act === 'queue') queueTracks([file]);
            else if (act === 'next') queueTracks([file], true);
            else if (act === 'playlist') openPlaylistModal(file.path, 'add');
            else if (act === 'favorite') procesarFavorito(file.path);
            else if (act === 'select') { applySelection(true); window.selectRow(file.path); }
            else if (act === 'remote') sendFileToControlledDevice(file);
            else if (act === 'watch') { const k = window.getWatchlistKeyForItem(file); toggleVideoWatchlist(k.key, k.path, null); }
            else if (act === 'artist') verArtista(file.artist);
            else if (act === 'radio') crearRadioArtista(file.artist);
            else if (act === 'unlist') removeFrom(name, [file]);
            else if (act === 'share') openShareModal(path);
            else if (act === 'edit') abrirEditorMasivo(path);
            else if (act === 'cover') window.krkFixCovers([file.path]);
            else if (act === 'move') abrirMover(path);
            else if (act === 'delete') borrar(path);
        });
    };

    // ── Playlists: datos ──
    function currentPlaylist() {
        const lib = String(currentLibrary || '');
        return lib.startsWith('playlist:') ? lib.slice(9) : '';
    }
    const tracksOf = name => (libData?.playlists?.[name] || []).map(fileFor).filter(Boolean);
    const recents = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch (_) { return []; } };
    function touch(name) {
        try { localStorage.setItem(RECENT_KEY, JSON.stringify([name, ...recents().filter(n => n !== name)].slice(0, 30))); } catch (_) { }
    }
    /** Primero las usadas hace poco y después por nombre. */
    function sortedNames() {
        const recent = recents();
        const rank = n => { const i = recent.indexOf(n); return i < 0 ? 999 : i; };
        return Object.keys(libData?.playlists || {}).sort((a, b) => rank(a) - rank(b) || a.localeCompare(b, 'es', { sensitivity: 'base' }));
    }
    window.krkTouchPlaylist = touch;

    // Se actualiza en memoria: volver a pedir la biblioteca entera tardaba segundos por cada canción
    function remember(name, files) {
        const list = libData.playlists[name] || (libData.playlists[name] = []);
        const have = new Set(list.map(cleanPath));
        files.forEach(f => {
            if (!have.has(cleanPath(f.path))) list.push(f.path);
            if (!Array.isArray(f.playlists)) f.playlists = [];
            if (!f.playlists.includes(name)) f.playlists.push(name);
        });
    }
    function forget(name, file) {
        const key = cleanPath(file.path);
        libData.playlists[name] = (libData.playlists[name] || []).filter(p => cleanPath(p) !== key);
        if (Array.isArray(file.playlists)) file.playlists = file.playlists.filter(n => n !== name);
    }
    function refreshPlaylists(name) {
        renderSidebarLists();
        if (name && currentPlaylist() === name) renderLib();
        else {
            const home = document.getElementById('krk-home-playlists');
            if (home) home.outerHTML = window.krkPlaylistsRowHtml() || '<div id="krk-home-playlists" class="hidden"></div>';
        }
    }

    async function addTo(name, files) {
        const data = await post('/playlist/add_batch', { name, paths: files.map(f => f.path) });
        remember(name, files);
        touch(name);
        return data;
    }

    // ── Elegir playlist ──
    window.openPlaylistModal = function (path) {
        const temp = Array.isArray(window.tempPlaylistPaths) && window.tempPlaylistPaths.length ? window.tempPlaylistPaths : null;
        window.tempPlaylistPaths = null;
        const single = Boolean(path);
        const fromSelection = !single && !temp;
        const files = (single ? [path] : (temp || [...selectedFiles])).map(fileFor).filter(Boolean);
        if (!files.length) { showToast('No hay canciones para añadir', 'warning'); return; }
        const names = sortedNames();
        const rows = () => names.map(n => {
            const inside = new Set((libData.playlists[n] || []).map(cleanPath));
            const has = files.every(f => inside.has(cleanPath(f.path)));
            return `<button type="button" class="pl-row ${has ? 'is-on' : ''}" data-pl="${esc(n)}" aria-pressed="${has}">
                ${mosaic(tracksOf(n).slice(0, 40))}<span class="pl-name"><b>${esc(n)}</b><small>${inside.size === 1 ? '1 canción' : `${inside.size} canciones`}</small></span>
                <i class="fa-solid ${has ? 'fa-circle-check' : 'fa-circle-plus'}"></i></button>`;
        }).join('');
        const s = sheet('playlist-picker', `
            <div class="sheet-head"><div><b>Añadir a playlist</b><small>${single ? esc(files[0].title) : count(files)}</small></div>
                <button type="button" data-close class="bb-round" aria-label="Cerrar"><i class="fa-solid fa-xmark"></i></button></div>
            <button type="button" class="pl-row is-new" data-new><span class="pl-art"><i class="fa-solid fa-plus"></i></span><span class="pl-name"><b>Nueva playlist</b></span></button>
            ${names.length > 7 ? '<input type="search" class="sheet-search" placeholder="Buscar playlist" aria-label="Buscar playlist">' : ''}
            <div class="pl-rows">${rows()}</div>`);
        s.box.querySelector('.sheet-search')?.addEventListener('input', e => {
            s.box.querySelectorAll('.pl-rows .pl-row').forEach(b => b.classList.toggle('hidden', !plain(b.dataset.pl).includes(plain(e.target.value))));
        });
        s.box.addEventListener('click', async e => {
            if (e.target.closest('[data-new]')) {
                s.close();
                if (await crearPlaylist(files.map(f => f.path)) && fromSelection) window.cancelSelection();
                return;
            }
            const btn = e.target.closest('.pl-row[data-pl]');
            if (!btn || btn.disabled) return;
            const name = btn.dataset.pl;
            btn.disabled = true;
            try {
                if (single && btn.classList.contains('is-on')) {
                    await post('/playlist/remove_item', { playlist: name, file: files[0].path, name, path: files[0].path });
                    forget(name, files[0]);
                    showToast(`Quitada de "${name}"`, 'info');
                } else {
                    const d = await addTo(name, files);
                    showToast(d.added ? `${d.added === 1 ? 'Añadida' : `Añadidas ${d.added}`} a "${name}"${d.ignored ? ` · ${d.ignored} ya estaban` : ''}` : `Ya estaba en "${name}"`, 'success');
                }
                s.close();
                if (fromSelection) window.cancelSelection();
                refreshPlaylists(name);
            } catch (ex) {
                btn.disabled = false;
                showToast(ex.message, 'error');
            }
        });
    };
    window.closePlaylistModal = () => document.getElementById('playlist-picker')?.parentElement.remove();

    // ── Añadir canciones desde la propia playlist ──
    window.openSongPicker = function (name) {
        let added = 0, timer = null;
        const songs = (libData?.files || []).filter(f => f.type === 'audio' && !f.is_adult);
        const text = new Map();
        const s = sheet('song-picker', `
            <div class="sheet-head"><div><b>Añadir canciones</b><small>${esc(name)}</small></div>
                <button type="button" data-close class="sheet-done">Listo</button></div>
            <input type="search" class="sheet-search" placeholder="Canción, artista o álbum" aria-label="Buscar canciones">
            <div class="pl-rows"></div>`, () => { if (added) refreshPlaylists(name); });
        s.box.classList.add('is-tall');
        const input = s.box.querySelector('.sheet-search'), list = s.box.querySelector('.pl-rows');
        const draw = () => {
            const inside = new Set((libData.playlists[name] || []).map(cleanPath));
            const words = plain(input.value).split(/\s+/).filter(Boolean);
            let found;
            if (words.length) {
                found = songs.filter(f => {
                    if (!text.has(f)) text.set(f, plain(`${f.title} ${f.artist} ${f.album}`));
                    return words.every(w => text.get(f).includes(w));
                });
            } else {
                // Sin búsqueda propone lo más escuchado, empezando por artistas que ya están en la lista
                const artists = new Set(tracksOf(name).map(f => f.artist));
                found = songs.filter(f => !inside.has(cleanPath(f.path)))
                    .sort((a, b) => artists.has(b.artist) - artists.has(a.artist) || Number(b.play_count || 0) - Number(a.play_count || 0));
            }
            list.innerHTML = found.slice(0, 60).map(f => {
                const has = inside.has(cleanPath(f.path));
                return `<button type="button" class="pl-row ${has ? 'is-on' : ''}" data-song="${esc(f.path)}" aria-pressed="${has}">
                    ${mosaic([f])}<span class="pl-name"><b>${esc(f.title)}</b><small>${esc(f.artist)}</small></span><i class="fa-solid ${has ? 'fa-circle-check' : 'fa-circle-plus'}"></i></button>`;
            }).join('') || '<p class="sheet-empty">No hay canciones con ese nombre.</p>';
        };
        input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(draw, 120); });
        list.addEventListener('click', async e => {
            const btn = e.target.closest('[data-song]'), file = btn && fileFor(btn.dataset.song);
            if (!file || btn.disabled) return;
            const has = btn.classList.contains('is-on');
            btn.disabled = true;
            try {
                if (has) { await post('/playlist/remove_item', { playlist: name, file: file.path, name, path: file.path }); forget(name, file); }
                else await addTo(name, [file]);
                added++;
                btn.classList.toggle('is-on', !has);
                btn.setAttribute('aria-pressed', String(!has));
                btn.lastElementChild.className = `fa-solid ${has ? 'fa-circle-plus' : 'fa-circle-check'}`;
            } catch (ex) { showToast(ex.message, 'error'); }
            btn.disabled = false;
        });
        draw();
        if (window.matchMedia('(hover: hover)').matches) input.focus();
    };

    // ── Menú, cabecera y fila de playlists ──
    function play(name, shuffle) {
        const list = tracksOf(name);
        if (!list.length) { showToast('Esta playlist está vacía', 'info'); return; }
        if (shuffle) for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
        touch(name);
        const remote = _getActiveRemoteTarget();
        if (remote) { playNow(list[0].path); if (list.length > 1) queueTracks(list.slice(1)); }
        else window.krkPlayTracks(list);
    }

    window.openPlaylistMenu = function (name) {
        const files = tracksOf(name);
        const s = sheet('playlist-menu', `
            <div class="sheet-head">${mosaic(files)}<div><b>${esc(name)}</b><small>${[count(files), duration(files)].filter(Boolean).join(' · ')}</small></div>
                <button type="button" data-close class="bb-round" aria-label="Cerrar"><i class="fa-solid fa-xmark"></i></button></div>
            <div class="sheet-list">
                ${row('play', 'fa-solid fa-play', 'Reproducir')}${row('shuffle', 'fa-solid fa-shuffle', 'Mezclar')}${row('queue', 'fa-solid fa-list', 'Añadir a la cola')}
                ${row('add', 'fa-solid fa-circle-plus', 'Añadir canciones')}<hr>
                ${row('rename', 'fa-solid fa-pen', 'Cambiar nombre')}${row('share', 'fa-solid fa-share-nodes', 'Compartir código')}${row('delete', 'fa-solid fa-trash', 'Borrar playlist', 'is-danger')}
            </div>`);
        s.box.addEventListener('click', e => {
            const act = e.target.closest('[data-act]')?.dataset.act;
            if (!act) return;
            s.close();
            runPlaylist(act, name);
        });
    };

    function runPlaylist(act, name) {
        if (act === 'open') { if (typeof closeSidebar === 'function') closeSidebar(); touch(name); abrirPlaylist(name); window.scrollKrakenMainTo(0, 'instant'); }
        else if (act === 'new') crearPlaylist();
        else if (act === 'menu') window.openPlaylistMenu(name);
        else if (act === 'play' || act === 'shuffle') play(name, act === 'shuffle');
        else if (act === 'queue') queueTracks(tracksOf(name));
        else if (act === 'add') window.openSongPicker(name);
        else if (act === 'rename') renamePlaylist(name);
        else if (act === 'share') sharePlaylist(name);
        else if (act === 'offline') tapDownload(name);
        else if (act === 'delete') deletePlaylist(name);
    }
    document.addEventListener('click', e => {
        const btn = e.target.closest?.('[data-pl-act]');
        if (btn) runPlaylist(btn.dataset.plAct, btn.dataset.pl);
    });

    window.renamePlaylist = function (oldName) {
        const d = window.krkDialog('playlist-rename', `<form>
            <h3 class="text-lg font-bold text-white mb-4">Cambiar nombre</h3>
            <input name="title" maxlength="80" autocomplete="off" aria-label="Nombre" value="${esc(oldName)}" class="sheet-search">
            <p data-error role="alert" class="hidden text-sm text-red-400 mt-3"></p>
            <div class="sheet-foot"><button type="button" data-close class="sheet-btn">Cancelar</button><button type="submit" class="sheet-btn is-main">Guardar</button></div></form>`);
        const form = d.box.querySelector('form'), input = form.elements.title;
        input.select();
        form.addEventListener('submit', async e => {
            e.preventDefault();
            const newName = input.value.trim();
            if (!newName || newName === oldName) return d.close();
            try {
                await post('/playlist/rename', { old_name: oldName, new_name: newName });
            } catch (ex) {
                const err = d.box.querySelector('[data-error]');
                err.textContent = ex.message;
                err.classList.remove('hidden');
                return;
            }
            d.close();
            const files = tracksOf(oldName);
            libData.playlists[newName] = libData.playlists[oldName] || [];
            delete libData.playlists[oldName];
            files.forEach(f => { if (Array.isArray(f.playlists)) f.playlists = f.playlists.map(n => (n === oldName ? newName : n)); });
            touch(newName);
            if (currentPlaylist() === oldName) abrirPlaylist(newName);
            refreshPlaylists();
        });
    };

    window.deletePlaylist = function (name) {
        const d = window.krkDialog('playlist-delete', `
            <h3 class="text-lg font-bold text-white mb-2">¿Borrar "${esc(name)}"?</h3>
            <p class="text-sm text-zinc-400">Las canciones se quedan en tu biblioteca. La playlist no se puede recuperar.</p>
            <div class="sheet-foot"><button type="button" data-close class="sheet-btn">Cancelar</button><button type="button" data-ok class="sheet-btn is-danger">Borrar</button></div>`);
        d.box.querySelector('[data-ok]').addEventListener('click', async () => {
            d.close();
            try { await post('/playlist/delete', { name }); } catch (ex) { showToast(ex.message, 'error'); return; }
            const viewing = currentPlaylist() === name;
            tracksOf(name).forEach(f => forget(name, f));
            delete libData.playlists[name];
            showToast(`"${name}" borrada`, 'info');
            if (viewing) enterMainLibrary();
            refreshPlaylists();
        });
    };

    /** Tras crear una playlist en el servidor, la deja lista en pantalla. */
    window.krkPlaylistCreated = function (name, paths) {
        libData.playlists[name] = [];
        remember(name, paths.map(fileFor).filter(Boolean));
        touch(name);
        refreshPlaylists();
    };

    window.krkPlaylistHeaderHtml = function () {
        const name = currentPlaylist();
        if (!name || !libData?.playlists?.[name]) return '';
        const files = tracksOf(name), n = esc(name);
        return `<header class="pl-head col-span-full">
            ${mosaic(files)}
            <div class="pl-info"><h2>${n}</h2><p>${[count(files), duration(files)].filter(Boolean).join(' · ')}</p>
                <div class="pl-bar">
                    ${files.length ? `<div class="pl-acts">
                        <button type="button" data-pl-act="play" data-pl="${n}" class="pl-play" aria-label="Reproducir"><i class="fa-solid fa-play"></i><span>Reproducir</span></button>
                        <button type="button" data-pl-act="shuffle" data-pl="${n}" class="bb-round pl-shuffle" title="Mezclar" aria-label="Mezclar"><i class="fa-solid fa-shuffle"></i></button>
                        <button type="button" data-pl-act="offline" data-pl="${n}" class="pl-dl"><i class="fa-solid fa-arrow-down"></i></button>
                        <button type="button" data-pl-act="share" data-pl="${n}" class="bb-round" title="Compartir código" aria-label="Compartir código"><i class="fa-solid fa-share-nodes"></i></button>
                        <button type="button" data-pl-act="menu" data-pl="${n}" class="bb-round" title="Más opciones" aria-label="Más opciones"><i class="fa-solid fa-ellipsis"></i></button>
                    </div>` : ''}
                    <div class="pl-acts">
                        <button type="button" data-pl-act="add" data-pl="${n}" class="sheet-btn ${files.length ? '' : 'is-main'}"><i class="fa-solid fa-plus"></i> Añadir canciones</button>
                        ${files.length ? '' : `<button type="button" data-pl-act="menu" data-pl="${n}" class="bb-round" aria-label="Más opciones"><i class="fa-solid fa-ellipsis"></i></button>`}
                    </div>
                </div></div></header>`;
    };

    // ── Botón de descarga: vacío, con anillo de progreso, o verde cuando ya está todo guardado ──
    function downloadState(name) {
        const songs = tracksOf(name).filter(f => f.type === 'audio');
        const saved = songs.filter(f => offlinePaths.has(f.path)).length;
        const job = _collectBgItems().find(j => j.label === name);
        return { total: songs.length, saved, job, done: songs.length > 0 && saved === songs.length };
    }
    function tapDownload(name) {
        const st = downloadState(name);
        if (st.job) toggleBgDownloadPanel();
        else if (st.done) showToast('Ya está guardada en este dispositivo. Se borra desde Sin conexión, en tu menú de usuario.', 'info');
        else downloadCurrentPlaylistOffline();
    }
    window.krkSyncPlaylistDownload = function () {
        const btn = document.querySelector('.pl-head .pl-dl');
        if (!btn || typeof offlinePaths === 'undefined') return;
        const st = downloadState(btn.dataset.pl);
        const part = st.job ? st.job.done / (st.job.total || 1) : st.saved / (st.total || 1);
        const label = st.job ? `Descargando ${st.job.done} de ${st.job.total}`
            : st.done ? 'Guardada en este dispositivo'
                : st.saved ? `Guardar las que faltan (${st.saved} de ${st.total})` : 'Guardar para escuchar sin conexión';
        btn.style.setProperty('--part', `${Math.round(part * 100)}%`);
        btn.classList.toggle('is-busy', Boolean(st.job));
        btn.classList.toggle('is-done', st.done && !st.job);
        btn.title = label;
        btn.setAttribute('aria-label', label);
    };

    /** Tarjeta de las filas del inicio de Música. `open` y `play` son los atributos de cada botón, ya escapados. */
    window.krkHomeCardHtml = function ({ name, sub = '', label = '', cover = '', img = '', open = '', play = '', tint = '' }) {
        const art = img || (cover ? `<img src="${esc(cover)}" alt="" loading="lazy" onerror="this.remove()">` : '');
        return `<div class="mix-card ${tint ? 'is-wide' : ''}" ${tint ? `style="--tint:${tint}"` : ''}>
            <button type="button" class="mix-open tv-focusable" ${open}>
                <i class="fa-solid fa-music mix-icon"></i>${art}
                <span class="mix-text">${label ? `<small>${esc(label)}</small>` : ''}<b>${esc(name)}</b><em>${esc(sub)}</em></span></button>
            ${play ? `<button type="button" class="mix-play tv-focusable" ${play}><i class="fa-solid fa-play"></i></button>` : ''}
        </div>`;
    };

    window.krkPlaylistsRowHtml = function () {
        const names = sortedNames();
        if (!names.length) return '';
        const used = new Set();
        const cards = names.slice(0, 40).map(name => {
            const files = tracksOf(name), n = esc(name);
            const best = files.slice(0, 200).sort((a, b) => Number(b.play_count || 0) - Number(a.play_count || 0));
            const art = best.find(f => !used.has(f.album || f.path)) || best[0];
            if (art) used.add(art.album || art.path);
            return window.krkHomeCardHtml({
                name, sub: count(files), cover: art ? getCoverUrl(art) : '',
                open: `data-pl-act="open" data-pl="${n}"`,
                play: files.length ? `data-pl-act="play" data-pl="${n}" title="Reproducir" aria-label="Reproducir ${n}"` : '',
            });
        }).join('');
        return `<section id="krk-home-playlists" class="col-span-full md:my-2">
            <div class="pl-title"><h3 class="home-title">Tus playlists</h3><button type="button" class="sheet-btn" data-pl-act="new"><i class="fa-solid fa-plus"></i> Nueva</button></div>
            <div class="pl-strip no-scrollbar">${cards}</div></section>`;
    };

    window.krkPlaylistSidebarHtml = function () {
        const active = currentPlaylist();
        return sortedNames().map(name => {
            const n = esc(name), total = (libData.playlists[name] || []).length;
            return `<div class="pl-side ${active === name ? 'is-on' : ''}">
                <button type="button" class="pl-side-open" data-pl-act="open" data-pl="${n}">${mosaic(tracksOf(name).slice(0, 1))}<span class="pl-name"><b>${n}</b><small>${total === 1 ? '1 canción' : `${total} canciones`}</small></span></button>
                <button type="button" class="pl-side-more" data-pl-act="menu" data-pl="${n}" aria-label="Opciones de ${n}"><i class="fa-solid fa-ellipsis-vertical"></i></button></div>`;
        }).join('') || '<p class="sheet-empty">Crea tu primera playlist con el botón Nueva.</p>';
    };
})();
