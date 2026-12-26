"""Código en dos pasos (TOTP, RFC 6238) y registro de accesos. Solo usa la biblioteca estándar."""
import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from urllib.parse import quote

from services.database import get_db

STEP_SECONDS = 30
DIGITS = 6
RECOVERY_CODES = 8
LOGIN_EVENTS_KEPT = 500
_RECOVERY_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def _ensure_tables(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS user_two_factor (
        user_email TEXT PRIMARY KEY COLLATE NOCASE,
        secret TEXT NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 0,
        last_counter INTEGER NOT NULL DEFAULT 0,
        recovery_json TEXT NOT NULL DEFAULT '[]',
        created_at REAL NOT NULL
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS login_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL,
        account TEXT NOT NULL,
        result TEXT NOT NULL,
        ip TEXT,
        device TEXT
    )''')


def _open():
    conn = get_db()
    _ensure_tables(conn)
    return conn


def _hash_recovery(code):
    # 8 caracteres al azar: basta un hash simple, no hay contraseña que adivinar
    clean = ''.join(ch for ch in str(code or '').upper() if ch.isalnum())
    return hashlib.sha256(('kraken-2fa:' + clean).encode()).hexdigest()


def totp(secret, counter):
    key = base64.b32decode(secret + '=' * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    pos = digest[-1] & 15
    number = struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** DIGITS).zfill(DIGITS)


def _matching_counter(secret, code, last_counter=0, now=None):
    """Paso de 30 s al que corresponde el código (±1 por relojes desajustados), o None."""
    clean = ''.join(ch for ch in str(code or '') if ch.isdigit())
    if len(clean) != DIGITS:
        return None
    current = int((now or time.time()) // STEP_SECONDS)
    for counter in (current, current - 1, current + 1):
        if counter > last_counter and hmac.compare_digest(totp(secret, counter), clean):
            return counter
    return None


def is_enabled(email):
    conn = _open()
    try:
        row = conn.execute('SELECT enabled FROM user_two_factor WHERE user_email = ?', (email,)).fetchone()
        return bool(row and row['enabled'])
    finally:
        conn.close()


def enabled_accounts():
    conn = _open()
    try:
        return {str(r['user_email']).lower() for r in conn.execute('SELECT user_email FROM user_two_factor WHERE enabled = 1')}
    finally:
        conn.close()


def recovery_left(email):
    conn = _open()
    try:
        row = conn.execute('SELECT recovery_json FROM user_two_factor WHERE user_email = ? AND enabled = 1', (email,)).fetchone()
        return len(json.loads(row['recovery_json'])) if row else 0
    finally:
        conn.close()


def begin_setup(email, label):
    """Prepara un secreto nuevo sin activarlo todavía. None si la cuenta ya lo tiene activo."""
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    conn = _open()
    try:
        cur = conn.execute('''INSERT INTO user_two_factor (user_email, secret, enabled, created_at) VALUES (?, ?, 0, ?)
            ON CONFLICT(user_email) DO UPDATE SET secret = excluded.secret, created_at = excluded.created_at, last_counter = 0
            WHERE enabled = 0''', (email, secret, time.time()))
        conn.commit()
        if cur.rowcount < 1:
            return None
    finally:
        conn.close()
    uri = f"otpauth://totp/{quote('Kraken:' + label)}?secret={secret}&issuer=Kraken&digits={DIGITS}&period={STEP_SECONDS}"
    return {'secret': secret, 'uri': uri}


def confirm_setup(email, code):
    """Activa el segundo paso si el código es correcto y devuelve los códigos de recuperación (solo se ven esta vez)."""
    conn = _open()
    try:
        row = conn.execute('SELECT secret FROM user_two_factor WHERE user_email = ? AND enabled = 0', (email,)).fetchone()
        counter = _matching_counter(row['secret'], code) if row else None
        if counter is None:
            return None
        plain = [''.join(secrets.choice(_RECOVERY_CHARS) for _ in range(8)) for _ in range(RECOVERY_CODES)]
        cur = conn.execute(
            'UPDATE user_two_factor SET enabled = 1, last_counter = ?, recovery_json = ? WHERE user_email = ? AND enabled = 0 AND secret = ?',
            (counter, json.dumps([_hash_recovery(c) for c in plain]), email, row['secret']))
        conn.commit()
        return [c[:4] + '-' + c[4:] for c in plain] if cur.rowcount == 1 else None
    finally:
        conn.close()


def verify(email, code):
    """Acepta un código de la app o uno de recuperación. Cada uno sirve una sola vez."""
    conn = _open()
    try:
        row = conn.execute('SELECT secret, last_counter, recovery_json FROM user_two_factor WHERE user_email = ? AND enabled = 1', (email,)).fetchone()
        if not row:
            return False
        counter = _matching_counter(row['secret'], code, row['last_counter'])
        if counter is not None:
            cur = conn.execute('UPDATE user_two_factor SET last_counter = ? WHERE user_email = ? AND last_counter < ?', (counter, email, counter))
            conn.commit()
            return cur.rowcount == 1
        left = json.loads(row['recovery_json'])
        wanted = _hash_recovery(code)
        if wanted not in left:
            return False
        cur = conn.execute('UPDATE user_two_factor SET recovery_json = ? WHERE user_email = ? AND recovery_json = ?',
                           (json.dumps([c for c in left if c != wanted]), email, row['recovery_json']))
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()


def remove(email):
    conn = _open()
    try:
        cur = conn.execute('DELETE FROM user_two_factor WHERE user_email = ?', (email,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def record_login(account, result, ip='', device=''):
    """result: ok | password | code | locked | expired. Un fallo del registro nunca impide entrar."""
    try:
        conn = _open()
        try:
            cur = conn.execute('INSERT INTO login_events (ts, account, result, ip, device) VALUES (?, ?, ?, ?, ?)',
                               (time.time(), str(account or '')[:80], result, str(ip or '')[:64], str(device or '')[:60]))
            conn.execute('DELETE FROM login_events WHERE id <= ?', (cur.lastrowid - LOGIN_EVENTS_KEPT,))
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:
        print(f'[2FA] No se pudo anotar el acceso: {exc}')


def recent_logins(limit=60):
    conn = _open()
    try:
        rows = conn.execute('SELECT ts, account, result, ip, device FROM login_events ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
        failed = conn.execute("SELECT COUNT(*) FROM login_events WHERE result IN ('password', 'code', 'locked') AND ts > ?", (time.time() - 86400,)).fetchone()[0]
        return [dict(r) for r in rows], failed
    finally:
        conn.close()
