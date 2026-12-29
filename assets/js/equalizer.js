/** Ecualizador de música. Actúa sobre el sonido de este dispositivo, sin tocar los archivos. */
(function () {
    const BANDS = [[60, '60 Hz'], [150, '150 Hz'], [400, '400 Hz'], [1000, '1 kHz'], [2500, '2.5 kHz'], [6000, '6 kHz'], [14000, '14 kHz']];
    const PRESETS = {
        flat: ['Plano', [0, 0, 0, 0, 0, 0, 0]],
        bass: ['Más graves', [7, 5, 2, 0, 0, 0, 0]],
        rock: ['Rock', [5, 3, -1, -2, 1, 4, 5]],
        pop: ['Pop', [-1, 2, 4, 3, 1, -1, -1]],
        electronic: ['Electrónica', [6, 4, 0, -2, 1, 3, 5]],
        classical: ['Clásica', [3, 2, 0, 0, 0, 2, 4]],
        voice: ['Voces y podcasts', [-5, -2, 2, 4, 4, 1, -2]],
        soft: ['Auriculares suaves', [3, 2, 0, -1, -2, -3, -2]]
    };
    const KEY = 'kraken_equalizer';
    const MAX = 12;
    const clamp = v => Math.max(-MAX, Math.min(MAX, Number(v) || 0));

    let cfg = { on: false, preset: 'flat', gains: BANDS.map(() => 0) };
    try {
        const saved = JSON.parse(localStorage.getItem(KEY));
        if (saved && Array.isArray(saved.gains) && saved.gains.length === BANDS.length) {
            cfg = { on: Boolean(saved.on), preset: String(saved.preset || 'custom'), gains: saved.gains.map(clamp) };
        }
    } catch (_) {}

    let node = null;
    const PROBE = Float32Array.from({ length: 48 }, (_, i) => 30 * Math.pow(18000 / 30, i / 47));

    function makeFilters(ctx) {
        return BANDS.map(([freq], i) => {
            const f = ctx.createBiquadFilter();
            f.type = i === 0 ? 'lowshelf' : (i === BANDS.length - 1 ? 'highshelf' : 'peaking');
            f.frequency.value = freq;
            if (f.type === 'peaking') f.Q.value = 0.9;
            return f;
        });
    }

    /** Refuerzo máximo real: las bandas vecinas se suman, así que no basta con mirar la más alta. */
    function peak(gains) {
        const total = new Float32Array(PROBE.length).fill(1);
        const mag = new Float32Array(PROBE.length);
        const phase = new Float32Array(PROBE.length);
        node.probe.forEach((f, i) => {
            f.gain.value = gains[i];
            f.getFrequencyResponse(PROBE, mag, phase);
            mag.forEach((m, k) => { total[k] *= m; });
        });
        return Math.max(1, ...total);
    }

    function apply() {
        if (!node) return;
        const t = node.ctx.currentTime;
        const gains = cfg.on ? cfg.gains : BANDS.map(() => 0);
        node.filters.forEach((f, i) => f.gain.setTargetAtTime(gains[i], t, 0.03));
        // Baja el nivel general lo mismo que suben los refuerzos, para que no distorsionen.
        node.pre.gain.setTargetAtTime(1 / peak(gains), t, 0.03);
    }

    /** Coloca el ecualizador entre el reproductor y los altavoces; si algo falla, el sonido pasa directo. */
    window.krkConnectEqualizer = function (ctx, input) {
        try {
            const pre = ctx.createGain();
            const filters = makeFilters(ctx);
            [pre, ...filters].reduce((from, to) => (from.connect(to), to));
            filters[filters.length - 1].connect(ctx.destination);
            input.connect(pre);
            node = { ctx, pre, filters, probe: makeFilters(ctx) };
            apply();
        } catch (e) {
            node = null;
            try { input.disconnect(); } catch (_) {}
            input.connect(ctx.destination);
        }
    };

    function save() {
        try { localStorage.setItem(KEY, JSON.stringify(cfg)); } catch (_) {}
        apply();
    }

    function curve() {
        const W = 320, H = 96, step = W / (BANDS.length - 1);
        const pts = cfg.gains.map((g, i) => [i * step, H / 2 - (g / MAX) * (H / 2 - 6)]);
        let d = `M${pts[0]}`;
        for (let i = 1; i < pts.length; i++) {
            const mx = (pts[i - 1][0] + pts[i][0]) / 2;
            d += ` C${mx},${pts[i - 1][1]} ${mx},${pts[i][1]} ${pts[i]}`;
        }
        return `<line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}"/><path class="eq-fill" d="${d} L${W},${H} L0,${H} Z"/><path d="${d}"/>`;
    }

    const label = g => `${g > 0 ? '+' : ''}${g} dB`;

    function paint(root) {
        root.classList.toggle('is-off', !cfg.on);
        const sw = root.querySelector('.eq-switch');
        sw.setAttribute('aria-checked', String(cfg.on));
        root.querySelector('.eq-curve').innerHTML = curve();
        root.querySelectorAll('[data-preset]').forEach(b => b.classList.toggle('is-active', cfg.on && b.dataset.preset === cfg.preset));
        root.querySelectorAll('[data-band]').forEach(input => {
            const g = cfg.gains[input.dataset.band];
            input.value = g;
            input.setAttribute('aria-valuetext', label(g));
            input.nextElementSibling.textContent = label(g);
        });
    }

    window.openEqualizer = function () {
        document.getElementById('krk-equalizer')?.remove();
        const modal = document.createElement('div');
        modal.id = 'krk-equalizer';
        modal.className = 'eq-overlay';
        modal.innerHTML = `
            <div class="eq-panel custom-scroll" role="dialog" aria-modal="true" aria-label="Ecualizador">
                <div class="eq-head">
                    <div><h3>Ecualizador</h3><p>Para la música que suena en este dispositivo.</p></div>
                    <button type="button" class="eq-switch" role="switch" aria-label="Activar ecualizador"><span></span></button>
                    <button type="button" class="eq-close" aria-label="Cerrar"><i class="fa-solid fa-xmark"></i></button>
                </div>
                <svg class="eq-curve" viewBox="0 0 320 96" preserveAspectRatio="none" aria-hidden="true"></svg>
                <div class="eq-presets">${Object.entries(PRESETS).map(([id, [name]]) => `<button type="button" data-preset="${id}">${name}</button>`).join('')}</div>
                <div class="eq-bands">${BANDS.map(([, name], i) => `
                    <label><span>${name}</span><input type="range" min="-${MAX}" max="${MAX}" step="1" data-band="${i}" aria-label="${name}"><output></output></label>`).join('')}
                </div>
            </div>`;
        const close = () => { modal.remove(); document.removeEventListener('keydown', onKey); };
        const onKey = e => { if (e.key === 'Escape') close(); };
        modal.addEventListener('click', e => {
            if (e.target === modal || e.target.closest('.eq-close')) return close();
            const preset = e.target.closest('[data-preset]')?.dataset.preset;
            if (preset) cfg = { on: true, preset, gains: [...PRESETS[preset][1]] };
            else if (e.target.closest('.eq-switch')) cfg.on = !cfg.on;
            else return;
            save();
            paint(modal);
        });
        modal.addEventListener('input', e => {
            if (!e.target.dataset.band) return;
            cfg.gains[e.target.dataset.band] = clamp(e.target.value);
            cfg.on = true;
            cfg.preset = 'custom';
            save();
            paint(modal);
        });
        document.addEventListener('keydown', onKey);
        document.body.appendChild(modal);
        paint(modal);
    };
})();
