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

    // Partículas de cada temporada: dibujo propio y manera de moverse (ver @keyframes krk-move-* en seasonal.css)
    const svg = (box, body) => `<svg viewBox="0 0 ${box}" aria-hidden="true">${body}</svg>`;
    const petal = (a, b) => svg('16 20', `<path d="M8 20C1 14 0 6 5 0l3 3 3-3c5 6 4 14-3 20z" fill="${a}"/><path d="M8 19V8" stroke="${b}" stroke-width="1.2" stroke-linecap="round"/>`);
    const leaf = (a, b) => svg('16 24', `<path d="M8 0c7 6 8 13 0 20C0 13 1 6 8 0z" fill="${a}"/><path d="M8 4v20M8 11l3-3M8 15l-3-3" stroke="${b}" stroke-width="1.1" stroke-linecap="round" fill="none"/>`);
    const glow = color => `<i style="background:${color};box-shadow:0 0 8px 2px ${color}"></i>`;
    const BAT = svg('48 24', '<path d="M24 7l2-4 1 4c3-4 9-6 21-5-4 3-5 7-5 11-4-3-7-2-9 1-3-2-7-1-10 6-3-7-7-8-10-6-2-3-5-4-9-1 0-4-1-8-5-11 12-1 18 1 21 5l1-4z" fill="#a78bfa"/>');
    const FLAKE = svg('24 24', '<path d="M12 2v20M3.300 7l17.400 10M20.700 7L3.300 17" stroke="#e0f2fe" stroke-width="2.200" stroke-linecap="round"/>');
    const PARTICLES = {
        winter: { move: 'snow', size: [5, 13], shapes: [FLAKE, glow('#e0f2fe')] },
        spring: { move: 'sway', size: [8, 14], shapes: [petal('#f9a8d4', '#ec4899'), petal('#fbcfe8', '#f472b6')] },
        summer: { move: 'firefly', size: [3, 5], shapes: [glow('#fde047'), glow('#fbbf24')] },
        autumn: { move: 'sway', size: [9, 15], shapes: [leaf('#ea580c', '#fdba74'), leaf('#ca8a04', '#fef08a'), leaf('#b91c1c', '#fca5a5')] },
        halloween: { move: 'fly', size: [16, 28], shapes: [BAT] },
        muertos: { move: 'sway', size: [7, 12], shapes: [petal('#f97316', '#fde047'), petal('#fbbf24', '#ea580c')] }
    };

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
        document.querySelectorAll('.krk-frost-layer, .krk-season-hat, .krk-snow-cap, .krk-snow-ambient, .krk-garland, #krk-season-welcome-modal').forEach(n => n.remove());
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

    /** Guirnalda bajo la barra superior: papel picado, luces de Navidad o telarañas. */
    function garland(cfg, now = new Date()) {
        const m = now.getMonth() + 1;
        if (cfg.key === 'muertos') {
            const flag = c => svg('60 44', `<path fill-rule="evenodd" fill="${c}" d="M0 0h60v32l-6 8-6-8-6 8-6-8-6 8-6-8-6 8-6-8-6 8-6-8zM30 6a9 9 0 0 0-9 9c0 3 1.500 5 3.500 6.500V25h11v-3.500C37.500 20 39 18 39 15a9 9 0 0 0-9-9zM26.500 13a2.300 2.300 0 1 0 0 4.600 2.300 2.300 0 0 0 0-4.600zm7 0a2.300 2.300 0 1 0 0 4.600 2.300 2.300 0 0 0 0-4.600zM10 8l3 4-3 4-3-4zm40 0l3 4-3 4-3-4zM10 21l3 4-3 4-3-4zm40 0l3 4-3 4-3-4z"/>`);
            const colors = ['#ec4899', '#f97316', '#8b5cf6', '#fbbf24', '#06b6d4'];
            return Array.from({ length: 40 }, (_, i) => `<span class="krk-flag" style="--delay:${-(i % 7) * 0.4}s">${flag(colors[i % 5])}</span>`).join('');
        }
        if (cfg.key === 'winter' && (m === 12 || (m === 1 && now.getDate() <= 6))) {
            const colors = ['#34d399', '#f87171', '#fcd34d', '#60a5fa'];
            return Array.from({ length: 24 }, (_, i) => `<span class="krk-lights">${svg('120 26', `<path d="M0 1Q60 22 120 1" stroke="#1f3a34" stroke-width="1.500" fill="none"/>`)}${[14, 38, 62, 86].map((x, j) => `<i style="left:${x}%;top:${[8, 12, 12, 7][j]}px;--bulb:${colors[(i * 4 + j) % 4]};--delay:${-((i + j) % 4) * 0.7}s"></i>`).join('')}</span>`).join('');
        }
        if (cfg.key === 'halloween') {
            const web = svg('120 90', '<g stroke="#a1a1aa" stroke-width="1" fill="none"><path d="M0 0l116 14M0 0l96 52M0 0l54 84M0 0l12 88"/><path d="M30 4q-4 6-5 12-6 3-9 9-6-1-12 5M60 7q-6 12-10 20-12 6-18 22-12 0-24 11M92 11q-8 18-15 31-18 9-27 28-18 2-38 14"/></g>');
            return `<span class="krk-web">${web}</span><span class="krk-web krk-web--right">${web}</span>`;
        }
        return '';
    }

    function mountLayer(host, cfg, count, fallY) {
        if (!host) return;
        const kind = PARTICLES[cfg.key];
        const between = (lo, hi) => lo + Math.random() * (hi - lo);
        const layer = document.createElement('div');
        layer.className = 'krk-frost-layer';
        for (let i = 0; i < count; i++) {
            const el = document.createElement('span');
            const near = Math.random(); // 0 = lejos: más pequeño, más tenue y más lento
            el.className = `krk-flake krk-move-${kind.move}`;
            el.innerHTML = kind.shapes[i % kind.shapes.length];
            el.style.width = `${(kind.size[0] + near * (kind.size[1] - kind.size[0])).toFixed(1)}px`;
            if (kind.move === 'fly' || kind.move === 'firefly') el.style.top = `${between(8, 78).toFixed(0)}%`;
            el.style.left = kind.move === 'fly' ? '0' : `${((i + Math.random()) * (100 / count)).toFixed(1)}%`;
            const dur = (kind.move === 'fly' ? 20 : 15) - near * 6 + Math.random() * 3;
            el.style.setProperty('--dur', `${dur.toFixed(1)}s`);
            el.style.setProperty('--delay', `-${(Math.random() * dur).toFixed(1)}s`);
            el.style.setProperty('--drift', `${between(-30, 30).toFixed(0)}px`);
            el.style.setProperty('--turn', `${between(140, 420).toFixed(0)}deg`);
            el.style.setProperty('--fall-y', `${fallY + 20}px`);
            el.style.setProperty('--op', (0.35 + near * 0.45).toFixed(2));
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
            mountLayer(topbar, cfg, cfg.key === 'halloween' ? 2 : 12, 40);

            const authScreen = document.getElementById('kraken-auth-screen');
            if (authScreen && authScreen.style.display !== 'none') {
                mountLayer(authScreen, cfg, cfg.key === 'halloween' ? 7 : 26, window.innerHeight);
            }

            if (cfg.key === 'winter') {
                const logoHost = topbar?.querySelector('img[alt="Logo"]')?.parentElement || topbar?.querySelector('.krk-logo-wrap');
                if (logoHost) {
                    logoHost.style.position = 'relative';
                    logoHost.insertAdjacentHTML('beforeend', `<img class="krk-season-hat" src="${BASE_PATH}kraken_winter_hat.svg" width="22" height="17" alt="" />`);
                }
                const mbNav = document.getElementById('mobile-bottom-nav');
                mountSnowCap(mbNav, 'krk-snow-cap--top');
            }

            const ambient = document.createElement('div');
            ambient.className = 'krk-snow-ambient';
            document.body.appendChild(ambient);
            mountLayer(ambient, cfg, cfg.key === 'halloween' ? 4 : 14, 180);
            if (cfg.key === 'winter') mountSnowCap(ambient, 'krk-snow-cap--bottom');
            // Dentro de la barra y detrás del logo, para no tapar títulos ni botones de la página
            const hanging = garland(cfg);
            if (hanging) (cfg.key === 'halloween' ? ambient : topbar)?.insertAdjacentHTML('beforeend', `<div class="krk-garland krk-garland--${cfg.key}" aria-hidden="true">${hanging}</div>`);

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
