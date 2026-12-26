/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — account-security.js
 * Código en dos pasos (Mi Cuenta), registro de accesos (Usuarios) y diálogos de texto compartidos.
 * ============================================================================
 */
(function () {
    'use strict';

    const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const toast = (m, t) => { if (typeof window.showToast === 'function') window.showToast(m, t); };
    const FIELD = 'w-full bg-black/50 border border-white/15 rounded-xl px-4 py-3 text-white placeholder-zinc-500 focus:outline-none focus:border-emerald-500 transition';
    const PRIMARY = 'px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-bold transition';
    const QUIET = 'px-4 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-zinc-200 text-sm font-bold transition';

    async function api(url, body, method) {
        const res = await fetch(url, body === undefined && !method ? { cache: 'no-store' } : {
            method: method || 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {})
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || 'No se pudo completar');
        return data;
    }

    /** Ventana sencilla con el estilo de Kraken. Devuelve { box, close }. Escape y clic fuera la cierran. */
    function dialog(id, html, onClose) {
        document.getElementById(id)?.remove();
        const overlay = document.createElement('div');
        overlay.id = id;
        overlay.className = 'fixed inset-0 z-[10060] bg-black/80 backdrop-blur-sm flex items-center justify-center p-4';
        const auth = document.getElementById('kraken-auth-screen');
        if (auth && getComputedStyle(auth).display !== 'none') overlay.style.zIndex = String((parseInt(getComputedStyle(auth).zIndex, 10) || 99999) + 1);
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.innerHTML = `<div class="w-full max-w-md max-h-[90vh] overflow-y-auto custom-scroll bg-[#0c0e13] border border-white/10 rounded-2xl p-5 shadow-2xl">${html}</div>`;
        const onKey = e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
        const close = () => { document.removeEventListener('keydown', onKey, true); overlay.remove(); if (onClose) onClose(); };
        overlay.addEventListener('mousedown', e => { if (e.target === overlay) close(); });
        document.addEventListener('keydown', onKey, true);
        document.body.appendChild(overlay);
        overlay.querySelectorAll('[data-close]').forEach(b => b.addEventListener('click', close));
        return { box: overlay.firstElementChild, close };
    }
    window.krkDialog = dialog;

    // ── Mi Cuenta: código en dos pasos ──
    window.loadTwoFactorCard = async function () {
        const card = document.getElementById('two-factor-card');
        if (!card) return;
        let st;
        try { st = await api('/api/auth/2fa'); } catch (_) { card.classList.add('hidden'); return; }
        card.classList.remove('hidden');
        card.innerHTML = `
            <div class="flex items-start gap-3">
                <i class="fa-solid fa-shield-halved text-lg mt-0.5 ${st.enabled ? 'text-emerald-400' : 'text-zinc-500'}"></i>
                <div class="min-w-0 flex-1">
                    <div class="text-sm font-bold text-white">Código en dos pasos <span class="ml-1 text-xs font-semibold ${st.enabled ? 'text-emerald-400' : 'text-zinc-500'}">${st.enabled ? 'Activo' : 'Apagado'}</span></div>
                    <p class="text-xs text-zinc-400 mt-1 leading-relaxed">${st.enabled
                        ? `Al entrar pide un código de tu teléfono. Te quedan ${st.recovery_left} códigos de recuperación.`
                        : 'Aunque alguien sepa tu contraseña, no podrá entrar sin el código de tu teléfono. Funciona con Google Authenticator, Microsoft Authenticator o Contraseñas de Apple.'}</p>
                    <button type="button" data-act class="mt-3 ${st.enabled ? QUIET : PRIMARY}">${st.enabled ? 'Desactivar' : 'Activar'}</button>
                </div>
            </div>`;
        card.querySelector('[data-act]').addEventListener('click', st.enabled ? turnOff : askPassword);
    };

    function formDialog(title, text, field, label, onSubmit) {
        const d = dialog('two-factor-dialog', `
            <form>
                <h3 class="text-lg font-bold text-white mb-1">${title}</h3>
                <p class="text-sm text-zinc-400 mb-4 leading-relaxed">${text}</p>
                ${field}
                <p data-error role="alert" class="hidden text-sm text-red-400 mt-3"></p>
                <div class="flex justify-end gap-2 mt-5">
                    <button type="button" data-close class="${QUIET}">Cancelar</button>
                    <button type="submit" class="${PRIMARY}">${label}</button>
                </div>
            </form>`);
        const form = d.box.querySelector('form'), err = d.box.querySelector('[data-error]'), btn = form.querySelector('[type=submit]');
        form.addEventListener('submit', async e => {
            e.preventDefault();
            btn.disabled = true;
            err.classList.add('hidden');
            try { await onSubmit(form.querySelector('input').value.trim(), d); } catch (ex) {
                err.textContent = ex.message;
                err.classList.remove('hidden');
                btn.disabled = false;
                form.querySelector('input').select();
            }
        });
        form.querySelector('input').focus();
        return d;
    }
    const codeField = `<input inputmode="numeric" autocomplete="one-time-code" maxlength="12" aria-label="Código" placeholder="000 000" class="${FIELD} text-center text-2xl tracking-[0.3em] font-mono">`;

    function askPassword() {
        formDialog('Activar código en dos pasos', 'Primero confirma que eres tú.',
            `<input type="password" autocomplete="current-password" aria-label="Contraseña actual" placeholder="Tu contraseña actual" class="${FIELD}">`, 'Continuar',
            async password => showQr(await api('/api/auth/2fa/setup', { password })));
    }

    function showQr(setup) {
        const d = formDialog('Escanea con tu app', 'Abre tu app de códigos, añade una cuenta y escanea esto. Después escribe el código de 6 números que te muestre.', `
            <div data-qr class="mx-auto mb-3 w-[196px] h-[196px] p-2 bg-white rounded-xl flex items-center justify-center"></div>
            <div class="text-center mb-4">
                <a href="${esc(setup.uri)}" class="text-sm text-emerald-400 hover:text-emerald-300 font-semibold">Estoy en el teléfono: abrir mi app</a>
                <div class="text-xs text-zinc-500 mt-2">O escribe esta clave a mano:</div>
                <code class="block text-xs text-zinc-300 mt-1 break-all select-all">${esc(setup.secret.match(/.{1,4}/g).join(' '))}</code>
            </div>${codeField}`, 'Activar',
            async code => showRecovery((await api('/api/auth/2fa/confirm', { code })).recovery_codes));
        const slot = d.box.querySelector('[data-qr]');
        if (typeof QRCode !== 'undefined') new QRCode(slot, { text: setup.uri, width: 180, height: 180, colorDark: '#000000', colorLight: '#ffffff' });
        else slot.innerHTML = '<span class="text-xs text-zinc-600 text-center">Usa la clave de abajo</span>';
    }

    function showRecovery(codes) {
        const text = `Códigos de recuperación de Kraken\nCada uno sirve una sola vez.\n\n${codes.join('\n')}\n`;
        const d = dialog('two-factor-dialog', `
            <h3 class="text-lg font-bold text-white mb-1"><i class="fa-solid fa-circle-check text-emerald-400 mr-2"></i>Ya está activo</h3>
            <p class="text-sm text-zinc-400 mb-4 leading-relaxed">Guarda estos códigos fuera del teléfono. Si lo pierdes, cada uno te deja entrar una vez. <strong class="text-zinc-200">No los volverás a ver.</strong></p>
            <div class="grid grid-cols-2 gap-2 mb-4 font-mono text-base text-zinc-100 text-center select-all">${codes.map(c => `<span class="py-2 rounded-lg bg-white/5">${esc(c)}</span>`).join('')}</div>
            <p class="text-xs text-zinc-500 mb-5 leading-relaxed">Las TVs y los equipos donde ya entraste siguen conectados. Para conectar una TV nueva, usa el QR.</p>
            <div class="flex justify-end gap-2">
                <button type="button" data-copy class="${QUIET}">Copiar</button>
                <button type="button" data-close class="${PRIMARY}">Ya los guardé</button>
            </div>`, () => window.loadTwoFactorCard());
        d.box.querySelector('[data-copy]').addEventListener('click', () => {
            if (typeof copyTextQuick === 'function') copyTextQuick(text, 'Códigos');
        });
    }

    function turnOff() {
        formDialog('Desactivar código en dos pasos', 'Escribe un código de tu app, o uno de recuperación.', codeField, 'Desactivar', async (code, d) => {
            await api('/api/auth/2fa/disable', { code });
            d.close();
            toast('Código en dos pasos desactivado', 'info');
            window.loadTwoFactorCard();
        });
    }

    window.adminRemoveTwoFactor = async function (email) {
        if (!confirm(`¿Quitar el código en dos pasos de ${email}? Podrá entrar solo con su contraseña.`)) return;
        try {
            await api(`/api/admin/users/${encodeURIComponent(email)}/2fa`, {}, 'DELETE');
            toast('Listo. Ya puede entrar solo con su contraseña', 'success');
            if (typeof loadAdminUsers === 'function') loadAdminUsers();
        } catch (e) { toast(e.message, 'error'); }
    };

    /** Teléfono perdido: solo funciona en el propio equipo del servidor y con el PIN. */
    window.recoverTwoFactor = function () {
        formDialog('¿No tienes tu teléfono?', 'Usa uno de tus códigos de recuperación en lugar del código. Si tampoco los tienes, abre Kraken en la computadora donde está instalado y escribe aquí el PIN del servidor.',
            `<input type="password" inputmode="numeric" autocomplete="off" aria-label="PIN del servidor" placeholder="PIN del servidor" class="${FIELD}">`, 'Quitar el código',
            async (pin, d) => {
                const res = await fetch(`/api/admin/users/${encodeURIComponent(window._selectedUserEmail || '')}/2fa`, {
                    method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pin })
                });
                if (!res.ok) throw new Error('No se pudo. Comprueba el PIN y que estés en la computadora del servidor.');
                d.close();
                document.getElementById('auth-code-box').style.display = 'none';
                submitPassword();
            });
    };

    // ── Usuarios: accesos recientes ──
    const RESULTS = {
        ok: ['Entró', 'text-emerald-400', 'fa-check'],
        password: ['Contraseña incorrecta', 'text-amber-300', 'fa-xmark'],
        code: ['Código incorrecto', 'text-amber-300', 'fa-xmark'],
        locked: ['Bloqueado 5 minutos', 'text-red-400', 'fa-lock'],
        expired: ['Prueba vencida', 'text-zinc-400', 'fa-hourglass-end']
    };
    window.loadLoginEvents = async function () {
        const list = document.getElementById('login-events');
        if (!list) return;
        try {
            const d = await api('/api/admin/login-events');
            const head = document.getElementById('login-events-summary');
            if (head) {
                head.textContent = d.failed_today ? `${d.failed_today} ${d.failed_today === 1 ? 'intento fallido' : 'intentos fallidos'} en las últimas 24 horas` : 'Sin intentos fallidos en las últimas 24 horas';
                head.className = `text-xs mb-3 ${d.failed_today ? 'text-amber-300' : 'text-zinc-500'}`;
            }
            list.innerHTML = d.events.map(e => {
                const [label, color, icon] = RESULTS[e.result] || [e.result, 'text-zinc-400', 'fa-circle'];
                return `<div class="flex items-center gap-3 py-2 border-b border-white/5 text-xs">
                    <i class="fa-solid ${icon} ${color} w-4 text-center"></i>
                    <div class="min-w-0 flex-1"><div class="text-zinc-200 truncate">${esc(e.account)}</div><div class="text-zinc-500 truncate">${esc(e.device)} · ${esc(e.ip)}</div></div>
                    <div class="text-right shrink-0"><div class="${color}">${label}</div><div class="text-zinc-500">${new Date(e.ts * 1000).toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</div></div>
                </div>`;
            }).join('') || '<p class="text-xs text-zinc-500 py-3">Aquí aparecerán los accesos a partir de ahora.</p>';
        } catch (e) { list.textContent = e.message; }
    };
})();
