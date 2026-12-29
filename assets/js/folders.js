/** Explorador de carpetas de la biblioteca: música y video tal como están en el disco. */
(function () {
    const SORTS = [['name', 'Nombre'], ['date', 'Más recientes'], ['size', 'Tamaño']];
    let sortBy = 'name';
    try { sortBy = SORTS.some(s => s[0] === localStorage.getItem('kraken_folder_sort')) ? localStorage.getItem('kraken_folder_sort') : 'name'; } catch (_) {}

    const byName = (a, b) => String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' });
    const plural = (n, one, many) => `${n.toLocaleString('es-MX')} ${n === 1 ? one : many}`;
    const caratula = path => `/caratula/${path.split('/').map(encodeURIComponent).join('/')}`;

    function sizeText(bytes) {
        if (!bytes) return '';
        const gb = bytes / 1024 ** 3;
        return gb >= 1 ? `${gb.toFixed(gb >= 100 ? 0 : 1)} GB` : `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`;
    }

    function counts(stats) {
        const parts = [];
        if (stats.audio) parts.push(plural(stats.audio, 'canción', 'canciones'));
        if (stats.video) parts.push(plural(stats.video, 'video', 'videos'));
        return parts.join(' · ');
    }

    function tally(stats, f) {
        stats[f.type === 'video' ? 'video' : 'audio']++;
        stats.bytes += Number(f.size_bytes) || 0;
        stats.date = Math.max(stats.date, Number(f.date) || 0);
    }

    const newStats = () => ({ audio: 0, video: 0, bytes: 0, date: 0 });

    function byFolder(a, b) {
        const diff = sortBy === 'date' ? b.date - a.date : (sortBy === 'size' ? b.bytes - a.bytes : 0);
        return diff || byName(a.name, b.name);
    }

    /** Mismo orden en pantalla y al reproducir. */
    function byFile(a, b) {
        const diff = sortBy === 'date' ? (b.date || 0) - (a.date || 0) : (sortBy === 'size' ? (b.size_bytes || 0) - (a.size_bytes || 0) : 0);
        return diff || byName(a.path, b.path);
    }

    /** Hasta cuatro portadas distintas; una carpeta con un solo álbum o serie enseña una sola, grande. */
    function pickCovers(files) {
        const seen = new Map();
        for (const f of files) {
            const key = f.type === 'video' ? (f.tmdb_id || f.full_folder || f.path) : (f.album || f.artist || f.path);
            if (!seen.has(key)) seen.set(key, f.path);
            if (seen.size === 4) break;
        }
        const list = [...seen.values()];
        return list.length === 4 ? list : list.slice(0, 1);
    }

    function mark(name, term) {
        if (!term) return escapeHtml(name);
        const at = name.toLowerCase().indexOf(term);
        if (at < 0) return escapeHtml(name);
        return `${escapeHtml(name.slice(0, at))}<mark>${escapeHtml(name.slice(at, at + term.length))}</mark>${escapeHtml(name.slice(at + term.length))}`;
    }

    function folderCard(folder, term) {
        const covers = pickCovers(folder.files);
        const icon = folder.video > folder.audio ? 'fa-film' : 'fa-music';
        return `
            <div class="fold-card" data-path="${escapeHtml(folder.path)}">
                <button type="button" class="fold-open tv-focusable" data-fold="open">
                    <span class="fold-art fold-art-${covers.length}">
                        <i class="fa-solid ${icon}"></i>
                        ${covers.map(p => `<img data-src="${escapeHtml(caratula(p))}" alt="" decoding="async" class="lazy-img" onerror="this.style.visibility='hidden'">`).join('')}
                    </span>
                    <span class="fold-name" title="${escapeHtml(folder.name)}">${mark(folder.name, term)}</span>
                    <span class="fold-meta">${counts(folder)}</span>
                    <span class="fold-meta">${sizeText(folder.bytes)}</span>
                </button>
                <span class="fold-actions">
                    ${folder.audio ? `<button type="button" data-fold="add" title="Añadir a una playlist" aria-label="Añadir ${escapeHtml(folder.name)} a una playlist"><i class="fa-solid fa-plus"></i></button>` : ''}
                    <button type="button" data-fold="play" title="Reproducir carpeta" aria-label="Reproducir ${escapeHtml(folder.name)}"><i class="fa-solid fa-play"></i></button>
                </span>
            </div>`;
    }

    /** Muestra la vista de biblioteca y deja activo el explorador. */
    function enterView(targetPath) {
        const libView = document.getElementById('view-library');
        if (libView?.classList.contains('hidden')) {
            document.querySelectorAll('[id^="view-"]').forEach(el => el.classList.add('hidden'));
            libView.classList.remove('hidden');
            ['mobile-header', 'desktop-header'].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.style.display = '';
            });
            document.getElementById('sidebar-filters')?.classList.remove('hidden');
        }
        if (typeof closeSidebar === 'function') closeSidebar();
        document.querySelectorAll('.sidebar-link').forEach(el => el.classList.remove('active'));
        // Al entrar al explorador desde otra vista, la búsqueda anterior filtraría las carpetas sin que se note.
        if (currentView !== 'folders') window.krkResetSearchInputs();
        window.krkBeginView();
        const moved = currentView !== 'folders' || currentExplorerPath !== targetPath;
        currentView = 'folders';
        currentExplorerPath = targetPath;
        document.body.classList.add('krk-in-folders');
        // En Video, los botones de selección viven dentro de los filtros, que aquí no se muestran.
        const selection = document.getElementById('desktop-selection-controls');
        const anchor = document.getElementById('desktop-selection-anchor');
        if (selection && anchor) {
            anchor.appendChild(selection);
            anchor.classList.remove('hidden');
        }
        document.getElementById('smart-mixes-container')?.classList.add('hidden');
        if (typeof updateAudioSectionNav === 'function') updateAudioSectionNav();
        return moved;
    }

    window.renderFolderView = function (targetPath = '') {
        const moved = enterView(targetPath);
        const container = document.getElementById('lib-container');
        if (!container) return;
        container.className = 'w-full min-w-0 overflow-x-hidden';

        const term = (document.getElementById('lib-search-mobile')?.value || document.getElementById('lib-search-desktop')?.value || '').trim().toLowerCase();
        const prefix = targetPath ? targetPath + '/' : '';
        const folders = new Map();
        const here = [];
        const total = newStats();

        for (const f of libData.files) {
            if (prefix && !f.path.startsWith(prefix)) continue;
            if (term && ![f.title, f.artist, f.album, f.path].some(v => String(v || '').toLowerCase().includes(term))) continue;
            tally(total, f);
            const rel = f.path.slice(prefix.length);
            const cut = rel.indexOf('/');
            if (cut < 0) { here.push(f); continue; }
            const name = rel.slice(0, cut);
            if (!folders.has(name)) folders.set(name, { name, path: prefix + name, files: [], ...newStats() });
            const folder = folders.get(name);
            folder.files.push(f);
            tally(folder, f);
        }

        const folderList = [...folders.values()].sort(byFolder);
        here.sort(byFile);
        // Los archivos visibles que usan "Reproducir" y "Seleccionar todo".
        window.currentVisibleFiles = here;

        const parts = targetPath ? targetPath.split('/') : [];
        const crumbs = [`<button type="button" data-fold="go" data-to=""><i class="fa-solid fa-house"></i><span>Carpetas</span></button>`]
            .concat(parts.map((part, i) => `<i class="fa-solid fa-chevron-right"></i><button type="button" data-fold="go" data-to="${escapeHtml(parts.slice(0, i + 1).join('/'))}">${escapeHtml(part)}</button>`)).join('');
        const summary = [folderList.length ? plural(folderList.length, 'carpeta', 'carpetas') : '', counts(total), sizeText(total.bytes)].filter(Boolean).join(' · ');

        container.innerHTML = `
            <div class="fold-root" id="krk-folders">
                <div class="fold-head">
                    ${targetPath ? '<button type="button" class="fold-up" data-fold="up" aria-label="Subir un nivel" title="Subir un nivel"><i class="fa-solid fa-arrow-left"></i></button>' : ''}
                    <div class="fold-where">
                        <nav class="fold-crumbs no-scrollbar" aria-label="Ruta">${crumbs}</nav>
                        <p>${summary}</p>
                    </div>
                    <select id="fold-sort" aria-label="Ordenar carpetas">${SORTS.map(([v, l]) => `<option value="${v}" ${v === sortBy ? 'selected' : ''}>${l}</option>`).join('')}</select>
                    ${targetPath && total.audio + total.video ? `
                        <button type="button" class="fold-btn" data-fold="shuffle" title="Mezclar" aria-label="Mezclar"><i class="fa-solid fa-shuffle"></i></button>
                        <button type="button" class="fold-btn is-main" data-fold="play-here"><i class="fa-solid fa-play"></i><span>Reproducir</span></button>` : ''}
                </div>
                ${folderList.length ? `<div class="fold-grid">${folderList.map(f => folderCard(f, term)).join('')}</div>` : ''}
                ${here.length ? `
                    <h3 class="fold-title">${plural(here.length, 'archivo', 'archivos')}</h3>
                    <div class="${viewMode === 'list' ? 'space-y-1' : `krk-audio-grid grid ${zoomLevels[currentZoomIndex]} gap-4`}">
                        ${here.map(f => (viewMode === 'list' ? createListRow(f) : createCard(f))).join('')}
                    </div>` : ''}
                ${!folderList.length && !here.length ? `<div class="fold-empty"><i class="fa-regular fa-folder-open"></i><p>${term ? 'Nada coincide con tu búsqueda en esta carpeta.' : 'Esta carpeta está vacía.'}</p></div>` : ''}
            </div>`;
        const strip = container.querySelector('.fold-crumbs');
        strip.scrollLeft = strip.scrollWidth;
        if (moved) document.getElementById('main-scroll')?.scrollTo(0, 0);
        observeLazyImages();
    };

    window.goUpLevel = function () {
        if (currentExplorerPath) renderFolderView(currentExplorerPath.split('/').slice(0, -1).join('/'));
    };

    /** Una carpeta con música y video reproduce solo lo que más tiene: las dos cosas usan reproductores distintos. */
    function playFolder(path, shuffle) {
        const inside = libData.files.filter(f => f.path.startsWith(path + '/'));
        const videos = inside.filter(f => f.type === 'video');
        const list = videos.length > inside.length / 2 ? videos : inside.filter(f => f.type !== 'video');
        if (!list.length) return;
        list.sort(byFile);
        if (shuffle) {
            for (let i = list.length - 1; i > 0; i--) {
                const j = Math.floor(Math.random() * (i + 1));
                [list[i], list[j]] = [list[j], list[i]];
            }
        }
        window.krkPlayTracks(list);
    }

    document.addEventListener('click', e => {
        const btn = e.target.closest?.('#krk-folders [data-fold]');
        if (!btn) return;
        const path = btn.closest('.fold-card')?.dataset.path;
        switch (btn.dataset.fold) {
            case 'open': return renderFolderView(path);
            case 'go': return renderFolderView(btn.dataset.to);
            case 'up': return goUpLevel();
            case 'add': return addFolderToPlaylist(path);
            case 'play': return playFolder(path, false);
            case 'play-here': return playFolder(currentExplorerPath, false);
            case 'shuffle': return playFolder(currentExplorerPath, true);
        }
    });
    document.addEventListener('change', e => {
        if (e.target.id !== 'fold-sort') return;
        sortBy = e.target.value;
        try { localStorage.setItem('kraken_folder_sort', sortBy); } catch (_) {}
        renderFolderView(currentExplorerPath);
    });
})();
