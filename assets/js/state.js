/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — state.js
 * Estado global centralizado de la aplicación, bindings de navegación, gestión del PIN +18 y permisos de administrador y utilidades de sanitización.
 * ============================================================================
 */

// ==================== CONFIGURACIÓN DE IDENTIDAD ====================
let MY_SESSION_ID = localStorage.getItem('kraken_sid');
if (!MY_SESSION_ID) {
    MY_SESSION_ID = 'sess_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('kraken_sid', MY_SESSION_ID);
}

// Identidad del usuario (manejada por el sistema JWT en kraken-auth-screen)
let savedUser = {};
try {
    const rawUser = localStorage.getItem('kraken_user');
    if (rawUser) {
        savedUser = rawUser.startsWith('{') ? JSON.parse(rawUser) : { username: rawUser };
    }
} catch (_) {}

let MY_NAME = savedUser.username || localStorage.getItem('kraken_username') || '';
if (savedUser.email) {
    window.MY_EMAIL = savedUser.email;
}
if (savedUser.username) {
    window.MY_NAME = savedUser.username;
}

let IS_SPEAKER = localStorage.getItem('kraken_is_speaker') !== 'false';
// ====================================================================

let searchScope = 'all'; // Default to Todo (Spotify-style global search)
let discografiaPath = ""; // Nueva variable para tracking de navegación
let libData = { files: [], folders: [], artist_tree: {}, playlists: {}, genres: [], smart_mixes: [] };
let downloadList = [];
let filters = { folder: 'all', artist: 'all', album: 'all', rating: 'all', playlist: 'all', genre: 'all', sort: 'default' };
const defaults = { folder: 'all', artist: 'all', album: 'all', rating: 'all', playlist: 'all', genre: 'all', sort: 'default' };
let selectedDownloadIndices = new Set(); // Guardará los índices de lo que SI queremos bajar
let currentLibrary = 'audio';
let currentAudioSection = 'general'; // 'general' | 'music' | 'nerd' | 'podcasts' | 'audiobooks'
let currentNerdSubfilter = 'all';   // 'all' | 'games' | 'anime' | 'cinema'
let audioExploreActive = false;
let currentView = 'library'; // 'library', 'folders', 'history', etc.
let currentArtistTracks = [];
let customMixes = {};
let sectionSmartMixes = [];
let currentFolderView = null;
let fileToMove = null; let fileToPlaylist = null;
let currentPath = "";
let renderLimit = 100;
let renderStep = 100;
let renderTimeout = null;

// Número de la vista actual: toda respuesta asíncrona lo captura al empezar y se descarta
// si cambió, para que nunca se dibuje encima de otra búsqueda o sección.
let _krkViewSeq = 0;
window.krkBeginView = function () {
    document.body.classList.remove('krk-in-folders', 'krk-in-playlist', 'krk-in-artist');
    _krkViewSeq += 1;
    return _krkViewSeq;
};
window.krkCurrentView = function () { return _krkViewSeq; };

/** Vacía el buscador al cambiar de sección, sin volver a renderizar. */
window.krkResetSearchInputs = function () {
    ['lib-search-mobile', 'lib-search-desktop'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = '';
    });
    if (typeof videoUIState !== 'undefined') videoUIState.search = '';
    if (typeof window.krkSyncSearchClearButtons === 'function') window.krkSyncSearchClearButtons('');
    // Se llama al cambiar de sección: lo marcado en la anterior no debe seguir activo en la nueva,
    // porque ahí cada toque marcaría canciones en lugar de reproducirlas.
    if (typeof window.krkExitSelectionMode === 'function') window.krkExitSelectionMode();
};
let lastFilters = null;
let playerQueue = []; let currentTrackIndex = -1; let isShuffleOn = false; let loopMode = 'off';
const isMobileViewport = window.matchMedia?.('(max-width: 767px)').matches ?? false;
const viewPreferenceKey = isMobileViewport ? 'kraken_view_mobile' : 'kraken_view_desktop';
let audioElement = null; let viewMode = localStorage.getItem(viewPreferenceKey) || (isMobileViewport ? 'grid' : (localStorage.getItem('vortex_view') || 'list'));
let selectionMode = false; let selectedFiles = new Set();
const zoomLevels = [
    'grid-cols-6 md:grid-cols-8',  // 0 = Más pequeño (default en canciones)
    'grid-cols-4 md:grid-cols-6',  // 1 = Mediano
    'grid-cols-2 sm:grid-cols-3 md:grid-cols-4'   // 2 = Más grande (2 en móvil)
];
const videoZoomLevels = [
    'grid-cols-2 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 xl:grid-cols-9 2xl:grid-cols-10', // 0 = Pequeño / Compacto (2 grandes en móvil)
    'grid-cols-2 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 xl:grid-cols-7 2xl:grid-cols-8',  // 1 = Mediano (default, 2 grandes en móvil)
    'grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 2xl:grid-cols-7'   // 2 = Grande (2 grandes en móvil)
];
let currentZoomIndex = Math.min(2, Math.max(0, parseInt(localStorage.getItem('kraken_audio_zoom') ?? '0', 10) || 0));
let currentVideoZoomIndex = Math.min(2, Math.max(0, parseInt(localStorage.getItem('kraken_video_zoom') ?? '1', 10)));
if (isNaN(currentVideoZoomIndex)) currentVideoZoomIndex = 1;
let audioCtx, analyser, canvas, canvasCtx;
let audioElement1, audioElement2, gainNode1, gainNode2, source1, source2;
let activeAudioIndex = 1;
let isVisualizerInit = false;
let discografiaMode = false;
const videoUIState = {
    mode: 'netflix-root',
    activeCategory: '',
    genreFilter: null,
    gridRenderLimit: 84,
    recommendationsOpen: true,
    search: '',
    pathDepth: 0,
    detailView: false
};

/**
 * `ensureVideoStateBindings()`
 * Define propiedades reactivas en `window` (categoría, género, vista y límites) sincronizadas con `videoUIState`.
 */
function ensureVideoStateBindings() {
    if (window.__krakenVideoStateBound) return;
    window.__krakenVideoStateBound = true;

    Object.defineProperty(window, 'netflixActiveCategory', {
        configurable: true,
        get() { return videoUIState.activeCategory; },
        set(value) { videoUIState.activeCategory = value || ''; }
    });
    Object.defineProperty(window, 'netflixGenreFilter', {
        configurable: true,
        get() { return videoUIState.genreFilter; },
        set(value) { videoUIState.genreFilter = value || null; }
    });
    Object.defineProperty(window, 'netflixGridRenderLimit', {
        configurable: true,
        get() { return videoUIState.gridRenderLimit; },
        set(value) {
            const n = Number(value);
            videoUIState.gridRenderLimit = Number.isFinite(n) && n > 0 ? n : 84;
        }
    });
    Object.defineProperty(window, 'currentPath', {
        configurable: true,
        get() { return currentPath; },
        set(value) { currentPath = (typeof value === 'string') ? value : ''; }
    });
    Object.defineProperty(window, 'currentFolderView', {
        configurable: true,
        get() { return currentFolderView; },
        set(value) { currentFolderView = value ?? null; }
    });
}

/**
 * `syncVideoDerivedState()`
 * Sincroniza el estado derivado de navegación de video (profundidad de ruta y texto de búsqueda activo).
 */
function syncVideoDerivedState() {
    const normalizedPath = ((typeof currentPath === 'string' ? currentPath : '') || '').replace(/\\/g, '/');
    const depth = normalizedPath.split('/').filter(Boolean).length;
    videoUIState.pathDepth = depth;
    videoUIState.detailView = currentLibrary === 'video' && depth >= 3;
    videoUIState.mode = videoUIState.detailView ? 'detail' : 'netflix-root';
    const mobileInput = document.getElementById('lib-search-mobile');
    const desktopInput = document.getElementById('lib-search-desktop');
    videoUIState.search = ((mobileInput && mobileInput.value) || (desktopInput && desktopInput.value) || '').trim();
}

ensureVideoStateBindings();

// ==================== ESTADO COMPARTIDO ENTRE MÓDULOS ====================
let imageObserver = null;
const KRAKEN_VIDEO_PREFS_KEY = 'kraken-video-prefs';
let currentLoadedCount = 20;
let duplicateSelectedIds = new Set();
let duplicateSelectedItems = new Map();
const playerState = {
    mode: 'music',      // 'music' | 'video'
    view: 'normal',     // 'normal' | 'expanded' (móvil)
    index: 0,
    loop: false,
    shuffle: false,
    muted: false
};
window.KRAKEN_CONTROL_TARGET = null;
window.KRAKEN_PLAYBACK_TARGET = null;
window.KRAKEN_SYNC_JAM = null;
let rescanWatcher = null;
window.showAllFiles = false;
let lastRadarJson = "";
let LAST_USERS_DATA = [];
window.LAST_USERS_DATA = LAST_USERS_DATA;
const KRAKEN_PLAYBACK_TARGET_KEY = 'kraken-playback-target-sid';
let currentContextPath = null;
let currentExplorerPath = '';
let lyricsSyncState = {
    lines: [],          // [{time: 12.5, text: "Hola mundo"}, ...]
    isSynced: false,    // true si es .lrc válido, false si es texto plano
    activeIndex: -1,    // Índice del verso que suena actualmente
    intervalId: null,   // Referencia para compatibilidad
    userScrolled: false,// Pausa el auto-scroll si el usuario mueve la letra manualmente
    scrollTimeout: null,
    audioHooked: false
};

/**
 * `toggleMobileMenu()`
 * Alterna la apertura y cierre del menú lateral (sidebar) en dispositivos móviles.
 */
function toggleMobileMenu() {
    toggleSidebar();
}

// --- SISTEMA MASTER PIN (Memoria de Sesión) ---
/**
 * `getMasterPin(mensaje)`
 * Solicita o recupera de `sessionStorage` el PIN del contenido +18. Para administrar se usa `ensureAdmin()`.
 */
function getMasterPin(mensaje) {
    let pin = sessionStorage.getItem('kraken_master_pin');
    const nativeBridge = window.KrakenMobile || window.KrakenTV;
    if (!pin) {
        pin = prompt(mensaje);
        if (pin) {
            sessionStorage.setItem('kraken_master_pin', pin);
            if (nativeBridge && typeof nativeBridge.setMasterPin === 'function') {
                try { nativeBridge.setMasterPin(pin); } catch (_) {}
            }
            setTimeout(() => {
                if (typeof cargarLib === 'function' && !libData?.adult_unlocked) {
                    cargarLib();
                }
            }, 200);
        }
    } else if (nativeBridge && typeof nativeBridge.setMasterPin === 'function') {
        try { nativeBridge.setMasterPin(pin); } catch (_) {}
    }
    return pin;
}

/**
 * `ensureAdmin()`
 * Las acciones de administración dependen de la cuenta, no del PIN. Avisa y devuelve false si no es administrador.
 * En el propio equipo y sin sesión iniciada se puede seguir con el PIN, para no quedarse fuera del servidor.
 */
function ensureAdmin() {
    if (typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin()) return true;
    const hasSession = Boolean(window.krakenAuth?.getToken?.() || localStorage.getItem('kraken_auth_token'));
    if (!hasSession && ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)) {
        return Boolean(getMasterPin('Inicia sesión como administrador o escribe el PIN:'));
    }
    if (typeof showToast === 'function') showToast('Solo el administrador puede hacer esto', 'warning');
    return false;
}

/**
 * `clearPinIfInvalid(errorMsg)`
 * Invalida el PIN Maestro almacenado en sesión si el servidor devuelve un error de autorización.
 */
function clearPinIfInvalid(errorMsg) {
    if (errorMsg && errorMsg.toLowerCase().includes('pin')) {
        sessionStorage.removeItem('kraken_master_pin');
    }
}

/**
 * `goHome()`
 * Restablece los filtros, rutas de exploración y estado de vista para volver a la pantalla de inicio de la biblioteca.
 */
function goHome() {
    window.currentAlbumPath = null;
    currentView = 'library';
    currentExplorerPath = ''; // Limpiamos la ruta del explorador también

    filters = { ...defaults };
    currentFolderView = null;
    currentPath = "";
    if (currentLibrary === 'video') {
        videoUIState.activeCategory = '';
        videoUIState.genreFilter = null;
        videoUIState.recommendationsOpen = true;
        videoUIState.gridRenderLimit = 84;
        videoUIState.search = '';
        window.selectedVideoYear = '';
        window.selectedVideoRating = '';
        window.selectedVideoSaga = '';
    }

    // Ocultar elementos si existen
    const btnBack = document.getElementById('btn-back-folder');
    if (btnBack) btnBack.classList.add('hidden');

    const hero = document.getElementById('artist-hero');
    if (hero) hero.classList.add('hidden');

    // Actualizar títulos DESKTOP Y MÓVIL
    const titleDesktop = document.getElementById('lib-title-desktop');
    const titleMobile = document.getElementById('lib-title-mobile');
    const newTitle = getCurrentLibraryTitle();

    if (titleDesktop) titleDesktop.innerText = newTitle;
    if (titleMobile) titleMobile.innerText = newTitle;

    // Limpiar chips DESKTOP
    ['chip-recent', 'chip-top', 'chip-new'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.remove('active', 'bg-emerald-600', 'text-white');
    });

    // Limpiar chips MÓVIL
    ['chip-recent-mobile', 'chip-top-mobile', 'chip-new-mobile'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.remove('active', 'bg-emerald-600', 'text-white');
    });

    // Limpiar inputs de búsqueda
    window.krkResetSearchInputs();

    ver('library');
    updateAudioSectionNav();
}

function updateSidebarAndBottomNav(mode) {
    const activeMode = mode || currentLibrary || 'audio';
    const isAudio = (activeMode === 'audio' || activeMode === 'favorites:audio' || String(activeMode).startsWith('playlist:'));
    const isVideo = (activeMode === 'video');
    const isBooks = (activeMode === 'books');

    const tabAudio = document.getElementById('tab-audio');
    const tabVideo = document.getElementById('tab-video');
    const tabBooks = document.getElementById('tab-books');
    if (tabAudio) tabAudio.classList.toggle('active', isAudio);
    if (tabVideo) tabVideo.classList.toggle('active', isVideo);
    if (tabBooks) tabBooks.classList.toggle('active', isBooks);

    const sideAudio = document.getElementById('sidebar-audio-panel');
    const sideVideo = document.getElementById('sidebar-video-panel');
    const sideBooks = document.getElementById('sidebar-books-panel');
    if (sideAudio) sideAudio.classList.toggle('hidden', !isAudio);
    if (sideVideo) sideVideo.classList.toggle('hidden', !isVideo);
    if (sideBooks) sideBooks.classList.toggle('hidden', !isBooks);

    const mbAudio = document.getElementById('mobile-bottom-audio');
    const mbVideo = document.getElementById('mobile-bottom-video');
    if (mbAudio) mbAudio.classList.toggle('hidden', isVideo);
    if (mbVideo) mbVideo.classList.toggle('hidden', !isVideo);

    // Resaltar ítem activo de Video en sidebar y barra inferior móvil
    const activeCat = window.netflixActiveCategory || 'Todo';
    const vMap = [
        ['nav-video-all', 'Todo'],
        ['nav-video-watchlist', '🔖 Por ver'],
        ['nav-video-favorites', '❤️ Favoritos'],
        ['nav-video-collections', '📚 Colecciones'],
    ];
    vMap.forEach(([id, cat]) => {
        const el = document.getElementById(id);
        if (el) el.classList.toggle('active', isVideo && activeCat === cat);
    });
    const mbMap = [
        ['mbnav-video-all', 'Todo'],
        ['mbnav-video-watchlist', '🔖 Por ver'],
        ['mbnav-video-favs', '❤️ Favoritos'],
    ];
    mbMap.forEach(([id, cat]) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        const on = isVideo && activeCat === cat;
        btn.classList.toggle('text-emerald-400', on);
        btn.classList.toggle('text-zinc-400', !on);
    });

    const btnHomeMob = document.getElementById('mbnav-audio-home');
    const btnSearchMob = document.getElementById('mbnav-audio-search');
    if (btnHomeMob && btnSearchMob && isAudio) {
        const exploring = Boolean(audioExploreActive);
        btnHomeMob.classList.toggle('text-emerald-400', !exploring);
        btnHomeMob.classList.toggle('text-zinc-400', exploring);
        btnSearchMob.classList.toggle('text-emerald-400', exploring);
        btnSearchMob.classList.toggle('text-zinc-400', !exploring);
    }
}
window.updateSidebarAndBottomNav = updateSidebarAndBottomNav;

window.quickKidMode = localStorage.getItem('kraken_quick_kid_mode') === '1';

window.updateQuickKidModeUI = function () {
    const locked = Boolean(window.libData && window.libData.account_kid_locked);
    const active = locked || Boolean(window.quickKidMode) || Boolean(window.libData && window.libData.is_kid_mode);
    const btn = document.getElementById('nav-video-kids');
    const pill = document.getElementById('sidebar-kids-pill');
    if (btn) {
        btn.classList.toggle('ring-2', active);
        btn.classList.toggle('ring-amber-400/70', active);
        btn.classList.toggle('from-amber-500/35', active);
        btn.classList.toggle('to-sky-500/35', active);
    }
    if (pill) {
        pill.textContent = locked ? 'ACTIVO' : (active ? 'ON' : 'OFF');
        pill.className = active
            ? 'px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-amber-400 text-black shadow'
            : 'px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-white/10 text-zinc-300 border border-white/15';
    }
};

window.toggleQuickKidMode = async function () {
    if (window.libData && window.libData.account_kid_locked) {
        if (typeof showToast === 'function') showToast('👶 Esta cuenta tiene Modo Niños permanente', 'info');
        return;
    }
    window.quickKidMode = !window.quickKidMode;
    localStorage.setItem('kraken_quick_kid_mode', window.quickKidMode ? '1' : '0');
    if (window.quickKidMode && window.netflixActiveCategory === '🔞 Adult') {
        window.netflixActiveCategory = 'Todo';
    }
    window.updateQuickKidModeUI();
    if (typeof closeSidebar === 'function') closeSidebar();
    if (typeof showToast === 'function') {
        showToast(window.quickKidMode ? '👶 Modo Niños activado (solo contenido apto)' : '🎬 Modo Niños desactivado (catálogo completo)', 'success');
    }
    if (typeof cargarLib === 'function') {
        await cargarLib();
    }
};

window.mobileSearchForcedOpen = false;
window.isPhoneViewportDevice = function () {
    if (document.body && document.body.classList.contains('tv-lite')) return false;
    const hasTouch = ('ontouchstart' in window) || (Number(navigator.maxTouchPoints || 0) > 0);
    if (!hasTouch) return false;
    const sw = Number((window.screen && window.screen.width) || window.innerWidth || 9999);
    const sh = Number((window.screen && window.screen.height) || window.innerHeight || 9999);
    const shortSide = Math.min(sw, sh, window.innerWidth || sw, window.innerHeight || sh);
    const longSide = Math.max(sw, sh, window.innerWidth || sw, window.innerHeight || sh);
    return shortSide <= 500 && longSide <= 980;
};

window.applyPhoneOrientationPolicy = function (inVideoMode = false) {
    if (document.body) {
        document.body.classList.toggle('video-mode-active', Boolean(inVideoMode));
    }
    if (!window.isPhoneViewportDevice()) return;
    const ori = window.screen && window.screen.orientation;
    if (!ori) return;
    if (inVideoMode) {
        // Desbloquear para permitir giro natural al voltear el teléfono en video (PWA Android / Safari)
        try { if (typeof ori.unlock === 'function') ori.unlock(); } catch (_) {}
    } else if (typeof ori.lock === 'function') {
        ori.lock('portrait').catch(() => {});
    }
};

if (typeof document !== 'undefined' && !window.__krakenFullscreenOriHooked) {
    window.__krakenFullscreenOriHooked = true;
    document.addEventListener('fullscreenchange', () => {
        if (!window.isPhoneViewportDevice()) return;
        const ori = window.screen && window.screen.orientation;
        if (!ori) return;
        const inVideo = Boolean(document.body && document.body.classList.contains('video-mode-active'));
        if (document.fullscreenElement && inVideo) {
            if (typeof ori.lock === 'function') ori.lock('landscape').catch(() => {});
        } else if (inVideo) {
            try { if (typeof ori.unlock === 'function') ori.unlock(); } catch (_) {}
        }
    });
}
window.toggleMobileSearchRow = function () {
    window.mobileSearchForcedOpen = !window.mobileSearchForcedOpen;
    const row = document.getElementById('mobile-search-row');
    if (row) row.classList.toggle('hidden', !window.mobileSearchForcedOpen);
    if (window.mobileSearchForcedOpen) {
        setTimeout(() => document.getElementById('lib-search-mobile')?.focus(), 60);
    } else if (typeof clearLibrarySearch === 'function') {
        clearLibrarySearch();
    }
};

window.selectVideoSidebarSection = function (catName) {
    if (currentLibrary !== 'video') {
        setLibraryMode('video');
    }
    window.mobileSearchForcedOpen = false;
    window.krkResetSearchInputs();
    currentView = 'library';
    currentPath = '';
    currentFolderView = null;
    window.netflixGenreFilter = null;
    window.netflixActiveCineMix = null;
    window.netflixActivePersonFilter = null;
    window.netflixActiveCategory = catName || 'Todo';
    ver('library');
    updateSidebarAndBottomNav('video');
    if (typeof closeSidebar === 'function') closeSidebar();
};

window.openAudioExploreView = function () {
    if (currentLibrary !== 'audio') setLibraryMode('audio');
    audioExploreActive = true;
    window.krkResetSearchInputs();
    currentView = 'library';
    currentAudioSection = 'general';
    filters = { ...defaults };
    currentPath = '';
    ver('library');
    updateSidebarAndBottomNav('audio');
    if (typeof updateAudioSectionNav === 'function') updateAudioSectionNav();
    const row = document.getElementById('mobile-search-row');
    if (row) row.classList.remove('hidden');
    const isMob = window.innerWidth < 768;
    const inp = document.getElementById(isMob ? 'lib-search-mobile' : 'lib-search-desktop');
    if (inp) setTimeout(() => inp.focus(), 80);
    if (typeof closeSidebar === 'function') closeSidebar();
};

window.openAudioFavoritesView = function () {
    window.mobileSearchForcedOpen = false;
    window.krkResetSearchInputs();
    currentView = 'library';
    audioExploreActive = false;
    currentLibrary = 'favorites:audio';
    currentAudioSection = 'general';
    filters = { ...defaults };
    ver('library');
    updateSidebarAndBottomNav('audio');
    if (typeof updateAudioSectionNav === 'function') updateAudioSectionNav();
    if (typeof closeSidebar === 'function') closeSidebar();
};

window.openIptvComingSoonModal = function () {
    if (typeof closeSidebar === 'function') closeSidebar();
    document.getElementById('krk-iptv-soon-modal')?.remove();
    const wrap = document.createElement('div');
    wrap.id = 'krk-iptv-soon-modal';
    wrap.className = 'fixed inset-0 z-[10055] bg-black/85 backdrop-blur-md flex items-center justify-center p-4';
    wrap.onclick = (e) => { if (e.target === wrap) wrap.remove(); };
    wrap.innerHTML = `
        <div class="bg-[#0b0f17] border border-sky-500/35 rounded-2xl w-full max-w-md p-6 shadow-2xl space-y-4">
            <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                    <div class="w-10 h-10 rounded-xl bg-sky-500/15 border border-sky-500/35 flex items-center justify-center text-sky-400">
                        <i class="fa-solid fa-tv text-lg"></i>
                    </div>
                    <div>
                        <h3 class="text-base font-bold text-white">TV en Vivo (IPTV)</h3>
                        <p class="text-[11px] text-sky-300 font-semibold uppercase tracking-wider">Próximamente · Fase 3</p>
                    </div>
                </div>
                <button type="button" onclick="this.closest('#krk-iptv-soon-modal').remove()" class="w-8 h-8 rounded-full bg-white/5 hover:bg-white/15 text-zinc-300 flex items-center justify-center">
                    <i class="fa-solid fa-xmark"></i>
                </button>
            </div>
            <p class="text-xs text-zinc-300 leading-relaxed">
                Aquí podrás ver canales públicos gratuitos de México y el mundo (<strong>iptv-org</strong>) o cargar tus propias listas <code>.m3u</code>, con mini-proxy HLS anti-CORS local para reproducir directo en Web, Android TV y Roku.
            </p>
            <button type="button" onclick="this.closest('#krk-iptv-soon-modal').remove()" class="w-full py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold transition">
                Entendido
            </button>
        </div>
    `;
    document.body.appendChild(wrap);
};

/**
 * `setLibraryMode(mode)`
 * Cambia entre Música ('audio'), Video ('video') y Libros ('books'), actualizando sidebar y barra inferior.
 */
function setLibraryMode(mode) {
    discografiaMode = false;
    currentLibrary = mode;
    if (mode !== 'audio') {
        currentAudioSection = 'general';
        audioExploreActive = false;
    }
    currentFolderView = null;
    if (mode === 'video') {
        videoUIState.gridRenderLimit = 84;
    }

    if (mode === 'books') {
        updateSidebarAndBottomNav('books');
        ver('books-placeholder');
        if (typeof closeSidebar === 'function') closeSidebar();
        return;
    }

    // Headers siempre visibles (audio y video)
    const mobileHeader = document.getElementById('mobile-header');
    const desktopHeader = document.getElementById('desktop-header');
    if (mobileHeader) mobileHeader.style.display = '';
    if (desktopHeader) desktopHeader.style.display = '';

    updateSidebarAndBottomNav(mode);

    // Actualizar etiquetas DESKTOP
    const labelDesktop = document.getElementById('lib-mode-label-desktop');
    if (labelDesktop) {
        labelDesktop.innerHTML = (mode === 'audio')
            ? '<i class="fa-solid fa-music"></i> MÚSICA'
            : '<i class="fa-solid fa-film"></i> VIDEO';
    }

    // Actualizar etiquetas MÓVIL
    const labelMobile = document.getElementById('lib-mode-label-mobile');
    if (labelMobile) {
        labelMobile.innerHTML = (mode === 'audio')
            ? '<i class="fa-solid fa-music"></i> MÚSICA'
            : '<i class="fa-solid fa-film"></i> VIDEO';
    }

    // [MEJORA NETFLIX]: Forzar siempre el modo Grid al entrar a Video para asegurar que se vea el carrusel
    if (mode === 'video' && typeof setView === 'function') {
        setView('grid');
    }

    // Limpiar búsqueda al cambiar de modo
    window.krkResetSearchInputs();

    // Volver al inicio y cerrar drawer lateral (especialmente útil en móvil)
    goHome();
    if (typeof closeSidebar === 'function') closeSidebar();
}
/**
 * `escapeStr(str)`
 * Escapa comillas simples, barras invertidas y saltos de línea para uso seguro en atributos JS inline.
 */
function escapeStr(str) {
    if (!str) return '';
    return String(str)
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '&quot;')
        .replace(/\n/g, '\\n')
        .replace(/\r/g, '\\r');
}

function safeDecodePath(p) {
    if (!p) return '';
    const str = String(p);
    try {
        return decodeURIComponent(str);
    } catch (_) {
        return str;
    }
}
/**
 * `escapeHtml(str)`
 * Escapa caracteres especiales HTML (&, <, >, ", ') para prevenir inyección XSS al renderizar en el DOM.
 */
function escapeHtml(str) {
    if (!str) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/**
 * `getRandomGradient()`
 * Retorna la clase CSS de gradiente predeterminada para tarjetas sin carátula.
 */
function getRandomGradient() { return `rand-grad-0`; }

/**
 * `openFolderPath(path)`
 * Navegación segura hacia una carpeta o serie sin colisión de comillas simples o dobles en atributos onclick.
 */
window.openFolderPath = function(target) {
    let targetPath = '';
    if (typeof target === 'string') {
        targetPath = target;
    } else if (target && target.dataset) {
        targetPath = target.dataset.folderPath || target.dataset.path || target.dataset.seriesPath || target.dataset.moviePath || target.dataset.basePath || '';
    }
    targetPath = (targetPath || '').replace(/\\/g, '/');
    if (targetPath && !targetPath.endsWith('/')) {
        targetPath += '/';
    }
    currentPath = targetPath || '';
    currentFolderView = null;
    if (typeof renderLib === 'function') {
        renderLib();
    }
};

window.scrollKrakenMainTo = function(target, behavior = 'smooth') {
    const ms = document.getElementById('main-scroll');
    try { window.scrollTo(0, 0); } catch (_) {}
    if (!ms) return;
    if (typeof target === 'number') {
        ms.scrollTo({ top: Math.max(0, target), behavior });
        return;
    }
    if (target && typeof target.getBoundingClientRect === 'function') {
        const top = Math.max(0, ms.scrollTop + target.getBoundingClientRect().top - ms.getBoundingClientRect().top - 8);
        ms.scrollTo({ top, behavior });
    }
};

window.goToSeason = function(seasonName) {
    const safeSeason = (typeof seasonName === 'string') ? seasonName : (seasonName?.dataset?.seasonName || '');
    if (!safeSeason) return;
    const safeName = safeSeason.replace(/[^a-zA-Z0-9]/g, '-');
    const el = document.getElementById('season-' + safeName);
    if (el) {
        window.scrollKrakenMainTo(el, 'smooth');
    }
    currentFolderView = safeSeason;
};
