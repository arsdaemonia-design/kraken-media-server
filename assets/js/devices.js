/**
 * ============================================================================
 * KRAKEN MEDIA SERVER — devices.js
 * Lista fija de dispositivos de la cuenta y control remoto: una sola pantalla para video y música,
 * con confirmación de que el aparato recibió cada orden.
 * ============================================================================
 */

window._krkDevices = window._krkDevices || { devices: [], people: [], is_admin: false };

function _krkNormPath(p) { return String(p || '').replace(/\\/g, '/'); }
function _krkIsRoku(d) { return /roku/i.test(`${d?.device_name || ''} ${d?.default_name || ''} ${d?.session_id || d?.id || ''}`); }
function _krkDeviceIcon(d) {
    const type = d?.type || d?.device_type || '';
    const name = `${d?.default_name || ''} ${d?.name || ''} ${d?.device_name || ''}`;
    if (type === 'tv' || type === 'roku' || /\btv\b|roku/i.test(name)) return 'fa-tv';
    if (type === 'tablet' || /ipad|tablet/i.test(name)) return 'fa-tablet-screen-button';
    if (type === 'mobile' || /iphone|android|m[oó]vil/i.test(name)) return 'fa-mobile-screen';
    return 'fa-laptop';
}
function _krkIsVideoState(d) {
    return d?.media_type === 'video' || /\.(mp4|mkv|avi|webm|m4v|mov)$/i.test(d?.path || '');
}
function _krkHasMedia(d) { return Boolean(d?.path && d?.song && d.song !== 'Reproductor'); }
function _krkAgo(ts, now) {
    const s = Math.max(0, now - Number(ts || 0));
    if (s < 90) return 'hace un momento';
    if (s < 3600) return `hace ${Math.round(s / 60)} min`;
    if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
    const d = Math.round(s / 86400);
    return d === 1 ? 'ayer' : `hace ${d} días`;
}
/** Nombre corto del aparato: el que le puso el usuario, si lo hay. */
function krkDeviceName(target) {
    const sid = target?.session_id || target?.id;
    const saved = window._krkDevices.devices.find(d => d.id === sid)
        || (window._krkDevices.people || []).flatMap(p => p.devices).find(d => d.id === sid);
    return saved?.name || target?.device_name || target?.name || 'Dispositivo';
}
function _krkLiveUser(sid) { return (LAST_USERS_DATA || []).find(u => u && u.session_id === sid) || null; }

async function krkRefreshDevices() {
    const res = await fetch('/api/devices?sid=' + encodeURIComponent(MY_SESSION_ID));
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) throw new Error(data.error || 'No se pudo leer la lista');
    window._krkDevices = data;
    return data;
}

// ---------------------------------------------------------------------------
// Confirmación de entrega
// ---------------------------------------------------------------------------
let _krkReceiptSeq = 0;
let _krkLastNoReplyToast = 0;
const _KRK_NOT_TRACKED = /^(party_|watch_party_|msg_|emoji_|recommend_|invite_|admin_|auth_|force_)/;

function _krkRemoteBadge(text, tone = 'ok') {
    const el = document.getElementById('cine-remote-status-badge');
    if (!el) return;
    el.textContent = text;
    el.className = 'text-[11px] font-medium ' + ({ ok: 'text-emerald-400', wait: 'text-zinc-400', bad: 'text-amber-400' })[tone];
}

/** Pregunta al servidor si el aparato ya recogió la orden. Solo se sigue la última: es la que importa en pantalla. */
window.krkTrackReceipt = async function (id, sid, action) {
    if (!id || _KRK_NOT_TRACKED.test(action || '')) return;
    const seq = ++_krkReceiptSeq;
    const started = Date.now();
    _krkRemoteBadge('Enviando…', 'wait');
    while (Date.now() - started < 12000) {
        await new Promise(r => setTimeout(r, Date.now() - started < 3000 ? 350 : 900));
        if (seq !== _krkReceiptSeq) return;
        try {
            const data = await (await fetch('/api/control/receipt?id=' + encodeURIComponent(id))).json();
            if (seq !== _krkReceiptSeq) return;
            if (data.received) {
                _krkRemoteBadge('Recibido');
                setTimeout(() => { if (seq === _krkReceiptSeq) _krkRemoteBadge('Conectado'); }, 1800);
                setTimeout(() => window.pushKrakenStatusNow?.(), 700);
                return;
            }
        } catch (_) {}
    }
    _krkRemoteBadge('No respondió', 'bad');
    if (Date.now() - _krkLastNoReplyToast > 10000) {
        _krkLastNoReplyToast = Date.now();
        showToast(`${krkDeviceName(_krkLiveUser(sid) || { session_id: sid })} no respondió. Comprueba que Kraken siga abierto ahí.`, 'warning');
    }
};

/** Las canciones que siguen en la cola, para que el otro aparato no se quede callado al terminar la primera. */
function _krkFollowingTracks(file) {
    const i = playerQueue.findIndex(t => t && t.path === file.path);
    if (i < 0) return [];
    return playerQueue.slice(i + 1, i + 61).filter(t => t && t.type !== 'video' && t.path)
        .map(t => ({ id: t.id || -1, path: t.path, title: t.title || '', artist: t.artist || '' }));
}

function _krkFollowingVideos() {
    return playerQueue.slice(currentTrackIndex + 1, currentTrackIndex + 31).filter(t => t && t.type === 'video' && t.path)
        .map(t => ({ id: t.id || -1, path: t.path, title: t.title || '' }));
}

/** El minuto viaja dentro de la orden; si el aparato tiene una versión vieja que lo ignora, se le manda el salto. */
function _krkEnsureStartedAt(sid, path, seconds) {
    if (!(seconds > 20)) return;
    let tries = 0;
    clearInterval(window._krkStartCheck);
    window._krkStartCheck = setInterval(() => {
        const u = _krkLiveUser(sid);
        if (++tries > 20 || (u && u.path && tries > 4 && _krkNormPath(u.path) !== _krkNormPath(path))) return clearInterval(window._krkStartCheck);
        if (!u || _krkNormPath(u.path) !== _krkNormPath(path) || Number(u.time || 0) < 1) return;
        clearInterval(window._krkStartCheck);
        if (Number(u.time) < seconds - 20) sendCommand(sid, 'seek_to_' + Math.floor(seconds), { silent: true });
    }, 1500);
}

// ---------------------------------------------------------------------------
// Barra de música: adopta lo que suena en el aparato que se controla
// ---------------------------------------------------------------------------
const _krkMirror = { sid: '', path: '', local: null, pending: null, queueRev: '', fetching: false, modes: {} };

/** Segundo, duración y estado de lo que muestra la barra: suene aquí o en el otro aparato. */
window.krkPlaybackClock = function () {
    const r = _getActiveRemoteTarget();
    if (r) return { cur: Number(r.time) || 0, dur: Number(r.duration) || 0, playing: Boolean(r.is_playing) };
    const a = typeof audioElement !== 'undefined' ? audioElement : null;
    return { cur: a?.currentTime || 0, dur: Number.isFinite(a?.duration) ? a.duration : 0, playing: Boolean(a && !a.paused) };
};

window.krkSeekPlayback = function (sec) {
    const s = Math.max(0, Number(sec) || 0);
    if (_getActiveRemoteTarget()) return sendRemoteSeek(s);
    if (audioElement) audioElement.currentTime = s;
};

/** Aleatorio, repetir y silencio del otro aparato. Las TVs no los informan: se recuerda lo pulsado aquí. */
window.krkRemoteModes = function (target) {
    const mine = _krkMirror.modes[target.session_id];
    const reported = Boolean(target.loop);
    if (mine && (!reported || Date.now() - mine.at < 3500)) return mine;
    return { shuffle: target.shuffle === 'true', loop: target.loop || 'off', muted: target.muted === 'true' };
};
window.krkSetRemoteMode = function (target, patch) {
    _krkMirror.modes[target.session_id] = { ...krkRemoteModes(target), ...patch, at: Date.now() };
};

/** Corrige lo que llega del servidor: es de hace un par de segundos y puede ignorar la última orden enviada. */
function krkAdoptRemoteState(target) {
    if (!target || target._adopted) return target;
    target._adopted = true;
    if (target.is_playing) target.time = Number(target.time || 0) + Math.min(10, Number(target.age || 0));
    const p = _krkMirror.pending;
    if (p && p.sid === target.session_id) {
        if (_krkNormPath(p.state.path) === _krkNormPath(target.path) || Date.now() - p.at > 8000) _krkMirror.pending = null;
        else Object.assign(target, p.state, { time: p.state.time + (Date.now() - p.at) / 1000 });
    }
    const since = Date.now() - (window._lastRemoteSeekAt || 0);
    if (since < 4500 && window._lastRemoteSeekSid === target.session_id && window._lastRemoteSeekPath === _krkNormPath(target.path)) {
        target.time = window._lastRemoteSeekTargetTime + (target.is_playing ? since / 1000 : 0);
    }
    return target;
}

/** Aparta la cola de este equipo mientras se controla otro. */
function krkBeginMirror(sid) {
    if (_krkMirror.sid === sid) return;
    if (!_krkMirror.sid) {
        _krkMirror.local = {
            queue: playerQueue, index: currentTrackIndex, track: window._currentAudioTrackObj || null,
            bar: !document.getElementById('player-bar')?.classList.contains('hidden'),
        };
    }
    Object.assign(_krkMirror, { sid, path: '', queueRev: '' });
    syncPlayerUI();
}

/** Al soltar el control, la barra vuelve a lo de este equipo. */
function krkEndMirror() {
    if (!_krkMirror.sid) return;
    const local = _krkMirror.local;
    Object.assign(_krkMirror, { sid: '', path: '', local: null, pending: null, queueRev: '' });
    playerQueue = local.queue;
    currentTrackIndex = local.index;
    window._currentAudioTrackObj = local.track;
    const cur = playerQueue[currentTrackIndex] || local.track;
    const show = Boolean(local.bar && cur && cur.type !== 'video');
    const bar = document.getElementById('player-bar');
    bar?.classList.toggle('hidden', !show);
    bar?.classList.toggle('flex', show);
    document.body.classList.toggle('player-active', show);
    if (show) {
        actualizarInterfazPlayer(cur);
        _krkPaintClock();
        updatePlayIcons(krkPlaybackClock().playing);
        window.loadLiveBarLyrics?.(cur);
        syncFullscreenPlayerMetadata(cur);
    } else {
        closeFullScreenPlayer(true);
    }
    updateQueueUI();
    syncPlayerUI();
}

function _krkPaintClock() {
    const { cur, dur } = krkPlaybackClock();
    ['prog-bar', 'prog-bar-desktop', 'fp-prog'].forEach(id => {
        const el = document.getElementById(id);
        if (el) { el.max = dur || 100; el.value = cur; }
    });
    _paintFpRanges();
    ['time-current', 'time-current-desktop', 'fp-time-current'].forEach(id => { const el = document.getElementById(id); if (el) el.innerText = formatTimeShort(cur); });
    ['time-total', 'time-total-desktop', 'fp-time-total'].forEach(id => { const el = document.getElementById(id); if (el) el.innerText = formatTimeShort(dur); });
    const mini = document.getElementById('mobile-mini-prog-fill');
    if (mini) mini.style.width = `${dur > 0 ? Math.min(100, cur / dur * 100).toFixed(2) : 0}%`;
}

/** Cambió la canción en el otro aparato: título, carátula, corazón, letra y cola pasan a ser los suyos. */
function krkMirrorTrack(target) {
    krkBeginMirror(target.session_id);
    const path = _krkNormPath(target.path);
    if (!path) return;
    if (target.queue_rev && target.queue_rev !== _krkMirror.queueRev) _krkFetchRemoteQueue(target.session_id, target.queue_rev);
    if (path === _krkMirror.path) return;
    _krkMirror.path = path;
    let i = playerQueue.findIndex(t => t && _krkNormPath(t.path) === path);
    if (i < 0) {
        playerQueue = [_krkRemoteFile(path) || { path: target.path, title: target.song, artist: target.artist || '', type: 'audio' }];
        i = 0;
    }
    currentTrackIndex = i;
    const track = playerQueue[i];
    window._currentAudioTrackObj = track;
    actualizarInterfazPlayer(track);
    document.body.classList.add('player-active');
    window.loadLiveBarLyrics?.(track);
    syncFullscreenPlayerMetadata(track);
    refreshLyricsPanel(track);
    updateQueueUI();
}

async function _krkFetchRemoteQueue(sid, rev) {
    if (_krkMirror.fetching) return;
    _krkMirror.fetching = true;
    try {
        const data = await (await fetch('/api/devices/queue?sid=' + encodeURIComponent(sid))).json();
        const items = (data.items || []).map(t => _krkRemoteFile(t.path) || { ...t, type: 'audio' });
        const i = items.findIndex(t => _krkNormPath(t.path) === _krkMirror.path);
        // Si aún no trae la canción que suena, la cola es de antes: se vuelve a pedir en el próximo aviso.
        if (_krkMirror.sid !== sid || i < 0) return;
        _krkMirror.queueRev = rev;
        playerQueue = items;
        currentTrackIndex = i;
        window._currentAudioTrackObj = items[i];
        updateQueueUI();
        syncFullscreenPlayerMetadata(items[i]);
    } catch (_) {
    } finally {
        _krkMirror.fetching = false;
    }
}

/** El aparato controlado comparte su cola, y solo cuando cambia. */
let _krkSentQueueRev = '';
function krkPublishQueue(isControlled) {
    if (!isControlled) { _krkSentQueueRev = ''; return; }
    if (_getActiveRemoteTarget() || currentTrackIndex < 0 || !playerQueue.length) return;
    const from = Math.max(0, currentTrackIndex - 20);
    const items = playerQueue.slice(from, from + 100).filter(t => t && t.path && t.type !== 'video')
        .map(t => ({ path: t.path, title: t.title || '', artist: t.artist || '' }));
    let h = 0;
    for (const ch of items.map(t => t.path).join('|')) h = (h * 31 + ch.charCodeAt(0)) | 0;
    const rev = `${items.length}_${h}`;
    if (!items.length || rev === _krkSentQueueRev) return;
    _krkSentQueueRev = rev;
    fetch('/api/devices/queue', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sid: MY_SESSION_ID, rev, items }),
    }).then(r => { if (!r.ok) _krkSentQueueRev = ''; }).catch(() => { _krkSentQueueRev = ''; });
}

// ---------------------------------------------------------------------------
// Lista de dispositivos
// ---------------------------------------------------------------------------
function _krkDeviceControls(d) {
    if (!d.online && !d.is_this) return '';
    const live = d.now || {};
    const btn = (act, icon, name) => `<button type="button" data-act="${act}" title="${name}" class="w-9 h-9 rounded-xl bg-white/5 hover:bg-white/15 text-zinc-200 flex items-center justify-center shrink-0"><i class="fa-solid ${icon} text-xs"></i></button>`;
    const buttons = !d.is_this && _krkHasMedia(live)
        ? btn(live.is_playing ? 'pause' : 'play', live.is_playing ? 'fa-pause' : 'fa-play', live.is_playing ? 'Pausar' : 'Reproducir') + btn('next', 'fa-forward-step', 'Siguiente')
        : '';
    // Roku no deja cambiar el volumen de la TV desde una app.
    if (_krkIsRoku(d)) return buttons ? `<div class="flex gap-2 mt-2.5">${buttons}</div>` : '';
    const recent = window._krkPendingVolSid === d.id && Date.now() - (window._lastRemoteVolAt || 0) < 5000;
    const vol = d.is_this ? _getLocalAudioVolume() : (recent ? window._krkPendingVolVal : Number(live.volume ?? 1));
    const key = String(d.id).replace(/\W/g, '');
    return `<div class="flex items-center gap-2 mt-2.5">${buttons}<div class="flex-1 min-w-0">${buildVolumeControlHtml(d.is_this ? 'local' : d.id, vol, 'krk-vp-' + key, 'krk-vs-' + key, true)}</div></div>`;
}

function _krkDeviceRow(d, now, targetSid, isOther) {
    const on = d.is_this ? !targetSid : targetSid === d.id;
    const live = d.now || {};
    let status;
    if (d.is_this) status = on ? 'Se reproduce aquí' : 'Traer la reproducción aquí';
    else if (!d.online) status = `Apagado · ${_krkAgo(d.last_seen, now)}`;
    else if (_krkHasMedia(live)) status = `${live.is_playing ? 'Reproduciendo' : 'En pausa'}: ${live.song}`;
    else status = 'Encendido';
    const editable = !isOther;
    return `
    <div data-dev-id="${_krkEsc(d.id)}" data-online="${d.online || d.is_this ? 1 : 0}"
        class="krk-dev-row p-3 rounded-2xl mb-2 border transition ${on ? 'bg-emerald-500/10 border-emerald-500/40' : 'bg-white/5 border-white/5'} ${d.online || d.is_this ? '' : 'opacity-60'}">
      <div class="krk-dev-main flex items-center gap-3">
        <button type="button" data-act="pick" class="flex items-center gap-3 min-w-0 flex-1 text-left">
            <span class="w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${on ? 'bg-emerald-500 text-black' : 'bg-white/10 text-zinc-300'}">
                <i class="fa-solid ${_krkDeviceIcon(d)} text-base"></i>
            </span>
            <span class="min-w-0">
                <span class="block text-sm font-bold text-white truncate">${_krkEsc(d.name)}${d.is_this ? ' <span class="font-medium text-zinc-400">(este)</span>' : ''}</span>
                <span class="block text-xs truncate ${on ? 'text-emerald-400' : 'text-zinc-400'}">${_krkEsc(status)}</span>
            </span>
        </button>
        ${editable ? `<button type="button" data-act="edit" title="Cambiar nombre" class="w-9 h-9 rounded-xl bg-white/5 hover:bg-white/15 text-zinc-300 flex items-center justify-center shrink-0"><i class="fa-solid fa-pen text-xs"></i></button>` : ''}
        ${editable && !d.online && !d.is_this ? `<button type="button" data-act="forget" title="Quitar de la lista" class="w-9 h-9 rounded-xl bg-white/5 hover:bg-red-500/25 text-zinc-300 flex items-center justify-center shrink-0"><i class="fa-solid fa-trash text-xs"></i></button>` : ''}
      </div>
      ${_krkDeviceControls(d)}
    </div>`;
}

/** Dispositivos conectados de otra persona. El servidor solo se los manda al administrador. */
function krkPersonDevicesHtml(sids) {
    const devs = (window._krkDevices.people || []).flatMap(p => p.devices).filter(d => sids.includes(d.id));
    const target = _getActiveRemoteTarget();
    return devs.map(d => _krkDeviceRow(d, window._krkDevices.now, target?.session_id || '', true)).join('');
}

function _krkRenderDeviceList() {
    const box = document.getElementById('krk-dev-list');
    // Mientras se escribe un nombre o se mueve el volumen no se redibuja: se perdería lo que se está haciendo.
    if (!box || box.querySelector('input[type="text"]') || window._isDraggingConnectVol) return;
    const data = window._krkDevices;
    const target = window.KRAKEN_PLAYBACK_TARGET || window.KRAKEN_CONTROL_TARGET;
    const targetSid = target?.session_id && target.session_id !== MY_SESSION_ID ? target.session_id : '';
    let list = data.devices || [];
    if (!list.some(d => d.is_this)) {
        list = [{ id: MY_SESSION_ID, name: getKrakenDeviceName(), type: detectKrakenDeviceType(), is_this: true, online: true, unsaved: true }, ...list];
    }
    let html = list.map(d => _krkDeviceRow(d, data.now, targetSid, d.unsaved)).join('');
    if (list.length === 1) {
        html += `<p class="text-xs text-zinc-400 text-center px-4 py-3 leading-relaxed">Abre Kraken en tu TV o teléfono con esta misma cuenta y aparecerá aquí. Después se queda en la lista aunque esté apagado.</p>`;
    }
    box.innerHTML = html;
}

async function _krkReloadDeviceList() {
    try {
        await krkRefreshDevices();
        _krkRenderDeviceList();
    } catch (e) {
        const box = document.getElementById('krk-dev-list');
        if (box && !box.querySelector('.krk-dev-row')) box.innerHTML = `<p class="text-xs text-amber-300 text-center py-6">${_krkEsc(e.message)}</p>`;
    }
}

async function _krkPostDevice(url, body) {
    const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const data = await res.json().catch(() => ({}));
    if (!data.ok) showToast(data.error || 'No se pudo guardar', 'error');
    return Boolean(data.ok);
}

function _krkEditDeviceName(row, id) {
    const dev = window._krkDevices.devices.find(d => d.id === id);
    if (!dev) return;
    row.querySelector('.krk-dev-main').innerHTML = `
        <input type="text" maxlength="40" value="${_krkEsc(dev.custom_name || dev.name)}" placeholder="${_krkEsc(dev.default_name || 'Nombre')}"
            class="flex-1 min-w-0 bg-black/50 border border-emerald-500/50 rounded-xl px-3 py-2.5 text-sm text-white outline-none">
        <button type="button" data-act="save" class="px-3.5 h-10 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-bold shrink-0">Guardar</button>
        <button type="button" data-act="cancel" title="Cancelar" class="w-9 h-9 rounded-xl bg-white/5 text-zinc-300 shrink-0"><i class="fa-solid fa-xmark text-xs"></i></button>`;
    const input = row.querySelector('input');
    const done = async (save) => {
        if (save && !(await _krkPostDevice('/api/devices/rename', { id, name: input.value }))) return;
        input.remove();
        _krkReloadDeviceList();
    };
    input.onkeydown = e => {
        e.stopPropagation();
        if (e.key === 'Enter') done(true);
        if (e.key === 'Escape') done(false);
    };
    row.querySelector('[data-act="save"]').onclick = e => { e.stopPropagation(); done(true); };
    row.querySelector('[data-act="cancel"]').onclick = e => { e.stopPropagation(); done(false); };
    input.focus();
    input.select();
}

/** Botones de una fila de dispositivo, esté en el Radar o en la ficha de otra persona. */
async function krkDeviceListClick(e) {
    const btn = e.target.closest('.krk-dev-row [data-act]');
    if (!btn) return;
    const row = btn.closest('.krk-dev-row');
    const id = row.dataset.devId;
    const act = btn.dataset.act;
    if (act === 'edit') return _krkEditDeviceName(row, id);
    if (act === 'forget') {
        const dev = window._krkDevices.devices.find(d => d.id === id);
        if (confirm(`¿Quitar "${dev?.name || 'este dispositivo'}" de tu lista? Volverá a aparecer si abres Kraken en él.`)
            && await _krkPostDevice('/api/devices/forget', { id })) _krkReloadDeviceList();
        return;
    }
    if (act === 'play' || act === 'pause' || act === 'next') {
        if (await sendCommand(id, act, { silent: true })) setTimeout(_krkReloadDeviceList, 1500);
        return;
    }
    if (act === 'pick') {
        if (row.dataset.online !== '1') return showToast('Está apagado. Enciéndelo y abre Kraken para controlarlo.', 'info');
        selectConnectDevice(id);
    }
}

/** El botón de dispositivos del reproductor abre el Radar, donde está la lista. */
function showConnectModal() { showRadarActivityPanel(); }

/** Vincular una TV o Roku nueva con el código que muestra. */
function showLinkScreenModal() {
    const modalId = 'connect-devices-modal';
    document.getElementById(modalId)?.remove();
    document.getElementById('control-modal')?.remove();
    const modal = document.createElement('div');
    modal.id = modalId;
    modal.className = 'fixed inset-0 z-[9999] flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md animate-fade-in';
    modal.innerHTML = `
    <div class="bg-[#121212] border border-white/10 rounded-t-3xl sm:rounded-3xl w-full sm:max-w-md shadow-2xl overflow-hidden animate-slide-up max-h-[90vh] flex flex-col">
        <div class="flex items-center justify-between px-5 pt-5 pb-3">
            <h3 class="text-lg font-black text-white">Vincular una pantalla</h3>
            <button type="button" data-act="close" title="Cerrar" class="w-9 h-9 rounded-full bg-white/5 hover:bg-white/10 text-zinc-300"><i class="fa-solid fa-xmark text-sm"></i></button>
        </div>
        <div class="px-5 pb-5 flex-1 overflow-y-auto custom-scroll">
            <div>
                <label for="connect-tv-qr-code-input" class="block text-xs text-zinc-300 mb-3 leading-relaxed">Abre Kraken en la TV y escribe aquí el código que muestra, o escanea su QR con la cámara del teléfono.</label>
                <div class="flex gap-2">
                    <input id="connect-tv-qr-code-input" type="text" maxlength="6" placeholder="A7X9P2" autocomplete="off"
                        class="flex-1 min-w-0 bg-black/50 border border-white/15 focus:border-emerald-500 rounded-xl px-3 py-2.5 text-sm text-white font-mono tracking-widest uppercase outline-none">
                    <button type="button" data-act="approve" class="px-4 bg-white/10 hover:bg-emerald-500 hover:text-black text-white font-bold text-xs rounded-xl transition shrink-0">Vincular</button>
                </div>
                <div id="connect-tv-qr-status" class="text-[11px] text-zinc-400 mt-1.5 hidden"></div>
            </div>
        </div>
    </div>`;
    modal.onclick = e => {
        const btn = e.target.closest('[data-act]');
        if (e.target === modal || btn?.dataset.act === 'close') return modal.remove();
        if (btn?.dataset.act === 'approve') approveTvCodeFromModal();
    };
    modal.querySelector('#connect-tv-qr-code-input').onkeydown = e => { if (e.key === 'Enter') approveTvCodeFromModal(); };
    document.body.appendChild(modal);
    modal.querySelector('#connect-tv-qr-code-input').focus();
}
window.showConnectModal = showConnectModal;
window.showLinkScreenModal = showLinkScreenModal;

/** Pasa la reproducción a otro aparato (o la devuelve a este) y abre su control. */
function selectConnectDevice(targetSid) {
    ['radar-activity-modal', 'control-modal'].forEach(id => document.getElementById(id)?.remove());
    if (!targetSid || targetSid === 'local' || targetSid === MY_SESSION_ID) {
        const remote = getActiveRemotePlaybackTarget();
        if (remote && remote.session_id !== MY_SESSION_ID && remote.is_playing && _krkHasMedia(remote)) return krkContinueHere();
        clearPlaybackTarget(true);
        unlinkControlledDevice(true);
        _syncPartyHostIfActive();
        showToast('Se reproduce en este equipo', 'info');
        renderPlayerConnectIndicator();
        return;
    }
    const target = _krkLiveUser(targetSid);
    if (!target) {
        showToast('Ese dispositivo ya no está conectado', 'warning');
        return;
    }

    // Lo que esté sonando o viéndose aquí se va con su minuto exacto.
    const player = document.getElementById('view-player');
    const video = player && !player.classList.contains('hidden') ? window.currentVideoFile : null;
    const track = (typeof playerQueue !== 'undefined' && currentTrackIndex >= 0) ? playerQueue[currentTrackIndex] : null;
    const song = !video && track && audioElement && !audioElement.paused ? track : null;
    const media = video ? { ...video, type: 'video' } : song;
    const second = Math.floor(video ? _getLocalMovieTime() : (audioElement?.currentTime || 0));

    if (video && typeof exitVideoMode === 'function') exitVideoMode();
    if (song) {
        audioElement.pause();
        audioElement.removeAttribute('src');
        audioElement.load();
    }

    applyPlaybackTargetState(target);
    applyControlledTargetState(target);
    localStorage.setItem(KRAKEN_PLAYBACK_TARGET_KEY, targetSid);
    fetch('/device/control/link', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ controller_sid: MY_SESSION_ID, target_sid: targetSid })
    }).catch(() => {});
    _syncPartyHostIfActive();
    renderPlayerConnectIndicator();

    if (media) {
        Object.assign(target, { song: media.title, artist: media.artist || '', path: media.path, time: second, is_playing: true, media_type: video ? 'video' : 'audio', duration: media.duration || 0 });
        sendFileToControlledDevice(media, target, second);
    }
    if (media || _krkHasMedia(target)) showCineRemoteModal(media, target);
    else showToast(`Conectado a ${krkDeviceName(target)}. Lo que elijas se reproducirá ahí.`, 'success');
}
window.selectConnectDevice = selectConnectDevice;

// ---------------------------------------------------------------------------
// Control remoto
// ---------------------------------------------------------------------------
function _krkRemoteFile(path) {
    const clean = _krkNormPath(path);
    return clean ? (window.libData?.files || []).find(f => _krkNormPath(f.path) === clean) || null : null;
}

/** Capítulos de la misma temporada, en orden. Vacío si es una película suelta. */
function _krkRemoteEpisodes(path) {
    const file = _krkRemoteFile(path);
    if (!file || !/s\d{1,2}\s?e\d{1,3}|\d{1,2}x\d{2}|temporada|season|\/series?\//i.test(_krkNormPath(file.path))) return [];
    const list = window.libData.files.filter(f => f.type === 'video' && f.full_folder === file.full_folder);
    list.sort((a, b) => _krkNormPath(a.path).localeCompare(_krkNormPath(b.path), undefined, { numeric: true, sensitivity: 'base' }));
    return list.length > 1 ? list : [];
}

function _krkRemoteCover(file, target) {
    const path = _krkNormPath(file?.path || target?.path);
    if (file?.tmdb_poster) return /^https?:/.test(file.tmdb_poster) ? file.tmdb_poster : `/caratula/${encodeURIComponent(file.tmdb_poster)}`;
    if (file?.cover) return file.cover;
    return path ? `/caratula/${path.split('/').map(encodeURIComponent).join('/')}` : '/assets/kraken-512.png';
}

function _krkPlayOnRemote(file, startSec = 0) {
    const target = getActiveRemotePlaybackTarget();
    if (!target || !file) return;
    Object.assign(target, { song: file.title, artist: file.artist || file.folder || '', path: file.path, time: startSec, is_playing: true, duration: file.duration || 0, media_type: file.type === 'video' ? 'video' : 'audio' });
    sendFileToControlledDevice(file, target, startSec);
    showCineRemoteModal(file, target);
}

function _krkRemoteStep(step) {
    const target = getActiveRemotePlaybackTarget();
    if (!target) return;
    const eps = _krkIsVideoState(target) ? _krkRemoteEpisodes(target.path) : [];
    if (!eps.length) return void sendCommand(target.session_id, step > 0 ? 'next' : 'prev', { silent: true });
    const next = eps[eps.findIndex(f => _krkNormPath(f.path) === _krkNormPath(target.path)) + step];
    if (next) _krkPlayOnRemote(next);
    else showToast(step > 0 ? 'Es el último capítulo' : 'Es el primer capítulo', 'info');
}

function _krkShowRemoteEpisodes() {
    const target = getActiveRemotePlaybackTarget();
    const eps = _krkRemoteEpisodes(target?.path);
    document.getElementById('krk-remote-episodes')?.remove();
    const sheet = document.createElement('div');
    sheet.id = 'krk-remote-episodes';
    sheet.className = 'fixed inset-0 z-[10005] flex items-end sm:items-center justify-center bg-black/80 backdrop-blur-md animate-fade-in';
    sheet.innerHTML = `
        <div class="bg-[#141416] border border-white/10 rounded-t-3xl sm:rounded-3xl w-full sm:max-w-md p-5 max-h-[80vh] flex flex-col">
            <h3 class="text-base font-black text-white mb-3">Capítulos</h3>
            <div class="overflow-y-auto custom-scroll space-y-1.5">${eps.map((f, i) => {
                const on = _krkNormPath(f.path) === _krkNormPath(target.path);
                return `<button type="button" data-i="${i}" class="w-full text-left px-3.5 py-3 rounded-xl text-sm truncate ${on ? 'bg-emerald-500/15 text-emerald-300 font-bold' : 'bg-white/5 hover:bg-white/10 text-white'}">${_krkEsc(f.title)}</button>`;
            }).join('')}</div>
        </div>`;
    sheet.onclick = e => {
        const btn = e.target.closest('[data-i]');
        if (btn) _krkPlayOnRemote(eps[Number(btn.dataset.i)]);
        if (btn || e.target === sheet) sheet.remove();
    };
    document.body.appendChild(sheet);
    sheet.querySelector('.text-emerald-300')?.scrollIntoView({ block: 'center' });
}

/** Trae a este equipo lo que está en la otra pantalla, en el mismo segundo. */
function krkContinueHere() {
    const target = getActiveRemotePlaybackTarget();
    if (!target) return;
    if (_krkIsVideoState(target)) return switchToLocalVideo(target.path, target.song);
    const second = Math.floor(Number(target.time || 0));
    const path = _krkNormPath(target.path);
    const queue = playerQueue;
    const index = queue.findIndex(t => t && _krkNormPath(t.path) === path);
    sendCommand(target.session_id, 'pause', { silent: true });
    clearPlaybackTarget(true);
    unlinkControlledDevice(true);
    document.getElementById('cine-remote-modal')?.remove();
    renderPlayerConnectIndicator();
    if (!_krkRemoteFile(path)) return showToast('Esa canción no está en tu biblioteca', 'warning');
    if (index >= 0) {
        playerQueue = queue;
        currentTrackIndex = index;
        playTrack(queue[index]);
    } else playNow(path);
    krkSeekAudioWhenReady(second);
}
window.krkContinueHere = krkContinueHere;

/** Salta al segundo pedido en cuanto la canción recién puesta se pueda mover. */
window.krkSeekAudioWhenReady = function (second) {
    if (!(second > 1) || !audioElement) return;
    const go = () => { if (second < (audioElement.duration || Infinity) - 2) audioElement.currentTime = second; };
    if (audioElement.readyState >= 1 && audioElement.currentTime < 1) audioElement.addEventListener('playing', go, { once: true });
    else audioElement.addEventListener('loadedmetadata', go, { once: true });
};

function _krkRemoteButton(act, icon, label, id = '') {
    return `<button type="button" data-act="${act}" ${id ? `id="${id}"` : ''} class="flex items-center justify-center gap-2 bg-white/5 hover:bg-white/10 rounded-2xl py-3.5 px-3 text-sm text-zinc-100 font-medium transition">
        <i class="fa-solid ${icon} text-emerald-400"></i><span class="truncate">${label}</span></button>`;
}

/**
 * `showCineRemoteModal(video, target)`
 * Control de otra pantalla, igual para películas, capítulos y música.
 */
function showCineRemoteModal(video, target = null) {
    const t = target || getActiveRemotePlaybackTarget();
    document.getElementById('cine-remote-modal')?.remove();
    if (!t) {
        showToast('Primero elige un dispositivo', 'warning');
        return;
    }
    const path = _krkNormPath(video?.path || t.path);
    const file = video || _krkRemoteFile(path);
    const isVideo = file?.type ? file.type === 'video' : _krkIsVideoState(t);
    const title = (file?.title && file.title !== 'Sin título') ? file.title : (t.song && t.song !== 'Reproductor' ? t.song : 'Sin reproducción');
    const subtitle = isVideo ? '' : (file?.artist || t.artist || '');
    const cur = Math.max(0, Math.floor(Number(t.time || 0)));
    const total = resolveMediaDurationSeconds(t, file);
    const cover = _krkRemoteCover(file, t);
    const hasEpisodes = isVideo && _krkRemoteEpisodes(path).length > 0;
    const showSteps = !isVideo || hasEpisodes;

    window._activeCineRemoteData = { title, subtitle, path, coverUrl: cover, targetSid: t.session_id };
    window._cachedCineStreams = null;
    window._lastCineRemoteVideo = isVideo ? file : null;
    window.KRAKEN_PLAYBACK_TARGET = t;
    window.KRAKEN_CONTROL_TARGET = t;
    window._companionChatTargetSid = t.session_id;

    const modal = document.createElement('div');
    modal.id = 'cine-remote-modal';
    modal.dataset.path = path;
    modal.className = 'fixed inset-0 z-[10000] flex flex-col bg-[#07080c] text-white select-none animate-fade-in overflow-y-auto';
    const step = (act, icon, name) => `<button type="button" data-act="${act}" title="${name}" class="w-12 h-12 rounded-full hover:bg-white/10 text-white text-lg active:scale-95 transition"><i class="fa-solid ${icon}"></i></button>`;
    const jump = (act, icon, name) => `<button type="button" data-act="${act}" title="${name}" class="w-14 h-14 rounded-full bg-white/5 hover:bg-white/10 text-white active:scale-95 transition flex flex-col items-center justify-center"><i class="fa-solid ${icon} text-base"></i><span class="text-[10px] mt-0.5 text-zinc-300">10 s</span></button>`;
    modal.innerHTML = `
        <div class="w-full max-w-5xl mx-auto flex flex-col min-h-full p-4 sm:p-8">
            <div class="flex items-center justify-between gap-3">
                <button type="button" data-act="close" title="Cerrar" class="w-11 h-11 rounded-full bg-white/5 hover:bg-white/10 text-zinc-200 shrink-0"><i class="fa-solid fa-chevron-down"></i></button>
                <button type="button" data-act="devices" class="min-w-0 text-center">
                    <span class="flex items-center justify-center gap-2 text-sm font-bold text-white"><i class="fa-solid ${_krkDeviceIcon(t)} text-emerald-400"></i><span id="cine-remote-device" class="truncate">${_krkEsc(krkDeviceName(t))}</span><i class="fa-solid fa-angle-down text-xs text-zinc-400"></i></span>
                    <span id="cine-remote-status-badge" aria-live="polite" class="text-[11px] font-medium text-emerald-400">Conectado</span>
                </button>
                ${isVideo ? `<button type="button" data-act="chat" title="Chat" class="relative w-11 h-11 rounded-full bg-white/5 hover:bg-white/10 text-zinc-200 shrink-0"><i class="fa-solid fa-comments"></i><span id="krk-cine-chat-unread-badge" class="hidden absolute top-2 right-2 w-2 h-2 rounded-full bg-rose-500"></span></button>` : '<span class="w-11 shrink-0"></span>'}
            </div>

            <div class="flex-1 flex flex-col md:flex-row items-center justify-center gap-6 md:gap-14 py-5">
                <div class="flex flex-col items-center text-center w-full md:w-5/12 max-w-sm">
                    <img id="cine-remote-cover" src="${_krkEsc(cover)}" alt="" class="${isVideo ? 'w-40 sm:w-48 md:w-64 aspect-[2/3]' : 'w-60 md:w-72 aspect-square'} object-cover rounded-2xl shadow-2xl bg-zinc-900">
                    <h2 id="cine-remote-title" class="text-xl md:text-2xl font-black text-white mt-5 max-w-full line-clamp-2">${_krkEsc(title)}</h2>
                    <p id="cine-remote-subtitle" class="text-sm text-zinc-400 truncate max-w-full mt-1">${_krkEsc(subtitle)}</p>
                </div>
                <div class="w-full md:w-7/12 max-w-lg flex flex-col gap-6">
                    <div>
                        <input type="range" id="cine-remote-seek" aria-label="Avance" min="0" max="${total > 0 ? Math.max(total, cur) : Math.max(cur + 3600, 7200)}" value="${cur}" class="w-full h-2 bg-zinc-800 rounded-lg appearance-none cursor-pointer accent-emerald-500">
                        <div class="flex justify-between text-xs font-mono text-zinc-400 mt-2">
                            <span id="cine-remote-time-cur">${formatTimeShort(cur)}</span>
                            <span id="cine-remote-time-tot">${total > 0 ? formatTimeShort(total) : '--:--'}</span>
                        </div>
                    </div>
                    <div class="flex items-center justify-center gap-3 sm:gap-5">
                        ${showSteps ? step('prev', 'fa-backward-step', 'Anterior') : ''}
                        ${jump('back', 'fa-rotate-left', 'Retroceder 10 segundos')}
                        <button type="button" data-act="play" id="cine-remote-play-btn" title="Reproducir o pausar" class="w-20 h-20 rounded-full bg-emerald-500 hover:bg-emerald-400 text-black text-2xl active:scale-95 transition"><i class="fa-solid ${t.is_playing ? 'fa-pause' : 'fa-play'}"></i></button>
                        ${jump('fwd', 'fa-rotate-right', 'Adelantar 10 segundos')}
                        ${showSteps ? step('next', 'fa-forward-step', 'Siguiente') : ''}
                    </div>
                    ${_krkIsRoku(t) ? '' : `
                    <div class="flex items-center gap-3 px-1">
                        <i class="fa-solid fa-volume-low text-zinc-400 text-sm"></i>
                        <input type="range" id="cine-remote-vol" aria-label="Volumen" min="0" max="1" step="0.05" value="${Number.isFinite(Number(t.volume)) ? Number(t.volume) : 1}" class="flex-1 h-2 bg-zinc-800 rounded-lg appearance-none cursor-pointer accent-emerald-500">
                        <i class="fa-solid fa-volume-high text-zinc-400 text-sm"></i>
                    </div>`}
                    <div class="grid grid-cols-2 gap-2.5">
                        ${isVideo ? _krkRemoteButton('audio', 'fa-language', '<span id="cine-remote-audio-txt">Audio</span>') + _krkRemoteButton('subs', 'fa-closed-captioning', '<span id="cine-remote-sub-txt">Subtítulos</span>')
                            : _krkRemoteButton('shuffle', 'fa-shuffle', 'Aleatorio') + _krkRemoteButton('loop', 'fa-repeat', 'Repetir')}
                        ${hasEpisodes ? _krkRemoteButton('episodes', 'fa-list', 'Capítulos') : ''}
                        ${isVideo ? _krkRemoteButton('invite', 'fa-users', 'Ver con alguien') : ''}
                    </div>
                    <button type="button" data-act="here" class="w-full flex items-center justify-center gap-2 bg-emerald-500/15 hover:bg-emerald-500/25 rounded-2xl py-4 text-sm font-bold text-emerald-300 transition"><i class="fa-solid ${_krkDeviceIcon({ type: detectKrakenDeviceType() })}"></i>Seguir aquí</button>
                </div>
            </div>
        </div>`;
    modal.querySelector('#cine-remote-cover').onerror = function () { this.onerror = null; this.src = '/assets/kraken-512.png'; };
    const acts = {
        close: closeCineRemoteModal, devices: showConnectModal, chat: () => toggleWatchPartyChat(), play: toggleCineRemotePlay,
        back: () => cineRemoteSeekRel(-10), fwd: () => cineRemoteSeekRel(10), prev: () => _krkRemoteStep(-1), next: () => _krkRemoteStep(1),
        audio: openCineRemoteAudioSelector, subs: openCineRemoteSubtitleSelector, episodes: _krkShowRemoteEpisodes, invite: () => openWatchPartyInviteModal(),
        shuffle: toggleShuffle, loop: toggleLoop, here: krkContinueHere,
    };
    modal.onclick = e => acts[e.target.closest('[data-act]')?.dataset.act]?.();
    const seek = modal.querySelector('#cine-remote-seek');
    seek.onpointerdown = () => { window.isUserDraggingCineSeek = true; };
    seek.oninput = () => { modal.querySelector('#cine-remote-time-cur').innerText = formatTimeShort(seek.value); };
    seek.onchange = () => { sendRemoteSeek(seek.value); window.isUserDraggingCineSeek = false; };
    seek.onpointercancel = () => { window.isUserDraggingCineSeek = false; };
    const vol = modal.querySelector('#cine-remote-vol');
    if (vol) vol.oninput = () => sendRemoteVolume(vol.value);
    document.body.appendChild(modal);

    // Si el aparato se apaga o pierde la red, se dice en vez de dejar botones que no hacen nada.
    let missing = 0;
    const watch = setInterval(() => {
        if (!modal.isConnected) return clearInterval(watch);
        missing = _krkLiveUser(t.session_id) ? 0 : missing + 1;
        if (missing === 3) _krkRemoteBadge('Sin conexión', 'bad');
        else if (missing === 0 && document.getElementById('cine-remote-status-badge')?.textContent === 'Sin conexión') _krkRemoteBadge('Conectado');
    }, 2500);
}
window.showCineRemoteModal = showCineRemoteModal;

/** Refleja en el control lo que el aparato acaba de reportar. */
function updateCineRemoteLive(target) {
    const modal = document.getElementById('cine-remote-modal');
    if (!modal || !target) return;
    const livePath = _krkNormPath(target.path);
    if (livePath !== modal.dataset.path) {
        // Recién enviado: el aparato todavía informa lo que tenía antes.
        const sentRecently = window._krkLastSentPath && _krkNormPath(window._krkLastSentPath) === modal.dataset.path && Date.now() - (window._krkLastSentAt || 0) < 12000;
        if (sentRecently) return;
        // Cambió de título en el aparato (siguiente capítulo o canción): se rehace con sus propios botones y pistas.
        if (livePath) return showCineRemoteModal(_krkRemoteFile(livePath), target);
    }
    const $ = id => document.getElementById(id);
    const recentSeek = window._lastRemoteSeekAt && Date.now() - window._lastRemoteSeekAt < 4500 && typeof window._lastRemoteSeekTargetTime === 'number';
    const cur = recentSeek ? window._lastRemoteSeekTargetTime : Math.max(0, Math.floor(Number(target.time || 0)));
    const dur = resolveMediaDurationSeconds(target);
    if (!window.isUserDraggingCineSeek) {
        $('cine-remote-seek').max = dur > 0 ? Math.max(dur, cur) : Math.max(cur + 3600, 7200);
        $('cine-remote-seek').value = cur;
        $('cine-remote-time-cur').innerText = formatTimeShort(cur);
    }
    if (dur > 0) $('cine-remote-time-tot').innerText = formatTimeShort(dur);
    const recentPlay = window._lastRemotePlayAt && Date.now() - window._lastRemotePlayAt < 2500;
    const playing = recentPlay ? window._lastRemotePlayState : target.is_playing;
    const icon = $('cine-remote-play-btn')?.querySelector('i');
    if (icon) icon.className = 'fa-solid ' + (playing ? 'fa-pause' : 'fa-play');
    const vol = $('cine-remote-vol');
    if (vol && target.volume !== undefined && !(window._lastRemoteVolAt && Date.now() - window._lastRemoteVolAt < 2500)) vol.value = Number(target.volume) || 0;
}
window.updateCineRemoteLive = updateCineRemoteLive;
