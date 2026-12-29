/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — maintenance.js
 * Panel "Poner al día": sincronizar y completar música y video en un solo lugar, con progreso y botón para detener.
 * ============================================================================
 */
(function () {
    'use strict';

    const TASKS = [
        { key: 'sync', icon: 'fa-rotate', name: 'Buscar archivos nuevos', text: 'Añade lo nuevo y quita lo que ya no está en el disco.' },
        { key: 'video', icon: 'fa-film', name: 'Completar películas y series', text: 'Póster, sinopsis, reparto, sagas y subtítulos que falten.' },
        { key: 'kids', icon: 'fa-child-reaching', name: 'Clasificar para niños', text: 'Completa la edad recomendada que usa el Modo Niños.' },
        { key: 'music', icon: 'fa-music', name: 'Corregir géneros de música', text: 'Completa los que faltan y une los repetidos.' }
    ];
    let timer = null, dlg = null, wasActive = false;

    const stopWatching = () => { clearInterval(timer); timer = null; };

    const ago = ts => {
        if (!ts) return 'Aún no se ha hecho aquí';
        const m = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
        if (m < 2) return 'Hecho hace un momento';
        if (m < 60) return `Hecho hace ${m} min`;
        const h = Math.round(m / 60);
        if (h < 36) return `Hecho hace ${h} h`;
        return `Hecho hace ${Math.round(h / 24)} días`;
    };

    async function call(url, body) {
        const res = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || 'No se pudo completar');
        return data;
    }

    function paint(st) {
        const box = dlg.box;
        TASKS.forEach((t, i) => {
            const row = box.querySelector(`[data-task="${t.key}"]`);
            const note = row.querySelector('[data-note]'), bar = row.querySelector('[data-bar]'), check = row.querySelector('input');
            const done = st.results && st.results[t.key];
            const running = st.active && st.task === t.key;
            const queued = st.active && !running && !done && (st.tasks || []).includes(t.key);
            check.disabled = st.active;
            bar.parentElement.classList.toggle('hidden', !running);
            let text, color = 'text-zinc-500';
            if (running) {
                text = st.cancel_requested ? 'Deteniendo…' : (st.detail || 'Empezando…');
                color = 'text-emerald-300';
                bar.style.width = `${Math.max(3, Math.min(100, st.percent || 0))}%`;
            } else if (queued) text = 'En espera';
            else if (done) {
                text = done.stopped ? 'Detenido a la mitad. Lo hecho se conserva.' : done.summary;
                color = done.ok ? (done.stopped ? 'text-amber-300' : 'text-emerald-400') : 'text-red-400';
            } else {
                const n = st.pending ? st.pending[t.key] : undefined;
                text = n ? `${n.toLocaleString('es-MX')} por completar · ${ago(st.last && st.last[t.key])}` : ago(st.last && st.last[t.key]);
            }
            note.textContent = text;
            note.className = `block text-xs mt-1 break-words ${color}`;
        });
        const go = box.querySelector('[data-go]'), stop = box.querySelector('[data-stop]'), msg = box.querySelector('[data-msg]');
        go.classList.toggle('hidden', !!st.active);
        stop.classList.toggle('hidden', !st.active);
        stop.disabled = !!st.cancel_requested;
        go.disabled = !!st.other_task;
        box.querySelector('[data-files]').disabled = !!st.active;
        msg.textContent = st.active ? 'Puedes cerrar esta ventana: sigue trabajando en el servidor.' : (st.other_task ? 'Hay otro proceso en marcha. Podrás empezar cuando termine.' : '');
    }

    async function refresh(pending) {
        try {
            const st = await call('/api/maintenance/status' + (pending ? '?pending=1' : ''));
            if (st.active) wasActive = true;
            else if (wasActive) {
                wasActive = false;
                if (typeof cargarLib === 'function') cargarLib(true);
                if (!dlg && typeof showToast === 'function') {
                    const failed = Object.values(st.results || {}).some(r => !r.ok);
                    showToast(failed ? 'La biblioteca quedó al día, pero algún paso falló. Ábrelo para verlo.' : 'La biblioteca ya está al día', failed ? 'warning' : 'success');
                }
            }
            if (dlg) paint(st);
            else if (!wasActive) stopWatching();
        } catch (e) { if (dlg) dlg.box.querySelector('[data-msg]').textContent = e.message; }
    }

    /** `openMaintenancePanel()` Abre el panel; si ya hay un trabajo en marcha muestra su progreso. */
    window.openMaintenancePanel = function () {
        if (typeof ensureAdmin === 'function' && !ensureAdmin()) return;
        dlg = window.krkDialog('maintenance-panel', `
            <div class="flex items-start justify-between gap-3 mb-4">
                <div><h3 class="text-lg font-bold text-white">Poner la biblioteca al día</h3>
                <p class="text-sm text-zinc-400 mt-0.5">Lo que editaste y bloqueaste a mano no se toca.</p></div>
                <button type="button" data-close aria-label="Cerrar" class="w-9 h-9 shrink-0 rounded-full bg-white/5 hover:bg-white/10 text-zinc-300"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <div class="divide-y divide-white/5">${TASKS.map(t => `
                <label data-task="${t.key}" class="flex items-start gap-3 py-3 cursor-pointer">
                    <i class="fa-solid ${t.icon} w-5 text-center text-emerald-400 mt-0.5"></i>
                    <span class="min-w-0 flex-1 block">
                        <span class="block text-sm font-bold text-white">${t.name}</span>
                        <span class="block text-xs text-zinc-400 mt-0.5 leading-relaxed">${t.text}</span>
                        <span data-note class="block text-xs mt-1 text-zinc-500">…</span>
                        <span class="hidden block h-1.5 mt-2 rounded-full bg-white/10 overflow-hidden"><span data-bar class="block h-full bg-emerald-500 transition-all" style="width:0"></span></span>
                    </span>
                    <input type="checkbox" value="${t.key}" ${t.off ? '' : 'checked'} class="w-5 h-5 mt-0.5 accent-emerald-500">
                </label>`).join('')}
            </div>
            <button type="button" data-covers class="w-full mt-2 flex items-center gap-3 p-3 rounded-xl bg-white/5 hover:bg-white/10 text-left transition">
                <i class="fa-solid fa-image w-5 text-center text-emerald-400"></i>
                <span class="flex-1"><span class="block text-sm font-bold text-white">Corregir portadas de música</span><span class="block text-xs text-zinc-400 mt-0.5">Te muestra antes y después, y se puede deshacer.</span></span>
                <i class="fa-solid fa-chevron-right text-xs text-zinc-500"></i>
            </button>
            <label class="flex items-center gap-3 mt-3 p-3 rounded-xl bg-white/[0.04] text-xs text-zinc-300 cursor-pointer">
                <input type="checkbox" data-files checked class="w-4 h-4 accent-emerald-500">
                <span>Guardar los géneros también dentro de cada canción</span>
            </label>
            <p data-msg role="status" class="text-xs text-zinc-400 mt-3 min-h-[1rem]"></p>
            <div class="sticky -bottom-5 -mx-5 -mb-5 px-5 py-3 mt-2 bg-[#0c0e13] border-t border-white/10 flex items-center justify-between gap-2">
                <button type="button" data-advanced class="py-2 text-xs font-semibold text-zinc-400 hover:text-white">Más opciones de géneros</button>
                <button type="button" data-go class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-bold transition">Empezar</button>
                <button type="button" data-stop class="hidden px-5 py-2.5 rounded-xl bg-red-600/80 hover:bg-red-600 disabled:opacity-50 text-white text-sm font-bold transition">Detener</button>
            </div>`, () => { dlg = null; if (!wasActive) stopWatching(); });
        const box = dlg.box;
        box.querySelector('[data-go]').addEventListener('click', async () => {
            const tasks = [...box.querySelectorAll('[data-task] input:checked')].map(i => i.value);
            const go = box.querySelector('[data-go]');
            go.disabled = true;
            try {
                await call('/api/maintenance/run', { tasks, write_files: box.querySelector('[data-files]').checked });
                wasActive = true;
                await refresh();
            } catch (e) {
                box.querySelector('[data-msg]').textContent = e.message;
                go.disabled = false;
            }
        });
        box.querySelector('[data-stop]').addEventListener('click', async () => {
            try { await call('/api/maintenance/stop', {}); await refresh(); } catch (e) { box.querySelector('[data-msg]').textContent = e.message; }
        });
        box.querySelector('[data-covers]').addEventListener('click', () => { dlg.close(); window.krkFixCovers(); });
        box.querySelector('[data-advanced]').addEventListener('click', () => { dlg.close(); autoCompletarGeneros(); });
        refresh(true);
        stopWatching();
        timer = setInterval(() => refresh(), 1500);
    };
})();
