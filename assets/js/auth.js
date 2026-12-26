/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — auth.js
 * Sistema de autenticación JWT (`window.krakenAuth`), interceptor global de `fetch` (Bearer + X-Master-Pin) y pantalla de login/registro.
 * ============================================================================
 */

// ═══ KRAKEN AUTH SYSTEM ═══
    (function () {
        const AUTH_KEY = 'kraken_auth_token';
        const USER_KEY = 'kraken_user';

        // Auto-inicializar identidad en memoria si hay sesión guardada
        try {
            const rawStored = localStorage.getItem(USER_KEY);
            if (rawStored) {
                const parsedStored = rawStored.startsWith('{') ? JSON.parse(rawStored) : { username: rawStored };
                if (parsedStored.email) window.MY_EMAIL = parsedStored.email;
                if (parsedStored.username) {
                    window.MY_NAME = parsedStored.username;
                    if (typeof MY_NAME !== 'undefined') MY_NAME = parsedStored.username;
                }
                window.MY_IS_SUPERADMIN = Boolean(parsedStored.is_superadmin);
            }
        } catch (_) {}

        window.isCurrentUserSuperAdmin = function () {
            if (typeof window.MY_IS_SUPERADMIN === 'boolean' && window.MY_IS_SUPERADMIN) return true;
            try {
                const u = JSON.parse(localStorage.getItem(USER_KEY) || '{}');
                return Boolean(u && u.is_superadmin);
            } catch (_) {
                return false;
            }
        };

        window.syncRoleBasedUI = function () {
            const isAdmin = window.isCurrentUserSuperAdmin();
            const user = window.krakenAuth?.getUser ? window.krakenAuth.getUser() : {};
            const displayName = window.MY_NAME || user.username || 'U';
            const initial = String(displayName || 'U').trim().charAt(0).toUpperCase() || 'U';

            // 1. Avatar de cuenta en la barra superior
            const topBtn = document.getElementById('topbar-account-btn');
            if (topBtn) {
                topBtn.style.borderColor = isAdmin ? 'rgba(250, 204, 21, 0.55)' : 'rgba(255, 255, 255, 0.18)';
                if (user.avatar_url) {
                    topBtn.innerHTML = `<img src="${user.avatar_url}" alt="${initial}" class="w-full h-full object-cover" onerror="this.remove(); this.parentElement.textContent='${initial}';">`;
                } else {
                    topBtn.innerHTML = `<span class="text-xs font-black text-white">${initial}</span>`;
                }
                topBtn.title = `${displayName}${isAdmin ? ' (Admin)' : ''}`;
            }

            // 2. Sidebar adaptado por rol (solo Admin ve Descargar / Sincronizar / Duplicados)
            const navDl = document.getElementById('nav-downloader');
            const btnRescan = document.getElementById('btn-rescan');
            const btnDup = document.getElementById('btn-duplicates');
            const btnSettings = document.getElementById('btn-settings');

            if (navDl) navDl.classList.toggle('hidden', !isAdmin);
            if (btnRescan) btnRescan.classList.toggle('hidden', !isAdmin);
            if (btnDup) btnDup.classList.toggle('hidden', !isAdmin);
            const batchEditBtn = document.getElementById('batch-btn-edit');
            const batchDelBtn = document.getElementById('batch-btn-delete');
            if (batchEditBtn) batchEditBtn.classList.toggle('hidden', !isAdmin);
            if (batchDelBtn) batchDelBtn.classList.toggle('hidden', !isAdmin);
            if (btnSettings) {
                btnSettings.classList.toggle('col-span-3', !isAdmin);
                btnSettings.classList.toggle('flex-row', !isAdmin);
                btnSettings.classList.toggle('py-2.5', !isAdmin);
            }
        };

        window.krakenAuth = {
            getToken: () => localStorage.getItem(AUTH_KEY),
            getUser: () => { try { return JSON.parse(localStorage.getItem(USER_KEY) || '{}'); } catch (e) { return {}; } },
            setAuth: (token, user) => {
                localStorage.setItem(AUTH_KEY, token);
                localStorage.setItem(USER_KEY, JSON.stringify(user));
                window.MY_EMAIL = user.email;
                window.MY_NAME = user.username;
                window.MY_IS_SUPERADMIN = Boolean(user && user.is_superadmin);
                if (typeof MY_NAME !== 'undefined') MY_NAME = user.username;
                if (typeof window.syncRoleBasedUI === 'function') window.syncRoleBasedUI();
            },
            logout: () => {
                localStorage.removeItem(AUTH_KEY);
                localStorage.removeItem(USER_KEY);
                try { sessionStorage.removeItem('kraken_master_pin'); } catch (_) {}
                window.MY_EMAIL = '';
                window.MY_NAME = '';
                window.MY_IS_SUPERADMIN = false;
                window.kraken_auth_token = null;
                window.kraken_user = null;
                window.libData = null;
                window.netflixActiveCategory = '';
                window.krakenVideoProgress = {};
                if (typeof selectedFiles !== 'undefined' && selectedFiles && typeof selectedFiles.clear === 'function') {
                    selectedFiles.clear();
                }
                window.KRAKEN_PLAYBACK_TARGET = null;
                window.KRAKEN_CONTROL_TARGET = null;
                try {
                    const pBar = document.getElementById('player-bar');
                    if (pBar) pBar.classList.add('hidden');
                    document.body.classList.remove('player-active');
                    if (window._krkEventSource) {
                        window._krkEventSource.close();
                        window._krkEventSource = null;
                    }
                    if (typeof audioElement1 !== 'undefined' && audioElement1) audioElement1.pause();
                    if (typeof audioElement2 !== 'undefined' && audioElement2) audioElement2.pause();
                    if (typeof audioElement !== 'undefined' && audioElement) {
                        audioElement.pause();
                        audioElement.removeAttribute('src');
                    }
                    if (window.currentArtPlayer && typeof window.currentArtPlayer.pause === 'function') {
                        window.currentArtPlayer.pause();
                    }
                    document.querySelectorAll('#cine-screen video, #artplayer-container video, #main-video, video').forEach(v => {
                        try { v.pause(); } catch (_) {}
                    });
                } catch (_) {}
                try {
                    ['cine-remote-modal', 'control-modal', 'connect-devices-modal', 'radar-activity-modal', 'incoming-watch-party-modal', 'cine-remote-mini-pill'].forEach(id => {
                        document.getElementById(id)?.remove();
                    });
                } catch (_) {}
                showAuthScreen();
            },
            headers: () => {
                const token = localStorage.getItem(AUTH_KEY);
                return token ? {
                    'Authorization': 'Bearer ' + token,
                    'X-Master-Pin': sessionStorage.getItem('kraken_master_pin') || ''
                } : {};
            }
        };

        try {
            const _initToken = localStorage.getItem(AUTH_KEY);
            if (_initToken) {
                const _initUser = JSON.parse(localStorage.getItem(USER_KEY) || 'null');
                if (_initUser && (_initUser.email || _initUser.username)) {
                    window.MY_EMAIL = _initUser.email || '';
                    window.MY_NAME = _initUser.username || 'Usuario';
                    window.MY_IS_SUPERADMIN = Boolean(_initUser.is_superadmin);
                }
            } else {
                window.MY_EMAIL = '';
                window.MY_IS_SUPERADMIN = false;
            }
        } catch (_) {
            window.MY_EMAIL = '';
            window.MY_IS_SUPERADMIN = false;
        }

        const originalFetch = window.fetch;
        window.fetch = function (url, options = {}) {
            const token = localStorage.getItem(AUTH_KEY);
            const masterPin = sessionStorage.getItem('kraken_master_pin');
            const isSameOrigin = typeof url === 'string' && (url.startsWith('/') || url.startsWith(window.location.origin));
            const hadToken = Boolean(token);

            if ((token || masterPin) && isSameOrigin) {
                options.headers = options.headers || {};
                if (options.headers instanceof Headers) {
                    if (token && !options.headers.has('Authorization')) options.headers.set('Authorization', 'Bearer ' + token);
                    if (masterPin && !options.headers.has('X-Master-Pin')) options.headers.set('X-Master-Pin', masterPin);
                } else {
                    if (token && !options.headers['Authorization']) options.headers['Authorization'] = 'Bearer ' + token;
                    if (masterPin && !options.headers['X-Master-Pin']) options.headers['X-Master-Pin'] = masterPin;
                }
            }

            const p = originalFetch.call(this, url, options);
            if (!isSameOrigin || !hadToken) return p;

            return p.then(async (res) => {
                if (res && res.status === 403 && !url.includes('/api/auth/login') && !url.includes('/api/auth/register')) {
                    try {
                        const errData = await res.clone().json();
                        if (errData && (errData.auth_expired || errData.expired) && !window._krkHandlingExpiredAuth) {
                            window._krkHandlingExpiredAuth = true;
                            const msg = errData.error || errData.msg || 'Tu sesión o prueba beta ha expirado.';
                            if (window.krakenAuth && typeof window.krakenAuth.logout === 'function') {
                                window.krakenAuth.logout();
                            }
                            if (typeof showToast === 'function') showToast(msg, 'error');
                            setTimeout(() => { window._krkHandlingExpiredAuth = false; }, 3000);
                        }
                    } catch (_) {}
                }
                return res;
            });
        };

        function applyOfflineCachedAuth(cachedUser, screen) {
            if (!cachedUser) return;
            window.MY_EMAIL = cachedUser.email || '';
            window.MY_NAME = cachedUser.username || 'Usuario';
            if (typeof MY_NAME !== 'undefined') MY_NAME = window.MY_NAME;
            window.MY_IS_SUPERADMIN = Boolean(cachedUser.is_superadmin);
            if (typeof window.syncRoleBasedUI === 'function') window.syncRoleBasedUI();
            if (screen) screen.style.display = 'none';
            const loader = document.getElementById('loader');
            if (loader) {
                loader.classList.add('hidden');
                loader.style.display = 'none';
            }
            console.log('[AUTH] Offline fallback auth using cached user:', window.MY_EMAIL);
        }

        window.addEventListener('DOMContentLoaded', async () => {
            console.log('[AUTH] DOMContentLoaded fired');
            const manualOffline = localStorage.getItem('kraken-offline-mode') === '1';
            const screen = document.getElementById('kraken-auth-screen');
            console.log('[AUTH] Auth screen element:', screen);
            const token = localStorage.getItem(AUTH_KEY);
            console.log('[AUTH] Token found:', token ? 'yes' : 'no');
            let cachedUser = null;
            try { cachedUser = JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch (_) {}

            if (token && cachedUser && (cachedUser.email || cachedUser.username) && (!navigator.onLine || manualOffline)) {
                applyOfflineCachedAuth(cachedUser, screen);
                return;
            }

            // Cargar config pública (dominio para Cast, etc.) en paralelo sin bloquear el arranque
            if (navigator.onLine && !manualOffline) {
                const cfgCtrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
                const cfgTimer = setTimeout(() => { if (cfgCtrl) cfgCtrl.abort(); }, 2500);
                originalFetch('/api/config/public', cfgCtrl ? { signal: cfgCtrl.signal } : {})
                    .then(pubCfg => pubCfg.ok ? pubCfg.json() : null)
                    .then(cfg => {
                        if (cfg && cfg.cast_public_url) {
                            window.__krakenPublicUrl = cfg.cast_public_url.replace(/\/+$/, '');
                        }
                    })
                    .catch(e => {
                        console.warn('[CONFIG] No se pudo cargar config pública:', e);
                    })
                    .finally(() => {
                        clearTimeout(cfgTimer);
                    });
            }

            if (token) {
                const preloadedEmail = (cachedUser && cachedUser.email) ? String(cachedUser.email) : '';
                if (preloadedEmail && typeof cargarLib === 'function' && !window.libData) {
                    window.MY_EMAIL = preloadedEmail;
                    cargarLib(false);
                }
                const verifyCtrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
                const verifyTimer = setTimeout(() => { if (verifyCtrl) verifyCtrl.abort(); }, 4500);
                try {
                    const res = await originalFetch('/api/auth/verify', {
                        headers: {
                            'Authorization': 'Bearer ' + token,
                            'X-Master-Pin': sessionStorage.getItem('kraken_master_pin') || ''
                        },
                        signal: verifyCtrl ? verifyCtrl.signal : undefined
                    });
                    const data = await res.json();
                    console.log('[AUTH] Verify response:', data);
                    if (data.valid) {
                        let prevUser = cachedUser || {};
                        const refreshedUser = {
                            ...prevUser,
                            email: data.email || prevUser.email || '',
                            username: data.username || prevUser.username || 'Usuario',
                            avatar_url: (data.avatar_url !== undefined) ? data.avatar_url : prevUser.avatar_url,
                            is_superadmin: Boolean(data.is_superadmin),
                            role: data.role || prevUser.role || (data.is_superadmin ? 'admin' : 'user'),
                            trial_expires_at: (data.trial_expires_at !== undefined) ? data.trial_expires_at : prevUser.trial_expires_at
                        };
                        try { localStorage.setItem(USER_KEY, JSON.stringify(refreshedUser)); } catch (_) {}
                        const emailChanged = preloadedEmail && refreshedUser.email && preloadedEmail.toLowerCase() !== String(refreshedUser.email).toLowerCase();
                        window.MY_EMAIL = refreshedUser.email;
                        window.MY_NAME = refreshedUser.username;
                        if (typeof MY_NAME !== 'undefined') MY_NAME = refreshedUser.username;
                        window.MY_IS_SUPERADMIN = Boolean(data.is_superadmin);
                        if (typeof window.syncRoleBasedUI === 'function') window.syncRoleBasedUI();
                        screen.style.display = 'none';
                        if (!window.libData && typeof window.showAppLoader === 'function') {
                            window.showAppLoader('Cargando tu biblioteca...');
                        }
                        if (typeof cargarLib === 'function' && ((!window.libData && !window._cargarLibPromise) || emailChanged)) {
                            cargarLib(emailChanged);
                        }
                        console.log('[AUTH] Token valid, hiding auth screen');
                        return;
                    }
                    window.libData = null;
                    window.MY_EMAIL = '';
                    if (res.status === 403 && (data.expired || data.auth_expired)) {
                        localStorage.removeItem(AUTH_KEY);
                        localStorage.removeItem(USER_KEY);
                        window.MY_EMAIL = '';
                        if (typeof showToast === 'function') showToast(data.error || 'Tu acceso beta ha expirado.', 'error');
                    }
                } catch (e) {
                    console.log('[AUTH] Verify error:', e);
                    const isOfflineFallback = !navigator.onLine ||
                        localStorage.getItem('kraken-offline-mode') === '1' ||
                        (e instanceof TypeError) ||
                        (e && e.name === 'AbortError');
                    if (cachedUser && (cachedUser.email || cachedUser.username) && isOfflineFallback) {
                        applyOfflineCachedAuth(cachedUser, screen);
                        return;
                    }
                } finally {
                    clearTimeout(verifyTimer);
                }
            }
            console.log('[AUTH] Showing auth screen...');
            showAuthScreen();
        });
    })();

/**
 * `showAuthScreen()`
 * Muestra la pantalla de inicio de sesión o registro verificando si existen usuarios en el servidor.
 */
async function showAuthScreen() {
    console.log('[AUTH] showAuthScreen called');
    window.MY_EMAIL = '';
    window.MY_IS_SUPERADMIN = false;
    const loader = document.getElementById('loader');
    if (loader) {
        loader.classList.add('hidden');
        loader.style.display = 'none';
    }
    const screen = document.getElementById('kraken-auth-screen');
    console.log('[AUTH] Screen element:', screen);
    screen.style.display = 'flex';
    toggleQrLoginPanel(false);

    try {
        console.log('[AUTH] Fetching /api/auth/users...');
        const res = await fetch('/api/auth/users');
        console.log('[AUTH] Response status:', res.status);
        const data = await res.json();
        console.log('[AUTH] Response data:', data);
        window._cachedUsers = data.users || [];

        if (!data.has_admin) {
            console.log('[AUTH] No admin, showing register');
            showRegister(false);
        } else if (data.users.length > 0) {
            console.log('[AUTH] Showing user select with', data.users.length, 'users');
            showUserSelect();
            renderUsers(data.users);
        } else {
            console.log('[AUTH] No users, showing register');
            showRegister(false);
        }
    } catch (e) {
        console.error('[AUTH] Auth error:', e);
        showRegister(false);
    }
}

const PROFILE_ACCENT_PALETTE = ['#10b981', '#06b6d4', '#8b5cf6', '#f59e0b', '#f43f5e', '#6366f1'];
const MAX_VISIBLE_PROFILES = 6;
window._authShowAllProfiles = false;

function getProfileAccentColor(user, idx = 0) {
    const raw = (user && typeof user.theme_color === 'string') ? user.theme_color.trim() : '';
    if (/^#[0-9a-f]{3,8}$/i.test(raw)) return raw;
    const key = String(user?.email || user?.username || idx);
    let hash = 0;
    for (let i = 0; i < key.length; i++) {
        hash = ((hash << 5) - hash) + key.charCodeAt(i);
        hash |= 0;
    }
    return PROFILE_ACCENT_PALETTE[Math.abs(hash + idx) % PROFILE_ACCENT_PALETTE.length];
}

function toggleShowAllAuthProfiles() {
    window._authShowAllProfiles = !window._authShowAllProfiles;
    const list = window._lastRenderedAuthUsers || window._cachedUsers || [];
    renderUsers(list);
}

/**
 * `renderUsers(users)`
 * Renderiza la cuadrícula de perfiles de usuario ('¿Quién está viendo?') en la pantalla de login.
 */
function renderUsers(users) {
    const safeUsers = Array.isArray(users) ? users : [];
    window._lastRenderedAuthUsers = safeUsers;
    console.log('[AUTH] Rendering users:', safeUsers.map(u => ({ email: u.email, username: u.username, has_avatar: !!u.avatar_url })));
    const grid = document.getElementById('auth-users-grid');
    const moreWrap = document.getElementById('auth-users-more-wrap');
    if (!grid) return;

    const hasOverflow = safeUsers.length > MAX_VISIBLE_PROFILES;
    const visibleUsers = (hasOverflow && !window._authShowAllProfiles)
        ? safeUsers.slice(0, MAX_VISIBLE_PROFILES)
        : safeUsers;

    grid.innerHTML = visibleUsers.map((u, idx) => {
        const displayName = u.username || 'Usuario';
        const initial = displayName.charAt(0).toUpperCase();
        const accent = getProfileAccentColor(u, idx);
        const safeEmail = String(u.email || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
        const roleBadge = u.is_expired
            ? '<span class="px-1.5 py-0.5 rounded-md bg-red-500/80 text-white text-[9px] font-black tracking-wider shadow">EXPIRADO</span>'
            : (u.is_superadmin
                ? '<span class="w-6 h-6 rounded-lg bg-black/75 border border-yellow-400/50 text-yellow-400 text-xs flex items-center justify-center shadow" title="Admin">👑</span>'
                : (u.role === 'beta'
                    ? '<span class="px-1.5 py-0.5 rounded-md bg-purple-600/85 text-white text-[9px] font-black tracking-wider shadow">BETA</span>'
                    : ''));

        return `
        <button type="button" onclick="selectUser('${safeEmail}')"
             class="rounded-2xl p-3 sm:p-3.5 bg-[#0f1217] hover:bg-[#171c24] border border-white/15 hover:border-emerald-400/50 shadow-xl cursor-pointer transition-all duration-200 group flex flex-col items-center gap-2.5 text-center focus:outline-none">
            <div class="w-24 h-24 sm:w-28 sm:h-28 rounded-2xl flex items-center justify-center text-3xl font-black text-white overflow-hidden shadow-xl group-hover:scale-105 transition-transform duration-200 relative"
                 style="background: linear-gradient(135deg, ${accent}dd, ${accent}44); border: 2px solid ${accent}88; box-shadow: 0 10px 28px -8px ${accent}66;">
                ${u.avatar_url
                    ? `<img src="${u.avatar_url}" alt="${displayName.replace(/"/g, '&quot;')}" class="w-full h-full object-cover absolute inset-0"
                            onerror="this.remove(); this.parentElement.appendChild(document.createTextNode('${initial.replace(/'/g, "\\'")}'))">`
                    : `<span>${initial}</span>`}
                <div class="absolute inset-0 bg-gradient-to-t from-black/55 via-transparent to-transparent pointer-events-none"></div>
                ${roleBadge ? `<div class="absolute top-1.5 right-1.5 z-10">${roleBadge}</div>` : ''}
            </div>
            <div class="w-full px-1">
                <span class="block text-white text-sm font-bold truncate group-hover:text-emerald-300 transition-colors">${displayName}</span>
                <span class="block text-[10px] font-semibold tracking-wider uppercase mt-0.5 opacity-75" style="color: ${accent};">
                    ${u.is_superadmin ? 'Administrador' : (u.role === 'beta' ? 'Invitado Beta' : 'Perfil')}
                </span>
            </div>
        </button>`;
    }).join('');

    if (moreWrap) {
        if (hasOverflow) {
            const hiddenCount = safeUsers.length - MAX_VISIBLE_PROFILES;
            moreWrap.classList.remove('hidden');
            moreWrap.innerHTML = `
                <button type="button" onclick="toggleShowAllAuthProfiles()"
                    class="w-full py-2.5 px-4 rounded-xl bg-white/[0.04] hover:bg-white/[0.09] border border-white/10 hover:border-emerald-500/40 text-xs font-bold text-zinc-300 hover:text-emerald-300 flex items-center justify-center gap-2 transition">
                    <i class="fa-solid ${window._authShowAllProfiles ? 'fa-chevron-up' : 'fa-chevron-down'} text-[10px] text-emerald-400"></i>
                    <span>${window._authShowAllProfiles ? 'Mostrar menos perfiles' : `Mostrar ${hiddenCount} ${hiddenCount === 1 ? 'perfil más' : 'perfiles más'}`}</span>
                </button>`;
        } else {
            moreWrap.classList.add('hidden');
            moreWrap.innerHTML = '';
        }
    }
}

window._selectedUserEmail = '';

/**
 * `selectUser(email)`
 * Selecciona un perfil de usuario e inicia el paso de ingreso de contraseña.
 */
function selectUser(email) {
    window._selectedUserEmail = email;
    showPasswordEntry(email);
}

/**
 * `showUserSelect()`
 * Vuelve a la vista de selección de perfiles en la pantalla de autenticación.
 */
function showUserSelect() {
    window._authShowAllProfiles = false;
    document.getElementById('auth-user-select').style.display = 'block';
    document.getElementById('auth-password-entry').style.display = 'none';
    document.getElementById('auth-register').style.display = 'none';
    document.getElementById('auth-invite').style.display = 'none';
    if (Array.isArray(window._cachedUsers) && window._cachedUsers.length) {
        renderUsers(window._cachedUsers);
    }
}

/**
 * `showPasswordEntry(email)`
 * Muestra el formulario de contraseña para el usuario seleccionado.
 */
function showPasswordEntry(email) {
    document.getElementById('auth-user-select').style.display = 'none';
    document.getElementById('auth-password-entry').style.display = 'block';
    document.getElementById('auth-register').style.display = 'none';
    document.getElementById('auth-invite').style.display = 'none';
    document.getElementById('auth-password-input').value = '';
    document.getElementById('auth-code-input').value = '';
    document.getElementById('auth-code-box').style.display = 'none';
    document.getElementById('auth-password-error').style.display = 'none';
    document.getElementById('auth-password-input').focus();

    // Mostrar nombre y color de acento del usuario
    const users = window._cachedUsers || [];
    const idx = users.findIndex(u => u.email === email);
    const user = idx >= 0 ? users[idx] : null;
    const accent = getProfileAccentColor(user || { email }, Math.max(0, idx));
    document.getElementById('auth-password-name').textContent = user ? user.username : email;

    // Mostrar avatar del usuario en caja cuadrada redondeada
    const avatarDiv = document.getElementById('auth-password-avatar');
    const displayName = user ? (user.username || email) : email;
    avatarDiv.style.background = `linear-gradient(135deg, ${accent}dd, ${accent}44)`;
    avatarDiv.style.borderColor = `${accent}aa`;
    avatarDiv.style.boxShadow = `0 12px 32px -8px ${accent}80`;

    if (user && user.avatar_url) {
        avatarDiv.innerHTML = `<img src="${user.avatar_url}" class="w-full h-full object-cover" onerror="this.remove(); this.parentElement.appendChild(document.createTextNode('${displayName.charAt(0).toUpperCase()}'))">`;
    } else {
        avatarDiv.innerHTML = displayName.charAt(0).toUpperCase();
    }
}

/**
 * `showRegister(withInvite)`
 * Muestra el formulario de registro de nueva cuenta (administrador inicial o con código de invitación).
 */
window._selectedRegAvatar = '';

/**
 * Carga la galería de avatares disponibles en el formulario de registro.
 */
async function loadRegisterAvatars() {
    const grid = document.getElementById('auth-reg-avatar-grid');
    if (!grid) return;
    if (grid.dataset.loaded === '1' && grid.children.length > 0) return;

    try {
        const res = await fetch('/api/avatars');
        const data = await res.json();
        const avatars = Array.isArray(data.avatars) ? data.avatars : [];
        if (!avatars.length) {
            grid.innerHTML = '<div class="col-span-6 text-[11px] text-zinc-500">No hay avatares disponibles</div>';
            return;
        }
        grid.innerHTML = avatars.map((url) => `
            <button type="button" onclick="selectRegisterAvatar('${url}')" data-avatar-url="${url}"
                class="auth-avatar-opt w-10 h-10 rounded-full overflow-hidden border-2 border-white/10 hover:border-emerald-400 transition-all hover:scale-105 bg-black/40">
                <img src="${url}" class="w-full h-full object-cover" loading="lazy">
            </button>
        `).join('');
        grid.dataset.loaded = '1';
        if (!window._selectedRegAvatar) {
            selectRegisterAvatar(avatars[0]);
        }
    } catch (e) {
        console.warn('[AUTH] No se pudieron cargar avatares:', e);
    }
}

function selectRegisterAvatar(url) {
    window._selectedRegAvatar = url || '';
    const preview = document.getElementById('auth-reg-avatar-preview');
    if (preview) {
        preview.innerHTML = url
            ? `<img src="${url}" class="w-full h-full object-cover">`
            : '🐙';
    }
    document.querySelectorAll('#auth-reg-avatar-grid .auth-avatar-opt').forEach((btn) => {
        const active = btn.getAttribute('data-avatar-url') === url;
        btn.classList.toggle('border-emerald-400', active);
        btn.classList.toggle('ring-2', active);
        btn.classList.toggle('ring-emerald-400/60', active);
        btn.classList.toggle('border-white/10', !active);
    });
}

async function pickSetupFolder() {
    const btn = document.getElementById('btn-pick-setup-folder');
    const input = document.getElementById('auth-reg-media-path');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
    }
    try {
        const res = await fetch('/api/system/pick_folder', { method: 'POST' });
        const data = await res.json();
        if (data.ok && data.path && input) {
            input.value = data.path;
        } else if (data.error && !data.cancelled) {
            const err = document.getElementById('auth-reg-error');
            if (err) {
                err.textContent = data.error;
                err.style.display = 'block';
            }
        }
    } catch (e) {
        console.warn('[SETUP] Error abriendo selector de carpeta:', e);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-folder mr-1"></i> Elegir';
        }
    }
}

/**
 * `showRegister(withInvite)`
 * Muestra el formulario de registro de nueva cuenta (configuración Día 1 o con código de invitación).
 */
async function showRegister(withInvite) {
    document.getElementById('auth-user-select').style.display = 'none';
    document.getElementById('auth-password-entry').style.display = 'none';
    document.getElementById('auth-register').style.display = 'block';
    document.getElementById('auth-invite').style.display = 'none';

    const firstTimeBox = document.getElementById('auth-firsttime-setup');
    const submitBtn = document.getElementById('auth-reg-submit-btn');

    let regTitle = 'Configuración Inicial (Día 1)';
    if (withInvite) {
        if (firstTimeBox) firstTimeBox.style.display = 'none';
        if (submitBtn) submitBtn.innerHTML = '<i class="fa-solid fa-user-plus mr-2"></i> Crear Cuenta';
        if (window._pendingInviteIsBeta) {
            const h = window._pendingInviteTrialHours || 24;
            const periodText = h >= 24 ? `${Math.round(h / 24)} días` : `${h} horas`;
            regTitle = `Crear Perfil Beta (${periodText} de prueba)`;
        } else {
            regTitle = 'Crear tu Perfil';
        }
    } else {
        if (firstTimeBox) firstTimeBox.style.display = 'block';
        if (submitBtn) submitBtn.innerHTML = '<i class="fa-solid fa-rocket mr-2"></i> Configurar y Continuar';
        try {
            const stRes = await fetch('/api/setup/status');
            if (stRes.ok) {
                const st = await stRes.json();
                const pathInput = document.getElementById('auth-reg-media-path');
                if (pathInput && !pathInput.value && st.current_media_path) {
                    pathInput.value = st.current_media_path;
                }
                const urlInput = document.getElementById('auth-reg-public-url');
                if (urlInput && !urlInput.value && st.public_url) {
                    urlInput.value = st.public_url;
                }
            }
        } catch (_) {}
    }

    document.getElementById('auth-register-title').textContent = regTitle;
    document.getElementById('auth-reg-back').style.display = withInvite ? 'inline' : 'none';
    document.getElementById('auth-reg-error').style.display = 'none';
    window._registerWithInvite = withInvite ? window._pendingInviteCode : '';
    loadRegisterAvatars();
}

/**
 * `showAuthInvite()`
 * Muestra el campo para validar un código de invitación antes de crear una cuenta.
 */
function showAuthInvite() {
    document.getElementById('auth-user-select').style.display = 'none';
    document.getElementById('auth-invite').style.display = 'block';
    document.getElementById('auth-invite-error').style.display = 'none';
    document.getElementById('auth-invite-code').value = '';
    document.getElementById('auth-invite-code').focus();
}

/**
 * `loginUser(email, password)`
 * Envía las credenciales a `/api/auth/login`, almacena el token JWT y desbloquea la aplicación.
 */
async function loginUser(email, password, code = '') {
    try {
        const res = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(code ? { email, password, code } : { email, password })
        });
        const data = await res.json();

        if (data.token) {
            detenerQrTv();
            window.krakenAuth.setAuth(data.token, data);
            const nativeBridge = window.KrakenMobile || window.KrakenTV;
            if (nativeBridge && typeof nativeBridge.onAuthSuccess === 'function') {
                try { nativeBridge.onAuthSuccess(data.token, data.email || email, data.username || ''); } catch (_) {}
            }
            document.getElementById('kraken-auth-screen').style.display = 'none';
            if (!window.libData && typeof window.showAppLoader === 'function') {
                window.showAppLoader('Cargando tu biblioteca...');
            }
            if (typeof cargarLib === 'function') cargarLib();
        } else {
            const err = document.getElementById('auth-password-error');
            const codeBox = document.getElementById('auth-code-box');
            const askingCode = Boolean(data.two_factor_required && !code);
            if (data.two_factor_required) {
                const codeInput = document.getElementById('auth-code-input');
                codeBox.style.display = 'block';
                codeInput.value = '';
                codeInput.focus();
            }
            err.textContent = askingCode ? '' : (data.error || 'Error de login');
            err.style.display = askingCode ? 'none' : 'block';
        }
    } catch (e) {
        console.error('Login error:', e);
    }
}

/**
 * `submitPassword()`
 * Valida y envía la contraseña ingresada en la pantalla de login.
 */
function submitPassword() {
    const password = document.getElementById('auth-password-input').value;
    const codeBox = document.getElementById('auth-code-box');
    const code = codeBox.style.display === 'none' ? '' : document.getElementById('auth-code-input').value.trim();
    loginUser(window._selectedUserEmail, password, code);
}

document.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
        const passwordInput = document.getElementById('auth-password-input');
        if (passwordInput && document.getElementById('auth-password-entry').style.display !== 'none') {
            submitPassword();
        }
        const inviteInput = document.getElementById('auth-invite-code');
        if (inviteInput && document.getElementById('auth-invite').style.display !== 'none') {
            submitInvite();
        }
    }
});

/**
 * `submitRegister()`
 * Crea una nueva cuenta de usuario en `/api/auth/register` e inicia sesión automáticamente.
 */
async function submitRegister() {
    const name = document.getElementById('auth-reg-name').value.trim();
    const password = document.getElementById('auth-reg-password').value;
    const inviteCode = window._registerWithInvite || '';
    const avatarUrl = window._selectedRegAvatar || '';
    const err = document.getElementById('auth-reg-error');
    const isFirstTimeSetup = !inviteCode && document.getElementById('auth-firsttime-setup')?.style.display !== 'none';

    if (err) err.style.display = 'none';

    if (!name) {
        err.textContent = 'Escribe tu nombre';
        err.style.display = 'block';
        return;
    }

    if (!password || password.length < 8) {
        err.textContent = 'La contraseña debe tener al menos 8 caracteres';
        err.style.display = 'block';
        return;
    }

    if (isFirstTimeSetup) {
        const pin = (document.getElementById('auth-reg-pin')?.value || '').trim();
        const mediaPath = (document.getElementById('auth-reg-media-path')?.value || '').trim();
        const publicUrl = (document.getElementById('auth-reg-public-url')?.value || '').trim();
        const subdlKey = (document.getElementById('auth-reg-subdl-key')?.value || '').trim();

        if (!/^\d{4,8}$/.test(pin)) {
            err.textContent = 'El PIN para contenido +18 debe tener de 4 a 8 números';
            err.style.display = 'block';
            return;
        }

        try {
            const res = await fetch('/api/setup/firsttime', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    username: name,
                    password,
                    pin,
                    media_path: mediaPath,
                    public_url: publicUrl,
                    subdl_api_key: subdlKey,
                    avatar_url: avatarUrl
                })
            });
            const data = await res.json();

            if (data.token) {
                try { sessionStorage.setItem('kraken_master_pin', pin); } catch (_) {}
                window.krakenAuth.setAuth(data.token, data);
                document.getElementById('kraken-auth-screen').style.display = 'none';
                if (!window.libData && typeof window.showAppLoader === 'function') {
                    window.showAppLoader('Cargando tu biblioteca...');
                }
                if (typeof cargarLib === 'function') cargarLib();
                if (data.media_path_changed && typeof window.ensureRescanPolling === 'function') {
                    setTimeout(() => window.ensureRescanPolling({ expectStart: true }), 400);
                }
                if (typeof showToast === 'function') {
                    showToast('¡Servidor Kraken configurado! Bienvenido, ' + name, 'success');
                }
            } else {
                err.textContent = data.error || 'Error al guardar configuración inicial';
                err.style.display = 'block';
            }
        } catch (e) {
            console.error('First-time setup error:', e);
            err.textContent = 'Error de conexión con el servidor';
            err.style.display = 'block';
        }
        return;
    }

    try {
        const res = await fetch('/api/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: name, password, invite_code: inviteCode, avatar_url: avatarUrl })
        });
        const data = await res.json();

        if (data.token) {
            window.krakenAuth.setAuth(data.token, data);
            document.getElementById('kraken-auth-screen').style.display = 'none';
            if (!window.libData && typeof window.showAppLoader === 'function') {
                window.showAppLoader('Cargando tu biblioteca...');
            }
            if (typeof cargarLib === 'function') cargarLib();
            if (typeof showToast === 'function') showToast('\u00a1Bienvenido a Kraken, ' + name + '!');
        } else {
            const err = document.getElementById('auth-reg-error');
            err.textContent = data.error || 'Error al registrar';
            err.style.display = 'block';
        }
    } catch (e) {
        console.error('Register error:', e);
    }
}

/**
 * `submitInvite()`
 * Verifica la validez de un código de invitación en `/api/auth/verify-invite`.
 */
async function submitInvite() {
    const code = document.getElementById('auth-invite-code').value.trim().toUpperCase();
    if (!code) return;

    // Validar código antes de mostrar formulario
    try {
        const res = await fetch('/api/admin/invite/validate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code })
        });
        const data = await res.json();

        if (!data.valid) {
            const err = document.getElementById('auth-invite-error');
            err.textContent = data.error || 'Código inválido';
            err.style.display = 'block';
            return;
        }

        // Código válido - mostrar formulario de registro
        window._pendingInviteCode = code;
        window._pendingInviteIsBeta = !!data.is_beta;
        window._pendingInviteTrialHours = data.trial_hours || 0;
        showRegister(true);
    } catch (e) {
        console.error('Error validando código:', e);
        const err = document.getElementById('auth-invite-error');
        err.textContent = 'Error validando código';
        err.style.display = 'block';
    }
}

// ═══ KRAKEN TV QR LOGIN POLLING ═══
let _qrPollTimer = null;

function toggleQrLoginPanel(forceShow = null) {
    const box = document.getElementById('qr-login-box');
    const lbl = document.getElementById('btn-toggle-qr-login-label');
    if (!box) return;
    const isVisible = box.style.display === 'flex';
    const shouldShow = (forceShow !== null) ? Boolean(forceShow) : !isVisible;
    if (shouldShow) {
        box.style.display = 'flex';
        if (lbl) lbl.textContent = 'Ocultar QR';
        iniciarQrTv();
    } else {
        box.style.display = 'none';
        if (lbl) lbl.textContent = 'QR Login';
        detenerQrTv();
    }
}
window.toggleQrLoginPanel = toggleQrLoginPanel;

function detenerQrTv() {
    if (_qrPollTimer) {
        clearInterval(_qrPollTimer);
        _qrPollTimer = null;
    }
}

async function iniciarQrTv() {
    const container = document.getElementById('qrcode-canvas');
    const codeText = document.getElementById('qr-code-text');
    if (!container || !codeText) return;

    detenerQrTv();
    try {
        const res = await fetch('/api/tv/qr/init', { method: 'POST' });
        if (!res.ok) return;
        const data = await res.json();
        if (!data.code || !data.verify_url) return;

        codeText.textContent = data.code;
        container.innerHTML = '';

        if (typeof QRCode !== 'undefined') {
            new QRCode(container, {
                text: data.verify_url,
                width: 150,
                height: 150,
                colorDark: '#050505',
                colorLight: '#ffffff',
                correctLevel: QRCode.CorrectLevel.M
            });
        } else {
            container.innerHTML = `<div class="text-xs text-black font-mono p-2 break-all">${data.verify_url}</div>`;
        }

        _qrPollTimer = setInterval(async () => {
            const screen = document.getElementById('kraken-auth-screen');
            if (!screen || screen.style.display === 'none') {
                detenerQrTv();
                return;
            }
            try {
                const pollRes = await fetch(`/api/tv/qr/poll?code=${encodeURIComponent(data.code)}&poll_token=${encodeURIComponent(data.poll_token || '')}`);
                if (pollRes.status === 404) {
                    detenerQrTv();
                    iniciarQrTv();
                    return;
                }
                const pollData = await pollRes.json();
                if (pollData.status === 'approved' && pollData.token) {
                    detenerQrTv();
                    window.krakenAuth.setAuth(pollData.token, pollData);
                    const nativeBridge = window.KrakenMobile || window.KrakenTV;
                    if (nativeBridge && typeof nativeBridge.onAuthSuccess === 'function') {
                        try { nativeBridge.onAuthSuccess(pollData.token, pollData.email || '', pollData.username || ''); } catch (_) {}
                    }
                    screen.style.display = 'none';
                    if (!window.libData && typeof window.showAppLoader === 'function') {
                        window.showAppLoader('Cargando tu biblioteca...');
                    }
                    if (typeof cargarLib === 'function') cargarLib();
                    if (typeof showToast === 'function') {
                        showToast(`📺 ¡Pantalla vinculada como ${pollData.username || pollData.email}!`, 'success');
                    }
                }
            } catch (_) {}
        }, 2000);
    } catch (e) {
        console.warn('[QR Auth] No se pudo iniciar QR:', e);
    }
}
