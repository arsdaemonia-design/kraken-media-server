/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — app-init.js
 * Inicialización general de la aplicación (`initApp`), intervalos de sincronización (Radar, Alexa, Control Remoto, Descargas) y verificador de actualizaciones.
 * ============================================================================
 */

/**
 * `initApp()`
 * Inicializa el reproductor de audio, carga la biblioteca, activa los ciclos de radar/control remoto y verifica el estado del servidor.
 */
function initApp() {
    const verEl = document.getElementById('cast-status-top');
    if (verEl) verEl.textContent = 'v' + (window.OFFLINE_VERSION || window.APP_VERSION || '5.0.2');
    if (typeof window.syncRoleBasedUI === 'function') window.syncRoleBasedUI();
    if (typeof window.applyPhoneOrientationPolicy === 'function') {
        window.applyPhoneOrientationPolicy(false);
    }

    // A) CONFIGURAR AUDIO
    audioElement1 = document.getElementById('main-audio');
    audioElement2 = document.getElementById('crossfade-audio');
    audioElement = audioElement1;

    setupAudioElement(audioElement1);
    setupAudioElement(audioElement2);

    // B) RECUPERAR VOLUMEN
    const savedVol = localStorage.getItem('vortex_vol');
    if (savedVol) {
        setVolume(parseFloat(savedVol));
        const sliders = ['vol-slider', 'vol-slider-desktop'];
        sliders.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.value = savedVol;
        });
    }

    // C) ATAJOS DE TECLADO
    document.addEventListener('keydown', (e) => {
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : '';
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (e.target && e.target.isContentEditable)) return;
        if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
        if (e.code === 'ArrowRight') { e.preventDefault(); playNext(); }
        if (e.code === 'ArrowLeft') { e.preventDefault(); playPrevious(); }
    });

    // D) BUCLE PRINCIPAL (RADAR + ALEXA + DESCARGAS + SYNC)
    let _pollInFlight = false;
    let _seenActiveDownload = false;
    let _lastHandledDownloadDoneKey = null;
    async function _pollKrakenStatusOnce() {
        if ((typeof window.isOfflineModeEnabled === 'function' && window.isOfflineModeEnabled()) || !navigator.onLine) return;
        if (_pollInFlight) return;
        _pollInFlight = true;
        try {
            // --- 1. RADAR DE USUARIOS ---
            const titleEl = document.getElementById('player-title');
            const artistEl = document.getElementById('player-artist');

            // 1. CAMBIO: Resolver metadatos reales según si reproduce Video o Audio
            const currentTrack = playerQueue[currentTrackIndex];
            const playbackSnapshot = getKrakenPlaybackSnapshot();
            const activeVideoElement = document.querySelector('#cine-screen video, #artplayer-container video, #main-video');
            const hlsTimeOffset = Number(window.currentArtPlayer?._hlsTimeOffset || 0);
            const currentProgressTime = playbackSnapshot.media_type === 'video'
                ? (activeVideoElement ? (hlsTimeOffset + (activeVideoElement.currentTime || 0)) : 0)
                : (audioElement ? audioElement.currentTime : 0);
            const currentProgressDuration = playbackSnapshot.media_type === 'video'
                ? Math.max(
                    Number(window.currentVideoData?.duration || 0),
                    Number(window.currentVideoFile?.duration || 0),
                    activeVideoElement ? (hlsTimeOffset + (activeVideoElement.duration || 0)) : 0
                )
                : (audioElement ? audioElement.duration : 0);

            const currentVideo = window.currentVideoFile;
            let currentSongTitle = '';
            let currentArtistName = '';
            let currentMediaPath = '';

            if (playbackSnapshot.media_type === 'video') {
                currentSongTitle = currentVideo?.title || document.getElementById('cine-title')?.innerText || 'Película';
                currentArtistName = currentVideo?.folder || document.getElementById('cine-meta')?.innerText || 'Cine';
                currentMediaPath = currentVideo?.path || '';
            } else {
                currentSongTitle = (titleEl && titleEl.innerText !== 'Sin título') ? titleEl.innerText : (currentTrack ? (currentTrack.title || '') : '');
                currentArtistName = (artistEl && artistEl.innerText !== 'KRAKEN SYSTEM') ? artistEl.innerText : (currentTrack ? (currentTrack.artist || '') : '');
                currentMediaPath = currentTrack ? (currentTrack.path || '') : '';
            }

            // Mientras la barra muestra lo de otro aparato, este no está reproduciendo nada.
            const mirroring = playbackSnapshot.media_type !== 'video' && !playbackSnapshot.is_playing && Boolean(_getActiveRemoteTarget());
            if (mirroring) currentSongTitle = currentArtistName = currentMediaPath = '';

            const isDedicatedSpeakerOrTv = playbackSnapshot.device_type === 'tv' ||
                /tv|sala|comedor|soundbar|parlante|proyector/i.test(playbackSnapshot.device_name || '');

            const params = new URLSearchParams({
                sid: MY_SESSION_ID,
                user: MY_NAME,
                is_speaker: isDedicatedSpeakerOrTv ? 'true' : 'false',
                song: currentSongTitle,
                artist: currentArtistName,
                path: currentMediaPath,
                time: mirroring ? 0 : currentProgressTime,
                duration: mirroring ? 0 : currentProgressDuration,
                is_playing: playbackSnapshot.is_playing ? 'true' : 'false',
                volume: playbackSnapshot.volume,
                queue_length: mirroring ? 0 : playbackSnapshot.queue_length,
                shuffle: isShuffleOn,
                loop: loopMode,
                muted: Boolean(audioElement?.muted),
                current_index: playbackSnapshot.current_index,
                library_mode: playbackSnapshot.library_mode,
                device_name: playbackSnapshot.device_name,
                device_type: playbackSnapshot.device_type,
                media_type: playbackSnapshot.media_type
            });

            const authHeaders = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
                ? window.krakenAuth.headers()
                : {};
            const res = await fetch(`/status?${params.toString()}`, { headers: authHeaders });
            if (!res.ok) {
                if (res.status === 403) {
                    try {
                        const errData = await res.json();
                        if (errData && (errData.auth_expired || errData.expired)) {
                            window.krakenAuth?.logout();
                            showToast(errData.error || 'Tu acceso ha expirado', 'error');
                        }
                    } catch (_) {}
                }
                return;
            }
            let d;
            try {
                d = await res.json();
            } catch (jsonErr) {
                return;
            }
            if (!d || typeof d !== 'object') {
                return;
            }

            // --- ASIGNAR IDENTIDAD DEL USUARIO (desde JWT local o CF legacy) ---
            if (d.my_email) {
                const firstTime = !window.MY_EMAIL;
                window.MY_EMAIL = d.my_email;
                if (firstTime && !window.libData && !window._cargarLibPromise) {
                    cargarLib(false);
                }
            }

            if (Array.isArray(d.watch_party_rooms)) {
                window.LAST_WATCH_PARTY_ROOMS = d.watch_party_rooms;
                window.krkSyncHostedRoom?.(d.hosted_room || null);
                if (typeof window.syncCinemaRoomsMenuBadges === 'function') {
                    window.syncCinemaRoomsMenuBadges();
                }
            }

            if (d.online_users) {
                drawUserRadar(d.online_users);
                const drawerBadge = document.getElementById('account-drawer-online-badge');
                if (drawerBadge) {
                    const uniqueNames = new Set((d.online_users || []).filter(u => u && u.session_id && u.name).map(u => String(u.name).trim().toLowerCase()));
                    drawerBadge.textContent = String(Math.max(1, uniqueNames.size));
                }
            }
            krkPublishQueue(d.is_controlled);
            // Una respuesta pedida justo antes de soltar el control no debe volver a tomarlo.
            if (d.controlled_target && Date.now() - (window._krkUnlinkedAt || 0) > 4000) {
                applyControlledTargetState(d.controlled_target);
            } else if (!window.KRAKEN_PLAYBACK_TARGET && !window._activeCineRemoteData?.targetSid) {
                applyControlledTargetState(null);
            }
            // --- 2. ALEXA ---
            const cmd = d.last_command;
            if (typeof window.lastProcessedTime === 'undefined') window.lastProcessedTime = 0;

            if (cmd && cmd.time > window.lastProcessedTime) {
                const now = Date.now() / 1000;
                if (now - cmd.time < 60) {
                    console.log("🔥 COMANDO:", cmd);
                    window.lastProcessedTime = cmd.time;
                    if (cmd.action === 'play_mix') {
                        activarModoRadio();
                        showToast("🤖 Alexa: Modo Radio", "success");
                    }
                }
            }

            // --- 2.5 REMOTE CONTROL (EL TITIRITERO) ---
            if (Array.isArray(d.remote_commands) && d.remote_commands.length) {
                d.remote_commands.forEach(cmd => applyRemoteCommand(cmd));
            } else if (d.remote_command) {
                applyRemoteCommand({
                    action: d.remote_command,
                    from_name: d.from_name || 'Alguien',
                    from_sid: d.from_sid || ''
                });
            }

            // --- 2.6 ESCANEO DE BIBLIOTECA EN SEGUNDO PLANO ---
            if (d.rescan_status && typeof window.syncRescanProgressUI === 'function') {
                window.syncRescanProgressUI(d.rescan_status);
                if (d.rescan_status.active && typeof window.ensureRescanPolling === 'function') {
                    window.ensureRescanPolling({ seenActive: true });
                }
            }

            // --- 3. DESCARGAS ---
            const dlBar = document.getElementById('dl-progress');
            if (d.failed) {
                if (dlBar) dlBar.classList.add('hidden');
                const failMsg = d.details || "Error descarga";
                if (window._lastDlFailedShown !== failMsg) {
                    window._lastDlFailedShown = failMsg;
                    showToast(failMsg, "error");
                }
                _seenActiveDownload = false;
                if (_lastHandledDownloadDoneKey === null) _lastHandledDownloadDoneKey = '';
            } else {
                window._lastDlFailedShown = null;
                if (d.active) {
                    _seenActiveDownload = true;
                    if (dlBar) dlBar.classList.remove('hidden');
                    const pEl = document.getElementById('dl-percent');
                    const fEl = document.getElementById('dl-filename');
                    const bEl = document.getElementById('dl-bar');

                    if (pEl) pEl.innerText = d.percent;
                    if (fEl) fEl.innerText = d.filename;
                    if (bEl) bEl.style.width = d.percent;
                    const iEl = document.getElementById('dl-details');
                    if (iEl && !window._dlRunning) iEl.innerText = d.details || '';
                } else if (d.percent === "100%") {
                    if (dlBar) dlBar.classList.add('hidden');
                    const pEl = document.getElementById('dl-percent');
                    const doneKey = String(d.completed_at || 'done_100');
                    if (pEl) pEl.innerText = '100%';
                    if (_lastHandledDownloadDoneKey === null && !_seenActiveDownload) {
                        _lastHandledDownloadDoneKey = doneKey;
                    } else if (_seenActiveDownload || (_lastHandledDownloadDoneKey !== null && _lastHandledDownloadDoneKey !== doneKey)) {
                        _seenActiveDownload = false;
                        _lastHandledDownloadDoneKey = doneKey;
                        cargarLib(true);
                        cargarHistorial();
                    }
                } else {
                    _seenActiveDownload = false;
                    if (_lastHandledDownloadDoneKey === null) _lastHandledDownloadDoneKey = '';
                }
            }
        } catch (error) {
            console.error("Error en bucle:", error);
        } finally {
            _pollInFlight = false;
        }
    }

    window.pushKrakenStatusNow = function () {
        if (window._krkPushStatusTimer) clearTimeout(window._krkPushStatusTimer);
        window._krkPushStatusTimer = setTimeout(() => {
            _pollKrakenStatusOnce();
        }, 150);
    };

    const loop = setInterval(_pollKrakenStatusOnce, 2000);
    if (typeof window.initKrakenRealtimeEvents === 'function') {
        window.initKrakenRealtimeEvents();
    }

    // E) INICIALIZACIÓN FINAL
    ver('library');
    setView(viewMode);

    if (typeof initLazyLoader === 'function') {
        initLazyLoader();
    }

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeSidebar();
    });

    // Verificar de inmediato si el servidor ya tiene un escaneo de biblioteca activo
    fetch('/estado', { cache: 'no-store' })
        .then(r => r.ok ? r.json() : null)
        .then(data => {
            const st = data && data.rescan_status;
            if (st && typeof window.syncRescanProgressUI === 'function') {
                window.syncRescanProgressUI(st);
                if (st.active && typeof window.ensureRescanPolling === 'function') {
                    window.ensureRescanPolling({ seenActive: true });
                }
            }
        })
        .catch(() => {});
}

// ========================================
    // AUTO-UPDATE CHECK (GitHub Releases)
    // ========================================
    /**
     * `checkForUpdates()`
     * Consulta la API de GitHub Releases para notificar si existe una nueva versión de Kraken Media Server.
     */
    async function checkForUpdates() {
        try {
            // Verificar si el usuario cerró el banner recientemente
            const dismissedData = localStorage.getItem('update_banner_dismissed');
            if (dismissedData) {
                const { version, date } = JSON.parse(dismissedData);
                const daysSinceDismissed = (Date.now() - date) / (1000 * 60 * 60 * 24);
                // Si cerró hace menos de 7 días y es la misma versión, no mostrar
                if (daysSinceDismissed < 7) {
                    console.log(`Update banner dismissed for ${version}, ${daysSinceDismissed.toFixed(1)} days ago`);
                    return;
                }
            }

            const currentVersionRaw = typeof APP_VERSION !== 'undefined' ? APP_VERSION : '0.0';
            const res = await fetch(`/api/check_update?current_version=${encodeURIComponent(currentVersionRaw)}`);
            const data = await res.json();

            if (data.has_update) {
                const newVersionRaw = data.version;

                // Normalizar y comparar versiones numericamente (4.10 > 4.9)
                const normalizeVersion = (v) => {
                    if (!v) return '0.0.0';
                    return v.toString().toLowerCase().replace(/^v\s*/, '').trim();
                };
                const toTuple = (v) => {
                    const parts = normalizeVersion(v).match(/\d+/g) || [];
                    const nums = parts.slice(0, 3).map(n => parseInt(n, 10));
                    while (nums.length < 3) nums.push(0);
                    return nums;
                };
                const compareVersion = (a, b) => {
                    const av = toTuple(a);
                    const bv = toTuple(b);
                    for (let i = 0; i < 3; i++) {
                        if (av[i] > bv[i]) return 1;
                        if (av[i] < bv[i]) return -1;
                    }
                    return 0;
                };

                const currentVersion = normalizeVersion(currentVersionRaw);
                const newVersion = normalizeVersion(newVersionRaw);

                console.log(`Version check: local=${currentVersionRaw}→${currentVersion}, remote=${newVersionRaw}→${newVersion}`);

                // Solo mostrar si la remota es estrictamente mayor
                if (compareVersion(newVersion, currentVersion) > 0) {
                    const releaseFallback = `https://github.com/${window.GITHUB_REPO}/releases`;
                    const targetDownloadUrl = (data && data.download_url) ? data.download_url : releaseFallback;
                    // Crear banner de actualización
                    const banner = document.createElement('div');
                    banner.id = 'update-banner';
                    banner.className = 'fixed top-0 left-0 right-0 bg-gradient-to-r from-purple-600 to-indigo-600 text-white py-2 px-4 z-[99999] flex items-center justify-center gap-4 shadow-lg';
                    banner.innerHTML = `
  <span class="text-sm font-bold">
    <i class="fa-solid fa-download mr-2"></i>Nueva versión ${newVersion} disponible
  </span>
  <button type="button" id="btn-update-download"
    class="bg-white text-purple-700 px-4 py-1 rounded-full text-xs font-bold hover:bg-purple-100 transition">
    Descargar
  </button>
  <button onclick="dismissUpdateBanner('${newVersion}')" class="text-white/70 hover:text-white">
    <i class="fa-solid fa-xmark"></i>
  </button>
`;
                    document.body.appendChild(banner);
                    const dlBtn = document.getElementById('btn-update-download');
                    if (dlBtn) dlBtn.addEventListener('click', () => window.open(targetDownloadUrl, '_blank'));
                }
            }
        } catch (e) {
            console.log('Check update failed:', e);
        }
    }

    // Función para cerrar el banner y recordar por 7 días
    /**
     * `dismissUpdateBanner(version)`
     * Oculta el aviso de actualización y recuerda la decisión en `localStorage`.
     */
    function dismissUpdateBanner(version) {
        const banner = document.getElementById('update-banner');
        if (banner) banner.remove();

        // Guardar en localStorage: versión y fecha de cierre
        localStorage.setItem('update_banner_dismissed', JSON.stringify({
            version: version,
            date: Date.now()
        }));
        console.log(`Update banner dismissed for version ${version}`);
    }

    // Check for updates (no bloquea el inicio)
    checkForUpdates();
