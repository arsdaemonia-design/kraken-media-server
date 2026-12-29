/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — playlists-batch.js
 * Gestión CRUD de playlists, importación/compartición y reparación de listas.
 * ============================================================================
 */

/**
 * `crearCarpeta()`
 * Solicita el nombre y crea una nueva carpeta física dentro de la biblioteca.
 */
async function crearCarpeta() {
    const name = prompt("Nombre de la carpeta:");
    if (!name) return;
    if (!ensureAdmin()) return;
    try {
        const res = await fetch('/crear_carpeta', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
            clearPinIfInvalid(data && data.error);
            showToast((data && data.error) || 'No se pudo crear la carpeta', 'error');
            return;
        }
        cargarLib();
    } catch (_) {
        showToast('Error creando la carpeta', 'error');
    }
}
/** Canciones para empezar una playlist, según lo elegido en el diálogo. */
function _playlistSeed(source, value, limit) {
    const songs = (libData?.files || []).filter(f => f.type === 'audio' && !f.is_adult);
    const plays = f => Number(f.play_count || 0);
    let list = [];
    if (source === 'favorites') list = songs.filter(f => Number(f.rating || 0) >= 1);
    else if (source === 'top') list = songs.filter(f => plays(f) > 0);
    else if (source === 'genre' || source === 'artist') list = songs.filter(f => String(f[source] || '').trim() === value);
    if (source !== 'top') {
        // Barajar antes de ordenar: las que nunca han sonado no salen siempre en el mismo orden
        for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
    }
    if (source !== 'genre') list.sort((x, y) => plays(y) - plays(x));
    return list.slice(0, limit).map(f => f.path);
}

/** Valores de `field` con más canciones, para el desplegable. */
function _playlistGroups(field) {
    const count = new Map();
    (libData?.files || []).forEach(f => {
        const v = f.type === 'audio' && !f.is_adult ? String(f[field] || '').trim() : '';
        if (v) count.set(v, (count.get(v) || 0) + 1);
    });
    return [...count].filter(([, n]) => n > 1).sort((x, y) => y[1] - x[1]).slice(0, 200);
}

/**
 * `crearPlaylist(paths)`
 * Diálogo para crear una playlist vacía, con canciones ya elegidas (`paths`) o a partir de la biblioteca.
 */
function crearPlaylist(paths) {
    const picked = Array.isArray(paths) ? paths : [];
    const esc = escapeHtml;
    const options = picked.length
        ? [['picked', picked.length === 1 ? 'La canción elegida' : `Las ${picked.length} elegidas`]]
        : [['empty', 'Elegir canciones'], ['favorites', 'Mis favoritas'], ['top', 'Más escuchadas'], ['genre', 'Un género'], ['artist', 'Un artista']];
    return new Promise(resolve => {
        let created = null;
        const d = window.krkDialog('playlist-create', `
            <form>
                <h3 class="text-lg font-bold text-white mb-4">Nueva playlist</h3>
                <input name="name" maxlength="80" autocomplete="off" aria-label="Nombre" placeholder="Nombre"
                    class="w-full bg-black/50 border border-white/15 rounded-xl px-4 py-3 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500">
                <div class="text-sm font-semibold text-zinc-300 mt-4 mb-2">Empezar con</div>
                <div class="flex flex-wrap gap-2">${options.map(([v, t], i) => `
                    <label class="cursor-pointer"><input type="radio" name="source" value="${v}" ${i ? '' : 'checked'} class="peer sr-only">
                    <span class="block px-4 py-3 rounded-xl text-sm font-semibold bg-white/5 text-zinc-300 border border-white/10 peer-checked:bg-emerald-600 peer-checked:text-white peer-checked:border-emerald-500 peer-focus-visible:ring-2 peer-focus-visible:ring-white">${t}</span></label>`).join('')}
                </div>
                <div data-extra class="hidden flex gap-2 mt-3">
                    <select name="value" aria-label="Elegir" class="hidden min-w-0 flex-1 bg-[#121620] border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white"></select>
                    <select name="limit" aria-label="Cuántas canciones" class="bg-[#121620] border border-white/15 rounded-xl px-3 py-2.5 text-sm text-white">
                        <option value="25">25 canciones</option><option value="50" selected>50 canciones</option><option value="100">100 canciones</option><option value="500">Hasta 500</option></select>
                </div>
                <p data-count class="text-sm text-zinc-400 mt-3 min-h-[1.25rem]"></p>
                <p data-error role="alert" class="hidden text-sm text-red-400"></p>
                <div class="flex justify-end gap-2 mt-4">
                    <button type="button" data-close class="px-4 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-200 text-sm font-bold transition">Cancelar</button>
                    <button type="submit" class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-bold transition">Crear</button>
                </div>
            </form>`, () => resolve(created));
        const form = d.box.querySelector('form'), el = form.elements, err = d.box.querySelector('[data-error]');
        let seed = picked, touched = false;
        const update = refill => {
            const source = el.source.value, grouped = source === 'genre' || source === 'artist';
            d.box.querySelector('[data-extra]').classList.toggle('hidden', source === 'empty' || source === 'picked');
            el.value.classList.toggle('hidden', !grouped);
            if (grouped && refill) el.value.innerHTML = _playlistGroups(source).map(([v, n]) => `<option value="${esc(v)}">${esc(v)} (${n})</option>`).join('');
            if (source !== 'picked') seed = source === 'empty' ? [] : _playlistSeed(source, el.value.value, Number(el.limit.value));
            if (!touched) el.name.value = { favorites: 'Mis favoritas', top: 'Lo que más escucho', genre: el.value.value, artist: el.value.value }[source] || '';
            d.box.querySelector('[data-count]').textContent = source === 'empty' ? '' : (seed.length ? `Añadirá ${seed.length} ${seed.length === 1 ? 'canción' : 'canciones'}` : 'No hay canciones así todavía');
        };
        el.name.addEventListener('input', () => { touched = Boolean(el.name.value); });
        form.querySelectorAll('[name=source]').forEach(r => r.addEventListener('change', () => update(true)));
        el.value.addEventListener('change', () => update());
        el.limit.addEventListener('change', () => update());
        form.addEventListener('submit', async e => {
            e.preventDefault();
            const btn = form.querySelector('[type=submit]');
            btn.disabled = true;
            err.classList.add('hidden');
            try {
                const res = await fetch('/playlist/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: el.name.value, paths: seed, owner: window.MY_EMAIL }) });
                const data = await res.json().catch(() => ({}));
                if (!data.ok) throw new Error(data.error || 'No se pudo crear la playlist');
                created = data.name;
                d.close();
                showToast(data.added ? `"${data.name}" creada con ${data.added} ${data.added === 1 ? 'canción' : 'canciones'}` : `"${data.name}" creada`, 'success');
                window.krkPlaylistCreated(data.name, seed);
                if (!picked.length) {
                    if (typeof closeSidebar === 'function') closeSidebar();
                    abrirPlaylist(data.name);
                    if (!seed.length) window.openSongPicker(data.name);
                }
            } catch (ex) {
                err.textContent = ex.message;
                err.classList.remove('hidden');
                btn.disabled = false;
            }
        });
        update(true);
        el.name.focus();
    });
}

/**
 * `sharePlaylist(name)`
 * Genera y copia al portapapeles un código/enlace compartible de la playlist seleccionada.
 */
async function sharePlaylist(name) {
    try {
        const res = await fetch('/playlist/share', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, owner: window.MY_EMAIL })
        });
        const d = await res.json();
        if (!d.ok) { showToast(d.error || 'Error', 'error'); return; }

        const modal = document.createElement('div');
        modal.id = 'kraken-share-modal';
        modal.className = 'fixed inset-0 bg-black/80 backdrop-blur-sm z-[9999] flex items-center justify-center p-4';
        modal.innerHTML = `
            <div class="bg-[#121212] border border-white/10 rounded-2xl w-full max-w-xs p-5 shadow-2xl text-center">
                <div class="mb-3">
                    <i class="fa-solid fa-link text-2xl text-cyan-400 drop-shadow-[0_0_10px_rgba(34,211,238,0.5)]"></i>
                </div>
                <h3 class="text-lg font-bold text-white mb-1">Compartir Playlist</h3>
                <p class="text-xs text-zinc-400 mb-4">Comparte este código para que otros importen <b class="text-white">${escapeHtml(name)}</b></p>
                <div class="bg-black/50 border border-cyan-500/30 rounded-xl px-4 py-3 mb-4 font-mono text-2xl text-cyan-400 tracking-[0.3em] select-all">${d.code}</div>
                <div class="flex gap-2">
                    <button onclick="navigator.clipboard.writeText('${d.code}'); showToast('Código copiado', 'success')" 
                        class="flex-1 bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-2.5 rounded-xl transition text-sm">
                        <i class="fa-solid fa-copy mr-1"></i> Copiar
                    </button>
                    <button onclick="document.getElementById('kraken-share-modal').remove()" 
                        class="flex-1 bg-white/5 hover:bg-white/10 text-zinc-400 font-bold py-2.5 rounded-xl transition text-sm border border-white/10">
                        Cerrar
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    } catch (e) {
        showToast('Error compartiendo playlist', 'error');
    }
}

/**
 * `importPlaylistModal()`
 * Abre un cuadro de diálogo para importar una playlist compartida.
 */
function importPlaylistModal() {
    const modal = document.createElement('div');
    modal.id = 'kraken-import-modal';
    modal.className = 'fixed inset-0 bg-black/80 backdrop-blur-sm z-[9999] flex items-center justify-center p-4';
    modal.innerHTML = `
        <div class="bg-[#121212] border border-white/10 rounded-2xl w-full max-w-xs p-5 shadow-2xl text-center">
            <div class="mb-3">
                <i class="fa-solid fa-download text-2xl text-cyan-400 drop-shadow-[0_0_10px_rgba(34,211,238,0.5)]"></i>
            </div>
            <h3 class="text-lg font-bold text-white mb-1">Importar Playlist</h3>
            <p class="text-xs text-zinc-400 mb-4">Ingresa el código que te compartieron</p>
            <input type="text" id="import-code-input" placeholder="ABC123" maxlength="6"
                   class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white text-center font-mono text-xl tracking-[0.3em] uppercase focus:outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500 transition mb-4">
            <div class="flex gap-2">
                <button onclick="executeImport()" 
                    class="flex-1 bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-2.5 rounded-xl transition text-sm">
                    <i class="fa-solid fa-download mr-1"></i> Importar
                </button>
                <button onclick="document.getElementById('kraken-import-modal').remove()" 
                    class="flex-1 bg-white/5 hover:bg-white/10 text-zinc-400 font-bold py-2.5 rounded-xl transition text-sm border border-white/10">
                    Cancelar
                </button>
            </div>
            <div class="flex items-center gap-2 my-3.5 text-[10px] text-zinc-500 uppercase tracking-widest">
                <span class="h-px flex-1 bg-white/10"></span>
                <span>o</span>
                <span class="h-px flex-1 bg-white/10"></span>
            </div>
            <button type="button" onclick="document.getElementById('kraken-import-modal').remove(); if(typeof closeSidebar==='function') closeSidebar(); if(typeof openUserSpotifyImporter==='function') openUserSpotifyImporter();"
                class="w-full bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 font-bold py-2.5 px-3 rounded-xl transition text-xs flex items-center justify-center gap-2">
                <i class="fa-brands fa-spotify text-emerald-400 text-sm"></i>
                <span>Importar Playlist desde Spotify</span>
            </button>
        </div>
    `;
    document.body.appendChild(modal);
    setTimeout(() => document.getElementById('import-code-input')?.focus(), 100);
}

/**
 * `executeImport()`
 * Procesa e importa las pistas de una playlist externa dentro de la biblioteca del usuario.
 */
async function executeImport() {
    const code = document.getElementById('import-code-input')?.value?.trim();
    if (!code || code.length < 4) { showToast('Ingresa un código válido', 'warning'); return; }
    try {
        const res = await fetch('/playlist/import', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code, owner: window.MY_EMAIL })
        });
        const d = await res.json();
        if (d.ok) {
            document.getElementById('kraken-import-modal')?.remove();
            showToast(`Playlist "${d.name}" importada (${d.count} canciones)`, 'success');
            cargarLib();
        } else {
            showToast(d.error || 'Error importando', 'error');
        }
    } catch (e) {
        showToast('Error de conexión', 'error');
    }
}

        /**
         * `repairPlaylists(silent = false)`
         * Escanea y repara rutas rotas en las playlists buscando coincidencias por nombre de archivo.
         */
        async function repairPlaylists(silent = false) {
            if (!silent && !confirm("Esto buscará canciones movidas en tus playlists y actualizará sus rutas. ¿Continuar?")) return;

            console.log("🚑 Iniciando reparación de playlists...");
            let fixedCount = 0;
            let lostCount = 0;

            const existingSet = new Set();
            const fileMap = new Map();
            (libData?.files || []).forEach(f => {
                existingSet.add(f.path);
                const fileName = String(f.path || '').split('/').pop();
                if (fileName && !fileMap.has(fileName)) fileMap.set(fileName, f.path);
            });

            const batchUpdates = [];
            for (const [playlistName, paths] of Object.entries(libData?.playlists || {})) {
                const newPaths = [];
                const toAdd = [];
                const toRemove = [];
                let changed = false;

                (paths || []).forEach(oldPath => {
                    if (existingSet.has(oldPath)) {
                        newPaths.push(oldPath);
                    } else {
                        const fileName = String(oldPath || '').split('/').pop();
                        const newLocation = fileMap.get(fileName);
                        if (newLocation) {
                            console.log(`✅ Reparado en [${playlistName}]: ${fileName} -> ${newLocation}`);
                            newPaths.push(newLocation);
                            toRemove.push(oldPath);
                            toAdd.push(newLocation);
                            fixedCount++;
                            changed = true;
                        } else {
                            lostCount++;
                            newPaths.push(oldPath);
                        }
                    }
                });

                if (changed) {
                    libData.playlists[playlistName] = newPaths;
                    batchUpdates.push({ playlistName, toAdd, toRemove });
                }
            }

            if (fixedCount > 0) {
                try {
                    for (const upd of batchUpdates) {
                        if (upd.toAdd.length > 0) {
                            await fetch('/playlist/add_batch', {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({ name: upd.playlistName, paths: upd.toAdd, owner: window.MY_EMAIL })
                            });
                        }
                        for (const oldP of upd.toRemove) {
                            await fetch('/playlist/remove', {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({ name: upd.playlistName, path: oldP, owner: window.MY_EMAIL })
                            });
                        }
                    }
                    if (!silent) {
                        showToast(`Se repararon ${fixedCount} enlaces rotos (${lostCount} no encontrados).`, 'success');
                    }
                    if (typeof renderLib === 'function') renderLib();
                } catch (err) {
                    if (!silent) showToast("Error al guardar las reparaciones: " + err, 'error');
                }
            } else if (!silent) {
                showToast("Tus playlists están sanas. No se encontraron archivos movidos.", 'info');
            }
        }

/**
 * `confirmarBorrarCarpeta(folderPath)`
 * Solicita confirmación para eliminar una carpeta completa del disco.
 */
function confirmarBorrarCarpeta(folderPath) {
    if (!ensureAdmin()) return;
    if (confirm(`⚠️ ¿ESTÁS SEGURO?\n\nVas a eliminar la carpeta "${folderPath}" y TODAS las canciones que contiene.\n\nEsta acción no se puede deshacer.`)) {
        // Llamada al Backend (Asegúrate de tener esta ruta en Python)
        fetch('/api/delete_folder_batch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder: folderPath })
        })
            .then(r => r.json())
            .then(data => {
                if (data.status === 'ok') {
                    showToast('Carpeta eliminada', 'success');
                    // Recargamos la librería para que desaparezca
                    location.reload();
                } else {
                    showToast('Error: ' + (data.error || 'No se pudo eliminar'), 'error');
                }
            });
    }
}

/**
 * `addFolderToPlaylist(folderPath)`
 * Agrega todas las canciones de una carpeta a una lista de reproducción.
 */
function addFolderToPlaylist(folderPath) {
    console.log("Intentando añadir carpeta:", folderPath);

    const normFolder = String(folderPath || '').replace(/\\/g, '/').replace(/\/+$/, '');
    const filesInFolder = (libData?.files || []).filter(f => {
        const p = String(f.path || '').replace(/\\/g, '/');
        return p.startsWith(normFolder + '/');
    });

    if (filesInFolder.length === 0) {
        showToast("Carpeta vacía o sin archivos", "error");
        return;
    }

    window.tempPlaylistPaths = filesInFolder.map(f => f.path);
    openPlaylistModal(null, 'add');
}
