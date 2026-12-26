/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — library-render.js
 * Carga, búsqueda, filtrado y renderizado principal de la biblioteca multimedia (tarjetas, filas, episodios, discografía de artistas y lazy loading).
 * ============================================================================
 */

/**
 * `getAudioVault(f)`
 * Clasificador unificado de bóvedas de audio ('music' | 'nerd' | 'audiobook').
 */
function getAudioVault(f) {
    if (!f || f.type !== 'audio') return 'music';
    const raw = (f.path || f.full_folder || '').replace(/\\/g, '/').replace(/^\/+/, '').toLowerCase();
    if (raw.startsWith('audiolibros/') || raw.endsWith('.m4b')) return 'audiobook';
    if (raw.startsWith('osts/')) return 'nerd';
    const genreLow = String(f.genre || '').trim().toLowerCase();
    if (genreLow === 'video game music' || genreLow === 'anime ost') return 'nerd';
    return 'music';
}

function getNerdSubtype(f) {
    const raw = (f.full_folder || f.path || '').replace(/\\/g, '/').toLowerCase();
    if (raw.includes('video game') || String(f.genre || '').toLowerCase().includes('video game')) return 'games';
    if (raw.includes('anime') || String(f.genre || '').toLowerCase().includes('anime')) return 'anime';
    return 'cinema';
}

/**
 * `isNerdTrack(f)`
 * Determina si una pista de audio pertenece a la bóveda OST Nerd (Videojuegos, Anime o Cine/Series).
 */
function isNerdTrack(f) {
    return getAudioVault(f) === 'nerd';
}

/**
 * `getCurrentLibraryTitle()`
 * Devuelve el título descriptivo de la sección de biblioteca activa.
 */
function getCurrentLibraryTitle() {
    if (currentLibrary === 'video') return 'Mis Series y Videos';
    if (currentLibrary === 'books') return 'Libros & Narrador IA';
    if (currentLibrary === 'audio') {
        if (currentAudioSection === 'nerd') return 'OSTs • Videojuegos y Anime';
        if (currentAudioSection === 'podcasts') return 'Podcasts';
        if (currentAudioSection === 'audiobooks') return 'Audiolibros';
        if (audioExploreActive) return 'Explorar y Géneros';
    }
    return 'Mi Música';
}

/**
 * `updateAudioSectionNav()`
 * Sincroniza las píldoras superiores estilo Spotify, la barra inferior móvil y el estado del menú lateral.
 */
function updateAudioSectionNav() {
    const navLibrary = document.getElementById('nav-library');
    const navExplore = document.getElementById('nav-audio-explore');
    const navFavs = document.getElementById('nav-audio-favorites');
    const isFolders = currentView === 'folders';
    const isAudioMode = currentLibrary === 'audio' || currentLibrary === 'favorites:audio';

    if (navLibrary) navLibrary.classList.toggle('active', !isFolders && currentLibrary === 'audio' && !audioExploreActive);
    if (navExplore) navExplore.classList.toggle('active', !isFolders && currentLibrary === 'audio' && Boolean(audioExploreActive));
    if (navFavs) navFavs.classList.toggle('active', !isFolders && currentLibrary === 'favorites:audio');

    const pillWrapMob = document.getElementById('audio-vault-pills-mobile');
    const pillWrapDsk = document.getElementById('audio-vault-pills-desktop');
    const subWrapMob = document.getElementById('audio-nerd-subpills-mobile');
    const subWrapDsk = document.getElementById('audio-nerd-subpills-desktop');
    const showPills = (currentLibrary === 'audio' || currentLibrary === 'favorites:audio') && currentView === 'library';

    const pillsSpec = [
        { id: 'general', label: 'Todo', icon: 'fa-compass' },
        { id: 'music', label: 'Música', icon: 'fa-music' },
        { id: 'nerd', label: 'OST Nerd', icon: 'fa-gamepad' },
        { id: 'podcasts', label: 'Podcasts', icon: 'fa-podcast' },
        { id: 'audiobooks', label: 'Audiolibros', icon: 'fa-headphones' },
    ];
    const pillHtml = pillsSpec.map(p => {
        const active = isAudioMode && (currentLibrary === 'audio') && ((currentAudioSection || 'general') === p.id);
        return `<button type="button" onclick="selectAudioVaultPill('${p.id}')" class="audio-vault-pill ${active ? 'active' : ''}"><i class="fa-solid ${p.icon}"></i><span>${p.label}</span></button>`;
    }).join('');

    [pillWrapMob, pillWrapDsk].forEach(el => {
        if (!el) return;
        el.classList.toggle('hidden', !showPills);
        if (showPills) {
            el.innerHTML = `<div class="flex items-center gap-1.5 w-max min-w-full">${pillHtml}</div>`;
        }
    });

    const showNerdSub = showPills && currentLibrary === 'audio' && currentAudioSection === 'nerd';
    const subSpec = [
        { id: 'all', label: 'Todo OST', icon: 'fa-layer-group' },
        { id: 'games', label: 'Videojuegos', icon: 'fa-gamepad' },
        { id: 'anime', label: 'Anime', icon: 'fa-torii-gate' },
        { id: 'cinema', label: 'Cine & Series', icon: 'fa-film' },
    ];
    const subHtml = subSpec.map(s => {
        const on = (currentNerdSubfilter || 'all') === s.id;
        return `<button type="button" onclick="selectNerdSubfilter('${s.id}')" class="audio-nerd-subpill ${on ? 'active' : ''}"><i class="fa-solid ${s.icon}"></i><span>${s.label}</span></button>`;
    }).join('');

    [subWrapMob, subWrapDsk].forEach(el => {
        if (!el) return;
        el.classList.toggle('hidden', !showNerdSub);
        if (showNerdSub) {
            el.innerHTML = `<div class="flex items-center gap-1.5 w-max">${subHtml}</div>`;
        }
    });

    if (typeof updateSidebarAndBottomNav === 'function') {
        updateSidebarAndBottomNav(currentLibrary);
    }
}

window.selectAudioVaultPill = function (section) {
    if (currentLibrary !== 'audio' || currentAudioSection !== (section || 'general')) window.krkResetSearchInputs();
    currentLibrary = 'audio';
    currentView = 'library';
    currentAudioSection = section || 'general';
    window.mobileSearchForcedOpen = false;
    if (currentAudioSection !== 'nerd') currentNerdSubfilter = 'all';
    if (currentAudioSection === 'podcasts' || currentAudioSection === 'audiobooks') {
        audioExploreActive = false;
    }
    filters = { ...defaults };
    currentPath = '';
    const titleDesktop = document.getElementById('lib-title-desktop');
    const titleMobile = document.getElementById('lib-title-mobile');
    const t = getCurrentLibraryTitle();
    if (titleDesktop) titleDesktop.innerText = t;
    if (titleMobile) titleMobile.innerText = t;
    ver('library');
};

window.selectNerdSubfilter = function (sub) {
    currentNerdSubfilter = sub || 'all';
    updateAudioSectionNav();
    renderLib();
};

/**
 * `enterMainLibrary()`
 * Cambia a la sección general de música y recarga la vista.
 */
function enterMainLibrary() {
    currentLibrary = 'audio';
    currentAudioSection = 'general';
    audioExploreActive = false;
    window.mobileSearchForcedOpen = false;
    goHome();
}

/**
 * `enterNerdLibrary()`
 * Cambia a la sección de bandas sonoras (Anime / Videojuegos / Cine) y recarga la vista.
 */
function enterNerdLibrary() {
    currentLibrary = 'audio';
    currentAudioSection = 'nerd';
    audioExploreActive = false;
    goHome();
}

/**
 * `buildSectionSmartMixes(audioPool)`
 * Genera mixes automáticos específicos para la sección de audio activa.
 */
function buildSectionSmartMixes(audioPool) {
    const nowSec = Date.now() / 1000;
    const mixes = [];
    // Estables durante el día: antes cambiaban cada vez que se redibujaba la pantalla.
    const daily = (pool, salt) => (window.KrakenDynamicMusic && window.KrakenDynamicMusic.pickDailyMix)
        ? window.KrakenDynamicMusic.pickDailyMix(pool, `smart:${currentAudioSection}:${salt}`)
        : shuffleArray(pool).slice(0, 50);
    const byPlays = (a, b) => ((b.play_count || 0) - (a.play_count || 0)) || ((b.last_played || 0) - (a.last_played || 0));

    if (currentAudioSection === 'nerd') {
        const topOst = audioPool.filter(f => (f.play_count || 0) > 0)
            .sort(byPlays)
            .slice(0, 50);
        if (topOst.length > 0) {
            mixes.push({ id: 'smart_top50', name: 'Top OST Más Escuchadas', icon: 'fa-fire', files: topOst.map(x => x.path), cover: topOst[0].path });
        }
        const bossPool = audioPool.filter(f => (f.bpm || 0) >= 120 || (f.energy || 0) >= 55);
        if (bossPool.length > 0) {
            const sel = daily(bossPool, 'boss');
            mixes.push({ id: 'smart_energy', name: 'Boss Fight & Acción', icon: 'fa-bolt', files: sel.map(x => x.path), cover: sel[0].path });
        }
        const chillOst = audioPool.filter(f => ((f.bpm || 0) > 0 && (f.bpm || 0) <= 108) || (f.energy || 0) <= 50);
        if (chillOst.length > 0) {
            const sel = daily(chillOst, 'chill');
            mixes.push({ id: 'smart_chill', name: 'Exploración & Chill', icon: 'fa-moon', files: sel.map(x => x.path), cover: sel[0].path });
        }
        const gamesPool = audioPool.filter(f => getNerdSubtype(f) === 'games');
        if (gamesPool.length > 0) {
            const sel = daily(gamesPool, 'games');
            mixes.push({ id: 'smart_discover', name: 'Videojuegos Clásicos', icon: 'fa-gamepad', files: sel.map(x => x.path), cover: sel[0].path });
        }
        const animePool = audioPool.filter(f => getNerdSubtype(f) === 'anime');
        if (animePool.length > 0) {
            const sel = daily(animePool, 'anime');
            mixes.push({ id: 'smart_gems', name: 'Anime Soundtracks', icon: 'fa-wand-magic-sparkles', files: sel.map(x => x.path), cover: sel[0].path });
        }
        const rndOst = shuffleArray(audioPool).slice(0, 50);
        if (rndOst.length > 0) {
            mixes.push({ id: 'smart_shuffle', name: 'Radio OST Nerd', icon: 'fa-broadcast-tower', files: rndOst.map(x => x.path), cover: rndOst[0].path });
        }
        return mixes;
    }

    const topPlayed = audioPool.filter(f => (f.play_count || 0) > 0)
        .sort(byPlays);

    // 1. Para Ti Hoy (Recomendaciones según artistas/géneros más escuchados)
    if (topPlayed.length > 0) {
        const favArtists = new Set(
            topPlayed.slice(0, 25)
                .map(f => (f.artist || '').trim().toLowerCase())
                .filter(a => a && a !== 'desconocido' && a !== 'unknown')
        );
        const favGenres = new Set(
            topPlayed.slice(0, 25)
                .map(f => (f.genre || '').trim().toLowerCase())
                .filter(g => g && g !== 'otros' && g !== 'unknown' && g !== 'desconocido')
        );
        const discoverCandidates = audioPool.filter(f =>
            (f.play_count || 0) <= 2 && (
                favArtists.has((f.artist || '').trim().toLowerCase()) ||
                favGenres.has((f.genre || '').trim().toLowerCase())
            )
        );
        if (discoverCandidates.length >= 8) {
            const fresh35 = daily(discoverCandidates, 'discover').slice(0, 35);
            const known = daily(topPlayed.slice(0, 30).filter(t => !fresh35.includes(t)), 'known').slice(0, 15);
            const discoverMix = daily([...fresh35, ...known], 'para-ti');
            mixes.push({
                id: 'smart_discover',
                name: 'Para Ti Hoy',
                icon: 'fa-wand-magic-sparkles',
                files: discoverMix.map(x => x.path),
                cover: discoverMix[0].path
            });
        }
    }

    // 2. Top 50 Más Escuchadas
    const top = topPlayed.slice(0, 50);
    if (top.length > 0) {
        mixes.push({ id: 'smart_top50', name: 'Top 50 Más Escuchadas', icon: 'fa-fire', files: top.map(x => x.path), cover: top[0].path });
    }

    // 3. Alta Energía & Ritmo (Librosa BPM/Energy + respaldo por géneros)
    const highEnergyGenres = ['rock', 'metal', 'electronic', 'electrónica', 'dance', 'edm', 'hip-hop', 'rap', 'pop', 'punk', 'industrial', 'synthwave'];
    const upbeat = audioPool.filter(f => {
        const bpm = f.bpm || 0;
        const energy = f.energy || 0;
        const g = (f.genre || '').toLowerCase();
        return (bpm >= 118 && energy >= 40) || (energy >= 60) || (bpm === 0 && highEnergyGenres.some(k => g.includes(k)));
    });
    if (upbeat.length >= 8) {
        const analyzed = upbeat.filter(f => (f.bpm || 0) > 0);
        const sel = daily(analyzed.length >= 50 ? analyzed : upbeat, 'upbeat');
        mixes.push({ id: 'smart_energy', name: 'Alta Energía & Ritmo', icon: 'fa-bolt', files: sel.map(x => x.path), cover: sel[0].path });
    }

    // 4. Chill & Noche (Librosa BPM suave + respaldo acústico/ambient/ost)
    const chillGenres = ['ambient', 'chill', 'acoustic', 'jazz', 'classical', 'clásica', 'lo-fi', 'lofi', 'soundtrack', 'ost', 'soul', 'r&b', 'indie', 'folk'];
    const chill = audioPool.filter(f => {
        const bpm = f.bpm || 0;
        const energy = f.energy || 0;
        const g = (f.genre || '').toLowerCase();
        return (bpm > 0 && bpm <= 108 && energy > 0 && energy <= 55) || (bpm === 0 && chillGenres.some(k => g.includes(k)));
    });
    if (chill.length >= 8) {
        const analyzed = chill.filter(f => (f.bpm || 0) > 0);
        const sel = daily(analyzed.length >= 50 ? analyzed : chill, 'chill');
        mixes.push({ id: 'smart_chill', name: 'Chill & Noche', icon: 'fa-moon', files: sel.map(x => x.path), cover: sel[0].path });
    }

    // 5. Joyas Olvidadas (canciones con play_count >= 2 o favoritas rating >= 1 no escuchadas en 21 días)
    const threeWeeksAgo = nowSec - (21 * 86400);
    let gems = audioPool.filter(f => ((f.rating || 0) >= 1 || (f.play_count || 0) >= 2) && (f.last_played || 0) < threeWeeksAgo);
    if (gems.length === 0) {
        const twoWeeksAgo = nowSec - (14 * 86400);
        gems = audioPool.filter(f => (f.play_count || 0) >= 1 && (f.last_played || 0) < twoWeeksAgo);
    }
    if (gems.length > 0) {
        const shuffled = daily(gems, 'gems');
        mixes.push({ id: 'smart_gems', name: 'Joyas Olvidadas', icon: 'fa-gem', files: shuffled.map(x => x.path), cover: shuffled[0].path });
    }

    // 6. Radar de Novedades (últimos 14 días o las 50 más recientes)
    const twoWeeksAgo = nowSec - (14 * 86400);
    let fresh = audioPool.filter(f => (f.date || 0) > twoWeeksAgo)
        .sort((a, b) => (b.date || 0) - (a.date || 0))
        .slice(0, 50);
    if (fresh.length === 0 && audioPool.length > 0) {
        fresh = [...audioPool].sort((a, b) => (b.date || 0) - (a.date || 0)).slice(0, 50);
    }
    if (fresh.length > 0) mixes.push({ id: 'smart_new', name: 'Radar de Novedades', icon: 'fa-rss', files: fresh.map(x => x.path), cover: fresh[0].path });

    // 7. Radio Kraken
    const rnd = shuffleArray(audioPool).slice(0, 50);
    if (rnd.length > 0) mixes.push({ id: 'smart_shuffle', name: 'Radio Kraken', icon: 'fa-broadcast-tower', files: rnd.map(x => x.path), cover: rnd[0].path });

    return mixes;
}

/**
 * `initLazyLoader()`
 * Configura el `IntersectionObserver` para carga diferida (lazy loading) de carátulas e imágenes.
 */
function initLazyLoader() {
    if ('IntersectionObserver' in window && !imageObserver) {
        imageObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const img = entry.target;
                    imageObserver.unobserve(img); // ✅ Dejar de observar cuando entra al margen
                    const markLoaded = () => img.classList.add('loaded');
                    if (img.dataset.src && !img.getAttribute('src')) {
                        img.addEventListener('load', markLoaded, { once: true });
                        img.addEventListener('error', markLoaded, { once: true });
                        img.src = img.dataset.src;
                    }
                    if (img.complete && img.naturalWidth > 0) {
                        markLoaded();
                    }
                }
            });
        }, {
            rootMargin: '600px 250px' // ✅ Precargar vertical y horizontal antes de entrar en pantalla
        });
    }
}

/**
 * `observeLazyImages(scope)`
 * Registra todas las imágenes `.lazy-img` recién renderizadas en el `IntersectionObserver`.
 */
function observeLazyImages(scope) {
    if (!imageObserver) return;

    const root = scope && typeof scope.querySelectorAll === 'function' ? scope : document;
    root.querySelectorAll('.lazy-img').forEach(img => {
        // ✅ Solo observar si NO tiene src y NO está ya siendo observada
        // `img.src` puede devolver la URL actual aunque el atributo no exista.
        // Comprobar el atributo evita bloquear la carga lazy de caratulas.
        if (img.dataset.src && !img.getAttribute('src') && !img.classList.contains('loaded')) {
            imageObserver.observe(img);
        }
    });
}

/**
 * `setupAudioElement(el)`
 * Vincula los eventos de tiempo, fin de pista y metadatos a los elementos `<audio>` del DOM.
 */
function setupAudioElement(el) {
    el.addEventListener('ended', (e) => { if (e.target === audioElement) onTrackEnded() });
    el.addEventListener('timeupdate', (e) => { if (e.target === audioElement) updateProgress() });
    el.addEventListener('play', (e) => {
        if (e.target !== audioElement) return;
        const icons = ['#btn-play i', '#btn-play-desktop i', '#fp-play i'];
        icons.forEach(selector => {
            const icon = document.querySelector(selector);
            if (icon) icon.className = 'fa-solid fa-pause';
        });
        initVisualizer();
    });
    el.addEventListener('pause', (e) => {
        if (e.target !== audioElement) return;
        const icons = ['#btn-play i', '#btn-play-desktop i', '#fp-play i'];
        icons.forEach(selector => {
            const icon = document.querySelector(selector);
            if (icon) icon.className = 'fa-solid fa-play ml-0.5';
        });
    });
    el.addEventListener('loadedmetadata', (e) => {
        if (e.target !== audioElement) return;
        const bars = ['prog-bar', 'prog-bar-desktop', 'fp-prog'];
        bars.forEach(id => {
            const b = document.getElementById(id);
            if (b) b.max = el.duration;
        });
    });
    el.addEventListener('error', (e) => {
        if (e.target !== audioElement || !el.getAttribute('src') || !el.currentSrc && !el.src) return;
        const seq = window._playTrackSeq || 0;
        if (seq && window._lastAudioErrorSeq === seq) return;
        const cur = window._currentAudioTrackObj || ((typeof currentTrackIndex === 'number' && Array.isArray(playerQueue)) ? playerQueue[currentTrackIndex] : null);
        const retry = () => { if (typeof playTrack === 'function' && cur) playTrack(cur, true); };
        if (typeof window._handleAudioPlaybackFailure === 'function') {
            window._handleAudioPlaybackFailure(seq, cur, retry, el.error);
        } else {
            window._lastAudioErrorSeq = seq;
            setTimeout(() => { if (seq === (window._playTrackSeq || 0) && typeof playNext === 'function') playNext(); }, 400);
        }
    });
}

/**
 * `filterNetflixRows(category)`
 * Filtra la visibilidad de las filas de categorías en la vista de video.
 */
function filterNetflixRows(category) {
                const rows = document.querySelectorAll('.netflix-category-row');
                rows.forEach(row => {
                    if (category === 'ALL' || row.dataset.category === category) {
                        row.classList.remove('hidden');
                    } else {
                        row.classList.add('hidden');
                    }
                });
            }

            /**
             * `setFilter(k, v)`
             * Aplica un filtro (carpeta, artista, álbum, género, playlist, favoritos) y vuelve a renderizar la biblioteca.
             */
            function setFilter(k, v) {
                discografiaMode = false;
                filters[k] = (filters[k] === v) ? 'default' : v;

                if (['sort'].includes(k)) {
                    // Limpiar botones en DESKTOP
                    ['chip-recent', 'chip-top', 'chip-new'].forEach(id => {
                        const el = document.getElementById(id);
                        if (el) el.classList.remove('active', 'bg-emerald-600', 'text-white');
                    });
                    // Limpiar botones en MÓVIL
                    ['chip-recent-mobile', 'chip-top-mobile', 'chip-new-mobile'].forEach(id => {
                        const el = document.getElementById(id);
                        if (el) el.classList.remove('active', 'bg-emerald-600', 'text-white');
                    });
                }

                const hero = document.getElementById('artist-hero');
                if (k === 'artist' && v !== 'all' && v !== 'default') {
                    hero.classList.remove('hidden');
                    document.getElementById('hero-name').innerText = v;
                    const count = libData.files.filter(f => f.artist === v).length;
                    document.getElementById('hero-stats').innerText = `${count} Canciones`;
                } else {
                    hero.classList.add('hidden');
                }

                renderLimit = renderStep;
                renderLib();
                if (typeof closeSidebar === 'function') closeSidebar();
            }

            /**
             * `renderActiveFilters()`
             * Muestra las etiquetas (chips) de filtros activos con opción para quitarlos individualmente.
             */
            function renderActiveFilters() {
                const bar = document.getElementById('active-filters-bar');
                bar.innerHTML = "";
                let hasFilters = false;
                const mapping = { 'artist': 'Artista', 'album': 'Álbum', 'folder': 'Carpeta', 'playlist': 'Playlist', 'genre': 'Género', 'rating': 'Rating' };
                for (const [key, val] of Object.entries(filters)) {
                    if (val !== 'all' && val !== 'default' && mapping[key]) {
                        hasFilters = true;
                        bar.innerHTML += `<div class="bg-emerald-900/40 text-emerald-400 border border-emerald-500/30 px-3 py-1 rounded-full text-[10px] font-bold flex items-center gap-2"><span>${mapping[key]}: ${escapeHtml(val)}</span><button onclick="setFilter('${key}', 'default')" class="hover:text-white"><i class="fa-solid fa-xmark"></i></button></div>`;
                    }
                }
                if (hasFilters) {
                    bar.classList.remove('hidden');
                    bar.innerHTML += `<button onclick="goHome()" class="text-[10px] text-emerald-500 hover:text-white underline ml-2">Limpiar todo</button>`;
                } else {
                    bar.classList.add('hidden');
                }
            }

            /**
             * `indexLibrarySearchFields(data)`
             * Prepara lo imprescindible para mostrar la biblioteca y deja el índice de búsqueda
             * (`_searchTitle`, `searchKey`, etc.) para ratos libres: hacerlo antes de dibujar
             * congelaba el teléfono varios segundos. `finishLibraryIndex()` lo termina si alguien busca antes.
             */
            window.indexLibrarySearchFields = function (data) {
                window.videoSearchEntityCache = new Map();
                const byPath = new Map();
                window.libByPathMap = byPath;
                if (!data || !Array.isArray(data.files)) return;
                data.files.forEach(f => {
                    f._normalizedPath = (f.path || '').replace(/\\/g, '/');
                    if (f.path) byPath.set(f.path, f);
                    if (f._normalizedPath) byPath.set(f._normalizedPath, f);
                });

                const job = { files: data.files, next: 0 };
                window._krkIndexJob = job;
                const step = () => {
                    if (window._krkIndexJob !== job) return;
                    const until = performance.now() + 8;
                    while (job.next < job.files.length && performance.now() < until) {
                        const end = Math.min(job.next + 40, job.files.length);
                        while (job.next < end) _indexSearchFields(job.files[job.next++]);
                    }
                    if (job.next >= job.files.length) window._krkIndexJob = null;
                    else setTimeout(step, 12);
                };
                setTimeout(step, 400);
            };

            /** Termina de golpe el índice pendiente. Se llama al buscar. */
            window.finishLibraryIndex = function () {
                const job = window._krkIndexJob;
                if (!job) return;
                window._krkIndexJob = null;
                while (job.next < job.files.length) _indexSearchFields(job.files[job.next++]);
            };

            function _indexSearchFields(f) {
                const normalizedPath = f._normalizedPath;
                const title = f.title || '';
                const artist = f.artist || '';
                const album = f.album || '';
                const genre = f.genre || '';
                const folder = f.folder || '';
                const fullFolder = f.full_folder || '';
                const sig = `${f.id || 0}|${normalizedPath}|${title}|${artist}|${album}|${genre}|${f.tmdb_title || ''}|${f.tmdb_year || ''}|${f.tmdb_director || ''}|${f.tmdb_cast || ''}`;
                if (f._indexedSig === sig && typeof f.searchKey === 'string') {
                    return;
                }
                f._indexedSig = sig;

                const pathParts = normalizedPath.split('/').filter(Boolean);
                const videoCategory = f.type === 'video' ? (pathParts[1] || '') : '';
                const videoShow = f.type === 'video' ? (pathParts[2] || '') : '';
                const videoSeason = f.type === 'video' ? (pathParts[3] || '') : '';
                const videoTokens = f.type === 'video'
                    ? `${videoCategory} ${videoShow} ${videoSeason} ${normalizedPath} ${f.tmdb_title || ''} ${f.tmdb_title_original || ''} ${f.tmdb_title_en || ''} ${f.tmdb_alt_titles || ''} ${f.tmdb_director || ''} ${f.tmdb_cast || ''} ${f.tmdb_studio || ''} ${f.tmdb_collection_name || ''} ${f.tmdb_keywords || ''} ${f.tmdb_year || ''} ${f.video_resolution || ''}`
                    : '';
                const rawFullText = `${title} ${artist} ${album} ${genre} ${folder} ${fullFolder} ${videoTokens}`;
                f._searchTitle = normalizeText(title);
                f._searchArtist = normalizeText(artist);
                f._searchAlbum = normalizeText(album);
                f._searchGenre = normalizeText(genre);
                f.searchKey = normalizeText(rawFullText);

                const pTitle = toPhoneticKey(title);
                const pArtist = toPhoneticKey(artist);
                const pAlbum = toPhoneticKey(album);
                const pGenre = toPhoneticKey(genre);
                const pKey = toPhoneticKey(rawFullText);
                f._phoneticTitle = pTitle;
                f._phoneticArtist = pArtist;
                f._phoneticAlbum = pAlbum;
                f._phoneticGenre = pGenre;
                f._phoneticKey = pKey;
                f._compactTitle = pTitle.replace(/\s+/g, '');
                f._compactArtist = pArtist.replace(/\s+/g, '');
                f._compactAlbum = pAlbum.replace(/\s+/g, '');
                f._compactKey = pKey.replace(/\s+/g, '');
                f._phoneticSourceLen = f.searchKey.length;
            }

            /**
             * `cargarLib()`
             * Descarga el catálogo completo desde `/biblioteca`, inicializa mixes y refresca toda la interfaz.
             */
            let _krkLibSlowTimer = null;
            function _renderLibraryLoadingState(isSlow = false) {
                const libEl = document.getElementById('lib-container');
                if (!libEl) return;
                if (window.libData && libEl.children.length > 0 && !document.getElementById('krk-lib-loading-state')) return;
                libEl.innerHTML = `
                    <div id="krk-lib-loading-state" class="col-span-full w-full min-h-[55vh] flex flex-col items-center justify-center text-center px-6 py-12 gap-4">
                        <div class="relative w-64 h-36 rounded-2xl overflow-hidden"><div class="krk-sea !h-full" data-tentacles="3"></div></div>
                        <div class="space-y-1.5 max-w-sm">
                            <h3 class="text-base sm:text-lg font-bold text-white">${isSlow ? 'Está tardando más de lo normal' : 'Cargando tu biblioteca...'}</h3>
                            <p class="text-xs sm:text-sm text-zinc-400">${isSlow ? 'Tu conexión móvil o el servidor está tardando en responder. Puedes reintentar o recargar la página.' : 'Sincronizando música, películas, series y carátulas...'}</p>
                        </div>
                        ${isSlow ? `
                        <div class="flex flex-wrap items-center justify-center gap-2.5 mt-2">
                            <button onclick="cargarLib(true)" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition shadow-lg">
                                <i class="fa-solid fa-rotate-right mr-1.5"></i>Reintentar
                            </button>
                            <button onclick="location.reload()" class="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-zinc-200 text-xs font-bold transition">
                                <i class="fa-solid fa-arrows-rotate mr-1.5"></i>Recargar página
                            </button>
                        </div>` : ''}
                    </div>
                `;
                window.krkTentacles?.(libEl);
            }

            async function cargarLib(forceFresh = false) {
                if (window._cargarLibPromise && !forceFresh) {
                    return window._cargarLibPromise;
                }
                const run = (async () => {
                if (_krkLibSlowTimer) { clearTimeout(_krkLibSlowTimer); _krkLibSlowTimer = null; }
                const hasExistingData = Boolean(window.libData);
                try {
                    if (!hasExistingData && typeof window.showAppLoader === 'function') {
                        window.showAppLoader("Invocando tu librería 🎵");
                    } else {
                        setLoaderText("Invocando tu librería 🎵");
                    }

                    // Si ya hay datos en memoria, mostrarlos de inmediato solo si el contenedor aún está vacío
                    const libEl = document.getElementById('lib-container');
                    if (window.libData) {
                        libData = window.libData;
                        if (!libEl || !libEl.children.length) {
                            renderSidebarLists();
                            renderLib();
                        }
                    } else if (libEl && (!libEl.children.length || document.getElementById('krk-lib-loading-state'))) {
                        _renderLibraryLoadingState(false);
                        _krkLibSlowTimer = setTimeout(() => {
                            const slowBox = document.getElementById('loader-slow-actions');
                            if (slowBox) slowBox.classList.remove('hidden');
                            if (!window.libData || document.getElementById('krk-lib-loading-state')) {
                                _renderLibraryLoadingState(true);
                            }
                        }, 14000);
                    }

                    // Traer la biblioteca usando caché RAM del servidor por defecto (fresh=1 solo si se fuerza refresco)
                    const ownerParam = encodeURIComponent(window.MY_EMAIL || 'public');
                    const kidParam = window.quickKidMode ? '&kid=1' : '';
                    const freshParam = forceFresh ? 'fresh=1&' : '';
                    const res = await fetch('/biblioteca?' + freshParam + 'owner=' + ownerParam + kidParam + '&_t=' + Date.now(), { cache: 'no-store' });
                    if (!res.ok) throw new Error('HTTP ' + res.status);
                    setLoaderText("Leyendo archivos...");
                    const data = await res.json();
                    if (_krkLibSlowTimer) { clearTimeout(_krkLibSlowTimer); _krkLibSlowTimer = null; }

                    // Guardar en memoria global e indexar búsqueda
                    window.libData = data;
                    libData = data;
                    if (typeof window.updateQuickKidModeUI === 'function') window.updateQuickKidModeUI();
                    window.indexLibrarySearchFields(libData);

                    setLoaderText("Despertando carátulas 👻");
                    renderSidebarLists();

                    setLoaderText("Afinando playlists...");
                    renderLib();

                    setLoaderText("¡Biblioteca lista! ✨");
                    if (typeof window.hideAppLoader === 'function') {
                        window.hideAppLoader();
                    }

                } catch (e) {
                    if (_krkLibSlowTimer) { clearTimeout(_krkLibSlowTimer); _krkLibSlowTimer = null; }
                    console.error("Error cargando biblioteca:", e);
                    setLoaderText("Algo salió mal 😵");
                    if (typeof window.hideAppLoader === 'function') {
                        window.hideAppLoader();
                    }
                    const libEl = document.getElementById('lib-container');
                    if (libEl && !window.libData) {
                        libEl.innerHTML = `
                            <div id="krk-lib-loading-state" class="col-span-full w-full min-h-[55vh] flex flex-col items-center justify-center text-center px-6 py-12 gap-4">
                                <div class="w-12 h-12 rounded-full bg-red-500/15 border border-red-500/30 flex items-center justify-center text-red-400">
                                    <i class="fa-solid fa-triangle-exclamation text-xl"></i>
                                </div>
                                <div class="space-y-1.5 max-w-sm">
                                    <h3 class="text-base sm:text-lg font-bold text-white">No se pudo cargar la biblioteca</h3>
                                    <p class="text-xs sm:text-sm text-zinc-400">Verifica tu conexión o intenta reiniciar la página.</p>
                                </div>
                                <div class="flex flex-wrap items-center justify-center gap-2.5 mt-2">
                                    <button onclick="cargarLib(true)" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition shadow-lg">
                                        <i class="fa-solid fa-rotate-right mr-1.5"></i>Reintentar
                                    </button>
                                    <button onclick="location.reload()" class="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-zinc-200 text-xs font-bold transition">
                                        <i class="fa-solid fa-arrows-rotate mr-1.5"></i>Recargar página
                                    </button>
                                </div>
                            </div>
                        `;
                    }
                } finally {
                    if (window._cargarLibPromise === run) {
                        window._cargarLibPromise = null;
                    }
                }
                })();
                window._cargarLibPromise = run;
                return run;
            }

            /**
             * `setSearchScope(scope)`
             * Cambia el ámbito de búsqueda en audio ('all', 'tracks', 'albums', 'artists', 'playlists').
             */
            function setSearchScope(scope) {
                searchScope = scope;

                // Update Desktop and Mobile Tabs
                const scopes = ['all', 'tracks', 'albums', 'artists', 'playlists'];
                scopes.forEach(s => {
                    const tabDsktp = document.getElementById('tab-search-dsktp-' + s);
                    if (tabDsktp) {
                        tabDsktp.classList.toggle('border-emerald-500', s === scope);
                        tabDsktp.classList.toggle('text-emerald-400', s === scope);

                        tabDsktp.classList.toggle('border-transparent', s !== scope);
                        tabDsktp.classList.toggle('text-zinc-400', s !== scope);
                    }

                    const tabMob = document.getElementById('tab-search-mob-' + s);
                    if (tabMob) {
                        tabMob.classList.toggle('border-emerald-500', s === scope);
                        tabMob.classList.toggle('text-emerald-400', s === scope);

                        tabMob.classList.toggle('border-transparent', s !== scope);
                        tabMob.classList.toggle('text-zinc-400', s !== scope);
                    }
                });

                renderLib();
            }



            /**
             * `renderSidebarLists()`
             * Puebla las listas laterales de carpetas, artistas, géneros y playlists.
             */
            function renderSidebarLists() {
                const pList = document.getElementById('list-playlists-container');
                if (pList) {
                    pList.innerHTML = '';
                    const favAudioCount = (libData && Array.isArray(libData.files))
                        ? libData.files.filter(f => f.type === 'audio' && Number(f.rating) === 1).length
                        : 0;
                    const isFavActive = currentLibrary === 'favorites:audio';
                    const favActiveClasses = 'bg-emerald-500/15 border-emerald-500/50 text-emerald-400 shadow-[0_0_12px_rgba(16,185,129,0.2)] font-bold';
                    const favInactiveClasses = 'bg-white/[0.03] border-white/5 text-zinc-300 hover:bg-white/[0.08] hover:text-white hover:border-white/10';

                    pList.innerHTML += `
                        <div onclick="abrirFavoritosAudio()" class="group flex items-center justify-between px-3 py-2.5 mb-2 rounded-xl cursor-pointer transition-all duration-200 border ${isFavActive ? favActiveClasses : favInactiveClasses}">
                            <div class="flex-1 flex items-center gap-3 min-w-0">
                                <div class="w-5 h-5 rounded-full flex items-center justify-center ${isFavActive ? 'bg-emerald-500 text-black' : 'bg-emerald-500/20 text-emerald-400'} transition">
                                    <i class="fa-solid fa-heart text-[10px]"></i>
                                </div>
                                <span class="truncate text-xs tracking-wide">Mis Favoritos</span>
                            </div>
                            <span class="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-black/40 text-emerald-400 font-bold">${favAudioCount}</span>
                        </div>
                    `;

                    const playlists = Object.keys(libData.playlists).sort();

                    playlists.forEach(p => {
                        const count = libData.playlists[p].length;
                        const isActive = filters.playlist === p || currentLibrary === `playlist:${p}`;

                        // Estilos Carbono
                        const activeClasses = 'bg-emerald-500/10 border-emerald-500/50 text-emerald-400 shadow-[0_0_10px_rgba(16,185,129,0.1)]';
                        const inactiveClasses = 'bg-white/[0.02] border-white/5 text-emerald-400 hover:bg-white/[0.1] hover:text-white hover:border-white/10';

                        pList.innerHTML += `
            <div class="group flex items-center justify-between px-3 py-2.5 mb-1 rounded-lg cursor-pointer transition-all duration-200 border ${isActive ? activeClasses : inactiveClasses}">
                
                <div onclick="abrirPlaylist('${escapeStr(p)}')" class="flex-1 flex items-center gap-3 min-w-0">
                    <div class="w-4 h-4 rounded-full flex items-center justify-center ${isActive ? 'bg-emerald-500 text-black' : 'bg-white/5 text-emerald-500 group-hover:bg-emerald-500/20 group-hover:text-emerald-400'} transition">
                        <i class="fa-solid fa-music text-[9px]"></i>
                    </div>
                    <span class="truncate text-[11px] font-medium tracking-wide">${escapeHtml(p)}</span>
                </div>
                
                <div class="flex items-center gap-2">
                    <span class="text-[9px] font-mono opacity-30 group-hover:hidden transition">${count}</span>
                    
                    <div class="hidden group-hover:flex items-center gap-1">
                        <button 
                            onclick="event.stopPropagation(); sharePlaylist(this.dataset.name)" 
                            data-name="${escapeHtml(p)}"
                            class="w-5 h-5 flex items-center justify-center rounded hover:bg-cyan-500/20 text-emerald-500 hover:text-cyan-400 transition" 
                            title="Compartir">
                            <i class="fa-solid fa-link text-[9px]"></i>
                        </button>
                        <button 
                            onclick="event.stopPropagation(); renamePlaylist(this.dataset.name)" 
                            data-name="${escapeHtml(p)}"
                            class="w-5 h-5 flex items-center justify-center rounded hover:bg-blue-500/20 text-emerald-500 hover:text-blue-400 transition" 
                            title="Renombrar">
                            <i class="fa-solid fa-pen text-[9px]"></i>
                        </button>
                        <button 
                            onclick="event.stopPropagation(); deletePlaylist(this.dataset.name)" 
                            data-name="${escapeHtml(p)}"
                            class="w-5 h-5 flex items-center justify-center rounded hover:bg-red-500/20 text-emerald-500 hover:text-red-400 transition" 
                            title="Eliminar">
                            <i class="fa-solid fa-trash text-[9px]"></i>
                        </button>
                    </div>
                </div>
            </div>`;
                    });
                }
            }

            window.abrirFavoritosAudio = function () {
                document.querySelectorAll('[id^="view-"]').forEach(el => el.classList.add('hidden'));
                const viewLib = document.getElementById('view-library');
                if (viewLib) viewLib.classList.remove('hidden');
                const sf = document.getElementById('sidebar-filters');
                if (sf) sf.classList.remove('hidden');
                currentLibrary = 'favorites:audio';
                currentPath = '';
                currentFolderView = '';
                if (searchScope !== 'tracks' && searchScope !== 'all') {
                    searchScope = 'all';
                }
                const titleDesktop = document.getElementById('lib-title-desktop');
                const titleMobile = document.getElementById('lib-title-mobile');
                if (titleDesktop) titleDesktop.innerText = '❤️ Mis Favoritos';
                if (titleMobile) titleMobile.innerText = '❤️ Mis Favoritos';
                document.querySelectorAll('.sidebar-link').forEach(el => el.classList.remove('active'));
                renderSidebarLists();
                renderLib();
                if (typeof closeSidebar === 'function') closeSidebar();
                if (typeof window.updatePlaylistDownloadButtons === 'function') {
                    window.updatePlaylistDownloadButtons();
                }
                showToast('❤️ Mostrando tus canciones favoritas', 'info');
            };

            /**
             * `toggleArtist(el, artistName)`
             * Expande o contrae la lista de álbumes de un artista en el árbol lateral.
             */
            function toggleArtist(el, artistName) {
                if (artistName) setFilter('artist', artistName);
                const group = el.querySelector('.artist-group');
                const icon = el.querySelector('i');
                if (group.classList.contains('hidden')) {
                    group.classList.remove('hidden');
                    icon.style.transform = 'rotate(180deg)';
                } else {
                    group.classList.add('hidden');
                    icon.style.transform = 'rotate(0deg)';
                }
            }

            // --- NUEVAS FUNCIONES DE NAVEGACIÓN ---
            /**
             * `navigateTo(folderName)`
             * Navega hacia una subcarpeta específica dentro de la biblioteca.
             */
            function navigateTo(folderName) {
                currentPath += folderName + "/";
                renderLimit = renderStep;
                renderLib();
                if (typeof closeSidebar === 'function') closeSidebar();
            }

            /**
             * `navigateUp()`
             * Sube al directorio padre en la navegación de biblioteca.
             */
            function navigateUp() {
                if (!currentPath) return;
                const parts = currentPath.split('/').filter(p => p);
                parts.pop();
                currentPath = parts.length > 0 ? parts.join('/') + "/" : "";

                // Video UX: al subir desde detalle (Video/Categoría/Show) volvemos al home Netflix
                // preservando la categoría activa ('Todo', '❤️ Favoritos', etc.) cuando ya estaba definida.
                if (currentLibrary === 'video' && parts.length <= 2) {
                    if (!videoUIState.activeCategory && parts.length === 2 && parts[0] === 'Video') {
                        videoUIState.activeCategory = parts[1];
                    }
                    currentPath = "";
                    // La portada de video no pinta el encabezado: sin esto queda el nombre de la última serie
                    ['lib-title-desktop', 'lib-title-mobile'].forEach(id => {
                        const el = document.getElementById(id);
                        if (el) el.innerText = getCurrentLibraryTitle();
                    });
                }
                renderLimit = renderStep;
                renderLib();
                if (typeof closeSidebar === 'function') closeSidebar();
            }

            /**
             * `navigateRoot()`
             * Vuelve a la raíz del directorio de la biblioteca actual.
             */
            function navigateRoot() {
                currentPath = "";
                renderLimit = renderStep;
                renderLib();
                if (typeof closeSidebar === 'function') closeSidebar();
            }
            // --------------------------------------

            /**
             * `enterFolderView(folderName)`
             * Activa la vista de exploración por carpetas.
             */
            function enterFolderView(folderName) {
                currentFolderView = folderName;

                const btnBack = document.getElementById('btn-back-folder');
                if (btnBack) btnBack.classList.remove('hidden');

                const titleDesktop = document.getElementById('lib-title-desktop');
                const titleMobile = document.getElementById('lib-title-mobile');

                if (titleDesktop) titleDesktop.innerText = folderName;
                if (titleMobile) titleMobile.innerText = folderName;

                renderLib();
            }
            /**
             * `exitFolderView()`
             * Sale de la vista de carpetas y regresa al listado general.
             */
            function exitFolderView() {
                currentFolderView = null;

                const btnBack = document.getElementById('btn-back-folder');
                if (btnBack) btnBack.classList.add('hidden');

                const titleDesktop = document.getElementById('lib-title-desktop');
                const titleMobile = document.getElementById('lib-title-mobile');

                if (titleDesktop) titleDesktop.innerText = "Mis Series y Videos";
                if (titleMobile) titleMobile.innerText = "Mis Series y Videos";

                renderLib();
            }
            /**
             * `normalizeText(input)`
             * Normaliza texto eliminando acentos/diacríticos y convirtiendo a minúsculas para búsquedas.
             */
            function normalizeText(input) {
                return (input || '')
                    .toString()
                    .normalize('NFD')
                    .replace(/[\u0300-\u036f]/g, '')
                    .toLowerCase()
                    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
                    .replace(/\s+/g, ' ')
                    .trim();
            }

            window.SEARCH_STOPWORDS = new Set(['el', 'la', 'los', 'las', 'the', 'de', 'del', 'y', 'and', 'a', 'en', 'of']);

            window.toPhoneticKey = function (input) {
                const raw = (input || '').toString().replace(/['’`´]/g, '');
                const norm = normalizeText(raw);
                if (!norm) return '';
                const tokens = norm.split(' ');
                const out = [];
                for (let i = 0; i < tokens.length; i++) {
                    let t = tokens[i];
                    if (!t) continue;
                    t = t.replace(/ch/g, '\u0001');
                    t = t.replace(/ph/g, 'f')
                        .replace(/sh/g, 's')
                        .replace(/th/g, 't')
                        .replace(/gh/g, 'g')
                        .replace(/wh/g, 'w')
                        .replace(/ck/g, 'k');
                    t = t.replace(/h/g, '');
                    t = t.replace(/qu(?=[ei])/g, 'k').replace(/q/g, 'k');
                    t = t.replace(/gu(?=[ei])/g, 'g').replace(/g(?=[ei])/g, 'j');
                    t = t.replace(/c(?=[ei])/g, 's').replace(/c/g, 'k');
                    t = t.replace(/z/g, 's').replace(/x/g, 'ks').replace(/v/g, 'b');
                    t = t.replace(/nb/g, 'mb').replace(/np/g, 'mp');
                    t = t.replace(/(?:ee|ie|ey|y)$/g, 'i').replace(/y/g, 'i');
                    t = t.replace(/([a-z0-9])\1+/g, '$1');
                    t = t.replace(/\u0001/g, 'ch');
                    if (t) out.push(t);
                }
                return out.join(' ');
            };

            window.boundedDamerauDistance = function (a, b, maxDist = 2) {
                if (a === b) return 0;
                const la = a.length;
                const lb = b.length;
                if (Math.abs(la - lb) > maxDist) return maxDist + 1;
                if (la === 0) return lb <= maxDist ? lb : maxDist + 1;
                if (lb === 0) return la <= maxDist ? la : maxDist + 1;

                let prevPrev = null;
                let prev = new Array(lb + 1);
                for (let j = 0; j <= lb; j++) prev[j] = j;

                for (let i = 1; i <= la; i++) {
                    const curr = new Array(lb + 1);
                    curr[0] = i;
                    let rowMin = i;
                    const ca = a.charCodeAt(i - 1);
                    for (let j = 1; j <= lb; j++) {
                        const cb = b.charCodeAt(j - 1);
                        const cost = ca === cb ? 0 : 1;
                        let val = Math.min(
                            prev[j] + 1,
                            curr[j - 1] + 1,
                            prev[j - 1] + cost
                        );
                        if (prevPrev && i > 1 && j > 1 && ca === b.charCodeAt(j - 2) && a.charCodeAt(i - 2) === cb) {
                            const transp = prevPrev[j - 2] + 1;
                            if (transp < val) val = transp;
                        }
                        curr[j] = val;
                        if (val < rowMin) rowMin = val;
                    }
                    if (rowMin > maxDist) return maxDist + 1;
                    prevPrev = prev;
                    prev = curr;
                }
                return prev[lb] <= maxDist ? prev[lb] : maxDist + 1;
            };

            window._prepareSmartQuery = function (rawTerm) {
                const raw = (rawTerm || '').toString().trim();
                const term = normalizeText(raw);
                const tokens = term ? term.split(' ').filter(Boolean) : [];
                const phoneticTerm = window.toPhoneticKey(raw);
                const phoneticTokens = phoneticTerm ? phoneticTerm.split(' ').filter(Boolean) : [];
                const filteredCore = phoneticTokens.filter(t => !window.SEARCH_STOPWORDS.has(t));
                const corePhoneticTokens = filteredCore.length > 0 ? filteredCore : phoneticTokens;
                return {
                    raw,
                    term,
                    tokens,
                    phoneticTerm,
                    phoneticTokens,
                    corePhoneticTokens,
                    compactPhonetic: phoneticTerm.replace(/\s+/g, ''),
                    distCache: new Map(),
                };
            };

            window._tokenMatchesFieldFuzzy = function (qTok, fieldTokens, distCache) {
                const qLen = qTok.length;
                if (!qLen) return { matched: false, quality: 0 };

                let best = 0;
                for (let i = 0; i < fieldTokens.length; i++) {
                    const tok = fieldTokens[i];
                    if (tok === qTok) return { matched: true, quality: 1.0 };
                    if (tok.startsWith(qTok)) {
                        if (0.88 > best) best = 0.88;
                    } else if (qLen >= 4 && tok.includes(qTok)) {
                        if (0.72 > best) best = 0.72;
                    }
                }
                if (best >= 0.72 || qLen < 4) {
                    return { matched: best > 0, quality: best };
                }

                const maxDist = qLen >= 7 ? 2 : 1;
                let tokCache = distCache.get(qTok);
                if (!tokCache) {
                    tokCache = new Map();
                    distCache.set(qTok, tokCache);
                }

                for (let i = 0; i < fieldTokens.length; i++) {
                    const tok = fieldTokens[i];
                    const tLen = tok.length;
                    let cand = null;
                    let isSlice = false;
                    if (Math.abs(tLen - qLen) <= maxDist) {
                        cand = tok;
                    } else if (qLen >= 5 && tLen > qLen) {
                        cand = tok.slice(0, Math.min(tLen, qLen + 1));
                        isSlice = true;
                    }
                    if (!cand) continue;

                    let d = tokCache.get(cand);
                    if (d === undefined) {
                        d = window.boundedDamerauDistance(qTok, cand, maxDist);
                        tokCache.set(cand, d);
                    }
                    if (d <= maxDist) {
                        const qual = isSlice ? 0.48 : (d === 1 ? 0.58 : 0.42);
                        if (qual > best) best = qual;
                    }
                }

                return { matched: best > 0, quality: best };
            };

            window.matchesSmartText = function (haystack, rawQueryOrCtx) {
                const q = (typeof rawQueryOrCtx === 'object' && rawQueryOrCtx && 'term' in rawQueryOrCtx)
                    ? rawQueryOrCtx
                    : window._prepareSmartQuery(rawQueryOrCtx);
                if (!q.term) return true;

                const normHay = normalizeText(haystack);
                if (q.tokens.length > 0 && q.tokens.every(t => normHay.includes(t))) return true;

                const phonHay = window.toPhoneticKey(haystack);
                if (q.phoneticTokens.length > 0 && q.phoneticTokens.every(pt => phonHay.includes(pt))) return true;

                if (q.compactPhonetic.length >= 4 && phonHay.replace(/\s+/g, '').includes(q.compactPhonetic)) {
                    return true;
                }
                if (q.corePhoneticTokens.length > 0 && q.corePhoneticTokens.length < q.phoneticTokens.length) {
                    if (q.corePhoneticTokens.every(pt => phonHay.includes(pt))) return true;
                }

                if (q.corePhoneticTokens.some(t => t.length >= 4)) {
                    const fToks = phonHay ? phonHay.split(' ').filter(Boolean) : [];
                    if (fToks.length > 0) {
                        const tokList = q.corePhoneticTokens;
                        let allOk = true;
                        for (let i = 0; i < tokList.length; i++) {
                            if (!window._tokenMatchesFieldFuzzy(tokList[i], fToks, q.distCache).matched) {
                                allOk = false;
                                break;
                            }
                        }
                        if (allOk) return true;
                    }
                }
                return false;
            };

            window.normalizeMediaImageUrl = function (raw, tmdbSize = 'w500') {
                const s = String(raw || '').trim();
                if (!s) return '';
                if (s.startsWith('http://') || s.startsWith('https://') || s.startsWith('/caratula/') || s.startsWith('data:') || s.startsWith('blob:')) {
                    return s;
                }
                if (s.startsWith('/')) {
                    return `https://image.tmdb.org/t/p/${tmdbSize}${s}`;
                }
                return `/caratula/${encodeURIComponent(s)}`;
            };

            window.getEpisodeThumbUrl = function (f) {
                const src = (f && f.sample) ? f.sample : (f || {});
                const rawPath = String(src.path || f?.path || '').replace(/\\/g, '/').replace(/^\/+/, '');
                if (!rawPath) return getCoverUrl(f);
                return `/caratula/${rawPath.split('/').map(p => encodeURIComponent(p)).join('/')}?frame=1`;
            };

            function _syncSearchClearButtons(val) {
                const hasText = Boolean(String(val || '').length > 0);
                ['btn-clear-search-mobile', 'btn-clear-search-desktop'].forEach(id => {
                    const btn = document.getElementById(id);
                    if (!btn) return;
                    btn.classList.toggle('hidden', !hasText);
                    btn.classList.toggle('flex', hasText);
                });
            }

            window.krkSyncSearchClearButtons = _syncSearchClearButtons;

            window.clearLibrarySearch = function () {
                const mobileInput = document.getElementById('lib-search-mobile');
                const desktopInput = document.getElementById('lib-search-desktop');
                if (mobileInput) mobileInput.value = '';
                if (desktopInput) desktopInput.value = '';
                _syncSearchClearButtons('');
                if (typeof resetRenderLimit === 'function') resetRenderLimit();
                else renderLimit = renderStep;
                renderLib();
            };

            window.handleLibrarySearchInput = function (el) {
                const val = el ? el.value : '';
                const mobileInput = document.getElementById('lib-search-mobile');
                const desktopInput = document.getElementById('lib-search-desktop');
                if (mobileInput && mobileInput !== el) mobileInput.value = val;
                if (desktopInput && desktopInput !== el) desktopInput.value = val;
                _syncSearchClearButtons(val);
                if (typeof resetRenderLimit === 'function') resetRenderLimit();
                else renderLimit = renderStep;
                renderLib();
            };

            function _ensureTrackPhoneticFields(f) {
                const curLen = f.searchKey ? f.searchKey.length : -1;
                if (typeof f._phoneticKey === 'string' && f._phoneticSourceLen === curLen) {
                    return;
                }
                const title = f.title || '';
                const artist = f.artist || '';
                const album = f.album || '';
                const genre = f.genre || '';
                const rawPath = (f.path || '').replace(/\\/g, '/');
                const pathParts = rawPath.split('/').filter(Boolean);
                const videoCategory = f.type === 'video' ? (pathParts[1] || '') : '';
                const videoShow = f.type === 'video' ? (pathParts[2] || '') : '';
                const videoSeason = f.type === 'video' ? (pathParts[3] || '') : '';
                const videoExtra = f.type === 'video' ? `${f.tmdb_title || ''} ${f.tmdb_title_original || ''} ${f.tmdb_title_en || ''} ${f.tmdb_alt_titles || ''} ${f.tmdb_director || ''} ${f.tmdb_cast || ''} ${f.tmdb_studio || ''} ${f.tmdb_collection_name || ''} ${f.tmdb_keywords || ''} ${f.tmdb_year || ''} ${f.video_resolution || ''}` : '';

                f._searchTitle = f._searchTitle || normalizeText(title);
                f._searchArtist = f._searchArtist || normalizeText(artist);
                f._searchAlbum = f._searchAlbum || normalizeText(album);
                f._searchGenre = f._searchGenre || normalizeText(genre);
                if (!f.searchKey) {
                    f.searchKey = normalizeText(`${title} ${artist} ${album} ${genre} ${f.folder || ''} ${f.full_folder || ''} ${rawPath} ${videoCategory} ${videoShow} ${videoSeason} ${videoExtra}`);
                    f._phoneticKey = window.toPhoneticKey(`${title} ${artist} ${album} ${genre} ${f.folder || ''} ${f.full_folder || ''} ${rawPath} ${videoCategory} ${videoShow} ${videoSeason} ${videoExtra}`);
                } else {
                    f._phoneticKey = window.toPhoneticKey(f.searchKey);
                }
                f._phoneticTitle = window.toPhoneticKey(title);
                f._phoneticArtist = window.toPhoneticKey(artist);
                f._phoneticAlbum = window.toPhoneticKey(album);
                f._phoneticGenre = window.toPhoneticKey(genre);
                f._compactTitle = f._phoneticTitle.replace(/\s+/g, '');
                f._compactArtist = f._phoneticArtist.replace(/\s+/g, '');
                f._compactAlbum = f._phoneticAlbum.replace(/\s+/g, '');
                f._compactKey = f._phoneticKey.replace(/\s+/g, '');
                f._phoneticSourceLen = f.searchKey.length;
            }

            /**
             * `shuffleArray(arr)`
             * Mezcla aleatoriamente los elementos de un arreglo (algoritmo Fisher-Yates).
             */
            function shuffleArray(arr) {
                const copy = arr.slice();
                for (let i = copy.length - 1; i > 0; i--) {
                    const j = Math.floor(Math.random() * (i + 1));
                    [copy[i], copy[j]] = [copy[j], copy[i]];
                }
                return copy;
            }

            /**
             * `getFilteredTracks()`
             * Filtra y ordena los archivos de `libData` según la sección, filtros activos y texto de búsqueda.
             */
            function getFilteredTracks() {
                // Inputs de búsqueda
                const mobileInput = document.getElementById('lib-search-mobile');
                const desktopInput = document.getElementById('lib-search-desktop');
                const rawTerm = (mobileInput && mobileInput.value) || (desktopInput && desktopInput.value) || '';
                const q = window._prepareSmartQuery(rawTerm);
                const term = q.term;
                const tokens = q.tokens;

                let source = libData.files;

                // 1. FILTRO DE TIPO (Audio/Video/Favoritos)
                if (currentLibrary === 'favorites:audio') {
                    source = source.filter(f => f.type === 'audio' && Number(f.rating) === 1);
                } else if (filters.playlist === 'all' && !currentLibrary.startsWith('playlist:')) {
                    source = source.filter(f => f.type === currentLibrary);
                }

                if (currentLibrary === 'audio' && filters.playlist === 'all') {
                    source = source.filter(f => {
                        const vault = getAudioVault(f);
                        if (vault === 'audiobook') return false;
                        if (currentAudioSection === 'nerd') {
                            if (vault !== 'nerd') return false;
                            if (currentNerdSubfilter && currentNerdSubfilter !== 'all') {
                                return getNerdSubtype(f) === currentNerdSubfilter;
                            }
                            return true;
                        }
                        if (currentAudioSection === 'music') {
                            return vault === 'music';
                        }
                        if (currentAudioSection === 'podcasts' || currentAudioSection === 'audiobooks') {
                            return false;
                        }
                        // 'general' (Todo): música + OSTs juntos
                        return true;
                    });
                }

                // 2. FILTRO DE MODO EXPLORADOR (Aquí recortamos la lista primero)
                // Usamos una variable para saber si el recorte ya se hizo
                let isExplorerFiltering = false;

                if (currentView === 'folders' && currentExplorerPath !== '') {
                    // Aseguramos que busque la ruta exacta con '/' al final
                    source = source.filter(f => f.path.startsWith(currentExplorerPath + '/'));
                    isExplorerFiltering = true; // Marcamos que ya filtramos por carpeta
                }
                // 2b. FILTRO POR currentPath EN MODO VIDEO (Netflix/Season view)
                // Cuando currentPath tiene una ruta (ej: Video/Series/Gantz/Temporada 1/)
                // pero no estamos en modo folders, igualmente filtramos
                else if (typeof currentPath !== 'undefined' && currentPath !== '' && currentPath !== null) {
                    const normCurrent = currentPath.replace(/\\/g, '/');
                    source = source.filter(f => (f.path || '').replace(/\\/g, '/').startsWith(normCurrent));
                    isExplorerFiltering = true;
                }

                // 3. FILTRO DE PLAYLIST
                else if (filters.playlist !== 'all') {
                    const rawPaths = libData.playlists[filters.playlist] || [];

                    // 1. Limpiamos la lista de invitados (quitamos %20 y barras invertidas)
                    // 🛡️ Protegemos con try-catch para rutas malformadas
                    const cleanPath = p => {
                        try {
                            return decodeURIComponent(p).replace(/\\/g, '/');
                        } catch (e) {
                            // Si falla decodeURIComponent, la ruta ya está decodificada
                            return p.replace(/\\/g, '/');
                        }
                    };
                    const order = new Map();
                    rawPaths.forEach((p, i) => { const k = cleanPath(p); if (!order.has(k)) order.set(k, i); });

                    // 2. Quedan las suyas, en el orden en que se agregaron a la playlist
                    source = source
                        .map(f => [order.get(cleanPath(f.path)), f])
                        .filter(([pos]) => pos !== undefined)
                        .sort((a, b) => a[0] - b[0])
                        .map(([, f]) => f);
                }

                // 4. FILTROS NO TEXTUALES (Carpeta / Artista / Álbum / Género / Rating)
                const baseCandidates = source.filter(f => {
                    let matchFolder = true;
                    if (!isExplorerFiltering) {
                        matchFolder = (filters.folder === 'all' || f.full_folder === filters.folder);
                    }
                    const matchArtist = (filters.artist === 'all' || f.artist === filters.artist);
                    const matchAlbum = (filters.album === 'all' || f.album === filters.album);
                    const matchGenre = (filters.genre === 'all' || f.genre === filters.genre);

                    let matchRating = true;
                    if (filters.rating !== 'all') {
                        matchRating = Boolean(f.rating && f.rating >= parseInt(filters.rating, 10));
                    }
                    return matchFolder && matchArtist && matchAlbum && matchRating && matchGenre;
                });

                let filtered;
                if (!term) {
                    window._lastSearchMeta = null;
                    for (let i = 0; i < baseCandidates.length; i++) baseCandidates[i]._searchScore = 0;
                    filtered = baseCandidates;
                } else {
                    window.finishLibraryIndex();
                    filtered = [];
                    const matchedSet = new Set();
                    let exactHitCount = 0;
                    const scope = (typeof searchScope !== 'undefined' && searchScope) ? searchScope : 'all';

                    const _getScopeFields = (f) => {
                        _ensureTrackPhoneticFields(f);
                        if (scope === 'tracks') {
                            return { exact: f._searchTitle, phonetic: f._phoneticTitle, compact: f._compactTitle };
                        }
                        if (scope === 'albums') {
                            return { exact: f._searchAlbum, phonetic: f._phoneticAlbum, compact: f._compactAlbum };
                        }
                        if (scope === 'artists') {
                            return { exact: f._searchArtist, phonetic: f._phoneticArtist, compact: f._compactArtist };
                        }
                        if (scope === 'playlists') {
                            const rawPl = (f.playlists || []).join(' ');
                            const ep = normalizeText(rawPl);
                            const pp = window.toPhoneticKey(rawPl);
                            return { exact: ep, phonetic: pp, compact: pp.replace(/\s+/g, '') };
                        }
                        return { exact: f.searchKey, phonetic: f._phoneticKey, compact: f._compactKey };
                    };

                    // PASADA 1: Exacta + Fonética bilingüe + Compacta (sin espacios) + Stopwords opcionales
                    for (let i = 0; i < baseCandidates.length; i++) {
                        const f = baseCandidates[i];
                        const sf = _getScopeFields(f);

                        const exactMatch = tokens.length > 0 && tokens.every(t => sf.exact.includes(t));
                        const phoneticMatch = q.phoneticTokens.length > 0 && q.phoneticTokens.every(pt => sf.phonetic.includes(pt));
                        const compactMatch = q.compactPhonetic.length >= 4 && sf.compact.includes(q.compactPhonetic);
                        const coreMatch = (
                            q.corePhoneticTokens.length > 0 &&
                            q.corePhoneticTokens.length < q.phoneticTokens.length &&
                            q.corePhoneticTokens.every(pt => sf.phonetic.includes(pt))
                        );

                        if (!exactMatch && !phoneticMatch && !compactMatch && !coreMatch) {
                            continue;
                        }

                        if (exactMatch) exactHitCount++;

                        let score = 0;
                        const allowTitle = scope === 'all' || scope === 'tracks';
                        const allowArtist = scope === 'all' || scope === 'artists';
                        const allowAlbum = scope === 'all' || scope === 'albums';

                        if (allowTitle && f._searchTitle === term) score += 220;
                        else if (allowArtist && f._searchArtist === term) score += 220;
                        else if ((allowTitle && f._searchTitle.startsWith(term)) || (allowArtist && f._searchArtist.startsWith(term))) {
                            score += 145;
                        }

                        if (allowTitle && f._searchTitle.includes(term)) score += 105;
                        if (allowArtist && f._searchArtist.includes(term)) score += 100;
                        if (allowAlbum && f._searchAlbum.includes(term)) score += 55;
                        if (scope === 'all' && f._searchGenre.includes(term)) score += 30;
                        if (exactMatch) {
                            score += 40;
                            if ((allowTitle && tokens.every(t => f._searchTitle.includes(t))) || (allowArtist && tokens.every(t => f._searchArtist.includes(t)))) {
                                score += 30;
                            }
                        }

                        const pTerm = q.phoneticTerm;
                        if (pTerm) {
                            if ((allowTitle && f._phoneticTitle === pTerm) || (allowArtist && f._phoneticArtist === pTerm)) {
                                score += 115;
                            } else if ((allowTitle && f._phoneticTitle.startsWith(pTerm)) || (allowArtist && f._phoneticArtist.startsWith(pTerm))) {
                                score += 85;
                            }
                            if (allowTitle && f._phoneticTitle.includes(pTerm)) score += 68;
                            if (allowArtist && f._phoneticArtist.includes(pTerm)) score += 64;
                            if (allowAlbum && f._phoneticAlbum.includes(pTerm)) score += 34;
                        }
                        if (phoneticMatch) score += 26;

                        if (compactMatch) {
                            if ((allowTitle && f._compactTitle.includes(q.compactPhonetic)) || (allowArtist && f._compactArtist.includes(q.compactPhonetic))) {
                                score += 52;
                            } else {
                                score += 22;
                            }
                        } else if (coreMatch && score === 0) {
                            score += 18;
                        }

                        score += Math.min(8, (Number(f.play_count) || 0) * 0.4) + ((Number(f.rating) || 0) >= 1 ? 3 : 0);
                        f._searchScore = score;
                        filtered.push(f);
                        matchedSet.add(f);
                    }

                    // PASADA 2: Fallback tolerante a errores de dedo (Damerau-Levenshtein) cuando Pasada 1 trae pocos resultados
                    const hasLongCore = q.corePhoneticTokens.some(t => t.length >= 4);
                    if (filtered.length < 15 && hasLongCore) {
                        const tokenPlans = [{ toks: q.phoneticTokens, mult: 1.0 }];
                        if (q.corePhoneticTokens.length < q.phoneticTokens.length) {
                            tokenPlans.push({ toks: q.corePhoneticTokens, mult: 0.78 });
                        }
                        const allowSingleCompact = q.phoneticTokens.length === 1 && q.compactPhonetic.length >= 6;

                        for (let i = 0; i < baseCandidates.length; i++) {
                            const f = baseCandidates[i];
                            if (matchedSet.has(f)) continue;
                            const sf = _getScopeFields(f);
                            const fieldTokens = sf.phonetic ? sf.phonetic.split(' ').filter(Boolean) : [];
                            if (allowSingleCompact) {
                                if (scope === 'all' || scope === 'tracks') fieldTokens.push(f._compactTitle);
                                if (scope === 'all' || scope === 'artists') fieldTokens.push(f._compactArtist);
                            }
                            if (!fieldTokens.length) continue;

                            let bestFuzzy = 0;
                            for (let p = 0; p < tokenPlans.length; p++) {
                                const plan = tokenPlans[p];
                                if (!plan.toks.length) continue;
                                let sumQual = 0;
                                let ok = true;
                                for (let k = 0; k < plan.toks.length; k++) {
                                    const resTok = window._tokenMatchesFieldFuzzy(plan.toks[k], fieldTokens, q.distCache);
                                    if (!resTok.matched) {
                                        ok = false;
                                        break;
                                    }
                                    sumQual += resTok.quality;
                                }
                                if (ok) {
                                    const candScore = (14 + (sumQual / plan.toks.length) * 30) * plan.mult;
                                    if (candScore > bestFuzzy) bestFuzzy = candScore;
                                }
                            }

                            if (bestFuzzy > 0) {
                                const popBonus = Math.min(5, (Number(f.play_count) || 0) * 0.2) + ((Number(f.rating) || 0) >= 1 ? 2 : 0);
                                f._searchScore = bestFuzzy + popBonus;
                                filtered.push(f);
                            }
                        }
                    }

                    window._lastSearchMeta = {
                        rawTerm: q.raw,
                        exactCount: exactHitCount,
                        totalCount: filtered.length,
                        usedHeuristic: exactHitCount === 0 && filtered.length > 0
                    };
                }

                if (term && (filters.sort === 'default' || !filters.sort)) {
                    filtered.sort((a, b) => (b._searchScore || 0) - (a._searchScore || 0));
                }

                // -------------------------
                switch (filters.sort) {
                    case 'az': filtered.sort((a, b) => (a.title || '').localeCompare(b.title || '', undefined, { sensitivity: 'base' })); break;
                    case 'za': filtered.sort((a, b) => (b.title || '').localeCompare(a.title || '', undefined, { sensitivity: 'base' })); break;
                    case 'artist': filtered.sort((a, b) => (a.artist || '').localeCompare(b.artist || '', undefined, { sensitivity: 'base' })); break;
                    case 'recent':
                        filtered = filtered.filter(f => f.last_played > 0);
                        filtered.sort((a, b) => b.last_played - a.last_played);
                        break;
                    case 'top':
                        filtered = filtered.filter(f => f.play_count > 0);
                        filtered.sort((a, b) => b.play_count - a.play_count);
                        break;
                    case 'new':
                        const dayAgo = Date.now() / 1000 - 86400;
                        filtered = filtered.filter(f => f.date > dayAgo).sort((a, b) => b.date - a.date);
                        break;
                }

                return filtered;
            }

            /**
             * `crearRadioArtista(artist)`
             * Genera una cola de reproducción continua basada en un artista y pistas similares.
             */
            async function crearRadioArtista(artist) {
                if (!artist) return;

                showToast(`📻 Generando Radio de ${artist}...`, 'emerald');

                try {
                    const res = await fetch(`/radio/artist/${encodeURIComponent(artist)}`);
                    let payload = null;
                    if (res.ok) payload = await res.json();
                    const rawPaths = Array.isArray(payload) ? payload : (Array.isArray(payload?.tracks) ? payload.tracks.map(t => t.path || t) : []);

                    // Convertir las rutas en objetos de archivo del libData
                    let fileObjects = rawPaths
                        .map(p => libData.files.find(f => f.path === p))
                        .filter(f => f);

                    // Fallback local si Last.fm no devolvió artistas similares: usar canciones del artista + similares del motor local
                    if (fileObjects.length === 0 && libData && Array.isArray(libData.files)) {
                        const normA = (typeof normalizeText === 'function') ? normalizeText(artist) : String(artist).trim().toLowerCase();
                        const ownTracks = libData.files
                            .filter(f => f && f.type === 'audio' && (f.artist === artist || ((typeof normalizeText === 'function') && normalizeText(f.artist) === normA)))
                            .sort(() => Math.random() - 0.5);
                        if (ownTracks.length > 0) {
                            fileObjects = [...ownTracks];
                            try {
                                const safeFirst = ownTracks[0].path.split('/').map(p => encodeURIComponent(p)).join('/');
                                const simRes = await fetch(`/similar/${safeFirst}`);
                                if (simRes.ok) {
                                    const simData = await simRes.json();
                                    const simTracks = Array.isArray(simData?.tracks) ? simData.tracks : (Array.isArray(simData) ? simData : []);
                                    const seen = new Set(fileObjects.map(x => x.path));
                                    simTracks.forEach(st => {
                                        const match = libData.files.find(f => f.path === (st.path || st));
                                        if (match && !seen.has(match.path)) {
                                            seen.add(match.path);
                                            fileObjects.push(match);
                                        }
                                    });
                                }
                            } catch (_) {}
                        }
                    }

                    if (fileObjects.length === 0) {
                        showToast(`No encontré canciones en tu biblioteca para ${artist}`, 'orange');
                        return;
                    }

                    // Usar playerQueue y playTrack (las variables correctas del player)
                    playerQueue = fileObjects;
                    currentTrackIndex = 0;
                    playTrack(playerQueue[0]);

                    showToast(`✨ Radio de ${artist}: ${fileObjects.length} canciones`, 'emerald');
                    if (typeof updateQueueUI === 'function') updateQueueUI();
                } catch (e) {
                    console.error("Error Radio Artista:", e);
                    showToast("Error al generar la radio", "red");
                }
            }



            /**
             * `renderLib()`
             * Función puente con debounce que invoca el renderizado principal de la biblioteca (`_renderLibActual`).
             */
            function renderLib(delay = 260) {
                clearTimeout(renderTimeout);
                renderTimeout = setTimeout(() => {
                    syncVideoDerivedState();
                    
                    const container = document.getElementById('lib-content');
                    if (container) {
                        container.classList.remove('content-transition');
                        void container.offsetWidth; // Trigger reflow
                        container.classList.add('content-transition');
                    }

                    _renderLibActual();
                }, delay);
            }
            /**
             * `_renderLibActual()`
             * Motor principal de renderizado que construye la interfaz de catálogo para Video (Netflix/Directorios) y Audio (Lista/Grid).
             */
            function _renderLibActual() {
                window.krkBeginView();
                // La ficha de artista ocupa el mismo contenedor: al volver a pintar la biblioteca deja de estar activa.
                if (currentView === 'artist') currentView = 'library';
                if (discografiaMode) {
                    renderDiscografiasView();
                    return;
                }

                // 🛑 2. SI ESTAMOS EN MODO EXPLORADOR DE CARPETAS, QUE SE QUEDE AHÍ
                // (Esta es la parte nueva que evita que te saque al seleccionar)
                if (currentView === 'folders' && typeof renderFolderView === 'function') {
                    // Volvemos a renderizar la carpeta actual (manteniendo selección y vista)
                    renderFolderView(currentExplorerPath || '');
                    return;
                }

                const normalizedCurrentPath = ((typeof currentPath === 'string' ? currentPath : '') || '').replace(/\\/g, '/');
                const previousRenderedPath = (window.__krakenLastRenderedPath || '').replace(/\\/g, '/');
                const previousRenderedLibrary = window.__krakenLastRenderedLibrary || '';
                const currentDepth = normalizedCurrentPath.split('/').filter(Boolean).length;
                const enteringVideoDetailView =
                    currentLibrary === 'video' &&
                    currentDepth >= 3 &&
                    (previousRenderedLibrary !== 'video' || previousRenderedPath !== normalizedCurrentPath);

                if (enteringVideoDetailView) {
                    if (typeof window.scrollKrakenMainTo === 'function') window.scrollKrakenMainTo(0, 'auto');
                }

                window.__krakenLastRenderedPath = normalizedCurrentPath;
                window.__krakenLastRenderedLibrary = currentLibrary || '';

                renderActiveFilters();
                const container = document.getElementById('lib-container');
                container.innerHTML = "";
                const filtered = getFilteredTracks();
                const mixesContainer = document.getElementById('smart-mixes-container');
                const mixesGrid = document.getElementById('smart-mixes-grid');
                const genreSection = document.getElementById('genre-mixes-section');
                const genreRow = document.getElementById('genre-mixes-row');
                const artistSection = document.getElementById('artist-mixes-section');
                const artistRow = document.getElementById('artist-mixes-row');
                renderLibraryStats();
                if (typeof refreshMixRailArrows === 'function') setTimeout(refreshMixRailArrows, 60);



                // --- LÓGICA DE AUDIO (MIXES) ---
                const mobileInput = document.getElementById('lib-search-mobile');
                const desktopInput = document.getElementById('lib-search-desktop');
                const searchValue = (mobileInput && mobileInput.value) || (desktopInput && desktopInput.value) || '';

                // Solo mostramos mixes si no hay filtros activos y no estamos en Podcasts / Audiolibros / Explorar
                if (currentLibrary === 'audio' && !audioExploreActive && currentAudioSection !== 'podcasts' && currentAudioSection !== 'audiobooks' && filters.folder === 'all' && filters.playlist === 'all' && !searchValue && filters.artist === 'all' && filters.album === 'all' && filters.genre === 'all') {
                    mixesContainer.classList.remove('hidden');
                    mixesGrid.innerHTML = '';
                    customMixes = {};

                    // 1. CREAR MIX DE FAVORITOS (Si hay likes)
                    const sectionAudioFiles = libData.files.filter(f => {
                        if (f.type !== 'audio') return false;
                        const vault = getAudioVault(f);
                        if (vault === 'audiobook') return false;
                        if (currentAudioSection === 'nerd') {
                            if (vault !== 'nerd') return false;
                            return !currentNerdSubfilter || currentNerdSubfilter === 'all' || getNerdSubtype(f) === currentNerdSubfilter;
                        }
                        if (currentAudioSection === 'music') return vault === 'music';
                        return true;
                    });
                    const favFiles = sectionAudioFiles.filter(f => f.rating === 1);

                    // Preparamos la lista combinada
                    // Copiamos los mixes que vienen del servidor (Top50, etc.)
                    let mixesToShow = buildSectionSmartMixes(sectionAudioFiles);
                    sectionSmartMixes = mixesToShow.slice();

                    // Si hay favoritos, lo metemos al principio
                    if (favFiles.length > 0) {
                        const favMix = {
                            id: 'smart_favorites',
                            name: 'Mis Favoritos',
                            icon: 'fa-heart',
                            files: favFiles.map(f => f.path),
                            desc: 'Tu selección personal'
                        };
                        mixesToShow.unshift(favMix); // ¡Primero en la lista!
                        sectionSmartMixes.push(favMix); // solo favoritas de esta sección, como dice la tarjeta
                    }

                    // 🎨 PALETA DE COLORES INTELIGENTE
                    const styles = {
                        // VERDE TÓXICO PARA FAVORITOS 💚
                        'smart_favorites': {
                            from: 'from-emerald-600/20', to: 'to-black',
                            border: 'border-emerald-500/50 hover:border-emerald-400',
                            icon: 'text-emerald-500',
                            glow: 'hover:shadow-[0_0_20px_rgba(16,185,129,0.3)]'
                        },
                        // Otros estilos
                        'smart_discover': { from: 'from-pink-500/15', to: 'to-rose-500/5', border: 'border-pink-500/30 hover:border-pink-400', icon: 'text-pink-400', glow: 'hover:shadow-[0_0_20px_rgba(244,114,182,0.2)]' },
                        'smart_top50': { from: 'from-orange-500/10', to: 'to-red-500/5', border: 'border-orange-500/20 hover:border-orange-500', icon: 'text-orange-500', glow: '' },
                        'smart_energy': { from: 'from-amber-500/15', to: 'to-yellow-500/5', border: 'border-amber-500/30 hover:border-amber-400', icon: 'text-amber-400', glow: '' },
                        'smart_chill': { from: 'from-indigo-500/15', to: 'to-violet-500/5', border: 'border-indigo-500/30 hover:border-indigo-400', icon: 'text-indigo-400', glow: '' },
                        'smart_new': { from: 'from-teal-500/10', to: 'to-cyan-500/5', border: 'border-teal-500/20 hover:border-teal-500', icon: 'text-teal-400', glow: '' },
                        'smart_shuffle': { from: 'from-blue-500/10', to: 'to-indigo-500/5', border: 'border-blue-500/20 hover:border-blue-400', icon: 'text-blue-400', glow: '' },
                        'smart_gems': { from: 'from-purple-500/10', to: 'to-pink-500/5', border: 'border-purple-500/20 hover:border-purple-400', icon: 'text-purple-400', glow: '' }
                    };

                    // Renderizamos la lista combinada
                    mixesToShow.forEach(mix => {
                        // Si no hay estilo definido, usamos uno neutro
                        const s = styles[mix.id] || { from: 'from-zinc-800', to: 'to-zinc-900', border: 'border-white/10 hover:border-white/30', icon: 'text-zinc-400', glow: '' };

                        mixesGrid.innerHTML += `
            <div onclick="playMix('${mix.id}')" 
                 class="relative overflow-hidden h-32 flex flex-col justify-between p-4 rounded-xl cursor-pointer transition-all duration-300 group
                        bg-gradient-to-br ${s.from} ${s.to} bg-[#121212]
                        border ${s.border} hover:scale-[1.02] ${s.glow || 'hover:shadow-[0_0_20px_rgba(0,0,0,0.4)]'}">
                
                <div class="absolute -right-4 -top-4 opacity-[0.05] group-hover:opacity-10 transition-transform duration-500 group-hover:rotate-12 group-hover:scale-110 pointer-events-none">
                    <i class="fa-solid ${mix.icon} text-9xl text-white"></i>
                </div>
                
                <div class="text-2xl ${s.icon} drop-shadow-md group-hover:scale-110 transition-transform origin-left">
                    <i class="fa-solid ${mix.icon}"></i>
                </div>
                
                <div class="relative z-10">
                    <h3 class="font-bold text-white leading-tight text-sm md:text-base group-hover:text-white transition">${mix.name}</h3>
                    <p class="text-[10px] text-zinc-500 font-bold uppercase tracking-wider mt-1 group-hover:text-zinc-400 transition">
                        ${mix.files.length} canciones
                    </p>
                </div>
                
                <div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition duration-300 flex items-center justify-center">
                    <div class="w-10 h-10 bg-white text-black rounded-full flex items-center justify-center shadow-2xl scale-50 group-hover:scale-100 transition-transform duration-300">
                        <i class="fa-solid fa-play ml-1 text-sm"></i>
                    </div>
                </div>
            </div>`;
                    });

                    const audioFiles = sectionAudioFiles;
                    const genreMap = {};
                    const artistMap = {};
                    const genreIgnore = new Set(['Otros', 'Unknown', 'Generos']);

                    audioFiles.forEach(f => {
                        const genre = (f.genre_lang || f.genre || '').trim();
                        if (genre && !genreIgnore.has(genre)) {
                            if (!genreMap[genre]) genreMap[genre] = [];
                            genreMap[genre].push(f.path);
                        }
                        const artist = (f.artist || '').trim();
                        if (artist && artist !== 'Desconocido') {
                            if (!artistMap[artist]) artistMap[artist] = [];
                            artistMap[artist].push(f.path);
                        }
                    });

                    const _dailyShuffle = (arr, salt) => (window.KrakenDynamicMusic && typeof window.KrakenDynamicMusic.seededShuffle === 'function')
                        ? window.KrakenDynamicMusic.seededShuffle(arr, salt)
                        : shuffleArray([...arr]);

                    const genrePool = Object.entries(genreMap)
                        .filter(([, paths]) => paths.length >= 3)
                        .map(([name, paths]) => {
                            const shuffled = _dailyShuffle(paths, `topg_tracks:${name}`).slice(0, 50);
                            return {
                                id: `genre:${normalizeText(name).replace(/\s+/g, '-')}`,
                                name,
                                files: shuffled,
                                count: shuffled.length,
                                cover: shuffled[0] || paths[0]
                            };
                        });
                    const genreMixes = _dailyShuffle(genrePool, 'top_genre_mixes').slice(0, 40);

                    const artistPool = Object.entries(artistMap)
                        .filter(([, paths]) => paths.length >= 3)
                        .map(([name, paths]) => {
                            const shuffled = _dailyShuffle(paths, `topa_tracks:${name}`).slice(0, 50);
                            return {
                                id: `artist:${normalizeText(name).replace(/\s+/g, '-')}`,
                                name,
                                files: shuffled,
                                count: shuffled.length,
                                cover: shuffled[0] || paths[0]
                            };
                        });
                    const artistMixes = _dailyShuffle(artistPool, 'top_artist_mixes').slice(0, 40);

                    genreMixes.forEach(m => { customMixes[m.id] = m; });
                    artistMixes.forEach(m => { customMixes[m.id] = m; });

                    if (genreMixes.length > 0) {
                        genreSection.classList.remove('hidden');
                        renderHorizontalMixRow(genreRow, genreMixes);
                    } else {
                        genreSection.classList.add('hidden');
                    }

                    if (artistMixes.length > 0) {
                        artistSection.classList.remove('hidden');
                        renderHorizontalMixRow(artistRow, artistMixes);
                    } else {
                        artistSection.classList.add('hidden');
                    }
                } else {
                    mixesContainer.classList.add('hidden');
                    if (genreSection) genreSection.classList.add('hidden');
                    if (artistSection) artistSection.classList.add('hidden');
                }

                // Header adaptativo por modo (video vs audio)
                const isVideoMode = currentLibrary === 'video';
                const modeLabelDesktop = document.getElementById('lib-mode-label-desktop');
                const modeLabelMobile = document.getElementById('lib-mode-label-mobile');
                const zoomControls = document.getElementById('lib-zoom-controls');
                const desktopActionsRow = document.getElementById('desktop-actions-row');
                const mobileControlsRow = document.getElementById('mobile-controls-row');
                const mobileSearchScopeRow = document.getElementById('mobile-search-scope-row');
                const desktopSearchScopeRow = document.getElementById('desktop-search-scope-row');
                const audioViewControls = document.getElementById('audio-view-controls');
                const audioActionsHeader = document.getElementById('audio-actions-header');
                const videoPillsRow = document.getElementById('video-pills-row');
                const videoPillsRowMobile = document.getElementById('video-pills-row-mobile');
                const videoFunnelMobile = document.getElementById('video-filter-funnel-mobile');
                const videoFunnelDesktop = document.getElementById('video-filter-funnel-desktop');
                const desktopSelectionAnchor = document.getElementById('desktop-selection-anchor');
                const desktopSelectionControls = document.getElementById('desktop-selection-controls');
                const videoPathDepth = (currentPath || '').split('/').filter(Boolean).length;
                const isVideoDetailView = isVideoMode && videoPathDepth >= 3;

                if (desktopSelectionAnchor && desktopSelectionControls) {
                    if (desktopSelectionControls.parentElement !== desktopSelectionAnchor) {
                        desktopSelectionAnchor.appendChild(desktopSelectionControls);
                    }
                    desktopSelectionAnchor.classList.toggle('hidden', isVideoDetailView);
                }

                if (modeLabelDesktop) modeLabelDesktop.classList.toggle('hidden', isVideoMode);
                if (modeLabelMobile) modeLabelMobile.classList.toggle('hidden', isVideoMode);
                if (zoomControls) zoomControls.classList.toggle('hidden', isVideoMode);
                const zoomSliderEl = document.getElementById('lib-zoom-slider');
                if (zoomSliderEl) zoomSliderEl.value = String(isVideoMode ? currentVideoZoomIndex : currentZoomIndex);
                if (desktopActionsRow) desktopActionsRow.classList.toggle('hidden', isVideoMode);
                if (mobileControlsRow) mobileControlsRow.classList.toggle('hidden', isVideoMode);
                const hasSearchOrAudioFilter = Boolean(
                    audioExploreActive
                    || ((document.getElementById('lib-search-mobile')?.value || document.getElementById('lib-search-desktop')?.value || '').trim())
                    || filters.genre !== 'all' || filters.artist !== 'all' || filters.album !== 'all' || filters.playlist !== 'all'
                );
                const showAudioScopeTabs = !isVideoMode && hasSearchOrAudioFilter && currentAudioSection !== 'podcasts' && currentAudioSection !== 'audiobooks';
                if (mobileSearchScopeRow) mobileSearchScopeRow.classList.toggle('hidden', !showAudioScopeTabs);
                if (desktopSearchScopeRow) desktopSearchScopeRow.classList.toggle('hidden', isVideoMode || !showAudioScopeTabs);

                const mobSearchVal = (document.getElementById('lib-search-mobile')?.value || '').trim();
                const showMobileSearchRow = Boolean(
                    (!isVideoMode && (audioExploreActive || currentAudioSection === 'podcasts'))
                    || window.mobileSearchForcedOpen
                    || mobSearchVal
                );
                const mobileSearchRowEl = document.getElementById('mobile-search-row');
                if (mobileSearchRowEl) mobileSearchRowEl.classList.toggle('hidden', !showMobileSearchRow);
                const mobileSearchToggleBtn = document.getElementById('btn-mobile-search-toggle');
                if (mobileSearchToggleBtn) {
                    mobileSearchToggleBtn.classList.toggle('hidden', !isVideoMode);
                    mobileSearchToggleBtn.classList.toggle('flex', isVideoMode);
                }

                // Controles específicos de Audio en el header
                if (audioViewControls) audioViewControls.classList.toggle('hidden', isVideoMode);
                if (audioActionsHeader) audioActionsHeader.classList.add('hidden');
                if (typeof window.updateVideoWatchlistBadge === 'function') window.updateVideoWatchlistBadge();

                // Pills de Video en el header (Desktop)
                if (videoPillsRow) {
                    if (isVideoMode && !isVideoDetailView) {
                        videoPillsRow.classList.remove('hidden');
                        videoPillsRow.classList.add('flex');
                    } else {
                        videoPillsRow.classList.add('hidden');
                        videoPillsRow.classList.remove('flex');
                    }
                }
                // Pills de Video en el header (Mobile)
                if (videoPillsRowMobile) {
                    if (isVideoMode && !isVideoDetailView) {
                        videoPillsRowMobile.classList.remove('hidden');
                        videoPillsRowMobile.classList.add('flex');
                    } else {
                        videoPillsRowMobile.classList.add('hidden');
                        videoPillsRowMobile.classList.remove('flex');
                    }
                }
                if (!isVideoMode) {
                    if (videoFunnelMobile) videoFunnelMobile.classList.add('hidden');
                    if (videoFunnelDesktop) videoFunnelDesktop.classList.add('hidden');
                }
                ['all', 'tracks', 'albums', 'artists', 'playlists'].forEach(s => {
                    const d = document.getElementById('tab-search-dsktp-' + s);
                    const m = document.getElementById('tab-search-mob-' + s);
                    if (d) d.classList.toggle('hidden', isVideoMode);
                    if (m) m.classList.toggle('hidden', isVideoMode);
                });
                document.querySelectorAll('button[onclick="playContext()"], button[onclick="openPartyModal()"], button[onclick="toggleSortMenuDesktop()"], button[onclick="toggleSortMenuMobile()"]').forEach(btn => {
                    btn.classList.toggle('hidden', isVideoMode);
                });

                // --- VISTAS ESPECIALES DE AUDIO: PODCASTS, AUDIOLIBROS Y EXPLORAR CON CUADRADOS OLED ---
                if (!isVideoMode && currentAudioSection === 'podcasts') {
                    const mInpPod = document.getElementById('lib-search-mobile');
                    const dInpPod = document.getElementById('lib-search-desktop');
                    const qPod = (mInpPod && mInpPod.value) || (dInpPod && dInpPod.value) || '';
                    if (typeof window.renderPodcastsHub === 'function') {
                        window.renderPodcastsHub(container, qPod);
                    }
                    return;
                }

                if (!isVideoMode && currentAudioSection === 'audiobooks') {
                    container.className = 'w-full';
                    container.innerHTML = `
                        <div class="glass rounded-3xl p-6 sm:p-8 border border-purple-500/25 bg-gradient-to-br from-purple-500/10 via-[#0d1118] to-black text-center space-y-4 max-w-xl mx-auto mt-4">
                            <div class="w-14 h-14 mx-auto rounded-2xl bg-purple-500/15 border border-purple-500/35 flex items-center justify-center text-purple-300 text-2xl">
                                <i class="fa-solid fa-headphones"></i>
                            </div>
                            <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/15 border border-amber-500/30 text-[10px] font-black uppercase tracking-widest text-amber-300">
                                <i class="fa-solid fa-hammer"></i> En construcción · Fase 4
                            </div>
                            <h3 class="text-xl font-black text-white">Audiolibros & Narrador IA Latino</h3>
                            <p class="text-xs text-zinc-400 leading-relaxed">
                                Aquí vivirán tus audiolibros <code>.m4b</code> y los libros <code>.pdf / .epub</code> narrados automáticamente en español latino con <strong>Piper TTS</strong> local.
                            </p>
                        </div>`;
                    return;
                }

                if (!filtered.length && !isVideoMode && !audioExploreActive) {
                    return container.innerHTML = '<div class="col-span-full flex flex-col items-center justify-center py-20 text-emerald-600 gap-4"><i class="fa-solid fa-ghost text-4xl"></i><p>Nada por aquí...</p></div>';
                }

                // --- LÓGICA DE VIDEO MEJORADA (RESPETA LISTA/GRID) ---
                if (currentLibrary === 'video') {
                    // En video dejamos búsqueda global (all) para no mezclar semántica de música.
                    if (searchScope !== 'all') {
                        searchScope = 'all';
                        ['all', 'tracks', 'albums', 'artists', 'playlists'].forEach(s => {
                            const tabDsktp = document.getElementById('tab-search-dsktp-' + s);
                            const tabMob = document.getElementById('tab-search-mob-' + s);
                            [tabDsktp, tabMob].forEach(tab => {
                                if (!tab) return;
                                tab.classList.toggle('border-emerald-500', s === 'all');
                                tab.classList.toggle('text-emerald-400', s === 'all');
                                tab.classList.toggle('border-transparent', s !== 'all');
                                tab.classList.toggle('text-zinc-400', s !== 'all');
                            });
                        });
                    }

                    mixesContainer.classList.add('hidden');
                    const mobileInput = document.getElementById('lib-search-mobile');
                    const desktopInput = document.getElementById('lib-search-desktop');
                    const searchValue = (mobileInput && mobileInput.value) || (desktopInput && desktopInput.value) || '';

                    const videoState = getVideoRenderState(searchValue);
                    const isRoot = videoState.isRoot;
                    const isSearching = videoState.isSearching;
                    const shouldForceVideoList = videoState.shouldForceVideoList;
                    const isEpisodeQuery = videoState.isEpisodeQuery;
                    if (videoFunnelMobile) videoFunnelMobile.classList.toggle('hidden', !isRoot);
                    if (videoFunnelDesktop) videoFunnelDesktop.classList.toggle('hidden', !isRoot);

                    // === 🍿 VISTA NETFLIX: ROOT ===
                    if (isRoot) {
                        const { categoriesArray, uniqueShows, genresArray } = buildNetflixRootCatalog(filtered);

                        const { categoryMenuHtml, genreMenuHtml } = setupNetflixRootFilters(categoriesArray, genresArray);

                        // Botón dropdown de CATEGORÍAS (estética cuadrada unificada con sidebar)
                        const categoryDropdownHtml = `
                        <div class="relative shrink-0" data-category-root>
                            <button onclick="toggleCategoryDropdown(event)" 
                                class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs md:text-sm font-bold whitespace-nowrap
                                bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 hover:border-emerald-400
                                text-emerald-300 hover:text-white shadow-[0_0_10px_rgba(0,0,0,0.45)]
                                active:scale-95 transition-all duration-200 tv-focusable">
                                <i class="fa-solid fa-layer-group"></i>
                                <span>${window.netflixActiveCategory === 'Peliculas' ? 'Películas' : (window.netflixActiveCategory || 'Categorías')}</span>
                                <i class="fa-solid fa-chevron-down text-xs ml-0.5 transition-transform" data-category-chevron></i>
                            </button>
                            <div data-category-menu
                                style="background:rgba(14,16,21,0.88); backdrop-filter:blur(22px); -webkit-backdrop-filter:blur(22px);"
                                class="hidden absolute top-full left-0 mt-2 w-56 max-w-[calc(100vw-24px)] 
                                bg-[#0e1015]/90 backdrop-blur-2xl rounded-xl border border-white/15 shadow-[0_14px_38px_rgba(0,0,0,0.78)] 
                                overflow-hidden z-50 max-h-[60vh] overflow-y-auto custom-scroll">
                                ${categoryMenuHtml}
                            </div>
                        </div>
                    `;

                        // Botón dropdown de GÉNEROS (estética cuadrada unificada con sidebar)
                        const genreDropdownHtml = genresArray.length > 0 ? `
                        <div class="relative shrink-0" data-genre-root>
                            <button onclick="toggleGenreDropdown(event)" 
                                class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs md:text-sm font-bold whitespace-nowrap
                                bg-cyan-600/20 hover:bg-cyan-600/35 border border-cyan-500/40 hover:border-cyan-400
                                text-cyan-300 hover:text-white shadow-[0_0_10px_rgba(0,0,0,0.45)]
                                active:scale-95 transition-all duration-200 tv-focusable">
                                <i class="fa-solid fa-tags"></i>
                                <span>${window.netflixGenreFilter || 'Géneros'}</span>
                                <i class="fa-solid fa-chevron-down text-xs ml-0.5 transition-transform" data-genre-chevron></i>
                            </button>
                            <div data-genre-menu
                                style="background:rgba(14,16,21,0.88); backdrop-filter:blur(22px); -webkit-backdrop-filter:blur(22px);"
                                class="hidden absolute top-full left-0 mt-2 w-56 max-w-[calc(100vw-24px)] 
                                bg-[#0e1015]/90 backdrop-blur-2xl rounded-xl border border-white/15 shadow-[0_14px_38px_rgba(0,0,0,0.78)] 
                                overflow-hidden z-50 max-h-[60vh] overflow-y-auto custom-scroll">
                                <button onclick="filterByGenre(null)"
                                    class="w-full text-left px-4 py-2.5 text-sm font-bold transition-colors
                                    ${!window.netflixGenreFilter
                                ? 'bg-emerald-500 text-white'
                                : 'text-zinc-300 hover:bg-white/10 hover:text-white'
                            }">Todos</button>
                                ${genreMenuHtml}
                            </div>
                        </div>
                    ` : '';

                        // Botón RECOMENDACIONES
                        const recommendationsBtnHtml = `
                        <div class="relative shrink-0">
                            <button id="recommendations-btn" onclick="toggleRecommendations()" 
                                class="flex items-center gap-2 px-4 py-2 rounded-full text-sm font-bold 
                                bg-gradient-to-r from-violet-600 to-violet-700 
                                text-white shadow-lg shadow-violet-600/30
                                hover:from-violet-500 hover:to-violet-600 
                                active:scale-95 transition-all duration-200 border border-transparent ${videoUIState.recommendationsOpen ? 'ring-2 ring-emerald-400/50' : ''}">
                                <i class="fa-solid fa-wand-magic-sparkles"></i>
                                <span>Descubre hoy</span>
                            </button>
                        </div>
                    `;

                        // ─── FUNCIÓN MARATÓN ───────────────────────────────────────────
                        setupNetflixMarathon(uniqueShows);

                        // Botón Maratón (píldora ámbar integrada al grupo de filtros)
                        const marathonBtnHtml = `
                        <div class="relative shrink-0">
                            <button onclick="shuffleVideoMarathon()"
                                class="flex items-center gap-2 px-4 py-2 rounded-full text-sm font-bold
                                bg-gradient-to-r from-amber-500 to-orange-500
                                text-white shadow-lg shadow-amber-500/30
                                hover:from-amber-400 hover:to-orange-400
                                active:scale-95 transition-all duration-200">
                                <i class="fa-solid fa-shuffle"></i>
                                <span>Maratón</span>
                            </button>
                        </div>
                    `;

                        const pillsHtml = buildNetflixPillsHtml(
                            categoryDropdownHtml,
                            genreDropdownHtml,
                            recommendationsBtnHtml,
                            marathonBtnHtml,
                            uniqueShows
                        );

                        // ── Inyectar pills en el header sticky (video-pills-row) ──────────
                        const pillsContainer = document.getElementById('video-pills-row');
                        if (pillsContainer) {
                            pillsContainer.innerHTML = pillsHtml.desktop;
                            const videoSelectionAnchor = document.getElementById('video-selection-anchor');
                            if (isVideoMode && videoSelectionAnchor && desktopSelectionControls) {
                                videoSelectionAnchor.appendChild(desktopSelectionControls);
                            }
                        }
                        // ── Inyectar pills en el header MOBILE ──────────
                        const pillsContainerMobile = document.getElementById('video-pills-row-mobile');
                        if (pillsContainerMobile) {
                            pillsContainerMobile.innerHTML = pillsHtml.mobile;
                        }
                        // ── Inyectar embudo de Filtros junto al buscador ──
                        if (pillsHtml.funnel) {
                            const fMob = document.getElementById('video-filter-funnel-mobile');
                            const fDesk = document.getElementById('video-filter-funnel-desktop');
                            if (fMob) fMob.innerHTML = pillsHtml.funnel;
                            if (fDesk) fDesk.innerHTML = pillsHtml.funnel;
                        }

                        container.className = "flex flex-col gap-3 md:gap-8 pb-8 overflow-x-hidden w-full";

                        const mobileInputSearch = document.getElementById('lib-search-mobile');
                        const desktopInputSearch = document.getElementById('lib-search-desktop');
                        const rawVideoTerm = (mobileInputSearch && mobileInputSearch.value) || (desktopInputSearch && desktopInputSearch.value) || '';
                        const hasSearchTerm = Boolean(rawVideoTerm.trim());

                        // 5. FILTRAR POR GÉNERO Y FILTROS AVANZADOS (preservando búsqueda live en Root Video)
                        let showsToDisplay = uniqueShows;

                        if (window.netflixGenreFilter) {
                            const targetG = normalizeText(window.netflixGenreFilter);
                            showsToDisplay = showsToDisplay.filter(show => {
                                const hasGenre = (it) => {
                                    const src = it.sample ? it.sample : it;
                                    const genres = (it.genre || src.genre || '').split(',').map(s => normalizeText(s.trim()));
                                    return genres.includes(targetG);
                                };
                                return show.isCollection && Array.isArray(show.items)
                                    ? (hasGenre(show) || show.items.some(hasGenre))
                                    : hasGenre(show);
                            });
                        }

                        if (typeof window.applyVideoAdvancedFilters === 'function') {
                            showsToDisplay = window.applyVideoAdvancedFilters(showsToDisplay);
                        } else {
                            showsToDisplay.sort((a, b) => ((a.name || a.title) || '').localeCompare((b.name || b.title) || '', undefined, { sensitivity: 'base' }));
                        }

                        const hasRestrictiveFilter = Boolean(
                            isSearching ||
                            hasSearchTerm ||
                            window.netflixGenreFilter ||
                            window.netflixActiveCineMix ||
                            (window.netflixActiveCountry && window.netflixActiveCountry !== 'Todos') ||
                            (window.netflixActiveDecade && window.netflixActiveDecade !== 'Todas') ||
                            (window.netflixActiveDuration && window.netflixActiveDuration !== 'Todas') ||
                            (window.netflixActiveTech && window.netflixActiveTech !== 'Todos')
                        );

                        // Guardia: si no hay resultados en esta categoría/búsqueda, mostrar acciones claras sin perder el header
                        if (showsToDisplay.length === 0) {
                            const canSearchAll = window.netflixActiveCategory && window.netflixActiveCategory !== 'Todo';
                            container.innerHTML += `
                                <div class="w-full py-14 px-4 flex flex-col items-center justify-center text-center gap-4">
                                    <i class="fa-solid ${hasSearchTerm ? 'fa-magnifying-glass' : 'fa-ghost'} text-4xl text-zinc-500"></i>
                                    <p class="text-sm md:text-base text-zinc-300 font-semibold">${hasSearchTerm ? `Sin resultados para «${escapeHtml(rawVideoTerm.trim())}» en ${escapeHtml(window.netflixActiveCategory || 'Video')}` : 'Vacío. No hay videos en esta categoría o filtro.'}</p>
                                    <div class="flex flex-wrap items-center justify-center gap-2.5">
                                        ${hasSearchTerm ? '<button onclick="clearLibrarySearch()" class="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-bold border border-white/15 transition"><i class="fa-solid fa-xmark mr-1.5"></i>Limpiar búsqueda</button>' : ''}
                                        ${window.netflixActiveCineMix ? '<button onclick="clearActiveCineMix()" class="px-4 py-2 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-200 text-xs font-bold border border-emerald-500/30 transition">Quitar Cine Mix</button>' : ''}
                                        ${window.netflixGenreFilter ? '<button onclick="filterByGenre(null)" class="px-4 py-2 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-200 text-xs font-bold border border-cyan-500/30 transition">Quitar género</button>' : ''}
                                        ${(window.netflixActiveCountry && window.netflixActiveCountry !== 'Todos') ? '<button onclick="changeNetflixCountry(\'Todos\')" class="px-4 py-2 rounded-lg bg-sky-500/20 hover:bg-sky-500/30 text-sky-200 text-xs font-bold border border-sky-500/30 transition">Quitar país</button>' : ''}
                                        ${canSearchAll ? '<button onclick="window.netflixActiveCategory=\'Todo\'; window.netflixGenreFilter=null; window.netflixActiveCineMix=null; window.netflixActiveCountry=\'Todos\'; renderLib();" class="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-extrabold transition"><i class="fa-solid fa-globe mr-1.5"></i>Buscar en Todo el catálogo de Video</button>' : ''}
                                    </div>
                                </div>`;
                            observeLazyImages(container);
                            return;
                        }

                        if (hasSearchTerm) {
                            const canSearchAll = window.netflixActiveCategory && window.netflixActiveCategory !== 'Todo';
                            container.innerHTML += `
                                <div class="w-full flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs">
                                    <div class="text-emerald-300 flex items-center gap-2">
                                        <i class="fa-solid fa-magnifying-glass"></i>
                                        <span><strong>${showsToDisplay.length}</strong> ${showsToDisplay.length === 1 ? 'resultado' : 'resultados'} para «${escapeHtml(rawVideoTerm.trim())}»${canSearchAll ? ` en <strong>${escapeHtml(window.netflixActiveCategory)}</strong>` : ''}</span>
                                    </div>
                                    <div class="flex items-center gap-2">
                                        ${canSearchAll ? '<button onclick="window.netflixActiveCategory=\'Todo\'; window.netflixGenreFilter=null; window.netflixActiveCineMix=null; renderLib();" class="px-3 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black font-bold transition">Buscar en Todo</button>' : ''}
                                        <button onclick="clearLibrarySearch()" class="px-3 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-white font-bold transition">Limpiar</button>
                                    </div>
                                </div>`;
                        }

                        // 6. VISTA DEDICADA DE DIRECTOR / ACTOR / ESTUDIO vs PORTADA NORMAL
                        if (window.netflixActivePersonFilter && window.netflixActivePersonFilter.name) {
                            if (typeof window.appendPersonHeroBanner === 'function') {
                                window.appendPersonHeroBanner(container, showsToDisplay, uniqueShows);
                            }
                            container.innerHTML += `
                                <div class="px-1 md:px-0 -mb-2 flex items-center justify-between">
                                    <h3 class="text-sm md:text-base font-extrabold text-white uppercase tracking-wider flex items-center gap-2">
                                        <i class="fa-solid fa-film text-emerald-400"></i>
                                        ${['País', 'Tema'].includes(window.netflixActivePersonFilter.role) ? 'En tu biblioteca' : 'Filmografía en tu biblioteca'} (${showsToDisplay.length})
                                    </h3>
                                </div>
                            `;
                            appendNetflixGrid(container, showsToDisplay);
                            if (typeof window.appendPersonRecommendationsSection === 'function' && !['País', 'Tema'].includes(window.netflixActivePersonFilter.role)) {
                                window.appendPersonRecommendationsSection(container, showsToDisplay);
                            }
                        } else {
                            const recentShows = [...uniqueShows].sort((a, b) => (Number(b.id || (b.sample && b.sample.id) || 0) - Number(a.id || (a.sample && a.sample.id) || 0)) || ((b.date || 0) - (a.date || 0))).slice(0, 30);
                            const rawHero = recentShows[Math.floor(Math.random() * recentShows.length)];
                            const heroItem = (rawHero && rawHero.isCollection && rawHero.sample) ? rawHero.sample : rawHero;

                            if (!hasRestrictiveFilter && heroItem) {
                                appendNetflixHero(container, heroItem);
                            }
                            if (!hasRestrictiveFilter) {
                                appendContinueWatchingSection(container);
                                if (typeof window.appendSeasonalVideoRow === 'function') {
                                    window.appendSeasonalVideoRow(container, uniqueShows);
                                }
                            }
                            const hideMixesCat = ['❤️ Favoritos', '📚 Colecciones', '🔞 Adult'].includes(window.netflixActiveCategory);
                            if (!isSearching && !hasSearchTerm && !hideMixesCat && typeof window.appendVideoSmartMixesRow === 'function') {
                                window.appendVideoSmartMixesRow(container, uniqueShows, showsToDisplay);
                            }
                            const isCleanVideoHome = (
                                !hasRestrictiveFilter &&
                                !isSearching &&
                                !hasSearchTerm &&
                                !window.netflixActiveCineMix &&
                                (!window.netflixActiveCategory || window.netflixActiveCategory === 'Todo') &&
                                !window.netflixGenreFilter
                            );
                            // La sección abre en «Películas»: las colecciones salen en cualquier categoría sin filtros.
                            if (!hasRestrictiveFilter && !hideMixesCat) window.appendVideoCollectionRows?.(container, uniqueShows);
                            if (isCleanVideoHome && typeof window.appendVideoGenreRows === 'function' && typeof window.appendCollapsibleNetflixCatalog === 'function') {
                                window.appendVideoGenreRows(container, uniqueShows);
                                window.appendCollapsibleNetflixCatalog(container, showsToDisplay);
                            } else {
                                appendNetflixGrid(container, showsToDisplay);
                            }
                        }

                        observeLazyImages(container);
                        return; // Terminar aquí, ya no procesa el Grid viejo!
                    }

                    // === 📁 VISTA DIRECTORIO NORMAL (Navegando dentro de una carpeta o serie) ===
                    if (!filtered.length) {
                        renderVideoPathHeader(container, shouldForceVideoList);
                        container.innerHTML += `
                            <div class="col-span-full flex flex-col items-center justify-center py-14 text-zinc-400 gap-4">
                                <i class="fa-solid fa-ghost text-4xl text-emerald-600"></i>
                                <p class="text-sm font-semibold">No hay episodios o videos que coincidan con este filtro.</p>
                                <div class="flex flex-wrap gap-2">
                                    ${isSearching ? '<button onclick="clearLibrarySearch()" class="px-4 py-2 rounded-full bg-white/10 hover:bg-white/20 text-white text-xs font-bold border border-white/15 transition">Limpiar búsqueda</button>' : ''}
                                    <button onclick="navigateUp()" class="px-4 py-2 rounded-full bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-extrabold transition">Regresar</button>
                                </div>
                            </div>`;
                        return;
                    }
                    // 1. CONFIGURAR EL CONTENEDOR SEGÚN LA VISTA ACTIVA
                    // Video siempre usa flex-col (episodios tipo lista). Música respeta grid/list.
                    if (shouldForceVideoList) {
                        container.className = "flex flex-col gap-2 w-full min-w-0 overflow-x-hidden";
                    } else {
                        const gridSizeClass = videoZoomLevels[currentVideoZoomIndex] || videoZoomLevels[1];
                        container.className = `krk-video-grid grid ${gridSizeClass} gap-3 md:gap-4 w-full min-w-0`;
                    }

                    // 2. BARRA DE NAVEGACIÓN Y BOTÓN "SUBIR"
                    renderVideoPathHeader(container, shouldForceVideoList);



                    // 3. FILTRAR Y AGRUPAR ARCHIVOS
                    const { groups, directFiles } = buildVideoDirectoryGroups(filtered, isSearching);
                    // ============================================================
                    if (currentPath === "" && directFiles.length === 0 && Object.keys(groups).length === 1) {
                        const uniqueFolder = Object.keys(groups)[0];
                        // Solo saltamos si la carpeta se llama "Video" (o si quieres que salte cualquier carpeta única)
                        // [FIX]: Desactivado para la Vista Netflix, ya que queremos ver el carrusel principal incluso si solo hay 1 carpeta raíz
                        /*
                        if (uniqueFolder === 'Video') {
                            currentPath = uniqueFolder + "/";
                            renderLib(); // Recargamos inmediatamente con la nueva ruta
                            return;
                        }
                        */
                    }

                    // 3.5 HEADER DE DETALLE (misma estética Netflix) + selector de temporada
                    renderVideoDetailHeroAndSeasonControls(container, filtered);

                    // 4. RENDERIZAR CARPETAS (Niveles altos)
                    renderVideoFolderGroups(container, groups, shouldForceVideoList);

                    // 5. RENDERIZAR TEMPORADAS (Lista de episodios estilo Netflix)
                    const seasonNames = Object.keys(groups).sort();
                    const isDetailSeasonView = currentPath.split('/').filter(Boolean).length >= 3;
                    const SEASON_EPISODE_BATCH = 60;
                    if (!window.seasonEpisodeRenderLimits) window.seasonEpisodeRenderLimits = {};
                    /**
                     * `loadMoreSeasonEpisodes(showPathEncoded, seasonEncoded, step = SEASON_EPISODE_BATCH)`
                     * Carga más episodios dentro de la lista de una temporada extensa.
                     */
                    window.loadMoreSeasonEpisodes = function (showPathArg, seasonArg, step = SEASON_EPISODE_BATCH) {
                        const showPath = (typeof showPathArg === 'string' && showPathArg.includes('/')) ? showPathArg : (showPathArg?.dataset?.showPath || decodeURIComponent(showPathArg || ''));
                        const seasonName = (typeof seasonArg === 'string' && seasonArg) ? seasonArg : (seasonArg?.dataset?.seasonName || decodeURIComponent(seasonArg || ''));
                        const safeStep = Number(step) > 0 ? Number(step) : SEASON_EPISODE_BATCH;
                        const key = `${showPath}::${seasonName}`;
                        const prev = Math.max(SEASON_EPISODE_BATCH, Number(window.seasonEpisodeRenderLimits[key] || SEASON_EPISODE_BATCH));
                        window.seasonEpisodeRenderLimits[key] = prev + safeStep;
                        renderLib();
                    };

                    // GENERADOR DE PILLS DE TEMPORADAS
                    if (!isDetailSeasonView && seasonNames.filter(n => groups[n].isSeason).length > 1) {
                        const seasonPills = seasonNames
                            .filter(n => groups[n].isSeason)
                            .map(name => {
                                const isActive = currentFolderView === name;
                                return `<button onclick="goToSeason(this.dataset.seasonName)" data-season-name="${escapeHtml(name)}" class="px-3 py-1.5 rounded-full text-xs font-bold transition ${isActive ? 'bg-emerald-600 text-white' : 'bg-white/10 text-white/70 hover:bg-white/20'}">${escapeHtml(name)}</button>`;
                            }).join('');

                        container.innerHTML += `
                        <div class="col-span-full mb-4 flex flex-wrap gap-2 items-center">
                            <span class="text-xs font-bold text-emerald-400 uppercase tracking-wider mr-2">Temporadas:</span>
                            ${seasonPills}
                        </div>`;
                    }

                    seasonNames.forEach(name => {
                        if (groups[name].isSeason) {
                            const safeName = name.replace(/[^a-zA-Z0-9]/g, '-');
                            container.innerHTML += `
                        <div id="season-${safeName}" class="col-span-full mt-6 mb-2 flex items-center gap-4 border-b border-white/10 pb-2">
                            <h3 class="text-xl font-bold text-emerald-400 tracking-wider uppercase"><i class="fa-solid fa-layer-group mr-2"></i>${name}</h3>
                            <span class="text-xs text-emerald-500 font-mono bg-emerald-900 px-2 py-1 rounded-full">${groups[name].files.length} caps</span>
                        </div>`;

                            const sortedFiles = groups[name].files.sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true, sensitivity: 'base' }));

                            const seasonKey = `${currentPath}::${name}`;
                            const seasonLimit = Math.max(
                                SEASON_EPISODE_BATCH,
                                Number(window.seasonEpisodeRenderLimits[seasonKey] || SEASON_EPISODE_BATCH)
                            );
                            const visibleEpisodes = sortedFiles.slice(0, seasonLimit);
                            const encodedPath = encodeURIComponent(currentPath);
                            const encodedSeason = encodeURIComponent(name);

                            // Usar vista de episodios para video, o el formato normal para otros
                            container.innerHTML += `
                                <div class="col-span-full flex flex-col gap-1">
                                    ${visibleEpisodes.map((f, idx) => createEpisodeRow(f, idx + 1)).join('')}
                                </div>
                            `;
                            if (sortedFiles.length > seasonLimit) {
                                const pendingEpisodes = sortedFiles.length - seasonLimit;
                                container.innerHTML += `
                                    <div class="col-span-full flex justify-center mt-2 mb-1">
                                        <button onclick="loadMoreSeasonEpisodes(this.dataset.showPath, this.dataset.seasonName, ${SEASON_EPISODE_BATCH})"
                                            data-show-path="${escapeHtml(currentPath)}"
                                            data-season-name="${escapeHtml(name)}"
                                            class="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/10 text-white/90 text-xs font-bold transition">
                                            ➕ Cargar más en ${escapeHtml(name)} (${Math.min(SEASON_EPISODE_BATCH, pendingEpisodes)} más)
                                        </button>
                                    </div>
                                `;
                            }
                        }
                    });

                    // 6. RENDERIZAR ARCHIVOS SUELTOS
                    if (directFiles.length > 0) {
                        if (Object.keys(groups).length > 0) {
                            container.innerHTML += `<div class="col-span-full mt-6 mb-2 text-sm font-bold text-emerald-400 uppercase tracking-widest border-b border-white/10 pb-1">Otros Archivos</div>`;
                        }
                        const filesToRender = isSearching
                            ? directFiles
                            : [...directFiles].sort((a, b) => (a.title || '').localeCompare((b.title || ''), undefined, { numeric: true, sensitivity: 'base' }));
                        filesToRender.forEach((f, idx) => {
                            if (shouldForceVideoList) container.innerHTML += createEpisodeRow(f, idx + 1);
                            else container.innerHTML += createCard(f);
                        });
                    }

                    // ✅ Lazy load y salir SOLO del bloque de video
                    observeLazyImages(container);

                    return;
                } // ⬅️ ESTA LLAVE FALTABA - cierra el if (currentLibrary === 'video')

                // --- LÓGICA POR DEFECTO (AUDIO EXPLORAR, BÚSQUEDA HEURÍSTICA Y LISTA/GRID) ---
                const mInpAudio = document.getElementById('lib-search-mobile');
                const dInpAudio = document.getElementById('lib-search-desktop');
                const rawAudioSearch = ((mInpAudio && mInpAudio.value) || (dInpAudio && dInpAudio.value) || '').trim();

                // 1. Vista Explorar / Géneros con cuadrados OLED cuando no hay texto ni filtro aplicado
                if (currentLibrary === 'audio' && audioExploreActive && !rawAudioSearch && filters.genre === 'all' && filters.artist === 'all' && filters.album === 'all' && filters.playlist === 'all') {
                    const universeTiles = [
                        { label: 'Música', sub: 'Biblioteca completa', icon: 'fa-music', act: "selectAudioVaultPill('music')", from: 'from-emerald-600/25', to: 'to-black', border: 'border-emerald-500/40', iconCls: 'text-emerald-400' },
                        { label: 'OST Nerd', sub: 'Juegos, Anime y Cine', icon: 'fa-gamepad', act: "selectAudioVaultPill('nerd')", from: 'from-violet-600/25', to: 'to-black', border: 'border-violet-500/40', iconCls: 'text-violet-400' },
                        { label: 'Podcasts', sub: 'RSS y Apple Podcasts', icon: 'fa-podcast', act: "selectAudioVaultPill('podcasts')", from: 'from-cyan-600/25', to: 'to-black', border: 'border-cyan-500/40', iconCls: 'text-cyan-400' },
                        { label: 'Libros & Voz IA', sub: 'Próximamente · Fase 4', icon: 'fa-book-open', act: "setLibraryMode('books')", from: 'from-amber-600/20', to: 'to-black', border: 'border-amber-500/35', iconCls: 'text-amber-400' },
                    ];

                    const genreCounts = new Map();
                    (libData.files || []).forEach(f => {
                        if (f.type !== 'audio' || getAudioVault(f) === 'audiobook') return;
                        const g = String(f.genre || '').trim();
                        if (!g || ['otros', 'unknown', 'desconocido', 'generos'].includes(g.toLowerCase())) return;
                        genreCounts.set(g, (genreCounts.get(g) || 0) + 1);
                    });
                    const topGenres = Array.from(genreCounts.entries())
                        .sort((a, b) => b[1] - a[1])
                        .slice(0, 36);
                    const gPalettes = [
                        ['from-emerald-600/20', 'to-black', 'border-emerald-500/35', 'text-emerald-400', 'fa-guitar'],
                        ['from-pink-600/20', 'to-black', 'border-pink-500/35', 'text-pink-400', 'fa-bolt'],
                        ['from-indigo-600/20', 'to-black', 'border-indigo-500/35', 'text-indigo-400', 'fa-headphones'],
                        ['from-amber-600/20', 'to-black', 'border-amber-500/35', 'text-amber-400', 'fa-compact-disc'],
                        ['from-cyan-600/20', 'to-black', 'border-cyan-500/35', 'text-cyan-400', 'fa-wave-square'],
                        ['from-rose-600/20', 'to-black', 'border-rose-500/35', 'text-rose-400', 'fa-record-vinyl'],
                    ];

                    container.className = 'w-full space-y-6';
                    container.innerHTML = `
                        <div>
                            <h3 class="text-[10px] md:text-xs font-bold text-emerald-500 uppercase tracking-widest mb-2.5 px-1">Explorar Universos</h3>
                            <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5 md:gap-4">
                                ${universeTiles.map(u => `
                                    <div onclick="${u.act}" class="relative overflow-hidden h-28 flex flex-col justify-between p-4 rounded-xl cursor-pointer transition-all duration-300 group bg-gradient-to-br ${u.from} ${u.to} bg-[#121212] border ${u.border} hover:scale-[1.02]">
                                        <div class="absolute -right-3 -top-3 opacity-[0.06] group-hover:opacity-15 pointer-events-none"><i class="fa-solid ${u.icon} text-8xl text-white"></i></div>
                                        <div class="text-xl ${u.iconCls}"><i class="fa-solid ${u.icon}"></i></div>
                                        <div class="relative z-10">
                                            <h4 class="font-bold text-white text-sm leading-tight">${u.label}</h4>
                                            <p class="text-[10px] text-zinc-400 mt-0.5">${u.sub}</p>
                                        </div>
                                    </div>`).join('')}
                            </div>
                        </div>
                        ${topGenres.length ? `
                        <div>
                            <h3 class="text-[10px] md:text-xs font-bold text-emerald-500 uppercase tracking-widest mb-2.5 px-1">Géneros de tu Biblioteca</h3>
                            <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5 md:gap-4">
                                ${topGenres.map(([gName, count], idx) => {
                                    const p = gPalettes[idx % gPalettes.length];
                                    return `
                                    <div data-genre="${escapeHtml(gName)}" onclick="audioExploreActive=true; setFilter('genre', this.dataset.genre);"
                                        class="relative overflow-hidden h-24 sm:h-28 flex flex-col justify-between p-3.5 rounded-xl cursor-pointer transition-all duration-300 group bg-gradient-to-br ${p[0]} ${p[1]} bg-[#121212] border ${p[2]} hover:scale-[1.02]">
                                        <div class="absolute -right-3 -top-3 opacity-[0.06] group-hover:opacity-15 group-hover:rotate-12 transition pointer-events-none"><i class="fa-solid ${p[4]} text-7xl text-white"></i></div>
                                        <div class="text-lg ${p[3]}"><i class="fa-solid ${p[4]}"></i></div>
                                        <div class="relative z-10 min-w-0">
                                            <div class="font-bold text-white text-xs sm:text-sm truncate">${escapeHtml(gName)}</div>
                                            <div class="text-[10px] text-zinc-400 font-bold uppercase tracking-wider mt-0.5">${count} pistas</div>
                                        </div>
                                    </div>`;
                                }).join('')}
                            </div>
                        </div>` : ''}
                    `;
                    return;
                }

                // 2. Bloques heurísticos en búsqueda de Audio (Artistas + Álbumes antes de canciones)
                let heuristicGroupsHtml = '';
                if (currentLibrary === 'audio' && rawAudioSearch && searchScope === 'all') {
                    const contextBadge = (currentAudioSection !== 'general' || filters.genre !== 'all')
                        ? `<div class="flex flex-wrap items-center gap-2 mb-3">
                               <span class="text-[10px] font-bold uppercase tracking-wider text-zinc-400">Buscando en:</span>
                               ${currentAudioSection === 'nerd' ? `<span class="px-2.5 py-1 rounded-full bg-violet-500/20 border border-violet-500/35 text-violet-300 text-[10px] font-bold flex items-center gap-1.5">OST Nerd <button type="button" onclick="selectAudioVaultPill('general')" class="hover:text-white">✕</button></span>` : ''}
                               ${currentAudioSection === 'music' ? `<span class="px-2.5 py-1 rounded-full bg-emerald-500/20 border border-emerald-500/35 text-emerald-300 text-[10px] font-bold flex items-center gap-1.5">Música <button type="button" onclick="selectAudioVaultPill('general')" class="hover:text-white">✕</button></span>` : ''}
                               ${filters.genre !== 'all' ? `<span class="px-2.5 py-1 rounded-full bg-cyan-500/20 border border-cyan-500/35 text-cyan-300 text-[10px] font-bold flex items-center gap-1.5">${escapeHtml(filters.genre)} <button type="button" onclick="setFilter('genre', 'default')" class="hover:text-white">✕</button></span>` : ''}
                           </div>`
                        : '';

                    const qNorm = normalizeText(rawAudioSearch);
                    const qPhon = typeof window.toPhoneticKey === 'function' ? window.toPhoneticKey(rawAudioSearch) : qNorm;
                    const artistHits = new Map();
                    const albumHits = new Map();
                    filtered.forEach(f => {
                        const art = String(f.artist || '').trim();
                        if (art && art.toLowerCase() !== 'desconocido') {
                            const artNorm = normalizeText(art);
                            const artPhon = typeof window.toPhoneticKey === 'function' ? window.toPhoneticKey(art) : artNorm;
                            if (artNorm.includes(qNorm) || (qPhon && artPhon.includes(qPhon))) {
                                if (!artistHits.has(art)) artistHits.set(art, { name: art, count: 0, cover: getCoverUrl(f), firstPath: f.path });
                                artistHits.get(art).count += 1;
                            }
                        }
                        const alb = String(f.album || '').trim();
                        if (alb && !['sencillos', 'unknown', 'desconocido'].includes(alb.toLowerCase())) {
                            if (normalizeText(alb).includes(qNorm)) {
                                const k = `${alb}||${art}`;
                                if (!albumHits.has(k)) albumHits.set(k, { name: alb, artist: art, count: 0, cover: getCoverUrl(f) });
                                albumHits.get(k).count += 1;
                            }
                        }
                    });
                    const topArtists = Array.from(artistHits.values()).sort((a, b) => b.count - a.count).slice(0, 6);
                    const topAlbums = Array.from(albumHits.values()).sort((a, b) => b.count - a.count).slice(0, 6);

                    if (contextBadge || topArtists.length || topAlbums.length) {
                        heuristicGroupsHtml = `
                            <div class="col-span-full space-y-4 mb-4">
                                ${contextBadge}
                                ${topArtists.length ? `
                                <div>
                                    <div class="text-[10px] font-bold uppercase tracking-widest text-emerald-400 mb-2">Artistas</div>
                                    <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
                                        ${topArtists.map(a => `
                                            <div data-artist="${escapeHtml(a.name)}" onclick="verArtista(this.dataset.artist)"
                                                class="flex items-center gap-3 p-2.5 rounded-xl bg-[#141720] hover:bg-[#1c212e] border border-white/10 hover:border-emerald-500/40 cursor-pointer transition">
                                                <img src="${escapeHtml(a.cover)}" class="w-11 h-11 rounded-full object-cover border border-white/15 shrink-0 bg-zinc-900" onerror="this.src='/assets/kraken-512.png'">
                                                <div class="min-w-0 flex-1">
                                                    <div class="text-xs font-bold text-white truncate">${escapeHtml(a.name)}</div>
                                                    <div class="text-[10px] text-zinc-400">${a.count} canciones</div>
                                                </div>
                                                <button type="button" data-artist="${escapeHtml(a.name)}" onclick="event.stopPropagation(); crearRadioArtista(this.dataset.artist)"
                                                    class="w-8 h-8 rounded-full bg-emerald-500/15 hover:bg-emerald-500 text-emerald-300 hover:text-black flex items-center justify-center shrink-0 transition" title="Radio del artista">
                                                    <i class="fa-solid fa-play text-[10px] ml-0.5"></i>
                                                </button>
                                            </div>`).join('')}
                                    </div>
                                </div>` : ''}
                                ${topAlbums.length ? `
                                <div>
                                    <div class="text-[10px] font-bold uppercase tracking-widest text-cyan-400 mb-2">Álbumes</div>
                                    <div class="flex gap-2.5 overflow-x-auto no-scrollbar pb-1">
                                        ${topAlbums.map(al => `
                                            <button type="button" data-album="${escapeHtml(al.name)}" onclick="setFilter('album', this.dataset.album)"
                                                class="flex items-center gap-2.5 px-3 py-2 rounded-xl bg-[#141720] hover:bg-[#1c212e] border border-white/10 shrink-0 text-left transition">
                                                <img src="${escapeHtml(al.cover)}" class="w-9 h-9 rounded-lg object-cover bg-zinc-900 shrink-0" onerror="this.src='/assets/kraken-512.png'">
                                                <div class="min-w-0 max-w-[160px]">
                                                    <div class="text-xs font-bold text-white truncate">${escapeHtml(al.name)}</div>
                                                    <div class="text-[10px] text-zinc-400 truncate">${escapeHtml(al.artist)} · ${al.count}</div>
                                                </div>
                                            </button>`).join('')}
                                    </div>
                                </div>` : ''}
                                <div class="text-[10px] font-bold uppercase tracking-widest text-zinc-400 pt-1">Canciones (${filtered.length})</div>
                            </div>`;
                    }
                }

                let filesToShow = filtered.slice(0, renderLimit);
                const heuristicBanner = (window._lastSearchMeta && window._lastSearchMeta.usedHeuristic)
                    ? `<div class="col-span-full flex items-center gap-2 px-3 py-2 mb-2 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 text-xs">
                           <i class="fa-solid fa-wand-magic-sparkles text-emerald-400"></i>
                           <span>Mostrando <strong>${window._lastSearchMeta.totalCount}</strong> resultados aproximados para «${escapeHtml(window._lastSearchMeta.rawTerm)}»</span>
                       </div>`
                    : '';

                window.toggleAudioFullLibrary = function (expanded) {
                    window._audioFullLibraryExpanded = Boolean(expanded);
                    if (typeof renderLib === 'function') renderLib();
                };

                const renderAudioItemsChunk = (items) => items.map(f => (viewMode === 'list' ? createListRow(f) : createCard(f))).join('');
                const isCleanAudioHome = (
                    currentLibrary === 'audio' &&
                    !audioExploreActive &&
                    currentAudioSection !== 'podcasts' &&
                    currentAudioSection !== 'audiobooks' &&
                    filters.folder === 'all' &&
                    filters.playlist === 'all' &&
                    !rawAudioSearch &&
                    filters.artist === 'all' &&
                    filters.album === 'all' &&
                    filters.genre === 'all' &&
                    filtered.length >= 12 &&
                    typeof window.KrakenDynamicMusic === 'object'
                );

                let renderedAudioHtml = '';
                let showFullLibraryGrid = true;

                if (isCleanAudioHome) {
                    const favPaths = new Set(filtered.filter(f => Number(f.rating) === 1).map(f => f.path));
                    const shelves = window.KrakenDynamicMusic.buildDynamicMusicShelves(filtered, { favoritesSet: favPaths });
                    const artists = window.KrakenDynamicMusic.buildArtistCircles(filtered);
                    const radios = window.KrakenDynamicMusic.buildDailyArtistRadios(filtered);
                    window._dynamicMusicShelvesMap = Object.fromEntries(shelves.map(s => [s.id, s]));

                    const hubHtml = window.KrakenDynamicMusic.renderAudioHomeHubHtml(shelves, artists, radios, getCoverUrl);
                    const expanded = Boolean(window._audioFullLibraryExpanded);
                    showFullLibraryGrid = expanded;

                    if (expanded) {
                        const collapseHeader = `
                            <div class="col-span-full mt-5 mb-2 flex items-center justify-between border-t border-white/10 pt-5">
                                <h3 class="text-sm sm:text-base font-extrabold text-white flex items-center gap-2">
                                    <i class="fa-solid fa-music text-emerald-400"></i>
                                    <span>Toda tu biblioteca A–Z (${filtered.length} canciones)</span>
                                </h3>
                                <button type="button" onclick="window.toggleAudioFullLibrary(false)"
                                    class="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 border border-white/10 text-xs font-bold text-zinc-300 hover:text-white transition">
                                    Ocultar ↑
                                </button>
                            </div>`;
                        renderedAudioHtml = hubHtml + collapseHeader + renderAudioItemsChunk(filesToShow);
                    } else {
                        const expandFooter = `
                            <div id="krk-audio-library-toggle-wrap" class="col-span-full my-2 md:my-5 flex justify-center">
                                <button type="button" onclick="window.toggleAudioFullLibrary(true)"
                                    class="px-5 py-3 rounded-2xl bg-white/[0.06] hover:bg-emerald-500/20 border border-white/15 hover:border-emerald-400/50 text-white text-xs sm:text-sm font-extrabold flex items-center gap-2.5 transition shadow-lg">
                                    <i class="fa-solid fa-music text-emerald-400"></i>
                                    <span>Explorar toda la biblioteca A–Z (${filtered.length} canciones)</span>
                                    <i class="fa-solid fa-chevron-down text-xs text-zinc-400"></i>
                                </button>
                            </div>`;
                        renderedAudioHtml = hubHtml + expandFooter;
                    }
                } else {
                    renderedAudioHtml = renderAudioItemsChunk(filesToShow);
                }

                if (isCleanAudioHome && !showFullLibraryGrid) {
                    container.className = "flex flex-col gap-3.5 md:gap-5 pb-6 w-full";
                    container.innerHTML = heuristicGroupsHtml + heuristicBanner + renderedAudioHtml;
                } else if (viewMode === 'list') {
                    container.className = "space-y-1";
                    container.innerHTML = heuristicGroupsHtml + heuristicBanner + renderedAudioHtml;
                } else {
                    container.className = `krk-audio-grid grid ${zoomLevels[currentZoomIndex]} gap-4`;
                    container.innerHTML = heuristicGroupsHtml + heuristicBanner + renderedAudioHtml;
                }

                if (isCleanAudioHome && typeof window.hydrateAudioHomeAsyncSlots === 'function') {
                    window.hydrateAudioHomeAsyncSlots(getCoverUrl);
                }

                // Botón “Cargar más” (solo cuando la lista/grid de canciones está desplegada)
                if (showFullLibraryGrid && filtered.length > renderLimit) {
                    container.innerHTML += `
        <div id="audio-load-more-wrap" class="col-span-full flex justify-center mt-6">
            <button onclick="cargarMas()" 
                class="px-6 py-3 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-xl transition font-bold">
                ➕ Cargar más (${Math.min(renderStep, filtered.length - renderLimit)} más)
            </button>
        </div>`;

                }


                // Lazy load de carátulas
                observeLazyImages(container);




            }
            /**
             * `cargarMas()`
             * Agrega incrementalmente el siguiente bloque de canciones sin reconstruir toda la lista ni saltar el scroll.
             */
            function cargarMas() {
                const container = document.getElementById('lib-container');
                if (!container || currentLibrary === 'video' || discografiaMode || currentView === 'folders') {
                    renderLimit += renderStep;
                    renderLib();
                    return;
                }

                const filtered = getFilteredTracks();
                const prevLimit = renderLimit;
                renderLimit += renderStep;
                const nextSlice = filtered.slice(prevLimit, renderLimit);

                const oldBtnWrap = document.getElementById('audio-load-more-wrap');
                if (oldBtnWrap) oldBtnWrap.remove();

                if (nextSlice.length > 0) {
                    const html = (viewMode === 'list')
                        ? nextSlice.map(f => createListRow(f)).join('')
                        : nextSlice.map(f => createCard(f)).join('');
                    container.insertAdjacentHTML('beforeend', html);
                }

                if (filtered.length > renderLimit) {
                    container.insertAdjacentHTML('beforeend', `
        <div id="audio-load-more-wrap" class="col-span-full flex justify-center mt-6">
            <button onclick="cargarMas()" 
                class="px-6 py-3 bg-emerald-600 hover:bg-emerald-500 text-white text-xs rounded-xl transition font-bold">
                ➕ Cargar más (${Math.min(renderStep, filtered.length - renderLimit)} más)
            </button>
        </div>`);
                }

                observeLazyImages(container);
            }

            /**
             * `resetRenderLimit()`
             * Restablece el límite de renderizado inicial al cambiar de vista o filtro.
             */
            function resetRenderLimit() {
                renderLimit = renderStep;
            }

            /**
             * `mostrarTodos()`
             * Renderiza la totalidad de los elementos filtrados sin límite de paginación.
             */
            function mostrarTodos() {
                window.showAllFiles = true;
                renderLib();
            }
            /**
             * `getCoverUrl(f)`
             * Construye la URL de carátula o miniatura (TMDB o local) para un archivo multimedia.
             */
            function getCoverUrl(f) {
                if (!f) return '';
                const source = f.sample ? f.sample : f;
                const rawPoster = f.tmdb_poster || source.tmdb_poster || '';
                if (rawPoster) {
                    const norm = window.normalizeMediaImageUrl(rawPoster, 'w500');
                    if (norm) return norm;
                }
                // Fallback: usar path del archivo (genera thumbnail del video o extrae carátula)
                const sourcePath = String((source && source.path) || f.path || '').replace(/\\/g, '/').replace(/^\/+/, '');
                if (!sourcePath) return '';
                const baseCaratula = `/caratula/${sourcePath.split('/').map(p => encodeURIComponent(p)).join('/')}`;
                return (f.type === 'video' || source.type === 'video') ? `${baseCaratula}?frame=1` : baseCaratula;
            }

            /**
             * `showVideoInfoFromCard(path)`
             * Abre el panel/modal de detalles TMDB (sinopsis, reparto, puntuación) desde una tarjeta de video.
             */
            function showVideoInfoFromCard(path) {
                try {
                    if (currentLibrary !== 'video' || typeof openHeroInfoForItem !== 'function') return;
                    let infoHost = document.getElementById('video-info-inline-host');
                    if (!infoHost) {
                        const container = document.getElementById('lib-container');
                        if (container) {
                            container.insertAdjacentHTML('afterbegin', '<div id="video-info-inline-host" class="hidden w-full mb-4"></div>');
                            infoHost = document.getElementById('video-info-inline-host');
                        }
                    }
                    if (typeof setVideoInfoHost === 'function') setVideoInfoHost('video-info-inline-host');

                    const normalized = (path || '').replace(/\\/g, '/');
                    const files = (libData && Array.isArray(libData.files)) ? libData.files : [];
                    let sample = files.find(f => (f.path || '').replace(/\\/g, '/') === normalized);

                    // Si es carpeta, buscamos un archivo dentro de esa ruta para extraer tmdb/metadata.
                    if (!sample) {
                        const folderPrefix = normalized.endsWith('/') ? normalized : (normalized + '/');
                        sample = files.find(f => (f.path || '').replace(/\\/g, '/').startsWith(folderPrefix));
                    }

                    if (!sample) return;

                    const heroItem = {
                        type: sample.type === 'video' ? 'video' : 'folder',
                        name: sample.tmdb_title || sample.clean_title || sample.title,
                        title: sample.tmdb_title || sample.clean_title || sample.title,
                        path: normalized,
                        sample: sample,
                        folder_type: sample.folder_type,
                        tmdb_id: sample.tmdb_id,
                        tmdb_poster: sample.tmdb_poster
                    };

                    openHeroInfoForItem(heroItem).catch(() => { });
                } catch (e) {
                    console.warn('[VIDEO] showVideoInfoFromCard failed:', e);
                }
            }

            window.krakenVideoProgress = window.krakenVideoProgress || {};
            window.krakenVideoPreviewCache = window.krakenVideoPreviewCache || {};

            /**
             * `loadVideoCardPreview(card)`
             * Carga de forma asíncrona metadatos cortos de TMDB (año, rating) en las tarjetas de video.
             */
            function _getGlobalHoverPreviewEl() {
                let el = document.getElementById('krk-global-hover-preview');
                if (!el) {
                    el = document.createElement('div');
                    el.id = 'krk-global-hover-preview';
                    el.setAttribute('aria-hidden', 'true');
                    document.body.appendChild(el);
                    window.addEventListener('scroll', hideVideoCardPreview, true);
                    window.addEventListener('mousedown', hideVideoCardPreview, true);
                }
                return el;
            }

            window.hideVideoCardPreview = function () {
                if (window._krkPreviewTimer) {
                    clearTimeout(window._krkPreviewTimer);
                    window._krkPreviewTimer = null;
                }
                window._krkHoveredCard = null;
                const el = document.getElementById('krk-global-hover-preview');
                if (el) el.classList.remove('show');
            };

            function _renderGlobalPreviewContent(card, data) {
                if (!card || window._krkHoveredCard !== card || !card.isConnected) return;
                const el = _getGlobalHoverPreviewEl();
                const rect = card.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return;

                const previewW = 320;
                const previewH = 180;
                let left = rect.left + (rect.width / 2) - (previewW / 2);
                left = Math.max(14, Math.min(window.innerWidth - previewW - 14, left));

                // Evitar colisión con la barra de navegación superior (clamp seguro)
                let top = rect.top - previewH - 12;
                if (top < 72) {
                    top = rect.bottom + 12;
                }
                top = Math.max(72, Math.min(window.innerHeight - previewH - 14, top));

                const title = data.title || card.querySelector('h3')?.innerText || 'Video';
                const year = data.year || '';
                const vote = data.vote_average ? `⭐ ${data.vote_average}` : '';
                const genres = Array.isArray(data.genres) ? data.genres.slice(0, 3).join(' · ') : '';
                const overview = data.overview || '';

                const rawBackdrop = data.backdrop || card.dataset.backdrop;
                if (rawBackdrop) {
                    const backdropUrl = (rawBackdrop.startsWith('http') || rawBackdrop.startsWith('/caratula/'))
                        ? rawBackdrop
                        : (rawBackdrop.startsWith('/') ? `https://image.tmdb.org/t/p/w780${rawBackdrop}` : `/caratula/${encodeURIComponent(rawBackdrop)}`);
                    el.style.backgroundImage = `url("${backdropUrl}")`;
                } else {
                    const imgEl = card.querySelector('img');
                    const fallbackSrc = imgEl ? (imgEl.currentSrc || imgEl.src || imgEl.dataset.src || '') : '';
                    el.style.backgroundImage = fallbackSrc ? `url("${fallbackSrc}")` : 'none';
                }
                el.style.backgroundSize = 'cover';
                el.style.backgroundPosition = 'center 18%';
                el.style.width = `${previewW}px`;
                el.style.height = `${previewH}px`;
                el.style.left = `${Math.round(left)}px`;
                el.style.top = `${Math.round(top)}px`;
                el.innerHTML = `
                    <div class="absolute inset-x-3.5 bottom-3 z-10 text-left">
                        <div class="flex items-center gap-2 text-[10px] font-extrabold text-emerald-400 mb-0.5">
                            ${year ? `<span>${escapeHtml(String(year))}</span>` : ''}
                            ${vote ? `<span class="text-amber-400">${escapeHtml(vote)}</span>` : ''}
                            ${genres ? `<span class="text-zinc-300 truncate">${escapeHtml(genres)}</span>` : ''}
                        </div>
                        <div class="text-white text-sm font-black truncate drop-shadow">${escapeHtml(title)}</div>
                        ${overview ? `<div class="text-zinc-300 text-[10px] line-clamp-2 mt-0.5 leading-snug">${escapeHtml(overview)}</div>` : `<div class="text-white/70 text-[10px] mt-0.5">Clic para ver más información</div>`}
                    </div>
                `;
                el.classList.add('show');
            }

            function loadVideoCardPreview(card) {
                if (!card || window.innerWidth < 768 || window.matchMedia('(hover: none)').matches) return;
                if (!card.dataset.leaveBound) {
                    card.dataset.leaveBound = '1';
                    card.addEventListener('mouseleave', hideVideoCardPreview);
                }
                const tmdbId = card.dataset.previewId;
                window._krkHoveredCard = card;
                if (window._krkPreviewTimer) clearTimeout(window._krkPreviewTimer);

                const mediaType = card.dataset.previewType === 'tv' ? 'tv' : 'movie';
                const cacheKey = `${mediaType}_${tmdbId}`;

                window._krkPreviewTimer = setTimeout(() => {
                    if (window._krkHoveredCard !== card) return;
                    if (!tmdbId) {
                        _renderGlobalPreviewContent(card, {});
                        return;
                    }
                    const cached = window.krakenVideoPreviewCache[cacheKey];
                    if (cached && typeof cached === 'object') {
                        _renderGlobalPreviewContent(card, cached);
                        return;
                    }
                    // Mostrar avance inmediato con póster mientras responde TMDB
                    _renderGlobalPreviewContent(card, {});
                    fetch(`/api/tmdb/details?id=${encodeURIComponent(tmdbId)}&type=${mediaType}`)
                        .then(response => response.ok ? response.json() : null)
                        .then(data => {
                            if (!data) return;
                            window.krakenVideoPreviewCache[cacheKey] = data;
                            if (data.vote_average && Number(data.vote_average) > 0) {
                                const vBadge = card.querySelector('[data-card-vote]');
                                if (vBadge) {
                                    vBadge.innerHTML = `<i class="fa-solid fa-star text-[8px] mr-0.5"></i>${Number(data.vote_average).toFixed(1)}`;
                                    vBadge.classList.remove('hidden');
                                    vBadge.classList.add('flex');
                                }
                            }
                            _renderGlobalPreviewContent(card, data);
                        })
                        .catch(() => { });
                }, 160);
            }

            /**
             * `installVideoKeyboardShortcuts()`
             * Registra atajos de teclado globales (Espacio, Flechas, F, M, Escape) para el reproductor de video.
             */
            function installVideoKeyboardShortcuts() {
                if (window.__krakenVideoShortcutsBound) return;
                window.__krakenVideoShortcutsBound = true;
                document.addEventListener('keydown', (event) => {
                    const target = event.target;
                    if (target && (target.matches('input, textarea, select, button, [contenteditable="true"]') || target.closest('[role="dialog"]'))) return;
                    const player = window.currentArtPlayer;
                    const view = document.getElementById('view-player');
                    if (!player || !view || view.classList.contains('hidden') || !player.video) return;
                    const video = player.video;
                    const key = event.key.toLowerCase();
                    if (key === ' ' || key === 'k') {
                        event.preventDefault();
                        video.paused ? player.play() : player.pause();
                    } else if (key === 'arrowleft') {
                        event.preventDefault();
                        video.currentTime = Math.max(0, video.currentTime - 10);
                    } else if (key === 'arrowright') {
                        event.preventDefault();
                        video.currentTime = Math.min(video.duration || Infinity, video.currentTime + 10);
                    } else if (key === 'arrowup') {
                        event.preventDefault();
                        player.volume = Math.min(1, (player.volume || 0) + 0.1);
                    } else if (key === 'arrowdown') {
                        event.preventDefault();
                        player.volume = Math.max(0, (player.volume || 0) - 0.1);
                    } else if (key === 'm') {
                        event.preventDefault();
                        video.muted = !video.muted;
                    } else if (key === 'f') {
                        event.preventDefault();
                        toggleVideoFullscreen();
                    }
                });
            }
            installVideoKeyboardShortcuts();

            /**
             * `appendContinueWatchingSection(container)`
             * Obtiene y renderiza la fila 'Seguir viendo' con el progreso guardado del usuario.
             */
            async function appendContinueWatchingSection(container) {
                if (currentLibrary !== 'video' || currentPath !== '' || !container) return;
                const viewSeq = window.krkCurrentView();
                try {
                    if (window._lastProgressSavePromise) {
                        try { await window._lastProgressSavePromise; } catch (_) {}
                    }
                    const isKid = Boolean(window.quickKidMode) || Boolean(window.libData && window.libData.is_kid_mode);
                    const cwHeaders = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
                        ? window.krakenAuth.headers()
                        : {};
                    const response = await fetch(`/api/progress/continue-watching${isKid ? '?kid=1' : ''}`, {
                        cache: 'no-store',
                        headers: cwHeaders
                    });
                    if (!response.ok) return;
                    const payload = await response.json();
                    const items = Array.isArray(payload.items) ? payload.items : [];
                    if (!items.length || !container.isConnected || viewSeq !== window.krkCurrentView()) return;

                    items.forEach(item => {
                        window.krakenVideoProgress[item.id] = item;
                    });

                    const prevSection = document.getElementById('krk-continue-watching-section');
                    if (prevSection) prevSection.remove();

                    const section = document.createElement('section');
                    section.id = 'krk-continue-watching-section';
                    section.className = 'w-full mb-1 md:mb-5';
                    section.innerHTML = `
                        <div class="flex items-center justify-between mb-2 md:mb-3 px-1 md:px-0">
                            <h2 class="text-white text-base md:text-xl font-black tracking-tight">Seguir viendo</h2>
                            <span class="text-[9px] md:text-[10px] uppercase tracking-[0.18em] text-zinc-500">Guardado en tu cuenta</span>
                        </div>
                        <div class="flex gap-2.5 md:gap-4 overflow-x-auto no-scrollbar pb-1.5">
                            ${items.map(item => {
                                const title = item.tmdb_title || item.title || 'Video';
                                const epLabel = item.episode_label ? String(item.episode_label) : '';
                                const resumeAt = item.is_next_episode ? 0 : Math.floor(Number(item.progress_seconds || 0));
                                const pct = (!item.is_next_episode && item.duration_seconds > 0)
                                    ? Math.max(0, Math.min(100, Math.round((item.progress_seconds / item.duration_seconds) * 100)))
                                    : 0;
                                const rawBd = item.tmdb_backdrop ? String(item.tmdb_backdrop) : '';
                                const bdUrl = rawBd ? window.normalizeMediaImageUrl(rawBd, 'w780') : '';
                                const rawPoster = item.tmdb_poster ? String(item.tmdb_poster) : '';
                                const posterUrl = rawPoster ? window.normalizeMediaImageUrl(rawPoster, 'w500') : '';
                                const epFrameUrl = `/caratula/${String(item.rel_path || '').replace(/\\/g, '/').replace(/^\/+/, '').split('/').map(p => encodeURIComponent(p)).join('/')}?frame=1`;
                                const poster = bdUrl || posterUrl || epFrameUrl;
                                const subHtml = item.is_next_episode
                                    ? `<span class="text-emerald-400 font-bold">Siguiente${epLabel ? ' · ' + escapeHtml(epLabel) : ''}</span>`
                                    : `${epLabel ? `<span class="text-emerald-300 font-bold">${escapeHtml(epLabel)}</span> · ` : ''}${pct}% visto`;
                                return `
                                        <article class="krk-video-card relative shrink-0 w-56 md:w-72 bg-[#121212] border border-white/10 rounded-xl overflow-visible shadow-lg hover:border-emerald-500/40 transition group cursor-pointer"
                                        data-path="${escapeHtml(item.rel_path || '')}"
                                        data-resume="${resumeAt}"
                                        data-preview-id="${escapeHtml(item.tmdb_id || '')}"
                                        data-preview-type="${item.folder_type === 'series' ? 'tv' : 'movie'}"
                                        onclick="playNow(this.dataset.path, Number(this.dataset.resume || 0))">
                                        <div class="relative aspect-video overflow-hidden rounded-t-xl bg-[#0a0a0a]">
                                            <img src="${poster}" loading="lazy" class="w-full h-full object-cover opacity-80 group-hover:opacity-100 transition duration-500" alt="" onerror="this.style.display='none'">
                                            <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent"></div>
                                            <button type="button" class="absolute left-3 bottom-3 w-10 h-10 rounded-full bg-white text-black flex items-center justify-center hover:scale-105 transition z-20 shadow-lg" data-path="${escapeHtml(item.rel_path || '')}" data-resume="${resumeAt}" onclick="event.stopPropagation(); playNow(this.dataset.path, Number(this.dataset.resume || 0))" aria-label="Continuar ${escapeHtml(title)}">
                                                <i class="fa-solid fa-play ml-0.5"></i>
                                            </button>
                                            ${pct > 0 ? `<div class="absolute left-3 right-3 bottom-2 h-1 rounded-full bg-white/25 z-10"><span class="block h-full rounded-full bg-emerald-400" style="width:${pct}%"></span></div>` : ''}
                                        </div>
                                        <div class="p-3">
                                            <h3 class="text-white font-bold text-sm truncate">${escapeHtml(title)}</h3>
                                            <p class="text-zinc-500 text-[11px] mt-1">${subHtml}</p>
                                        </div>
                                    </article>`;
                            }).join('')}
                        </div>`;
                    const anchor = container.querySelector(':scope > #recommendations-section, :scope > .grid');
                    if (anchor) anchor.before(section);
                    else container.appendChild(section);
                } catch (error) {
                    console.warn('[VIDEO] Continue watching unavailable:', error);
                }
            }

            /**
             * `createCard(f)`
             * Genera el HTML de una tarjeta multimedia (póster de video o carátula cuadrada de audio).
             */
            function createCard(f) {
                if (f && f.isCollection) {
                    const collCover = (f.poster ? window.normalizeMediaImageUrl(f.poster, 'w500') : '') || getCoverUrl(f.sample || f);
                    const collKey = f.collectionKey || f.name;
                    return `
                    <div class="bg-[#121212] p-3 rounded-xl hover:bg-[#1e1e1e] transition duration-300 group cursor-pointer relative shadow-lg border border-amber-500/20 hover:border-amber-500/50 flex flex-col justify-between"
                         data-preview-id="${escapeHtml((f.sample && f.sample.tmdb_id) || '')}"
                         data-preview-type="movie"
                         onmouseenter="loadVideoCardPreview(this)"
                         onclick="openCollectionModal(this.dataset.collKey)"
                         data-coll-key="${escapeHtml(collKey)}">
                        <div class="relative w-full aspect-[2/3] bg-[#0a0a0a] rounded-lg overflow-hidden mb-2 shadow-inner flex items-center justify-center">
                            <div class="absolute top-2 left-2 z-20 px-2 py-0.5 rounded bg-amber-500 text-black text-[10px] font-black tracking-wider shadow-lg uppercase">
                                📚 SAGA · ${f.count}
                            </div>
                            <img data-src="${collCover}"
                                 decoding="async"
                                 class="lazy-img w-full h-full object-cover transition duration-500 group-hover:scale-105 z-10 relative"
                                 onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden'); this.nextElementSibling.classList.add('flex')">
                            <div class="absolute inset-0 hidden items-center justify-center bg-amber-950 z-0">
                                <i class="fa-solid fa-layer-group text-4xl text-amber-500/50"></i>
                            </div>
                            <div class="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition flex flex-col items-center justify-center z-20 gap-2">
                                <div class="w-10 h-10 bg-amber-500 text-black rounded-full flex items-center justify-center shadow-xl hover:scale-110 transition">
                                    <i class="fa-solid fa-film"></i>
                                </div>
                            </div>
                        </div>
                        <div>
                            <h3 class="font-bold text-white truncate text-xs mb-0.5 leading-tight">${escapeHtml(f.name)}</h3>
                            <div class="flex justify-between items-center text-[10px] text-zinc-400">
                                <span>${escapeHtml(f.yearRange || '')}</span>
                                <span class="text-amber-400 font-bold">${f.vote_average ? `<i class="fa-solid fa-star text-[9px] mr-0.5"></i>${f.vote_average}` : ''}</span>
                            </div>
                        </div>
                    </div>`;
                }

                const safePath = escapeStr(f.path);
                const coverUrl = getCoverUrl(f);
                const source = f.sample ? f.sample : f;
                const isVideoCard = currentLibrary === 'video';
                const progressSource = isVideoCard
                    ? (window.krakenVideoProgress[f.id] || window.krakenVideoProgress[source.id] || {})
                    : {};
                const previewTmdbId = f.tmdb_id || source.tmdb_id || '';
                const previewType = (f.folder_type || source.folder_type) === 'series' ? 'tv' : 'movie';
                const isMovieFolder = f.folder_type === 'movie';
                const isSel = selectedFiles.has(f.path) ? 'ring-2 ring-emerald-500 bg-emerald-900/20' : 'bg-[#121212]';
                const progressSeconds = Number(f.progress_seconds || progressSource.progress_seconds || 0);
                const durationSeconds = Number(f.duration_seconds || progressSource.duration_seconds || 0);
                const progressPct = isVideoCard && durationSeconds > 0
                    ? Math.max(0, Math.min(100, Math.round((progressSeconds / durationSeconds) * 100)))
                    : 0;

                // TMDB RATING (Certificación por edad: PG-13, R, PG...)
                const ratingVal = f.tmdb_rating || source.tmdb_rating;
                let ratingBadge = '';
                if (ratingVal) {
                    let rColor = 'bg-emerald-600/80 border-emerald-500/50';
                    if (['R', 'NC-17', 'C', 'D', '18', '16', '16+', '18+', 'MA15+', 'R18+', 'R15+'].includes(ratingVal)) rColor = 'bg-red-600/80 border-red-500/50';
                    else if (['PG-13', 'B-15', 'B', 'M', 'TV-MA', 'TV-14'].includes(ratingVal)) rColor = 'bg-orange-500/80 border-orange-500/50';
                    else if (['PG', 'A'].includes(ratingVal)) rColor = 'bg-blue-500/80 border-blue-500/50';
                    ratingBadge = `<div class="absolute top-2 left-2 z-20 px-1.5 py-0.5 rounded ${rColor} text-white text-[10px] font-bold tracking-wider shadow-lg border uppercase">${escapeHtml(ratingVal)}</div>`;
                }

                const duplicateBadge = f.duplicate_kind ? `
                    <div class="absolute top-2 right-10 z-20 w-6 h-6 rounded-full bg-amber-500/90 text-black flex items-center justify-center shadow-lg"
                         title="${f.duplicate_kind === 'exact' ? 'Mismo archivo en otra ruta' : 'Posible duplicado'}">
                        <i class="fa-solid fa-copy text-[10px]"></i>
                    </div>` : '';

                // ⭐ INDICADOR DE FAVORITO (Corazón en la esquina)
                const isFavorite = f.rating === 1;
                const favBadge = isFavorite ? `
        <div class="absolute top-2 ${ratingVal ? 'left-12' : 'left-2'} z-20 w-6 h-6 bg-black/75 rounded-full flex items-center justify-center animate-pulse">
            <i class="fa-solid fa-heart text-emerald-400 text-xs drop-shadow-[0_0_6px_rgba(16,185,129,0.9)]"></i>
        </div>` : '';
                const inWatchlistCard = Boolean(isVideoCard && (f.in_watchlist || (f.sample && f.sample.in_watchlist)));
                const wlBadge = inWatchlistCard ? `
        <div class="absolute bottom-2 right-2 z-20 w-6 h-6 bg-black/80 border border-amber-400/50 rounded-full flex items-center justify-center shadow" title="En Por ver">
            <i class="fa-solid fa-bookmark text-amber-400 text-[10px]"></i>
        </div>` : '';

                const genreValue = (source.genre_lang || source.genre || f.genre_lang || f.genre || '').split(',')[0].trim();
                const genreTag = genreValue ? `<span class="text-[9px] text-emerald-500 bg-emerald-900/20 px-1.5 rounded">${escapeHtml(genreValue)}</span>` : '';
                const rawVoteAvg = Number(f.tmdb_vote_average || source.tmdb_vote_average || 0);
                const voteTag = isVideoCard
                    ? (rawVoteAvg > 0
                        ? `<span data-card-vote class="text-[10px] text-amber-400 font-bold flex items-center shrink-0" title="Calificación TMDB"><i class="fa-solid fa-star text-[8px] mr-0.5"></i>${rawVoteAvg.toFixed(1)}</span>`
                        : `<span data-card-vote class="hidden text-[10px] text-amber-400 font-bold items-center shrink-0" title="Calificación TMDB"></span>`)
                    : '';
                const inPlaylistIcon = f.playlists && f.playlists.length > 0 ? `<i class="fa-solid fa-check-circle text-[9px] text-emerald-400 ml-1 opacity-80" title="En playlist"></i>` : '';

                let pName = null;
                if (typeof currentLibrary !== 'undefined' && currentLibrary.startsWith('playlist:')) {
                    pName = currentLibrary.split(':')[1];
                } else if (typeof filters !== 'undefined' && filters.playlist && filters.playlist !== 'all') {
                    pName = filters.playlist;
                }

                let removeBtn = '';
                if (pName) {
                    // Usamos data-path para pasar la ruta SIN escapar al JS
                    removeBtn = `<button 
            onclick="event.stopPropagation(); quitarDeListaRow(this.dataset.playlist, this.dataset.path, event)" 
            data-playlist="${escapeHtml(pName)}"
            data-path="${escapeHtml(f.path)}"
            class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 hover:text-orange-500 transition" 
            title="Quitar de '${escapeHtml(pName)}'">
            <i class="fa-solid fa-minus text-[10px]"></i>
        </button>`;
                }

                // ============================================================
                // 🎨 BOTONES LIMPIOS (Fix Comillas + Sin Offline)
                // ============================================================

                // 1. VACUNA ANTI-COMILLAS (Indispensable)
                const clickPath = safePath.replace(/'/g, "\\'");

                // 2. Botones con data-path para evitar problemas de escapado
                const favBtn = `<button 
        onclick="event.stopPropagation(); toggleCardFavorite(this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 transition ${isFavorite ? 'text-emerald-400 drop-shadow-[0_0_8px_rgba(16,185,129,0.8)]' : 'hover:text-emerald-400'}" 
        title="${isFavorite ? 'Quitar de favoritos' : 'Añadir a favoritos'}">
        <i class="fa-${isFavorite ? 'solid' : 'regular'} fa-heart text-[10px]"></i>
    </button>`;

                const queueBtn = `<button 
        onclick="event.stopPropagation(); enqueue(this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 hover:text-emerald-400 transition" 
        title="Encolar">
        <i class="fa-solid fa-layer-group text-[10px]"></i>
    </button>`;

                const radioBtn = `<button 
        onclick="event.stopPropagation(); crearRadioArtista(this.dataset.artist)" 
        data-artist="${escapeHtml(f.artist)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 hover:text-cyan-400 transition" 
        title="Radio del Artista">
        <i class="fa-solid fa-tower-broadcast text-[10px]"></i>
    </button>`;

                const videoInfoCta = '';

                const isAdminCard = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
                const editBtn = isAdminCard ? `<button 
        onclick="event.stopPropagation(); abrirEditorMasivo(this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 hover:text-yellow-400 transition" 
        title="Editar Info">
        <i class="fa-solid fa-pen-to-square text-[10px]"></i>
    </button>` : '';

                const wlBtnInfo = (isVideoCard && typeof window.getWatchlistKeyForItem === 'function')
                    ? window.getWatchlistKeyForItem(f)
                    : { key: String(f.path || '').replace(/\\/g, '/').replace(/\/+$/, ''), path: f.path || '' };
                const watchCardBtn = isVideoCard ? `<button
        onclick="event.stopPropagation(); if(typeof toggleVideoWatchlist==='function') toggleVideoWatchlist(this.dataset.watchlistKey, this.dataset.watchlistPath, this)"
        data-watchlist-key="${escapeHtml(wlBtnInfo.key)}"
        data-watchlist-path="${escapeHtml(wlBtnInfo.path)}"
        data-wl-active="${inWatchlistCard ? '1' : '0'}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center hover:scale-110 transition ${inWatchlistCard ? 'text-amber-300' : 'text-white hover:text-amber-300'}"
        title="${inWatchlistCard ? 'Quitar de Por ver' : 'Añadir a Por ver'}">
        <i class="fa-${inWatchlistCard ? 'solid' : 'regular'} fa-bookmark text-[10px]"></i>
    </button>` : '';

                // EL BOTÓN DEL MENÚ (Usa data-path)
                const menuBtn = `<button 
        onclick="openContextMenu(event, this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 transition hover:text-white pointer-events-auto" 
        title="Más opciones">
        <i class="fa-solid fa-ellipsis-vertical text-[10px]"></i>
    </button>`;

                // 3. AGRUPAR (Z-Index alto)
                const actionBtns = selectionMode ? '' : `
    <div class="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition flex flex-col gap-1 z-[200]">
        ${favBtn}
        ${watchCardBtn}
        ${queueBtn}
        ${currentLibrary === 'video' ? '' : radioBtn}
        ${editBtn}
        ${menuBtn}
    </div>`;

                // Lógica para movie vs series:
                // - Series/carpetas siempre navegan a openFolderPath
                // - Películas sueltas nunca agregan '/' a un archivo (.mp4/.mkv); si tienen TMDB abren info o reproducen
                const moviePathParts = (f.path || '').replace(/\\/g, '/').split('/').filter(Boolean);
                const isVideoItem = isMovieFolder || (isVideoCard && f.type === 'video');
                const hasMovieDetailFolder = isMovieFolder && moviePathParts.length >= 4;
                const movieDetailPath = hasMovieDetailFolder ? (moviePathParts.slice(0, 3).join('/') + '/') : '';
                const clickAction = (f.type === 'folder')
                    ? `openFolderPath(this.dataset.path)`
                    : ((currentLibrary === 'video' && currentPath === '' && (previewTmdbId || hasMovieDetailFolder))
                        ? (previewTmdbId ? `showVideoInfoFromCard(this.dataset.path)` : `openFolderPath(this.dataset.moviePath)`)
                        : `playNow(this.dataset.path)`);
                const folderIcon = (f.type === 'folder') ? 'fa-folder-open' : 'fa-play ml-1';
                const movieInfoHoverBtn = (currentLibrary === 'video' && isVideoItem && f.type !== 'folder' && (previewTmdbId || hasMovieDetailFolder)) ? `
                <button onclick="event.stopPropagation(); ${previewTmdbId ? "showVideoInfoFromCard(this.closest('[data-path]').dataset.path)" : 'openFolderPath(this.dataset.moviePath)'}"
                        data-movie-path="${escapeHtml(movieDetailPath)}"
                        class="px-3 py-1.5 rounded-full bg-white/15 hover:bg-white/25 border border-white/25 text-white text-[11px] font-bold transition-all duration-200 mb-1">
                    <i class="fa-solid fa-circle-info mr-1"></i> Más información
                </button>` : '';
                const isVideoLibCard = currentLibrary === 'video' && typeof window.getPreferredVideoTitle === 'function';
                const rawCardTitle = isVideoLibCard
                    ? window.getPreferredVideoTitle(f, f.clean_title || f.name || f.tmdb_title || (f.title || '').replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?/gi, '').trim())
                    : (f.clean_title || f.tmdb_title || (f.title || '').replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim());
                const cardTitle = (isVideoLibCard && typeof window.splitTitleYear === 'function') ? window.splitTitleYear(rawCardTitle) : { title: rawCardTitle, year: '' };
                const videoSubtitleText = (f.type === 'folder')
                    ? (source.tmdb_year || 'Serie').toString().replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?/gi, '').trim()
                    : (source.tmdb_year || cardTitle.year || (/^(desconocido|unknown)$/i.test(String(f.artist || '').trim()) ? '' : f.artist) || (isMovieFolder || f.folder_type === 'movie' ? 'Película' : 'Video')).toString().replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?/gi, '').trim() || 'Video';
                const artistOrMetaEl = (isVideoCard || f.type === 'video' || f.type === 'folder')
                    ? `<span class="text-[10px] text-zinc-400 truncate flex-1 text-left">${escapeHtml(videoSubtitleText)}</span>`
                    : `<button onclick="event.stopPropagation(); verArtista(this.dataset.artist)" 
            data-artist="${escapeHtml(f.artist)}"
            class="text-[10px] text-emerald-400 truncate flex-1 text-left hover:text-white hover:underline transition z-20 relative">
        ${escapeHtml(f.artist)}
    </button>`;
                const cardBackdrop = source.tmdb_backdrop || f.tmdb_backdrop || '';
                return `
    <div class="${isSel} ${isVideoCard ? 'krk-video-card' : ''} p-3 rounded-xl hover:bg-[#1e1e1e] transition duration-300 group cursor-pointer relative shadow-lg border border-white/5 hover:border-white/10"
         data-preview-id="${escapeHtml(previewTmdbId)}"
         data-preview-type="${previewType}"
         data-backdrop="${escapeHtml(cardBackdrop)}"
         onmouseenter="loadVideoCardPreview(this)"
         data-path="${escapeHtml(f.path)}"
         data-movie-path="${escapeHtml(movieDetailPath)}"
         onclick="${clickAction}">
        <div class="relative w-full ${currentLibrary === 'video' ? 'aspect-[2/3]' : 'aspect-square'} bg-[#0a0a0a] rounded-lg overflow-hidden mb-2 shadow-inner flex items-center justify-center">
            ${ratingBadge}
                ${duplicateBadge}
                ${favBadge}
                ${wlBadge}
            <img data-src="${coverUrl}"
                 decoding="async"
                 class="lazy-img w-full h-full object-cover transition duration-500 group-hover:scale-105 z-10 relative"
                 onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden'); this.nextElementSibling.classList.add('flex')">
            
            <div class="absolute inset-0 hidden items-center justify-center bg-emerald-800 z-0"><i class="fa-solid ${f.type === 'video' ? 'fa-film' : (f.type === 'folder' ? 'fa-folder' : 'fa-music')} text-4xl text-white/50"></i></div>
            
            <div class="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition flex flex-col items-center justify-center z-20 gap-2">
                ${selectionMode ? '<i class="fa-regular fa-square-check text-4xl text-white"></i>' : `${movieInfoHoverBtn}<div onclick="${f.type === 'folder' ? "event.stopPropagation(); openFolderPath(this.closest('[data-path]').dataset.path)" : "event.stopPropagation(); playNow(this.closest('[data-path]').dataset.path)"}" class="w-10 h-10 bg-emerald-500 text-black rounded-full flex items-center justify-center shadow-xl hover:scale-110 transition"><i class="fa-solid ${folderIcon}"></i></div>`}
            </div>
            ${progressPct > 0 ? `<div class="krk-video-card-progress"><span style="width:${progressPct}%"></span></div>` : ''}
        </div>
        
        <h3 class="font-bold text-white truncate text-xs mb-0.5 leading-tight flex items-center gap-1">
            ${escapeHtml(cardTitle.title)} ${inPlaylistIcon}
        </h3>
        ${videoInfoCta}
        
        <div class="flex justify-between items-center gap-1.5">
    ${artistOrMetaEl}
    <div class="flex items-center gap-1.5 shrink-0">
        ${voteTag}
        ${genreTag}
    </div>
</div>
        
        ${actionBtns}
    </div>`;
            }

            /* Dentro de la ficha ya se lee la serie: el renglón muestra solo lo propio del capítulo. */
            function episodeRowTitle(f) {
                const full = String(f.title || f.filename || 'Episodio').trim();
                const norm = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
                const names = String(f.path || '').split('/').slice(0, -1).map(p => p.replace(/\s*[\[(]\d{4}[\])]\s*$/, '').trim());
                const hit = names.filter(n => n.length > 2 && norm(full).startsWith(norm(n)))
                    .sort((a, b) => b.length - a.length)[0];
                const after = hit ? full.slice(hit.length) : '';
                if (!hit || (after && /^[\p{L}\p{N}]/u.test(after))) return full;
                const rest = after.replace(/^[\s\-–—._:|]+/, '').trim();
                const code = rest.match(/^S(\d{1,2})\s*E(\d{1,3})[\s\-–—._:|]*(.*)$/i);
                if (code) return code[3].trim() || `Episodio ${Number(code[2])}`;
                return rest || full;
            }

            /* --- EPISODE ROW (Netflix-style para capítulos de series) --- */
            function createEpisodeRow(f, index) {
                const coverUrl = (typeof window.getEpisodeThumbUrl === 'function') ? window.getEpisodeThumbUrl(f) : getCoverUrl(f);
                const fallbackCoverUrl = escapeStr(getCoverUrl(f) || '');
                const duration = f.duration || '';
                const isFavorite = f.rating === 1;
                const favHeart = isFavorite ? `<i class="fa-solid fa-heart text-emerald-400 text-xs ml-2"></i>` : '';
                const isSelected = selectedFiles.has(f.path);

                return `
    <div class="group flex items-center gap-3 sm:gap-4 py-3 px-1 sm:px-3 rounded-xl hover:bg-white/5 transition cursor-pointer border border-transparent hover:border-white/10"
         data-path="${escapeHtml(f.path)}"
         onclick="${selectionMode ? 'event.stopPropagation(); selectRow(this.dataset.path)' : 'playNow(this.dataset.path)'}">
        
        ${selectionMode ? `
        <!-- Checkbox -->
        <div class="w-8 h-8 flex items-center justify-center cursor-pointer rounded hover:bg-white/10 ${isSelected ? 'text-emerald-400' : 'text-zinc-500'}">
            <i class="fa-${isSelected ? 'solid' : 'regular'} fa-check-square text-xl"></i>
        </div>
        ` : ''}
        
        <!-- Número -->
        <span class="text-zinc-600 font-bold text-base sm:text-lg w-5 sm:w-8 text-center shrink-0 group-hover:text-emerald-400 transition">${index}</span>
        
        <!-- Miniatura -->
        <div class="relative w-28 sm:w-36 aspect-video bg-[#0a0a0a] rounded-lg overflow-hidden shrink-0 shadow-md">
            <img data-src="${coverUrl}"
                 decoding="async"
                 class="lazy-img w-full h-full object-cover opacity-80 group-hover:opacity-100 transition"
                 onerror="if(!this.dataset.fb && '${fallbackCoverUrl}'){this.dataset.fb='1';this.src='${fallbackCoverUrl}';}else{this.style.display='none'; this.nextElementSibling.classList.remove('hidden'); this.nextElementSibling.classList.add('flex');}">
            <div class="absolute inset-0 hidden items-center justify-center bg-zinc-900">
                <i class="fa-solid fa-film text-2xl text-zinc-600"></i>
            </div>
            <div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition flex items-center justify-center">
                <div class="w-8 h-8 bg-white text-black rounded-full flex items-center justify-center shadow-lg">
                    <i class="fa-solid fa-play ml-0.5 text-xs"></i>
                </div>
            </div>
        </div>
        
        <!-- Info -->
        <div class="flex-1 min-w-0">
            <h4 class="text-white font-semibold text-sm line-clamp-2 sm:truncate group-hover:text-emerald-400 transition">${escapeHtml(episodeRowTitle(f))}${favHeart}</h4>
            <p class="text-zinc-400 text-xs mt-0.5">${duration}${f.size ? `<span class="hidden sm:inline"> · ${f.size}</span>` : ''}</p>
        </div>
        
        <!-- Compartir capítulo -->
        <button type="button"
                onclick="event.stopPropagation(); if(typeof openShareModal==='function') openShareModal(this.dataset.sharePath);"
                data-share-path="${escapeHtml(f.path)}"
                class="w-8 h-8 flex items-center justify-center text-zinc-500 hover:text-emerald-300 rounded-full hover:bg-emerald-500/15 transition opacity-80 sm:opacity-0 sm:group-hover:opacity-100 shrink-0"
                title="Compartir capítulo">
            <i class="fa-solid fa-share-nodes text-xs"></i>
        </button>

        <!-- Menú -->
        <button onclick="openContextMenu(event, this.dataset.path)"
                data-path="${escapeHtml(f.path)}"
                class="w-8 h-8 -ml-2 sm:ml-0 flex items-center justify-center text-zinc-400 hover:text-white rounded-full hover:bg-white/10 transition sm:opacity-0 sm:group-hover:opacity-100 shrink-0"
                title="Más opciones">
            <i class="fa-solid fa-ellipsis-vertical text-sm"></i>
        </button>
    </div>`;
            }

            function _getAudioQualityMeta(f) {
                if (!f || f.type === 'video' || f.type === 'folder') return null;
                const kbps = Number(f.bitrate_kbps || 0) || (f.bit_rate ? Math.round(Number(f.bit_rate) / 1000) : 0);
                if (!kbps || kbps <= 0) return null;
                const fmt = String(f.file_format || f.audio_codec || '').trim().toUpperCase();
                const isLossless = ['FLAC', 'WAV', 'PCM', 'ALAC'].includes(fmt);
                let badgeClass = 'text-zinc-300 bg-white/5 border-white/10';
                let mobileColor = 'text-zinc-400';
                if (isLossless || kbps >= 256) {
                    badgeClass = 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25';
                    mobileColor = 'text-emerald-300/90';
                } else if (kbps < 160) {
                    badgeClass = 'text-amber-300 bg-amber-500/10 border-amber-500/25';
                    mobileColor = 'text-amber-300/90';
                }
                const label = `${kbps} kbps`;
                const title = fmt ? `${fmt} · ${kbps} kbps` : label;
                return { kbps, fmt, badgeClass, mobileColor, label, title };
            }

            /* --- REEMPLAZAR LA FUNCIÓN createListRow --- */
            function createListRow(f) {
                // 🛡️ VACUNA TOTAL: Usamos encodeURIComponent. 
                // Esto convierte "Guns N' Roses" en "Guns%20N'%20Roses" para que no rompa el HTML.
                const pathEncoded = encodeURIComponent(f.path);

                // Para la imagen, también codificamos cada parte de la ruta
                const coverUrl = getCoverUrl(f);

                const isSel = selectedFiles.has(f.path) ? 'selected border-l-4 border-emerald-500 bg-emerald-900/20' : 'border-l-4 border-transparent';
                const isFavorite = f.rating === 1;

                // 1. GÉNERO (Tu diseño original)
                const genreTag = f.genre ?
                    `<div class="hidden lg:flex items-center mr-6">
            <span class="text-[9px] text-emerald-400 border border-emerald-700/50 bg-emerald-900/30 px-2 py-0.5 rounded-full hover:border-emerald-500 hover:text-emerald-400 transition cursor-default tracking-wide uppercase">
                ${escapeHtml(f.genre)}
            </span>
         </div>` : '';

                // 2. REPRODUCCIONES
                const plays = f.play_count || 0;
                const playsHtml = `
        <div class="hidden md:flex items-center justify-end w-16 text-emerald-500 text-[10px] mr-6 font-mono group-hover:text-emerald-300 opacity-60 group-hover:opacity-100 transition" title="${plays} reproducciones">
            <span class="mr-2">${plays}</span>
            <i class="fa-solid fa-play text-[8px]"></i>
        </div>`;

                // 3. LOGICA PLAYLIST (Botón quitar)
                let pName = null;
                if (typeof currentLibrary !== 'undefined' && currentLibrary.startsWith('playlist:')) {
                    pName = currentLibrary.split(':')[1];
                } else if (typeof filters !== 'undefined' && filters.playlist && filters.playlist !== 'all') {
                    pName = filters.playlist;
                }

                let removeBtn = '';
                if (pName) {
                    // Usamos data-path para pasar la ruta original sin encoding
                    removeBtn = `<button 
            onclick="event.stopPropagation(); quitarDeListaRow(this.dataset.playlist, this.dataset.path, event)" 
            data-playlist="${escapeHtml(pName)}"
            data-path="${escapeHtml(f.path)}"
            class="w-8 h-8 flex items-center justify-center text-emerald-500 hover:text-orange-500 rounded-full hover:bg-white/10 transition" 
            title="Quitar de lista">
            <i class="fa-solid fa-minus text-xs"></i>
        </button>`;
                }

                // ⭐ BOTÓN FAVORITO
                const favBtn = `<button 
        onclick="event.stopPropagation(); toggleCardFavorite(this.dataset.path, true)" 
        data-path="${escapeHtml(f.path)}"
        class="w-8 h-8 flex items-center justify-center rounded-full hover:bg-white/10 transition ${isFavorite ? 'text-emerald-400 drop-shadow-[0_0_6px_rgba(16,185,129,0.6)]' : 'text-zinc-500 hover:text-emerald-400'}" 
        title="${isFavorite ? 'Quitar de favoritos' : 'Añadir a favoritos'}">
        <i class="fa-${isFavorite ? 'solid' : 'regular'} fa-heart text-xs"></i>
    </button>`;

                // 📥 BOTÓN ENCOLAR
                const queueBtn = `<button 
        onclick="event.stopPropagation(); enqueue(this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-8 h-8 flex items-center justify-center text-emerald-400 hover:text-emerald-300 rounded-full hover:bg-white/10 transition" title="Encolar">
        <i class="fa-solid fa-layer-group text-xs"></i>
    </button>`;

                const radioBtn = `
                <button 
                    onclick="event.stopPropagation(); crearRadioArtista(this.dataset.artist)" 
                    data-artist="${escapeHtml(f.artist)}"
                    class="w-8 h-8 flex items-center justify-center text-emerald-400 hover:text-cyan-300 rounded-full hover:bg-white/10 transition" title="Radio del Artista">
                    <i class="fa-solid fa-tower-broadcast text-xs"></i>
                </button>`;

                const isAdminCard = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
                const editBtn = isAdminCard ? `<button 
        onclick="event.stopPropagation(); abrirEditorMasivo(this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-7 h-7 bg-black/75 rounded-full flex items-center justify-center text-white hover:scale-110 hover:text-yellow-400 transition" 
        title="Editar Info">
        <i class="fa-solid fa-pen-to-square text-[10px]"></i>
    </button>` : '';

                const playlistBtn = `
    <button 
        class="text-zinc-500 hover:text-purple-400 transition px-2"
        title="Añadir a Playlist"
        data-path="${escapeHtml(f.path)}"
        onclick="event.stopPropagation(); openPlaylistModal(this.dataset.path)">
        <i class="fa-solid fa-list-ul"></i>
    </button>
    `;

                // 💣 BOTÓN MENÚ ESCRITORIO
                const menuBtn = `<button 
        onclick="openContextSafe(event, this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="w-8 h-8 flex items-center justify-center text-zinc-400 hover:text-white rounded-full hover:bg-white/10 transition pointer-events-auto" 
        title="Más opciones">
        <i class="fa-solid fa-ellipsis-vertical text-sm"></i>
    </button>`;

                // 4. AGRUPAR BOTONES
                const actionBtns = selectionMode ? '' : `
    <div class="hidden md:flex items-center gap-1 opacity-0 group-hover:opacity-100 transition px-2 shrink-0 mr-auto z-20">
        ${favBtn}
        ${queueBtn}
        ${radioBtn}
        ${playlistBtn}
        ${removeBtn}
        ${menuBtn}
    </div>`;

                // 📱 BOTÓN MÓVIL (El importante)
                // Aquí cambiamos md:hidden por lg:hidden para asegurar que se vea en tablets y horizontal
                // Y usamos data-path
                const mobileMenuBtn = `<button 
        onclick="openContextMenu(event, this.dataset.path)" 
        data-path="${escapeHtml(f.path)}"
        class="krk-list-more-btn lg:hidden text-emerald-500 pl-4 py-4 pointer-events-auto z-20 active:scale-125 transition-transform w-12 flex justify-center items-center">
        <i class="fa-solid fa-ellipsis-vertical text-lg"></i>
    </button>`;

                const qMeta = _getAudioQualityMeta(f);
                const qualityDesktopHtml = qMeta
                    ? `<span class="hidden md:inline-flex items-center px-1.5 py-0.5 rounded border font-mono text-[10px] mr-2 shrink-0 ${qMeta.badgeClass}" title="${escapeHtml(qMeta.title)}">${qMeta.label}</span>`
                    : '';

                return `
    <div class="list-row group ${isSel} flex items-center p-2 hover:bg-white/5 rounded-lg mb-1 transition border-b border-white/5 relative cursor-pointer" 
         data-path="${escapeHtml(f.path)}"
         onclick="playNow(this.dataset.path)">
        
        <div class="krk-list-cover relative w-10 h-10 shrink-0 rounded overflow-hidden mr-4 shadow-sm group-hover:shadow-md transition bg-[#0a0a0a]">
            ${isFavorite ? '<div class="absolute top-0 left-0 z-20 w-4 h-4 bg-black/80 rounded-br flex items-center justify-center"><i class="fa-solid fa-heart text-emerald-400 text-[8px] drop-shadow-[0_0_3px_rgba(16,185,129,0.8)]"></i></div>' : ''}
            <img data-src="${coverUrl}"
                 decoding="async"
                 class="lazy-img w-full h-full object-cover relative z-10"
                 onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden'); this.nextElementSibling.classList.add('flex')">
            <div class="absolute inset-0 hidden items-center justify-center bg-emerald-800 z-0">
                <i class="fa-solid ${f.type === 'video' ? 'fa-film' : 'fa-music'} text-white/50 text-xs"></i>
            </div>
            <div class="absolute inset-0 bg-black/40 hidden group-hover:flex items-center justify-center z-20">
                <i class="fa-solid fa-play text-white text-xs"></i>
            </div>
            ${selectionMode ? '<div class="absolute inset-0 bg-emerald-500/80 flex items-center justify-center z-30"><i class="fa-solid fa-check text-white"></i></div>' : ''}
        </div>
        
        <div class="krk-list-track-info flex-1 min-w-0 flex flex-col justify-center mr-4">
            <div class="krk-list-track-title text-gray-200 group-hover:text-white font-medium text-sm leading-tight truncate flex items-center">
                ${escapeHtml(f.title)} ${f.playlists && f.playlists.length > 0 ? '<i class="fa-solid fa-check-circle text-[10px] text-emerald-500 ml-2 opacity-50" title="En playlist"></i>' : ''}
            </div>
            <div class="krk-list-track-meta flex items-center gap-2 min-w-0">
            <div class="krk-list-track-artist text-sm text-zinc-400 truncate cursor-pointer hover:text-purple-400 hover:underline"
     title="Ver información del artista"
     data-artist="${escapeHtml(f.artist)}"
     onclick="event.stopPropagation(); verArtista(this.dataset.artist)">
    ${escapeHtml(f.artist)}
</div>
            <span class="krk-list-duration-mobile hidden text-[11px] text-emerald-400/80 font-mono shrink-0">${escapeHtml(f.duration || (typeof formatTime === 'function' && f.duration_sec ? formatTime(f.duration_sec) : '--:--'))}</span>
            </div>
        </div>

        ${actionBtns}
        ${playsHtml}
        ${genreTag}
        ${qualityDesktopHtml}
        
        <div class="krk-list-duration-desktop text-[11px] font-mono text-emerald-500 w-10 text-right mr-2 group-hover:text-emerald-300">
            ${escapeHtml(f.duration || (typeof formatTime === 'function' && f.duration_sec ? formatTime(f.duration_sec) : '--:--'))}
        </div>
        
        ${mobileMenuBtn}
    </div>`;
            }

            /**
             * `openContextSafe(e, encodedPath)`
             * Abre el menú contextual decodificando de forma segura la ruta del archivo.
             */
            function openContextSafe(e, encodedPath) {
                if (e) {
                    e.preventDefault();
                    e.stopPropagation(); // 🛑 ¡ESTO DETIENE LA REPRODUCCIÓN!
                }
                const path = typeof safeDecodePath === 'function' ? safeDecodePath(encodedPath) : encodedPath;
                openContextMenu(e, path);
            }

            // Reproduce desde el clic principal
            /**
             * `playNowEncoded(encodedPath)`
             * Inicia la reproducción inmediata decodificando una ruta URI-encoded.
             */
            function playNowEncoded(encodedPath) {
                const decoded = typeof safeDecodePath === 'function' ? safeDecodePath(encodedPath) : encodedPath;
                // Si estamos en modo selección, no reproducir
                if (typeof selectionMode !== 'undefined' && selectionMode) {
                    selectRow(decoded);
                    return;
                }
                playNow(decoded);
            }

            // Encolar seguro
            /**
             * `enqueueEncoded(encodedPath)`
             * Encola una pista decodificando su ruta URI-encoded.
             */
            function enqueueEncoded(encodedPath) {
                const decoded = typeof safeDecodePath === 'function' ? safeDecodePath(encodedPath) : encodedPath;
                enqueue(decoded);
            }

/**
 * `verArtista(artistName)`
 * Carga y muestra la página dedicada de discografía de un artista.
 */
async function verArtista(artistName) {
            if (!artistName || artistName === "Desconocido") return;

            // 1. Asegurar vista biblioteca limpia y sin mixes ni hero encima
            audioExploreActive = false;
            const smartMixesEl = document.getElementById('smart-mixes-container');
            if (smartMixesEl) smartMixesEl.classList.add('hidden');
            const mixesEl = document.getElementById('mixes-container');
            if (mixesEl) mixesEl.classList.add('hidden');
            const oldHero = document.getElementById('artist-hero');
            if (oldHero) oldHero.classList.add('hidden');
            const titleMobile = document.getElementById('lib-title-mobile');
            if (titleMobile) titleMobile.innerText = String(artistName || 'Artista');
            const titleDesktop = document.getElementById('lib-title-desktop');
            if (titleDesktop) titleDesktop.innerText = String(artistName || 'Artista');
            if (typeof ver === 'function') {
                const libView = document.getElementById('view-library');
                if (libView && libView.classList.contains('hidden')) ver('library');
            }

            const container = document.getElementById('lib-container') || document.getElementById('library-container');
            if (!container) return console.error("Falta lib-container");

            // Un render pendiente de la búsqueda pisaría esta ficha; y si el usuario sigue navegando
            // mientras responde la API, la ficha ya no debe pintarse.
            clearTimeout(renderTimeout);
            const viewSeq = window.krkBeginView();
            currentView = 'artist';
            window.krkResetSearchInputs();

            // 2. Loader
            container.className = "w-full min-w-0 overflow-x-hidden";
            container.innerHTML = '<div class="flex items-center justify-center h-64"><i class="fa-solid fa-spinner fa-spin text-4xl text-emerald-400"></i></div>';

            const normA = (typeof normalizeText === 'function') ? normalizeText(artistName) : String(artistName).trim().toLowerCase();
            const localTracks = (libData && Array.isArray(libData.files))
                ? libData.files.filter(f => f && f.type === 'audio' && (f.artist === artistName || ((typeof normalizeText === 'function') && normalizeText(f.artist) === normA)))
                : [];

            const firstTrack = localTracks[0];
            const fallbackImg = firstTrack && firstTrack.path
                ? `/caratula/${firstTrack.path.split('/').map(p => encodeURIComponent(p)).join('/')}`
                : '';

            let resApi = null;
            const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
            const timeoutId = ctrl ? setTimeout(() => ctrl.abort(), 5000) : null;
            try {
                const hdrs = (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {};
                const r = await fetch('/api/artist/' + encodeURIComponent(artistName), {
                    signal: ctrl ? ctrl.signal : undefined,
                    headers: hdrs
                });
                if (r.ok) {
                    const parsed = await r.json();
                    if (parsed && !parsed.error) resApi = parsed;
                }
            } catch (e) {
                console.warn("API artista no disponible o lenta, usando fallback local:", e);
            } finally {
                if (timeoutId) clearTimeout(timeoutId);
            }
            if (viewSeq !== window.krkCurrentView()) return;

            const safeArtist = {
                name: (resApi && resApi.name) || artistName,
                image: (resApi && resApi.image) || fallbackImg,
                bio: (resApi && resApi.bio) || '',
                similar: Array.isArray(resApi && resApi.similar) ? resApi.similar : [],
                tags: Array.isArray(resApi && resApi.tags) ? resApi.tags : [],
                followers: Number((resApi && resApi.followers) || 0)
            };

            try {
                renderArtistPage(container, safeArtist, localTracks);
            } catch (err) {
                console.error("Error renderizando página de artista:", err);
                container.innerHTML = `<div class="p-8 text-center text-zinc-400 text-sm">No se pudo mostrar la ficha de ${escapeHtml(String(artistName))}. <button onclick="currentView='library'; renderLib();" class="underline text-emerald-400 ml-2">Volver</button></div>`;
            }
            const mainScroll = document.getElementById('main-scroll');
            if (mainScroll) mainScroll.scrollTop = 0;
        }

        /**
         * `renderArtistPage(container, artist, songs)`
         * Renderiza la cabecera, canciones populares y álbumes agrupados de un artista.
         */
        function renderArtistPage(container, artist, songs) {
            container.className = "w-full min-w-0 overflow-x-hidden animate-fade-in";
            const safeName = String((artist && artist.name) || 'Artista');
            const safeTags = Array.isArray(artist && artist.tags) ? artist.tags : [];
            const safeSimilar = Array.isArray(artist && artist.similar) ? artist.similar : [];
            const safeSongs = Array.isArray(songs) ? songs : [];

            // 1. Lógica de Imagen / Color
            const hash = safeName.split("").reduce((a, b) => {
                a = ((a << 5) - a) + b.charCodeAt(0);
                return a & a;
            }, 0);
            const hue = Math.abs(hash % 360);

            // Si Last.fm manda imagen, la usamos
            const baseGradient = `radial-gradient(120% 140% at 15% 10%, hsla(${hue}, 85%, 55%, 0.55) 0%, transparent 55%),
        radial-gradient(120% 140% at 85% 0%, hsla(${(hue + 40) % 360}, 85%, 50%, 0.45) 0%, transparent 60%),
        linear-gradient(135deg, hsl(${hue}, 45%, 18%) 0%, #09090b 100%)`;

            // 2. Limpieza de Biografía (Súper segura)
            let bioTexto = "Sin biografía disponible.";
            if (artist && artist.bio && artist.bio.length > 5) {
                // Quitamos HTML
                const tempDiv = document.createElement("div");
                tempDiv.innerHTML = artist.bio;
                let textoLimpio = tempDiv.textContent || tempDiv.innerText || "";

                // Quitamos basura de Last.fm
                textoLimpio = textoLimpio.replace("Read more on Last.fm", "")
                    .replace("User-contributed text is available under the Creative Commons By-SA License; additional terms may apply.", "")
                    .replace("Etiquetas ID3 mal asignadas", ""); // Filtro específico que viste antes

                if (textoLimpio.trim()) bioTexto = textoLimpio;
            }

            // 3. HTML (Diseño Final)
            const albums = safeSongs.reduce((acc, song) => {
                const albumName = song.album && song.album.trim() ? song.album : 'Sencillos';
                if (!acc[albumName]) acc[albumName] = [];
                acc[albumName].push(song);
                return acc;
            }, {});
            const albumNames = Object.keys(albums).sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }));
            currentArtistTracks = albumNames.flatMap(album => albums[album]);

            // Imagen del artista
            const artistImg = (artist && artist.image && artist.image.length > 0) ? artist.image : '';
            const avatarHtml = artistImg
                ? `<img src="${artistImg}" class="w-full h-full object-cover" onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden');">
       <div class="hidden absolute inset-0 flex items-center justify-center bg-gradient-to-br from-purple-900 to-zinc-900"><i class="fa-solid fa-user text-5xl text-white/30"></i></div>`
                : `<div class="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-purple-900 to-zinc-900"><i class="fa-solid fa-user text-5xl text-white/30"></i></div>`;

            let html = `
<div class="animate-fade-in pb-32">
    <div class="mb-4 flex items-center gap-3">
        <button onclick="currentView='library'; renderLib()" class="w-10 h-10 rounded-full bg-zinc-800 hover:bg-zinc-700 flex items-center justify-center transition group border border-white/5">
            <i class="fa-solid fa-arrow-left text-zinc-400 group-hover:text-white"></i>
        </button>
        <span class="text-xs font-bold text-zinc-500 uppercase tracking-widest">Volver a la biblioteca</span>
    </div>

    <!-- ====== HERO CARD: Avatar circular + Info ====== -->
    <div class="relative rounded-3xl overflow-hidden shadow-2xl mb-8 border border-white/5"
         style="background: ${baseGradient};">
        
        <div class="relative z-10 flex flex-col md:flex-row items-center md:items-start gap-6 md:gap-8 p-6 md:p-10">
            
            <!-- AVATAR CIRCULAR -->
            <div class="relative w-36 h-36 md:w-44 md:h-44 rounded-full overflow-hidden shrink-0 shadow-[0_0_40px_rgba(0,0,0,0.5)] border-4 border-white/10 group">
                ${avatarHtml}
                <!-- Glow animado -->
                <div class="absolute inset-0 rounded-full ring-2 ring-purple-500/0 group-hover:ring-purple-500/40 transition-all duration-700"></div>
            </div>

            <!-- INFO -->
            <div class="flex-1 min-w-0 text-center md:text-left">
                <h1 class="text-3xl md:text-5xl font-black text-white mb-3 tracking-tight leading-none drop-shadow-[0_4px_12px_rgba(0,0,0,0.5)]">
                    ${escapeHtml(safeName)}
                </h1>

                <!-- Tags -->
                <div class="flex flex-wrap justify-center md:justify-start gap-2 mb-4">
                    ${safeTags.map(tag => `
                        <span class="px-3 py-1 bg-white/10 backdrop-blur-md border border-white/10 rounded-full text-[10px] font-bold text-white uppercase tracking-wider hover:bg-white/20 cursor-default transition">
                            ${escapeHtml(tag)}
                        </span>
                    `).join('')}
                </div>

                <!-- Stats -->
                <div class="flex flex-wrap justify-center md:justify-start gap-4 text-xs font-bold text-zinc-300 mb-4">
                    <span class="flex items-center gap-2"><i class="fa-solid fa-music text-purple-400"></i> ${safeSongs.length} canciones locales</span>
                    <span class="flex items-center gap-2"><i class="fa-solid fa-compact-disc text-emerald-400"></i> ${albumNames.length} álbumes</span>
                    ${Number(artist && artist.followers) > 0 ? `<span class="flex items-center gap-1.5 text-emerald-300"><i class="fa-brands fa-spotify text-emerald-400"></i> ${Number(artist.followers) >= 1e6 ? (Number(artist.followers) / 1e6).toFixed(1) + 'M' : (Number(artist.followers) >= 1e3 ? Math.round(Number(artist.followers) / 1e3) + 'K' : Number(artist.followers))} seguidores</span>` : ''}
                </div>
            </div>
        </div>

        <!-- Botones Play All + Radio del Artista -->
        <div class="absolute top-4 right-4 md:top-6 md:right-6 z-20 flex items-center gap-2">
            <button type="button" data-artist="${escapeHtml(safeName)}"
                    onclick="if(typeof crearRadioArtista === 'function') crearRadioArtista(this.dataset.artist)"
                    title="Radio de este artista"
                    class="h-10 px-3.5 rounded-full bg-black/50 hover:bg-purple-600/80 border border-white/15 text-zinc-100 text-xs font-bold flex items-center gap-1.5 backdrop-blur-md shadow-xl transition-all duration-300">
                <i class="fa-solid fa-tower-broadcast text-purple-300"></i>
                <span class="hidden sm:inline">Radio</span>
            </button>
            <button onclick="if(currentArtistTracks.length){playerQueue = currentArtistTracks.slice(); currentTrackIndex = 0; playTrack(playerQueue[0]);}" 
                    class="w-12 h-12 bg-emerald-500 hover:bg-emerald-400 hover:scale-110 text-black rounded-full flex items-center justify-center shadow-xl transition-all duration-300">
                <i class="fa-solid fa-play ml-0.5 text-lg"></i>
            </button>
        </div>
    </div>

    <!-- ====== CONTENIDO: 2 columnas (Canciones + Panel lateral) ====== -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        <!-- COLUMNA IZQUIERDA: Discografía -->
        <div class="lg:col-span-2 space-y-4">
            <h2 class="text-xl font-bold text-white mb-4 flex items-center gap-2">
                <i class="fa-solid fa-headphones text-purple-400"></i> Discografía local
            </h2>
            <div class="flex flex-col gap-4">
                ${safeSongs.length > 0 ?
                    albumNames.map((album) => {
                        const coverPath = albums[album][0]?.path || '';
                        const coverUrl = coverPath
                            ? `/caratula/${coverPath.split('/').map(p => encodeURIComponent(p)).join('/')}`
                            : '';
                        return `
                        <div class="bg-white/5 rounded-xl border border-white/10">
                            <div class="px-4 py-3 flex items-center justify-between border-b border-white/5">
                                <div class="flex items-center gap-3 min-w-0">
                                    <div class="w-10 h-10 rounded-lg overflow-hidden border border-white/10 bg-zinc-900 shrink-0">
                                        <img src="${coverUrl}" class="w-full h-full object-cover" onerror="this.style.display='none';">
                                    </div>
                                    <h3 class="text-sm font-bold text-white truncate">${escapeHtml(album)}</h3>
                                </div>
                                <span class="text-[10px] text-emerald-400 font-bold">${albums[album].length} pistas</span>
                            </div>
                        <div class="flex flex-col gap-1 p-2">
                            ${albums[album].map((f, i) => createListRowSimple(f, i)).join('')}
                        </div>
                        </div>`;
                    }).join('') :
                    `<div class="p-8 text-center bg-white/5 rounded-xl border border-dashed border-white/10 flex flex-col items-center gap-3">
                        <i class="fa-solid fa-folder-open text-4xl text-zinc-600"></i>
                        <p class="text-zinc-500 text-sm">No tienes archivos locales de este artista.</p>
                     </div>`
                }
            </div>
        </div>

        <!-- COLUMNA DERECHA: Bio + Similares -->
        <div class="space-y-6">
            <div class="bg-[#121212] p-6 rounded-2xl border border-white/5 shadow-lg">
                <h3 class="text-sm font-bold text-white mb-3 border-b border-white/5 pb-2">Biografía</h3>
                <p class="text-zinc-400 text-xs leading-relaxed max-h-72 overflow-y-auto pr-2 scrollbar-thin text-justify whitespace-pre-line">
                    ${escapeHtml(bioTexto)}
                </p>
            </div>

            ${safeSimilar.length > 0 ? `
            <div class="bg-[#121212] p-6 rounded-2xl border border-white/5 shadow-lg">
                <h3 class="text-sm font-bold text-white mb-3 border-b border-white/5 pb-2">Artistas Similares</h3>
                <div class="flex flex-wrap gap-2">
                    ${safeSimilar.map(sim => `
                        <button onclick="verArtista(this.dataset.artist)" 
                                data-artist="${escapeHtml(sim)}"
                                class="px-3 py-1.5 bg-zinc-800 hover:bg-purple-900/50 hover:text-purple-300 hover:border-purple-500/30 border border-white/5 text-zinc-300 text-[10px] font-bold uppercase tracking-wide rounded-lg transition">
                            ${escapeHtml(sim)}
                        </button>
                    `).join('')}
                </div>
            </div>` : ''}
        </div>
    </div>
</div>`;

            container.innerHTML = html;
            if (typeof window.scrollKrakenMainTo === 'function') window.scrollKrakenMainTo(0, 'smooth');
        }

        /**
         * `createListRowSimple(f, i)`
         * Genera una fila simplificada de canción para las vistas de álbumes dentro de la página de artista.
         */
        function createListRowSimple(f, i) {
            const safeTitle = escapeHtml(f.title);
            const safeAlbum = escapeHtml(f.album || 'Sencillo');
            const safePath = escapeHtml(f.path);
            const duration = f.duration || (typeof formatTime === 'function' ? formatTime(f.duration_sec || 0) : '--:--');
            const qMeta = _getAudioQualityMeta(f);
            const qHtml = qMeta
                ? `<span class="hidden md:inline-flex items-center px-1.5 py-0.5 rounded border font-mono text-[10px] mr-3 shrink-0 ${qMeta.badgeClass}" title="${escapeHtml(qMeta.title)}">${qMeta.label}</span>`
                : '';

            return `
<div class="group flex items-center p-3 rounded-lg hover:bg-white/5 transition cursor-pointer border border-transparent hover:border-white/5"
     data-path="${safePath}"
     onclick="playNow(this.dataset.path)">
    
    <div class="w-8 text-center text-zinc-600 text-sm font-mono mr-4 group-hover:text-purple-400">${i + 1}</div>
    
    <div class="flex-1 min-w-0">
        <div class="text-white font-medium truncate group-hover:text-purple-300 transition">${safeTitle}</div>
        <div class="text-xs text-zinc-500 truncate">${safeAlbum}</div>
    </div>

    ${qHtml}
    <div class="text-xs text-zinc-600 font-mono mr-4">${duration}</div>
</div>`;
        }
