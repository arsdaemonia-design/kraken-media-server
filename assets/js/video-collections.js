/** Filas de Inicio por país, director y tema. Al abrir una se usa la misma página con portada que la de directores. */
(function () {
    // Los temas de CINE_THEME_CATALOG más estos: services/collections.py usa la misma lista en las TVs.
    const EXTRA_THEMES = [
        { id: 'theme:truestory', label: 'Basadas en hechos reales', icon: 'fa-newspaper', gradient: 'from-stone-600/35 to-black', border: 'border-stone-400/40', terms: ['based on true story', 'true story', 'biography', 'biopic', 'hechos reales', 'historia real'] },
        { id: 'theme:heroes', label: 'Superhéroes', icon: 'fa-mask', gradient: 'from-blue-700/35 to-black', border: 'border-blue-500/40', terms: ['superhero', 'super power', 'based on comic', 'superhéroe', 'superpoderes'] },
        { id: 'theme:war', label: 'Cine bélico', icon: 'fa-person-rifle', gradient: 'from-lime-800/35 to-black', border: 'border-lime-600/40', terms: ['world war ii', 'world war i', 'vietnam war', 'war', 'soldier', 'guerra mundial', 'soldado'] },
        { id: 'theme:revenge', label: 'Venganza', icon: 'fa-fire', gradient: 'from-red-800/35 to-black', border: 'border-red-500/40', terms: ['revenge', 'vengeance', 'vigilante', 'venganza'] },
        { id: 'theme:comingofage', label: 'Crecer y descubrirse', icon: 'fa-seedling', gradient: 'from-green-700/35 to-black', border: 'border-green-500/40', terms: ['coming of age', 'teenager', 'high school', 'adolescente', 'adolescencia'] },
        { id: 'theme:road', label: 'Viajes y carretera', icon: 'fa-road', gradient: 'from-yellow-700/35 to-black', border: 'border-yellow-500/40', terms: ['road trip', 'road movie', 'journey', 'hitchhiker', 'carretera'] },
        { id: 'theme:prison', label: 'Cárceles y fugas', icon: 'fa-lock', gradient: 'from-slate-600/35 to-black', border: 'border-slate-400/40', terms: ['prison', 'prison escape', 'jail', 'prisoner', 'cárcel', 'prisión'] },
        { id: 'theme:music', label: 'Música y escenarios', icon: 'fa-guitar', gradient: 'from-pink-700/35 to-black', border: 'border-pink-500/40', terms: ['musician', 'rock band', 'singer', 'musical', 'concert', 'cantante', 'banda de rock'] },
        { id: 'theme:sports', label: 'Deporte y superación', icon: 'fa-trophy', gradient: 'from-orange-600/35 to-black', border: 'border-orange-400/40', terms: ['sports', 'boxing', 'boxer', 'football', 'basketball', 'baseball', 'boxeo', 'boxeador', 'fútbol'] },
        { id: 'theme:xmas', label: 'Navidad', icon: 'fa-tree', gradient: 'from-emerald-800/35 to-black', border: 'border-emerald-500/40', terms: ['christmas', 'santa claus', 'navidad'] }
    ];
    const known = new Set(CINE_THEME_CATALOG.map(t => t.id));
    EXTRA_THEMES.forEach(t => { if (!known.has(t.id)) CINE_THEME_CATALOG.push(t); });

    const countriesOf = (src) => String(src.tmdb_country || '').split(',').map(c => c.trim().toUpperCase()).filter(Boolean);
    const directorsOf = (src) => String(src.tmdb_director || '').split(',').map(d => d.trim()).filter(Boolean);

    window.krkFlagImg = function (code, cls) {
        // Los emojis de bandera no se ven en Windows: se usan imágenes propias.
        return `<img src="/assets/flags/${encodeURIComponent(code)}.png" alt="" class="${cls}" loading="lazy" onerror="this.style.visibility='hidden'">`;
    };

    /** Filtro de las páginas de País, Director y Tema; null si el rol no es de estos. */
    window.krkCollectionMatcher = function (filter) {
        const role = filter && filter.role;
        if (role === 'País') return (src) => countriesOf(src).includes(filter.key);
        if (role === 'Tema') {
            const theme = CINE_THEME_CATALOG.find(t => t.id === filter.key);
            const match = theme && krkTermMatcher(theme.terms);
            return theme ? (src, parent) => match(_getShowNormSearchBlob(src, parent)) : null;
        }
        if (role === 'Director') {
            const wanted = normalizeText(filter.name);
            return (src) => directorsOf(src).some(d => normalizeText(d) === wanted);
        }
        return null;
    };

    function flatten(shows) {
        const out = [];
        shows.forEach(show => {
            if (!show || show.is_adult) return;
            const members = show.isCollection && Array.isArray(show.items) ? show.items : [show];
            members.forEach(m => { if (!(m.sample || m).is_adult) out.push(m); });
        });
        return out.sort((a, b) => Number((b.sample || b).tmdb_vote_average || 0) - Number((a.sample || a).tmdb_vote_average || 0));
    }

    function group(list, keysOf, min, limit) {
        const map = new Map();
        list.forEach(item => keysOf(item.sample || item).forEach(key => {
            if (!map.has(key)) map.set(key, []);
            map.get(key).push(item);
        }));
        return [...map.entries()].filter(([, items]) => items.length >= min)
            .sort((a, b) => b[1].length - a[1].length || String(a[0]).localeCompare(String(b[0]))).slice(0, limit);
    }

    /** Portada apaisada de una colección, sin repetir la de otra tarjeta de la misma fila mientras haya más. */
    function artPicker() {
        const used = new Set();
        const url = (raw, size) => (typeof window.normalizeMediaImageUrl === 'function' ? window.normalizeMediaImageUrl(raw, size) : raw) || '';
        return (items) => {
            const options = items.map(i => i.sample || i).map(s => s.tmdb_backdrop ? url(s.tmdb_backdrop, 'w780') : url(s.tmdb_poster, 'w500')).filter(Boolean);
            const pick = options.find(o => !used.has(o)) || options[0] || '';
            used.add(pick);
            return pick;
        };
    }

    const titles = (n) => `${n} ${n === 1 ? 'título' : 'títulos'}`;
    const attrs = (role, name, key) => `type="button" data-role="${escapeHtml(role)}" data-name="${escapeHtml(name)}" data-key="${escapeHtml(key || '')}" onclick="krkOpenCollection(this)"`;

    window.krkOpenCollection = function (btn) {
        filterCatalogByPerson(btn.dataset.role, btn.dataset.name, btn.dataset.key);
    };

    function artCard(role, name, key, count, art) {
        return `
            <button ${attrs(role, name, key)} class="group/col relative flex-none w-[168px] sm:w-[200px] md:w-[236px] aspect-video rounded-xl overflow-hidden bg-zinc-900 border border-white/10 hover:border-emerald-400/60 text-left transition tv-focusable">
                ${art ? `<img src="${escapeHtml(art)}" alt="" loading="lazy" class="absolute inset-0 w-full h-full object-cover opacity-70 group-hover/col:opacity-90 group-hover/col:scale-105 transition duration-300" onerror="this.style.display='none'">` : ''}
                <span class="absolute inset-0 bg-gradient-to-t from-black via-black/35 to-transparent"></span>
                <span class="absolute left-3 right-3 bottom-2.5 flex flex-col">
                    <span class="text-white text-[13px] md:text-[15px] font-extrabold leading-tight line-clamp-2">${escapeHtml(name)}</span>
                    <span class="text-zinc-300 text-[11px] mt-0.5">${titles(count)}</span>
                </span>
            </button>`;
    }

    function flagCard(code, name, count) {
        return `
            <button ${attrs('País', name, code)} class="group/col flex-none w-[104px] sm:w-[118px] md:w-[132px] text-left transition tv-focusable rounded-xl">
                <span class="block w-full aspect-[3/2] rounded-xl relative overflow-hidden bg-zinc-800 border border-white/10 group-hover/col:border-emerald-400/60 transition">
                    <span class="absolute inset-0 flex items-center justify-center text-zinc-400 text-lg font-black">${escapeHtml(code)}</span>
                    ${krkFlagImg(code, 'relative w-full h-full object-cover group-hover/col:scale-105 transition duration-300')}
                </span>
                <span class="block text-white text-xs md:text-[13px] font-bold mt-2 truncate">${escapeHtml(name)}</span>
                <span class="block text-zinc-400 text-[11px]">${titles(count)}</span>
            </button>`;
    }

    function shelf(id, title, cards) {
        if (cards.length < 2) return '';
        return `
            <section class="w-full mb-1 md:mb-4 p-0 md:px-4 relative group/grow">
                <h2 class="text-white text-sm sm:text-base md:text-lg font-black tracking-tight mb-2 md:mb-3 px-0.5">${title}</h2>
                <div class="relative">
                    <button type="button" aria-label="Anterior" onclick="scrollRowLeft('${id}')" class="hidden md:flex absolute left-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-r-xl opacity-0 group-hover/grow:opacity-100 transition"><i class="fa-solid fa-chevron-left"></i></button>
                    <div id="${id}" class="flex gap-2.5 md:gap-3.5 overflow-x-auto no-scrollbar pb-1 scroll-smooth">${cards.join('')}</div>
                    <button type="button" aria-label="Siguiente" onclick="scrollRowRight('${id}')" class="hidden md:flex absolute right-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-l-xl opacity-0 group-hover/grow:opacity-100 transition"><i class="fa-solid fa-chevron-right"></i></button>
                </div>
            </section>`;
    }

    window.appendVideoCollectionRows = function (container, uniqueShows) {
        if (!container || !Array.isArray(uniqueShows) || !uniqueShows.length) return;
        const list = flatten(uniqueShows);
        const countries = group(list, countriesOf, 2, 30).map(([code, items]) => flagCard(code, formatKrakenCountry(code).name, items.length));
        const directorArt = artPicker();
        const directors = group(list, directorsOf, 2, 20).map(([name, items]) => artCard('Director', name, '', items.length, directorArt(items)));
        const themeArt = artPicker();
        const themes = CINE_THEME_CATALOG.map(theme => {
            const match = krkTermMatcher(theme.terms);
            return { theme, items: list.filter(i => match(_getShowNormSearchBlob(i.sample || i, i))) };
        }).filter(t => t.items.length >= 2).sort((a, b) => b.items.length - a.items.length)
            .map(({ theme, items }) => artCard('Tema', theme.label, theme.id, items.length, themeArt(items)));
        container.innerHTML += shelf('krk-col-countries', 'Cine del mundo', countries)
            + shelf('krk-col-directors', 'Directores', directors)
            + shelf('krk-col-themes', 'Para ver según el tema', themes);
    };
})();
