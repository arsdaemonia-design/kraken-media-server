/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — video-catalog.js
 * Catálogo de video estilo Netflix: filtros por categoría/género, sub-temáticas,
 * sagas/colecciones, carruseles inteligentes, Hero banner, maratón y temporadas.
 * ============================================================================
 */

// Mapa de sub-temáticas contextuales para géneros amplios
const GENRE_SUBTHEMES_MAP = {
    'Terror': [
        { id: 'sobrenatural', label: '👻 Sobrenatural y Posesiones', terms: ['supernatural', 'demon', 'possession', 'exorcism', 'ghost', 'haunted', 'spirit', 'paranormal', 'curse', 'witch', 'bruja', 'exorcismo', 'demonio', 'fantasma', 'espíritu', 'maldición', 'conjuro'] },
        { id: 'slasher', label: '🔪 Slasher y Asesinos', terms: ['slasher', 'serial killer', 'murder', 'psychopath', 'masked killer', 'stalker', 'asesino', 'masacre', 'psicópata', 'cuchillo'] },
        { id: 'zombis', label: '🧟 Zombis e Infección', terms: ['zombie', 'undead', 'infection', 'virus', 'apocalypse', 'epidemic', 'cannibal', 'zombi', 'infectado', 'epidemia', 'caníbal'] },
        { id: 'psicologico', label: '🧠 Terror Psicológico', terms: ['psychological', 'paranoia', 'madness', 'hallucination', 'cult', 'nightmare', 'secta', 'locura', 'psicológico', 'pesadilla', 'suspenso'] },
        { id: 'monstruos', label: '👹 Monstruos y Criaturas', terms: ['monster', 'creature', 'vampire', 'werewolf', 'alien', 'beast', 'mutant', 'vampiro', 'hombre lobo', 'criatura', 'monstruo', 'bestia'] },
        { id: 'supervivencia', label: '🩸 Gore y Supervivencia', terms: ['gore', 'survival', 'torture', 'trap', 'cabin', 'woods', 'isolation', 'supervivencia', 'trampa', 'sangre', 'cabaña'] }
    ],
    'Ciencia ficción': [
        { id: 'espacio', label: '🚀 Espacio y Aliens', terms: ['space', 'alien', 'planet', 'galaxy', 'astronaut', 'spaceship', 'extraterrestrial', 'espacio', 'planeta', 'galaxia', 'nave', 'extraterrestre'] },
        { id: 'tiempo', label: '⏳ Viajes en el Tiempo', terms: ['time travel', 'time loop', 'future', 'paradox', 'multiverse', 'tiempo', 'futuro', 'multiverso', 'paradoja'] },
        { id: 'cyberpunk', label: '🤖 Cyberpunk, Robots e IA', terms: ['cyberpunk', 'artificial intelligence', 'robot', 'android', 'cyborg', 'virtual reality', 'hacker', 'inteligencia artificial', 'androide'] },
        { id: 'postapoc', label: '🌍 Distopía y Post-Apocalipsis', terms: ['dystopia', 'post-apocalyptic', 'apocalypse', 'survival', 'wasteland', 'distopía', 'apocalipsis', 'futuro sombrío'] }
    ],
    'Acción': [
        { id: 'artes_marciales', label: '🥋 Artes Marciales y Peleas', terms: ['martial arts', 'kung fu', 'ninja', 'samurai', 'fight', 'boxing', 'tournament', 'artes marciales', 'pelea', 'combate', 'samurái'] },
        { id: 'espionaje', label: '🕵️ Espionaje y Agentes', terms: ['spy', 'secret agent', 'cia', 'assassin', 'hitman', 'mercenary', 'espía', 'agente', 'sicario', 'mercenario'] },
        { id: 'superheroes', label: '🦸 Superhéroes y Cómics', terms: ['superhero', 'marvel', 'dc', 'comic', 'superpower', 'vigilante', 'superhéroe', 'poderes', 'villano'] },
        { id: 'crimen_autos', label: '🏎️ Persecuciones y Atracos', terms: ['heist', 'car chase', 'racing', 'bank robbery', 'cartel', 'mafia', 'venganza', 'revenge', 'atraco', 'robo', 'carreras'] }
    ],
    'Animación': [
        { id: 'anime_shonen', label: '⚔️ Anime / Acción y Fantasía', terms: ['anime', 'manga', 'shonen', 'demon', 'magic', 'ninja', 'mecha', 'japonés'] },
        { id: 'familiar', label: '🧸 Familiar y Aventura', terms: ['family', 'pixar', 'disney', 'dreamworks', 'talking animal', 'friendship', 'aventura', 'familia'] },
        { id: 'adult_anim', label: '🌙 Animación para Adultos', terms: ['adult animation', 'satire', 'dark comedy', 'cyberpunk', 'gore'] }
    ],
    'Comedia': [
        { id: 'romantica', label: '💘 Comedia Romántica', terms: ['romantic comedy', 'romance', 'love', 'wedding', 'dating', 'amor', 'boda', 'pareja'] },
        { id: 'humor_negro', label: '💀 Humor Negro y Sátira', terms: ['dark comedy', 'black comedy', 'satire', 'parody', 'spoof', 'parodia', 'sátira', 'absurdo'] },
        { id: 'familiar_com', label: '🍿 Familiar y Amigos', terms: ['buddy', 'school', 'teen', 'party', 'vacation', 'amigos', 'fiesta', 'vacaciones', 'escuela'] }
    ],
    'Suspense': [
        { id: 'misterio_crimen', label: '🕵️ Detectives y Crimen', terms: ['detective', 'investigation', 'murder', 'police', 'serial killer', 'crimen', 'investigación', 'policía', 'asesinato'] },
        { id: 'psico_thriller', label: '🧠 Thriller Psicológico', terms: ['psychological', 'paranoia', 'mind', 'twist', 'conspiracy', 'psicológico', 'conspiración', 'mente', 'engaño'] },
        { id: 'supervivencia_th', label: '⏳ Tensión y Supervivencia', terms: ['hostage', 'kidnapping', 'survival', 'escape', 'secuestro', 'rehén', 'escape', 'supervivencia'] }
    ],
    'Fantasía': [
        { id: 'epica_magia', label: '🧙 Magia y Mundos Épicos', terms: ['magic', 'wizard', 'dragon', 'sword', 'kingdom', 'mythology', 'magia', 'dragón', 'reino', 'hechicero', 'mitología'] },
        { id: 'oscura', label: '🌑 Fantasía Oscura', terms: ['dark fantasy', 'curse', 'demon', 'vampire', 'gothic', 'maldición', 'demonio', 'oscuro', 'gótico'] }
    ],
    'Drama': [
        { id: 'biografico', label: '⚖️ Basado en Hechos', terms: ['biography', 'based on true story', 'true story', 'historical', 'biografía', 'hechos reales', 'historia real'] },
        { id: 'psico_drama', label: '🧠 Psicológico y Existencial', terms: ['psychological', 'loneliness', 'trauma', 'obsession', 'madness', 'psicológico', 'obsesión', 'soledad'] },
        { id: 'belico_hist', label: '⚔️ Histórico y Bélico', terms: ['war', 'world war', 'soldier', 'revolution', 'period drama', 'guerra', 'soldado', 'histórico'] },
        { id: 'romance_drama', label: '💔 Amor y Desamor', terms: ['love', 'romance', 'heartbreak', 'marriage', 'affair', 'amor', 'pareja', 'matrimonio'] }
    ],
    'Crimen': [
        { id: 'mafia_cartel', label: '🕶️ Mafia y Cárteles', terms: ['mafia', 'gangster', 'cartel', 'mob', 'organized crime', 'yakuza', 'narco', 'crimen organizado'] },
        { id: 'atracos', label: '💰 Atracos y Estafas', terms: ['heist', 'robbery', 'bank', 'con artist', 'scam', 'atraco', 'robo', 'estafa'] },
        { id: 'detectives_cr', label: '🕵️ Detectives y Forenses', terms: ['detective', 'serial killer', 'investigation', 'police', 'fbi', 'investigación', 'asesino'] }
    ],
    'Aventura': [
        { id: 'tesoros', label: '🗺️ Expediciones y Tesoros', terms: ['treasure', 'expedition', 'jungle', 'island', 'archaeologist', 'tesoro', 'selva', 'isla', 'expedición'] },
        { id: 'espacial_av', label: '🚀 Odiseas Espaciales', terms: ['space', 'planet', 'galaxy', 'starship', 'astronaut', 'espacio', 'galaxia', 'planeta'] },
        { id: 'supervivencia_av', label: '🏔️ Supervivencia Extrema', terms: ['survival', 'mountain', 'ocean', 'desert', 'lost', 'supervivencia', 'náufrago', 'aventura'] }
    ],
    'Romance': [
        { id: 'romcom', label: '💘 Comedia Romántica', terms: ['romantic comedy', 'wedding', 'dating', 'love', 'boda', 'comedia'] },
        { id: 'melodrama', label: '🥀 Romance Intenso', terms: ['tragic', 'forbidden love', 'drama', 'period', 'amor prohibido', 'pasión'] }
    ],
    'Documental': [
        { id: 'true_crime', label: '🕵️ True Crime y Misterio', terms: ['murder', 'crime', 'serial killer', 'mystery', 'conspiracy', 'crimen', 'misterio'] },
        { id: 'ciencia_nat', label: '🧬 Ciencia y Naturaleza', terms: ['space', 'nature', 'science', 'ocean', 'earth', 'ciencia', 'naturaleza', 'universo'] },
        { id: 'cultura_mus', label: '🎵 Música y Cultura', terms: ['music', 'band', 'cinema', 'art', 'biography', 'música', 'arte', 'historia'] }
    ]
};

function getSubthemesForGenre(genreName) {
    if (!genreName) return null;
    if (GENRE_SUBTHEMES_MAP[genreName]) return GENRE_SUBTHEMES_MAP[genreName];
    const norm = normalizeText(genreName);
    if (norm === 'thriller' || norm === 'misterio' || norm === 'suspenso') return GENRE_SUBTHEMES_MAP['Suspense'];
    if (norm === 'horror') return GENRE_SUBTHEMES_MAP['Terror'];
    if (norm === 'sci-fi' || norm === 'ciencia ficcion') return GENRE_SUBTHEMES_MAP['Ciencia ficción'];
    if (norm === 'crime' || norm === 'crimen') return GENRE_SUBTHEMES_MAP['Crimen'];
    if (norm === 'adventure' || norm === 'aventura') return GENRE_SUBTHEMES_MAP['Aventura'];
    if (norm === 'documentary' || norm === 'documental') return GENRE_SUBTHEMES_MAP['Documental'];
    const foundKey = Object.keys(GENRE_SUBTHEMES_MAP).find(k => normalizeText(k) === norm);
    return foundKey ? GENRE_SUBTHEMES_MAP[foundKey] : null;
}

const CINE_THEME_CATALOG = [
    { id: 'theme:vampires', label: 'Vampiros y Gótico', icon: 'fa-droplet', gradient: 'from-rose-700/35 to-black', border: 'border-rose-500/40', terms: ['vampire', 'dracula', 'nosferatu', 'vampiro', 'gothic', 'gótico', 'bloodsucker'] },
    { id: 'theme:cult', label: 'Cine de Culto', icon: 'fa-compact-disc', gradient: 'from-fuchsia-700/30 to-black', border: 'border-fuchsia-500/40', terms: ['cult film', 'cult classic', 'midnight movie', 'neo-noir', 'surrealism', 'surreal', 'de culto', 'culto'] },
    { id: 'theme:mindfuck', label: 'Mindfuck y Giros', icon: 'fa-brain', gradient: 'from-violet-700/35 to-black', border: 'border-violet-500/40', terms: ['time loop', 'time travel', 'plot twist', 'parallel universe', 'multiverse', 'paradox', 'amnesia', 'dream', 'viaje en el tiempo', 'paradoja', 'multiverso'] },
    { id: 'theme:cyberpunk', label: 'Cyberpunk e IA', icon: 'fa-microchip', gradient: 'from-cyan-700/35 to-black', border: 'border-cyan-500/40', terms: ['cyberpunk', 'artificial intelligence', 'android', 'cyborg', 'hacker', 'virtual reality', 'dystopia', 'inteligencia artificial', 'androide'] },
    { id: 'theme:zombies', label: 'Zombis e Infección', icon: 'fa-biohazard', gradient: 'from-lime-700/30 to-black', border: 'border-lime-500/40', terms: ['zombie', 'undead', 'outbreak', 'infection', 'virus', 'epidemic', 'cannibal', 'zombi', 'infectado'] },
    { id: 'theme:serial', label: 'Asesinos y Detectives', icon: 'fa-magnifying-glass', gradient: 'from-red-700/30 to-black', border: 'border-red-500/40', terms: ['serial killer', 'detective', 'investigation', 'murder mystery', 'whodunit', 'slasher', 'asesino', 'investigación'] },
    { id: 'theme:occult', label: 'Brujas, Sectas y Posesión', icon: 'fa-ghost', gradient: 'from-purple-700/35 to-black', border: 'border-purple-500/40', terms: ['witch', 'cult', 'possession', 'exorcism', 'occult', 'demon', 'haunted', 'bruja', 'secta', 'exorcismo', 'posesión'] },
    { id: 'theme:space', label: 'Espacio y Aliens', icon: 'fa-user-astronaut', gradient: 'from-sky-700/35 to-black', border: 'border-sky-500/40', terms: ['space', 'alien', 'astronaut', 'spaceship', 'extraterrestrial', 'galaxy', 'espacio', 'extraterrestre'] },
    { id: 'theme:postapoc', label: 'Post-Apocalipsis', icon: 'fa-radiation', gradient: 'from-amber-700/35 to-black', border: 'border-amber-500/40', terms: ['post-apocalyptic', 'apocalypse', 'wasteland', 'nuclear', 'end of the world', 'apocalipsis', 'distopía'] },
    { id: 'theme:heist', label: 'Atracos y Mafia', icon: 'fa-sack-dollar', gradient: 'from-emerald-700/35 to-black', border: 'border-emerald-500/40', terms: ['heist', 'robbery', 'mafia', 'gangster', 'cartel', 'bank robbery', 'atraco', 'robo'] },
    { id: 'theme:martial', label: 'Artes Marciales y Samuráis', icon: 'fa-khanda', gradient: 'from-orange-700/35 to-black', border: 'border-orange-500/40', terms: ['martial arts', 'kung fu', 'samurai', 'ninja', 'karate', 'katana', 'artes marciales', 'samurái'] },
    { id: 'theme:monsters', label: 'Monstruos y Kaijus', icon: 'fa-dragon', gradient: 'from-teal-700/35 to-black', border: 'border-teal-500/40', terms: ['monster', 'kaiju', 'werewolf', 'creature', 'beast', 'shark', 'monstruo', 'criatura'] },
    { id: 'theme:darkcomedy', label: 'Humor Negro y Sátira', icon: 'fa-skull', gradient: 'from-pink-700/30 to-black', border: 'border-pink-500/40', terms: ['dark comedy', 'black comedy', 'satire', 'parody', 'humor negro', 'sátira'] }
];
window.CINE_THEME_CATALOG = CINE_THEME_CATALOG;
window.getSubthemesForGenre = getSubthemesForGenre;

// Estados globales de filtrado multicriterio
window.netflixActiveCategory = window.netflixActiveCategory || 'Todo';
window.netflixGenreFilter = window.netflixGenreFilter || null;
window.netflixActiveSubtheme = window.netflixActiveSubtheme || 'Todos';
window.netflixActiveCineMix = window.netflixActiveCineMix || null;
window.netflixCineMixSeed = Number(window.netflixCineMixSeed || 0);
window.netflixActiveDecade = window.netflixActiveDecade || 'Todas';
window.netflixActiveDuration = window.netflixActiveDuration || 'Todas';
window.netflixActiveTech = window.netflixActiveTech || 'Todos';
window.netflixActiveCountry = window.netflixActiveCountry || 'Todos';
window.netflixSortBy = window.netflixSortBy || 'recent';

const KRAKEN_COUNTRY_MAP = {
    US: { flag: '🇺🇸', name: 'Estados Unidos' },
    MX: { flag: '🇲🇽', name: 'México' },
    JP: { flag: '🇯🇵', name: 'Japón' },
    KR: { flag: '🇰🇷', name: 'Corea del Sur' },
    FR: { flag: '🇫🇷', name: 'Francia' },
    GB: { flag: '🇬🇧', name: 'Reino Unido' },
    ES: { flag: '🇪🇸', name: 'España' },
    IT: { flag: '🇮🇹', name: 'Italia' },
    DE: { flag: '🇩🇪', name: 'Alemania' },
    CA: { flag: '🇨🇦', name: 'Canadá' },
    AR: { flag: '🇦🇷', name: 'Argentina' },
    BR: { flag: '🇧🇷', name: 'Brasil' },
    CL: { flag: '🇨🇱', name: 'Chile' },
    CO: { flag: '🇨🇴', name: 'Colombia' },
    AU: { flag: '🇦🇺', name: 'Australia' },
    NZ: { flag: '🇳🇿', name: 'Nueva Zelanda' },
    CN: { flag: '🇨🇳', name: 'China' },
    HK: { flag: '🇭🇰', name: 'Hong Kong' },
    TW: { flag: '🇹🇼', name: 'Taiwán' },
    IN: { flag: '🇮🇳', name: 'India' },
    SE: { flag: '🇸🇪', name: 'Suecia' },
    DK: { flag: '🇩🇰', name: 'Dinamarca' },
    NO: { flag: '🇳🇴', name: 'Noruega' },
    FI: { flag: '🇫🇮', name: 'Finlandia' },
    PL: { flag: '🇵🇱', name: 'Polonia' },
    RU: { flag: '🇷🇺', name: 'Rusia' },
    IR: { flag: '🇮🇷', name: 'Irán' },
    BE: { flag: '🇧🇪', name: 'Bélgica' },
    NL: { flag: '🇳🇱', name: 'Países Bajos' },
    AT: { flag: '🇦🇹', name: 'Austria' },
    CH: { flag: '🇨🇭', name: 'Suiza' },
    IE: { flag: '🇮🇪', name: 'Irlanda' },
    TH: { flag: '🇹🇭', name: 'Tailandia' },
    ID: { flag: '🇮🇩', name: 'Indonesia' },
    TR: { flag: '🇹🇷', name: 'Turquía' },
    GR: { flag: '🇬🇷', name: 'Grecia' },
    CZ: { flag: '🇨🇿', name: 'Rep. Checa' },
    HU: { flag: '🇭🇺', name: 'Hungría' },
    PT: { flag: '🇵🇹', name: 'Portugal' },
    ZA: { flag: '🇿🇦', name: 'Sudáfrica' }
};

function formatKrakenCountry(code) {
    const c = String(code || '').trim().toUpperCase();
    if (!c) return { code: '', flag: '🌍', name: 'Desconocido' };
    if (KRAKEN_COUNTRY_MAP[c]) return { code: c, ...KRAKEN_COUNTRY_MAP[c] };
    let name = c;
    try { name = new Intl.DisplayNames(['es'], { type: 'region' }).of(c) || c; } catch (_) {}
    return { code: c, flag: '🌍', name };
}
window.netflixGroupCollections = window.netflixGroupCollections !== undefined
    ? window.netflixGroupCollections
    : (localStorage.getItem('kraken_group_collections') !== 'false');
window.netflixActivePersonFilter = window.netflixActivePersonFilter || null;
window._collectionsStore = window._collectionsStore || {};
window.krakenTitleLang = localStorage.getItem('kraken_title_lang') || 'es';

window.getPreferredVideoTitle = function (item, fallbackTitle) {
    const src = (item && item.sample) ? item.sample : (item || {});
    const lang = window.krakenTitleLang || 'es';
    if (lang === 'en') {
        return src.tmdb_title_en || src.tmdb_title || src.tmdb_title_original || fallbackTitle || src.clean_title || src.title || '';
    }
    if (lang === 'orig') {
        return src.tmdb_title_original || src.tmdb_title_en || src.tmdb_title || fallbackTitle || src.clean_title || src.title || '';
    }
    return src.tmdb_title || src.tmdb_title_en || fallbackTitle || src.clean_title || src.title || '';
};

/** Separa el año final entre paréntesis para no mostrarlo dos veces: "Título (2020)" → { title, year }. */
window.splitTitleYear = function (raw) {
    const text = String(raw || '').trim();
    const m = text.match(/^(.+?)\s*[\(\[]((?:19|20)\d{2})[\)\]]\s*$/);
    return m ? { title: m[1].trim(), year: m[2] } : { title: text, year: '' };
};

window.changeKrakenTitleLang = function (lang) {
    window.krakenTitleLang = ['es', 'en', 'orig'].includes(lang) ? lang : 'es';
    try { localStorage.setItem('kraken_title_lang', window.krakenTitleLang); } catch (_) {}
    if (window.videoSearchEntityCache) window.videoSearchEntityCache.clear();
    if (typeof renderLib === 'function') renderLib();
};

/**
 * Motor de Títulos Similares en Biblioteca Local (v5.0.2)
 */
window.getSimilarLibraryItems = function (refItem, limit = 12) {
    if (!refItem || !libData || !Array.isArray(libData.files)) return [];
    const ref = refItem.sample || refItem;
    const refPath = (ref.path || '').replace(/\\/g, '/');
    const refParts = refPath.split('/').filter(Boolean);
    const refSeriesKey = (refParts.length > 3 && ref.folder_type !== 'movie') ? refParts.slice(0, 3).join('/') : '';
    const refTmdbId = Number(ref.tmdb_id || refItem.tmdb_id || 0);
    const refColl = ref.tmdb_collection_name || '';
    const refDirectors = (ref.tmdb_director || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
    const refActors = (ref.tmdb_cast || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
    const refKeywords = (ref.tmdb_keywords || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
    const refGenres = (ref.tmdb_genres || ref.genre || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
    const refStudio = (ref.tmdb_studio || '').split(',').map(s => s.trim().toLowerCase())[0] || '';
    const refYear = parseInt(ref.tmdb_year || 0, 10);
    const refType = ref.folder_type || 'movie';

    const candidates = [];
    const seenEntities = new Set([refPath]);
    if (refSeriesKey) seenEntities.add(`series:${refSeriesKey}`);
    if (refTmdbId > 0) seenEntities.add(`tmdb:${refType}:${refTmdbId}`);

    libData.files.forEach(f => {
        if (f.type !== 'video' || f.is_adult !== ref.is_adult) return;
        const p = (f.path || '').replace(/\\/g, '/');
        const parts = p.split('/').filter(Boolean);
        const isSeries = (parts.length > 3 && f.folder_type !== 'movie');
        const seriesKey = isSeries ? parts.slice(0, 3).join('/') : '';
        const fTmdbId = Number(f.tmdb_id || 0);
        const fType = f.folder_type || (isSeries ? 'series' : 'movie');

        if (seenEntities.has(p)) return;
        if (seriesKey && seenEntities.has(`series:${seriesKey}`)) return;
        if (fTmdbId > 0 && seenEntities.has(`tmdb:${fType}:${fTmdbId}`)) return;

        seenEntities.add(p);
        if (seriesKey) seenEntities.add(`series:${seriesKey}`);
        if (fTmdbId > 0) seenEntities.add(`tmdb:${fType}:${fTmdbId}`);

        let score = 0;
        let reasons = [];

        // 1. Misma saga (+85)
        if (refColl && f.tmdb_collection_name && refColl.toLowerCase() === f.tmdb_collection_name.toLowerCase()) {
            score += 85;
            reasons.push('📚 Misma saga');
        }

        // 2. Mismo director (+45)
        if (refDirectors.length > 0 && f.tmdb_director) {
            const fDirs = f.tmdb_director.split(',').map(s => s.trim().toLowerCase());
            const matchedDir = refDirectors.find(d => fDirs.includes(d));
            if (matchedDir) {
                score += 45;
                reasons.push(`🎬 Director: ${matchedDir}`);
            }
        }

        // 3. Keywords / Sub-temáticas (+20 c/u, máx 60)
        if (refKeywords.length > 0 && f.tmdb_keywords) {
            const fKw = f.tmdb_keywords.split(',').map(s => s.trim().toLowerCase());
            let kwMatches = 0;
            refKeywords.forEach(k => {
                if (fKw.includes(k)) kwMatches++;
            });
            if (kwMatches > 0) {
                score += Math.min(60, kwMatches * 20);
                reasons.push('Temática similar');
            }
        }

        // 4. Actores en común (+18 c/u, máx 54)
        if (refActors.length > 0 && f.tmdb_cast) {
            const fCast = f.tmdb_cast.split(',').map(s => s.trim().toLowerCase());
            let actMatches = 0;
            refActors.forEach(a => {
                if (fCast.includes(a)) actMatches++;
            });
            if (actMatches > 0) {
                score += Math.min(54, actMatches * 18);
                reasons.push('Reparto común');
            }
        }

        // 5. Géneros en común (+15 c/u)
        if (refGenres.length > 0) {
            const fGenres = (f.tmdb_genres || f.genre || '').split(',').map(s => s.trim().toLowerCase());
            let gMatches = 0;
            const matchedGenres = [];
            refGenres.forEach(g => {
                if (fGenres.includes(g)) {
                    gMatches++;
                    matchedGenres.push(g);
                }
            });
            if (gMatches > 0) {
                score += gMatches * 15;
                if (reasons.length === 0) {
                    const prettyGenre = matchedGenres.slice(0, 2).map(g => g.charAt(0).toUpperCase() + g.slice(1)).join(', ');
                    reasons.push(`Género: ${prettyGenre}`);
                }
            }
        }

        // 6. Mismo estudio (+18)
        if (refStudio && f.tmdb_studio && f.tmdb_studio.toLowerCase().includes(refStudio)) {
            score += 18;
            reasons.push(refStudio);
        }

        // 7. Misma década (+10)
        const fYear = parseInt(f.tmdb_year || 0, 10);
        if (refYear > 0 && fYear > 0 && Math.abs(refYear - fYear) <= 6) {
            score += 10;
        }

        // 8. Mismo formato (+8)
        if (f.folder_type === refType) {
            score += 8;
        }

        if (score >= 20) {
            const fallbackSeries = (parts[2] || '').replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim() || f.title;
            const displayTitle = window.getPreferredVideoTitle(f, isSeries ? fallbackSeries : (f.clean_title || f.title));
            candidates.push({
                ...f,
                _isSeries: isSeries,
                _seriesPath: isSeries ? (seriesKey + '/') : '',
                _displayTitle: displayTitle,
                _simScore: score,
                _simReason: reasons[0] || 'Similar'
            });
        }
    });

    candidates.sort((a, b) => b._simScore - a._simScore);
    return candidates.slice(0, limit);
};

/**
 * Agrupa películas individuales en Colecciones / Sagas Oficiales e Inteligentes
 */
function _extractSagaBaseTitle(rawTitle) {
    if (!rawTitle) return { base: '', isSequelOrSubtitled: false };
    let clean = String(rawTitle)
        .replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?/gi, '')
        .replace(/\s*\((?:19|20)\d{2}\)/g, '')
        .replace(/\.(mp4|mkv|webm|avi)$/i, '')
        .replace(/\s*[-–—:]\s*$/, '')
        .trim();

    let isSequelOrSubtitled = false;
    let base = clean;

    // 1. Si tiene ':' o ' - ' (subtítulo de entrega), tomar lo que está antes
    const colonMatch = base.match(/^([^:–—]{3,45}?)(?:\s*[:–—]|\s+-\s+)/);
    if (colonMatch && colonMatch[1]) {
        base = colonMatch[1].trim();
        isSequelOrSubtitled = true;
    }

    // 2. Quitar sufijos tipo "Parte 2", "Vol. 1", "Capítulo 3" o números al final ("American Pie 2", "Rápidos y Furiosos 7", "5in Control")
    const sequelSuffix = base.match(/^(.{3,40}?)\s+(?:part[e]?\s*\d+|vol(?:umen)?\.?\s*\d+|cap[ií]tulo\s*\d+|\d+(?:in\b.*)?|[I]{2,3}|IV|V|VI)$/i);
    if (sequelSuffix && sequelSuffix[1] && sequelSuffix[1].trim().length >= 3) {
        base = sequelSuffix[1].trim();
        isSequelOrSubtitled = true;
    }

    // Normalizar plural/singular común en Rápido(s) y Furioso(s)
    if (/^r[aá]pidos?\s+y\s+furiosos?$/i.test(base)) {
        base = 'Rápidos y Furiosos';
    }

    return { base: base.trim(), isSequelOrSubtitled, cleanFull: clean };
}

function groupMoviesIntoCollections(shows) {
    window._collectionsStore = {};
    const seriesItems = [];
    const movieItems = [];
    const otherItems = [];

    shows.forEach(s => {
        const src = s.sample || s;
        if (s.type === 'folder' && s.folder_type !== 'movie') {
            seriesItems.push(s);
        } else if (src.folder_type === 'movie' || s.type === 'video' || s.duration_sec) {
            movieItems.push(s);
        } else {
            otherItems.push(s);
        }
    });

    // Mapa unificado por clave normalizada de nombre de saga para fusionar TMDb + heurística
    const collectionsMap = new Map();
    const tmdbIdToKey = new Map();
    const pendingStandalone = [];

    // PASADA 1: Películas con colección oficial TMDb o con patrón explícito de secuela/subtítulo
    movieItems.forEach(m => {
        const src = m.sample || m;
        let tmdbCollName = (src.tmdb_collection_name || '').trim()
            .replace(/\s*[-–—]?\s*Colecci[oó]n$/i, '')
            .replace(/\s+Collection$/i, '')
            .replace(/\s*シリーズ$/i, '')
            .trim();
        let collId = src.tmdb_collection_id ? Number(src.tmdb_collection_id) : null;
        let collPoster = src.tmdb_collection_poster;

        const rawTitle = src.tmdb_title || src.clean_title || src.title || m.name || m.title || '';
        const parsed = _extractSagaBaseTitle(rawTitle);

        let chosenName = tmdbCollName || (parsed.isSequelOrSubtitled ? parsed.base : '');
        const normChosen = normalizeText(chosenName);
        const normBase = normalizeText(parsed.base);

        if (collId) {
            // Franquicia Oficial TMDb: agrupamiento estricto por ID de colección oficial TMDb
            const normKey = `tmdb_coll_${collId}`;
            if (!collectionsMap.has(normKey)) {
                collectionsMap.set(normKey, {
                    name: tmdbCollName || chosenName || 'Colección',
                    normName: normChosen,
                    id: collId,
                    poster: collPoster,
                    baseNorm: normChosen,
                    items: []
                });
            }
            const grp = collectionsMap.get(normKey);
            if (tmdbCollName && grp.name !== tmdbCollName) {
                grp.name = tmdbCollName;
                grp.normName = normalizeText(tmdbCollName);
            }
            if (!grp.poster && collPoster) grp.poster = collPoster;
            grp.items.push(m);
        } else if (chosenName && normChosen.length >= 3 && parsed.isSequelOrSubtitled) {
            // Franquicia Heurística por nombre base limpio (sin mezclar con colecciones TMDb con ID)
            const normKey = `saga_${normChosen}`;
            if (!collectionsMap.has(normKey)) {
                collectionsMap.set(normKey, {
                    name: chosenName,
                    normName: normChosen,
                    id: null,
                    poster: null,
                    baseNorm: normChosen,
                    items: []
                });
            }
            const grp = collectionsMap.get(normKey);
            grp.items.push(m);
        } else {
            pendingStandalone.push({ movie: m, parsed });
        }
    });

    // PASADA 2: Unir la "Película 1" (título base sin ':' ni número, ej. "Titanes Del Pacífico", "Inframundo")
    // si su título limpio coincide con una saga detectada en la Pasada 1
    const standaloneByBase = new Map();
    pendingStandalone.forEach(entry => {
        const normFull = normalizeText(entry.parsed.cleanFull || entry.parsed.base);
        if (!normFull || normFull.length < 3) {
            standaloneByBase.set(`_single_${Math.random()}`, [entry]);
            return;
        }
        let matchedGroup = null;
        for (const grp of collectionsMap.values()) {
            if (grp.baseNorm && grp.baseNorm.length >= 3 && grp.baseNorm === normFull) {
                matchedGroup = grp;
                break;
            }
        }
        if (matchedGroup) {
            matchedGroup.items.push(entry.movie);
        } else {
            if (!standaloneByBase.has(normFull)) standaloneByBase.set(normFull, []);
            standaloneByBase.get(normFull).push(entry);
        }
    });

    const looseMovies = [];
    standaloneByBase.forEach((entries, normFull) => {
        // Solo agrupar por nombre idéntico si son películas distintas (ej. remake de distinto año), no copias del mismo archivo
        const distinctIds = new Set(entries.map(e => {
            const s = e.movie.sample || e.movie;
            return s.tmdb_id ? `tmdb_${s.tmdb_id}` : `title_${normalizeText(s.title || '')}_${s.tmdb_year || ''}`;
        }));
        if (entries.length >= 2 && distinctIds.size >= 2 && normFull.length >= 4 && !normFull.startsWith('_single_')) {
            const firstEntry = entries[0];
            collectionsMap.set(`saga_${normFull}`, {
                name: firstEntry.parsed.cleanFull || firstEntry.parsed.base,
                normName: normFull,
                id: null,
                poster: null,
                baseNorm: normFull,
                items: entries.map(e => e.movie)
            });
        } else {
            entries.forEach(e => looseMovies.push(e.movie));
        }
    });

    const result = [...seriesItems, ...otherItems];

    collectionsMap.forEach((grp, key) => {
        // Verificar que haya al menos 2 películas distintas en la saga (evitar que un archivo duplicado forme una saga falsa)
        const distinctMovies = new Set(grp.items.map(it => {
            const s = it.sample || it;
            return s.tmdb_id ? `tmdb_${s.tmdb_id}` : `path_${normalizeText(s.clean_title || s.title || '')}_${s.tmdb_year || ''}`;
        }));
        if (grp.items.length >= 2 && distinctMovies.size >= 2) {
            grp.items.sort((a, b) => {
                const yA = parseInt((a.sample || a).tmdb_year || 0, 10) || 9999;
                const yB = parseInt((b.sample || b).tmdb_year || 0, 10) || 9999;
                return yA - yB;
            });
            const first = grp.items[0].sample || grp.items[0];
            const years = grp.items.map(it => parseInt((it.sample || it).tmdb_year || 0, 10)).filter(y => y > 0);
            const firstY = years.length ? Math.min(...years) : '';
            const lastY = years.length ? Math.max(...years) : '';
            const yearRange = (firstY && lastY && firstY !== lastY) ? `${firstY} - ${lastY}` : (firstY ? `${firstY}` : '');

            let totalVote = 0;
            let countVote = 0;
            grp.items.forEach(it => {
                const v = Number((it.sample || it).tmdb_vote_average || 0);
                if (v > 0) { totalVote += v; countVote++; }
            });
            const avgVote = countVote > 0 ? (totalVote / countVote).toFixed(1) : null;

            const mergedGenres = Array.from(new Set(
                grp.items.flatMap(it => ((it.sample || it).genre || '').split(',').map(s => s.trim()).filter(Boolean))
            )).join(', ');

            const collObj = {
                type: 'collection',
                isCollection: true,
                collectionKey: key,
                name: grp.name,
                title: grp.name,
                path: first.path || '',
                count: grp.items.length,
                items: grp.items.map(it => it.sample || it),
                sample: first,
                poster: grp.poster || grp.items.map(it => (it.sample || it).tmdb_poster).find(Boolean) || '',
                yearRange: yearRange,
                vote_average: avgVote,
                genre: mergedGenres || first.genre,
                id: Math.max(...grp.items.map(it => Number(it.id || (it.sample && it.sample.id) || 0))),
                date: Math.max(...grp.items.map(it => Number((it.sample || it).date || 0)))
            };
            window._collectionsStore[key] = collObj;
            result.push(collObj);
        } else {
            looseMovies.push(...grp.items);
        }
    });

    result.push(...looseMovies);
    return result;
}


/**
 * `setupNetflixRootFilters(categoriesArray, genresArray)`
 * Configura los menús desplegables de categorías y géneros en la vista principal de video estilo Netflix.
 */
function setupNetflixRootFilters(categoriesArray, genresArray) {
    if (!window.netflixGenreFilter) window.netflixGenreFilter = null;

    window.filterByGenre = function (genre) {
        const targetGenre = (typeof genre === 'string') ? genre : (genre?.dataset?.genre ?? null);
        window.netflixGenreFilter = (window.netflixGenreFilter === targetGenre) ? null : targetGenre;
        window.netflixActiveSubtheme = 'Todos';
        window.netflixActiveCineMix = null;
        window.netflixGridRenderLimit = 84;
        videoUIState.recommendationsOpen = false;
        renderLib();
    };

    window.hideDropdownByType = function (type, exceptRoot = null) {
        const selector = `[data-${type}-root]`;
        const menuSel = `[data-${type}-menu]`;
        const chevronSel = `[data-${type}-chevron]`;
        document.querySelectorAll(selector).forEach(root => {
            if (exceptRoot && root === exceptRoot) return;
            const menu = root.querySelector(menuSel);
            const chev = root.querySelector(chevronSel);
            if (menu) menu.classList.add('hidden');
            if (chev) chev.style.transform = 'rotate(0deg)';
        });
    };

    window.changeNetflixCategory = async function (newCat) {
        newCat = (typeof newCat === 'string') ? newCat : (newCat?.dataset?.category || '');
        window.hideDropdownByType('category');
        if (newCat === '🔞 Adult') {
            const isUnlocked = Boolean(libData?.adult_unlocked || (libData?.files || []).some(f => f.is_adult));
            if (!isUnlocked) {
                const pin = getMasterPin('PIN para ver contenido +18:');
                if (!pin) return;
                window.netflixActiveCategory = newCat;
                window.netflixGenreFilter = null;
                window.netflixActiveSubtheme = 'Todos';
                window.netflixActiveCineMix = null;
                window.netflixGridRenderLimit = 84;
                videoUIState.recommendationsOpen = false;
                const mobileInput = document.getElementById('lib-search-mobile');
                const desktopInput = document.getElementById('lib-search-desktop');
                if (mobileInput) mobileInput.value = '';
                if (desktopInput) desktopInput.value = '';
                await cargarLib();
                if (!libData?.adult_unlocked && !(libData?.files || []).some(f => f.is_adult)) {
                    sessionStorage.removeItem('kraken_master_pin');
                    window.netflixActiveCategory = 'Peliculas';
                    showToast('PIN incorrecto', 'error');
                    renderLib();
                }
                return;
            }
        }
        window.netflixActiveCategory = newCat;
        window.netflixGenreFilter = null;
        window.netflixActiveSubtheme = 'Todos';
        window.netflixActiveCineMix = null;
        window.netflixGridRenderLimit = 84;
        videoUIState.recommendationsOpen = false;
        const mobileInput = document.getElementById('lib-search-mobile');
        const desktopInput = document.getElementById('lib-search-desktop');
        if (mobileInput) mobileInput.value = '';
        if (desktopInput) desktopInput.value = '';
        if (typeof updateSidebarAndBottomNav === 'function') updateSidebarAndBottomNav('video');
        renderLib();
    };

    window.getWatchlistKeyForItem = function (item) {
        if (!item) return { key: '', path: '' };
        const src = item.sample || item;
        const normItem = String(item._normalizedPath || item.path || '').replace(/\\/g, '/').trim().replace(/\/+$/, '');
        const normSrc = String(src._normalizedPath || src.path || '').replace(/\\/g, '/').trim().replace(/\/+$/, '');
        const isSeriesItem = item.type === 'folder' || item.folder_type === 'series' || src.folder_type === 'series';
        if (isSeriesItem) {
            const parts = (normItem || normSrc).split('/').filter(Boolean);
            if (parts.length >= 3) {
                return { key: parts.slice(0, 3).join('/'), path: normSrc || normItem };
            }
        }
        return { key: normItem || normSrc, path: normSrc || normItem };
    };

    window.updateVideoWatchlistBadge = function () {
        const badge = document.getElementById('sidebar-watchlist-count');
        if (!badge) return;
        const files = (libData && Array.isArray(libData.files)) ? libData.files : [];
        const keys = new Set();
        files.forEach(f => {
            if (!f || f.type !== 'video' || f.is_adult || !f.in_watchlist) return;
            const info = window.getWatchlistKeyForItem(f);
            if (info.key) keys.add(info.key);
        });
        const cnt = keys.size;
        badge.textContent = String(cnt);
        badge.classList.toggle('hidden', cnt === 0);
    };

    window.toggleVideoWatchlist = async function (itemKey, mediaPath, btnEl) {
        const cleanKey = String(itemKey || mediaPath || '').replace(/\\/g, '/').trim().replace(/\/+$/, '');
        const cleanPath = String(mediaPath || cleanKey).replace(/\\/g, '/').trim().replace(/\/+$/, '');
        if (!cleanKey) return;

        const hdrs = { 'Content-Type': 'application/json' };
        if (window.krakenAuth && typeof window.krakenAuth.headers === 'function') {
            Object.assign(hdrs, window.krakenAuth.headers());
        }
        try {
            const res = await fetch('/api/watchlist/toggle', {
                method: 'POST',
                headers: hdrs,
                body: JSON.stringify({ item_key: cleanKey, media_path: cleanPath, media_type: 'video' })
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
                showToast(data.error || 'No se pudo actualizar Por ver', 'error');
                return;
            }
            const nextState = Boolean(data.in_watchlist);
            if (libData && Array.isArray(libData.files)) {
                libData.files.forEach(f => {
                    if (!f || f.type !== 'video') return;
                    const pNorm = String(f.path || '').replace(/\\/g, '/').trim().replace(/\/+$/, '');
                    if (pNorm === cleanKey || pNorm === cleanPath || pNorm.startsWith(cleanKey + '/')) {
                        f.in_watchlist = nextState;
                    }
                });
            }
            if (btnEl) {
                btnEl.dataset.wlActive = nextState ? '1' : '0';
                const lbl = btnEl.querySelector('[data-wl-label]');
                if (lbl) lbl.textContent = nextState ? 'En Por ver' : 'Por ver';
                const ico = btnEl.querySelector('i');
                if (ico) {
                    ico.classList.toggle('fa-solid', nextState);
                    ico.classList.toggle('fa-regular', !nextState);
                }
                btnEl.classList.toggle('text-amber-300', nextState);
                btnEl.classList.toggle('border-amber-400/50', nextState);
            }
            window.updateVideoWatchlistBadge();
            showToast(nextState ? '🔖 Añadido a Por ver' : '🔖 Quitado de Por ver', 'success');
            if (currentLibrary === 'video' && (window.netflixActiveCategory === '🔖 Por ver' || currentPath === '')) {
                if (window.netflixActiveCategory === '🔖 Por ver') renderLib();
            }
        } catch (e) {
            console.warn('Error toggleVideoWatchlist:', e);
            showToast('Error al actualizar Por ver', 'error');
        }
    };

    window.changeNetflixDecade = function (dec) {
        window.netflixActiveDecade = dec;
        window.netflixGridRenderLimit = 84;
        window.hideDropdownByType('decade');
        window.hideDropdownByType('advfilters');
        renderLib();
    };

    window.changeNetflixDuration = function (dur) {
        window.netflixActiveDuration = dur;
        window.netflixGridRenderLimit = 84;
        window.hideDropdownByType('duration');
        window.hideDropdownByType('advfilters');
        renderLib();
    };

    window.changeNetflixTech = function (tech) {
        window.netflixActiveTech = tech;
        window.netflixGridRenderLimit = 84;
        window.hideDropdownByType('tech');
        window.hideDropdownByType('advfilters');
        renderLib();
    };

    window.changeNetflixCountry = function (code) {
        window.netflixActiveCountry = code || 'Todos';
        window.netflixGridRenderLimit = 84;
        window.hideDropdownByType('country');
        renderLib();
    };

    window.resetNetflixAdvancedFilters = function () {
        window.netflixActiveDecade = 'Todas';
        window.netflixActiveDuration = 'Todas';
        window.netflixActiveTech = 'Todos';
        window.netflixActiveCountry = 'Todos';
        window.netflixActiveSubtheme = 'Todos';
        window.netflixActiveCineMix = null;
        window.netflixSortBy = 'recent';
        window.netflixActivePersonFilter = null;
        window.netflixGridRenderLimit = 84;
        window.hideDropdownByType('advfilters');
        window.hideDropdownByType('country');
        renderLib();
    };

    window.changeNetflixSort = function (sort) {
        window.netflixSortBy = sort;
        window.hideDropdownByType('sort');
        window.hideDropdownByType('advfilters');
        renderLib();
    };

    window.changeNetflixSubtheme = function (subId) {
        window.netflixActiveSubtheme = subId;
        window.netflixGridRenderLimit = 84;
        renderLib();
    };

    window.toggleGroupCollections = function () {
        window.netflixGroupCollections = !window.netflixGroupCollections;
        try { localStorage.setItem('kraken_group_collections', String(window.netflixGroupCollections)); } catch (_) {}
        window.netflixGridRenderLimit = 84;
        if (typeof showToast === 'function') {
            showToast(window.netflixGroupCollections ? '📚 Agrupación de Sagas activada' : '🎬 Modo Películas individuales', 'info');
        }
        renderLib();
    };

    window.toggleCustomFilterDropdown = function (event, type) {
        if (event) event.stopPropagation();
        const targetEl = (event && (event.currentTarget || event.target)) || null;
        const root = targetEl && typeof targetEl.closest === 'function'
            ? targetEl.closest(`[data-${type}-root]`)
            : document.querySelector(`[data-${type}-root]`);
        if (!root) return;
        const menu = root.querySelector(`[data-${type}-menu]`);
        const chev = root.querySelector(`[data-${type}-chevron]`);
        const isHidden = menu ? menu.classList.contains('hidden') : true;
        ['category', 'genre', 'advfilters', 'discover', 'country', 'decade', 'duration', 'tech', 'sort'].forEach(t => window.hideDropdownByType(t));
        if (menu && isHidden) {
            menu.style.position = '';
            menu.style.top = '';
            menu.style.left = '';
            menu.style.right = '';
            menu.style.zIndex = '';
            menu.classList.remove('hidden');
            const vw = window.innerWidth || 360;
            const rootRect = root.getBoundingClientRect();
            if (vw < 768) {
                menu.style.position = 'fixed';
                menu.style.zIndex = '120';
                menu.style.right = 'auto';
                menu.style.top = `${Math.min(window.innerHeight - 180, Math.round(rootRect.bottom + 8))}px`;
                const menuW = Math.min(vw - 24, menu.offsetWidth || 280);
                const clampedLeft = Math.max(12, Math.min(Math.round(rootRect.left), vw - menuW - 12));
                menu.style.left = `${clampedLeft}px`;
            } else {
                const rect = menu.getBoundingClientRect();
                if (rect.left < 8) {
                    menu.style.right = 'auto';
                    menu.style.left = '0px';
                } else if (rect.right > vw - 10) {
                    const shift = Math.min(rect.left - 8, rect.right - (vw - 10));
                    if (shift > 0) menu.style.left = `-${Math.round(shift)}px`;
                }
            }
            if (chev) chev.style.transform = 'rotate(180deg)';
        }
    };

    window.toggleCategoryDropdown = function (event) { window.toggleCustomFilterDropdown(event, 'category'); };
    window.toggleGenreDropdown = function (event) { window.toggleCustomFilterDropdown(event, 'genre'); };

    if (!window.__krakenDropdownOutsideBound) {
        window.__krakenDropdownOutsideBound = true;
        document.addEventListener('click', function (e) {
            ['category', 'genre', 'advfilters', 'discover', 'country', 'decade', 'duration', 'tech', 'sort'].forEach(t => {
                if (!e.target.closest(`[data-${t}-root]`)) window.hideDropdownByType?.(t);
            });
        });
    }

    window.toggleRecommendations = function () {
        const section = document.getElementById('recommendations-section');
        const btn = document.getElementById('recommendations-btn');
        if (section) {
            const isHidden = section.classList.contains('hidden');
            if (isHidden) {
                section.classList.remove('hidden');
                videoUIState.recommendationsOpen = true;
                if (btn) btn.classList.add('ring-2', 'ring-emerald-400/50');
                setTimeout(() => {
                    if (typeof window.scrollKrakenMainTo === 'function') window.scrollKrakenMainTo(section, 'smooth');
                }, 100);
            } else {
                section.classList.add('hidden');
                videoUIState.recommendationsOpen = false;
                if (btn) btn.classList.remove('ring-2', 'ring-emerald-400/50');
            }
        }
    };

    const categoryMenuHtml = categoriesArray.map(cat => {
        const isActive = cat === window.netflixActiveCategory;
        return `<button onclick="changeNetflixCategory(this.dataset.category)" data-category="${escapeHtml(cat)}"
            class="w-full text-left px-4 py-2.5 text-sm font-bold transition-colors
            ${isActive ? 'bg-emerald-500 text-white' : 'text-zinc-300 hover:bg-white/10 hover:text-white'}">${escapeHtml(cat)}</button>`;
    }).join('');

    const genreMenuHtml = genresArray.map(g => {
        const isActive = window.netflixGenreFilter === g;
        return `<button onclick="filterByGenre(this.dataset.genre)" data-genre="${escapeHtml(g)}"
            class="w-full text-left px-4 py-2.5 text-sm font-bold transition-colors
            ${isActive ? 'bg-emerald-500 text-white' : 'text-zinc-300 hover:bg-white/10 hover:text-white'}">${escapeHtml(g)}</button>`;
    }).join('');

    return { categoryMenuHtml, genreMenuHtml };
}

/**
 * `appendNetflixRecommendationsSection(container, uniqueShows)`
 * Inserta el carrusel horizontal de recomendaciones aleatorias en la portada de video.
 */
/**
 * Aplica los filtros combinables avanzados: Persona, Sub-temática, Década, Duración, Formato y Ordenamiento
 */
function _matchShowOrCollection(show, predicate) {
    if (show && show.isCollection && Array.isArray(show.items)) {
        return show.items.some(it => predicate(it.sample ? it.sample : it, show));
    }
    return predicate(show.sample ? show.sample : show, show);
}

window.applyVideoAdvancedFilters = function (shows) {
    let result = [...shows];

    // 1. Filtro por Persona (Director / Actor / Estudio)
    if (window.netflixActivePersonFilter && window.netflixActivePersonFilter.name) {
        const pTerm = normalizeText(window.netflixActivePersonFilter.name);
        const collectionMatch = typeof window.krkCollectionMatcher === 'function' ? window.krkCollectionMatcher(window.netflixActivePersonFilter) : null;
        result = result.filter(show => _matchShowOrCollection(show, (src, parent) => {
            if (collectionMatch) return collectionMatch(src, parent);
            const dir = normalizeText(src.tmdb_director || '');
            const cast = normalizeText(src.tmdb_cast || '');
            const studio = normalizeText(src.tmdb_studio || '');
            return dir.includes(pTerm) || cast.includes(pTerm) || studio.includes(pTerm);
        }));
    }

    // 2. Filtro por Sub-temática contextual
    if (window.netflixActiveSubtheme && window.netflixActiveSubtheme !== 'Todos' && window.netflixGenreFilter) {
        const subList = getSubthemesForGenre(window.netflixGenreFilter) || [];
        const currentSub = subList.find(s => s.id === window.netflixActiveSubtheme);
        if (currentSub && currentSub.terms) {
            result = result.filter(show => _matchShowOrCollection(show, (src, parent) => {
                const kw = normalizeText(src.tmdb_keywords || '');
                const text = normalizeText((src.tmdb_title || src.title || parent.name || '') + ' ' + (src.tmdb_overview || '') + ' ' + (src.genre || ''));
                return currentSub.terms.some(t => {
                    const nt = normalizeText(t);
                    return kw.includes(nt) || text.includes(nt);
                });
            }));
        }
    }

    // 2b. Filtro por Cine Mix activo (Temas, Directores, Estudios, Curados o Género)
    if (window.netflixActiveCineMix && typeof window.netflixActiveCineMix.matchFn === 'function') {
        const mixMatchFn = window.netflixActiveCineMix.matchFn;
        result = result.filter(show => _matchShowOrCollection(show, (src, parent) => mixMatchFn(src, parent)));
    }

    // 3. Filtro por Década
    if (window.netflixActiveDecade && window.netflixActiveDecade !== 'Todas') {
        const dec = window.netflixActiveDecade;
        result = result.filter(show => _matchShowOrCollection(show, (src) => {
            const y = parseInt(src.tmdb_year || 0, 10);
            if (!y) return false;
            if (dec === '2020s') return y >= 2020;
            if (dec === '2010s') return y >= 2010 && y <= 2019;
            if (dec === '2000s') return y >= 2000 && y <= 2009;
            if (dec === '1990s') return y >= 1990 && y <= 1999;
            if (dec === 'Clásicos') return y < 1990;
            return true;
        }));
    }

    // 4. Filtro por Duración
    if (window.netflixActiveDuration && window.netflixActiveDuration !== 'Todas') {
        const dur = window.netflixActiveDuration;
        result = result.filter(show => _matchShowOrCollection(show, (src) => {
            const sec = Number(src.duration_sec || 0);
            if (!sec) return true;
            if (dur === 'cortas') return sec < 5700;
            if (dur === 'estandar') return sec >= 5700 && sec <= 7800;
            if (dur === 'epicas') return sec > 7800;
            return true;
        }));
    }

    // 4b. Filtro por País (estilo MUBI — botón mundito junto a ¿Qué veo?)
    if (window.netflixActiveCountry && window.netflixActiveCountry !== 'Todos') {
        const targetC = String(window.netflixActiveCountry).trim().toUpperCase();
        result = result.filter(show => _matchShowOrCollection(show, (src) => {
            const codes = String(src.tmdb_country || '').split(',').map(c => c.trim().toUpperCase()).filter(Boolean);
            return codes.includes(targetC);
        }));
    }

    // 5. Filtro Rápido / Calidad / Estado
    if (window.netflixActiveTech && window.netflixActiveTech !== 'Todos') {
        const tech = window.netflixActiveTech;
        result = result.filter(show => _matchShowOrCollection(show, (src) => {
            if (tech === 'favs') {
                return Number(src.rating || 0) === 1;
            }
            if (tech === '4k') {
                const res = (src.video_resolution || '').toLowerCase();
                return res.includes('4k') || res.includes('2160');
            }
            if (tech === 'es') {
                const tracks = (src.audio_tracks || '').toLowerCase();
                const lang = (src.language || '').toLowerCase();
                return tracks.includes('es') || tracks.includes('latino') || tracks.includes('spa') || lang === 'es';
            }
            if (tech === 'sin_ver') {
                const prog = Number(src.progress_seconds || 0);
                const fin = Boolean(src.is_finished);
                return prog === 0 && !fin;
            }
            if (tech === 'top_rated') {
                const vote = Number(src.tmdb_vote_average || 0);
                const fav = Number(src.rating || 0) === 1;
                return vote >= 7.5 || fav;
            }
            if (tech === 'erotic') {
                if (src.is_adult) return true;
                const cert = String(src.tmdb_rating || '').trim().toLowerCase();
                if (['nc-17', 'x', '18', '18+', 'd'].includes(cert)) return true;
                const blob = normalizeText(`${src.tmdb_keywords || ''} ${src.tmdb_overview || ''} ${src.genre || ''}`);
                return ['erotic', 'eroticism', 'erotic thriller', 'softcore', 'sexploitation', 'erotica', 'unsimulated sex', 'pink film', 'bdsm', 'voyeurism', 'sensual', 'erotico', 'erotica', 'erotismo', 'pornography'].some(k => blob.includes(k));
            }
            return true;
        }));
    }

    // 6. Ordenamiento
    const sortBy = window.netflixSortBy || 'recent';
    result.sort((a, b) => {
        const srcA = a.sample ? a.sample : a;
        const srcB = b.sample ? b.sample : b;
        if (sortBy === 'rating_desc') {
            const vA = Number(srcA.tmdb_vote_average || 0);
            const vB = Number(srcB.tmdb_vote_average || 0);
            if (vB !== vA) return vB - vA;
            return (Number(b.id || srcB.id || 0) - Number(a.id || srcA.id || 0)) || ((b.date || 0) - (a.date || 0));
        }
        if (sortBy === 'year_desc') {
            const yA = parseInt(srcA.tmdb_year || 0, 10);
            const yB = parseInt(srcB.tmdb_year || 0, 10);
            return yB - yA;
        }
        if (sortBy === 'year_asc') {
            const yA = parseInt(srcA.tmdb_year || 0, 10) || 9999;
            const yB = parseInt(srcB.tmdb_year || 0, 10) || 9999;
            return yA - yB;
        }
        if (sortBy === 'title_asc') {
            const tA = (a.name || a.title || '').toLowerCase();
            const tB = (b.name || b.title || '').toLowerCase();
            return tA.localeCompare(tB);
        }
        if (sortBy === 'duration_asc') {
            const dA = Number(srcA.duration_sec || 0) || 999999;
            const dB = Number(srcB.duration_sec || 0) || 999999;
            return dA - dB;
        }
        // 'recent' = orden real de llegada a Kraken (id autoincremental en SQLite)
        const idDiff = Number(b.id || srcB.id || 0) - Number(a.id || srcA.id || 0);
        if (idDiff !== 0) return idDiff;
        return (b.date || 0) - (a.date || 0);
    });

    return result;
};

window._cineMixStore = window._cineMixStore || {};

window.clearActiveCineMix = function () {
    window.netflixActiveCineMix = null;
    window.netflixActiveSubtheme = 'Todos';
    window.netflixGridRenderLimit = 84;
    if (typeof renderLib === 'function') renderLib();
};

window.selectCineMix = function (mixId) {
    const mix = window._cineMixStore && window._cineMixStore[mixId];
    if (!mix) return;
    if (mix.subthemeId && window.netflixGenreFilter) {
        window.netflixActiveCineMix = null;
        window.netflixActiveSubtheme = (window.netflixActiveSubtheme === mix.subthemeId) ? 'Todos' : mix.subthemeId;
    } else {
        const already = window.netflixActiveCineMix && window.netflixActiveCineMix.id === mix.id;
        window.netflixActiveCineMix = already ? null : mix;
    }
    window.netflixGridRenderLimit = 84;
    if (typeof renderLib === 'function') renderLib();
};

window.rotateCineMixes = function () {
    window.netflixCineMixSeed = Number(window.netflixCineMixSeed || 0) + 1;
    if (typeof renderLib === 'function') renderLib();
};

window.playCineMixMarathon = function (mixId) {
    const mix = window._cineMixStore && window._cineMixStore[mixId];
    if (!mix || !Array.isArray(mix.items) || mix.items.length === 0) return;
    const queue = [];
    mix.items.forEach(item => {
        if (item.type === 'folder' && item.folder_type !== 'movie') {
            const fp = (item.path || '').replace(/\\/g, '/').replace(/\/$/, '');
            const eps = (libData.files || []).filter(f => f.type === 'video' && (f.path || '').replace(/\\/g, '/').startsWith(fp + '/'));
            if (eps.length > 0) queue.push(eps[0]);
        } else {
            const f = item.sample || item;
            if (f && f.path) queue.push(f);
        }
    });
    if (queue.length === 0) return;
    for (let i = queue.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [queue[i], queue[j]] = [queue[j], queue[i]];
    }
    playerQueue = queue.slice(0, 30);
    currentTrackIndex = 0;
    if (typeof showToast === 'function') showToast(`🎬 Maratón ${mix.label}: ${playerQueue.length} títulos`, 'success');
    if (typeof playVideoMode === 'function') playVideoMode(playerQueue[0]);
};

/** Busca palabras completas (con plural): "robo" no debe encontrar "robot" ni "cult" encontrar "cultura". */
function krkTermMatcher(terms) {
    const alts = terms.map(t => normalizeText(t).trim()).filter(Boolean).map(t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    if (!alts.length) return () => false;
    const re = new RegExp(`(?:^|[^a-z0-9])(?:${alts.join('|')})(?:e?s)?(?![a-z0-9])`);
    return (blob) => re.test(blob);
}

function _getShowNormSearchBlob(src, parent) {
    if (typeof src._cineNormBlob === 'string') return src._cineNormBlob;
    const blob = normalizeText(
        `${src.tmdb_keywords || ''} ${src.tmdb_title || src.title || parent?.name || ''} ${src.tmdb_overview || ''} ${src.genre || ''}`
    );
    src._cineNormBlob = blob;
    return blob;
}

function _pickCineMixArt(items) {
    const normFn = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    for (let i = 0; i < items.length; i++) {
        const s = items[i].sample || items[i];
        const raw = s.tmdb_poster || s.tmdb_backdrop || '';
        if (raw) {
            return normFn ? normFn(raw, s.tmdb_poster ? 'w500' : 'w780') : raw;
        }
    }
    return '';
}

window.appendVideoSmartMixesRow = function (container, uniqueShows) {
    if (!container || !Array.isArray(uniqueShows) || uniqueShows.length === 0) return;

    const activeGenre = window.netflixGenreFilter || null;
    const normFn = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    const minCount = uniqueShows.length < 18 ? 2 : 3;
    window._cineMixStore = {};

    let selectedMixes = [];

    if (activeGenre) {
        const targetG = normalizeText(activeGenre);
        const genreShows = uniqueShows.filter(show => _matchShowOrCollection(show, (src) => {
            const gs = (show.genre || src.genre || '').split(',').map(x => normalizeText(x.trim()));
            return gs.includes(targetG);
        }));
        const subMin = genreShows.length < 10 ? 1 : 2;
        const subList = getSubthemesForGenre(activeGenre) || [];

        subList.forEach(sub => {
            const normTerms = sub.terms.map(t => normalizeText(t)).filter(Boolean);
            const matchFn = (src, parent) => {
                const blob = _getShowNormSearchBlob(src, parent);
                return normTerms.some(nt => blob.includes(nt));
            };
            const matched = genreShows.filter(sh => _matchShowOrCollection(sh, matchFn));
            if (matched.length >= subMin) {
                selectedMixes.push({
                    id: `sub:${sub.id}`,
                    subthemeId: sub.id,
                    label: sub.label.replace(/^[^\w\s]+\s*/, ''),
                    fullLabel: sub.label,
                    icon: 'fa-sparkles',
                    gradient: 'from-cyan-700/35 to-black',
                    border: 'border-cyan-500/40',
                    items: matched,
                    matchFn
                });
            }
        });

        // Directores destacados dentro del género activo
        const dirCounts = new Map();
        genreShows.forEach(sh => {
            const s = sh.sample || sh;
            (s.tmdb_director || '').split(',').map(d => d.trim()).filter(Boolean).forEach(d => {
                if (!dirCounts.has(d)) dirCounts.set(d, []);
                dirCounts.get(d).push(sh);
            });
        });
        Array.from(dirCounts.entries())
            .filter(([, list]) => list.length >= 2)
            .sort((a, b) => b[1].length - a[1].length)
            .slice(0, 3)
            .forEach(([dir, list]) => {
                const normDir = normalizeText(dir);
                selectedMixes.push({
                    id: `dir:${normDir}`,
                    label: dir,
                    fullLabel: `🎬 ${dir}`,
                    icon: 'fa-clapperboard',
                    gradient: 'from-emerald-700/30 to-black',
                    border: 'border-emerald-500/35',
                    items: list,
                    matchFn: (src) => normalizeText(src.tmdb_director || '').includes(normDir)
                });
            });
    } else {
        const themePool = [];
        const creatorPool = [];
        const curatedPool = [];
        const genrePool = [];

        // 1. Temas / Subgéneros transversales (Vampiros, Culto, Cyberpunk, etc.)
        CINE_THEME_CATALOG.forEach(t => {
            const matches = krkTermMatcher(t.terms);
            const matchFn = (src, parent) => matches(_getShowNormSearchBlob(src, parent));
            const matched = uniqueShows.filter(sh => _matchShowOrCollection(sh, matchFn));
            if (matched.length >= minCount) {
                themePool.push({
                    id: t.id,
                    label: t.label,
                    icon: t.icon,
                    gradient: t.gradient,
                    border: t.border,
                    items: matched,
                    matchFn
                });
            }
        });

        // 2. Directores y Estudios reales en tu colección
        const dirMap = new Map();
        const studioMap = new Map();
        uniqueShows.forEach(sh => {
            const s = sh.sample || sh;
            (s.tmdb_director || '').split(',').map(x => x.trim()).filter(Boolean).forEach(d => {
                if (!dirMap.has(d)) dirMap.set(d, []);
                dirMap.get(d).push(sh);
            });
            (s.tmdb_studio || '').split(',').map(x => x.trim()).filter(x => x.length >= 2).slice(0, 1).forEach(st => {
                if (!studioMap.has(st)) studioMap.set(st, []);
                studioMap.get(st).push(sh);
            });
        });
        Array.from(dirMap.entries())
            .filter(([, list]) => list.length >= minCount)
            .sort((a, b) => b[1].length - a[1].length)
            .slice(0, 8)
            .forEach(([dir, list]) => {
                const normDir = normalizeText(dir);
                creatorPool.push({
                    id: `dir:${normDir}`,
                    label: `Cine de ${dir}`,
                    icon: 'fa-clapperboard',
                    gradient: 'from-emerald-700/30 to-black',
                    border: 'border-emerald-500/35',
                    items: list,
                    matchFn: (src) => normalizeText(src.tmdb_director || '').includes(normDir)
                });
            });
        Array.from(studioMap.entries())
            .filter(([, list]) => list.length >= minCount)
            .sort((a, b) => b[1].length - a[1].length)
            .slice(0, 5)
            .forEach(([st, list]) => {
                const normSt = normalizeText(st);
                creatorPool.push({
                    id: `studio:${normSt}`,
                    label: `Sello ${st}`,
                    icon: 'fa-building',
                    gradient: 'from-amber-700/30 to-black',
                    border: 'border-amber-500/35',
                    items: list,
                    matchFn: (src) => normalizeText(src.tmdb_studio || '').includes(normSt)
                });
            });

        // 3. Curados por estado/tiempo
        const gemFn = (src) => Number(src.tmdb_vote_average || 0) >= 7.5 && Number(src.progress_seconds || 0) === 0 && !src.is_finished;
        const gemItems = uniqueShows.filter(sh => _matchShowOrCollection(sh, gemFn));
        if (gemItems.length >= minCount) {
            curatedPool.push({ id: 'cur:gems', label: 'Joyas Sin Ver (7.5+)', icon: 'fa-gem', gradient: 'from-amber-600/35 to-black', border: 'border-amber-400/40', items: gemItems, matchFn: gemFn });
        }
        const shortFn = (src) => { const sec = Number(src.duration_sec || 0); return sec > 0 && sec < 5880; };
        const shortItems = uniqueShows.filter(sh => _matchShowOrCollection(sh, shortFn));
        if (shortItems.length >= minCount) {
            curatedPool.push({ id: 'cur:short', label: 'Cortas (< 98 min)', icon: 'fa-bolt', gradient: 'from-cyan-600/30 to-black', border: 'border-cyan-400/40', items: shortItems, matchFn: shortFn });
        }
        const retroFn = (src) => { const y = parseInt(src.tmdb_year || 0, 10); return y >= 1980 && y <= 1999; };
        const retroItems = uniqueShows.filter(sh => _matchShowOrCollection(sh, retroFn));
        if (retroItems.length >= minCount) {
            curatedPool.push({ id: 'cur:retro', label: 'Clásicos 80s–90s', icon: 'fa-film', gradient: 'from-purple-600/30 to-black', border: 'border-purple-400/40', items: retroItems, matchFn: retroFn });
        }

        // 4. Mixes por Género (conservando variedad por género)
        const gMap = new Map();
        uniqueShows.forEach(sh => {
            const s = sh.sample || sh;
            (showGenres(sh, s)).forEach(g => {
                if (!gMap.has(g)) gMap.set(g, []);
                gMap.get(g).push(sh);
            });
        });
        function showGenres(sh, s) {
            return (sh.genre || s.genre || '').split(',').map(x => x.trim()).filter(Boolean);
        }
        Array.from(gMap.entries())
            .filter(([, list]) => list.length >= minCount)
            .sort((a, b) => b[1].length - a[1].length)
            .slice(0, 10)
            .forEach(([g, list]) => {
                const normG = normalizeText(g);
                genrePool.push({
                    id: `genre:${normG}`,
                    label: `Mix ${g}`,
                    icon: 'fa-masks-theater',
                    gradient: 'from-indigo-700/30 to-black',
                    border: 'border-indigo-500/35',
                    items: list,
                    matchFn: (src, parent) => ((parent?.genre || src.genre || '').split(',').map(x => normalizeText(x.trim()))).includes(normG)
                });
            });

        // Shuffle determinista con semilla diaria + giro manual (🎲)
        const today = new Date();
        const dayKey = `${today.getFullYear()}-${today.getMonth() + 1}-${today.getDate()}`;
        const seedStr = `${dayKey}|${window.netflixActiveCategory || 'Todo'}|${window.netflixCineMixSeed || 0}`;
        let seed = Array.from(seedStr).reduce((acc, ch) => ((acc * 31) + ch.charCodeAt(0)) >>> 0, 2166136261);
        const seededPick = (arr) => {
            const cp = [...arr];
            for (let i = cp.length - 1; i > 0; i--) {
                seed = (seed * 1664525 + 1013904223) >>> 0;
                const j = seed % (i + 1);
                [cp[i], cp[j]] = [cp[j], cp[i]];
            }
            return cp;
        };

        selectedMixes = [
            ...seededPick(themePool).slice(0, 4),
            ...seededPick(creatorPool).slice(0, 2),
            ...seededPick(curatedPool).slice(0, 1),
            ...seededPick(genrePool).slice(0, 2),
        ];

        // Rellenar hasta 8 si algún pool quedó corto
        const usedIds = new Set(selectedMixes.map(m => m.id));
        const remainder = seededPick([...themePool, ...creatorPool, ...curatedPool, ...genrePool]).filter(m => !usedIds.has(m.id));
        while (selectedMixes.length < 8 && remainder.length > 0) {
            selectedMixes.push(remainder.shift());
        }
        // Mantener el mix activo visible si el usuario lo seleccionó
        if (window.netflixActiveCineMix && !selectedMixes.some(m => m.id === window.netflixActiveCineMix.id)) {
            selectedMixes.unshift(window.netflixActiveCineMix);
        }
    }

    if (selectedMixes.length === 0) return;

    selectedMixes.forEach(m => { window._cineMixStore[m.id] = m; });

    const activeMixId = window.netflixActiveCineMix ? window.netflixActiveCineMix.id : '';
    const activeSubId = window.netflixActiveSubtheme && window.netflixActiveSubtheme !== 'Todos' ? `sub:${window.netflixActiveSubtheme}` : '';

    const cardsHtml = selectedMixes.map(mix => {
        const isActive = (mix.id === activeMixId) || (mix.id === activeSubId);
        const artUrl = _pickCineMixArt(mix.items) || (normFn ? '' : '');
        const subKind = mix.subthemeId ? 'Subgénero' : (String(mix.id || '').startsWith('dir:') ? 'Director' : (String(mix.id || '').startsWith('studio:') ? 'Estudio' : 'Cine Mix'));
        return `
            <div class="relative shrink-0 w-28 sm:w-40 md:w-44 h-40 sm:h-56 md:h-60 rounded-xl overflow-hidden border transition-all duration-200 group bg-zinc-950 ${isActive ? 'border-emerald-400 ring-2 ring-emerald-400/50 scale-[1.02]' : `${mix.border || 'border-white/15'} hover:border-white/40`}">
                ${artUrl ? `<img src="${artUrl}" loading="lazy" class="absolute inset-0 w-full h-full object-cover opacity-80 group-hover:opacity-95 group-hover:scale-105 transition duration-500 pointer-events-none" onerror="this.style.display='none'">` : ''}
                <div class="absolute inset-0 bg-gradient-to-br ${mix.gradient || 'from-zinc-900/40 to-black'} opacity-55"></div>
                <div class="absolute inset-0 bg-gradient-to-t from-black via-black/45 to-black/15"></div>
                <button type="button" onclick="selectCineMix(this.dataset.mixId)" data-mix-id="${escapeHtml(mix.id)}"
                    class="relative z-10 w-full h-full p-2.5 sm:p-3 flex flex-col justify-between text-left tv-focusable">
                    <div class="flex items-center justify-between gap-2 w-full">
                        <span class="w-7 h-7 rounded-lg bg-black/65 backdrop-blur border border-white/15 flex items-center justify-center text-emerald-300 text-xs shadow">
                            <i class="fa-solid ${mix.icon || 'fa-film'}"></i>
                        </span>
                        <span class="text-[10px] font-black px-2 py-0.5 rounded-md bg-black/75 text-zinc-200 border border-white/15">${mix.items.length}</span>
                    </div>
                    <div class="pr-9 md:pr-0 md:group-hover:pr-9 min-w-0">
                        <div class="text-[9px] font-bold uppercase tracking-wider text-emerald-300/90 mb-0.5">${escapeHtml(subKind)}</div>
                        <div class="text-xs sm:text-sm font-black text-white leading-tight line-clamp-3 break-words drop-shadow">${escapeHtml(mix.fullLabel || mix.label)}</div>
                    </div>
                </button>
                <button type="button" onclick="event.stopPropagation(); playCineMixMarathon(this.dataset.mixId)" data-mix-id="${escapeHtml(mix.id)}"
                    title="Maratón de este mix" aria-label="Reproducir maratón ${escapeHtml(mix.label)}"
                    class="absolute right-2.5 bottom-2.5 z-20 w-8 h-8 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black flex items-center justify-center shadow-lg opacity-95 md:opacity-0 md:group-hover:opacity-100 transition tv-focusable">
                    <i class="fa-solid fa-play text-[11px] ml-0.5"></i>
                </button>
            </div>
        `;
    }).join('');

    const sectionTitle = activeGenre
        ? `<i class="fa-solid fa-sliders text-cyan-400"></i> Subgéneros en ${escapeHtml(activeGenre)}`
        : `<i class="fa-solid fa-wand-magic-sparkles text-emerald-400"></i> Cine Mixes`;

    const actionRightHtml = activeGenre
        ? ((activeSubId || activeMixId)
            ? `<button onclick="clearActiveCineMix()" class="text-[11px] font-bold px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 text-white transition tv-focusable">✕ Ver todo ${escapeHtml(activeGenre)}</button>`
            : '')
        : `<div class="flex items-center gap-2">
               ${activeMixId ? `<button onclick="clearActiveCineMix()" class="text-[11px] font-bold px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 hover:bg-emerald-500/30 transition tv-focusable">✕ Quitar mix</button>` : ''}
               <button onclick="rotateCineMixes()" class="text-[11px] font-bold px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-zinc-200 border border-white/15 transition flex items-center gap-1.5 tv-focusable">
                   <i class="fa-solid fa-dice text-amber-300"></i><span>Otros Mixes</span>
               </button>
               <button onclick="if(typeof openVideoSynapseModal==='function') openVideoSynapseModal();" class="hidden sm:inline-flex text-[11px] font-bold px-3 py-1.5 rounded-lg bg-violet-600/30 hover:bg-violet-600/50 text-violet-200 border border-violet-400/40 transition items-center gap-1.5 tv-focusable">
                   <i class="fa-solid fa-brain text-violet-300"></i><span>Sinapsis</span>
               </button>
           </div>`;

    container.innerHTML += `
        <section id="krk-cine-mixes-section" class="w-full mb-0 md:mb-2">
            <div class="flex items-center justify-between gap-2 mb-2 px-1 md:px-0">
                <h2 class="text-white text-sm md:text-base font-black tracking-tight flex items-center gap-2">${sectionTitle}</h2>
                ${actionRightHtml}
            </div>
            <div class="flex gap-2 md:gap-3 overflow-x-auto no-scrollbar pb-1 px-1 md:px-0">
                ${cardsHtml}
            </div>
        </section>
    `;
};

function appendNetflixRecommendationsSection(container, uniqueShows) {
    if (typeof window.appendVideoSmartMixesRow === 'function') {
        window.appendVideoSmartMixesRow(container, uniqueShows);
    }
}

window.scrollRowLeft = function (rowId) {
    const row = document.getElementById(rowId);
    if (row) row.scrollBy({ left: -400, behavior: 'smooth' });
};
window.scrollRowRight = function (rowId) {
    const row = document.getElementById(rowId);
    if (row) row.scrollBy({ left: 400, behavior: 'smooth' });
};
window.openVideoGenreFromRail = function (encodedGenre) {
    window.netflixGenreFilter = decodeURIComponent(encodedGenre || '');
    window.netflixActiveCineMix = null;
    window.netflixGridRenderLimit = 84;
    renderLib();
};

/**
 * `appendNetflixHero(container, heroItem)`
 * Renderiza el banner Hero principal (película o serie destacada) delegando en `renderSeriesHero`.
 */
function appendNetflixHero(container, heroItem) {
    const heroSource = heroItem.sample ? heroItem.sample : heroItem;
    const normUrl = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    const rawHeroBd = heroSource.tmdb_backdrop || heroItem.tmdb_backdrop || '';
    const rawHeroPoster = heroSource.tmdb_poster || heroItem.tmdb_poster || '';
    const heroHorizontal = normUrl
        ? normUrl(rawHeroBd, 'w1280')
        : (rawHeroBd ? (rawHeroBd.startsWith('http') ? rawHeroBd : (rawHeroBd.startsWith('/') ? `https://image.tmdb.org/t/p/w1280${rawHeroBd}` : `/caratula/${encodeURIComponent(rawHeroBd)}`)) : '');
    const heroPosterFallback = normUrl
        ? normUrl(rawHeroPoster, 'w500')
        : (rawHeroPoster ? `/caratula/${encodeURIComponent(rawHeroPoster)}` : '');
    const heroCover = heroHorizontal || heroPosterFallback || `/caratula/${(heroSource._normalizedPath || heroSource.path || '').replace(/\\/g, '/').split('/').map(p => encodeURIComponent(p)).join('/')}`;
    const isHeroMovie = heroItem.folder_type === 'movie';
    const rawCat = String(window.netflixActiveCategory || '').trim();
    const lowCat = rawCat.toLowerCase();
    const eyebrowText = (!rawCat || lowCat === 'todo' || lowCat === 'peliculas' || lowCat === 'películas' || lowCat === 'series')
        ? (isHeroMovie ? 'PELÍCULA DESTACADA' : 'SERIE DESTACADA')
        : `${rawCat} · ${isHeroMovie ? 'PELÍCULA' : 'SERIE'}`;
    const heroClickAction = isHeroMovie
        ? `playNow(this.dataset.path)`
        : (heroItem.type === 'folder' ? `openFolderPath(this.dataset.path)` : `playNow(this.dataset.path)`);

    const heroPlaceholderId = 'hero-placeholder-' + Date.now();
    container.innerHTML += `<div id="${heroPlaceholderId}" data-path="${escapeHtml(heroItem.path)}" class="relative w-full rounded-2xl md:rounded-3xl overflow-hidden shadow-2xl group border border-white/10 flex-shrink-0 mb-2 cursor-pointer transition-all duration-500 bg-[#09090b]" onclick="${heroClickAction}">
        <img src="${heroCover}" class="absolute inset-0 w-full h-full object-cover object-[center_18%] opacity-55 group-hover:opacity-70 group-hover:scale-105 transition duration-1000" onerror="this.style.display='none'">
        <div class="absolute inset-0 bg-gradient-to-t from-[#09090b] via-[#09090b]/75 to-black/15"></div>
        <div class="absolute inset-0 bg-gradient-to-r from-[#09090b]/95 via-[#09090b]/55 to-transparent"></div>
        <div class="relative z-10 pt-20 sm:pt-28 md:pt-32 px-4 pb-5 sm:px-6 sm:pb-6 md:px-9 md:pb-8 w-full lg:w-3/4 flex flex-col justify-end">
            <div class="flex items-center gap-2 mb-1.5"><div class="w-1 h-3 bg-emerald-500 rounded"></div><div class="text-[10px] md:text-xs font-black text-emerald-300/90 tracking-[0.18em] uppercase">${escapeHtml(eyebrowText)}</div></div>
            <h2 class="text-2xl sm:text-3xl md:text-4xl lg:text-5xl font-black text-white leading-[1.08] drop-shadow-xl mb-2 line-clamp-2">${escapeHtml(window.splitTitleYear(heroItem.name || heroItem.title || '').title)}</h2>
        </div>
    </div>`;

    if (typeof renderSeriesHero === 'function') {
        renderSeriesHero(heroItem, window.netflixActiveCategory).then(richHtml => {
            const placeholder = document.getElementById(heroPlaceholderId);
            if (placeholder && richHtml) {
                const wrapper = document.createElement('div');
                wrapper.innerHTML = richHtml;
                const richEl = wrapper.firstElementChild;
                if (richEl) {
                    richEl.style.opacity = '0';
                    placeholder.replaceWith(richEl);
                    requestAnimationFrame(() => { richEl.style.transition = 'opacity 0.5s'; richEl.style.opacity = '1'; });
                }
            }
        }).catch(e => console.warn('[HERO] Async upgrade failed:', e));
    }
}

/**
 * `appendNetflixGrid(container, showsToDisplay)`
 * Renderiza la cuadrícula paginada de títulos de video con soporte para carga incremental ('Cargar más').
 */
/**
 * `appendPersonHeroBanner(container, showsToDisplay, uniqueShows)`
 * Renderiza un Hero dedicado al Director, Actor o Estudio activo, con estadísticas de su filmografía y botón de Maratón.
 */
window.appendPersonHeroBanner = function (container, showsToDisplay, uniqueShows) {
    const person = window.netflixActivePersonFilter;
    if (!person || !person.name) return;

    const roleUpper = (person.role || 'Persona').toUpperCase();
    const roleBadge = roleUpper.includes('DIRECTOR')
        ? '🎬 DIRECTOR DESTACADO'
        : (roleUpper.includes('ESTUDIO') ? '🏢 ESTUDIO PRODUCTOR'
            : (person.role === 'País' ? 'CINE DEL MUNDO' : (person.role === 'Tema' ? 'COLECCIÓN' : '🎭 ESTRELLA DE REPARTO')));

    // Escoger la película/serie mejor valorada o más reciente para el fondo
    const sorted = [...showsToDisplay].sort((a, b) => {
        const sA = a.sample || a;
        const sB = b.sample || b;
        const vDiff = Number(sB.tmdb_vote_average || 0) - Number(sA.tmdb_vote_average || 0);
        if (vDiff !== 0) return vDiff;
        return Number(b.date || 0) - Number(a.date || 0);
    });

    const bestShow = sorted[0] || uniqueShows[0];
    const bestSrc = bestShow ? (bestShow.sample || bestShow) : {};
    const normUrl = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    const backdropUrl = normUrl
        ? (normUrl(bestSrc.tmdb_backdrop, 'w1280') || normUrl(bestSrc.tmdb_poster, 'w500'))
        : (bestSrc.tmdb_backdrop
            ? (bestSrc.tmdb_backdrop.startsWith('http') ? bestSrc.tmdb_backdrop : (bestSrc.tmdb_backdrop.startsWith('/') ? `https://image.tmdb.org/t/p/w1280${bestSrc.tmdb_backdrop}` : `/caratula/${encodeURIComponent(bestSrc.tmdb_backdrop)}`))
            : (bestSrc.tmdb_poster
                ? (bestSrc.tmdb_poster.startsWith('http') || bestSrc.tmdb_poster.startsWith('/caratula/') ? bestSrc.tmdb_poster : `/caratula/${encodeURIComponent(bestSrc.tmdb_poster)}`)
                : ''));

    // Estadísticas de su filmografía en la biblioteca
    const genresFreq = {};
    const years = [];
    let voteSum = 0;
    let voteCount = 0;

    showsToDisplay.forEach(item => {
        const src = item.sample || item;
        (src.tmdb_genres || src.genre || '').split(',').map(s => s.trim()).filter(Boolean).forEach(g => {
            genresFreq[g] = (genresFreq[g] || 0) + 1;
        });
        const y = parseInt(src.tmdb_year || 0, 10);
        if (y > 1900) years.push(y);
        const v = Number(src.tmdb_vote_average || 0);
        if (v > 0) {
            voteSum += v;
            voteCount++;
        }
    });

    const topGenres = Object.keys(genresFreq).sort((a, b) => genresFreq[b] - genresFreq[a]).slice(0, 4);
    const avgRating = voteCount > 0 ? (voteSum / voteCount).toFixed(1) : null;
    years.sort((a, b) => a - b);
    const yearSpan = years.length > 1
        ? (years[0] === years[years.length - 1] ? `${years[0]}` : `${years[0]} – ${years[years.length - 1]}`)
        : (years[0] ? `${years[0]}` : '');

    const personPhoto = (window._personPhotoCache && window._personPhotoCache[person.name]) || '';
    const avatarHtml = person.role === 'País'
        ? window.krkFlagImg(person.key, 'w-[72px] h-12 md:w-[108px] md:h-[72px] rounded-xl object-cover border border-white/20 shadow-2xl shrink-0')
        : person.role === 'Tema' ? '' : personPhoto
        ? `<img src="${personPhoto}" class="w-16 h-16 md:w-24 md:h-24 rounded-full object-cover border-2 border-emerald-400/60 shadow-2xl shrink-0" onerror="this.style.display='none'">`
        : `<div class="w-14 h-14 md:w-20 md:h-20 rounded-2xl bg-emerald-500/20 border border-emerald-400/40 flex items-center justify-center text-emerald-400 text-2xl md:text-3xl shrink-0 shadow-xl">
               <i class="fa-solid ${roleUpper.includes('DIRECTOR') ? 'fa-clapperboard' : 'fa-user-astronaut'}"></i>
           </div>`;

    // Mini-posters flotantes a la derecha en pantallas grandes
    const showcasePosters = sorted.slice(0, 3).map((it, idx) => {
        const s = it.sample || it;
        const pUrl = (normUrl ? normUrl(s.tmdb_poster, 'w500') : '')
            || (s.tmdb_poster
                ? (s.tmdb_poster.startsWith('http') || s.tmdb_poster.startsWith('/caratula/') ? s.tmdb_poster : `/caratula/${encodeURIComponent(s.tmdb_poster)}`)
                : `/caratula/${(s.path || '').replace(/\\/g, '/').split('/').map(p => encodeURIComponent(p)).join('/')}`);
        const rot = idx === 0 ? '-rotate-6 translate-y-2' : (idx === 1 ? 'rotate-0 -translate-y-1 z-10 scale-105' : 'rotate-6 translate-y-2');
        return `<div class="w-20 md:w-28 aspect-[2/3] rounded-xl overflow-hidden border border-white/20 shadow-2xl transform ${rot} transition duration-500 hover:scale-110">
            <img src="${pUrl}" class="w-full h-full object-cover" onerror="this.style.display='none'">
        </div>`;
    }).join('');

    window.playPersonMarathon = function () {
        const queue = [];
        showsToDisplay.forEach(item => {
            if (item.type === 'folder' && item.folder_type !== 'movie') {
                const folderPath = (item.path || '').replace(/\\/g, '/').replace(/\/$/, '');
                const eps = (libData.files || []).filter(f => f.type === 'video' && (f.path || '').replace(/\\/g, '/').startsWith(folderPath + '/'));
                if (eps.length > 0) queue.push(eps[0]);
            } else {
                const f = item.sample || item;
                if (f && f.path) queue.push(f);
            }
        });
        if (queue.length === 0) {
            if (typeof showToast === 'function') showToast('No hay títulos reproducibles', 'warning');
            return;
        }
        playerQueue = queue;
        currentTrackIndex = 0;
        if (typeof showToast === 'function') showToast(`🎬 Maratón de ${person.name}: ${queue.length} títulos`, 'success');
        playVideoMode(playerQueue[0]);
    };

    container.innerHTML += `
        <div class="relative w-full min-h-[220px] md:min-h-[280px] rounded-2xl md:rounded-3xl overflow-hidden shadow-2xl border border-emerald-500/20 bg-[#101014] mb-2">
            ${backdropUrl ? `<img src="${backdropUrl}" class="absolute inset-0 w-full h-full object-cover opacity-35 blur-[2px] scale-105" onerror="this.style.display='none'">` : ''}
            <div class="absolute inset-0 bg-gradient-to-t from-[#0a0a0a] via-[#0a0a0a]/75 to-transparent"></div>
            <div class="absolute inset-0 bg-gradient-to-r from-[#0a0a0a] via-[#0a0a0a]/80 to-transparent"></div>

            <div class="relative z-10 p-6 md:p-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
                <div class="flex flex-col gap-3 max-w-2xl">
                    <div class="flex items-center gap-2">
                        <span class="px-3 py-1 rounded-full bg-emerald-500/20 border border-emerald-400/40 text-emerald-300 text-[10px] md:text-xs font-black tracking-widest uppercase">${roleBadge}</span>
                        ${yearSpan ? `<span class="text-xs text-zinc-400 font-semibold">${yearSpan}</span>` : ''}
                        ${avgRating ? `<span class="text-xs text-amber-400 font-bold flex items-center gap-1"><i class="fa-solid fa-star text-[10px]"></i> ${avgRating} promedio</span>` : ''}
                    </div>

                    <div class="flex items-center gap-4">
                        ${avatarHtml}
                        <div>
                            <h2 class="text-2xl md:text-4xl lg:text-5xl font-black text-white leading-tight drop-shadow-xl">${escapeHtml(person.name)}</h2>
                            <p class="text-xs md:text-sm text-zinc-300 mt-1">
                                <span class="text-emerald-400 font-extrabold">${showsToDisplay.length}</span> ${showsToDisplay.length === 1 ? 'título disponible' : 'títulos disponibles'} en tu biblioteca
                            </p>
                        </div>
                    </div>

                    ${topGenres.length > 0 ? `
                    <div class="flex flex-wrap gap-1.5 mt-1">
                        ${topGenres.map(g => `<span class="px-2.5 py-0.5 rounded-full bg-white/10 border border-white/10 text-white/85 text-[11px] font-semibold">${escapeHtml(g)}</span>`).join('')}
                    </div>` : ''}

                    <div class="flex flex-wrap items-center gap-3 mt-2">
                        <button onclick="playPersonMarathon()" class="bg-emerald-500 hover:bg-emerald-400 text-black font-extrabold text-xs md:text-sm py-2.5 px-6 rounded-full shadow-lg hover:scale-105 transition flex items-center gap-2">
                            <i class="fa-solid fa-play"></i> Maratón (${showsToDisplay.length})
                        </button>
                        <button onclick="clearPersonFilter()" class="bg-white/10 hover:bg-white/20 text-white font-bold text-xs md:text-sm py-2.5 px-5 rounded-full border border-white/15 transition flex items-center gap-2">
                            <i class="fa-solid fa-arrow-left"></i> Volver al catálogo
                        </button>
                    </div>
                </div>

                ${showcasePosters ? `<div class="hidden lg:flex items-center gap-2 pr-4">${showcasePosters}</div>` : ''}
            </div>
        </div>
    `;
};

/**
 * `appendPersonRecommendationsSection(container, showsToDisplay)`
 * Muestra un carrusel de películas/series recomendadas similares al estilo del Director/Actor filtrado.
 */
window.appendPersonRecommendationsSection = function (container, showsToDisplay) {
    const person = window.netflixActivePersonFilter;
    if (!person || !person.name || typeof window.getSimilarLibraryItems !== 'function') return;
    if (!Array.isArray(showsToDisplay) || showsToDisplay.length === 0) return;

    const excludedPaths = new Set();
    const excludedTmdb = new Set();
    showsToDisplay.forEach(item => {
        const src = item.sample || item;
        if (item.path) excludedPaths.add((item.path || '').replace(/\\/g, '/').replace(/\/$/, ''));
        if (src.path) excludedPaths.add((src.path || '').replace(/\\/g, '/').replace(/\/$/, ''));
        if (src.tmdb_id) excludedTmdb.add(Number(src.tmdb_id));
    });

    const recMap = new Map();
    showsToDisplay.slice(0, 6).forEach(item => {
        const src = item.sample || item;
        const sims = window.getSimilarLibraryItems(src, 10) || [];
        sims.forEach(sim => {
            const simPath = (sim._seriesPath || sim.path || '').replace(/\\/g, '/').replace(/\/$/, '');
            const simTmdb = Number(sim.tmdb_id || 0);
            if (excludedPaths.has(simPath) || (simTmdb > 0 && excludedTmdb.has(simTmdb))) return;
            const key = simTmdb > 0 ? `tmdb_${simTmdb}` : simPath;
            if (!recMap.has(key) || (sim._simScore > recMap.get(key)._simScore)) {
                recMap.set(key, sim);
            }
        });
    });

    const recommendations = Array.from(recMap.values())
        .sort((a, b) => (b._simScore || 0) - (a._simScore || 0))
        .slice(0, 16);

    if (recommendations.length === 0) return;

    const rowId = 'person-similars-row';
    const cardsHtml = recommendations.map(sim => {
        const cardItem = sim._isSeries
            ? {
                type: 'folder',
                name: sim._displayTitle || sim.tmdb_title || sim.title,
                title: sim._displayTitle || sim.tmdb_title || sim.title,
                path: sim._seriesPath || sim.path,
                sample: sim,
                date: sim.date,
                rating: sim.rating,
                folder_type: 'series',
                tmdb_id: sim.tmdb_id,
                tmdb_poster: sim.tmdb_poster
            }
            : {
                ...sim,
                name: sim._displayTitle || sim.tmdb_title || sim.clean_title || sim.title
            };
        return `<div class="flex-none w-[145px] md:w-[175px] lg:w-[190px]">${createCard(cardItem)}</div>`;
    }).join('');

    container.innerHTML += `
        <div class="mt-6 pt-6 border-t border-white/10 relative group/prow">
            <div class="px-1 md:px-0 mb-4 flex items-center justify-between">
                <div>
                    <h3 class="text-base md:text-lg font-extrabold text-white flex items-center gap-2">
                        <i class="fa-solid fa-wand-magic-sparkles text-emerald-400"></i>
                        Recomendadas similares al estilo de ${escapeHtml(person.name)}
                    </h3>
                    <p class="text-xs text-zinc-400 mt-0.5">Títulos de tu biblioteca con temática, género o equipo creativo afín</p>
                </div>
            </div>
            <div class="relative">
                <button onclick="scrollRowLeft('${rowId}')"
                    class="hidden md:flex absolute left-0 top-1/2 -translate-y-1/2 z-20 w-10 h-20 items-center justify-center bg-black/70 hover:bg-black/90 text-white rounded-r-xl opacity-0 group-hover/prow:opacity-100 transition-opacity">
                    <i class="fa-solid fa-chevron-left text-xl"></i>
                </button>
                <div id="${rowId}" class="flex gap-3.5 overflow-x-auto no-scrollbar pb-3 px-1 md:px-0 scroll-smooth">
                    ${cardsHtml}
                </div>
                <button onclick="scrollRowRight('${rowId}')"
                    class="hidden md:flex absolute right-0 top-1/2 -translate-y-1/2 z-20 w-10 h-20 items-center justify-center bg-black/70 hover:bg-black/90 text-white rounded-l-xl opacity-0 group-hover/prow:opacity-100 transition-opacity">
                    <i class="fa-solid fa-chevron-right text-xl"></i>
                </button>
            </div>
        </div>
    `;
};

function appendNetflixGrid(container, showsToDisplay) {
    const NETFLIX_GRID_BATCH = 84;
    window._netflixGridShows = Array.isArray(showsToDisplay) ? showsToDisplay : [];
    const currentGridLimit = Math.max(
        NETFLIX_GRID_BATCH,
        Number(window.netflixGridRenderLimit || NETFLIX_GRID_BATCH)
    );
    const visibleShows = window._netflixGridShows.slice(0, currentGridLimit);

    /**
     * `loadMoreNetflixGrid(step = NETFLIX_GRID_BATCH)`
     * Incrementa el límite de elementos visibles en la cuadrícula principal de video sin reconstruir tarjetas previas.
     */
    window.loadMoreNetflixGrid = function (step = NETFLIX_GRID_BATCH) {
        const safeStep = Number(step) > 0 ? Number(step) : NETFLIX_GRID_BATCH;
        const prev = Math.max(NETFLIX_GRID_BATCH, Number(window.netflixGridRenderLimit || NETFLIX_GRID_BATCH));
        const nextLimit = prev + safeStep;
        window.netflixGridRenderLimit = nextLimit;

        const gridEl = document.getElementById('netflix-catalog-grid');
        const shows = window._netflixGridShows;
        if (!gridEl || !Array.isArray(shows)) {
            renderLib();
            return;
        }

        const nextSlice = shows.slice(prev, nextLimit);
        if (nextSlice.length > 0) {
            const nextHtml = nextSlice
                .map(item => `<div class="w-full h-full">${createCard(item)}</div>`)
                .join('');
            gridEl.insertAdjacentHTML('beforeend', nextHtml);
            if (typeof observeLazyImages === 'function') observeLazyImages(gridEl);
        }

        const wrapEl = document.getElementById('netflix-load-more-wrap');
        if (shows.length > nextLimit) {
            const pending = shows.length - nextLimit;
            const btnHtml = `
                <button onclick="loadMoreNetflixGrid(${NETFLIX_GRID_BATCH})"
                    class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition">
                    ➕ Cargar más (${Math.min(NETFLIX_GRID_BATCH, pending)} más)
                </button>
            `;
            if (wrapEl) wrapEl.innerHTML = btnHtml;
        } else if (wrapEl) {
            wrapEl.remove();
        }
    };

    const allCardsHtml = visibleShows
        .map(item => `<div class="w-full h-full">${createCard(item)}</div>`)
        .join('');

    const gridSizeClass = videoZoomLevels[currentVideoZoomIndex] || videoZoomLevels[1];
    container.innerHTML += `
        <div id="netflix-catalog-grid" class="krk-video-grid grid ${gridSizeClass} gap-3 md:gap-4 px-1 md:px-0 pb-4">
            ${allCardsHtml}
        </div>
    `;
    if (window._netflixGridShows.length > currentGridLimit) {
        const pending = window._netflixGridShows.length - currentGridLimit;
        container.innerHTML += `
            <div id="netflix-load-more-wrap" class="w-full flex justify-center mt-2 mb-6">
                <button onclick="loadMoreNetflixGrid(${NETFLIX_GRID_BATCH})"
                    class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition">
                    ➕ Cargar más (${Math.min(NETFLIX_GRID_BATCH, pending)} más)
                </button>
            </div>
        `;
    }
}

/**
 * `setupNetflixMarathon(uniqueShows)`
 * Inicializa la lógica de maratón aleatorio de episodios o películas.
 */
function setupNetflixMarathon(uniqueShows) {
    /**
     * `shuffleVideoMarathon()`
     * Inicia una reproducción continua aleatoria (Modo Maratón) con los videos filtrados.
     */
    window.shuffleVideoMarathon = function () {
        let filteredShows = uniqueShows;
        if (window.netflixGenreFilter) {
            filteredShows = uniqueShows.filter(show => {
                const src = show.sample ? show.sample : show;
                const genres = (src.genre || '').split(',').map(s => s.trim().toLowerCase());
                return genres.includes(window.netflixGenreFilter.toLowerCase());
            });
        }

        let videoFiles = [];
        filteredShows.forEach(show => {
            if (show.type === 'folder') {
                const folderPath = (show.path || '').replace(/\\/g, '/').replace(/\/$/, '');
                const eps = (libData.files || []).filter(f => {
                    if (f.type !== 'video') return false;
                    const p = (f.path || '').replace(/\\/g, '/');
                    return p.startsWith(folderPath + '/') || p.startsWith(folderPath);
                });
                videoFiles.push({ _isSeries: true, episodes: eps, show });
            } else {
                videoFiles.push({ _isSeries: false, file: show });
            }
        });

        if (videoFiles.length === 0) {
            showToast('No hay videos para el Maratón', 'error');
            return;
        }

        for (let i = videoFiles.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [videoFiles[i], videoFiles[j]] = [videoFiles[j], videoFiles[i]];
        }

        const marathonShows = videoFiles.slice(0, 10);
        const queue = [];
        marathonShows.forEach(item => {
            if (item._isSeries) {
                const sorted = [...item.episodes].sort((a, b) => (a.path || '').localeCompare(b.path || ''));
                if (sorted[0]) queue.push(sorted[0]);
            } else {
                const f = item.file.sample ? item.file.sample : item.file;
                if (f && f.path) queue.push(f);
            }
        });

        if (queue.length === 0) {
            showToast('No se encontraron archivos de video', 'error');
            return;
        }

        const catLabel = window.netflixGenreFilter
            ? window.netflixGenreFilter
            : (window.netflixActiveCategory || 'Video');

        playerQueue = queue;
        currentTrackIndex = 0;
        showToast(`🎲 Maratón de ${catLabel}: ${queue.length} títulos`, 'success');
        playVideoMode(playerQueue[0]);
    };
}

/**
 * `buildNetflixPillsHtml(categoryDropdownHtml, genreDropdownHtml, recommendationsBtnHtml, marathonBtnHtml)`
 * Genera la barra de píldoras de filtrado rápido (categorías, géneros y botón de maratón).
 */
function buildNetflixPillsHtml(categoryDropdownHtml, genreDropdownHtml, _recommendationsBtnHtml, _marathonBtnHtml, uniqueShows) {
    const decades = [
        { id: 'Todas', label: 'Todas' },
        { id: '2020s', label: '2020s' },
        { id: '2010s', label: '2010s' },
        { id: '2000s', label: '2000s' },
        { id: '1990s', label: '1990s' },
        { id: 'Clásicos', label: '< 1990' }
    ];
    const durations = [
        { id: 'Todas', label: 'Todas' },
        { id: 'cortas', label: '⚡ < 95m' },
        { id: 'estandar', label: '🍿 95-130m' },
        { id: 'epicas', label: '🎭 > 130m' }
    ];
    const techs = [
        { id: 'Todos', label: 'Todos' },
        { id: 'favs', label: '❤️ Mis Favoritos' },
        { id: '4k', label: '✨ 4K UHD' },
        { id: 'es', label: '🇲🇽 Español' },
        { id: 'sin_ver', label: '🆕 Sin ver' },
        { id: 'top_rated', label: '⭐ Top 7.5+' },
        { id: 'erotic', label: '🔥 Erótico / +18' }
    ];
    const sorts = [
        { id: 'recent', label: '🕒 Recientes', short: 'Recientes' },
        { id: 'rating_desc', label: '⭐ Mejor nota', short: 'Mejor nota' },
        { id: 'year_desc', label: '📅 Más nuevas', short: 'Más nuevas' },
        { id: 'year_asc', label: '📅 Clásicas', short: 'Clásicas' },
        { id: 'title_asc', label: '🔤 A - Z', short: 'A - Z' },
        { id: 'duration_asc', label: '⏱️ Más cortas', short: 'Más cortas' }
    ];

    const hasDecade = Boolean(window.netflixActiveDecade && window.netflixActiveDecade !== 'Todas');
    const hasDur = Boolean(window.netflixActiveDuration && window.netflixActiveDuration !== 'Todas');
    const hasTech = Boolean(window.netflixActiveTech && window.netflixActiveTech !== 'Todos');
    const hasSort = Boolean(window.netflixSortBy && window.netflixSortBy !== 'recent');
    const activeAdvCount = (hasDecade ? 1 : 0) + (hasDur ? 1 : 0) + (hasTech ? 1 : 0) + (hasSort ? 1 : 0);

    // Botón cuadrado con icono de embudo junto al buscador ("Filtros, Orden y Vista")
    const advFiltersDropdownHtml = `
        <div class="relative shrink-0" data-advfilters-root>
            <button onclick="toggleCustomFilterDropdown(event, 'advfilters')" title="Filtros, Orden y Vista" aria-label="Filtros, Orden y Vista"
                class="w-9 h-9 rounded-lg flex items-center justify-center border transition relative shrink-0 tv-focusable
                ${activeAdvCount > 0
                    ? 'bg-amber-500/20 border-amber-400 text-amber-300 shadow-[0_0_10px_rgba(245,158,11,0.25)]'
                    : 'bg-[#18181b] border-emerald-700 hover:border-emerald-500 text-emerald-400 hover:text-white'}">
                <i class="fa-solid fa-filter text-xs"></i>
                ${activeAdvCount > 0 ? `<span class="absolute -top-1.5 -right-1.5 min-w-[16px] h-4 px-1 rounded-md bg-amber-500 text-black text-[9px] font-black flex items-center justify-center shadow">${activeAdvCount}</span>` : ''}
            </button>
            <div data-advfilters-menu onclick="event.stopPropagation()"
                style="background:rgba(14,16,21,0.92); backdrop-filter:blur(22px); -webkit-backdrop-filter:blur(22px);"
                class="hidden absolute right-0 top-full mt-2 w-72 max-w-[calc(100vw-24px)] md:w-80 max-h-[75vh] overflow-y-auto custom-scroll bg-[#0e1015]/90 backdrop-blur-2xl rounded-xl border border-white/15 shadow-[0_14px_38px_rgba(0,0,0,0.82)] p-4 z-50 space-y-3.5">
                <div class="flex items-center justify-between pb-2 border-b border-white/10">
                    <span class="text-xs font-extrabold uppercase tracking-wider text-zinc-300">Filtros, Orden y Vista</span>
                    ${activeAdvCount > 0 ? `<button onclick="resetNetflixAdvancedFilters()" class="text-[11px] font-bold text-emerald-400 hover:text-emerald-300 transition">Limpiar (${activeAdvCount})</button>` : ''}
                </div>

                <div class="flex items-center justify-between gap-2 bg-white/[0.04] rounded-xl px-3 py-2 border border-white/5">
                    <div>
                        <div class="text-xs font-bold text-white flex items-center gap-1.5"><i class="fa-solid fa-grip text-emerald-400"></i>Tamaño de tarjetas</div>
                        <div class="text-[10px] text-zinc-400">Densidad de la cuadrícula</div>
                    </div>
                    <div class="flex items-center gap-0.5 bg-black/50 border border-white/10 rounded-full p-0.5 shrink-0">
                        <button onclick="changeVideoZoom(0)" class="px-2.5 py-1 rounded-full text-[11px] font-bold transition ${currentVideoZoomIndex === 0 ? 'bg-emerald-500 text-black shadow' : 'text-zinc-400 hover:text-white'}" title="Pequeñas">S</button>
                        <button onclick="changeVideoZoom(1)" class="px-2.5 py-1 rounded-full text-[11px] font-bold transition ${currentVideoZoomIndex === 1 ? 'bg-emerald-500 text-black shadow' : 'text-zinc-400 hover:text-white'}" title="Medianas">M</button>
                        <button onclick="changeVideoZoom(2)" class="px-2.5 py-1 rounded-full text-[11px] font-bold transition ${currentVideoZoomIndex === 2 ? 'bg-emerald-500 text-black shadow' : 'text-zinc-400 hover:text-white'}" title="Grandes">L</button>
                    </div>
                </div>

                <div class="flex items-center justify-between bg-white/[0.04] rounded-xl px-3 py-2 border border-white/5">
                    <div class="flex items-center gap-2">
                        <i class="fa-solid fa-layer-group text-amber-400 text-xs"></i>
                        <div>
                            <div class="text-xs font-bold text-white">Agrupar Sagas</div>
                            <div class="text-[10px] text-zinc-400">Unir colecciones en 1 tarjeta</div>
                        </div>
                    </div>
                    <button onclick="toggleGroupCollections()"
                        class="px-3 py-1 rounded-full text-[11px] font-extrabold transition ${window.netflixGroupCollections ? 'bg-amber-500 text-black shadow' : 'bg-white/10 text-zinc-400 hover:text-white'}">
                        ${window.netflixGroupCollections ? 'ACTIVO' : 'OFF'}
                    </button>
                </div>

                <div>
                    <div class="text-[10px] font-bold uppercase tracking-wider text-zinc-400 mb-1.5">Ordenar por</div>
                    <div class="flex flex-wrap gap-1.5">
                        ${sorts.map(s => `<button onclick="changeNetflixSort('${s.id}')" class="px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${(window.netflixSortBy || 'recent') === s.id ? 'bg-emerald-600 text-white' : 'bg-white/5 text-zinc-300 hover:bg-white/10'}">${s.label}</button>`).join('')}
                    </div>
                </div>

                <div>
                    <div class="text-[10px] font-bold uppercase tracking-wider text-zinc-400 mb-1.5">Calidad y Estado</div>
                    <div class="flex flex-wrap gap-1.5">
                        ${techs.map(t => `<button onclick="changeNetflixTech('${t.id}')" class="px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${(window.netflixActiveTech || 'Todos') === t.id ? 'bg-amber-500 text-black' : 'bg-white/5 text-zinc-300 hover:bg-white/10'}">${t.label}</button>`).join('')}
                    </div>
                </div>

                <div>
                    <div class="text-[10px] font-bold uppercase tracking-wider text-zinc-400 mb-1.5">Época / Década</div>
                    <div class="flex flex-wrap gap-1.5">
                        ${decades.map(d => `<button onclick="changeNetflixDecade('${d.id}')" class="px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${(window.netflixActiveDecade || 'Todas') === d.id ? 'bg-purple-600 text-white' : 'bg-white/5 text-zinc-300 hover:bg-white/10'}">${d.label}</button>`).join('')}
                    </div>
                </div>

                <div>
                    <div class="text-[10px] font-bold uppercase tracking-wider text-zinc-400 mb-1.5">Duración</div>
                    <div class="flex flex-wrap gap-1.5">
                        ${durations.map(d => `<button onclick="changeNetflixDuration('${d.id}')" class="px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${(window.netflixActiveDuration || 'Todas') === d.id ? 'bg-blue-600 text-white' : 'bg-white/5 text-zinc-300 hover:bg-white/10'}">${d.label}</button>`).join('')}
                    </div>
                </div>
            </div>
        </div>
    `;

    // Menú unificado de descubrimiento: Sinapsis + Ruleta + Maratón (estética cuadrada unificada)
    const discoverDropdownHtml = `
        <div class="relative shrink-0" data-discover-root>
            <button onclick="toggleCustomFilterDropdown(event, 'discover')"
                class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs md:text-sm font-bold whitespace-nowrap
                bg-violet-600/25 hover:bg-violet-600/40 border border-violet-400/45 hover:border-violet-300 text-violet-200 hover:text-white shadow-[0_0_10px_rgba(0,0,0,0.45)] transition tv-focusable ${videoUIState.recommendationsOpen ? 'ring-2 ring-emerald-400/50' : ''}">
                <i class="fa-solid fa-wand-magic-sparkles text-amber-300 text-xs"></i>
                <span>¿Qué veo?</span>
                <i class="fa-solid fa-chevron-down text-[10px] ml-0.5 transition-transform" data-discover-chevron></i>
            </button>
            <div data-discover-menu onclick="event.stopPropagation()"
                style="background:rgba(14,16,21,0.90); backdrop-filter:blur(22px); -webkit-backdrop-filter:blur(22px);"
                class="hidden absolute top-full left-0 mt-2 w-64 max-w-[calc(100vw-24px)] bg-[#0e1015]/90 backdrop-blur-2xl rounded-xl border border-white/15 shadow-[0_14px_38px_rgba(0,0,0,0.78)] p-2 z-50 space-y-1">
                ${!window.netflixActivePersonFilter ? `
                <button id="recommendations-btn" onclick="window.hideDropdownByType?.('discover'); if (typeof window.openVideoSynapseModal === 'function') { window.openVideoSynapseModal(); } else { toggleRecommendations(); }"
                    class="w-full flex items-start gap-2.5 px-3 py-2.5 rounded-lg text-left hover:bg-violet-600/20 transition tv-focusable">
                    <i class="fa-solid fa-brain text-violet-400 mt-0.5 w-4 text-center shrink-0"></i>
                    <div>
                        <div class="text-xs font-bold text-white flex items-center gap-1.5">Sinapsis Kraken <span class="text-[9px] px-1.5 py-0.2 rounded-md bg-violet-500/25 text-violet-200 border border-violet-400/30">NUEVO</span></div>
                        <div class="text-[10px] text-zinc-400">Mapa cerebral y match interactivo</div>
                    </div>
                </button>` : ''}
                <button id="btn-video-roulette" onclick="window.hideDropdownByType?.('discover'); openVideoRouletteModal();"
                    class="w-full flex items-start gap-2.5 px-3 py-2.5 rounded-lg text-left hover:bg-indigo-600/20 transition tv-focusable">
                    <i class="fa-solid fa-dice text-amber-400 mt-0.5 w-4 text-center shrink-0"></i>
                    <div>
                        <div class="text-xs font-bold text-white">Ruleta</div>
                        <div class="text-[10px] text-zinc-400">Elige un título al azar con estilo</div>
                    </div>
                </button>
                <button onclick="window.hideDropdownByType?.('discover'); shuffleVideoMarathon();"
                    class="w-full flex items-start gap-2.5 px-3 py-2.5 rounded-lg text-left hover:bg-amber-600/20 transition tv-focusable">
                    <i class="fa-solid fa-shuffle text-orange-400 mt-0.5 w-4 text-center shrink-0"></i>
                    <div>
                        <div class="text-xs font-bold text-white">Maratón</div>
                        <div class="text-[10px] text-zinc-400">Reproducción aleatoria continua</div>
                    </div>
                </button>
            </div>
        </div>
    `;

    // Botón cuadrado del mundito (Países estilo MUBI) junto a "¿Qué veo?"
    const countryCounts = new Map();
    const countrySource = Array.isArray(uniqueShows) && uniqueShows.length > 0
        ? uniqueShows
        : ((window.libData && Array.isArray(window.libData.files)) ? window.libData.files.filter(f => f && f.type === 'video') : []);
    countrySource.forEach(sh => {
        const s = (sh && sh.sample) ? sh.sample : sh;
        if (!s || !s.tmdb_country) return;
        String(s.tmdb_country).split(',').map(c => c.trim().toUpperCase()).filter(c => c.length === 2).forEach(code => {
            countryCounts.set(code, (countryCounts.get(code) || 0) + 1);
        });
    });
    const sortedCountries = Array.from(countryCounts.entries())
        .sort((a, b) => b[1] - a[1]);
    const hasCountry = Boolean(window.netflixActiveCountry && window.netflixActiveCountry !== 'Todos');
    const activeCountryMeta = hasCountry ? formatKrakenCountry(window.netflixActiveCountry) : null;

    const countryDropdownHtml = sortedCountries.length > 0 ? `
        <div class="relative shrink-0" data-country-root>
            <button onclick="toggleCustomFilterDropdown(event, 'country')" title="Filtrar por país" aria-label="Filtrar por país"
                class="flex items-center justify-center gap-1 px-2.5 py-2 rounded-lg text-xs md:text-sm font-bold whitespace-nowrap transition tv-focusable
                ${hasCountry
                    ? 'bg-sky-500/30 hover:bg-sky-500/40 border border-sky-400 text-white shadow-[0_0_10px_rgba(14,165,233,0.3)]'
                    : 'bg-sky-600/20 hover:bg-sky-600/35 border border-sky-500/40 hover:border-sky-400 text-sky-300 hover:text-white shadow-[0_0_10px_rgba(0,0,0,0.45)]'}">
                ${hasCountry
                    ? `<span>${activeCountryMeta.flag}</span><span class="hidden sm:inline">${escapeHtml(activeCountryMeta.code)}</span>`
                    : '<i class="fa-solid fa-earth-americas text-xs"></i>'}
                <i class="fa-solid fa-chevron-down text-[9px] transition-transform" data-country-chevron></i>
            </button>
            <div data-country-menu onclick="event.stopPropagation()"
                style="background:rgba(14,16,21,0.92); backdrop-filter:blur(22px); -webkit-backdrop-filter:blur(22px);"
                class="hidden absolute right-0 top-full mt-2 w-60 max-w-[calc(100vw-24px)] bg-[#0e1015]/90 backdrop-blur-2xl rounded-xl border border-white/15 shadow-[0_14px_38px_rgba(0,0,0,0.82)] overflow-hidden z-50 max-h-[60vh] overflow-y-auto custom-scroll">
                <div class="px-3.5 py-2 border-b border-white/10 text-[10px] font-extrabold uppercase tracking-wider text-zinc-400">
                    🌍 Cine del Mundo (Países)
                </div>
                <button onclick="changeNetflixCountry('Todos')"
                    class="w-full flex items-center justify-between px-3.5 py-2 text-xs font-bold transition
                    ${!hasCountry ? 'bg-emerald-500 text-black' : 'text-zinc-300 hover:bg-white/10 hover:text-white'}">
                    <span>🌐 Todos los países</span>
                </button>
                ${sortedCountries.map(([code, cnt]) => {
                    const meta = formatKrakenCountry(code);
                    const active = hasCountry && window.netflixActiveCountry === code;
                    return `<button onclick="changeNetflixCountry('${escapeStr(code)}')"
                        class="w-full flex items-center justify-between px-3.5 py-2 text-xs font-bold transition
                        ${active ? 'bg-sky-500 text-black' : 'text-zinc-200 hover:bg-white/10 hover:text-white'}">
                        <span class="truncate">${meta.flag} ${escapeHtml(meta.name)}</span>
                        <span class="text-[10px] px-1.5 py-0.5 rounded-md ${active ? 'bg-black/20 text-black' : 'bg-white/10 text-zinc-400'}">${cnt}</span>
                    </button>`;
                }).join('')}
            </div>
        </div>
    ` : '';

    // Chips rápidos de filtros activos (estética cuadrada unificada)
    const activeFilterChips = [];
    if (window.quickKidMode && !(window.libData && window.libData.account_kid_locked)) {
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-400/20 border border-amber-400/50 text-amber-200 text-[11px] font-black">👶 Modo Niños<button type="button" onclick="toggleQuickKidMode()" class="hover:text-white ml-0.5" title="Salir de Modo Niños">✕</button></span>`);
    }
    if (hasCountry && activeCountryMeta) {
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-sky-500/20 border border-sky-400/40 text-sky-200 text-[11px] font-bold">${activeCountryMeta.flag} ${escapeHtml(activeCountryMeta.name)}<button onclick="changeNetflixCountry('Todos')" class="hover:text-white">✕</button></span>`);
    }
    if (hasSort) {
        const lbl = sorts.find(s => s.id === window.netflixSortBy)?.short || window.netflixSortBy;
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-[11px] font-bold">⇅ ${escapeHtml(lbl)}<button onclick="changeNetflixSort('recent')" class="hover:text-white">✕</button></span>`);
    }
    if (hasTech) {
        const lbl = techs.find(t => t.id === window.netflixActiveTech)?.label || window.netflixActiveTech;
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-300 text-[11px] font-bold">${lbl}<button onclick="changeNetflixTech('Todos')" class="hover:text-white">✕</button></span>`);
    }
    if (hasDecade) {
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-purple-500/20 border border-purple-500/40 text-purple-300 text-[11px] font-bold">📅 ${escapeHtml(window.netflixActiveDecade)}<button onclick="changeNetflixDecade('Todas')" class="hover:text-white">✕</button></span>`);
    }
    if (hasDur) {
        const lbl = durations.find(d => d.id === window.netflixActiveDuration)?.label || window.netflixActiveDuration;
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-blue-500/20 border border-blue-500/40 text-blue-300 text-[11px] font-bold">${lbl}<button onclick="changeNetflixDuration('Todas')" class="hover:text-white">✕</button></span>`);
    }
    if (window.netflixActiveSubtheme && window.netflixActiveSubtheme !== 'Todos') {
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-[11px] font-bold">🎬 ${escapeHtml(window.netflixActiveSubtheme)}<button onclick="changeNetflixSubtheme('Todos')" class="hover:text-white">✕</button></span>`);
    }
    const activeMixLabel = window.netflixActiveCineMix && (window.netflixActiveCineMix.label || window.netflixActiveCineMix.title);
    if (activeMixLabel) {
        const rawIcon = String(window.netflixActiveCineMix.icon || 'fa-wand-magic-sparkles');
        const iconHtml = rawIcon.startsWith('fa-') ? `<i class="fa-solid ${escapeHtml(rawIcon)}"></i>` : escapeHtml(rawIcon);
        activeFilterChips.push(`<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-violet-500/20 border border-violet-500/40 text-violet-200 text-[11px] font-bold">${iconHtml} ${escapeHtml(activeMixLabel)}<button onclick="clearActiveCineMix()" class="hover:text-white">✕</button></span>`);
    }
    const activeChipsRowHtml = activeFilterChips.length > 0
        ? `<div class="flex flex-wrap items-center gap-1.5">${activeFilterChips.join('')}</div>`
        : '';

    const iptvSoonPillHtml = `
        <button type="button" onclick="openIptvComingSoonModal()" title="TV en Vivo (IPTV) · Próximamente Fase 3"
            class="shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-bold whitespace-nowrap bg-sky-500/10 hover:bg-sky-500/20 border border-sky-500/30 text-sky-300 transition tv-focusable">
            <i class="fa-solid fa-tv text-[11px]"></i>
            <span>TV en Vivo</span>
            <span class="text-[9px] font-black uppercase tracking-wider px-1.5 py-0.2 rounded bg-sky-500/20 text-sky-200">Próx.</span>
        </button>
    `;

    return {
        funnel: advFiltersDropdownHtml,
        desktop: `
            <div class="w-full flex flex-col gap-2 relative z-50">
                <div class="w-full flex flex-wrap items-center gap-2">
                    ${categoryDropdownHtml}
                    ${genreDropdownHtml}
                    ${discoverDropdownHtml}
                    ${countryDropdownHtml}
                    ${iptvSoonPillHtml}
                    ${activeChipsRowHtml}
                    <div class="flex items-center gap-2 ml-auto">
                        <div id="video-selection-anchor" class="flex items-center gap-2"></div>
                    </div>
                </div>
            </div>
        `,
        mobile: `
            <div class="w-full flex flex-col gap-2 relative z-50">
                <div class="w-full flex flex-nowrap items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5">
                    ${categoryDropdownHtml}
                    ${genreDropdownHtml}
                    ${discoverDropdownHtml}
                    ${countryDropdownHtml}
                    ${iptvSoonPillHtml}
                </div>
                ${activeChipsRowHtml}
            </div>
        `
    };
}

/**
 * `getVideoRenderState(searchValue)`
 * Obtiene una instantánea inmutable del estado actual de filtros y búsqueda de video.
 */
function getVideoRenderState(searchValue) {
    const normalizedSearch = (searchValue || '').trim();
    const path = currentPath || '';
    const pathDepth = path.split('/').filter(Boolean).length;
    return {
        isRoot: path === "" || path === "Video",
        isSearching: normalizedSearch.length > 0,
        shouldForceVideoList: pathDepth >= 3,
        isEpisodeQuery: /\b(s\d{1,2}e\d{1,3}|e\d{1,3}|cap(?:itulo)?\s*\d{1,3}|episodio\s*\d{1,3})\b/i.test(normalizedSearch)
    };
}

/**
 * `buildVideoRootSearchEntities(filtered, searchValue, activeCategory)`
 * Agrupa resultados de búsqueda en raíz de video priorizando carpetas de series y películas sobre episodios sueltos.
 */
function buildVideoRootSearchEntities(filtered, searchValue, activeCategory) {
    if (!window.videoSearchEntityCache) window.videoSearchEntityCache = new Map();
    const categoryScope = (activeCategory === 'Todo') ? '' : activeCategory;
    const cacheKey = `${normalizeText(searchValue)}|${categoryScope}|root-entity`;
    let entities = window.videoSearchEntityCache.get(cacheKey);

    if (entities) return entities;

    const map = new Map();
    filtered.forEach(f => {
        if (f.type !== 'video' || !f.path) return;
        const normalizedPath = f.path.replace(/\\/g, '/');
        const parts = normalizedPath.split('/').filter(Boolean);
        let category = parts[1] || '';
        if (f.is_adult) category = '🔞 Adult';
        if (activeCategory === '🔞 Adult') {
            if (!f.is_adult) return;
        } else {
            if (f.is_adult) return;
            if (categoryScope && category && category !== categoryScope) return;
        }

        // Video/<Categoria>/<Serie>/... o Video/<Serie>/<Ep> => entidad serie (solo si no es película)
        if ((parts.length >= 4 && f.folder_type !== 'movie') || (parts.length === 3 && f.folder_type === 'series')) {
            const showDepth = parts.length === 3 ? 2 : 3;
            const showKey = parts.slice(0, showDepth).join('/');
            const showTitle = parts[showDepth - 1] || f.title || 'Serie';
            const existing = map.get(showKey);
            if (!existing) {
                map.set(showKey, {
                    type: 'folder',
                    name: window.getPreferredVideoTitle(f, showTitle.replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim()),
                    title: window.getPreferredVideoTitle(f, showTitle.replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim()),
                    path: showKey + '/',
                    sample: f,
                    folder_type: f.folder_type || 'series',
                    tmdb_id: f.tmdb_id,
                    tmdb_poster: f.tmdb_poster,
                    tmdb_backdrop: f.tmdb_backdrop || '',
                    tmdb_rating: f.tmdb_rating,
                    id: f.id,
                    date: f.date,
                    rating: f.rating,
                    _entityScore: (f._searchScore || 0)
                });
            } else {
                existing._entityScore = Math.max(existing._entityScore || 0, (f._searchScore || 0));
                if ((f.id || 0) > (existing.id || 0)) existing.id = f.id;
                if ((f.date || 0) > (existing.date || 0)) existing.date = f.date;
                if ((f.rating || 0) > (existing.rating || 0)) existing.rating = f.rating;
                if (!existing.tmdb_poster && f.tmdb_poster) {
                    existing.tmdb_poster = f.tmdb_poster;
                    existing.sample = f;
                }
                if (!existing.tmdb_id && f.tmdb_id) existing.tmdb_id = f.tmdb_id;
                if (!existing.tmdb_rating && f.tmdb_rating) existing.tmdb_rating = f.tmdb_rating;
                if ((!existing.name || existing.name === showTitle) && f.tmdb_title) {
                    const preferred = window.getPreferredVideoTitle(f, existing.name);
                    existing.name = preferred;
                    existing.title = preferred;
                }
            }
            return;
        }

        // Búsqueda omnicanal por Director, Reparto, Estudio, Saga o Keywords
        const searchRaw = String(searchValue || '').trim();
        if (searchRaw) {
            const extraRaw =
                (f.tmdb_title || '') + ' ' +
                (f.tmdb_title_original || '') + ' ' +
                (f.tmdb_title_en || '') + ' ' +
                (f.tmdb_alt_titles || '') + ' ' +
                (f.tmdb_director || '') + ' ' +
                (f.tmdb_cast || '') + ' ' +
                (f.tmdb_studio || '') + ' ' +
                (f.tmdb_collection_name || '') + ' ' +
                (f.tmdb_keywords || '') + ' ' +
                (f.video_resolution || '');
            const matchesOmnichannel = (typeof window.matchesSmartText === 'function')
                ? window.matchesSmartText(extraRaw, searchRaw)
                : normalizeText(extraRaw).includes(normalizeText(searchRaw));
            if (matchesOmnichannel) {
                f._searchScore = Math.max(f._searchScore || 0, 80);
            }
        }

        // Archivos directos (películas/documentales sueltos o en su propia carpeta)
        const movieKey = normalizedPath;
        if (!map.has(movieKey)) {
            let fallbackMovie = f.title || parts[parts.length - 1];
            if (f.folder_type === 'movie' && parts.length >= 4) {
                const folderIndex = Math.max(0, parts.length - 2);
                fallbackMovie = parts[folderIndex].replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim() || f.title;
            }
            const safeTitle = window.getPreferredVideoTitle(f, fallbackMovie);
            map.set(movieKey, { ...f, clean_title: safeTitle, name: safeTitle, _entityScore: (f._searchScore || 0) });
        }
    });

    // Si alguna serie quedó sin póster en los resultados filtrados, buscar póster en cualquier episodio de la misma carpeta
    const allLib = (libData && Array.isArray(libData.files)) ? libData.files : [];
    map.forEach((entity) => {
        if (entity.type === 'folder' && !entity.tmdb_poster && entity.path) {
            const prefix = entity.path.replace(/\\/g, '/').toLowerCase();
            const matchWithPoster = allLib.find(x =>
                x.type === 'video' &&
                x.tmdb_poster &&
                (x.path || '').replace(/\\/g, '/').toLowerCase().startsWith(prefix)
            );
            if (matchWithPoster) {
                entity.tmdb_poster = matchWithPoster.tmdb_poster;
                entity.tmdb_id = entity.tmdb_id || matchWithPoster.tmdb_id;
                entity.tmdb_rating = entity.tmdb_rating || matchWithPoster.tmdb_rating;
                entity.sample = matchWithPoster;
            } else {
                const rawShowFolder = entity.path.replace(/\\/g, '/').split('/').filter(Boolean)[2] || entity.name || '';
                if (rawShowFolder) entity.tmdb_poster = rawShowFolder + '.jpg';
            }
        }
    });

    entities = Array.from(map.values()).sort((a, b) => {
        const scoreDiff = (b._entityScore || 0) - (a._entityScore || 0);
        if (scoreDiff !== 0) return scoreDiff;
        return ((a.name || a.title || '')).localeCompare((b.name || b.title || ''), undefined, { sensitivity: 'base' });
    }).slice(0, 80);

    window.videoSearchEntityCache.set(cacheKey, entities);
    return entities;
}

/**
 * `renderVideoRootSearchResults(container, filtered, searchValue)`
 * Pinta en el DOM los resultados agrupados de búsqueda en el catálogo de video.
 */
function renderVideoRootSearchResults(container, filtered, searchValue) {
    const gridSizeClass = videoZoomLevels[currentVideoZoomIndex] || videoZoomLevels[1];
    container.className = `krk-video-grid grid ${gridSizeClass} gap-3 md:gap-4`;
    const activeCategory = window.netflixActiveCategory || '';
    const entities = buildVideoRootSearchEntities(filtered, searchValue, activeCategory);

    if (!entities || entities.length === 0) {
        container.innerHTML = '<div class="col-span-full text-zinc-500 text-center py-10 w-full"><i class="fa-solid fa-magnifying-glass text-3xl mb-3 block"></i>Sin resultados para tu búsqueda</div>';
        observeLazyImages();
        return true;
    }

    container.innerHTML = entities.map(item => createCard(item)).join('');
    observeLazyImages();
    return true;
}

/**
 * `buildNetflixRootCatalog(filtered)`
 * Clasifica los archivos de video en grupos de series y películas para poblar el catálogo raíz.
 */
function buildNetflixRootCatalog(filtered) {
    const allLibFiles = (libData && Array.isArray(libData.files)) ? libData.files : filtered;
    allLibFiles.forEach(f => {
        if (f.path && !f._normalizedPath) {
            f._normalizedPath = f.path.replace(/\\/g, '/');
        }
    });
    filtered.forEach(f => {
        if (f.path && !f._normalizedPath) {
            f._normalizedPath = f.path.replace(/\\/g, '/');
        }
    });

    const availableCategories = new Set();
    let hasAdultContent = false;
    allLibFiles.forEach(f => {
        if (f.type !== 'video' || !f._normalizedPath) return;
        if (f.is_adult) {
            hasAdultContent = true;
            return; // Omitir las categorías base para adultos
        }
        const parts = f._normalizedPath.split('/');
        if (parts.length > 2) availableCategories.add(parts[1]);
        else if (parts.length > 1) availableCategories.add(parts[1]);
    });

    if (typeof window.updateVideoWatchlistBadge === 'function') window.updateVideoWatchlistBadge();

    const allCategoryLabel = 'Todo';
    const categoriesArray = [allCategoryLabel, '🔖 Por ver', '❤️ Favoritos', '📚 Colecciones', ...Array.from(availableCategories).sort()];
    if (hasAdultContent) categoriesArray.push('🔞 Adult');
    if (!window.netflixActiveCategory || !categoriesArray.includes(window.netflixActiveCategory)) {
        if (categoriesArray.includes('Peliculas')) window.netflixActiveCategory = 'Peliculas';
        else if (categoriesArray.includes('Animé')) window.netflixActiveCategory = 'Animé';
        else if (categoriesArray.includes('Anime')) window.netflixActiveCategory = 'Anime';
        else if (categoriesArray.includes('Series')) window.netflixActiveCategory = 'Series';
        else window.netflixActiveCategory = categoriesArray[0] || allCategoryLabel;
    }

    const uniqueShowsMap = new Map();
    filtered.forEach(f => {
        if (f.type !== 'video' || !f._normalizedPath) return;
        const parts = f._normalizedPath.split('/');
        let currentCat = parts.length > 2 ? parts[1] : (parts.length > 1 ? parts[1] : 'Otros');
        if (f.is_adult) currentCat = '🔞 Adult';
        
        if (window.netflixActiveCategory === '🔞 Adult') {
            if (!f.is_adult) return;
        } else if (window.netflixActiveCategory === '🔖 Por ver') {
            if (f.is_adult || !f.in_watchlist) return;
        } else if (window.netflixActiveCategory === '❤️ Favoritos') {
            if (f.is_adult || Number(f.rating || 0) !== 1) return;
        } else if (window.netflixActiveCategory === '📚 Colecciones') {
            if (f.is_adult || (f.folder_type !== 'movie' && parts.length > 3)) return;
        } else {
            if (f.is_adult) return;
            if (window.netflixActiveCategory !== allCategoryLabel && currentCat !== window.netflixActiveCategory) return;
        }

        let showKey, showTitle, showPathToOpen;
        let isSeries = false;

        if ((parts.length > 3 && f.folder_type !== 'movie') || (parts.length === 3 && f.folder_type === 'series')) {
            const showDepth = parts.length === 3 ? 2 : 3;
            showKey = parts.slice(0, showDepth).join('/');
            showTitle = parts[showDepth - 1];
            showPathToOpen = showKey + '/';
            isSeries = true;
        } else {
            showKey = f._normalizedPath;
            let fallbackMovie = f.title || parts[parts.length - 1];
            if (f.folder_type === 'movie' && parts.length > 3) {
                const folderIndex = Math.max(0, parts.length - 2);
                fallbackMovie = parts[folderIndex].replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim() || f.title;
            }
            showTitle = window.getPreferredVideoTitle(f, fallbackMovie);
            f.clean_title = showTitle;
            f.name = showTitle;
            showPathToOpen = f._normalizedPath;
        }

        if (!uniqueShowsMap.has(showKey)) {
            if (isSeries) {
                const cleanName = window.getPreferredVideoTitle(f, showTitle.replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim());
                const folderPoster = f.tmdb_poster ? f.tmdb_poster : (showTitle + '.jpg');
                uniqueShowsMap.set(showKey, {
                    type: 'folder',
                    name: cleanName,
                    title: cleanName,
                    path: showPathToOpen,
                    sample: f,
                    id: f.id,
                    date: f.date,
                    rating: f.rating,
                    in_watchlist: Boolean(f.in_watchlist),
                    folder_type: f.folder_type || 'series',
                    tmdb_id: f.tmdb_id,
                    tmdb_poster: folderPoster,
                    tmdb_backdrop: f.tmdb_backdrop || '',
                    tmdb_rating: f.tmdb_rating || '',
                    tmdb_vote_average: f.tmdb_vote_average || 0
                });
            } else {
                uniqueShowsMap.set(showKey, f);
            }
        } else {
            const existingShow = uniqueShowsMap.get(showKey);
            if (existingShow) {
                if ((f.id || 0) > (existingShow.id || 0)) existingShow.id = f.id;
                if ((f.date || 0) > (existingShow.date || 0)) existingShow.date = f.date;
                if (Number(f.rating || 0) === 1) existingShow.rating = 1;
                if (f.in_watchlist) existingShow.in_watchlist = true;
                if (!existingShow.tmdb_rating && f.tmdb_rating) existingShow.tmdb_rating = f.tmdb_rating;
                if (!existingShow.tmdb_vote_average && f.tmdb_vote_average) existingShow.tmdb_vote_average = f.tmdb_vote_average;
                if (!existingShow.tmdb_id && f.tmdb_id) existingShow.tmdb_id = f.tmdb_id;
                if (!existingShow.tmdb_backdrop && f.tmdb_backdrop) existingShow.tmdb_backdrop = f.tmdb_backdrop;
                if (f.tmdb_poster && (!existingShow.tmdb_poster || existingShow.tmdb_poster === `${showTitle}.jpg`)) {
                    existingShow.tmdb_poster = f.tmdb_poster;
                    if (!existingShow.sample || !existingShow.sample.tmdb_poster) existingShow.sample = f;
                }
                if (f.tmdb_title && (!existingShow.sample || !existingShow.sample.tmdb_title)) {
                    existingShow.sample = f;
                    const preferred = window.getPreferredVideoTitle(f, showTitle.replace(/\s*[\(\[\{]?tmdb[-_]?\d+[\)\]]?/gi, '').trim());
                    existingShow.name = preferred;
                    existingShow.title = preferred;
                }
            }
        }
    });

    let uniqueShows = Array.from(uniqueShowsMap.values());
    if ((window.netflixGroupCollections || window.netflixActiveCategory === '📚 Colecciones') && !window.netflixActivePersonFilter) {
        uniqueShows = groupMoviesIntoCollections(uniqueShows);
        if (window.netflixActiveCategory === '📚 Colecciones') {
            uniqueShows = uniqueShows.filter(s => s.isCollection);
        }
    }
    const allGenres = new Set();
    uniqueShows.forEach(show => {
        const src = show.sample ? show.sample : show;
        const g = (src.genre || '').split(',').map(s => s.trim()).filter(Boolean);
        g.forEach(genre => allGenres.add(genre));
    });
    const genresArray = Array.from(allGenres).sort();

    return { categoriesArray, uniqueShows, genresArray };
}

/**
 * `renderVideoPathHeader(container, shouldForceVideoList)`
 * Renderiza la barra de navegación (breadcrumbs) al explorar dentro de carpetas de series o temporadas.
 */
function renderVideoPathHeader(container, shouldForceVideoList) {
    if (currentPath !== "") {
        const parts = currentPath.split('/').filter(p => p);
        const isShowDetailPath = parts.length >= 3;
        const simpleTitle = folderDisplayName(parts[parts.length - 1]) || "Mis Series y Videos";

        const titleDesktop = document.getElementById('lib-title-desktop');
        const titleMobile = document.getElementById('lib-title-mobile');
        if (titleDesktop) titleDesktop.innerText = simpleTitle;
        if (titleMobile) titleMobile.innerText = simpleTitle;

        if (shouldForceVideoList || isShowDetailPath) {
            container.innerHTML += `
        <div onclick="navigateUp()" class="w-max bg-white/5 px-4 py-2 rounded-full hover:bg-white/10 transition cursor-pointer group flex items-center border border-white/10 hover:border-emerald-500/50 mb-2 tv-focusable">
            <i class="fa-solid fa-arrow-left text-xs text-emerald-400 mr-2"></i>
            <span class="text-xs font-bold text-emerald-400 group-hover:text-white">Volver</span>
        </div>`;
        } else {
            container.innerHTML += `
        <div onclick="navigateUp()" class="bg-[#121212] p-3 rounded-xl hover:bg-[#1e1e1e] transition cursor-pointer group flex flex-col items-center justify-center border-2 border-dashed border-white/10 hover:border-emerald-500/50 aspect-square">
            <i class="fa-solid fa-reply text-3xl text-emerald-500 group-hover:text-emerald-400 mb-2 transition"></i>
            <span class="text-xs font-bold text-emerald-400 group-hover:text-white">Subir</span>
        </div>`;
        }
    } else {
        const titleDesktop = document.getElementById('lib-title-desktop');
        const titleMobile = document.getElementById('lib-title-mobile');
        if (titleDesktop) titleDesktop.innerText = "Mis Series y Videos";
        if (titleMobile) titleMobile.innerText = "Mis Series y Videos";
    }
}

/** Nombre de carpeta para mostrar: "Gumball", no "Gumball (tmdb-37606)". */
function folderDisplayName(name) {
    const raw = String(name || '');
    return raw.replace(/\s*[\(\[\{]?tmdb[-_=]?\d+[\)\]\}]?/gi, '').trim() || raw;
}

/**
 * `renderVideoDetailHeroAndSeasonControls(container, filtered)`
 * Muestra la cabecera detallada de una serie/película y el selector de temporadas.
 */
function renderVideoDetailHeroAndSeasonControls(container, filtered) {
    const navParts = (currentPath || '').replace(/\\/g, '/').split('/').filter(Boolean);
    const isShowDetail = navParts.length >= 3;
    if (!isShowDetail) return;

    const baseShowPath = navParts.slice(0, 3).join('/') + '/';
    const showFiles = filtered.filter(f => (f.path || '').replace(/\\/g, '/').startsWith(baseShowPath));
    if (showFiles.length === 0) return;

    const sortedShowFiles = [...showFiles].sort((a, b) =>
        (a.path || a.title || '').localeCompare(b.path || b.title || '', undefined, { numeric: true, sensitivity: 'base' })
    );
    const firstEpisodePath = sortedShowFiles[0]?.path || '';
    const showTitle = folderDisplayName(navParts[2]);
    const categoryName = navParts[1] || window.netflixActiveCategory || 'Video';
    const heroSource = showFiles.find(f => f.rating === 1) || showFiles.find(f => f.tmdb_poster || f.tmdb_backdrop) || sortedShowFiles[0];
    const normUrl = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    const heroHorizontal = normUrl
        ? normUrl(heroSource.tmdb_backdrop, 'w1280')
        : (heroSource.tmdb_backdrop ? (heroSource.tmdb_backdrop.startsWith('http') ? heroSource.tmdb_backdrop : (heroSource.tmdb_backdrop.startsWith('/') ? `https://image.tmdb.org/t/p/w1280${heroSource.tmdb_backdrop}` : `/caratula/${encodeURIComponent(heroSource.tmdb_backdrop)}`)) : '');
    const heroPoster = normUrl
        ? normUrl(heroSource.tmdb_poster, 'w500')
        : (heroSource.tmdb_poster ? `/caratula/${encodeURIComponent(heroSource.tmdb_poster)}` : '');
    const heroCover = heroHorizontal || heroPoster || `/caratula/${heroSource.path.replace(/\\/g, '/').split('/').map(p => encodeURIComponent(p)).join('/')}`;
    const isMovieDetail = heroSource.folder_type === 'movie';
    const detailHeroItem = {
        type: isMovieDetail ? 'video' : 'folder',
        name: heroSource.tmdb_title || showTitle,
        title: heroSource.tmdb_title || showTitle,
        path: isMovieDetail ? heroSource.path : baseShowPath,
        sample: heroSource,
        folder_type: heroSource.folder_type,
        tmdb_id: heroSource.tmdb_id,
        tmdb_poster: heroSource.tmdb_poster,
        tmdb_backdrop: heroSource.tmdb_backdrop
    };

    const seasonSet = new Set();
    showFiles.forEach(f => {
        const rel = (f.path || '').replace(/\\/g, '/').substring(baseShowPath.length);
        const season = rel.split('/')[0];
        if (season && rel.includes('/')) seasonSet.add(season);
    });
    const allSeasons = Array.from(seasonSet).sort((a, b) =>
        a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' })
    );
    const activeSeason = navParts[3] || currentFolderView || '__ALL__';

    /**
     * `goToSeasonSelect(seasonName)`
     * Filtra y muestra los episodios correspondientes a la temporada seleccionada.
     */
    window.goToSeasonSelect = function (seasonName) {
        if (!seasonName || seasonName === '__ALL__') {
            currentFolderView = null;
            currentPath = baseShowPath;
            renderLib();
            return;
        }
        currentFolderView = seasonName;
        currentPath = `${baseShowPath}${seasonName}/`;
        renderLib();
    };

    const seasonSelect = allSeasons.length > 0 ? `
        <div class="flex items-center gap-2 bg-black/35 border border-white/15 rounded-full px-3 py-2 backdrop-blur">
            <i class="fa-solid fa-layer-group text-emerald-400 text-xs"></i>
            <select onchange="goToSeasonSelect(this.value)" class="bg-transparent text-white text-xs md:text-sm font-bold outline-none">
                <option value="__ALL__" ${activeSeason === '__ALL__' ? 'selected' : ''} class="bg-[#111] text-white">Todas las temporadas (${allSeasons.length})</option>
                ${allSeasons.map(s => `<option value="${escapeHtml(s)}" ${s === activeSeason ? 'selected' : ''} class="bg-[#111] text-white">${escapeHtml(s)}</option>`).join('')}
            </select>
        </div>
    ` : '';

    if (typeof renderSeriesHero === 'function') {
        const detailHeroPlaceholderId = 'detail-hero-' + Date.now();
        container.innerHTML += `<div id="${detailHeroPlaceholderId}" class="col-span-full relative w-full h-[14vh] min-h-[100px] md:h-[18vh] md:min-h-[140px] rounded-2xl overflow-hidden border border-white/10 mb-3">
            <img src="${heroCover}" class="absolute inset-0 w-full h-full object-cover object-[center_18%] opacity-65" onerror="this.style.display='none'">
            <div class="absolute inset-0 bg-gradient-to-r from-[#0a0a0a]/95 via-[#0a0a0a]/65 to-transparent"></div>
            <div class="absolute inset-0 bg-gradient-to-t from-[#0a0a0a]/95 to-transparent"></div>
            <div class="relative z-10 h-full p-4 md:p-6 flex flex-col justify-end">
                <div class="flex items-center gap-2 mb-2">
                    <div class="w-1 h-3 bg-emerald-500 rounded"></div>
                    <span class="text-[10px] md:text-xs font-black tracking-[0.2em] text-white/90 uppercase">${escapeHtml(categoryName)} · ${isMovieDetail ? 'PELÍCULA' : 'SERIE'}</span>
                </div>
                <h2 class="text-2xl md:text-4xl font-black text-white leading-tight line-clamp-2 mb-3">${escapeHtml(heroSource.tmdb_title || showTitle)}</h2>
            </div>
        </div>`;

        renderSeriesHero(detailHeroItem, categoryName, {
            showCastInHero: false,
            fullInfo: true,
            showInfoButton: false,
            inSeriesDetail: !isMovieDetail,
            firstEpisodePath: firstEpisodePath
        }).then(richHtml => {
            const ph = document.getElementById(detailHeroPlaceholderId);
            if (!ph || !richHtml) return;
            const wrap = document.createElement('div');
            wrap.innerHTML = richHtml;
            const richEl = wrap.firstElementChild;
            if (!richEl) return;
            richEl.classList.add('col-span-full');
            ph.replaceWith(richEl);
            if (window.KRAKEN_TV_MODE) {
                const firstBtn = richEl.querySelector('button');
                if (firstBtn) {
                    firstBtn.setAttribute('tabindex', '0');
                    setTimeout(() => { try { firstBtn.focus(); } catch (_) {} }, 50);
                }
            }
        }).catch(e => console.warn('[DETAIL HERO] render failed:', e));
    }

    const primaryDetailBtn = (isMovieDetail && allSeasons.length === 0)
        ? `<button onclick="playNow(this.dataset.path)" data-path="${escapeHtml(heroSource.path)}" class="bg-emerald-500 hover:bg-emerald-400 text-black font-extrabold text-xs md:text-sm py-2.5 px-6 rounded-full transition flex items-center gap-2 shadow-lg">
            <i class="fa-solid fa-play"></i> Reproducir Película
        </button>`
        : '';
    const detailShareBtn = isMovieDetail
        ? `<button type="button" onclick="if(typeof openShareModal==='function') openShareModal(this.dataset.sharePath)"
            data-share-path="${escapeHtml(heroSource.path)}"
            class="px-4 py-2 rounded-full text-xs md:text-sm font-bold border transition flex items-center gap-2 bg-white/10 hover:bg-emerald-500/20 border-white/15 hover:border-emerald-400/50 text-white hover:text-emerald-200">
            <i class="fa-solid fa-share-nodes"></i>
            <span>Compartir</span>
        </button>`
        : '';

    container.innerHTML += `
        <div class="w-full flex items-center justify-between gap-2 px-2 md:px-0 mt-1 mb-4 overflow-x-auto no-scrollbar">
            <div class="flex items-center gap-3 flex-wrap">
                ${primaryDetailBtn}
                
                ${detailShareBtn}
                ${seasonSelect}
            </div>
            <div class="flex gap-2 shrink-0">
                <button onclick="toggleSelectionMode()" class="px-3 py-1.5 rounded-full text-xs font-bold bg-white/10 text-white/70 hover:bg-white/20 border border-white/10 transition" title="Seleccionar varios">
                    <i class="fa-regular fa-square-check"></i>
                </button>
                <button onclick="selectAllVisible()" class="px-3 py-1.5 rounded-full text-xs font-bold bg-white/10 text-white/70 hover:bg-white/20 border border-white/10 transition" title="Seleccionar todos">
                    <i class="fa-solid fa-check-double"></i>
                </button>
            </div>
        </div>
    `;
}

/**
 * `buildVideoDirectoryGroups(filtered, isSearching)`
 * Agrupa subcarpetas y archivos de video dentro del directorio actual de navegación.
 */
function buildVideoDirectoryGroups(filtered, isSearching) {
    const basePath = (currentPath || '').replace(/\\/g, '/');
    const normalizedBasePath = basePath.endsWith('/') ? basePath : (basePath ? basePath + '/' : '');
    const relevantFiles = filtered.filter(f => {
        const p = (f.path || '').replace(/\\/g, '/');
        return p.startsWith(normalizedBasePath);
    });
    const groups = {};
    const directFiles = [];

    if (isSearching) {
        directFiles.push(...relevantFiles);
    } else {
        relevantFiles.forEach(f => {
            const p = (f.path || '').replace(/\\/g, '/');
            const rel = p.substring(normalizedBasePath.length);
            const parts = rel.split('/').filter(Boolean);
            if (parts.length === 1) {
                directFiles.push(f);
            } else if (parts.length > 1) {
                const subFolder = parts[0];
                if (!groups[subFolder]) groups[subFolder] = { isSeason: true, files: [] };
                if (parts.length > 2) groups[subFolder].isSeason = false;
                groups[subFolder].files.push(f);
            }
        });
    }
    return { groups, directFiles };
}

/**
 * `renderVideoFolderGroups(container, groups, shouldForceVideoList)`
 * Renderiza las tarjetas de carpetas (temporadas/colecciones) dentro de una vista de directorio de video.
 */
function renderVideoFolderGroups(container, groups, shouldForceVideoList) {
    Object.keys(groups).sort().forEach(name => {
        if (!groups[name].isSeason) {
            const sample = groups[name].files[0];
            const count = groups[name].files.length;
            if (shouldForceVideoList) {
                container.innerHTML += `
            <div data-folder="${name}" onclick="navigateTo(this.dataset.folder)" class="list-row group bg-[#121212] border-l-4 border-transparent hover:border-emerald-500 hover:bg-[#1e1e1e] cursor-pointer flex items-center p-2 gap-4">
                <i class="fa-solid fa-folder text-2xl text-emerald-500 group-hover:text-emerald-400 ml-2"></i>
                <span class="font-bold text-white flex-1">${name}</span>
                <span class="text-[10px] bg-emerald-800 text-emerald-400 px-2 py-0.5 rounded">${count} items</span>
                <i class="fa-solid fa-chevron-right text-emerald-600 mr-2"></i>
            </div>`;
            } else if (currentLibrary === 'video') {
                const seriesPosterName = encodeURIComponent(name) + '.jpg';
                const folderPoster = `/caratula/${seriesPosterName}`;
                container.innerHTML += `
            <div data-folder="${name}" onclick="navigateTo(this.dataset.folder)" class="bg-[#121212] p-2 rounded-xl hover:bg-[#1e1e1e] transition cursor-pointer group relative shadow-lg border border-white/5 overflow-hidden">
                <div class="relative w-full aspect-[2/3] bg-[#0a0a0a] rounded-lg overflow-hidden">
                    <img src="${folderPoster}" loading="lazy" decoding="async" class="w-full h-full object-cover opacity-75 group-hover:opacity-100 transition group-hover:scale-105" onerror="this.onerror=null; this.src='/caratula/${sample.path.split('/').map(p => encodeURIComponent(p)).join('/')}'; this.classList.add('opacity-50');">
                    <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-black/10 to-transparent"></div>
                    <div class="absolute inset-0 flex items-center justify-center">
                        <i class="fa-solid fa-folder-open text-5xl text-white/85 drop-shadow-xl group-hover:text-emerald-300 transition"></i>
                    </div>
                    <span class="absolute top-2 right-2 bg-emerald-600/90 text-[10px] text-white px-2 py-0.5 rounded font-bold shadow">${count}</span>
                    <div class="absolute bottom-0 left-0 right-0 p-2.5">
                        <h3 class="font-bold text-white truncate text-sm group-hover:text-emerald-300 transition">${name}</h3>
                    </div>
                </div>
            </div>`;
            } else {
                container.innerHTML += `
            <div data-folder="${name}" onclick="navigateTo(this.dataset.folder)" class="bg-[#121212] p-3 rounded-xl hover:bg-[#1e1e1e] transition cursor-pointer group relative shadow-lg border border-white/5">
                <div class="relative w-full aspect-square bg-[#0a0a0a] rounded-lg overflow-hidden mb-3">
                    <img src="/caratula/${sample.path.split('/').map(p => encodeURIComponent(p)).join('/')}" loading="lazy" decoding="async" class="w-full h-full object-cover opacity-70 group-hover:opacity-100 transition group-hover:scale-110" onerror="this.style.display='none'">
                    <div class="absolute inset-0 flex items-center justify-center bg-black/40 group-hover:bg-transparent transition">
                        <i class="fa-solid fa-folder text-5xl text-white/80 drop-shadow-lg group-hover:text-emerald-400 transition"></i>
                    </div>
                    <span class="absolute bottom-1 right-1 bg-emerald-600 text-[10px] text-white px-2 py-0.5 rounded font-bold shadow">${count}</span>
                </div>
                <h3 class="font-bold text-white truncate text-sm text-center group-hover:text-emerald-400 transition">${name}</h3>
            </div>`;
            }
        }
    });
}

// ============================================================================
// 🎲 RULETA INTERACTIVA DE PELÍCULAS Y SERIES ("¿Qué vemos hoy?")
// ============================================================================

window.openVideoRouletteModal = function () {
    let modal = document.getElementById('krk-video-roulette-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'krk-video-roulette-modal';
        modal.className = 'fixed inset-0 z-[1400] p-4 md:p-8 flex items-center justify-center';
        document.body.appendChild(modal);
    }

    const allGenres = Array.from(new Set(
        (libData && Array.isArray(libData.files) ? libData.files : [])
            .filter(f => f.type === 'video' && f.genre)
            .flatMap(f => f.genre.split(',').map(s => s.trim()).filter(Boolean))
    )).sort();

    modal.innerHTML = `
        <div class="absolute inset-0 bg-black/85 backdrop-blur-md" onclick="closeVideoRouletteModal()"></div>
        <div class="relative z-10 w-full max-w-2xl max-h-[90vh] overflow-y-auto no-scrollbar bg-[#121317] border border-white/10 rounded-3xl shadow-2xl p-4 sm:p-6 md:p-8 flex flex-col gap-4 sm:gap-6 text-white">
            <div class="flex items-center justify-between border-b border-white/10 pb-4">
                <div class="flex items-center gap-3">
                    <div class="w-10 h-10 rounded-2xl bg-gradient-to-tr from-purple-600 to-indigo-500 flex items-center justify-center text-white shadow-lg shadow-purple-500/30">
                        <i class="fa-solid fa-dice text-xl text-amber-300"></i>
                    </div>
                    <div>
                        <h2 class="text-xl md:text-2xl font-black text-white">¿Qué vemos hoy?</h2>
                        <p class="text-xs text-zinc-400">Gira la ruleta y deja que Kraken elija por ti</p>
                    </div>
                </div>
                <button onclick="closeVideoRouletteModal()" class="w-9 h-9 rounded-full bg-white/10 hover:bg-white/20 text-white flex items-center justify-center transition">
                    <i class="fa-solid fa-xmark text-sm"></i>
                </button>
            </div>

            <!-- FILTROS DE RULETA -->
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-white/[0.03] p-4 rounded-2xl border border-white/5">
                <div>
                    <label class="text-[10px] uppercase tracking-wider text-zinc-400 font-bold block mb-1">Tipo</label>
                    <select id="roulette-filter-type" class="w-full bg-[#1c1d22] text-white text-xs font-bold rounded-xl px-3 py-2 border border-white/10 outline-none">
                        <option value="all">Todo (Películas y Series)</option>
                        <option value="movie">Solo Películas</option>
                        <option value="series">Solo Series</option>
                    </select>
                </div>
                <div>
                    <label class="text-[10px] uppercase tracking-wider text-zinc-400 font-bold block mb-1">Género</label>
                    <select id="roulette-filter-genre" class="w-full bg-[#1c1d22] text-white text-xs font-bold rounded-xl px-3 py-2 border border-white/10 outline-none">
                        <option value="all">Cualquier Género</option>
                        ${allGenres.map(g => `<option value="${escapeHtml(g)}">${escapeHtml(g)}</option>`).join('')}
                    </select>
                </div>
                <div>
                    <label class="text-[10px] uppercase tracking-wider text-zinc-400 font-bold block mb-1">Estado</label>
                    <select id="roulette-filter-state" class="w-full bg-[#1c1d22] text-white text-xs font-bold rounded-xl px-3 py-2 border border-white/10 outline-none">
                        <option value="all">Todas</option>
                        <option value="unwatched">🆕 Solo No Vistas</option>
                        <option value="top">⭐ Top Calificadas (7.5+)</option>
                    </select>
                </div>
            </div>

            <!-- DISPLAY RULETA -->
            <div id="roulette-display-area" class="relative w-full h-[240px] md:h-[280px] bg-black/60 rounded-2xl border border-white/10 overflow-hidden flex items-center justify-center shadow-inner">
                <div id="roulette-idle-state" class="flex flex-col items-center justify-center text-center p-6 gap-3">
                    <i class="fa-solid fa-clapperboard text-5xl text-purple-400/50 animate-bounce"></i>
                    <p class="text-sm font-semibold text-zinc-300">Ajusta los filtros arriba y presiona "Girar Ruleta"</p>
                </div>
                <div id="roulette-slot-card" class="hidden absolute inset-0 flex flex-col justify-end p-6 bg-cover bg-center transition-all duration-100">
                    <div class="absolute inset-0 bg-gradient-to-t from-black via-black/60 to-transparent"></div>
                    <div class="relative z-10">
                        <span id="roulette-slot-tag" class="text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded bg-amber-400 text-black mb-1.5 inline-block"></span>
                        <h3 id="roulette-slot-title" class="text-xl md:text-2xl font-black text-white truncate drop-shadow"></h3>
                        <p id="roulette-slot-meta" class="text-xs text-zinc-300 mt-1"></p>
                    </div>
                </div>
            </div>

            <!-- BOTÓN ACCIÓN -->
            <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-2.5 sm:gap-3 pt-1">
                <div id="roulette-winner-actions" class="hidden flex items-center justify-center sm:justify-start gap-2 flex-wrap">
                    <button id="roulette-play-btn" class="flex-1 sm:flex-initial justify-center px-6 py-3 rounded-full bg-emerald-500 hover:bg-emerald-400 text-black font-black text-sm flex items-center gap-2 shadow-xl hover:scale-105 transition">
                        <i class="fa-solid fa-play"></i> Reproducir
                    </button>
                    <button id="roulette-trailer-btn" class="hidden px-5 py-3 rounded-full bg-red-600/90 hover:bg-red-500 text-white font-bold text-sm items-center justify-center gap-2 shadow-xl hover:scale-105 transition">
                        <i class="fa-brands fa-youtube text-base"></i> Tráiler
                    </button>
                </div>
                <button onclick="spinVideoRoulette()" id="roulette-spin-btn" class="w-full sm:w-auto sm:ml-auto justify-center px-8 py-3.5 rounded-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-black text-sm md:text-base flex items-center gap-2.5 shadow-xl hover:scale-105 transition shadow-purple-600/30">
                    <i class="fa-solid fa-dice text-lg text-amber-300"></i>
                    <span>¡Girar Ruleta!</span>
                </button>
            </div>
        </div>
    `;

    modal.classList.remove('hidden');
    document.body.classList.add('overflow-hidden', 'modal-open');
};

window.closeVideoRouletteModal = function () {
    const modal = document.getElementById('krk-video-roulette-modal');
    if (modal) modal.classList.add('hidden');
    document.body.classList.remove('modal-open');
    document.body.classList.add('overflow-hidden');
    if (window._rouletteTimer) clearInterval(window._rouletteTimer);
};

window.spinVideoRoulette = function () {
    const typeSel = document.getElementById('roulette-filter-type')?.value || 'all';
    const genreSel = document.getElementById('roulette-filter-genre')?.value || 'all';
    const stateSel = document.getElementById('roulette-filter-state')?.value || 'all';

    const allFiles = (libData && Array.isArray(libData.files)) ? libData.files.filter(f => f.type === 'video' && !f.is_adult) : [];
    const groupedMap = new Map();
    allFiles.forEach(f => {
        const norm = (f._normalizedPath || f.path || '').replace(/\\/g, '/');
        const parts = norm.split('/').filter(Boolean);
        const isSeriesItem = (f.folder_type === 'series') || (parts.length > 3 && f.folder_type !== 'movie');
        if (isSeriesItem && parts.length >= 3) {
            const showDepth = parts.length === 3 ? 2 : 3;
            const showKey = parts.slice(0, showDepth).join('/');
            const showTitle = parts[showDepth - 1] || f.tmdb_title || f.title || 'Serie';
            const existing = groupedMap.get(showKey);
            if (!existing) {
                groupedMap.set(showKey, {
                    type: 'folder',
                    folder_type: 'series',
                    path: showKey + '/',
                    title: (window.getPreferredVideoTitle ? window.getPreferredVideoTitle(f, showTitle) : (f.tmdb_title || showTitle)),
                    clean_title: showTitle,
                    tmdb_id: f.tmdb_id,
                    tmdb_title: f.tmdb_title,
                    tmdb_year: f.tmdb_year,
                    tmdb_poster: f.tmdb_poster || `${showTitle}.jpg`,
                    tmdb_backdrop: f.tmdb_backdrop || '',
                    tmdb_vote_average: f.tmdb_vote_average || 0,
                    genre: f.genre || '',
                    rating: Number(f.rating || 0),
                    progress_seconds: Number(f.progress_seconds || 0),
                    is_finished: Boolean(f.is_finished),
                    sample: f
                });
            } else {
                if (!existing.tmdb_poster && f.tmdb_poster) existing.tmdb_poster = f.tmdb_poster;
                if (!existing.tmdb_backdrop && f.tmdb_backdrop) existing.tmdb_backdrop = f.tmdb_backdrop;
                if (!existing.tmdb_id && f.tmdb_id) existing.tmdb_id = f.tmdb_id;
                if (!existing.tmdb_vote_average && f.tmdb_vote_average) existing.tmdb_vote_average = f.tmdb_vote_average;
                if (!existing.genre && f.genre) existing.genre = f.genre;
                if (Number(f.rating || 0) === 1) existing.rating = 1;
                if (Number(f.progress_seconds || 0) > 0) existing.progress_seconds = Math.max(existing.progress_seconds, Number(f.progress_seconds || 0));
                if (f.is_finished) existing.is_finished = true;
            }
        } else {
            groupedMap.set(norm || String(f.id || Math.random()), f);
        }
    });

    const uniqueEntries = Array.from(groupedMap.values());
    let candidates = uniqueEntries.filter(f => {
        if (typeSel === 'movie' && f.folder_type !== 'movie') return false;
        if (typeSel === 'series' && f.folder_type === 'movie') return false;
        if (genreSel !== 'all') {
            const genres = (f.genre || '').split(',').map(s => s.trim().toLowerCase());
            if (!genres.includes(genreSel.toLowerCase())) return false;
        }
        if (stateSel === 'unwatched') {
            const prog = Number(f.progress_seconds || 0);
            if (prog > 0 || f.is_finished) return false;
        }
        if (stateSel === 'top') {
            const vote = Number(f.tmdb_vote_average || 0);
            if (vote < 7.5 && Number(f.rating || 0) !== 1) return false;
        }
        return true;
    });

    if (!candidates || candidates.length === 0) {
        showToast('No hay videos que coincidan con estos filtros en tu catálogo.', 'info');
        return;
    }

    const normUrl = (typeof window.normalizeMediaImageUrl === 'function') ? window.normalizeMediaImageUrl : null;
    const _resolveRouletteCover = (item) => {
        const src = item.sample || item;
        const bd = normUrl ? normUrl(item.tmdb_backdrop || src.tmdb_backdrop, 'w1280') : (item.tmdb_backdrop ? (item.tmdb_backdrop.startsWith('http') ? item.tmdb_backdrop : (item.tmdb_backdrop.startsWith('/') ? `https://image.tmdb.org/t/p/w1280${item.tmdb_backdrop}` : `/caratula/${encodeURIComponent(item.tmdb_backdrop)}`)) : '');
        if (bd) return bd;
        const ps = normUrl ? normUrl(item.tmdb_poster || src.tmdb_poster, 'w500') : (item.tmdb_poster ? (item.tmdb_poster.startsWith('http') || item.tmdb_poster.startsWith('/caratula/') ? item.tmdb_poster : `/caratula/${encodeURIComponent(item.tmdb_poster)}`) : '');
        return ps || getCoverUrl(item);
    };

    const spinBtn = document.getElementById('roulette-spin-btn');
    if (spinBtn) {
        spinBtn.disabled = true;
        spinBtn.classList.add('opacity-50', 'pointer-events-none');
    }
    const idleState = document.getElementById('roulette-idle-state');
    const slotCard = document.getElementById('roulette-slot-card');
    const winnerActions = document.getElementById('roulette-winner-actions');
    if (idleState) idleState.classList.add('hidden');
    if (winnerActions) winnerActions.classList.add('hidden');
    if (slotCard) slotCard.classList.remove('hidden');

    const totalSteps = 28;
    let currentStep = 0;
    let delay = 50;

    function step() {
        currentStep++;
        const randomItem = candidates[Math.floor(Math.random() * candidates.length)];
        const cover = _resolveRouletteCover(randomItem);

        slotCard.style.backgroundImage = `url("${cover}")`;
        slotCard.style.backgroundPosition = 'center 18%';
        document.getElementById('roulette-slot-tag').innerText = (randomItem.folder_type === 'movie' ? '🎬 Película' : '📺 Serie');
        document.getElementById('roulette-slot-title').innerText = window.getPreferredVideoTitle(randomItem, randomItem.clean_title || randomItem.title) || 'Video';
        document.getElementById('roulette-slot-meta').innerText = `${randomItem.tmdb_year || ''} ${randomItem.genre ? '· ' + randomItem.genre.split(',').slice(0, 2).join(', ') : ''} ${randomItem.tmdb_vote_average ? '⭐ ' + randomItem.tmdb_vote_average : ''}`;

        if (currentStep < totalSteps) {
            delay += Math.floor(currentStep * 4.5);
            window._rouletteTimer = setTimeout(step, delay);
        } else {
            // WINNER DECIDIDO
            const winner = candidates[Math.floor(Math.random() * candidates.length)];
            const winCover = _resolveRouletteCover(winner);

            slotCard.style.backgroundImage = `url("${winCover}")`;
            slotCard.style.backgroundPosition = 'center 18%';
            document.getElementById('roulette-slot-tag').innerText = `✨ GANADOR · ${winner.folder_type === 'movie' ? 'Película' : 'Serie'}`;
            document.getElementById('roulette-slot-tag').className = 'text-[10px] font-black uppercase tracking-wider px-2.5 py-1 rounded bg-emerald-400 text-black mb-1.5 inline-block shadow-lg';
            document.getElementById('roulette-slot-title').innerText = window.getPreferredVideoTitle(winner, winner.clean_title || winner.title) || 'Video';
            document.getElementById('roulette-slot-meta').innerText = `${winner.tmdb_year || ''} ${winner.genre ? '· ' + winner.genre : ''} ${winner.tmdb_vote_average ? '· ⭐ ' + winner.tmdb_vote_average : ''}`;

            const playBtn = document.getElementById('roulette-play-btn');
            if (playBtn) {
                playBtn.onclick = () => {
                    closeVideoRouletteModal();
                    if (winner.folder_type === 'movie' || (winner.type === 'video' && winner.folder_type !== 'series')) {
                        playNow(winner.path);
                    } else {
                        openFolderPath(winner.path);
                    }
                };
            }

            const trBtn = document.getElementById('roulette-trailer-btn');
            if (trBtn) {
                if (winner.tmdb_id) {
                    fetch(`/api/tmdb/details?id=${winner.tmdb_id}&type=${winner.folder_type === 'movie' ? 'movie' : 'tv'}`)
                        .then(r => r.ok ? r.json() : null)
                        .then(d => {
                            if (d && d.trailer_key) {
                                trBtn.classList.remove('hidden');
                                trBtn.classList.add('flex');
                                trBtn.onclick = () => openTrailerModal(d.trailer_key, winner.tmdb_title || winner.title);
                            }
                        }).catch(() => {});
                } else {
                    trBtn.classList.add('hidden');
                }
            }

            if (winnerActions) winnerActions.classList.remove('hidden');
            if (spinBtn) {
                spinBtn.disabled = false;
                spinBtn.classList.remove('opacity-50', 'pointer-events-none');
                spinBtn.querySelector('span').innerText = 'Girar otra vez';
            }
            showToast(`🎉 ¡La ruleta eligió: ${winner.tmdb_title || winner.title}!`, 'success');
        }
    }

    step();
};

window.appendSeasonalVideoRow = async function (container, uniqueShows) {
    if (!container || currentLibrary !== 'video' || currentPath !== '') return;
    let pref = 'auto';
    try {
        pref = localStorage.getItem('kraken_seasonal') || 'auto';
    } catch (_) {}
    if (pref === 'off') return;

    const isKid = Boolean(window.quickKidMode) || Boolean(window.libData && window.libData.is_kid_mode);
    const headers = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
        ? window.krakenAuth.headers()
        : {};

    try {
        const res = await fetch(`/api/seasonal/rows?season=${encodeURIComponent(pref)}&kid=${isKid ? '1' : '0'}`, {
            cache: 'no-store',
            headers
        });
        if (!res.ok) return;
        const payload = await res.json();
        const row = payload && payload.video_row;
        if (!payload?.ok || !row || !Array.isArray(row.items) || row.items.length < 2 || !container.isConnected) {
            return;
        }

        const showsList = Array.isArray(uniqueShows) ? uniqueShows : [];
        const byPath = new Map();
        const byTmdb = new Map();
        showsList.forEach(sh => {
            const p = String(sh.path || (sh.sample && sh.sample.path) || '').replace(/\\/g, '/');
            if (p) byPath.set(p, sh);
            const tid = Number(sh.tmdb_id || (sh.sample && sh.sample.tmdb_id) || 0);
            if (tid > 0 && !byTmdb.has(tid)) byTmdb.set(tid, sh);
        });

        const matchedCards = [];
        const seenKeys = new Set();
        row.items.forEach(item => {
            const normP = String(item.rel_path || item.path || '').replace(/\\/g, '/');
            const tid = Number(item.tmdb_id || 0);
            const resolved = (tid > 0 && byTmdb.get(tid)) || byPath.get(normP) || {
                ...item,
                type: 'video',
                path: normP,
                title: item.tmdb_title || item.title || 'Video'
            };
            const dedupKey = String(resolved.tmdb_id || resolved.path || resolved.title || '');
            if (!dedupKey || seenKeys.has(dedupKey)) return;
            seenKeys.add(dedupKey);
            matchedCards.push(`<div class="flex-none w-[112px] sm:w-[140px] md:w-[175px] lg:w-[190px]">${createCard(resolved)}</div>`);
        });

        if (matchedCards.length < 2) return;

        const prevEl = document.getElementById('krk-seasonal-video-row');
        if (prevEl) prevEl.remove();

        const rowId = 'krk-seasonal-video-track';
        const section = document.createElement('section');
        section.id = 'krk-seasonal-video-row';
        section.className = 'w-full mb-1 md:mb-4 p-0 md:p-4 rounded-none md:rounded-2xl krk-seasonal-row relative group/srow';
        section.innerHTML = `
            <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5">
                <div>
                    <div class="text-[9px] md:text-[10px] font-black uppercase tracking-[0.2em] text-emerald-400">${escapeHtml(row.eyebrow || 'TEMPORADA')}</div>
                    <h2 class="text-white text-sm sm:text-base md:text-lg font-black tracking-tight leading-tight">${escapeHtml(row.title || 'Selección de Temporada')}</h2>
                </div>
                <span class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/5 border border-white/10 text-zinc-300">${matchedCards.length} títulos</span>
            </div>
            <div class="relative">
                <button type="button" onclick="scrollRowLeft('${rowId}')"
                    class="hidden md:flex absolute left-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-r-xl opacity-0 group-hover/srow:opacity-100 transition-opacity">
                    <i class="fa-solid fa-chevron-left"></i>
                </button>
                <div id="${rowId}" class="flex gap-2 md:gap-3.5 overflow-x-auto no-scrollbar pb-1 scroll-smooth">
                    ${matchedCards.join('')}
                </div>
                <button type="button" onclick="scrollRowRight('${rowId}')"
                    class="hidden md:flex absolute right-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-l-xl opacity-0 group-hover/srow:opacity-100 transition-opacity">
                    <i class="fa-solid fa-chevron-right"></i>
                </button>
            </div>
        `;

        const anchor = container.querySelector(':scope > #krk-cine-mixes-section, :scope > #netflix-catalog-grid, :scope > .grid');
        if (anchor) anchor.before(section);
        else container.appendChild(section);
        if (typeof observeLazyImages === 'function') observeLazyImages(section);
    } catch (err) {
        console.warn('[SEASONAL] Row unavailable:', err);
    }
};

window.toggleVideoFullCatalog = function (expanded) {
    window._videoFullCatalogExpanded = Boolean(expanded);
    if (typeof renderLib === 'function') renderLib();
};

window.shuffleVideoHomeRows = function () {
    window._videoHomeShuffleNonce = Number(window._videoHomeShuffleNonce || 0) + 1;
    if (typeof renderLib === 'function') renderLib();
};

window.appendVideoGenreRows = function (container, uniqueShows, opts = {}) {
    if (!container || !Array.isArray(uniqueShows) || uniqueShows.length === 0) return;

    const maxRows = Number(opts.maxRows || 7);
    const maxPerRow = Number(opts.maxPerRow || 14);
    const today = new Date();
    const dayStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}:${Number(window._videoHomeShuffleNonce || 0)}`;

    const seededOrder = (arr, salt) => {
        let s = 2166136261 >>> 0;
        const seedKey = `${dayStr}:${salt}`;
        for (let i = 0; i < seedKey.length; i++) {
            s ^= seedKey.charCodeAt(i);
            s = Math.imul(s, 16777619) >>> 0;
        }
        const cp = [...arr];
        for (let i = cp.length - 1; i > 0; i--) {
            s = (Math.imul(1664525, s) + 1013904223) >>> 0;
            const j = s % (i + 1);
            [cp[i], cp[j]] = [cp[j], cp[i]];
        }
        return cp;
    };

    const getShowKey = (sh) => {
        const src = (sh && sh.sample) ? sh.sample : (sh || {});
        const tid = Number(sh.tmdb_id || src.tmdb_id || 0);
        if (tid > 0) return `tmdb:${tid}`;
        return `p:${String(sh.path || src.path || sh.title || '')}`;
    };

    const genreMap = new Map();
    uniqueShows.forEach(sh => {
        if (!sh || sh.is_adult) return;
        const src = sh.sample || sh;
        const rawG = String(sh.genre || src.tmdb_genres || src.genre || '').trim();
        if (!rawG) return;
        rawG.split(',').map(g => g.trim()).filter(Boolean).forEach(g => {
            if (['otros', 'unknown', 'desconocido', 'sin género'].includes(g.toLowerCase())) return;
            if (!genreMap.has(g)) genreMap.set(g, []);
            genreMap.get(g).push(sh);
        });
    });

    const eligibleGenres = Array.from(genreMap.entries())
        .filter(([, list]) => list.length >= 4)
        .map(([g, list]) => ({ genre: g, items: seededOrder(list, `genre:${g}`) }));

    const rotatedGenres = seededOrder(eligibleGenres, 'genres_order');
    const usedKeys = new Set();
    const builtRows = [];

    for (let i = 0; i < rotatedGenres.length && builtRows.length < maxRows; i++) {
        const { genre, items } = rotatedGenres[i];
        const picked = [];
        for (let j = 0; j < items.length && picked.length < maxPerRow; j++) {
            const k = getShowKey(items[j]);
            if (usedKeys.has(k)) continue;
            usedKeys.add(k);
            picked.push(items[j]);
        }
        if (picked.length >= 4) {
            builtRows.push({ genre, items: picked });
        }
    }

    if (builtRows.length === 0) return;

    const rowsHtml = builtRows.map((row, idx) => {
        const rowId = `krk-genre-row-${idx}`;
        const cards = row.items.map(item => `<div class="flex-none w-[112px] sm:w-[140px] md:w-[175px] lg:w-[190px]">${createCard(item)}</div>`).join('');
        return `
            <section class="w-full mb-1 md:mb-4 p-0 md:p-4 rounded-none md:rounded-2xl krk-dynamic-shelf relative group/grow">
                <div class="flex items-center justify-between gap-2 mb-2 md:mb-3 px-0.5">
                    <div class="flex items-center gap-2 min-w-0">
                        <h2 class="text-white text-sm sm:text-base md:text-lg font-black tracking-tight truncate">${escapeHtml(row.genre)}</h2>
                        <span class="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-white/5 border border-white/10 text-zinc-400 shrink-0">${row.items.length}</span>
                    </div>
                    <button type="button" data-genre="${escapeHtml(row.genre)}" onclick="if(typeof filterByGenre==='function') filterByGenre(this.dataset.genre)"
                        class="text-xs font-bold text-emerald-400 hover:text-emerald-300 shrink-0 transition tv-focusable">
                        Ver todo →
                    </button>
                </div>
                <div class="relative">
                    <button type="button" onclick="scrollRowLeft('${rowId}')"
                        class="hidden md:flex absolute left-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-r-xl opacity-0 group-hover/grow:opacity-100 transition-opacity">
                        <i class="fa-solid fa-chevron-left"></i>
                    </button>
                    <div id="${rowId}" class="flex gap-2 md:gap-3.5 overflow-x-auto no-scrollbar pb-1 scroll-smooth">
                        ${cards}
                    </div>
                    <button type="button" onclick="scrollRowRight('${rowId}')"
                        class="hidden md:flex absolute right-0 top-1/2 -translate-y-1/2 z-20 w-9 h-16 items-center justify-center bg-black/75 hover:bg-black/95 text-white rounded-l-xl opacity-0 group-hover/grow:opacity-100 transition-opacity">
                        <i class="fa-solid fa-chevron-right"></i>
                    </button>
                </div>
            </section>`;
    }).join('');

    container.innerHTML += `
        <div class="w-full mt-0 mb-0 px-1 md:px-0 flex items-center justify-between">
            <span class="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400">Explorar por género · Sin repetidos</span>
            <button type="button" onclick="window.shuffleVideoHomeRows()"
                class="text-[11px] font-bold px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/15 border border-white/10 text-zinc-300 hover:text-white transition flex items-center gap-1.5 tv-focusable">
                <i class="fa-solid fa-dice text-emerald-400"></i>
                <span>Mezclar filas</span>
            </button>
        </div>
        ${rowsHtml}
    `;
};

window.appendCollapsibleNetflixCatalog = function (container, showsToDisplay) {
    if (!container) return;
    const list = Array.isArray(showsToDisplay) ? showsToDisplay : [];
    if (!window._videoFullCatalogExpanded) {
        container.innerHTML += `
            <div id="krk-video-catalog-toggle-wrap" class="w-full my-2 md:my-5 flex justify-center">
                <button type="button" onclick="window.toggleVideoFullCatalog(true)"
                    class="px-6 py-3.5 rounded-2xl bg-white/[0.06] hover:bg-emerald-500/20 border border-white/15 hover:border-emerald-400/50 text-white text-xs sm:text-sm font-extrabold flex items-center gap-2.5 transition shadow-lg tv-focusable">
                    <i class="fa-solid fa-film text-emerald-400"></i>
                    <span>Ver catálogo completo (${list.length} películas y series)</span>
                    <i class="fa-solid fa-chevron-down text-xs text-zinc-400"></i>
                </button>
            </div>
        `;
        return;
    }

    container.innerHTML += `
        <div class="w-full mt-4 mb-3 px-1 flex items-center justify-between border-t border-white/10 pt-5">
            <h3 class="text-sm sm:text-base font-extrabold text-white flex items-center gap-2">
                <i class="fa-solid fa-border-all text-emerald-400"></i>
                <span>Catálogo completo (${list.length})</span>
            </h3>
            <button type="button" onclick="window.toggleVideoFullCatalog(false)"
                class="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/15 border border-white/10 text-xs font-bold text-zinc-300 hover:text-white transition tv-focusable">
                Ocultar ↑
            </button>
        </div>
    `;
    appendNetflixGrid(container, list);
};
