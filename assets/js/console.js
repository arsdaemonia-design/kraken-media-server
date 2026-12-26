/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — console.js
 * Consola de diagnóstico en vivo integrada al Dashboard de Administración (`/api/logs`).
 * ============================================================================
 */

let consoleInterval = null;
let consolePaused = false;
let consoleMode = 'live'; // 'live' | 'errors'

function _getConsoleHeaders() {
    const headers = (window.krakenAuth && typeof window.krakenAuth.headers === 'function')
        ? { ...window.krakenAuth.headers() }
        : {};
    const pin = (typeof sessionStorage !== 'undefined' && sessionStorage.getItem('kraken_master_pin'))
        || window._currentAdminModalPin
        || window._adminPinVerified
        || '';
    if (pin && !headers['X-Master-Pin']) {
        headers['X-Master-Pin'] = String(pin);
    }
    return headers;
}

function _escapeConsoleHtml(str) {
    return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
}

function _syncConsolePauseBtn() {
    const btn = document.getElementById('btn-console-pause');
    if (!btn) return;
    if (consolePaused) {
        btn.innerHTML = '<i class="fa-solid fa-play mr-1"></i>Reanudar';
        btn.className = 'px-2.5 py-1 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 text-[11px] font-bold transition';
    } else {
        btn.innerHTML = '<i class="fa-solid fa-pause mr-1"></i>Pausar';
        btn.className = 'px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-300 text-[11px] font-bold transition';
    }
}

function _syncConsoleModeButtons() {
    const liveBtn = document.getElementById('btn-console-mode-live');
    const errBtn = document.getElementById('btn-console-mode-errors');
    if (liveBtn) {
        liveBtn.className = consoleMode === 'live'
            ? 'px-2.5 py-1 rounded-lg bg-emerald-500/25 border border-emerald-500/50 text-emerald-300 text-[11px] font-bold transition'
            : 'px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-400 text-[11px] font-bold transition';
    }
    if (errBtn) {
        errBtn.className = consoleMode === 'errors'
            ? 'px-2.5 py-1 rounded-lg bg-amber-500/25 border border-amber-500/50 text-amber-300 text-[11px] font-bold transition'
            : 'px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-400 text-[11px] font-bold transition';
    }
}

function setConsoleMode(mode) {
    consoleMode = (mode === 'errors') ? 'errors' : 'live';
    _syncConsoleModeButtons();
    fetchConsoleLogs({ force: true });
}

/**
 * `startDashboardConsole()`
 * Inicia el refresco periódico de logs del servidor dentro `#console-content` del Dashboard.
 */
function startDashboardConsole() {
    stopDashboardConsole();
    _syncConsolePauseBtn();
    _syncConsoleModeButtons();
    fetchConsoleLogs({ force: true });
    consoleInterval = setInterval(() => {
        const el = document.getElementById('console-content');
        if (!el || !document.body.contains(el)) {
            stopDashboardConsole();
            return;
        }
        const dashTab = document.getElementById('content-dashboard');
        if (dashTab && dashTab.classList.contains('hidden')) {
            return;
        }
        if (!consolePaused) {
            fetchConsoleLogs();
        }
    }, 2000);
}

/**
 * `stopDashboardConsole()`
 * Detiene el polling de consola al salir del Dashboard o cerrar el modal.
 */
function stopDashboardConsole() {
    if (consoleInterval) {
        clearInterval(consoleInterval);
        consoleInterval = null;
    }
}

function toggleConsolePause() {
    consolePaused = !consolePaused;
    _syncConsolePauseBtn();
    if (!consolePaused) {
        fetchConsoleLogs({ force: true });
    }
}

/**
 * `toggleConsole()`
 * Compatibilidad heredada: abre el Dashboard (Superadmin) donde vive la consola en vivo.
 */
function toggleConsole() {
    if (typeof showUnifiedSettingsModal === 'function' && typeof isCurrentUserSuperAdmin === 'function' && isCurrentUserSuperAdmin()) {
        fetch('/api/setup/status')
            .then(r => r.json())
            .then(d => showUnifiedSettingsModal(d, 'dashboard'))
            .catch(() => {});
    }
}

/**
 * `fetchConsoleLogs()`
 * Obtiene periódicamente los registros del servidor desde `/api/logs` o `/api/logs/errors`.
 */
async function fetchConsoleLogs(opts = {}) {
    if (consolePaused && !opts.force) return;
    const content = document.getElementById('console-content');
    if (!content) return;
    const endpoint = consoleMode === 'errors' ? '/api/logs/errors' : '/api/logs';
    const localErrors = typeof window.getKrakenLocalErrorLogsText === 'function'
        ? window.getKrakenLocalErrorLogsText()
        : '';

    try {
        const res = await fetch(endpoint, { headers: _getConsoleHeaders(), cache: 'no-store' });
        if (!res.ok) {
            const fallbackHtml = [
                `<span class="text-amber-400">[Estado] No se pudo consultar ${endpoint} (HTTP ${res.status})</span>`
            ];
            if (localErrors) {
                fallbackHtml.push('<span class="text-zinc-400">--- Errores locales del dispositivo ---</span>');
                fallbackHtml.push(_escapeConsoleHtml(localErrors).replace(/\n/g, '<br>'));
            }
            content.innerHTML = fallbackHtml.join('<br>');
            return;
        }
        const data = await res.json();
        const logs = Array.isArray(data.logs) ? data.logs : [];
        const nearBottom = (content.scrollHeight - content.scrollTop - content.clientHeight) < 36;
        if (logs.length === 0) {
            content.innerHTML = consoleMode === 'errors'
                ? '<span class="text-zinc-500">Sin errores persistentes en kraken_errors.log...</span>'
                : '<span class="text-zinc-500">Sin registros recientes en consola...</span>';
            return;
        }
        const safeLogs = logs.map(log => {
            const escaped = _escapeConsoleHtml(log);
            const low = String(log).toLowerCase();
            if (low.includes('[client-err]') || low.includes('[error]') || low.includes('❌') || low.includes('traceback')) {
                return `<span class="text-amber-300">${escaped}</span>`;
            }
            return escaped;
        });
        content.innerHTML = safeLogs.join('<br>');
        if (nearBottom || opts.force) {
            content.scrollTop = content.scrollHeight;
        }
    } catch (e) {
        const fallbackHtml = [
            `<span class="text-amber-400">[Estado] Servidor inaccesible / Offline (${_escapeConsoleHtml(e && e.message ? e.message : 'red')})</span>`
        ];
        if (localErrors) {
            fallbackHtml.push('<span class="text-zinc-400">--- Errores locales del dispositivo ---</span>');
            fallbackHtml.push(_escapeConsoleHtml(localErrors).replace(/\n/g, '<br>'));
        }
        content.innerHTML = fallbackHtml.join('<br>');
    }
}

/**
 * `copyConsoleLogs()`
 * Copia al portapapeles los registros visibles de la consola.
 */
async function copyConsoleLogs() {
    const content = document.getElementById('console-content');
    const text = content ? (content.innerText || '') : '';
    if (!text.trim()) {
        if (typeof showToast === 'function') showToast('No hay logs para copiar', 'info');
        return;
    }
    try {
        await navigator.clipboard.writeText(text);
        if (typeof showToast === 'function') showToast('Consola copiada al portapapeles', 'success');
    } catch (_) {
        if (typeof showToast === 'function') showToast('No se pudo copiar automáticamente', 'warning');
    }
}

/**
 * `clearConsoleLogs()`
 * Limpia los registros del servidor en la vista activa (`/api/logs/clear` o `/api/logs/errors/clear`).
 */
async function clearConsoleLogs() {
    const endpoint = consoleMode === 'errors' ? '/api/logs/errors/clear' : '/api/logs/clear';
    try {
        await fetch(endpoint, { method: 'POST', headers: _getConsoleHeaders() });
        const content = document.getElementById('console-content');
        if (content) {
            content.innerHTML = consoleMode === 'errors'
                ? '<span class="text-zinc-500">Log de errores limpiado.</span>'
                : '<span class="text-zinc-500">Consola limpiada.</span>';
        }
    } catch (_) {}
}

window.setConsoleMode = setConsoleMode;
window.startDashboardConsole = startDashboardConsole;
window.stopDashboardConsole = stopDashboardConsole;
window.toggleConsolePause = toggleConsolePause;
window.toggleConsole = toggleConsole;
window.fetchConsoleLogs = fetchConsoleLogs;
window.copyConsoleLogs = copyConsoleLogs;
window.clearConsoleLogs = clearConsoleLogs;
