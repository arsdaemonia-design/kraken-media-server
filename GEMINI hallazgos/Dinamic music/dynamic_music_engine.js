/**
 * Kraken Media Server — Dinamic Music & Smart Mixes Intercalados (Muestra)
 * ------------------------------------------------------------------------
 * Resuelve la sensación de "biblioteca estática A–Z" combinando:
 *   1. Semilla diaria determinista (YYYY-MM-DD): cambia cada mañana, estable todo el día.
 *   2. Smart Mixes dinámicos 100% locales (En repetición, Joyas olvidadas,
 *      Sin descubrir, Recién agregados, Porque escuchaste a X, y Mix según hora).
 *   3. Intercalado de estantes ("Interleaved Feed"): mientras haces scroll por tu
 *      grid A–Z normal, cada N tarjetas se inserta una fila horizontal de
 *      recomendaciones distintas para que siempre descubras algo sin perder el A–Z.
 */

(function () {
    'use strict';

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
        const day = new Date().toISOString().slice(0, 10); // YYYY-MM-DD
        let s = hashSeed(`${day}:${salt}`);
        const arr = [...list];
        for (let i = arr.length - 1; i > 0; i--) {
            s = (Math.imul(1664525, s) + 1013904223) >>> 0;
            const j = s % (i + 1);
            [arr[i], arr[j]] = [arr[j], arr[i]];
        }
        return arr;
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
    /**
     * @param {Array<Object>} tracks - Lista de pistas de audio de Kraken (libData.files filtrado a audio)
     * @param {Object} opts - { favoritesSet, historyMap, nowMs }
     */
    function buildDynamicMusicShelves(tracks, opts = {}) {
        const nowMs = opts.nowMs || Date.now();
        const DAY_MS = 86400000;
        const favs = opts.favoritesSet || new Set();
        const shelves = [];

        const getPlays = (t) => Number(t.play_count || t.plays || 0);
        const getLastPlayedMs = (t) => {
            const raw = t.last_played || t.lastPlayed;
            if (!raw) return 0;
            const ts = typeof raw === 'number' ? raw : Date.parse(raw);
            return Number.isFinite(ts) ? ts : 0;
        };
        const getAddedMs = (t) => {
            const raw = t.date_added || t.added_at || t.mtime;
            if (!raw) return 0;
            const ts = typeof raw === 'number' ? (raw < 1e12 ? raw * 1000 : raw) : Date.parse(raw);
            return Number.isFinite(ts) ? ts : 0;
        };

        // Estante A: Recién agregados
        const recent = [...tracks]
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

        // Estante B: En repetición (más sonadas recientemente)
        const onRepeat = [...tracks]
            .filter(t => getPlays(t) >= 2 && (nowMs - getLastPlayedMs(t)) <= 35 * DAY_MS)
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

        // Estante C: Joyas olvidadas (favoritos o muy sonadas con >60 días sin reproducirse)
        const forgotten = seededShuffle(
            tracks.filter(t => {
                const isLoved = favs.has(t.path) || t.is_favorite || getPlays(t) >= 4;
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
            tracks.filter(t => {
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
            tracks.filter(t => getPlays(t) === 0),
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
        const latestPlayed = [...tracks]
            .filter(t => getLastPlayedMs(t) > 0 && t.artist)
            .sort((a, b) => getLastPlayedMs(b) - getLastPlayedMs(a))[0];

        if (latestPlayed) {
            const targetGenre = String(latestPlayed.genre || '').toLowerCase().split(',')[0].trim();
            const anchorArtist = String(latestPlayed.artist).trim();
            if (targetGenre) {
                const related = seededShuffle(
                    tracks.filter(t =>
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
    /**
     * Toma tu lista estática A–Z y la convierte en bloques intercalados:
     *   [ Bloque de 20 tarjetas A–Z ]
     *   [ Estante horizontal dinámico #1 ]
     *   [ Bloque de 20 tarjetas A–Z ]
     *   [ Estante horizontal dinámico #2 ]
     *   ...
     *
     * Así el usuario conserva su navegación A–Z intacta, pero mientras scrollea
     * van apareciendo recomendaciones frescas y reproducibles con 1 clic.
     */
    function buildInterleavedMusicFeed(staticTracks, dynamicShelves, options = {}) {
        const chunkSize = options.chunkSize || 20; // Cada cuántas tarjetas A–Z inyectar una fila dinámica
        const leadShelvesCount = options.leadShelvesCount ?? 1; // Estantes arriba del todo antes de la A
        const feed = [];

        // 1) Estante principal arriba (p. ej. Recién agregadas o Mix de la hora)
        const leadShelves = dynamicShelves.slice(0, leadShelvesCount);
        const inlineShelves = dynamicShelves.slice(leadShelvesCount);

        leadShelves.forEach(shelf => feed.push({ type: 'shelf', shelf }));

        // 2) Bloques del catálogo estático A–Z con filas intercaladas al scrollear
        let shelfIdx = 0;
        for (let i = 0; i < staticTracks.length; i += chunkSize) {
            const slice = staticTracks.slice(i, i + chunkSize);
            feed.push({
                type: 'grid_chunk',
                startIndex: i,
                items: slice,
            });

            if (shelfIdx < inlineShelves.length && (i + chunkSize) < staticTracks.length) {
                feed.push({
                    type: 'shelf',
                    shelf: inlineShelves[shelfIdx],
                });
                shelfIdx++;
            }
        }

        return feed;
    }

    // ---------- 5. RENDERIZADOR HTML DE FILA HORIZONTAL INTERCALADA ----------
    function renderInlineShelfHtml(shelf, renderCardCoverFn) {
        const cardsHtml = shelf.items.map((t, idx) => {
            const cover = renderCardCoverFn ? renderCardCoverFn(t) : '/static/default_cover.jpg';
            const title = (t.title || 'Sin título').replace(/</g, '&lt;');
            const artist = (t.artist || 'Desconocido').replace(/</g, '&lt;');
            return `
                <div class="flex-none w-36 sm:w-40 p-2.5 rounded-2xl bg-white/[0.035] hover:bg-white/[0.08] border border-white/10 hover:border-emerald-500/40 transition cursor-pointer group"
                     data-shelf-id="${shelf.id}" data-track-idx="${idx}">
                    <div class="relative w-full aspect-square rounded-xl overflow-hidden mb-2 bg-black/50">
                        <img src="${cover}" loading="lazy" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" />
                    </div>
                    <div class="text-xs font-bold text-white truncate">${title}</div>
                    <div class="text-[11px] text-zinc-400 truncate">${artist}</div>
                </div>`;
        }).join('');

        return `
            <section class="my-6 p-4 rounded-2xl bg-gradient-to-r from-white/[0.04] to-transparent border border-white/10">
                <div class="flex items-center justify-between gap-2 mb-3">
                    <div>
                        <div class="text-[10px] font-black uppercase tracking-[0.2em]" style="color:${shelf.accent || '#10b981'}">${shelf.eyebrow || 'RECOMENDADO'}</div>
                        <h3 class="text-base sm:text-lg font-extrabold text-white">${shelf.title}</h3>
                    </div>
                    <button type="button" data-play-shelf="${shelf.id}"
                        class="px-3.5 py-1.5 rounded-full bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-extrabold transition">
                        ▶ Reproducir mix
                    </button>
                </div>
                <div class="flex gap-3 overflow-x-auto no-scrollbar pb-1">${cardsHtml}</div>
            </section>`;
    }

    // Exportar API para pruebas o futura integración en assets/js/library-render.js
    window.KrakenDynamicMusic = {
        seededShuffle,
        getTimeOfDayBucket,
        buildDynamicMusicShelves,
        buildInterleavedMusicFeed,
        renderInlineShelfHtml,
    };
})();
