/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — podcasts.js
 * Buscador Apple Podcasts/iTunes, lector RSS en vivo, suscripciones y cola de episodios.
 * ============================================================================
 */
(function () {
    'use strict';

    const _podState = {
        loadedSubs: false,
        subscriptions: [],
        continueListening: [],
        activeFeed: null,
        activeFeedUrl: '',
        activeRecommended: [],
        activeSearchResults: null,
        activeSearchLabel: '',
        homeTopCharts: [],
        loadedHomeCharts: false,
        loading: false,
        lastQuery: ''
    };

    const _DISCOVERY_TILES = [
        { key: 'continue', label: 'Seguir escuchando', icon: 'fa-play-circle', from: 'from-emerald-600/25', to: 'to-black', border: 'border-emerald-500/45', iconCls: 'text-emerald-400' },
        { key: 'top_mx', label: 'Top México', icon: 'fa-fire', from: 'from-orange-500/20', to: 'to-red-900/10', border: 'border-orange-500/35', iconCls: 'text-orange-400' },
        { key: 'terror', label: 'Terror y Misterio', icon: 'fa-ghost', from: 'from-purple-600/20', to: 'to-black', border: 'border-purple-500/35', iconCls: 'text-purple-400' },
        { key: 'comedia', label: 'Comedia', icon: 'fa-face-laugh-squint', from: 'from-amber-500/20', to: 'to-black', border: 'border-amber-500/35', iconCls: 'text-amber-400' },
        { key: 'historia', label: 'Historia y Cultura', icon: 'fa-landmark', from: 'from-cyan-600/20', to: 'to-black', border: 'border-cyan-500/35', iconCls: 'text-cyan-400' },
        { key: 'ciencia_tech', label: 'Ciencia y Tech', icon: 'fa-microchip', from: 'from-sky-600/20', to: 'to-black', border: 'border-sky-500/35', iconCls: 'text-sky-400' },
        { key: 'cine_cultura', label: 'Cine y Reseñas', icon: 'fa-clapperboard', from: 'from-rose-600/20', to: 'to-black', border: 'border-rose-500/35', iconCls: 'text-rose-400' },
        { key: 'add_rss', label: 'Agregar RSS', icon: 'fa-rss', from: 'from-emerald-500/15', to: 'to-zinc-900', border: 'border-dashed border-emerald-500/50', iconCls: 'text-emerald-300' },
    ];

    function _hdrs(extra = {}) {
        const h = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
            ? window.krakenAuth.headers()
            : {};
        return Object.assign({}, h, extra);
    }

    function _esc(s) {
        return typeof escapeHtml === 'function' ? escapeHtml(s) : String(s ?? '');
    }

    function _fmtPodDur(sec) {
        const s = Math.max(0, Math.floor(Number(sec || 0)));
        if (!s) return '';
        const h = Math.floor(s / 3600);
        const m = Math.floor((s % 3600) / 60);
        return h > 0 ? `${h}h ${m}m` : `${Math.max(1, m)} min`;
    }

    async function _refreshSubscriptions(force = false) {
        if (_podState.loadedSubs && !force) return;
        try {
            const res = await fetch('/api/podcasts/subscriptions', { headers: _hdrs() });
            if (!res.ok) return;
            const data = await res.json();
            if (data && data.ok) {
                _podState.subscriptions = Array.isArray(data.subscriptions) ? data.subscriptions : [];
                _podState.continueListening = Array.isArray(data.continue_listening) ? data.continue_listening : [];
                _podState.loadedSubs = true;
            }
        } catch (_) {}
    }

    async function _refreshHomeCharts(force = false) {
        if (_podState.loadedHomeCharts && !force) return;
        _podState.loadedHomeCharts = true;
        try {
            const res = await fetch('/api/podcasts/search?preset=top_mx&limit=12', { headers: _hdrs() });
            if (!res.ok) return;
            const data = await res.json();
            if (data && data.ok && Array.isArray(data.items)) {
                _podState.homeTopCharts = data.items.slice(0, 9);
                _rerenderIfPodcastsActive();
            }
        } catch (_) {}
    }

    async function _subscribePodcastItem(item) {
        if (!item || !item.feed_url) return;
        try {
            const res = await fetch('/api/podcasts/subscribe', {
                method: 'POST',
                headers: _hdrs({ 'Content-Type': 'application/json' }),
                body: JSON.stringify(item),
            });
            const data = await res.json();
            if (res.ok && data.ok) {
                await _refreshSubscriptions(true);
                if (typeof showToast === 'function') showToast(`✅ Suscrito a ${item.title}`, 'success');
                _rerenderIfPodcastsActive();
            }
        } catch (_) {}
    }

    window.playPodcastEpisode = function (episodeOrIdx) {
        let ep = episodeOrIdx;
        if (typeof episodeOrIdx === 'number' && _podState.activeFeed && Array.isArray(_podState.activeFeed.episodes)) {
            const episodes = _podState.activeFeed.episodes;
            const queueItems = episodes.map(item => ({
                id: item.episode_uid,
                episode_uid: item.episode_uid,
                feed_url: item.feed_url,
                audio_url: item.audio_url,
                path: '',
                type: 'audio',
                isPodcast: true,
                title: item.title,
                artist: item.feed_title || item.author || 'Podcast',
                album: 'Podcast',
                cover: item.artwork_url || '/assets/kraken-512.png',
                artwork_url: item.artwork_url || '/assets/kraken-512.png',
                description: item.description || '',
                progress_seconds: Number(item.progress_seconds || 0),
                duration_seconds: Number(item.duration_seconds || 0),
                playback_rate: Number(item.playback_rate || 1.0),
            }));
            if (queueItems[episodeOrIdx]) {
                playerQueue = queueItems;
                currentTrackIndex = episodeOrIdx;
                playTrack(playerQueue[episodeOrIdx]);
            }
            return;
        }
        if (typeof ep === 'object' && ep) {
            const item = {
                id: ep.episode_uid,
                episode_uid: ep.episode_uid,
                feed_url: ep.feed_url || '',
                audio_url: ep.audio_url,
                path: '',
                type: 'audio',
                isPodcast: true,
                title: ep.episode_title || ep.title || 'Episodio',
                artist: ep.feed_title || ep.author || 'Podcast',
                album: 'Podcast',
                cover: ep.artwork_url || '/assets/kraken-512.png',
                artwork_url: ep.artwork_url || '/assets/kraken-512.png',
                description: ep.description || '',
                progress_seconds: Number(ep.progress_seconds || 0),
                duration_seconds: Number(ep.duration_seconds || 0),
                playback_rate: Number(ep.playback_rate || 1.0),
            };
            playerQueue = [item];
            currentTrackIndex = 0;
            playTrack(item);
        }
    };

    window.playContinuePodcastByIdx = function (idx) {
        const item = _podState.continueListening[idx];
        if (item) window.playPodcastEpisode(item);
    };

    window.openPodcastFeed = async function (feedUrl, forceRefresh = false) {
        if (!feedUrl) return;
        _podState.loading = true;
        _podState.activeFeedUrl = feedUrl;
        _rerenderIfPodcastsActive();
        try {
            const res = await fetch(`/api/podcasts/feed?feed_url=${encodeURIComponent(feedUrl)}${forceRefresh ? '&force=1' : ''}`, {
                headers: _hdrs(),
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                if (typeof showToast === 'function') showToast(data.error || 'No se pudo cargar el podcast', 'error');
                _podState.activeFeedUrl = '';
                _podState.activeFeed = null;
            } else {
                _podState.activeFeed = data;
            }
        } catch (err) {
            if (typeof showToast === 'function') showToast('Error de red cargando RSS', 'error');
            _podState.activeFeedUrl = '';
            _podState.activeFeed = null;
        } finally {
            _podState.loading = false;
            _rerenderIfPodcastsActive();
        }
    };

    window.closePodcastFeedDetail = function () {
        _podState.activeFeedUrl = '';
        _podState.activeFeed = null;
        _rerenderIfPodcastsActive();
    };

    window.togglePodcastSubscribeFromDetail = async function () {
        const detail = _podState.activeFeed;
        if (!detail || !detail.feed) return;
        const f = detail.feed;
        const unsub = Boolean(detail.subscribed);
        try {
            const res = await fetch(unsub ? '/api/podcasts/unsubscribe' : '/api/podcasts/subscribe', {
                method: 'POST',
                headers: _hdrs({ 'Content-Type': 'application/json' }),
                body: JSON.stringify({
                    feed_url: f.feed_url,
                    title: f.title,
                    author: f.author,
                    artwork_url: f.artwork_url,
                    category: f.category,
                    description: f.description,
                }),
            });
            const data = await res.json();
            if (res.ok && data.ok) {
                detail.subscribed = !unsub;
                await _refreshSubscriptions(true);
                if (typeof showToast === 'function') {
                    showToast(unsub ? 'Suscripción eliminada' : `✅ Suscrito a ${f.title}`, unsub ? 'info' : 'success');
                }
                _rerenderIfPodcastsActive();
            } else {
                if (typeof showToast === 'function') showToast(data.error || 'No se pudo actualizar suscripción', 'error');
            }
        } catch (_) {}
    };

    window.subscribePodcastSearchIdx = async function (idx) {
        await _subscribePodcastItem((_podState.activeSearchResults || [])[idx]);
    };

    window.subscribePodcastRecommendedIdx = async function (idx) {
        await _subscribePodcastItem((_podState.activeRecommended || [])[idx]);
    };

    window.subscribePodcastHomeChartIdx = async function (idx) {
        await _subscribePodcastItem((_podState.homeTopCharts || [])[idx]);
    };

    window.openPodcastTile = async function (tileKey) {
        _podState.activeFeedUrl = '';
        _podState.activeFeed = null;
        if (tileKey === 'add_rss') {
            window.openAddPodcastRssModal();
            return;
        }
        if (tileKey === 'continue') {
            _podState.activeRecommended = [];
            _podState.activeSearchResults = null;
            _podState.activeSearchLabel = 'continue';
            _rerenderIfPodcastsActive();
            return;
        }
        const tile = _DISCOVERY_TILES.find(t => t.key === tileKey);
        _podState.loading = true;
        _podState.activeSearchLabel = tile ? tile.label : 'Podcasts';
        _rerenderIfPodcastsActive();
        try {
            const res = await fetch(`/api/podcasts/search?preset=${encodeURIComponent(tileKey)}&limit=36`, { headers: _hdrs() });
            const data = await res.json();
            _podState.activeRecommended = (data && data.ok && Array.isArray(data.recommended)) ? data.recommended : [];
            _podState.activeSearchResults = (data && data.ok && Array.isArray(data.items)) ? data.items : [];
        } catch (_) {
            _podState.activeRecommended = [];
            _podState.activeSearchResults = [];
        } finally {
            _podState.loading = false;
            _rerenderIfPodcastsActive();
        }
    };

    window.openAddPodcastRssModal = function () {
        document.getElementById('krk-add-rss-modal')?.remove();
        const wrap = document.createElement('div');
        wrap.id = 'krk-add-rss-modal';
        wrap.className = 'fixed inset-0 z-[10060] bg-black/85 backdrop-blur-md flex items-center justify-center p-4';
        wrap.onclick = (e) => { if (e.target === wrap) wrap.remove(); };
        wrap.innerHTML = `
            <div class="bg-[#0b0f17] border border-emerald-500/35 rounded-2xl w-full max-w-md p-5 shadow-2xl space-y-4">
                <div class="flex items-center justify-between">
                    <h3 class="text-sm font-bold text-white flex items-center gap-2">
                        <i class="fa-solid fa-rss text-emerald-400"></i> Agregar Podcast por enlace RSS
                    </h3>
                    <button type="button" onclick="this.closest('#krk-add-rss-modal').remove()" class="text-zinc-400 hover:text-white">
                        <i class="fa-solid fa-xmark"></i>
                    </button>
                </div>
                <p class="text-xs text-zinc-400">Pega la URL <code>https://...</code> de cualquier feed RSS abierto de podcast.</p>
                <input type="url" id="krk-rss-url-input" placeholder="https://feeds.megaphone.fm/..."
                    class="w-full bg-black/60 border border-white/15 focus:border-emerald-500 rounded-xl px-3.5 py-2.5 text-xs text-white outline-none font-mono">
                <div class="flex gap-2">
                    <button type="button" onclick="this.closest('#krk-add-rss-modal').remove()"
                        class="flex-1 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-xs font-bold text-zinc-300">Cancelar</button>
                    <button type="button" onclick="submitAddPodcastRss()"
                        class="flex-1 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white">Suscribir y Abrir</button>
                </div>
            </div>
        `;
        document.body.appendChild(wrap);
        setTimeout(() => document.getElementById('krk-rss-url-input')?.focus(), 50);
    };

    window.submitAddPodcastRss = async function () {
        const inp = document.getElementById('krk-rss-url-input');
        const url = inp ? inp.value.trim() : '';
        if (!url) return;
        try {
            const res = await fetch('/api/podcasts/subscribe', {
                method: 'POST',
                headers: _hdrs({ 'Content-Type': 'application/json' }),
                body: JSON.stringify({ feed_url: url }),
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                if (typeof showToast === 'function') showToast(data.error || 'Feed RSS inválido', 'error');
                return;
            }
            document.getElementById('krk-add-rss-modal')?.remove();
            await _refreshSubscriptions(true);
            await window.openPodcastFeed(url, false);
        } catch (_) {
            if (typeof showToast === 'function') showToast('Error agregando feed RSS', 'error');
        }
    };

    function _rerenderIfPodcastsActive() {
        const container = document.getElementById('lib-container');
        if (!container || currentLibrary !== 'audio' || currentAudioSection !== 'podcasts') return;
        const mInp = document.getElementById('lib-search-mobile');
        const dInp = document.getElementById('lib-search-desktop');
        const q = (mInp && mInp.value) || (dInp && dInp.value) || '';
        window.renderPodcastsHub(container, q);
    }

    window.renderPodcastsHub = async function (container, rawQuery = '') {
        if (!container) return;
        const q = String(rawQuery || '').trim();
        const viewSeq = window.krkBeginView();
        const stale = () => viewSeq !== window.krkCurrentView()
            || currentLibrary !== 'audio' || currentAudioSection !== 'podcasts';

        if (!_podState.loadedSubs) {
            await _refreshSubscriptions(false);
            if (stale()) return;
        }
        if (!_podState.loadedHomeCharts && !q && !Array.isArray(_podState.activeSearchResults)) {
            _refreshHomeCharts(false);
        }

        // Si el usuario escribió en la barra superior, consultar Apple Podcasts automáticamente
        if (q && q !== _podState.lastQuery) {
            _podState.lastQuery = q;
            _podState.activeFeedUrl = '';
            _podState.activeFeed = null;
            _podState.loading = true;
            _podState.activeSearchLabel = `Resultados para «${q}»`;
            container.innerHTML = `<div class="col-span-full py-12 text-center text-zinc-400 text-xs"><i class="fa-solid fa-circle-notch fa-spin text-emerald-400 mr-2"></i>Buscando podcasts para «${_esc(q)}»...</div>`;
            try {
                const res = await fetch(`/api/podcasts/search?q=${encodeURIComponent(q)}&limit=36`, { headers: _hdrs() });
                const data = await res.json();
                if (q !== _podState.lastQuery) return;
                _podState.activeRecommended = (data && data.ok && Array.isArray(data.recommended)) ? data.recommended : [];
                _podState.activeSearchResults = (data && data.ok && Array.isArray(data.items)) ? data.items : [];
            } catch (_) {
                if (q !== _podState.lastQuery) return;
                _podState.activeRecommended = [];
                _podState.activeSearchResults = [];
            } finally {
                if (q === _podState.lastQuery) _podState.loading = false;
            }
            if (stale()) return;
        } else if (!q && _podState.lastQuery) {
            _podState.lastQuery = '';
            _podState.loading = false;
            _podState.activeRecommended = [];
            _podState.activeSearchResults = null;
            _podState.activeSearchLabel = '';
        }

        if (_podState.loading) {
            container.className = 'w-full';
            container.innerHTML = `<div class="py-16 text-center text-zinc-400 text-xs"><i class="fa-solid fa-circle-notch fa-spin text-2xl text-emerald-400 mb-3 block"></i>Cargando podcast...</div>`;
            return;
        }

        container.className = 'w-full space-y-6';

        // Vista de detalle de un Podcast / Episodios
        if (_podState.activeFeed && _podState.activeFeed.feed) {
            const f = _podState.activeFeed.feed;
            const eps = _podState.activeFeed.episodes || [];
            const isSub = Boolean(_podState.activeFeed.subscribed);
            container.innerHTML = `
                <div class="flex items-center justify-between gap-2">
                    <button type="button" onclick="closePodcastFeedDetail()" class="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 border border-white/10 text-xs font-bold text-zinc-200 transition">
                        <i class="fa-solid fa-arrow-left mr-1.5"></i>Volver a Podcasts
                    </button>
                    <button type="button" onclick="openPodcastFeed('${_esc(f.feed_url).replace(/'/g, "\\'")}', true)" class="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 border border-white/10 text-xs text-zinc-300 transition">
                        <i class="fa-solid fa-rotate mr-1"></i>Actualizar RSS
                    </button>
                </div>

                <div class="glass rounded-2xl p-4 sm:p-5 border border-white/10 flex flex-col sm:flex-row gap-4 items-start">
                    <img src="${_esc(f.artwork_url || '/assets/kraken-512.png')}" class="w-28 h-28 rounded-xl object-cover border border-white/15 shrink-0 bg-zinc-900" onerror="this.src='/assets/kraken-512.png'">
                    <div class="min-w-0 flex-1 space-y-2">
                        <div class="text-[10px] font-bold uppercase tracking-widest text-emerald-400">${_esc(f.category || 'Podcast RSS')}</div>
                        <h3 class="text-xl font-black text-white leading-tight">${_esc(f.title)}</h3>
                        ${f.author ? `<div class="text-xs text-zinc-400">${_esc(f.author)}</div>` : ''}
                        ${f.description ? `<p class="text-xs text-zinc-400 line-clamp-2">${_esc(f.description)}</p>` : ''}
                        <div class="pt-1 flex flex-wrap gap-2">
                            <button type="button" onclick="togglePodcastSubscribeFromDetail()"
                                class="px-4 py-2 rounded-xl text-xs font-bold transition ${isSub ? 'bg-white/10 hover:bg-red-500/20 text-emerald-300 hover:text-red-300 border border-emerald-500/35' : 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg'}">
                                <i class="fa-solid ${isSub ? 'fa-check' : 'fa-plus'} mr-1.5"></i>${isSub ? 'Siguiendo' : 'Seguir Podcast'}
                            </button>
                            ${eps[0] ? `<button type="button" onclick="playPodcastEpisode(0)" class="px-4 py-2 rounded-xl bg-white text-black hover:bg-zinc-200 text-xs font-extrabold transition"><i class="fa-solid fa-play mr-1.5"></i>Último episodio</button>` : ''}
                        </div>
                    </div>
                </div>

                <div class="space-y-2">
                    <div class="text-[11px] font-bold uppercase tracking-widest text-emerald-400 px-1">Episodios (${eps.length})</div>
                    ${eps.length ? eps.map((ep, idx) => {
                        const pct = ep.duration_seconds > 0 ? Math.min(100, Math.round((Number(ep.progress_seconds || 0) / ep.duration_seconds) * 100)) : 0;
                        const durLbl = _fmtPodDur(ep.duration_seconds);
                        return `
                        <div onclick="playPodcastEpisode(${idx})" class="flex items-center gap-3 p-3 rounded-xl bg-[#12151d] hover:bg-[#191e29] border border-white/5 hover:border-emerald-500/35 cursor-pointer transition group">
                            <div class="w-11 h-11 rounded-lg overflow-hidden bg-zinc-900 shrink-0 relative border border-white/10">
                                <img src="${_esc(ep.artwork_url || f.artwork_url || '/assets/kraken-512.png')}" class="w-full h-full object-cover" onerror="this.src='/assets/kraken-512.png'">
                                <div class="absolute inset-0 bg-black/45 opacity-0 group-hover:opacity-100 flex items-center justify-center transition">
                                    <i class="fa-solid fa-play text-white text-xs"></i>
                                </div>
                            </div>
                            <div class="min-w-0 flex-1">
                                <div class="text-xs sm:text-sm font-bold text-white truncate">${_esc(ep.title)}</div>
                                <div class="flex items-center gap-2 text-[10px] text-zinc-400 mt-0.5">
                                    ${durLbl ? `<span>${durLbl}</span>` : ''}
                                    ${ep.pub_date ? `<span class="truncate">${_esc(String(ep.pub_date).slice(0, 16))}</span>` : ''}
                                    ${ep.is_finished ? '<span class="text-emerald-400 font-bold">✓ Escuchado</span>' : (pct > 0 ? `<span class="text-amber-300 font-bold">${pct}%</span>` : '')}
                                </div>
                                ${pct > 0 && !ep.is_finished ? `<div class="w-full h-1 bg-white/10 rounded-full mt-1.5 overflow-hidden"><div class="h-full bg-emerald-400" style="width:${pct}%"></div></div>` : ''}
                            </div>
                            <button type="button" onclick="event.stopPropagation(); playPodcastEpisode(${idx})" class="w-9 h-9 rounded-full bg-emerald-500/15 hover:bg-emerald-500 text-emerald-300 hover:text-black flex items-center justify-center shrink-0 transition">
                                <i class="fa-solid fa-play text-xs ml-0.5"></i>
                            </button>
                        </div>`;
                    }).join('') : '<div class="text-xs text-zinc-500 p-4">Sin episodios de audio en este RSS.</div>'}
                </div>
            `;
            return;
        }

        const subFeedsSet = new Set(_podState.subscriptions.map(s => s.feed_url));

        // Cuadrados OLED de Podcasts (mismo look & feel de Mixes para ti)
        const tilesHtml = `
            <div>
                <h3 class="text-[10px] md:text-xs font-bold text-emerald-500 uppercase tracking-widest mb-2.5 px-1">Descubrir Podcasts</h3>
                <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5 md:gap-4">
                    ${_DISCOVERY_TILES.map(t => `
                        <div onclick="openPodcastTile('${t.key}')"
                            class="relative overflow-hidden h-28 sm:h-32 flex flex-col justify-between p-4 rounded-xl cursor-pointer transition-all duration-300 group bg-gradient-to-br ${t.from} ${t.to} bg-[#121212] border ${t.border} hover:scale-[1.02]">
                            <div class="absolute -right-4 -top-4 opacity-[0.06] group-hover:opacity-15 transition-transform duration-500 group-hover:rotate-12 group-hover:scale-110 pointer-events-none">
                                <i class="fa-solid ${t.icon} text-8xl text-white"></i>
                            </div>
                            <div class="text-xl sm:text-2xl ${t.iconCls} drop-shadow-md">
                                <i class="fa-solid ${t.icon}"></i>
                            </div>
                            <div class="relative z-10">
                                <h4 class="font-bold text-white text-xs sm:text-sm leading-tight">${_esc(t.label)}</h4>
                                <p class="text-[10px] text-zinc-400 font-bold uppercase tracking-wider mt-0.5">${t.key === 'continue' ? `${_podState.continueListening.length} pendientes` : (t.key === 'add_rss' ? 'URL directa' : 'Top Charts + Catálogo')}</p>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;

        // Estante de Seguir escuchando si hay episodios empezados
        const continueHtml = _podState.continueListening.length ? `
            <div>
                <h3 class="text-[10px] md:text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2.5 px-1">Seguir escuchando</h3>
                <div class="space-y-2">
                    ${_podState.continueListening.slice(0, 6).map((ep, idx) => {
                        const pct = ep.duration_seconds > 0 ? Math.min(100, Math.round((ep.progress_seconds / ep.duration_seconds) * 100)) : 0;
                        return `
                        <div onclick="playContinuePodcastByIdx(${idx})" class="flex items-center gap-3 p-2.5 rounded-xl bg-[#12151d] hover:bg-[#191e29] border border-white/10 cursor-pointer transition">
                            <img src="${_esc(ep.artwork_url || '/assets/kraken-512.png')}" class="w-11 h-11 rounded-lg object-cover shrink-0 bg-zinc-900" onerror="this.src='/assets/kraken-512.png'">
                            <div class="min-w-0 flex-1">
                                <div class="text-xs font-bold text-white truncate">${_esc(ep.episode_title || 'Episodio')}</div>
                                <div class="text-[10px] text-zinc-400 mt-0.5">${pct > 0 ? `${pct}% escuchado` : 'En progreso'}</div>
                                <div class="w-full h-1 bg-white/10 rounded-full mt-1 overflow-hidden"><div class="h-full bg-emerald-400" style="width:${pct}%"></div></div>
                            </div>
                            <div class="w-8 h-8 rounded-full bg-emerald-500 text-black flex items-center justify-center shrink-0"><i class="fa-solid fa-play text-xs ml-0.5"></i></div>
                        </div>`;
                    }).join('')}
                </div>
            </div>
        ` : '';

        // Resultados de búsqueda / preset si el usuario eligió un cuadrado o buscó arriba
        let searchHtml = '';
        if (Array.isArray(_podState.activeSearchResults)) {
            const list = _podState.activeSearchResults;
            const recList = Array.isArray(_podState.activeRecommended) ? _podState.activeRecommended : [];
            const recSectionHtml = recList.length ? `
                <div class="mb-5">
                    <div class="flex items-center justify-between mb-2.5 px-1">
                        <h4 class="text-[10px] md:text-xs font-bold text-amber-300 uppercase tracking-widest flex items-center gap-1.5">
                            <i class="fa-solid fa-star text-amber-400"></i> Recomendados · Más Escuchados
                        </h4>
                        <span class="text-[10px] text-zinc-400">Top Apple Podcasts</span>
                    </div>
                    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                        ${recList.map((p, idx) => {
                            const isSub = subFeedsSet.has(p.feed_url);
                            const rankNum = Number(p.rank || (idx + 1));
                            const epMeta = p.track_count > 0 ? ` · ${p.track_count} ep.` : '';
                            return `
                            <div data-feed-url="${_esc(p.feed_url)}" onclick="openPodcastFeed(this.dataset.feedUrl)" class="flex flex-col justify-between gap-2.5 p-3.5 rounded-2xl bg-gradient-to-br from-emerald-500/12 via-[#121720] to-[#0d1118] hover:from-emerald-500/20 border border-emerald-500/35 hover:border-amber-400/50 cursor-pointer transition shadow-lg">
                                <div class="flex items-start gap-3">
                                    <div class="relative shrink-0">
                                        <img src="${_esc(p.artwork_url || '/assets/kraken-512.png')}" class="w-16 h-16 rounded-xl object-cover bg-zinc-900 border border-white/10" onerror="this.src='/assets/kraken-512.png'">
                                        <span class="absolute -top-1.5 -left-1.5 px-1.5 py-0.5 rounded-md bg-amber-500 text-black text-[9px] font-black shadow">🔥 #${rankNum}</span>
                                    </div>
                                    <div class="min-w-0 flex-1">
                                        <div class="text-xs sm:text-sm font-extrabold text-white truncate">${_esc(p.title)}</div>
                                        <div class="text-[11px] text-zinc-400 truncate">${_esc(p.author)}</div>
                                        <div class="text-[10px] text-emerald-300 font-semibold mt-0.5 truncate">${_esc(p.category || 'Podcast')}${_esc(epMeta)}</div>
                                    </div>
                                    <button type="button" onclick="event.stopPropagation(); subscribePodcastRecommendedIdx(${idx})"
                                        class="px-2.5 py-1.5 rounded-lg text-[10px] font-bold shrink-0 ${isSub ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-emerald-600 hover:bg-emerald-500 text-white'}">
                                        ${isSub ? '✓' : '+ Seguir'}
                                    </button>
                                </div>
                                ${p.summary ? `<p class="text-[11px] text-zinc-400 line-clamp-2 leading-snug">${_esc(p.summary)}</p>` : ''}
                            </div>`;
                        }).join('')}
                    </div>
                </div>
            ` : '';

            searchHtml = `
                <div>
                    <div class="flex items-center justify-between mb-2.5 px-1">
                        <h3 class="text-[10px] md:text-xs font-bold text-white uppercase tracking-widest">${_esc(_podState.activeSearchLabel || 'Resultados')} (${list.length})</h3>
                        <button type="button" onclick="openPodcastTile('continue')" class="text-[11px] text-zinc-400 hover:text-white">Ocultar</button>
                    </div>
                    ${recSectionHtml}
                    ${list.length ? `
                    <div class="text-[10px] font-bold text-zinc-400 uppercase tracking-widest mb-2 px-1">📋 Lista Completa (${list.length})</div>
                    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                        ${list.map((p, idx) => {
                            const isSub = subFeedsSet.has(p.feed_url);
                            const rankTag = p.rank ? `<span class="inline-block mr-1 px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[9px] font-black">#${p.rank}</span>` : '';
                            return `
                            <div data-feed-url="${_esc(p.feed_url)}" onclick="openPodcastFeed(this.dataset.feedUrl)" class="flex items-center gap-3 p-3 rounded-xl bg-[#12151d] hover:bg-[#191e29] border border-white/10 hover:border-emerald-500/35 cursor-pointer transition">
                                <img src="${_esc(p.artwork_url || '/assets/kraken-512.png')}" class="w-14 h-14 rounded-xl object-cover shrink-0 bg-zinc-900" onerror="this.src='/assets/kraken-512.png'">
                                <div class="min-w-0 flex-1">
                                    <div class="text-xs font-bold text-white truncate">${rankTag}${_esc(p.title)}</div>
                                    <div class="text-[11px] text-zinc-400 truncate">${_esc(p.author)}</div>
                                    <div class="text-[10px] text-emerald-400/80 mt-0.5 truncate">${_esc(p.category || 'Podcast')}${p.track_count > 0 ? ` · ${p.track_count} ep.` : ''}</div>
                                </div>
                                <button type="button" onclick="event.stopPropagation(); subscribePodcastSearchIdx(${idx})"
                                    class="px-2.5 py-1.5 rounded-lg text-[10px] font-bold shrink-0 ${isSub ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-white/10 hover:bg-emerald-600 text-white'}">
                                    ${isSub ? '✓' : '+ Seguir'}
                                </button>
                            </div>`;
                        }).join('')}
                    </div>` : '<div class="text-xs text-zinc-500 p-4 rounded-xl bg-white/5">No encontramos podcasts para esa búsqueda. Prueba otra palabra o pega el RSS directo.</div>'}
                </div>
            `;
        }

        // Estante Home: Los Más Escuchados hoy en México (si no hay búsqueda/categoría abierta)
        const homeChartsHtml = (!Array.isArray(_podState.activeSearchResults) && _podState.homeTopCharts.length) ? `
            <div>
                <div class="flex items-center justify-between mb-2.5 px-1">
                    <h3 class="text-[10px] md:text-xs font-bold text-orange-400 uppercase tracking-widest flex items-center gap-1.5">
                        <i class="fa-solid fa-fire"></i> Los Más Escuchados en México
                    </h3>
                    <button type="button" onclick="openPodcastTile('top_mx')" class="text-[11px] font-bold text-emerald-400 hover:text-emerald-300">Ver Top completo →</button>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                    ${_podState.homeTopCharts.map((p, idx) => {
                        const isSub = subFeedsSet.has(p.feed_url);
                        const rankNum = Number(p.rank || (idx + 1));
                        return `
                        <div data-feed-url="${_esc(p.feed_url)}" onclick="openPodcastFeed(this.dataset.feedUrl)" class="flex items-center gap-3 p-3 rounded-xl bg-[#12151d] hover:bg-[#191e29] border border-white/10 hover:border-orange-500/40 cursor-pointer transition">
                            <div class="relative shrink-0">
                                <img src="${_esc(p.artwork_url || '/assets/kraken-512.png')}" class="w-14 h-14 rounded-xl object-cover bg-zinc-900" onerror="this.src='/assets/kraken-512.png'">
                                <span class="absolute -top-1.5 -left-1.5 px-1.5 py-0.5 rounded-md bg-orange-500 text-black text-[9px] font-black shadow">#${rankNum}</span>
                            </div>
                            <div class="min-w-0 flex-1">
                                <div class="text-xs font-bold text-white truncate">${_esc(p.title)}</div>
                                <div class="text-[11px] text-zinc-400 truncate">${_esc(p.author)}</div>
                                <div class="text-[10px] text-zinc-500 truncate mt-0.5">${_esc(p.summary || p.category || 'Podcast')}</div>
                            </div>
                            <button type="button" onclick="event.stopPropagation(); subscribePodcastHomeChartIdx(${idx})"
                                class="px-2.5 py-1.5 rounded-lg text-[10px] font-bold shrink-0 ${isSub ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-white/10 hover:bg-emerald-600 text-white'}">
                                ${isSub ? '✓' : '+ Seguir'}
                            </button>
                        </div>`;
                    }).join('')}
                </div>
            </div>
        ` : '';

        // Suscripciones del usuario
        const subsHtml = `
            <div>
                <h3 class="text-[10px] md:text-xs font-bold text-emerald-500 uppercase tracking-widest mb-2.5 px-1">Mis Podcasts (${_podState.subscriptions.length})</h3>
                ${_podState.subscriptions.length ? `
                    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
                        ${_podState.subscriptions.map(s => `
                            <div data-feed-url="${_esc(s.feed_url)}" onclick="openPodcastFeed(this.dataset.feedUrl)" class="p-3 rounded-2xl bg-[#12151d] hover:bg-[#191e29] border border-white/10 hover:border-emerald-500/40 cursor-pointer transition group">
                                <div class="aspect-square rounded-xl overflow-hidden bg-zinc-900 mb-2.5 border border-white/10">
                                    <img src="${_esc(s.artwork_url || '/assets/kraken-512.png')}" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" onerror="this.src='/assets/kraken-512.png'">
                                </div>
                                <div class="text-xs font-bold text-white truncate">${_esc(s.title)}</div>
                                <div class="text-[10px] text-zinc-400 truncate mt-0.5">${_esc(s.author || s.category || 'RSS')}</div>
                            </div>
                        `).join('')}
                    </div>
                ` : `
                    <div class="p-5 rounded-2xl bg-white/5 border border-white/10 text-xs text-zinc-400 flex flex-col sm:flex-row items-center justify-between gap-3">
                        <span>Aún no sigues ningún podcast. Elige una categoría arriba, busca por nombre o pega un enlace RSS.</span>
                        <button type="button" onclick="openAddPodcastRssModal()" class="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold shrink-0">+ Agregar RSS</button>
                    </div>
                `}
            </div>
        `;

        container.innerHTML = tilesHtml + searchHtml + continueHtml + homeChartsHtml + subsHtml;
    };
})();
