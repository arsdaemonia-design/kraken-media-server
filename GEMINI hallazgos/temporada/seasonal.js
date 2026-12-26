/**
 * Kraken Media Server — Motor de Temporadas por Ventanas Cortas (seasonal.js)
 * Regla 86/14: 86% del año Kraken conserva su OLED esmeralda puro;
 * solo se activa en ventanas cortas de evento (o manual desde Ajustes).
 */
(function () {
    'use strict';

    // Ventanas cortas [mes (1-12), díaInicio, díaFin]
    const WINDOWS = [
        { key: 'spring',    m: 3,  d1: 20, d2: 26, file: 'spring_blossom.svg',      dot: '#f9a8d4' },
        { key: 'summer',    m: 6,  d1: 20, d2: 28, file: 'summer_sunwave.svg',      dot: '#fcd34d' },
        { key: 'autumn',    m: 9,  d1: 22, d2: 28, file: 'autumn_leaf.svg',         dot: '#fb923c' },
        { key: 'halloween', m: 10, d1: 24, d2: 31, file: 'halloween_pumpkin.svg',   dot: '#c084fc' },
        { key: 'muertos',   m: 11, d1: 1,  d2: 3,  file: 'muertos_cempasuchil.svg', dot: '#fbbf24' },
        { key: 'winter',    m: 12, d1: 12, d2: 28, file: 'snowflake_frost.svg',     dot: '#bae6fd' },
    ];

    const BASE_PATH = window.KRAKEN_SEASON_SVG_BASE || './';

    function resolveSeason(pref, now = new Date()) {
        if (pref === 'off') return null;
        if (pref && pref !== 'auto') return WINDOWS.find(w => w.key === pref) || null;
        const m = now.getMonth() + 1;
        const d = now.getDate();
        return WINDOWS.find(w => w.m === m && d >= w.d1 && d <= w.d2) || null;
    }

    function clearSeason() {
        delete document.body.dataset.krkSeason;
        document.querySelectorAll('.krk-frost-layer, .krk-season-hat').forEach(n => n.remove());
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

    window.applyKrakenSeasonTheme = function (overridePref) {
        clearSeason();
        const pref = overridePref ?? (localStorage.getItem('kraken_seasonal') || 'auto');
        const cfg = resolveSeason(pref);
        if (!cfg) return '';

        document.body.dataset.krkSeason = cfg.key;
        const topbar = document.querySelector('.fixed.top-0.h-10, .krk-topbar-demo');
        mountLayer(topbar, cfg, 14, 56);

        if (cfg.key === 'winter') {
            const logoHost = topbar?.querySelector('img[alt="Logo"]')?.parentElement || topbar?.querySelector('.krk-logo-wrap');
            if (logoHost) {
                logoHost.style.position = 'relative';
                logoHost.insertAdjacentHTML('beforeend', `<img class="krk-season-hat" src="${BASE_PATH}kraken_winter_hat.svg" width="22" height="17" alt="" />`);
            }
        }
        return cfg.key;
    };

    window.addEventListener('DOMContentLoaded', () => window.applyKrakenSeasonTheme());
})();
