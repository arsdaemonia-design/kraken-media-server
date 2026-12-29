/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — cover-fixer.js
 * Revisar portadas de música: busca la oficial, muestra antes y después, y permite deshacer.
 * ============================================================================
 */
(function () {
    'use strict';

    const PAGE = 40;
    const GROUPS = [['broken', 'Sin portada o ancha'], ['square', 'Distinta a la oficial']];
    const PRIMARY = 'px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-bold transition';
    const QUIET = 'px-4 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-zinc-200 text-sm font-bold transition';
    const urlOf = path => '/caratula/' + path.split('/').map(encodeURIComponent).join('/');
    const songs = n => `${n} ${n === 1 ? 'canción' : 'canciones'}`;
    const portadas = n => `${n} ${n === 1 ? 'portada' : 'portadas'}`;
    let dlg = null, timer = null, items = [], picked = new Set(), group = 'broken', shown = PAGE, chosen = null, touched = [];

    async function call(url, body) {
        const res = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || 'No se pudo completar');
        return data;
    }

    const body = () => dlg && dlg.box.querySelector('[data-body]');
    const say = text => { const p = dlg && dlg.box.querySelector('[data-error]'); if (p) p.textContent = text || ''; };
    const stop = () => { clearInterval(timer); timer = null; };
    const inGroup = g => items.filter(i => (i.kind === 'square') === (g === 'square'));

    /** Olvida las copias guardadas de esas portadas y vuelve a pedir las que se ven en pantalla. */
    async function refreshCovers(paths) {
        const urls = new Set(paths.map(p => new URL(urlOf(p), location.origin).pathname));
        try {
            for (const name of await caches.keys()) {
                if (!name.startsWith('kraken-thumbs')) continue;
                const cache = await caches.open(name);
                for (const req of await cache.keys()) if (urls.has(new URL(req.url).pathname)) await cache.delete(req);
            }
        } catch (_) { /* sin permiso para la caché: basta con pedirlas de nuevo */ }
        for (const url of [...urls].slice(0, 300)) {
            await Promise.all(['', '?size=hd'].map(q => fetch(url + q, { cache: 'reload' }).catch(() => null)));
        }
        const stamp = Date.now();
        document.querySelectorAll('img').forEach(img => {
            const src = img.getAttribute('src');
            if (!src || !src.includes('/caratula/')) return;
            const u = new URL(src, location.origin);
            if (!urls.has(u.pathname)) return;
            u.searchParams.set('r', stamp);
            img.src = u.pathname + u.search;
        });
    }

    function progress(st) {
        const label = { scan: 'Buscando portadas', apply: 'Cambiando portadas', undo: 'Deshaciendo' }[st.kind] || 'Trabajando';
        const pct = st.total ? Math.round(st.done * 100 / st.total) : 0;
        body().innerHTML = `
            <p class="text-sm font-bold text-white">${label}… ${st.done} de ${st.total}</p>
            <div class="h-1.5 my-3 rounded-full bg-white/10 overflow-hidden"><div class="h-full bg-emerald-500 transition-all" style="width:${pct}%"></div></div>
            <p class="text-xs text-zinc-400 truncate">${escapeHtml(st.current || '')}</p>
            <p class="text-xs text-zinc-400 mt-1">${st.kind === 'scan' ? `${portadas(st.found)} por corregir hasta ahora. Todavía no se cambia nada.` : 'Puedes cerrar esta ventana: sigue en el servidor.'}</p>
            <div class="flex justify-end mt-5"><button type="button" data-do="stop" class="${QUIET}" ${st.cancel_requested ? 'disabled' : ''}>${st.cancel_requested ? 'Deteniendo…' : 'Detener'}</button></div>`;
    }

    function start(st) {
        body().innerHTML = `
            <p class="text-sm text-zinc-300 leading-relaxed">Kraken compara cada canción con su portada oficial en Deezer e iTunes. Solo propone una si coinciden el artista y el título, y no cambia nada hasta que tú lo confirmes.</p>
            <div class="grid gap-2 mt-4">
                <button type="button" data-do="scan-all" class="text-left p-4 rounded-xl bg-white/5 hover:bg-white/10 transition"><b class="block text-sm text-white">Revisar todas las canciones</b><span class="text-xs text-zinc-400">También encuentra las recortadas de YouTube. Puede tardar horas en una biblioteca grande.</span></button>
                <button type="button" data-do="scan-broken" class="text-left p-4 rounded-xl bg-white/5 hover:bg-white/10 transition"><b class="block text-sm text-white">Solo las que no tienen o son anchas</b><span class="text-xs text-zinc-400">Más rápido, pero no ve las que ya se recortaron en cuadrado.</span></button>
            </div>
            ${st.can_undo ? `<button type="button" data-do="undo" class="mt-4 text-sm font-semibold text-emerald-400 hover:text-emerald-300"><i class="fa-solid fa-rotate-left mr-2"></i>Deshacer el último cambio de portadas</button>` : ''}`;
    }

    function card(it) {
        const on = picked.has(it.path);
        return `<label class="flex items-center gap-3 py-3 cursor-pointer">
            <input type="checkbox" data-path="${escapeHtml(it.path)}" ${on ? 'checked' : ''} class="w-5 h-5 shrink-0 accent-emerald-500">
            <img src="${escapeHtml(urlOf(it.path))}?size=hd" alt="Portada actual" loading="lazy" class="w-16 h-16 sm:w-20 sm:h-20 rounded-lg object-cover bg-zinc-800 shrink-0" onerror="this.onerror=null;this.src='/static/default_cover.jpg'">
            <i class="fa-solid fa-arrow-right text-zinc-500 text-xs shrink-0"></i>
            <img src="${escapeHtml(it.preview)}" alt="Portada nueva" loading="lazy" referrerpolicy="no-referrer" class="w-16 h-16 sm:w-20 sm:h-20 rounded-lg object-cover bg-zinc-800 shrink-0">
            <span class="min-w-0"><b class="block text-sm text-white truncate">${escapeHtml(it.title)}</b><span class="block text-xs text-zinc-400 truncate">${escapeHtml(it.artist)}</span><span class="block text-xs text-zinc-500 truncate">${escapeHtml(it.album)} · ${escapeHtml(it.source)}</span></span>
        </label>`;
    }

    function review(st) {
        const missing = st.missing || [];
        const list = chosen ? items : inGroup(group);
        const note = st.message ? `<p class="text-xs text-amber-300 mb-3">${escapeHtml(st.message)}</p>` : '';
        const lost = missing.length ? `<details class="mt-3 text-xs text-zinc-400"><summary class="cursor-pointer">Sin una coincidencia segura: ${songs(missing.length)}</summary><p class="mt-2">Ponles portada a mano desde Editar.</p><ul class="mt-2 space-y-1 max-h-40 overflow-y-auto custom-scroll">${missing.slice(0, 500).map(m => `<li class="truncate">${escapeHtml(`${m.artist} - ${m.title}`)}</li>`).join('')}</ul></details>` : '';
        if (!items.length) {
            body().innerHTML = `${note}<p class="text-sm text-zinc-300">${missing.length ? 'No encontré una portada segura para cambiar.' : 'No hay portadas que corregir.'}</p>${lost}
                <div class="flex justify-end mt-5"><button type="button" data-do="home" class="${QUIET}">Volver</button></div>`;
            return;
        }
        const all = list.length > 0 && list.every(i => picked.has(i.path));
        body().innerHTML = `${note}
            ${chosen ? '' : `<div class="flex gap-2 mb-2">${GROUPS.map(([g, name]) => `<button type="button" data-group="${g}" aria-pressed="${g === group}" class="px-3 py-2 rounded-full text-xs font-bold ${g === group ? 'bg-emerald-600 text-white' : 'bg-white/5 text-zinc-300'}">${name} · ${inGroup(g).length}</button>`).join('')}</div>`}
            <button type="button" data-do="all" class="py-2 text-xs font-bold text-emerald-400">${all ? 'Desmarcar todas' : 'Marcar todas'}</button>
            <div class="divide-y divide-white/5">${list.slice(0, shown).map(card).join('') || '<p class="py-4 text-sm text-zinc-400">Nada en este grupo.</p>'}</div>
            ${list.length > shown ? `<button type="button" data-do="more" class="w-full mt-2 ${QUIET}">Ver más (${list.length - shown})</button>` : ''}
            ${lost}
            <div class="sticky -bottom-5 -mx-5 -mb-5 mt-4 px-5 py-3 bg-[#0c0e13] border-t border-white/10 flex items-center justify-between gap-2">
                <button type="button" data-do="home" class="${QUIET}">Volver</button>
                <button type="button" data-do="apply" class="${PRIMARY}" ${picked.size ? '' : 'disabled'}>Cambiar ${portadas(picked.size)}</button>
            </div>`;
    }

    async function results() {
        const st = await call('/api/covers/status?list=1');
        items = st.items || [];
        // Lo dudoso (portada cuadrada pero distinta) lo marca la persona, salvo que haya elegido ella las canciones
        picked = new Set(items.filter(i => chosen || i.kind !== 'square').map(i => i.path));
        group = inGroup('broken').length ? 'broken' : 'square';
        shown = PAGE;
        if (dlg) review(st);
    }

    async function finished(st) {
        if (st.kind === 'scan') return results();
        const done = `${portadas(st.changed)} ${st.kind === 'undo' ? (st.changed === 1 ? 'restaurada' : 'restauradas') : (st.changed === 1 ? 'cambiada' : 'cambiadas')}`;
        showToast(done + (st.failed ? ` · ${st.failed} con error` : ''), st.failed ? 'warning' : 'success');
        await refreshCovers(touched.length ? touched : [...document.querySelectorAll('img[src*="/caratula/"]')].map(i => decodeURIComponent(new URL(i.src).pathname.slice(10))));
        if (!dlg) return;
        body().innerHTML = `<p class="text-sm font-bold text-white">${done}</p>
            <p class="text-xs text-zinc-400 mt-1">${st.kind === 'undo' ? 'Volvieron a quedar como estaban.' : 'Se guardaron dentro de cada canción. Kraken conserva las anteriores por si quieres volver.'}${st.failed ? ` ${st.failed} no se pudieron escribir.` : ''}</p>
            <div class="flex justify-end gap-2 mt-5">${st.kind === 'apply' ? `<button type="button" data-do="undo" class="${QUIET}">Deshacer</button>` : ''}<button type="button" data-do="close" class="${PRIMARY}">Listo</button></div>`;
    }

    function watch() {
        stop();
        const tick = async () => {
            try {
                const st = await call('/api/covers/status');
                if (st.active) { if (dlg) progress(st); else if (st.kind === 'scan') stop(); return; }
                stop();
                await finished(st);
            } catch (e) { say(e.message); }
        };
        timer = setInterval(tick, 1000);
        tick();
    }

    async function act(what) {
        say('');
        if (what === 'close') return dlg.close();
        if (what === 'stop') return call('/api/covers/stop', {});
        if (what === 'more') { shown += PAGE; return review(await call('/api/covers/status?list=1')); }
        if (what === 'all') {
            const list = chosen ? items : inGroup(group), all = list.every(i => picked.has(i.path));
            list.forEach(i => all ? picked.delete(i.path) : picked.add(i.path));
            return review(await call('/api/covers/status?list=1'));
        }
        if (what === 'home') { chosen = null; return start(await call('/api/covers/status')); }
        if (what === 'apply') { touched = [...picked]; await call('/api/covers/apply', { paths: touched }); }
        else if (what === 'undo') await call('/api/covers/undo', {});
        else if (what === 'scan-all' || what === 'scan-broken') { chosen = null; await call('/api/covers/scan', { only_broken: what === 'scan-broken' }); }
        watch();
    }

    /** `krkFixCovers(paths)` Revisa esas canciones; sin rutas, abre la revisión de toda la biblioteca. */
    window.krkFixCovers = async function (paths) {
        if (typeof ensureAdmin === 'function' && !ensureAdmin()) return;
        chosen = paths && paths.length ? paths : null;
        touched = [];
        dlg = window.krkDialog('cover-fixer', `
            <div class="flex items-center justify-between gap-3 mb-4">
                <h3 class="text-lg font-bold text-white">Corregir portadas</h3>
                <button type="button" data-close aria-label="Cerrar" class="w-9 h-9 shrink-0 rounded-full bg-white/5 hover:bg-white/10 text-zinc-300"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <div data-body><p class="text-sm text-zinc-400">Cargando…</p></div>
            <p data-error role="alert" class="text-sm text-red-400 mt-3"></p>`, () => { dlg = null; });
        dlg.box.classList.replace('max-w-md', 'max-w-xl');
        dlg.box.addEventListener('click', async e => {
            const btn = e.target.closest('[data-do],[data-group]');
            if (!btn) return;
            try {
                if (btn.dataset.group) { group = btn.dataset.group; shown = PAGE; review(await call('/api/covers/status?list=1')); }
                else await act(btn.dataset.do);
            } catch (err) { say(err.message); }
        });
        dlg.box.addEventListener('change', e => {
            const path = e.target.dataset.path;
            if (!path) return;
            if (e.target.checked) picked.add(path); else picked.delete(path);
            const go = dlg.box.querySelector('[data-do="apply"]');
            go.disabled = !picked.size;
            go.textContent = `Cambiar ${portadas(picked.size)}`;
        });
        try {
            const st = await call('/api/covers/status');
            if (st.active) return watch();
            if (chosen) { await call('/api/covers/scan', { paths: chosen }); return watch(); }
            if (st.found) return results();
            start(st);
        } catch (e) { body().innerHTML = ''; say(e.message); }
    };
})();
