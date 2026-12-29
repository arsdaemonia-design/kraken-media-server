"""Lista fija de dispositivos de cada cuenta: siguen ahí, con su nombre, aunque estén apagados.

La presencia en vivo sigue en `state.ACTIVE_USERS`. Aquí se guarda solo lo que debe sobrevivir, y se escribe
poco a propósito: la base suele estar en un disco externo y cada pantalla avisa cada pocos segundos.
"""
import re
import threading
import time

from services.database import get_db

WRITE_EVERY = 600            # segundos entre escrituras de un aparato que sigue encendido
MAX_PER_USER = 40
KEEP_DAYS = 90
KEEP_DAYS_BROWSER = 30       # navegadores sin nombre propio: cada ventana privada crea uno
NAME_MAX = 40
# Hasta la build 48, la Roku se presentaba como un aparato nuevo cada vez que se abría.
_THROWAWAY_ID = re.compile(r'^roku_\d+_\d+$')

_LOCK = threading.Lock()
_CACHE = {}   # (email, id) -> dict con los datos guardados y 'written_at'
_LOADED = set()   # cuentas ya leídas de la base


def reset_cache():
    with _LOCK:
        _CACHE.clear()
        _LOADED.clear()


def clean_name(value):
    text = re.sub(r'[\x00-\x1f\x7f<>]', '', str(value or ''))
    return re.sub(r'\s+', ' ', text).strip()[:NAME_MAX]


def _norm(email):
    return (email or '').strip().lower()


def _ensure_table(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS user_devices (
        email TEXT NOT NULL, id TEXT NOT NULL, custom_name TEXT DEFAULT '', default_name TEXT DEFAULT '',
        type TEXT DEFAULT '', created_at REAL, last_seen REAL,
        PRIMARY KEY (email, id))''')


def _load(email):
    """Lee la cuenta una sola vez. Se llama con _LOCK tomado."""
    if email in _LOADED:
        return
    conn = get_db()
    try:
        _ensure_table(conn)
        now = time.time()
        conn.execute(
            "DELETE FROM user_devices WHERE email = ? AND (last_seen < ? OR (last_seen < ? AND id LIKE 'sess\\_%' ESCAPE '\\' AND custom_name = ''))",
            (email, now - KEEP_DAYS * 86400, now - KEEP_DAYS_BROWSER * 86400))
        conn.commit()
        for row in conn.execute("SELECT * FROM user_devices WHERE email = ?", (email,)).fetchall():
            _CACHE[(email, row['id'])] = {
                'custom_name': row['custom_name'] or '', 'default_name': row['default_name'] or '',
                'type': row['type'] or '', 'created_at': row['created_at'] or now,
                'last_seen': row['last_seen'] or 0,
                'written_at': row['last_seen'] or 0,
            }
        _LOADED.add(email)
    finally:
        conn.close()


def _write(items):
    conn = get_db()
    try:
        _ensure_table(conn)
        conn.executemany(
            "INSERT INTO user_devices (email, id, custom_name, default_name, type, created_at, last_seen) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(email, id) DO UPDATE SET custom_name=excluded.custom_name, "
            "default_name=excluded.default_name, type=excluded.type, last_seen=excluded.last_seen",
            [(k[0], k[1], d['custom_name'], d['default_name'], d['type'], d['created_at'], d['last_seen'])
             for k, d in items])
        conn.commit()
    finally:
        conn.close()
    now = time.time()
    for _, d in items:
        d['written_at'] = now


def touch(email, device_id, default_name='', device_type=''):
    """Anota que el aparato está encendido. Casi siempre solo toca memoria."""
    email = _norm(email)
    if not email or not device_id or len(device_id) > 80 or _THROWAWAY_ID.match(device_id):
        return
    now = time.time()
    with _LOCK:
        _load(email)
        key = (email, device_id)
        dev = _CACHE.get(key)
        default_name = clean_name(default_name)
        must_write = dev is None
        if dev is None:
            dev = {'custom_name': '', 'default_name': default_name, 'type': device_type or '', 'created_at': now,
                   'last_seen': now, 'written_at': 0}
            _CACHE[key] = dev
            mine = sorted((k for k in _CACHE if k[0] == email), key=lambda k: _CACHE[k]['last_seen'])
            extra = mine[:max(0, len(mine) - MAX_PER_USER)]
            if extra:
                conn = get_db()
                try:
                    _ensure_table(conn)
                    conn.executemany("DELETE FROM user_devices WHERE email = ? AND id = ?", extra)
                    conn.commit()
                finally:
                    conn.close()
                for k in extra:
                    _CACHE.pop(k, None)
        if default_name and default_name != dev['default_name']:
            dev['default_name'] = default_name
            must_write = True
        if device_type and device_type != dev['type']:
            dev['type'] = device_type
            must_write = True
        dev['last_seen'] = now
        if must_write or now - dev['written_at'] > WRITE_EVERY:
            # De paso se guarda lo último de los que se apagaron desde la última escritura.
            stale = [(k, d) for k, d in _CACHE.items() if d['last_seen'] - d['written_at'] > 5 and now - d['last_seen'] > 60]
            _write([(key, dev)] + [x for x in stale if x[0] != key])


def custom_name(email, device_id):
    dev = _CACHE.get((_norm(email), device_id))
    return dev['custom_name'] if dev else ''


def list_for(email):
    email = _norm(email)
    if not email:
        return []
    with _LOCK:
        _load(email)
        out = [{'id': k[1], 'name': d['custom_name'] or d['default_name'] or 'Dispositivo', 'custom_name': d['custom_name'],
                'default_name': d['default_name'], 'type': d['type'], 'last_seen': d['last_seen']} for k, d in _CACHE.items() if k[0] == email]
    return sorted(out, key=lambda d: -d['last_seen'])


def _is_browser(dev):
    return dev['id'].startswith('sess_') and not dev['custom_name']


def merge_repeated(items):
    """Quita los navegadores apagados y sin nombre propio que repiten a otro más reciente del mismo tipo.

    `items` viene ordenado: primero este aparato, luego los encendidos y después los apagados por fecha.
    """
    seen, out = set(), []
    for dev in items:
        same = (dev['default_name'], dev['type'])
        if not dev.get('online') and not dev.get('is_this') and _is_browser(dev) and same in seen:
            continue
        seen.add(same)
        out.append(dev)
    return out


def repeated_ids(email, device_id):
    """Los navegadores sin nombre propio que `merge_repeated` puede haber escondido detrás de este."""
    mine = list_for(email)
    dev = next((d for d in mine if d['id'] == device_id), None)
    if not dev or not device_id.startswith('sess_'):
        return []
    return [d['id'] for d in mine if d['id'] != device_id and _is_browser(d)
            and (d['default_name'], d['type']) == (dev['default_name'], dev['type'])]


def rename(email, device_id, name):
    """Nombre vacío = volver al de fábrica. Devuelve False si no es de esta cuenta."""
    key = (_norm(email), device_id)
    with _LOCK:
        _load(key[0])
        dev = _CACHE.get(key)
        if not dev:
            return False
        dev['custom_name'] = clean_name(name)
        _write([(key, dev)])
    return True


def forget(email, device_id):
    key = (_norm(email), device_id)
    with _LOCK:
        _load(key[0])
        if key not in _CACHE:
            return False
        conn = get_db()
        try:
            conn.execute("DELETE FROM user_devices WHERE email = ? AND id = ?", key)
            conn.commit()
        finally:
            conn.close()
        _CACHE.pop(key, None)
    return True
