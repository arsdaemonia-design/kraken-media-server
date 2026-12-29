import threading
import time as time_module
import shutil
import os
import queue
import uuid

progress_status = {
    "percent": "0%",
    "filename": "",
    "details": "Esperando...",
    "active": False,
    "current_index": -1,
    "completed_indices": [],
    "failed_indices": [],
    "failed_items": {},
    "failed": False,
    "cancelled": False,
    "completed_at": 0,
}
stop_download = False
SERVER_START_TIME = time_module.time()
LAST_ALEXA_COMMAND = {"action": None, "time": 0}
BIB_CACHE = None
BIB_CACHE_TIME = 0
MIXES_CACHE = []
RESCAN_IN_PROGRESS = False
RESCAN_LOCK = threading.Lock()
RESCAN_STATUS = {
    "active": False,
    "stage": "idle",
    "total": 0,
    "processed": 0,
    "percent": 0,
    "message": "",
    "start_time": 0
}
# Puesta al día de la biblioteca: pasos encadenados (ver /api/maintenance/run)
MAINTENANCE = {"active": False, "cancel_requested": False, "tasks": [], "index": 0, "task": "", "results": {}}
# Revisión de portadas de música (ver routes/covers.py)
COVER_JOB = {"active": False, "cancel_requested": False, "kind": "", "total": 0, "done": 0, "changed": 0, "failed": 0,
             "missing": [], "current": "", "message": ""}
GENRE_TAG_STATUS = {
    "active": False, "cancel_requested": False, "mode": None, "dry_run": False,
    "total_artists": 0, "processed_artists": 0, "total_files": 0,
    "files_updated": 0, "files_skipped": 0, "files_failed": 0,
    "current_artist": "", "by_source": {}, "sample_changes": [],
    "backup_path": None, "message": "", "percent": 0,
}
ACTIVE_USERS = {}
PENDING_COMMANDS = {}
EVENT_SUBSCRIBERS = {}
REMOTE_CONTROL_LINKS = {}
HLS_SESSIONS = {}
STREAM_TOKENS = {}
WATCH_PARTY_ROOMS = {}
WATCH_PARTY_GUEST_TOKENS = {}  # guest_token -> {room_id, room_code, sid, name, stream_token, created_at}
REVOKED_STREAM_KEYS = {}  # key -> expires_at timestamp (para corte forzado de Direct Play / HLS)
from collections import deque

TOKEN_BLACKLIST = set()  # JTI blacklist para logout seguro
_TOKEN_BLACKLIST_ORDER = deque()
_MAX_TOKEN_BLACKLIST = 10000
REVOKED_USERS = {}  # email_lower -> timestamp de revocación/eliminación
# Cada pantalla con avisos en vivo ocupa un hilo del servidor mientras está abierta.
# El tope deja siempre hilos libres para el resto; las que no caben usan la consulta a /status.
SERVER_THREADS = 64
MAX_EVENT_STREAMS = 40

USERS_LOCK = threading.Lock()
BLACKLIST_LOCK = threading.Lock()
HLS_LOCK = threading.RLock()
WATCH_PARTY_LOCK = threading.RLock()


def terminate_ffmpeg_safely(proc, timeout=3):
    """Termina un subproceso FFmpeg con fallback seguro a kill()."""
    if not proc:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=timeout)
            except Exception:
                if proc.poll() is None:
                    proc.kill()
                    try:
                        proc.wait(timeout=2)
                    except Exception:
                        pass
    except Exception:
        pass


def enqueue_session_command(target_sid, command, dedup_tail_action=None):
    """Encola un comando para una sesión y lo empuja de inmediato por SSE si está suscrita."""
    if not target_sid or not command:
        return 0
    cmd = dict(command)
    if not cmd.get('id'):
        cmd['id'] = uuid.uuid4().hex[:12]
    if not cmd.get('time'):
        cmd['time'] = time_module.time()

    with USERS_LOCK:
        q_list = PENDING_COMMANDS.setdefault(target_sid, [])
        if dedup_tail_action and q_list and q_list[-1].get('action') == dedup_tail_action:
            return len(q_list)
        q_list.append(cmd)
        if len(q_list) > 50:
            del q_list[:-50]
        queue_size = len(q_list)

        subs = list(EVENT_SUBSCRIBERS.get(target_sid, ()))
        for sub_q in subs:
            try:
                if sub_q.full():
                    try:
                        sub_q.get_nowait()
                    except queue.Empty:
                        pass
                sub_q.put_nowait(dict(cmd))
            except Exception:
                pass
    return queue_size


COMMAND_RECEIPTS = {}  # id de orden -> {'time', 'received'}


def track_command(command_id):
    """Empieza a seguir una orden del control remoto para poder decir si el aparato la recogió."""
    now = time_module.time()
    with USERS_LOCK:
        for old in [k for k, v in COMMAND_RECEIPTS.items() if now - v['time'] > 60]:
            COMMAND_RECEIPTS.pop(old, None)
        COMMAND_RECEIPTS[command_id] = {'time': now, 'received': False}


def mark_commands_received(commands):
    with USERS_LOCK:
        for cmd in commands:
            rec = COMMAND_RECEIPTS.get(cmd.get('id'))
            if rec:
                rec['received'] = True


def command_received(command_id):
    with USERS_LOCK:
        return bool((COMMAND_RECEIPTS.get(command_id) or {}).get('received'))


def subscribe_session_events(session_id):
    """Registra una cola SSE para recibir comandos en tiempo real. None si ya hay demasiadas pantallas."""
    sub_q = queue.Queue(maxsize=100)
    with USERS_LOCK:
        if sum(len(subs) for subs in EVENT_SUBSCRIBERS.values()) >= MAX_EVENT_STREAMS:
            return None
        EVENT_SUBSCRIBERS.setdefault(session_id, set()).add(sub_q)
    return sub_q


def unsubscribe_session_events(session_id, sub_q):
    """Elimina la suscripción SSE de una sesión."""
    with USERS_LOCK:
        subs = EVENT_SUBSCRIBERS.get(session_id)
        if subs:
            subs.discard(sub_q)
            if not subs:
                EVENT_SUBSCRIBERS.pop(session_id, None)


def blacklist_token_jti(jti):
    """Agrega un JTI a la blacklist de tokens con cota acotada."""
    if not jti:
        return
    with BLACKLIST_LOCK:
        if jti not in TOKEN_BLACKLIST:
            TOKEN_BLACKLIST.add(jti)
            _TOKEN_BLACKLIST_ORDER.append(jti)
            while len(TOKEN_BLACKLIST) > _MAX_TOKEN_BLACKLIST and _TOKEN_BLACKLIST_ORDER:
                old_jti = _TOKEN_BLACKLIST_ORDER.popleft()
                TOKEN_BLACKLIST.discard(old_jti)


def is_token_blacklisted(jti):
    """Verifica si un JTI está en la blacklist."""
    with BLACKLIST_LOCK:
        return jti in TOKEN_BLACKLIST


def revoke_user_email(email, revoked_at=None):
    """Marca un email como revocado/eliminado para invalidar sus JWT emitidos hasta ese momento."""
    key = str(email or '').strip().lower()
    if not key:
        return
    ts = float(revoked_at) if revoked_at is not None else time_module.time()
    with BLACKLIST_LOCK:
        REVOKED_USERS[key] = ts


def unrevoke_user_email(email):
    """Limpia un email de la lista de revocados al registrarse o iniciar sesión válidamente."""
    key = str(email or '').strip().lower()
    if not key:
        return
    with BLACKLIST_LOCK:
        REVOKED_USERS.pop(key, None)


def is_user_email_revoked(email, token_iat=None):
    """Retorna True si el email está revocado y el token se emitió antes o durante la revocación."""
    key = str(email or '').strip().lower()
    if not key:
        return False
    with BLACKLIST_LOCK:
        revoked_at = REVOKED_USERS.get(key)
    if revoked_at is None:
        return False
    if token_iat is None:
        return True
    try:
        return float(token_iat) <= float(revoked_at) + 1.0
    except (TypeError, ValueError):
        return True


def revoke_stream_key(key, ttl_sec=45):
    """Bloquea temporalmente un stream token o sesión HLS cortada por el administrador."""
    clean = str(key or '').strip()
    if not clean:
        return
    exp = time_module.time() + max(5.0, float(ttl_sec or 45))
    with BLACKLIST_LOCK:
        REVOKED_STREAM_KEYS[clean] = exp
        if len(REVOKED_STREAM_KEYS) > 2000:
            now = time_module.time()
            for k in [kk for kk, v in REVOKED_STREAM_KEYS.items() if now > v]:
                REVOKED_STREAM_KEYS.pop(k, None)


def is_stream_key_revoked(key):
    """Retorna True si un stream token o sesión HLS fue detenido recientemente por un admin."""
    clean = str(key or '').strip()
    if not clean:
        return False
    now = time_module.time()
    with BLACKLIST_LOCK:
        exp = REVOKED_STREAM_KEYS.get(clean)
        if exp is None:
            return False
        if now > exp:
            REVOKED_STREAM_KEYS.pop(clean, None)
            return False
        return True


def get_room_by_hls_sid(hls_sid):
    """Retorna la sala activa que comparte `hls_sid`, o None si no existe."""
    if not hls_sid:
        return None
    with WATCH_PARTY_LOCK:
        for room in WATCH_PARTY_ROOMS.values():
            if room.get('hls_sid') == hls_sid:
                return dict(room)
    return None


def is_hls_session_protected_by_room(hls_sid, caller_sid=None):
    """True si `hls_sid` pertenece a una sala Watch Party activa y `caller_sid` no es el anfitrión."""
    if not hls_sid:
        return False
    with WATCH_PARTY_LOCK:
        for room in WATCH_PARTY_ROOMS.values():
            if room.get('hls_sid') == hls_sid:
                host_sid = room.get('host_sid') or ''
                members = room.get('members') or {}
                if caller_sid and caller_sid == host_sid:
                    return False
                # Proteger mientras el anfitrión o algún miembro siga en la sala
                if host_sid or len(members) > 0:
                    return True
    return False


def cleanup_inactive_users():
    while True:
        try:
            now = time_module.time()
            removed_sids = []
            with USERS_LOCK:
                to_remove = [sid for sid, data in ACTIVE_USERS.items() if now - data.get('last_ping', 0) > 25]
                for sid in to_remove:
                    del ACTIVE_USERS[sid]
                    PENDING_COMMANDS.pop(sid, None)
                    REMOTE_CONTROL_LINKS.pop(sid, None)
                    subs = EVENT_SUBSCRIBERS.get(sid)
                    if subs is not None and len(subs) == 0:
                        EVENT_SUBSCRIBERS.pop(sid, None)
                    removed_sids.append(sid)

                stale_links = [
                    controller_sid for controller_sid, target_sid in REMOTE_CONTROL_LINKS.items()
                    if controller_sid not in ACTIVE_USERS or target_sid not in ACTIVE_USERS
                ]
                for controller_sid in stale_links:
                    REMOTE_CONTROL_LINKS.pop(controller_sid, None)

                for sid_k in list(PENDING_COMMANDS.keys()):
                    fresh_cmds = [
                        cmd for cmd in (PENDING_COMMANDS.get(sid_k) or ())
                        if now - float(cmd.get('time', now)) <= 120
                    ]
                    if fresh_cmds:
                        PENDING_COMMANDS[sid_k] = fresh_cmds
                    else:
                        PENDING_COMMANDS.pop(sid_k, None)

            stale_ext_notifications = []
            revoked_guest_toks = []
            with WATCH_PARTY_LOCK:
                for r_id, room in list(WATCH_PARTY_ROOMS.items()):
                    host_sid = room.get('host_sid')
                    members = room.get('members') or {}
                    stale_ext = [
                        m_sid for m_sid, m in members.items()
                        if m.get('is_external_guest') and (now - float(m.get('last_ping') or room.get('updated_at', now)) > 30)
                    ]
                    for dead_ext in stale_ext:
                        dead_info = members.pop(dead_ext, {})
                        for gt, gd in list(WATCH_PARTY_GUEST_TOKENS.items()):
                            if gd.get('sid') == dead_ext and gd.get('room_id') == r_id:
                                WATCH_PARTY_GUEST_TOKENS.pop(gt, None)
                                revoked_guest_toks.append((gt, gd.get('stream_token', '')))
                        remaining = [m_sid for m_sid in members.keys() if not (members.get(m_sid) or {}).get('is_external_guest')]
                        if remaining:
                            stale_ext_notifications.append((dict(room), dead_info.get('name', 'Invitado'), remaining))

            if removed_sids or stale_ext_notifications or revoked_guest_toks:
                closed_notifications = []
                member_left_notifications = list(stale_ext_notifications)
                with WATCH_PARTY_LOCK:
                    for r_id, room in list(WATCH_PARTY_ROOMS.items()):
                        host_sid = room.get('host_sid')
                        members = room.get('members') or {}
                        if host_sid in removed_sids or (now - float(room.get('updated_at', now)) > 7200):
                            WATCH_PARTY_ROOMS.pop(r_id, None)
                            for gt, gd in list(WATCH_PARTY_GUEST_TOKENS.items()):
                                if gd.get('room_id') == r_id:
                                    WATCH_PARTY_GUEST_TOKENS.pop(gt, None)
                                    revoked_guest_toks.append((gt, gd.get('stream_token', '')))
                            guest_sids = [m_sid for m_sid in members.keys() if m_sid != host_sid and m_sid not in removed_sids]
                            if guest_sids:
                                closed_notifications.append((r_id, room.get('host_name', 'El organizador'), guest_sids))
                            continue
                        for dead_sid in removed_sids:
                            if dead_sid in members:
                                dead_info = members.pop(dead_sid, {})
                                remaining = [m_sid for m_sid in members.keys() if m_sid not in removed_sids and not (members.get(m_sid) or {}).get('is_external_guest')]
                                if remaining:
                                    member_left_notifications.append((dict(room), dead_info.get('name', 'Invitado'), remaining))
                for gt, st in revoked_guest_toks:
                    revoke_stream_key(f"wp_guest:{gt}", ttl_sec=600)
                    if st:
                        revoke_stream_key(f"token:{st}", ttl_sec=600)

                import json as _json
                for r_id, host_name, guest_sids in closed_notifications:
                    payload = _json.dumps({'room_id': r_id, 'reason': f'{host_name} se desconectó y la sala se cerró'})
                    for g_sid in guest_sids:
                        enqueue_session_command(g_sid, {'action': f'watch_party_closed_{payload}', 'from_name': host_name, 'from_sid': ''})
                for room_snap, left_name, remaining_sids in member_left_notifications:
                    pub_members = [
                        {
                            'sid': m['sid'],
                            'name': m['name'],
                            'role': m.get('role', 'guest'),
                            'is_external_guest': bool(m.get('is_external_guest', False)),
                            'buffering': bool(m.get('buffering', False)),
                            'current_time': float(m.get('current_time') or 0.0),
                        }
                        for m in (room_snap.get('members') or {}).values()
                    ]
                    payload = _json.dumps({
                        'event': 'left',
                        'actor_name': left_name,
                        'room_id': room_snap.get('room_id'),
                        'host_only_control': bool(room_snap.get('host_only_control', True)),
                        'members': pub_members,
                    })
                    for rem_sid in remaining_sids:
                        enqueue_session_command(rem_sid, {'action': f'watch_party_room_{payload}', 'from_name': left_name, 'from_sid': ''})

            for tok in list(STREAM_TOKENS.keys()):
                try:
                    td = STREAM_TOKENS.get(tok)
                    if td and now > float(td.get('expires', 0)):
                        STREAM_TOKENS.pop(tok, None)
                except Exception:
                    pass
        except Exception as e:
            print("Error cleaning up users:", e)
        time_module.sleep(10)


def cleanup_audio_saver_cache(cache_dir=None, max_bytes=500 * 1024 * 1024, ext='.m4a'):
    """Limpia por LRU (más antiguos primero) los archivos `ext` cacheados (audio con ahorro de datos, fragmentos de video)."""
    try:
        if not cache_dir:
            import config as _cfg
            cache_dir = os.path.join(_cfg.HLS_TEMP_DIR, 'audio_saver_cache')
        if not cache_dir or not os.path.isdir(cache_dir):
            return 0
        entries = []
        total_size = 0
        for name in os.listdir(cache_dir):
            if not name.endswith(ext) or '.tmp.' in name:
                continue
            full = os.path.join(cache_dir, name)
            try:
                st = os.stat(full)
                total_size += st.st_size
                entries.append((max(st.st_atime, st.st_mtime), st.st_size, full))
            except OSError:
                continue
        if total_size <= max_bytes:
            return 0
        entries.sort(key=lambda item: item[0])
        removed = 0
        for _ts, fsize, fpath in entries:
            if total_size <= max_bytes:
                break
            try:
                os.remove(fpath)
                total_size -= fsize
                removed += 1
            except OSError:
                continue
        return removed
    except Exception:
        return 0


def cleanup_old_hls_sessions(max_inactive_seconds=1200):
    while True:
        try:
            now = time_module.time()
            removed_sessions = []
            with HLS_LOCK:
                to_remove = [
                    sid for sid, data in list(HLS_SESSIONS.items())
                    if now - data.get('last_activity', 0) > max_inactive_seconds
                ]
                for sid in to_remove:
                    print(f"Limpiando sesión HLS inactiva: {sid} (>20 min sin actividad)")
                    session_data = HLS_SESSIONS.pop(sid, None)
                    if session_data:
                        removed_sessions.append(session_data)

            for session_data in removed_sessions:
                terminate_ffmpeg_safely(session_data.get('process'))
                s_path = session_data.get('path')
                if s_path and os.path.exists(s_path):
                    try:
                        shutil.rmtree(s_path, ignore_errors=True)
                    except Exception as e:
                        print(f"Error deleting HLS temp folder: {e}")
            cleanup_audio_saver_cache()
        except Exception as e:
            print(f"Error en cleanup de HLS: {e}")
        time_module.sleep(60)
