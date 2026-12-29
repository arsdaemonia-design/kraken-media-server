/** Menú de usuario (avatar): accesos personales, tema de temporada y administración. */
(function () {
    const SEASONS = [
        ['auto', 'Automático'], ['winter', 'Invierno y Navidad'], ['halloween', 'Halloween'], ['muertos', 'Día de Muertos'],
        ['spring', 'Primavera'], ['summer', 'Verano'], ['autumn', 'Otoño'], ['off', 'Sin efectos']
    ];

    const ACTIONS = {
        profile: () => showEditProfileModal(),
        radar: () => showRadarActivityPanel(),
        offline: () => ver('offline'),
        folders: () => renderFolderView(''),
        equalizer: () => window.openEqualizer(),
        spotify: () => openUserSpotifyImporter(),
        settings: () => showSettingsPanel(),
        dashboard: () => openAdminDashboard(),
        downloader: () => ver('downloader'),
        maintenance: () => openMaintenancePanel(),
        duplicates: () => showDuplicatesPanel(),
        logout: () => window.krakenAuth?.logout()
    };

    const tile = (act, icon, label, badge = '') => `
        <button type="button" class="acc-tile" data-act="${act}">
            <i class="fa-solid ${icon}"></i><span>${label}</span>${badge}
        </button>`;
    const row = (act, icon, label, hint = '') => `
        <button type="button" class="acc-row" data-act="${act}">
            <i class="${icon}"></i><span class="acc-row-text"><b>${label}</b>${hint ? `<small>${hint}</small>` : ''}</span>
            <i class="fa-solid fa-chevron-right acc-chev"></i>
        </button>`;

    function onKey(e) {
        if (e.key === 'Escape') closeKrakenAccountDrawer();
    }

    window.closeKrakenAccountDrawer = function () {
        document.getElementById('kraken-account-drawer')?.remove();
        document.removeEventListener('keydown', onKey);
    };

    window.openKrakenAccountDrawer = function () {
        if (document.getElementById('kraken-account-drawer')) return closeKrakenAccountDrawer();
        const isAdmin = Boolean(window.isCurrentUserSuperAdmin?.());
        const user = window.krakenAuth?.getUser?.() || {};
        const name = window.MY_NAME || user.username || 'Usuario';
        const email = window.MY_EMAIL || user.email || '';
        const initial = String(name).trim().charAt(0).toUpperCase() || 'U';
        const role = isAdmin ? 'Administrador' : (user.role === 'beta' ? 'Invitado' : 'Usuario');
        const online = new Set((window.LAST_USERS_DATA || []).filter(u => u && u.session_id && u.name)
            .map(u => String(u.name).trim().toLowerCase())).size;

        const drawer = document.createElement('div');
        drawer.id = 'kraken-account-drawer';
        drawer.className = 'acc-overlay';
        drawer.innerHTML = `
            <aside class="acc-panel custom-scroll" role="dialog" aria-modal="true" aria-label="Menú de usuario">
                <div class="acc-head">
                    <button type="button" class="acc-me" data-act="profile" title="Editar perfil">
                        <span class="acc-avatar">${escapeHtml(initial)}${user.avatar_url ? `<img src="${escapeHtml(user.avatar_url)}" alt="" onerror="this.remove()">` : ''}</span>
                        <span class="acc-id">
                            <b>${escapeHtml(name)}</b>
                            ${email && !email.endsWith('.local') ? `<small>${escapeHtml(email)}</small>` : ''}
                            <em>${role} · Editar perfil</em>
                        </span>
                    </button>
                    <button type="button" class="acc-close" data-act="close" aria-label="Cerrar menú"><i class="fa-solid fa-xmark"></i></button>
                </div>

                <div class="acc-tiles">
                    ${tile('radar', 'fa-tower-broadcast', 'Dispositivos y amigos', online ? `<span class="acc-badge">${online}</span>` : '')}
                    ${tile('offline', 'fa-circle-arrow-down', 'Sin conexión')}
                    ${tile('folders', 'fa-folder-open', 'Carpetas')}
                    ${tile('equalizer', 'fa-sliders', 'Ecualizador')}
                </div>

                <div class="acc-group">
                    ${row('spotify', 'fa-brands fa-spotify', 'Importar de Spotify')}
                    <label class="acc-row acc-season">
                        <i class="fa-solid fa-snowflake"></i><span class="acc-row-text"><b>Temporada</b></span>
                        <select id="account-seasonal-select">${SEASONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select>
                    </label>
                    ${row('settings', 'fa-solid fa-gear', 'Configuración', isAdmin ? 'Cuenta, reproducción, servidor y usuarios' : 'Cuenta, reproducción y subtítulos')}
                </div>

                ${isAdmin ? `
                <div class="acc-label">Administración</div>
                <div class="acc-group">
                    ${row('dashboard', 'fa-solid fa-gauge-high', 'Estado del servidor')}
                    ${row('downloader', 'fa-solid fa-cloud-arrow-down', 'Descargar música y video')}
                    ${row('maintenance', 'fa-solid fa-wand-magic-sparkles', 'Poner la biblioteca al día')}
                    ${row('duplicates', 'fa-solid fa-copy', 'Buscar duplicados')}
                </div>` : ''}

                <button type="button" class="acc-row acc-out" data-act="logout">
                    <i class="fa-solid fa-right-from-bracket"></i><span class="acc-row-text"><b>Cambiar de usuario</b></span>
                </button>
            </aside>`;

        drawer.addEventListener('click', e => {
            if (e.target === drawer) return closeKrakenAccountDrawer();
            const act = e.target.closest('[data-act]')?.dataset.act;
            if (!act) return;
            closeKrakenAccountDrawer();
            ACTIONS[act]?.();
        });
        const season = drawer.querySelector('#account-seasonal-select');
        try { season.value = localStorage.getItem('kraken_seasonal') || 'auto'; } catch (_) {}
        season.addEventListener('change', () => {
            try { localStorage.setItem('kraken_seasonal', season.value); } catch (_) {}
            window.applyKrakenSeasonTheme?.(season.value);
            if (typeof renderLib === 'function') renderLib();
        });
        document.addEventListener('keydown', onKey);
        document.body.appendChild(drawer);
        drawer.querySelector('.acc-me').focus({ preventScroll: true });
    };
})();
