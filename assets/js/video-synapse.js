/**
 * `video-synapse.js`
 * Sinapsis Kraken 2.0:
 *  1) Cuestionario interactivo de 6 pasos con memoria anti-repetición y "Ya la vi / Otra".
 *  2) Mapa Cerebral ("Últimos pensamientos" + Universo Sináptico con mini-carátulas,
 *     axones luminosos, fecha exacta de visualización y expansión de neuronas).
 */
(function () {
    'use strict';

    const MODAL_ID = 'krk-video-synapse-modal';
    const SEEN_STORAGE_KEY = 'kraken_synapse_seen_v1';
    const THOUGHTS_STORAGE_KEY = 'kraken_synapse_thoughts_v1';

    const VIBE_OPTIONS = [
        { id: 'dark', label: '🌑 Oscura / Tensa', genres: ['terror', 'horror', 'thriller', 'suspense', 'crimen', 'crime', 'misterio', 'mystery'], color: '#f43f5e' },
        { id: 'adrenaline', label: '⚡ Adrenalina / Acción', genres: ['acción', 'action', 'aventura', 'adventure', 'bélica', 'war', 'western'], color: '#f59e0b' },
        { id: 'mind', label: '🌌 Sci-Fi / Mind-Bending', genres: ['ciencia ficción', 'science fiction', 'sci-fi', 'fantasía', 'fantasy'], keywords: ['mindfuck', 'time travel', 'cyberpunk', 'dystopia', 'simulation', 'multiverse', 'twist'], color: '#06b6d4' },
        { id: 'laugh', label: '😂 Ligera / Comedia', genres: ['comedia', 'comedy', 'animación', 'animation', 'familia', 'family'], color: '#10b981' },
        { id: 'emotion', label: '🎭 Drama / Emoción', genres: ['drama', 'romance', 'historia', 'history', 'música', 'music'], color: '#8b5cf6' },
        { id: 'doc', label: '🎞️ Real / Documental', genres: ['documental', 'documentary', 'biografía', 'biography'], color: '#3b82f6' }
    ];

    const FORMAT_OPTIONS = [
        { id: 'movie', label: '🎬 Película' },
        { id: 'series', label: '📺 Serie' },
        { id: 'short', label: '⏱️ Corta (<95 min)' },
        { id: 'epic', label: '⏳ Épica (>120 min)' }
    ];

    const ERA_PACE_OPTIONS = [
        { id: 'classic', label: '🎞️ Clásicos (<2000)' },
        { id: 'millennial', label: '📀 2000s–2010s' },
        { id: 'modern', label: '🆕 Actuales (2020+)' },
        { id: 'intense', label: '🔥 Ritmo Intenso' },
        { id: 'atmospheric', label: '🌫️ Atmosférico / Lento' }
    ];

    const DISCOVERY_OPTIONS = [
        { id: 'safe', label: '🏆 Apuesta Segura (7.5+)' },
        { id: 'hidden_gem', label: '💎 Joya Oculta (6.2–7.4)' },
        { id: 'surprise', label: '🎲 Sorpresa Total' }
    ];

    const AFFINITY_OPTIONS = [
        { id: 'unwatched', label: '✨ Sin ver' },
        { id: 'audio_es', label: '🇲🇽 Audio Español' },
        { id: 'favorites', label: '❤️ Favoritas' }
    ];

    const state = {
        mode: 'wizard', // 'wizard' | 'universe'
        step: 1,        // 1..6 | 7 (reveal)
        vibe: [],
        ingredients: [],
        format: [],
        eraPace: [],
        discovery: [],
        affinity: [],
        seed: 0,
        dismissed: new Set(),
        lastResults: [],
        escBound: false,
        universe: {
            centerKey: '',
            selectedKey: '',
            zoom: 1,
            panX: 0,
            panY: 0,
            nodes: [],
            edges: []
        }
    };

    function safeEscHtml(val) {
        if (typeof window.escapeHtml === 'function') return window.escapeHtml(val);
        return String(val || '')
            .replace(/&/g, '&amp;').replace(/</g, '&lt;')
            .replace(/>/g, '&gt;').replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function safeEscStr(val) {
        if (typeof window.escapeStr === 'function') return window.escapeStr(val);
        return String(val || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    }

    function normStr(val) {
        if (typeof window.normalizeText === 'function') return window.normalizeText(val);
        return String(val || '')
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .toLowerCase()
            .trim();
    }

    function getImgUrl(raw, size) {
        if (!raw) return '';
        if (typeof window.normalizeMediaImageUrl === 'function') {
            return window.normalizeMediaImageUrl(raw, size || 'w500');
        }
        return raw;
    }

    function getDisplayTitle(item) {
        if (typeof window.getPreferredVideoTitle === 'function') {
            return window.getPreferredVideoTitle(item, item.title || 'Sin título');
        }
        return item.tmdb_title || item.title || 'Sin título';
    }

    function getItemUniqueKey(item) {
        if (!item) return '';
        if (item._key) return item._key;
        if (item.tmdb_id) return (item._isSeries ? 's:' : 'm:') + String(item.tmdb_id);
        return 'p:' + String(item._seriesFolder || item.path || '').replace(/\\/g, '/').toLowerCase();
    }

    function loadJsonList(key) {
        try {
            const raw = localStorage.getItem(key);
            const parsed = raw ? JSON.parse(raw) : [];
            return Array.isArray(parsed) ? parsed : [];
        } catch (_) {
            return [];
        }
    }

    function pushUniqueHistory(key, itemKey, maxLen) {
        if (!itemKey) return;
        try {
            const list = loadJsonList(key).filter(k => k !== itemKey);
            list.unshift(itemKey);
            localStorage.setItem(key, JSON.stringify(list.slice(0, maxLen || 35)));
        } catch (_) {}
    }

    function normalizeTextBlob(item) {
        return normStr([
            item.tmdb_title, item.title, item.tmdb_genres, item.genre,
            item.tmdb_keywords, item.tmdb_overview, item.tmdb_director, item.tmdb_studio
        ].filter(Boolean).join(' '));
    }

    function buildUniqueVideoPool() {
        const files = (window.libData && Array.isArray(window.libData.files)) ? window.libData.files : [];
        const includeAdult = window.netflixActiveCategory === '🔞 Adult';
        const map = new Map();

        for (let i = 0; i < files.length; i++) {
            const f = files[i];
            if (!f || f.type !== 'video') continue;
            if (!includeAdult && f.is_adult) continue;

            const normPath = String(f.path || '').replace(/\\/g, '/');
            const isSeriesEp = f.folder_type === 'series' || /\/(season|temporada|s\d{1,2})\b/i.test(normPath);

            let key = normPath;
            let seriesFolder = '';
            if (isSeriesEp) {
                const parts = normPath.split('/');
                parts.pop();
                if (parts.length > 1 && /^(season|temporada|s\d{1,2}|extras|specials)$/i.test(parts[parts.length - 1])) {
                    parts.pop();
                }
                seriesFolder = parts.join('/');
                key = 'series:' + (f.tmdb_id ? String(f.tmdb_id) : seriesFolder.toLowerCase());
            } else {
                key = 'movie:' + (f.tmdb_id ? String(f.tmdb_id) : normPath.toLowerCase());
            }

            const existing = map.get(key);
            const prog = Number(f.progress_seconds || 0);
            const finished = Boolean(f.is_finished);
            const lw = Number(f.last_watched || 0);

            if (!existing) {
                map.set(key, {
                    ...f,
                    _key: key,
                    _isSeries: isSeriesEp,
                    _seriesFolder: seriesFolder,
                    _playPath: f.path,
                    _anyUnwatched: !finished && prog < 60,
                    _allFinished: finished,
                    _bestProgress: prog,
                    _lastWatched: lw,
                    _episodeCount: 1
                });
            } else {
                existing._episodeCount += 1;
                if (!finished && prog < 60) existing._anyUnwatched = true;
                if (!finished) existing._allFinished = false;
                if (lw > existing._lastWatched) existing._lastWatched = lw;
                if (prog > existing._bestProgress && !finished) {
                    existing._bestProgress = prog;
                    existing._playPath = f.path;
                }
                if (!existing.tmdb_backdrop && f.tmdb_backdrop) existing.tmdb_backdrop = f.tmdb_backdrop;
                if (!existing.tmdb_poster && f.tmdb_poster) existing.tmdb_poster = f.tmdb_poster;
                if (!existing.tmdb_overview && f.tmdb_overview) existing.tmdb_overview = f.tmdb_overview;
            }
        }

        return Array.from(map.values()).map(item => {
            const yearNum = parseInt(String(item.tmdb_year || item.year || '').slice(0, 4), 10) || 0;
            const ratingNum = parseFloat(item.tmdb_vote_average || 0) || 0;
            const durMin = Math.round(Number(item.duration_sec || 0) / 60);
            const audioStr = [
                Array.isArray(item.audio_tracks) ? item.audio_tracks.map(a => (a && (a.language || a.lang || a.title)) || a).join(' ') : (item.audio_tracks || ''),
                item.language || ''
            ].join(' ').toLowerCase();

            return {
                ...item,
                _year: yearNum,
                _rating: ratingNum,
                _durMin: durMin,
                _isFav: Number(item.rating || 0) === 1,
                _hasSpanishAudio: /\b(es|spa|lat|esp|spanish|español|castellano|latino)\b/i.test(audioStr),
                _blob: normalizeTextBlob(item),
                _genresLower: normStr(item.tmdb_genres || item.genre || ''),
                _genresList: String(item.tmdb_genres || item.genre || '').split(',').map(s => normStr(s)).filter(Boolean),
                _directorsList: String(item.tmdb_director || '').split(',').map(s => normStr(s)).filter(Boolean)
            };
        });
    }

    function matchesVibe(item, vibeId) {
        const v = VIBE_OPTIONS.find(x => x.id === vibeId);
        if (!v) return false;
        if ((v.genres || []).some(g => item._genresLower.includes(normStr(g)))) return true;
        return (v.keywords || []).some(k => item._blob.includes(normStr(k)));
    }

    function buildIngredientOptions(pool) {
        const activePool = state.vibe.length > 0
            ? pool.filter(it => state.vibe.some(vId => matchesVibe(it, vId)))
            : pool;
        const targetPool = activePool.length > 0 ? activePool : pool;

        const themeCatalog = Array.isArray(window.CINE_THEME_CATALOG) ? window.CINE_THEME_CATALOG : [];
        const options = [];

        for (let i = 0; i < themeCatalog.length; i++) {
            const t = themeCatalog[i];
            const rawTerms = t && (Array.isArray(t.terms) ? t.terms : (Array.isArray(t.keywords) ? t.keywords : null));
            if (!t || !rawTerms) continue;
            const normTerms = rawTerms.map(normStr).filter(Boolean);
            const count = targetPool.filter(it => normTerms.some(kw => it._blob.includes(kw))).length;
            if (count > 0) {
                const rawId = String(t.id || '');
                const optId = rawId.startsWith('theme:') ? rawId : ('theme:' + rawId);
                const rawIcon = String(t.icon || '');
                options.push({
                    id: optId,
                    kind: 'theme',
                    label: (!rawIcon.startsWith('fa-') && rawIcon) ? (rawIcon + ' ' + t.label) : t.label,
                    faIcon: rawIcon.startsWith('fa-') ? rawIcon : '',
                    terms: normTerms,
                    count
                });
            }
        }

        const dirCounts = new Map();
        for (let i = 0; i < targetPool.length; i++) {
            const rawDir = String(targetPool[i].tmdb_director || '').trim();
            if (!rawDir) continue;
            rawDir.split(',').map(s => s.trim()).filter(Boolean).forEach(d => {
                dirCounts.set(d, (dirCounts.get(d) || 0) + 1);
            });
        }

        Array.from(dirCounts.entries())
            .filter(e => e[1] >= 2)
            .sort((a, b) => b[1] - a[1])
            .slice(0, 6)
            .forEach(([dirName, count]) => {
                options.push({
                    id: 'dir:' + dirName,
                    kind: 'director',
                    label: '🎥 ' + dirName,
                    director: normStr(dirName),
                    count
                });
            });

        return options.sort((a, b) => b.count - a.count).slice(0, 14);
    }

    function matchesIngredient(item, ingId, ingList) {
        if (ingId.startsWith('theme:')) {
            const t = (window.CINE_THEME_CATALOG || []).find(x => x && (x.id === ingId || ('theme:' + x.id) === ingId));
            const rawTerms = t && (Array.isArray(t.terms) ? t.terms : (Array.isArray(t.keywords) ? t.keywords : null));
            if (!rawTerms) return false;
            return rawTerms.some(kw => item._blob.includes(normStr(kw)));
        }
        if (ingId.startsWith('dir:')) {
            const dir = normStr(ingId.slice(4));
            return Boolean(dir) && normStr(item.tmdb_director || '').includes(dir);
        }
        const opt = (ingList || []).find(x => x.id === ingId);
        if (!opt) return false;
        const optTerms = Array.isArray(opt.terms) ? opt.terms : opt.keywords;
        if (Array.isArray(optTerms)) return optTerms.some(kw => item._blob.includes(normStr(kw)));
        if (opt.director) return normStr(item.tmdb_director || '').includes(normStr(opt.director));
        return false;
    }

    function matchesFormat(item, fmtId) {
        if (fmtId === 'movie') return !item._isSeries;
        if (fmtId === 'series') return Boolean(item._isSeries);
        if (fmtId === 'short') return !item._isSeries && item._durMin > 0 && item._durMin <= 95;
        if (fmtId === 'epic') return !item._isSeries && item._durMin >= 120;
        return false;
    }

    function matchesEraPace(item, epId) {
        if (epId === 'classic') return item._year > 0 && item._year < 2000;
        if (epId === 'millennial') return item._year >= 2000 && item._year < 2020;
        if (epId === 'modern') return item._year >= 2020;
        if (epId === 'intense') {
            return ['accion', 'thriller', 'terror', 'crimen', 'aventura', 'suspense'].some(g => item._genresLower.includes(g))
                || ['chase', 'survival', 'explosion', 'battle', 'heist', 'murder'].some(k => item._blob.includes(k));
        }
        if (epId === 'atmospheric') {
            return ['drama', 'misterio', 'ciencia ficcion', 'documental', 'historia'].some(g => item._genresLower.includes(g))
                || ['psychological', 'slow', 'surreal', 'solitude', 'dream', 'atmospheric'].some(k => item._blob.includes(k));
        }
        return false;
    }

    function matchesDiscovery(item, dId) {
        if (dId === 'safe') return item._rating >= 7.5;
        if (dId === 'hidden_gem') return item._rating >= 6.2 && item._rating < 7.5;
        if (dId === 'surprise') return true;
        return false;
    }

    function matchesAffinity(item, affId) {
        if (affId === 'unwatched') return item._anyUnwatched || !item._allFinished;
        if (affId === 'audio_es') return item._hasSpanishAudio;
        if (affId === 'favorites') return item._isFav;
        return false;
    }

    function scorePool(pool, ingOptions) {
        const seenKeys = new Set(loadJsonList(SEEN_STORAGE_KEY));
        const hasAnyFilter = state.vibe.length + state.ingredients.length + state.format.length + state.eraPace.length + state.discovery.length + state.affinity.length > 0;
        const isSurprise = state.discovery.includes('surprise');

        const scored = pool.map((item, idx) => {
            const uKey = getItemUniqueKey(item);
            if (state.dismissed.has(uKey)) {
                return { item, score: -9999, affinityPct: 10, reasons: [] };
            }

            let score = 0;
            let maxPossible = 0;
            const reasons = [];

            if (state.vibe.length > 0) {
                maxPossible += 30;
                const matchedVibes = state.vibe.filter(vId => matchesVibe(item, vId));
                if (matchedVibes.length > 0) {
                    score += 30;
                    const vObj = VIBE_OPTIONS.find(v => v.id === matchedVibes[0]);
                    if (vObj) reasons.push(vObj.label);
                }
            }

            if (state.ingredients.length > 0) {
                maxPossible += 26;
                const matchedIngs = state.ingredients.filter(id => matchesIngredient(item, id, ingOptions));
                if (matchedIngs.length > 0) {
                    score += Math.min(26, 20 + matchedIngs.length * 3);
                    const opt = ingOptions.find(o => o.id === matchedIngs[0]);
                    if (opt) reasons.push(opt.label);
                }
            }

            if (state.format.length > 0) {
                maxPossible += 14;
                const matchedFmt = state.format.filter(fId => matchesFormat(item, fId));
                if (matchedFmt.length > 0) {
                    score += 14;
                    const fObj = FORMAT_OPTIONS.find(f => f.id === matchedFmt[0]);
                    if (fObj) reasons.push(fObj.label);
                }
            }

            if (state.eraPace.length > 0) {
                maxPossible += 12;
                const matchedEp = state.eraPace.filter(id => matchesEraPace(item, id));
                if (matchedEp.length > 0) {
                    score += Math.min(12, 8 + matchedEp.length * 2);
                    const eObj = ERA_PACE_OPTIONS.find(e => e.id === matchedEp[0]);
                    if (eObj) reasons.push(eObj.label);
                }
            }

            if (state.discovery.length > 0) {
                maxPossible += 10;
                if (state.discovery.includes('safe') && item._rating >= 7.5) {
                    score += 10;
                    reasons.push('🏆 ' + item._rating.toFixed(1));
                } else if (state.discovery.includes('hidden_gem') && item._rating >= 6.2 && item._rating < 7.5) {
                    score += 11;
                    reasons.push('💎 Joya ' + item._rating.toFixed(1));
                } else if (isSurprise) {
                    score += 5;
                }
            }

            if (state.affinity.length > 0) {
                maxPossible += 10;
                const matchedAff = state.affinity.filter(aId => matchesAffinity(item, aId));
                if (matchedAff.length > 0) {
                    score += Math.min(10, 6 + matchedAff.length * 2);
                    const aObj = AFFINITY_OPTIONS.find(a => a.id === matchedAff[0]);
                    if (aObj) reasons.push(aObj.label);
                }
            }

            // Tie-breakers suaves (sin aplastar la rotación)
            if (!isSurprise && item._rating > 0) {
                score += Math.min(3, item._rating * 0.3);
            }
            if (item._anyUnwatched) score += 2.0;
            if (item.tmdb_poster || item.tmdb_backdrop) score += 1.0;

            // Penalización anti-repetición para títulos ya sugeridos recientemente
            if (seenKeys.has(uKey)) {
                score -= 28;
            }

            // Rotación determinista amplia al pulsar Recombinar o Sorpresa
            const hash = ((idx * 2654435761 + (state.seed + 1) * 40503) >>> 0) % 1000;
            const jitterScale = isSurprise ? 22 : (state.seed > 0 ? 14 : 3.5);
            const total = score + (hash / 1000) * jitterScale;

            let affinityPct = 88;
            if (hasAnyFilter && maxPossible > 0) {
                const ratio = Math.min(1, Math.max(0, score) / (maxPossible + 4));
                affinityPct = Math.round(68 + ratio * 31);
            } else {
                affinityPct = Math.round(80 + Math.min(18, (item._rating || 6.5) * 1.8));
            }
            affinityPct = Math.max(55, Math.min(99, affinityPct));

            return { item, score: total, affinityPct, reasons: reasons.slice(0, 3) };
        });

        scored.sort((a, b) => b.score - a.score);
        return scored.filter(x => x.score > -500);
    }

    function countResonating(pool, ingOptions) {
        const hasAny = state.vibe.length + state.ingredients.length + state.format.length + state.eraPace.length + state.discovery.length + state.affinity.length > 0;
        if (!hasAny) return pool.length;
        return pool.filter(item => {
            if (state.vibe.length > 0 && !state.vibe.some(v => matchesVibe(item, v))) return false;
            if (state.ingredients.length > 0 && !state.ingredients.some(id => matchesIngredient(item, id, ingOptions))) return false;
            if (state.format.length > 0 && !state.format.some(f => matchesFormat(item, f))) return false;
            if (state.eraPace.length > 0 && !state.eraPace.some(e => matchesEraPace(item, e))) return false;
            if (state.discovery.length > 0 && !state.discovery.some(d => matchesDiscovery(item, d))) return false;
            if (state.affinity.length > 0 && !state.affinity.some(a => matchesAffinity(item, a))) return false;
            return true;
        }).length;
    }

    function formatWatchStatus(item) {
        if (!item) return 'Sin registro';
        const lw = Number(item._lastWatched || 0);
        let dateLabel = '';
        if (lw > 0) {
            const d = new Date(lw * 1000);
            const diffDays = Math.floor((Date.now() - d.getTime()) / 86400000);
            const rel = diffDays <= 0 ? 'hoy' : (diffDays === 1 ? 'ayer' : `hace ${diffDays} días`);
            dateLabel = `${d.toLocaleDateString('es-MX', { day: 'numeric', month: 'short', year: 'numeric' })} (${rel})`;
        }
        if (item._allFinished) {
            return dateLabel ? `📅 Vista el ${dateLabel} · Terminada ✅` : '✅ Vista completa';
        }
        if (item._bestProgress > 60) {
            const min = Math.round(item._bestProgress / 60);
            return dateLabel ? `⏳ En progreso (min ${min}) · Última vez: ${dateLabel}` : `⏳ En progreso (min ${min})`;
        }
        return '✨ Sin explorar en tu biblioteca';
    }

    function computeSimilarity(a, b) {
        if (!a || !b || a._key === b._key) return { score: 0, reasons: [] };
        let score = 0;
        const reasons = [];

        if (a.tmdb_collection_id && b.tmdb_collection_id && a.tmdb_collection_id === b.tmdb_collection_id) {
            score += 45;
            reasons.push('Misma Saga');
        }

        const sharedDirs = a._directorsList.filter(d => b._directorsList.includes(d));
        if (sharedDirs.length > 0) {
            score += 26;
            reasons.push('Director: ' + sharedDirs[0]);
        }

        const sharedGenres = a._genresList.filter(g => b._genresList.includes(g));
        if (sharedGenres.length > 0) {
            score += Math.min(24, sharedGenres.length * 10);
            reasons.push(sharedGenres[0]);
        }

        const themes = Array.isArray(window.CINE_THEME_CATALOG) ? window.CINE_THEME_CATALOG : [];
        for (let i = 0; i < themes.length; i++) {
            const t = themes[i];
            const terms = (t.terms || []).map(normStr);
            if (terms.some(k => a._blob.includes(k)) && terms.some(k => b._blob.includes(k))) {
                score += 18;
                reasons.push(t.label);
                break;
            }
        }

        if (a._year && b._year && Math.abs(a._year - b._year) <= 6) {
            score += 5;
        }
        if (b._rating >= 7.5) score += 4;

        return { score, reasons: reasons.slice(0, 3) };
    }

    function buildUniverseGraph(centerItem, pool) {
        const W = 720;
        const H = 460;
        const cx = W / 2;
        const cy = H / 2;

        if (!centerItem) return { nodes: [], edges: [] };

        const scored = pool
            .map(it => ({ item: it, ...computeSimilarity(centerItem, it) }))
            .filter(x => x.score > 0)
            .sort((a, b) => b.score - a.score);

        const level1 = scored.slice(0, 8);
        const usedKeys = new Set([centerItem._key, ...level1.map(x => x.item._key)]);

        const nodes = [{
            item: centerItem,
            x: cx,
            y: cy,
            level: 0,
            reason: 'Pensamiento central'
        }];
        const edges = [];

        level1.forEach((entry, i) => {
            const angle = (i / Math.max(1, level1.length)) * Math.PI * 2 - Math.PI / 2;
            const radius = 128 + (i % 2) * 24;
            const nx = Math.round(cx + Math.cos(angle) * radius);
            const ny = Math.round(cy + Math.sin(angle) * radius);
            nodes.push({
                item: entry.item,
                x: nx,
                y: ny,
                level: 1,
                reason: entry.reasons.join(' · ') || 'Afinidad directa'
            });
            edges.push({ x1: cx, y1: cy, x2: nx, y2: ny, level: 1 });

            // 1 nodo satélite de 2do nivel por cada par de neuronas principales
            if (i % 2 === 0 && nodes.length < 15) {
                const sub = pool
                    .filter(cand => !usedKeys.has(cand._key))
                    .map(cand => ({ item: cand, ...computeSimilarity(entry.item, cand) }))
                    .filter(s => s.score > 14)
                    .sort((a, b) => b.score - a.score)[0];
                if (sub) {
                    usedKeys.add(sub.item._key);
                    const subAngle = angle + (i % 4 === 0 ? 0.24 : -0.24);
                    const subR = 205;
                    const sx = Math.round(Math.max(46, Math.min(W - 46, cx + Math.cos(subAngle) * subR)));
                    const sy = Math.round(Math.max(46, Math.min(H - 46, cy + Math.sin(subAngle) * subR)));
                    nodes.push({
                        item: sub.item,
                        x: sx,
                        y: sy,
                        level: 2,
                        reason: sub.reasons.join(' · ') || ('Conectada vía ' + getDisplayTitle(entry.item))
                    });
                    edges.push({ x1: nx, y1: ny, x2: sx, y2: sy, level: 2 });
                }
            }
        });

        return { nodes, edges };
    }

    function getRecentThoughts(pool) {
        const watched = pool
            .filter(it => it._lastWatched > 0 || it._bestProgress > 60)
            .sort((a, b) => (b._lastWatched - a._lastWatched) || (b._bestProgress - a._bestProgress))
            .slice(0, 6);

        const thoughtKeys = loadJsonList(THOUGHTS_STORAGE_KEY);
        const fromSinapsis = thoughtKeys
            .map(k => pool.find(it => getItemUniqueKey(it) === k))
            .filter(Boolean)
            .slice(0, 3);

        const combined = [];
        const seen = new Set();
        [...watched, ...fromSinapsis].forEach(it => {
            if (!seen.has(it._key)) {
                seen.add(it._key);
                combined.push(it);
            }
        });

        if (combined.length === 0) {
            return [...pool].sort((a, b) => b._rating - a._rating).slice(0, 6);
        }
        return combined.slice(0, 8);
    }

    function renderSynapseSvg(resonatingCount) {
        const s1 = state.vibe.length > 0;
        const s2 = state.ingredients.length > 0;
        const s3 = state.format.length > 0;
        const s4 = state.eraPace.length > 0;
        const s5 = state.discovery.length > 0;
        const s6 = state.affinity.length > 0;
        const sFinal = state.step === 7;

        const c1 = s1 ? '#10b981' : (state.step === 1 ? '#34d399' : '#3f3f46');
        const c2 = s2 ? '#06b6d4' : (state.step === 2 ? '#22d3ee' : '#3f3f46');
        const c3 = s3 ? '#8b5cf6' : (state.step === 3 ? '#a78bfa' : '#3f3f46');
        const c4 = s4 ? '#ec4899' : (state.step === 4 ? '#f472b6' : '#3f3f46');
        const c5 = s5 ? '#f59e0b' : (state.step === 5 ? '#fbbf24' : '#3f3f46');
        const c6 = s6 ? '#38bdf8' : (state.step === 6 ? '#7dd3fc' : '#3f3f46');
        const cCore = sFinal ? '#10b981' : (s1 || s2 || s3 || s4 || s5 || s6 ? '#a78bfa' : '#52525b');

        return `
        <div class="relative rounded-xl bg-black/45 border border-white/10 px-3 py-2 overflow-hidden">
            <svg viewBox="0 0 600 84" class="w-full h-16 md:h-20 select-none" aria-hidden="true">
                <defs>
                    <filter id="krk-syn-glow" x="-30%" y="-30%" width="160%" height="160%">
                        <feGaussianBlur stdDeviation="3" result="blur"/>
                        <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
                    </filter>
                </defs>
                <line x1="45" y1="42" x2="130" y2="24" stroke="${c1}" stroke-width="${s1 ? 2.4 : 1.1}" stroke-opacity="${s1 ? 0.9 : 0.35}"/>
                <line x1="45" y1="42" x2="130" y2="60" stroke="${c1}" stroke-width="${s1 ? 2.0 : 1.1}" stroke-opacity="${s1 ? 0.8 : 0.3}"/>
                <line x1="130" y1="24" x2="220" y2="42" stroke="${c2}" stroke-width="${s2 ? 2.4 : 1.1}" stroke-opacity="${s2 ? 0.9 : 0.35}"/>
                <line x1="130" y1="60" x2="220" y2="42" stroke="${c2}" stroke-width="${s2 ? 2.0 : 1.1}" stroke-opacity="${s2 ? 0.8 : 0.3}"/>
                <line x1="220" y1="42" x2="310" y2="24" stroke="${c3}" stroke-width="${s3 ? 2.4 : 1.1}" stroke-opacity="${s3 ? 0.9 : 0.35}"/>
                <line x1="310" y1="24" x2="395" y2="56" stroke="${c4}" stroke-width="${s4 ? 2.4 : 1.1}" stroke-opacity="${s4 ? 0.9 : 0.35}"/>
                <line x1="395" y1="56" x2="475" y2="34" stroke="${c5}" stroke-width="${s5 ? 2.4 : 1.1}" stroke-opacity="${s5 ? 0.9 : 0.35}"/>
                <line x1="475" y1="34" x2="550" y2="42" stroke="${s6 || sFinal ? '#10b981' : c6}" stroke-width="${s6 || sFinal ? 2.8 : 1.2}" stroke-opacity="${s6 || sFinal ? 0.95 : 0.4}"/>

                <circle cx="45" cy="42" r="${s1 ? 7 : 5}" fill="${c1}" filter="${s1 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="130" cy="24" r="${s2 ? 7 : 5}" fill="${c2}" filter="${s2 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="130" cy="60" r="${s2 ? 5.5 : 4}" fill="${c2}" opacity="0.8"/>
                <circle cx="220" cy="42" r="${s3 ? 7 : 5}" fill="${c3}" filter="${s3 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="310" cy="24" r="${s4 ? 7 : 5}" fill="${c4}" filter="${s4 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="395" cy="56" r="${s5 ? 7 : 5}" fill="${c5}" filter="${s5 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="475" cy="34" r="${s6 ? 7 : 5}" fill="${c6}" filter="${s6 ? 'url(#krk-syn-glow)' : ''}"/>
                <circle cx="550" cy="42" r="${sFinal ? 13 : 9}" fill="${cCore}" opacity="0.22"/>
                <circle cx="550" cy="42" r="${sFinal ? 8.5 : 6}" fill="${cCore}" filter="url(#krk-syn-glow)"/>
            </svg>
            <div class="flex items-center justify-between text-[11px] text-zinc-400 px-1">
                <span class="truncate">1.Vibra → 2.Temas → 3.Formato → 4.Época → 5.Descubrir → 6.Pulso</span>
                <span class="font-bold text-emerald-300 shrink-0 ml-2">⚡ ${resonatingCount} resonando</span>
            </div>
        </div>`;
    }

    function renderStepBody(pool, ingOptions) {
        if (state.step === 7) {
            return renderRevealBody(pool, ingOptions);
        }

        let title = '';
        let subtitle = '';
        let items = [];
        let selected = [];
        let stepKey = '';

        if (state.step === 1) {
            title = '1. ¿Qué vibra buscas hoy?';
            subtitle = 'Elige una o varias energías para activar la sinapsis';
            stepKey = 'vibe';
            selected = state.vibe;
            items = VIBE_OPTIONS.map(v => ({ id: v.id, label: v.label, count: pool.filter(it => matchesVibe(it, v.id)).length })).filter(x => x.count > 0);
        } else if (state.step === 2) {
            title = '2. Ingredientes, temas o directores';
            subtitle = 'Temáticas y directores reales disponibles en tu colección';
            stepKey = 'ingredients';
            selected = state.ingredients;
            items = ingOptions;
        } else if (state.step === 3) {
            title = '3. Formato y duración';
            subtitle = '¿Película, serie para maratonear o duración específica?';
            stepKey = 'format';
            selected = state.format;
            items = FORMAT_OPTIONS.map(f => ({ id: f.id, label: f.label, count: pool.filter(it => matchesFormat(it, f.id)).length })).filter(x => x.count > 0);
        } else if (state.step === 4) {
            title = '4. Época y ritmo';
            subtitle = 'Separa clásicos de estrenos y ritmo intenso vs atmosférico';
            stepKey = 'eraPace';
            selected = state.eraPace;
            items = ERA_PACE_OPTIONS.map(e => ({ id: e.id, label: e.label, count: pool.filter(it => matchesEraPace(it, e.id)).length })).filter(x => x.count > 0);
        } else if (state.step === 5) {
            title = '5. Nivel de descubrimiento';
            subtitle = '¿Quieres ir a la segura, encontrar una joya oculta o sorpresa?';
            stepKey = 'discovery';
            selected = state.discovery;
            items = DISCOVERY_OPTIONS.map(d => ({ id: d.id, label: d.label, count: pool.filter(it => matchesDiscovery(it, d.id)).length })).filter(x => x.count > 0);
        } else {
            title = '6. Pulso final';
            subtitle = 'Afina por títulos sin ver, audio en español o favoritos';
            stepKey = 'affinity';
            selected = state.affinity;
            items = AFFINITY_OPTIONS.map(a => ({ id: a.id, label: a.label, count: pool.filter(it => matchesAffinity(it, a.id)).length })).filter(x => x.count > 0);
        }

        const pillsHtml = items.length > 0
            ? items.map(opt => {
                const isSelected = selected.includes(opt.id);
                const iconEl = opt.faIcon
                    ? `<i class="fa-solid ${safeEscHtml(opt.faIcon)} ${isSelected ? 'text-emerald-300' : 'text-zinc-400'} text-xs"></i>`
                    : '';
                return `
                    <button type="button" onclick="window._synapseTogglePill('${safeEscStr(stepKey)}', '${safeEscStr(opt.id)}')"
                        class="tv-focusable inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs md:text-sm font-semibold border transition active:scale-95
                        ${isSelected
                            ? 'bg-emerald-500/20 border-emerald-400 text-white shadow-[0_0_14px_rgba(16,185,129,0.28)]'
                            : 'bg-white/[0.04] hover:bg-white/[0.09] border-white/15 text-zinc-200'}">
                        ${iconEl}
                        <span>${safeEscHtml(opt.label)}</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded-md ${isSelected ? 'bg-emerald-400/25 text-emerald-200' : 'bg-white/10 text-zinc-400'}">${opt.count}</span>
                    </button>`;
            }).join('')
            : '<p class="text-xs text-zinc-400">No hay opciones específicas para esta combinación; avanza al siguiente paso.</p>';

        const stepDotsHtml = [1, 2, 3, 4, 5, 6].map(n => {
            const isCur = state.step === n;
            const isDone = state.step > n;
            return `<button type="button" onclick="window._synapseSetStep(${n})" title="Paso ${n}"
                class="tv-focusable h-1.5 flex-1 rounded-full transition-all ${isCur ? 'bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.7)]' : (isDone ? 'bg-violet-500' : 'bg-white/15 hover:bg-white/30')}"></button>`;
        }).join('');

        return `
            <div class="space-y-3">
                <div class="flex items-center gap-2">
                    <span class="text-[10px] font-black uppercase tracking-wider text-emerald-300 shrink-0">Paso ${state.step}/6</span>
                    <div class="flex items-center gap-1 flex-1">${stepDotsHtml}</div>
                </div>
                <div>
                    <h3 class="text-base md:text-lg font-extrabold text-white">${safeEscHtml(title)}</h3>
                    <p class="text-xs text-zinc-400">${safeEscHtml(subtitle)}</p>
                </div>
                <div class="flex flex-wrap gap-2">
                    ${pillsHtml}
                </div>
            </div>`;
    }

    function renderRevealBody(pool, ingOptions) {
        const scored = scorePool(pool, ingOptions);
        state.lastResults = scored.slice(0, 24);

        if (state.lastResults.length === 0) {
            return `<div class="p-6 text-center text-zinc-400 text-sm">No quedaron títulos disponibles; prueba reiniciar o limpiar descartes.</div>`;
        }

        const top = state.lastResults[0];
        const topItem = top.item;
        const topKey = getItemUniqueKey(topItem);
        pushUniqueHistory(SEEN_STORAGE_KEY, topKey, 35);
        pushUniqueHistory(THOUGHTS_STORAGE_KEY, topKey, 8);

        const title = getDisplayTitle(topItem);
        const bgUrl = getImgUrl(topItem.tmdb_backdrop || topItem.tmdb_poster, 'w780') || '/assets/default_cover.png';
        const posterUrl = getImgUrl(topItem.tmdb_poster || topItem.tmdb_backdrop, 'w342');
        const year = topItem._year ? String(topItem._year) : '';
        const rating = topItem._rating > 0 ? `★ ${topItem._rating.toFixed(1)}` : '';
        const overview = topItem.tmdb_overview || '';
        const reasonsHtml = top.reasons.map(r =>
            `<span class="px-2 py-0.5 rounded-md bg-white/15 border border-white/15 text-[11px] font-semibold text-white">${safeEscHtml(r)}</span>`
        ).join('');

        const alts = state.lastResults.slice(1, 5);
        const altsHtml = alts.map((entry, i) => {
            const idx = i + 1;
            const it = entry.item;
            const t = getDisplayTitle(it);
            const img = getImgUrl(it.tmdb_poster || it.tmdb_backdrop, 'w342') || '/assets/default_cover.png';
            return `
                <button type="button" onclick="window._synapsePlay(${idx})"
                    class="tv-focusable group flex items-center gap-2.5 p-2 rounded-lg bg-white/[0.04] hover:bg-white/[0.1] border border-white/10 text-left transition">
                    <img src="${safeEscHtml(img)}" alt="${safeEscHtml(t)}" class="w-10 h-14 object-cover rounded-md shrink-0 bg-zinc-900">
                    <div class="min-w-0 flex-1">
                        <div class="text-xs font-bold text-white truncate group-hover:text-emerald-300 transition">${safeEscHtml(t)}</div>
                        <div class="text-[10px] text-emerald-400 font-bold">${entry.affinityPct}% afinidad${it._year ? ' · ' + it._year : ''}</div>
                    </div>
                </button>`;
        }).join('');

        return `
            <div class="space-y-3">
                <div class="relative rounded-xl overflow-hidden border border-emerald-400/35 bg-zinc-950 shadow-2xl">
                    <div class="absolute inset-0 bg-cover bg-center opacity-50" style="background-image:url('${safeEscStr(bgUrl)}')"></div>
                    <div class="absolute inset-0 bg-gradient-to-t from-[#090b10] via-[#090b10]/75 to-black/30"></div>
                    <div class="relative z-10 p-4 md:p-5 flex flex-col sm:flex-row gap-4 items-start sm:items-end">
                        ${posterUrl ? `<img src="${safeEscHtml(posterUrl)}" alt="${safeEscHtml(title)}" class="hidden sm:block w-24 h-36 object-cover rounded-lg border border-white/20 shadow-xl shrink-0">` : ''}
                        <div class="flex-1 min-w-0 space-y-2">
                            <div class="flex flex-wrap items-center gap-2">
                                <span class="px-2.5 py-0.5 rounded-md bg-emerald-500 text-black text-[11px] font-black shadow">🧠 ${top.affinityPct}% MATCH</span>
                                ${year ? `<span class="text-xs font-semibold text-zinc-300">${safeEscHtml(year)}</span>` : ''}
                                ${rating ? `<span class="text-xs font-bold text-amber-300">${safeEscHtml(rating)}</span>` : ''}
                                ${topItem._isSeries ? `<span class="text-[11px] px-2 py-0.5 rounded-md bg-cyan-500/20 text-cyan-200 border border-cyan-400/30">Serie</span>` : ''}
                            </div>
                            <h3 class="text-lg md:text-2xl font-black text-white leading-tight">${safeEscHtml(title)}</h3>
                            ${reasonsHtml ? `<div class="flex flex-wrap gap-1.5">${reasonsHtml}</div>` : ''}
                            ${overview ? `<p class="text-xs text-zinc-300 line-clamp-2 md:line-clamp-3">${safeEscHtml(overview)}</p>` : ''}
                            <div class="flex flex-wrap items-center gap-2 pt-1">
                                <button type="button" onclick="window._synapsePlay(0)"
                                    class="tv-focusable inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-white text-black hover:bg-emerald-50 text-xs font-extrabold shadow-lg transition">
                                    <i class="fa-solid fa-play"></i> ${topItem._isSeries ? 'Ver Serie' : 'Reproducir'}
                                </button>
                                <button type="button" onclick="window._synapseTrailer(0)"
                                    class="tv-focusable inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-red-600/90 hover:bg-red-500 border border-red-400/40 text-white text-xs font-bold transition">
                                    <i class="fa-brands fa-youtube"></i> Tráiler
                                </button>
                                <button type="button" onclick="window._synapseInfo(0)"
                                    class="tv-focusable inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-950/70 hover:bg-emerald-600/30 border border-emerald-500/35 text-emerald-200 text-xs font-bold transition">
                                    <i class="fa-solid fa-circle-info"></i> Info
                                </button>
                                <button type="button" onclick="window._synapseDismiss(0)"
                                    class="tv-focusable inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white/10 hover:bg-rose-600/30 border border-white/15 hover:border-rose-400/40 text-zinc-200 hover:text-white text-xs font-bold transition">
                                    👎 Ya la vi / Otra
                                </button>
                            </div>
                        </div>
                    </div>
                </div>

                ${alts.length > 0 ? `
                <div>
                    <div class="text-[11px] font-bold uppercase tracking-wider text-zinc-400 mb-1.5">Alternativas cercanas</div>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        ${altsHtml}
                    </div>
                </div>` : ''}
            </div>`;
    }

    function renderUniverseBody(pool) {
        const thoughts = getRecentThoughts(pool);
        if (pool.length === 0) {
            return '<div class="p-6 text-center text-zinc-400 text-sm">No hay videos disponibles para mapear el Universo Sináptico.</div>';
        }

        let centerItem = pool.find(it => it._key === state.universe.centerKey) || thoughts[0] || pool[0];
        state.universe.centerKey = centerItem._key;

        const graph = buildUniverseGraph(centerItem, pool);
        state.universe.nodes = graph.nodes;
        state.universe.edges = graph.edges;

        const selectedNode = graph.nodes.find(n => n.item._key === state.universe.selectedKey) || graph.nodes[0];
        state.universe.selectedKey = selectedNode ? selectedNode.item._key : '';

        const thoughtsBarHtml = thoughts.map(it => {
            const active = it._key === centerItem._key;
            const thumb = getImgUrl(it.tmdb_poster || it.tmdb_backdrop, 'w185') || '/assets/default_cover.png';
            const label = getDisplayTitle(it);
            return `
                <button type="button" onclick="window._synapseFocusNeuron('${safeEscStr(it._key)}')"
                    class="tv-focusable shrink-0 flex items-center gap-2 px-2.5 py-1.5 rounded-lg border text-left transition
                    ${active ? 'bg-emerald-500/20 border-emerald-400 text-white' : 'bg-white/[0.04] hover:bg-white/[0.09] border-white/10 text-zinc-300'}">
                    <img src="${safeEscHtml(thumb)}" alt="" class="w-5 h-7 object-cover rounded shrink-0 bg-zinc-900">
                    <span class="text-[11px] font-bold max-w-[120px] truncate">${safeEscHtml(label)}</span>
                </button>`;
        }).join('');

        const edgesSvg = graph.edges.map(e => `
            <line x1="${e.x1}" y1="${e.y1}" x2="${e.x2}" y2="${e.y2}"
                stroke="${e.level === 1 ? '#10b981' : '#8b5cf6'}"
                stroke-width="${e.level === 1 ? 2 : 1.3}"
                stroke-opacity="${e.level === 1 ? 0.55 : 0.35}"
                stroke-dasharray="${e.level === 2 ? '4 4' : ''}" />
        `).join('');

        const nodesHtml = graph.nodes.map(n => {
            const it = n.item;
            const img = getImgUrl(it.tmdb_poster || it.tmdb_backdrop, 'w185') || '/assets/default_cover.png';
            const isSel = it._key === state.universe.selectedKey;
            const statusBorder = it._allFinished
                ? 'border-emerald-400'
                : (it._bestProgress > 60 ? 'border-amber-400' : 'border-violet-400/70');
            const sizeCls = n.level === 0 ? 'w-16 h-24 z-20 ring-2 ring-emerald-400/50' : (n.level === 1 ? 'w-12 h-16 z-10' : 'w-10 h-14 z-10 opacity-90');
            const tx = n.x - (n.level === 0 ? 32 : (n.level === 1 ? 24 : 20));
            const ty = n.y - (n.level === 0 ? 48 : (n.level === 1 ? 32 : 28));

            return `
                <button type="button" onclick="window._synapseSelectNode('${safeEscStr(it._key)}')"
                    style="left:${tx}px; top:${ty}px;"
                    title="${safeEscHtml(getDisplayTitle(it))}"
                    class="tv-focusable absolute ${sizeCls} rounded-lg overflow-hidden border-2 ${statusBorder} ${isSel ? 'ring-2 ring-white scale-110' : 'hover:scale-110'} bg-zinc-950 shadow-[0_6px_20px_rgba(0,0,0,0.8)] transition-transform duration-200">
                    <img src="${safeEscHtml(img)}" alt="${safeEscHtml(getDisplayTitle(it))}" class="w-full h-full object-cover">
                    ${n.level === 0 ? '<span class="absolute bottom-0 inset-x-0 bg-black/80 text-[8px] font-black text-emerald-300 text-center py-0.5">CENTRO</span>' : ''}
                </button>`;
        }).join('');

        const selItem = selectedNode ? selectedNode.item : centerItem;
        const selThumb = getImgUrl(selItem.tmdb_poster || selItem.tmdb_backdrop, 'w185') || '/assets/default_cover.png';
        const watchStatusText = formatWatchStatus(selItem);

        return `
            <div class="space-y-3">
                <div class="space-y-1.5">
                    <div class="flex items-center justify-between gap-2">
                        <span class="text-[11px] font-extrabold uppercase tracking-wider text-zinc-400">💭 Últimos pensamientos</span>
                        <button type="button" onclick="window._synapseRandomNeuron()"
                            class="tv-focusable px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-[11px] font-bold text-amber-300 transition">
                            🎲 Pensamiento al azar
                        </button>
                    </div>
                    <div class="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
                        ${thoughtsBarHtml}
                    </div>
                </div>

                <div id="krk-universe-stage" class="relative w-full h-[300px] sm:h-[340px] rounded-xl bg-[#05070c] border border-white/10 overflow-hidden select-none touch-none">
                    <div class="absolute inset-0 opacity-30 pointer-events-none" style="background:radial-gradient(circle at center, rgba(16,185,129,0.18), rgba(139,92,246,0.08) 45%, transparent 72%);"></div>
                    <div id="krk-universe-world"
                        style="width:720px; height:460px; transform:translate(calc(50% - 360px + ${state.universe.panX}px), calc(50% - 230px + ${state.universe.panY}px)) scale(${state.universe.zoom}); transform-origin:center center;"
                        class="relative">
                        <svg viewBox="0 0 720 460" class="absolute inset-0 w-full h-full pointer-events-none">
                            ${edgesSvg}
                        </svg>
                        ${nodesHtml}
                    </div>

                    <div class="absolute top-2.5 right-2.5 z-30 flex items-center gap-1">
                        <button type="button" onclick="window._synapseUniverseZoom(0.18)" class="tv-focusable w-7 h-7 rounded-lg bg-black/75 hover:bg-white/20 border border-white/15 text-white text-xs font-bold">+</button>
                        <button type="button" onclick="window._synapseUniverseZoom(-0.18)" class="tv-focusable w-7 h-7 rounded-lg bg-black/75 hover:bg-white/20 border border-white/15 text-white text-xs font-bold">−</button>
                        <button type="button" onclick="window._synapseUniverseResetView()" class="tv-focusable px-2 h-7 rounded-lg bg-black/75 hover:bg-white/20 border border-white/15 text-zinc-300 text-[10px] font-bold">Centrar</button>
                    </div>

                    <div class="absolute bottom-2 left-2.5 z-30 hidden sm:flex items-center gap-2 text-[10px] text-zinc-400 bg-black/65 px-2 py-1 rounded-lg border border-white/10">
                        <span class="text-emerald-300">● Vista</span>
                        <span class="text-amber-300">● En progreso</span>
                        <span class="text-violet-300">● Sin explorar</span>
                    </div>
                </div>

                <div class="p-3 rounded-xl bg-white/[0.04] border border-white/10 flex flex-col sm:flex-row sm:items-center gap-3">
                    <div class="flex items-center gap-3 min-w-0 flex-1">
                        <img src="${safeEscHtml(selThumb)}" alt="" class="w-11 h-16 object-cover rounded-lg border border-white/15 shrink-0 bg-zinc-900">
                        <div class="min-w-0 flex-1">
                            <div class="text-sm font-black text-white truncate">${safeEscHtml(getDisplayTitle(selItem))} ${selItem._year ? `<span class="text-xs font-normal text-zinc-400">(${selItem._year})</span>` : ''}</div>
                            <div class="text-[11px] font-semibold text-emerald-300 mt-0.5">${safeEscHtml(watchStatusText)}</div>
                            <div class="text-[11px] text-zinc-400 truncate mt-0.5">🔗 ${safeEscHtml(selectedNode ? selectedNode.reason : '')}</div>
                        </div>
                    </div>
                    <div class="flex flex-wrap items-center gap-1.5 shrink-0">
                        <button type="button" onclick="window._synapsePlayByKey('${safeEscStr(selItem._key)}')"
                            class="tv-focusable px-3 py-1.5 rounded-lg bg-white hover:bg-emerald-50 text-black text-xs font-extrabold transition">
                            ▶ Reproducir
                        </button>
                        ${selItem._key !== centerItem._key ? `
                        <button type="button" onclick="window._synapseFocusNeuron('${safeEscStr(selItem._key)}')"
                            class="tv-focusable px-3 py-1.5 rounded-lg bg-violet-600/35 hover:bg-violet-600/55 border border-violet-400/40 text-violet-100 text-xs font-bold transition">
                            🧠 Expandir
                        </button>` : ''}
                        <button type="button" onclick="window._synapseInfoByKey('${safeEscStr(selItem._key)}')"
                            class="tv-focusable px-2.5 py-1.5 rounded-lg bg-emerald-950/70 hover:bg-emerald-600/30 border border-emerald-500/35 text-emerald-200 text-xs font-bold transition">
                            ⓘ Info
                        </button>
                    </div>
                </div>
            </div>`;
    }

    function bindUniverseInteractions() {
        const stage = document.getElementById('krk-universe-stage');
        if (!stage) return;
        let dragging = false;
        let startX = 0;
        let startY = 0;
        let origPanX = 0;
        let origPanY = 0;

        stage.onpointerdown = (e) => {
            if (e.target.closest('button')) return;
            dragging = true;
            startX = e.clientX;
            startY = e.clientY;
            origPanX = state.universe.panX;
            origPanY = state.universe.panY;
        };
        stage.onpointermove = (e) => {
            if (!dragging) return;
            state.universe.panX = Math.max(-260, Math.min(260, origPanX + (e.clientX - startX)));
            state.universe.panY = Math.max(-180, Math.min(180, origPanY + (e.clientY - startY)));
            const world = document.getElementById('krk-universe-world');
            if (world) {
                world.style.transform = `translate(calc(50% - 360px + ${state.universe.panX}px), calc(50% - 230px + ${state.universe.panY}px)) scale(${state.universe.zoom})`;
            }
        };
        stage.onpointerup = () => { dragging = false; };
        stage.onpointercancel = () => { dragging = false; };
        stage.onwheel = (e) => {
            e.preventDefault();
            window._synapseUniverseZoom(e.deltaY < 0 ? 0.1 : -0.1);
        };
    }

    function renderModal() {
        let modal = document.getElementById(MODAL_ID);
        if (!modal) {
            modal = document.createElement('div');
            modal.id = MODAL_ID;
            modal.className = 'fixed inset-0 z-[1400] bg-black/80 backdrop-blur-md flex items-center justify-center p-3 md:p-6';
            modal.addEventListener('click', (e) => {
                if (e.target === modal) window.closeVideoSynapseModal();
            });
            document.body.appendChild(modal);
        }

        const pool = buildUniqueVideoPool();
        const ingOptions = buildIngredientOptions(pool);
        const resonatingCount = countResonating(pool, ingOptions);

        const modeTabsHtml = `
            <div class="flex items-center gap-1 bg-black/45 p-1 rounded-lg border border-white/10">
                <button type="button" onclick="window._synapseSetMode('wizard')"
                    class="tv-focusable px-2.5 py-1 rounded-md text-[11px] font-bold transition ${state.mode === 'wizard' ? 'bg-violet-600 text-white shadow' : 'text-zinc-400 hover:text-white'}">
                    ⚡ Guiada
                </button>
                <button type="button" onclick="window._synapseSetMode('universe')"
                    class="tv-focusable px-2.5 py-1 rounded-md text-[11px] font-bold transition ${state.mode === 'universe' ? 'bg-emerald-600 text-white shadow' : 'text-zinc-400 hover:text-white'}">
                    🌌 Mapa Cerebral
                </button>
            </div>`;

        let bodyHtml = '';
        let footerHtml = '';

        if (state.mode === 'universe') {
            bodyHtml = renderUniverseBody(pool);
            footerHtml = `
                <button type="button" onclick="window._synapseSetMode('wizard')"
                    class="tv-focusable px-3 py-2 rounded-lg bg-violet-600/25 hover:bg-violet-600/40 border border-violet-400/40 text-xs font-bold text-violet-200 transition">
                    ⚡ Ir al Cuestionario
                </button>
                <button type="button" onclick="window.closeVideoSynapseModal()"
                    class="tv-focusable ml-auto px-3.5 py-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-xs font-bold text-white transition">
                    Cerrar
                </button>`;
        } else {
            bodyHtml = `
                ${renderSynapseSvg(resonatingCount)}
                ${renderStepBody(pool, ingOptions)}
            `;
            footerHtml = state.step < 7
                ? `
                    <div class="flex items-center gap-1.5 shrink-0">
                        <button type="button" onclick="window._synapseReset()" title="Reiniciar" aria-label="Reiniciar"
                            class="tv-focusable px-2.5 py-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-bold text-zinc-300 transition">
                            ↺
                        </button>
                        ${state.step > 1 ? `
                        <button type="button" onclick="window._synapseSetStep(${state.step - 1})"
                            class="tv-focusable px-3 py-2 rounded-lg bg-white/10 hover:bg-white/15 border border-white/15 text-xs font-bold text-white transition whitespace-nowrap">
                            ← Atrás
                        </button>` : ''}
                    </div>
                    <div class="flex items-center gap-1.5 ml-auto shrink-0">
                        ${state.step < 6 ? `
                        <button type="button" onclick="window._synapseSetStep(7)" title="Ver recomendación ahora"
                            class="tv-focusable px-2.5 py-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-xs font-bold text-emerald-300 transition whitespace-nowrap">
                            ⚡ Match
                        </button>
                        <button type="button" onclick="window._synapseSetStep(${state.step + 1})"
                            class="tv-focusable px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 border border-violet-400/40 text-xs font-extrabold text-white shadow-lg transition whitespace-nowrap">
                            Siguiente →
                        </button>` : `
                        <button type="button" onclick="window._synapseSetStep(7)"
                            class="tv-focusable px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-xs font-black text-black shadow-lg transition whitespace-nowrap">
                            🧠 Revelar Match →
                        </button>`}
                    </div>
                `
                : `
                    <button type="button" onclick="window._synapseReset()"
                        class="tv-focusable px-3 py-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-zinc-300 transition">
                        ← Nueva sinapsis
                    </button>
                    <div class="flex items-center gap-2 ml-auto">
                        <button type="button" onclick="window._synapseRecombine()"
                            class="tv-focusable px-3.5 py-2 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-xs font-bold text-white transition">
                            🔄 Recombinar
                        </button>
                        <button type="button" onclick="window._synapseApplyToCatalog()"
                            class="tv-focusable px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-xs font-black text-black shadow-lg transition">
                            🎯 Aplicar al catálogo
                        </button>
                    </div>
                `;
        }

        modal.innerHTML = `
            <div class="w-full max-w-3xl rounded-2xl bg-[#0d1017]/95 border border-white/15 shadow-[0_24px_80px_rgba(0,0,0,0.85)] overflow-hidden flex flex-col max-h-[86dvh] sm:max-h-[90vh]">
                <div class="shrink-0 px-4 md:px-6 pt-3.5 pb-3 border-b border-white/10 flex flex-wrap items-center justify-between gap-2">
                    <div class="flex items-center gap-2.5 min-w-0">
                        <span class="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500/30 to-emerald-500/30 border border-white/15 flex items-center justify-center text-base shrink-0">🧠</span>
                        <div class="min-w-0">
                            <h2 class="text-sm md:text-base font-black text-white truncate">Sinapsis Kraken</h2>
                            <p class="text-[11px] text-zinc-400 truncate">Conecta píldoras o explora tu mapa cerebral</p>
                        </div>
                    </div>
                    <div class="flex items-center gap-2">
                        ${modeTabsHtml}
                        <button type="button" onclick="window.closeVideoSynapseModal()" aria-label="Cerrar"
                            class="tv-focusable w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-zinc-300 hover:text-white flex items-center justify-center transition">
                            <i class="fa-solid fa-xmark"></i>
                        </button>
                    </div>
                </div>

                <div class="flex-1 min-h-0 p-4 md:p-5 space-y-3.5 overflow-y-auto">
                    ${bodyHtml}
                </div>

                <div class="shrink-0 px-4 md:px-6 py-3 border-t border-white/10 bg-black/50 flex flex-nowrap items-center gap-2">
                    ${footerHtml}
                </div>
            </div>`;

        if (state.mode === 'universe') bindUniverseInteractions();
    }

    function onKeyDown(e) {
        if (e.key === 'Escape' && document.getElementById(MODAL_ID)) {
            e.preventDefault();
            window.closeVideoSynapseModal();
        }
    }

    function defaultUniverseZoom() {
        return (window.innerWidth || 800) < 640 ? 0.68 : 0.88;
    }

    window.openVideoSynapseModal = function (initialMode) {
        if (initialMode === 'universe' || initialMode === 'wizard') state.mode = initialMode;
        if (!state.universe.centerKey) {
            state.universe.zoom = defaultUniverseZoom();
        }
        if (!state.escBound) {
            document.addEventListener('keydown', onKeyDown);
            state.escBound = true;
        }
        renderModal();
    };

    window.closeVideoSynapseModal = function () {
        const modal = document.getElementById(MODAL_ID);
        if (modal) modal.remove();
    };

    window._synapseSetMode = function (m) {
        state.mode = m === 'universe' ? 'universe' : 'wizard';
        if (state.mode === 'universe' && state.universe.zoom === 1) {
            state.universe.zoom = defaultUniverseZoom();
        }
        renderModal();
    };

    window._synapseTogglePill = function (stepKey, id) {
        const arr = state[stepKey];
        if (!Array.isArray(arr)) return;
        const idx = arr.indexOf(id);
        if (idx >= 0) arr.splice(idx, 1);
        else arr.push(id);
        renderModal();
    };

    window._synapseSetStep = function (step) {
        state.step = Math.max(1, Math.min(7, Number(step) || 1));
        renderModal();
    };

    window._synapseReset = function () {
        state.step = 1;
        state.vibe = [];
        state.ingredients = [];
        state.format = [];
        state.eraPace = [];
        state.discovery = [];
        state.affinity = [];
        state.seed = 0;
        state.dismissed.clear();
        renderModal();
    };

    window._synapseRecombine = function () {
        state.seed += 1;
        state.step = 7;
        renderModal();
    };

    window._synapseDismiss = function (idx) {
        const entry = state.lastResults[idx];
        if (entry && entry.item) {
            state.dismissed.add(getItemUniqueKey(entry.item));
        }
        state.step = 7;
        renderModal();
    };

    window._synapseFocusNeuron = function (key) {
        state.universe.centerKey = key;
        state.universe.selectedKey = key;
        state.universe.panX = 0;
        state.universe.panY = 0;
        renderModal();
    };

    window._synapseSelectNode = function (key) {
        state.universe.selectedKey = key;
        renderModal();
    };

    window._synapseRandomNeuron = function () {
        const pool = buildUniqueVideoPool();
        if (pool.length === 0) return;
        const pick = pool[Math.floor(Math.random() * pool.length)];
        window._synapseFocusNeuron(pick._key);
    };

    window._synapseUniverseZoom = function (delta) {
        state.universe.zoom = Math.max(0.50, Math.min(1.85, Number((state.universe.zoom + delta).toFixed(2))));
        const world = document.getElementById('krk-universe-world');
        if (world) {
            world.style.transform = `translate(calc(50% - 360px + ${state.universe.panX}px), calc(50% - 230px + ${state.universe.panY}px)) scale(${state.universe.zoom})`;
        }
    };

    window._synapseUniverseResetView = function () {
        state.universe.zoom = defaultUniverseZoom();
        state.universe.panX = 0;
        state.universe.panY = 0;
        const world = document.getElementById('krk-universe-world');
        if (world) {
            world.style.transform = `translate(calc(50% - 360px), calc(50% - 230px)) scale(${state.universe.zoom})`;
        }
    };

    function playItem(it) {
        if (!it) return;
        window.closeVideoSynapseModal();
        if (it._isSeries && it._seriesFolder && typeof window.openFolderPath === 'function') {
            window.openFolderPath(it._seriesFolder);
        } else if (typeof window.playNow === 'function') {
            window.playNow(it._playPath || it.path);
        }
    }

    function infoItem(it) {
        if (!it) return;
        window.closeVideoSynapseModal();
        if (it._isSeries && !it.tmdb_id && it._seriesFolder && typeof window.openFolderPath === 'function') {
            window.openFolderPath(it._seriesFolder);
        } else if (typeof window.showVideoInfoFromCard === 'function') {
            window.showVideoInfoFromCard(it._playPath || it.path);
        }
    }

    window._synapsePlay = function (idx) {
        const entry = state.lastResults[idx];
        if (entry && entry.item) playItem(entry.item);
    };

    window._synapseInfo = function (idx) {
        const entry = state.lastResults[idx];
        if (entry && entry.item) infoItem(entry.item);
    };

    window._synapsePlayByKey = function (key) {
        const node = state.universe.nodes.find(n => n.item._key === key);
        if (node) playItem(node.item);
    };

    window._synapseInfoByKey = function (key) {
        const node = state.universe.nodes.find(n => n.item._key === key);
        if (node) infoItem(node.item);
    };

    window._synapseTrailer = async function (idx) {
        const entry = state.lastResults[idx];
        if (!entry || !entry.item) return;
        const it = entry.item;
        const title = getDisplayTitle(it);
        if (it.tmdb_trailer && typeof window.openTrailerModal === 'function') {
            window.openTrailerModal(it.tmdb_trailer, title);
            return;
        }
        if (!it.tmdb_id) {
            if (typeof window.showToast === 'function') window.showToast('Sin tráiler disponible para este título', 'info');
            return;
        }
        try {
            const mediaType = it._isSeries ? 'tv' : 'movie';
            const res = await fetch(`/api/tmdb/details?id=${encodeURIComponent(it.tmdb_id)}&type=${mediaType}`);
            const data = await res.json();
            if (data && data.trailer_key && typeof window.openTrailerModal === 'function') {
                it.tmdb_trailer = data.trailer_key;
                window.openTrailerModal(data.trailer_key, title);
            } else if (typeof window.showToast === 'function') {
                window.showToast('Tráiler no disponible en TMDB', 'info');
            }
        } catch (_) {
            if (typeof window.showToast === 'function') window.showToast('No se pudo cargar el tráiler', 'error');
        }
    };

    window._synapseApplyToCatalog = function () {
        if (!Array.isArray(state.lastResults) || state.lastResults.length === 0) return;
        const matchedKeys = new Set();
        const dirPrefixes = [];
        for (let i = 0; i < state.lastResults.length; i++) {
            const it = state.lastResults[i].item;
            if (it.tmdb_id) matchedKeys.add('id:' + String(it.tmdb_id));
            if (it._seriesFolder) {
                const normDir = String(it._seriesFolder).replace(/\\/g, '/').replace(/\/$/, '').toLowerCase();
                matchedKeys.add('dir:' + normDir);
                dirPrefixes.push(normDir + '/');
            }
            if (it.path) {
                matchedKeys.add('path:' + String(it.path).replace(/\\/g, '/').toLowerCase());
            }
        }

        window.netflixActiveCineMix = {
            id: 'synapse_result',
            label: 'Sinapsis Kraken',
            fullLabel: 'Sinapsis Kraken',
            title: 'Sinapsis Kraken',
            icon: 'fa-brain',
            gradient: 'from-violet-700/35 to-black',
            border: 'border-violet-400/45',
            items: state.lastResults.map(r => r.item),
            matchFn: (src, parent) => {
                const s = (src && src.sample) ? src.sample : src;
                if (!s) return false;
                const tid = s.tmdb_id || (parent && parent.tmdb_id);
                if (tid && matchedKeys.has('id:' + String(tid))) return true;
                const pParent = String((parent && parent.path) || '').replace(/\\/g, '/').replace(/\/$/, '').toLowerCase();
                if (pParent && (matchedKeys.has('dir:' + pParent) || matchedKeys.has('path:' + pParent))) return true;
                const pSrc = String(s.path || '').replace(/\\/g, '/').toLowerCase();
                if (pSrc) {
                    if (matchedKeys.has('path:' + pSrc) || matchedKeys.has('dir:' + pSrc)) return true;
                    if (dirPrefixes.some(prefix => pSrc.startsWith(prefix))) return true;
                }
                return false;
            }
        };

        window.netflixGridRenderLimit = 84;
        window.closeVideoSynapseModal();
        if (typeof window.renderLib === 'function') window.renderLib();
    };
})();
