/**
 * Kraken Media Server — Dinamic Music & Smart Mixes Intercalados (assets/js/dynamic-music.js)
 * -----------------------------------------------------------------------------------------
 * Mantiene tu biblioteca A–Z intacta e inyecta estantes horizontales dinámicos cada N tarjetas:
 *   1. Semilla diaria determinista (YYYY-MM-DD): cambia cada mañana, estable todo el día.
 *   2. Smart Mixes locales (Recién agregadas, En repetición, Joyas olvidadas,
 *      Mix según hora del día, Sin escuchar y Porque escuchaste a X).
 *   3. Intercalado de estantes ("Interleaved Feed") en Audio Home sin filtros.
 */

(function () {
    'use strict';

    function _esc(str) {
        if (typeof escapeHtml === 'function') return escapeHtml(str);
        return String(str ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    // ---------- 1. SEMILLA DIARIA DETERMINISTA ----------
    function hashSeed(str) {
        let h = 2166136261 >>> 0;
        for (let i = 0; i < str.length; i++) {
            h ^= str.charCodeAt(i);
            h = Math.imul(h, 16777619);
        }
        return h >>> 0;
    }

    function seededShuffle(list, salt = '') {
        const now = new Date(); // día local: en UTC los mixes cambiaban por la tarde
        const day = `${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`;
        let s = hashSeed(`${day}:${salt}`);
        const arr = [...list];
        for (let i = arr.length - 1; i > 0; i--) {
            // mulberry32: los bits bajos del generador anterior se repetían y mezclaba mal
            s = (s + 0x6D2B79F5) >>> 0;
            let r = Math.imul(s ^ (s >>> 15), 1 | s);
            r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
            const j = ((r ^ (r >>> 14)) >>> 0) % (i + 1);
            [arr[i], arr[j]] = [arr[j], arr[i]];
        }
        return arr;
    }

    /** Mix del día: tope de canciones por artista y sin dos seguidas del mismo cuando hay variedad. */
    function pickDailyMix(pool, salt, size = 50) {
        const artistOf = t => String(t.artist || '').trim().toLowerCase();
        const shuffled = seededShuffle(pool, salt);
        const cap = Math.max(3, Math.ceil(size / Math.max(1, new Set(shuffled.map(artistOf)).size)));
        const used = new Map();
        const main = [], rest = [];
        shuffled.forEach(t => {
            const k = artistOf(t), n = used.get(k) || 0;
            if (n < cap && main.length < size) { used.set(k, n + 1); main.push(t); } else rest.push(t);
        });
        const left = main.concat(rest.slice(0, Math.max(0, size - main.length)));
        const out = [];
        while (left.length) {
            const prev = out.length ? artistOf(out[out.length - 1]) : null;
            const i = left.findIndex(t => artistOf(t) !== prev);
            out.push(left.splice(i < 0 ? 0 : i, 1)[0]);
        }
        // Si al final quedaron dos seguidas, se recolocan donde no choquen.
        for (let i = 1; i < out.length; i++) {
            const k = artistOf(out[i]);
            if (k !== artistOf(out[i - 1])) continue;
            const [track] = out.splice(i, 1);
            let at = out.findIndex((t, j) => artistOf(t) !== k && (j === 0 || artistOf(out[j - 1]) !== k));
            if (at < 0) at = i;
            out.splice(at, 0, track);
        }
        return out;
    }

    // ---------- 2. CONTEXTO POR HORA DEL DÍA ----------
    function getTimeOfDayBucket(hour = new Date().getHours()) {
        if (hour >= 5 && hour < 12) {
            return {
                id: 'morning',
                title: 'Arranque de Mañana',
                subtitle: 'Ritmo y novedades para empezar el día',
                genres: ['pop', 'rock', 'indie', 'electronic', 'funk', 'dance'],
            };
        }
        if (hour >= 12 && hour < 20) {
            return {
                id: 'afternoon',
                title: 'Enfoque de Tarde',
                subtitle: 'Tus géneros más escuchados en flujo continuo',
                genres: ['rock', 'alternative', 'hip hop', 'soundtrack', 'ost', 'synthwave'],
            };
        }
        return {
            id: 'night',
            title: 'Sesión Nocturna & Chill',
            subtitle: 'Pistas suaves, acústicas y atmósferas de noche',
            genres: ['chill', 'lo-fi', 'ambient', 'jazz', 'acoustic', 'r&b', 'soul', 'classical'],
        };
    }

    // ---------- 3. GENERADOR DE SMART MIXES + ESTANTES DINÁMICOS ----------
    function buildDynamicMusicShelves(tracks, opts = {}) {
        const nowMs = opts.nowMs || Date.now();
        const DAY_MS = 86400000;
        const favs = opts.favoritesSet || new Set();
        const shelves = [];
        const safeTracks = Array.isArray(tracks) ? tracks : [];

        const getPlays = (t) => Number(t.play_count || t.plays || 0);
        const getLastPlayedMs = (t) => {
            const raw = t.last_played || t.lastPlayed;
            if (!raw) return 0;
            const ts = typeof raw === 'number' ? (raw < 1e12 ? raw * 1000 : raw) : Date.parse(raw);
            return Number.isFinite(ts) ? ts : 0;
        };
        const getAddedMs = (t) => {
            const raw = t.date_added || t.added_at || t.date || t.mtime;
            if (!raw) return 0;
            const ts = typeof raw === 'number' ? (raw < 1e12 ? raw * 1000 : raw) : Date.parse(raw);
            return Number.isFinite(ts) ? ts : 0;
        };

        // Estante A: Recién agregados
        const recent = [...safeTracks]
            .filter(t => getAddedMs(t) > 0)
            .sort((a, b) => getAddedMs(b) - getAddedMs(a))
            .slice(0, 16);
        if (recent.length >= 4) {
            shelves.push({
                id: 'recent_added',
                eyebrow: 'NOVEDADES EN TU DISCO',
                title: 'Recién agregadas',
                accent: '#10b981',
                items: recent,
            });
        }

        // Estante B: En repetición (últimos 35 días)
        const onRepeat = [...safeTracks]
            .filter(t => getPlays(t) >= 2 && getLastPlayedMs(t) > 0 && (nowMs - getLastPlayedMs(t)) <= 35 * DAY_MS)
            .sort((a, b) => getPlays(b) - getPlays(a))
            .slice(0, 16);
        if (onRepeat.length >= 4) {
            shelves.push({
                id: 'on_repeat',
                eyebrow: 'TU OBSESIÓN ACTUAL',
                title: 'En repetición',
                accent: '#34d399',
                items: onRepeat,
            });
        }

        // Estante C: Joyas olvidadas (favoritas o muy sonadas con >60 días sin reproducirse)
        const forgotten = seededShuffle(
            safeTracks.filter(t => {
                const isLoved = favs.has(t.path) || Boolean(t.is_favorite) || Number(t.rating) === 1 || getPlays(t) >= 4;
                const last = getLastPlayedMs(t);
                return isLoved && last > 0 && (nowMs - last) >= 60 * DAY_MS;
            }),
            'forgotten'
        ).slice(0, 16);
        if (forgotten.length >= 4) {
            shelves.push({
                id: 'forgotten_gems',
                eyebrow: 'CÁPSULA DEL TIEMPO',
                title: 'Hace mucho que no escuchas',
                accent: '#f59e0b',
                items: forgotten,
            });
        }

        // Estante D: Mix según hora del día
        const bucket = getTimeOfDayBucket();
        const moodPool = seededShuffle(
            safeTracks.filter(t => {
                const g = String(t.genre || '').toLowerCase();
                return bucket.genres.some(k => g.includes(k));
            }),
            `mood:${bucket.id}`
        ).slice(0, 16);
        if (moodPool.length >= 4) {
            shelves.push({
                id: `mood_${bucket.id}`,
                eyebrow: 'SEGÚN LA HORA',
                title: bucket.title,
                subtitle: bucket.subtitle,
                accent: '#38bdf8',
                items: moodPool,
            });
        }

        // Estante E: Bóveda sin abrir (play_count === 0 con semilla diaria)
        const unplayed = seededShuffle(
            safeTracks.filter(t => getPlays(t) === 0),
            'unplayed_daily'
        ).slice(0, 16);
        if (unplayed.length >= 4) {
            shelves.push({
                id: 'unplayed_vault',
                eyebrow: 'DESCUBRIMIENTO DIARIO',
                title: 'En tu biblioteca, aún sin escuchar',
                accent: '#a855f7',
                items: unplayed,
            });
        }

        // Estante F: Porque escuchaste a [Artista reciente]
        const latestPlayed = [...safeTracks]
            .filter(t => getLastPlayedMs(t) > 0 && t.artist && String(t.artist).toLowerCase() !== 'desconocido')
            .sort((a, b) => getLastPlayedMs(b) - getLastPlayedMs(a))[0];

        if (latestPlayed) {
            const targetGenre = String(latestPlayed.genre || '').toLowerCase().split(',')[0].trim();
            const anchorArtist = String(latestPlayed.artist).trim();
            if (targetGenre) {
                const related = seededShuffle(
                    safeTracks.filter(t =>
                        String(t.genre || '').toLowerCase().includes(targetGenre) &&
                        String(t.artist || '').trim().toLowerCase() !== anchorArtist.toLowerCase()
                    ),
                    `because:${anchorArtist}`
                ).slice(0, 16);
                if (related.length >= 4) {
                    shelves.push({
                        id: 'because_you_listened',
                        eyebrow: 'AFINIDAD LOCAL',
                        title: `Porque escuchaste a ${anchorArtist}`,
                        accent: '#ec4899',
                        items: related,
                    });
                }
            }
        }

        return shelves;
    }

    // ---------- 4. INTERCALADO DE FILAS EN EL GRID ESTÁTICO A–Z ----------
    function buildInterleavedMusicFeed(staticTracks, dynamicShelves, options = {}) {
        const chunkSize = options.chunkSize || 20;
        const leadShelvesCount = options.leadShelvesCount ?? 1;
        const feed = [];
        const shelves = Array.isArray(dynamicShelves) ? dynamicShelves : [];
        const list = Array.isArray(staticTracks) ? staticTracks : [];

        const leadShelves = shelves.slice(0, leadShelvesCount);
        const inlineShelves = shelves.slice(leadShelvesCount);

        leadShelves.forEach(shelf => feed.push({ type: 'shelf', shelf }));

        let shelfIdx = 0;
        for (let i = 0; i < list.length; i += chunkSize) {
            const slice = list.slice(i, i + chunkSize);
            feed.push({
                type: 'grid_chunk',
                startIndex: i,
                items: slice,
            });

            if (shelfIdx < inlineShelves.length && (i + chunkSize) < list.length) {
                feed.push({
                    type: 'shelf',
                    shelf: inlineShelves[shelfIdx],
                });
                shelfIdx++;
            }
        }

        return feed;
    }

    // ---------- 5. CÍRCULOS DE ARTISTAS Y RADIOS DIARIAS ----------
    const _IGNORED_ARTISTS = new Set(['', 'desconocido', 'unknown', 'various artists', 'varios artistas', 'va']);

    function buildArtistCircles(tracks, opts = {}) {
        const limit = opts.limit || 14;
        const safeTracks = Array.isArray(tracks) ? tracks : [];
        const artistMap = new Map();
        for (let i = 0; i < safeTracks.length; i++) {
            const t = safeTracks[i];
            if (!t) continue;
            const rawName = String(t.artist || '').trim();
            const key = rawName.toLowerCase();
            if (_IGNORED_ARTISTS.has(key)) continue;
            let entry = artistMap.get(key);
            if (!entry) {
                entry = { name: rawName, count: 0, plays: 0, liked: false, coverTrack: t };
                artistMap.set(key, entry);
            }
            entry.count += 1;
            entry.plays += Number(t.play_count || t.plays || 0);
            if (Number(t.rating) === 1 || t.is_favorite) entry.liked = true;
        }

        const pool = Array.from(artistMap.values()).filter(a => a.count >= 2);
        const topFavorite = pool
            .filter(a => a.liked || a.plays >= 2)
            .sort((a, b) => (b.plays - a.plays) || (b.count - a.count))
            .slice(0, Math.ceil(limit / 2));

        const topKeys = new Set(topFavorite.map(a => a.name.toLowerCase()));
        const discovery = seededShuffle(
            pool.filter(a => !topKeys.has(a.name.toLowerCase())),
            'artist_circles'
        ).slice(0, limit - topFavorite.length);

        return [...topFavorite, ...discovery].slice(0, limit);
    }

    function renderArtistCirclesHtml(artists, renderCardCoverFn) {
        if (!Array.isArray(artists) || artists.length < 2) return '';
        const circles = artists.map(a => {
            const cover = renderCardCoverFn ? renderCardCoverFn(a.coverTrack) : '/static/default_cover.jpg';
            const escName = _esc(a.name);
            return `
                <div class="flex-none w-[78px] sm:w-28 flex flex-col items-center text-center group cursor-pointer"
                     data-artist="${escName}"
                     onclick="if(typeof verArtista==='function') verArtista(this.dataset.artist)">
                    <div class="relative w-[72px] h-[72px] sm:w-24 sm:h-24 rounded-full overflow-hidden mb-1.5 border-2 border-white/10 group-hover:border-emerald-400/70 shadow-lg bg-zinc-900 transition">
                        <img src="${_esc(cover)}" loading="lazy" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" alt="" onerror="this.src='/static/default_cover.jpg'" />
                        <button type="button" data-artist="${escName}"
                            onclick="event.stopPropagation(); if(typeof crearRadioArtista==='function') crearRadioArtista(this.dataset.artist);"
                            title="Radio de ${escName}"
                            class="absolute right-1 bottom-1 w-6 h-6 sm:w-7 sm:h-7 rounded-full bg-emerald-500 text-black flex items-center justify-center shadow-lg opacity-0 group-hover:opacity-100 transition">
                            <i class="fa-solid fa-radio text-[9px] sm:text-[10px]"></i>
                        </button>
                    </div>
                    <div class="text-[11px] sm:text-xs font-bold text-white truncate w-full">${escName}</div>
                    <div class="text-[10px] text-zinc-500 truncate w-full">${a.count} canciones</div>
                </div>`;
        }).join('');

        return `
            <section class="col-span-full my-0 md:my-2 p-0 md:p-4 rounded-none md:rounded-2xl krk-dynamic-shelf" data-dynamic-shelf="artist_circles">
                <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5 md:px-0">
                    <div>
                        <div class="text-[9px] md:text-[10px] font-black uppercase tracking-[0.2em] text-emerald-400">ARTISTAS EN TU BÓVEDA</div>
                        <h3 class="text-sm sm:text-base md:text-lg font-extrabold text-white leading-tight">Tus artistas del día</h3>
                    </div>
                </div>
                <div class="flex gap-2.5 md:gap-4 overflow-x-auto no-scrollbar pb-1">${circles}</div>
            </section>`;
    }

    function buildDailyArtistRadios(tracks, opts = {}) {
        const limit = opts.limit || 8;
        const safeTracks = Array.isArray(tracks) ? tracks : [];
        const artistMap = new Map();
        for (let i = 0; i < safeTracks.length; i++) {
            const t = safeTracks[i];
            if (!t) continue;
            const rawName = String(t.artist || '').trim();
            const key = rawName.toLowerCase();
            if (_IGNORED_ARTISTS.has(key)) continue;
            let entry = artistMap.get(key);
            if (!entry) {
                entry = {
                    name: rawName,
                    genre: String(t.genre || '').trim(),
                    count: 0,
                    coverTrack: t,
                };
                artistMap.set(key, entry);
            }
            entry.count += 1;
        }
        const pool = Array.from(artistMap.values()).filter(a => a.count >= 2);
        return seededShuffle(pool, 'daily_artist_radios').slice(0, limit);
    }

    function renderDailyArtistRadiosHtml(radios, renderCardCoverFn) {
        if (!Array.isArray(radios) || radios.length < 2) return '';
        const palettes = [
            'from-emerald-600/25 border-emerald-500/35',
            'from-cyan-600/25 border-cyan-500/35',
            'from-violet-600/25 border-violet-500/35',
            'from-amber-600/25 border-amber-500/35',
            'from-rose-600/25 border-rose-500/35',
        ];
        const cards = radios.map((r, idx) => {
            const cover = renderCardCoverFn ? renderCardCoverFn(r.coverTrack) : '/static/default_cover.jpg';
            const escName = _esc(r.name);
            const pal = palettes[idx % palettes.length];
            const genreBadge = r.genre ? _esc(r.genre.split(',')[0].trim()) : 'Mix inteligente';
            return `
                <div class="flex-none w-40 sm:w-48 p-2.5 md:p-3 rounded-xl md:rounded-2xl bg-gradient-to-br ${pal} to-black/70 border hover:scale-[1.02] transition cursor-pointer group"
                     data-artist="${escName}"
                     onclick="if(typeof crearRadioArtista==='function') crearRadioArtista(this.dataset.artist)">
                    <div class="flex items-center gap-2.5 mb-1.5 md:mb-2">
                        <img src="${_esc(cover)}" loading="lazy" class="w-10 h-10 md:w-12 md:h-12 rounded-lg md:rounded-xl object-cover border border-white/15 shrink-0 bg-zinc-900" alt="" onerror="this.src='/static/default_cover.jpg'" />
                        <div class="min-w-0 flex-1">
                            <div class="text-[9px] font-black uppercase tracking-wider text-emerald-300">Radio diaria</div>
                            <div class="text-xs font-extrabold text-white truncate">${escName}</div>
                        </div>
                    </div>
                    <div class="flex items-center justify-between text-[10px] text-zinc-400">
                        <span class="truncate">${genreBadge}</span>
                        <span class="w-6 h-6 md:w-7 md:h-7 rounded-full bg-emerald-500 text-black flex items-center justify-center shrink-0 shadow">
                            <i class="fa-solid fa-play text-[9px] md:text-[10px] ml-0.5"></i>
                        </span>
                    </div>
                </div>`;
        }).join('');

        return `
            <section class="col-span-full my-0 md:my-2 p-0 md:p-4 rounded-none md:rounded-2xl krk-dynamic-shelf" data-dynamic-shelf="daily_radios">
                <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5 md:px-0">
                    <div>
                        <div class="text-[9px] md:text-[10px] font-black uppercase tracking-[0.2em] text-cyan-400">MEZCLAS INFINITAS DE HOY</div>
                        <h3 class="text-sm sm:text-base md:text-lg font-extrabold text-white leading-tight">Estaciones de Radio por Artista</h3>
                    </div>
                </div>
                <div class="flex gap-2 md:gap-3 overflow-x-auto no-scrollbar pb-1">${cards}</div>
            </section>`;
    }

    function renderAudioHomeHubHtml(shelves, artists, radios, renderCardCoverFn) {
        const list = Array.isArray(shelves) ? shelves : [];
        const firstShelf = list.length > 0 ? renderInlineShelfHtml(list[0], renderCardCoverFn) : '';
        const circlesHtml = renderArtistCirclesHtml(artists, renderCardCoverFn);
        const radiosHtml = renderDailyArtistRadiosHtml(radios, renderCardCoverFn);
        const restShelvesHtml = list.slice(1).map(s => renderInlineShelfHtml(s, renderCardCoverFn)).join('');

        return `
            <div id="krk-home-podcasts-slot" class="col-span-full hidden"></div>
            ${firstShelf}
            ${circlesHtml}
            ${radiosHtml}
            <div id="krk-home-seasonal-music-slot" class="col-span-full hidden"></div>
            ${restShelvesHtml}
        `;
    }

    window.hydrateAudioHomeAsyncSlots = async function (renderCardCoverFn) {
        const headers = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
            ? window.krakenAuth.headers()
            : {};

        // 1. Podcasts en curso / suscripciones (solo si el usuario tiene)
        const podSlot = document.getElementById('krk-home-podcasts-slot');
        if (podSlot && navigator.onLine) {
            try {
                const r = await fetch('/api/podcasts/subscriptions', { cache: 'no-store', headers });
                if (r.ok) {
                    const data = await r.json();
                    const cont = Array.isArray(data && data.continue_listening) ? data.continue_listening : [];
                    const subs = Array.isArray(data && data.subscriptions) ? data.subscriptions : [];
                    if ((cont.length > 0 || subs.length > 0) && podSlot.isConnected) {
                        const cardsHtml = (cont.length > 0 ? cont.slice(0, 8).map(ep => `
                            <div class="flex-none w-56 p-3 rounded-2xl bg-white/[0.04] hover:bg-white/[0.08] border border-white/10 hover:border-cyan-400/50 transition cursor-pointer flex items-center gap-3"
                                 data-feed-url="${_esc(ep.feed_url || '')}"
                                 onclick="if(typeof openPodcastFeed==='function') openPodcastFeed(this.dataset.feedUrl)">
                                <img src="${_esc(ep.artwork_url || '/static/default_cover.jpg')}" loading="lazy" class="w-12 h-12 rounded-xl object-cover bg-zinc-900 shrink-0" alt="" onerror="this.src='/static/default_cover.jpg'" />
                                <div class="min-w-0 flex-1">
                                    <div class="text-[9px] font-black uppercase tracking-wider text-cyan-400">Seguir escuchando</div>
                                    <div class="text-xs font-bold text-white truncate">${_esc(ep.episode_title || 'Episodio')}</div>
                                </div>
                            </div>`) : subs.slice(0, 10).map(s => `
                            <div class="flex-none w-44 p-2.5 rounded-2xl bg-white/[0.04] hover:bg-white/[0.08] border border-white/10 hover:border-cyan-400/50 transition cursor-pointer"
                                 data-feed-url="${_esc(s.feed_url || '')}"
                                 onclick="if(typeof openPodcastFeed==='function') openPodcastFeed(this.dataset.feedUrl)">
                                <img src="${_esc(s.artwork_url || '/static/default_cover.jpg')}" loading="lazy" class="w-full aspect-square rounded-xl object-cover mb-2 bg-zinc-900" alt="" onerror="this.src='/static/default_cover.jpg'" />
                                <div class="text-xs font-bold text-white truncate">${_esc(s.title || 'Podcast')}</div>
                                <div class="text-[10px] text-zinc-400 truncate">${_esc(s.author || 'RSS')}</div>
                            </div>`)).join('');

                        podSlot.innerHTML = `
                            <section class="my-0 md:my-2 p-0 md:p-4 rounded-none md:rounded-2xl krk-dynamic-shelf">
                                <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5 md:px-0">
                                    <div>
                                        <div class="text-[9px] md:text-[10px] font-black uppercase tracking-[0.2em] text-cyan-400">PODCASTS</div>
                                        <h3 class="text-sm sm:text-base md:text-lg font-extrabold text-white leading-tight">Tus Podcasts</h3>
                                    </div>
                                    <button type="button" onclick="if(typeof selectAudioVaultPill==='function') selectAudioVaultPill('podcasts')"
                                        class="text-xs font-bold text-cyan-300 hover:text-white transition">Ver todo →</button>
                                </div>
                                <div class="flex gap-2 md:gap-3 overflow-x-auto no-scrollbar pb-1">${cardsHtml}</div>
                            </section>`;
                        podSlot.classList.remove('hidden');
                    }
                }
            } catch (_) {}
        }

        // 2. Banda sonora de temporada (si no está en 'off' y hay pistas)
        const seaSlot = document.getElementById('krk-home-seasonal-music-slot');
        if (seaSlot && navigator.onLine) {
            let pref = 'auto';
            try { pref = localStorage.getItem('kraken_seasonal') || 'auto'; } catch (_) {}
            if (pref !== 'off') {
                try {
                    const r = await fetch(`/api/seasonal/rows?season=${encodeURIComponent(pref)}`, { cache: 'no-store', headers });
                    if (r.ok) {
                        const data = await r.json();
                        const row = data && data.music_row;
                        if (data && data.ok && row && Array.isArray(row.items) && row.items.length >= 2 && seaSlot.isConnected) {
                            const filesByPath = new Map(
                                (window.libData && Array.isArray(window.libData.files) ? window.libData.files : [])
                                    .map(f => [f.path, f])
                            );
                            const resolvedItems = row.items.map(it => {
                                const p = it.rel_path || it.path;
                                return filesByPath.get(p) || { ...it, type: 'audio', path: p };
                            });
                            const shelf = {
                                id: 'seasonal_music',
                                eyebrow: 'BANDA SONORA DE TEMPORADA',
                                title: row.title || 'Especial de Temporada',
                                accent: '#38bdf8',
                                items: resolvedItems,
                            };
                            window._dynamicMusicShelvesMap = window._dynamicMusicShelvesMap || {};
                            window._dynamicMusicShelvesMap[shelf.id] = shelf;
                            seaSlot.innerHTML = renderInlineShelfHtml(shelf, renderCardCoverFn);
                            seaSlot.classList.remove('hidden');
                        }
                    }
                } catch (_) {}
            }
        }
    };

    // ---------- 6. RENDERIZADOR HTML DE FILA HORIZONTAL INTERCALADA ----------
    function renderInlineShelfHtml(shelf, renderCardCoverFn) {
        if (!shelf || !Array.isArray(shelf.items) || !shelf.items.length) return '';
        const shelfId = _esc(shelf.id || 'mix');
        const cardsHtml = shelf.items.map((t, idx) => {
            const cover = renderCardCoverFn ? renderCardCoverFn(t) : '/static/default_cover.jpg';
            const title = _esc(t.title || 'Sin título');
            const artist = _esc(t.artist || 'Desconocido');
            return `
                <div class="flex-none w-[110px] sm:w-36 md:w-40 p-1.5 sm:p-2 rounded-xl md:rounded-2xl bg-white/[0.035] hover:bg-white/[0.08] border border-white/10 hover:border-emerald-500/40 transition cursor-pointer group"
                     data-shelf-id="${shelfId}" data-track-idx="${idx}"
                     onclick="window.playDynamicMusicShelf && window.playDynamicMusicShelf(this.dataset.shelfId, Number(this.dataset.trackIdx || 0))">
                    <div class="relative w-full aspect-square rounded-lg md:rounded-xl overflow-hidden mb-1.5 bg-black/50">
                        <img src="${_esc(cover)}" loading="lazy" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" alt="" onerror="this.src='/static/default_cover.jpg'" />
                        <div class="absolute right-1.5 bottom-1.5 w-7 h-7 md:w-8 md:h-8 rounded-full bg-emerald-500 text-black flex items-center justify-center shadow-lg opacity-0 group-hover:opacity-100 transition">
                            <i class="fa-solid fa-play text-[10px] md:text-[11px] ml-0.5"></i>
                        </div>
                    </div>
                    <div class="text-[11px] sm:text-xs font-bold text-white truncate">${title}</div>
                    <div class="text-[10px] sm:text-[11px] text-zinc-400 truncate">${artist}</div>
                </div>`;
        }).join('');

        return `
            <section class="col-span-full my-0 md:my-2 p-0 md:p-4 rounded-none md:rounded-2xl krk-dynamic-shelf" data-dynamic-shelf="${shelfId}">
                <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5 md:px-0">
                    <div class="min-w-0">
                        <div class="text-[9px] md:text-[10px] font-black uppercase tracking-[0.2em]" style="color:${_esc(shelf.accent || '#10b981')}">${_esc(shelf.eyebrow || 'RECOMENDADO')}</div>
                        <h3 class="text-sm sm:text-base md:text-lg font-extrabold text-white truncate leading-tight">${_esc(shelf.title || 'Smart Mix')}</h3>
                    </div>
                    <button type="button" data-play-shelf="${shelfId}"
                        onclick="window.playDynamicMusicShelf && window.playDynamicMusicShelf(this.dataset.playShelf, 0)"
                        class="shrink-0 px-2.5 sm:px-3.5 py-1 sm:py-1.5 rounded-full bg-emerald-500 hover:bg-emerald-400 text-black text-[11px] sm:text-xs font-extrabold transition flex items-center gap-1.5">
                        <i class="fa-solid fa-play text-[9px] sm:text-[10px]"></i>
                        <span>Reproducir</span>
                    </button>
                </div>
                <div class="flex gap-2 md:gap-3 overflow-x-auto no-scrollbar pb-1">${cardsHtml}</div>
            </section>`;
    }

    window.playDynamicMusicShelf = function (shelfId, startIdx = 0) {
        const store = window._dynamicMusicShelvesMap || {};
        const shelf = store[shelfId];
        if (!shelf || !Array.isArray(shelf.items) || !shelf.items.length) return;
        const safeIdx = Math.max(0, Math.min(Number(startIdx || 0), shelf.items.length - 1));
        if (typeof playerQueue !== 'undefined') {
            playerQueue = shelf.items.slice();
            currentTrackIndex = safeIdx;
            document.querySelectorAll('#queue-count, #queue-count-mobile').forEach(badge => {
                badge.innerText = playerQueue.length;
                badge.classList.remove('hidden');
            });
            if (typeof playMediaItem === 'function') {
                playMediaItem(playerQueue[safeIdx]);
            } else if (typeof playTrack === 'function') {
                playTrack(playerQueue[safeIdx]);
            }
        }
    };

    window.KrakenDynamicMusic = {
        seededShuffle,
        pickDailyMix,
        getTimeOfDayBucket,
        buildDynamicMusicShelves,
        buildInterleavedMusicFeed,
        buildArtistCircles,
        renderArtistCirclesHtml,
        buildDailyArtistRadios,
        renderDailyArtistRadiosHtml,
        renderAudioHomeHubHtml,
        renderInlineShelfHtml,
    };
})();
