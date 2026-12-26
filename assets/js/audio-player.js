/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — audio-player.js
 * Motor de reproducción de audio, cola de reproducción, crossfade, Radio inteligente, visualizador WebAudio, reproductor fullscreen y control de vistas/zoom.
 * ============================================================================
 */

function _getActiveRemoteTarget() {
    const mySid = (typeof MY_SESSION_ID !== 'undefined' && MY_SESSION_ID) ? MY_SESSION_ID : '';
    // Solo destinos vinculados explícitamente (no el estado residual de Cine Remote)
    const target = window.KRAKEN_CONTROL_TARGET || window.KRAKEN_PLAYBACK_TARGET || null;
    return (target && target.session_id && target.session_id !== mySid) ? target : null;
}

window._handleAudioPlaybackFailure = function (seq, file, retry, errInfo) {
    if (!seq || seq !== window._playTrackSeq || window._lastAudioErrorSeq === seq) return;
    window._lastAudioErrorSeq = seq;
    const errTag = errInfo && typeof errInfo.code === 'number'
        ? `E${errInfo.code}`
        : (errInfo && errInfo.name ? String(errInfo.name) : '');
    const pre = (errInfo && errInfo.preResetState) ? errInfo.preResetState : null;
    const meta = {
        title: file && file.title,
        path: file && (file.path || file.audio_url),
        size_bytes: file && file.size_bytes,
        offline: typeof isOfflineModeEnabled === 'function' ? isOfflineModeEnabled() : false,
        code: errInfo && errInfo.code,
        name: errInfo && errInfo.name,
        message: errInfo && errInfo.message,
        readyState: pre ? pre.readyState : (typeof audioElement !== 'undefined' && audioElement ? audioElement.readyState : -1),
        networkState: pre ? pre.networkState : (typeof audioElement !== 'undefined' && audioElement ? audioElement.networkState : -1),
        paused: pre ? pre.paused : (typeof audioElement !== 'undefined' && audioElement ? audioElement.paused : null),
        currentTime: pre ? pre.currentTime : (typeof audioElement !== 'undefined' && audioElement ? audioElement.currentTime : 0),
        src: pre ? pre.src : (typeof audioElement !== 'undefined' && audioElement ? String(audioElement.currentSrc || audioElement.src || '').split('?')[0] : '')
    };
    const nativeBr = window.KrakenMobile || (window.KRAKEN_MOBILE_APP ? window.KrakenTV : null);
    if (nativeBr && typeof nativeBr.inspectOfflineUrl === 'function') {
        try {
            const inspectRaw = nativeBr.inspectOfflineUrl(String((file && file.path) || meta.src || ''));
            meta.nativeFile = JSON.parse(inspectRaw || 'null');
        } catch (_) {}
    }
    try {
        console.error('[AUDIO_ERROR]', meta);
    } catch (_) {}
    if (typeof window.krakenRecordError === 'function') {
        window.krakenRecordError(
            'AUDIO_PLAYBACK',
            `Fallo reproduciendo "${(file && file.title) || 'pista'}" [${errTag || 'ERR'}]`,
            meta
        );
    }
    const key = String((file && (file.path || file.audio_url)) || 'unknown-track');
    if (!window._audioRetryState || window._audioRetryState.key !== key) {
        window._audioRetryState = { key, attempts: 0 };
    }
    const state = window._audioRetryState;
    if (state.attempts < 1) {
        state.attempts += 1;
        setTimeout(() => {
            if (seq === window._playTrackSeq && typeof retry === 'function') retry();
        }, 400);
        return;
    }

    window._consecutivePlayErrors = (window._consecutivePlayErrors || 0) + 1;
    if (typeof showToast === 'function') {
        const suffix = errTag ? ` [${errTag}]` : '';
        showToast(`⚠️ No se pudo reproducir "${(file && file.title) || 'pista'}" ${suffix}, saltando…`.replace(' ,', ','), 'warning');
    }
    if (window._consecutivePlayErrors <= 3 && Array.isArray(playerQueue) && playerQueue.length > 1 && typeof playNext === 'function') {
        setTimeout(() => { if (seq === window._playTrackSeq) playNext(); }, 350);
    }
};

/**
 * `activarModoRadio()`
 * Genera una cola de radio inteligente basada en similitud musical con la pista actual o selección aleatoria.
 */
async function activarModoRadio() {
    const remoteTarget = _getActiveRemoteTarget();
    if (remoteTarget) {
        if (typeof sendCommand === 'function') {
            sendCommand(remoteTarget.session_id, 'start_radio', { silent: true });
            showToast(`📻 Radio iniciada en ${typeof getDeviceDisplayName === 'function' ? getDeviceDisplayName(remoteTarget) : 'equipo remoto'}`, 'success');
        }
        return;
    }
    console.log("🎧 Iniciando Radio Inteligente...");

    // 1. Verificamos biblioteca
    if (!window.libData || !window.libData.files || window.libData.files.length === 0) {
        showToast("❌ No hay biblioteca cargada.", "error");
        return;
    }

    // 2. Filtramos audio según sección actual (excluye Audiolibros)
    const nerdMode = (typeof currentLibrary !== 'undefined' && currentLibrary === 'audio' && typeof currentAudioSection !== 'undefined' && currentAudioSection === 'nerd');
    let audios = window.libData.files.filter(f => f.type === 'audio' && (typeof getAudioVault !== 'function' || getAudioVault(f) !== 'audiobook'));
    if (typeof currentLibrary !== 'undefined' && currentLibrary === 'audio' && currentAudioSection !== 'general') {
        audios = audios.filter(f => nerdMode ? isNerdTrack(f) : !isNerdTrack(f));
    }

    if (audios.length === 0) {
        showToast("No hay música.", "error");
        return;
    }

    // 🎯 MODO INTELIGENTE: Si hay una canción sonando, buscar similares
    let playlistRadio = [];
    const LIMITE_RADIO = 50;

    // Si hay una canción actual, buscar similares desde el servidor
    if (playerQueue.length > 0 && currentTrackIndex >= 0 && !String((playerQueue[currentTrackIndex] || {}).path || '').startsWith('party_ext://')) {
        const cancionActual = playerQueue[currentTrackIndex];

        if (cancionActual && cancionActual.path) {
            try {
                console.log(`🔍 Buscando similares a: ${cancionActual.title} | path: ${cancionActual.path}`);
                

                // Codificar cada segmento por separado para preservar las barras en la URL
                const encodedPath = cancionActual.path.split('/').map(s => encodeURIComponent(s)).join('/');
                const response = await fetch(`/similar/${encodedPath}?section=${nerdMode ? 'nerd' : 'normal'}`);
                const data = await response.json();

                if (data.similares && data.similares.length > 0) {
                    console.log(`✨ Encontradas ${data.similares.length} canciones similares`);

                    // Convertir paths a objetos completos
                    playlistRadio = data.similares
                        .map(path => audios.find(a => a.path === path))
                        .filter(a => a !== undefined)
                        .slice(0, LIMITE_RADIO);
                    if (playlistRadio.length === 0) playlistRadio = generarRadioAleatorio(audios, LIMITE_RADIO);

                    showToast(`Radio Kraken: ${playlistRadio.length} canciones parecidas`, "success");
                } else {
                    // Fallback a aleatorio
                    console.log("⚠️ No hay similares suficientes, modo aleatorio");
                    playlistRadio = generarRadioAleatorio(audios, LIMITE_RADIO);
                    showToast(`🎲 Radio Aleatoria: ${playlistRadio.length} canciones`, "info");
                }

            } catch (error) {
                console.error("Error obteniendo similares:", error);
                // Fallback a aleatorio
                playlistRadio = generarRadioAleatorio(audios, LIMITE_RADIO);
                showToast(`🎲 Radio Aleatoria: ${playlistRadio.length} canciones`, "info");
            }
        } else {
            // No hay canción actual válida, modo aleatorio
            playlistRadio = generarRadioAleatorio(audios, LIMITE_RADIO);
            showToast(`🎲 Radio Aleatoria: ${playlistRadio.length} canciones`, "info");
        }
    } else {
        // No hay cola, modo aleatorio
        playlistRadio = generarRadioAleatorio(audios, LIMITE_RADIO);
        showToast(`🎲 Radio Aleatoria: ${playlistRadio.length} canciones`, "info");
    }

    // 3. Asignamos la cola
    if (playlistRadio.length > 0) {
        playerQueue = playlistRadio;
        currentTrackIndex = 0;
        updateQueueUI();
        playTrack(playerQueue[0]);
        console.log(`✅ Cola lista con ${playlistRadio.length} canciones`);
    } else {
        showToast("❌ No se pudo generar la radio", "error");
    }
}

// Función auxiliar para generar radio aleatorio (fallback)
/**
 * `generarRadioAleatorio(audios, limite)`
 * Construye una lista aleatoria de pistas de audio como respaldo para el modo Radio.
 */
function generarRadioAleatorio(audios, limite) {
    let playlistRadio = [];
    let indicesUsados = new Set();

    const cantidadTotal = audios.length;
    const cantidadAUsar = Math.min(limite, cantidadTotal);

    while (playlistRadio.length < cantidadAUsar) {
        let r = Math.floor(Math.random() * cantidadTotal);
        if (!indicesUsados.has(r)) {
            indicesUsados.add(r);
            playlistRadio.push(audios[r]);
        }
    }

    return playlistRadio;
}

/**
 * `initVisualizer()`
 * Inicializa el contexto WebAudio (`AudioContext`, `AnalyserNode`) y los nodos de ganancia para el visualizador y crossfade.
 */
function initVisualizer() {
    if (isVisualizerInit) return;

    try {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        analyser = audioCtx.createAnalyser();

        gainNode1 = audioCtx.createGain();
        gainNode2 = audioCtx.createGain();

        source1 = audioCtx.createMediaElementSource(audioElement1);
        source2 = audioCtx.createMediaElementSource(audioElement2);

        source1.connect(gainNode1);
        source2.connect(gainNode2);

        gainNode1.connect(analyser);
        gainNode2.connect(analyser);

        analyser.connect(audioCtx.destination);
        analyser.fftSize = 256; // ← Más barras = más detalle

        canvas = document.getElementById("visualizer");
        canvasCtx = canvas.getContext("2d");

        // ✅ CONFIGURACIÓN HD: Ajustar al tamaño real del contenedor
        /**
         * `resizeCanvas()`
         * Ajusta las dimensiones del lienzo (`<canvas>`) del visualizador de frecuencias.
         */
        function resizeCanvas() {
            const rect = canvas.getBoundingClientRect();
            const dpr = window.devicePixelRatio || 1;

            canvas.width = rect.width * dpr;
            canvas.height = rect.height * dpr;

            canvasCtx.scale(dpr, dpr);
            canvas.style.width = rect.width + 'px';
            canvas.style.height = rect.height + 'px';
        }

        resizeCanvas();
        window.addEventListener('resize', resizeCanvas);

        isVisualizerInit = true;
        drawVisualizer();
    } catch (e) {
        console.log("Audio Context Error: " + e);
    }
}

/**
 * `drawVisualizer()`
 * Bucle `requestAnimationFrame` que dibuja las barras de espectro de audio en tiempo real.
 */
let _visualizerRafId = null;

function _isVisualizerIdle() {
    if (document.hidden) return true;
    const videoView = document.getElementById('view-player');
    if (videoView && !videoView.classList.contains('hidden')) return true;
    if (!audioElement || audioElement.paused || audioElement.ended) return true;
    return false;
}

function startVisualizerLoop() {
    if (!analyser || !isVisualizerInit || !canvas) return;
    if (_isVisualizerIdle()) return;
    if (_visualizerRafId !== null) return;
    drawVisualizer();
}
window.startVisualizerLoop = startVisualizerLoop;

document.addEventListener('visibilitychange', () => {
    if (!document.hidden) startVisualizerLoop();
});

function drawVisualizer() {
    _visualizerRafId = null;
    // Validaciones de seguridad
    if (!analyser) return;
    if (!isVisualizerInit || !canvas) return;
    if (_isVisualizerIdle()) return;

    // Bucle de animación (solo mientras reproduce audio visible)
    _visualizerRafId = requestAnimationFrame(drawVisualizer);

    // Obtener datos de frecuencia
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteFrequencyData(dataArray);

    // Dimensiones
    const width = canvas.width / (window.devicePixelRatio || 1);
    const height = canvas.height / (window.devicePixelRatio || 1);

    // Limpiar el canvas antes de dibujar el nuevo frame
    canvasCtx.clearRect(0, 0, width, height);

    // Configuración de las barras
    const barWidth = (width / bufferLength) * 2.5;
    let x = 0;

    // 🔥 EFECTO GLOW (NEÓN) ACTIVADO
    // Esto crea el halo brillante alrededor de las barras
    canvasCtx.shadowBlur = 30;       // Intensidad del brillo
    canvasCtx.shadowColor = '#10b981'; // Color del brillo (Esmeralda)

    for (let i = 0; i < bufferLength; i++) {
        // Calcular altura de la barra (usando toda la altura disponible)
        const barHeight = (dataArray[i] / 255) * height;

        // 🎨 GRADIENTE VORTEX (Luz Menta a Base Oscura)
        const gradient = canvasCtx.createLinearGradient(0, height - barHeight, 0, height);
        gradient.addColorStop(0, '#6ee7b7');   // Punta: Verde Menta (Muy brillante)
        gradient.addColorStop(0.5, '#10b981'); // Medio: Esmeralda Vívido
        gradient.addColorStop(1, '#064e3b');   // Base: Verde muy oscuro (casi negro)

        canvasCtx.fillStyle = gradient;

        // Dibujamos la barra con esquinas superiores redondeadas
        canvasCtx.beginPath();
        if (canvasCtx.roundRect) {
            canvasCtx.roundRect(x, height - barHeight, barWidth - 2, barHeight, [4, 4, 0, 0]);
        } else {
            // Fallback por si el navegador es muy viejo
            canvasCtx.rect(x, height - barHeight, barWidth - 2, barHeight);
        }
        canvasCtx.fill();

        x += barWidth;
    }

    // Limpiamos el shadowBlur al final por seguridad
    canvasCtx.shadowBlur = 0;
}

/**
 * `playContext()`
 * Inicia la reproducción de la vista, carpeta o filtro activo.
 */
function playContext() {
        let tracksToPlay = [];

        // 📂 CASO A: MODO CARPETAS
        if (currentView === 'folders') {
            const path = currentExplorerPath || '';
            if (path === '') {
                tracksToPlay = libData.files;
            } else {
                // Buscar archivos en la carpeta actual, ordenados por nombre
                tracksToPlay = libData.files
                    .filter(f => f.path.startsWith(path + '/'))
                    .sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true, sensitivity: 'base' }));
            }
        }
        // 🎤 CASO B: MODO ARTISTA
        else if (currentView === 'artist') {
            tracksToPlay = currentArtistTracks;
        }
        // 🎵 CASO C: MODO BIBLIOTECA
        else {
            tracksToPlay = getFilteredTracks();
        }

        // Ejecutar
        if (tracksToPlay.length > 0) {

            // 1. SI SON POCAS (MENOS DE 50): Carga normal rápida
            if (tracksToPlay.length <= 50) {
                playerQueue = tracksToPlay.slice();
                currentTrackIndex = 0;
                playMediaItem(playerQueue[0]);
                showToast(`Reproduciendo ${tracksToPlay.length} elementos`, "success");

            } else {
                // 2. MODO "EMBUDO" 🌪️ (Para listas grandes)
                // Cargamos solo las primeras 50 para que arranque AL INSTANTE
                const LOTE_INICIAL = 50;
                const lote = tracksToPlay.slice(0, LOTE_INICIAL);
                playerQueue = lote;

                currentTrackIndex = 0;
                playMediaItem(playerQueue[0]); // ¡La música suena YA!

                showToast(`Iniciando con ${LOTE_INICIAL} canciones...`, "success");

                // 3. CARGA SILENCIOSA: El resto se añade 1 segundo después
                console.log("🌪️ Modo Embudo activado. Cargando resto en segundo plano...");

                setTimeout(() => {
                    // Tomamos del 50 en adelante
                    const resto = tracksToPlay.slice(LOTE_INICIAL);
                    // Si mientras tanto se eligió otra música, esta lista ya no pinta nada
                    if (playerQueue !== lote) return;
                    resto.forEach(t => playerQueue.push(t));

                    console.log(`✅ Carga completa: ${playerQueue.length} canciones en cola.`);
                    showToast(`Cola completa: ${playerQueue.length} canciones cargadas`);

                    // Si tienes una función para actualizar la vista de la cola, llámala aquí
                    // if(typeof renderQueue === 'function') renderQueue();
                    updateQueueUI();
                }, 1000); // 1000ms = 1 segundo de respiro
            }

        } else {
            showToast("No hay nada para reproducir aquí", "warning");
        }
    }
    /** Convierte rutas en canciones con una sola pasada por la biblioteca. */
    function _tracksByPath(paths) {
        const wanted = new Set(paths || []);
        const found = new Map();
        (libData.files || []).forEach(f => { if (wanted.has(f.path)) found.set(f.path, f); });
        return (paths || []).map(p => found.get(p)).filter(Boolean);
    }
    /**
     * `playMix(id)`
     * Carga y reproduce un Smart Mix (Favoritos, Género, Artista o Década).
     */
    function playMix(id) {
        // --- NUEVO: Si tocan el botón de Radio, usamos el algoritmo nuevo ---
        if (id === 'smart_shuffle' && currentAudioSection !== 'nerd') {
            activarModoRadio();
            return;
        }
        // -------------------------------------------------------------------

        let mixFiles = [];
        // ... (el resto del código sigue igual)

        // --- CASO 1: ES FAVORITOS (NUEVO) ---
        // Este mix no viene del servidor, lo calculamos aquí
        if (id === 'smart_favorites' && !(sectionSmartMixes || []).some(m => m.id === id)) {
            mixFiles = libData.files.filter(f => f.rating === 1);

            if (mixFiles.length === 0) {
                // Opcional: una alerta si está vacío
                console.log("No hay favoritos aún");
                return;
            }
        }

        else {
            // Primero buscamos en mixes de sección; fallback a server mixes
            const mix = (sectionSmartMixes || []).find(m => m.id === id)
                || (libData.smart_mixes || []).find(m => m.id === id);

            if (mix) {
                // Tu lógica original para convertir rutas en objetos de canción
                mixFiles = _tracksByPath(mix.files);
            }
        }

        // --- REPRODUCIR ---
        if (mixFiles.length > 0) {
            playerQueue = mixFiles;
            currentTrackIndex = 0;
            document.querySelectorAll('#queue-count, #queue-count-mobile').forEach(badge => {
                badge.innerText = playerQueue.length;
                badge.classList.remove('hidden');
            });
            playMediaItem(playerQueue[0]);

        }
    }

    /**
     * `playCustomMix(id)`
     * Reproduce una lista personalizada de pistas con opción de orden aleatorio.
     */
    function playCustomMix(id) {
        const mix = customMixes[id];
        if (!mix) return;
        const mixFiles = _tracksByPath(mix.files);

        if (mixFiles.length > 0) {
            playerQueue = mixFiles;
            currentTrackIndex = 0;
            document.querySelectorAll('#queue-count, #queue-count-mobile').forEach(badge => {
                badge.innerText = playerQueue.length;
                badge.classList.remove('hidden');
            });
            playMediaItem(playerQueue[0]);
        }
    }

    /** Portada del mix no disponible: pasar a la siguiente candidata o dejar el fondo con icono. */
    window.krkNextMixCover = function (img) {
        const rest = String(img.dataset.fallbacks || '').split('|').filter(Boolean);
        const next = rest.shift();
        img.dataset.fallbacks = rest.join('|');
        if (next) img.src = next;
        else img.style.display = 'none';
    };

    /**
     * `renderHorizontalMixRow(rowEl, mixes)`
     * Renderiza una fila horizontal desplazable de tarjetas de Smart Mixes.
     */
    function renderHorizontalMixRow(rowEl, mixes) {
        if (!rowEl) return;
        rowEl.innerHTML = mixes.map(mix => {
            // Si la primera canción no tiene portada se prueban otras del mismo mix
            const urls = Array.from(new Set([mix.cover].concat(mix.files.slice(0, 6)).filter(Boolean)))
                .map(p => `/caratula/${p.split('/').map(s => encodeURIComponent(s)).join('/')}`);
            const coverUrl = urls[0] || '';
            const safeName = escapeHtml(mix.name);
            return `
<div onclick="playCustomMix('${mix.id}')" class="min-w-[180px] max-w-[200px] cursor-pointer transition hover:scale-[1.02]">
    <div class="relative aspect-square rounded-xl overflow-hidden bg-[#121212] border border-white/10 hover:border-emerald-500/40 shadow-lg">
        <div class="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-emerald-700/40 to-[#121212] text-white/25 text-4xl"><i class="fa-solid fa-music"></i></div>
        <img ${coverUrl ? `data-src="${coverUrl}"` : ''} data-fallbacks="${urls.slice(1).join('|')}" alt="" decoding="async" class="lazy-img absolute inset-0 w-full h-full object-cover ${coverUrl ? '' : 'hidden'}" onerror="krkNextMixCover(this)">
        <div class="absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-transparent z-10 pointer-events-none"></div>
        <div class="absolute bottom-0 left-0 right-0 p-3 z-10">
            <h4 class="text-sm font-bold text-white leading-tight drop-shadow-sm line-clamp-2">${safeName}</h4>
            <p class="text-[10px] text-emerald-400 font-bold mt-1">${mix.count} canciones</p>
        </div>
    </div>
</div>`;
        }).join('');
        if (typeof observeLazyImages === 'function') observeLazyImages(rowEl);
    }

    /**
     * `scrollMixRow(rowId, direction)`
     * Desplaza horizontalmente un carrusel de mixes.
     */
    function scrollMixRow(rowId, direction) {
        const row = document.getElementById(rowId);
        if (!row) return;
        const amount = Math.max(220, Math.floor(row.clientWidth * 0.7));
        row.scrollBy({ left: amount * direction, behavior: 'smooth' });
    }
    /** Muestra las flechas de los carruseles de mixes solo cuando hay contenido fuera de la vista. */
    function refreshMixRailArrows() {
        document.querySelectorAll('.krk-mix-rail').forEach(rail => {
            const row = rail.querySelector('[id$="-mixes-row"]');
            if (row) rail.classList.toggle('krk-no-overflow', row.scrollWidth <= row.clientWidth + 4);
        });
    }
    window.addEventListener('resize', () => { clearTimeout(window._krkRailTimer); window._krkRailTimer = setTimeout(refreshMixRailArrows, 150); });
    // --- LOGICA DE VIDEO ---
    /** Canciones entre las que está `file` según lo que se ve en pantalla (playlist, artista, carpeta o búsqueda). */
    function _audioContextQueue(file) {
        // Una cola de una sola canción activaría la Radio aleatoria al terminar.
        let contextTracks = [];
        try {
            if (typeof currentView !== 'undefined' && currentView === 'artist' && Array.isArray(currentArtistTracks) && currentArtistTracks.length > 1) {
                contextTracks = currentArtistTracks.filter(f => f && f.type === 'audio');
            } else if (typeof currentView !== 'undefined' && currentView === 'folders' && typeof currentExplorerPath !== 'undefined' && currentExplorerPath) {
                contextTracks = (libData.files || [])
                    .filter(f => f.type === 'audio' && f.path.startsWith(currentExplorerPath + '/'))
                    .sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true, sensitivity: 'base' }));
            } else if (typeof getFilteredTracks === 'function') {
                const filtered = getFilteredTracks().filter(f => f && f.type === 'audio');
                const idxInFiltered = filtered.findIndex(f => f.path === file.path);
                if (idxInFiltered !== -1 && filtered.length > 1) {
                    const startSlice = Math.max(0, idxInFiltered - 25);
                    contextTracks = filtered.slice(startSlice, startSlice + 100);
                }
            }
        } catch (_) {}

        if (contextTracks.length <= 1 && file.full_folder) {
            const sameFolder = (libData.files || [])
                .filter(f => f.type === 'audio' && f.full_folder === file.full_folder)
                .sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true, sensitivity: 'base' }));
            if (sameFolder.length > 1) contextTracks = sameFolder.slice(0, 100);
        }

        return contextTracks.length > 1 && contextTracks.some(f => f.path === file.path) ? contextTracks : [file];
    }

    /**
     * `playNow(path, resumeSeconds)`
     * Encola y reproduce inmediatamente un archivo de audio o abre el reproductor si es video.
     */
    function playNow(path, resumeSeconds) {
        window._consecutivePlayErrors = 0;
        const targetPath = (typeof path === 'string') ? path : (path?.dataset?.path || path?.dataset?.seriesPath || path?.dataset?.moviePath || '');
        path = (targetPath || '').replace(/\\/g, '/');
        if (selectionMode) { selectRow(path); return; }

        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            let file = libData.files.find(f => f.path === path);
            if (!file && path && path.endsWith('/')) {
                file = libData.files.find(f => f.path && f.path.startsWith(path) && f.type === 'video');
            }
            if (!file) {
                const allFiles = libData.files;
                for (let i = 0; i < allFiles.length; i++) {
                    if (allFiles[i].sample && allFiles[i].sample.path === path) {
                        file = allFiles[i];
                        break;
                    }
                }
            }

            const isVideoFile = (file && file.type === 'video') || (path && /\.(mp4|mkv|avi|webm|m4v|mov)$/i.test(path));
            const payloadFile = file || { path: path, title: path.split('/').pop(), type: isVideoFile ? 'video' : 'audio' };

            if (isVideoFile) {
                // SI ES VIDEO: No debe abrir el reproductor de música. Se silencia el audio local y se abre Cine Remote
                if (audioElement) {
                    audioElement.pause();
                    audioElement.removeAttribute('src');
                    audioElement.load();
                }
                const bar = document.getElementById('player-bar');
                if (bar) {
                    bar.classList.add('hidden');
                    bar.classList.remove('flex');
                }
                document.body.classList.remove('player-active');
                if (typeof sendFileToControlledDevice === 'function') {
                    sendFileToControlledDevice(payloadFile, remoteTarget);
                }
                remoteTarget.song = payloadFile.title;
                remoteTarget.artist = payloadFile.artist || payloadFile.folder || '';
                remoteTarget.path = payloadFile.path;
                remoteTarget.time = 0;
                remoteTarget.duration = payloadFile.duration || 0;
                remoteTarget.media_type = 'video';
                remoteTarget.is_playing = true;
                if (window.KRAKEN_CONTROL_TARGET && window.KRAKEN_CONTROL_TARGET !== remoteTarget) {
                    Object.assign(window.KRAKEN_CONTROL_TARGET, {
                        song: remoteTarget.song,
                        artist: remoteTarget.artist,
                        path: remoteTarget.path,
                        time: 0,
                        duration: remoteTarget.duration,
                        media_type: 'video',
                        is_playing: true
                    });
                }
                if (typeof showCineRemoteModal === 'function') {
                    showCineRemoteModal(payloadFile, remoteTarget);
                }
                return;
            }

            // SI ES AUDIO: viaja con las que le siguen, para que el otro aparato continúe solo.
            playerQueue = _audioContextQueue(payloadFile);
            currentTrackIndex = playerQueue.findIndex(f => f.path === payloadFile.path);
            if (typeof sendFileToControlledDevice === 'function') {
                sendFileToControlledDevice(payloadFile, remoteTarget);
            }

            // MODO ESPEJO: Reflejar de inmediato en la barra local de música
            if (audioElement) {
                audioElement.pause();
                audioElement.removeAttribute('src');
                audioElement.load();
            }
            actualizarInterfazPlayer(payloadFile);
            const bar = document.getElementById('player-bar');
            if (bar) {
                bar.classList.remove('hidden');
                bar.classList.add('flex');
            }
            document.body.classList.add('player-active');
            if (typeof updatePlayIcons === 'function') updatePlayIcons(true);
            remoteTarget.song = payloadFile.title;
            remoteTarget.artist = payloadFile.artist || '';
            remoteTarget.path = payloadFile.path;
            remoteTarget.time = 0;
            remoteTarget.duration = payloadFile.duration || 0;
            remoteTarget.media_type = 'audio';
            remoteTarget.is_playing = true;
            if (window.KRAKEN_CONTROL_TARGET && window.KRAKEN_CONTROL_TARGET !== remoteTarget) {
                Object.assign(window.KRAKEN_CONTROL_TARGET, {
                    song: remoteTarget.song,
                    artist: remoteTarget.artist,
                    path: remoteTarget.path,
                    time: 0,
                    duration: remoteTarget.duration,
                    media_type: 'audio',
                    is_playing: true
                });
            }
            if (typeof syncMirroredPlayerUI === 'function') syncMirroredPlayerUI(remoteTarget);
            return;
        }

        // Buscar archivo en libData
        let file = libData.files.find(f => f.path === path);

        // Fallback: si no encuentra exacto, buscar por prefijo (para entidades de búsqueda)
        if (!file && path && path.endsWith('/')) {
            file = libData.files.find(f => f.path && f.path.startsWith(path) && f.type === 'video');
        }
        // Fallback: buscar por sample (entidades de búsqueda con sample)
        if (!file) {
            const allFiles = libData.files;
            for (let i = 0; i < allFiles.length; i++) {
                if (allFiles[i].sample && allFiles[i].sample.path === path) {
                    file = allFiles[i];
                    break;
                }
            }
        }

        if (!file) return;

        window.krakenPendingResumeSeconds = Number(resumeSeconds || 0);

        // Si es video, creamos la cola de la carpeta completa
        if (file.type === 'video') {
            audioElement.pause();
            // Encontrar todos los videos en la misma carpeta que este archivo
            // (Usamos full_folder para asegurarnos que son del mismo nivel)
            const folderTracks = libData.files.filter(f => f.full_folder === file.full_folder && f.type === 'video');

            // Ordenar por nombre (para que cap 1 siga de cap 2)
            folderTracks.sort((a, b) => a.title.localeCompare(b.title, undefined, { numeric: true, sensitivity: 'base' }));

            const startIndex = folderTracks.findIndex(f => f.path === file.path);

            if (startIndex !== -1) {
                playerQueue = folderTracks;
                currentTrackIndex = startIndex;
                playVideoMode(playerQueue[currentTrackIndex]);
            } else {
                // Fallback
                playerQueue = [file];
                currentTrackIndex = 0;
                playVideoMode(file);
            }
        } else {
            playerQueue = _audioContextQueue(file);
            currentTrackIndex = playerQueue.findIndex(f => f.path === file.path);
            playTrack(file);
        }
    }

    /**
     * `enqueue(path)`
     * Añade una pista al final de la cola de reproducción actual (`playerQueue`).
     */
    function enqueue(path) {
        const file = libData.files.find(f => f.path === path);
        if (!file) return;

        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            if (typeof sendCommand === 'function') {
                const payload = JSON.stringify({
                    id: file.id || -1,
                    path: file.path,
                    title: file.title || '',
                    artist: file.artist || '',
                    type: file.type || 'audio',
                    cover: file.cover || ''
                });
                sendCommand(remoteTarget.session_id, `enqueue_media_${payload}`, { silent: true });
                const devName = typeof getDeviceDisplayName === 'function' ? getDeviceDisplayName(remoteTarget) : 'dispositivo remoto';
                showToast(`✅ "${file.title}" añadida a la cola de ${devName}`, 'success');
            }
            return;
        }

        // 🔒 Evitar duplicados
        const exists = playerQueue.some(track => track.path === path);
        if (exists) {
            showToast("⚠️ Ya está en la cola", "warning");
            return;
        }

        playerQueue.push(file);
        updateQueueUI();

        // ✅ AGREGAR ESTA LÍNEA (era el error de sintaxis):
        showToast(`✅ "${file.title}" añadida a la cola`, "success");

        if (audioElement.paused && playerQueue.length === 1) {
            currentTrackIndex = 0;
            playTrack(file);
        }
    }


    /**
     * `playTrack(file)`
     * Gestiona la carga de audio, crossfade entre pistas, MediaSession API y registro en historial.
     */
    // Motor dedicado para streams externos (Podcasts) sin WebAudio MediaElementSource para evitar silencio CORS
    let _podcastAudioEl = null;
    let _podcastRate = parseFloat(localStorage.getItem('kraken_podcast_rate') || '1') || 1.0;
    let _podcastSleepMinutes = 0;
    let _podcastSleepTimerId = null;
    let _lastPodcastSaveAt = 0;

    function _getPodcastAudioEl() {
        if (_podcastAudioEl) return _podcastAudioEl;
        _podcastAudioEl = document.createElement('audio');
        _podcastAudioEl.id = 'kraken-podcast-audio';
        _podcastAudioEl.preload = 'metadata';
        _podcastAudioEl.className = 'hidden';
        document.body.appendChild(_podcastAudioEl);
        if (typeof setupAudioElement === 'function') setupAudioElement(_podcastAudioEl);
        _podcastAudioEl.addEventListener('pause', () => _savePodcastProgressNow(false));
        return _podcastAudioEl;
    }

    function _savePodcastProgressNow(forceFinished = false) {
        const track = window._currentAudioTrackObj || (playerQueue[currentTrackIndex] || null);
        if (!track || !track.isPodcast || !track.episode_uid || !_podcastAudioEl) return;
        // El <audio> todavía es de otro episodio: no pisar el avance de este.
        if (_podcastAudioEl._krkUid !== track.episode_uid) return;
        const headers = Object.assign(
            { 'Content-Type': 'application/json' },
            (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {}
        );
        const prog = Number(_podcastAudioEl.currentTime || 0);
        const dur = Number.isFinite(_podcastAudioEl.duration) ? _podcastAudioEl.duration : Number(track.duration_seconds || 0);
        track.progress_seconds = prog;
        if (dur > 0) track.duration_seconds = dur;
        fetch('/api/podcasts/progress', {
            method: 'POST',
            headers,
            keepalive: Boolean(forceFinished),
            body: JSON.stringify({
                episode_uid: track.episode_uid,
                feed_url: track.feed_url || '',
                episode_title: track.title || '',
                audio_url: track.audio_url || '',
                artwork_url: track.cover || '',
                progress_seconds: prog,
                duration_seconds: dur,
                playback_rate: _podcastRate,
                is_finished: Boolean(forceFinished),
            }),
        }).catch(() => {});
    }

    window.seekPodcastRelative = function (deltaSec) {
        if (_getActiveRemoteTarget()) return krkSeekPlayback(krkPlaybackClock().cur + Number(deltaSec || 0));
        if (!audioElement) return;
        const dur = Number.isFinite(audioElement.duration) ? audioElement.duration : Infinity;
        audioElement.currentTime = Math.max(0, Math.min(dur, (audioElement.currentTime || 0) + Number(deltaSec || 0)));
        updateProgress();
        _savePodcastProgressNow(false);
    };

    window.cyclePodcastPlaybackRate = function () {
        const rates = [0.8, 1.0, 1.25, 1.5, 1.75, 2.0];
        const idx = rates.findIndex(r => Math.abs(r - _podcastRate) < 0.05);
        _podcastRate = rates[(idx + 1) % rates.length];
        localStorage.setItem('kraken_podcast_rate', String(_podcastRate));
        if (_podcastAudioEl && audioElement === _podcastAudioEl) {
            _podcastAudioEl.playbackRate = _podcastRate;
        }
        const btn = document.getElementById('fp-podcast-rate-btn');
        if (btn) btn.textContent = `${_podcastRate}x`;
        _savePodcastProgressNow(false);
    };

    window.cyclePodcastSleepTimer = function () {
        const opts = [0, 15, 30, 45, 60];
        const idx = opts.indexOf(_podcastSleepMinutes);
        _podcastSleepMinutes = opts[(idx + 1) % opts.length];
        if (_podcastSleepTimerId) {
            clearTimeout(_podcastSleepTimerId);
            _podcastSleepTimerId = null;
        }
        if (_podcastSleepMinutes > 0) {
            _podcastSleepTimerId = setTimeout(() => {
                if (audioElement && !audioElement.paused) {
                    audioElement.pause();
                    if (typeof updatePlayIcons === 'function') updatePlayIcons(false);
                }
                _podcastSleepMinutes = 0;
                const lbl = document.getElementById('fp-sleep-label');
                if (lbl) lbl.textContent = 'Off';
                showToast('🌙 Sleep Timer pausó la reproducción', 'info');
            }, _podcastSleepMinutes * 60000);
            showToast(`🌙 Sleep Timer: ${_podcastSleepMinutes} min`, 'info');
        } else {
            showToast('🌙 Sleep Timer desactivado', 'info');
        }
        const lbl = document.getElementById('fp-sleep-label');
        if (lbl) lbl.textContent = _podcastSleepMinutes > 0 ? `${_podcastSleepMinutes}m` : 'Off';
    };

    const KRAKEN_OFFLINE_PLAY_QUEUE_KEY = 'kraken_offline_play_queue_v1';
    let _flushingOfflinePlays = false;

    function _readOfflinePlayQueue() {
        try {
            const raw = localStorage.getItem(KRAKEN_OFFLINE_PLAY_QUEUE_KEY);
            const parsed = raw ? JSON.parse(raw) : [];
            return Array.isArray(parsed) ? parsed : [];
        } catch (_) {
            return [];
        }
    }

    function _writeOfflinePlayQueue(items) {
        try {
            if (!items || !items.length) localStorage.removeItem(KRAKEN_OFFLINE_PLAY_QUEUE_KEY);
            else localStorage.setItem(KRAKEN_OFFLINE_PLAY_QUEUE_KEY, JSON.stringify(items.slice(-500)));
        } catch (_) {}
    }

    function _enqueueOfflinePlay(path, sid) {
        if (!path) return;
        const queue = _readOfflinePlayQueue();
        queue.push({ path, sid: sid || '', ts: Date.now() });
        _writeOfflinePlayQueue(queue);
    }

    window.flushOfflinePlayQueue = async function () {
        if (_flushingOfflinePlays) return 0;
        if (!navigator.onLine) return 0;
        if (typeof window.isOfflineModeEnabled === 'function' && window.isOfflineModeEnabled()) return 0;
        let queue = _readOfflinePlayQueue();
        if (!queue.length) return 0;

        _flushingOfflinePlays = true;
        let sent = 0;
        const fallbackSid = (typeof MY_SESSION_ID !== 'undefined' && MY_SESSION_ID) ? MY_SESSION_ID : (localStorage.getItem('kraken_sid') || '');
        try {
            for (let i = 0; i < queue.length; i++) {
                const item = queue[i];
                if (!item || !item.path) {
                    sent++;
                    continue;
                }
                const res = await fetch('/log_play', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ path: item.path, sid: item.sid || fallbackSid })
                });
                if (!res.ok) break;
                sent++;
            }
            if (sent > 0) {
                _writeOfflinePlayQueue(queue.slice(sent));
            }
        } catch (_) {
            if (sent > 0) {
                _writeOfflinePlayQueue(queue.slice(sent));
            }
        } finally {
            _flushingOfflinePlays = false;
        }
        return sent;
    };

    if (!window._krakenOfflinePlayFlushBound) {
        window._krakenOfflinePlayFlushBound = true;
        window.addEventListener('online', () => {
            setTimeout(() => window.flushOfflinePlayQueue(), 1200);
        });
        document.addEventListener('change', (e) => {
            if (e.target && e.target.id === 'offline-pill-checkbox' && !e.target.checked) {
                setTimeout(() => window.flushOfflinePlayQueue(), 400);
            }
        });
        setTimeout(() => window.flushOfflinePlayQueue(), 3000);
    }

    function playTrack(file, isSilentRetry = false) {
        if (!file || (!file.path && !file.audio_url)) return;
        if (!isSilentRetry) window._audioRetryState = null;
        const playerBar = document.getElementById('player-bar');
        if (playerBar) {
            playerBar.style.opacity = '1';
            playerBar.style.pointerEvents = 'auto';
        }

        // Registrar pista anterior en el historial real de reproducción para el botón "Anterior"
        if (!Array.isArray(window.audioPlayHistory)) {
            window.audioPlayHistory = [];
        }
        if (window._currentAudioTrackObj && window._currentAudioTrackObj.path && window._currentAudioTrackObj.path !== file.path) {
            if (!window._skipHistoryPush) {
                const lastInHistory = window.audioPlayHistory[window.audioPlayHistory.length - 1];
                if (!lastInHistory || lastInHistory.path !== window._currentAudioTrackObj.path) {
                    window.audioPlayHistory.push(window._currentAudioTrackObj);
                    if (window.audioPlayHistory.length > 50) window.audioPlayHistory.shift();
                }
            }
        }
        window._skipHistoryPush = false;
        if (window._currentAudioTrackObj && window._currentAudioTrackObj !== file && _podcastAudioEl && !_podcastAudioEl.paused) {
            _savePodcastProgressNow(false);
        }
        window._currentAudioTrackObj = file;

        const _audSid = (typeof MY_SESSION_ID !== 'undefined' && MY_SESSION_ID) ? MY_SESSION_ID : (localStorage.getItem('kraken_sid') || '');
        if (!isSilentRetry && !file.isPodcast && file.path && !String(file.path).startsWith('party_ext://')) {
            const isOfflineNow = !navigator.onLine || (typeof window.isOfflineModeEnabled === 'function' && window.isOfflineModeEnabled());
            if (isOfflineNow) {
                _enqueueOfflinePlay(file.path, _audSid);
            } else {
                fetch('/log_play', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ path: file.path, sid: _audSid })
                }).then(res => {
                    if (!res || !res.ok) _enqueueOfflinePlay(file.path, _audSid);
                }).catch(() => {
                    _enqueueOfflinePlay(file.path, _audSid);
                });
            }
        }

        // Si esta canción proviene de la fila del Modo Fiesta, marcarla como en reproducción (consumida de la espera)
        if (file._partyItemId) {
            const consumedId = file._partyItemId;
            delete file._partyItemId;
            fetch('/api/party/mark-consumed', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ item_id: consumedId })
            }).then(() => {
                const pModal = document.getElementById('krk-party-host-modal');
                if (pModal && !pModal.classList.contains('hidden') && typeof renderPartyModalContent === 'function') {
                    fetch('/api/party/status').then(r => r.json()).then(renderPartyModalContent).catch(() => {});
                }
            }).catch(() => {});
        }

        const bar = document.getElementById('player-bar');
        const videoView = document.getElementById('view-player');

        if (file.type === 'video') {
            if (audioElement) {
                audioElement.pause();
                audioElement.removeAttribute('src');
                audioElement.load();
            }
            if (bar) {
                bar.classList.add('hidden');
                bar.classList.remove('flex');
            }
            document.body.classList.remove('player-active');

            playVideoMode(file);
            return; // 👈 salir aquí
        }

        // --- AUDIO ---
        if (videoView && !videoView.classList.contains('hidden')) {
            exitVideoMode();
        }
        if (bar) {
            bar.classList.remove('hidden');
            bar.classList.add('flex');
        }
        document.body.classList.add('player-active');

        actualizarInterfazPlayer(file);
        syncFullscreenPlayerMetadata(file);
        if (typeof window.loadLiveBarLyrics === 'function') {
            window.loadLiveBarLyrics(file);
        }

        // --- PODCAST STREAMING EXTERNO (aislado de WebAudio CORS) ---
        if (file.isPodcast && file.audio_url) {
            if (audioElement1 && !audioElement1.paused) audioElement1.pause();
            if (audioElement2 && !audioElement2.paused) audioElement2.pause();
            const podEl = _getPodcastAudioEl();
            const volSaved = parseFloat(localStorage.getItem('vortex_vol') || '1');
            podEl.volume = Number.isFinite(volSaved) ? volSaved : 1;
            podEl._krkUid = '';
            podEl.pause();
            podEl.src = file.audio_url;
            if (Number(file.playback_rate || 0) > 0) _podcastRate = Number(file.playback_rate);
            podEl.playbackRate = _podcastRate;
            const resumeAt = Math.max(0, Number(file.progress_seconds || 0));
            const applyResume = () => {
                if (resumeAt > 2 && (!Number.isFinite(podEl.duration) || resumeAt < podEl.duration - 5)) {
                    podEl.currentTime = resumeAt;
                }
                podEl.playbackRate = _podcastRate;
                if (window._currentAudioTrackObj === file) podEl._krkUid = file.episode_uid || '';
            };
            podEl.addEventListener('loadedmetadata', applyResume, { once: true });
            audioElement = podEl;
            podEl.play().then(() => {
                updateQueueUI();
                syncPlayerUI();
                if (typeof updatePlayIcons === 'function') updatePlayIcons(true);
                const modal = document.getElementById('fullscreen-player');
                if (modal && !modal.classList.contains('hidden')) {
                    syncFullscreenPlayerMetadata(file);
                }
            }).catch(e => {
                console.warn("Error iniciando podcast stream:", e);
                if (typeof showToast === 'function') showToast('Toca Play para iniciar el episodio', 'info');
                if (typeof updatePlayIcons === 'function') updatePlayIcons(false);
            });
            return;
        }

        if (_podcastAudioEl && !_podcastAudioEl.paused) _podcastAudioEl.pause();

        const _audTok = (window.krakenAuth && typeof window.krakenAuth.getToken === 'function')
            ? window.krakenAuth.getToken()
            : localStorage.getItem('kraken_auth_token');
        let targetSrc = '';
        if (file && file.stream_url) {
            const sep = String(file.stream_url).includes('?') ? '&' : '?';
            targetSrc = file.stream_url + (_audTok ? `${sep}token=${encodeURIComponent(_audTok)}` : '');
        } else if (String(file.path || '').startsWith('party_ext://')) {
            const _ytId = file.yt_id || String(file.path).slice('party_ext://'.length);
            targetSrc = '/api/party/cache-stream/' + encodeURIComponent(_ytId);
        } else {
            const offlineActive = (typeof isOfflineModeEnabled === 'function' && isOfflineModeEnabled());
            const bypassLocalForOnlineRetry = Boolean(isSilentRetry && !offlineActive);
            let localLoopbackUrl = '';
            if (!bypassLocalForOnlineRetry) {
                const nativeBr = window.KrakenMobile || (window.KRAKEN_MOBILE_APP ? window.KrakenTV : null);
                if (nativeBr && typeof nativeBr.getLocalPlaybackUrl === 'function') {
                    try {
                        localLoopbackUrl = String(nativeBr.getLocalPlaybackUrl(String(file.path || '')) || '');
                    } catch (_) {}
                }
            }
            if (localLoopbackUrl && localLoopbackUrl.startsWith('http://127.0.0.1:')) {
                targetSrc = localLoopbackUrl;
            } else {
                const audioQualityMode = (typeof window.getKrakenAudioQuality === 'function')
                    ? window.getKrakenAudioQuality()
                    : 'original';
                if (!offlineActive && audioQualityMode && audioQualityMode !== 'original') {
                    targetSrc = '/api/audio/stream?path=' + encodeURIComponent(file.path)
                        + '&quality=' + encodeURIComponent(audioQualityMode)
                        + (_audTok ? '&token=' + encodeURIComponent(_audTok) : '');
                } else {
                    const parts = file.path.split('/');
                    const safePath = parts.map(p => encodeURIComponent(p)).join('/');
                    targetSrc = '/descargas/' + safePath + (_audTok ? '?token=' + encodeURIComponent(_audTok) : '');
                }
                if (bypassLocalForOnlineRetry && targetSrc) {
                    targetSrc += (targetSrc.includes('?') ? '&' : '?') + '_retry=1';
                }
            }
        }

        // Cancelar cualquier timeout pendiente de crossfade para no apagar el reproductor activo
        if (window._crossfadeCleanupTimer) {
            clearTimeout(window._crossfadeCleanupTimer);
            window._crossfadeCleanupTimer = null;
        }
        window.isCrossfading = false;

        if (isVisualizerInit && audioCtx && audioCtx.state === 'suspended') {
            audioCtx.resume().catch(() => {});
        }

        // --- CROSSFADE LOGIC ---
        const nextIsAudio2 = (activeAudioIndex === 1);
        let nextAudio = nextIsAudio2 ? audioElement2 : audioElement1;
        let currAudio = nextIsAudio2 ? audioElement1 : audioElement2;
        const getNextGain = () => (nextIsAudio2 ? gainNode2 : gainNode1);
        const getCurrGain = () => (nextIsAudio2 ? gainNode1 : gainNode2);

        let isPlaying = Boolean(!currAudio.paused && !currAudio.ended && currAudio.currentTime > 0 && currAudio.getAttribute('src'));

        // FIX: Update active pointers immediately so UI events are accurately caught
        audioElement = nextAudio;
        activeAudioIndex = nextIsAudio2 ? 2 : 1;

        // Asegurar que la ganancia de salida no quede en 0 tras un crossfade interrumpido
        if (isVisualizerInit && audioCtx) {
            const now = audioCtx.currentTime;
            const liveNextGain = getNextGain();
            const liveCurrGain = getCurrGain();
            if (liveNextGain && liveNextGain.gain) liveNextGain.gain.cancelScheduledValues(now);
            if (liveCurrGain && liveCurrGain.gain) liveCurrGain.gain.cancelScheduledValues(now);
            if (isPlaying) {
                if (liveNextGain && liveNextGain.gain) liveNextGain.gain.setValueAtTime(0.01, now);
            } else {
                if (liveNextGain && liveNextGain.gain) liveNextGain.gain.setValueAtTime(1, now);
                if (liveCurrGain && liveCurrGain.gain) liveCurrGain.gain.setValueAtTime(0, now);
            }
        }

        const myPlaySeq = (window._playTrackSeq = (window._playTrackSeq || 0) + 1);
        if (window._audioStallWatchdog) {
            clearTimeout(window._audioStallWatchdog);
            window._audioStallWatchdog = null;
        }
        nextAudio.pause();
        nextAudio.src = targetSrc;
        nextAudio.load();

        const clearStallWatchdog = () => {
            if (window._audioStallWatchdog) {
                clearTimeout(window._audioStallWatchdog);
                window._audioStallWatchdog = null;
            }
            nextAudio.removeEventListener('playing', clearStallWatchdog);
            nextAudio.removeEventListener('canplay', clearStallWatchdog);
            nextAudio.removeEventListener('error', clearStallWatchdog);
        };
        nextAudio.addEventListener('playing', clearStallWatchdog, { once: true });
        nextAudio.addEventListener('canplay', clearStallWatchdog, { once: true });
        nextAudio.addEventListener('error', clearStallWatchdog, { once: true });
        window._audioStallWatchdog = setTimeout(() => {
            clearStallWatchdog();
            if (myPlaySeq !== window._playTrackSeq) return;
            if (nextAudio !== audioElement) return;
            if (!nextAudio.paused && nextAudio.readyState < 2 && (nextAudio.currentTime || 0) === 0) {
                const preResetState = {
                    readyState: nextAudio.readyState,
                    networkState: nextAudio.networkState,
                    paused: nextAudio.paused,
                    currentTime: nextAudio.currentTime || 0,
                    src: String(nextAudio.currentSrc || nextAudio.src || '').split('?')[0]
                };
                try {
                    nextAudio.pause();
                    nextAudio.removeAttribute('src');
                    nextAudio.load();
                } catch (_) {}
                if (typeof window._handleAudioPlaybackFailure === 'function') {
                    window._handleAudioPlaybackFailure(myPlaySeq, file, () => playTrack(file, true), { name: 'StallTimeout', preResetState });
                }
            }
        }, 7000);

        const playPromise = nextAudio.play();
        if (playPromise !== undefined) {
            playPromise.then(() => {
                if (myPlaySeq !== window._playTrackSeq) return;
                window._consecutivePlayErrors = 0;
                window._audioRetryState = null;
                const liveNextGain = getNextGain();
                const liveCurrGain = getCurrGain();
                if (isVisualizerInit && audioCtx && isPlaying && liveNextGain && liveNextGain.gain && liveCurrGain && liveCurrGain.gain) {
                    let fadeTime = 2.5; // segundos de crossfade suave
                    let now = audioCtx.currentTime;

                    liveCurrGain.gain.cancelScheduledValues(now);
                    liveCurrGain.gain.setValueAtTime(Math.max(0.01, liveCurrGain.gain.value || 1), now);
                    liveCurrGain.gain.linearRampToValueAtTime(0, now + fadeTime);

                    liveNextGain.gain.cancelScheduledValues(now);
                    liveNextGain.gain.setValueAtTime(0.01, now);
                    liveNextGain.gain.linearRampToValueAtTime(1, now + fadeTime);

                    window._crossfadeCleanupTimer = setTimeout(() => {
                        if (currAudio !== audioElement) {
                            currAudio.pause();
                            currAudio.removeAttribute('src');
                            currAudio.load();
                        }
                    }, fadeTime * 1000);
                } else {
                    if (isVisualizerInit && audioCtx && liveNextGain && liveNextGain.gain) {
                        const now = audioCtx.currentTime;
                        liveNextGain.gain.cancelScheduledValues(now);
                        liveNextGain.gain.setValueAtTime(1, now);
                    }
                    if (currAudio !== audioElement) {
                        currAudio.pause();
                        currAudio.removeAttribute('src');
                        currAudio.load();
                    }
                }

                updateQueueUI();
                syncPlayerUI();
                if (typeof updatePlayIcons === 'function') updatePlayIcons(true);
                if (typeof startVisualizerLoop === 'function') startVisualizerLoop();

                const modal = document.getElementById('fullscreen-player');
                if (modal && !modal.classList.contains('hidden')) {
                    syncFullscreenPlayerMetadata(file);
                }

                // Auto-update lyrics panel if open
                const lyricsOverlay = document.getElementById('lyrics-overlay');
                if (lyricsOverlay) {
                    refreshLyricsPanel(file);
                }
            }).catch(e => {
                if (myPlaySeq !== window._playTrackSeq) return;
                if (window._lastAudioErrorSeq === myPlaySeq) return;
                if (e && e.name !== 'AbortError' && e.name !== 'NotAllowedError') {
                    window._handleAudioPlaybackFailure(myPlaySeq, file, () => playTrack(file, true), e);
                }
                console.warn("Reintentando reproducción directa tras bloqueo/interrupción:", e);
                if (currAudio && currAudio !== audioElement) {
                    currAudio.pause();
                    currAudio.removeAttribute('src');
                    currAudio.load();
                }
                const liveNextGainCatch = getNextGain();
                if (isVisualizerInit && audioCtx && liveNextGainCatch && liveNextGainCatch.gain) {
                    const now = audioCtx.currentTime;
                    liveNextGainCatch.gain.cancelScheduledValues(now);
                    liveNextGainCatch.gain.setValueAtTime(1, now);
                }
                updateQueueUI();
                syncPlayerUI();
                if (typeof updatePlayIcons === 'function') updatePlayIcons(!nextAudio.paused);
                syncFullscreenPlayerMetadata(file);
            });
        }
    }
    const _AUDIO_QUALITY_MODES = ['original', 'normal', 'saver', 'ultra'];
    const _AUDIO_QUALITY_LABELS = {
        original: 'Original',
        normal: 'NORMAL · 160k',
        saver: 'AHORRO · 96k',
        ultra: 'AHORRO · 64k',
    };

    window.getKrakenAudioQuality = function () {
        try {
            const v = String(localStorage.getItem('kraken_audio_quality') || 'original').trim().toLowerCase();
            return _AUDIO_QUALITY_MODES.includes(v) ? v : 'original';
        } catch (_) {
            return 'original';
        }
    };

    window.setKrakenAudioQuality = function (mode, opts = {}) {
        const next = _AUDIO_QUALITY_MODES.includes(String(mode || '').toLowerCase())
            ? String(mode).toLowerCase()
            : 'original';
        try { localStorage.setItem('kraken_audio_quality', next); } catch (_) {}
        const nbQ = window.KrakenMobile || window.KrakenTV;
        if (nbQ && typeof nbQ.syncNativeQualityPrefs === 'function') {
            try { nbQ.syncNativeQualityPrefs(localStorage.getItem('kraken_video_quality') || 'original', next); } catch (_) {}
        }
        const sel = document.getElementById('pref-audio-quality');
        if (sel && sel.value !== next) sel.value = next;
        const activeFile = (typeof getCurrentTrack === 'function' ? getCurrentTrack() : null)
            || (Array.isArray(window.playerQueue) && typeof window.currentTrackIndex === 'number' ? window.playerQueue[window.currentTrackIndex] : null)
            || window.currentTrack;
        if (activeFile) _applyPlayerQualityElements(activeFile);

        if (!opts.silent && typeof showToast === 'function') {
            showToast(`🎧 Calidad de audio: ${_AUDIO_QUALITY_LABELS[next] || next}`, 'info');
        }

        // Si hay una canción online sonando, recargarla en la misma posición con el nuevo bitrate
        if (!opts.noReload && activeFile && activeFile.type !== 'video' && activeFile.path && !String(activeFile.path).startsWith('party_ext://')) {
            const curSrc = String(audioElement?.currentSrc || audioElement?.src || '');
            const offlineActive = (typeof isOfflineModeEnabled === 'function' && isOfflineModeEnabled());
            if (!offlineActive && !curSrc.startsWith('http://127.0.0.1:')) {
                const pos = Number(audioElement?.currentTime || 0);
                const wasPaused = Boolean(audioElement?.paused);
                const _tok = (window.krakenAuth && typeof window.krakenAuth.getToken === 'function')
                    ? window.krakenAuth.getToken()
                    : localStorage.getItem('kraken_auth_token');
                let newSrc = '';
                if (next !== 'original') {
                    newSrc = '/api/audio/stream?path=' + encodeURIComponent(activeFile.path)
                        + '&quality=' + encodeURIComponent(next)
                        + (_tok ? '&token=' + encodeURIComponent(_tok) : '');
                } else {
                    const safePath = activeFile.path.split('/').map(p => encodeURIComponent(p)).join('/');
                    newSrc = '/descargas/' + safePath + (_tok ? '?token=' + encodeURIComponent(_tok) : '');
                }
                if (audioElement && newSrc && curSrc !== newSrc) {
                    const onMeta = () => {
                        try {
                            if (pos > 0.5 && (!audioElement.duration || pos < audioElement.duration - 1)) {
                                audioElement.currentTime = pos;
                            }
                        } catch (_) {}
                        if (!wasPaused) audioElement.play().catch(() => {});
                    };
                    audioElement.addEventListener('loadedmetadata', onMeta, { once: true });
                    audioElement.src = newSrc;
                    audioElement.load();
                }
            }
        }
        return next;
    };

    function _applyPlayerQualityElements(file) {
        if (file && String(file.path || '').startsWith('party_ext://')) {
            ['player-quality-desktop', 'fp-quality'].forEach(id => {
                const el = document.getElementById(id);
                if (!el) return;
                el.textContent = 'WEB';
                el.classList.remove('hidden');
            });
            return;
        }
        const els = [
            document.getElementById('player-quality-desktop'),
            document.getElementById('fp-quality')
        ].filter(Boolean);
        if (!els.length) return;

        if (!file || file.type === 'video' || !file.path) {
            els.forEach(el => {
                el.textContent = '';
                el.classList.add('hidden');
            });
            return;
        }

        const qMode = window.getKrakenAudioQuality();
        const offlineActive = (typeof isOfflineModeEnabled === 'function' && isOfflineModeEnabled());
        const isLoopback = String(audioElement?.currentSrc || audioElement?.src || '').startsWith('http://127.0.0.1:');
        const saverActive = !offlineActive && !isLoopback && qMode !== 'original';

        const kbps = Number(file.bitrate_kbps || 0) || (file.bit_rate ? Math.round(Number(file.bit_rate) / 1000) : 0);
        const extRaw = String(file.file_format || file.audio_codec || (file.path || '').split('.').pop() || '').trim().toUpperCase();
        const isLossless = ['FLAC', 'WAV', 'PCM', 'ALAC'].includes(extRaw);

        let colorCls = 'bg-white/10 border-white/15 text-zinc-200';
        if (saverActive) {
            colorCls = qMode === 'ultra'
                ? 'bg-orange-500/20 border-orange-500/40 text-orange-300'
                : 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300';
        } else if (isLossless || kbps >= 256) {
            colorCls = 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300';
        } else if (kbps >= 160) {
            colorCls = 'bg-teal-500/15 border-teal-500/30 text-teal-300';
        } else if (kbps > 0) {
            colorCls = 'bg-amber-500/15 border-amber-500/30 text-amber-300';
        }

        const text = saverActive
            ? (_AUDIO_QUALITY_LABELS[qMode] || qMode.toUpperCase())
            : (kbps > 0 ? (extRaw ? `${extRaw} · ${kbps} kbps` : `${kbps} kbps`) : extRaw);

        els.forEach(el => {
            if (!text) {
                el.textContent = '';
                el.classList.add('hidden');
                return;
            }
            const isFp = el.id === 'fp-quality';
            el.className = isFp
                ? `mt-1.5 inline-flex items-center px-2.5 py-0.5 rounded-full border text-[11px] font-mono font-bold ${colorCls}`
                : `shrink-0 px-1.5 py-0.5 rounded border text-[9px] font-mono font-bold ${colorCls}`;
            el.textContent = text;
            el.classList.remove('hidden');
        });
    }

    function _updatePlayerAudioQualityBadge(file) {
        window._activeAudioQualityPath = file && file.path ? file.path : '';
        _applyPlayerQualityElements(file);

        if (!file || file.type === 'video' || !file.path || String(file.path).startsWith('party_ext://')) return;
        const kbps = Number(file.bitrate_kbps || 0) || (file.bit_rate ? Math.round(Number(file.bit_rate) / 1000) : 0);
        if (kbps > 0 || file._qualityFetchAttempted) return;
        file._qualityFetchAttempted = true;

        const targetPath = file.path;
        fetch('/api/audio/quality?path=' + encodeURIComponent(targetPath))
            .then(r => r.ok ? r.json() : null)
            .then(d => {
                if (!d || !d.ok) return;
                if (d.bit_rate) file.bit_rate = d.bit_rate;
                if (d.bitrate_kbps) file.bitrate_kbps = d.bitrate_kbps;
                if (d.file_format) file.file_format = d.file_format;
                if (d.audio_codec) file.audio_codec = d.audio_codec;
                if (window.libData && Array.isArray(window.libData.files)) {
                    const hit = window.libData.files.find(it => it.path === targetPath);
                    if (hit) {
                        hit.bit_rate = file.bit_rate;
                        hit.bitrate_kbps = file.bitrate_kbps;
                        hit.file_format = file.file_format;
                        hit.audio_codec = file.audio_codec;
                    }
                }
                if (window._activeAudioQualityPath === targetPath) {
                    _applyPlayerQualityElements(file);
                }
            })
            .catch(() => {});
    }

    let _lastMediaSessionPosAt = 0;

    function _syncMediaSessionPosition(force = false) {
        if (!('mediaSession' in navigator) || typeof navigator.mediaSession.setPositionState !== 'function') return;
        const now = Date.now();
        if (!force && (now - _lastMediaSessionPosAt) < 2000) return;
        if (!audioElement) return;
        const { dur, cur: pos } = krkPlaybackClock();
        if (!Number.isFinite(dur) || dur <= 0 || !Number.isFinite(pos) || pos < 0) return;
        _lastMediaSessionPosAt = now;
        try {
            navigator.mediaSession.setPositionState({
                duration: dur,
                playbackRate: Number(audioElement.playbackRate || 1) || 1,
                position: Math.min(dur, Math.max(0, pos))
            });
        } catch (_) { }
    }

    function _applyMediaSessionMetadata(file, coverUrl) {
        if (!('mediaSession' in navigator) || typeof MediaMetadata === 'undefined' || !file) return;
        let absArt = '';
        try {
            const target = coverUrl || '/assets/kraken-512.png';
            absArt = new URL(target, window.location.origin).href;
        } catch (_) {
            absArt = coverUrl || '';
        }
        try {
            navigator.mediaSession.metadata = new MediaMetadata({
                title: file.title || 'Sin título',
                artist: file.artist || 'Kraken Media Server',
                album: file.album || '',
                artwork: absArt ? [
                    { src: absArt, sizes: '96x96' },
                    { src: absArt, sizes: '192x192' },
                    { src: absArt, sizes: '256x256' },
                    { src: absArt, sizes: '512x512' }
                ] : []
            });
        } catch (_) { }
    }

    /**
     * `actualizarInterfazPlayer(file)`
     * Sincroniza carátula, título, artista y estado de favorito en las barras del reproductor.
     */
    function actualizarInterfazPlayer(file) {
        const covers = ['player-cover', 'player-cover-desktop'];
        const titles = ['player-title', 'player-title-desktop'];
        const artists = ['player-artist', 'player-artist-desktop'];

        const safeCover = file && file.path
            ? file.path.split('/').map(p => encodeURIComponent(p)).join('/')
            : '';
        const rawCover = (file && (file.cover || file.artwork_url)) ? String(file.cover || file.artwork_url) : '';
        const coverRel = rawCover
            ? ((/^https?:\/\//i.test(rawCover) || rawCover.startsWith('/')) ? rawCover : `/caratula/${rawCover}`)
            : (safeCover && !String(file.path || '').startsWith('party_ext://') ? `/caratula/${safeCover}` : '/assets/kraken-512.png');
        window._lastActiveCoverUrl = coverRel;

        // Alternar acciones rápidas entre Música vs Podcast en mini-player 1 fila
        const mobMusicAct = document.getElementById('mobile-mini-music-actions');
        const mobPodAct = document.getElementById('mobile-mini-podcast-actions');
        const isPod = Boolean(file && file.isPodcast);
        if (mobMusicAct) mobMusicAct.classList.toggle('hidden', isPod);
        if (mobPodAct) mobPodAct.classList.toggle('hidden', !isPod);
        let fallbackAppliedToSession = false;

        covers.forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                el.style.display = 'block';
                // Cargar inmediatamente (no lazy, es el player activo)
                el.src = coverRel;

                // Fallback si falla
                el.onerror = () => {
                    if (!el.src.endsWith('/assets/kraken-512.png')) el.src = '/assets/kraken-512.png';
                    else el.style.display = 'none';
                    if (!fallbackAppliedToSession) {
                        fallbackAppliedToSession = true;
                        _applyMediaSessionMetadata(file, '/assets/kraken-512.png');
                    }
                };
            }
        });

        titles.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.innerText = file.title;
        });

        artists.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.innerText = file.album ? `${file.artist} • ${file.album}` : file.artist;
        });

        _updatePlayerAudioQualityBadge(file);

        updateHeartButton(file.rating === 1);

        if ('mediaSession' in navigator) {
            _applyMediaSessionMetadata(file, coverRel);
            const _bindMs = (action, fn) => {
                try { navigator.mediaSession.setActionHandler(action, fn); } catch (_) { }
            };
            _bindMs('play', () => {
                if (!krkPlaybackClock().playing) togglePlay();
            });
            _bindMs('pause', () => {
                if (krkPlaybackClock().playing) togglePlay();
            });
            _bindMs('previoustrack', playPrevious);
            _bindMs('nexttrack', playNext);
            _bindMs('seekto', (details) => {
                if (!details || !Number.isFinite(details.seekTime)) return;
                const { dur } = krkPlaybackClock();
                krkSeekPlayback(dur > 0 ? Math.min(dur, details.seekTime) : details.seekTime);
                _syncMediaSessionPosition(true);
            });
            _bindMs('seekbackward', (details) => {
                krkSeekPlayback(krkPlaybackClock().cur - (Number(details && details.seekOffset) || 10));
                _syncMediaSessionPosition(true);
            });
            _bindMs('seekforward', (details) => {
                const { cur, dur } = krkPlaybackClock();
                krkSeekPlayback(Math.min(dur || Infinity, cur + (Number(details && details.seekOffset) || 10)));
                _syncMediaSessionPosition(true);
            });
            _syncMediaSessionPosition(true);
        }

    }

/**
 * `toggleShuffle()`
 * Activa o desactiva el modo aleatorio en la cola de reproducción.
 */
function toggleShuffle() {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget && typeof sendCommand === 'function') {
            sendCommand(remoteTarget.session_id, 'toggle_shuffle', { silent: true });
            krkSetRemoteMode(remoteTarget, { shuffle: !krkRemoteModes(remoteTarget).shuffle });
        } else {
            isShuffleOn = !isShuffleOn;
        }
        syncPlayerUI();
    }
    /**
     * `updateQueueUI()`
     * Renderiza la lista de pistas de la cola de reproducción en `#queue-panel`.
     */
    function updateQueueUI() {
        const list = document.getElementById('queue-list');
        if (!list) return;

        // ✅ ACTUALIZAR TODOS LOS CONTADORES (móvil Y desktop)
        const countBadges = document.querySelectorAll('#queue-count, #queue-count-mobile');
        countBadges.forEach(badge => {
            if (playerQueue.length > 0) {
                badge.innerText = playerQueue.length;
                badge.classList.remove('hidden');
            } else {
                badge.classList.add('hidden');
            }
        });

        if (playerQueue.length === 0) {
            list.innerHTML = `
    <div class="h-full flex flex-col items-center justify-center text-emerald-600 opacity-50">
        <i class="fa-solid fa-layer-group text-3xl mb-2"></i>
        <p class="text-xs mt-2">Cola vacía</p>
    </div>`;
            return;
        }

        const esc = typeof escapeHtml === 'function' ? escapeHtml : (s) => String(s ?? '');
        const remoteQueue = Boolean(_getActiveRemoteTarget());
        list.innerHTML = playerQueue.map((track, i) => {
            const isPlaying = i === currentTrackIndex;
            const playingClass = isPlaying ? 'playing' : '';

            let imgHtml = '';
            let subText = '';

            if (track.type === 'video') {
                imgHtml = `
        <div class="queue-img-container flex items-center justify-center bg-emerald-800">
            <i class="fa-solid fa-film text-emerald-500 text-lg"></i>
        </div>`;
                subText = `<div class="text-[9px] text-emerald-500 truncate">${esc(track.folder || 'Video')}</div>`;
            } else {
                const safePath = track.path.split('/').map(p => encodeURIComponent(p)).join('/');
                const _isExtCover = String(track.path || '').startsWith('party_ext://') || /^(https?:)?\//.test(String(track.cover || ''));
                const _qCover = _isExtCover ? (track.cover || '/assets/kraken-512.png') : `/caratula/${safePath}`;
                imgHtml = `
        <div class="queue-img-container relative">
            <img src="${esc(_qCover)}" loading="lazy" decoding="async"
                 class="queue-img"
                 onerror="this.style.display='none'; this.parentElement.classList.add('bg-emerald-800');">
            <div class="absolute inset-0 hidden items-center justify-center bg-emerald-800">
                <i class="fa-solid fa-music text-white/50 text-xs"></i>
            </div>
        </div>`;
                const partyTag = track._isPartyTrack ? ` <span class="text-amber-400 font-bold">· 🎉 ${esc(track._partyGuestName || 'Invitado')} (🔥${Number(track._partyVotes || 1)})</span>` : '';
                subText = `<div class="text-[9px] text-emerald-400 truncate">${esc(track.artist)}${partyTag}</div>`;
            }

            return `
    <div class="queue-item ${playingClass}" data-index="${i}">
        <div class="flex items-center gap-2 flex-1 min-w-0 cursor-pointer" onclick="jumpToTrack(${i})">
            ${imgHtml}
            <div class="queue-info min-w-0">
                <div class="queue-title truncate text-xs font-bold text-white">${esc(track.title)}</div>
                ${subText}
            </div>
        </div>
        ${remoteQueue ? '' : `<button onclick="event.stopPropagation(); removeFromQueue(${i})"
                class="text-emerald-400 hover:text-red-500 shrink-0 px-2">
            <i class="fa-solid fa-xmark text-xs"></i>
        </button>`}
    </div>`;
        }).join('');

        // La cola de otro aparato se ve y se puede saltar en ella, pero se reordena allá.
        if (remoteQueue) return;
        // 🎯 DRAG & DROP (tu código original sigue igual)
        const queueItems = list.querySelectorAll('.queue-item');
        queueItems.forEach((item, index) => {
            item.draggable = true;
            item.style.cursor = 'grab';

            item.addEventListener('dragstart', (e) => {
                e.dataTransfer.effectAllowed = 'move';
                e.dataTransfer.setData('text/plain', index);
                item.style.opacity = '0.5';
                item.style.cursor = 'grabbing';
            });

            item.addEventListener('dragend', () => {
                item.style.opacity = '1';
                item.style.cursor = 'grab';
            });

            item.addEventListener('dragover', (e) => {
                e.preventDefault();
                e.dataTransfer.dropEffect = 'move';
            });

            item.addEventListener('drop', (e) => {
                e.preventDefault();
                const fromIndex = parseInt(e.dataTransfer.getData('text/plain'));
                const toIndex = index;

                if (fromIndex === toIndex) return;

                const [moved] = playerQueue.splice(fromIndex, 1);
                playerQueue.splice(toIndex, 0, moved);

                if (currentTrackIndex === fromIndex) {
                    currentTrackIndex = toIndex;
                } else if (fromIndex < currentTrackIndex && toIndex >= currentTrackIndex) {
                    currentTrackIndex--;
                } else if (fromIndex > currentTrackIndex && toIndex <= currentTrackIndex) {
                    currentTrackIndex++;
                }

                updateQueueUI();
            });
        });
    }
    /**
     * `togglePlay()`
     * Alterna entre reproducción y pausa del motor de audio activo.
     */
    function togglePlay() {
        const playerBar = document.getElementById('player-bar');
        if (playerBar) {
            playerBar.style.opacity = '1';
            playerBar.style.pointerEvents = 'auto';
        }
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget && !remoteTarget.path) {
            const track = playerQueue[currentTrackIndex];
            if (track) playMediaItem(track);
            else showToast('Elige una canción para reproducirla ahí', 'info');
            return;
        }
        if (remoteTarget) {
            const isPaused = remoteTarget.is_playing === false;
            window._lastRemotePlayAt = Date.now();
            window._lastRemotePlayState = isPaused;
            if (typeof sendCommand === 'function') {
                sendCommand(remoteTarget.session_id, isPaused ? 'play' : 'pause', { silent: true });
            }
            remoteTarget.is_playing = isPaused;
            if (window.KRAKEN_CONTROL_TARGET && window.KRAKEN_CONTROL_TARGET.session_id === remoteTarget.session_id) {
                window.KRAKEN_CONTROL_TARGET.is_playing = isPaused;
            }
            if (window.KRAKEN_PLAYBACK_TARGET && window.KRAKEN_PLAYBACK_TARGET.session_id === remoteTarget.session_id) {
                window.KRAKEN_PLAYBACK_TARGET.is_playing = isPaused;
            }
            if (typeof updatePlayIcons === 'function') updatePlayIcons(isPaused);
            syncFullscreenPlayer();
            return;
        }
        if (!audioElement) return;
        if (isVisualizerInit && audioCtx && audioCtx.state === 'suspended') {
            audioCtx.resume().catch(() => {});
        }
        // Asegurar que la ganancia del nodo activo esté en 1 al reanudar
        if (isVisualizerInit && audioCtx) {
            const activeGain = (audioElement === audioElement1) ? gainNode1 : gainNode2;
            if (activeGain) {
                const now = audioCtx.currentTime;
                activeGain.gain.cancelScheduledValues(now);
                activeGain.gain.setValueAtTime(1, now);
            }
        }
        const hasValidSrc = Boolean(audioElement.getAttribute('src'));
        if (!hasValidSrc) {
            const currentTrack = playerQueue[currentTrackIndex] || window._currentAudioTrackObj;
            if (currentTrack && currentTrack.type !== 'video') {
                playTrack(currentTrack);
            }
            return;
        }
        if (audioElement.paused) {
            // Pausar el otro elemento por si quedó un crossfade o podcast a medias
            if (audioElement === _podcastAudioEl) {
                if (audioElement1 && !audioElement1.paused) audioElement1.pause();
                if (audioElement2 && !audioElement2.paused) audioElement2.pause();
            } else {
                const otherAudio = (audioElement === audioElement1) ? audioElement2 : audioElement1;
                if (otherAudio && !otherAudio.paused) otherAudio.pause();
                if (_podcastAudioEl && !_podcastAudioEl.paused) _podcastAudioEl.pause();
            }
            audioElement.play().then(() => {
                if (typeof updatePlayIcons === 'function') updatePlayIcons(true);
                if (audioElement !== _podcastAudioEl && typeof startVisualizerLoop === 'function') startVisualizerLoop();
                syncFullscreenPlayer();
            }).catch(err => {
                console.warn("Reintentando carga de pista en togglePlay:", err);
                const currentTrack = playerQueue[currentTrackIndex] || window._currentAudioTrackObj;
                if (currentTrack && currentTrack.type !== 'video') {
                    playTrack(currentTrack);
                }
            });
        } else {
            if (window._crossfadeCleanupTimer) {
                clearTimeout(window._crossfadeCleanupTimer);
                window._crossfadeCleanupTimer = null;
            }
            if (audioElement1 && !audioElement1.paused) audioElement1.pause();
            if (audioElement2 && !audioElement2.paused) audioElement2.pause();
            if (_podcastAudioEl && !_podcastAudioEl.paused) {
                _podcastAudioEl.pause();
                _savePodcastProgressNow(false);
            }
            if (audioElement && !audioElement.paused) audioElement.pause();
            if (typeof updatePlayIcons === 'function') updatePlayIcons(false);
            syncFullscreenPlayer();
        }
    }
    /**
     * `updateProgress()`
     * Actualiza la barra de progreso, tiempos y letras sincronizadas durante la reproducción de audio.
     */
    function updateProgress() {
        if (!audioElement || !audioElement.duration || isNaN(audioElement.duration)) return;
        const curr = audioElement.currentTime;

        // CROSSFADE TRIGGER: Faltando 2.5 segundos en pistas largas (>15s), iniciamos la siguiente
        if (!window.isCrossfading && loopMode !== 'one' && !audioElement.paused && audioElement.duration > 15 && curr > 5 && (audioElement.duration - curr) <= 2.5 && _canCrossfade()) {
            window.isCrossfading = true;
            setTimeout(() => { window.isCrossfading = false; }, 3500);
            playNext();
        }

        // Lista de todos los IDs de barras y etiquetas que existen en tu HTML
        const bars = ['prog-bar', 'prog-bar-desktop', 'fp-prog'];
        const currentLabels = ['time-current', 'time-current-desktop'];
        const totalLabels = ['time-total', 'time-total-desktop'];

        // Actualizar todas las barras de progreso presentes
        bars.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.value = curr;
        });

        if (typeof window.updateLiveBarLyric === 'function') {
            window.updateLiveBarLyric(curr);
        }

        // Actualizar todos los contadores de tiempo actual
        currentLabels.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.innerText = formatTime(curr);
        });

        // Actualizar duraciones totales si aún no se han puesto
        totalLabels.forEach(id => {
            const el = document.getElementById(id);
            if (el && (el.innerText === "0:00" || el.innerText === "")) {
                el.innerText = formatTime(audioElement.duration);


            }
            const modal = document.getElementById('fullscreen-player');
            if (modal && !modal.classList.contains('hidden')) {
                syncFullscreenPlayer();
            }
        });

        // Actualizar barra de progreso mínima de 1 fila en móvil
        const miniProg = document.getElementById('mobile-mini-prog-fill');
        if (miniProg && audioElement.duration > 0) {
            const pct = Math.max(0, Math.min(100, (curr / audioElement.duration) * 100));
            miniProg.style.width = `${pct.toFixed(2)}%`;
        }

        // Resaltar línea activa de letra inline dentro de #fullscreen-player
        _updateInlineLyricsProgress(curr, audioElement.duration || 0, false);

        // Guardado periódico de progreso para podcasts
        const curTrack = window._currentAudioTrackObj || playerQueue[currentTrackIndex];
        if (curTrack && curTrack.isPodcast && !audioElement.paused && (Date.now() - _lastPodcastSaveAt) > 8000) {
            _lastPodcastSaveAt = Date.now();
            _savePodcastProgressNow(false);
        }

        _syncMediaSessionPosition(false);
    }

    // 🔧 REEMPLAZA ESTA FUNCIÓN (línea ~1847)
    /**
     * `openFullScreenPlayer()`
     * Abre el reproductor de música a pantalla completa con fondo difuminado y controles extendidos.
     */
    function openFullScreenPlayer() {
        const remoteTarget = _getActiveRemoteTarget();
        const hasLocal = Boolean(playerQueue.length && currentTrackIndex !== -1);
        if (!hasLocal && !remoteTarget) {
            console.log("❌ No hay canción en reproducción");
            return;
        }

        const mirrored = hasLocal && remoteTarget && playerQueue[currentTrackIndex].path === remoteTarget.path;
        const track = mirrored ? playerQueue[currentTrackIndex] : (remoteTarget && remoteTarget.song && remoteTarget.song !== 'Reproductor')
            ? {
                path: remoteTarget.path || '',
                title: remoteTarget.song,
                artist: remoteTarget.artist || (typeof getDeviceDisplayName === 'function' ? getDeviceDisplayName(remoteTarget) : ''),
                type: remoteTarget.media_type || 'audio'
            }
            : (hasLocal ? playerQueue[currentTrackIndex] : {
                path: remoteTarget.path || '',
                title: remoteTarget.song || 'Reproduciendo en remoto',
                artist: remoteTarget.artist || (typeof getDeviceDisplayName === 'function' ? getDeviceDisplayName(remoteTarget) : ''),
                type: remoteTarget.media_type || 'audio'
            });
        if (!track) return;

        // 🎬 Si es video, abrir Cine Remote o usar fullscreen nativo del video
        if (track.type === 'video') {
            if (remoteTarget && typeof showCineRemoteModal === 'function') {
                showCineRemoteModal(track, remoteTarget);
                return;
            }
            console.log("🎬 Es video, usar controles de video");
            toggleVideoFullscreen(); // Usar el fullscreen nativo del video
            return;
        }

        // 📻 Si es AUDIO, abrir el modal fullscreen
        const modal = document.getElementById('fullscreen-player');
        if (!modal) {
            console.error("❌ No se encontró #fullscreen-player en el HTML");
            return;
        }

        // Mostrar modal siempre desde arriba (scrollTop = 0)
        modal.classList.remove('hidden');
        modal.scrollTop = 0;
        requestAnimationFrame(() => {
            modal.scrollTop = 0;
        });

        // 🔥 Codificar la ruta correctamente (ESTO ERA LO QUE FALTABA)
        let coverUrl = '';
        if (!track || track.isPodcast) {
            coverUrl = (track && (track.cover || track.artwork_url)) || '/assets/kraken-512.png';
        } else if (track.type === 'video' && track.tmdb_poster) {
            coverUrl = `/caratula/${encodeURIComponent(track.tmdb_poster)}`;
        } else if (track.path) {
            const safePath = track.path.split('/').map(p => encodeURIComponent(p)).join('/');
            coverUrl = `/caratula/${safePath}`;
        }

        console.log("🖼️ Cargando carátula:", coverUrl);

        // Actualizar carátula principal
        const cover = document.getElementById('fp-cover');
        const bg = document.getElementById('fp-bg');

        if (cover) {
            if (coverUrl) {
                cover.src = coverUrl;
                cover.style.display = 'block';
            } else {
                cover.style.display = 'none';
            }

            cover.onerror = () => {
                console.warn("❌ No se pudo cargar la carátula");
                if (!cover.src.endsWith('/assets/kraken-512.png')) cover.src = '/assets/kraken-512.png';
                else cover.style.display = 'none';
            };

            cover.onload = () => {
                console.log("✅ Carátula cargada exitosamente");
            };
        }

        if (bg) {
            bg.style.backgroundImage = coverUrl ? `url('${coverUrl}')` : 'none';
        }

        // Actualizar textos
        const title = document.getElementById('fp-title');
        const artist = document.getElementById('fp-artist');
        if (title) title.innerText = track.title || 'Sin título';
        if (artist) artist.innerText = track.artist || '';

        _updatePlayerAudioQualityBadge(track);
        if (typeof updateHeartButton === 'function') updateHeartButton(Number(track.rating || 0) === 1);

        // Sincronizar controles y tarjetas inferiores scrolleables
        syncFullscreenPlayer();
        _renderFullscreenExtraCards(track);
        const { cur: curT, dur: durT } = krkPlaybackClock();
        requestAnimationFrame(() => _updateInlineLyricsProgress(curT, durT, true));
    }

    /** Tocar un verso salta a él, también cuando se controla otro aparato. */
    function krkSeekInlineLyric(time) {
        window._fpInlineManualScrollUntil = 0;
        krkSeekPlayback(Math.max(0, time + (Number((window._lyricsTrackOffsets || {})[window._fpInlineLyricsPath]) || 0)));
    }

    /** Pinta la parte recorrida de las barras del reproductor a pantalla completa. */
    function _paintFpRanges() {
        ['fp-prog', 'fp-vol-slider'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.setProperty('--p', `${(100 * (Number(el.value) || 0) / (Number(el.max) || 1)).toFixed(2)}%`);
        });
    }
    document.getElementById('fullscreen-player')?.addEventListener('input', _paintFpRanges);
    document.getElementById('fullscreen-player')?.addEventListener('scroll', e => e.currentTarget.classList.toggle('is-scrolled', e.currentTarget.scrollTop > 12), { passive: true });

    function _updateInlineLyricsProgress(curr, dur, instant = false) {
        const modal = document.getElementById('fullscreen-player');
        if (!modal || modal.classList.contains('hidden')) return;
        const lyrBody = document.getElementById('fp-inline-lyrics-body');
        if (!lyrBody) return;

        let activeIdx = -1;
        if (Array.isArray(window._fpInlineSyncedLines) && window._fpInlineSyncedLines.length) {
            const lines = window._fpInlineSyncedLines;
            curr -= Number((window._lyricsTrackOffsets || {})[window._fpInlineLyricsPath]) || 0;
            for (let i = 0; i < lines.length; i++) {
                if (curr >= Number(lines[i].time || 0)) activeIdx = i;
                else break;
            }
        } else if (Array.isArray(window._fpInlinePlainLines) && window._fpInlinePlainLines.length && dur > 8) {
            const startPad = dur * 0.04;
            const span = Math.max(1, dur * 0.88);
            const ratio = Math.max(0, Math.min(0.9999, (curr - startPad) / span));
            activeIdx = Math.floor(ratio * window._fpInlinePlainLines.length);
        } else {
            return;
        }

        if (!instant && window._fpInlineActiveIdx === activeIdx) return;
        window._fpInlineActiveIdx = activeIdx;

        let activeEl = null;
        lyrBody.querySelectorAll('[data-fp-lyr-idx]').forEach(p => {
            const idx = parseInt(p.getAttribute('data-fp-lyr-idx'), 10);
            const isAct = idx === activeIdx;
            const isPast = activeIdx >= 0 && idx >= 0 && idx < activeIdx;
            p.classList.toggle('is-active', isAct);
            p.classList.toggle('is-past', isPast);
            if (isAct) activeEl = p;
        });

        if (activeEl && (instant || Date.now() >= (window._fpInlineManualScrollUntil || 0))) {
            const bodyRect = lyrBody.getBoundingClientRect();
            const elRect = activeEl.getBoundingClientRect();
            const delta = (elRect.top - bodyRect.top) - (lyrBody.clientHeight / 2) + (activeEl.clientHeight / 2);
            lyrBody.scrollTo({
                top: Math.max(0, lyrBody.scrollTop + delta),
                behavior: instant ? 'auto' : 'smooth'
            });
        }
    }

    function _renderFullscreenExtraCards(track) {
        const isPod = Boolean(track && track.isPodcast);
        const musicTransport = document.getElementById('fp-music-transport');
        const podControls = document.getElementById('fp-podcast-controls');
        const modeBadge = document.getElementById('fp-mode-badge');
        if (musicTransport) musicTransport.classList.toggle('hidden', isPod);
        if (podControls) podControls.classList.toggle('hidden', !isPod);
        if (modeBadge) modeBadge.textContent = isPod ? 'Podcast' : 'Reproduciendo';

        const rateBtn = document.getElementById('fp-podcast-rate-btn');
        if (rateBtn) rateBtn.textContent = `${_podcastRate}x`;

        // 1. Letra inline o descripción de episodio
        const lyrTitle = document.getElementById('fp-lyrics-card-title');
        const lyrBody = document.getElementById('fp-inline-lyrics-body');
        const storyBtn = document.getElementById('fp-story-lyrics-btn');
        if (lyrBody) {
            if (!lyrBody._manualGuardBound) {
                lyrBody._manualGuardBound = true;
                const pauseAutoScroll = () => {
                    window._fpInlineManualScrollUntil = Date.now() + 4000;
                };
                lyrBody.addEventListener('wheel', pauseAutoScroll, { passive: true });
                lyrBody.addEventListener('touchmove', pauseAutoScroll, { passive: true });
            }

            if (isPod) {
                window._fpInlineLyricsPath = '';
                window._fpInlineSyncedLines = null;
                window._fpInlinePlainLines = null;
                window._fpInlineActiveIdx = -2;
                window._fpInlineManualScrollUntil = 0;
                if (lyrTitle) lyrTitle.textContent = 'Notas del episodio';
                if (storyBtn) storyBtn.classList.add('hidden');
                const desc = (track.description || 'Sin descripción disponible en el RSS.').trim();
                lyrBody.textContent = desc;
                lyrBody.scrollTop = 0;
            } else {
                if (lyrTitle) lyrTitle.textContent = 'Letra';
                if (storyBtn) storyBtn.classList.remove('hidden');
                const trackKey = track && track.path ? track.path : '';
                if (!trackKey) {
                    window._fpInlineSyncedLines = null;
                    window._fpInlinePlainLines = null;
                    window._fpInlineActiveIdx = -2;
                }
                if (window._fpInlineLyricsPath !== trackKey) {
                    window._fpInlineLyricsPath = trackKey;
                    window._fpInlineSyncedLines = null;
                    window._fpInlinePlainLines = null;
                    window._fpInlineActiveIdx = -2;
                    window._fpInlineManualScrollUntil = 0;
                    lyrBody.scrollTop = 0;
                    lyrBody.innerHTML = '<div class="fp-lyrics-note">Buscando letra...</div>';
                    if (trackKey) {
                        const safePath = trackKey.split('/').map(p => encodeURIComponent(p)).join('/');
                        const qp = new URLSearchParams();
                        if (track.artist) qp.set('artist', track.artist);
                        if (track.title) qp.set('title', track.title);
                        fetch(`/lyrics/${safePath}?${qp.toString()}`)
                            .then(r => r.ok ? r.json() : null)
                            .then(data => {
                                if (window._fpInlineLyricsPath !== trackKey) return;
                                if (!data || !data.found) {
                                    lyrBody.innerHTML = '<div class="fp-lyrics-note">No encontramos la letra. Toca "Buscar o corregir la letra" para buscarla o pegarla.</div>';
                                    return;
                                }
                                const synced = (typeof parseSyncedLyrics === 'function')
                                    ? parseSyncedLyrics(data.synced_text || data.text || '')
                                    : [];
                                const esc = typeof escapeHtml === 'function' ? escapeHtml : s => String(s ?? '');
                                if (synced.length >= 2) {
                                    window._fpInlineSyncedLines = synced;
                                    window._fpInlinePlainLines = null;
                                    lyrBody.innerHTML = synced.map((l, idx) =>
                                        `<p data-fp-lyr-idx="${idx}" onclick="krkSeekInlineLyric(${Number(l.time) || 0})" class="fp-lyric-line cursor-pointer">${esc(l.text)}</p>`
                                    ).join('');
                                } else {
                                    window._fpInlineSyncedLines = null;
                                    const plain = String(data.plain_text || data.text || '').trim();
                                    const plainLines = plain.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
                                    if (plainLines.length) {
                                        window._fpInlinePlainLines = plainLines;
                                        lyrBody.innerHTML = plainLines.map((line, idx) =>
                                            `<p data-fp-lyr-idx="${idx}" class="fp-lyric-line">${esc(line)}</p>`
                                        ).join('');
                                    } else {
                                        window._fpInlinePlainLines = null;
                                        lyrBody.innerHTML = '<div class="fp-lyrics-note">Sin letra disponible.</div>';
                                    }
                                }
                                const { cur: cTime, dur: dTime } = krkPlaybackClock();
                                requestAnimationFrame(() => _updateInlineLyricsProgress(cTime, dTime, true));
                            })
                            .catch(() => {
                                if (window._fpInlineLyricsPath === trackKey) {
                                    lyrBody.innerHTML = '<div class="fp-lyrics-note">Error consultando letra.</div>';
                                }
                            });
                    }
                }
            }
        }

        // 2. A continuación en la cola
        const upNextEl = document.getElementById('fp-inline-upnext-list');
        if (upNextEl) {
            const esc = typeof escapeHtml === 'function' ? escapeHtml : s => String(s ?? '');
            const upcoming = (Array.isArray(playerQueue) && currentTrackIndex >= 0)
                ? playerQueue.slice(currentTrackIndex + 1, currentTrackIndex + 6)
                : [];
            if (!upcoming.length) {
                upNextEl.innerHTML = '<div class="text-zinc-500">Último elemento de la cola</div>';
            } else {
                upNextEl.innerHTML = upcoming.map((item, offset) => {
                    const realIdx = currentTrackIndex + 1 + offset;
                    return `<button type="button" onclick="jumpToTrack(${realIdx})" class="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl hover:bg-white/5 text-left transition">
                        <div class="min-w-0">
                            <div class="text-xs font-bold text-white truncate">${esc(item.title || 'Sin título')}</div>
                            <div class="text-[10px] text-zinc-400 truncate">${esc(item.artist || '')}</div>
                        </div>
                        <i class="fa-solid fa-play text-[10px] text-emerald-400 shrink-0"></i>
                    </button>`;
                }).join('');
            }
        }
    }

    // 🆕 Cierra el reproductor fullscreen de AUDIO
    /**
     * `closeFullScreenPlayer()`
     * Cierra el reproductor de música a pantalla completa.
     */
    function closeFullScreenPlayer(force = false) {
        const modal = document.getElementById('fullscreen-player');
        // "Atrás" cierra primero lo que esté encima del reproductor
        if (!force && modal && !modal.classList.contains('hidden')) {
            const story = document.getElementById('story-card-modal');
            if (story && !story.classList.contains('hidden')) return closeStoryCardModal();
            if (document.getElementById('lyrics-overlay')) return toggleLyrics();
        }
        if (modal) {
            modal.classList.add('hidden');
        }
    }

    /**
     * `syncFullscreenPlayerCover()`
     * Actualiza la carátula y el fondo difuminado en el reproductor a pantalla completa.
     */
    function syncFullscreenPlayerCover() {
        if (!playerQueue.length || currentTrackIndex === -1) return;

        const track = playerQueue[currentTrackIndex];
        const cover = document.getElementById('fp-cover');
        const bg = document.getElementById('fp-bg');
        const fallback = cover?.nextElementSibling;

        if (!cover) return;

        // Limpia handlers previos
        cover.onerror = null;
        cover.onload = null;

        const playerCover =
            document.getElementById('player-cover') ||
            document.getElementById('player-cover-desktop');

        let workingUrl = null;

        if (track && track.isPodcast) {
            workingUrl = track.cover || track.artwork_url || '/assets/kraken-512.png';
        } else if (track && String(track.path || '').startsWith('party_ext://')) {
            workingUrl = track.cover || '/assets/kraken-512.png';
        } else if (track && track.path) {
            const safePath = track.path.split('/').map(p => encodeURIComponent(p)).join('/');
            workingUrl = `/caratula/${safePath}?size=lg`;
        } else if (playerCover && playerCover.src && !playerCover.src.includes('data:')) {
            workingUrl = playerCover.src;
        } else {
            workingUrl = '/assets/kraken-512.png';
        }

        cover.style.display = 'block';
        if (fallback) {
            fallback.classList.add('hidden');
            fallback.classList.remove('flex');
        }

        cover.onerror = () => {
            if (cover.src.endsWith('?size=lg')) {
                cover.src = cover.src.replace('?size=lg', ''); // sin red puede existir solo la normal
                return;
            }
            console.warn("❌ Error cargando carátula:", workingUrl);
            if (!cover.src.endsWith('/assets/kraken-512.png')) {
                cover.src = '/assets/kraken-512.png';
                return;
            }
            cover.style.visibility = 'hidden';
            if (fallback) {
                fallback.classList.remove('hidden');
                fallback.classList.add('flex');
            }
        };

        cover.onload = () => {
            cover.style.visibility = 'visible';
            if (fallback) {
                fallback.classList.add('hidden');
                fallback.classList.remove('flex');
            }
        };

        cover.src = workingUrl;

        if (bg) {
            bg.style.backgroundImage = `url('${workingUrl}')`;
        }
    }

    /**
     * `syncFullscreenPlayerMetadata(trackOverride)`
     * Actualiza título, artista, calidad, carátula y tarjetas inferiores al cambiar de pista con el modal abierto.
     */
    function syncFullscreenPlayerMetadata(trackOverride) {
        const modal = document.getElementById('fullscreen-player');
        if (!modal || modal.classList.contains('hidden')) return;
        const track = trackOverride || window._currentAudioTrackObj || (Array.isArray(playerQueue) && currentTrackIndex >= 0 ? playerQueue[currentTrackIndex] : null);
        if (!track) return;

        const titleEl = document.getElementById('fp-title');
        const artistEl = document.getElementById('fp-artist');
        if (titleEl) titleEl.innerText = track.title || 'Sin título';
        if (artistEl) artistEl.innerText = track.artist || '';

        _updatePlayerAudioQualityBadge(track);
        if (typeof updateHeartButton === 'function') updateHeartButton(Number(track.rating || 0) === 1);
        syncFullscreenPlayerCover();
        _renderFullscreenExtraCards(track);
        syncFullscreenPlayer();
    }
    /**
     * `syncFullscreenPlayer()`
     * Sincroniza metadatos, estado de reproducción y botones en el reproductor a pantalla completa.
     */
    function syncFullscreenPlayer() {
        const remoteTarget = _getActiveRemoteTarget();
        if (!remoteTarget && !audioElement) return;
        const modes = remoteTarget ? krkRemoteModes(remoteTarget) : { shuffle: isShuffleOn, loop: loopMode };

        // Sincronizar barra de progreso y tiempos
        const prog = document.getElementById('fp-prog');
        const curr = document.getElementById('fp-time-current');
        const total = document.getElementById('fp-time-total');
        if (remoteTarget) {
            const totalSec = Math.max(0, Number(remoteTarget.duration) || 0);
            const curSec = Math.max(0, Number(remoteTarget.time) || 0);
            if (prog && totalSec > 0) {
                prog.max = totalSec;
                if (!window.isUserDraggingSeek) prog.value = curSec;
            }
            if (curr && !window.isUserDraggingSeek) curr.innerText = formatTime(curSec);
            if (total) total.innerText = formatTime(totalSec);
        } else {
            if (prog && audioElement.duration) {
                prog.max = audioElement.duration;
                prog.value = audioElement.currentTime;
            }
            if (curr) curr.innerText = formatTime(audioElement.currentTime);
            if (total) total.innerText = formatTime(audioElement.duration || 0);
        }

        // Sincronizar icono play/pause
        const playBtn = document.getElementById('fp-play');
        if (playBtn) {
            const icon = playBtn.querySelector('i');
            if (icon) {
                let isPlayingNow;
                if (remoteTarget) {
                    const recentPlayOverride = Boolean(window._lastRemotePlayAt && (Date.now() - window._lastRemotePlayAt < 2500));
                    isPlayingNow = recentPlayOverride ? Boolean(window._lastRemotePlayState) : Boolean(remoteTarget.is_playing);
                } else {
                    isPlayingNow = !audioElement.paused;
                }
                icon.className = isPlayingNow
                    ? 'fa-solid fa-pause text-2xl'
                    : 'fa-solid fa-play ml-1 text-2xl';
            }
        }

        // Sincronizar shuffle
        const shuffleBtn = document.getElementById('fp-shuffle');
        if (shuffleBtn) {
            shuffleBtn.className = modes.shuffle
                ? 'text-emerald-400 transition'
                : 'text-zinc-500 hover:text-emerald-400 transition';
        }

        // Sincronizar loop
        const loopBtn = document.getElementById('fp-loop');
        if (loopBtn) {
            if (modes.loop === 'off') {
                loopBtn.className = 'text-zinc-500 hover:text-white transition';
                loopBtn.innerHTML = '<i class="fa-solid fa-repeat text-xl"></i>';
            } else if (modes.loop === 'all') {
                loopBtn.className = 'text-emerald-400 transition';
                loopBtn.innerHTML = '<i class="fa-solid fa-repeat text-xl"></i>';
            } else {
                loopBtn.className = 'text-blue-400 transition relative';
                loopBtn.innerHTML = '<i class="fa-solid fa-repeat text-xl"></i><span class="absolute -top-1 -right-1 text-[8px] font-bold">1</span>';
            }
        }

        // Sincronizar volumen
        const volSlider = document.getElementById('fp-vol-slider');
        if (volSlider) {
            if (remoteTarget) {
                if (remoteTarget.volume !== undefined && (!window._lastRemoteVolAt || (Date.now() - window._lastRemoteVolAt > 2500))) {
                    const remoteVol = Math.max(0, Math.min(1, Number(remoteTarget.volume)));
                    if (!Number.isNaN(remoteVol)) volSlider.value = remoteVol;
                }
            } else if (audioElement) {
                volSlider.value = audioElement.volume;
            }
        }
        document.getElementById('fullscreen-player')?.classList.toggle('is-remote', Boolean(remoteTarget));
        _paintFpRanges();
    }

    /**
     * `seekAudio(event)`
     * Salta a una posición específica de tiempo dentro de la pista de audio actual.
     */
    function seekAudio(event) {
        let val = 0;
        if (event && event.target) {
            val = Number(event.target.value) || 0;
        } else {
            const fp = document.getElementById('fp-prog');
            const desk = document.getElementById('prog-bar-desktop');
            const mob = document.getElementById('prog-bar');
            if (fp && fp.offsetParent) val = Number(fp.value) || 0;
            else if (desk && desk.offsetParent) val = Number(desk.value) || 0;
            else if (mob) val = Number(mob.value) || 0;
        }
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            remoteTarget.time = val;
            if (window.KRAKEN_CONTROL_TARGET && window.KRAKEN_CONTROL_TARGET.session_id === remoteTarget.session_id) {
                window.KRAKEN_CONTROL_TARGET.time = val;
            }
            ['time-current', 'time-current-desktop', 'fp-time-current'].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.innerText = formatTime(val);
            });
            // Al arrastrar llegan decenas de avisos: se manda un solo salto, donde se suelta.
            window.isUserDraggingSeek = true;
            clearTimeout(window._krkSeekSendTimer);
            window._krkSeekSendTimer = setTimeout(() => {
                window.isUserDraggingSeek = false;
                sendRemoteSeek(val);
            }, 250);
            return;
        }
        if (audioElement) audioElement.currentTime = val;
    }

    /**
     * `setVolume(val)`
     * Ajusta el volumen del reproductor de audio y persiste el valor.
     */
    function updatePlayIcons(isPlaying) {
        const icons = ['#btn-play i', '#btn-play-desktop i', '#fp-play i'];
        icons.forEach(selector => {
            const icon = document.querySelector(selector);
            if (icon) icon.className = isPlaying ? 'fa-solid fa-pause' : 'fa-solid fa-play ml-0.5';
        });
        if ('mediaSession' in navigator) {
            try {
                navigator.mediaSession.playbackState = isPlaying ? 'playing' : 'paused';
            } catch (_) { }
            _syncMediaSessionPosition(true);
        }
        const isNativeAudioBridge = Boolean(
            (window.KrakenMobile && (typeof window.KrakenMobile.updateAudioPlaybackStateWithCover === 'function' || typeof window.KrakenMobile.updateAudioPlaybackState === 'function')) ||
            (window.KRAKEN_MOBILE_APP && window.KrakenTV && (typeof window.KrakenTV.updateAudioPlaybackStateWithCover === 'function' || typeof window.KrakenTV.updateAudioPlaybackState === 'function'))
        );
        if (isNativeAudioBridge) {
            try {
                const nativeBridge = window.KrakenMobile || window.KrakenTV;
                const cur = window._currentAudioTrackObj || {};
                const rawCov = (cur.cover || cur.artwork_url) ? String(cur.cover || cur.artwork_url) : '';
                const safeCovPath = cur.path ? String(cur.path).split('/').map(p => encodeURIComponent(p)).join('/') : '';
                const coverUrl = rawCov
                    ? ((/^https?:\/\//i.test(rawCov) || rawCov.startsWith('/')) ? rawCov : `/caratula/${rawCov}`)
                    : (safeCovPath && !String(cur.path || '').startsWith('party_ext://')
                        ? `/caratula/${safeCovPath}`
                        : (window._lastActiveCoverUrl || ''));
                if (typeof nativeBridge.updateAudioPlaybackStateWithCover === 'function') {
                    nativeBridge.updateAudioPlaybackStateWithCover(
                        Boolean(isPlaying),
                        String(cur.title || 'Kraken Media'),
                        String(cur.artist || ''),
                        String(coverUrl || ''),
                        String(cur.path || '')
                    );
                } else {
                    nativeBridge.updateAudioPlaybackState(
                        Boolean(isPlaying),
                        String(cur.title || 'Kraken Media'),
                        String(cur.artist || '')
                    );
                }
            } catch (_) {}
        }
    }
    window.updatePlayIcons = updatePlayIcons;

    function setVolume(val) {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            const remoteSid = remoteTarget.session_id;
            if (typeof sendRemoteVolume === 'function') {
                sendRemoteVolume(val, remoteSid);
            } else if (typeof sendCommand === 'function') {
                sendCommand(remoteSid, 'set_volume_' + val, { silent: true });
            }
            return;
        }
        if (audioElement) audioElement.volume = val;
        if (audioElement1) audioElement1.volume = val;
        if (audioElement2) audioElement2.volume = val;
        if (_podcastAudioEl) _podcastAudioEl.volume = val;
        localStorage.setItem('vortex_vol', val);
    }
    /**
     * `toggleMute()`
     * Silencia o restaura el volumen del reproductor de audio.
     */
    function toggleMute() {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget && typeof sendCommand === 'function') {
            sendCommand(remoteTarget.session_id, 'toggle_mute', { silent: true });
            krkSetRemoteMode(remoteTarget, { muted: !krkRemoteModes(remoteTarget).muted });
            syncPlayerUI();
            return;
        }
        // Las canciones se alternan entre dos <audio>: silenciar solo uno se perdía en la siguiente.
        const muted = !audioElement.muted;
        [audioElement, audioElement1, audioElement2, _podcastAudioEl].forEach(el => { if (el) el.muted = muted; });
        syncPlayerUI();
    }
    /**
     * `formatTime(s)`
     * Formatea segundos numéricos al formato `M:SS`.
     */
    function formatTime(s) { if (isNaN(s)) return "0:00"; const m = Math.floor(s / 60); const sec = Math.floor(s % 60); return `${m}:${sec < 10 ? '0' + sec : sec}`; }
    /**
     * `onTrackEnded()`
     * Manejador de fin de pista que avanza a la siguiente canción según el modo de repetición.
     */
    function onTrackEnded() {
        const ended = window._currentAudioTrackObj;
        if (ended && ended.isPodcast) _savePodcastProgressNow(true);
        if (loopMode === 'one') {
            audioElement.currentTime = 0;
            audioElement.play().catch(() => {});
            return;
        }
        // Tras el último episodio no se cuela música.
        if (ended && ended.isPodcast && loopMode !== 'all' && currentTrackIndex >= playerQueue.length - 1) return;
        if (playerQueue.length > 0) playNext();
    }
    /** El fundido solo tiene sentido entre canciones y con WebAudio activo; si no, cortaba 2,5 s del final. */
    function _canCrossfade() {
        const cur = window._currentAudioTrackObj || playerQueue[currentTrackIndex];
        if (!cur || cur.isPodcast || !isVisualizerInit || !audioCtx || audioCtx.state !== 'running') return false;
        return !(typeof getAudioVault === 'function' && getAudioVault(cur) === 'audiobook');
    }
    /**
     * `playMediaItem(item)`
     * Despacha la reproducción de un elemento de la cola según sea audio o video.
     */
    function playMediaItem(item) {
        if (!item) return;

        // Si hay una salida remota activa, despachar a ella (Spotify Connect)
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            if (typeof sendFileToControlledDevice === 'function') {
                sendFileToControlledDevice(item, remoteTarget);
            }
            if (audioElement) {
                audioElement.pause();
                audioElement.removeAttribute('src');
                audioElement.load();
            }
            actualizarInterfazPlayer(item);
            const bar = document.getElementById('player-bar');
            if (bar) {
                bar.classList.remove('hidden');
                bar.classList.add('flex');
            }
            document.body.classList.add('player-active');
            if (typeof updatePlayIcons === 'function') updatePlayIcons(true);
            remoteTarget.song = item.title;
            remoteTarget.artist = item.artist || '';
            remoteTarget.path = item.path;
            remoteTarget.time = 0;
            remoteTarget.duration = item.duration || 0;
            remoteTarget.is_playing = true;
            if (window.KRAKEN_CONTROL_TARGET && window.KRAKEN_CONTROL_TARGET !== remoteTarget) {
                Object.assign(window.KRAKEN_CONTROL_TARGET, {
                    song: remoteTarget.song,
                    artist: remoteTarget.artist,
                    path: remoteTarget.path,
                    time: 0,
                    duration: remoteTarget.duration,
                    is_playing: true
                });
            }
            if (typeof syncMirroredPlayerUI === 'function') syncMirroredPlayerUI(remoteTarget);
            return;
        }

        const isVid = item.type === 'video' || (item.path && (item.path.endsWith('.mp4') || item.path.endsWith('.mkv') || item.path.endsWith('.avi') || item.path.endsWith('.webm')));
        if (isVid) playVideoMode(item);
        else playTrack(item);
    }

    /** Aleatorio sin repetir: elige entre las que faltan. -1 cuando ya sonó toda la cola. */
    let _shuffleQueueRef = null;
    let _shufflePlayed = new Set();
    function _nextShuffleIndex() {
        if (_shuffleQueueRef !== playerQueue) {
            _shuffleQueueRef = playerQueue;
            _shufflePlayed = new Set();
        }
        const cur = playerQueue[currentTrackIndex];
        if (cur) _shufflePlayed.add(cur);
        const pending = () => playerQueue.reduce((acc, t, i) => {
            if (t && i !== currentTrackIndex && !_shufflePlayed.has(t)) acc.push(i);
            return acc;
        }, []);
        let options = pending();
        if (!options.length && loopMode === 'all' && playerQueue.length > 1) {
            _shufflePlayed.clear();
            options = pending();
        }
        return options.length ? options[Math.floor(Math.random() * options.length)] : -1;
    }

    /**
     * `playNext()`
     * Avanza a la siguiente pista de la cola (respetando modo aleatorio y bucle).
     */
    function playNext() {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            if (typeof sendCommand === 'function') {
                sendCommand(remoteTarget.session_id, 'next');
            }
            return;
        }
        // 1. Manejo del Shuffle (Aleatorio local)
        if (isShuffleOn) {
            const newIndex = _nextShuffleIndex();
            if (newIndex >= 0) {
                currentTrackIndex = newIndex;
                playMediaItem(playerQueue[currentTrackIndex]);
                return;
            }
            // Ya sonaron todas: si era video se cierra; si era música sigue la Radio
            const last = playerQueue[currentTrackIndex];
            if (last && last.type === 'video') cerrarPlayer();
            else activarModoRadio();
            return;
        }

        // 2. Reproducción normal (Secuencial)
        if (currentTrackIndex < playerQueue.length - 1) {
            // Si hay una canción siguiente, la ponemos
            currentTrackIndex++;
            playMediaItem(playerQueue[currentTrackIndex]);
        } else {
            // 3. SE ACABÓ LA LISTA (El momento mágico)

            if (loopMode === 'all' && playerQueue.length > 0) {
                // Solo si tienes activado "Repetir Todo", volvemos al inicio
                currentTrackIndex = 0;
                playMediaItem(playerQueue[0]);
            } else {
                // Verifica si es video para no poner la "Radio mix"
                let wasVideo = playerQueue[currentTrackIndex] && (playerQueue[currentTrackIndex].type === 'video' || (playerQueue[currentTrackIndex].path && (playerQueue[currentTrackIndex].path.endsWith('.mp4') || playerQueue[currentTrackIndex].path.endsWith('.mkv') || playerQueue[currentTrackIndex].path.endsWith('.avi'))));
                if (wasVideo) {
                    console.log("🎬 Fin de la temporada/lista de videos.");
                    cerrarPlayer();
                } else {
                    // SI NO: Activamos la Radio para que la música no pare
                    console.log("💿 Fin de la lista. Activando Radio...");
                    
                    activarModoRadio();
                }
            }
        }
    }
    /**
     * `playPrevious()`
     * Retrocede a la última pista reproducida (historial real) o a la pista anterior en la cola.
     */
    function playPrevious() {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget) {
            if (typeof sendCommand === 'function') {
                sendCommand(remoteTarget.session_id, 'prev');
            }
            return;
        }
        if (audioElement && audioElement.currentTime > 4) {
            audioElement.currentTime = 0;
            return;
        }

        // 1. Priorizar el historial real de canciones escuchadas en la sesión
        if (Array.isArray(window.audioPlayHistory) && window.audioPlayHistory.length > 0) {
            const prevTrack = window.audioPlayHistory.pop();
            if (prevTrack && prevTrack.path) {
                window._skipHistoryPush = true;
                const existingIdx = playerQueue.findIndex(f => f && f.path === prevTrack.path);
                if (existingIdx !== -1) {
                    currentTrackIndex = existingIdx;
                } else {
                    const insertPos = Math.max(0, currentTrackIndex);
                    playerQueue.splice(insertPos, 0, prevTrack);
                    currentTrackIndex = insertPos;
                }
                playMediaItem(prevTrack);
                return;
            }
        }

        if (playerQueue.length === 0) return;

        // 2. Si no hay historial previo, retroceder linealmente en la cola actual
        if (currentTrackIndex > 0) {
            window._skipHistoryPush = true;
            currentTrackIndex = currentTrackIndex - 1;
            playMediaItem(playerQueue[currentTrackIndex]);
        } else if (loopMode === 'all' && playerQueue.length > 1) {
            window._skipHistoryPush = true;
            currentTrackIndex = playerQueue.length - 1;
            playMediaItem(playerQueue[currentTrackIndex]);
        } else if (audioElement) {
            audioElement.currentTime = 0;
            if (audioElement.paused) audioElement.play().catch(() => {});
        }
    }
    /**
     * `jumpToTrack(index)`
     * Salta directamente a un índice específico dentro de `playerQueue`.
     */
    function jumpToTrack(index) { window._consecutivePlayErrors = 0; currentTrackIndex = index; playMediaItem(playerQueue[index]); }
    /**
     * `removeFromQueue(index)`
     * Elimina una pista de la cola de reproducción por su índice.
     */
    function removeFromQueue(index) {
        const removed = playerQueue[index];
        if (removed && removed._partyItemId) {
            fetch('/api/party/mark-consumed', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ item_id: removed._partyItemId })
            }).catch(() => {});
        }
        playerQueue.splice(index, 1);
        // Puede quedar en -1: así "Siguiente" pone la nueva primera y no se salta ninguna.
        if (currentTrackIndex >= index) currentTrackIndex--;
        updateQueueUI();
    }
    /**
     * `clearQueue()`
     * Vacía por completo la cola de reproducción.
     */
    function clearQueue() { if (_getActiveRemoteTarget()) return showToast('Esta es la cola del otro aparato: se vacía desde ahí', 'info'); if (!confirm('¿Limpiar cola?')) return; playerQueue = []; currentTrackIndex = -1; updateQueueUI(); cerrarPlayer(); }
    /**
     * `closeMobilePlayerMenu()` / `toggleMobilePlayerMenu(event)` / `openCurrentTrackPlaylistModal()`
     * Controles compactos estilo Spotify para el reproductor móvil.
     */
    function closeMobilePlayerMenu() {
        const menu = document.getElementById('mobile-player-more-menu');
        if (menu) menu.classList.add('hidden');
    }

    function toggleMobilePlayerMenu(event) {
        if (event) event.stopPropagation();
        const menu = document.getElementById('mobile-player-more-menu');
        if (!menu) return;
        menu.classList.toggle('hidden');
    }

    function openCurrentTrackPlaylistModal() {
        closeMobilePlayerMenu();
        const current = (Array.isArray(playerQueue) && currentTrackIndex >= 0)
            ? playerQueue[currentTrackIndex]
            : (window._currentAudioTrackObj || null);
        if (!current || !current.path) {
            if (typeof showToast === 'function') showToast('Reproduce una canción primero', 'info');
            return;
        }
        if (typeof openPlaylistModal === 'function') {
            openPlaylistModal(current.path, 'add');
        }
    }

    document.addEventListener('click', (e) => {
        const menu = document.getElementById('mobile-player-more-menu');
        if (!menu || menu.classList.contains('hidden')) return;
        const moreBtn = document.getElementById('btn-mobile-player-more');
        if (!menu.contains(e.target) && (!moreBtn || !moreBtn.contains(e.target))) {
            menu.classList.add('hidden');
        }
    });

    /**
     * `cerrarPlayer()`
     * Detiene la reproducción de audio y oculta la barra del reproductor.
     */
    function cerrarPlayer() { if (typeof closeMobilePlayerMenu === 'function') closeMobilePlayerMenu(); _savePodcastProgressNow(false); document.getElementById('player-bar').classList.add('hidden'); document.getElementById('player-bar').classList.remove('flex'); document.body.classList.remove('player-active'); if (window.currentArtPlayer) { window.currentArtPlayer.pause(); } if (audioElement) audioElement.pause(); if (_podcastAudioEl) _podcastAudioEl.pause(); if (typeof window.syncRadarPanelPosition === 'function') window.syncRadarPanelPosition(); }

    /**
     * `syncPlayerUI()`
     * Sincroniza el estado visual de los botones Shuffle, Loop y Volumen en móvil y escritorio.
     */
    function syncPlayerUI() {
        const remote = _getActiveRemoteTarget();
        const modes = remote ? krkRemoteModes(remote) : { shuffle: isShuffleOn, loop: loopMode, muted: audioElement.muted };
        const volume = remote ? Math.max(0, Math.min(1, Number(remote.volume ?? 1) || 0)) : audioElement.volume;
        // ========== 1. SHUFFLE (Móvil + Desktop) ==========
        ['btn-shuffle', 'btn-shuffle-desktop'].forEach(id => {
            const btn = document.getElementById(id);
            if (btn) {
                if (modes.shuffle) {
                    btn.className = "text-emerald-400 hover:text-emerald-300 transition text-sm drop-shadow-md";
                } else {
                    btn.className = "text-zinc-500 hover:text-emerald-400 transition text-sm";
                }
            }
        });

        // ========== 2. LOOP (Móvil + Desktop) ==========
        ['btn-loop', 'btn-loop-desktop'].forEach(id => {
            const btn = document.getElementById(id);
            if (!btn) return;

            if (modes.loop === 'off') {
                btn.className = "text-zinc-500 hover:text-white transition text-sm";
                btn.innerHTML = '<i class="fa-solid fa-repeat"></i>';
            } else if (modes.loop === 'all') {
                btn.className = "text-emerald-400 transition text-sm drop-shadow-md";
                btn.innerHTML = '<i class="fa-solid fa-repeat"></i>';
            } else { // 'one'
                btn.className = "text-blue-400 transition text-sm drop-shadow-md relative";
                btn.innerHTML = '<i class="fa-solid fa-repeat"></i><span class="absolute -top-1 -right-1 text-[8px] font-bold">1</span>';
            }
        });

        // ========== 3. MUTE / VOLUMEN (Móvil + Desktop) ==========
        const isMuted = modes.muted || volume === 0;

        ['btn-vol', 'btn-vol-desktop'].forEach(id => {
            const btn = document.getElementById(id);
            if (btn) {
                const icon = btn.querySelector('i');
                if (icon) {
                    icon.className = isMuted
                        ? 'fa-solid fa-volume-xmark'
                        : 'fa-solid fa-volume-high';
                }
                btn.classList.toggle('text-red-400', isMuted);
                btn.classList.toggle('text-zinc-400', !isMuted);
            }
        });

        ['vol-slider', 'vol-slider-desktop'].forEach(id => {
            const slider = document.getElementById(id);
            if (slider && !(remote && Date.now() - (window._lastRemoteVolAt || 0) < 2500)) slider.value = volume;
        });
    }

    /**
     * `toggleLoop()`
     * Alterna entre los modos de repetición ('off', 'all', 'one').
     */
    function toggleLoop() {
        const remoteTarget = _getActiveRemoteTarget();
        if (remoteTarget && typeof sendCommand === 'function') {
            sendCommand(remoteTarget.session_id, 'toggle_loop', { silent: true });
        }
        const modes = ['off', 'all', 'one'];
        const next = cur => modes[(modes.indexOf(cur) + 1) % modes.length];
        if (remoteTarget) krkSetRemoteMode(remoteTarget, { loop: next(krkRemoteModes(remoteTarget).loop) });
        else loopMode = next(loopMode);
        syncPlayerUI();
        syncFullscreenPlayer();
    }

    /**
     * `ver(view)`
     * Cambia entre las vistas principales de la aplicación ('library', 'downloader', 'history', 'stats', 'offline').
     */
    function ver(view) {
        if (view === 'history') {
            ver('downloader');
            if (typeof switchDownloaderTab === 'function') switchDownloaderTab('history');
            return;
        }

        // Ocultar todas las vistas
        document.querySelectorAll('[id^="view-"]').forEach(el =>
            el.classList.add('hidden')
        );

        // Mostrar la vista seleccionada
        const targetViewEl = document.getElementById('view-' + view);
        if (targetViewEl) targetViewEl.classList.remove('hidden');
        const mobileHeader = document.getElementById('mobile-header');
        const desktopHeader = document.getElementById('desktop-header');
        const showLibHeaders = (view === 'library');
        if (mobileHeader) mobileHeader.style.display = showLibHeaders ? '' : 'none';
        if (desktopHeader) desktopHeader.style.display = showLibHeaders ? '' : 'none';
        const mbNav = document.getElementById('mobile-bottom-nav');
        if (mbNav) mbNav.classList.toggle('hidden', view === 'player');
        if (typeof updateSidebarAndBottomNav === 'function') updateSidebarAndBottomNav(currentLibrary);
        if (typeof closeSidebar === 'function') closeSidebar();

        // Sidebar active state
        document.querySelectorAll('.sidebar-link').forEach(el =>
            el.classList.remove('active')
        );

        const targetNavId = (view === 'library' && currentLibrary === 'audio' && audioExploreActive)
            ? 'nav-audio-explore'
            : ('nav-' + view);
        const targetNav = document.getElementById(targetNavId);
        if (targetNav) targetNav.classList.add('active');

        // ===============================
        // VISTAS PRINCIPALES
        // ===============================

        if (view === 'library') {
            document.getElementById('sidebar-filters').classList.remove('hidden');
            updateAudioSectionNav();
            if (window.libData && Array.isArray(window.libData.files) && window.libData.files.length > 0 && typeof renderLib === 'function') {
                renderLib();
            } else {
                cargarLib();
            }
        }

        else if (view === 'history') {
            document.getElementById('sidebar-filters').classList.add('hidden');
            cargarHistorial();
        }

        else if (view === 'stats') {
            document.getElementById('sidebar-filters').classList.add('hidden');
            cargarEstadisticas();
        }

        // ✅ OFFLINE VIEW (AQUÍ)
        else if (view === 'offline') {
            document.getElementById('sidebar-filters').classList.add('hidden');

            // ✅ SOLO aquí cargamos lista offline
            if (typeof refreshOfflineList === "function") {
                refreshOfflineList();
            }
        }

        // Otras vistas
        else {
            document.getElementById('sidebar-filters').classList.add('hidden');
            if (view === 'downloader') {
                if (typeof syncDownloaderQualityPref === 'function') syncDownloaderQualityPref();
                if (typeof loadDownloaderFolders === 'function') loadDownloaderFolders();
            }
        }
    }
    /**
     * `toggleAcc(id)`
     * Abre o cierra un acordeón de filtros en la barra lateral.
     */
    function toggleAcc(id) { const el = document.getElementById(id); const icon = document.getElementById('icon-' + id); if (el.classList.contains('hidden')) { el.classList.remove('hidden'); if (icon) icon.style.transform = 'rotate(180deg)'; } else { el.classList.add('hidden'); if (icon) icon.style.transform = 'rotate(0deg)'; } }
    /**
     * `toggleQueue()`
     * Muestra u oculta el panel lateral de la cola de reproducción.
     */
    function toggleQueue() { document.getElementById('queue-panel').classList.toggle('translate-x-full'); }
    /**
     * `setView(mode)`
     * Cambia el modo de visualización de la biblioteca entre lista ('list') y cuadrícula ('grid').
     */
    function setView(mode) {
        if (currentLibrary === 'video' && mode === 'list') {
            const depth = (currentPath || '').split('/').filter(Boolean).length;
            // En video, el modo lista solo tiene sentido dentro de detalle de episodios
            if (depth < 3) mode = 'grid';
        }

        viewMode = mode;
        const preferenceKey = window.matchMedia?.('(max-width: 767px)').matches
            ? 'kraken_view_mobile'
            : 'kraken_view_desktop';
        localStorage.setItem(preferenceKey, mode);
        if (preferenceKey === 'kraken_view_desktop') localStorage.setItem('vortex_view', mode);

        // Actualizar botones DESKTOP
        const bG = document.getElementById('view-grid');
        const bL = document.getElementById('view-list');

        // Actualizar botones MÓVIL
        const bGMobile = document.getElementById('view-grid-mobile');
        const bLMobile = document.getElementById('view-list-mobile');

        // Aplicar clases a todos
        [bG, bGMobile].forEach(btn => {
            if (btn) btn.className = mode === 'grid' ? 'btn-view active' : 'btn-view';
        });

        [bL, bLMobile].forEach(btn => {
            if (btn) btn.className = mode === 'list' ? 'btn-view active' : 'btn-view';
        });
        renderLib();
    }
    /**
     * `renderSmartMixes()`
     * Construye las tarjetas de mixes inteligentes en la cabecera de la biblioteca de música.
     */
    function renderSmartMixes() {
        const mixesGrid = document.getElementById('smart-mixes-grid');
        if (!mixesGrid) return;

        mixesGrid.innerHTML = '';

        // 1. Crear mix de favoritos DINÁMICAMENTE
        const favFiles = libData.files.filter(f => f.rating === 1);
        let mixesToShow = [...(libData.smart_mixes || [])];

        if (favFiles.length > 0) {
            const favMix = {
                id: 'smart_favorites',
                name: 'Mis Favoritos',
                icon: 'fa-heart',
                files: favFiles,
                desc: 'Tu selección personal'
            };
            mixesToShow.unshift(favMix); // ⭐ Primero en la lista
        }

        const styles = {
            'smart_favorites': {
                from: 'from-emerald-600/20', to: 'to-black',
                border: 'border-emerald-500/50 hover:border-emerald-400',
                icon: 'text-emerald-500',
                glow: 'hover:shadow-[0_0_20px_rgba(16,185,129,0.3)]'
            },
            'smart_discover': { from: 'from-pink-500/15', to: 'to-rose-500/5', border: 'border-pink-500/30 hover:border-pink-400', icon: 'text-pink-400', glow: 'hover:shadow-[0_0_20px_rgba(244,114,182,0.2)]' },
            'smart_top50': { from: 'from-orange-500/10', to: 'to-red-500/5', border: 'border-orange-500/20 hover:border-orange-500', icon: 'text-orange-500', glow: '' },
            'smart_energy': { from: 'from-amber-500/15', to: 'to-yellow-500/5', border: 'border-amber-500/30 hover:border-amber-400', icon: 'text-amber-400', glow: '' },
            'smart_chill': { from: 'from-indigo-500/15', to: 'to-violet-500/5', border: 'border-indigo-500/30 hover:border-indigo-400', icon: 'text-indigo-400', glow: '' },
            'smart_new': { from: 'from-teal-500/10', to: 'to-cyan-500/5', border: 'border-teal-500/20 hover:border-teal-500', icon: 'text-teal-400', glow: '' },
            'smart_shuffle': { from: 'from-blue-500/10', to: 'to-indigo-500/5', border: 'border-blue-500/20 hover:border-blue-400', icon: 'text-blue-400', glow: '' },
            'smart_gems': { from: 'from-purple-500/10', to: 'to-pink-500/5', border: 'border-purple-500/20 hover:border-purple-400', icon: 'text-purple-400', glow: '' }
        };

        mixesToShow.forEach(mix => {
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
    }


    /**
     * `changeZoom(val)`
     * Ajusta el nivel de zoom (tamaño de columnas) en la cuadrícula de audio.
     */
    function changeZoom(val) {
        const idx = Math.min(2, Math.max(0, parseInt(val, 10) || 0));
        if (currentLibrary === 'video') {
            currentVideoZoomIndex = idx;
            localStorage.setItem('kraken_video_zoom', String(idx));
        } else {
            currentZoomIndex = idx;
            localStorage.setItem('kraken_audio_zoom', String(idx));
        }
        renderLib();
    }
    /**
     * `changeVideoZoom(val)`
     * Ajusta el tamaño de pósteres (S/M/L) en la cuadrícula de video.
     */
    function changeVideoZoom(val) {
        const idx = Math.min(2, Math.max(0, parseInt(val, 10) || 0));
        currentVideoZoomIndex = idx;
        localStorage.setItem('kraken_video_zoom', String(idx));
        const zoomSliderEl = document.getElementById('lib-zoom-slider');
        if (zoomSliderEl) zoomSliderEl.value = String(idx);
        renderLib();
    }

    /**
     * `openCurrentTrackArtist(event)`
     * Navega al perfil Hero del artista de la pista actual desde el mini-player, barra o reproductor ampliado.
     */
    window.openCurrentTrackArtist = function(event) {
        if (event) {
            event.preventDefault();
            event.stopPropagation();
        }
        const track = window._currentAudioTrackObj
            || (typeof playerQueue !== 'undefined' && Array.isArray(playerQueue) && typeof currentTrackIndex === 'number' && currentTrackIndex >= 0
                ? playerQueue[currentTrackIndex]
                : null)
            || window.KRAKEN_CONTROL_TARGET
            || null;
        if (!track || track.isPodcast || track.type === 'video') return;
        const artist = String(track.artist || '').trim();
        if (!artist || artist === 'Desconocido' || artist === 'KRAKEN SYSTEM' || artist === 'READY' || artist === 'Ready to play') return;

        if (typeof closeFullScreenPlayer === 'function') {
            try { closeFullScreenPlayer(true); } catch (_) {}
        }
        const qp = document.getElementById('queue-panel');
        if (qp) qp.classList.add('hidden');
        if (typeof currentLibrary !== 'undefined' && currentLibrary !== 'audio') {
            currentLibrary = 'audio';
            document.body.classList.remove('video-mode-active');
        }
        if (typeof ver === 'function') {
            const libView = document.getElementById('view-library');
            if (!libView || libView.classList.contains('hidden')) ver('library');
        }
        if (typeof verArtista === 'function') {
            verArtista(artist);
        }
    };
