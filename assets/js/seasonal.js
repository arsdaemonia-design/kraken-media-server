/**
 * Kraken Media Server — Motor de Temporadas por Ventanas Cortas (seasonal.js)
 * Regla 86/14: 86% del año Kraken conserva su OLED esmeralda puro;
 * solo se activa en ventanas cortas de evento (o manual desde Ajustes/Cuenta).
 */
(function () {
    'use strict';

    // Catálogo de estaciones (activo todo el año en 'auto'; desactivable con 'off' en Cuenta)
    const WINDOWS = [
        {
            key: 'spring',
            file: 'spring_blossom.svg',
            dot: '#f9a8d4',
            label: 'Primavera',
            emoji: '🌸',
            title: '¡Feliz Primavera te desea Kraken Media Server!',
            subtitle: 'Activamos los detalles visuales de primavera para celebrar la temporada.'
        },
        {
            key: 'summer',
            file: 'summer_sunwave.svg',
            dot: '#fcd34d',
            label: 'Verano',
            emoji: '☀️',
            title: '¡Feliz Verano te desea Kraken Media Server!',
            subtitle: 'Activamos el tema de verano para acompañar tu música y películas.'
        },
        {
            key: 'autumn',
            file: 'autumn_leaf.svg',
            dot: '#fb923c',
            label: 'Otoño',
            emoji: '🍂',
            title: '¡Feliz Otoño te desea Kraken Media Server!',
            subtitle: 'Activamos los tonos cálidos de otoño para celebrar la temporada.'
        },
        {
            key: 'halloween',
            file: 'halloween_pumpkin.svg',
            dot: '#c084fc',
            label: 'Halloween',
            emoji: '🎃',
            title: '¡Feliz Halloween te desea Kraken Media Server!',
            subtitle: 'Activamos la decoración especial de noche de brujas.'
        },
        {
            key: 'muertos',
            file: 'muertos_cempasuchil.svg',
            dot: '#fbbf24',
            label: 'Día de Muertos',
            emoji: '🌼',
            title: '¡Feliz Día de Muertos te desea Kraken Media Server!',
            subtitle: 'Activamos el tema de cempasúchil para celebrar la tradición.'
        },
        {
            key: 'winter',
            file: 'snowflake_frost.svg',
            dot: '#bae6fd',
            label: 'Invierno',
            emoji: '❄️',
            title: '¡Felices Fiestas te desea Kraken Media Server!',
            subtitle: 'Activamos el tema invernal con nieve acumulada para celebrar la temporada.'
        },
    ];

    const BASE_PATH = window.KRAKEN_SEASON_SVG_BASE || '/assets/seasonal/';

    function resolveSeason(pref, now = new Date()) {
        if (pref === 'off') return null;
        if (pref && pref !== 'auto') return WINDOWS.find(w => w.key === pref) || null;
        const m = now.getMonth() + 1;
        const d = now.getDate();
        let autoKey = 'winter';
        if (m === 10 && d >= 20 && d <= 31) autoKey = 'halloween';
        else if (m === 11 && d >= 1 && d <= 3) autoKey = 'muertos';
        else if (m === 12 || m <= 2) autoKey = 'winter';
        else if (m >= 3 && m <= 5) autoKey = 'spring';
        else if (m >= 6 && m <= 8) autoKey = 'summer';
        else autoKey = 'autumn';
        return WINDOWS.find(w => w.key === autoKey) || null;
    }

    function clearSeason() {
        delete document.body.dataset.krkSeason;
        document.querySelectorAll('.krk-frost-layer, .krk-season-hat, .krk-snow-cap, .krk-snow-ambient, #krk-season-welcome-modal').forEach(n => n.remove());
    }

    function maybeShowSeasonWelcomeModal(cfg) {
        if (!cfg || !cfg.key) return;
        const year = new Date().getFullYear();
        const seenKey = `kraken_season_welcome_seen:${cfg.key}:${year}`;
        try {
            if (localStorage.getItem(seenKey) === '1') return;
        } catch (_) {}

        if (document.getElementById('krk-season-welcome-modal')) return;

        const markSeen = () => {
            try { localStorage.setItem(seenKey, '1'); } catch (_) {}
        };

        const overlay = document.createElement('div');
        overlay.id = 'krk-season-welcome-modal';
        overlay.className = 'krk-season-modal-backdrop';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.innerHTML = `
            <div class="krk-season-modal-card">
                <div class="krk-season-modal-icon">
                    <img src="${BASE_PATH}${cfg.file}" width="34" height="34" alt="" />
                </div>
                <h3 class="krk-season-modal-title">${cfg.title}</h3>
                <p class="krk-season-modal-sub">${cfg.subtitle}</p>
                <p class="krk-season-modal-tip">
                    Si prefieres el diseño clásico sin efectos, puedes desactivarlo ahora o cuando quieras desde tu <strong>Panel de Usuario</strong> (tu avatar arriba a la derecha) → <strong>Tema de Temporada</strong>.
                </p>
                <div class="krk-season-modal-actions">
                    <button type="button" class="krk-season-btn-primary" data-action="keep">¡Genial, disfrutar!</button>
                    <button type="button" class="krk-season-btn-secondary" data-action="disable">Desactivar efectos</button>
                </div>
            </div>
        `;

        const close = () => {
            markSeen();
            overlay.remove();
        };

        overlay.addEventListener('click', (ev) => {
            if (ev.target === overlay) close();
        });
        overlay.querySelector('[data-action="keep"]')?.addEventListener('click', close);
        overlay.querySelector('[data-action="disable"]')?.addEventListener('click', () => {
            markSeen();
            overlay.remove();
            try { localStorage.setItem('kraken_seasonal', 'off'); } catch (_) {}
            const sel = document.getElementById('account-seasonal-select');
            if (sel) sel.value = 'off';
            window.applyKrakenSeasonTheme('off');
            if (typeof renderLib === 'function') renderLib();
        });

        document.body.appendChild(overlay);
    }

    const SNOW_CAP_SVG = `<svg viewBox="0 0 1200 24" preserveAspectRatio="none" aria-hidden="true"><path d="M0,24 L0,13 C45,4 95,16 145,10 C195,4 235,15 290,11 C350,6 405,17 460,9 C515,2 565,14 620,10 C680,5 735,16 795,9 C850,3 905,15 965,10 C1025,5 1085,15 1140,8 C1170,5 1188,10 1200,12 L1200,24 Z" fill="rgba(226,242,255,0.88)"/><path d="M0,24 L0,17 C60,10 120,19 190,14 C260,9 330,19 410,14 C490,9 570,18 650,13 C730,8 810,19 895,14 C980,9 1060,18 1140,13 C1170,11 1188,14 1200,16 L1200,24 Z" fill="rgba(255,255,255,0.95)"/></svg>`;

    function mountSnowCap(host, posClass) {
        if (!host) return;
        const cap = document.createElement('div');
        cap.className = `krk-snow-cap ${posClass}`;
        cap.innerHTML = SNOW_CAP_SVG;
        host.appendChild(cap);
    }

    function mountLayer(host, cfg, count, fallY) {
        if (!host) return;
        const layer = document.createElement('div');
        layer.className = 'krk-frost-layer';
        for (let i = 0; i < count; i++) {
            const el = document.createElement('span');
            el.className = 'krk-flake';
            if (i % 3 === 0) {
                el.innerHTML = `<img src="${BASE_PATH}${cfg.file}" width="13" height="13" alt="" />`;
            } else {
                el.textContent = '•';
                el.style.color = cfg.dot;
                el.style.fontSize = `${7 + Math.random() * 4}px`;
            }
            el.style.left = `${(i * (100 / count) + Math.random() * 5).toFixed(1)}%`;
            el.style.setProperty('--dur', `${6 + Math.random() * 7}s`);
            el.style.setProperty('--delay', `-${(Math.random() * 8).toFixed(1)}s`);
            el.style.setProperty('--drift', `${(Math.random() * 26 - 13).toFixed(0)}px`);
            el.style.setProperty('--fall-y', `${fallY}px`);
            el.style.setProperty('--op', (0.30 + Math.random() * 0.42).toFixed(2));
            layer.appendChild(el);
        }
        host.prepend(layer);
    }

    window.getActiveKrakenSeason = function (now) {
        let pref = 'auto';
        try {
            pref = localStorage.getItem('kraken_seasonal') || 'auto';
        } catch (_) {}
        const cfg = resolveSeason(pref, now);
        return cfg ? cfg.key : '';
    };

    window.applyKrakenSeasonTheme = function (overridePref) {
        if (!document.body) return '';
        clearSeason();
        let storedPref = 'auto';
        try {
            storedPref = localStorage.getItem('kraken_seasonal') || 'auto';
        } catch (_) {}
        const pref = (overridePref !== undefined && overridePref !== null) ? overridePref : storedPref;
        const cfg = resolveSeason(pref);
        if (!cfg) {
            window.dispatchEvent(new CustomEvent('kraken:season-changed', { detail: { season: '' } }));
            return '';
        }

        document.body.dataset.krkSeason = cfg.key;
        const isTv = document.body.classList.contains('tv-lite') || document.body.classList.contains('tv-mode');

        if (!isTv) {
            const topbar = document.querySelector('.fixed.top-0.h-10, .krk-topbar-demo');
            mountLayer(topbar, cfg, 14, 56);

            const authScreen = document.getElementById('kraken-auth-screen');
            if (authScreen && authScreen.style.display !== 'none') {
                mountLayer(authScreen, cfg, 18, 280);
            }

            if (cfg.key === 'winter') {
                const logoHost = topbar?.querySelector('img[alt="Logo"]')?.parentElement || topbar?.querySelector('.krk-logo-wrap');
                if (logoHost) {
                    logoHost.style.position = 'relative';
                    logoHost.insertAdjacentHTML('beforeend', `<img class="krk-season-hat" src="${BASE_PATH}kraken_winter_hat.svg" width="22" height="17" alt="" />`);
                }
                mountSnowCap(topbar, 'krk-snow-cap--bottom');
                const mbNav = document.getElementById('mobile-bottom-nav');
                mountSnowCap(mbNav, 'krk-snow-cap--top');

                const ambient = document.createElement('div');
                ambient.className = 'krk-snow-ambient';
                document.body.appendChild(ambient);
                mountLayer(ambient, cfg, 16, 175);
            }

            const isAuthVisible = Boolean(authScreen && authScreen.style.display !== 'none' && getComputedStyle(authScreen).display !== 'none');
            if ((overridePref === undefined || overridePref === null) && !isAuthVisible) {
                setTimeout(() => {
                    if (document.body.dataset.krkSeason === cfg.key) {
                        maybeShowSeasonWelcomeModal(cfg);
                    }
                }, 900);
            }
        }

        window.dispatchEvent(new CustomEvent('kraken:season-changed', { detail: { season: cfg.key } }));
        return cfg.key;
    };

    if (document.readyState === 'loading') {
        window.addEventListener('DOMContentLoaded', () => window.applyKrakenSeasonTheme());
    } else {
        window.applyKrakenSeasonTheme();
    }
})();
