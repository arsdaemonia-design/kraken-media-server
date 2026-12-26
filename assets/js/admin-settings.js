
function showServerUrlHelp(e) {
    if (e) { e.preventDefault(); e.stopPropagation(); }
    const box = document.getElementById('server-url-tooltip-box');
    if (box) box.classList.toggle('hidden');
}

function showSetupUrlHelp(e) {
    if (e) { e.preventDefault(); e.stopPropagation(); }
    const box = document.getElementById('setup-url-tooltip-box');
    if (box) box.classList.toggle('hidden');
}
/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — admin-settings.js
 * Asistente de configuración inicial (Setup Wizard), panel de administración, gestión de usuarios/invitaciones, bóveda +18, Librosa y perfiles.
 * ============================================================================
 */

// ========================================
// SETUP WIZARD (Primera vez)
// ========================================
/**
 * `checkSetupStatus()`
 * Consulta `/api/setup/status` para verificar si el servidor requiere el asistente de configuración inicial.
 */
async function checkSetupStatus() {
    try {
        const res = await fetch('/api/setup/status');
        const d = await res.json();
        if (d.needs_setup) {
            showSetupWizard();
        }
    } catch (_) { }
}
/**
 * `showSetupWizard()`
 * Despliega el modal interactivo de configuración inicial (ruta de biblioteca y PIN Maestro).
 */
function showSetupWizard() {
    if (document.getElementById('kraken-setup-modal')) return;

    const html = `
    <div id="kraken-setup-modal" class="fixed inset-0 bg-black/95 backdrop-blur-md z-[99999] flex items-center justify-center p-4">
        <div class="bg-[#121212] border border-emerald-500/30 rounded-2xl w-full max-w-md p-8 shadow-2xl relative overflow-hidden">
            
            <div class="text-center mb-8">
                <div class="text-6xl mb-4">🐙</div>
                <h2 class="text-3xl font-black text-white">Kraken Media Server</h2>
                <p class="text-sm text-zinc-400 mt-2">Configuración inicial</p>
            </div>
            
            <div class="space-y-6">
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-envelope mr-1"></i> Email de Administrador
                    </label>
                    <input type="email" id="setup-email" placeholder="tuemail@gmail.com" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                    <p class="text-xs text-zinc-500 mt-1 ml-1">Solo emails de Gmail</p>
                </div>
                
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-lock mr-1"></i> PIN de Seguridad
                    </label>
                    <input type="password" id="setup-pin" placeholder="Minimo 4 digitos" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition"
                           minlength="4" maxlength="20">
                    <p class="text-xs text-zinc-500 mt-1 ml-1">Para proteger acciones importantes</p>
                </div>
                
                <!-- 🔥 NUEVO INPUT AÑADIDO (WIZARD) 🔥 -->
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-folder mr-1"></i> Ruta de Biblioteca
                    </label>
                    <input type="text" id="setup-media-path" placeholder="Ej: D:\\Mis Discos\\Kraken" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                    <p class="text-xs text-zinc-500 mt-1 ml-1">Opcional. Deja vacío para usar MiPC/Kraken Media</p>
                </div>
                
                <button onclick="submitSetupWizard()" id="setup-submit-btn"
                        class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-4 rounded-xl shadow-lg shadow-emerald-900/50 hover:shadow-emerald-900/80 transition-all hover:scale-[1.02] flex items-center justify-center gap-2">
                    <i class="fa-solid fa-rocket"></i> Configurar y Continuar
                </button>
            </div>
            
            <div class="mt-6 text-center">
                <p class="text-xs text-zinc-500">
                    Este email y PIN se usarán para administrar el servidor.<br>
                    Guárdalos en un lugar seguro.
                </p>
            </div>
        </div>
    </div>`;
    document.body.insertAdjacentHTML('beforeend', html);
}
/**
 * `submitSetupWizard()`
 * Envía y guarda la configuración inicial del servidor al backend.
 */
async function submitSetupWizard() {
    const email = document.getElementById('setup-email').value.trim();
    const pin = document.getElementById('setup-pin').value;
    const mediaPath = document.getElementById('setup-media-path')?.value.trim(); // 🔥 NUEVO LECTOR 🔥
    const btn = document.getElementById('setup-submit-btn');

    if (!email) {
        showToast('Email es requerido', 'error');
        return;
    }
    if (!email.endsWith('@gmail.com')) {
        showToast('Solo se permiten emails de Gmail', 'error');
        return;
    }
    if (pin.length < 4) {
        showToast('PIN debe tener al menos 4 digitos', 'error');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Configurando...';

    try {
        const res = await fetch('/api/setup', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                email, 
                pin, 
                media_path: mediaPath,
                public_url: document.getElementById('setup-public-url')?.value.trim() || undefined
            }) // 🔥 JSON MODIFICADO 🔥
        });
        const d = await res.json();

        if (d.ok) {
            document.getElementById('kraken-setup-modal').remove();
            showToast('Configuración guardada', 'success');
            location.reload();
        } else {
            showToast(d.error || 'Error al guardar', 'error');
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-rocket"></i> Configurar y Continuar';
        }
    } catch (e) {
        showToast('Error de conexión', 'error');
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-rocket"></i> Configurar y Continuar';
    }
}
// ========================================
// SETTINGS PANEL (ADMIN)
// ========================================
/**
 * `showSettingsPanel()`
 * Punto de entrada principal para abrir el panel de ajustes o administración según el rol del usuario.
 */
function showSettingsPanel(initialTab = null) {
    closeKrakenAccountDrawer();
    if (document.getElementById('kraken-settings-modal')) {
        closeKrakenSettingsModal();
    }

    fetch('/api/setup/status')
        .then(r => r.json())
        .then(d => {
            if (d.needs_setup) {
                showFirstTimeSetup(d);
            } else {
                showUnifiedSettingsModal(d, initialTab || null);
            }
        })
        .catch(() => {
            const offlineActive = !navigator.onLine || (typeof window.isOfflineModeEnabled === 'function' && window.isOfflineModeEnabled());
            if (offlineActive) {
                showUnifiedSettingsModal({ needs_setup: false, offline_fallback: true }, initialTab || null);
            } else {
                showToast('Error cargando configuración', 'error');
            }
        });
}

function openAdminDashboard() {
    if (typeof window.isCurrentUserSuperAdmin !== 'function' || !window.isCurrentUserSuperAdmin()) {
        showToast('Solo el administrador puede acceder al Dashboard', 'warning');
        return;
    }
    showSettingsPanel('dashboard');
}
window.openAdminDashboard = openAdminDashboard;

function openUserSpotifyImporter() {
    showSettingsPanel('spotify');
}
window.openUserSpotifyImporter = openUserSpotifyImporter;

function closeKrakenAccountDrawer() {
    document.getElementById('kraken-account-drawer')?.remove();
}
window.closeKrakenAccountDrawer = closeKrakenAccountDrawer;

function openKrakenAccountDrawer() {
    if (document.getElementById('kraken-account-drawer')) {
        closeKrakenAccountDrawer();
        return;
    }
    const isAdmin = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    const userObj = (window.krakenAuth && typeof window.krakenAuth.getUser === 'function')
        ? window.krakenAuth.getUser()
        : {};
    const displayName = window.MY_NAME || userObj.username || 'Usuario';
    const displayEmail = window.MY_EMAIL || userObj.email || 'Sesión local';
    const avatarUrl = userObj.avatar_url || '';
    const initial = String(displayName || 'U').trim().charAt(0).toUpperCase() || 'U';
    const roleLabel = isAdmin ? 'Administrador' : (userObj.role === 'beta' ? 'Invitado Beta' : 'Usuario');
    const roleBadgeCls = isAdmin
        ? 'bg-amber-500/20 text-amber-300 border-amber-500/35'
        : (userObj.role === 'beta' ? 'bg-purple-500/20 text-purple-300 border-purple-500/35' : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30');

    const onlineNames = new Set(
        (window.LAST_USERS_DATA || [])
            .filter(u => u && u.session_id && u.name)
            .map(u => String(u.name).trim().toLowerCase())
    );
    const onlineCount = Math.max(1, onlineNames.size);

    const drawer = document.createElement('div');
    drawer.id = 'kraken-account-drawer';
    drawer.className = 'fixed inset-0 z-[9990] flex justify-end bg-black/70 backdrop-blur-sm animate-fade-in';
    drawer.onclick = (e) => { if (e.target === drawer) closeKrakenAccountDrawer(); };
    drawer.innerHTML = `
        <div class="w-80 max-w-[86vw] h-full bg-[#090a0e] border-l border-white/10 shadow-2xl flex flex-col overflow-y-auto custom-scroll">
            <div class="p-6 pb-5 border-b border-white/10 flex flex-col items-center text-center relative">
                <button type="button" onclick="closeKrakenAccountDrawer()"
                    class="absolute top-3.5 right-3.5 w-8 h-8 rounded-full bg-white/5 hover:bg-white/10 text-zinc-400 hover:text-white flex items-center justify-center transition">
                    <i class="fa-solid fa-xmark text-sm"></i>
                </button>
                <div class="w-20 h-20 rounded-2xl overflow-hidden bg-gradient-to-br from-emerald-500 to-cyan-600 border-2 ${isAdmin ? 'border-amber-400/70' : 'border-emerald-400/50'} flex items-center justify-center text-3xl font-black text-white shadow-xl mb-3">
                    ${avatarUrl ? `<img src="${escapeHtml(avatarUrl)}" alt="${escapeHtml(initial)}" class="w-full h-full object-cover" onerror="this.remove(); this.parentElement.textContent='${escapeHtml(initial)}';">` : escapeHtml(initial)}
                </div>
                <div class="text-base font-bold text-amber-300 truncate max-w-full">${escapeHtml(displayName)}</div>
                <div class="text-xs text-zinc-500 truncate max-w-full mt-0.5">${escapeHtml(displayEmail)}</div>
                <span class="mt-2 px-2.5 py-0.5 rounded-full border text-[10px] font-bold uppercase tracking-wider ${roleBadgeCls}">${roleLabel}</span>
            </div>

            <div class="p-3 space-y-1 flex-1">
                <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof showEditProfileModal==='function') showEditProfileModal();"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <i class="fa-regular fa-user w-5 text-center text-zinc-400"></i>
                    <span>Perfil</span>
                </button>

                <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof showRadarActivityPanel==='function') showRadarActivityPanel();"
                    class="w-full flex items-center justify-between gap-3 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <span class="flex items-center gap-3.5">
                        <i class="fa-solid fa-user-group w-5 text-center text-zinc-400"></i>
                        <span>Amigos y Radar</span>
                    </span>
                    <span id="account-drawer-online-badge" class="min-w-[22px] h-[22px] px-1.5 rounded-full bg-amber-500 text-black text-[11px] font-black flex items-center justify-center">${onlineCount}</span>
                </button>

                <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof renderFolderView==='function') renderFolderView('');"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <i class="fa-solid fa-folder-tree w-5 text-center text-amber-400"></i>
                    <span>Explorador de carpetas</span>
                </button>

                <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof ver==='function') ver('offline');"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <i class="fa-solid fa-circle-arrow-down w-5 text-center text-zinc-400"></i>
                    <span>Descargas Offline</span>
                </button>

                <button type="button" onclick="closeKrakenAccountDrawer(); openUserSpotifyImporter();"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <i class="fa-brands fa-spotify w-5 text-center text-emerald-400"></i>
                    <span>Importar Playlist Spotify</span>
                </button>

                <button type="button" onclick="closeKrakenAccountDrawer(); showSettingsPanel();"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                    <i class="fa-solid fa-gear w-5 text-center text-zinc-400"></i>
                    <span>Configuración</span>
                </button>

                <div class="px-3.5 py-2.5 mt-1 rounded-xl bg-white/[0.03] border border-white/10">
                    <div class="flex items-center justify-between gap-2 mb-1.5">
                        <span class="text-xs font-bold text-zinc-200 flex items-center gap-2">
                            <i class="fa-solid fa-snowflake text-cyan-400"></i>
                            <span>Tema de Temporada</span>
                        </span>
                        <span class="text-[9px] uppercase tracking-wider text-zinc-500 font-bold">Auto</span>
                    </div>
                    <select id="account-seasonal-select"
                        onchange="(function(v){ try{localStorage.setItem('kraken_seasonal', v);}catch(_){} if(typeof window.applyKrakenSeasonTheme==='function') window.applyKrakenSeasonTheme(v); if(typeof renderLib==='function') renderLib(); })(this.value)"
                        class="w-full bg-[#121620] border border-white/15 rounded-lg px-2.5 py-1.5 text-xs text-zinc-100 focus:outline-none focus:border-emerald-500">
                        <option value="auto">Automático (estación actual)</option>
                        <option value="winter">❄️ Invierno & Navidad</option>
                        <option value="halloween">🎃 Halloween</option>
                        <option value="muertos">🌼 Día de Muertos</option>
                        <option value="spring">🌸 Primavera</option>
                        <option value="summer">☀️ Verano</option>
                        <option value="autumn">🍁 Otoño</option>
                        <option value="off">Desactivado (OLED puro)</option>
                    </select>
                </div>

                ${isAdmin ? `
                <div class="pt-3 mt-2 border-t border-white/10">
                    <div class="px-3.5 pb-1.5 text-[10px] font-bold uppercase tracking-widest text-amber-400/80">Administración</div>
                    <button type="button" onclick="closeKrakenAccountDrawer(); openAdminDashboard();"
                        class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-amber-500/10 text-amber-300 hover:text-amber-200 text-sm font-semibold transition text-left">
                        <i class="fa-solid fa-gauge-high w-5 text-center text-amber-400"></i>
                        <span>Dashboard en Vivo</span>
                    </button>
                    <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof ver==='function') ver('downloader');"
                        class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                        <i class="fa-solid fa-cloud-arrow-down w-5 text-center text-cyan-400"></i>
                        <span>Descargador (YT / Spotify)</span>
                    </button>
                    <button type="button" onclick="closeKrakenAccountDrawer(); if(typeof showDuplicatesPanel==='function') showDuplicatesPanel();"
                        class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                        <i class="fa-solid fa-copy w-5 text-center text-amber-400"></i>
                        <span>Duplicados</span>
                    </button>
                    <button type="button" onclick="closeKrakenAccountDrawer(); showSettingsPanel('general');"
                        class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-white/5 text-zinc-200 hover:text-white text-sm font-medium transition text-left">
                        <i class="fa-solid fa-server w-5 text-center text-zinc-400"></i>
                        <span>Panel de Servidor</span>
                    </button>
                </div>` : ''}
            </div>

            <div class="p-3 border-t border-white/10">
                <button type="button" onclick="closeKrakenAccountDrawer(); if(window.krakenAuth) window.krakenAuth.logout();"
                    class="w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl hover:bg-red-500/10 text-zinc-300 hover:text-red-300 text-sm font-medium transition text-left">
                    <i class="fa-solid fa-users-gear w-5 text-center text-zinc-400"></i>
                    <span>Cambiar de perfil</span>
                </button>
            </div>
        </div>
    `;
    document.body.appendChild(drawer);
    try {
        const sel = drawer.querySelector('#account-seasonal-select');
        if (sel) sel.value = localStorage.getItem('kraken_seasonal') || 'auto';
    } catch (_) {}
}
window.openKrakenAccountDrawer = openKrakenAccountDrawer;

/**
 * `showFirstTimeSetup(d)`
 * Muestra el formulario de creación de la cuenta administradora principal en instalaciones nuevas.
 */
function showFirstTimeSetup(d) {
    const html = `
    <div id="kraken-settings-modal" class="fixed inset-0 bg-black/95 backdrop-blur-md z-[99999] flex items-center justify-center p-4">
        <div class="bg-[#121212] border border-emerald-500/30 rounded-2xl w-full max-w-md p-8 shadow-2xl">
            <div class="text-center mb-8">
                <div class="text-6xl mb-4">🐙</div>
                <h2 class="text-3xl font-black text-white">Kraken Media Server</h2>
                <p class="text-sm text-zinc-400 mt-2">Configuración inicial</p>
            </div>
            
            <div class="space-y-6">
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-user mr-1"></i> Nombre de Usuario
                    </label>
                    <input type="text" id="setup-username" placeholder="Tu nombre" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                </div>
                
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-lock mr-1"></i> Contraseña
                    </label>
                    <input type="password" id="setup-password" placeholder="Mínimo 8 caracteres" minlength="8"
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                </div>
                
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-key mr-1"></i> PIN Maquin
                    </label>
                    <input type="password" id="setup-master-pin" placeholder="Mínimo 4 dígitos" minlength="4"
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                    <p class="text-xs text-zinc-500 mt-1 ml-1">Para proteger acciones importantes</p>
                </div>
                
                <div>
                    <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest mb-2 ml-1">
                        <i class="fa-solid fa-folder mr-1"></i> Ruta de Biblioteca
                    </label>
                    <input type="text" id="setup-media-path" value="${d.current_media_path || ''}" placeholder="Ej: D:\\Mis Discos\\Kraken" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                </div>
                <div>
                    <div class="flex items-center justify-between mb-2 ml-1">
                        <label class="block text-xs font-bold text-emerald-400 uppercase tracking-widest">
                            <i class="fa-solid fa-globe mr-1"></i> URL Pública / Dominio (Opcional)
                        </label>
                        <button type="button" onclick="showSetupUrlHelp(event)" class="text-zinc-400 hover:text-emerald-400 text-xs px-2 py-0.5 rounded-full bg-white/5 border border-white/10 transition flex items-center gap-1 cursor-pointer">
                            <i class="fa-solid fa-circle-question text-emerald-400"></i>
                            <span class="text-[10px]">¿Qué es esto?</span>
                        </button>
                    </div>
                    <input type="text" id="setup-public-url" value="${d.public_url || ''}" placeholder="Ej: https://kraken.ederzu.com" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition text-sm">
                    <div id="setup-url-tooltip-box" class="hidden mt-2 p-3 bg-zinc-900 border border-emerald-500/30 rounded-xl text-[11px] text-zinc-300 leading-relaxed shadow-lg">
                        <strong class="text-emerald-400 block mb-1">Para acceso remoto o túneles:</strong>
                        Si tienes Cloudflare Tunnel, DuckDNS o un dominio configurado para acceder desde internet, escríbelo aquí. Si no tienes uno o solo lo usarás en casa, déjalo vacío y Kraken se adaptará a tu red local.
                    </div>
                </div>
                
                <button onclick="submitFirstTimeSetup()" id="setup-submit-btn"
                        class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-4 rounded-xl shadow-lg shadow-emerald-900/50 hover:shadow-emerald-900/80 transition-all hover:scale-[1.02] flex items-center justify-center gap-2">
                    <i class="fa-solid fa-rocket"></i> Configurar y Continuar
                </button>
            </div>
            
            <div class="mt-6 text-center">
                <p class="text-xs text-zinc-500">
                    Este usuario será el administrador.<br>
                    Guarda tu contraseña y PIN en un lugar seguro.
                </p>
            </div>
        </div>
    </div>`;
    document.body.insertAdjacentHTML('beforeend', html);
}

/**
 * `submitFirstTimeSetup()`
 * Registra el primer usuario administrador y almacena su sesión JWT.
 */
async function submitFirstTimeSetup() {
    const username = document.getElementById('setup-username').value.trim();
    const password = document.getElementById('setup-password').value;
    const masterPin = document.getElementById('setup-master-pin').value;
    const mediaPath = document.getElementById('setup-media-path')?.value.trim();
    const btn = document.getElementById('setup-submit-btn');

    if (!username) {
        showToast('Nombre de usuario requerido', 'error');
        return;
    }
    if (!password || password.length < 4) {
        showToast('Contraseña mínimo 4 caracteres', 'error');
        return;
    }
    if (!masterPin || masterPin.length < 4) {
        showToast('PIN mínimo 4 dígitos', 'error');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Configurando...';

    try {
        const res = await fetch('/api/setup/firsttime', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                username, 
                password, 
                pin: masterPin, 
                media_path: mediaPath,
                public_url: document.getElementById('setup-public-url')?.value.trim() || undefined
            })
        });
        const d = await res.json();

        if (d.ok) {
            document.getElementById('kraken-settings-modal').remove();
            showToast('Configuración guardada', 'success');
            location.reload();
        } else {
            showToast(d.error || 'Error al guardar', 'error');
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-rocket"></i> Configurar y Continuar';
        }
    } catch (e) {
        showToast('Error de conexión', 'error');
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-rocket"></i> Configurar y Continuar';
    }
}

/**
 * `showAdminPanel(pin)`
 * Construye y abre el panel de administración (pestañas de Ajustes, Usuarios, Contenido +18 y Subtítulos).
 */
async function pickAdminSettingsFolder(pin) {
    const activePin = pin || window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
    const btn = document.getElementById('btn-pick-settings-folder');
    const input = document.getElementById('settings-media-path');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
    }
    try {
        const res = await fetch('/api/system/pick_folder', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Master-Pin': activePin
            },
            body: JSON.stringify({ pin: activePin })
        });
        const data = await res.json();
        if (data.ok && data.path && input) {
            input.value = data.path;
        } else if (data.error && !data.cancelled) {
            showToast(data.error, 'error');
        }
    } catch (e) {
        showToast('No se pudo abrir el selector de carpetas', 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-folder mr-1"></i> Elegir';
        }
    }
}

function copyTextQuick(text, label) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text)
            .then(() => showToast(`${label || 'Enlace'} copiado`, 'success'))
            .catch(() => showToast('No se pudo copiar', 'error'));
    } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
        showToast(`${label || 'Enlace'} copiado`, 'success');
    }
}

function toggleSettingsLanQr(url) {
    const box = document.getElementById('settings-lan-qr-box');
    const canvas = document.getElementById('settings-lan-qr-canvas');
    if (!box || !canvas || !url) return;
    const willShow = box.classList.contains('hidden');
    box.classList.toggle('hidden', !willShow);
    if (willShow) {
        canvas.innerHTML = '';
        if (typeof QRCode !== 'undefined') {
            new QRCode(canvas, { text: url, width: 150, height: 150, colorDark: '#000000', colorLight: '#ffffff' });
        } else {
            canvas.innerHTML = '<span class="text-xs text-zinc-500">QR no disponible</span>';
        }
    }
}

function _buildNetworkCardHtml(net) {
    const lanUrl = (net && net.lan_url) ? net.lan_url : '';
    const localUrl = (net && net.local_url) ? net.local_url : window.location.origin;
    const activePort = (net && net.port) ? net.port : '7777';
    return `
        <div class="p-4 rounded-xl bg-emerald-950/25 border border-emerald-500/30 space-y-2.5">
            <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-emerald-400 uppercase tracking-widest">
                    <i class="fa-solid fa-network-wired mr-1.5"></i> Acceso Local y Red (Wi-Fi)
                </span>
                <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">Puerto ${activePort}</span>
            </div>
            <div class="space-y-1.5 text-xs">
                <div class="flex items-center justify-between gap-2 bg-black/40 rounded-lg px-3 py-2 border border-white/5">
                    <div class="min-w-0">
                        <span class="text-[10px] text-zinc-400 block">En tu red local (Celular / TV / otra PC)</span>
                        <code class="text-emerald-300 font-mono text-xs break-all">${lanUrl || localUrl}</code>
                    </div>
                    <div class="flex items-center gap-1.5 shrink-0">
                        <button type="button" onclick="copyTextQuick('${lanUrl || localUrl}', 'URL LAN')"
                                class="px-2.5 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white text-[11px] font-bold transition" title="Copiar dirección LAN">
                            <i class="fa-regular fa-copy mr-1"></i>Copiar
                        </button>
                        <button type="button" onclick="toggleSettingsLanQr('${lanUrl || localUrl}')"
                                class="px-2.5 py-1.5 rounded-lg bg-emerald-600/30 hover:bg-emerald-600/50 text-emerald-200 text-[11px] font-bold transition" title="Ver código QR">
                            <i class="fa-solid fa-qrcode mr-1"></i>QR
                        </button>
                    </div>
                </div>
                <div class="flex items-center justify-between gap-2 bg-black/30 rounded-lg px-3 py-1.5 border border-white/5">
                    <span class="text-[11px] text-zinc-400">Este equipo: <code class="text-zinc-200 font-mono">${localUrl}</code></span>
                    <button type="button" onclick="copyTextQuick('${localUrl}', 'URL local')" class="text-[10px] text-zinc-400 hover:text-white transition">Copiar</button>
                </div>
                <div id="settings-lan-qr-box" class="hidden pt-2 flex flex-col items-center">
                    <div id="settings-lan-qr-canvas" class="p-2.5 bg-white rounded-xl shadow-lg"></div>
                    <span class="text-[10px] text-zinc-400 mt-1.5">Escanea desde tu celular conectado al mismo Wi-Fi</span>
                </div>
            </div>
        </div>`;
}

async function loadSettingsNetworkCard(pin) {
    const host = document.getElementById('settings-network-card-host');
    if (!host) return;
    try {
        const res = await fetch('/api/system/network', {
            headers: { 'X-Master-Pin': pin || window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '' }
        });
        if (!res.ok) return;
        const net = await res.json();
        host.innerHTML = _buildNetworkCardHtml(net);
    } catch (_) {}
}

function showAdminPanel(pin) {
    if (document.getElementById('kraken-settings-modal')) {
        closeKrakenSettingsModal();
    }
    fetch('/api/setup/status')
        .then(r => r.json())
        .then(d => {
            showUnifiedSettingsModal(d, 'general', pin || '');
        })
        .catch(() => showToast('Error cargando configuración', 'error'));
}

function _stopAdminDashboardLoop() {
    if (window._krkAdminDashTimer) {
        clearInterval(window._krkAdminDashTimer);
        window._krkAdminDashTimer = null;
    }
    if (typeof window.stopDashboardConsole === 'function') {
        window.stopDashboardConsole();
    }
}

function _startAdminDashboardLoop() {
    _stopAdminDashboardLoop();
    window._krkAdminDashTimer = setInterval(() => {
        const dashEl = document.getElementById('content-dashboard');
        if (!document.getElementById('kraken-settings-modal') || !dashEl || dashEl.classList.contains('hidden')) {
            _stopAdminDashboardLoop();
            return;
        }
        loadAdminDashboard({ silent: true });
    }, 5000);
}

function closeKrakenSettingsModal() {
    _stopAdminDashboardLoop();
    window._krkSettingsMobileDetailOpen = false;
    document.getElementById('kraken-settings-modal')?.remove();
}
window.closeKrakenSettingsModal = closeKrakenSettingsModal;

function handleSettingsBack() {
    const isMobile = (window.innerWidth || 1024) < 768;
    const navPane = document.getElementById('settings-nav-pane');
    const detailPane = document.getElementById('settings-detail-pane');
    const titleEl = document.getElementById('settings-header-title');
    if (isMobile && window._krkSettingsMobileDetailOpen && navPane && detailPane) {
        _stopAdminDashboardLoop();
        window._krkSettingsMobileDetailOpen = false;
        navPane.classList.remove('hidden');
        detailPane.classList.add('hidden');
        if (titleEl) titleEl.textContent = 'Configuraciones';
        return;
    }
    closeKrakenSettingsModal();
}

function filterSettingsMenu(query) {
    const q = String(query || '').trim().toLowerCase();
    document.querySelectorAll('.krk-settings-nav-item').forEach(btn => {
        const hay = ((btn.dataset.keywords || '') + ' ' + (btn.textContent || '')).toLowerCase();
        btn.classList.toggle('hidden', Boolean(q && !hay.includes(q)));
    });
}

function _initAdultRatingsGrid() {
    const grid = document.getElementById('adult-ratings-grid');
    if (!grid) return;
    const commonRatings = ['G', 'PG', 'PG-13', 'R', 'NC-17', 'TV-Y', 'TV-Y7', 'TV-G', 'TV-PG', 'TV-14', 'TV-MA', '18', '18+', 'MA15+', 'M', '16'];
    const adultRatings = (window._settingsModalStatusData && window._settingsModalStatusData.adult_ratings) || [];
    grid.innerHTML = commonRatings.map(r => {
        const isChecked = adultRatings.includes(r);
        return `
            <label class="flex items-center space-x-2 text-sm text-zinc-300 cursor-pointer hover:text-white">
                <input type="checkbox" value="${r}" ${isChecked ? 'checked' : ''} class="adult-rating-cb rounded border-zinc-600 bg-zinc-800 text-emerald-500 focus:ring-emerald-500">
                <span>${r}</span>
            </label>
        `;
    }).join('');
    loadAdultList();
}

function _formatUptimeShort(sec) {
    const s = Math.max(0, Math.floor(Number(sec || 0)));
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    if (d > 0) return `${d}d ${h}h`;
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m ${s % 60}s`;
}

function _formatDashClock(sec) {
    const s = Math.max(0, Math.floor(Number(sec || 0)));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const rem = s % 60;
    const mm = String(m).padStart(2, '0');
    const ss = String(rem).padStart(2, '0');
    return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

function _formatDashPlayedAt(raw) {
    if (raw === null || raw === undefined || raw === '') return '';
    let dt = null;
    if (typeof raw === 'number' || /^\d+(\.\d+)?$/.test(String(raw).trim())) {
        const num = Number(raw);
        if (!Number.isFinite(num) || num <= 0) return '';
        dt = new Date(num > 1e12 ? num : num * 1000);
    } else {
        const s = String(raw).trim().replace(/^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})$/, '$1T$2Z');
        dt = new Date(s);
    }
    if (!dt || Number.isNaN(dt.getTime())) return '';
    return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function _dashDeviceIcon(deviceType) {
    const dt = String(deviceType || '').toLowerCase();
    if (dt === 'tv' || dt === 'roku' || dt === 'android_tv') return '📺';
    if (dt === 'mobile' || dt === 'phone' || dt === 'android' || dt === 'ios') return '📱';
    if (dt === 'tablet' || dt === 'ipad') return '📲';
    return '💻';
}

function _dashActivityMeta(eventType) {
    const ev = String(eventType || '').toLowerCase();
    if (ev === 'play_video') return { icon: '🎬', label: 'Video', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30' };
    if (ev === 'play_audio') return { icon: '🎵', label: 'Audio', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' };
    if (ev === 'login') return { icon: '🔑', label: 'Login', cls: 'bg-blue-500/20 text-blue-300 border-blue-500/30' };
    if (ev === 'share_open') return { icon: '🔗', label: 'Share', cls: 'bg-purple-500/20 text-purple-300 border-purple-500/30' };
    if (ev === 'watch_party') return { icon: '🍿', label: 'Party', cls: 'bg-pink-500/20 text-pink-300 border-pink-500/30' };
    if (ev === 'stream_stopped') return { icon: '🛑', label: 'Detenido', cls: 'bg-red-500/20 text-red-300 border-red-500/30' };
    return { icon: '⚡', label: ev || 'Evento', cls: 'bg-zinc-500/20 text-zinc-300 border-zinc-500/30' };
}

function _getAdminDashHeaders() {
    const headers = Object.assign(
        { 'Content-Type': 'application/json' },
        (window.krakenAuth && typeof window.krakenAuth.headers === 'function') ? window.krakenAuth.headers() : {}
    );
    const pin = window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
    if (pin) headers['X-Master-Pin'] = pin;
    return headers;
}

async function stopAdminStream(streamKey) {
    const byKey = window._dashStreamsByKey || {};
    const s = byKey[String(streamKey || '')];
    if (!s) return;
    try {
        const res = await fetch('/api/admin/streams/stop', {
            method: 'POST',
            headers: _getAdminDashHeaders(),
            body: JSON.stringify({
                session_id: s.session_id || '',
                hls_session_id: s.hls_session_id || '',
                email: s.email || '',
                path: s.path || '',
                reason: 'Stream detenido por el administrador'
            })
        });
        const d = await res.json().catch(() => ({}));
        if (!res.ok || !d.ok) {
            if (typeof showToast === 'function') showToast(d.error || 'No se pudo detener el stream', 'error');
            return;
        }
        if (typeof showToast === 'function') showToast(`Stream detenido: ${s.user || 'Usuario'} (${s.title || ''})`, 'success');
        loadAdminDashboard({ silent: true });
    } catch (e) {
        if (typeof showToast === 'function') showToast('Error al detener el stream', 'error');
    }
}
window.stopAdminStream = stopAdminStream;

async function stopAllAdminStreams() {
    if (!confirm('¿Detener TODAS las reproducciones activas y liberar procesos FFmpeg en el servidor?')) return;
    try {
        const res = await fetch('/api/admin/streams/stop-all', {
            method: 'POST',
            headers: _getAdminDashHeaders(),
            body: JSON.stringify({ reason: 'Todos los streams detenidos por el administrador' })
        });
        const d = await res.json().catch(() => ({}));
        if (!res.ok || !d.ok) {
            if (typeof showToast === 'function') showToast(d.error || 'No se pudieron detener los streams', 'error');
            return;
        }
        if (typeof showToast === 'function') {
            showToast(`Detenidos ${d.stopped_streams || 0} streams (${d.killed_hls || 0} HLS liberados)`, 'success');
        }
        loadAdminDashboard({ silent: true });
    } catch (e) {
        if (typeof showToast === 'function') showToast('Error deteniendo los streams', 'error');
    }
}
window.stopAllAdminStreams = stopAllAdminStreams;

function setAdminDashActivityFilter(kind, value) {
    if (kind === 'type') window._dashActTypeFilter = value || 'all';
    if (kind === 'user') window._dashActUserFilter = value || '';
    loadAdminDashboard({ silent: true });
}
window.setAdminDashActivityFilter = setAdminDashActivityFilter;

function toggleAdminOnlineDevices() {
    window._dashShowOnlineDevices = !window._dashShowOnlineDevices;
    loadAdminDashboard({ silent: true });
}
window.toggleAdminOnlineDevices = toggleAdminOnlineDevices;

async function loadAdminDashboard(opts = {}) {
    const body = document.getElementById('admin-dashboard-body');
    if (!body) return;
    if (opts.silent && document.activeElement && body.contains(document.activeElement)) {
        const tag = String(document.activeElement.tagName || '').toUpperCase();
        if (tag === 'SELECT' || tag === 'INPUT') {
            return;
        }
    }
    const prevBetasScroll = document.getElementById('dash-betas-list')?.scrollTop || 0;
    const prevActScroll = document.getElementById('dash-activity-list')?.scrollTop || 0;
    if (!opts.silent && !body.innerHTML.trim()) {
        body.innerHTML = `
            <div class="p-8 text-center text-xs text-zinc-400">
                <i class="fa-solid fa-spinner fa-spin text-emerald-400 text-xl mb-2 block"></i>
                Cargando telemetría del servidor...
            </div>`;
    }
    try {
        const headers = _getAdminDashHeaders();
        delete headers['Content-Type'];

        const actType = window._dashActTypeFilter || 'all';
        const actUser = window._dashActUserFilter || '';
        const qs = new URLSearchParams({
            _t: String(Date.now()),
            activity_type: actType,
            activity_user: actUser,
            activity_limit: '40'
        });

        const res = await fetch('/api/admin/dashboard?' + qs.toString(), { headers, cache: 'no-store' });
        const d = await res.json();
        if (!res.ok || !d.ok) {
            body.innerHTML = `<div class="p-4 rounded-xl bg-red-950/30 border border-red-500/30 text-xs text-red-300">${escapeHtml(d.error || 'No se pudo cargar el Dashboard')}</div>`;
            return;
        }

        const sum = d.summary || {};
        const st = d.storage || {};
        const sys = d.system || {};
        const streams = Array.isArray(d.streams) ? d.streams : [];
        const onlineDevices = Array.isArray(d.online_devices) ? d.online_devices : [];
        const betas = Array.isArray(d.beta_alerts) ? d.beta_alerts : [];
        const activity = Array.isArray(d.recent_activity) ? d.recent_activity : [];
        const activityUsers = Array.isArray(d.activity_users) ? d.activity_users : [];
        window._dashStreamsList = streams;
        const streamsByKey = {};
        streams.forEach((s, idx) => {
            const k = String(s.stream_key || s.session_id || s.hls_session_id || idx);
            s._dashKey = k;
            streamsByKey[k] = s;
        });
        window._dashStreamsByKey = streamsByKey;

        const loadStr = (Array.isArray(sys.load_avg) && sys.load_avg.length)
            ? sys.load_avg.join(' / ')
            : (sys.load_label || 'Normal');

        const streamsHtml = streams.length ? streams.map((s) => {
            const devIcon = _dashDeviceIcon(s.device_type);
            const wpBadge = Number(s.watch_party_viewers || 0) > 0
                ? `<span class="px-1.5 py-0.5 rounded-full text-[9px] font-bold bg-pink-500/20 text-pink-300 border border-pink-500/40">🍿 ${Number(s.watch_party_viewers)} en sala</span>`
                : '';
            const orphanBadge = s.is_orphan
                ? `<span class="px-1.5 py-0.5 rounded-full text-[9px] font-bold bg-red-500/20 text-red-300 border border-red-500/40">Huérfano</span>`
                : '';
            return `
            <div class="p-3 rounded-xl bg-black/50 border border-white/10 space-y-2">
                <div class="flex items-start justify-between gap-2">
                    <div class="flex items-center gap-2.5 min-w-0">
                        <div class="w-9 h-9 rounded-xl bg-emerald-600/30 border border-white/10 overflow-hidden flex items-center justify-center text-xs font-black text-white shrink-0">
                            ${s.avatar ? `<img src="${escapeHtml(s.avatar)}" class="w-full h-full object-cover">` : escapeHtml((s.user || 'U').charAt(0).toUpperCase())}
                        </div>
                        <div class="min-w-0">
                            <div class="text-xs font-bold text-white flex flex-wrap items-center gap-1.5">
                                <span class="truncate">${escapeHtml(s.user)}</span>
                                <span class="text-zinc-400 font-normal text-[11px] truncate">${devIcon} ${escapeHtml(s.device_name || 'Dispositivo')}${s.ip_address ? ` · ${escapeHtml(s.ip_address)}` : ''}</span>
                                ${wpBadge}${orphanBadge}
                            </div>
                            <div class="text-[11px] text-zinc-300 truncate">${s.media_type === 'video' ? '🎬' : '🎵'} ${escapeHtml(s.title)}${s.artist ? ` · ${escapeHtml(s.artist)}` : ''}</div>
                        </div>
                    </div>
                    <div class="flex items-center gap-2 shrink-0">
                        <div class="flex flex-col items-end gap-1">
                            <span class="px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider ${s.is_transcoding ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40' : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'}">
                                ${escapeHtml(s.playback_mode || 'Direct Play')}
                            </span>
                            <span class="text-[10px] font-mono text-zinc-400">${s.is_playing ? '▶' : '⏸'} ${_formatDashClock(s.time)}${s.duration ? ' / ' + _formatDashClock(s.duration) : ''}</span>
                        </div>
                        <button type="button" data-stream-key="${escapeHtml(s._dashKey || '')}" onclick="stopAdminStream(this.dataset.streamKey)" title="Detener stream" class="px-2.5 py-1.5 rounded-xl bg-red-600/20 hover:bg-red-600/40 border border-red-500/40 text-red-300 text-[10px] font-bold transition shrink-0">
                            <i class="fa-solid fa-stop mr-1"></i>Detener
                        </button>
                    </div>
                </div>
                <div class="w-full h-1.5 bg-zinc-800 rounded-full overflow-hidden">
                    <div class="h-full ${s.is_transcoding ? 'bg-amber-400' : 'bg-emerald-400'} transition-all" style="width:${Number(s.progress_pct || 0)}%"></div>
                </div>
            </div>`;
        }).join('') : `
            <div class="p-4 rounded-xl bg-black/30 border border-white/5 text-center text-xs text-zinc-500">
                No hay reproducciones activas en este momento.
            </div>`;

        const showOnline = Boolean(window._dashShowOnlineDevices);
        const onlineDevicesHtml = showOnline && onlineDevices.length ? `
            <div class="pt-2 border-t border-white/10 space-y-1.5">
                ${onlineDevices.map(od => `
                    <div class="flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl bg-black/35 border border-white/5 text-[11px]">
                        <div class="min-w-0 truncate text-zinc-200">
                            <span class="font-semibold text-white">${escapeHtml(od.user)}</span>
                            <span class="text-zinc-400"> · ${_dashDeviceIcon(od.device_type)} ${escapeHtml(od.device_name)}</span>
                            ${od.ip_address ? `<span class="text-zinc-500 font-mono text-[10px]"> (${escapeHtml(od.ip_address)})</span>` : ''}
                        </div>
                        <span class="text-[10px] font-mono ${od.is_playing ? 'text-emerald-400' : 'text-zinc-500'} shrink-0">
                            ${od.is_playing ? '▶ Reproduciendo' : '● En espera'}
                        </span>
                    </div>`).join('')}
            </div>` : '';

        const betasHtml = betas.length ? betas.map(b => {
            const badge = b.is_expired
                ? '<span class="px-2 py-0.5 rounded-full bg-red-500/20 text-red-300 text-[10px] font-bold">Expirada</span>'
                : (b.hours_left === null
                    ? '<span class="px-2 py-0.5 rounded-full bg-zinc-700 text-zinc-300 text-[10px] font-bold">Sin límite</span>'
                    : `<span class="px-2 py-0.5 rounded-full ${b.expiring_soon ? 'bg-amber-500/25 text-amber-300' : 'bg-purple-500/20 text-purple-300'} text-[10px] font-bold">${b.hours_left}h restantes</span>`);
            return `
                <div class="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-black/40 border border-white/5 text-xs">
                    <div class="min-w-0">
                        <div class="font-semibold text-white truncate">${escapeHtml(b.username)}</div>
                        <div class="text-[10px] text-zinc-500 truncate">${escapeHtml(b.email)}</div>
                    </div>
                    ${badge}
                </div>`;
        }).join('') : `<div class="text-xs text-zinc-500">No hay cuentas beta registradas.</div>`;

        const userFilterOptions = activityUsers.map(au => {
            const val = au.email || au.username || '';
            const sel = val && val.toLowerCase() === actUser.toLowerCase() ? 'selected' : '';
            return `<option value="${escapeHtml(val)}" ${sel}>${escapeHtml(au.username || val)}</option>`;
        }).join('');

        const actHtml = activity.length ? activity.map(a => {
            const meta = _dashActivityMeta(a.event_type || (a.media_type === 'video' ? 'play_video' : 'play_audio'));
            const devInfo = a.device_name ? ` · ${_dashDeviceIcon(a.device_type)} ${escapeHtml(a.device_name)}` : '';
            const modeInfo = a.playback_mode ? ` · ${escapeHtml(a.playback_mode)}` : '';
            const subInfo = a.subtitle || a.artist || '';
            return `
            <div class="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-black/40 border border-white/5 text-xs">
                <div class="min-w-0 flex-1 space-y-0.5">
                    <div class="flex items-center gap-1.5 min-w-0">
                        <span class="px-1.5 py-0.5 rounded-md text-[9px] font-bold border ${meta.cls} shrink-0">${meta.icon} ${meta.label}</span>
                        <span class="font-semibold text-white truncate">${escapeHtml(a.title)}</span>
                    </div>
                    <div class="text-[10px] text-zinc-400 truncate">${escapeHtml(a.username)}${subInfo ? ' · ' + escapeHtml(subInfo) : ''}${devInfo}${modeInfo}</div>
                </div>
                <span class="text-[10px] text-zinc-500 font-mono shrink-0">${_formatDashPlayedAt(a.created_at || a.played_at)}</span>
            </div>`;
        }).join('') : `<div class="text-xs text-zinc-500">Sin actividad registrada para el filtro actual.</div>`;

        body.innerHTML = `
            <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
                <div class="p-3.5 rounded-2xl bg-white/[0.03] border border-white/10">
                    <div class="text-[10px] uppercase tracking-widest text-zinc-400 font-bold">Streams Activos</div>
                    <div class="text-2xl font-black text-emerald-400 mt-1">${Number(sum.playing_streams || 0)}</div>
                    <div class="text-[10px] text-zinc-500 mt-0.5">${Number(sum.active_sessions || 0)} sesiones abiertas</div>
                </div>
                <div class="p-3.5 rounded-2xl bg-white/[0.03] border border-white/10">
                    <div class="text-[10px] uppercase tracking-widest text-zinc-400 font-bold">Usuarios en Línea</div>
                    <div class="text-2xl font-black text-cyan-400 mt-1">${Number(sum.online_users || 0)}</div>
                    <div class="text-[10px] text-zinc-500 mt-0.5">de ${Number(sum.total_users || 0)} cuentas totales</div>
                </div>
                <div class="p-3.5 rounded-2xl bg-white/[0.03] border border-white/10">
                    <div class="text-[10px] uppercase tracking-widest text-zinc-400 font-bold">Transcodes HLS</div>
                    <div class="text-2xl font-black ${Number(sum.hls_transcoding || 0) > 0 ? 'text-amber-400' : 'text-zinc-300'} mt-1">${Number(sum.hls_transcoding || 0)}</div>
                    <div class="text-[10px] text-zinc-500 mt-0.5">FFmpeg activos</div>
                </div>
                <div class="p-3.5 rounded-2xl bg-white/[0.03] border border-white/10">
                    <div class="text-[10px] uppercase tracking-widest text-zinc-400 font-bold">Espacio Libre</div>
                    <div class="text-2xl font-black text-white mt-1">${Number(st.disk_free_gb || 0).toFixed(1)} <span class="text-xs text-zinc-400">GB</span></div>
                    <div class="text-[10px] text-zinc-500 mt-0.5">${Number(st.disk_used_pct || 0)}% usado de ${Number(st.disk_total_gb || 0).toFixed(0)} GB</div>
                </div>
            </div>

            <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-3">
                <div class="flex flex-wrap items-center justify-between gap-2">
                    <h4 class="text-xs font-bold uppercase tracking-widest text-emerald-400 flex items-center gap-2">
                        <span class="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span> Reproduciendo Ahora
                    </h4>
                    <div class="flex items-center gap-2">
                        ${onlineDevices.length ? `<button type="button" onclick="toggleAdminOnlineDevices()" class="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-[10px] text-zinc-300 font-semibold transition">${showOnline ? 'Ocultar' : 'Ver'} equipos (${onlineDevices.length})</button>` : ''}
                        ${streams.length ? `<button type="button" onclick="stopAllAdminStreams()" class="px-2.5 py-1 rounded-lg bg-red-600/20 hover:bg-red-600/40 border border-red-500/40 text-red-300 text-[10px] font-bold transition"><i class="fa-solid fa-power-off mr-1"></i>Detener Todos</button>` : ''}
                        <span class="text-[10px] text-zinc-500 font-mono">Actualización cada 5 s</span>
                    </div>
                </div>
                <div class="space-y-2">${streamsHtml}</div>
                ${onlineDevicesHtml}
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-3">
                    <div class="flex items-center justify-between">
                        <h4 class="text-xs font-bold uppercase tracking-widest text-cyan-400"><i class="fa-solid fa-hard-drive mr-1.5"></i>Almacenamiento y Catálogo</h4>
                        <span class="text-[11px] font-mono text-zinc-300">${Number(st.disk_used_gb || 0).toFixed(1)} / ${Number(st.disk_total_gb || 0).toFixed(1)} GB</span>
                    </div>
                    <div class="w-full h-2.5 bg-zinc-800 rounded-full overflow-hidden">
                        <div class="h-full bg-gradient-to-r from-emerald-500 to-cyan-400" style="width:${Number(st.disk_used_pct || 0)}%"></div>
                    </div>
                    <div class="text-[10px] text-zinc-500 font-mono truncate">${escapeHtml(st.media_path || '')}</div>
                    <div class="grid grid-cols-3 gap-2 text-center pt-1">
                        <div class="p-2 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-400">Música</div>
                            <div class="text-sm font-bold text-white">${Number(st.audio_count || 0)}</div>
                            <div class="text-[10px] text-emerald-400">${Number(st.audio_gb || 0).toFixed(1)} GB</div>
                        </div>
                        <div class="p-2 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-400">Video</div>
                            <div class="text-sm font-bold text-white">${Number(st.video_count || 0)}</div>
                            <div class="text-[10px] text-cyan-400">${Number(st.video_gb || 0).toFixed(1)} GB</div>
                        </div>
                        <div class="p-2 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-400">Playlists</div>
                            <div class="text-sm font-bold text-white">${Number(st.playlists_count || 0)}</div>
                            <div class="text-[10px] text-amber-400">Listas</div>
                        </div>
                    </div>
                </div>

                <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-3">
                    <h4 class="text-xs font-bold uppercase tracking-widest text-amber-400"><i class="fa-solid fa-heart-pulse mr-1.5"></i>Salud y Acciones Rápidas</h4>
                    <div class="grid grid-cols-2 gap-2 text-xs">
                        <div class="p-2.5 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-500">Sistema</div>
                            <div class="font-bold text-white truncate">${escapeHtml(sys.platform || '')}</div>
                        </div>
                        <div class="p-2.5 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-500">Uptime / CPUs</div>
                            <div class="font-bold text-white">${_formatUptimeShort(sys.uptime_sec)} · ${Number(sys.cpu_count || 1)} cores</div>
                        </div>
                        <div class="p-2.5 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-500">Carga CPU</div>
                            <div class="font-mono font-bold text-emerald-300 truncate">${escapeHtml(loadStr)}</div>
                        </div>
                        <div class="p-2.5 rounded-xl bg-black/40 border border-white/5">
                            <div class="text-[10px] text-zinc-500">Tareas Activas</div>
                            <div class="font-bold text-white truncate">${sys.rescan_status?.active ? `Escaneo ${sys.rescan_status.percent || 0}%` : (sys.download_status?.active ? `Descarga ${sys.download_status.percent}` : 'En reposo')}</div>
                        </div>
                    </div>
                    <div class="flex flex-wrap gap-2 pt-1">
                        <button type="button" onclick="rescanLibrary()" class="flex-1 px-3 py-2 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 text-xs font-bold transition">
                            <i class="fa-solid fa-rotate mr-1"></i>Sincronizar
                        </button>
                        <button type="button" onclick="closeKrakenSettingsModal(); showDuplicatesPanel();" class="flex-1 px-3 py-2 rounded-xl bg-amber-600/20 hover:bg-amber-600/35 border border-amber-500/40 text-amber-300 text-xs font-bold transition">
                            <i class="fa-solid fa-copy mr-1"></i>Duplicados
                        </button>
                    </div>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-2.5">
                    <h4 class="text-xs font-bold uppercase tracking-widest text-purple-400"><i class="fa-solid fa-flask mr-1.5"></i>Estado de Cuentas Beta</h4>
                    <div id="dash-betas-list" class="space-y-1.5 max-h-64 overflow-y-auto custom-scroll">${betasHtml}</div>
                </div>
                <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-2.5">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                        <h4 class="text-xs font-bold uppercase tracking-widest text-zinc-300"><i class="fa-solid fa-clock-rotate-left mr-1.5"></i>Actividad Reciente</h4>
                        <div class="flex items-center gap-1.5">
                            <select onchange="setAdminDashActivityFilter('type', this.value)" class="bg-black/60 border border-white/10 rounded-lg px-2 py-1 text-[10px] text-zinc-200 outline-none">
                                <option value="all" ${actType === 'all' ? 'selected' : ''}>Todos</option>
                                <option value="play" ${actType === 'play' ? 'selected' : ''}>Reproducciones</option>
                                <option value="play_audio" ${actType === 'play_audio' ? 'selected' : ''}>Audio</option>
                                <option value="play_video" ${actType === 'play_video' ? 'selected' : ''}>Video</option>
                                <option value="login" ${actType === 'login' ? 'selected' : ''}>Logins</option>
                                <option value="share_open" ${actType === 'share_open' ? 'selected' : ''}>Compartidos</option>
                                <option value="watch_party" ${actType === 'watch_party' ? 'selected' : ''}>Watch Party</option>
                                <option value="stream_stopped" ${actType === 'stream_stopped' ? 'selected' : ''}>Detenidos</option>
                            </select>
                            <select onchange="setAdminDashActivityFilter('user', this.value)" class="bg-black/60 border border-white/10 rounded-lg px-2 py-1 text-[10px] text-zinc-200 outline-none max-w-[130px]">
                                <option value="">Todos los usuarios</option>
                                ${userFilterOptions}
                            </select>
                        </div>
                    </div>
                    <div id="dash-activity-list" class="space-y-1.5 max-h-64 overflow-y-auto custom-scroll">${actHtml}</div>
                </div>
            </div>`;
        const nextBetas = document.getElementById('dash-betas-list');
        if (nextBetas && prevBetasScroll > 0) nextBetas.scrollTop = prevBetasScroll;
        const nextAct = document.getElementById('dash-activity-list');
        if (nextAct && prevActScroll > 0) nextAct.scrollTop = prevActScroll;
    } catch (e) {
        body.innerHTML = `<div class="p-4 rounded-xl bg-red-950/30 border border-red-500/30 text-xs text-red-300">Error de conexión obteniendo telemetría.</div>`;
    }
}
window.loadAdminDashboard = loadAdminDashboard;

function showUnifiedSettingsModal(d, initialTab = null, prefilledPin = '') {
    if (document.getElementById('kraken-settings-modal')) {
        closeKrakenSettingsModal();
    }

    const isAdmin = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    const adminTabs = ['dashboard', 'general', 'users', 'invites', 'adult'];
    const requestedTab = initialTab || (isAdmin ? 'profile' : 'profile');
    const safeInitialTab = (!isAdmin && adminTabs.includes(requestedTab)) ? 'profile' : requestedTab;
    const isMobileViewport = (window.innerWidth || 1024) < 768;
    const jumpDirectMobile = Boolean(initialTab);
    window._krkSettingsMobileDetailOpen = isMobileViewport && jumpDirectMobile;

    window._settingsModalStatusData = d || {};
    window._currentAdminModalPin = prefilledPin || '';
    window._adminPinVerified = prefilledPin ? prefilledPin : '';
    window._currentSettingsTab = safeInitialTab;
    window._spotifyMatchData = null;
    window._spotifyFilterMode = 'all';

    const userObj = (window.krakenAuth && typeof window.krakenAuth.getUser === 'function')
        ? window.krakenAuth.getUser()
        : {};
    const displayUser = window.MY_NAME || userObj.username || 'Usuario';
    const displayEmail = window.MY_EMAIL || userObj.email || '';
    const userAvatar = userObj.avatar_url || '';
    const offMode = (typeof window.isOfflineModeEnabled === 'function' && window.isOfflineModeEnabled());

    const navBtn = (id, label, iconCls, keywords, extraCls = '') => `
        <button type="button" onclick="showSettingsTab('${id}')" id="tab-${id}" data-keywords="${keywords}"
            class="krk-settings-nav-item w-full flex items-center justify-between gap-3 px-4 py-3.5 md:py-2.5 md:px-3.5 text-left border-b border-white/5 md:border-b-0 md:rounded-xl text-sm md:text-xs font-medium text-zinc-200 hover:bg-white/[0.06] transition ${extraCls}">
            <span class="flex items-center gap-3 min-w-0">
                <i class="${iconCls} w-4 text-center shrink-0 opacity-80"></i>
                <span class="truncate">${label}</span>
            </span>
            <i class="fa-solid fa-chevron-right text-[10px] text-zinc-600 md:hidden shrink-0"></i>
        </button>`;

    const html = `
            <div id="kraken-settings-modal" class="fixed inset-0 bg-black/90 backdrop-blur-md z-[9999] flex items-center justify-center p-0 sm:p-4 md:p-6">
                <div class="bg-[#0b0c10] border border-white/10 sm:rounded-3xl w-full max-w-5xl h-full sm:h-[88vh] overflow-hidden shadow-2xl flex flex-col">
                    <div class="flex justify-between items-center px-4 sm:px-6 py-4 border-b border-white/10 bg-[#090a0e] shrink-0">
                        <div class="flex items-center gap-3 min-w-0">
                            <button type="button" onclick="handleSettingsBack()" class="w-9 h-9 rounded-xl bg-white/5 hover:bg-white/10 text-zinc-300 hover:text-white flex items-center justify-center transition shrink-0" title="Volver">
                                <i class="fa-solid fa-arrow-left text-sm"></i>
                            </button>
                            <div class="min-w-0">
                                <h2 id="settings-header-title" class="text-base sm:text-lg font-bold text-white truncate">Configuraciones</h2>
                                <p class="text-[11px] text-zinc-400 truncate hidden sm:block">${isAdmin ? 'Preferencias de cuenta, importador Spotify, Dashboard y Administración' : 'Preferencias personales e importador de playlists Spotify'}</p>
                            </div>
                        </div>
                        <button type="button" onclick="closeKrakenSettingsModal()" class="w-9 h-9 rounded-full bg-white/5 hover:bg-white/10 text-zinc-400 hover:text-white flex items-center justify-center transition shrink-0">
                            <i class="fa-solid fa-xmark text-base"></i>
                        </button>
                    </div>
                    
                    <div class="flex-1 min-h-0 flex flex-col md:grid md:grid-cols-[270px_1fr] overflow-hidden">
                        <!-- PANEL IZQUIERDO / LISTA ESTILO PLEX -->
                        <div id="settings-nav-pane" class="${window._krkSettingsMobileDetailOpen ? 'hidden md:flex' : 'flex'} flex-col min-h-0 border-r border-white/10 bg-[#090a0e] overflow-y-auto custom-scroll">
                            <div class="p-3.5 border-b border-white/5 shrink-0">
                                <div class="relative">
                                    <i class="fa-solid fa-magnifying-glass absolute left-3.5 top-3 text-zinc-500 text-xs"></i>
                                    <input type="text" id="settings-search-input" oninput="filterSettingsMenu(this.value)" placeholder="Buscar"
                                        class="w-full bg-white/[0.06] border border-white/10 rounded-full py-2 pl-9 pr-4 text-xs text-white placeholder-zinc-400 focus:outline-none focus:border-emerald-500 transition">
                                </div>
                            </div>

                            <div class="p-2 md:p-3 space-y-0.5 flex-1">
                                <div class="px-3 py-1.5 text-[10px] font-bold uppercase tracking-widest text-zinc-500 hidden md:block">Tu Cuenta</div>
                                ${navBtn('profile', 'Mi Cuenta', 'fa-regular fa-circle-user text-emerald-400', 'cuenta perfil nombre avatar contraseña sesion logout')}
                                ${navBtn('playback', 'Experiencia de reproducción', 'fa-solid fa-circle-play text-cyan-400', 'idioma titulos sagas colecciones volumen velocidad reproduccion ahorro datos calidad audio video bitrate')}
                                ${navBtn('subtitles', 'Subtítulos', 'fa-solid fa-closed-captioning text-indigo-400', 'subtitulos tamaño estilo letra')}
                                ${navBtn('spotify', 'Importar de Spotify', 'fa-brands fa-spotify text-emerald-400', 'spotify playlist importar musica canciones')}
                                ${navBtn('about', 'Acerca de Kraken', 'fa-solid fa-circle-info text-zinc-400', 'acerca version offline service worker sw')}

                                ${isAdmin ? `
                                <div class="pt-3 mt-2 border-t border-white/10">
                                    <div class="px-3 py-1.5 text-[10px] font-bold uppercase tracking-widest text-amber-400/85">Administración</div>
                                    ${navBtn('dashboard', 'Dashboard en Vivo', 'fa-solid fa-gauge-high text-amber-400', 'dashboard plex streams hls disco cpu salud betas')}
                                    ${navBtn('general', 'Servidor y Rutas', 'fa-solid fa-server text-emerald-400', 'servidor ruta carpeta url dominio pin subdl red tunel')}
                                    ${navBtn('users', 'Usuarios', 'fa-solid fa-users text-cyan-400', 'usuarios cuentas crear borrar beta')}
                                    ${navBtn('invites', 'Invitaciones', 'fa-solid fa-ticket text-purple-400', 'invitaciones codigos beta temporal permanente')}
                                    ${navBtn('adult', 'Bóveda +18', 'fa-solid fa-shield-halved text-rose-400', 'adulto 18 vault oculto clasificacion')}
                                </div>` : ''}
                            </div>
                        </div>

                        <!-- PANEL DERECHO / DETALLE -->
                        <div id="settings-detail-pane" class="${window._krkSettingsMobileDetailOpen ? 'block' : 'hidden md:block'} flex-1 overflow-y-auto p-4 sm:p-6 custom-scroll">

                        <!-- TAB: EXPERIENCIA DE REPRODUCCIÓN -->
                        <div id="content-playback" class="hidden">
                            <div class="space-y-4">
                                <p class="text-xs text-zinc-400">Estas preferencias se aplican al instante y se guardan en este dispositivo.</p>

                                <div class="p-3.5 rounded-xl bg-black/40 border border-white/10">
                                    <label class="block text-xs font-bold text-zinc-300 uppercase tracking-widest mb-2">
                                        <i class="fa-solid fa-language text-emerald-500 mr-1.5"></i> Idioma de Títulos en Catálogo
                                    </label>
                                    <div class="grid grid-cols-3 gap-2">
                                        <button type="button" id="pref-lang-es" onclick="setSettingsTitleLang('es')" class="px-3 py-2 rounded-lg text-xs font-bold transition">🇲🇽 Español</button>
                                        <button type="button" id="pref-lang-en" onclick="setSettingsTitleLang('en')" class="px-3 py-2 rounded-lg text-xs font-bold transition">🇺🇸 Inglés</button>
                                        <button type="button" id="pref-lang-orig" onclick="setSettingsTitleLang('orig')" class="px-3 py-2 rounded-lg text-xs font-bold transition">🌐 Original</button>
                                    </div>
                                </div>

                                <label class="flex items-center justify-between cursor-pointer bg-black/40 border border-white/10 rounded-xl px-4 py-3">
                                    <div>
                                        <span class="text-xs font-bold text-zinc-300 uppercase tracking-widest block">
                                            <i class="fa-solid fa-layer-group text-amber-400 mr-1.5"></i> Agrupar Sagas / Colecciones
                                        </span>
                                        <span class="text-[11px] text-zinc-500">Une películas de una franquicia en una sola tarjeta</span>
                                    </div>
                                    <input type="checkbox" id="pref-group-collections" onchange="toggleSettingsGroupCollections(this.checked)"
                                           class="w-5 h-5 accent-emerald-500">
                                </label>

                                <label class="flex items-center justify-between cursor-pointer bg-black/40 border border-white/10 rounded-xl px-4 py-3">
                                    <div>
                                        <span class="text-xs font-bold text-zinc-300 uppercase tracking-widest block">
                                            <i class="fa-solid fa-microphone-lines text-emerald-400 mr-1.5"></i> Letra en vivo en el reproductor
                                        </span>
                                        <span class="text-[11px] text-zinc-500">Muestra el verso actual iluminado en la barra de reproducción (móvil y escritorio)</span>
                                    </div>
                                    <input type="checkbox" id="pref-live-bar-lyrics" ${(typeof window.isLiveBarLyricsEnabled !== 'function' || window.isLiveBarLyricsEnabled()) ? 'checked' : ''} onchange="toggleSettingsLiveBarLyrics(this.checked)"
                                           class="w-5 h-5 accent-emerald-500">
                                </label>

                                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-volume-high text-emerald-500 mr-1"></i> Volumen inicial
                                        </label>
                                        <select id="pref-default-volume" onchange="setVideoPref('defaultVolume', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="1">100%</option>
                                            <option value="0.75">75%</option>
                                            <option value="0.5">50%</option>
                                        </select>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-gauge-high text-emerald-500 mr-1"></i> Velocidad por defecto
                                        </label>
                                        <select id="pref-default-rate" onchange="setVideoPref('defaultRate', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="0.5">0.5x</option>
                                            <option value="0.75">0.75x</option>
                                            <option value="1" selected>1x (normal)</option>
                                            <option value="1.25">1.25x</option>
                                            <option value="1.5">1.5x</option>
                                            <option value="2">2x</option>
                                        </select>
                                    </div>
                                </div>

                                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-signal text-cyan-400 mr-1"></i> Calidad de audio / Ahorro de datos
                                        </label>
                                        <select id="pref-audio-quality" onchange="if(typeof window.setKrakenAudioQuality==='function') window.setKrakenAudioQuality(this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-cyan-500 transition">
                                            <option value="original" ${((typeof window.getKrakenAudioQuality === 'function' ? window.getKrakenAudioQuality() : 'original') === 'original') ? 'selected' : ''}>Original (sin compresión)</option>
                                            <option value="normal" ${((typeof window.getKrakenAudioQuality === 'function' ? window.getKrakenAudioQuality() : 'original') === 'normal') ? 'selected' : ''}>Normal (160 kbps AAC)</option>
                                            <option value="saver" ${((typeof window.getKrakenAudioQuality === 'function' ? window.getKrakenAudioQuality() : 'original') === 'saver') ? 'selected' : ''}>Ahorro (96 kbps AAC)</option>
                                            <option value="ultra" ${((typeof window.getKrakenAudioQuality === 'function' ? window.getKrakenAudioQuality() : 'original') === 'ultra') ? 'selected' : ''}>Ahorro Extremo (64 kbps AAC)</option>
                                        </select>
                                        <p class="text-[11px] text-zinc-500 mt-1.5 leading-snug">Aplica solo a streaming online; tus canciones descargadas en modo Offline siempre suenan en calidad original sin gastar datos.</p>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-tv text-emerald-400 mr-1"></i> Calidad de video por defecto · Web/Móvil
                                        </label>
                                        <select id="pref-video-quality" onchange="try{localStorage.setItem('kraken_video_quality',this.value);}catch(_){} try{var nb=window.KrakenMobile||window.KrakenTV;if(nb&&typeof nb.syncNativeQualityPrefs==='function'){nb.syncNativeQualityPrefs(this.value,localStorage.getItem('kraken_audio_quality')||'original');}}catch(_){} if(window.currentArtPlayer && typeof window.currentArtPlayer.switchVideoQuality==='function' && !(window.KRAKEN_SYNC_WATCH_PARTY && window.KRAKEN_SYNC_WATCH_PARTY.role==='guest')){window.currentArtPlayer.switchVideoQuality(this.value);}"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="original" ${((localStorage.getItem('kraken_video_quality') || 'original') === 'original') ? 'selected' : ''}>Original</option>
                                            <option value="1080p" ${((localStorage.getItem('kraken_video_quality') || 'original') === '1080p') ? 'selected' : ''}>1080p (6 Mbps)</option>
                                            <option value="720p" ${((localStorage.getItem('kraken_video_quality') || 'original') === '720p') ? 'selected' : ''}>720p (3 Mbps)</option>
                                            <option value="480p" ${((localStorage.getItem('kraken_video_quality') || 'original') === '480p') ? 'selected' : ''}>480p (Ahorro)</option>
                                            <option value="360p" ${((localStorage.getItem('kraken_video_quality') || 'original') === '360p') ? 'selected' : ''}>360p (Red baja)</option>
                                        </select>
                                        <p class="text-[11px] text-zinc-500 mt-1.5 leading-snug">Se recuerda para tus próximas películas y episodios fuera de salas moderadas.</p>
                                    </div>
                                </div>

                                <div>
                                    <label class="flex items-center justify-between cursor-pointer bg-black/50 border border-white/10 rounded-xl px-4 py-3">
                                        <span class="text-xs font-bold text-zinc-400 uppercase tracking-widest">
                                            <i class="fa-solid fa-forward text-emerald-500 mr-1"></i> Auto-reproducir siguiente episodio
                                        </span>
                                        <input type="checkbox" id="pref-autonext" onchange="setVideoPref('autonext', this.checked)"
                                               class="w-5 h-5 accent-emerald-500">
                                    </label>
                                </div>
                            </div>
                        </div>

                        <!-- TAB: SUBTÍTULOS -->
                        <div id="content-subtitles" class="hidden">
                            <div class="space-y-4">
                                <p class="text-xs text-zinc-400">Personaliza cómo se ven los subtítulos en películas y series en este dispositivo.</p>
                                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-closed-captioning text-emerald-500 mr-1"></i> Tamaño de subtítulos
                                        </label>
                                        <select id="pref-subtitle-size" onchange="setVideoPref('subtitleSize', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="small">Pequeño</option>
                                            <option value="medium" selected>Mediano (recomendado)</option>
                                            <option value="large">Grande</option>
                                            <option value="xlarge">Extra grande</option>
                                        </select>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-text-height text-emerald-500 mr-1"></i> Estilo de subtítulos
                                        </label>
                                        <select id="pref-subtitle-style" onchange="setVideoPref('subtitleStyle', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="outline" selected>Contorno (texto nítido)</option>
                                            <option value="background">Fondo oscuro</option>
                                            <option value="both">Contorno + fondo</option>
                                            <option value="shadow">Sombra suave</option>
                                            <option value="netflix">Estilo Netflix (negrita)</option>
                                            <option value="yellow">Amarillo clásico</option>
                                        </select>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-palette text-emerald-500 mr-1"></i> Color del texto
                                        </label>
                                        <select id="pref-subtitle-color" onchange="setVideoPref('subtitleColor', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="white" selected>Blanco</option>
                                            <option value="yellow">Amarillo</option>
                                            <option value="cyan">Cian</option>
                                            <option value="green">Verde suave</option>
                                        </select>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-font text-emerald-500 mr-1"></i> Fuente
                                        </label>
                                        <select id="pref-subtitle-font" onchange="setVideoPref('subtitleFont', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="sans" selected>Sans (moderna)</option>
                                            <option value="serif">Serif (clásica)</option>
                                            <option value="mono">Monoespaciada</option>
                                            <option value="rounded">Redondeada</option>
                                        </select>
                                    </div>

                                    <div>
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">
                                            <i class="fa-solid fa-arrows-up-down text-emerald-500 mr-1"></i> Posición
                                        </label>
                                        <select id="pref-subtitle-pos" onchange="setVideoPref('subtitlePos', this.value)"
                                                class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                            <option value="bottom" selected>Abajo (normal)</option>
                                            <option value="raised">Elevada</option>
                                        </select>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- TAB: IMPORTAR PLAYLIST DE SPOTIFY (TODOS LOS USUARIOS) -->
                        <div id="content-spotify" class="hidden">
                            <div class="space-y-4">
                                <div class="p-4 rounded-2xl bg-emerald-950/20 border border-emerald-500/25 space-y-3">
                                    <div class="flex items-start gap-3">
                                        <div class="w-10 h-10 rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center shrink-0">
                                            <i class="fa-brands fa-spotify text-xl"></i>
                                        </div>
                                        <div>
                                            <div class="flex items-center gap-2 flex-wrap">
                                                <h3 class="text-sm font-bold text-white">Importar Playlist de Spotify a tu Cuenta</h3>
                                                <span id="user-spotify-api-badge" class="hidden px-2 py-0.5 rounded-full text-[10px] font-bold"></span>
                                            </div>
                                            <p class="text-xs text-zinc-400 mt-0.5">Pega el link de una playlist o álbum de Spotify. Kraken buscará todas las canciones disponibles en la biblioteca y creará tu playlist sin necesidad de descargar archivos.</p>
                                        </div>
                                    </div>

                                    <div class="flex flex-col sm:flex-row gap-2">
                                        <input type="text" id="user-spotify-url"
                                               placeholder="https://open.spotify.com/playlist/... o enlace corto"
                                               class="flex-1 min-w-0 bg-black/60 border border-white/15 rounded-xl px-4 py-2.5 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500">
                                        <button type="button" id="btn-user-spotify-check" onclick="checkSpotifyPlaylist({ source: 'user' })"
                                                class="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold whitespace-nowrap transition shadow-lg">
                                            <i class="fa-solid fa-magnifying-glass mr-1.5"></i> Analizar Playlist
                                        </button>
                                    </div>

                                    <details class="text-xs">
                                        <summary class="text-zinc-400 hover:text-emerald-300 cursor-pointer select-none">
                                            ¿Playlist privada o muy larga? Pega los links o nombres aquí
                                        </summary>
                                        <textarea id="user-spotify-raw" rows="4"
                                                  placeholder="Pega links de canciones de Spotify (uno por línea) o &quot;Artista - Canción&quot;"
                                                  class="mt-2 w-full bg-black/60 border border-white/10 rounded-xl p-3 text-xs text-white placeholder-zinc-600 focus:outline-none focus:border-emerald-500 font-mono"></textarea>
                                    </details>
                                </div>

                                <div id="user-spotify-match-results" class="hidden space-y-3"></div>
                            </div>
                        </div>

                        <!-- TAB: ACERCA DE KRAKEN -->
                        <div id="content-about" class="hidden">
                            <div class="space-y-4">
                                <div class="p-4 rounded-2xl bg-black/40 border border-white/10 flex items-center justify-between gap-3">
                                    <div>
                                        <div class="text-xs text-zinc-400 uppercase tracking-widest font-bold">Kraken Media Server</div>
                                        <div class="text-lg font-black text-white mt-0.5">v${escapeHtml(window.OFFLINE_VERSION || window.APP_VERSION || '5.0.2')}</div>
                                        <div class="text-xs text-zinc-400 mt-1">Estado actual: <strong class="${offMode ? 'text-amber-400' : 'text-emerald-400'}">${offMode ? 'Modo Offline' : 'En Línea'}</strong></div>
                                    </div>
                                    <img src="/assets/kraken-512.png?v=5.0.2.27" class="w-12 h-12 object-contain drop-shadow-[0_0_12px_rgba(16,185,129,0.35)]" alt="Kraken">
                                </div>
                                <div class="flex flex-wrap gap-2.5">
                                    <button type="button" onclick="closeKrakenSettingsModal(); if(typeof ver==='function') ver('offline');"
                                        class="flex-1 min-w-[160px] px-4 py-2.5 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/35 border border-emerald-500/40 text-emerald-300 text-xs font-bold transition">
                                        <i class="fa-solid fa-download mr-1.5"></i> Ver Descargas Offline
                                    </button>
                                    <button type="button" onclick="if(typeof updateServiceWorker==='function') updateServiceWorker();"
                                        class="flex-1 min-w-[160px] px-4 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-zinc-200 text-xs font-bold transition">
                                        <i class="fa-solid fa-rotate-right mr-1.5"></i> Actualizar Caché PWA
                                    </button>
                                </div>
                            </div>
                        </div>

                        <!-- TAB: MI CUENTA -->
                        <div id="content-profile" class="hidden">
                            <div class="space-y-4">
                                <div class="flex items-center gap-4 p-4 rounded-2xl bg-black/40 border border-white/10">
                                    <div class="w-16 h-16 rounded-2xl bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center text-2xl font-bold text-white overflow-hidden shrink-0">
                                        ${userAvatar ? `<img src="${escapeHtml(userAvatar)}" class="w-full h-full object-cover">` : escapeHtml(displayUser.charAt(0).toUpperCase() || '🐙')}
                                    </div>
                                    <div class="min-w-0 flex-1">
                                        <div class="text-base font-bold text-white truncate">${escapeHtml(displayUser)}</div>
                                        <div class="text-xs text-zinc-400 font-mono truncate">${escapeHtml(displayEmail || 'Sesión local')}</div>
                                    </div>
                                </div>

                                <button type="button" onclick="closeKrakenSettingsModal(); if(typeof showEditProfileModal==='function') showEditProfileModal();"
                                        class="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-bold py-3 rounded-xl transition flex items-center justify-center gap-2">
                                    <i class="fa-solid fa-user-pen"></i> Editar Nombre, Avatar y Contraseña
                                </button>

                                <button type="button" onclick="closeKrakenSettingsModal(); if(window.krakenAuth) window.krakenAuth.logout();"
                                        class="w-full bg-red-600/15 hover:bg-red-600/30 text-red-400 border border-red-500/30 font-bold py-3 rounded-xl transition flex items-center justify-center gap-2">
                                    <i class="fa-solid fa-right-from-bracket"></i> Cerrar Sesión
                                </button>
                            </div>
                        </div>

                        ${isAdmin ? `
                        <!-- TAB (ADMIN): DASHBOARD EN VIVO -->
                        <div id="content-dashboard" class="hidden space-y-4">
                            <div class="flex flex-wrap items-center justify-between gap-2">
                                <div>
                                    <h3 class="text-base font-black text-white flex items-center gap-2">
                                        <i class="fa-solid fa-gauge-high text-amber-400"></i> Dashboard del Servidor
                                    </h3>
                                    <p class="text-[11px] text-zinc-400">Streams activos, almacenamiento, transcodificación y cuentas beta</p>
                                </div>
                                <button type="button" onclick="loadAdminDashboard()" class="px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-bold text-zinc-200 transition">
                                    <i class="fa-solid fa-arrows-rotate mr-1.5 text-emerald-400"></i>Actualizar ahora
                                </button>
                            </div>
                            <div id="admin-dashboard-body" class="space-y-4"></div>

                            <!-- CONSOLA DEL SERVIDOR EN VIVO (RESPONSIVA) -->
                            <div class="rounded-2xl bg-[#07090d] border border-emerald-500/25 overflow-hidden shadow-lg">
                                <div class="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 bg-emerald-950/25 border-b border-emerald-500/20">
                                    <div class="flex items-center gap-2 flex-wrap">
                                        <i class="fa-solid fa-terminal text-emerald-400 text-xs"></i>
                                        <span class="text-xs font-extrabold uppercase tracking-wider text-emerald-300">Consola del Servidor</span>
                                        <div class="flex items-center gap-1 ml-1">
                                            <button type="button" id="btn-console-mode-live" onclick="setConsoleMode('live')"
                                                class="px-2.5 py-1 rounded-lg bg-emerald-500/25 border border-emerald-500/50 text-emerald-300 text-[11px] font-bold transition">
                                                Vivo (/api/logs)
                                            </button>
                                            <button type="button" id="btn-console-mode-errors" onclick="setConsoleMode('errors')"
                                                class="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-400 text-[11px] font-bold transition">
                                                Errores (kraken_errors.log)
                                            </button>
                                        </div>
                                    </div>
                                    <div class="flex items-center gap-1.5">
                                        <button type="button" id="btn-console-pause" onclick="toggleConsolePause()"
                                            class="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-300 text-[11px] font-bold transition">
                                            <i class="fa-solid fa-pause mr-1"></i>Pausar
                                        </button>
                                        <button type="button" onclick="copyConsoleLogs()"
                                            class="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-300 text-[11px] font-bold transition" title="Copiar logs">
                                            <i class="fa-regular fa-copy mr-1"></i>Copiar
                                        </button>
                                        <button type="button" onclick="clearConsoleLogs()"
                                            class="px-2.5 py-1 rounded-lg bg-red-950/40 hover:bg-red-900/40 border border-red-500/30 text-red-300 text-[11px] font-bold transition" title="Limpiar consola">
                                            <i class="fa-solid fa-trash mr-1"></i>Limpiar
                                        </button>
                                    </div>
                                </div>
                                <div id="console-content"
                                    class="h-52 sm:h-64 overflow-y-auto p-3 font-mono text-[11px] leading-relaxed text-emerald-400/95 break-words select-text custom-scroll">
                                    Cargando registros...
                                </div>
                            </div>
                        </div>

                        <!-- TAB (ADMIN): SERVIDOR -->
                        <div id="content-general" class="hidden">
                            <div class="space-y-4">
                                <div id="settings-network-card-host"></div>
                                <div>
                                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">Ruta de Archivos</label>
                                    <div class="flex gap-2">
                                        <input type="text" id="settings-media-path" value="${escapeHtml(d.current_media_path || '')}" placeholder="Ej: /Volumes/MiDisco o D:\\Mis Discos" 
                                               class="flex-1 min-w-0 bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                        <button type="button" onclick="pickAdminSettingsFolder()" id="btn-pick-settings-folder"
                                                class="px-4 py-3 rounded-xl bg-emerald-600/25 hover:bg-emerald-600/40 border border-emerald-500/40 text-emerald-300 text-xs font-bold whitespace-nowrap transition">
                                            <i class="fa-solid fa-folder mr-1"></i> Elegir
                                        </button>
                                    </div>
                                    <p class="text-[10px] text-zinc-500 mt-1">Kraken usa la subcarpeta <span class="text-zinc-300 font-mono">Kraken Media</span> dentro de esta ruta (o puedes seleccionar directamente tu carpeta <span class="text-zinc-300 font-mono">Kraken Media</span>).</p>
                                </div>
                                <div>
                                    <div class="flex items-center justify-between mb-2">
                                        <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest">
                                            URL Pública / Dominio (Opcional)
                                        </label>
                                        <button type="button" onclick="showServerUrlHelp(event)" class="text-zinc-400 hover:text-emerald-400 text-xs px-2 py-0.5 rounded-full bg-white/5 border border-white/10 hover:border-emerald-500/40 transition flex items-center gap-1 cursor-pointer">
                                            <i class="fa-solid fa-circle-question text-emerald-400"></i>
                                            <span class="text-[10px]">¿Qué es esto?</span>
                                        </button>
                                    </div>
                                    <input type="text" id="settings-public-url" value="${escapeHtml(d.public_url || '')}" placeholder="Ej: https://kraken.ederzu.com" 
                                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition text-sm">
                                    <div id="server-url-tooltip-box" class="hidden mt-2 p-3 bg-zinc-800/90 border border-emerald-500/30 rounded-xl text-[11px] text-zinc-300 leading-relaxed shadow-xl">
                                        <div class="flex items-start gap-2">
                                            <i class="fa-solid fa-shield-halved text-emerald-400 mt-0.5 shrink-0"></i>
                                            <div>
                                                <strong class="text-white block mb-1">Conexión Externa y Enlaces Compartidos:</strong>
                                                Este campo es <em>opcional</em>. Se utiliza para generar enlaces de música compartida (<code class="text-emerald-300">/share/...</code>) y enviar contenido a Chromecast fuera de tu red local cuando tienes un túnel (Cloudflare Tunnel, Tailscale, DuckDNS) o tu propio dominio apuntando a Kraken.<br><br>
                                                <span class="text-zinc-400">• Si usas túnel o dominio (ej. <strong>https://kraken.ederzu.com</strong>), ponlo aquí.<br>
                                                • Si no cuentas con túnel o solo usas Kraken en tu casa o red Wi-Fi local, <strong>déjalo en blanco</strong> y funcionará automáticamente con tu IP local.</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>

                                <div class="flex items-center justify-between gap-3 bg-white/[0.03] border border-white/10 rounded-xl px-4 py-3">
                                    <div>
                                        <div class="text-xs font-bold text-white flex items-center gap-1.5">
                                            <i class="fa-solid fa-hard-drive text-emerald-400"></i>
                                            Mantener despiertos el equipo y el disco (USB / Orico)
                                        </div>
                                        <div class="text-[11px] text-zinc-400 mt-0.5">Mientras Kraken esté abierto, el equipo no se duerme y el disco externo no se apaga. La pantalla sí puede apagarse.</div>
                                    </div>
                                    <label class="relative inline-flex items-center cursor-pointer shrink-0">
                                        <input type="checkbox" id="settings-keep-disk-awake" ${d.keep_disk_awake ? 'checked' : ''} class="sr-only peer">
                                        <div class="w-11 h-6 bg-zinc-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-500"></div>
                                    </label>
                                </div>
                                
                                <div>
                                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">Nuevo PIN Maestro</label>
                                    <input type="password" id="settings-new-pin" placeholder="Mínimo 4 dígitos" minlength="4"
                                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                </div>
                                
                                <div>
                                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">Código Especial</label>
                                    <input type="password" id="settings-secret-word" placeholder="*****"
                                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                </div>

                                <!-- TARJETA UNIFICADA DE APIs EXTERNAS -->
                                <div class="p-4 rounded-2xl bg-white/[0.03] border border-white/10 space-y-3.5">
                                    <div class="flex items-center justify-between gap-2 pb-2 border-b border-white/10">
                                        <div>
                                            <div class="text-xs font-extrabold uppercase tracking-wider text-emerald-400 flex items-center gap-1.5">
                                                <i class="fa-solid fa-plug"></i> APIs Externas y Servicios
                                            </div>
                                            <p class="text-[11px] text-zinc-400 mt-0.5">Se guardan en este servidor y nunca se envían al navegador.</p>
                                        </div>
                                    </div>

                                    <!-- 1. Spotify Web API -->
                                    <div class="space-y-2.5 p-3 rounded-xl bg-black/40 border border-white/5">
                                        <div class="flex items-center justify-between gap-2 flex-wrap">
                                            <label class="text-xs font-bold text-white flex items-center gap-1.5">
                                                <i class="fa-brands fa-spotify text-emerald-400"></i> Spotify Web API (Opcional)
                                            </label>
                                            <span id="spotify-api-status-badge" class="px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                                (d.has_spotify_api && d.has_spotify_oauth)
                                                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                                                    : (d.has_spotify_api
                                                        ? 'bg-amber-500/20 text-amber-300 border border-amber-500/35'
                                                        : 'bg-zinc-800 text-zinc-400 border border-white/10')
                                            }">
                                                ${(d.has_spotify_api && d.has_spotify_oauth)
                                                    ? 'Conectada ✓ (+100 temas)'
                                                    : (d.has_spotify_api ? 'Falta autorizar OAuth' : 'Sin configurar')}
                                            </span>
                                        </div>
                                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                            <input type="password" id="settings-spotify-client-id" autocomplete="new-password"
                                                   placeholder="${d.has_spotify_api ? 'Client ID guardado (escribir para cambiar)' : 'Spotify Client ID'}"
                                                   class="w-full bg-black/60 border border-white/10 rounded-xl px-3 py-2.5 text-xs text-white focus:outline-none focus:border-emerald-500 transition">
                                            <input type="password" id="settings-spotify-client-secret" autocomplete="new-password"
                                                   placeholder="${d.has_spotify_api ? 'Client Secret guardado (escribir para cambiar)' : 'Spotify Client Secret'}"
                                                   class="w-full bg-black/60 border border-white/10 rounded-xl px-3 py-2.5 text-xs text-white focus:outline-none focus:border-emerald-500 transition">
                                        </div>
                                        <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/10 space-y-1.5">
                                            <div class="flex items-center justify-between gap-2">
                                                <span class="text-[10px] font-bold uppercase tracking-wider text-zinc-400">Redirect URI (agrégala en Spotify Dashboard)</span>
                                                <button type="button" onclick="copyTextQuick(document.getElementById('spotify-redirect-uri-text')?.textContent || '', 'Redirect URI')"
                                                    class="px-2 py-0.5 rounded-md bg-white/10 hover:bg-white/20 text-[10px] font-bold text-emerald-300 transition shrink-0">
                                                    <i class="fa-regular fa-copy mr-1"></i>Copiar
                                                </button>
                                            </div>
                                            <div id="spotify-redirect-uri-text" class="text-[11px] font-mono text-emerald-300 break-all select-all">${escapeHtml(d.spotify_redirect_uri || '')}</div>
                                        </div>
                                        <div class="flex flex-wrap items-center gap-2 pt-0.5">
                                            <button type="button" id="btn-spotify-oauth-connect" onclick="connectSpotifyOAuth()"
                                                class="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition shadow flex items-center gap-1.5">
                                                <i class="fa-brands fa-spotify"></i>
                                                <span>${d.has_spotify_oauth ? 'Reconectar Cuenta de Spotify' : 'Conectar Cuenta de Spotify'}</span>
                                            </button>
                                            ${d.has_spotify_oauth ? `
                                            <button type="button" onclick="disconnectSpotifyOAuth()"
                                                class="px-3 py-2 rounded-xl bg-red-950/40 hover:bg-red-900/40 border border-red-500/30 text-red-300 text-xs font-bold transition">
                                                Desconectar
                                            </button>` : ''}
                                        </div>
                                        <div id="spotify-oauth-link-box" class="hidden p-2.5 rounded-lg bg-emerald-950/30 border border-emerald-500/30 text-[11px] text-emerald-200 space-y-1"></div>
                                        <p class="text-[10px] text-zinc-400 leading-relaxed">No requiere <strong>User ID</strong>. Desde 2026 Spotify exige OAuth de usuario (en App en <em>Development Mode</em> necesitas cuenta Premium y tu usuario autorizado en <em>User Management</em>). Añade la <strong>Redirect URI</strong> de arriba en <em>Settings → Redirect URIs</em>, guarda <strong>Client ID / Secret</strong> y pulsa <strong>Conectar Cuenta de Spotify</strong>.</p>
                                    </div>

                                    <!-- 2. TMDB API -->
                                    <div class="space-y-1.5">
                                        <div class="flex items-center justify-between gap-2">
                                            <label class="text-xs font-bold text-zinc-300 uppercase tracking-wider">API key de TMDB</label>
                                            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${d.has_tmdb_api_key ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'}">
                                                ${d.has_tmdb_api_key ? 'Personalizada ✓' : 'Clave integrada'}
                                            </span>
                                        </div>
                                        <input type="password" id="settings-tmdb-api-key" autocomplete="new-password"
                                               placeholder="${d.has_tmdb_api_key ? 'Ya configurada; escribe otra solo para reemplazarla' : 'Opcional: usa tu propia API key de TMDB (v3)'}"
                                               class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition">
                                        <p class="text-[10px] text-zinc-500">Pósters, sinopsis, sagas, reparto y calificaciones para películas y series.</p>
                                    </div>

                                    <!-- 3. Last.fm API -->
                                    <div class="space-y-1.5">
                                        <div class="flex items-center justify-between gap-2">
                                            <label class="text-xs font-bold text-zinc-300 uppercase tracking-wider">API key de Last.fm</label>
                                            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${d.has_lastfm_api_key ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'}">
                                                ${d.has_lastfm_api_key ? 'Personalizada ✓' : 'Clave integrada'}
                                            </span>
                                        </div>
                                        <input type="password" id="settings-lastfm-api-key" autocomplete="new-password"
                                               placeholder="${d.has_lastfm_api_key ? 'Ya configurada; escribe otra solo para reemplazarla' : 'Opcional: usa tu propia API key de Last.fm'}"
                                               class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition">
                                        <p class="text-[10px] text-zinc-500">Artistas similares, biografías y mezclas inteligentes en Radio Kraken.</p>
                                    </div>

                                    <!-- 4. SubDL API -->
                                    <div class="space-y-1.5">
                                        <div class="flex items-center justify-between gap-2">
                                            <label class="text-xs font-bold text-zinc-300 uppercase tracking-wider">API key de SubDL</label>
                                            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${d.has_subdl_api_key ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-zinc-800 text-zinc-400 border border-white/10'}">
                                                ${d.has_subdl_api_key ? 'Configurada ✓' : 'Sin configurar'}
                                            </span>
                                        </div>
                                        <input type="password" id="settings-subdl-api-key" autocomplete="new-password"
                                               placeholder="${d.has_subdl_api_key ? 'Ya configurada; escribe otra solo para reemplazarla' : 'Pega aquí tu API key gratuita de SubDL'}"
                                               class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500 transition">
                                        <p class="text-[10px] text-zinc-500">Descarga automática de subtítulos para películas y series.</p>
                                    </div>
                                </div>
                                
                                <button onclick="saveSettings()" id="settings-save-btn"
                                        class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-3 rounded-xl transition-all hover:scale-[1.02] flex items-center justify-center gap-2">
                                    <i class="fa-solid fa-save"></i> Guardar Cambios
                                </button>
                            </div>
                        </div>
                        
                        <div id="content-users" class="hidden">
                            <div class="mb-4 flex flex-wrap sm:flex-nowrap gap-2.5">
                                <input type="text" id="new-user-name" placeholder="Nombre de usuario" 
                                       class="flex-1 min-w-[140px] bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                <input type="password" id="new-user-password" placeholder="Mín. 8 caracteres" minlength="8"
                                       class="w-full sm:w-40 bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition">
                                <button onclick="adminCreateUser()" class="w-full sm:w-auto bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-xl font-bold shrink-0">
                                    <i class="fa-solid fa-plus"></i> Crear
                                </button>
                            </div>
                            <div id="users-list" class="space-y-2 max-h-80 overflow-y-auto custom-scroll"></div>
                        </div>
                        
                        <div id="content-adult" class="hidden">
                            <div class="mb-6 p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                                <div>
                                    <h4 class="text-sm font-bold text-amber-300 flex items-center gap-1.5">
                                        <i class="fa-solid fa-child-reaching"></i> Auditoría y Clasificación · Modo Niños
                                    </h4>
                                    <p class="text-[11px] text-zinc-400 mt-0.5">Normaliza ratings en la DB (Rated R, MX:B-15, NR) y rellena clasificaciones/géneros faltantes desde .nfo y TMDB para que Modo Niños solo muestre contenido familiar real.</p>
                                </div>
                                <button type="button" id="btn-repair-kids-modal" onclick="repararClasificacionesNinos()"
                                    class="px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-black text-xs font-extrabold shrink-0 transition shadow">
                                    👶 Reparar Clasificaciones
                                </button>
                            </div>

                            <h3 class="text-white font-bold mb-2">Configuración de Contenido Adulto</h3>
                            <p class="text-xs text-zinc-400 mb-4">Los videos con estas clasificaciones se ocultarán automáticamente de la biblioteca y solo serán visibles para ti en la categoría "🔞 Adult" cuando uses el PIN.</p>
                            
                            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4" id="adult-ratings-grid">
                            </div>
                            <button onclick="applyAdultRatings()" class="w-full bg-red-600 hover:bg-red-700 text-white font-bold py-2 px-4 rounded-xl transition">Guardar y Aplicar Filtros Automáticos</button>
                            
                            <h3 class="text-white font-bold mt-8 mb-2">Contenido Oculto Manualmente</h3>
                            <div id="adult-items-list" class="space-y-2 max-h-48 overflow-y-auto custom-scroll"></div>
                        </div>
                    
                        <div id="content-invites" class="hidden">
                            <div class="mb-4">
                                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">Tipo de Invitación</label>
                                <div class="grid grid-cols-2 gap-3 mb-4">
                                    <button type="button" id="btn-inv-type-std" onclick="selectInviteType('standard')" class="p-3 rounded-xl border border-emerald-500 bg-emerald-500/20 text-white font-bold text-xs text-center transition">
                                        <i class="fa-solid fa-user-check mb-1 block text-base text-emerald-400"></i>
                                        Permanente
                                    </button>
                                    <button type="button" id="btn-inv-type-beta" onclick="selectInviteType('beta')" class="p-3 rounded-xl border border-white/10 bg-white/5 text-zinc-400 font-bold text-xs text-center hover:border-purple-500/50 transition">
                                        <i class="fa-solid fa-flask mb-1 block text-base text-purple-400"></i>
                                        Beta Temporal
                                    </button>
                                </div>

                                <div id="beta-trial-config-box" class="hidden mb-4 p-4 rounded-xl bg-purple-950/20 border border-purple-500/30">
                                    <label class="block text-xs font-bold text-purple-300 uppercase tracking-widest mb-2">Duración de la Prueba Beta</label>
                                    <select id="beta-trial-hours" class="w-full bg-black/60 border border-purple-500/30 rounded-xl px-4 py-2.5 text-white text-sm focus:outline-none focus:border-purple-400 transition">
                                        <option value="24">24 horas (1 día)</option>
                                        <option value="48">48 horas (2 días)</option>
                                        <option value="72" selected>72 horas (3 días - Recomendado)</option>
                                        <option value="168">7 días (1 semana)</option>
                                        <option value="336">14 días (2 semanas)</option>
                                        <option value="720">30 días (1 mes)</option>
                                    </select>
                                    <p class="text-[11px] text-zinc-400 mt-2">La cuenta del usuario caducará al cumplirse este período tras su registro.</p>
                                </div>

                                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2">Validez del Código de Invitación</label>
                                <select id="invite-duration" class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 transition mb-4">
                                    <option value="60">1 hora</option>
                                    <option value="1440" selected>24 horas</option>
                                    <option value="10080">1 semana</option>
                                    <option value="0">Nunca expira</option>
                                </select>
                                <button onclick="adminGenerateInvite()" class="bg-emerald-600 hover:bg-emerald-500 text-white px-6 py-3 rounded-xl font-bold mr-3 transition shadow-lg shadow-emerald-950">
                                    <i class="fa-solid fa-ticket mr-2"></i> Generar Código
                                </button>
                                <div id="invite-code-display" class="mt-4 p-4 bg-zinc-800 rounded-xl hidden border border-white/10">
                                    <div class="text-sm text-zinc-400 mb-1">Código de invitación:</div>
                                    <div class="text-3xl font-bold text-yellow-400 tracking-widest font-mono" id="invite-code-text"></div>
                                    <div class="text-sm text-emerald-400 mt-2" id="invite-code-expiry"></div>
                                    <div class="text-xs text-purple-300 mt-1 font-semibold hidden" id="invite-code-beta-info"></div>
                                </div>
                            </div>
                            <button onclick="adminClearInvites()" class="bg-red-600/20 hover:bg-red-600/40 text-red-400 border border-red-500/30 px-4 py-2 rounded-lg text-sm transition">
                                <i class="fa-solid fa-trash mr-1"></i> Invalidar Todos
                            </button>
                        </div>` : ''}
                        </div>
                    </div>
                </div>
            </div>`;
    document.body.insertAdjacentHTML('beforeend', html);
    window._selectedInviteType = 'standard';

    const pathInput = document.getElementById('settings-secret-word');
    if (pathInput) {
        pathInput.addEventListener('input', async function() {
            if (this.value.trim().toLowerCase() === 'adult') {
                this.value = '';
                await showSettingsTab('adult');
            }
        });
    }

    showSettingsTab(safeInitialTab, { keepMobileList: isMobileViewport && !jumpDirectMobile });
}

/**
 * `applyAdultRatings()`
 * Guarda los cambios de clasificación +18 seleccionados en el panel de administración.
 */
async function applyAdultRatings() {
    const checkboxes = document.querySelectorAll('.adult-rating-cb:checked');
    const ratings = Array.from(checkboxes).map(cb => cb.value);
    try {
        const r = await fetch('/api/admin/adult/apply', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ratings })
        });
        const d = await r.json();
        if (d.ok) {
            showToast('Filtros aplicados. ' + d.updated + ' actualizados.', 'success');
            loadAdultList();
            if (typeof cargarLib === 'function') await cargarLib();
        }
        else showToast(d.error || 'Error', 'error');
    } catch (e) { showToast('Error', 'error'); }
}

/**
 * `loadAdultList()`
 * Carga desde el servidor la lista de carpetas y archivos para gestionar su visibilidad +18.
 */
async function loadAdultList() {
    try {
        const r = await fetch('/api/admin/adult/list');
        const d = await r.json();
        if (d.items) {
            const list = document.getElementById('adult-items-list');
            if(list) {
                list.innerHTML = d.items.map(i => `
                    <div class="flex justify-between items-center bg-white/5 p-2 rounded">
                        <div class="truncate text-sm text-zinc-300 w-3/4">${i.title} <span class="text-xs text-zinc-500">(${i.tmdb_rating||'Sin rating'})</span></div>
                        <button onclick="toggleAdultItem('${i.rel_path}', false)" class="text-xs bg-emerald-600 px-2 py-1 rounded">Restaurar</button>
                    </div>
                `).join('');
            }
        }
    } catch (e) {}
}

/**
 * `toggleAdultItem(path, is_adult)`
 * Marca o desmarca un elemento específico como contenido restringido (+18).
 */
async function toggleAdultItem(path, is_adult) {
    try {
        const r = await fetch('/api/admin/adult/item', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path, is_adult })
        });
        const d = await r.json();
        if (d.ok) {
            showToast(is_adult ? 'Ocultado en Adult Vault' : 'Restaurado a Biblioteca', 'success');
            if (document.getElementById('content-adult')) loadAdultList();
            if (typeof cargarLib === 'function') await cargarLib();
        }
    } catch (e) {}
}

/**
 * `showSettingsTab(tab)`
 * Cambia la pestaña activa dentro del modal unificado (exige PIN Maestro en pestañas de Administración).
 */
async function showSettingsTab(tab, opts = {}) {
    const isAdmin = typeof window.isCurrentUserSuperAdmin === 'function' && window.isCurrentUserSuperAdmin();
    const adminTabs = ['dashboard', 'general', 'users', 'invites', 'adult'];
    const pinProtectedTabs = ['general', 'users', 'invites', 'adult'];

    if (adminTabs.includes(tab) && !isAdmin) {
        showToast('Sección exclusiva de administración', 'warning');
        tab = 'profile';
    }

    if (tab !== 'dashboard') {
        _stopAdminDashboardLoop();
    }

    if (pinProtectedTabs.includes(tab)) {
        let pin = window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
        if (!pin) {
            pin = getMasterPin('PIN Maestro requerido para acceder a Administración:');
        }
        if (!pin) return false;

        if (window._adminPinVerified !== pin) {
            try {
                const checkRes = await fetch('/api/admin/adult/list', {
                    headers: { 'X-Master-Pin': pin }
                });
                if (!checkRes.ok) {
                    sessionStorage.removeItem('kraken_master_pin');
                    window._currentAdminModalPin = '';
                    window._adminPinVerified = '';
                    showToast('PIN Maestro incorrecto', 'error');
                    return false;
                }
                window._adminPinVerified = pin;
            } catch (_) {
                showToast('No se pudo validar el PIN Maestro', 'error');
                return false;
            }
        }
        window._currentAdminModalPin = pin;
    }

    const userTabs = ['profile', 'playback', 'subtitles', 'spotify', 'about'];
    const allTabs = [...userTabs, ...adminTabs];
    allTabs.forEach(t => {
        const c = document.getElementById('content-' + t);
        if (c) c.classList.add('hidden');
        const b = document.getElementById('tab-' + t);
        if (b) {
            b.classList.remove('bg-emerald-600/20', 'border-l-2', 'border-emerald-400', 'text-emerald-300', 'font-bold');
            b.classList.add('text-zinc-200');
        }
    });

    const content = document.getElementById('content-' + tab);
    if (content) content.classList.remove('hidden');
    const tabBtn = document.getElementById('tab-' + tab);
    if (tabBtn) {
        tabBtn.classList.remove('text-zinc-200');
        tabBtn.classList.add('bg-emerald-600/20', 'border-l-2', 'border-emerald-400', 'text-emerald-300', 'font-bold');
    }
    window._currentSettingsTab = tab;

    const titlesMap = {
        profile: 'Mi Cuenta',
        playback: 'Experiencia de reproducción',
        subtitles: 'Subtítulos',
        spotify: 'Importar de Spotify',
        about: 'Acerca de Kraken',
        dashboard: 'Dashboard en Vivo',
        general: 'Servidor y Rutas',
        users: 'Usuarios',
        invites: 'Invitaciones',
        adult: 'Bóveda +18'
    };

    const isMobile = (window.innerWidth || 1024) < 768;
    const navPane = document.getElementById('settings-nav-pane');
    const detailPane = document.getElementById('settings-detail-pane');
    const titleEl = document.getElementById('settings-header-title');

    if (isMobile && !opts.keepMobileList && navPane && detailPane) {
        window._krkSettingsMobileDetailOpen = true;
        navPane.classList.add('hidden');
        detailPane.classList.remove('hidden');
        if (titleEl) titleEl.textContent = titlesMap[tab] || 'Configuraciones';
    } else if (titleEl) {
        titleEl.textContent = isMobile ? 'Configuraciones' : (titlesMap[tab] || 'Configuraciones');
    }

    if (tab === 'playback' || tab === 'subtitles') {
        loadVideoPrefs();
    } else if (tab === 'spotify' && typeof window.syncSpotifyApiConnectionBadge === 'function') {
        window.syncSpotifyApiConnectionBadge();
    } else if (tab === 'dashboard') {
        loadAdminDashboard();
        _startAdminDashboardLoop();
        if (typeof window.startDashboardConsole === 'function') {
            window.startDashboardConsole();
        }
    } else if (tab === 'general') {
        loadSettingsNetworkCard(window._currentAdminModalPin);
    } else if (tab === 'users') {
        loadAdminUsers();
    } else if (tab === 'adult') {
        _initAdultRatingsGrid();
    }
    return true;
}

function updateSettingsTitleLangButtons() {
    const lang = window.krakenTitleLang || localStorage.getItem('kraken_title_lang') || 'es';
    ['es', 'en', 'orig'].forEach(code => {
        const btn = document.getElementById('pref-lang-' + code);
        if (!btn) return;
        const active = (lang === code);
        btn.classList.toggle('bg-emerald-500', active);
        btn.classList.toggle('text-black', active);
        btn.classList.toggle('bg-white/5', !active);
        btn.classList.toggle('text-zinc-300', !active);
        btn.classList.toggle('hover:bg-white/10', !active);
    });
}

function setSettingsTitleLang(lang) {
    if (typeof window.changeKrakenTitleLang === 'function') {
        window.changeKrakenTitleLang(lang);
    } else {
        window.krakenTitleLang = ['es', 'en', 'orig'].includes(lang) ? lang : 'es';
        try { localStorage.setItem('kraken_title_lang', window.krakenTitleLang); } catch (_) {}
        if (typeof renderLib === 'function') renderLib();
    }
    updateSettingsTitleLangButtons();
    if (typeof showToast === 'function') {
        const labels = { es: '🇲🇽 Español', en: '🇺🇸 Inglés', orig: '🌐 Original' };
        showToast(`Idioma de títulos: ${labels[window.krakenTitleLang] || 'Español'}`, 'success');
    }
}

function toggleSettingsGroupCollections(enabled) {
    const nextVal = Boolean(enabled);
    if (typeof window.toggleGroupCollections === 'function' && Boolean(window.netflixGroupCollections) !== nextVal) {
        window.toggleGroupCollections();
    } else {
        window.netflixGroupCollections = nextVal;
        try { localStorage.setItem('kraken_group_collections', String(window.netflixGroupCollections)); } catch (_) {}
        if (typeof currentLibrary !== 'undefined' && currentLibrary === 'video' && typeof renderLib === 'function') {
            renderLib();
        }
    }
}

function toggleSettingsLiveBarLyrics(enabled) {
    const nextVal = Boolean(enabled);
    if (typeof window.setLiveBarLyricsEnabled === 'function') {
        window.setLiveBarLyricsEnabled(nextVal);
    } else {
        try { localStorage.setItem('kraken_live_bar_lyrics', nextVal ? 'true' : 'false'); } catch (_) {}
    }
    if (typeof showToast === 'function') {
        showToast(nextVal ? '🎤 Letra en vivo en reproductor activada' : '🎤 Letra en vivo en reproductor desactivada', 'info');
    }
}

function openSpotifyComparatorInDownloader() {
    document.getElementById('kraken-settings-modal')?.remove();
    if (typeof ver === 'function') ver('downloader');
    if (typeof switchDownloaderTab === 'function') switchDownloaderTab('spotify');
}

/**
 * `loadAdminUsers()`
 * Obtiene y renderiza la lista de usuarios registrados y sus permisos (rol, modo niños).
 */
function loadAdminUsers() {
    const list = document.getElementById('users-list');
    if (!list) {
        console.log('[ADMIN] users-list element not found');
        return;
    }

    list.innerHTML = '<div class="text-center py-4"><i class="fa-solid fa-spinner fa-spin text-emerald-500"></i> Cargando...</div>';

    const token = window.krakenAuth?.getToken() || localStorage.getItem('kraken_auth_token') || '';
    console.log('[ADMIN] Token:', token ? 'present' : 'missing');

    fetch('/api/admin/users', {
        headers: {
            'Authorization': 'Bearer ' + token,
            'X-Master-Pin': sessionStorage.getItem('kraken_master_pin') || ''
        }
    })
        .then(r => {
            console.log('[ADMIN] /api/admin/users status:', r.status);
            return r.json();
        })
        .then(d => {
            console.log('[ADMIN] Users data:', d);
            if (d.users && d.users.length > 0) {
                list.innerHTML = d.users.map(u => `
                <div class="flex items-center justify-between bg-zinc-800/50 rounded-xl px-4 py-3">
                    <div class="flex items-center gap-3">
                        <div class="w-10 h-10 rounded-full bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center text-white font-bold overflow-hidden">
                            ${u.avatar_url ? '<img src="' + u.avatar_url + '" class="w-full h-full object-cover">' : (u.username ? u.username.charAt(0).toUpperCase() : '🐙')}
                        </div>
                        <div>
                            <div class="text-white font-medium flex items-center gap-2">
                                <span>${u.username}</span>
                                ${u.is_superadmin ? '<span class="px-2 py-0.5 rounded text-[9px] font-bold bg-yellow-500/20 text-yellow-400 border border-yellow-500/40">ADMIN</span>' : (u.role === 'beta' ? (u.is_expired ? '<span class="px-2 py-0.5 rounded text-[9px] font-bold bg-red-500/20 text-red-400 border border-red-500/40">BETA EXPIRADO</span>' : '<span class="px-2 py-0.5 rounded text-[9px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">BETA</span>') : '<span class="px-2 py-0.5 rounded text-[9px] font-medium bg-zinc-700/40 text-zinc-400">USUARIO</span>')}
                            </div>
                            <div class="text-zinc-500 text-xs flex items-center gap-2">
                                <span>${u.email}</span>
                                ${u.trial_expires_at && !u.is_superadmin ? `<span class="text-[10px] text-purple-300">${u.is_expired ? 'Caducó' : 'Expira'}: ${new Date(u.trial_expires_at * 1000).toLocaleDateString()}</span>` : ''}
                            </div>
                        </div>
                    </div>
                    ${!u.is_superadmin ? `
                        <div class="flex items-center gap-3">
                            <!-- Switch Modo Niños -->
                            <div class="flex items-center gap-2">
                                <span class="text-xs text-zinc-400">Niños</span>
                                <button onclick="adminToggleKidMode('${u.email}', ${u.is_kid_mode ? 'false' : 'true'})" 
                                    class="w-12 h-6 rounded-full transition-colors duration-200 ${u.is_kid_mode ? 'bg-emerald-500' : 'bg-zinc-600'}">
                                    <div class="w-4 h-4 bg-white rounded-full transition-transform duration-200 ${u.is_kid_mode ? 'translate-x-7' : 'translate-x-1'}"></div>
                                </button>
                            </div>
                            <div class="flex gap-2 ml-2">
                                <button onclick="adminOpenRoleModal('${u.email}', '${u.role || 'user'}', ${u.trial_expires_at || 'null'})" class="text-purple-400 hover:text-purple-300 text-sm" title="Gestionar rol / prueba beta">
                                    <i class="fa-solid fa-user-shield"></i>
                                </button>
                                <button onclick="adminOpenEditUserModal('${u.email}', '${encodeURIComponent(u.username || '')}', '${encodeURIComponent(u.avatar_url || '')}')" class="text-cyan-400 hover:text-cyan-300 text-sm" title="Editar usuario">
                                    <i class="fa-solid fa-user-pen"></i>
                                </button>
                                <button onclick="adminResetPassword('${u.email}')" class="text-zinc-400 hover:text-white text-sm">
                                    <i class="fa-solid fa-key"></i>
                                </button>
                                <button onclick="adminDeleteUser('${u.email}')" class="text-red-400 hover:text-red-300 text-sm">
                                    <i class="fa-solid fa-trash"></i>
                                </button>
                            </div>
                        </div>
                    ` : ''}
                </div>
            `).join('');
            } else {
                list.innerHTML = '<div class="text-center py-4 text-zinc-500">No hay usuarios</div>';
            }
        })
        .catch(e => {
            console.error('[ADMIN] Error loading users:', e);
            list.innerHTML = '<div class="text-center py-4 text-red-400">Error cargando usuarios</div>';
        });
}

/**
 * `adminCreateUser()`
 * Crea un nuevo usuario directamente desde el panel de administración.
 */
function adminCreateUser() {
    const name = document.getElementById('new-user-name').value.trim();
    const password = document.getElementById('new-user-password').value;

    if (!name || !password) {
        showToast('Completa todos los campos', 'error');
        return;
    }

    if (password.length < 8) {
        showToast('La contraseña debe tener al menos 8 caracteres', 'error');
        return;
    }

    fetch('/api/admin/users', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        },
        body: JSON.stringify({ username: name, password })
    })
        .then(r => r.json())
        .then(d => {
            if (d.ok) {
                showToast('Usuario creado', 'success');
                document.getElementById('new-user-name').value = '';
                document.getElementById('new-user-password').value = '';
                loadAdminUsers();
            } else {
                showToast(d.error, 'error');
            }
        });
}

/**
 * `adminDeleteUser(email)`
 * Elimina la cuenta de un usuario previa confirmación del administrador.
 */
function adminDeleteUser(email) {
    if (!confirm('¿Eliminar a ' + email + '?')) return;

    fetch('/api/admin/users/' + encodeURIComponent(email), {
        method: 'DELETE',
        headers: {
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        }
    })
        .then(r => r.json())
        .then(d => {
            if (d.ok) {
                showToast('Usuario eliminado', 'success');
                loadAdminUsers();
            } else {
                showToast(d.error, 'error');
            }
        });
}

/**
 * `adminToggleKidMode(email, enable)`
 * Activa o desactiva el filtro de Modo Niños para una cuenta de usuario.
 */
function adminToggleKidMode(email, enable) {
    const action = enable ? 'activar' : 'desactivar';
    if (!confirm(`¿${action.charAt(0).toUpperCase() + action.slice(1)} modo niños para ${email}?`)) return;

    fetch('/api/admin/users/' + encodeURIComponent(email) + '/kidmode', {
        method: 'PUT',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        },
        body: JSON.stringify({ is_kid_mode: enable })
    })
        .then(r => r.json())
        .then(d => {
            if (d.ok) {
                showToast(`Modo niños ${enable ? 'activado' : 'desactivado'}`, 'success');
                loadAdminUsers();
            } else {
                showToast(d.error || 'Error al cambiar modo niños', 'error');
            }
        })
        .catch(e => {
            console.error('Error:', e);
            showToast('Error de conexión', 'error');
        });
}

/**
 * `adminResetPassword(email)`
 * Restablece la contraseña de un usuario seleccionado en el panel de administración.
 */
function adminResetPassword(email) {
    const newPass = prompt('Nueva contraseña para ' + email + ':');
    if (!newPass || newPass.length < 4) {
        showToast('Contraseña mínimo 4 caracteres', 'error');
        return;
    }

    fetch('/api/admin/users/' + encodeURIComponent(email) + '/password', {
        method: 'PUT',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        },
        body: JSON.stringify({ password: newPass })
    })
        .then(r => r.json())
        .then(d => {
            if (d.ok) {
                showToast('Contraseña actualizada', 'success');
            } else {
                showToast(d.error, 'error');
            }
        });
}

/**
 * `adminOpenEditUserModal(email, encodedName, encodedAvatar)`
 * Abre el submodal para editar nombre, rol, avatar y modo niños de un usuario.
 */
async function adminOpenEditUserModal(email, encodedName, encodedAvatar) {
    if (document.getElementById('kraken-admin-edit-user-modal')) return;

    const currentName = decodeURIComponent(encodedName || '');
    const currentAvatar = decodeURIComponent(encodedAvatar || '');
    const safeName = String(currentName || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    const safeEmail = String(email || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    const encodedEmail = encodeURIComponent(email || '');

    let avatars = [];
    try {
        const res = await fetch('/api/avatars');
        const d = await res.json();
        avatars = d.avatars || [];
    } catch (_) { }

    const grid = avatars.map((url) => {
        const checked = currentAvatar && currentAvatar === url ? 'checked' : '';
        return `
            <label class="cursor-pointer">
                <input type="radio" name="admin_avatar_edit" value="${url}" class="peer hidden" ${checked}>
                <img src="${url}" class="w-14 h-14 rounded-full border-3 border-transparent peer-checked:border-emerald-500 peer-checked:scale-110 transition-transform bg-zinc-800 object-cover">
            </label>
        `;
    }).join('');

    const modal = document.createElement('div');
    modal.id = 'kraken-admin-edit-user-modal';
    modal.className = 'fixed inset-0 bg-black/80 backdrop-blur-sm z-[99999] flex items-center justify-center p-4';
    modal.innerHTML = `
        <div class="bg-[#121212] border border-white/10 rounded-2xl w-full max-w-md p-5 shadow-2xl">
            <div class="flex justify-between items-center mb-4">
                <h3 class="text-lg font-bold text-white">
                    <i class="fa-solid fa-user-gear text-emerald-500 mr-2"></i>Editar Usuario
                </h3>
                <button onclick="document.getElementById('kraken-admin-edit-user-modal').remove()" class="text-zinc-500 hover:text-white transition">
                    <i class="fa-solid fa-xmark text-lg"></i>
                </button>
            </div>
            <div class="text-xs text-zinc-400 mb-4 font-mono">${safeEmail}</div>
            <div class="mb-4">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Nombre</label>
                <input type="text" id="admin-edit-user-name" value="${safeName}" placeholder="Nombre del usuario"
                    class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
            </div>
            <div class="mb-4">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Nueva Contraseña (Opcional)</label>
                <input type="password" id="admin-edit-user-password" placeholder="Mínimo 8 caracteres"
                    class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
            </div>
            <div class="mb-5">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Avatar</label>
                <div class="grid grid-cols-5 gap-3 justify-items-center bg-black/30 p-4 rounded-xl border border-white/5 max-h-64 overflow-y-auto custom-scroll">
                    ${grid || '<div class="col-span-5 text-xs text-zinc-500 text-center py-4">Sin avatares disponibles</div>'}
                </div>
            </div>
            <button onclick="adminSaveUserEdit(decodeURIComponent('${encodedEmail}'))" class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-3 rounded-xl shadow-lg transition-all hover:scale-[1.02] flex items-center justify-center gap-2">
                <i class="fa-solid fa-check"></i> Guardar Cambios
            </button>
        </div>
    `;
    document.body.appendChild(modal);

    if (!currentAvatar && avatars.length > 0) {
        const first = document.querySelector('input[name="admin_avatar_edit"]');
        if (first) first.checked = true;
    }
}

/**
 * `adminSaveUserEdit(email)`
 * Envía al servidor los cambios de perfil y permisos de un usuario editado por el administrador.
 */
async function adminSaveUserEdit(email) {
    const nameInput = document.getElementById('admin-edit-user-name');
    const passInput = document.getElementById('admin-edit-user-password');
    const avatarInput = document.querySelector('input[name="admin_avatar_edit"]:checked');

    const username = (nameInput?.value || '').trim();
    const password = (passInput?.value || '').trim();
    const avatar = avatarInput ? avatarInput.value : '';

    if (!username) {
        showToast('El nombre no puede estar vacío', 'error');
        return;
    }
    if (password && password.length < 8) {
        showToast('Contraseña mínimo 8 caracteres', 'error');
        return;
    }

    try {
        const token = window.krakenAuth?.getToken() || '';
        const headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + token
        };

        const profileRes = await fetch('/api/admin/users/' + encodeURIComponent(email) + '/profile', {
            method: 'PUT',
            headers,
            body: JSON.stringify({
                username: username,
                avatar_url: avatar
            })
        });
        const profileData = await profileRes.json();
        if (!profileData.ok) {
            showToast(profileData.error || 'Error actualizando perfil', 'error');
            return;
        }

        if (password) {
            const passRes = await fetch('/api/admin/users/' + encodeURIComponent(email) + '/password', {
                method: 'PUT',
                headers,
                body: JSON.stringify({ password })
            });
            const passData = await passRes.json();
            if (!passData.ok) {
                showToast(passData.error || 'Perfil guardado, pero falló la contraseña', 'warning');
            }
        }

        const modal = document.getElementById('kraken-admin-edit-user-modal');
        if (modal) modal.remove();
        showToast('Usuario actualizado', 'success');
        loadAdminUsers();
    } catch (e) {
        console.error(e);
        showToast('Error de conexión', 'error');
    }
}

/**
 * `adminGenerateInvite()`
 * Genera un código de invitación temporal para registro de nuevos usuarios.
 */
window._selectedInviteType = 'standard';

function selectInviteType(type) {
    window._selectedInviteType = type;
    const btnStd = document.getElementById('btn-inv-type-std');
    const btnBeta = document.getElementById('btn-inv-type-beta');
    const betaBox = document.getElementById('beta-trial-config-box');

    if (type === 'beta') {
        btnBeta.className = 'p-3 rounded-xl border border-purple-500 bg-purple-500/20 text-white font-bold text-xs text-center transition';
        btnStd.className = 'p-3 rounded-xl border border-white/10 bg-white/5 text-zinc-400 font-bold text-xs text-center hover:border-emerald-500/50 transition';
        if (betaBox) betaBox.classList.remove('hidden');
    } else {
        btnStd.className = 'p-3 rounded-xl border border-emerald-500 bg-emerald-500/20 text-white font-bold text-xs text-center transition';
        btnBeta.className = 'p-3 rounded-xl border border-white/10 bg-white/5 text-zinc-400 font-bold text-xs text-center hover:border-purple-500/50 transition';
        if (betaBox) betaBox.classList.add('hidden');
    }
}

function adminGenerateInvite() {
    const duration = parseInt(document.getElementById('invite-duration')?.value || '1440');
    const isBeta = (window._selectedInviteType === 'beta');
    const trialHours = isBeta ? parseFloat(document.getElementById('beta-trial-hours')?.value || '72') : 0;

    fetch('/api/admin/invite', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        },
        body: JSON.stringify({
            duration_minutes: duration,
            is_beta: isBeta,
            trial_hours: trialHours
        })
    })
        .then(r => r.json())
        .then(d => {
            if (d.code) {
                const display = document.getElementById('invite-code-display');
                document.getElementById('invite-code-text').textContent = d.code;

                let expiryText = 'Código permanente';
                if (d.duration_text) {
                    expiryText = 'Código válido por: ' + d.duration_text;
                } else if (d.expires_at) {
                    const date = new Date(d.expires_at * 1000);
                    expiryText = 'Código expira: ' + date.toLocaleString();
                }
                document.getElementById('invite-code-expiry').textContent = expiryText;

                const betaInfo = document.getElementById('invite-code-beta-info');
                if (betaInfo) {
                    if (d.is_beta) {
                        betaInfo.textContent = `Cuenta Beta: ${d.trial_text || (d.trial_hours + 'h')} de acceso de prueba`;
                        betaInfo.classList.remove('hidden');
                    } else {
                        betaInfo.classList.add('hidden');
                    }
                }

                display.classList.remove('hidden');
            }
        });
}

function adminOpenRoleModal(email, currentRole, currentExpiry) {
    const oldModal = document.getElementById('admin-role-modal');
    if (oldModal) oldModal.remove();

    const isBeta = (currentRole === 'beta');
    const expiryText = currentExpiry ? new Date(currentExpiry * 1000).toLocaleString() : 'Sin expiración';

    const modalHtml = `
    <div id="admin-role-modal" class="fixed inset-0 z-[10060] bg-black/80 flex items-center justify-center p-4 backdrop-blur-sm">
        <div class="bg-zinc-900 border border-white/10 rounded-2xl w-full max-w-sm p-6 shadow-2xl relative">
            <h3 class="text-white font-bold text-lg mb-1 flex items-center gap-2">
                <i class="fa-solid fa-user-shield text-purple-400"></i> Membresía / Rol
            </h3>
            <p class="text-zinc-400 text-xs mb-4 truncate">${email}</p>

            <div class="space-y-4 mb-6">
                <div>
                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-1.5">Rol de usuario</label>
                    <select id="admin-role-select" onchange="toggleRoleExpirySection(this.value)" class="w-full bg-black/50 border border-white/10 rounded-xl px-3 py-2.5 text-white text-sm focus:outline-none focus:border-purple-500">
                        <option value="user" ${!isBeta ? 'selected' : ''}>Usuario Estándar (Permanente)</option>
                        <option value="beta" ${isBeta ? 'selected' : ''}>Usuario Beta (Temporal con Expiración)</option>
                    </select>
                </div>

                <div id="admin-role-beta-opts" class="${isBeta ? '' : 'hidden'} space-y-3 bg-purple-950/20 border border-purple-500/20 p-3 rounded-xl">
                    <div class="text-[11px] text-zinc-300">Expiración actual: <strong class="text-purple-300">${expiryText}</strong></div>
                    <div>
                        <label class="block text-[10px] font-bold text-purple-300 uppercase tracking-widest mb-1">Añadir / Establecer Tiempo</label>
                        <select id="admin-role-extend" class="w-full bg-black/60 border border-purple-500/30 rounded-xl px-3 py-2 text-white text-xs">
                            <option value="24">+24 horas (1 día)</option>
                            <option value="72" selected>+3 días (72h)</option>
                            <option value="168">+7 días (1 semana)</option>
                            <option value="720">+30 días (1 mes)</option>
                        </select>
                    </div>
                </div>
            </div>

            <div class="flex gap-2">
                <button onclick="document.getElementById('admin-role-modal').remove()" class="flex-1 bg-zinc-800 hover:bg-zinc-700 text-white font-bold py-2.5 rounded-xl text-xs transition">Cancelar</button>
                <button onclick="adminSaveUserRole('${email}')" class="flex-1 bg-purple-600 hover:bg-purple-500 text-white font-bold py-2.5 rounded-xl text-xs transition shadow-lg shadow-purple-950">Guardar</button>
            </div>
        </div>
    </div>`;

    document.body.insertAdjacentHTML('beforeend', modalHtml);
}

function toggleRoleExpirySection(role) {
    const opts = document.getElementById('admin-role-beta-opts');
    if (opts) {
        if (role === 'beta') opts.classList.remove('hidden');
        else opts.classList.add('hidden');
    }
}

async function adminSaveUserRole(email) {
    const role = document.getElementById('admin-role-select')?.value || 'user';
    const extendHours = parseFloat(document.getElementById('admin-role-extend')?.value || '72');

    try {
        const token = window.krakenAuth?.getToken() || '';
        const res = await fetch('/api/admin/users/' + encodeURIComponent(email) + '/role', {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + token
            },
            body: JSON.stringify({ role: role, trial_hours: extendHours })
        });
        const d = await res.json();
        if (d.ok) {
            document.getElementById('admin-role-modal')?.remove();
            if (typeof showToast === 'function') showToast('Rol actualizado correctamente', 'success');
            loadAdminUsers();
        } else {
            alert('Error: ' + (d.error || 'No se pudo actualizar'));
        }
    } catch (e) {
        console.error('Error saving user role:', e);
        alert('Error de red al actualizar rol');
    }
}

/**
 * `adminClearInvites()`
 * Revoca y limpia todos los códigos de invitación activos.
 */
function adminClearInvites() {
    fetch('/api/admin/invite', {
        method: 'DELETE',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + (window.krakenAuth?.getToken() || '')
        }
    })
        .then(r => r.json())
        .then(d => {
            document.getElementById('invite-code-display').classList.add('hidden');
            showToast('Códigos invalidados', 'success');
        });
}

/**
 * `getVideoPrefs()`
 * Lee desde `localStorage` las preferencias de subtítulos (tamaño, color, fondo) del reproductor.
 */
function getVideoPrefs() {
    try { return JSON.parse(localStorage.getItem(KRAKEN_VIDEO_PREFS_KEY) || '{}'); }
    catch (e) { return {}; }
}

/**
 * `setVideoPref(key, value)`
 * Actualiza una preferencia individual de subtítulos y refresca la vista previa.
 */
function setVideoPref(key, value) {
    try {
        const prefs = getVideoPrefs();
        prefs[key] = value;
        localStorage.setItem(KRAKEN_VIDEO_PREFS_KEY, JSON.stringify(prefs));
    } catch (e) { }
    // Aplicar en vivo si hay un video reproduciéndose
    try {
        if (String(key).indexOf('subtitle') === 0 && typeof buildSubtitleStyle === 'function') {
            const art = window.currentArtPlayer;
            const styles = buildSubtitleStyle();
            if (art && art.subtitle && typeof art.subtitle.style === 'function') art.subtitle.style(styles);
        }
    } catch (e) { }
}

/**
 * `loadVideoPrefs()`
 * Sincroniza los controles del formulario de subtítulos con las preferencias guardadas.
 */
function loadVideoPrefs() {
    const prefs = getVideoPrefs();
    const map = {
        'pref-subtitle-size': prefs.subtitleSize || 'medium',
        'pref-subtitle-style': prefs.subtitleStyle || 'outline',
        'pref-subtitle-color': prefs.subtitleColor || 'white',
        'pref-subtitle-font': prefs.subtitleFont || 'sans',
        'pref-subtitle-pos': prefs.subtitlePos || 'bottom',
        'pref-default-volume': String(prefs.defaultVolume != null ? prefs.defaultVolume : 1),
        'pref-default-rate': String(prefs.defaultRate != null ? prefs.defaultRate : 1),
    };
    Object.keys(map).forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = map[id];
    });
    const autoNextEl = document.getElementById('pref-autonext');
    if (autoNextEl) autoNextEl.checked = prefs.autonext !== false;
    const groupCollEl = document.getElementById('pref-group-collections');
    if (groupCollEl) groupCollEl.checked = window.netflixGroupCollections !== false;
    updateSettingsTitleLangButtons();
}

/**
 * `buildSubtitleStyle()`
 * Genera la cadena CSS inline correspondiente al estilo de subtítulos configurado.
 */
function buildSubtitleStyle() {
    const sizeMap = {
        small: 'clamp(18px, 2.4vw, 24px)',
        medium: 'clamp(22px, 3vw, 30px)',
        large: 'clamp(26px, 3.8vw, 38px)',
        xlarge: 'clamp(32px, 4.8vw, 48px)'
    };
    const colorMap = { white: '#ffffff', yellow: '#ffe14d', cyan: '#67e8f9', green: '#86efac' };
    const fontMap = {
        sans: 'system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif',
        serif: 'Georgia, "Times New Roman", serif',
        mono: 'ui-monospace, "SF Mono", Menlo, Consolas, monospace',
        rounded: '"Nunito", "Varela Round", "SF Pro Rounded", system-ui, sans-serif'
    };
    const prefs = getVideoPrefs();
    let style = prefs.subtitleStyle || 'outline';
    const out = {
        color: colorMap[prefs.subtitleColor] || '#ffffff',
        fontSize: sizeMap[prefs.subtitleSize] || sizeMap.medium,
        fontFamily: fontMap[prefs.subtitleFont] || fontMap.sans,
        lineHeight: '1.25',
        background: 'transparent',
        padding: '0',
        borderRadius: '0',
        fontWeight: '400',
        textShadow: 'none'
    };
    if (style === 'yellow') {
        out.color = '#ffe14d';
        style = 'outline';
    }
    if (style === 'outline' || style === 'both') {
        out.textShadow = '0px 1px 3px rgba(0,0,0,0.95), 0 0 2px rgba(0,0,0,0.95)';
    }
    if (style === 'shadow') {
        out.textShadow = '0 2px 6px rgba(0,0,0,0.9)';
    }
    if (style === 'netflix') {
        out.fontWeight = '600';
        out.textShadow = '0 0 4px #000, 0 0 4px #000, 0 2px 6px #000';
    }
    if (style === 'background' || style === 'both') {
        out.background = 'rgba(0,0,0,0.6)';
        out.padding = '2px 8px';
        out.borderRadius = '4px';
    }
    try { document.body.classList.toggle('krk-sub-raised', prefs.subtitlePos === 'raised'); } catch (e) { }
    return out;
}

/**
 * `saveSettings(currentPin)`
 * Guarda la ruta de medios, PIN Maestro y opciones del servidor en `/api/settings`.
 */
async function connectSpotifyOAuth() {
    const activePin = window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
    const cidVal = document.getElementById('settings-spotify-client-id')?.value.trim() || '';
    const csecVal = document.getElementById('settings-spotify-client-secret')?.value.trim() || '';
    const btn = document.getElementById('btn-spotify-oauth-connect');
    const linkBox = document.getElementById('spotify-oauth-link-box');

    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Preparando OAuth...</span>';
    }

    try {
        // Si el usuario acaba de pegar Client ID/Secret sin pulsar Guardar, guardarlos antes
        if (cidVal || csecVal) {
            const savePayload = { pin: activePin };
            if (cidVal) savePayload.spotify_client_id = cidVal;
            if (csecVal) savePayload.spotify_client_secret = csecVal;
            const saveRes = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(savePayload)
            });
            const saveData = await saveRes.json();
            if (!saveRes.ok || !saveData.ok) {
                showToast(saveData.error || 'No se pudieron guardar las credenciales de Spotify', 'error');
                return;
            }
        }

        const res = await fetch('/api/spotify/oauth/init', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Master-Pin': activePin },
            body: JSON.stringify({ pin: activePin })
        });
        const d = await res.json();
        if (!res.ok || !d.ok || !d.auth_url) {
            showToast(d.error || 'No se pudo iniciar autorización OAuth con Spotify', 'error');
            return;
        }

        window._lastSpotifyOAuthUrl = d.auth_url || '';
        if (linkBox) {
            linkBox.classList.remove('hidden');
            linkBox.innerHTML = `
                <div class="font-semibold text-emerald-300">Autoriza en la ventana que se abrió (o abre este enlace en tu navegador):</div>
                <div class="flex flex-wrap items-center gap-2 mt-1">
                    <a href="${escapeHtml(d.auth_url)}" target="_blank" rel="noopener"
                       class="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-bold transition">Abrir Spotify OAuth</a>
                    <button type="button" onclick="copyTextQuick(window._lastSpotifyOAuthUrl || '', 'Enlace OAuth')"
                       class="px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-zinc-200 font-semibold transition">Copiar enlace</button>
                </div>`;
        }

        try {
            window.open(d.auth_url, 'kraken_spotify_oauth', 'width=540,height=720');
        } catch (_) {}

        let finished = false;
        const onComplete = async () => {
            if (finished) return;
            finished = true;
            window.removeEventListener('message', onMsg);
            clearInterval(pollTimer);
            showToast('¡Cuenta de Spotify conectada con Kraken!', 'success');
            try {
                const stRes = await fetch('/api/setup/status', { cache: 'no-store' });
                const stData = await stRes.json();
                showUnifiedSettingsModal(stData, 'general', activePin);
            } catch (_) {}
        };
        const onMsg = (ev) => {
            if (ev && ev.data === 'kraken-spotify-oauth-ok') {
                onComplete();
            }
        };
        window.addEventListener('message', onMsg);

        let polls = 0;
        const pollTimer = setInterval(async () => {
            polls += 1;
            if (polls > 60 || !document.getElementById('kraken-settings-modal')) {
                clearInterval(pollTimer);
                window.removeEventListener('message', onMsg);
                return;
            }
            try {
                const stRes = await fetch('/api/setup/status', { cache: 'no-store' });
                const stData = await stRes.json();
                if (stData && stData.has_spotify_oauth) {
                    onComplete();
                }
            } catch (_) {}
        }, 1500);
    } catch (e) {
        showToast('Error iniciando conexión con Spotify', 'error');
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-brands fa-spotify"></i><span>Conectar Cuenta de Spotify</span>';
        }
    }
}

async function disconnectSpotifyOAuth() {
    const activePin = window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
    try {
        const res = await fetch('/api/spotify/oauth/disconnect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Master-Pin': activePin },
            body: JSON.stringify({ pin: activePin })
        });
        if (res.ok) {
            showToast('Spotify OAuth desconectado', 'info');
            const stRes = await fetch('/api/setup/status', { cache: 'no-store' });
            const stData = await stRes.json();
            showUnifiedSettingsModal(stData, 'general', activePin);
        }
    } catch (_) {
        showToast('Error desconectando Spotify OAuth', 'error');
    }
}

window.connectSpotifyOAuth = connectSpotifyOAuth;
window.disconnectSpotifyOAuth = disconnectSpotifyOAuth;

async function saveSettings(currentPin) {
    const activePin = currentPin || window._currentAdminModalPin || sessionStorage.getItem('kraken_master_pin') || '';
    const newPin = document.getElementById('settings-new-pin').value;
    const newMediaPath = document.getElementById('settings-media-path')?.value.trim();
    const subdlApiKey = document.getElementById('settings-subdl-api-key')?.value.trim();
    const spotifyClientId = document.getElementById('settings-spotify-client-id')?.value.trim();
    const spotifyClientSecret = document.getElementById('settings-spotify-client-secret')?.value.trim();
    const tmdbApiKey = document.getElementById('settings-tmdb-api-key')?.value.trim();
    const lastfmApiKey = document.getElementById('settings-lastfm-api-key')?.value.trim();
    const publicUrlInput = document.getElementById('settings-public-url');
    const publicUrlVal = publicUrlInput ? publicUrlInput.value.trim() : null;
    const keepDiskInput = document.getElementById('settings-keep-disk-awake');
    const hasKeepDiskToggle = Boolean(keepDiskInput);
    const keepDiskVal = keepDiskInput ? Boolean(keepDiskInput.checked) : false;
    const btn = document.getElementById('settings-save-btn');

    if (newPin && newPin.length < 4) {
        showToast('PIN debe tener al menos 4 digitos', 'error');
        return;
    }
    if (!newPin && !newMediaPath && !subdlApiKey && !spotifyClientId && !spotifyClientSecret && !tmdbApiKey && !lastfmApiKey && publicUrlVal === null && !hasKeepDiskToggle) {
        showToast('No hay cambios para guardar', 'error');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Guardando...';

    try {
        const payload = { pin: activePin };
        if (newPin) payload.new_pin = newPin;
        if (newMediaPath) payload.media_path = newMediaPath;
        if (subdlApiKey) payload.subdl_api_key = subdlApiKey;
        if (spotifyClientId) payload.spotify_client_id = spotifyClientId;
        if (spotifyClientSecret) payload.spotify_client_secret = spotifyClientSecret;
        if (tmdbApiKey) payload.tmdb_api_key = tmdbApiKey;
        if (lastfmApiKey) payload.lastfm_api_key = lastfmApiKey;
        if (publicUrlVal !== null) payload.public_url = publicUrlVal;
        if (hasKeepDiskToggle) payload.keep_disk_awake = keepDiskVal;

        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const d = await res.json();

        if (d.ok) {
            if (newPin) {
                window._currentAdminModalPin = newPin;
                window._adminPinVerified = newPin;
                try { sessionStorage.setItem('kraken_master_pin', newPin); } catch (_) {}
            }
            document.getElementById('kraken-settings-modal').remove();
            showToast('Configuración actualizada', 'success');
            if (newMediaPath && typeof window.ensureRescanPolling === 'function') {
                setTimeout(() => window.ensureRescanPolling({ expectStart: true }), 400);
            }
        } else {
            showToast(d.error || 'Error al guardar', 'error');
            clearPinIfInvalid(d.error);
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-save"></i> Guardar Cambios';
        }
    } catch (e) {
        showToast('Error de conexión', 'error');
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-save"></i> Guardar Cambios';
    }
}

// ========================================
// ANALIZADOR DE AUDIO (LIBROSA)
// ========================================
/**
 * `startLibrosaScan()`
 * Inicia el análisis profundo de audio en segundo plano (BPM y energía musical con Librosa).
 */
async function startLibrosaScan() {
    const btn = document.getElementById('btn-librosa-scan');
    const pin = getMasterPin('PIN para iniciar el escaneo Profundo (Librosa) de Energía/BPM:');
    if (!pin) return;

    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Arrancando motor AI...';
    }

    try {
        const res = await fetch('/api/analyze/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pin })
        });
        const d = await res.json();
        if (d.ok && d.started) {
            showToast('Análisis Librosa Iniciado en Segundo Plano', 'success');
            pollLibrosaStatus();
        } else {
            showToast(d.error || 'Ya hay un escaneo corriendo', 'warning');
            pollLibrosaStatus();
        }
    } catch (e) {
        showToast('Error de conexión', 'error');
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-bolt"></i> Escanear Energía y BPM';
        }
    }
}
/**
 * `pollLibrosaStatus()`
 * Monitorea periódicamente el progreso del análisis de Librosa y actualiza la barra de estado.
 */
function pollLibrosaStatus() {
    const loop = setInterval(async () => {
        try {
            const res = await fetch('/api/analyze/status');
            const status = await res.json();

            const btn = document.getElementById('btn-librosa-scan');
            if (!status.active) {
                clearInterval(loop);
                if (btn) {
                    btn.disabled = false;
                    btn.innerHTML = '<i class="fa-solid fa-bolt text-yellow-400"></i> Escanear Energía y BPM';
                }
                showToast('¡Análisis de Biblioteca Terminado!', 'success');
                return;
            }

            if (btn) {
                btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${status.percent}% - ${status.current_file}`;
            }
        } catch (e) {
            clearInterval(loop);
        }
    }, 2000);
}

// --- REGISTRO DE PERFIL (CLOUDFLARE) ---
/**
 * `showRegistrationModal(email)`
 * Muestra el modal de registro de perfil para usuarios autenticados vía Cloudflare Access.
 */
async function showRegistrationModal(email) {
    if (document.getElementById('kraken-register-modal')) return;

    const defaultAvatars = [];

    // Cargar avatares del servidor
    let avatars = [];
    try {
        const res = await fetch('/api/avatars');
        const d = await res.json();
        avatars = d.avatars || [];
    } catch (_) { }

    const avatarsHtml = avatars.map((url, i) => `
        <label class="cursor-pointer relative">
            <input type="radio" name="avatar_select" value="${url}" class="peer hidden" ${i === 0 ? 'checked' : ''}>
            <img src="${url}" class="w-14 h-14 rounded-full border-3 border-transparent peer-checked:border-emerald-500 peer-checked:scale-110 transition-transform bg-zinc-800 object-cover">
        </label>
    `).join('');

    const html = `
    <div id="kraken-register-modal" class="fixed inset-0 bg-black/90 backdrop-blur-md z-[9999] flex items-center justify-center p-4">
        <div class="bg-[#121212] border border-white/10 rounded-2xl w-full max-w-md p-6 shadow-2xl relative overflow-hidden">
            
            <!-- Header -->
            <div class="text-center mb-6 relative z-10">
                <i class="fa-solid fa-user-astronaut text-4xl text-emerald-500 mb-3 drop-shadow-[0_0_15px_rgba(16,185,129,0.5)]"></i>
                <h2 class="text-2xl font-black text-white">¡Bienvenido a Kraken!</h2>
                <p class="text-xs text-zinc-400 mt-2 bg-black/40 inline-block px-3 py-1 rounded-full border border-white/5">
                    Identidad verificada: <span class="text-cyan-400 font-mono">${email}</span>
                </p>
            </div>
            
            <!-- Form -->
            <div class="space-y-6 relative z-10">
                <div>
                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Crea tu Apodo</label>
                    <input type="text" id="reg-username" placeholder="Ej: Pirata Cósmico" 
                           class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
                </div>
                
                <div>
                    <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-3 ml-1">Elige tu Avatar</label>
                    <div class="grid grid-cols-5 gap-3 justify-items-center bg-black/30 p-4 rounded-xl border border-white/5 max-h-64 overflow-y-auto custom-scroll">
                        ${avatarsHtml || '<div class="col-span-5 text-xs text-zinc-500 text-center py-4">Sin avatares disponibles</div>'}
                    </div>
                </div>
                
                <button onclick="submitProfileRegistration('${email}')" 
                        class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-4 rounded-xl shadow-lg shadow-emerald-900/50 hover:shadow-emerald-900/80 transition-all hover:scale-[1.02] flex items-center justify-center gap-2">
                    <i class="fa-solid fa-ship"></i> Entrar al Servidor
                </button>
            </div>
        </div>
    </div>`;
    document.body.insertAdjacentHTML('beforeend', html);
}

/**
 * `submitProfileRegistration(email)`
 * Guarda el perfil inicial del usuario (nombre y avatar) en el servidor.
 */
async function submitProfileRegistration(email) {
    const username = document.getElementById('reg-username').value.trim();
    const avatar = document.querySelector('input[name="avatar_select"]:checked').value;

    if (!username || username.length < 3) {
        alert("Por favor, escribe un apodo de al menos 3 letras.");
        return;
    }

    try {
        const res = await fetch('/api/user/profile', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email: email, username: username, avatar_url: avatar })
        });
        const d = await res.json();

        if (d.ok) {
            location.reload();
        } else {
            alert("Error registrando perfil: " + d.error);
        }
    } catch (e) {
        alert("Error de conexión: " + e);
    }
}

/**
 * `showEditProfileModal()`
 * Abre el modal para que el usuario actual edite su nombre visible, contraseña o avatar.
 */
async function showEditProfileModal() {
    if (document.getElementById('kraken-edit-profile-modal')) return;

    // Cargar avatares del servidor
    let avatars = [];
    try {
        const res = await fetch('/api/avatars');
        const d = await res.json();
        avatars = d.avatars || [];
    } catch (_) { }

    const grid = avatars.map((url, i) => `
        <label class="cursor-pointer">
            <input type="radio" name="avatar_edit" value="${url}" class="peer hidden" ${i === 0 ? 'checked' : ''}>
            <img src="${url}" class="w-14 h-14 rounded-full border-3 border-transparent peer-checked:border-emerald-500 peer-checked:scale-110 transition-transform bg-zinc-800 object-cover">
        </label>`).join('');

    const modal = document.createElement('div');
    modal.id = 'kraken-edit-profile-modal';
    modal.className = 'fixed inset-0 bg-black/80 backdrop-blur-sm z-[9999] flex items-center justify-center p-4';
    modal.innerHTML = `
        <div class="bg-[#121212] border border-white/10 rounded-2xl w-full max-w-sm p-5 shadow-2xl">
            <div class="flex justify-between items-center mb-4">
                <h3 class="text-lg font-bold text-white"><i class="fa-solid fa-user-pen text-emerald-500 mr-2"></i>Editar Perfil</h3>
                <button onclick="document.getElementById('kraken-edit-profile-modal').remove()" class="text-zinc-500 hover:text-white transition"><i class="fa-solid fa-xmark text-lg"></i></button>
            </div>
            <div class="mb-4">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Nombre</label>
                <input type="text" id="edit-profile-name" value="${MY_NAME || ''}" placeholder="Tu apodo" 
                       class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
            </div>
            <div class="mb-4">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Nueva Contraseña</label>
                <input type="password" id="edit-profile-password" placeholder="Mínimo 4 caracteres" maxlength="30" 
                       class="w-full bg-black/50 border border-white/10 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 transition">
            </div>
            <div class="mb-4">
                <label class="block text-xs font-bold text-zinc-400 uppercase tracking-widest mb-2 ml-1">Avatar</label>
                <div class="grid grid-cols-5 gap-3 justify-items-center bg-black/30 p-4 rounded-xl border border-white/5 max-h-64 overflow-y-auto custom-scroll">
                    ${grid || '<div class="col-span-5 text-xs text-zinc-500 text-center py-4">Agrega imágenes a assets/avatars/</div>'}
                </div>
            </div>
            <button onclick="saveProfileEdit()" class="w-full bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-bold py-3 rounded-xl shadow-lg transition-all hover:scale-[1.02] flex items-center justify-center gap-2 mb-3">
                <i class="fa-solid fa-check"></i> Guardar Cambios
            </button>
            <button onclick="window.krakenAuth.logout()" class="w-full bg-red-600/20 hover:bg-red-600/40 text-red-400 border border-red-500/30 font-bold py-2 rounded-xl transition flex items-center justify-center gap-2">
                <i class="fa-solid fa-right-from-bracket"></i> Cerrar Sesión
            </button>
        </div>
    `;
    document.body.appendChild(modal);
}

/**
 * `saveProfileEdit()`
 * Envía al backend los cambios del perfil personal del usuario.
 */
async function saveProfileEdit() {
    const nameInput = document.getElementById('edit-profile-name');
    const avatar = document.querySelector('input[name="avatar_edit"]:checked');
    const passwordInput = document.getElementById('edit-profile-password');
    if (!window.MY_EMAIL) return;

    const newName = nameInput ? nameInput.value.trim() : '';
    const newPassword = passwordInput ? passwordInput.value.trim() : '';
    const payload = { email: window.MY_EMAIL };

    if (newName && newName.length >= 2) {
        payload.username = newName;
        MY_NAME = newName;
        window.MY_NAME = newName;
        try {
            const rawUser = localStorage.getItem('kraken_user');
            const parsedUser = rawUser ? JSON.parse(rawUser) : {};
            if (parsedUser && typeof parsedUser === 'object') {
                parsedUser.username = newName;
                if (avatar) parsedUser.avatar_url = avatar.value;
                localStorage.setItem('kraken_user', JSON.stringify(parsedUser));
            }
        } catch (err) {
            localStorage.setItem('kraken_user', JSON.stringify({ email: window.MY_EMAIL, username: newName }));
        }
    }
    if (avatar) payload.avatar_url = avatar.value;

    if (newPassword && newPassword.length < 8) {
        showToast('La contraseña debe tener al menos 8 caracteres', 'error');
        return;
    }

    if (!payload.username && !payload.avatar_url && !newPassword) {
        showToast('No hay cambios que guardar', 'warning');
        return;
    }

    try {
        if (payload.username || payload.avatar_url) {
            const res = await fetch('/api/user/profile', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const d = await res.json();
            if (!d.ok) {
                showToast('Error actualizando perfil', 'error');
                return;
            }
        }

        if (newPassword && newPassword.length >= 8) {
            const passRes = await fetch('/api/auth/set_password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ password: newPassword })
            });
            const passData = await passRes.json();
            if (passData.ok) {
                showToast('Contraseña actualizada', 'success');
            } else {
                showToast(passData.error || 'No se pudo actualizar la contraseña', 'error');
                return;
            }
        }

        document.getElementById('kraken-edit-profile-modal').remove();
        if (typeof window.syncRoleBasedUI === 'function') window.syncRoleBasedUI();
        showToast('Perfil actualizado', 'success');
        lastRadarJson = '';
    } catch (e) {
        showToast('Error de conexión', 'error');
    }
}
