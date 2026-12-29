from flask import Blueprint, render_template, request, jsonify, send_file, render_template_string, Response, send_from_directory
import os, time, glob, random, json, shutil, sqlite3, subprocess, sys, threading, urllib.parse, re, copy, secrets, socket, ipaddress, ctypes
import hmac
import io
import logging
import tempfile
from collections import deque
from functools import wraps
import requests
from urllib.parse import unquote
from pathlib import Path
import yt_dlp
from PIL import Image
from mutagen.id3 import ID3, USLT
from mutagen.mp4 import MP4, MP4Cover
from mutagen.easyid3 import EasyID3
from mutagen.mp3 import MP3
from mutagen import File as MutagenFile
import config
from config import *
import state
from state import *
import utils
from utils import *
from services import cover_match
from services import devices
from services import two_factor
from services import ytdlp_support
from services.lastfm import *
from services.auth import (
    get_user_from_request, create_token, hash_password, verify_password,
    generate_invite_code, verify_token, inspect_token_status,
    validate_password_strength, MIN_PASSWORD_LENGTH
)
from services.metadata import *
from services.library import *
from services.media_analyzer import *
from services.video_tagger import *
from services.database import (
    get_db, sync_users_vault, persist_active_users_to_vault,
    delete_user_from_vault, clear_invites_in_vault, _load_users_vault,
    record_user_activity
)
from services import duplicates as duplicates_mod
from services.duplicates import get_scan_status, start_scan
from services.trash import TrashError, move_to_trash
from services.subtitles import normalize_srt
import traceback


def _safe_persist_users_vault():
    try:
        persist_active_users_to_vault()
    except Exception as e:
        print(f"⚠️ Warning guardando users_vault: {e}")

api_bp = Blueprint("api", __name__)

# ============= RUNTIME CONFIG HELPERS =============
_app_data_dir = config.app_data_dir

# ═══ Security Audit Logger ═══
# Los logs se guardan en AppData (donde vive runtime_config.json en producción)
SECURITY_LOG_DIR = os.path.join(_app_data_dir, 'logs')
os.makedirs(SECURITY_LOG_DIR, exist_ok=True)
SECURITY_LOG_FILE = os.path.join(SECURITY_LOG_DIR, 'security.log')

security_logger = logging.getLogger('kraken_security')
security_logger.setLevel(logging.INFO)
if not security_logger.handlers:
    _fh = logging.FileHandler(SECURITY_LOG_FILE, encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
    security_logger.addHandler(_fh)
    # También log a consola
    _ch = logging.StreamHandler()
    _ch.setFormatter(logging.Formatter('%(asctime)s [SECURITY] %(message)s', datefmt='%H:%M:%S'))
    security_logger.addHandler(_ch)

_RUNTIME_CONFIG_FILE = os.path.join(_app_data_dir, 'runtime_config.json')
_DEFAULT_RUNTIME = {'media_path': config.DEFAULT_MEDIA_PATH, 'pin': '3041'}

# Rate limiting simple para auth
_AUTH_RATE_LIMIT = {'attempts': {}, 'locks': {}}
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = 300  # 5 minutos

def _get_client_ip():
    """Get real client IP considering Cloudflare only when forwarded from local loopback tunnel."""
    remote = (request.remote_addr or '').strip()
    if remote in ('127.0.0.1', '::1', 'localhost'):
        cf_ip = (request.headers.get('CF-Connecting-IP') or '').strip()
        xff_ip = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
        if cf_ip:
            return cf_ip
        if xff_ip:
            return xff_ip
    return remote or 'unknown'


def _infer_device_from_ua(ua_raw='', explicit_name='', explicit_type=''):
    """Devuelve (device_name, device_type) normalizados a partir de parámetros o User-Agent."""
    ua = str(ua_raw or '').lower()
    d_type = str(explicit_type or '').strip().lower()
    d_name = str(explicit_name or '').strip()
    if not d_type:
        if 'roku' in ua:
            d_type = 'roku'
        elif 'krakentv' in ua or 'okhttp' in ua or 'smarttv' in ua:
            d_type = 'tv'
        elif any(k in ua for k in ('iphone', 'ipad', 'android', 'mobile')):
            d_type = 'mobile'
        else:
            d_type = 'desktop'
    if not d_name:
        if d_type == 'roku':
            d_name = 'Roku TV'
        elif d_type == 'tv':
            d_name = 'Kraken TV'
        elif 'iphone' in ua:
            d_name = 'iPhone'
        elif 'ipad' in ua:
            d_name = 'iPad'
        elif 'android' in ua:
            d_name = 'Android'
        elif 'macintosh' in ua or 'mac os' in ua:
            d_name = 'macOS'
        elif 'windows' in ua:
            d_name = 'Windows'
        else:
            d_name = 'Navegador'
    return d_name, d_type

def _check_rate_limit(ip):
    """Check if IP is rate limited or locked out."""
    now = time.time()
    
    # Check if locked out
    if ip in _AUTH_RATE_LIMIT.get('locks', {}):
        lock_data = _AUTH_RATE_LIMIT['locks'][ip]
        if now < lock_data['until']:
            return {'locked': True, 'remaining': int(lock_data['until'] - now)}
        else:
            del _AUTH_RATE_LIMIT['locks'][ip]
    
    if ip in _AUTH_RATE_LIMIT.get('attempts', {}):
        _AUTH_RATE_LIMIT['attempts'][ip] = [
            t for t in _AUTH_RATE_LIMIT['attempts'][ip] 
            if now - t < 3600
        ]
    
    return {'locked': False}

def _record_failed_attempt(ip):
    """Record failed login attempt with progressive delay."""
    now = time.time()
    if 'attempts' not in _AUTH_RATE_LIMIT:
        _AUTH_RATE_LIMIT['attempts'] = {}
    if ip not in _AUTH_RATE_LIMIT['attempts']:
        _AUTH_RATE_LIMIT['attempts'][ip] = []
    
    _AUTH_RATE_LIMIT['attempts'][ip].append(now)
    attempts = len(_AUTH_RATE_LIMIT['attempts'][ip])
    
    if attempts >= MAX_LOGIN_ATTEMPTS:
        if 'locks' not in _AUTH_RATE_LIMIT:
            _AUTH_RATE_LIMIT['locks'] = {}
        _AUTH_RATE_LIMIT['locks'][ip] = {
            'until': now + LOCKOUT_DURATION,
            'reason': f'{attempts} intentos fallidos'
        }
        print(f'[SECURITY] IP {ip} locked for {LOCKOUT_DURATION}s after {attempts} failed attempts')
        _AUTH_RATE_LIMIT['attempts'][ip] = []
    
    return attempts

def _clear_failed_attempts(ip):
    """Clear failed attempts on successful login."""
    if ip in _AUTH_RATE_LIMIT.get('attempts', {}):
        _AUTH_RATE_LIMIT['attempts'][ip] = []

def _load_runtime_config():
    lock = getattr(config, '_RUNTIME_CFG_LOCK', None)
    if lock:
        lock.acquire()
    try:
        if os.path.exists(_RUNTIME_CONFIG_FILE):
            try:
                with open(_RUNTIME_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'media_path' in data and hasattr(config, '_sanitize_platform_media_path'):
                        data['media_path'] = config._sanitize_platform_media_path(data['media_path'])
                    return data
            except (json.JSONDecodeError, IOError):
                return _DEFAULT_RUNTIME.copy()
        return _DEFAULT_RUNTIME.copy()
    finally:
        if lock:
            lock.release()

def get_master_pin():
    """Obtiene el PIN maestro desde el JSON (nunca desde config.py)."""
    return _load_runtime_config().get('pin', '3041')

def _save_runtime_config(key, value):
    """Guarda de forma atómica y thread-safe en runtime_config.json."""
    lock = getattr(config, '_RUNTIME_CFG_LOCK', None)
    if lock:
        lock.acquire()
    try:
        if os.path.exists(_RUNTIME_CONFIG_FILE):
            try:
                with open(_RUNTIME_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                if not isinstance(config_data, dict):
                    config_data = {}
            except (json.JSONDecodeError, IOError):
                return False
        else:
            config_data = _load_runtime_config()
        config_data[key] = value
        os.makedirs(os.path.dirname(_RUNTIME_CONFIG_FILE), exist_ok=True)
        tmp_path = f"{_RUNTIME_CONFIG_FILE}.tmp.{os.getpid()}.{threading.get_ident()}"
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, _RUNTIME_CONFIG_FILE)
        return True
    finally:
        if lock:
            lock.release()


def _new_pin_error(pin):
    """Mensaje de error si un PIN +18 nuevo no sirve; None si es válido. Solo números: en las TVs se escribe con teclado numérico."""
    if not re.fullmatch(r'[0-9]{4,8}', str(pin or '')):
        return 'El PIN debe tener de 4 a 8 números'
    if str(pin) == _DEFAULT_RUNTIME['pin']:
        return 'Ese es el PIN de fábrica y lo conoce cualquiera: elige otro'
    return None


def _verify_master_pin_with_ratelimit(candidate_pin):
    """Valida PIN maestro con comparación en tiempo constante y bloqueo por fuerza bruta."""
    import hmac as _hmac
    pin_str = str(candidate_pin or '').strip()
    if not pin_str:
        return (False, None)
    ip = _get_client_ip()
    rate_check = _check_rate_limit(ip)
    if rate_check.get('locked'):
        return (False, rate_check.get('remaining', LOCKOUT_DURATION))
    expected = str(get_master_pin() or '').strip()
    if expected and _hmac.compare_digest(pin_str, expected):
        _clear_failed_attempts(ip)
        return (True, None)
    _record_failed_attempt(ip)
    return (False, None)


def _master_pin_error(candidate_pin):
    """None si el PIN maestro es correcto; si no, la respuesta de error lista para devolver (con límite de intentos)."""
    ok_pin, locked_sec = _verify_master_pin_with_ratelimit(candidate_pin)
    if locked_sec:
        return jsonify({'error': f'Demasiados intentos de PIN. Espera {locked_sec}s', 'retry_after': locked_sec}), 429
    if not ok_pin:
        return jsonify({'error': 'PIN incorrecto'}), 401
    return None


_HEADER_PIN_FAILS = {}
_HEADER_PIN_LOCK = threading.Lock()


def _check_header_master_pin(candidate_pin):
    """
    Valida el PIN que TVs y reproductores adjuntan en cada petición.
    Cuenta solo PIN malos distintos: una TV con el PIN viejo guardado no bloquea su IP,
    pero quien prueba combinaciones sí queda bloqueado. Usa un contador aparte del de login.
    """
    import hashlib as _hashlib
    import hmac as _hmac
    pin_str = str(candidate_pin or '').strip()
    if not pin_str:
        return False
    bucket = f"pinhdr:{_get_client_ip()}"
    with _HEADER_PIN_LOCK:
        if _check_rate_limit(bucket).get('locked'):
            return False
        expected = str(get_master_pin() or '').strip()
        if expected and _hmac.compare_digest(pin_str.encode('utf-8'), expected.encode('utf-8')):
            return True
        now = time.time()
        if len(_HEADER_PIN_FAILS) > 2000:
            for old_key in [k for k, v in _HEADER_PIN_FAILS.items() if now - max(v.values(), default=0) > 3600]:
                _HEADER_PIN_FAILS.pop(old_key, None)
        seen = _HEADER_PIN_FAILS.setdefault(bucket, {})
        digest = _hashlib.sha256(pin_str.encode('utf-8')).hexdigest()[:16]
        if digest not in seen or now - seen[digest] > 3600:
            _record_failed_attempt(bucket)
        seen[digest] = now
        return False


_KEEPAWAKE_STARTED = False
_KEEPAWAKE_LOCK = threading.Lock()
# Muchos gabinetes USB (Orico y similares) apagan el disco por su cuenta a los 3-10 minutos sin uso.
_KEEPAWAKE_INTERVAL = 45


class _SystemAwake:
    """Evita que el equipo se duerma y que macOS frene a Kraken (App Nap) cuando su ventana está oculta."""

    def __init__(self):
        self._activity = None
        self._helper = None
        self.active = False
        if sys.platform == 'darwin':
            # Siempre: un servidor sin ventana visible debe seguir respondiendo a las TVs.
            # 0x00EFFFFF = NSActivityUserInitiatedAllowingIdleSystemSleep
            try:
                from Foundation import NSProcessInfo
                self._activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(
                    0x00EFFFFF, 'Kraken transmite a tus pantallas')
            except Exception as e:
                print(f"⚠️ No se pudo desactivar App Nap: {e}")

    def set(self, wanted):
        if sys.platform == 'darwin':
            alive = bool(self._helper and self._helper.poll() is None)
            if wanted and not alive:
                # -i equipo, -m disco; -w: termina solo cuando Kraken se cierra, aunque sea de golpe.
                self._helper = subprocess.Popen(
                    ['/usr/bin/caffeinate', '-i', '-m', '-w', str(os.getpid())],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif not wanted and alive:
                self._helper.terminate()
                self._helper.wait(timeout=3)
                self._helper = None
        elif sys.platform == 'win32' and wanted != self.active:
            import ctypes
            # ES_CONTINUOUS | ES_SYSTEM_REQUIRED; vale mientras viva este hilo.
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if wanted else 0x80000000)
        self.active = wanted


def _touch_disk(folder):
    """Escribe unos bytes y espera a que lleguen al disco, no solo a la memoria."""
    keep_file = os.path.join(folder, '.kraken_keepawake')
    with open(keep_file, 'w', encoding='utf-8') as kf:
        kf.write(f"{time.time():.0f}\n")
        kf.flush()
        try:
            import fcntl
            fcntl.fcntl(kf.fileno(), fcntl.F_FULLFSYNC)
        except (ImportError, AttributeError, OSError):
            os.fsync(kf.fileno())


def start_disk_keepawake_worker():
    """Con el interruptor activado, mantiene despiertos el equipo y el disco de la biblioteca."""
    global _KEEPAWAKE_STARTED
    import atexit
    with _KEEPAWAKE_LOCK:
        if _KEEPAWAKE_STARTED:
            return
        _KEEPAWAKE_STARTED = True

    def _cleanup_keepawake_file():
        try:
            target = os.path.join(config.DOWNLOAD_FOLDER, '.kraken_keepawake')
            if os.path.isfile(target):
                os.remove(target)
        except OSError:
            pass

    atexit.register(_cleanup_keepawake_file)

    def _loop():
        system = _SystemAwake()
        last_error = None
        while True:
            error = None
            try:
                wanted = bool(_load_runtime_config().get('keep_disk_awake'))
                system.set(wanted)
                target_dir = getattr(config, 'DOWNLOAD_FOLDER', '')
                if (
                    wanted
                    and target_dir
                    and not config.is_unmounted_external_root(target_dir)
                    and os.path.isdir(target_dir)
                ):
                    _touch_disk(target_dir)
            except Exception as e:
                error = str(e)
            if error and error != last_error:
                print(f"⚠️ No se pudo mantener despierto el disco: {error}")
            last_error = error
            time.sleep(_KEEPAWAKE_INTERVAL)

    threading.Thread(target=_loop, daemon=True, name='kraken-disk-keepawake').start()

# ============= CONSOLE INTEGRADA + LOG DE ERRORES PERSISTENTE =============
_console_buffer = deque(maxlen=500)
_error_log_lock = threading.Lock()
ERROR_LOG_FILE = os.path.join(config.app_data_dir, 'kraken_errors.log')


def _append_persistent_error_log(line: str):
    """Guarda errores persistentes en kraken_errors.log con rotación automática."""
    if not line:
        return
    try:
        clean = str(line).replace('\r', ' ').strip()
        if not clean:
            return
        with _error_log_lock:
            os.makedirs(os.path.dirname(ERROR_LOG_FILE), exist_ok=True)
            if os.path.isfile(ERROR_LOG_FILE) and os.path.getsize(ERROR_LOG_FILE) > 1048576:
                with open(ERROR_LOG_FILE, 'rb') as rf:
                    rf.seek(-524288, os.SEEK_END)
                    tail = rf.read()
                nl = tail.find(b'\n')
                if nl != -1:
                    tail = tail[nl + 1:]
                with open(ERROR_LOG_FILE, 'wb') as wf:
                    wf.write(tail)
            with open(ERROR_LOG_FILE, 'a', encoding='utf-8', errors='replace') as af:
                af.write(clean + '\n')
    except Exception:
        pass


def _should_persist_console_line(line: str) -> bool:
    low = line.lower()
    return (
        '❌' in line
        or '[client-err]' in low
        or 'traceback' in low
        or 'exception' in low
        or 'error ' in low
        or '[error]' in low
        or 'fatal' in low
    )


class _ConsoleRedirector:
    def __init__(self, orig=None):
        self._orig = orig
        self._buf = ''
        self.encoding = getattr(orig, 'encoding', None) or 'utf-8'

    def write(self, message):
        s = str(message or '')
        if not s:
            return 0
        self._buf += s.replace('\r\n', '\n').replace('\r', '\n')
        while '\n' in self._buf:
            line, self._buf = self._buf.split('\n', 1)
            clean = line.strip()
            if clean:
                timestamp = time.strftime("%H:%M:%S")
                formatted = f"[{timestamp}] {clean}"
                _console_buffer.append(formatted)
                if _should_persist_console_line(clean):
                    _append_persistent_error_log(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [SERVER] {clean}")
        if self._orig is not None:
            try:
                self._orig.write(s)
            except Exception:
                pass
        return len(s)

    def flush(self):
        if self._orig is not None:
            try:
                self._orig.flush()
            except Exception:
                pass

    def isatty(self):
        return False


class _KrakenLoggingBridge(logging.Handler):
    _BENIGN_SOCKET_MARKERS = (
        'errno 32', 'errno 54', 'errno 64',
        'broken pipe', 'connection reset by peer', 'host is down',
        'winerror 10053', 'winerror 10054',
    )

    def emit(self, record):
        try:
            msg = self.format(record)
            clean = str(msg or '').strip()
            if not clean:
                return
            low = clean.lower()
            if ((record.name or '').startswith('waitress') or 'socket error' in low) and any(m in low for m in self._BENIGN_SOCKET_MARKERS):
                return
            timestamp = time.strftime("%H:%M:%S")
            lvl = record.levelname or 'LOG'
            _console_buffer.append(f"[{timestamp}] [{lvl}] {clean}")
            if record.levelno >= logging.ERROR:
                _append_persistent_error_log(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{lvl}] {clean}")
        except Exception:
            pass


# Activar captura de logs (solo una vez al importar)
if not hasattr(sys, '_console_captured'):
    sys.stdout = _ConsoleRedirector(getattr(sys, '__stdout__', None))
    sys.stderr = _ConsoleRedirector(getattr(sys, '__stderr__', None))
    try:
        _log_bridge = _KrakenLoggingBridge(level=logging.WARNING)
        _log_bridge.setFormatter(logging.Formatter('%(name)s: %(message)s'))
        for _lname in ('', 'waitress', 'werkzeug'):
            _lg = logging.getLogger(_lname)
            if not any(isinstance(h, _KrakenLoggingBridge) for h in _lg.handlers):
                _lg.addHandler(_log_bridge)
    except Exception:
        pass
    sys._console_captured = True


@api_bp.route('/api/logs')
def get_logs():
    ok, err = _require_admin_or_local()
    if not ok:
        return err
    return jsonify({"logs": list(_console_buffer)})


@api_bp.route('/api/logs/clear', methods=['POST'])
def clear_logs():
    ok, err = _require_admin_or_local(request.get_json(silent=True) or {})
    if not ok:
        return err
    _console_buffer.clear()
    return jsonify({"ok": True})


@api_bp.route('/api/logs/client-error', methods=['POST'])
def report_client_error_logs():
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    payload = request.get_json(silent=True) or {}
    entries = payload.get('entries')
    if not isinstance(entries, list):
        entries = [payload] if payload else []
    user_email = get_user_from_request(request) or payload.get('user') or 'local'
    stored = 0
    for item in entries[:50]:
        if not isinstance(item, dict):
            continue
        ts_str = str(item.get('iso') or item.get('ts') or time.strftime('%Y-%m-%d %H:%M:%S'))[:32]
        src = str(item.get('source') or 'CLIENT')[:40]
        ver = str(item.get('version') or '')[:24]
        mode = 'OFFLINE' if item.get('offlineMode') else 'ONLINE'
        apk = 'APK' if item.get('nativeApk') else 'WEB'
        msg = str(item.get('message') or '')[:300]
        meta_raw = item.get('meta')
        meta_str = ''
        if meta_raw:
            try:
                meta_str = ' | meta=' + json.dumps(meta_raw, ensure_ascii=False)[:500]
            except Exception:
                meta_str = ''
        line = f"[{ts_str}] [CLIENT-ERR] [{src}] [{user_email}|{apk}|{mode}|v{ver}] {msg}{meta_str}"
        _append_persistent_error_log(line)
        _console_buffer.append(f"[{time.strftime('%H:%M:%S')}] [CLIENT-ERR:{src}] {user_email}: {msg}")
        stored += 1
    return jsonify({"ok": True, "stored": stored})


@api_bp.route('/api/logs/errors')
def get_error_logs():
    ok, err = _require_admin_or_local()
    if not ok:
        return err
    lines = []
    try:
        with _error_log_lock:
            if os.path.isfile(ERROR_LOG_FILE):
                with open(ERROR_LOG_FILE, 'r', encoding='utf-8', errors='replace') as f:
                    lines = [ln.rstrip('\n') for ln in f.readlines()[-400:]]
    except Exception:
        lines = []
    return jsonify({"ok": True, "logs": lines, "path": ERROR_LOG_FILE})


@api_bp.route('/api/logs/errors/clear', methods=['POST'])
def clear_error_logs():
    ok, err = _require_admin_or_local(request.get_json(silent=True) or {})
    if not ok:
        return err
    try:
        with _error_log_lock:
            if os.path.isfile(ERROR_LOG_FILE):
                with open(ERROR_LOG_FILE, 'w', encoding='utf-8') as f:
                    f.write('')
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    return jsonify({"ok": True})

import hashlib
def _forget_download_history(rel_paths=None, ids=None):
    """Quita del historial de descargas los archivos borrados (o las entradas pedidas por id)."""
    ids = {str(i) for i in (ids or [])}
    targets = {str(p or '').replace('\\', '/').strip('/').lower() for p in (rel_paths or [])}
    names = {}
    for t in targets:
        names.setdefault(os.path.basename(t), []).append(t)
    with _HISTORY_LOCK:
        h = load_json(HISTORY_FILE)
        doomed = []
        for uid, entry in h.items():
            entry = entry if isinstance(entry, dict) else {}
            fname = str(entry.get('filename') or '').lower()
            if uid in ids:
                doomed.append(uid)
            elif fname and fname in names:
                folder = str(entry.get('folder') or '').replace('\\', '/').strip('/').lower()
                # Las entradas antiguas no guardaban carpeta
                if 'folder' not in entry or (f"{folder}/{fname}" if folder else fname) in names[fname]:
                    doomed.append(uid)
        for uid in doomed:
            del h[uid]
        if doomed:
            save_json(HISTORY_FILE, h)
    return len(doomed)


def _like_children(folder):
    """Patrón LIKE (con ESCAPE '!') de lo que hay dentro de una carpeta: '_' y '%' son letras, no comodines."""
    return str(folder).replace('!', '!!').replace('%', '!%').replace('_', '!_') + '/%'


def _previous_download(history, uid, url, folder_rel, ext):
    """Archivo que ya se bajó de este mismo origen a esta misma carpeta y sigue existiendo."""
    entries = [history.get(uid)] if uid in history else []
    if url:
        entries += [e for e in history.values() if isinstance(e, dict) and e.get('url') == url]
    want_folder = str(folder_rel or '').replace('\\', '/').strip('/')
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        fname = str(entry.get('filename') or '')
        if not fname.lower().endswith(f'.{ext}'):
            continue
        if str(entry.get('folder') or '').replace('\\', '/').strip('/') != want_folder:
            continue
        full = os.path.join(config.DOWNLOAD_FOLDER, want_folder, fname)
        if os.path.isfile(full):
            return full
    return None


_HISTORY_LOCK = threading.RLock()


def make_uid(info):
    base = f"{info.get('extractor','')}|{info.get('webpage_url','')}|{info.get('title','')}"
    return hashlib.sha1(base.encode('utf-8')).hexdigest()

@api_bp.route('/api/status')
def api_status():
    """Endpoint para verificar autenticaciÃ³n de Cloudflare"""
    return jsonify({"status": "ok", "authenticated": True})

@api_bp.route('/api/artist/<path:artist_name>')
def artist_info(artist_name):
    # Decodificar el nombre por si tiene espacios (%20)
    decoded_name = unquote(artist_name).strip()
    force_refresh = request.args.get('refresh') in ('1', 'true', 'yes')
    from services.artist_metadata import get_artist_profile
    profile = get_artist_profile(
        decoded_name,
        spotify_token_fn=_get_spotify_api_token,
        force_refresh=force_refresh,
    )
    return jsonify(profile)

_LRC_TS_RE = re.compile(r'\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]')
_LRC_META_LINE_RE = re.compile(r'^\[(?:ar|ti|al|au|by|offset|re|ve|length):[^\]]*\]$', re.IGNORECASE)


def _strip_lrc_timestamps(raw_text):
    """Devuelve texto limpio sin etiquetas [mm:ss.xx] ni cabeceras de metadata LRC."""
    if not raw_text:
        return ''
    cleaned_lines = []
    for raw_line in str(raw_text).splitlines():
        line = raw_line.strip()
        if not line:
            cleaned_lines.append('')
            continue
        if _LRC_META_LINE_RE.match(line):
            continue
        stripped = _LRC_TS_RE.sub('', line).strip()
        if stripped:
            cleaned_lines.append(stripped)
    return '\n'.join(cleaned_lines).strip()


def _normalize_lyrics_payload(raw_text, source='local', plain_override=''):
    """Clasifica un texto de letra en synced_text/plain_text/has_sync."""
    raw = str(raw_text or '').strip()
    has_sync = bool(_LRC_TS_RE.search(raw))
    synced = raw if has_sync else ''
    plain = str(plain_override or '').strip()
    if not plain:
        plain = _strip_lrc_timestamps(raw) if has_sync else raw
    return {
        'found': bool(raw or plain),
        'source': source,
        'text': synced or plain or raw,
        'plain_text': plain,
        'synced_text': synced,
        'has_sync': has_sync,
    }


def _score_lrclib_candidate(cand, target_artist, target_title, target_duration=0):
    if not isinstance(cand, dict):
        return -1
    plain = (cand.get('plainLyrics') or '').strip()
    synced = (cand.get('syncedLyrics') or '').strip()
    if not plain and not synced:
        return -1

    def _norm(s):
        return re.sub(r'[^a-z0-9\s]', ' ', str(s or '').lower()).strip()

    c_title = _norm(cand.get('trackName') or cand.get('name'))
    c_artist = _norm(cand.get('artistName'))
    t_title = _norm(target_title)
    t_artist = _norm(target_artist)

    score = 0
    if t_title and c_title:
        if c_title == t_title:
            score += 60
        elif t_title in c_title or c_title in t_title:
            score += 35
    if t_artist and c_artist:
        if c_artist == t_artist:
            score += 40
        elif t_artist in c_artist or c_artist in t_artist:
            score += 22
    if target_duration and cand.get('duration'):
        try:
            diff = abs(float(cand.get('duration')) - float(target_duration))
            if diff <= 3:
                score += 20
            elif diff <= 8:
                score += 10
            elif diff > 25:
                score -= 15
        except (TypeError, ValueError):
            pass
    if synced:
        score += 18
    return score


def _resolve_lyrics_for_path(full_path, rel_path='', override_artist='', override_title=''):
    """Resuelve letras en orden: .lrc local -> tags embebidos (MP3/M4A/FLAC/OGG/OPUS) -> DB + LRCLIB."""
    db_title = ''
    db_artist = ''
    db_album = ''
    db_duration = 0

    norm_rel = str(rel_path or '').replace('\\', '/').lstrip('/')
    if norm_rel:
        try:
            conn = get_db()
            c = conn.cursor()
            c.execute(
                "SELECT title, artist, album, duration_sec FROM media WHERE rel_path = ? LIMIT 1",
                (norm_rel,),
            )
            row = c.fetchone()
            conn.close()
            if row:
                db_title = (row['title'] or '').strip()
                db_artist = (row['artist'] or '').strip()
                db_album = (row['album'] or '').strip()
                db_duration = int(row['duration_sec'] or 0)
        except Exception:
            pass

    # 1. Archivo .lrc junto al archivo de audio
    if full_path:
        lrc_path = os.path.splitext(full_path)[0] + '.lrc'
        if os.path.isfile(lrc_path):
            try:
                with open(lrc_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lrc_content = f.read().strip()
                if len(lrc_content) > 5:
                    return _normalize_lyrics_payload(lrc_content, source='local_lrc')
            except Exception:
                pass

    # 2. Tags embebidos en MP3 / M4A / FLAC / OGG / OPUS
    lyrics_text = ''
    tag_artist = ''
    tag_title = ''
    tag_album = ''
    lower_p = full_path.lower() if full_path else ''
    try:
        if lower_p.endswith('.mp3'):
            audio = ID3(full_path)
            if 'TPE1' in audio:
                tag_artist = str(audio['TPE1']).strip()
            if 'TIT2' in audio:
                tag_title = str(audio['TIT2']).strip()
            if 'TALB' in audio:
                tag_album = str(audio['TALB']).strip()
            for key in audio.keys():
                if key.startswith('USLT') or key.startswith('SYLT'):
                    val = str(getattr(audio[key], 'text', '') or audio[key]).strip()
                    if val:
                        lyrics_text = val
                        break
        elif lower_p.endswith(('.m4a', '.mp4')):
            audio = MP4(full_path)
            if '\xa9ART' in audio and audio['\xa9ART']:
                tag_artist = str(audio['\xa9ART'][0]).strip()
            if '\xa9nam' in audio and audio['\xa9nam']:
                tag_title = str(audio['\xa9nam'][0]).strip()
            if '\xa9alb' in audio and audio['\xa9alb']:
                tag_album = str(audio['\xa9alb'][0]).strip()
            if '\xa9lyr' in audio and audio['\xa9lyr']:
                lyrics_text = str(audio['\xa9lyr'][0]).strip()
        elif lower_p.endswith(('.flac', '.ogg', '.opus', '.wv', '.aac')):
            mf = MutagenFile(full_path)
            if mf and getattr(mf, 'tags', None):
                tags = mf.tags
                for k in ('artist', 'ARTIST'):
                    if k in tags and tags[k]:
                        tag_artist = str(tags[k][0]).strip()
                        break
                for k in ('title', 'TITLE'):
                    if k in tags and tags[k]:
                        tag_title = str(tags[k][0]).strip()
                        break
                for k in ('album', 'ALBUM'):
                    if k in tags and tags[k]:
                        tag_album = str(tags[k][0]).strip()
                        break
                for k in ('lyrics', 'LYRICS', 'unsyncedlyrics', 'UNSYNCEDLYRICS', 'SYNCEDLYRICS'):
                    if k in tags and tags[k]:
                        lyrics_text = str(tags[k][0]).strip()
                        break
    except Exception:
        pass

    local_payload = _normalize_lyrics_payload(lyrics_text, source='local') if (lyrics_text and len(lyrics_text) > 5) else None
    if local_payload and local_payload.get('has_sync'):
        return local_payload

    artist = (override_artist or tag_artist or db_artist or '').strip()
    title = (override_title or tag_title or db_title or '').strip()
    album = (tag_album or db_album or '').strip()

    if (not title) and full_path:
        stem = os.path.splitext(os.path.basename(full_path))[0]
        stem = re.sub(r'^\d{1,3}\s*[-.]\s*', '', stem).strip()
        if ' - ' in stem and not artist:
            a_part, t_part = stem.split(' - ', 1)
            artist = a_part.strip()
            title = t_part.strip()
        else:
            title = stem

    # 3. Consulta en LRCLIB (get exacto -> get limpio -> search fallback)
    if title and artist.casefold() not in {'artista desconocido', 'unknown', 'desconocido'}:
        clean_artist = artist.split('•')[0].split(':')[0].split(',')[0].strip()
        clean_title = re.sub(
            r'\((?:feat|ft|with|remaster|official|audio|video|lyric|explicit|deluxe)[^)]*\)|\[[^\]]*\]',
            '',
            title,
            flags=re.IGNORECASE,
        ).strip()
        clean_title = re.sub(r'\s{2,}', ' ', clean_title).strip(' -') or title
        headers = {'User-Agent': 'Mozilla/5.0 (KrakenMediaServer/5.0.2.37)'}
        lrclib_timeout = 4 if local_payload else 7

        try:
            get_url = "https://lrclib.net/api/get"
            params1 = {'artist_name': artist, 'track_name': title}
            if album:
                params1['album_name'] = album
            if db_duration > 0:
                params1['duration'] = db_duration
            r = requests.get(get_url, params=params1, headers=headers, timeout=lrclib_timeout, verify=True)

            if r.status_code != 200 and (clean_artist != artist or clean_title != title or album):
                params2 = {'artist_name': clean_artist or artist, 'track_name': clean_title}
                if db_duration > 0:
                    params2['duration'] = db_duration
                r = requests.get(get_url, params=params2, headers=headers, timeout=lrclib_timeout, verify=True)

            if r.status_code == 200:
                data = r.json() or {}
                plain = (data.get('plainLyrics') or '').strip()
                synced = (data.get('syncedLyrics') or '').strip()
                if synced or (plain and not local_payload):
                    return {
                        'found': True,
                        'source': 'cloud',
                        'text': synced or plain,
                        'plain_text': plain or (local_payload.get('plain_text') if local_payload else _strip_lrc_timestamps(synced)),
                        'synced_text': synced,
                        'has_sync': bool(synced),
                        'artist': data.get('artistName') or artist,
                        'title': data.get('trackName') or title,
                    }

            # Fallback a /api/search cuando /api/get no da match exacto
            q_str = f"{clean_artist} {clean_title}".strip()
            if q_str:
                sr = requests.get(
                    "https://lrclib.net/api/search",
                    params={'q': q_str},
                    headers=headers,
                    timeout=lrclib_timeout,
                    verify=True,
                )
                if sr.status_code == 200:
                    cands = sr.json()
                    if isinstance(cands, list) and cands:
                        best = max(
                            cands[:10],
                            key=lambda c_item: _score_lrclib_candidate(c_item, clean_artist or artist, clean_title, db_duration),
                        )
                        if _score_lrclib_candidate(best, clean_artist or artist, clean_title, db_duration) >= 35:
                            plain = (best.get('plainLyrics') or '').strip()
                            synced = (best.get('syncedLyrics') or '').strip()
                            if synced or (plain and not local_payload):
                                return {
                                    'found': True,
                                    'source': 'cloud',
                                    'text': synced or plain,
                                    'plain_text': plain or (local_payload.get('plain_text') if local_payload else _strip_lrc_timestamps(synced)),
                                    'synced_text': synced,
                                    'has_sync': bool(synced),
                                    'artist': best.get('artistName') or artist,
                                    'title': best.get('trackName') or title,
                                }
        except Exception as e:
            print(f"⚠️ Error API LRCLIB: {e}")

    if local_payload:
        return local_payload

    return {'found': False, 'text': 'No se encontró letra.', 'artist': artist, 'title': title}


@api_bp.route('/save_lyrics_to_file', methods=['POST'])
def save_lyrics_to_file():
    try:
        from routes.media import _authorize_media_access

        data = request.get_json(silent=True) or {}
        ok, err = _require_authenticated_or_local(data)
        if not ok:
            return err
        rel_path = data.get('path')
        final_text = str(data.get('synced_text') or data.get('text') or '').strip()

        if not rel_path:
            return jsonify({'ok': False, 'error': 'Ruta inválida'})
        if not final_text:
            return jsonify({'ok': False, 'error': 'La letra está vacía'}), 400
        if len(final_text) > 200_000:
            return jsonify({'ok': False, 'error': 'La letra excede el tamaño máximo permitido'}), 413

        decoded_rel = unquote(str(rel_path)).replace('\\', '/').lstrip('/')
        rel_parts = [p for p in decoded_rel.split('/') if p]
        if any(p.startswith('.') or p.lower() in {'_tmp', '_internal', '__pycache__'} for p in rel_parts):
            return jsonify({'ok': False, 'error': 'Ruta no permitida'}), 403

        allowed_audio_exts = ('.mp3', '.m4a', '.flac', '.ogg', '.opus', '.wav', '.aac', '.wma', '.wv')
        if not decoded_rel.lower().endswith(allowed_audio_exts):
            return jsonify({'ok': False, 'error': 'Solo se pueden guardar letras en archivos de audio'}), 400

        full_path = str(validar_path(decoded_rel))

        allowed, err_resp = _authorize_media_access(decoded_rel)
        if not allowed:
            return jsonify({'ok': False, 'error': err_resp[0]}), err_resp[1]

        if not os.path.exists(full_path):
            return jsonify({'ok': False, 'error': 'Archivo no encontrado'})

        lower_p = full_path.lower()
        tag_saved = False
        has_sync = bool(_LRC_TS_RE.search(final_text))

        # 1. Guardar en MP3
        if lower_p.endswith('.mp3'):
            try:
                tags = ID3(full_path)
            except Exception:
                tags = ID3()
            tags.delall('USLT')
            tags.add(USLT(encoding=3, lang='eng', desc='Kraken', text=final_text))
            tags.save(full_path)
            tag_saved = True

        # 2. Guardar en M4A
        elif lower_p.endswith('.m4a'):
            tags = MP4(full_path)
            tags['\xa9lyr'] = [final_text]
            tags.save()
            tag_saved = True

        # 3. Guardar en FLAC
        elif lower_p.endswith('.flac'):
            from mutagen.flac import FLAC
            tags = FLAC(full_path)
            tags['LYRICS'] = final_text
            tags.save()
            tag_saved = True

        # 4. Guardar .lrc sidecar atómico si tiene sincronización LRC o si el formato no usa ID3/MP4/FLAC;
        # si se guarda letra plana dentro de tags, limpiar .lrc obsoleto para evitar que la eclipse.
        lrc_path = os.path.splitext(full_path)[0] + '.lrc'
        lrc_written = False
        if has_sync or not tag_saved:
            tmp_lrc = f"{lrc_path}.tmp.{os.getpid()}.{threading.get_ident()}"
            with open(tmp_lrc, 'w', encoding='utf-8') as f:
                f.write(final_text)
            os.replace(tmp_lrc, lrc_path)
            lrc_written = True
        elif os.path.isfile(lrc_path):
            try:
                os.remove(lrc_path)
            except OSError:
                pass

        print(f"💾 Letra guardada en: {os.path.basename(full_path)} (tag={tag_saved}, lrc={lrc_written})")
        return jsonify({'ok': True, 'has_sync': has_sync, 'tag_saved': tag_saved, 'lrc_written': lrc_written})

    except Exception as e:
        print(f"Error guardando: {e}")
        return jsonify({'ok': False, 'error': str(e)})


@api_bp.route('/api/lyrics/search', methods=['GET'])
def api_lyrics_search():
    ok, err = _require_authenticated_or_local({})
    if not ok:
        return err
    q = (request.args.get('q') or '').strip()
    artist = (request.args.get('artist') or '').strip()
    title = (request.args.get('title') or '').strip()
    query = q or f"{artist} {title}".strip()
    if not query:
        return jsonify({'ok': False, 'error': 'Ingresa título o artista para buscar'}), 400
    try:
        r = requests.get(
            "https://lrclib.net/api/search",
            params={'q': query},
            headers={'User-Agent': 'Mozilla/5.0 (KrakenMediaServer/5.0.2.37)'},
            timeout=8,
            verify=True,
        )
        if r.status_code != 200:
            return jsonify({'ok': True, 'items': []})
        raw_items = r.json()
        items = []
        if isinstance(raw_items, list):
            for it in raw_items[:12]:
                if not isinstance(it, dict):
                    continue
                synced = (it.get('syncedLyrics') or '').strip()
                plain = (it.get('plainLyrics') or '').strip()
                if not synced and not plain:
                    continue
                items.append({
                    'id': it.get('id'),
                    'title': (it.get('trackName') or it.get('name') or '').strip(),
                    'artist': (it.get('artistName') or '').strip(),
                    'album': (it.get('albumName') or '').strip(),
                    'duration': it.get('duration') or 0,
                    'has_sync': bool(synced),
                    'synced_text': synced,
                    'plain_text': plain or _strip_lrc_timestamps(synced),
                })
        return jsonify({'ok': True, 'items': items})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 502


@api_bp.route('/lyrics/<path:filename>')
def lyrics(filename, skip_access_check=False):
    try:
        decoded = unquote(filename).replace('\\', '/').lstrip('/')
        if not skip_access_check:
            from routes.media import _authorize_media_access
            allowed, err_resp = _authorize_media_access(decoded)
            if not allowed:
                return jsonify({'found': False, 'error': err_resp[0]}), err_resp[1]

        full_path = str(validar_path(decoded))

        if not os.path.exists(full_path):
            return jsonify({'found': False, 'error': 'Archivo no encontrado'})

        override_artist = (request.args.get('artist') or '').strip()
        override_title = (request.args.get('title') or '').strip()
        res = _resolve_lyrics_for_path(
            full_path,
            rel_path=decoded,
            override_artist=override_artist,
            override_title=override_title,
        )
        return jsonify(res)

    except Exception as e:
        return jsonify({'found': False, 'error': str(e)})

@api_bp.route('/api/delete_folder_batch', methods=['POST'])
def delete_folder_batch():
    data = request.json
    folder_rel_path = data.get('folder')
    
    import config
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    
    if not folder_rel_path or '..' in folder_rel_path:
        return jsonify({'error': 'Ruta invÃ¡lida'}), 400
        
    # Construimos la ruta absoluta validada dentro de DOWNLOAD_FOLDER
    try:
        folder_abs_path = str(validar_path(folder_rel_path, base=Path(config.DOWNLOAD_FOLDER).resolve()))
    except ValueError:
        return jsonify({'error': 'Ruta invÃ¡lida'}), 400
    
    if Path(folder_abs_path) == Path(config.DOWNLOAD_FOLDER).resolve():
        return jsonify({'error': 'No se puede borrar la biblioteca completa'}), 400

    if os.path.exists(folder_abs_path) and os.path.isdir(folder_abs_path):
        try:
            # A la Papelera, con todo lo de adentro; si falla no se toca la biblioteca
            with duplicates_mod.DELETE_LOCK:
                move_to_trash(folder_abs_path)
            norm_folder = str(folder_rel_path).strip().replace('\\', '/').strip('/')
            try:
                conn = get_db()
                c = conn.cursor()
                c.execute(
                    "DELETE FROM media WHERE full_folder = ? OR full_folder LIKE ? ESCAPE '!' OR rel_path LIKE ? ESCAPE '!'",
                    (norm_folder, _like_children(norm_folder), _like_children(norm_folder)),
                )
                conn.commit()
                conn.close()
            except Exception as db_err:
                print("Warning limpiando DB en delete_folder_batch:", db_err)
            try:
                import services.library as _lib_mod
                _lib_mod.BIB_CACHE = None
                _clear_library_caches()
            except Exception:
                pass
            return jsonify({'status': 'ok'})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    else:
        return jsonify({'error': 'La carpeta no existe'}), 404

_BETA_EXPIRED_MSG = "Tu período de prueba beta ha expirado. Contacta al administrador para renovar tu acceso."
_ACCOUNT_DELETED_MSG = "Tu cuenta fue eliminada por el administrador."
_SOCIAL_ACTION_PREFIXES = (
    'party_chat_', 'watch_party_sync_', 'watch_party_room_',
    'watch_party_closed_', 'watch_party_stream_changed_', 'emoji_',
    'msg_', 'recommend_', 'invite_watch_party_', 'party_joined_'
)
_USER_BROADCAST_SOCIAL_PREFIXES = ('emoji_', 'msg_', 'recommend_', 'invite_watch_party_')


def _is_email_deleted_or_revoked(email, token_iat=None):
    em_low = (email or '').strip().lower()
    if not em_low:
        return False
    if state.is_user_email_revoked(em_low, token_iat):
        return True
    try:
        deleted_emails = _load_users_vault().get('deleted_emails') or []
        return any(str(e).strip().lower() == em_low for e in deleted_emails if e)
    except Exception:
        return False


def _get_token_expiry_status(req):
    """Verifica si el token Bearer (o query JWT en media) está expirado/revocado o si la cuenta Beta ya caducó."""
    from services.auth import MEDIA_QUERY_AUTH_PREFIXES

    auth_hdr = req.headers.get('Authorization', '')
    token = auth_hdr[7:].strip() if auth_hdr.startswith('Bearer ') else ''
    if not token and req.path.startswith(MEDIA_QUERY_AUTH_PREFIXES):
        q_tok = (req.args.get('token') or '').strip()
        if '.' in q_tok:
            token = q_tok
    if not token:
        return (False, None)

    valid, payload, expired_or_revoked = inspect_token_status(token)
    if expired_or_revoked:
        if payload and _is_email_deleted_or_revoked(payload.get('email'), payload.get('iat')):
            return (True, _ACCOUNT_DELETED_MSG)
        return (True, _BETA_EXPIRED_MSG)
    if not valid or not payload:
        return (False, None)

    email = (payload.get('email') or '').strip()
    if not email:
        return (False, None)

    if _is_email_deleted_or_revoked(email, payload.get('iat')):
        return (True, _ACCOUNT_DELETED_MSG)

    now = time.time()
    cached_exp = None
    found_in_cache = False
    with USERS_LOCK:
        for u_data in ACTIVE_USERS.values():
            if (u_data.get('email') or '').lower() == email.lower():
                found_in_cache = True
                cached_exp = u_data.get('trial_expires_at')
                break
    if found_in_cache:
        if cached_exp and now > cached_exp:
            return (True, _BETA_EXPIRED_MSG)
        return (False, None)

    conn = None
    try:
        conn = get_db()
        cols = [r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
        if 'trial_expires_at' in cols:
            row = conn.execute(
                "SELECT trial_expires_at FROM users WHERE email = ? COLLATE NOCASE",
                (email,)
            ).fetchone()
            if row and row['trial_expires_at'] and now > row['trial_expires_at']:
                return (True, _BETA_EXPIRED_MSG)
    except Exception:
        pass
    finally:
        if conn:
            conn.close()
    return (False, None)


def _is_request_superadmin(data=None):
    """
    True si la sesión es de un administrador. El PIN no da poderes de administración: solo abre el +18.
    Única excepción, para no quedarse fuera del servidor: en el propio equipo, sin sesión iniciada y con el PIN.
    """
    is_exp, _ = _get_token_expiry_status(request)
    if is_exp:
        return False
    user_email = get_user_from_request(request)
    if not user_email:
        has_auth_hdr = bool(request.headers.get('Authorization', '').strip())
        return not has_auth_hdr and _is_direct_local_request() and _has_valid_master_pin(data)
    conn = None
    try:
        conn = get_db()
        row = conn.execute(
            "SELECT is_superadmin FROM users WHERE email = ? COLLATE NOCASE",
            (user_email,)
        ).fetchone()
        return bool(row and row['is_superadmin'])
    except Exception:
        return False
    finally:
        if conn:
            conn.close()


def _admin_error(data=None):
    """None si quien pide es administrador; si no, la respuesta de error lista para devolver."""
    is_exp, exp_msg = _get_token_expiry_status(request)
    if is_exp:
        return jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403
    if _is_request_superadmin(data):
        return None
    if get_user_from_request(request):
        return jsonify({'ok': False, 'error': 'Solo el administrador puede hacer esto'}), 403
    if _is_direct_local_request():
        return jsonify({'ok': False, 'error': 'Inicia sesión como administrador o escribe el PIN'}), 401
    return jsonify({'ok': False, 'error': 'Inicia sesión como administrador'}), 401


def _require_admin_or_local(data=None):
    """Permite acciones administrativas al administrador o al propio equipo sin sesión externa."""
    is_exp, exp_msg = _get_token_expiry_status(request)
    if is_exp:
        return (False, (jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403))
    if _is_request_superadmin(data):
        return (True, None)
    has_auth_hdr = bool(request.headers.get('Authorization', '').strip())
    if _is_direct_local_request() and not has_auth_hdr:
        return (True, None)
    return (False, (jsonify({'ok': False, 'error': 'Acción reservada para el administrador'}), 403))


def _require_authenticated_or_local(data=None):
    """Exige usuario autenticado no expirado, o acceso directo en loopback sin token."""
    is_exp, exp_msg = _get_token_expiry_status(request)
    if is_exp:
        return (False, (jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403))
    if get_user_from_request(request) or _is_request_superadmin(data):
        return (True, None)
    has_auth_hdr = bool(request.headers.get('Authorization', '').strip())
    if _is_direct_local_request() and not has_auth_hdr:
        return (True, None)
    return (False, (jsonify({'ok': False, 'error': 'Inicia sesión en Kraken para realizar esta acción'}), 401))


def _is_public_http_url_safe(raw_url):
    """Previene SSRF rechazando localhost, IPs privadas/reservadas y dominios locales."""
    if not raw_url or not isinstance(raw_url, str):
        return False
    try:
        parsed = urllib.parse.urlparse(raw_url.strip())
    except Exception:
        return False
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        return False
    if parsed.username or parsed.password:
        return False
    try:
        if parsed.port not in (None, 80, 443):
            return False
    except ValueError:
        return False
    host = parsed.hostname.strip().lower()
    if host in {'localhost', 'localhost.localdomain'} or host.endswith(('.local', '.internal', '.lan', '.home')):
        return False

    def _ip_is_public(ip_str):
        try:
            ip_obj = ipaddress.ip_address(ip_str.split('%', 1)[0])
        except ValueError:
            return False
        return not (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        )

    try:
        ipaddress.ip_address(host)
        return _ip_is_public(host)
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    if not infos:
        return False
    for info in infos:
        addr = info[4][0] if info and len(info) > 4 and info[4] else ''
        if not addr or not _ip_is_public(addr):
            return False
    return True


def _resolve_playlist_owner(data=None):
    """Resuelve propietario seguro de playlists sin permitir suplantación de otro usuario."""
    is_exp, exp_msg = _get_token_expiry_status(request)
    if is_exp:
        return (None, (jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403))
    auth_email = get_user_from_request(request)
    req_owner = str((data or {}).get('owner') or '').strip()
    if _is_request_superadmin(data):
        return (req_owner or auth_email or 'public', None)
    if auth_email:
        if req_owner and req_owner.lower() not in (auth_email.lower(), 'public'):
            return (None, (jsonify({'ok': False, 'error': 'No puedes modificar playlists de otro usuario'}), 403))
        if req_owner and req_owner.lower() == 'public':
            return (None, (jsonify({'ok': False, 'error': 'Solo el administrador puede modificar playlists públicas'}), 403))
        return (auth_email, None)
    has_auth_hdr = bool(request.headers.get('Authorization', '').strip())
    if _is_direct_local_request() and not has_auth_hdr:
        return (req_owner or 'public', None)
    return (None, (jsonify({'ok': False, 'error': 'Inicia sesión para gestionar playlists'}), 401))


def _purge_user_sessions_unlocked(email=None, session_id=None):
    """Elimina sesiones activas (debe llamarse con USERS_LOCK tomado o toma internamente según helper)."""
    removed_sids = []
    if session_id and session_id in ACTIVE_USERS:
        removed_sids.append(session_id)
    if email:
        em_low = email.lower().strip()
        for sid, u_data in list(ACTIVE_USERS.items()):
            if (u_data.get('email') or '').lower().strip() == em_low and sid not in removed_sids:
                removed_sids.append(sid)
    for sid in removed_sids:
        ACTIVE_USERS.pop(sid, None)
        PENDING_COMMANDS.pop(sid, None)
        REMOTE_CONTROL_LINKS.pop(sid, None)
    for c_sid, t_sid in list(REMOTE_CONTROL_LINKS.items()):
        if t_sid in removed_sids:
            REMOTE_CONTROL_LINKS.pop(c_sid, None)
    return removed_sids


@api_bp.route('/api/events')
def stream_session_events():
    """Stream SSE de comandos en tiempo real para una sesión del radar."""
    import queue as _queue
    sid = (request.args.get('sid') or '').strip()
    if not sid:
        return jsonify({'ok': False, 'error': 'sid requerido'}), 400

    with USERS_LOCK:
        target_session = ACTIVE_USERS.get(sid)
        owner_email = (target_session.get('email') or '').strip().lower() if target_session else ''

    if owner_email:
        req_email = (get_user_from_request(request) or '').strip().lower()
        is_direct = _is_direct_local_request() and not request.headers.get('Authorization')
        if not is_direct and (not req_email or (req_email != owner_email and not _is_request_superadmin())):
            return jsonify({'ok': False, 'error': 'No autorizado para esta sesión'}), 403

    sub_q = state.subscribe_session_events(sid)
    if sub_q is None:
        return jsonify({'ok': False, 'error': 'Demasiadas pantallas con avisos en vivo'}), 503

    def _event_stream():
        try:
            # Los pendientes se envían pero no se quitan de la cola: si esta conexión está caída,
            # /status los entrega igual. El cliente descarta los repetidos por 'id'.
            yield ": ok\n\n"
            now = time.time()
            with USERS_LOCK:
                backlog = [cmd for cmd in PENDING_COMMANDS.get(sid, []) if now - cmd.get('time', 0) < 30]
            for cmd in backlog:
                yield f"data: {json.dumps(cmd)}\n\n"

            while True:
                try:
                    cmd = sub_q.get(timeout=10)
                    yield f"data: {json.dumps(cmd)}\n\n"
                except _queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            state.unsubscribe_session_events(sid, sub_q)

    resp = Response(_event_stream(), mimetype='text/event-stream')
    # También si la pantalla se fue antes de empezar a leer: ahí el generador no llega a su finally.
    resp.call_on_close(lambda: state.unsubscribe_session_events(sid, sub_q))
    resp.headers['Cache-Control'] = 'no-cache, no-transform'
    resp.headers['X-Accel-Buffering'] = 'no'
    return resp


@api_bp.route('/control', methods=['POST'])
def remote_control():
    is_expired, exp_msg = _get_token_expiry_status(request)
    if is_expired:
        return jsonify({'status': 'error', 'auth_expired': True, 'expired': True, 'msg': exp_msg, 'error': exp_msg}), 403

    data = request.json or {}
    target_sid = data.get('target')
    action = data.get('action')
    from_name = data.get('from_name', 'Alguien')
    from_email = data.get('from_email', '')
    from_sid = data.get('from_sid', '')
    
    if target_sid and action:
        if str(action).startswith(('admin_force_stop_', 'auth_expired', 'force_logout_')) and not _is_request_superadmin(data):
            return jsonify({'status': 'error', 'msg': 'Acción reservada para el administrador'}), 403
        # Validación de seguridad: Comandos de control de reproducción y hardware
        # solo se permiten entre dispositivos autentificados de la misma cuenta o por el SuperAdmin.
        is_social_action = action.startswith(_SOCIAL_ACTION_PREFIXES)
        auth_hdr = request.headers.get('Authorization', '')
        jwt_payload = verify_token(auth_hdr[7:]) if auth_hdr.startswith('Bearer ') else None
        is_pin_admin = _is_request_superadmin(data)

        recipient_sids = []
        with USERS_LOCK:
            target_data = ACTIVE_USERS.get(target_sid)
            sender_data = ACTIVE_USERS.get(from_sid) if from_sid else None

            if not is_social_action and not jwt_payload and not is_pin_admin:
                return jsonify({'status': 'error', 'msg': 'Autenticación requerida para control remoto'}), 403

            if target_data and not is_social_action:
                t_email = (target_data.get('email') or '').lower().strip()
                s_email = ((jwt_payload.get('email') if jwt_payload else '') or '').lower().strip()
                if not is_pin_admin and (not s_email or s_email != t_email):
                    return jsonify({'status': 'error', 'msg': 'No tienes permisos para controlar este dispositivo'}), 403

            if not target_data and not is_social_action:
                return jsonify({'status': 'error', 'offline': True, 'msg': 'Ese dispositivo está apagado o sin conexión'}), 409

            safe_from_email = (jwt_payload.get('email') if jwt_payload else '') or from_email
            command = {
                'id': secrets.token_hex(6),
                'action': action,
                'time': time.time(),
                'from_name': from_name,
                'from_email': safe_from_email,
                'from_sid': from_sid
            }

            recipient_sids.append(target_sid)

            # Entregar acciones sociales a TODAS las sesiones activas del usuario destinatario
            if action.startswith(_USER_BROADCAST_SOCIAL_PREFIXES) and target_data:
                t_email = (target_data.get('email') or '').lower().strip()
                if t_email:
                    for other_sid, other_data in ACTIVE_USERS.items():
                        if (
                            other_sid not in recipient_sids
                            and other_sid != from_sid
                            and (other_data.get('email') or '').lower().strip() == t_email
                        ):
                            recipient_sids.append(other_sid)

            # Sincronizar mensajes de chat, sync y unión a Watch Party con controladores y pantallas vinculadas (Cine Remote / Segunda Pantalla)
            if action.startswith(('party_chat_', 'watch_party_sync_', 'party_joined_', 'watch_party_room_', 'watch_party_closed_', 'watch_party_stream_changed_')):
                for c_sid, t_sid in list(REMOTE_CONTROL_LINKS.items()):
                    if t_sid == target_sid and c_sid != from_sid and c_sid not in recipient_sids:
                        recipient_sids.append(c_sid)
                    elif c_sid == target_sid and t_sid != from_sid and t_sid not in recipient_sids:
                        recipient_sids.append(t_sid)

        state.track_command(command['id'])
        queue_size = 0
        for rec_sid in recipient_sids:
            q_sz = state.enqueue_session_command(rec_sid, command)
            if rec_sid == target_sid:
                queue_size = q_sz

        return jsonify({'status': 'sent', 'target': target_sid, 'delivered_to': len(recipient_sids), 'action': action, 'queued': queue_size, 'id': command['id']})
    
    return jsonify({'status': 'error', 'msg': 'Faltan datos'})

@api_bp.route('/api/control/receipt')
def remote_control_receipt():
    """¿El aparato ya recogió la orden? El identificador es aleatorio y solo lo conoce quien la envió."""
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    return jsonify({'ok': True, 'received': state.command_received(request.args.get('id', ''))})


@api_bp.route('/api/devices')
def list_devices():
    """Dispositivos propios (también apagados) y, solo para el administrador, los conectados de otras personas."""
    email = (get_user_from_request(request) or '').strip().lower()
    if not email:
        return jsonify({'ok': False, 'error': 'Inicia sesión para ver tus dispositivos'}), 401
    this_sid = request.args.get('sid', '')
    now = time.time()
    with USERS_LOCK:
        live = {sid: dict(d) for sid, d in ACTIVE_USERS.items() if now - d.get('last_ping', 0) <= 25}

    def _now(data):
        return {k: data.get(k) for k in ('song', 'artist', 'path', 'time', 'duration', 'is_playing', 'volume', 'media_type')}

    mine = devices.list_for(email)
    for dev in mine:
        data = live.get(dev['id'])
        if data and (data.get('email') or '').strip().lower() != email:
            data = None
        dev['online'] = bool(data)
        dev['is_this'] = dev['id'] == this_sid
        dev['now'] = _now(data) if data else None
    # En el teléfono, `tv_…` es su reproductor nativo: solo existe mientras hay un video abierto.
    mine = [d for d in mine if d['online'] or d['type'] != 'mobile' or not d['id'].startswith('tv_')]
    mine.sort(key=lambda d: (not d['is_this'], not d['online'], -d['last_seen']))
    mine = devices.merge_repeated(mine)
    payload = {'ok': True, 'devices': mine, 'now': now, 'is_admin': False}

    if _is_request_superadmin():
        people = {}
        for sid, data in live.items():
            other = (data.get('email') or '').strip().lower()
            if not other or other == email:
                continue
            person = people.setdefault(other, {'email': other, 'name': data.get('name') or other, 'devices': []})
            person['devices'].append({
                'id': sid, 'name': devices.custom_name(other, sid) or data.get('device_name') or 'Dispositivo',
                'type': data.get('device_type', ''), 'online': True, 'is_this': False, 'now': _now(data)})
        payload['is_admin'] = True
        payload['people'] = sorted(people.values(), key=lambda p: p['name'].lower())
    return jsonify(payload)


@api_bp.route('/api/devices/rename', methods=['POST'])
def rename_device():
    email = get_user_from_request(request)
    if not email:
        return jsonify({'ok': False, 'error': 'Inicia sesión'}), 401
    data = request.get_json(silent=True) or {}
    if not devices.rename(email, str(data.get('id') or ''), data.get('name')):
        return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 404
    return jsonify({'ok': True})


@api_bp.route('/api/devices/forget', methods=['POST'])
def forget_device():
    email = (get_user_from_request(request) or '').strip().lower()
    if not email:
        return jsonify({'ok': False, 'error': 'Inicia sesión'}), 401
    device_id = str((request.get_json(silent=True) or {}).get('id') or '')
    with USERS_LOCK:
        data = ACTIVE_USERS.get(device_id) or {}
    if (data.get('email') or '').strip().lower() == email and time.time() - data.get('last_ping', 0) <= 25:
        return jsonify({'ok': False, 'error': 'Está encendido: ciérralo o cierra sesión en él antes de quitarlo'}), 409
    repeated = devices.repeated_ids(email, device_id)
    if not devices.forget(email, device_id):
        return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 404
    with USERS_LOCK:
        live = {sid for sid, d in ACTIVE_USERS.items() if time.time() - d.get('last_ping', 0) <= 25}
    for other in repeated:
        if other not in live:
            devices.forget(email, other)
    return jsonify({'ok': True})


@api_bp.route('/api/devices/queue', methods=['GET', 'POST'])
def device_queue():
    """La cola de un aparato: la publica él mismo y solo la leen su dueño y el administrador."""
    email = (get_user_from_request(request) or '').strip().lower()
    if not email:
        return jsonify({'ok': False, 'error': 'Inicia sesión'}), 401
    body = request.get_json(silent=True) if request.method == 'POST' else None
    body = body if isinstance(body, dict) else {}
    sid = str(body.get('sid') or request.args.get('sid') or '')
    allowed = request.method == 'GET' and _is_request_superadmin()
    with USERS_LOCK:
        data = ACTIVE_USERS.get(sid)
        if not data or not (allowed or (data.get('email') or '').strip().lower() == email):
            return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 404
        if request.method == 'GET':
            queue = data.get('queue') or {'rev': '', 'items': []}
            return jsonify({'ok': True, **queue})
        items = body.get('items')
        items = [i for i in (items if isinstance(items, list) else []) if isinstance(i, dict) and i.get('path')][:100]
        data['queue'] = {
            'rev': str(body.get('rev') or '')[:40],
            'items': [{k: str(i.get(k) or '')[:500] for k in ('path', 'title', 'artist')} for i in items],
        }
    return jsonify({'ok': True})


@api_bp.route('/device/control/link', methods=['POST'])
def link_remote_controller():
    is_expired, exp_msg = _get_token_expiry_status(request)
    if is_expired:
        return jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403

    data = request.json or {}
    controller_sid = data.get('controller_sid')
    target_sid = data.get('target_sid')

    if not controller_sid or not target_sid:
        return jsonify({'ok': False, 'error': 'controller_sid y target_sid son requeridos'}), 400

    if controller_sid == target_sid:
        return jsonify({'ok': False, 'error': 'No puedes controlarte a ti mismo'}), 400

    auth_hdr = request.headers.get('Authorization', '')
    jwt_payload = verify_token(auth_hdr[7:]) if auth_hdr.startswith('Bearer ') else None
    is_pin_admin = _is_request_superadmin(data)

    if not jwt_payload and not is_pin_admin:
        return jsonify({'ok': False, 'error': 'No tienes permisos para controlar este dispositivo'}), 403

    with USERS_LOCK:
        if controller_sid not in ACTIVE_USERS:
            return jsonify({'ok': False, 'error': 'El controlador ya no está en línea'}), 404
        if target_sid not in ACTIVE_USERS:
            return jsonify({'ok': False, 'error': 'El dispositivo destino ya no está en línea'}), 404

        controller_data = ACTIVE_USERS[controller_sid]
        target_data = dict(ACTIVE_USERS[target_sid])

        # Seguridad: Solo permitir control remoto a dispositivos de la misma cuenta o por el SuperAdmin
        c_email = ((jwt_payload.get('email') if jwt_payload else '') or '').lower().strip()
        t_email = (target_data.get('email') or '').lower().strip()
        own_controller = (controller_data.get('email') or '').lower().strip() == c_email

        if not is_pin_admin and (not c_email or c_email != t_email or not own_controller):
            return jsonify({'ok': False, 'error': 'No tienes permisos para controlar este dispositivo'}), 403

        REMOTE_CONTROL_LINKS[controller_sid] = target_sid

    return jsonify({
        'ok': True,
        'controller_sid': controller_sid,
        'target_sid': target_sid,
        'target': {
            'session_id': target_sid,
            'name': target_data.get('name', 'Dispositivo'),
            'device_name': target_data.get('device_name', ''),
            'device_type': target_data.get('device_type', 'unknown')
        }
    })

@api_bp.route('/device/control/unlink', methods=['POST'])
def unlink_remote_controller():
    is_expired, exp_msg = _get_token_expiry_status(request)
    if is_expired:
        return jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403

    data = request.json or {}
    controller_sid = data.get('controller_sid')

    if not controller_sid:
        return jsonify({'ok': False, 'error': 'controller_sid es requerido'}), 400

    req_email = (get_user_from_request(request) or '').strip().lower()
    is_direct = _is_direct_local_request() and not request.headers.get('Authorization')
    with USERS_LOCK:
        ctrl = ACTIVE_USERS.get(controller_sid)
        ctrl_email = (ctrl.get('email') or '').strip().lower() if ctrl else ''
        if not is_direct and ctrl_email and req_email != ctrl_email and not _is_request_superadmin(data):
            return jsonify({'ok': False, 'error': 'No autorizado'}), 403
        removed = REMOTE_CONTROL_LINKS.pop(controller_sid, None)

    return jsonify({'ok': True, 'removed': bool(removed)})

@api_bp.route('/assets/<path:filename>')
def serve_assets(filename):
    # Esto le dice a Python: "Busca en la carpeta 'assets' junto a app.py"
    assets_folder = os.path.join(BASE_DIR, 'assets')
    return send_from_directory(assets_folder, filename)

@api_bp.route('/proxy_thumb')
def proxy_thumb():
    url = request.args.get('url')
    if not url:
        return "No URL", 400
    if not _is_public_http_url_safe(url):
        return "URL no permitida", 403
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        cur_url = url
        r = None
        for _hop in range(4):
            if not _is_public_http_url_safe(cur_url):
                return "URL no permitida", 403
            r = requests.get(cur_url, headers=headers, stream=True, timeout=5, allow_redirects=False)
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get('Location'):
                cur_url = urllib.parse.urljoin(cur_url, r.headers.get('Location'))
                r.close()
                continue
            break
        if r is None or r.status_code >= 400:
            if r is not None:
                r.close()
            return "Error", 502
        ctype = (r.headers.get('Content-Type') or '').split(';', 1)[0].strip().lower()
        if ctype and not (ctype.startswith('image/') or ctype == 'application/octet-stream'):
            r.close()
            return "Tipo no permitido", 403
        max_bytes = 10 * 1024 * 1024
        buf = bytearray()
        try:
            for chunk in r.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    return "Imagen demasiado grande", 413
        finally:
            r.close()
        return Response(bytes(buf), mimetype=r.headers.get('Content-Type'))
    except Exception as e:
        print("Error en /proxy_thumb:", e, "URL:", url)
        return "Error", 500

@api_bp.route('/manifest.json')
def manifest():
    return jsonify({
        "name": "KRAKEN Media",
        "short_name": "KRAKEN",
        "start_url": "/",
        "display": "standalone",
        "orientation": "any",
        "background_color": "#020617",
        "theme_color": "#10b981",
        "icons": [
            {"src": "/assets/kraken-192.png?v=5.0.2.39", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/assets/kraken-512.png?v=5.0.2.39", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/assets/kraken-maskable-512.png?v=5.0.2.39", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            {"src": "/assets/kraken.ico?v=5.0.2.39", "sizes": "16x16 24x24 32x32 48x48 64x64 128x128 256x256", "type": "image/x-icon"}
        ]
    })

@api_bp.route('/historial')
def historial():
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    try:
        limit = max(1, min(5000, int(request.args.get('limit', 200))))
    except (TypeError, ValueError):
        return jsonify({'error': 'limit inválido'}), 400
    h = load_json(HISTORY_FILE)
    items = list(h.items())[-limit:]
    return jsonify(dict(items))


@api_bp.route('/borrar_historial', methods=['POST'])
def borrar_historial():
    data = request.get_json(silent=True) or {}
    ok, err = _require_admin_or_local(data)
    if not ok:
        return err
    if not data.get('id'):
        return jsonify({'error': 'id requerido'}), 400
    return jsonify({'ok': True, 'removed': _forget_download_history(ids=[data['id']])})

@api_bp.route('/playlist/remove_item', methods=['POST'])
def remove_playlist_item():
    try:
        data = request.get_json(silent=True) or {}
        owner, err = _resolve_playlist_owner(data)
        if err:
            return err
        pl_name = data.get('playlist')
        file_path = unquote(data.get('file') or '')
        if not pl_name or not file_path:
            return jsonify({"ok": False, "error": "Datos incompletos"}), 400
        
        conn = get_db()
        c = conn.cursor()
        
        c.execute("SELECT id FROM playlists WHERE name = ? AND owner_email = ?", (pl_name, owner))
        row = c.fetchone()
        if row:
            pl_id = row['id']
            path_col = _playlist_items_path_col(c)
            # Borrar la coincidencia exacta
            c.execute(f"DELETE FROM playlist_items WHERE playlist_id = ? AND {path_col} = ?", (pl_id, file_path))
            conn.commit()
            if c.rowcount > 0:
                conn.close()
                _clear_library_caches()
                return jsonify({"ok": True})
            else:
                conn.close()
                return jsonify({"ok": False, "error": "Archivo no encontrado en la playlist"})
        
        conn.close()
            
    except Exception as e:
        print(f"âŒ Error borrando de playlist: {e}")
        import traceback
        traceback.print_exc()
        
    return jsonify({"ok": False, "error": "No coincide el nombre"})

@api_bp.route('/clean_ghosts', methods=['POST'])
def clean_ghosts():
    ok, err = _require_admin_or_local(request.get_json(silent=True) or {})
    if not ok:
        return err
    existing_filenames = set()
    for _, dirs, files in os.walk(config.DOWNLOAD_FOLDER):
        dirs[:] = [d for d in dirs if not utils.is_ignored_os_entry(d)]
        existing_filenames.update(f for f in files if not utils.is_ignored_os_entry(f))

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT uid, filename, title FROM downloads_history")
    rows = c.fetchall()
    
    uids_to_del = []
    names_deleted = []
    
    for row in rows:
        fname = row['filename']
        if fname and fname not in existing_filenames:
            uids_to_del.append(row['uid'])
            names_deleted.append(row['title'] or fname)
            
    if uids_to_del:
        # SQlite limit is usually 999 variables per query, so we do it in chunks
        chunk_size = 900
        for i in range(0, len(uids_to_del), chunk_size):
            chunk = uids_to_del[i:i + chunk_size]
            placeholders = ','.join(['?'] * len(chunk))
            c.execute(f"DELETE FROM downloads_history WHERE uid IN ({placeholders})", chunk)
        conn.commit()
        
    conn.close()
    return jsonify({"ok": True, "count": len(uids_to_del), "names": names_deleted})

@api_bp.route('/log_play', methods=['POST'])
def log_play():
    data = request.get_json(silent=True) or {}
    path = (data.get('path') or '').strip().replace('\\', '/').lstrip('/')
    if not path:
        return jsonify({"error": "No path"}), 400
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        now_ts = time.time()
        user_email = get_user_from_request(request) or 'local'

        # Update play count in media table
        c.execute('''
            UPDATE media 
            SET play_count = COALESCE(play_count, 0) + 1, last_played = ?
            WHERE rel_path = ? OR rel_path = ?
        ''', (now_ts, path, path.replace('/', '\\')))

        # Get track info for history
        c.execute(
            'SELECT title, artist, duration_sec FROM media WHERE rel_path = ? OR rel_path = ? LIMIT 1',
            (path, path.replace('/', '\\')),
        )
        row = c.fetchone()
        title = row['title'] if row else os.path.basename(path)
        artist = row['artist'] if row else None
        duration_sec = row['duration_sec'] if row else 0

        # Insert into play_history (rellena columnas modernas y legacy)
        c.execute('''
            INSERT INTO play_history (user_email, media_path, track_path, title, artist, duration_sec, played_at, duration_watched)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_email, path, path, title, artist, duration_sec, now_ts, duration_sec or 0))

        conn.commit()

        dev_name = str(data.get('device_name') or '').strip()
        dev_type = str(data.get('device_type') or '').strip()
        req_sid = str(data.get('sid') or '').strip()
        if (not dev_name or not dev_type) and (req_sid or user_email):
            with USERS_LOCK:
                u_info = ACTIVE_USERS.get(req_sid) if req_sid else None
                if not u_info and user_email and user_email != 'local':
                    for cand in ACTIVE_USERS.values():
                        if str(cand.get('email') or '').strip().lower() == user_email.lower():
                            u_info = cand
                            break
                if u_info:
                    dev_name = dev_name or str(u_info.get('device_name') or '').strip()
                    dev_type = dev_type or str(u_info.get('device_type') or '').strip()
        dev_name, dev_type = _infer_device_from_ua(request.headers.get('User-Agent', ''), dev_name, dev_type)
        record_user_activity(
            event_type='play_audio',
            user_email='' if user_email == 'local' else user_email,
            title=title or os.path.basename(path),
            subtitle=artist or '',
            media_path=path,
            media_type='audio',
            device_name=dev_name,
            device_type=dev_type,
            playback_mode='Direct Play',
            ip_address=_get_client_ip(),
            dedup_seconds=45,
        )
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        if conn:
            conn.close()


@api_bp.route('/api/stats')
def get_stats():
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        
        # 1. Audio stats from last 30 days
        thirty_days_ago = time.time() - (30 * 24 * 60 * 60)
        c.execute('''
            SELECT COALESCE(NULLIF(ph.artist, ''), m.artist) as artist_name,
                   COUNT(*) as plays,
                   SUM(COALESCE(NULLIF(ph.duration_sec, 0), ph.duration_watched, m.duration_sec, 0)) as total_time
            FROM play_history ph
            LEFT JOIN media m ON COALESCE(NULLIF(ph.track_path, ''), ph.media_path) = m.rel_path
            WHERE ph.played_at > ? AND COALESCE(NULLIF(ph.artist, ''), m.artist) IS NOT NULL
            GROUP BY artist_name
            ORDER BY plays DESC
            LIMIT 10
        ''', (thirty_days_ago,))
        top_artists = [{"artist": r[0], "plays": r[1], "total_time": r[2] or 0} for r in c.fetchall()]
        
        c.execute('''
            SELECT COALESCE(NULLIF(ph.title, ''), m.title, m.filename) as track_title,
                   COALESCE(NULLIF(ph.artist, ''), m.artist) as track_artist,
                   COUNT(*) as plays
            FROM play_history ph
            LEFT JOIN media m ON COALESCE(NULLIF(ph.track_path, ''), ph.media_path) = m.rel_path
            WHERE ph.played_at > ? AND COALESCE(NULLIF(ph.title, ''), m.title, m.filename) IS NOT NULL
            GROUP BY COALESCE(NULLIF(ph.track_path, ''), ph.media_path)
            ORDER BY plays DESC
            LIMIT 20
        ''', (thirty_days_ago,))
        top_tracks = [{"title": r[0], "artist": r[1], "plays": r[2]} for r in c.fetchall()]
        
        c.execute('''
            SELECT COUNT(*) as total_plays,
                   SUM(COALESCE(NULLIF(ph.duration_sec, 0), ph.duration_watched, m.duration_sec, 0)) as total_time
            FROM play_history ph
            LEFT JOIN media m ON COALESCE(NULLIF(ph.track_path, ''), ph.media_path) = m.rel_path
            WHERE ph.played_at > ?
        ''', (thirty_days_ago,))
        row = c.fetchone()
        total_plays = row[0] or 0
        total_time = row[1] or 0

        # Top Audio Genres
        c.execute('''
            SELECT genre, COUNT(*) as cnt
            FROM media
            WHERE media_type = 'audio' AND genre IS NOT NULL AND genre != ''
            GROUP BY genre
            ORDER BY cnt DESC
            LIMIT 8
        ''')
        audio_genres = [{"genre": r[0].split(',')[0].strip(), "count": r[1]} for r in c.fetchall()]
        
        # 2. Video stats from user_progress & media
        try:
            c.execute('''
                SELECT COUNT(*) as watched_items,
                       SUM(progress_seconds) as total_watch_sec,
                       SUM(CASE WHEN is_finished = 1 THEN 1 ELSE 0 END) as completed_items
                FROM user_progress
            ''')
            v_row = c.fetchone()
            video_watched_items = (v_row[0] or 0) if v_row else 0
            video_total_time_sec = (v_row[1] or 0) if v_row else 0
            video_completed_items = (v_row[2] or 0) if v_row else 0
        except Exception:
            video_watched_items, video_total_time_sec, video_completed_items = 0, 0, 0

        try:
            c.execute('''
                SELECT m.genre, COUNT(*) as cnt
                FROM user_progress up
                JOIN media m ON up.media_id = m.id
                WHERE m.genre IS NOT NULL AND m.genre != ''
                GROUP BY m.genre
                ORDER BY cnt DESC
                LIMIT 8
            ''')
            video_top_genres = [{"genre": r[0].split(',')[0].strip(), "count": r[1]} for r in c.fetchall()]
        except Exception:
            video_top_genres = []

        if not video_top_genres:
            try:
                c.execute('''
                    SELECT genre, COUNT(*) as cnt
                    FROM media
                    WHERE media_type = 'video' AND genre IS NOT NULL AND genre != ''
                    GROUP BY genre
                    ORDER BY cnt DESC
                    LIMIT 8
                ''')
                video_top_genres = [{"genre": r[0].split(',')[0].strip(), "count": r[1]} for r in c.fetchall()]
            except Exception:
                video_top_genres = []

        try:
            c.execute('''
                SELECT tmdb_director, COUNT(*) as cnt
                FROM media
                WHERE media_type = 'video' AND tmdb_director IS NOT NULL AND tmdb_director != ''
                GROUP BY tmdb_director
                ORDER BY cnt DESC
                LIMIT 8
            ''')
            top_directors = [{"director": r[0].split(',')[0].strip(), "count": r[1]} for r in c.fetchall()]
        except Exception:
            top_directors = []

        # 3. Global totals
        try:
            c.execute("SELECT COUNT(*), SUM(size_bytes) FROM media WHERE media_type = 'audio'")
            a_tot = c.fetchone() or (0, 0)
            c.execute("SELECT COUNT(*), SUM(size_bytes) FROM media WHERE media_type = 'video'")
            v_tot = c.fetchone() or (0, 0)
            c.execute("SELECT COUNT(*) FROM media WHERE media_type = 'video' AND folder_type = 'movie'")
            total_movies = (c.fetchone() or [0])[0]
            c.execute("SELECT COUNT(DISTINCT artist) FROM media WHERE media_type = 'audio' AND artist IS NOT NULL")
            distinct_artists = (c.fetchone() or [0])[0]
            c.execute("SELECT COUNT(DISTINCT album) FROM media WHERE media_type = 'audio' AND album IS NOT NULL")
            distinct_albums = (c.fetchone() or [0])[0]
            c.execute("SELECT COUNT(*) FROM media WHERE media_type = 'audio' AND rating = 1")
            favs_audio = (c.fetchone() or [0])[0]
            c.execute("SELECT COUNT(*) FROM media WHERE media_type = 'video' AND rating = 1")
            favs_video = (c.fetchone() or [0])[0]
        except Exception:
            a_tot = (0, 0)
            v_tot = (0, 0)
            total_movies, distinct_artists, distinct_albums, favs_audio, favs_video = 0, 0, 0, 0, 0

        conn.close()
        
        audio_bytes_val = a_tot[1] or 0
        video_bytes_val = v_tot[1] or 0

        return jsonify({
            "ok": True,
            "period_days": 30,
            "total_plays": total_plays,
            "total_time_sec": total_time,
            "top_artists": top_artists,
            "top_tracks": top_tracks,
            "audio_genres": audio_genres,
            "audio": {
                "total_plays": total_plays,
                "total_time_sec": total_time,
                "top_artists": top_artists,
                "top_tracks": top_tracks,
                "top_genres": audio_genres
            },
            "video": {
                "watched_items": video_watched_items,
                "watched_videos": video_watched_items,
                "total_time_sec": video_total_time_sec,
                "total_watch_hours": round(video_total_time_sec / 3600.0, 1),
                "completed_items": video_completed_items,
                "completed_videos": video_completed_items,
                "total_movies": total_movies or (v_tot[0] or 0),
                "top_genres": video_top_genres,
                "top_directors": top_directors
            },
            "global": {
                "audio_count": a_tot[0] or 0,
                "audio_bytes": audio_bytes_val,
                "audio_bytes_gb": round(audio_bytes_val / (1024 ** 3), 1),
                "video_count": v_tot[0] or 0,
                "video_bytes": video_bytes_val,
                "video_bytes_gb": round(video_bytes_val / (1024 ** 3), 1),
                "distinct_artists": distinct_artists,
                "distinct_albums": distinct_albums,
                "favs_audio": favs_audio,
                "audio_favs": favs_audio,
                "favs_video": favs_video,
                "video_favs": favs_video
            }
        })
    except Exception as e:
        return jsonify({"error": str(e), "top_artists": [], "top_tracks": []})
    finally:
        if conn:
            conn.close()


@api_bp.route('/borrar_masivo', methods=['POST'])
def borrar_masivo():
    data = request.json or {}
    paths = data.get('paths', [])
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    deleted_count = 0
    deleted_paths = []
    failed = []

    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        pi_col = _playlist_items_path_col(c)

        base_root = Path(config.DOWNLOAD_FOLDER).resolve()
        for rel_path in paths:
            norm_rel = str(rel_path or '').replace('\\', '/').lstrip('/')
            try:
                full_path = str(validar_path(norm_rel, base=base_root))
            except ValueError:
                failed.append({'path': norm_rel, 'error': 'Ruta inválida'})
                continue
            base = os.path.splitext(os.path.basename(norm_rel))[0]
            if not os.path.isfile(full_path):
                failed.append({'path': norm_rel, 'error': 'Ya no está en el disco'})
            else:
                try:
                    with duplicates_mod.DELETE_LOCK:
                        move_to_trash(full_path)
                except TrashError as exc:
                    failed.append({'path': norm_rel, 'error': str(exc)})
                    continue
                deleted_count += 1
                deleted_paths.append(norm_rel)
                if _flat_thumb_belongs_to(norm_rel, conn):
                    for ext in ['.jpg', '.webp', '.png']:
                        thumb = os.path.join(THUMBNAILS_FOLDER, base + ext)
                        if os.path.exists(thumb): os.remove(thumb)

                try:
                    c.execute("DELETE FROM downloads_history WHERE filename = ?", (os.path.basename(norm_rel),))
                except Exception:
                    pass

                c.execute("DELETE FROM media WHERE rel_path = ? OR rel_path = ?", (norm_rel, norm_rel.replace('/', '\\')))
                try:
                    c.execute(f"DELETE FROM playlist_items WHERE {pi_col} = ? OR {pi_col} = ?", (norm_rel, norm_rel.replace('/', '\\')))
                except Exception:
                    pass
                try:
                    c.execute("DELETE FROM play_history WHERE media_path = ? OR track_path = ?", (norm_rel, norm_rel))
                except Exception:
                    pass
                try:
                    c.execute("DELETE FROM user_favorites WHERE media_path = ?", (norm_rel,))
                except Exception:
                    pass
                conn.commit()  # uno a uno: si algo se corta, la biblioteca coincide con el disco

    finally:
        if conn:
            conn.close()
    if deleted_paths:
        _forget_download_history(rel_paths=deleted_paths)
    try:
        import services.library as _lib_mod
        _lib_mod.BIB_CACHE = None
        _clear_library_caches()
    except Exception:
        pass

    return jsonify({"ok": True, "count": deleted_count, "failed": failed})

@api_bp.route('/mover_archivo', methods=['POST'])
def mover_archivo():
    try:
        data = request.json or {}
        rel_src = data.get('file')
        target = data.get('target')

        import config
        admin_err = _admin_error(data)
        if admin_err:
            return admin_err

        # ðŸ” Validar origen
        base_root = Path(config.DOWNLOAD_FOLDER).resolve()
        src = validar_path(rel_src, base=base_root)

        filename = os.path.basename(rel_src)

        # Resolver destino
        if str(target or '').strip().lower() in ("raíz", "ra\u00e3\u00adz", "raiz", "", "."):
            rel_dst = filename
        else:
            rel_dst = os.path.join(target, filename)

        dst = validar_path(rel_dst, base=base_root)

        if src.exists() and dst.exists():
            # rename() reemplaza en silencio: nunca destruir un archivo que ya está en el destino
            if os.path.samefile(src, dst):
                return jsonify({'error': 'El archivo ya está en esa carpeta'}), 409
            return jsonify({'error': f'Ya existe "{filename}" en la carpeta destino. No se movió nada.'}), 409

        # Crear carpeta destino si no existe
        dst.parent.mkdir(parents=True, exist_ok=True)

        if src.exists():
            src.rename(dst)

            # Actualizar rutas en BD SQLite (si falla, revertir rename para evitar desincronización)
            norm_src = str(rel_src or '').replace('\\', '/').lstrip('/')
            new_rel = os.path.relpath(dst, base_root).replace('\\', '/')
            new_full_folder = os.path.dirname(new_rel).replace('\\', '/') or '.'
            new_folder = "Raíz" if new_full_folder == '.' else get_smart_folder_name(str(dst.parent))

            conn = None
            try:
                conn = get_db()
                c = conn.cursor()
                pi_col = _playlist_items_path_col(c)

                c.execute(
                    "UPDATE media SET rel_path = ?, folder = ?, full_folder = ? WHERE rel_path = ? OR rel_path = ?",
                    (new_rel, new_folder, new_full_folder, norm_src, norm_src.replace('/', '\\')),
                )
                c.execute(
                    f"UPDATE playlist_items SET {pi_col} = ? WHERE {pi_col} = ? OR {pi_col} = ?",
                    (new_rel, norm_src, norm_src.replace('/', '\\')),
                )
                try:
                    c.execute(
                        "UPDATE play_history SET media_path = ?, track_path = ? WHERE media_path = ? OR track_path = ?",
                        (new_rel, new_rel, norm_src, norm_src),
                    )
                except Exception:
                    pass
                try:
                    c.execute(
                        "UPDATE OR REPLACE user_favorites SET media_path = ? WHERE media_path = ? OR media_path = ?",
                        (new_rel, norm_src, norm_src.replace('/', '\\')),
                    )
                except sqlite3.OperationalError:
                    pass

                conn.commit()
            except Exception:
                try:
                    if dst.exists() and not src.exists():
                        dst.rename(src)
                except Exception:
                    pass
                raise
            finally:
                if conn:
                    conn.close()
            try:
                import services.library as _lib_mod
                _lib_mod.BIB_CACHE = None
                _clear_library_caches()
            except Exception:
                pass

            return jsonify({"ok": True})

        return jsonify({"error": "Archivo no encontrado"}), 404

    except Exception as e:
        print("Error en /mover_archivo:", e)
        return jsonify({"error": str(e)}), 400

@api_bp.route('/update_cover', methods=['POST'])
def update_cover():
    try:
        data = request.get_json(silent=True) or {}
        admin_err = _admin_error(data)
        if admin_err:
            return admin_err
        paths = data.get('paths', [])
        url = data.get('url')
        if not url or not paths:
            return jsonify({"error": "Datos incompletos"})
        if not _is_public_http_url_safe(url):
            return jsonify({"error": "URL no permitida"}), 403

        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        cur_url = url
        r = None
        for _hop in range(4):
            if not _is_public_http_url_safe(cur_url):
                return jsonify({"error": "URL no permitida"}), 403
            r = requests.get(cur_url, headers=headers, stream=True, timeout=8, allow_redirects=False)
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get('Location'):
                cur_url = urllib.parse.urljoin(cur_url, r.headers.get('Location'))
                r.close()
                r = None
                continue
            break
        if r is None or r.status_code >= 400:
            if r is not None:
                r.close()
            return jsonify({"error": "No se pudo descargar la imagen"}), 502
        ctype = (r.headers.get('Content-Type') or '').split(';', 1)[0].strip().lower()
        if ctype and not (ctype.startswith('image/') or ctype == 'application/octet-stream'):
            r.close()
            return jsonify({"error": "Tipo de contenido no permitido"}), 403
        max_bytes = 10 * 1024 * 1024
        buf = bytearray()
        try:
            for chunk in r.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    return jsonify({"error": "Imagen demasiado grande"}), 413
        finally:
            r.close()
        img_data = bytes(buf)

        thumbs_root = Path(THUMBNAILS_FOLDER).resolve()
        thumbs_root.mkdir(parents=True, exist_ok=True)
        media_root = Path(config.DOWNLOAD_FOLDER).resolve()
        try:
            with Image.open(io.BytesIO(img_data)) as img:
                img.load()
                square_jpeg = _normalize_square_cover_jpeg(img, max_size=1080)
                buf_full = io.BytesIO()
                full_img = img.convert('RGB')
                full_img.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
                full_img.save(buf_full, format='JPEG', quality=88, optimize=True)
                full_jpeg = buf_full.getvalue()
        except Exception:
            return jsonify({"error": "Lo descargado no es una imagen válida"}), 400
        count = 0
        failed = []
        for rel_path in paths:
            norm_rel = str(rel_path or '').replace('\\', '/').lstrip('/')
            base = os.path.splitext(os.path.basename(norm_rel))[0]
            if not base:
                continue
            ext = os.path.splitext(norm_rel)[1].lower()
            try:
                full_media = str(validar_path(norm_rel, base=media_root))
            except ValueError:
                failed.append({'path': norm_rel, 'error': 'Ruta inválida'})
                continue
            if not os.path.isfile(full_media):
                failed.append({'path': norm_rel, 'error': 'El archivo no existe'})
                continue
            if ext in {'.mp3', '.m4a', '.flac', '.aac', '.wav', '.ogg', '.opus'}:
                audio_bytes = square_jpeg or full_jpeg
                embedded = _embed_cover_jpeg_into_audio(full_media, audio_bytes)
                _write_cached_audio_cover(norm_rel, audio_bytes)
                if not embedded and ext in {'.mp3', '.m4a', '.flac', '.aac'}:
                    failed.append({'path': norm_rel, 'error': 'Se guardó en Kraken, pero no dentro del archivo (¿solo lectura?)'})
                count += 1
                continue
            # Video: una imagen por ruta, no por nombre (S01E01 se repite en muchas series)
            frame_dir = thumbs_root / 'video_frames'
            frame_dir.mkdir(parents=True, exist_ok=True)
            frame_hash = hashlib.md5(norm_rel.lower().encode('utf-8', errors='ignore')).hexdigest()
            with open(frame_dir / f"{frame_hash}.jpg", 'wb') as f:
                f.write(full_jpeg)
            count += 1
        if not count:
            return jsonify({"error": failed[0]['error'] if failed else "No se cambió ninguna carátula", "count": 0, "failed": failed}), 400
        return jsonify({"ok": True, "count": count, "failed": failed})
    except Exception as e:
        return jsonify({"error": str(e)})

@api_bp.route('/update_tags', methods=['POST'])
def update_tags():
    try:
        data = request.json or {}
        import config
        admin_err = _admin_error(data)
        if admin_err:
            return admin_err

        # Soporta tanto ediciÃ³n individual ('path') como masiva ('paths')
        rel_paths = data.get('paths', [])
        if not rel_paths and 'path' in data:
            rel_paths = [data.get('path')]

        # 1. ACTUALIZAR ARCHIVOS FÃSICOS (Tu cÃ³digo original)
        base_root = Path(config.DOWNLOAD_FOLDER).resolve()
        valid_rel_paths = []
        saved_in_file = set()
        failed = []
        for raw_rel in rel_paths:
            rel_path = str(raw_rel or '').strip().replace('\\', '/').lstrip('/')
            if not rel_path:
                continue
            try:
                full_path = str(validar_path(rel_path, base=base_root))
            except ValueError:
                failed.append({'path': rel_path, 'error': 'Ruta inválida'})
                continue
            if not os.path.exists(full_path):
                failed.append({'path': rel_path, 'error': 'El archivo no existe'})
                continue
            valid_rel_paths.append(rel_path)
            
            try:
                if rel_path.lower().endswith('.mp3'):
                    audio = MP3(full_path, ID3=EasyID3)
                    if 'title' in data: audio['title'] = data['title']
                    if 'artist' in data: audio['artist'] = data['artist']
                    if 'album' in data: audio['album'] = data['album']
                    if 'genre' in data: audio['genre'] = data['genre']
                    audio.save()
                    saved_in_file.add(rel_path)
                elif rel_path.lower().endswith(('.m4a', '.mp4')):
                    audio = MP4(full_path)
                    if 'title' in data: audio['\xa9nam'] = data['title']
                    if 'artist' in data: audio['\xa9ART'] = data['artist']
                    if 'album' in data: audio['\xa9alb'] = data['album']
                    if 'genre' in data: audio['\xa9gen'] = data['genre']
                    audio.save()
                    saved_in_file.add(rel_path)
            except Exception as e:
                print(f"Error editando {rel_path}: {e}")
                failed.append({'path': rel_path, 'error': 'Se guardó en Kraken, pero no dentro del archivo (¿solo lectura?)'})

        conn = None
        try:
            conn = get_db()
            c = conn.cursor()
            updated_count = 0
            
            for rel_path in valid_rel_paths:
                updates = []
                params = []
                if 'title' in data: updates.append("title = ?"); params.append(data['title'])
                if 'artist' in data: updates.append("artist = ?"); params.append(data['artist'])
                if 'album' in data: updates.append("album = ?"); params.append(data['album'])
                if 'genre' in data: updates.append("genre = ?"); params.append(data['genre'])
                
                if updates:
                    if rel_path not in saved_in_file and rel_path.lower().endswith(('.wav', '.mp3', '.m4a')):
                        # El archivo no guarda la edición (WAV, solo lectura): sin candado el próximo escaneo la borraría
                        updates.append("metadata_locked = 1")
                    params.extend([rel_path, rel_path.replace('/', '\\')])
                    query = f"UPDATE media SET {', '.join(updates)} WHERE rel_path = ? OR rel_path = ?"
                    c.execute(query, params)
                    updated_count += c.rowcount
                    
            if updated_count > 0:
                conn.commit()
                _clear_library_caches()
        finally:
            if conn:
                conn.close()

        if not updated_count and not saved_in_file:
            return jsonify({"error": failed[0]['error'] if failed else 'Ese archivo no está en la biblioteca', "failed": failed}), 400
        return jsonify({"ok": True, "count": updated_count, "failed": failed})
    except Exception as e: 
        print(f"Error fatal: {e}")
        return jsonify({"error": str(e)})

@api_bp.route('/api/favorite/toggle', methods=['POST'])
def toggle_favorite():
    conn = None
    try:
        data = request.get_json(silent=True) or {}
        ok, err = _require_authenticated_or_local(data)
        if not ok:
            return err
        path = data.get('path')
        if not path:
            return jsonify({'error': 'Ruta requerida'}), 400

        norm_path = str(path).replace('\\', '/').strip()
        alt_path = norm_path.replace('/', '\\')
        user_email = (get_user_from_request(request) or ('local_admin' if _is_direct_local_request() else 'public')).strip().lower()

        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT rating FROM media WHERE rel_path IN (?, ?)", (norm_path, alt_path))
        row = c.fetchone()
        if not row:
            return jsonify({'error': 'Archivo no encontrado en biblioteca'}), 404

        uf_row = c.execute(
            "SELECT is_favorite FROM user_favorites WHERE LOWER(user_email) = ? AND replace(media_path, '\\', '/') = ?",
            (user_email, norm_path),
        ).fetchone()
        if uf_row is not None:
            current_fav = 1 if int(uf_row['is_favorite'] or 0) == 1 else 0
        else:
            current_fav = 1 if (row['rating'] or 0) == 1 else 0

        new_fav = 0 if current_fav == 1 else 1
        is_fav = (new_fav == 1)

        c.execute(
            """
            INSERT INTO user_favorites (user_email, media_path, is_favorite, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_email, media_path) DO UPDATE SET
                is_favorite = excluded.is_favorite,
                updated_at = excluded.updated_at
            """,
            (user_email, norm_path, new_fav, time.time()),
        )
        conn.commit()
        for k in list(BIB_CACHE_BY_OWNER.keys()):
            k_base = k.split('::', 1)[0].strip().lower()
            if k_base == user_email or (user_email in ('local_admin', 'public') and k_base == 'public'):
                BIB_CACHE_BY_OWNER.pop(k, None)
        return jsonify({'success': True, 'is_favorite': is_fav})

    except Exception as e:
        print(f"Error toggle favorite: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()

def _playlist_items_path_col(cursor):
    """Devuelve el nombre real de la columna de ruta en playlist_items ('rel_path' o 'media_path')."""
    cols = [r[1] for r in cursor.execute("PRAGMA table_info(playlist_items)").fetchall()]
    return 'rel_path' if 'rel_path' in cols else 'media_path'


@api_bp.route('/playlist/create', methods=['POST'])
def create_playlist():
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err
    name = str(data.get('name') or '').strip()
    if not name:
        return jsonify({"error": "Escribe un nombre para la playlist"}), 400
    if len(name) > 80:
        return jsonify({"error": "El nombre puede tener hasta 80 letras"}), 400
    raw_paths = data.get('paths')
    paths = list(dict.fromkeys(p for p in raw_paths if isinstance(p, str) and p))[:2000] if isinstance(raw_paths, list) else []
    import uuid
    pl_id = str(uuid.uuid4())
    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM playlists WHERE name = ? COLLATE NOCASE AND owner_email = ?", (name, owner)).fetchone():
            return jsonify({"error": f'Ya tienes una playlist llamada "{name}"'}), 409
        conn.execute("INSERT INTO playlists (id, name, owner_email, created_at) VALUES (?, ?, ?, ?)", (pl_id, name, owner, time.time()))
        if paths:
            path_col = _playlist_items_path_col(conn.cursor())
            conn.executemany(f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)",
                             [(pl_id, p, i) for i, p in enumerate(paths)])
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": f'Ya tienes una playlist llamada "{name}"'}), 409
    finally:
        conn.close()
    _clear_library_caches()
    return jsonify({"ok": True, "name": name, "added": len(paths)})

@api_bp.route('/playlist/rename', methods=['POST'])
def rename_playlist():
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err
    old = data.get('old_name')
    new = str(data.get('new_name') or '').strip()
    if len(new) > 80:
        return jsonify({"error": "El nombre puede tener hasta 80 letras"}), 400
    if old and new:
        try:
            conn = get_db()
            try:
                conn.execute("UPDATE playlists SET name = ? WHERE name = ? AND owner_email = ?", (new, old, owner))
                conn.commit()
            finally:
                conn.close()
            _clear_library_caches()
            return jsonify({"ok": True})
        except sqlite3.IntegrityError:
            return jsonify({"error": f'Ya tienes una playlist llamada "{new}"'}), 409
        except Exception:
            pass
    return jsonify({"error": "Error"})

@api_bp.route('/playlist/add', methods=['POST'])
def add_to_playlist():
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err
    n = data.get('name')
    path = data.get('path')
    if n and path:
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM playlists WHERE name = ? AND owner_email = ?", (n, owner))
        row = c.fetchone()
        if row:
            pl_id = row['id']
            path_col = _playlist_items_path_col(c)
            # Check for duplicates using count
            c.execute(f"SELECT COUNT(*) FROM playlist_items WHERE playlist_id = ? AND {path_col} = ?", (pl_id, path))
            if c.fetchone()[0] > 0:
                conn.close()
                return jsonify({"ok": True, "duplicate": True})
            
            c.execute("SELECT MAX(position) FROM playlist_items WHERE playlist_id = ?", (pl_id,))
            max_pos = c.fetchone()[0]
            new_pos = (max_pos + 1) if max_pos is not None else 0
            
            c.execute(f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)", (pl_id, path, new_pos))
            conn.commit()
            conn.close()
            _clear_library_caches()
            return jsonify({"ok": True, "duplicate": False})
        conn.close()
    return jsonify({"error": "Error"})

@api_bp.route('/playlist/add_batch', methods=['POST'])
def add_to_playlist_batch():
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err
    n = data.get('name')
    paths = data.get('paths', [])
    if n and paths:
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id FROM playlists WHERE name = ? AND owner_email = ?", (n, owner))
        row = c.fetchone()
        if row:
            pl_id = row['id']
            path_col = _playlist_items_path_col(c)
            added = 0
            ignored = 0
            
            c.execute("SELECT MAX(position) FROM playlist_items WHERE playlist_id = ?", (pl_id,))
            max_pos = c.fetchone()[0]
            curr_pos = (max_pos + 1) if max_pos is not None else 0
            
            for path in paths:
                c.execute(f"SELECT COUNT(*) FROM playlist_items WHERE playlist_id = ? AND {path_col} = ?", (pl_id, path))
                if c.fetchone()[0] == 0:
                    c.execute(f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)", (pl_id, path, curr_pos))
                    added += 1
                    curr_pos += 1
                else:
                    ignored += 1
                    
            conn.commit()
            conn.close()
            _clear_library_caches()
            return jsonify({"ok": True, "added": added, "ignored": ignored})
        conn.close()
    return jsonify({"error": "Error"})

@api_bp.route('/playlist/remove', methods=['POST'])
def remove_from_playlist():
    # Deprecated for /playlist/remove_item, mapping to the new one just in case
    return remove_playlist_item()

@api_bp.route('/playlist/delete', methods=['POST'])
def delete_playlist():
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err
    n = data.get('name')
    if n:
        conn = None
        try:
            conn = get_db()
            conn.execute(
                "DELETE FROM playlist_items WHERE playlist_id IN (SELECT id FROM playlists WHERE name = ? AND owner_email = ?)",
                (n, owner)
            )
            conn.execute("DELETE FROM playlists WHERE name = ? AND owner_email = ?", (n, owner))
            conn.commit()
        finally:
            if conn:
                conn.close()
        _clear_library_caches()
        return jsonify({"ok": True})
    return jsonify({"error": "Error"})

# Caché en memoria de rutas sin carátula para no reabrir el archivo de audio en cada scroll
_NO_COVER_CACHE = set()
# Videos de los que FFmpeg no pudo sacar imagen: {ruta: (tamaño, mtime, reintentar_desde)}
_FAILED_FRAME_CACHE = {}
_FAILED_FRAME_TTL = 900


def _flat_thumb_belongs_to(rel_path, conn=None):
    """
    Las miniaturas antiguas se guardan como <nombre>.jpg, sin carpeta. Solo valen para `rel_path`
    si ningún otro archivo de la biblioteca se llama igual (S01E01.mkv se repite en muchas series).
    """
    base = os.path.splitext(os.path.basename(str(rel_path or '').replace('\\', '/')))[0]
    own = conn is None
    try:
        if own:
            conn = get_db()
        like = base.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '.%'
        rows = conn.execute("SELECT rel_path FROM media WHERE filename LIKE ? ESCAPE '!'", (like,)).fetchall()
        same = {
            str(r[0] or '').replace('\\', '/').lower() for r in rows
            if os.path.splitext(os.path.basename(str(r[0] or '').replace('\\', '/')))[0].lower() == base.lower()
        }
        same.discard(str(rel_path or '').replace('\\', '/').strip('/').lower())
        return not same
    except Exception:
        return True
    finally:
        if own and conn:
            conn.close()


def _remove_flat_thumbs(rel_path, conn=None):
    """Borra la miniatura suelta <nombre>.jpg de un archivo, salvo que la use otro con el mismo nombre."""
    if not _flat_thumb_belongs_to(rel_path, conn):
        return
    base = os.path.splitext(os.path.basename(str(rel_path or '').replace('\\', '/')))[0]
    for ext in ('.jpg', '.webp', '.png'):
        try:
            thumb = validar_path(base + ext, Path(THUMBNAILS_FOLDER).resolve())
            if thumb.is_file():
                thumb.unlink()
        except (OSError, ValueError) as exc:
            print('No se pudo quitar la miniatura:', exc)


def _poster_for_folder_name(folder_name):
    """Póster guardado de la carpeta (serie/película) que se llama exactamente así, o None."""
    name = str(folder_name or '').strip()
    if len(name) < 2:
        return None
    conn = None
    try:
        conn = get_db()
        like = '%/' + name.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '/%'
        row = conn.execute(
            """SELECT tmdb_poster FROM media
               WHERE media_type = 'video' AND COALESCE(tmdb_poster, '') != '' AND ('/' || rel_path) LIKE ? ESCAPE '!'
               GROUP BY tmdb_poster ORDER BY COUNT(*) DESC LIMIT 1""",
            (like,),
        ).fetchone()
    except Exception:
        return None
    finally:
        if conn:
            conn.close()
    fname = os.path.basename(str(row[0])) if row else ''
    full = os.path.join(THUMBNAILS_FOLDER, fname) if fname else ''
    return full if full and os.path.isfile(full) else None


_FFMPEG_THUMB_SEM = threading.BoundedSemaphore(4)

@api_bp.route('/static/default_cover.jpg')
@api_bp.route('/assets/default_cover.jpg')
def default_cover_img():
    """Sirve la carátula predeterminada segura para fallbacks de frontend."""
    cand = os.path.join(config.BASE_DIR, 'assets', 'default_cover.jpg')
    if not os.path.isfile(cand):
        cand = os.path.join(config.BASE_DIR, 'static', 'default_cover.jpg')
    if os.path.isfile(cand):
        resp = send_file(cand, mimetype='image/jpeg', max_age=31536000, conditional=True)
        resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        return resp
    return Response(b'', status=404, mimetype='image/jpeg')

@api_bp.route('/static/<path:filename>')
def serve_static_legacy(filename):
    """Alias para servir estáticos solicitados como /static/ desde la carpeta assets o static."""
    clean = filename.lstrip('/\\')
    assets_dir = os.path.join(config.BASE_DIR, 'assets')
    target = os.path.join(assets_dir, clean)
    if os.path.isfile(target):
        return send_from_directory(assets_dir, clean)
    static_dir = os.path.join(config.BASE_DIR, 'static')
    target_static = os.path.join(static_dir, clean)
    if os.path.isfile(target_static):
        return send_from_directory(static_dir, clean)
    if 'cover' in clean.lower():
        return default_cover_img()
    return Response(b'Not found', status=404, mimetype='text/plain')

@api_bp.route('/caratula/<path:filename>')
@api_bp.route('/api/caratula/<path:filename>')
def caratula(filename):
    import os
    import re
    import hashlib
    import threading
    from flask import send_file

    decoded = unquote(filename).lstrip('/\\')
    want_frame = request.args.get('frame') == '1'
    want_large = request.args.get('size') in ('hd', 'lg')  # portada de audio a 1080 px (tarjetas y pantalla completa)
    decoded_slash = decoded.replace('\\', '/')
    norm_rel = decoded_slash.lstrip('/').lower()
    basename = os.path.basename(decoded_slash)
    name_no_ext = os.path.splitext(basename)[0]

    def _serve_audio_cover(fpath):
        # Puede cambiarse por la correcta: a la hora se comprueba, enseñando mientras la que ya se tiene
        resp = _serve_cached_img(fpath, max_age=3600)
        resp.headers['Cache-Control'] = 'public, max-age=3600, stale-while-revalidate=604800'
        return resp

    def _serve_cached_img(fpath, max_age=86400, immutable=False):
        ext = os.path.splitext(fpath)[1].lower()
        mime = 'image/png' if ext == '.png' else ('image/webp' if ext == '.webp' else 'image/jpeg')
        resp = send_file(fpath, mimetype=mime, max_age=max_age, conditional=True)
        resp.headers['Cache-Control'] = f"public, max-age={max_age}" + (", immutable" if immutable else ", must-revalidate")
        return resp

    if not want_frame:
        # [FIX TMDB] Servir poster descargado de TMDB u otra metadata
        direct_thumb_path = os.path.join(THUMBNAILS_FOLDER, basename)
        if basename and os.path.isfile(direct_thumb_path):
            return _serve_cached_img(direct_thumb_path)

        # Fast-path para carátulas de audio cacheadas en disco (por hash único de ruta relativa)
        if norm_rel in _NO_COVER_CACHE:
            resp = Response(b'', status=404, mimetype='text/plain')
            resp.headers['Cache-Control'] = 'public, max-age=3600'
            return resp

        audio_cache_dir = os.path.join(THUMBNAILS_FOLDER, 'audio_cache')
        path_hash = hashlib.md5(norm_rel.encode('utf-8', errors='ignore')).hexdigest()
        cached_audio_thumb = os.path.join(audio_cache_dir, f"{path_hash}.jpg")
        cached_audio_large = os.path.join(audio_cache_dir, f"{path_hash}_hd.jpg")
        if want_large and os.path.isfile(cached_audio_large):
            return _serve_audio_cover(cached_audio_large)
        if not want_large and os.path.isfile(cached_audio_thumb):
            return _serve_audio_cover(cached_audio_thumb)

        # Fallback: intentar con variaciones del nombre ((tmdb-ID) / [tmdb-ID] / {tmdb-ID} vs _ID)
        tmdb_match = re.search(r'[\(\[\{]tmdb[-_]?(\d+)[\)\]\}]', name_no_ext, re.IGNORECASE)
        if tmdb_match and os.path.isdir(THUMBNAILS_FOLDER):
            # ID completo: 'tmdb-12' no debe aceptar 'Otra_1234.jpg'
            id_re = re.compile(rf"(?<!\d){int(tmdb_match.group(1))}(?!\d)")
            for f in os.listdir(THUMBNAILS_FOLDER):
                if utils.is_ignored_os_entry(f):
                    continue
                if id_re.search(f) and f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    fallback_path = os.path.join(THUMBNAILS_FOLDER, f)
                    if os.path.isfile(fallback_path):
                        return _serve_cached_img(fallback_path)

        # Fallback para pósters de series sin "(tmdb-ID)" en la carpeta (<Serie>.jpg -> <Serie>_<id>.jpg)
        if basename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')) and name_no_ext and os.path.isdir(THUMBNAILS_FOLDER):
            folder_poster = _poster_for_folder_name(name_no_ext)
            if folder_poster:
                return _serve_cached_img(folder_poster)
            clean_prefix = re.sub(r'\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?', '', name_no_ext, flags=re.IGNORECASE).strip()
            prefix_candidates = []
            for cand in (clean_prefix, utils.sanitize_name(clean_prefix)):
                c_low = (cand or '').strip().lower()
                if c_low and len(c_low) >= 2 and c_low not in prefix_candidates:
                    prefix_candidates.append(c_low)
            if prefix_candidates:
                matches = []
                for f in os.listdir(THUMBNAILS_FOLDER):
                    if utils.is_ignored_os_entry(f):
                        continue
                    fl = f.lower()
                    if not fl.endswith(('.jpg', '.jpeg', '.png', '.webp')):
                        continue
                    stem = os.path.splitext(fl)[0]
                    if any(stem == cp or re.fullmatch(re.escape(cp) + r'_\d+', stem) for cp in prefix_candidates):
                        fallback_path = os.path.join(THUMBNAILS_FOLDER, f)
                        if os.path.isfile(fallback_path):
                            matches.append(fallback_path)
                # Si dos títulos se llaman igual no se puede saber cuál es: mejor ninguno que uno equivocado
                if len(matches) == 1:
                    return _serve_cached_img(matches[0])
    else:
        audio_cache_dir = os.path.join(THUMBNAILS_FOLDER, 'audio_cache')
        path_hash = hashlib.md5(norm_rel.encode('utf-8', errors='ignore')).hexdigest()
        cached_audio_thumb = os.path.join(audio_cache_dir, f"{path_hash}.jpg")
        cached_audio_large = os.path.join(audio_cache_dir, f"{path_hash}_hd.jpg")

    try:
        path = validar_path(decoded)
    except ValueError:
        return "Ruta inválida", 400
    base = name_no_ext
    frame_dir = os.path.join(THUMBNAILS_FOLDER, 'video_frames')
    video_frame_path = os.path.join(frame_dir, f"{hashlib.md5(norm_rel.encode('utf-8', errors='ignore')).hexdigest()}.jpg")

    # 1️⃣ Frame de video por hash único (evita colisiones entre episodios S01E01 / 01.mkv)
    if os.path.isfile(video_frame_path):
        return _serve_cached_img(video_frame_path)

    # Thumbnail ya generada por nombre plano (solo cuando no se pide ?frame=1)
    if not want_frame:
        for ext in ['.jpg', '.webp', '.png']:
            thumb = os.path.join(THUMBNAILS_FOLDER, base + ext)
            if os.path.isfile(thumb) and _flat_thumb_belongs_to(norm_rel):
                return _serve_cached_img(thumb)

    # Helper para redimensionar y guardar carátula de audio en audio_cache
    def _cache_and_serve_audio_cover(raw_bytes, mime_fallback='image/jpeg'):
        try:
            os.makedirs(audio_cache_dir, exist_ok=True)
            target, side = (cached_audio_large, 1080) if want_large else (cached_audio_thumb, 360)
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img = img.convert('RGB')
                # La imagen del archivo puede ser otra (miniatura ancha de YouTube): manda la que ya se ve en Kraken
                if want_large and os.path.isfile(cached_audio_thumb) and not _same_picture(img, cached_audio_thumb):
                    return _serve_audio_cover(cached_audio_thumb)
                img.thumbnail((side, side), Image.Resampling.LANCZOS)
                img.save(target, format='JPEG', quality=85 if want_large else 82, optimize=True)
            return _serve_audio_cover(target)
        except Exception:
            resp = Response(raw_bytes, mimetype=mime_fallback)
            resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
            return resp

    # 2️⃣ Fallback: carátula embebida en el archivo de audio o cover en su carpeta (ahora se cachea en disco a 360x360)
    AUDIO_EXTS = ('.mp3', '.m4a', '.flac', '.ogg', '.wav', '.aac', '.opus')
    if not want_frame and decoded.lower().endswith(AUDIO_EXTS):
        disk_io_failed = False
        try:
            if not os.path.isfile(str(path)):
                disk_io_failed = True
            elif decoded.lower().endswith('.mp3'):
                tags = ID3(path)
                apic = next((frame for key, frame in tags.items() if str(key).startswith('APIC')), None)
                if apic and apic.data:
                    return _cache_and_serve_audio_cover(apic.data, apic.mime or 'image/jpeg')

            elif decoded.lower().endswith(('.m4a', '.mp4')):
                tags = MP4(path)
                if 'covr' in tags and tags['covr']:
                    return _cache_and_serve_audio_cover(bytes(tags['covr'][0]), 'image/jpeg')

            elif decoded.lower().endswith('.flac'):
                from mutagen.flac import FLAC
                tags = FLAC(path)
                if tags.pictures:
                    pic = tags.pictures[0]
                    return _cache_and_serve_audio_cover(pic.data, pic.mime or 'image/jpeg')

            # Fallback adicional: buscar cover.jpg / folder.jpg en la carpeta del álbum
            if not disk_io_failed:
                song_dir = os.path.dirname(str(path))
                for cover_name in ('cover.jpg', 'cover.png', 'folder.jpg', 'folder.png', 'front.jpg', 'album.jpg'):
                    album_cover = os.path.join(song_dir, cover_name)
                    if os.path.isfile(album_cover):
                        with open(album_cover, 'rb') as cf:
                            return _cache_and_serve_audio_cover(cf.read(), 'image/jpeg')
        except OSError as e:
            disk_io_failed = True
            print(f"Error de disco leyendo carátula embebida: {e}")
        except Exception as e:
            print(f"Error leyendo carátula embebida: {e}")

        # Portada puesta a mano que no cabe en el archivo (WAV, solo lectura): solo existe la de 360
        if want_large and os.path.isfile(cached_audio_thumb):
            return _serve_audio_cover(cached_audio_thumb)

        # No envenenar _NO_COVER_CACHE cuando hubo error de E/S o disco dormido
        if not disk_io_failed and len(_NO_COVER_CACHE) < 25000:
            _NO_COVER_CACHE.add(norm_rel)
        resp = Response(b'No image', status=404, mimetype='text/plain')
        resp.headers['Cache-Control'] = 'public, max-age=300' if disk_io_failed else 'public, max-age=3600'
        return resp

    # 3️⃣ Fallback para VIDEO: generar frame thumbnail único con FFmpeg en video_frames/
    VIDEO_EXTS = ('.mp4', '.mkv', '.avi', '.webm', '.mov', '.flv', '.wmv', '.m4v')
    def _no_frame(retry_soon=False):
        resp = Response(b'No image', status=404, mimetype='text/plain')
        resp.headers['Cache-Control'] = 'no-store, max-age=0' if retry_soon else 'public, max-age=300'
        return resp

    if decoded.lower().endswith(VIDEO_EXTS):
        try:
            st = os.stat(str(path))
        except OSError:
            return _no_frame(retry_soon=True)  # borrado o disco dormido: no lanzar FFmpeg
        failed = _FAILED_FRAME_CACHE.get(norm_rel)
        if failed and failed[:2] == (st.st_size, st.st_mtime) and time.time() < failed[2]:
            return _no_frame()
        tmp_frame_path = os.path.join(
            frame_dir,
            f"{hashlib.md5(norm_rel.encode('utf-8', errors='ignore')).hexdigest()}.tmp.{os.getpid()}.{threading.get_ident()}.jpg"
        )
        try:
            os.makedirs(frame_dir, exist_ok=True)
            ffmpeg_bin = getattr(config, 'FFMPEG_PATH', 'ffmpeg') or 'ffmpeg'

            # 1. Seek rápido antes de -i (evita decodificar 100 frames 4K sobre NAS)
            cmd_ffmpeg = [
                ffmpeg_bin, '-y',
                '-ss', '00:00:45',
                '-i', str(path),
                '-vf', 'scale=640:-2',
                '-frames:v', '1',
                '-q:v', '4',
                tmp_frame_path
            ]
            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            with _FFMPEG_THUMB_SEM:
                # Otra petición pudo generarla (o fallar) mientras esta esperaba turno
                if os.path.isfile(video_frame_path):
                    return _serve_cached_img(video_frame_path)
                failed = _FAILED_FRAME_CACHE.get(norm_rel)
                if failed and failed[:2] == (st.st_size, st.st_mtime) and time.time() < failed[2]:
                    return _no_frame()
                subprocess.run(cmd_ffmpeg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, **kwargs)

                # 2. Fallback: si falló (video < 45s o error), usar segundo 2
                if not os.path.exists(tmp_frame_path) or os.path.getsize(tmp_frame_path) == 0:
                    cmd_ffmpeg_fallback = [
                        ffmpeg_bin, '-y',
                        '-ss', '00:00:02',
                        '-i', str(path),
                        '-vf', 'scale=640:-2',
                        '-frames:v', '1',
                        '-q:v', '4',
                        tmp_frame_path
                    ]
                    subprocess.run(cmd_ffmpeg_fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, **kwargs)
                if not os.path.exists(tmp_frame_path) or os.path.getsize(tmp_frame_path) == 0:
                    if len(_FAILED_FRAME_CACHE) > 5000:
                        _FAILED_FRAME_CACHE.clear()
                    _FAILED_FRAME_CACHE[norm_rel] = (st.st_size, st.st_mtime, time.time() + _FAILED_FRAME_TTL)

            if os.path.isfile(tmp_frame_path) and os.path.getsize(tmp_frame_path) > 0:
                os.replace(tmp_frame_path, video_frame_path)
                return _serve_cached_img(video_frame_path, immutable=False)
            else:
                if os.path.exists(tmp_frame_path):
                    os.remove(tmp_frame_path)
                print(f"FFmpeg no pudo generar thumbnail para: {decoded}")
        except Exception as e:
            if os.path.exists(tmp_frame_path):
                try:
                    os.remove(tmp_frame_path)
                except OSError:
                    pass
            _FAILED_FRAME_CACHE[norm_rel] = (st.st_size, st.st_mtime, time.time() + _FAILED_FRAME_TTL)
            print(f"Error generando thumbnail de video con FFmpeg: {e}")

    resp = Response(b'No image', status=404, mimetype='text/plain')
    resp.headers['Cache-Control'] = 'no-store, max-age=0'
    return resp

def _clean_ytdlp_error(err):
    """Devuelve un resumen legible sin códigos ANSI para mostrar en la UI."""
    msg = re.sub(r'\x1b\[[0-9;]*m', '', str(err or '')).strip()
    msg = re.sub(r'^ERROR:\s*', '', msg, flags=re.IGNORECASE)
    msg = re.sub(r'\s+', ' ', msg).strip()
    friendly = ytdlp_support.friendly_error(msg)
    if friendly:
        return friendly
    if len(msg) > 140:
        msg = msg[:137].rstrip() + '...'
    return msg or 'Error desconocido en descarga'


def _build_ytdlp_base_opts():
    """Opciones base compartidas para yt-dlp (FFmpeg portable + JS runtime + EJS)."""
    if not getattr(config, 'FFMPEG_PATH', None) or config.FFMPEG_PATH == 'ffmpeg':
        utils._wire_bundled_ffmpeg_to_path()
    opts = {
        'quiet': True,
        'no_warnings': False,
        'remote_components': ['ejs:github'],
        **ytdlp_support.resilient_options(),
    }
    ffmpeg_path = getattr(config, 'FFMPEG_PATH', None)
    if ffmpeg_path and ffmpeg_path != 'ffmpeg' and os.path.exists(ffmpeg_path):
        opts['ffmpeg_location'] = ffmpeg_path
    runtimes = utils.detect_js_runtimes()
    if runtimes:
        opts['js_runtimes'] = runtimes
    return opts


def _is_spotify_input(url_str, item=None):
    low = (url_str or '').strip().lower()
    if item and item.get('source') == 'spotify':
        return True
    return (
        'spotify.com' in low
        or 'spotify.link' in low
        or 'spoti.fi' in low
        or 'sp.link' in low
        or low.startswith('spotify:')
    )


def _normalize_square_cover_jpeg(img: Image.Image, max_size: int = 500) -> bytes:
    """Normaliza una imagen a portada cuadrada 1:1 JPEG RGB (sin recortar si ya es cuadrada)."""
    if img.mode != 'RGB':
        img = img.convert('RGB')
    w, h = img.size
    if w > 0 and h > 0 and abs(w - h) / max(w, h) > 0.12:
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        img = img.crop((left, top, left + side, top + side))
    resample = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS', Image.BICUBIC)
    img = img.resize((max_size, max_size), resample) if max(img.size) > max_size else img
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=82, optimize=True)
    return buf.getvalue()


def _download_square_cover_from_url(url: str, max_size: int = 500):
    if not url or not _is_public_http_url_safe(url):
        return None
    try:
        r = requests.get(url, timeout=8, headers={'User-Agent': 'KrakenMediaServer/5.0'})
        if r.status_code != 200 or not r.content or len(r.content) > 8 * 1024 * 1024:
            return None
        with Image.open(io.BytesIO(r.content)) as img:
            return _normalize_square_cover_jpeg(img, max_size=max_size)
    except Exception:
        return None


def _fetch_official_square_cover_jpeg(artist: str = '', title: str = '', preferred_url: str = ''):
    """Carátula oficial cuadrada en JPEG: la de Spotify si se conoce, o la de Deezer o iTunes si coinciden artista y título."""
    if preferred_url:
        raw = _download_square_cover_from_url(preferred_url, max_size=1080)
        if raw:
            return raw, 'Spotify'
    try:
        hit = cover_match.find_official(artist, title)
    except cover_match.SourceUnavailable:
        hit = None
    raw = _download_square_cover_from_url(hit['url'], max_size=1080) if hit else None
    return (raw, hit['source']) if raw else (None, '')


def _embed_cover_jpeg_into_audio(audio_path: str, jpeg_bytes: bytes) -> bool:
    """Incrusta una portada JPEG dentro de archivos .mp3 (APIC), .m4a/.mp4 (covr) o .flac."""
    if not audio_path or not jpeg_bytes or not os.path.isfile(audio_path):
        return False
    ext = os.path.splitext(audio_path)[1].lower()
    try:
        if ext in {'.m4a', '.mp4', '.aac'}:
            mp4_audio = MP4(audio_path)
            mp4_audio['covr'] = [MP4Cover(jpeg_bytes, imageformat=MP4Cover.FORMAT_JPEG)]
            mp4_audio.save()
            return True
        if ext == '.mp3':
            from mutagen.id3 import APIC, ID3NoHeaderError
            try:
                tags = ID3(audio_path)
            except ID3NoHeaderError:
                tags = ID3()
            tags.delall('APIC')
            tags.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=jpeg_bytes))
            tags.save(audio_path, v2_version=3)
            return True
        if ext == '.flac':
            from mutagen.flac import FLAC, Picture
            fl = FLAC(audio_path)
            fl.clear_pictures()
            pic = Picture()
            pic.type = 3
            pic.mime = 'image/jpeg'
            pic.desc = 'Cover'
            pic.data = jpeg_bytes
            fl.add_picture(pic)
            fl.save()
            return True
    except Exception:
        return False
    return False


def _get_audio_embedded_cover_bytes(audio_path: str):
    """Extrae los bytes de la portada embebida en .mp3, .m4a/.mp4 o .flac, si existe."""
    if not audio_path or not os.path.isfile(audio_path):
        return None
    ext = os.path.splitext(audio_path)[1].lower()
    try:
        if ext == '.mp3':
            tags = ID3(audio_path)
            apic = next((v for k, v in tags.items() if str(k).startswith('APIC') and getattr(v, 'data', None)), None)
            return bytes(apic.data) if apic and apic.data else None
        if ext in {'.m4a', '.mp4'}:
            tags = MP4(audio_path)
            if 'covr' in tags and tags['covr']:
                return bytes(tags['covr'][0])
        if ext == '.flac':
            from mutagen.flac import FLAC
            tags = FLAC(audio_path)
            if tags.pictures:
                return bytes(tags.pictures[0].data)
    except Exception:
        return None
    return None


def _same_picture(img, other_path) -> bool:
    """Indica si dos imágenes son la misma portada a distinto tamaño."""
    try:
        with Image.open(other_path) as other:
            if abs(img.width / img.height - other.width / other.height) > 0.06:
                return False
            a, b = (i.convert('L').resize((16, 16), Image.Resampling.BOX).tobytes() for i in (img, other))
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a) < 14
    except Exception:
        return True


def _audio_has_embedded_cover(audio_path: str) -> bool:
    """Indica rápidamente si el archivo de audio ya contiene una portada embebida."""
    return bool(_get_audio_embedded_cover_bytes(audio_path))


def _audio_has_square_cover(audio_path: str) -> bool:
    """Devuelve True solo si la portada embebida existe y es cuadrada (>= 0.88)."""
    raw = _get_audio_embedded_cover_bytes(audio_path)
    if not raw:
        return False
    try:
        with Image.open(io.BytesIO(raw)) as img:
            w, h = img.size
        if w <= 0 or h <= 0:
            return False
        return (min(w, h) / max(w, h)) >= 0.88
    except Exception:
        return False


def _write_cached_audio_cover(rel_path: str, jpeg_bytes: bytes):
    """Guarda en audio_cache/<md5>.jpg (360x360), limpia thumbnails planos legacy y caché negativa."""
    if not rel_path or not jpeg_bytes:
        return
    norm_rel = rel_path.replace('\\', '/').lstrip('/').lower()
    _NO_COVER_CACHE.discard(norm_rel)
    audio_cache_dir = os.path.join(THUMBNAILS_FOLDER, 'audio_cache')
    os.makedirs(audio_cache_dir, exist_ok=True)
    path_hash = hashlib.md5(norm_rel.encode('utf-8', errors='ignore')).hexdigest()
    dst = os.path.join(audio_cache_dir, f"{path_hash}.jpg")
    out_bytes = jpeg_bytes
    try:
        with Image.open(io.BytesIO(jpeg_bytes)) as img:
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img.thumbnail((360, 360), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=84, optimize=True)
            out_bytes = buf.getvalue()
    except Exception:
        pass
    with open(dst, 'wb') as f:
        f.write(out_bytes)
    try:
        os.remove(os.path.join(audio_cache_dir, f"{path_hash}_hd.jpg"))  # la grande se rehace con la nueva
    except OSError:
        pass
    base = os.path.splitext(os.path.basename(rel_path.replace('\\', '/')))[0]
    if base and _flat_thumb_belongs_to(norm_rel):
        for ext in ('.jpg', '.jpeg', '.webp', '.png'):
            legacy_flat = os.path.join(THUMBNAILS_FOLDER, f"{base}{ext}")
            if os.path.isfile(legacy_flat):
                try:
                    os.remove(legacy_flat)
                except OSError:
                    pass


def _write_downloaded_audio_tags(audio_path, artist='', title='', folder=''):
    """Clean YouTube's category-as-genre tag and write canonical tags for downloaded audio."""
    if not os.path.isfile(audio_path):
        return
    try:
        from concurrent.futures import ThreadPoolExecutor, TimeoutError
        from services.genre_engine import (
            infer_folder_genre,
            is_junk_genre,
            lookup_cached_artist_genre,
            lookup_db_artist_consensus,
            normalize_genre,
            resolve_remote_genre,
            save_cached_artist_genre,
        )
        from services.metadata import extract_artist_candidates

        ext = os.path.splitext(audio_path)[1].lower()
        clean_artist = str(artist or '').strip()
        clean_title = str(title or '').strip()

        def _read_existing():
            if ext == '.mp3':
                try:
                    t = EasyID3(audio_path)
                except Exception:
                    audio_file = MP3(audio_path, ID3=ID3)
                    try:
                        audio_file.add_tags()
                    except Exception:
                        pass
                    audio_file.save()
                    t = EasyID3(audio_path)
                return (
                    'easy',
                    t,
                    str((t.get('artist') or [''])[0] or '').strip(),
                    str((t.get('title') or [''])[0] or '').strip(),
                    str((t.get('genre') or [''])[0] or '').strip(),
                )
            if ext in {'.m4a', '.mp4'}:
                t = MP4(audio_path)
                return (
                    'mp4',
                    t,
                    str((t.get('\xa9ART') or [''])[0] or '').strip(),
                    str((t.get('\xa9nam') or [''])[0] or '').strip(),
                    str((t.get('\xa9gen') or [''])[0] or '').strip(),
                )
            t = MutagenFile(audio_path, easy=True)
            if t is None:
                return None, None, '', '', ''
            return (
                'easy',
                t,
                str((t.get('artist') or [''])[0] or '').strip(),
                str((t.get('title') or [''])[0] or '').strip(),
                str((t.get('genre') or [''])[0] or '').strip(),
            )

        mode_kind, audio, tagged_artist, tagged_title, current_genre = _read_existing()
        if audio is None:
            return

        effective_artist = clean_artist or tagged_artist
        effective_title = clean_title or tagged_title

        lookup_artist = effective_artist
        lookup_title = effective_title or os.path.splitext(os.path.basename(audio_path))[0]
        if not lookup_artist and ' - ' in lookup_title:
            left_part, right_part = lookup_title.split(' - ', 1)
            lookup_artist = left_part.strip()
            lookup_title = right_part.strip() or lookup_title

        new_genre = None
        if is_junk_genre(current_genre):
            resolved = 'Otros'
            resolved_source = 'Local'
            candidates = extract_artist_candidates(lookup_artist) if lookup_artist else []

            # 1. Revisar caché local y consenso de la biblioteca sin red
            if candidates:
                conn = None
                try:
                    conn = get_db()
                    for cand in candidates:
                        cached = lookup_cached_artist_genre(conn, cand)
                        if cached and cached[0] != 'Otros':
                            resolved, resolved_source = cached
                            break
                        db_gen = lookup_db_artist_consensus(conn, cand)
                        if db_gen and db_gen != 'Otros':
                            resolved, resolved_source = db_gen, 'Local'
                            break
                except Exception:
                    pass
                finally:
                    if conn is not None:
                        try:
                            conn.close()
                        except Exception:
                            pass

            # 2. Consultar fuentes remotas si aún no hay género válido
            if resolved == 'Otros' and candidates:
                def _lookup_remote():
                    for cand in candidates:
                        g, src = resolve_remote_genre(cand, lookup_title or '')
                        if g != 'Otros':
                            return g, src
                    return 'Otros', 'Local'

                pool = ThreadPoolExecutor(max_workers=1)
                future = pool.submit(_lookup_remote)
                try:
                    resolved, resolved_source = future.result(timeout=6)
                except TimeoutError:
                    future.cancel()
                except Exception:
                    pass
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)

                if resolved != 'Otros':
                    conn = None
                    try:
                        conn = get_db()
                        save_cached_artist_genre(conn, lookup_artist, resolved, resolved_source)
                        conn.commit()
                    except Exception:
                        pass
                    finally:
                        if conn is not None:
                            try:
                                conn.close()
                            except Exception:
                                pass

            # 3. Fallback por carpeta si las fuentes no encontraron género
            if resolved == 'Otros' and folder:
                resolved = infer_folder_genre(folder) or 'Otros'

            new_genre = resolved if resolved != 'Otros' else 'Otros'
        else:
            norm = normalize_genre(current_genre)
            if norm != 'Otros' and norm != current_genre:
                new_genre = norm

        changed = False
        if mode_kind == 'mp4':
            if clean_artist and clean_artist != tagged_artist:
                audio['\xa9ART'] = [clean_artist]
                changed = True
            if clean_title and clean_title != tagged_title:
                audio['\xa9nam'] = [clean_title]
                changed = True
            if new_genre is not None and new_genre != current_genre:
                audio['\xa9gen'] = [new_genre]
                changed = True
        else:
            if clean_artist and clean_artist != tagged_artist:
                audio['artist'] = [clean_artist]
                changed = True
            if clean_title and clean_title != tagged_title:
                audio['title'] = [clean_title]
                changed = True
            if new_genre is not None and new_genre != current_genre:
                audio['genre'] = [new_genre]
                changed = True

        if changed:
            audio.save()
    except Exception as tag_err:
        print(f"⚠️ Warning escribiendo tags de audio: {tag_err}")


_YT_SEARCH_STOPWORDS = frozenset({
    'the', 'de', 'la', 'el', 'los', 'las', 'y', 'of', 'a', 'en', 'con', 'por',
    'para', 'and', 'in', 'on', 'to', 'feat', 'ft', 'audio', 'official', 'video',
    'lyrics', 'lyric', 'hd', 'hq', 'version', 'remastered', 'topic',
})


def _has_valid_master_pin(data=None):
    """PIN del contenido +18. Un PIN viejo guardado en una TV no bloquea su IP (ver _check_header_master_pin)."""
    payload = data if isinstance(data, dict) else {}
    pin = (
        payload.get('pin')
        or request.args.get('pin')
        or request.headers.get('X-Master-Pin')
        or ''
    )
    return _check_header_master_pin(pin)


def _normalize_search_tokens(text, drop_stopwords=True):
    import unicodedata
    if not text:
        return []
    nfkd = unicodedata.normalize('NFKD', str(text))
    stripped = ''.join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    raw_tokens = re.findall(r'[a-z0-9]+', stripped)
    if not drop_stopwords:
        return raw_tokens
    meaningful = [t for t in raw_tokens if t not in _YT_SEARCH_STOPWORDS]
    return meaningful if meaningful else raw_tokens


def _find_spotify_youtube_candidates(artist, track_title, raw_query, is_audio_mode=True):
    """Busca hasta 3 candidatos relevantes en YouTube verificando coincidencia de título/artista."""
    artist_str = (artist or '').strip()
    title_str = (track_title or '').strip()
    query_str = (raw_query or '').strip()

    if not title_str and ' - ' in query_str:
        left_p, right_p = query_str.split(' - ', 1)
        if not artist_str:
            artist_str = left_p.strip()
        title_str = right_p.strip()
    elif not title_str:
        title_str = query_str

    title_tokens = set(_normalize_search_tokens(title_str, drop_stopwords=True))
    artist_tokens = set(_normalize_search_tokens(artist_str, drop_stopwords=True))
    title_all_lower = ' '.join(_normalize_search_tokens(title_str, drop_stopwords=False))

    queries = []
    if is_audio_mode and query_str:
        queries.append(f"ytsearch5:{query_str} audio")
    if artist_str and title_str:
        q_space = f"{artist_str} {title_str}".strip()
        queries.append(f"ytsearch5:{q_space}")
    if query_str:
        q_raw = f"ytsearch5:{query_str}"
        if q_raw not in queries:
            queries.append(q_raw)

    if not queries:
        return []

    search_opts = _build_ytdlp_base_opts()
    search_opts.update({
        'extract_flat': True,
        'ignoreerrors': True,
        'quiet': True,
        'no_warnings': True,
        'playlistend': 5,
    })

    scored = {}
    high_conf_found = False
    with yt_dlp.YoutubeDL(search_opts) as ydl:
        for q in queries:
            if high_conf_found:
                break
            try:
                info = ydl.extract_info(q, download=False)
            except Exception:
                continue
            entries = (info or {}).get('entries') or []
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                vid = (entry.get('id') or '').strip()
                if not vid:
                    continue
                if entry.get('live_status') == 'is_live':
                    continue
                dur = entry.get('duration')
                if is_audio_mode and dur is not None:
                    try:
                        if float(dur) > 1200:
                            continue
                    except (TypeError, ValueError):
                        pass

                cand_title = entry.get('title') or ''
                cand_channel = entry.get('channel') or entry.get('uploader') or ''
                cand_norm_tokens = set(_normalize_search_tokens(f"{cand_title} {cand_channel}", drop_stopwords=False))
                cand_lower_title = ' '.join(_normalize_search_tokens(cand_title, drop_stopwords=False))
                cand_lower_chan = ' '.join(_normalize_search_tokens(cand_channel, drop_stopwords=False))

                title_hits = len(title_tokens & cand_norm_tokens) if title_tokens else 0
                artist_hits = len(artist_tokens & cand_norm_tokens) if artist_tokens else 0

                if title_tokens:
                    title_ratio = title_hits / len(title_tokens)
                    passes_title = (
                        title_hits >= 1
                        and (
                            title_ratio >= 0.5
                            or (len(title_tokens) <= 2 and title_hits >= 1 and (not artist_tokens or artist_hits >= 1))
                        )
                    )
                    if not passes_title:
                        continue
                    if artist_tokens and len(title_tokens) == 1 and artist_hits < 1:
                        continue
                elif artist_tokens:
                    if artist_hits < 1:
                        continue
                    title_ratio = 0.0
                else:
                    title_ratio = 0.0

                artist_ratio = (artist_hits / len(artist_tokens)) if artist_tokens else 1.0
                score = (title_ratio * 10.0) + (artist_ratio * 6.0)
                if 'topic' in cand_lower_chan or 'official audio' in cand_lower_title or (' audio' in f" {cand_lower_title}"):
                    score += 2.0
                for penalty_word in ('live', 'cover', 'karaoke', 'remix'):
                    if penalty_word in cand_lower_title and penalty_word not in title_all_lower:
                        score -= 2.0

                prev = scored.get(vid)
                if prev is None or score > prev[0]:
                    scored[vid] = (score, f"https://www.youtube.com/watch?v={vid}")
                if score >= 14.0:
                    high_conf_found = True

    ranked = sorted(scored.values(), key=lambda x: x[0], reverse=True)
    return [url for _, url in ranked[:3]]


_INVALID_WIN_FOLDER_CHARS = set(':*?"<>|')


def _resolve_download_target_dir(raw_target_folder):
    base_root = Path(config.DOWNLOAD_FOLDER).resolve()
    raw = str(raw_target_folder or '').strip().replace('\\', '/').strip('/')
    if not raw or raw.lower() in ('.', 'raiz', 'raíz', 'ra\u00e3\u00adz'):
        return (str(base_root), '')

    parts = [p.strip() for p in raw.split('/') if p.strip()]
    if not parts:
        return (str(base_root), '')

    for p in parts:
        if p in ('.', '..') or any((ord(ch) < 32 or ch in _INVALID_WIN_FOLDER_CHARS) for ch in p) or utils.is_ignored_os_entry(p):
            raise ValueError("Carpeta destino inválida")

    norm_rel = '/'.join(parts)
    resolved = validar_path(norm_rel, base=base_root)
    return (str(resolved), norm_rel)


@api_bp.route('/api/download/folders')
def list_download_folders():
    ok, err = _require_admin_or_local()
    if not ok:
        return err
    base_dir = config.DOWNLOAD_FOLDER
    folders = []
    if base_dir and os.path.isdir(base_dir):
        base_abs = os.path.abspath(base_dir)
        for root, dirs, _files in os.walk(base_abs):
            rel_cur = os.path.relpath(root, base_abs)
            depth = 0 if rel_cur == '.' else len(Path(rel_cur).parts)
            if rel_cur != '.':
                folders.append(rel_cur.replace('\\', '/'))
            if depth >= 4:
                dirs[:] = []
                continue
            dirs[:] = sorted(
                [
                    d for d in dirs
                    if d.lower() != 'thumbnails'
                    and not utils.is_ignored_os_entry(d)
                ],
                key=lambda s: s.lower(),
            )
    folders.sort(key=lambda s: s.lower())
    return jsonify({"ok": True, "folders": folders, "root": config.DOWNLOAD_FOLDER})


_DOWNLOAD_START_LOCK = threading.Lock()
_DOWNLOAD_WORK_PREFIX = '.kraken_dl_'
DOWNLOAD_MIN_FREE_BYTES = 1024 ** 3


def _purge_stale_download_dirs(download_dir, max_age_sec=86400):
    """Borra carpetas de trabajo que dejó una descarga interrumpida (cierre o corte de luz)."""
    try:
        names = [n for n in os.listdir(download_dir) if n.startswith(_DOWNLOAD_WORK_PREFIX)]
    except OSError:
        return
    for name in names:
        full = os.path.join(download_dir, name)
        try:
            if os.path.isdir(full) and time.time() - os.path.getmtime(full) > max_age_sec:
                shutil.rmtree(full, ignore_errors=True)
        except OSError:
            pass


@api_bp.route('/descargar', methods=['POST'])
def descargar():
    global stop_download
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}

    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    if not isinstance(data.get('items') or [], list):
        return jsonify({"ok": False, "error": "Lista de descargas inválida."}), 400

    with _DOWNLOAD_START_LOCK:
        if _YTDLP_UPDATE_STATUS.get("running"):
            return jsonify({"ok": False, "error": "Se están actualizando los motores de descarga. Espera a que termine."}), 409
        if progress_status.get("active"):
            return jsonify({"ok": False, "error": "Ya hay una descarga en curso. Espera a que termine o cancélala."}), 409
        # Solo un trabajo aceptado limpia la cancelación anterior
        stop_download = False
        state.stop_download = False
        progress_status.update({
            "active": True,
            "completed_indices": [],
            "failed_indices": [],
            "failed_items": {},
            "engines_outdated": False,
            "failed": False,
            "cancelled": False,
            "completed_at": 0,
            "filename": "Preparando descarga...",
            "details": "",
            "percent": "0%",
            "current_index": -1,
        })

    # Todo se descarga aquí y solo el archivo terminado pasa a la biblioteca
    work = {"dir": None}

    def run_job():
        try:
            job()
        except Exception as job_err:
            print(f"❌ Error inesperado en la descarga: {job_err}")
            progress_status.update({
                "active": False,
                "failed": True,
                "current_index": -1,
                "details": f"La descarga se detuvo por un error: {_clean_ytdlp_error(job_err)}",
            })
        finally:
            if work["dir"]:
                shutil.rmtree(work["dir"], ignore_errors=True)

    def job():
        thumbs_dir = config.THUMBNAILS_FOLDER
        temp_dir = config.TEMP_FOLDER
        history_file = config.HISTORY_FILE

        try:
            download_dir, target_folder_rel = _resolve_download_target_dir(data.get('target_folder'))
            os.makedirs(download_dir, exist_ok=True)
        except (ValueError, OSError) as folder_err:
            progress_status.update({
                "active": False,
                "failed": True,
                "cancelled": False,
                "current_index": -1,
                "failed_indices": [],
                "failed_items": {},
                "percent": "0%",
                "details": f"Carpeta destino inválida: {folder_err}"
            })
            return

        if not config.is_dir_writable(download_dir):
            progress_status.update({
                "active": False,
                "failed": True,
                "cancelled": False,
                "current_index": -1,
                "failed_indices": [],
                "failed_items": {},
                "percent": "0%",
                "details": "La carpeta multimedia está en solo lectura; cambia la ruta a un disco con escritura."
            })
            return

        os.makedirs(thumbs_dir, exist_ok=True)
        os.makedirs(temp_dir, exist_ok=True)
        _purge_stale_download_dirs(download_dir)
        work["dir"] = tempfile.mkdtemp(prefix=_DOWNLOAD_WORK_PREFIX, dir=download_dir)

        items = data.get('items') or []
        tipo = str(data.get('type') or 'm4a_native').strip().lower()
        is_m4a_native = tipo in ('m4a', 'm4a_native', 'audio', 'audio_native')
        is_audio_mode = is_m4a_native or tipo.startswith('mp3')
        raw_ab = str(data.get('audio_bitrate') or '').strip()
        if raw_ab in ('320', '256', '192', '128'):
            mp3_quality = raw_ab
        elif tipo == 'mp3_320':
            mp3_quality = '320'
        elif tipo == 'mp3_256':
            mp3_quality = '256'
        elif tipo == 'mp3_128':
            mp3_quality = '128'
        else:
            mp3_quality = '192'

        try:
            speed = min(8, max(1, int(data.get('speed') or 4)))
        except (TypeError, ValueError):
            speed = 4

        skipped_reason = []

        def _skip_live(info, *, incomplete=False):
            if info.get('is_live') or info.get('live_status') == 'is_live':
                skipped_reason.append('Es una transmisión en vivo: podrás descargarla cuando termine.')
                return skipped_reason[-1]
            return None

        opts = _build_ytdlp_base_opts()
        opts.update({
            'progress_hooks': [progress_hook],
            'postprocessor_hooks': [ytdlp_support.postprocessor_hook],
            'logger': ytdlp_support.DownloadLogger(),
            'match_filter': _skip_live,
            # Cada elemento es una sola pista: un enlace con &list= no debe bajar la lista entera
            'noplaylist': True,
            'playlist_items': '1',
            'writethumbnail': True,
            'postprocessors': [{'key': 'FFmpegMetadata', 'add_metadata': True}],
            'outtmpl': {'default': os.path.join(work["dir"], '%(title)s.%(ext)s')},
            'concurrent_fragment_downloads': speed,
        })

        if is_m4a_native:
            opts['format'] = '141/bestaudio[ext=m4a]/bestaudio[ext=mp4]/bestaudio/best'
        elif is_audio_mode:
            opts['format'] = 'bestaudio/best'
            opts['postprocessors'].insert(0, {
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': mp3_quality,
            })
        elif tipo in ('1080', '720', '480'):
            opts['format'] = (
                f'bestvideo[height<={tipo}][vcodec^=avc1]+bestaudio[ext=m4a]/'
                f'bestvideo[height<={tipo}][ext=mp4]+bestaudio[ext=m4a]/'
                f'bestvideo[height<={tipo}]+bestaudio/best[height<={tipo}]/best'
            )
            opts['merge_output_format'] = 'mp4'
        else:
            opts['format'] = 'bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best'
            opts['merge_output_format'] = 'mp4'
        if not is_audio_mode:
            # Los sitios que dan un solo archivo (webm, flv...) no pasan por la unión de pistas
            opts['postprocessors'].insert(0, {'key': 'FFmpegVideoRemuxer', 'preferedformat': 'mp4'})

        def _mark_item_failed(idx, err_msg):
            if idx not in progress_status["failed_indices"]:
                progress_status["failed_indices"].append(idx)
            progress_status["failed_items"][str(idx)] = err_msg
            print(f"⚠️ Pista {idx + 1}/{len(items)} omitida por error: {err_msg}")
            progress_status["details"] = f"Error en pista {idx + 1}/{len(items)}: {err_msg} (continuando...)"

        def _reset_item_dir(folder):
            shutil.rmtree(folder, ignore_errors=True)
            os.makedirs(folder, exist_ok=True)

        def _wait(seconds):
            deadline = time.time() + seconds
            while time.time() < deadline and not (stop_download or state.stop_download):
                time.sleep(0.2)

        def _fetch(target, options, folder):
            """Descarga una pista; si la conexión falla, pide un enlace nuevo una vez más."""
            for last_try in (False, True):
                skipped_reason.clear()
                try:
                    with yt_dlp.YoutubeDL(options) as single:
                        single.download([target])
                    if skipped_reason:
                        raise ValueError(skipped_reason[0])
                    return
                except Exception as dl_err:
                    if last_try or stop_download or state.stop_download or not ytdlp_support.is_transient(dl_err):
                        raise
                    progress_status["details"] = "La conexión falló. Reintentando..."
                    _reset_item_dir(folder)
                    _wait(3)

        was_cancelled = False
        downloaded_paths = []
        for i, item in enumerate(items):
            if downloaded_paths and len(items) > 5:
                # Una pausa corta evita que el sitio bloquee las listas largas
                _wait(random.uniform(1, 2.5))
            if stop_download or state.stop_download:
                was_cancelled = True
                break

            progress_status["current_index"] = i
            progress_status["percent"] = "0%"
            url = ''
            clean = None
            item_dir = os.path.join(work["dir"], str(i))

            try:
                if not isinstance(item, dict):
                    raise ValueError("Elemento de la lista inválido")
                url = str(item.get('url') or '').strip()
                raw_title = str(item.get('title') or '').strip()
                is_spotify = _is_spotify_input(url, item)
                sp_artist = str(item.get('artist') or '').strip()
                sp_title = str(item.get('track_title') or '').strip()
                sp_thumb = str(item.get('thumbnail') or item.get('cover') or '').strip()
                _reset_item_dir(item_dir)

                orig_sp_default = f"{sp_artist} - {sp_title}".strip(' -')
                if (
                    is_spotify
                    and raw_title
                    and raw_title.startswith(('http://', 'https://'))
                    and not _is_spotify_input(raw_title)
                ):
                    # El usuario pegó un enlace directo (ej. YouTube) en la caja de título para reemplazar una búsqueda fallida
                    is_spotify = False
                    download_target = raw_title
                    clean = sanitize_name(orig_sp_default or raw_title)
                    progress_status["filename"] = clean
                    progress_status["details"] = "Iniciando descarga desde enlace directo..."
                elif is_spotify:
                    if raw_title and not raw_title.startswith('http') and raw_title != orig_sp_default:
                        if ' - ' in raw_title:
                            left_p, right_p = raw_title.split(' - ', 1)
                            sp_artist, sp_title = left_p.strip(), right_p.strip()
                        else:
                            sp_title = raw_title.strip()
                        query = raw_title.strip()
                    else:
                        if (not sp_artist and not sp_title) and ' - ' in raw_title:
                            left_p, right_p = raw_title.split(' - ', 1)
                            sp_artist, sp_title = left_p.strip(), right_p.strip()
                        if (not raw_title or raw_title.startswith('http') or (not sp_title and not sp_artist)) and url:
                            try:
                                _, sp_tracks, _, _ = _extract_spotify_embed_tracks(url=url)
                                if sp_tracks:
                                    sp_artist = (sp_tracks[0].get('artist') or '').strip()
                                    sp_title = (sp_tracks[0].get('title') or '').strip()
                                    sp_thumb = sp_thumb or (sp_tracks[0].get('thumbnail') or '').strip()
                                    raw_title = f"{sp_artist} - {sp_title}".strip(' -')
                            except Exception:
                                pass
                        query = f"{sp_artist} - {sp_title}".strip(' -') if (sp_artist or sp_title) else raw_title
                    if not query:
                        raise ValueError("Spotify: no se pudo resolver el título de la canción")
                    clean = sanitize_name(query)
                    progress_status["filename"] = f"Spotify → YT: {clean}"
                    progress_status["details"] = "Buscando coincidencia en YouTube..."
                else:
                    clean = sanitize_name(raw_title or url)
                    download_target = url
                    progress_status["filename"] = clean
                    progress_status["details"] = "Iniciando descarga..."

                target_ext = 'm4a' if is_m4a_native else ('mp3' if is_audio_mode else 'mp4')
                item_uid = item.get('uid') or item.get('id') or make_uid({'title': clean, 'url': url})
                if _previous_download(load_json(history_file), item_uid, url, target_folder_rel, target_ext):
                    progress_status["details"] = "Ya estaba descargado"
                    progress_status["completed_indices"].append(i)
                    continue

                possible_mp3 = os.path.join(download_dir, f"{clean}.mp3")
                possible_m4a = os.path.join(download_dir, f"{clean}.m4a")
                possible_mp4 = os.path.join(download_dir, f"{clean}.mp4")

                if os.path.exists(possible_mp3) or os.path.exists(possible_m4a) or os.path.exists(possible_mp4):
                    raw_uploader = str(item.get('uploader') or '').strip()
                    if raw_uploader:
                        clean = f"{clean} - {sanitize_name(raw_uploader)}"
                    else:
                        fallback_id = item.get('source_id') or item.get('id') or item.get('uid') or str(int(time.time()))
                        clean = f"{clean} [{sanitize_name(str(fallback_id))}]"

                final_output = os.path.join(download_dir, f"{clean}.{target_ext}")
                if os.path.exists(final_output):
                    # Mismo título y mismo autor: ya está en la biblioteca, no se vuelve a bajar ni se toca
                    progress_status["details"] = "Ya estaba descargado"
                    progress_status["completed_indices"].append(i)
                    continue
                if shutil.disk_usage(download_dir).free < DOWNLOAD_MIN_FREE_BYTES:
                    raise OSError('No space left: menos de 1 GB libre')
                expected_output = os.path.join(item_dir, f"{clean}.{target_ext}")
                cur_opts = copy.deepcopy(opts)
                # El % es especial en la plantilla de yt-dlp ("100% Real" sería otra cosa)
                cur_opts['outtmpl']['default'] = os.path.join(item_dir, clean).replace('%', '%%') + '.%(ext)s'

                def _ensure_m4a_native_output():
                    if not is_m4a_native or os.path.isfile(expected_output):
                        return
                    for alt_ext in ('.webm', '.opus', '.ogg', '.mp4', '.aac'):
                        alt_file = os.path.join(item_dir, f"{clean}{alt_ext}")
                        if os.path.isfile(alt_file) and os.path.getsize(alt_file) > 0:
                            progress_status["details"] = "Convirtiendo el audio..."
                            ffmpeg_bin = getattr(config, 'FFMPEG_PATH', None) or 'ffmpeg'
                            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
                            # Un .mp4 puede traer imagen: se queda solo el audio, sin recodificar si ya es AAC
                            codecs = [['-c:a', 'copy']] if alt_ext in ('.mp4', '.aac') else []
                            codecs.append(['-c:a', 'aac', '-b:a', '160k'])
                            for n, codec in enumerate(codecs, 1):
                                done = subprocess.run(
                                    [ffmpeg_bin, '-y', '-i', alt_file, '-vn', *codec, '-movflags', '+faststart', expected_output],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800,
                                    check=n == len(codecs), **kwargs
                                )
                                if done.returncode == 0:
                                    break
                            if os.path.isfile(expected_output) and os.path.getsize(expected_output) > 0:
                                try:
                                    os.remove(alt_file)
                                except OSError:
                                    pass
                            return

                if is_spotify:
                    candidates = _find_spotify_youtube_candidates(
                        sp_artist, sp_title, query, is_audio_mode=is_audio_mode
                    )
                    last_err = None
                    for cand_url in candidates:
                        if stop_download or state.stop_download:
                            was_cancelled = True
                            break
                        try:
                            _fetch(cand_url, cur_opts, item_dir)
                            _ensure_m4a_native_output()
                            if os.path.isfile(expected_output):
                                break
                        except Exception as cand_err:
                            last_err = cand_err
                            _reset_item_dir(item_dir)

                    if was_cancelled or stop_download or state.stop_download:
                        was_cancelled = True
                        break

                    if not os.path.isfile(expected_output) and shutil.which("spotdl"):
                        print("⚠️ yt-dlp no encontró candidato válido para Spotify, intentando fallback con spotdl...")
                        kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
                        spotdl_cmd = [
                            "spotdl", "download", url,
                            "--output", os.path.join(item_dir, f"{clean}.{{output-ext}}")
                        ]
                        if is_m4a_native:
                            spotdl_cmd.extend(["--format", "m4a", "--bitrate", "disable"])
                        ffmpeg_path = getattr(config, 'FFMPEG_PATH', None)
                        if ffmpeg_path and ffmpeg_path != 'ffmpeg' and os.path.exists(ffmpeg_path):
                            spotdl_cmd.extend(["--ffmpeg", ffmpeg_path])
                        subprocess.run(spotdl_cmd, check=True, timeout=900, **kwargs)

                    if not os.path.isfile(expected_output):
                        if last_err is not None and candidates:
                            raise last_err
                        raise FileNotFoundError("No se encontró una coincidencia descargable en YouTube")
                else:
                    _fetch(download_target, cur_opts, item_dir)
                    _ensure_m4a_native_output()
                    if not os.path.isfile(expected_output):
                        raise FileNotFoundError("No se generó el archivo final de descarga")

                if is_audio_mode:
                    _write_downloaded_audio_tags(expected_output, artist=sp_artist, title=sp_title or (clean if is_spotify else ''), folder=target_folder_rel)

                # Optimización de carátula cuadrada oficial (Spotify -> iTunes -> Deezer -> fallback yt-dlp recortado 1:1)
                yt_thumb_src = None
                for ext in ('.webp', '.jpg', '.jpeg', '.png'):
                    cand_src = os.path.join(item_dir, f"{clean}{ext}")
                    if os.path.exists(cand_src):
                        yt_thumb_src = cand_src
                        break

                cover_bytes = None
                if is_audio_mode:
                    pref_thumb = sp_thumb if is_spotify else ''
                    art_q = sp_artist or (clean.split(' - ', 1)[0].strip() if ' - ' in clean else '')
                    tit_q = sp_title or (clean.split(' - ', 1)[1].strip() if ' - ' in clean else clean)
                    cover_bytes, _ = _fetch_official_square_cover_jpeg(art_q, tit_q, preferred_url=pref_thumb)
                    if not cover_bytes and yt_thumb_src:
                        try:
                            with Image.open(yt_thumb_src) as img:
                                cover_bytes = _normalize_square_cover_jpeg(img, max_size=1080)
                        except Exception as img_err:
                            print("Error procesando thumbnail audio:", img_err)
                    if cover_bytes:
                        if os.path.isfile(expected_output):
                            _embed_cover_jpeg_into_audio(expected_output, cover_bytes)
                    if yt_thumb_src and os.path.exists(yt_thumb_src):
                        try:
                            os.remove(yt_thumb_src)
                        except OSError:
                            pass
                elif yt_thumb_src:
                    src = yt_thumb_src
                    ext = os.path.splitext(src)[1].lower()
                    try:
                        dst = os.path.join(thumbs_dir, f"{clean}.jpg")
                        with Image.open(src) as img:
                            if img.mode != 'RGB':
                                img = img.convert('RGB')
                            img.thumbnail((500, 500))
                            img.save(dst, "JPEG", quality=80, optimize=True)
                        os.remove(src)
                    except Exception as img_err:
                        print("Error procesando thumbnail:", img_err)
                        shutil.move(src, os.path.join(thumbs_dir, f"{clean}{ext}"))

                if os.path.exists(final_output):
                    raise FileExistsError(f'Ya existe "{clean}.{target_ext}" en la carpeta destino')
                os.rename(expected_output, final_output)
                if is_audio_mode and cover_bytes:
                    rel_out = os.path.join(target_folder_rel, f"{clean}.{target_ext}").replace('\\', '/').lstrip('/') if target_folder_rel else f"{clean}.{target_ext}"
                    try:
                        _write_cached_audio_cover(rel_out, cover_bytes)
                    except Exception:
                        pass

                with _HISTORY_LOCK:
                    h = load_json(history_file)
                    h[item_uid] = {
                        'title': clean,
                        'filename': f"{clean}.{target_ext}",
                        'folder': target_folder_rel,
                        'url': url,
                        'date': time.time()
                    }
                    save_json(history_file, h)

                progress_status["completed_indices"].append(i)
                if os.path.isfile(final_output):
                    downloaded_paths.append(final_output)

            except Exception as e:
                if stop_download or state.stop_download:
                    was_cancelled = True
                    break
                print(f"❌ Error descargando {url or i + 1}: {e}")
                _mark_item_failed(i, _clean_ytdlp_error(e))
                continue
            finally:
                shutil.rmtree(item_dir, ignore_errors=True)

        completed_count = len(progress_status["completed_indices"])
        failed_count = len(progress_status["failed_indices"])
        all_failed = (completed_count == 0 and failed_count > 0 and not was_cancelled)

        if was_cancelled:
            if completed_count or failed_count:
                final_summary = f"Cancelado: {completed_count} descargadas · {failed_count} con error"
            else:
                final_summary = "Descarga cancelada"
        elif failed_count == 0:
            final_summary = "Listo"
        elif completed_count > 0:
            final_summary = f"Completado: {completed_count} descargadas · {failed_count} con error"
        else:
            if failed_count == 1:
                first_k = str(progress_status["failed_indices"][0])
                final_summary = progress_status["failed_items"].get(first_k) or "Falló la descarga de la pista"
            else:
                final_summary = f"Fallaron {failed_count} de {len(items)} pistas"

        if completed_count > 0:
            try:
                index_downloaded_files(downloaded_paths)
                _clear_library_caches()
            except Exception as idx_err:
                print(f"⚠️ Error indexando descargas en caliente: {idx_err}")

            def delayed_rescan():
                time.sleep(1)
                try:
                    state.RESCAN_IN_PROGRESS = True
                    escanear_archivos_fisicos(finalize_status=False)
                except Exception as scan_err:
                    print(f"⚠️ Error reescaneando biblioteca tras descarga: {scan_err}")
                finally:
                    try:
                        _clear_library_caches()
                        generar_biblioteca_viva()
                    except Exception as lib_err:
                        print(f"⚠️ Error refrescando biblioteca tras descarga: {lib_err}")
                    _finish_rescan_status()
                    state.RESCAN_IN_PROGRESS = False
                    progress_status.update({
                        "active": False,
                        "percent": "100%",
                        "failed": False,
                        "cancelled": was_cancelled,
                        "completed_at": time.time(),
                        "current_index": -1,
                        "details": final_summary,
                    })

            threading.Thread(target=delayed_rescan, daemon=True).start()
            print("✅ Biblioteca actualizada tras descarga.")
        else:
            progress_status.update({
                "active": False,
                "percent": "0%" if all_failed else "100%",
                "failed": all_failed,
                "cancelled": was_cancelled,
                "completed_at": 0 if all_failed else time.time(),
                "current_index": -1,
                "details": final_summary,
            })

    threading.Thread(target=run_job, daemon=True).start()
    return jsonify({"ok": True})

@api_bp.route('/estado')
def estado():
    return jsonify({
        "rescan": bool(state.RESCAN_IN_PROGRESS or state.RESCAN_STATUS.get("active")),
        "rescan_status": dict(state.RESCAN_STATUS)
    })

@api_bp.route('/analizar', methods=['POST'])
def analizar():
    try:
        payload = request.get_json(silent=True) or {}
        ok, err = _require_admin_or_local(payload)
        if not ok:
            return err
        url_input = payload.get('url', '')
        hist = load_json(config.HISTORY_FILE)
        clean = []
        errors = []
        sp_meta = {
            'spotify_api_used': False,
            'possibly_truncated_100': False,
            'spotify_api_note': '',
            'spotify_owner_name': '',
            'spotify_total_hint': 0,
        }

        # ===== PARSEAR MÚLTIPLES URLs =====
        urls = []
        for raw_line in str(url_input or '').splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if ',' in line and any(tok in line.lower() for tok in ('http://', 'https://', 'spotify:')):
                urls.extend(p.strip() for p in line.split(',') if p.strip())
            else:
                urls.append(line)

        sp_track_urls = []
        other_urls = []
        for u in urls:
            if _SPOTIFY_TRACK_LINK_RE.search(u) and not re.search(r'(?:playlist|album)[/:]', u, re.IGNORECASE):
                sp_track_urls.append(u)
            else:
                other_urls.append(u)

        if sp_track_urls:
            try:
                entries = _analizar_single_url('\n'.join(sp_track_urls), hist, meta_out=sp_meta)
                clean.extend(entries)
            except Exception as single_err:
                errors.append(_clean_ytdlp_error(single_err))

        for url in other_urls:
            try:
                entries = _analizar_single_url(url, hist, meta_out=sp_meta)
                clean.extend(entries)
            except Exception as single_err:
                errors.append(_clean_ytdlp_error(single_err))

        def _entry_key(entry, m_obj=None):
            if m_obj and m_obj.get('path'):
                return ('lib', m_obj['path'])
            if entry.get('source_id'):
                return ('sid', str(entry.get('source') or ''), str(entry['source_id']))
            if entry.get('uid'):
                return ('uid', str(entry['uid']))
            return ('title', _normalize_track_str(entry.get('title') or ''))

        in_library_count = 0
        if clean:
            try:
                match_queries = []
                for entry in clean:
                    raw_t = (entry.get('track_title') or entry.get('title') or '').strip()
                    raw_a = (entry.get('artist') or '').strip()
                    if not raw_a and ' - ' in raw_t:
                        left_p, right_p = raw_t.split(' - ', 1)
                        raw_a, raw_t = left_p.strip(), right_p.strip()
                    match_queries.append({
                        'title': raw_t,
                        'artist': raw_a,
                        'uri': entry.get('url') or '',
                        'spotify_url': entry.get('url') or '',
                    })
                matched_list, _ = _match_spotify_tracks_with_library(match_queries)
                seen_list_keys = set()
                for entry, m_res in zip(clean, matched_list):
                    m_obj = m_res.get('match') if m_res.get('found') else None
                    entry['in_library'] = bool(m_obj)
                    entry['library_match'] = m_obj
                    entry['already_owned'] = bool(entry.get('is_downloaded') or m_obj)
                    list_key = _entry_key(entry, m_obj)
                    is_dup = bool(m_res.get('is_duplicate_in_playlist') or (list_key in seen_list_keys))
                    seen_list_keys.add(list_key)
                    entry['is_duplicate_in_list'] = is_dup
                    if m_obj:
                        in_library_count += 1
            except Exception as lib_match_err:
                print(f"⚠️ Warning verificando biblioteca en /analizar: {lib_match_err}")
                seen_list_keys = set()
                for entry in clean:
                    entry.setdefault('in_library', False)
                    entry.setdefault('library_match', None)
                    entry['already_owned'] = bool(entry.get('is_downloaded'))
                    list_key = _entry_key(entry, None)
                    is_dup = list_key in seen_list_keys
                    seen_list_keys.add(list_key)
                    entry['is_duplicate_in_list'] = is_dup
                in_library_count = 0

        new_count = sum(1 for e in clean if not e.get('already_owned'))
        duplicate_count = sum(1 for e in clean if e.get('is_duplicate_in_list'))
        unique_owned_count = sum(1 for e in clean if e.get('already_owned') and not e.get('is_duplicate_in_list'))
        unique_new_count = sum(1 for e in clean if (not e.get('already_owned')) and not e.get('is_duplicate_in_list'))
        spotify_api_used = bool(sp_meta.get('spotify_api_used'))
        resp = {
            "entries": clean,
            "in_library_count": in_library_count,
            "new_count": new_count,
            "duplicate_count": duplicate_count,
            "unique_owned_count": unique_owned_count,
            "unique_new_count": unique_new_count,
            "spotify_api_used": spotify_api_used,
            "possibly_truncated_100": bool(sp_meta.get('possibly_truncated_100')),
            "spotify_api_note": '' if spotify_api_used else (sp_meta.get('spotify_api_note') or ''),
            "spotify_owner_name": sp_meta.get('spotify_owner_name') or '',
            "spotify_total_hint": int(sp_meta.get('spotify_total_hint') or 0),
        }
        if not clean and errors:
            resp["error"] = errors[0]
        return jsonify(resp)

    except Exception as e:
        print("Error en analizar:", e)
        return jsonify({"entries": [], "error": _clean_ytdlp_error(e)})


def _analizar_single_url(url, hist, meta_out=None):
    """Procesa una sola URL y devuelve la lista de entries"""
    clean = []

    # ===== SPOTIFY (Embed nativo + fallback opcional a spotdl) =====
    if _is_spotify_input(url):
        embed_error = None
        try:
            _SPOTIFY_TLS.last_api_note = ''
            _SPOTIFY_TLS.last_owner_name = ''
            _SPOTIFY_TLS.last_total_hint = 0
            _, sp_tracks, source_mode, _ = _extract_spotify_embed_tracks(url=url)
            if isinstance(meta_out, dict):
                sp_api_used = str(source_mode or '').startswith('spotify_api_')
                total_hint = int(getattr(_SPOTIFY_TLS, 'last_total_hint', 0) or 0)
                owner_name = str(getattr(_SPOTIFY_TLS, 'last_owner_name', '') or '')
                meta_out['spotify_api_used'] = bool(meta_out.get('spotify_api_used') or sp_api_used)
                if owner_name and not meta_out.get('spotify_owner_name'):
                    meta_out['spotify_owner_name'] = owner_name
                if total_hint > int(meta_out.get('spotify_total_hint') or 0):
                    meta_out['spotify_total_hint'] = total_hint
                if (not sp_api_used) and source_mode in ('spotify_playlist', 'spotify_album'):
                    if total_hint > len(sp_tracks) or (total_hint == 0 and len(sp_tracks) == 100):
                        meta_out['possibly_truncated_100'] = True
                if not sp_api_used:
                    note = getattr(_SPOTIFY_TLS, 'last_api_note', '') or ''
                    if note:
                        meta_out['spotify_api_note'] = note
            for t in sp_tracks:
                t_title = (t.get('title') or '').strip()
                t_artist = (t.get('artist') or '').strip()
                titulo = f"{t_artist} - {t_title}" if (t_artist and t_title) else (t_title or t_artist or 'Sin título')
                sp_url = (t.get('spotify_url') or '').strip() or url
                uri_or_url = (t.get('uri') or sp_url).strip()
                m_tid = _SPOTIFY_TRACK_LINK_RE.search(uri_or_url)
                source_id = m_tid.group(1) if m_tid else None
                uid = make_uid({'title': titulo, 'url': sp_url})
                clean.append({
                    'title': titulo,
                    'artist': t_artist,
                    'track_title': t_title,
                    'url': sp_url,
                    'thumbnail': t.get('thumbnail') or '',
                    'is_downloaded': uid in hist,
                    'uid': uid,
                    'source_id': source_id,
                    'id': source_id or uid,
                    'source': 'spotify'
                })
            if clean:
                return clean
        except Exception as e:
            embed_error = e
            print("Spotify embed error:", e)

        if shutil.which("spotdl"):
            temp_dir = config.TEMP_FOLDER
            os.makedirs(temp_dir, exist_ok=True)
            temp_file = os.path.join(temp_dir, f"spotdl_tmp_{os.getpid()}_{threading.get_ident()}.spotdl")
            try:
                kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
                subprocess.run(
                    ["spotdl", "--no-cache", "save", url, "--save-file", temp_file],
                    timeout=25,
                    check=True,
                    **kwargs
                )
                if os.path.exists(temp_file):
                    with open(temp_file, "r", encoding="utf-8") as f:
                        tracks = json.load(f)
                    for t in tracks:
                        t_artist = (t.get('artist') or '').strip()
                        t_name = (t.get('name') or '').strip()
                        titulo = f"{t_artist} - {t_name}".strip(' -')
                        sp_url = t.get('url') or url
                        uid = make_uid({'title': titulo, 'url': sp_url})
                        source_id = t.get('track_id')
                        clean.append({
                            'title': titulo,
                            'artist': t_artist,
                            'track_title': t_name,
                            'url': sp_url,
                            'thumbnail': t.get('thumbnail') or '',
                            'is_downloaded': uid in hist,
                            'uid': uid,
                            'source_id': source_id,
                            'id': source_id or uid,
                            'source': 'spotify'
                        })
                    if clean:
                        return clean
            except Exception as spot_err:
                print("SpotDL error:", spot_err)
                if embed_error is None:
                    embed_error = spot_err
            finally:
                try:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)
                except OSError:
                    pass

        if embed_error:
            raise embed_error
        return []

    # ===== YT-DLP =====
    ydl_errors = []

    class _YdlErrLogger:
        def debug(self, msg):
            pass
        def info(self, msg):
            pass
        def warning(self, msg):
            pass
        def error(self, msg):
            ydl_errors.append(_clean_ytdlp_error(msg))

    ydl_opts = _build_ytdlp_base_opts()
    ydl_opts.update({
        'extract_flat': 'in_playlist',
        'ignoreerrors': True,
        'logger': _YdlErrLogger(),
    })

    target_query = url
    if not url.lower().startswith(('http://', 'https://', 'ytsearch', 'spotify:')):
        target_query = f"ytsearch5:{url}"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(target_query, download=False)
        if not info:
            raise RuntimeError(ydl_errors[-1] if ydl_errors else "No se pudo obtener información del enlace")

        raw_entries = info.get('entries')
        entries = list(raw_entries) if raw_entries is not None else [info]
        if not entries and ydl_errors:
            raise RuntimeError(ydl_errors[-1])

        for e in entries:
            if not e:
                continue

            source_id = e.get('id')
            raw_e_url = (e.get('url') or '').strip()
            webpage_url = (e.get('webpage_url') or '').strip()
            if raw_e_url.startswith(('http://', 'https://')):
                entry_url = raw_e_url
            elif webpage_url.startswith(('http://', 'https://')):
                entry_url = webpage_url
            elif source_id and (
                e.get('ie_key') == 'Youtube'
                or 'youtube.com' in target_query.lower()
                or 'youtu.be' in target_query.lower()
                or target_query.lower().startswith('ytsearch')
            ):
                entry_url = f"https://www.youtube.com/watch?v={source_id}"
            else:
                entry_url = raw_e_url or url

            thumb = e.get('thumbnail')
            if not thumb and isinstance(e.get('thumbnails'), list) and e['thumbnails']:
                thumb = e['thumbnails'][-1].get('url') or e['thumbnails'][0].get('url')
            if not thumb and source_id and ('youtube' in entry_url.lower() or 'youtu.be' in entry_url.lower()):
                thumb = f"https://i.ytimg.com/vi/{source_id}/mqdefault.jpg"

            uid = make_uid({
                'extractor': e.get('extractor') or info.get('extractor') or '',
                'webpage_url': webpage_url or entry_url,
                'title': e.get('title') or ''
            })

            clean.append({
                'title': e.get('title') or f"Video {source_id or len(clean) + 1}",
                'url': entry_url,
                'thumbnail': thumb or '',
                'is_downloaded': uid in hist,
                'uid': uid,
                'source_id': source_id,
                'id': source_id or uid,
                'uploader': e.get('uploader') or e.get('channel') or '',
                'source': 'generic'
            })

    if not clean and ydl_errors:
        raise RuntimeError(ydl_errors[-1])

    return clean


BIB_CACHE_BY_OWNER = {}
BIB_CACHE_TIME = 0


def _clear_library_caches():
    global BIB_CACHE_BY_OWNER, BIB_CACHE_TIME
    BIB_CACHE_BY_OWNER = {}
    BIB_CACHE_TIME = 0
    try:
        state.MIXES_CACHE = None
    except Exception:
        pass


@api_bp.route('/api/duplicates/scan', methods=['POST'])
def scan_duplicates_api():
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    started = start_scan()
    return jsonify({'ok': True, 'started': started, 'status': get_scan_status()})


@api_bp.route('/api/duplicates/status')
def duplicates_status_api():
    return jsonify({'ok': True, 'status': get_scan_status()})


@api_bp.route('/api/duplicates')
def duplicates_api():
    ok, err = _require_admin_or_local()
    if not ok:
        return err
    try:
        offset = max(0, int(request.args.get('offset', 0)))
        limit = min(100, max(10, int(request.args.get('limit', 60))))
    except ValueError:
        offset, limit = 0, 60
    conn = get_db()
    rows = conn.execute('''
        SELECT d.group_key, d.kind, d.confidence, d.reason, d.decision,
               m.id, m.rel_path, m.filename, m.title, m.artist, m.album, m.genre,
               m.duration_sec, m.size_bytes, m.media_type, m.is_hidden,
               m.audio_codec, m.bit_rate
        FROM duplicate_candidates d
        JOIN media m ON m.id = d.media_id
        WHERE d.decision IS NULL OR d.decision != 'dismiss'
        ORDER BY d.kind, d.group_key, m.artist, m.title
    ''').fetchall()
    conn.close()

    groups = {}
    for row in rows:
        groups.setdefault(row['group_key'], []).append(row)
    # Un grupo con una sola copia, o ya decidido entero, no tiene nada que revisar
    all_groups = [g for g in groups.values() if len(g) > 1 and any(row['decision'] is None for row in g)]
    result = []
    for rows in all_groups[offset:offset + limit]:
        ranked = []
        for row in rows:
            info = duplicates_mod.quality_info(row)
            ranked.append((duplicates_mod.keeper_rank(row, info, row['decision'] == 'keep'), row, info))
        ranked.sort(key=lambda entry: entry[0])
        result.append({
            'key': rows[0]['group_key'],
            'kind': rows[0]['kind'],
            'confidence': rows[0]['confidence'],
            'reason': rows[0]['reason'],
            'keep_id': ranked[0][1]['id'],
            'items': [{
                'id': row['id'],
                'path': row['rel_path'],
                'filename': row['filename'],
                'title': row['title'],
                'artist': row['artist'],
                'album': row['album'],
                'duration_sec': row['duration_sec'],
                'size_bytes': info['real_size'] if info['exists'] else row['size_bytes'],
                'type': row['media_type'],
                'is_hidden': bool(row['is_hidden']),
                'kept': row['decision'] == 'keep',
                'exists': info['exists'],
                'format': info['format'],
                'lossless': info['lossless'],
                'bitrate_kbps': info['bitrate_kbps'],
            } for _, row, info in ranked],
        })
    return jsonify({'ok': True, 'groups': result,
                    'group_count': len(all_groups),
                    'item_count': sum(len(group) for group in all_groups),
                    'offset': offset,
                    'has_more': offset + len(result) < len(all_groups)})


def _after_duplicate_deleted(conn, old, new):
    """Lo que no vive en la base: carátula suelta, calificaciones y registro de descargas pasan a la copia conservada."""
    old_rel = str(old['rel_path']).replace('\\', '/').strip('/')
    new_rel = str(new['rel_path']).replace('\\', '/').strip('/')
    _remove_flat_thumbs(old_rel, conn)
    ratings = load_json(RATINGS_FILE)
    if old_rel in ratings:
        value = ratings.pop(old_rel)
        ratings.setdefault(new_rel, value)
        save_json(RATINGS_FILE, ratings)
    old_name, new_name = os.path.basename(old_rel), os.path.basename(new_rel)
    with _HISTORY_LOCK:
        history = load_json(HISTORY_FILE)
        changed = False
        for entry in history.values():
            if not isinstance(entry, dict) or 'folder' not in entry:
                continue
            folder = str(entry.get('folder') or '').replace('\\', '/').strip('/')
            if (f"{folder}/{entry.get('filename')}" if folder else entry.get('filename')) == old_rel:
                entry['filename'], entry['folder'] = new_name, os.path.dirname(new_rel)
                changed = True
        if changed:
            save_json(HISTORY_FILE, history)


@api_bp.route('/api/duplicates/delete', methods=['POST'])
def duplicates_delete_api():
    """Envía copias a la Papelera; el servidor comprueba cada una justo antes (ver services/duplicates.py)."""
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    try:
        groups = data.get('groups')
        if not isinstance(groups, list) or not groups:
            raise ValueError('No hay archivos seleccionados')
        results = duplicates_mod.delete_duplicates(
            groups, allow_different=data.get('allow_different') is True, on_deleted=_after_duplicate_deleted)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return jsonify({'ok': False, 'error': str(exc) or 'Selección inválida'}), 400
    deleted = sum(1 for item in results if item['ok'])
    if deleted:
        import services.library
        services.library.BIB_CACHE = None
        _clear_library_caches()
    return jsonify({'ok': True, 'deleted': deleted, 'results': results})


@api_bp.route('/api/duplicates/decision', methods=['POST'])
def duplicate_decision_api():
    data = request.get_json(silent=True) or {}
    ok, err = _require_admin_or_local(data)
    if not ok:
        return err
    media_id = data.get('media_id')
    decision = data.get('decision')
    if not media_id or decision not in ('keep', 'dismiss'):
        return jsonify({'error': 'Decision invalida'}), 400
    conn = get_db()
    group_key = data.get('group_key')
    conn.execute("UPDATE duplicate_candidates SET decision = ? WHERE media_id = ? AND (? IS NULL OR group_key = ?)",
                 (decision, media_id, group_key, group_key))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@api_bp.route('/api/duplicates/hide', methods=['POST'])
def duplicate_hide_api():
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    media_id = data.get('media_id')
    hidden = 1 if data.get('hidden', True) else 0
    if not media_id:
        return jsonify({'error': 'Archivo invalido'}), 400
    conn = get_db()
    conn.execute("UPDATE media SET is_hidden = ? WHERE id = ?", (hidden, media_id))
    # Keep the candidate visible in the review panel so it can be restored.
    conn.execute("UPDATE duplicate_candidates SET decision = NULL WHERE media_id = ?",
                 (media_id,))
    conn.commit()
    conn.close()
    _clear_library_caches()
    return jsonify({'ok': True, 'hidden': bool(hidden)})

def filtrar_contenido_kid_mode(data):
    """Filtra el contenido de la biblioteca para modo niños usando reglas estrictas estilo Netflix Kids."""
    from services.video_tagger import is_kid_safe_video

    files_filtrados = []
    for f in data.get('files', []):
        if f.get('type') != 'video':
            files_filtrados.append(f)
            continue
        if is_kid_safe_video(f):
            files_filtrados.append(f)

    data['files'] = files_filtrados
    data['total_files'] = len(files_filtrados)
    data['total_videos'] = sum(1 for f in files_filtrados if f.get('type') == 'video')
    return data


@api_bp.route('/biblioteca')
def biblioteca():
    global BIB_CACHE_BY_OWNER, BIB_CACHE_TIME

    auth_ok, auth_err = _require_authenticated_or_local()
    if not auth_ok:
        return auth_err

    force = request.args.get('fresh') == '1'
    raw_owner = (request.args.get('owner') or '').strip()
    owner_email = raw_owner or 'public'
    
    # Verificar si el usuario está en modo niños
    user_email = get_user_from_request(request)
    if user_email and not _is_request_superadmin():
        owner_email = user_email
    elif user_email and _is_request_superadmin() and not raw_owner:
        owner_email = user_email
    elif not user_email and not _is_direct_local_request():
        owner_email = 'public'
    account_kid_locked = False
    kid_emails = [e for e in (user_email, owner_email if owner_email != 'public' else None) if e]
    if kid_emails:
        conn = None
        try:
            conn = get_db()
            c = conn.cursor()
            for check_email in kid_emails:
                c.execute("SELECT is_kid_mode FROM users WHERE email = ? COLLATE NOCASE", (check_email,))
                user_row = c.fetchone()
                if user_row and bool(user_row['is_kid_mode']):
                    account_kid_locked = True
                    break
        except Exception as e:
            print(f"⚠️ Warning verificando kid_mode en /biblioteca: {e}")
        finally:
            if conn:
                conn.close()

    quick_kid_req = request.args.get('kid') in ('1', 'true', 'yes')
    is_kid_mode = account_kid_locked or quick_kid_req

    cache_key = f"{owner_email}::kid" if is_kid_mode else owner_email

    # Si forzamos actualización, limpiamos solo el caché de ESTE usuario (resguardando copia previa si DB está ocupada)
    previous_cached = BIB_CACHE_BY_OWNER.get(cache_key)
    if force and cache_key in BIB_CACHE_BY_OWNER:
        del BIB_CACHE_BY_OWNER[cache_key]

    # Si hay caché válido para este usuario
    if cache_key in BIB_CACHE_BY_OWNER:
        data = BIB_CACHE_BY_OWNER[cache_key]
    else:
        try:
            # Generar exclusiva para este usuario (Playlists privadas)
            data = generar_biblioteca_viva(owner_email)
            
            # Si está en modo niños, filtrar contenido
            if is_kid_mode:
                data = filtrar_contenido_kid_mode(data)
            
            BIB_CACHE_BY_OWNER[cache_key] = data
            BIB_CACHE_TIME = time.time()
        except Exception as e:
            print(f"⚠️ Error recargando /biblioteca desde SQLite: {e}")
            if previous_cached:
                data = previous_cached
                BIB_CACHE_BY_OWNER[cache_key] = previous_cached
            else:
                return jsonify({'ok': False, 'error': str(e), 'files': [], 'folders': [], 'is_kid_mode': is_kid_mode}), 500

    # Adult Vault - Filtrar en una copia superficial para no mutar BIB_CACHE_BY_OWNER en memoria
    has_valid_pin = _has_valid_master_pin() and not is_kid_mode

    all_files = data.get('files', [])
    has_adult_vault = (not is_kid_mode) and any(bool(f.get('is_adult')) for f in all_files)
    visible_files = all_files if has_valid_pin else [f for f in all_files if not f.get('is_adult')]

    resp_data = dict(data)
    resp_data['files'] = visible_files
    resp_data['has_adult_vault'] = has_adult_vault
    resp_data['adult_unlocked'] = bool(has_valid_pin)
    resp_data['total_files'] = len(visible_files)
    resp_data['total_videos'] = sum(1 for f in visible_files if f.get('type') == 'video')
    resp_data['total_folders'] = len(resp_data.get('folders', []))
    resp_data['is_kid_mode'] = is_kid_mode
    resp_data['account_kid_locked'] = account_kid_locked

    resp = jsonify(resp_data)
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Expires'] = '0'
    return resp

@api_bp.route('/api/radio/artist/<path:artist_name>')
@api_bp.route('/radio/artist/<path:artist_name>')
def search_similar_artists_radio(artist_name):
    """
    Crea una radio/playlist dinÃ¡mica basada en artistas similares.
    """
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    artist_name = unquote(artist_name)
    similar_artists = get_similar_artists(artist_name)
    
    # Siempre incluimos al artista original en la lista de bÃºsqueda
    search_list = [artist_name] + similar_artists
    
    conn = get_db()
    c = conn.cursor()
    
    # Construimos la query dinÃ¡mica para buscar tracks de CUALQUIERA de esos artistas
    placeholders = ', '.join(['?'] * len(search_list))
    query = f"""
        SELECT rel_path FROM media 
        WHERE artist IN ({placeholders}) 
        AND media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0
        ORDER BY RANDOM() LIMIT 50
    """
    
    c.execute(query, search_list)
    rows = c.fetchall()
    conn.close()
    
    playlist = [row['rel_path'] for row in rows]
    return jsonify(playlist)

RADIO_GENERIC_GENRES = frozenset({'', 'otros', 'unknown', 'desconocido', 'generos', 'music'})
_RADIO_GENERIC_ARTISTS = frozenset({'', 'desconocido', 'unknown', 'various artists', 'varios artistas'})
_RADIO_UNKNOWN_LANGUAGES = frozenset({'', 'unknown', 'desconocido', 'world', 'instrumental'})

RADIO_GENRE_FAMILIES = {
    'post_punk_dark': frozenset({'post-punk', 'darkwave', 'gothic rock', 'coldwave', 'new wave', 'synth-pop', 'dark electro', 'shoegaze', 'dream pop', 'industrial rock'}),
    'indie_alt': frozenset({'indie rock', 'alternative rock', 'indie pop', 'britpop', 'grunge', 'garage rock', 'shoegaze', 'dream pop', 'post-punk', 'rock en español', 'rock', 'folk rock'}),
    'classic_hard_rock': frozenset({'rock', 'classic rock', 'hard rock', 'blues rock', 'psychedelic rock', 'progressive rock', 'art rock', 'rock en español', 'punk rock', 'pop rock'}),
    'punk_ska': frozenset({'punk rock', 'pop punk', 'skate punk', 'post-hardcore', 'emo', 'ska', 'ska punk', 'reggae', 'rock en español'}),
    'reggae_ska': frozenset({'reggae', 'dub', 'dancehall', 'ska', 'ska punk'}),
    'metal': frozenset({'heavy metal', 'thrash metal', 'death metal', 'black metal', 'power metal', 'progressive metal', 'symphonic metal', 'nu metal', 'alternative metal', 'industrial metal', 'metalcore', 'hard rock', 'gothic metal'}),
    'pop_dance': frozenset({'pop', 'pop rock', 'synth-pop', 'electropop', 'dance', 'disco', 'funk', 'r&b', 'soul', 'indie pop', 'latin pop', 'k-pop', 'j-pop'}),
    'electronic': frozenset({'electronic', 'house', 'techno', 'trance', 'drum and bass', 'dubstep', 'ambient', 'downtempo', 'trip-hop', 'synthwave', 'synth-pop', 'electropop', 'dark electro', 'dance', 'lo-fi'}),
    'hip_hop': frozenset({'hip-hop', 'rap', 'trap', 'latin trap', 'boom bap', 'gangsta rap', 'rapcore', 'r&b'}),
    'latin_tropical': frozenset({'salsa', 'cumbia', 'merengue', 'bachata', 'bolero', 'latin', 'latin pop', 'reggaeton', 'bossa nova', 'son cubano', 'vallenato'}),
    'regional_mexicano': frozenset({'banda', 'corridos', 'corridos tumbados', 'norteño', 'ranchera', 'mariachi', 'regional mexicano', 'sierreño', 'grupero'}),
    'acoustic_folk': frozenset({'folk', 'folk rock', 'cantautor', 'trova', 'balada', 'acoustic', 'country', 'blues', 'americana', 'singer-songwriter'}),
    'jazz_soul': frozenset({'jazz', 'blues', 'soul', 'r&b', 'funk', 'bossa nova', 'lounge', 'swing'}),
    'classical': frozenset({'classical', 'opera', 'neoclassical', 'baroque', 'instrumental', 'soundtrack'}),
    'ost_nerd': frozenset({'video game music', 'anime ost', 'soundtrack', 'j-rock', 'j-pop', 'orchestral'}),
}

_GENRE_TO_RADIO_FAMILIES = {}
for _fam_name, _fam_genres in RADIO_GENRE_FAMILIES.items():
    for _g in _fam_genres:
        _GENRE_TO_RADIO_FAMILIES.setdefault(_g, set()).add(_fam_name)


def classify_audio_vault(track):
    """Clasifica una pista de audio en 'audiobook', 'nerd' (OSTs) o 'music'."""
    if not track:
        return 'music'
    rel = str(track.get('path') or track.get('full_folder') or '').replace('\\', '/').lstrip('/').casefold()
    if rel.startswith('audiolibros/') or rel.endswith('.m4b'):
        return 'audiobook'
    if rel.startswith('osts/'):
        return 'nerd'
    genre = str(track.get('genre') or '').strip().casefold()
    if genre in {'video game music', 'anime ost'}:
        return 'nerd'
    return 'music'


def _is_nerd_audio_track(track):
    return classify_audio_vault(track) == 'nerd'


def _normalize_radio_language(lang):
    val = str(lang or '').strip().casefold()
    if val in _RADIO_UNKNOWN_LANGUAGES:
        return None
    return val


def _calcular_similitud_radio(ref, cand, similar_artist_set=None):
    score = 0

    # 1. Género y familias afines
    g1 = str(ref.get('genre') or '').strip().casefold()
    g2 = str(cand.get('genre') or '').strip().casefold()
    g1_known = g1 not in RADIO_GENERIC_GENRES
    g2_known = g2 not in RADIO_GENERIC_GENRES
    if g1_known and g2_known:
        if g1 == g2:
            score += 55
        else:
            fam1 = _GENRE_TO_RADIO_FAMILIES.get(g1, set())
            fam2 = _GENRE_TO_RADIO_FAMILIES.get(g2, set())
            if fam1 and fam2 and (fam1 & fam2):
                score += 30
            else:
                score -= 35
    elif g1_known and not g2_known:
        score -= 10

    # 2. Idioma coherente
    l1 = _normalize_radio_language(ref.get('language'))
    l2 = _normalize_radio_language(cand.get('language'))
    if l1 and l2:
        if l1 == l2:
            score += 35
        else:
            score -= 30

    # 3. Artistas similares (caché Last.fm / DB) y mismo artista/álbum
    a1 = str(ref.get('artist') or '').strip().casefold()
    a2 = str(cand.get('artist') or '').strip().casefold()
    a1_valid = a1 not in _RADIO_GENERIC_ARTISTS
    a2_valid = a2 not in _RADIO_GENERIC_ARTISTS

    if similar_artist_set and a2_valid and a2 in similar_artist_set:
        score += 40
    if a1_valid and a2_valid and a1 == a2:
        score += 20

    alb1 = str(ref.get('album') or '').strip().casefold()
    alb2 = str(cand.get('album') or '').strip().casefold()
    if alb1 and alb2 and alb1 not in ('sencillos', 'unknown', 'desconocido') and alb1 == alb2:
        score += 10

    # 4. Rating positivo (no premiar rating == 0)
    r1 = int(ref.get('rating') or 0)
    r2 = int(cand.get('rating') or 0)
    if r1 >= 3 and r2 >= 3:
        score += 8

    # 5. Similitud acústica por Librosa (BPM y Energía)
    bpm1 = float(ref.get('bpm') or 0.0)
    bpm2 = float(cand.get('bpm') or 0.0)
    if bpm1 > 0 and bpm2 > 0:
        bpm_diff = min(abs(bpm1 - bpm2), abs(bpm1 * 2 - bpm2), abs(bpm1 - bpm2 * 2))
        if bpm_diff <= 6:
            score += 25
        elif bpm_diff <= 15:
            score += 15
        elif bpm_diff > 35:
            score -= 10

    en1 = float(ref.get('energy') or 0.0)
    en2 = float(cand.get('energy') or 0.0)
    if en1 > 0 and en2 > 0:
        en_diff = abs(en1 - en2)
        if en_diff <= 15:
            score += 20
        elif en_diff <= 28:
            score += 10
        elif en_diff > 45:
            score -= 10

    return score


def _pick_radio_candidates(tier_items, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=True):
    """Selecciona pistas de un tier respetando topes por artista y evitando repetición consecutiva."""
    pool = list(tier_items)
    while pool and len(resultado) < limite:
        last_artist = ''
        if resultado:
            last_artist = str(resultado[-1].get('artist') or '').strip().casefold()

        chosen_idx = None
        fallback_same_artist_idx = None

        for idx, entry in enumerate(pool):
            cancion = entry['cancion']
            c_path = str(cancion.get('path') or '').replace('\\', '/').lstrip('/')
            if not c_path or c_path in selected_paths:
                continue

            c_artist = str(cancion.get('artist') or '').strip().casefold()
            is_named = c_artist not in _RADIO_GENERIC_ARTISTS

            if strict_caps and is_named:
                cap = 2 if (ref_artist_key and c_artist == ref_artist_key) else 3
                if artist_counts.get(c_artist, 0) >= cap:
                    continue

            # Evitar abrir la radio con otra pista del mismo artista si hay otro artista compatible
            if not resultado and is_named and ref_artist_key and c_artist == ref_artist_key:
                if fallback_same_artist_idx is None:
                    fallback_same_artist_idx = idx
                continue

            # Evitar el mismo artista consecutivo si hay alternativa en este tier
            if is_named and last_artist and c_artist == last_artist:
                if fallback_same_artist_idx is None:
                    fallback_same_artist_idx = idx
                continue

            chosen_idx = idx
            break

        if chosen_idx is None:
            chosen_idx = fallback_same_artist_idx

        if chosen_idx is None:
            break

        picked = pool.pop(chosen_idx)['cancion']
        p_path = str(picked.get('path') or '').replace('\\', '/').lstrip('/')
        p_artist = str(picked.get('artist') or '').strip().casefold()
        selected_paths.add(p_path)
        if p_artist not in _RADIO_GENERIC_ARTISTS:
            artist_counts[p_artist] = artist_counts.get(p_artist, 0) + 1
        resultado.append(picked)


def _generar_similares_radio(referencia, biblioteca, limite=50, similar_artist_set=None, section=None):
    import random as _random

    if section == 'nerd':
        want_nerd = True
    elif section == 'normal':
        want_nerd = False
    else:
        want_nerd = _is_nerd_audio_track(referencia)

    ref_path = str(referencia.get('path') or '').replace('\\', '/').lstrip('/')
    ref_artist_key = str(referencia.get('artist') or '').strip().casefold()
    if ref_artist_key in _RADIO_GENERIC_ARTISTS:
        ref_artist_key = ''

    tier1 = []
    tier2 = []
    tier3 = []

    for c in biblioteca:
        c_path = str(c.get('path') or '').replace('\\', '/').lstrip('/')
        if not c_path or c_path == ref_path:
            continue
        vault = classify_audio_vault(c)
        if vault == 'audiobook':
            continue
        if (vault == 'nerd') != want_nerd:
            continue

        sc = _calcular_similitud_radio(referencia, c, similar_artist_set=similar_artist_set)
        entry = {'cancion': c, 'score': sc, 'jitter': sc + _random.uniform(-6.0, 6.0)}
        if sc >= 45:
            tier1.append(entry)
        elif sc >= 15:
            tier2.append(entry)
        else:
            tier3.append(entry)

    tier1.sort(key=lambda x: x['jitter'], reverse=True)
    tier2.sort(key=lambda x: x['jitter'], reverse=True)
    tier3.sort(key=lambda x: x['jitter'], reverse=True)

    resultado = []
    selected_paths = set()
    artist_counts = {}

    # 1) Pasada estricta por Tiers 1 y 2 (sin inyectar género aleatorio mientras haya afinidad)
    _pick_radio_candidates(tier1, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=True)
    _pick_radio_candidates(tier2, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=True)

    # 2) Si faltan pistas, relajar tope de artista antes de caer a Tier 3
    if len(resultado) < limite:
        _pick_radio_candidates(tier1, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=False)
        _pick_radio_candidates(tier2, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=False)

    # 3) Último recurso: Tier 3 solo si la biblioteca compatible no alcanza `limite`
    if len(resultado) < limite:
        _pick_radio_candidates(tier3, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=True)
    if len(resultado) < limite:
        _pick_radio_candidates(tier3, resultado, selected_paths, artist_counts, ref_artist_key, limite, strict_caps=False)

    return resultado[:limite]


@api_bp.route('/similar/<path:filepath>')
def obtener_similares(filepath):
    """Endpoint para obtener canciones similares a una específica"""
    import random as _random

    try:
        filepath_decoded = unquote(filepath).replace('\\', '/').lstrip('/')
        section = (request.args.get('section') or '').strip().lower()
        if section not in ('nerd', 'normal'):
            section = ''
        print(f"[Radio] Buscando similares para: {filepath_decoded}")

        bib = BIB_CACHE_BY_OWNER.get('public') or next(iter(BIB_CACHE_BY_OWNER.values()), None)
        if not bib:
            bib = generar_biblioteca_viva()
        audios = [f for f in bib.get('files', []) if f.get('type') == 'audio']

        print(f"[Radio] Biblioteca cargada: {len(audios)} audios")
        if audios:
            print(f"[Radio] Ejemplo path en biblioteca: {audios[0].get('path', 'N/A')}")

        # Búsqueda normalizada
        cancion_ref = None
        for cancion in audios:
            cancion_path = (cancion.get('path') or '').replace('\\', '/').lstrip('/')
            if cancion_path == filepath_decoded:
                cancion_ref = cancion
                break

        # Fallback por sufijo
        if not cancion_ref:
            for cancion in audios:
                cancion_path = (cancion.get('path') or '').replace('\\', '/').lstrip('/')
                if cancion_path.endswith(filepath_decoded) or filepath_decoded.endswith(cancion_path):
                    cancion_ref = cancion
                    print(f"[Radio] Encontrada por sufijo: {cancion_path}")
                    break

        if not cancion_ref:
            print("[Radio] No encontrada en biblioteca, devolviendo aleatorio")
            aleatorio = [
                a for a in audios
                if not section or (_is_nerd_audio_track(a) == (section == 'nerd'))
            ] or audios[:]
            _random.shuffle(aleatorio)
            return jsonify({
                'referencia': {'title': 'Desconocido', 'artist': 'Desconocido', 'path': filepath_decoded},
                'similares': [s.get('path') for s in aleatorio[:50]],
                'total': len(aleatorio[:50])
            })

        ref_artist = str(cancion_ref.get('artist') or '').strip()
        similar_artist_set = get_cached_similar_artists(ref_artist)
        if not similar_artist_set and ref_artist.casefold() not in _RADIO_GENERIC_ARTISTS:
            threading.Thread(target=get_similar_artists, args=(ref_artist,), daemon=True).start()

        print(
            f"[Radio] Referencia encontrada: {cancion_ref.get('title')} - {ref_artist} "
            f"| género: {cancion_ref.get('genre')} | idioma: {cancion_ref.get('language')}"
        )
        similares = _generar_similares_radio(
            cancion_ref,
            audios,
            limite=50,
            similar_artist_set=similar_artist_set,
            section=section or None,
        )
        print(f"[Radio] Similares generados: {len(similares)}")

        return jsonify({
            'referencia': {
                'title': cancion_ref.get('title', 'Desconocido'),
                'artist': cancion_ref.get('artist', 'Desconocido'),
                'path': cancion_ref.get('path')
            },
            'similares': [s.get('path') for s in similares],
            'total': len(similares)
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"[Radio] Error: {e}")
        return jsonify({'error': str(e), 'similares': []})

_YTDLP_UPDATE_LOCK = threading.Lock()
_YTDLP_UPDATE_STATUS = {
    "running": False,
    "ok": None,
    "frozen": getattr(sys, 'frozen', False),
    "message": "",
    "versions": {},
    "updated_packages": [],
}


def _get_downloader_tool_versions():
    """Devuelve las versiones actuales de yt-dlp, yt-dlp-ejs, deno y spotdl (si existe)."""
    import importlib.metadata as importlib_md
    import importlib.util as importlib_util

    versions = {}
    loaded_yt_ver = str(getattr(getattr(yt_dlp, 'version', None), '__version__', '') or '').strip()
    if loaded_yt_ver:
        versions['yt_dlp'] = loaded_yt_ver
    else:
        try:
            versions['yt_dlp'] = importlib_md.version('yt-dlp')
        except Exception:
            versions['yt_dlp'] = ''

    ejs_ver = ''
    py_dir = getattr(config, 'ENGINES_PY_DIR', None)
    if py_dir and os.path.isdir(py_dir):
        for dname in os.listdir(py_dir):
            if dname.startswith('yt_dlp_ejs-') and dname.endswith('.dist-info'):
                ejs_ver = dname[len('yt_dlp_ejs-'):-len('.dist-info')]
                break
    if not ejs_ver:
        try:
            import yt_dlp_ejs
            raw_ejs = getattr(yt_dlp_ejs, '__version__', '') or getattr(yt_dlp_ejs, 'version', '') or ''
            if not isinstance(raw_ejs, str):
                raw_ejs = getattr(raw_ejs, '__version__', '') or getattr(raw_ejs, 'version', '') or ''
            if isinstance(raw_ejs, str):
                ejs_ver = raw_ejs
        except Exception:
            ejs_ver = ''
    if not ejs_ver:
        try:
            ejs_ver = importlib_md.version('yt-dlp-ejs')
        except Exception:
            ejs_ver = ''
    versions['yt_dlp_ejs'] = str(ejs_ver).strip()

    deno_path = (utils.detect_js_runtimes().get('deno') or {}).get('path')
    versions['deno'] = ''
    if deno_path:
        try:
            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            d_res = subprocess.run(
                [deno_path, '--version'],
                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=5, **kwargs
            )
            if d_res.returncode == 0 and d_res.stdout:
                versions['deno'] = d_res.stdout.splitlines()[0].strip()
        except Exception:
            versions['deno'] = os.path.basename(deno_path)

    spotdl_installed = bool(importlib_util.find_spec('spotdl') or shutil.which('spotdl'))
    if spotdl_installed:
        try:
            versions['spotdl'] = importlib_md.version('spotdl')
        except Exception:
            versions['spotdl'] = 'instalado'
    else:
        versions['spotdl'] = 'no requerido (nativo)'
    return versions


def _reload_ytdlp_modules():
    """Recarga yt_dlp y yt_dlp_ejs desde sys.meta_path[0] / ENGINES_PY_DIR."""
    import importlib
    for finder in list(sys.meta_path):
        if getattr(type(finder), '__module__', '').startswith(('yt_dlp.', 'yt_dlp_plugins')):
            sys.meta_path.remove(finder)
    if hasattr(config, 'ensure_external_engines_finder'):
        config.ensure_external_engines_finder()
    else:
        py_dir = getattr(config, 'ENGINES_PY_DIR', None)
        if py_dir and os.path.isdir(py_dir):
            if py_dir in sys.path:
                sys.path.remove(py_dir)
            sys.path.insert(0, py_dir)
    for mod_name in list(sys.modules.keys()):
        if (
            mod_name == 'yt_dlp' or mod_name.startswith('yt_dlp.')
            or mod_name == 'yt_dlp_ejs' or mod_name.startswith('yt_dlp_ejs.')
            or mod_name == 'yt_dlp_plugins' or mod_name.startswith('yt_dlp_plugins.')
        ):
            sys.modules.pop(mod_name, None)
    importlib.invalidate_caches()
    import yt_dlp as fresh_yt_dlp
    globals()['yt_dlp'] = fresh_yt_dlp
    if hasattr(config, 'ensure_external_engines_finder'):
        config.ensure_external_engines_finder()
    return fresh_yt_dlp


def _update_wheel_from_pypi(pkg_name, target_py_dir):
    """Descarga e instala un wheel puro Python desde PyPI en target_py_dir (sin requerir pip)."""
    import hashlib
    import zipfile

    r_meta = requests.get(f'https://pypi.org/pypi/{pkg_name}/json', timeout=20)
    r_meta.raise_for_status()
    meta = r_meta.json() or {}
    version = str((meta.get('info') or {}).get('version') or '').strip()
    norm_pkg = pkg_name.replace('-', '_')

    if (
        version
        and os.path.isdir(os.path.join(target_py_dir, norm_pkg))
        and os.path.isdir(os.path.join(target_py_dir, f'{norm_pkg}-{version}.dist-info'))
    ):
        return (True, version)

    urls = meta.get('urls') or []
    wheel_info = next(
        (
            u for u in urls
            if u.get('packagetype') == 'bdist_wheel'
            and str(u.get('filename') or '').endswith('-none-any.whl')
        ),
        None,
    )
    if not wheel_info or not wheel_info.get('url'):
        raise RuntimeError(f'No se encontró wheel compatible para {pkg_name}')

    os.makedirs(target_py_dir, exist_ok=True)
    os.makedirs(config.TEMP_FOLDER, exist_ok=True)
    tmp_whl = os.path.join(config.TEMP_FOLDER, f'{pkg_name}_{os.getpid()}.whl')
    staging_dir = os.path.join(target_py_dir, f'.staging_{pkg_name}_{os.getpid()}')

    try:
        r_dl = requests.get(wheel_info['url'], timeout=90, stream=True)
        r_dl.raise_for_status()
        h_sha = hashlib.sha256()
        with open(tmp_whl, 'wb') as f:
            for chunk in r_dl.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
                    h_sha.update(chunk)

        expected_sha = ((wheel_info.get('digests') or {}).get('sha256') or '').strip().lower()
        if expected_sha and h_sha.hexdigest().lower() != expected_sha:
            raise RuntimeError(f'Checksum SHA-256 inválido al descargar {pkg_name}')

        shutil.rmtree(staging_dir, ignore_errors=True)
        os.makedirs(staging_dir, exist_ok=True)
        staging_abs = os.path.abspath(staging_dir)
        with zipfile.ZipFile(tmp_whl, 'r') as zf:
            for member in zf.namelist():
                if member.startswith(('/', '\\')) or ':' in member.split('/')[0]:
                    raise RuntimeError(f'Ruta insegura en wheel {pkg_name}: {member}')
                dest_member = os.path.abspath(os.path.join(staging_abs, member))
                if os.path.commonpath([staging_abs, dest_member]) != staging_abs:
                    raise RuntimeError(f'Path traversal detectado en wheel {pkg_name}: {member}')
            zf.extractall(staging_dir)

        for existing in os.listdir(target_py_dir):
            if existing == norm_pkg or (existing.startswith(f'{norm_pkg}-') and existing.endswith('.dist-info')):
                shutil.rmtree(os.path.join(target_py_dir, existing), ignore_errors=True)

        for item_name in os.listdir(staging_dir):
            src_p = os.path.join(staging_dir, item_name)
            dst_p = os.path.join(target_py_dir, item_name)
            if os.path.exists(dst_p):
                if os.path.isdir(dst_p):
                    shutil.rmtree(dst_p, ignore_errors=True)
                else:
                    os.remove(dst_p)
            shutil.move(src_p, dst_p)

        return (True, version)
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)
        try:
            if os.path.exists(tmp_whl):
                os.remove(tmp_whl)
        except OSError:
            pass


def _update_engines_safely(pkgs, target_py_dir):
    """Actualiza los motores y vuelve a los anteriores si los nuevos no cargan: Kraken los necesita para abrir."""
    backup = target_py_dir + '.anterior'
    shutil.rmtree(backup, ignore_errors=True)
    if os.path.isdir(target_py_dir):
        shutil.copytree(target_py_dir, backup)
    try:
        for pkg in pkgs:
            _update_wheel_from_pypi(pkg, target_py_dir)
        with _reload_ytdlp_modules().YoutubeDL(_build_ytdlp_base_opts()):
            pass
    except Exception as err:
        shutil.rmtree(target_py_dir, ignore_errors=True)
        if os.path.isdir(backup):
            os.rename(backup, target_py_dir)
        _reload_ytdlp_modules()
        raise RuntimeError(f'No se pudo actualizar y se conservó la versión anterior: {_clean_ytdlp_error(err)}') from err
    finally:
        shutil.rmtree(backup, ignore_errors=True)


def _ensure_portable_deno(force_update=False):
    """Comprueba/actualiza el binario Deno en engines/bin (prioritario en modo instalado y fuente)."""
    import platform
    import zipfile

    def _read_deno_ver(bin_p):
        try:
            kw = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            res = subprocess.run([bin_p, '--version'], capture_output=True, text=True, timeout=5, **kw)
            if res.returncode == 0 and res.stdout:
                m = re.search(r'deno\s+([0-9]+\.[0-9]+\.[0-9]+)', res.stdout)
                if m:
                    return m.group(1)
        except Exception:
            pass
        return ''

    def _get_latest_deno_tag():
        try:
            r_head = requests.head('https://github.com/denoland/deno/releases/latest', allow_redirects=False, timeout=10)
            loc = r_head.headers.get('Location') or ''
            m_tag = re.search(r'/releases/tag/v?([0-9]+\.[0-9]+\.[0-9]+)', loc)
            if m_tag:
                return m_tag.group(1)
        except Exception:
            pass
        try:
            r_rel = requests.get('https://api.github.com/repos/denoland/deno/releases/latest', timeout=10)
            if r_rel.status_code == 200:
                return str((r_rel.json() or {}).get('tag_name') or '').lstrip('v').strip()
        except Exception:
            pass
        return ''

    runtimes = utils.detect_js_runtimes()
    cur_deno = (runtimes.get('deno') or {}).get('path')
    cur_ver = _read_deno_ver(cur_deno) if cur_deno else ''

    if cur_deno and not force_update:
        return (True, cur_deno, 'ya presente')

    if force_update and cur_deno and cur_ver:
        latest_tag = _get_latest_deno_tag()
        if latest_tag and latest_tag == cur_ver:
            return (True, cur_deno, f'ya actualizado ({cur_ver})')

    mach = (platform.machine() or '').lower()
    if sys.platform == 'win32':
        asset = 'deno-x86_64-pc-windows-msvc.zip'
        bin_name = 'deno.exe'
    elif sys.platform == 'darwin':
        arch = 'aarch64-apple-darwin' if mach in ('arm64', 'aarch64') else 'x86_64-apple-darwin'
        asset = f'deno-{arch}.zip'
        bin_name = 'deno'
    else:
        arch = 'aarch64-unknown-linux-gnu' if mach in ('arm64', 'aarch64') else 'x86_64-unknown-linux-gnu'
        asset = f'deno-{arch}.zip'
        bin_name = 'deno'

    engines_bin = getattr(config, 'ENGINES_BIN_DIR', config.app_data_dir)
    if not getattr(sys, 'frozen', False) and config.is_dir_writable(config.BASE_DIR):
        target_dir = config.BASE_DIR
    else:
        target_dir = engines_bin

    os.makedirs(target_dir, exist_ok=True)
    os.makedirs(config.TEMP_FOLDER, exist_ok=True)
    tmp_zip = os.path.join(config.TEMP_FOLDER, f'deno_dl_{os.getpid()}.zip')
    tmp_bin = os.path.join(target_dir, f'.{bin_name}.tmp_{os.getpid()}')
    dest_bin = os.path.join(target_dir, bin_name)

    try:
        url = f'https://github.com/denoland/deno/releases/latest/download/{asset}'
        r = requests.get(url, timeout=90, stream=True)
        r.raise_for_status()
        with open(tmp_zip, 'wb') as f:
            for chunk in r.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
        with zipfile.ZipFile(tmp_zip, 'r') as zf:
            member = next((m for m in zf.namelist() if os.path.basename(m).lower() == bin_name), None)
            if not member:
                return (False, cur_deno, f'{bin_name} no encontrado en {asset}')
            with zf.open(member) as src, open(tmp_bin, 'wb') as dst:
                shutil.copyfileobj(src, dst)
        if sys.platform != 'win32':
            os.chmod(tmp_bin, 0o755)
        if not _read_deno_ver(tmp_bin):
            raise RuntimeError('El binario Deno descargado no respondió --version')
        os.replace(tmp_bin, dest_bin)
        utils._wire_bundled_ffmpeg_to_path()
        return (True, dest_bin, 'actualizado')
    except Exception as e:
        if cur_deno and os.path.isfile(cur_deno):
            return (True, cur_deno, f'conservado ({cur_ver or "local"})')
        return (False, None, str(e))
    finally:
        for p_tmp in (tmp_zip, tmp_bin):
            try:
                if os.path.exists(p_tmp):
                    os.remove(p_tmp)
            except OSError:
                pass


@api_bp.route('/api/updater/status')
def updater_status():
    st = dict(_YTDLP_UPDATE_STATUS)
    if not st.get('versions'):
        st['versions'] = _get_downloader_tool_versions()
    st['frozen'] = getattr(sys, 'frozen', False)
    return jsonify(st)


@api_bp.route('/update_ytdlp', methods=['POST'])
def update_ytdlp():
    req_data = request.get_json(silent=True) or {}
    admin_err = _admin_error(req_data)
    if admin_err:
        return admin_err
    versions = _get_downloader_tool_versions()
    is_frozen = getattr(sys, 'frozen', False)

    if _YTDLP_UPDATE_STATUS.get("running"):
        return jsonify({
            "ok": True,
            "running": True,
            "frozen": is_frozen,
            "versions": versions,
            "message": "Ya hay una actualización de motores en curso..."
        })

    if progress_status.get("active"):
        return jsonify({"ok": False, "error": "Hay una descarga en curso. Actualiza los motores cuando termine."}), 409

    _YTDLP_UPDATE_STATUS.update({
        "running": True,
        "ok": None,
        "frozen": is_frozen,
        "message": "Actualizando yt-dlp, yt-dlp-ejs y Deno...",
        "versions": versions,
        "updated_packages": [],
    })

    def job():
        import importlib.util as importlib_util
        with _YTDLP_UPDATE_LOCK:
            try:
                pkgs = ["yt-dlp", "yt-dlp-ejs"]
                if is_frozen:
                    target_py = getattr(config, 'ENGINES_PY_DIR', os.path.join(config.app_data_dir, 'engines', 'py'))
                    print(f"🔄 Actualizando motores portables en {target_py}...")
                    _update_engines_safely(pkgs, target_py)
                    deno_ok, _, deno_note = _ensure_portable_deno(force_update=True)
                    new_versions = _get_downloader_tool_versions()
                    msg = f"Motores actualizados: yt-dlp {new_versions.get('yt_dlp') or ''}"
                    if new_versions.get('deno'):
                        msg += f" · {new_versions['deno']}"
                    elif not deno_ok:
                        msg += f" (aviso Deno: {deno_note})"
                    _YTDLP_UPDATE_STATUS.update({
                        "running": False,
                        "ok": True,
                        "frozen": True,
                        "message": msg.strip(),
                        "versions": new_versions,
                        "updated_packages": pkgs,
                    })
                    print(f"✅ {msg}")
                    return

                if importlib_util.find_spec("spotdl") is not None:
                    pkgs.append("spotdl")
                print(f"🔄 Actualizando motores de descarga: {', '.join(pkgs)}...")

                kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
                result = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "-U", *pkgs],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    **kwargs
                )

                print(result.stdout)
                if result.stderr:
                    print("⚠️ STDERR:", result.stderr)

                deno_ok, _, deno_note = _ensure_portable_deno(force_update=True)
                try:
                    _reload_ytdlp_modules()
                except Exception:
                    pass

                new_versions = _get_downloader_tool_versions()
                if result.returncode == 0:
                    msg = f"Motores actualizados: yt-dlp {new_versions.get('yt_dlp') or ''}"
                    if new_versions.get('deno'):
                        msg += f" · {new_versions['deno']}"
                    elif not deno_ok:
                        msg += f" (aviso Deno: {deno_note})"
                    if 'spotdl' in pkgs:
                        msg += f" · spotdl {new_versions.get('spotdl') or ''}"
                    _YTDLP_UPDATE_STATUS.update({
                        "running": False,
                        "ok": True,
                        "frozen": False,
                        "message": msg.strip(),
                        "versions": new_versions,
                        "updated_packages": pkgs,
                    })
                    print(f"✅ {msg}")
                else:
                    err_tail = _clean_ytdlp_error(result.stderr or result.stdout or 'pip falló')
                    _YTDLP_UPDATE_STATUS.update({
                        "running": False,
                        "ok": False,
                        "frozen": False,
                        "message": f"Error actualizando motores: {err_tail}",
                        "versions": new_versions,
                        "updated_packages": pkgs,
                    })
            except Exception as e:
                print("❌ Error actualizando motores:", e)
                _YTDLP_UPDATE_STATUS.update({
                    "running": False,
                    "ok": False,
                    "frozen": is_frozen,
                    "message": _clean_ytdlp_error(e),
                    "versions": _get_downloader_tool_versions(),
                    "updated_packages": [],
                })

    threading.Thread(target=job, daemon=True).start()
    return jsonify({
        "ok": True,
        "running": True,
        "frozen": is_frozen,
        "versions": versions,
        "message": "Actualizando motores (yt-dlp, EJS y Deno) en segundo plano..."
    })


@api_bp.route('/api/audio/quality')
def get_audio_quality():
    """Lee y persiste bajo demanda la tasa de bits / formato real de una pista de audio."""
    raw_path = request.args.get('path', '')
    decoded = unquote(raw_path).lstrip('/\\')
    if not decoded:
        return jsonify({'ok': False, 'error': 'Ruta requerida'}), 400
    try:
        base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
        full_path = validar_path(decoded, base=base_dir)
    except ValueError:
        return jsonify({'ok': False, 'error': 'Ruta inválida'}), 400
    if not full_path.is_file():
        return jsonify({'ok': False, 'error': 'Archivo no encontrado'}), 404

    tech = extract_audio_tech_info(str(full_path))
    br = int(tech.get('bit_rate') or 0)
    kbps = int(round(br / 1000)) if br > 0 else 0
    rel_norm = decoded.replace('\\', '/')
    if br > 0:
        conn = None
        try:
            conn = get_db()
            conn.execute(
                "UPDATE media SET bit_rate = ?, audio_codec = ?, audio_channels = ?, file_format = ? WHERE rel_path = ?",
                (br, tech.get('audio_codec'), tech.get('audio_channels', 0), tech.get('file_format'), rel_norm)
            )
            conn.commit()
        except Exception as db_err:
            print(f"⚠️ Warning persistiendo bitrate en /api/audio/quality: {db_err}")
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return jsonify({
        'ok': True,
        'bit_rate': br,
        'bitrate_kbps': kbps,
        'sample_rate': tech.get('sample_rate', 0),
        'audio_channels': tech.get('audio_channels', 0),
        'audio_codec': tech.get('audio_codec') or '',
        'file_format': tech.get('file_format') or '',
    })

def _finish_rescan_status():
    """Marca el escaneo como terminado tras regenerar la biblioteca en memoria."""
    st = state.RESCAN_STATUS
    if st.get("stage") == "error":
        return
    if st.get("active") and st.get("stage") == "cleaning":
        st.update({
            "active": False,
            "stage": "done",
            "percent": 100,
            "current_file": "",
            "message": st.get("last_summary") or "Biblioteca sincronizada",
        })


def _library_task_running():
    """Proceso de biblioteca en marcha, o ''. Dos a la vez se pisarían al escribir en la misma base."""
    if state.MAINTENANCE.get('active'):
        return 'mantenimiento'
    if state.RESCAN_STATUS.get('active'):
        return state.RESCAN_STATUS.get('stage') or 'scanning'
    if state.COVER_JOB.get('active'):
        return 'covers'
    return 'genres' if state.GENRE_TAG_STATUS.get('active') else ''


def _maintenance_cancelled():
    return bool(state.MAINTENANCE.get('active') and state.MAINTENANCE.get('cancel_requested'))


def _rescan_job(finished_evt=None, enrich=True):
    """Busca archivos nuevos, movidos o borrados y regenera la biblioteca en memoria."""
    try:
        escanear_archivos_fisicos(finalize_status=False)
    except Exception as e:
        print(f"⚠️ Error en /actualizar_cache: {e}")
    finally:
        if finished_evt:
            finished_evt.set()
    try:
        _clear_library_caches()
        try:
            generar_biblioteca_viva()
        except Exception as e:
            print(f"⚠️ Error regenerando biblioteca viva: {e}")
        if enrich and state.RESCAN_STATUS.get("stage") != "error":
            try:
                from services.video_tagger import enrich_extended_tmdb_metadata_async
                threading.Thread(target=enrich_extended_tmdb_metadata_async, daemon=True).start()
            except Exception as e:
                print(f"Warning lanzando enrich_extended_tmdb_metadata_async: {e}")
    finally:
        _finish_rescan_status()


@api_bp.route('/actualizar_cache')
def actualizar_cache():
    admin_err = _admin_error()
    if admin_err:
        return admin_err
    if _library_task_running():
        return jsonify({
            "ok": True,
            "already_running": True,
            "rescan_status": dict(state.RESCAN_STATUS)
        })

    finished_evt = threading.Event()

    threading.Thread(target=_rescan_job, args=(finished_evt,), daemon=True).start()
    deadline = time.time() + 0.15
    while not state.RESCAN_STATUS.get("active") and not finished_evt.is_set() and time.time() < deadline:
        time.sleep(0.015)

    return jsonify({"ok": True, "async": True, "rescan_status": dict(state.RESCAN_STATUS)})

@api_bp.route('/crear_carpeta', methods=['POST'])
def crear_carpeta():
    try:
        data = request.get_json(silent=True) or {}
        admin_err = _admin_error(data)
        if admin_err:
            return admin_err
        name = (data.get('name') or '').strip()
        target_abs, norm_rel = _resolve_download_target_dir(name)
        if not norm_rel:
            return jsonify({"error": "Nombre de carpeta inválido"}), 400
        Path(target_abs).mkdir(parents=True, exist_ok=True)
        return jsonify({"ok": True, "folder": norm_rel})
    except Exception as e:
        print("Error en /crear_carpeta:", e)
        return jsonify({"error": "Nombre de carpeta inválido"}), 400

@api_bp.route('/borrar', methods=['POST'])
def borrar():
    try:
        data = request.get_json(silent=True) or {}
        admin_err = _admin_error(data)
        if admin_err:
            return admin_err
        rel_path = data.get('file')
        
        norm_rel = str(rel_path or '').replace('\\', '/').strip()
        if not norm_rel:
            return jsonify({'error': 'Archivo no especificado.'}), 400
        rel_path = norm_rel

        # ðŸ” Ruta segura del archivo principal
        path = validar_path(rel_path)

        # 1. Enviar a la Papelera (MP3/Video). Si falla no se toca nada más: ni la biblioteca ni las playlists
        with duplicates_mod.DELETE_LOCK:
            if path.exists():
                try:
                    move_to_trash(path)
                except TrashError as exc:
                    return jsonify({'ok': False, 'error': str(exc)}), 500

        # 2. Borrar la miniatura, si no la usa otro archivo con el mismo nombre
        _remove_flat_thumbs(rel_path)

        # 3. Borrar de Ratings y Historial
        r = load_json(RATINGS_FILE)
        if rel_path in r:
            del r[rel_path]
            save_json(RATINGS_FILE, r)
        
        _forget_download_history(rel_paths=[rel_path])

        # 4. Limpiar de la base de datos (SQLite)
        from services.database import get_db
        alt_rel = rel_path.replace('/', '\\')
        conn = None
        try:
            conn = get_db()
            c = conn.cursor()
            media_row = c.execute("SELECT id FROM media WHERE rel_path IN (?, ?)", (rel_path, alt_rel)).fetchone()
            # Older installs used media_path in playlist tables; clean both shapes.
            for query, params in [
                ("DELETE FROM playlist_items WHERE rel_path IN (?, ?)", (rel_path, alt_rel)),
                ("DELETE FROM playlist_items WHERE media_path IN (?, ?)", (rel_path, alt_rel)),
                ("DELETE FROM play_history WHERE media_path IN (?, ?)", (rel_path, alt_rel)),
                ("DELETE FROM user_favorites WHERE media_path IN (?, ?)", (rel_path, alt_rel)),
            ]:
                try:
                    c.execute(query, params)
                except Exception:
                    pass
            if media_row:
                try:
                    c.execute("DELETE FROM user_progress WHERE media_id = ?", (media_row['id'],))
                except Exception:
                    pass
                try:
                    c.execute("DELETE FROM duplicate_candidates WHERE media_id = ?", (media_row['id'],))
                except Exception:
                    pass
            c.execute("DELETE FROM media WHERE rel_path IN (?, ?)", (rel_path, alt_rel))
            conn.commit()
        finally:
            if conn:
                conn.close()

        # Limpiar variable en memoria RAM si existe para forzar recarga
        try:
            import services.library
            services.library.BIB_CACHE = None
            _clear_library_caches()
        except:
            pass

        return jsonify({"ok": True}) 

    except Exception as e: 
        print(f"Error borrando: {e}")
        return jsonify({"ok": False, "error": str(e)}), 400

_DEVICE_ONLY_FIELDS = ('email', 'device_name', 'device_type', 'volume', 'queue_length', 'current_index', 'library_mode',
                       'shuffle', 'loop', 'muted', 'queue_rev')


def _mirror_state(data):
    """Lo que necesita la barra de quien controla este aparato: modos, versión de la cola y antigüedad del dato."""
    return {
        'shuffle': data.get('shuffle', ''), 'loop': data.get('loop', ''), 'muted': data.get('muted', ''),
        'queue_rev': (data.get('queue') or {}).get('rev', ''),
        'age': round(max(0.0, time.time() - data.get('last_ping', 0)), 1),
    }


def _hide_other_peoples_devices(online):
    """
    Para quien no administra: de los demás solo se ve quién está y qué reproduce (Jam, mensajes y salas lo usan),
    no con qué aparatos. Las pantallas sin cuenta no son de nadie conocido y no se listan.
    """
    visible = [u for u in online if u['is_own']]
    people = {}
    for u in online:
        if not u['is_own'] and u['email']:
            people.setdefault(u['email'].strip().lower(), []).append(u)
    for sessions in people.values():
        for u in [u for u in sessions if u['song']] or sessions[-1:]:
            hidden = dict(u)
            hidden.update({k: '' for k in _DEVICE_ONLY_FIELDS})
            hidden['is_speaker'] = False
            visible.append(hidden)
    return visible


@api_bp.route('/status')
def status():
    try:
        global LAST_ALEXA_COMMAND, ACTIVE_USERS

        session_id = request.args.get('sid')
        is_expired, exp_msg = _get_token_expiry_status(request)
        if is_expired:
            if session_id:
                with USERS_LOCK:
                    _purge_user_sessions_unlocked(session_id=session_id)
            return jsonify({'auth_expired': True, 'expired': True, 'error': exp_msg}), 403

        # 1. RECIBIR DATOS (Ahora con Tiempo y Duración)
        user_name_fallback = request.args.get('user', 'Invitado')
        is_speaker_param = request.args.get('is_speaker')
        current_song = request.args.get('song', '')
        current_artist = request.args.get('artist', '')
        current_path = request.args.get('path', '')
        current_time = request.args.get('time', '0')
        total_duration = request.args.get('duration', '0')
        is_speaker = (is_speaker_param == 'true')
        is_playing_param = request.args.get('is_playing', '')
        current_volume = request.args.get('volume', '1')
        queue_length = request.args.get('queue_length', '0')
        current_index = request.args.get('current_index', '0')
        library_mode = request.args.get('library_mode', '')
        device_name = request.args.get('device_name', '')
        device_type = request.args.get('device_type', '')
        current_media_type = request.args.get('media_type', '')
        play_modes = {k: request.args.get(k, '')[:8] for k in ('shuffle', 'loop', 'muted')}

        if is_playing_param == '':
            is_playing = bool(current_song)
        else:
            is_playing = (is_playing_param == 'true')
    
        # --- INTERCEPCIÃ“N CLOUDFLARE ---
        # --- AUTENTICACIÓN: JWT local → Cloudflare fallback ---
        auth_email = get_user_from_request(request)
    
        # Valores por defecto para el Radar
        final_username = user_name_fallback
        avatar_url = None
        is_superadmin = False
        needs_registration = False
        user_role = 'user'
        trial_expires_at = None

        import config
        # Solo asociar a cuenta en DB si hay email autenticado (JWT o Cloudflare)
        db_email = auth_email if auth_email else ''

        # 2. CONSULTAR/CREAR USUARIO EN BD (Resuelve por email autenticado o sesión local válida)
        if session_id:
            # Fast-path en memoria: solo reutilizar identidad cacheada si el JWT autenticado coincide
            cached_user = None
            with USERS_LOCK:
                cached_user = ACTIVE_USERS.get(session_id)
            if cached_user and cached_user.get('email') and db_email and cached_user.get('email', '').lower() == db_email.lower():
                db_email = cached_user.get('email') or db_email
                final_username = cached_user.get('name') or final_username
                avatar_url = cached_user.get('avatar')
                is_superadmin = bool(cached_user.get('is_superadmin'))
                needs_registration = bool(cached_user.get('needs_registration'))
                user_role = cached_user.get('role', 'user')
                trial_expires_at = cached_user.get('trial_expires_at')
                if trial_expires_at and time.time() > trial_expires_at:
                    with USERS_LOCK:
                        _purge_user_sessions_unlocked(email=db_email, session_id=session_id)
                    return jsonify({'auth_expired': True, 'expired': True, 'error': _BETA_EXPIRED_MSG}), 403
            else:
                conn = None
                try:
                    conn = get_db()
                    c = conn.cursor()
                    u_cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
                    sel_cols = ['email', 'username', 'avatar_url', 'is_superadmin', 'sid']
                    if 'role' in u_cols:
                        sel_cols.append('role')
                    if 'trial_expires_at' in u_cols:
                        sel_cols.append('trial_expires_at')
                    sel_sql = ', '.join(sel_cols)

                    user_row = None
                    if db_email:
                        c.execute(f"SELECT {sel_sql} FROM users WHERE email = ? COLLATE NOCASE", (db_email,))
                        user_row = c.fetchone()
                        if not user_row and user_name_fallback and user_name_fallback not in ('Invitado', '', 'Anónimo'):
                            c.execute(f"SELECT {sel_sql} FROM users WHERE username = ? COLLATE NOCASE", (user_name_fallback,))
                            user_row = c.fetchone()
                    elif _is_direct_local_request() and not request.headers.get('Authorization') and user_name_fallback and user_name_fallback not in ('Invitado', '', 'Anónimo'):
                        c.execute(f"SELECT {sel_sql} FROM users WHERE username = ? COLLATE NOCASE", (user_name_fallback,))
                        user_row = c.fetchone()

                    if not user_row and db_email:
                        conn.close()
                        conn = None
                        try:
                            sync_users_vault()
                        except Exception as sync_err:
                            print(f"⚠️ Warning sincronizando users_vault en /status: {sync_err}")
                        conn = get_db()
                        c = conn.cursor()
                        c.execute(f"SELECT {sel_sql} FROM users WHERE email = ? COLLATE NOCASE", (db_email,))
                        user_row = c.fetchone()

                    if user_row:
                        db_email = user_row['email'] or db_email
                        final_username = user_row['username'] or final_username
                        avatar_url = user_row['avatar_url']
                        is_superadmin = bool(user_row['is_superadmin'])
                        user_role = (user_row['role'] if 'role' in user_row.keys() and user_row['role'] else ('admin' if is_superadmin else 'user'))
                        trial_expires_at = user_row['trial_expires_at'] if 'trial_expires_at' in user_row.keys() else None

                        if trial_expires_at and time.time() > trial_expires_at:
                            with USERS_LOCK:
                                _purge_user_sessions_unlocked(email=db_email, session_id=session_id)
                            return jsonify({'auth_expired': True, 'expired': True, 'error': _BETA_EXPIRED_MSG}), 403

                        db_dirty = False
                        # Auto-Promoción a Super Admin via Config
                        if config.SUPERADMIN_EMAIL and db_email.lower() == config.SUPERADMIN_EMAIL.lower() and not is_superadmin:
                            is_superadmin = True
                            c.execute("UPDATE users SET is_superadmin = 1 WHERE email = ?", (db_email,))
                            db_dirty = True

                        if user_row['sid'] != session_id:
                            c.execute("UPDATE users SET sid = ? WHERE email = ?", (session_id, db_email))
                            db_dirty = True
                        if db_dirty:
                            conn.commit()

                        # Exigir registro si no tienen avatar (perfil incompleto)
                        if not avatar_url:
                            needs_registration = True
                    elif db_email:
                        if _is_email_deleted_or_revoked(db_email):
                            with USERS_LOCK:
                                _purge_user_sessions_unlocked(email=db_email, session_id=session_id)
                            return jsonify({'auth_expired': True, 'expired': True, 'error': _ACCOUNT_DELETED_MSG}), 403
                        if db_email.lower().endswith('@kraken.local'):
                            # Nunca degradar o insertar cuentas locales (@kraken.local) sin pin_hash;
                            # si trae token JWT válido, mantener identidad solo en memoria (ACTIVE_USERS).
                            auth_hdr = request.headers.get('Authorization', '')
                            jwt_payload = verify_token(auth_hdr[7:]) if auth_hdr.startswith('Bearer ') else None
                            if jwt_payload and (jwt_payload.get('email') or '').lower() == db_email.lower():
                                jwt_username = (jwt_payload.get('username') or '').strip() or final_username
                                is_admin = bool(jwt_payload.get('is_superadmin'))
                                final_username = jwt_username
                                is_superadmin = is_admin
                                user_role = jwt_payload.get('role') or ('admin' if is_admin else 'user')
                                if user_role == 'beta' and jwt_payload.get('exp'):
                                    trial_expires_at = jwt_payload.get('exp')
                                needs_registration = False
                        else:
                            needs_registration = True

                            is_admin = 1 if (config.SUPERADMIN_EMAIL and db_email.lower() == config.SUPERADMIN_EMAIL.lower()) else 0
                            is_superadmin = bool(is_admin)
                            user_role = 'admin' if is_superadmin else 'user'

                            c.execute("INSERT INTO users (email, sid, username, is_superadmin, created_at) VALUES (?, ?, ?, ?, ?)", 
                                      (db_email, session_id, final_username, is_admin, time.time()))
                            conn.commit()
                    else:
                        if not final_username or final_username == 'Invitado':
                            final_username = device_name or 'Invitado'
                except Exception as e:
                    print(f"Error en Radar DB: {e}")
                finally:
                    if conn:
                        conn.close()

        # Una pantalla activa no cambia de dueño: con su identificador, otra cuenta podría apropiársela y manejarla.
        if session_id:
            with USERS_LOCK:
                owner = ACTIVE_USERS.get(session_id) or {}
                owner_email = (owner.get('email') or '').strip().lower()
                if (owner_email and owner_email != (db_email or '').strip().lower()
                        and time.time() - owner.get('last_ping', 0) <= 25):
                    session_id = None

        # 3. ACTUALIZAR ESTADO EN MEMORIA (Para velocidad)
        client_ip_now = _get_client_ip()
        should_log_tv_audio = False
        if session_id:
            with USERS_LOCK:
                prev_state = ACTIVE_USERS.get(session_id) or {}
                prev_path = str(prev_state.get('path') or '').strip()
                norm_cur_path = str(current_path or '').strip()
                if (
                    is_playing
                    and current_media_type == 'audio'
                    and norm_cur_path
                    and norm_cur_path != prev_path
                    and (device_type in ('tv', 'roku') or is_speaker)
                ):
                    should_log_tv_audio = True

                ACTIVE_USERS[session_id] = {
                    'email': db_email,
                    'name': final_username,
                    'avatar': avatar_url,
                    'is_superadmin': is_superadmin,
                    'role': user_role,
                    'trial_expires_at': trial_expires_at,
                    'last_ping': time.time(),
                    'is_speaker': is_speaker,
                    'initial': final_username[0].upper() if final_username else '?',
                    'song': current_song,
                    'artist': current_artist,
                    'path': current_path,
                    'time': current_time,
                    'duration': total_duration,
                    'needs_registration': needs_registration,
                    'is_playing': is_playing,
                    'volume': current_volume,
                    'queue_length': queue_length,
                    'current_index': current_index,
                    'library_mode': library_mode,
                    'device_name': device_name,
                    'device_type': device_type,
                    'media_type': current_media_type,
                    'ip': client_ip_now,
                    'queue': prev_state.get('queue'),
                    **play_modes,
                }
            if auth_email:
                try:
                    devices.touch(auth_email, session_id, device_name, device_type)
                except Exception as dev_err:
                    print(f"⚠️ No se pudo anotar el dispositivo: {dev_err}")
        if should_log_tv_audio:
            dev_n, dev_t = _infer_device_from_ua(request.headers.get('User-Agent', ''), device_name, device_type)
            record_user_activity(
                event_type='play_audio',
                user_email=db_email,
                username=final_username,
                title=current_song or os.path.basename(current_path),
                subtitle=current_artist or '',
                media_path=current_path,
                media_type='audio',
                device_name=dev_n,
                device_type=dev_t,
                playback_mode='Direct Play',
                ip_address=client_ip_now,
                dedup_seconds=60,
            )

        # 4. PREPARAR LISTA
        online_list = []
        linked_target = None
        sees_all_devices = _is_request_superadmin()
        own_email = (auth_email or db_email or '').strip().lower()
        with USERS_LOCK:
            for sid, data in ACTIVE_USERS.items():
                online_list.append({
                    'session_id': sid,
                    'email': data.get('email', ''),
                    'name': data['name'],
                    'avatar': data.get('avatar'),
                    'is_superadmin': data.get('is_superadmin', False),
                    'initial': data['initial'],
                    'is_speaker': data['is_speaker'],
                    'is_me': (sid == session_id),
                    'is_own': sid == session_id or bool(own_email and (data.get('email') or '').strip().lower() == own_email),
                    'song': data.get('song', ''),
                    'artist': data.get('artist', ''),
                    'path': data.get('path', ''),
                    'time': data.get('time', '0'),
                    'duration': data.get('duration', '0'),
                    'is_playing': data.get('is_playing', False),
                    'volume': data.get('volume', '1'),
                    'queue_length': data.get('queue_length', '0'),
                    'current_index': data.get('current_index', '0'),
                    'library_mode': data.get('library_mode', ''),
                    'device_name': devices.custom_name(data.get('email'), sid) or data.get('device_name', ''),
                    'device_type': data.get('device_type', ''),
                    'media_type': data.get('media_type', ''),
                    **_mirror_state(data)
                })

            if session_id and session_id in REMOTE_CONTROL_LINKS:
                target_sid = REMOTE_CONTROL_LINKS.get(session_id)
                target_data = ACTIVE_USERS.get(target_sid)
                if target_data and (sees_all_devices or (
                        own_email and (target_data.get('email') or '').strip().lower() == own_email)):
                    linked_target = {
                        'session_id': target_sid,
                        'name': target_data.get('name', ''),
                        'device_name': devices.custom_name(target_data.get('email'), target_sid) or target_data.get('device_name', ''),
                        'device_type': target_data.get('device_type', ''),
                        'song': target_data.get('song', ''),
                        'artist': target_data.get('artist', ''),
                        'path': target_data.get('path', ''),
                        'time': target_data.get('time', '0'),
                        'duration': target_data.get('duration', '0'),
                        'is_playing': target_data.get('is_playing', False),
                        'volume': target_data.get('volume', '1'),
                        'queue_length': target_data.get('queue_length', '0'),
                        'current_index': target_data.get('current_index', '0'),
                        'library_mode': target_data.get('library_mode', ''),
                        'media_type': target_data.get('media_type', ''),
                        **_mirror_state(target_data)
                    }
                else:
                    REMOTE_CONTROL_LINKS.pop(session_id, None)

        if not sees_all_devices:
            online_list = _hide_other_peoples_devices(online_list)

        response = progress_status.copy()
        response['last_command'] = LAST_ALEXA_COMMAND
        response['online_users'] = online_list
        response['controlled_target'] = linked_target
        response['is_controlled'] = bool(session_id) and session_id in list(REMOTE_CONTROL_LINKS.values())
        response['rescan_status'] = dict(state.RESCAN_STATUS)

        # Sincronizar progreso de salas activas del anfitrión y exponer Salas Públicas en el Radar
        public_wp_rooms = []
        can_see_adult_rooms = _has_valid_master_pin()
        with state.WATCH_PARTY_LOCK:
            for r_id, room in list(state.WATCH_PARTY_ROOMS.items()):
                if session_id and room.get('host_sid') == session_id and current_media_type == 'video':
                    try:
                        room['current_time'] = max(0.0, float(current_time or 0))
                    except (TypeError, ValueError):
                        pass
                    room['is_playing'] = bool(is_playing)
                    room['updated_at'] = time.time()
                if session_id and room.get('host_sid') in (session_id, REMOTE_CONTROL_LINKS.get(session_id)):
                    response['hosted_room'] = _serialize_watch_party_room(room)
                if room.get('mode') == 'room':
                    if room.get('is_adult') and not can_see_adult_rooms:
                        continue
                    is_member_or_invited = (
                        session_id and (
                            session_id == room.get('host_sid')
                            or session_id in (room.get('members') or {})
                            or session_id in (room.get('invited_sids') or set())
                        )
                    ) or (db_email and db_email.lower() in (room.get('invited_emails') or set()))
                    if room.get('is_private', False) and not is_member_or_invited:
                        continue
                    public_wp_rooms.append(_serialize_watch_party_room(room))
        response['watch_party_rooms'] = public_wp_rooms
    
        # Retornamos flag global para forzar al frontend de ESTE cliente a registrarse
        if session_id and session_id in ACTIVE_USERS and db_email:
            response['my_email'] = db_email
    
        # CHEQUEO DE BUZÓN (CONTROL REMOTO)
        if session_id:
            with USERS_LOCK:
                commands = PENDING_COMMANDS.pop(session_id, [])
            if commands:
                fresh_commands = [
                    cmd for cmd in commands
                    if time.time() - cmd.get('time', 0) < 30
                ]
                if fresh_commands:
                    state.mark_commands_received(fresh_commands)
                    response['remote_commands'] = fresh_commands
                    first_command = fresh_commands[0]
                    response['remote_command'] = first_command.get('action')
                    response['from_name'] = first_command.get('from_name', 'Alguien')
                    response['from_sid'] = first_command.get('from_sid', '')
    
        return jsonify(response)

    except Exception as e:
        print(f"Error en /status: {e}")
        fallback_resp = progress_status.copy()
        fallback_resp.update({
            "ok": True,
            "error": str(e),
            "online_users": [],
            "last_command": LAST_ALEXA_COMMAND,
            "controlled_target": None,
            "rescan_status": dict(state.RESCAN_STATUS)
        })
        return jsonify(fallback_resp), 200

@api_bp.route('/api/user/profile', methods=['POST'])
def update_profile():
    try:
        is_exp, exp_msg = _get_token_expiry_status(request)
        if is_exp:
            return jsonify({"ok": False, "auth_expired": True, "expired": True, "error": exp_msg}), 403

        data = request.get_json(silent=True) or {}
        auth_email = get_user_from_request(request)
        is_admin = _is_request_superadmin(data)
        has_auth_hdr = bool(request.headers.get('Authorization', '').strip())
        if not auth_email and not is_admin and not (_is_direct_local_request() and not has_auth_hdr):
            return jsonify({"ok": False, "error": "No autorizado"}), 401

        email = (data.get('email') or '').strip()
        username = (data.get('username') or '').strip()
        avatar_url = (data.get('avatar_url') or '').strip()

        if auth_email and not is_admin:
            if email and email.lower() != auth_email.strip().lower():
                return jsonify({"ok": False, "error": "No puedes modificar el perfil de otro usuario"}), 403
            email = auth_email

        if not email:
            return jsonify({"ok": False, "error": "Email is required"}), 400
        if avatar_url and not _is_valid_avatar_url(avatar_url):
            return jsonify({"ok": False, "error": "Avatar inválido"}), 400
        
        conn = get_db()
        c = conn.cursor()
        
        # ActualizaciÃ³n parcial: solo actualizar los campos que se envÃ­an
        if username and avatar_url:
            c.execute("UPDATE users SET username = ?, avatar_url = ? WHERE email = ?", (username, avatar_url, email))
        elif username:
            c.execute("UPDATE users SET username = ? WHERE email = ?", (username, email))
        elif avatar_url:
            c.execute("UPDATE users SET avatar_url = ? WHERE email = ?", (avatar_url, email))
        else:
            return jsonify({"ok": False, "error": "Nothing to update"}), 400
            
        conn.commit()
        conn.close()
        _safe_persist_users_vault()

        with USERS_LOCK:
            for sid, u_data in ACTIVE_USERS.items():
                if (u_data.get('email') or '').lower() == email.lower():
                    if username:
                        u_data['name'] = username
                        u_data['initial'] = username[0].upper()
                    if avatar_url:
                        u_data['avatar'] = avatar_url

        return jsonify({"ok": True, "message": "Profile updated", "username": username, "avatar_url": avatar_url})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


# --- CUSTOM AVATARS ---
@api_bp.route('/api/avatars')
def list_avatars():
    import config
    avatars_dir = os.path.join(config.BASE_DIR, 'assets', 'avatars')
    if not os.path.isdir(avatars_dir):
        return jsonify({"avatars": []})
    
    valid_ext = {'.png', '.jpg', '.jpeg', '.webp', '.svg', '.gif'}
    files = []
    for f in sorted(os.listdir(avatars_dir)):
        if utils.is_ignored_os_entry(f):
            continue
        if os.path.splitext(f)[1].lower() in valid_ext:
            files.append(f'/avatars/{f}')
    return jsonify({"avatars": files})

# --- PLAYLIST SHARING ---
@api_bp.route('/playlist/share', methods=['POST'])
def share_playlist():
    import secrets
    try:
        data = request.get_json(silent=True) or {}
        owner, err = _resolve_playlist_owner(data)
        if err:
            return err
        name = data.get('name')
        if not name or not owner:
            return jsonify({"ok": False, "error": "name and owner required"}), 400
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT id, share_token FROM playlists WHERE name = ? AND owner_email = ?", (name, owner))
        row = c.fetchone()
        if not row:
            conn.close()
            return jsonify({"ok": False, "error": "Playlist not found"}), 404
        
        # Reusar token existente o generar uno nuevo
        token = row['share_token']
        if not token:
            token = secrets.token_urlsafe(4)[:6].upper()  # 6 chars
            c.execute("UPDATE playlists SET share_token = ? WHERE id = ?", (token, row['id']))
            conn.commit()
        
        conn.close()
        return jsonify({"ok": True, "code": token})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@api_bp.route('/playlist/import', methods=['POST'])
def import_playlist():
    import uuid
    try:
        data = request.get_json(silent=True) or {}
        owner, err = _resolve_playlist_owner(data)
        if err:
            return err
        code = (data.get('code') or '').strip().upper()
        if not code or not owner:
            return jsonify({"ok": False, "error": "code and owner required"}), 400
        
        conn = get_db()
        c = conn.cursor()
        
        # Buscar playlist por share_token
        c.execute("SELECT id, name, owner_email FROM playlists WHERE share_token = ?", (code,))
        source = c.fetchone()
        if not source:
            conn.close()
            return jsonify({"ok": False, "error": "Codigo no encontrado"}), 404
        
        # No importar la propia
        if source['owner_email'] == owner:
            conn.close()
            return jsonify({"ok": False, "error": "Esta playlist ya es tuya"}), 400
        
        # Buscar nombre disponible (manejar UNIQUE constraints por propietario)
        base_name = source['name']
        new_name = base_name
        suffix = 0
        while True:
            c.execute("SELECT id FROM playlists WHERE name = ? AND owner_email = ?", (new_name, owner))
            if not c.fetchone():
                break
            suffix += 1
            new_name = f"{base_name} (importada{'' if suffix == 1 else ' ' + str(suffix)})"
        
        # Crear copia de la playlist
        new_id = str(uuid.uuid4())
        import time as _time
        c.execute("INSERT INTO playlists (id, name, owner_email, created_at) VALUES (?, ?, ?, ?)",
                  (new_id, new_name, owner, _time.time()))
        
        # Copiar items
        path_col = _playlist_items_path_col(c)
        c.execute(f"SELECT {path_col} AS item_path, position FROM playlist_items WHERE playlist_id = ? ORDER BY position", (source['id'],))
        items = c.fetchall()
        for item in items:
            c.execute(f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)",
                      (new_id, item['item_path'], item['position']))
        
        conn.commit()
        conn.close()
        _clear_library_caches()
        return jsonify({"ok": True, "name": new_name, "count": len(items)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@api_bp.route('/stop', methods=['POST'])
def stop():
    global stop_download
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    stop_download = True
    state.stop_download = True
    return jsonify({"ok": True})

def _find_external_subtitles(full_video_path):
    from routes.hls import _find_external_subtitles as _hls_find_ext
    raw_subs = _hls_find_ext(full_video_path)
    found = []
    for i, s in enumerate(raw_subs):
        ext = os.path.splitext(s.get('url', ''))[1].lstrip('.').lower() or 'srt'
        found.append({
            'index': -(i + 1),
            'stream_index': s.get('stream_index'),
            'language': s.get('language', 'und'),
            'title': s.get('title', f'Subtítulo {i + 1}'),
            'codec': ext,
            'url': s.get('url'),
            'external': True
        })
    return found

@api_bp.route('/api/video/streams', methods=['POST'])
def get_video_metadata():
    try:
        data = request.get_json(silent=True) or {}
        ok, err = _require_authenticated_or_local(data)
        if not ok:
            return err
        rel_path = (data.get('path') or '').strip().replace('\\', '/').lstrip('/')
        if not rel_path:
            return jsonify({'error': 'No path provided'}), 400
        try:
            full_path = str(validar_path(rel_path))
        except ValueError:
            return jsonify({'error': 'Ruta inválida'}), 403
        if not os.path.exists(full_path):
            return jsonify({'error': 'File not found'}), 404
        
        streams = get_video_streams(full_path)
        streams['subtitles'] = streams.get('subtitles', []) + _find_external_subtitles(full_path)
        # El control remoto elige por posición: esta es la misma lista, y en el mismo orden, que reciben los reproductores.
        from routes.hls import _build_combined_subtitles
        streams['player_subtitles'] = [
            {'index': i, 'title': s.get('title'), 'language': s.get('language'), 'external': bool(s.get('external'))}
            for i, s in enumerate(_build_combined_subtitles(full_path, video_rel_path=rel_path))
        ]
        
        return jsonify({
            'ok': True,
            'streams': streams
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _keep_file_date(file_path, before):
    """Devuelve al archivo su fecha: es la que ordena 'Recién agregadas'."""
    try:
        os.utime(file_path, ns=(before.st_atime_ns, before.st_mtime_ns))
    except OSError:
        pass
    return os.stat(file_path)


def _genre_sources_reachable():
    try:
        requests.head('https://itunes.apple.com/', timeout=6)
        return True
    except requests.RequestException:
        return False


def _prune_genre_backups(db_path, keep=5):
    backups = sorted(glob.glob(glob.escape(db_path) + '.bak_genres_*'), key=os.path.getmtime, reverse=True)
    for old in backups[keep:]:
        try:
            os.remove(old)
        except OSError:
            pass


# Resumable background genre tagging
def _run_genre_tag_worker(mode, write_files, dry_run):
    import sqlite3
    import services.database as db_mod
    from services.genre_engine import (
        canonical_key,
        infer_folder_genre,
        is_junk_genre,
        lookup_cached_artist_genre,
        normalize_genre,
        resolve_remote_genre,
        save_cached_artist_genre,
    )
    from services.metadata import extract_artist_candidates, write_genre_to_file

    status = state.GENRE_TAG_STATUS
    db_path = db_mod.DB_PATH
    if dry_run:
        conn = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True)
        conn.row_factory = sqlite3.Row
    else:
        conn = db_mod.get_db()
    cur = conn.cursor()

    try:
        cur.execute("SELECT id, rel_path, title, artist, genre, COALESCE(metadata_locked, 0) AS locked FROM media WHERE media_type = 'audio' ORDER BY artist, id")
        rows = cur.fetchall()

        if mode == 'repair_covers':
            status.update(
                total_artists=len(rows),
                total_files=len(rows),
                message='Analizando carátulas faltantes...' if dry_run else 'Buscando carátulas oficiales (iTunes + Deezer)...',
            )
            for idx, r in enumerate(rows, 1):
                if status.get('cancel_requested'):
                    status['message'] = 'Detenido por solicitud'
                    break
                rel_p = str(r['rel_path'] or '').replace('\\', '/').lstrip('/')
                file_path = os.path.join(config.DOWNLOAD_FOLDER, rel_p)
                artist_name = str(r['artist'] or '').strip()
                title_name = str(r['title'] or '').strip() or os.path.splitext(os.path.basename(rel_p))[0]
                status['current_artist'] = f"{artist_name} - {title_name}".strip(' -')

                if not os.path.isfile(file_path) or os.path.splitext(file_path)[1].lower() not in {'.mp3', '.m4a', '.mp4', '.flac'}:
                    status['files_skipped'] += 1
                    status['processed_artists'] = idx
                    status['percent'] = int(idx * 100 / max(1, len(rows)))
                    continue

                # Lo editado a mano solo se completa si no tiene ninguna portada
                if _audio_has_square_cover(file_path) or (r['locked'] and _get_audio_embedded_cover_bytes(file_path)):
                    status['files_skipped'] += 1
                    status['processed_artists'] = idx
                    status['percent'] = int(idx * 100 / max(1, len(rows)))
                    continue

                if dry_run:
                    status['files_updated'] += 1
                    status['by_source']['Pendiente'] = status['by_source'].get('Pendiente', 0) + 1
                    status['sample_changes'] = (status['sample_changes'] + [{
                        'artist': artist_name or 'Desconocido',
                        'title': title_name,
                        'from': 'Sin carátula / 16:9 YT',
                        'to': 'iTunes / Deezer',
                        'source': 'Pendiente',
                    }])[-50:]
                else:
                    cover_bytes, cover_src = _fetch_official_square_cover_jpeg(artist_name, title_name)
                    if cover_bytes:
                        ok_emb = True
                        if write_files:
                            before = os.stat(file_path)
                            ok_emb = _embed_cover_jpeg_into_audio(file_path, cover_bytes)
                            if ok_emb:
                                new_stat = _keep_file_date(file_path, before)
                                cur.execute('UPDATE media SET size_bytes = ?, date_added = ? WHERE id = ?', (new_stat.st_size, new_stat.st_mtime, r['id']))
                                conn.commit()
                        _write_cached_audio_cover(rel_p, cover_bytes)
                        if ok_emb:
                            status['files_updated'] += 1
                            status['by_source'][cover_src] = status['by_source'].get(cover_src, 0) + 1
                            status['sample_changes'] = (status['sample_changes'] + [{
                                'artist': artist_name or 'Desconocido',
                                'title': title_name,
                                'from': 'Sin carátula / 16:9 YT',
                                'to': f'Portada {cover_src}',
                                'source': cover_src,
                            }])[-50:]
                        else:
                            status['files_failed'] += 1
                    else:
                        status['files_skipped'] += 1
                    time.sleep(0.12)

                status['processed_artists'] = idx
                status['percent'] = int(idx * 100 / max(1, len(rows)))

            if not status.get('cancel_requested'):
                status['message'] = 'Vista previa lista (sin cambios)' if dry_run else 'Carátulas reparadas'
            if not dry_run:
                _clear_library_caches()
            return

        by_artist = {}
        consensus = {}
        for row in rows:
            name = (row['artist'] or '').strip()
            artist_key = name or 'Desconocido'
            by_artist.setdefault(artist_key, []).append(row)
            norm_g = normalize_genre(row['genre'])
            a_ck = canonical_key(name)
            if name and a_ck not in {'desconocido', 'unknown', 'various artists', 'varios'} and norm_g != 'Otros':
                artist_counts = consensus.setdefault(a_ck, {})
                artist_counts[norm_g] = artist_counts.get(norm_g, 0) + 1

        def _row_needs_change(r):
            if r['locked']:
                return False
            old_raw = (r['genre'] or '').strip()
            if is_junk_genre(old_raw):
                return True
            old_norm = normalize_genre(old_raw)
            return old_norm != 'Otros' and old_norm != old_raw

        if mode in {'normalize_only', 'full_audit'}:
            targets = by_artist
        else:
            targets = {a: fs for a, fs in by_artist.items() if any(_row_needs_change(f) for f in fs)}

        status.update(
            total_artists=len(targets),
            total_files=sum(len(v) for v in targets.values()),
            message='Analizando vista previa...' if dry_run else 'Procesando biblioteca...',
        )

        if not dry_run and targets:
            stamp = time.strftime('%Y%m%d_%H%M%S') + '_' + str(time.time_ns() % 1000000).zfill(6)
            backup_path = db_path + '.bak_genres_' + stamp
            status['backup_path'] = backup_path
            backup_src = sqlite3.connect(db_path, timeout=30.0)
            backup_dst = sqlite3.connect(backup_path)
            try:
                backup_src.backup(backup_dst)
            finally:
                backup_dst.close()
                backup_src.close()
            _prune_genre_backups(db_path)

            cur.execute(
                '''CREATE TABLE IF NOT EXISTS artist_genre_cache (
                    artist_key TEXT PRIMARY KEY,
                    artist_name TEXT,
                    genre TEXT NOT NULL,
                    source TEXT NOT NULL,
                    raw_tags_json TEXT,
                    updated_at REAL NOT NULL
                )'''
            )
            conn.commit()

        for index, (artist, files) in enumerate(targets.items(), 1):
            if status.get('cancel_requested'):
                status['message'] = 'Detenido por solicitud'
                break
            status['current_artist'] = artist

            artist_ck = canonical_key(artist)
            artist_candidates = extract_artist_candidates(artist) or [artist]
            local = None
            for cand in artist_candidates:
                cand_ck = canonical_key(cand)
                valid_counts = sorted(consensus.get(cand_ck, {}).items(), key=lambda x: x[1], reverse=True)
                if valid_counts and valid_counts[0][1] >= 2:
                    local = valid_counts[0][0]
                    break

            is_compilation = artist_ck in {'desconocido', 'unknown', 'various artists', 'varios', ''}
            has_junk_track = any(is_junk_genre(f['genre']) for f in files if not f['locked'])
            needs_remote = (
                not is_compilation
                and mode != 'normalize_only'
                and (mode == 'full_audit' or has_junk_track)
            )

            artist_genre, artist_source = 'Otros', 'Local'
            cache_to_save = None
            cached = None
            if not is_compilation:
                for cand in artist_candidates:
                    cand_cached = lookup_cached_artist_genre(conn, cand)
                    if cand_cached and cand_cached[0] != 'Otros':
                        cached = cand_cached
                        break
                if cached is None:
                    cached = lookup_cached_artist_genre(conn, artist)

            if needs_remote:
                if local and mode != 'full_audit':
                    artist_genre, artist_source = local, 'Local'
                elif cached:
                    artist_genre, artist_source = cached
                else:
                    rep_title = next(((f['title'] or '').strip() for f in files if (f['title'] or '').strip()), '')
                    resolved_candidate = None
                    for candidate in artist_candidates:
                        artist_genre, artist_source = resolve_remote_genre(candidate, rep_title)
                        if artist_genre != 'Otros':
                            resolved_candidate = candidate
                            break
                    if artist_genre == 'Otros' and not _genre_sources_reachable():
                        # Sin internet todos parecerían "Otros", y así quedarían guardados una semana
                        raise ConnectionError('sin conexión a internet; lo ya corregido se conserva')
                    if not dry_run:
                        cache_to_save = (artist, artist_genre, artist_source, resolved_candidate)

            planned_changes = []
            for f in files:
                if f['locked']:
                    status['files_skipped'] += 1
                    continue
                current_exact = f['genre'] if f['genre'] is not None else ''
                old_raw = str(current_exact).strip()
                old_is_junk = is_junk_genre(old_raw)
                old_norm = normalize_genre(old_raw)
                folder_genre = infer_folder_genre(f['rel_path'])

                if is_compilation:
                    if old_is_junk:
                        new_genre = folder_genre or 'Otros'
                    else:
                        new_genre = old_norm if old_norm != 'Otros' else old_raw
                    track_source = 'Local'
                elif mode == 'normalize_only':
                    if old_is_junk:
                        new_genre = local or folder_genre or 'Otros'
                    else:
                        new_genre = old_norm if old_norm != 'Otros' else old_raw
                    track_source = 'Local'
                elif mode == 'full_audit':
                    if artist_genre != 'Otros':
                        new_genre = artist_genre
                        track_source = artist_source
                    elif not old_is_junk:
                        new_genre = old_norm if old_norm != 'Otros' else old_raw
                        track_source = 'Local'
                    else:
                        new_genre = folder_genre or 'Otros'
                        track_source = 'Local'
                else:  # missing_and_junk
                    if old_is_junk:
                        if artist_genre != 'Otros':
                            new_genre = artist_genre
                            track_source = artist_source
                        else:
                            new_genre = folder_genre or 'Otros'
                            track_source = 'Local'
                    else:
                        new_genre = old_norm if old_norm != 'Otros' else old_raw
                        track_source = 'Local'

                if current_exact == new_genre:
                    status['files_skipped'] += 1
                    continue

                planned_changes.append((f, current_exact, new_genre, track_source))

            # 1. Realizar escritura física en disco ANTES de abrir transacción en SQLite
            pending_db_updates = []
            for f, current_exact, new_genre, track_source in planned_changes:
                sample_item = {
                    'artist': artist,
                    'title': f['title'] or '',
                    'from': current_exact,
                    'to': new_genre,
                    'source': track_source,
                }
                status['sample_changes'] = (status['sample_changes'] + [sample_item])[-50:]

                if dry_run:
                    status['files_updated'] += 1
                    status['by_source'][track_source] = status['by_source'].get(track_source, 0) + 1
                    continue

                file_path = os.path.join(config.DOWNLOAD_FOLDER, f['rel_path'])
                ext = os.path.splitext(file_path)[1].lower()
                if write_files and os.path.isfile(file_path) and ext in {'.mp3', '.m4a', '.mp4', '.flac', '.ogg', '.opus'}:
                    before = os.stat(file_path)
                    ok, _ = write_genre_to_file(file_path, new_genre)
                    if not ok:
                        status['files_failed'] += 1
                        continue
                    stat = _keep_file_date(file_path, before)
                    pending_db_updates.append((
                        'UPDATE media SET genre = ?, size_bytes = ?, date_added = ? WHERE id = ?',
                        (new_genre, stat.st_size, stat.st_mtime, f['id']),
                        track_source,
                    ))
                else:
                    pending_db_updates.append((
                        'UPDATE media SET genre = ? WHERE id = ?',
                        (new_genre, f['id']),
                        track_source,
                    ))

            # 2. Guardar caché + actualizaciones en SQLite en bloque corto y commit inmediato
            if not dry_run and (cache_to_save or pending_db_updates):
                if cache_to_save:
                    save_cached_artist_genre(conn, cache_to_save[0], cache_to_save[1], cache_to_save[2])
                    if cache_to_save[3] and canonical_key(cache_to_save[3]) != canonical_key(cache_to_save[0]):
                        save_cached_artist_genre(conn, cache_to_save[3], cache_to_save[1], cache_to_save[2])
                for sql_stmt, params, track_source in pending_db_updates:
                    cur.execute(sql_stmt, params)
                    status['files_updated'] += 1
                    status['by_source'][track_source] = status['by_source'].get(track_source, 0) + 1
                conn.commit()

            status['processed_artists'] = index
            status['percent'] = int(index * 100 / max(1, len(targets)))

        if not status.get('cancel_requested'):
            status['message'] = 'Vista previa lista (sin cambios)' if dry_run else 'Completado'
        if not dry_run:
            _clear_library_caches()
            try:
                state.BIB_CACHE = None
            except Exception:
                pass
            try:
                import services.library
                services.library.BIB_CACHE = None
            except Exception:
                pass
    except Exception as exc:
        status['message'] = f'Error: {exc}'
    finally:
        try:
            conn.close()
        except Exception:
            pass
        status['active'] = False


def _reset_genre_status(mode, dry_run):
    state.GENRE_TAG_STATUS.update({
        'active': True,
        'cancel_requested': False,
        'mode': mode,
        'dry_run': dry_run,
        'total_artists': 0,
        'processed_artists': 0,
        'total_files': 0,
        'files_updated': 0,
        'files_skipped': 0,
        'files_failed': 0,
        'current_artist': '',
        'by_source': {},
        'sample_changes': [],
        'backup_path': None,
        'message': 'Iniciando',
        'percent': 0,
    })


@api_bp.route('/api/autotag_library', methods=['POST'])
def autotag_library():
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    if _library_task_running():
        return jsonify({'error': 'Ya hay un proceso de biblioteca en marcha. Espera a que termine o detenlo.'}), 409
    mode = data.get('mode', 'missing_and_junk')
    if mode not in {'normalize_only', 'missing_and_junk', 'full_audit', 'repair_covers'}:
        return jsonify({'error': 'Modo inválido'}), 400
    _reset_genre_status(mode, bool(data.get('dry_run', False)))
    threading.Thread(
        target=_run_genre_tag_worker,
        args=(mode, bool(data.get('write_files', True)), bool(data.get('dry_run', False))),
        daemon=True,
    ).start()
    return jsonify({'ok': True, 'status': 'started'})


@api_bp.route('/api/autotag_library/status', methods=['GET'])
def autotag_library_status():
    return jsonify(dict(state.GENRE_TAG_STATUS))


@api_bp.route('/api/autotag_library/stop', methods=['POST'])
def autotag_library_stop():
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    if state.GENRE_TAG_STATUS.get('active'):
        state.GENRE_TAG_STATUS['cancel_requested'] = True
    return jsonify({'ok': True, 'message': 'Se detendrá después del artista actual'})


# ============================================================
# SETUP WIZARD & SETTINGS
# ============================================================

@api_bp.route('/api/setup/status', methods=['GET'])
def setup_status():
    import config
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as count FROM users WHERE is_superadmin = 1")
    row = c.fetchone()
    conn.close()
    
    needs_setup = row['count'] == 0 if row else True
    runtime = _load_runtime_config()
    
    public_url = runtime.get('public_url', '') or getattr(config, 'PUBLIC_SERVER_URL', '') or getattr(config, 'CAST_PUBLIC_URL', '')
    is_admin_session = _is_request_superadmin()
    expose_path = needs_setup or is_admin_session or _is_direct_local_request()
    sp_cid = str(runtime.get('spotify_client_id') or os.getenv('SPOTIFY_CLIENT_ID', '') or '').strip()
    sp_csec = str(runtime.get('spotify_client_secret') or os.getenv('SPOTIFY_CLIENT_SECRET', '') or '').strip()
    tmdb_key = str(runtime.get('tmdb_api_key') or os.getenv('TMDB_API_KEY', '') or '').strip()
    lastfm_key = str(runtime.get('lastfm_api_key') or os.getenv('LASTFM_API_KEY', '') or '').strip()
    return jsonify({
        'is_configured': not needs_setup,
        'needs_setup': needs_setup,
        'current_media_path': (runtime.get('media_path', config.DEFAULT_MEDIA_PATH) if expose_path else ''),
        'public_url': public_url,
        'has_subdl_api_key': bool(os.getenv('SUBDL_API_KEY') or runtime.get('subdl_api_key')),
        'has_spotify_api': bool(sp_cid and sp_csec),
        'has_spotify_oauth': bool(_get_spotify_refresh_token()),
        'spotify_redirect_uri': _get_spotify_oauth_redirect_uri(),
        'has_tmdb_api_key': bool(tmdb_key),
        'has_lastfm_api_key': bool(lastfm_key),
        'keep_disk_awake': bool(runtime.get('keep_disk_awake', False)),
        # Solo se le dice al administrador: es una invitación a usarlo si lo ve cualquiera.
        'pin_is_default': bool(is_admin_session and str(get_master_pin()) == _DEFAULT_RUNTIME['pin']),
        'adult_ratings': getattr(config, 'ADULT_RATINGS', [])
    })


def _is_valid_avatar_url(val):
    if not val or not isinstance(val, str):
        return False
    clean = val.strip()
    return clean.startswith('/avatars/') and '..' not in clean


def _apply_runtime_media_path(raw_media_path):
    """Sanitiza, guarda y actualiza en caliente las rutas de biblioteca, DB y caché."""
    import services.database as db_mod
    import services.library as lib_mod
    import utils as utils_mod

    clean_media_path = config._sanitize_platform_media_path(raw_media_path)
    media_path_changed = (clean_media_path != config.KRAKEN_MEDIA_PATH)
    _save_runtime_config('media_path', clean_media_path)

    config.KRAKEN_MEDIA_PATH = clean_media_path
    config.DOWNLOAD_FOLDER = os.path.join(clean_media_path, 'Kraken Media')
    writable = config.ensure_library_structure(config.DOWNLOAD_FOLDER)

    writable_data_dir = config.DOWNLOAD_FOLDER if writable else config.app_data_dir
    config.THUMBNAILS_FOLDER = os.path.join(writable_data_dir, 'thumbnails')
    config.FILES_CACHE_FILE = os.path.join(writable_data_dir, 'cache_files.json')
    config.HISTORY_FILE = os.path.join(writable_data_dir, 'historial.json')
    config.RATINGS_FILE = os.path.join(writable_data_dir, 'ratings.json')
    config.PLAYLISTS_FILE = os.path.join(writable_data_dir, 'playlists.json')
    config.STATS_FILE = os.path.join(writable_data_dir, 'stats.json')

    global DOWNLOAD_FOLDER, THUMBNAILS_FOLDER, FILES_CACHE_FILE, HISTORY_FILE, RATINGS_FILE, PLAYLISTS_FILE, STATS_FILE
    DOWNLOAD_FOLDER = config.DOWNLOAD_FOLDER
    THUMBNAILS_FOLDER = config.THUMBNAILS_FOLDER
    FILES_CACHE_FILE = config.FILES_CACHE_FILE
    HISTORY_FILE = config.HISTORY_FILE
    RATINGS_FILE = config.RATINGS_FILE
    PLAYLISTS_FILE = config.PLAYLISTS_FILE
    STATS_FILE = config.STATS_FILE

    old_db_path = getattr(db_mod, 'DB_PATH', None)
    _safe_persist_users_vault()

    utils_mod.BASE_PATH = utils_mod.Path(config.DOWNLOAD_FOLDER).resolve()
    db_mod.DB_PATH = os.path.join(writable_data_dir, 'kraken.db')
    try:
        db_mod.init_db(source_db_paths=[old_db_path] if old_db_path else None)
    except Exception as e:
        print(f"⚠️ Warning inicializando DB / migrando usuarios al nuevo disco: {e}")
        fallback_db = os.path.join(config.app_data_dir, 'kraken.db')
        if os.path.abspath(db_mod.DB_PATH) != os.path.abspath(fallback_db):
            try:
                os.makedirs(config.app_data_dir, exist_ok=True)
                db_mod.DB_PATH = fallback_db
                db_mod.init_db(source_db_paths=[old_db_path] if old_db_path else None)
            except Exception as fb_err:
                print(f"⚠️ Warning inicializando DB fallback local: {fb_err}")

    if media_path_changed:
        _clear_library_caches()
        lib_mod.BIB_CACHE = None

    media_count = 0
    try:
        conn_cnt = get_db()
        row_cnt = conn_cnt.execute("SELECT COUNT(*) FROM media").fetchone()
        media_count = int(row_cnt[0] or 0) if row_cnt else 0
        conn_cnt.close()
    except Exception:
        media_count = 0

    scan_triggered = False
    if (media_path_changed or media_count == 0) and not state.RESCAN_STATUS.get("active"):
        _clear_library_caches()
        lib_mod.BIB_CACHE = None
        scan_triggered = True

        def _scan_and_reload():
            try:
                lib_mod.escanear_archivos_fisicos(finalize_status=False)
            except Exception as e:
                print(f"⚠️ Error escaneando nueva ruta multimedia: {e}")
            try:
                _clear_library_caches()
                lib_mod.BIB_CACHE = None
                try:
                    lib_mod.generar_biblioteca_viva()
                except Exception as e:
                    print(f"⚠️ Error regenerando biblioteca viva: {e}")
                try:
                    from services.video_tagger import enrich_extended_tmdb_metadata_async
                    threading.Thread(target=enrich_extended_tmdb_metadata_async, daemon=True).start()
                except Exception as e:
                    print(f"Warning lanzando enrich_extended_tmdb_metadata_async: {e}")
            finally:
                _finish_rescan_status()

        threading.Thread(target=_scan_and_reload, daemon=True).start()

    return clean_media_path, (media_path_changed or scan_triggered)


def _is_direct_local_request():
    """True solo si la petición viene directo de loopback con Host local y NO a través de proxy/túnel."""
    for h in ('CF-Connecting-IP', 'X-Forwarded-For', 'CF-Ray', 'X-Real-IP', 'Forwarded', 'X-Forwarded-Proto', 'X-Forwarded-Host', 'CDN-Loop'):
        if request.headers.get(h):
            return False
    if (request.remote_addr or '') not in ('127.0.0.1', '::1', 'localhost'):
        return False
    try:
        host_name = (urllib.parse.urlsplit(f"//{request.host or ''}").hostname or '').strip().lower()
    except Exception:
        host_name = ''
    return host_name in ('127.0.0.1', 'localhost', '::1', '')


def _is_trusted_setup_request():
    """
    Quién puede crear el primer administrador: el propio equipo o un dispositivo de la red local
    que entra por la IP del servidor. Nunca quien llega por el túnel, un proxy o internet.
    """
    if _is_direct_local_request():
        return True
    for h in ('CF-Connecting-IP', 'X-Forwarded-For', 'CF-Ray', 'X-Real-IP', 'Forwarded', 'X-Forwarded-Proto', 'X-Forwarded-Host', 'CDN-Loop'):
        if request.headers.get(h):
            return False

    def _is_lan_ip(value):
        try:
            ip = ipaddress.ip_address(str(value or '').split('%', 1)[0])
        except ValueError:
            return False
        ip = getattr(ip, 'ipv4_mapped', None) or ip
        return ip.is_private or ip.is_loopback or ip.is_link_local

    try:
        host_name = (urllib.parse.urlsplit(f"//{request.host or ''}").hostname or '').strip().lower()
    except Exception:
        return False
    host_ok = host_name == 'localhost' or host_name.endswith('.local') or _is_lan_ip(host_name)
    return host_ok and _is_lan_ip(request.remote_addr)


@api_bp.route('/api/system/network', methods=['GET'])
def system_network_info():
    """Devuelve IP local (LAN), puerto activo y URL pública para conectar otros dispositivos."""
    is_local = _is_direct_local_request()
    user_email = get_user_from_request(request)
    if not is_local and not user_email:
        return jsonify({'error': 'No autorizado'}), 401

    default_port = getattr(config, 'DEFAULT_PORT', 7777)
    try:
        port = int(os.environ.get('PORT') or os.environ.get('KRAKEN_PORT') or getattr(config, 'SERVER_PORT', default_port))
    except (TypeError, ValueError):
        port = default_port

    lan_ip = utils.get_lan_ip()
    runtime = _load_runtime_config()
    public_url = (runtime.get('public_url') or getattr(config, 'PUBLIC_SERVER_URL', '') or getattr(config, 'CAST_PUBLIC_URL', '') or '').strip().rstrip('/')

    return jsonify({
        'port': port,
        'local_url': f'http://127.0.0.1:{port}',
        'lan_ip': lan_ip,
        'lan_url': f'http://{lan_ip}:{port}',
        'public_url': public_url
    })


@api_bp.route('/api/system/pick_folder', methods=['POST'])
def system_pick_folder():
    """Abre el selector nativo de carpetas en el servidor local (solo acceso directo en el equipo)."""
    if not _is_direct_local_request():
        return jsonify({'error': 'El selector gráfico solo se puede abrir desde la ventana local del servidor. Escribe la ruta manualmente.'}), 403

    # Permitir durante configuración inicial (sin admin) o con sesión de administrador
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as count FROM users WHERE is_superadmin = 1")
    row = c.fetchone()
    conn.close()
    has_admin = bool(row and row['count'] > 0)

    if has_admin:
        admin_err = _admin_error(request.get_json(silent=True))
        if admin_err:
            return admin_err

    try:
        selected = ''
        if sys.platform == 'darwin':
            proc = subprocess.run(
                ['osascript', '-e', 'POSIX path of (choose folder with prompt "Selecciona tu carpeta de biblioteca multimedia")'],
                capture_output=True, text=True, timeout=120
            )
            if proc.returncode == 0:
                selected = (proc.stdout or '').strip().rstrip('/')
        elif sys.platform == 'win32':
            ps_script = (
                "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                "$d.Description = 'Selecciona tu carpeta de biblioteca multimedia'; "
                "$d.ShowNewFolderButton = $true; "
                "if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { "
                "Write-Output $d.SelectedPath }"
            )
            proc = subprocess.run(
                ['powershell.exe', '-NoProfile', '-STA', '-WindowStyle', 'Hidden', '-Command', ps_script],
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=120,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if proc.returncode == 0:
                selected = (proc.stdout or '').strip()
        else:
            if shutil.which('zenity'):
                proc = subprocess.run(
                    ['zenity', '--file-selection', '--directory', '--title=Selecciona tu carpeta de biblioteca multimedia'],
                    capture_output=True, text=True, timeout=120
                )
                if proc.returncode == 0:
                    selected = (proc.stdout or '').strip()
            elif shutil.which('kdialog'):
                proc = subprocess.run(
                    ['kdialog', '--getexistingdirectory', os.path.expanduser('~'), '--title', 'Selecciona tu carpeta de biblioteca multimedia'],
                    capture_output=True, text=True, timeout=120
                )
                if proc.returncode == 0:
                    selected = (proc.stdout or '').strip()
            else:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes('-topmost', True)
                selected = filedialog.askdirectory(title='Selecciona tu carpeta de biblioteca multimedia') or ''
                root.destroy()

        if not selected:
            return jsonify({'ok': False, 'cancelled': True})
        return jsonify({'ok': True, 'path': selected})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@api_bp.route('/api/setup/firsttime', methods=['POST'])
def setup_firsttime():
    """Primera configuración completa: admin + avatar + PIN maestro + carpeta + URL/APIs opcionales."""
    conn_check = get_db()
    c_check = conn_check.cursor()
    c_check.execute("SELECT COUNT(*) as count FROM users WHERE is_superadmin = 1")
    already_has_admin = (c_check.fetchone()['count'] or 0) > 0
    conn_check.close()
    if already_has_admin:
        return jsonify({'error': 'El servidor ya fue configurado'}), 403
    if not _is_trusted_setup_request():
        security_logger.warning(f'FIRST-TIME SETUP RECHAZADO desde {_get_client_ip()}')
        return jsonify({'error': 'La primera configuración solo se puede hacer desde el equipo del servidor o desde su misma red local.'}), 403

    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    pin = str(data.get('pin') or '').strip()
    media_path = (data.get('media_path') or '').strip()
    avatar_url = (data.get('avatar_url') or '').strip()
    subdl_api_key = (data.get('subdl_api_key') or '').strip()

    if not username:
        return jsonify({'error': 'Nombre de usuario requerido'}), 400
    valid, error_msg = validate_password_strength(password)
    if not valid:
        return jsonify({'error': error_msg}), 400
    pin_msg = _new_pin_error(pin)
    if pin_msg:
        return jsonify({'error': pin_msg}), 400
    if avatar_url and not _is_valid_avatar_url(avatar_url):
        avatar_url = None

    try:
        # 1. Guardar PIN maestro
        _save_runtime_config('pin', pin)

        # 2. Guardar carpeta de biblioteca (si se proporcionó) y actualizar rutas activas
        media_path_changed = False
        if media_path:
            _, media_path_changed = _apply_runtime_media_path(media_path)

        # 3. Guardar URL pública opcional
        public_url = (data.get('public_url') or '').strip().rstrip('/')
        if public_url:
            if not public_url.startswith(('http://', 'https://')):
                public_url = f"https://{public_url}"
            _save_runtime_config('public_url', public_url)

        # 4. Guardar SubDL API key opcional
        if subdl_api_key:
            _save_runtime_config('subdl_api_key', subdl_api_key)

        # 5. Crear usuario superadmin con avatar y contraseña
        safe_name = username.lower().replace(' ', '_')
        email = f"{safe_name}@kraken.local"
        password_hash = hash_password(password)

        conn = get_db()
        c = conn.cursor()
        c.execute("""
            INSERT OR REPLACE INTO users (email, username, avatar_url, pin_hash, is_superadmin, created_at, role)
            VALUES (?, ?, ?, ?, 1, ?, 'admin')
        """, (email, username, avatar_url or None, password_hash, time.time()))
        conn.commit()
        conn.close()
        _safe_persist_users_vault()
        state.unrevoke_user_email(email)

        token = create_token(email, username, True, role='admin')
        security_logger.info(f'FIRST-TIME SETUP COMPLETE: admin={email} media_path={config.KRAKEN_MEDIA_PATH}')
        return jsonify({
            'ok': True,
            'token': token,
            'email': email,
            'username': username,
            'avatar_url': avatar_url or None,
            'is_superadmin': True,
            'role': 'admin',
            'media_path': config.KRAKEN_MEDIA_PATH,
            'media_path_changed': media_path_changed
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/api/settings', methods=['POST'])
def update_settings():
    data = request.json or {}
    new_pin = data.get('new_pin', '')
    new_media_path = (data.get('media_path') or '').strip()
    subdl_api_key = (data.get('subdl_api_key') or '').strip()
    spotify_client_id = (data.get('spotify_client_id') or '').strip()
    spotify_client_secret = (data.get('spotify_client_secret') or '').strip()
    tmdb_api_key = (data.get('tmdb_api_key') or '').strip()
    lastfm_api_key = (data.get('lastfm_api_key') or '').strip()

    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    
    changes = {}
    
    if new_pin:
        pin_msg = _new_pin_error(new_pin)
        if pin_msg:
            return jsonify({'error': pin_msg}), 400
        _save_runtime_config('pin', new_pin)
        changes['pin'] = 'updated'
        
    if new_media_path:
        clean_path, _ = _apply_runtime_media_path(new_media_path)
        changes['media_path'] = clean_path

    if subdl_api_key:
        _save_runtime_config('subdl_api_key', subdl_api_key)
        changes['subdl_api_key'] = 'configured'

    if spotify_client_id:
        _save_runtime_config('spotify_client_id', spotify_client_id)
        changes['spotify_client_id'] = 'configured'
        _reset_spotify_token_cache()

    if spotify_client_secret:
        _save_runtime_config('spotify_client_secret', spotify_client_secret)
        changes['spotify_client_secret'] = 'configured'
        _reset_spotify_token_cache()

    if tmdb_api_key:
        _save_runtime_config('tmdb_api_key', tmdb_api_key)
        changes['tmdb_api_key'] = 'configured'

    if lastfm_api_key:
        _save_runtime_config('lastfm_api_key', lastfm_api_key)
        changes['lastfm_api_key'] = 'configured'

    if 'public_url' in data:
        raw_url = (data.get('public_url') or '').strip().rstrip('/')
        if raw_url and not raw_url.startswith(('http://', 'https://')):
            raw_url = f"https://{raw_url}"
        _save_runtime_config('public_url', raw_url)
        changes['public_url'] = raw_url

    if 'keep_disk_awake' in data:
        keep_awake_flag = bool(data.get('keep_disk_awake'))
        _save_runtime_config('keep_disk_awake', keep_awake_flag)
        changes['keep_disk_awake'] = keep_awake_flag
    
    if not changes:
        return jsonify({'error': 'No hay cambios para aplicar'}), 400
    
    return jsonify({"ok": True, "changes": changes})


@api_bp.route('/analyze/start', methods=['POST'])
def start_analysis():
    data = request.json or {}
    import config
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    
    try:
        from services.audio_analyzer import start_library_analysis
        started = start_library_analysis()
        return jsonify({'ok': True, 'started': started})
    except ImportError:
        return jsonify({'error': 'Librosa no esta instalado.'}), 500

@api_bp.route('/analyze/status')
def analyze_status():
    try:
        from services.audio_analyzer import get_analysis_status
        return jsonify(get_analysis_status())
    except ImportError:
        return jsonify({'active': False, 'error': 'Librosa no disponible'})


# ============= AUTO-TAGGER DE VIDEOS (TMDB) =============
@api_bp.route('/api/auto_tag_video', methods=['POST'])
def auto_tag_video_endpoint():
    """
    Auto-tag de videos usando TMDB
    Busca metadata, descarga carátulas y extrae subtítulos .srt embebidos automáticamente
    """
    data = request.json or {}
    path = data.get('path')
    
    import config
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    
    if not path:
        return jsonify({'error': 'Falta la ruta del video'}), 400

    conn = None
    try:
        from services.video_tagger import (
            auto_tag_video, 
            detect_video_type, 
            download_poster,
            clean_title_for_search,
            extract_embedded_subtitles_for_video
        )

        # Extraer subtítulos .srt embebidos si aún no existen en disco
        full_video_path = os.path.join(config.DOWNLOAD_FOLDER, path.lstrip('/\\'))
        subtitles_extracted = extract_embedded_subtitles_for_video(full_video_path)
        
        # Detectar tipo de video
        video_type = detect_video_type(path)
        
        # Buscar metadata en TMDB
        result = auto_tag_video(path, video_type)
        
        if not result:
            return jsonify({
                'found': False,
                'subtitles_extracted': subtitles_extracted,
                'message': 'No se encontró en TMDB'
            }), 404
        
        # Preparar respuesta
        title = result.get('title') or result.get('name')
        overview = result.get('overview', '')
        year = (result.get('release_date') or result.get('first_air_date', ''))[:4]
        
        # Extraer géneros
        genres = [g['name'] for g in result.get('genres', [])]
        
        # Descargar poster
        poster_path = result.get('poster_path')
        tmdb_id = result.get('id')
        if poster_path:
            filename_base = clean_title_for_search(title or path)
            # Incluir TMDB ID para evitar colisiones entre secuelas
            if tmdb_id:
                filename_base = f"{filename_base}_{tmdb_id}"
            poster_filename = download_poster(
                poster_path, 
                config.THUMBNAILS_FOLDER,
                filename_base
            )
        else:
            poster_filename = None

        # Guardar en base de datos
        from services.database import get_db
        from services.video_tagger import extract_extended_tmdb_fields
        conn = get_db()
        c = conn.cursor()

        ext = extract_extended_tmdb_fields(result, result.get('media_type', video_type))
        coll_poster = None
        if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
            coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
            if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
            coll_poster = coll_file

        c.execute('''
            UPDATE media SET
            tmdb_id = ?,
            tmdb_title = ?,
            tmdb_year = ?,
            tmdb_overview = ?,
            tmdb_genres = ?,
            tmdb_poster = ?,
            tmdb_rating = ?,
            tmdb_collection_id = ?,
            tmdb_collection_name = ?,
            tmdb_collection_poster = ?,
            tmdb_director = ?,
            tmdb_cast = ?,
            tmdb_studio = ?,
            tmdb_keywords = ?,
            tmdb_vote_average = ?,
            tmdb_country = ?,
            tmdb_backdrop = ?,
            tmdb_title_original = ?,
            tmdb_title_en = ?,
            tmdb_alt_titles = ?,
            tmdb_tagline = ?
            WHERE rel_path = ? OR rel_path = ?
        ''', (
            result.get('id'),
            title,
            year,
            overview,
            ','.join(genres),
            poster_filename,
            result.get('content_rating'),
            ext.get('tmdb_collection_id'),
            ext.get('tmdb_collection_name'),
            coll_poster or ext.get('tmdb_collection_poster'),
            ext.get('tmdb_director'),
            ext.get('tmdb_cast'),
            ext.get('tmdb_studio'),
            ext.get('tmdb_keywords'),
            ext.get('tmdb_vote_average'),
            ext.get('tmdb_country'),
            ext.get('tmdb_backdrop'),
            ext.get('tmdb_title_original'),
            ext.get('tmdb_title_en'),
            ext.get('tmdb_alt_titles'),
            ext.get('tmdb_tagline'),
            path.replace('\\', '/').lstrip('/'),
            path.replace('/', '\\').lstrip('\\')
        ))

        # Actualizar o insertar metadata
        c.execute('''
            INSERT OR REPLACE INTO video_metadata
            (path, tmdb_title, tmdb_year, tmdb_overview, tmdb_genres, tmdb_poster, tmdb_id, tmdb_type, tmdb_rating,
             tmdb_collection_id, tmdb_collection_name, tmdb_collection_poster, tmdb_director, tmdb_cast, tmdb_studio,
             tmdb_keywords, tmdb_vote_average, tmdb_country, tmdb_backdrop,
             tmdb_title_original, tmdb_title_en, tmdb_alt_titles, tmdb_tagline)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            path,
            title,
            year,
            overview,
            ','.join(genres),
            poster_filename,
            result.get('id'),
            result.get('media_type'),
            result.get('content_rating'),
            ext.get('tmdb_collection_id'),
            ext.get('tmdb_collection_name'),
            coll_poster or ext.get('tmdb_collection_poster'),
            ext.get('tmdb_director'),
            ext.get('tmdb_cast'),
            ext.get('tmdb_studio'),
            ext.get('tmdb_keywords'),
            ext.get('tmdb_vote_average'),
            ext.get('tmdb_country'),
            ext.get('tmdb_backdrop'),
            ext.get('tmdb_title_original'),
            ext.get('tmdb_title_en'),
            ext.get('tmdb_alt_titles'),
            ext.get('tmdb_tagline')
        ))
        conn.commit()
        BIB_CACHE_BY_OWNER.clear()

        return jsonify({
            'found': True,
            'title': title,
            'year': year,
            'overview': overview[:200] + '...' if overview and len(overview) > 200 else overview,
            'genres': genres,
            'poster': poster_filename,
            'type': result.get('media_type'),
            'subtitles_extracted': subtitles_extracted
        })
        
    except Exception as e:
        print(f"Error en auto_tag_video: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()


@api_bp.route('/api/auto_tag_library_videos', methods=['POST'])
def auto_tag_library_videos():
    """Completa los videos que faltan. Responde al terminar; la web usa /api/maintenance/run."""
    admin_err = _admin_error(request.get_json(silent=True) or {})
    if admin_err:
        return admin_err
    if _library_task_running():
        return jsonify({'error': 'Ya hay un proceso de biblioteca en marcha'}), 409
    result = _video_tag_job()
    return jsonify(result), (500 if result.get('error') else 200)


def _video_tag_job():
    """
    Completa los videos de la biblioteca:
    - Fase 1: Busca metadata y posters en TMDB para videos sin etiquetar
    - Fase 2: Actualiza clasificaciones de edad (tmdb_rating) y sagas/reparto pendientes
    - Fase 3: Extrae subtítulos de texto embebidos a archivos .srt
    """
    import config
    conn = None
    try:
        from services.database import get_db
        from services.video_tagger import (
            auto_tag_video, 
            detect_video_type, 
            download_poster,
            clean_title_for_search,
            is_series_episode,
            extract_series_name_from_path,
            get_series_folder_name,
            extract_embedded_subtitles_for_video,
            normalize_rating,
            TEXT_SUBTITLE_CODECS
        )
        
        conn = get_db()
        c = conn.cursor()
        
        # Obtener videos sin metadata TMDB (respetando ediciones manuales bloqueadas)
        c.execute('''
            SELECT rel_path, title, folder_type FROM media 
            WHERE media_type = 'video' 
            AND COALESCE(metadata_locked, 0) = 0
            AND (tmdb_title IS NULL OR tmdb_title = '')
        ''')
        videos = c.fetchall()
        
        # Paso 2: Encontrar carpetas de series que NO tienen poster
        c.execute('''
            SELECT DISTINCT folder FROM media 
            WHERE media_type = 'video' AND folder_type = 'series' AND COALESCE(metadata_locked, 0) = 0
        ''')
        series_folders = [row[0] for row in c.fetchall()]
        
        folders_without_poster = []
        for folder in series_folders:
            safe_f = re.sub(r'[\\/*?:"<>|\'`]+', '', utils.sanitize_name(folder or '')).strip(' .')
            poster_exists = (
                bool(safe_f and os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, f"{safe_f}.jpg")))
                or os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, f"{folder}.jpg"))
            )
            if not poster_exists:
                c.execute('SELECT rel_path FROM media WHERE folder = ? AND media_type = ? LIMIT 1', (folder, 'video'))
                ep = c.fetchone()
                if ep:
                    folders_without_poster.append(ep[0])
        
        # Combinar: videos sin metadata + 1 episodio por carpeta sin poster
        all_to_process = list(set([v[0] for v in videos] + folders_without_poster))
        if all_to_process:
            placeholders = ','.join('?' for _ in all_to_process)
            c.execute(f'SELECT rel_path, title, folder_type FROM media WHERE rel_path IN ({placeholders})', all_to_process)
            videos = c.fetchall()
        else:
            videos = []

        # Detectar candidatos para Fase 3 (videos con subtítulos de texto embebidos que aún no tienen todos sus .srt en disco)
        c.execute("""
            SELECT rel_path, subtitle_tracks FROM media
            WHERE media_type = 'video'
              AND subtitle_tracks IS NOT NULL
              AND subtitle_tracks != ''
              AND subtitle_tracks != '[]'
        """)
        sub_rows = c.fetchall()
        dir_listing_cache = {}
        subtitle_candidates = []
        for srow in sub_rows:
            rel_p = srow[0]
            raw_tracks = srow[1]
            try:
                tracks_list = json.loads(raw_tracks) if isinstance(raw_tracks, str) else (raw_tracks or [])
            except Exception:
                continue
            text_tracks_count = sum(
                1 for t in tracks_list
                if isinstance(t, dict) and (t.get('codec') or '').lower() in TEXT_SUBTITLE_CODECS
            )
            if text_tracks_count == 0:
                continue
            full_vpath = os.path.join(config.DOWNLOAD_FOLDER, rel_p.lstrip('/\\'))
            vdir = os.path.dirname(full_vpath)
            vstem = os.path.splitext(os.path.basename(full_vpath))[0].lower()
            if vdir not in dir_listing_cache:
                try:
                    dir_listing_cache[vdir] = [
                        f.lower() for f in os.listdir(vdir)
                        if not utils.is_ignored_os_entry(f) and f.lower().endswith('.srt')
                    ]
                except OSError:
                    dir_listing_cache[vdir] = []
            prefix = vstem + "."
            existing_srt_count = sum(1 for f in dir_listing_cache[vdir] if f.startswith(prefix))
            if existing_srt_count < text_tracks_count and os.path.isfile(full_vpath):
                subtitle_candidates.append(full_vpath)

        c.execute("SELECT COUNT(*) FROM media WHERE tmdb_id IS NOT NULL AND tmdb_id > 0 AND (tmdb_rating IS NULL OR tmdb_rating = '') AND media_type = 'video'")
        pending_ratings_count = (c.fetchone() or [0])[0]

        c.execute('''
            SELECT DISTINCT tmdb_id, folder_type
            FROM media
            WHERE media_type = 'video'
              AND COALESCE(metadata_locked, 0) = 0
              AND tmdb_id IS NOT NULL AND tmdb_id > 0
              AND (tmdb_director IS NULL OR tmdb_director = ''
                   OR tmdb_cast IS NULL OR tmdb_cast = ''
                   OR tmdb_vote_average IS NULL OR tmdb_vote_average = 0)
        ''')
        pending_extended = c.fetchall()

        if not videos and pending_ratings_count == 0 and not pending_extended and not subtitle_candidates:
            conn.close()
            return ({
                'message': 'Todos tus videos ya cuentan con Sagas, Directores, Reparto, Clasificación y Subtítulos al día',
                'processed': 0,
                'subtitles_extracted': 0
            })
        
        # Inicializar barra de progreso para auto-tag
        state.RESCAN_STATUS = {
            "active": True,
            "stage": "auto_tag",
            "total": len(videos) or len(subtitle_candidates),
            "processed": 0,
            "percent": 0,
            "message": f"Preparando auto-tag ({len(videos)} videos TMDB, {len(subtitle_candidates)} por extraer SRT)...",
            "start_time": time.time()
        }
        
        processed = 0
        found = 0
        posters_downloaded = 0
        folder_posters_cache = {}
        
        for video in videos:
            if _maintenance_cancelled():
                break
            video_path = video[0]  # rel_path
            video_title = video[1] if len(video) > 1 else ''
            video_folder_type = video[2] if len(video) > 2 else 'movie'
            try:
                if video_folder_type == 'movie' and detect_video_type(video_path) == 'series':
                    video_folder_type = 'series'
                result = auto_tag_video(video_path, video_folder_type)

                if result:
                    title = result.get('title') or result.get('name')
                    year = (result.get('release_date') or result.get('first_air_date', ''))[:4]
                    overview = result.get('overview', '')
                    genres = [g['name'] for g in result.get('genres', [])]

                    poster_path = result.get('poster_path')
                    poster_filename = None

                    is_episode = (video_folder_type == 'series') or is_series_episode(os.path.basename(video_path))

                    if is_episode:
                        series_name = extract_series_name_from_path(video_path)
                        folder_name = get_series_folder_name(video_path)

                        if folder_name:
                            safe_folder_base = re.sub(
                                r'[\\/*?:"<>|\'`]+',
                                '',
                                utils.sanitize_name(folder_name),
                            ).strip(' .') or clean_title_for_search(series_name) or 'series'
                            folder_poster_name = f"{safe_folder_base}.jpg"
                            folder_poster_path = os.path.join(config.THUMBNAILS_FOLDER, folder_poster_name)

                            if folder_name not in folder_posters_cache:
                                if os.path.exists(folder_poster_path):
                                    folder_posters_cache[folder_name] = folder_poster_name
                                elif poster_path:
                                    folder_poster_filename = download_poster(
                                        poster_path,
                                        config.THUMBNAILS_FOLDER,
                                        safe_folder_base
                                    )
                                    if folder_poster_filename:
                                        old_path = os.path.join(config.THUMBNAILS_FOLDER, folder_poster_filename)
                                        if old_path != folder_poster_path and os.path.isfile(old_path):
                                            os.replace(old_path, folder_poster_path)
                                        folder_posters_cache[folder_name] = folder_poster_name
                                        posters_downloaded += 1
                                        print(f"  Poster de serie descargado: {folder_poster_name}")

                            poster_filename = folder_posters_cache.get(folder_name)

                        if not poster_filename and poster_path:
                            tmdb_id_val = result.get('id')
                            filename_base = clean_title_for_search(title or video_title or video_path)
                            if tmdb_id_val:
                                filename_base = f"{filename_base}_{tmdb_id_val}"
                            poster_filename = download_poster(
                                poster_path,
                                config.THUMBNAILS_FOLDER,
                                filename_base
                            )
                    else:
                        if poster_path:
                            tmdb_id_val = result.get('id')
                            filename_base = clean_title_for_search(title or video_title or video_path)
                            if tmdb_id_val:
                                filename_base = f"{filename_base}_{tmdb_id_val}"
                            poster_filename = download_poster(
                                poster_path,
                                config.THUMBNAILS_FOLDER,
                                filename_base
                            )

                    from services.video_tagger import extract_extended_tmdb_fields
                    ext = extract_extended_tmdb_fields(result, result.get('media_type', video_folder_type))
                    coll_poster = None
                    if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
                        coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
                        if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                            download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
                        coll_poster = coll_file

                    c.execute('''
                        UPDATE media SET
                        folder_type = ?,
                        tmdb_id = ?,
                        tmdb_title = ?,
                        tmdb_year = ?,
                        tmdb_overview = ?,
                        tmdb_genres = ?,
                        tmdb_poster = COALESCE(?, tmdb_poster),
                        tmdb_rating = ?,
                        is_adult = MAX(COALESCE(is_adult, 0), ?),
                        tmdb_collection_id = ?,
                        tmdb_collection_name = ?,
                        tmdb_collection_poster = ?,
                        tmdb_director = ?,
                        tmdb_cast = ?,
                        tmdb_studio = ?,
                        tmdb_keywords = ?,
                        tmdb_vote_average = ?,
                        tmdb_country = ?,
                        tmdb_backdrop = ?,
                        tmdb_title_original = ?,
                        tmdb_title_en = ?,
                        tmdb_alt_titles = ?,
                        tmdb_tagline = ?
                        WHERE rel_path = ? AND COALESCE(metadata_locked, 0) = 0
                    ''', (
                        video_folder_type,
                        result.get('id'),
                        title,
                        year,
                        overview,
                        ','.join(genres),
                        poster_filename,
                        result.get('content_rating'),
                        # Ocultarlo ya, sin esperar al paso de niños
                        int((normalize_rating(result.get('content_rating')) or '') in config.expand_adult_ratings(config.ADULT_RATINGS)),
                        ext.get('tmdb_collection_id'),
                        ext.get('tmdb_collection_name'),
                        coll_poster or ext.get('tmdb_collection_poster'),
                        ext.get('tmdb_director'),
                        ext.get('tmdb_cast'),
                        ext.get('tmdb_studio'),
                        ext.get('tmdb_keywords'),
                        ext.get('tmdb_vote_average'),
                        ext.get('tmdb_country'),
                        ext.get('tmdb_backdrop'),
                        ext.get('tmdb_title_original'),
                        ext.get('tmdb_title_en'),
                        ext.get('tmdb_alt_titles'),
                        ext.get('tmdb_tagline'),
                        video_path
                    ))
                    conn.commit()
                    found += 1

                processed += 1

                if processed % 5 == 0 or processed == len(videos):
                    percent = int((processed / max(1, len(videos))) * 45)
                    state.RESCAN_STATUS["processed"] = processed
                    state.RESCAN_STATUS["percent"] = percent
                    state.RESCAN_STATUS["message"] = f"Auto-tag {processed}/{len(videos)} ({percent}%) - {posters_downloaded} posters serie"

            except Exception as e:
                print(f"Error procesando {video_path}: {e}")
                continue
        
        # FASE 2: Actualizar Ratings
        cols_media = {r[1] for r in c.execute("PRAGMA table_info(media)").fetchall()}
        lock_filter = " AND COALESCE(metadata_locked, 0) = 0" if "metadata_locked" in cols_media else ""
        c.execute(f"SELECT rel_path, tmdb_id, folder_type, tmdb_title FROM media WHERE tmdb_id IS NOT NULL AND tmdb_id > 0 AND (tmdb_rating IS NULL OR tmdb_rating = '') AND media_type = 'video'{lock_filter}")
        rating_videos = c.fetchall()
        updated_ratings = 0
        if rating_videos:
            from services.video_tagger import normalize_rating as _norm_r
            for i, video in enumerate(rating_videos):
                if _maintenance_cancelled():
                    break
                try:
                    import time as _time; _time.sleep(0.05)
                    if (video[2] or 'movie') == 'movie':
                        from services.video_tagger import get_movie_details; res = get_movie_details(video[1])
                    else:
                        from services.video_tagger import get_tv_details; res = get_tv_details(video[1])
                        
                    if res and res.get('content_rating'):
                        rating = _norm_r(res.get('content_rating')) or res.get('content_rating')
                        import config
                        adult_ratings = getattr(config, 'ADULT_RATINGS', [])
                        is_adult = 1 if rating in adult_ratings else 0
                        c.execute('UPDATE media SET tmdb_rating = ?, is_adult = ? WHERE rel_path = ?', (rating, is_adult, video[0]))
                        conn.commit()
                        updated_ratings += 1
                        
                    if i % 3 == 0 or i == len(rating_videos) - 1:
                        pct = 45 + int(((i + 1) / len(rating_videos)) * 10)
                        state.RESCAN_STATUS["percent"] = pct
                        state.RESCAN_STATUS["message"] = f"Clasificando: {i+1}/{len(rating_videos)} ({pct}%)"
                except Exception:
                    pass

        # FASE 2.5: Enriquecer Sagas, Directores, Reparto, Estudio, Keywords y Puntuación (v5.0.2)
        enriched_extended_count = 0
        if pending_extended:
            from services.video_tagger import get_movie_details, get_tv_details, extract_extended_tmdb_fields, tmdb_group_filter
            total_ext = len(pending_extended)
            for idx_e, erow in enumerate(pending_extended, 1):
                if _maintenance_cancelled():
                    break
                try:
                    import time as _time; _time.sleep(0.06)
                    e_tmdb_id = erow[0]
                    e_type = erow[1] or 'movie'
                    is_tv = e_type in ('series', 'anime', 'tv')
                    details = get_tv_details(e_tmdb_id) if is_tv else get_movie_details(e_tmdb_id)
                    if details:
                        ext = extract_extended_tmdb_fields(details, 'tv' if is_tv else 'movie')
                        coll_poster = None
                        if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
                            coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
                            if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                                download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
                            coll_poster = coll_file
                        c.execute(f'''
                            UPDATE media SET
                                tmdb_collection_id = COALESCE(?, tmdb_collection_id),
                                tmdb_collection_name = COALESCE(?, tmdb_collection_name),
                                tmdb_collection_poster = COALESCE(?, tmdb_collection_poster),
                                tmdb_director = COALESCE(?, tmdb_director),
                                tmdb_cast = COALESCE(?, tmdb_cast),
                                tmdb_studio = COALESCE(?, tmdb_studio),
                                tmdb_keywords = COALESCE(?, tmdb_keywords),
                                tmdb_vote_average = COALESCE(?, tmdb_vote_average),
                                tmdb_country = COALESCE(?, tmdb_country),
                                tmdb_backdrop = COALESCE(?, tmdb_backdrop)
                            WHERE tmdb_id = ? AND media_type = 'video' {tmdb_group_filter(e_type)}
                        ''', (
                            ext.get('tmdb_collection_id'),
                            ext.get('tmdb_collection_name'),
                            coll_poster or ext.get('tmdb_collection_poster'),
                            ext.get('tmdb_director'),
                            ext.get('tmdb_cast'),
                            ext.get('tmdb_studio'),
                            ext.get('tmdb_keywords'),
                            ext.get('tmdb_vote_average'),
                            ext.get('tmdb_country'),
                            ext.get('tmdb_backdrop'),
                            e_tmdb_id
                        ))
                        conn.commit()
                        enriched_extended_count += 1
                    pct = 55 + int((idx_e / max(1, total_ext)) * 20)
                    state.RESCAN_STATUS["processed"] = idx_e
                    state.RESCAN_STATUS["total"] = total_ext
                    state.RESCAN_STATUS["percent"] = pct
                    state.RESCAN_STATUS["message"] = f"Sagas y Reparto TMDB: {idx_e}/{total_ext} ({pct}%)"
                except Exception as e:
                    print(f"Error enriqueciendo extendido {erow}: {e}")

        conn.close()

        # FASE 3: Extracción incremental de subtítulos embebidos (.srt estilo subti.py)
        subtitles_extracted = 0
        videos_with_new_subs = 0
        if subtitle_candidates:
            state.RESCAN_STATUS["stage"] = "subtitles"
            state.RESCAN_STATUS["total"] = len(subtitle_candidates)
            for idx_s, full_vpath in enumerate(subtitle_candidates, 1):
                if _maintenance_cancelled():
                    break
                try:
                    pct = 75 + int((idx_s / len(subtitle_candidates)) * 25)
                    state.RESCAN_STATUS["processed"] = idx_s
                    state.RESCAN_STATUS["percent"] = min(99, pct)
                    state.RESCAN_STATUS["message"] = (
                        f"Subtítulos SRT: {idx_s}/{len(subtitle_candidates)} "
                        f"({subtitles_extracted} extraídos) · {os.path.basename(full_vpath)[:35]}"
                    )
                    created_count = extract_embedded_subtitles_for_video(full_vpath)
                    if created_count > 0:
                        subtitles_extracted += created_count
                        videos_with_new_subs += 1
                except Exception as e:
                    print(f"[Subti] Error en Fase 3 ({full_vpath}): {e}")

        elapsed = time.time() - state.RESCAN_STATUS.get("start_time", time.time())
        state.RESCAN_STATUS["active"] = False
        BIB_CACHE_BY_OWNER.clear()
        state.RESCAN_STATUS["stage"] = "done"
        state.RESCAN_STATUS["percent"] = 100
        state.RESCAN_STATUS["message"] = (
            f"Auto-tag completado en {elapsed:.1f}s - {posters_downloaded} posters, "
            f"{updated_ratings} clasificaciones y {subtitles_extracted} subtítulos .srt extraídos"
        )
        
        return ({
            'message': (
                f'Procesados {processed} videos TMDB, {posters_downloaded} posters descargados, '
                f'{updated_ratings} clasificaciones actualizadas y {subtitles_extracted} subtítulos .srt extraídos '
                f'({videos_with_new_subs} videos)'
            ),
            'found': found + enriched_extended_count,
            'processed': processed + enriched_extended_count,
            'enriched_extended': enriched_extended_count,
            'series_posters': posters_downloaded,
            'ratings_updated': updated_ratings,
            'subtitles_extracted': subtitles_extracted,
            'videos_with_new_subs': videos_with_new_subs
        })
        
    except Exception as e:
        try:
            conn.close()
        except Exception:
            pass
        state.RESCAN_STATUS["active"] = False
        state.RESCAN_STATUS["stage"] = "error"
        print(f"Error en auto_tag_library_videos: {e}")
        return {'error': str(e)}


@api_bp.route('/api/admin/repair_kid_classifications', methods=['POST'])
def repair_kid_classifications():
    """Normaliza clasificaciones existentes, lee .nfo locales y rellena ratings/géneros/keywords desde TMDB agrupando por tmdb_id único."""
    data = request.get_json(silent=True) or {}
    if not _is_request_superadmin(data):
        return jsonify({'ok': False, 'error': 'Solo el administrador puede hacer esto'}), 403
    if _library_task_running():
        return jsonify({'ok': False, 'error': 'Ya hay un proceso de biblioteca en marcha'}), 409
    result = _kid_ratings_job()
    return jsonify(result), (200 if result.get('ok') else 500)


def _kid_ratings_job():
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from services.video_tagger import (
        normalize_rating,
        is_kid_safe_video,
        get_movie_details,
        get_tv_details,
        extract_extended_tmdb_fields,
    )
    from services.nfo_reader import parse_video_nfo_and_artwork

    state.RESCAN_STATUS = {
        "active": True,
        "stage": "kid_classify",
        "current_file": "",
        "processed": 0,
        "total": 0,
        "percent": 5,
        "message": "Normalizando clasificaciones existentes...",
        "start_time": time.time(),
    }

    conn = get_db()
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
        adult_ratings = set(getattr(config, 'ADULT_RATINGS', ['18', '18+']) or ['18', '18+'])
        has_lock = "metadata_locked" in cols
        has_kw = "tmdb_keywords" in cols

        # Pasada 1: Normalizar tmdb_rating existentes en SQLite
        normalized_count = 0
        lock_expr = "COALESCE(metadata_locked, 0) AS metadata_locked" if has_lock else "0 AS metadata_locked"
        existing_rows = conn.execute(
            f"SELECT id, tmdb_rating, {lock_expr} FROM media WHERE media_type = 'video' AND tmdb_rating IS NOT NULL AND TRIM(tmdb_rating) != ''"
        ).fetchall()
        for r in existing_rows:
            norm = normalize_rating(r['tmdb_rating'])
            if norm != r['tmdb_rating']:
                conn.execute("UPDATE media SET tmdb_rating = ? WHERE id = ?", (norm, r['id']))
                normalized_count += 1
            if (not bool(r['metadata_locked'])) and norm and (norm in adult_ratings):
                conn.execute("UPDATE media SET is_adult = 1 WHERE id = ? AND COALESCE(is_adult, 0) = 0", (r['id'],))
        conn.commit()

        # Pasada 2: Leer .nfo locales cuando falte tmdb_rating (solo dentro del DOWNLOAD_FOLDER activo)
        nfo_updated = 0
        dl_root = str(getattr(config, 'DOWNLOAD_FOLDER', '') or '').strip()
        if dl_root and os.path.isdir(dl_root):
            lock_where = " AND COALESCE(metadata_locked, 0) = 0" if has_lock else ""
            missing_nfo_rows = conn.execute(
                f"SELECT id, rel_path, tmdb_rating, tmdb_genres FROM media WHERE media_type = 'video' AND (tmdb_rating IS NULL OR tmdb_rating = ''){lock_where}"
            ).fetchall()
            for r in missing_nfo_rows:
                rel_p = str(r['rel_path'] or '').replace('\\', '/').lstrip('/')
                if not rel_p:
                    continue
                full_p = os.path.join(dl_root, rel_p.replace('/', os.sep))
                if not os.path.isfile(full_p):
                    continue
                try:
                    nfo = parse_video_nfo_and_artwork(full_p, None) or {}
                except Exception:
                    nfo = {}
                n_rating = normalize_rating(nfo.get('tmdb_rating'))
                n_genres = str(nfo.get('tmdb_genres') or '').strip()
                if n_rating or n_genres:
                    conn.execute(
                        "UPDATE media SET tmdb_rating = COALESCE(NULLIF(tmdb_rating, ''), ?), tmdb_genres = COALESCE(NULLIF(tmdb_genres, ''), ?) WHERE id = ?",
                        (n_rating, n_genres or None, r['id']),
                    )
                    if n_rating and n_rating in adult_ratings:
                        conn.execute("UPDATE media SET is_adult = 1 WHERE id = ? AND COALESCE(is_adult, 0) = 0", (r['id'],))
                    nfo_updated += 1
            conn.commit()

        # Pasada 3: Relleno paralelo desde TMDB agrupando por (folder_type, tmdb_id) único
        kw_cond = " OR tmdb_keywords IS NULL OR tmdb_keywords = ''" if has_kw else ""
        pending_rows = conn.execute(
            f"""
            SELECT id, tmdb_id, COALESCE(folder_type, 'movie') AS folder_type, {lock_expr}
            FROM media
            WHERE media_type = 'video'
              AND tmdb_id IS NOT NULL AND tmdb_id > 0
              AND (tmdb_rating IS NULL OR tmdb_rating = '' OR tmdb_rating = 'PG'
                   OR tmdb_genres IS NULL OR tmdb_genres = ''{kw_cond})
            """
        ).fetchall()

        unique_groups = {}
        for r in pending_rows:
            ftype = str(r['folder_type'] or 'movie').strip().lower()
            norm_kind = 'tv' if ftype in ('series', 'anime', 'tv') else 'movie'
            tid = int(r['tmdb_id'])
            gkey = (norm_kind, tid)
            unique_groups.setdefault(gkey, []).append((r['id'], bool(r['metadata_locked'])))

        def _fetch_tmdb_group(gkey):
            kind, tid = gkey
            # No probar el otro tipo: el mismo número en TMDB es otro título distinto
            details = get_tv_details(tid) if kind == 'tv' else get_movie_details(tid)
            if not details:
                return gkey, None
            ext = extract_extended_tmdb_fields(details, kind)
            raw_genres = [g.get('name', '') for g in (details.get('genres') or []) if isinstance(g, dict) and g.get('name')]
            norm_rating = normalize_rating(details.get('content_rating'))
            return gkey, {
                'rating': norm_rating,
                'genres': ', '.join(raw_genres) if raw_genres else None,
                'keywords': ext.get('tmdb_keywords') or None,
                'is_adult_hint': bool(ext.get('is_adult_hint')),
            }

        tmdb_updated = 0
        total_groups = len(unique_groups)
        state.RESCAN_STATUS["total"] = total_groups
        if total_groups > 0:
            state.RESCAN_STATUS["message"] = f"Consultando TMDB para {total_groups} títulos únicos..."
            state.RESCAN_STATUS["percent"] = 15
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {executor.submit(_fetch_tmdb_group, gk): gk for gk in unique_groups}
                for done_idx, fut in enumerate(as_completed(futures), start=1):
                    if _maintenance_cancelled():
                        executor.shutdown(wait=False, cancel_futures=True)
                        break
                    try:
                        gkey, info = fut.result()
                    except Exception:
                        gkey, info = futures[fut], None
                    if info:
                        for mid, locked in unique_groups[gkey]:
                            # Antes la 'B' mexicana (12+) se guardaba como 'PG': se vuelve a preguntar a TMDB
                            if info['rating'] and not locked:
                                conn.execute("UPDATE media SET tmdb_rating = ? WHERE id = ? AND tmdb_rating = 'PG'", (info['rating'], mid))
                            if has_kw:
                                conn.execute(
                                    """
                                    UPDATE media SET
                                        tmdb_rating = COALESCE(NULLIF(tmdb_rating, ''), ?),
                                        tmdb_genres = COALESCE(NULLIF(tmdb_genres, ''), ?),
                                        tmdb_keywords = COALESCE(NULLIF(tmdb_keywords, ''), ?)
                                    WHERE id = ?
                                    """,
                                    (info['rating'], info['genres'], info['keywords'], mid),
                                )
                            else:
                                conn.execute(
                                    """
                                    UPDATE media SET
                                        tmdb_rating = COALESCE(NULLIF(tmdb_rating, ''), ?),
                                        tmdb_genres = COALESCE(NULLIF(tmdb_genres, ''), ?)
                                    WHERE id = ?
                                    """,
                                    (info['rating'], info['genres'], mid),
                                )
                            is_ad = (not locked) and ((info['rating'] and info['rating'] in adult_ratings) or info['is_adult_hint'])
                            if is_ad:
                                conn.execute("UPDATE media SET is_adult = 1 WHERE id = ? AND COALESCE(is_adult, 0) = 0", (mid,))
                            tmdb_updated += 1
                        conn.commit()
                    pct = 15 + int((done_idx / total_groups) * 80)
                    state.RESCAN_STATUS["processed"] = done_idx
                    state.RESCAN_STATUS["percent"] = pct
                    state.RESCAN_STATUS["message"] = f"Clasificando Modo Niños: {done_idx}/{total_groups} ({pct}%)"

        # Pasada 4: Resumen y limpieza de caché
        kw_sel = "tmdb_keywords" if has_kw else "NULL AS tmdb_keywords"
        all_videos = conn.execute(
            f"SELECT id, rel_path, tmdb_id, tmdb_rating, tmdb_genres, genre, is_adult, {kw_sel} FROM media WHERE media_type = 'video' AND COALESCE(is_hidden, 0) = 0"
        ).fetchall()
        total_videos = len(all_videos)
        kid_safe_count = sum(1 for row in all_videos if is_kid_safe_video(row))

        _clear_library_caches()
        state.RESCAN_STATUS["active"] = False
        state.RESCAN_STATUS["stage"] = "done"
        state.RESCAN_STATUS["percent"] = 100
        state.RESCAN_STATUS["message"] = f"Modo Niños clasificado: {kid_safe_count}/{total_videos} aptos"
        return ({
            'ok': True,
            'normalized': normalized_count,
            'nfo_updated': nfo_updated,
            'tmdb_updated': tmdb_updated,
            'kid_safe_videos': kid_safe_count,
            'total_videos': total_videos,
        })
    except Exception as exc:
        state.RESCAN_STATUS["active"] = False
        state.RESCAN_STATUS["stage"] = "error"
        return {'ok': False, 'error': str(exc)}
    finally:
        conn.close()


MAINTENANCE_TASKS = ('sync', 'video', 'kids', 'music', 'covers')
_MAINTENANCE_LOCK = threading.Lock()


def _run_maintenance_task(task, write_files, enrich=True):
    """Ejecuta un paso y devuelve (salió bien, resumen para la persona)."""
    if task == 'sync':
        _rescan_job(enrich=enrich)
        st = state.RESCAN_STATUS
        return st.get('stage') != 'error', st.get('message') or 'Biblioteca sincronizada'
    if task == 'video':
        r = _video_tag_job()
        if r.get('error'):
            return False, r['error']
        if not r.get('processed') and not r.get('subtitles_extracted') and not r.get('ratings_updated'):
            return True, 'Todo estaba completo'
        return True, f"{r.get('found', 0)} títulos completados · {r.get('ratings_updated', 0)} clasificaciones · {r.get('subtitles_extracted', 0)} subtítulos"
    if task == 'kids':
        r = _kid_ratings_job()
        return (True, f"{r['kid_safe_videos']} de {r['total_videos']} videos aptos para niños") if r.get('ok') else (False, r.get('error') or 'Error')
    mode = 'missing_and_junk' if task == 'music' else 'repair_covers'
    _reset_genre_status(mode, False)
    _run_genre_tag_worker(mode, write_files, False)
    st = state.GENRE_TAG_STATUS
    if str(st.get('message') or '').startswith('Error'):
        return False, st['message']
    noun = 'canciones corregidas' if task == 'music' else 'portadas añadidas'
    failed = st.get('files_failed') or 0
    return True, f"{st.get('files_updated', 0)} {noun}" + (f' · {failed} sin resultado' if failed else '')


def _maintenance_worker(tasks, write_files):
    job = state.MAINTENANCE
    try:
        for index, task in enumerate(tasks):
            if job.get('cancel_requested'):
                break
            job.update(task=task, index=index)
            try:
                ok, summary = _run_maintenance_task(task, write_files, enrich='video' not in tasks)
            except Exception as exc:
                print(f'[Mantenimiento] {task}: {exc}')
                ok, summary = False, str(exc)
            stopped = bool(job.get('cancel_requested'))
            job['results'] = {**job['results'], task: {'ok': ok, 'stopped': stopped, 'summary': summary, 'at': time.time()}}
            if ok and not stopped:
                done = dict(_load_runtime_config().get('maintenance_last') or {})
                done[task] = time.time()
                _save_runtime_config('maintenance_last', done)
        _clear_library_caches()
    finally:
        job.update(active=False, task='')


@api_bp.route('/api/maintenance/run', methods=['POST'])
def maintenance_run():
    """Pone al día la biblioteca en segundo plano, un paso detrás de otro."""
    data = request.get_json(silent=True) or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    wanted = data.get('tasks')
    tasks = [t for t in MAINTENANCE_TASKS if isinstance(wanted, list) and t in wanted]
    if not tasks:
        return jsonify({'error': 'Elige al menos una tarea'}), 400
    with _MAINTENANCE_LOCK:
        if _library_task_running():
            return jsonify({'error': 'Ya hay un proceso de biblioteca en marcha. Espera a que termine o detenlo.'}), 409
        state.MAINTENANCE.update(active=True, cancel_requested=False, tasks=tasks, index=0, task=tasks[0], results={})
    threading.Thread(target=_maintenance_worker, args=(tasks, bool(data.get('write_files', True))), daemon=True).start()
    return jsonify({'ok': True})


@api_bp.route('/api/maintenance/stop', methods=['POST'])
def maintenance_stop():
    admin_err = _admin_error(request.get_json(silent=True) or {})
    if admin_err:
        return admin_err
    if state.MAINTENANCE.get('active'):
        state.MAINTENANCE['cancel_requested'] = True
        if state.GENRE_TAG_STATUS.get('active'):
            state.GENRE_TAG_STATUS['cancel_requested'] = True
    return jsonify({'ok': True})


@api_bp.route('/api/maintenance/status', methods=['GET'])
def maintenance_status():
    admin_err = _admin_error()
    if admin_err:
        return admin_err
    job = dict(state.MAINTENANCE)
    if job.get('active') and job.get('task') in ('music', 'covers'):
        st = state.GENRE_TAG_STATUS
        job['percent'] = st.get('percent') or 0
        job['detail'] = f"{st.get('processed_artists') or 0}/{st.get('total_artists') or 0} · {st.get('current_artist') or st.get('message') or ''}"
    elif job.get('active'):
        job['percent'] = state.RESCAN_STATUS.get('percent') or 0
        job['detail'] = state.RESCAN_STATUS.get('message') or ''
    job['other_task'] = '' if job.get('active') else _library_task_running()
    job['last'] = _load_runtime_config().get('maintenance_last') or {}
    if request.args.get('pending') == '1':
        conn = get_db()
        try:
            def count(where):
                return conn.execute(f'SELECT COUNT(*) FROM media WHERE {where}').fetchone()[0]
            job['pending'] = {
                'video': count("media_type = 'video' AND COALESCE(metadata_locked, 0) = 0 AND (tmdb_title IS NULL OR tmdb_title = '')"),
                'kids': count("media_type = 'video' AND tmdb_id > 0 AND (tmdb_rating IS NULL OR tmdb_rating = '')"),
                'music': count("media_type = 'audio' AND (genre IS NULL OR TRIM(genre) = '' OR LOWER(TRIM(genre)) IN ('otros', 'unknown', 'desconocido', 'other', 'music'))"),
            }
        finally:
            conn.close()
    return jsonify(job)


@api_bp.route('/api/update_video_ratings', methods=['POST'])
def update_video_ratings():
    """
    Actualiza SOLO los ratings/certificaciones de videos que YA tienen metadata.
    No descarga posters ni actualiza otros campos.
    """
    data = request.json or {}
    
    import config
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err
    
    from services.database import get_db
    from services.video_tagger import get_movie_details, get_tv_details
    
    conn = get_db()
    c = conn.cursor()
    
    # Obtener videos que tienen tmdb_id pero pueden no tener rating
    c.execute('''
        SELECT rel_path, tmdb_id, folder_type, tmdb_title
        FROM media
        WHERE tmdb_id IS NOT NULL AND tmdb_id > 0
        AND (tmdb_rating IS NULL OR tmdb_rating = '')
        AND media_type = 'video'
        AND COALESCE(metadata_locked, 0) = 0
        LIMIT 200
    ''')
    
    videos = c.fetchall()
    
    if not videos:
        conn.close()
        return jsonify({'message': 'No hay videos sin rating para actualizar', 'updated': 0}), 200
    
    updated = 0
    errors = []
    
    for video in videos:
        try:
            video_path = video['rel_path']
            tmdb_id = video['tmdb_id']
            folder_type = video['folder_type']
            
            # Determinar si es película o serie
            is_movie = (folder_type or 'movie') == 'movie'
            
            # Obtener detalles de TMDB
            if is_movie:
                result = get_movie_details(tmdb_id)
            else:
                result = get_tv_details(tmdb_id)
            
            if result:
                rating = result.get('content_rating')
                
                if rating:
                    # Actualizar rating y flag adulto
                    import config
                    adult_ratings = config.expand_adult_ratings(config.ADULT_RATINGS)
                    is_adult = 1 if rating in adult_ratings else 0
                    c.execute('''
                        UPDATE media SET tmdb_rating = ?, is_adult = ? WHERE rel_path = ?
                    ''', (rating, is_adult, video_path))
                    conn.commit()
                    updated += 1
                    print(f"✅ Rating actualizado: {video['tmdb_title'] or 'Unknown'} -> {rating} (Adult: {bool(is_adult)})")
                else:
                    print(f"⚠️ No hay rating para: {video['tmdb_title'] or 'Unknown'}")
            else:
                errors.append(f"No se pudo obtener detalles de TMDB para {tmdb_id}")
                
        except Exception as e:
            errors.append(f"Error procesando {video_path}: {str(e)}")
            print(f"❌ Error: {e}")
            continue
    
    conn.close()
    
    return jsonify({
        'message': f'Ratings actualizados: {updated} videos',
        'updated': updated,
        'total': len(videos),
        'errors': errors if errors else None
    })


@api_bp.route('/api/enrich_video_metadata', methods=['POST'])
def enrich_video_metadata():
    """
    Rellena colecciones, directores, reparto, estudio, keywords, score TMDb
    para videos que YA tienen tmdb_id asignado.
    Agrupa por tmdb_id único para no hacer llamadas repetidas a TMDb.
    """
    data = request.json or {}
    admin_err = _admin_error(data)
    if admin_err:
        return admin_err

    def _worker():
        from services.database import get_db
        from services.video_tagger import get_movie_details, get_tv_details, extract_extended_tmdb_fields, download_poster, tmdb_group_filter
        import config

        conn = get_db()
        c = conn.cursor()
        c.execute('''
            SELECT DISTINCT tmdb_id, folder_type
            FROM media
            WHERE tmdb_id IS NOT NULL AND tmdb_id > 0
              AND (tmdb_director IS NULL AND tmdb_cast IS NULL AND (tmdb_vote_average IS NULL OR tmdb_vote_average = 0))
              AND media_type = 'video'
              AND COALESCE(metadata_locked, 0) = 0
        ''')
        unique_tmdb = c.fetchall()
        print(f"[Enrich] {len(unique_tmdb)} títulos TMDB únicos por enriquecer...")

        updated_count = 0
        for item in unique_tmdb:
            tid = item['tmdb_id']
            ftype = item['folder_type'] or 'movie'
            try:
                time.sleep(0.12)
                details = get_movie_details(tid) if ftype == 'movie' else get_tv_details(tid)
                if not details:
                    continue
                ext = extract_extended_tmdb_fields(details, 'movie' if ftype == 'movie' else 'tv')
                coll_poster = None
                if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
                    coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
                    if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                        download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
                    coll_poster = coll_file

                c.execute(f'''
                    UPDATE media SET
                    tmdb_collection_id = ?,
                    tmdb_collection_name = ?,
                    tmdb_collection_poster = ?,
                    tmdb_director = ?,
                    tmdb_cast = ?,
                    tmdb_studio = ?,
                    tmdb_keywords = ?,
                    tmdb_vote_average = ?,
                    tmdb_country = ?,
                    tmdb_backdrop = ?
                    WHERE tmdb_id = ? AND media_type = 'video' {tmdb_group_filter(ftype)}
                ''', (
                    ext.get('tmdb_collection_id'),
                    ext.get('tmdb_collection_name'),
                    coll_poster or ext.get('tmdb_collection_poster'),
                    ext.get('tmdb_director'),
                    ext.get('tmdb_cast'),
                    ext.get('tmdb_studio'),
                    ext.get('tmdb_keywords'),
                    ext.get('tmdb_vote_average'),
                    ext.get('tmdb_country'),
                    ext.get('tmdb_backdrop'),
                    tid
                ))
                conn.commit()
                updated_count += 1
            except Exception as e:
                print(f"[Enrich] Error procesando tmdb_id {tid}: {e}")

        conn.close()
        global BIB_CACHE_BY_OWNER
        BIB_CACHE_BY_OWNER.clear()
        print(f"✅ [Enrich] Enriquecimiento finalizado. {updated_count} títulos actualizados.")

    threading.Thread(target=_worker, daemon=True).start()
    return jsonify({'ok': True, 'message': 'Enriquecimiento iniciado en segundo plano'})


def _pick_release_downloads(assets, plat=None, mach=None, html_url=None):
    """Selecciona enlaces de descarga por plataforma (Windows .exe y macOS .dmg Apple-Silicon/Intel)."""
    target_plat = (plat or sys.platform).lower()
    target_mach = (mach or '').lower()
    if not target_mach:
        import platform as _plat_mod
        target_mach = (_plat_mod.machine() or '').lower()

    win_installer = None
    win_exe = None
    mac_arm64 = None
    mac_x64 = None
    mac_any = None

    for asset in (assets or []):
        if not isinstance(asset, dict):
            continue
        name = (asset.get('name') or '').lower()
        url = asset.get('browser_download_url')
        if not url:
            continue
        if name.endswith('.exe'):
            if 'installer' in name and not win_installer:
                win_installer = url
            elif not win_exe:
                win_exe = url
        elif name.endswith('.dmg'):
            if not mac_any:
                mac_any = url
            if ('apple-silicon' in name or 'arm64' in name or 'aarch64' in name) and not mac_arm64:
                mac_arm64 = url
            elif ('intel' in name or 'amd64' in name or 'x86_64' in name or 'x64' in name) and not mac_x64:
                mac_x64 = url

    downloads = {
        'windows': win_installer or win_exe,
        'macos_arm64': mac_arm64 or mac_any,
        'macos_x64': mac_x64 or mac_any,
    }
    if target_plat == 'win32':
        selected = downloads['windows']
    elif target_plat == 'darwin':
        selected = downloads['macos_arm64'] if target_mach in ('arm64', 'aarch64') else downloads['macos_x64']
    else:
        selected = html_url
    return selected or html_url, downloads


@api_bp.route('/api/check_update', methods=['GET'])
def check_update():
    """
    Consulta GitHub Releases para verificar si hay nueva versión
    """
    try:
        import config
        import requests
        import re
        import platform as _plat_mod

        def parse_version(raw):
            """Parse versions like v4.87, 4.87-beta, 4.87.1 into comparable tuple."""
            value = str(raw or '').strip().lower()
            value = re.sub(r'^[v\s]+', '', value)
            nums = [int(n) for n in re.findall(r'\d+', value)]
            nums = (nums + [0, 0, 0])[:3]
            return tuple(nums)
        
        repo = config.GITHUB_REPO
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        current_version_raw = (request.args.get('current_version') or '').strip()
        
        response = requests.get(api_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            # Extraer versión del tag
            tag_name_raw = data.get('tag_name', 'v0.0')
            tag_name = str(tag_name_raw).replace('v', '')
            latest_tuple = parse_version(tag_name_raw)
            current_tuple = parse_version(current_version_raw) if current_version_raw else None
            has_update = True if current_tuple is None else (latest_tuple > current_tuple)
            
            assets = data.get('assets', [])
            mach = (_plat_mod.machine() or '').lower()
            download_url, downloads = _pick_release_downloads(
                assets, plat=sys.platform, mach=mach, html_url=data.get('html_url')
            )
            
            return jsonify({
                'has_update': has_update,
                'version': tag_name,
                'current_version': current_version_raw,
                'platform': sys.platform,
                'arch': mach,
                'download_url': download_url,
                'downloads': downloads,
                'release_notes': data.get('body', ''),
                'repo': repo
            })
        elif response.status_code == 404:
            return jsonify({'has_update': False, 'message': 'No releases found'})
        else:
            return jsonify({'has_update': False, 'error': f'GitHub API error: {response.status_code}'})
            
    except Exception as e:
        print(f"Error check_update: {e}")
        return jsonify({'has_update': False, 'error': str(e)})


# ═══════════════════════════════════════════════════
# HELPERS DE AUTENTICACIÓN
# ═══════════════════════════════════════════════════

def require_admin(f):
    """Decorator que requiere sesión de administrador (ver _admin_error)."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        try:
            admin_err = _admin_error(request.get_json(silent=True))
            if admin_err:
                return admin_err
            return f(*args, **kwargs)
        except Exception as e:
            import traceback
            traceback.print_exc()
            return jsonify({'error': str(e)}), 500
    return wrapper


# ═══════════════════════════════════════════════════
# SISTEMA DE AUTENTICACIÓN LOCAL (Plex-Style)
# ═══════════════════════════════════════════════════

def _public_profile_id(email):
    """Identificador de perfil para la pantalla de inicio: sirve para entrar, pero no revela el correo."""
    from services.auth import JWT_SECRET
    digest = hmac.new(str(JWT_SECRET).encode(), str(email or '').strip().lower().encode(), hashlib.sha256)
    return f"perfil-{digest.hexdigest()[:20]}"


@api_bp.route('/api/auth/users', methods=['GET'])
def auth_list_users():
    """
    Lista usuarios para la pantalla '¿Quién está viendo?'. Quien no ha iniciado sesión recibe solo
    nombre y avatar; en `email` va un identificador que /api/auth/login acepta en su lugar.
    """
    full = _require_authenticated_or_local()[0]
    has_admin = False
    conn = get_db()
    c = conn.cursor()
    c.execute("PRAGMA table_info(users)")
    cols = [r[1] for r in c.fetchall()]
    sel_cols = ['email', 'username', 'avatar_url', 'is_superadmin', 'pin_hash']
    if 'role' in cols: sel_cols.append('role')
    if 'trial_expires_at' in cols: sel_cols.append('trial_expires_at')
    if 'theme_color' in cols: sel_cols.append('theme_color')
    c.execute(f"SELECT {', '.join(sel_cols)} FROM users ORDER BY created_at")
    users = []
    now = time.time()
    for row in c.fetchall():
        trial_exp = row['trial_expires_at'] if 'trial_expires_at' in cols else None
        role_val = row['role'] if 'role' in cols and row['role'] else ('admin' if row['is_superadmin'] else 'user')
        has_admin = has_admin or bool(row['is_superadmin'])
        if not full:
            users.append({
                'email': _public_profile_id(row['email']),
                'username': row['username'] or 'Usuario',
                'avatar_url': row['avatar_url'],
                'theme_color': (row['theme_color'] if 'theme_color' in cols else None),
                'is_expired': bool(trial_exp and now > trial_exp),
            })
            continue
        users.append({
            'email': row['email'],
            'username': row['username'] or 'Usuario',
            'avatar_url': row['avatar_url'],
            'theme_color': (row['theme_color'] if 'theme_color' in cols else None),
            'is_superadmin': bool(row['is_superadmin']),
            'role': role_val,
            'trial_expires_at': trial_exp,
            'is_expired': bool(trial_exp and now > trial_exp),
            'has_password': bool(row['pin_hash'])
        })
    conn.close()
    return jsonify({'users': users, 'has_admin': has_admin})

@api_bp.route('/api/admin/users', methods=['GET'])
@require_admin
def admin_list_users():
    """Lista todos los usuarios (para panel de admin)."""
    try:
        conn = get_db()
        c = conn.cursor()
        # Ver qué columnas existen
        c.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in c.fetchall()]
        print('[ADMIN] Columns in users table:', columns)

        # Construir query dinámicamente
        base_cols = ['email', 'username', 'avatar_url', 'is_superadmin', 'created_at']
        if 'is_kid_mode' in columns:
            base_cols.append('is_kid_mode')
        if 'role' in columns:
            base_cols.append('role')
        if 'trial_expires_at' in columns:
            base_cols.append('trial_expires_at')
        if 'id' in columns:
            base_cols.insert(0, 'id')
        
        query = f"SELECT {', '.join(base_cols)} FROM users ORDER BY created_at"
        print(f'[ADMIN] Query: {query}')
        c.execute(query)

        users = []
        now = time.time()
        with_two_factor = two_factor.enabled_accounts()
        for row in c.fetchall():
            trial_exp = row['trial_expires_at'] if 'trial_expires_at' in columns else None
            role_val = row['role'] if 'role' in columns and row['role'] else ('admin' if row['is_superadmin'] else 'user')
            user_data = {
                'email': row['email'],
                'username': row['username'] or 'Usuario',
                'avatar_url': row['avatar_url'],
                'is_superadmin': bool(row['is_superadmin']),
                'role': role_val,
                'created_at': row['created_at'],
                'is_kid_mode': bool(row['is_kid_mode']) if 'is_kid_mode' in columns else False,
                'trial_expires_at': trial_exp,
                'is_expired': bool(trial_exp and now > trial_exp),
                'two_factor': str(row['email']).lower() in with_two_factor
            }
            if 'id' in columns:
                user_data['id'] = row['id']
            users.append(user_data)
        conn.close()
        return jsonify({'users': users})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/api/admin/users', methods=['POST'])
@require_admin
def admin_create_user():
    """Crear usuario directamente (solo admins)."""
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username:
        return jsonify({'error': 'Nombre requerido'}), 400
    valid, error_msg = validate_password_strength(password)
    if not valid:
        return jsonify({'error': error_msg}), 400
    
    conn = get_db()
    c = conn.cursor()
    
    safe_name = username.lower().replace(' ', '_')
    email = f"{safe_name}@kraken.local"
    
    c.execute("SELECT email FROM users WHERE email = ?", (email,))
    if c.fetchone():
        conn.close()
        return jsonify({'error': 'Este nombre de usuario ya está registrado'}), 409
    
    password_hash = hash_password(password)
    
    c.execute("""
        INSERT INTO users (email, username, avatar_url, is_superadmin, pin_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (email, username, None, 0, password_hash, time.time()))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()

    security_logger.info(f'USER CREATED: email={email} username={username}')
    return jsonify({'ok': True, 'email': email})

@api_bp.route('/api/admin/users/<email>', methods=['DELETE'])
@require_admin
def admin_delete_user(email):
    """Eliminar usuario por email."""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("SELECT is_superadmin FROM users WHERE email = ?", (email,))
    row = c.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Usuario no encontrado'}), 404
    
    if row['is_superadmin']:
        conn.close()
        return jsonify({'error': 'No se puede eliminar al admin'}), 403
    
    c.execute("DELETE FROM users WHERE email = ?", (email,))
    conn.commit()
    conn.close()
    two_factor.remove(email)
    try:
        delete_user_from_vault(email)
    except Exception as e:
        print(f"⚠️ Warning eliminando usuario de users_vault: {e}")

    state.revoke_user_email(email)
    em_low = email.lower().strip()
    target_sids = []
    with USERS_LOCK:
        for sid, u_data in ACTIVE_USERS.items():
            if (u_data.get('email') or '').lower().strip() == em_low:
                target_sids.append(sid)
    for sid in target_sids:
        state.enqueue_session_command(sid, {'action': 'auth_expired', 'reason': 'Tu cuenta fue eliminada por el administrador.'})
    with USERS_LOCK:
        _purge_user_sessions_unlocked(email=email)

    security_logger.info(f'USER DELETED: email={email}')
    return jsonify({'ok': True})

@api_bp.route('/api/admin/users/<email>/password', methods=['PUT'])
@require_admin
def admin_reset_password(email):
    """Resetear contraseña de usuario."""
    data = request.get_json() or {}
    new_password = data.get('password', '')

    valid, error_msg = validate_password_strength(new_password)
    if not valid:
        return jsonify({'error': error_msg}), 400
    
    conn = get_db()
    c = conn.cursor()
    password_hash = hash_password(new_password)
    c.execute("UPDATE users SET pin_hash = ? WHERE email = ?", (password_hash, email))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()
    security_logger.info(f'PASSWORD RESET: email={email}')
    return jsonify({'ok': True})


@api_bp.route('/api/admin/users/<email>/profile', methods=['PUT'])
@require_admin
def admin_update_user_profile(email):
    """Actualizar perfil de usuario (nombre/avatar) desde panel admin."""
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    avatar_url = (data.get('avatar_url') or '').strip()

    if not username and not avatar_url:
        return jsonify({'error': 'Nada para actualizar'}), 400

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT email, is_superadmin FROM users WHERE email = ?", (email,))
    target = c.fetchone()
    if not target:
        conn.close()
        return jsonify({'error': 'Usuario no encontrado'}), 404

    fields = []
    values = []
    if username:
        fields.append("username = ?")
        values.append(username)
    if avatar_url:
        fields.append("avatar_url = ?")
        values.append(avatar_url)

    values.append(email)
    query = f"UPDATE users SET {', '.join(fields)} WHERE email = ?"
    c.execute(query, tuple(values))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()

    with USERS_LOCK:
        for sid, u_data in ACTIVE_USERS.items():
            if (u_data.get('email') or '').lower() == email.lower():
                if username:
                    u_data['name'] = username
                    u_data['initial'] = username[0].upper()
                if avatar_url:
                    u_data['avatar'] = avatar_url

    security_logger.info(
        f'USER PROFILE UPDATED BY ADMIN: email={email} '
        f'updated_username={bool(username)} updated_avatar={bool(avatar_url)}'
    )
    return jsonify({'ok': True, 'username': username, 'avatar_url': avatar_url})


@api_bp.route('/api/admin/users/<email>/kidmode', methods=['PUT'])
@require_admin
def admin_toggle_kid_mode(email):
    """Activar/desactivar modo niños para un usuario."""
    data = request.get_json() or {}
    is_kid_mode = data.get('is_kid_mode', False)
    
    conn = get_db()
    c = conn.cursor()
    
    # Verificar que el usuario existe
    c.execute("SELECT email FROM users WHERE email = ?", (email,))
    if not c.fetchone():
        conn.close()
        return jsonify({'error': 'Usuario no encontrado'}), 404
    
    # No permitir modo niños para el admin principal
    c.execute("SELECT is_superadmin FROM users WHERE email = ?", (email,))
    user = c.fetchone()
    if user and user['is_superadmin']:
        conn.close()
        return jsonify({'error': 'No se puede activar modo niños para el administrador'}), 400
    
    # Actualizar modo niños
    c.execute("UPDATE users SET is_kid_mode = ? WHERE email = ?", (1 if is_kid_mode else 0, email))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()
    try:
        BIB_CACHE_BY_OWNER.pop(email, None)
        BIB_CACHE_BY_OWNER.pop(f"{email}::kid", None)
        _clear_library_caches()
    except Exception:
        pass
    
    return jsonify({'ok': True, 'is_kid_mode': is_kid_mode})


@api_bp.route('/api/admin/users/<email>/role', methods=['PUT'])
@require_admin
def admin_update_user_role(email):
    """Actualizar rol de usuario (usuario permanente o beta con expiración)."""
    data = request.get_json() or {}
    action = data.get('action', '')
    new_role = 'user' if action == 'convert_permanent' else data.get('role', 'user')  # 'user' o 'beta'
    trial_hours = float(data.get('trial_hours', 0))
    if not trial_hours and data.get('trial_days'):
        trial_hours = float(data.get('trial_days')) * 24.0

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT email, is_superadmin, trial_expires_at FROM users WHERE email = ?", (email,))
    user = c.fetchone()
    if not user:
        conn.close()
        return jsonify({'error': 'Usuario no encontrado'}), 404

    if user['is_superadmin']:
        conn.close()
        return jsonify({'error': 'No se puede modificar el rol del superadministrador'}), 400

    trial_expires_at = None
    if new_role == 'beta':
        base_time = max(time.time(), user['trial_expires_at'] or time.time())
        trial_expires_at = base_time + (trial_hours * 3600 if trial_hours > 0 else 72 * 3600)
    elif new_role == 'user':
        trial_expires_at = None

    c.execute("UPDATE users SET role = ?, trial_expires_at = ? WHERE email = ?", (new_role, trial_expires_at, email))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()

    em_low = email.lower().strip()
    now = time.time()
    expired_sids = []
    with USERS_LOCK:
        for sid, u_data in ACTIVE_USERS.items():
            if (u_data.get('email') or '').lower().strip() == em_low:
                u_data['role'] = new_role
                u_data['trial_expires_at'] = trial_expires_at
                if trial_expires_at and now > trial_expires_at:
                    expired_sids.append(sid)
    for sid in expired_sids:
        state.enqueue_session_command(sid, {'action': 'auth_expired', 'reason': _BETA_EXPIRED_MSG})
    if expired_sids:
        with USERS_LOCK:
            _purge_user_sessions_unlocked(email=email)

    security_logger.info(f'USER ROLE UPDATED: email={email} role={new_role} trial_expires_at={trial_expires_at}')
    return jsonify({
        'ok': True,
        'role': new_role,
        'trial_expires_at': trial_expires_at
    })


# ========================================
# ADULT VAULT (Contenido Restringido)
# ========================================

@api_bp.route('/api/admin/adult/apply', methods=['POST'])
def adult_apply_ratings():
    """Aplica el flag is_adult a todos los videos con los ratings especificados."""
    import config
    admin_err = _admin_error()
    if admin_err:
        return admin_err
        
    data = request.get_json() or {}
    ratings = config.expand_adult_ratings(data.get('ratings'))
    
    # Guardar ratings en runtime_config.json para no alterar el paquete firmado (.app / .exe)
    _save_runtime_config('adult_ratings', ratings)
    config.ADULT_RATINGS = ratings
    
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        if not ratings:
            c.execute("UPDATE media SET is_adult = 0 WHERE tmdb_rating IS NOT NULL AND tmdb_rating != ''")
            updated = c.rowcount
            conn.commit()
            _clear_library_caches()
            return jsonify({'ok': True, 'updated': updated})
            
        c.execute("UPDATE media SET is_adult = 0 WHERE tmdb_rating IS NOT NULL AND tmdb_rating != ''")
        placeholders = ', '.join(['?'] * len(ratings))
        query = f"UPDATE media SET is_adult = 1 WHERE media_type = 'video' AND tmdb_rating IN ({placeholders})"
        c.execute(query, ratings)
        updated = c.rowcount
        conn.commit()
        _clear_library_caches()
        return jsonify({'ok': True, 'updated': updated})
    finally:
        if conn:
            conn.close()

@api_bp.route('/api/admin/adult/item', methods=['POST'])
def adult_toggle_item():
    """Marca o desmarca un ítem individual como adulto."""
    import config
    admin_err = _admin_error()
    if admin_err:
        return admin_err
        
    data = request.get_json() or {}
    path = data.get('path')
    is_adult = 1 if data.get('is_adult') else 0
    
    if not path:
        return jsonify({'error': 'Ruta requerida'}), 400
        
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE media SET is_adult = ? WHERE rel_path = ?", (is_adult, path))
    updated = c.rowcount
    conn.commit()
    conn.close()
    
    if updated > 0:
        global BIB_CACHE_BY_OWNER
        BIB_CACHE_BY_OWNER = {}
        
    return jsonify({'ok': True, 'updated': updated > 0})

@api_bp.route('/api/admin/adult/list', methods=['GET'])
def adult_list_items():
    """Lista todos los ítems marcados como adultos."""
    import config
    admin_err = _admin_error()
    if admin_err:
        return admin_err
    pin = request.headers.get('X-Master-Pin')
    pin_err = _master_pin_error(pin)
    if pin_err:
        return pin_err
        
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT rel_path, title, tmdb_rating FROM media WHERE is_adult = 1 ORDER BY title ASC")
    items = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return jsonify({'items': items})


@api_bp.route('/api/admin/invite', methods=['POST'])
@require_admin
def admin_create_invite():
    """Genera código de invitación con expiración configurable y soporte para cuentas Beta (persistente en DB)."""
    data = request.get_json() or {}
    duration_minutes = data.get('duration_minutes', 0)
    is_beta = bool(data.get('is_beta', False))
    trial_hours = float(data.get('trial_hours') or 0)
    if not trial_hours and data.get('trial_days'):
        trial_hours = float(data.get('trial_days')) * 24.0
    if trial_hours > 0:
        is_beta = True
    elif is_beta:
        trial_hours = 72.0
    
    code = generate_invite_code()
    expires_at = time.time() + (duration_minutes * 60) if duration_minutes > 0 else None

    # Guardar en base de datos para persistencia ante reinicios del servidor
    try:
        conn = get_db()
        c_db = conn.cursor()
        c_db.execute("""
            INSERT OR REPLACE INTO invites (code, created_at, duration_minutes, expires_at, is_beta, trial_hours)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (code, time.time(), duration_minutes, expires_at, int(is_beta), trial_hours))
        conn.commit()
        conn.close()
        _safe_persist_users_vault()
    except Exception as e:
        security_logger.error(f"Error persisting invite code {code}: {e}")

    if '_invite_codes' not in state.STREAM_TOKENS:
        state.STREAM_TOKENS['_invite_codes'] = {}
    
    state.STREAM_TOKENS['_invite_codes'][code] = {
        'created_at': time.time(),
        'duration_minutes': duration_minutes,
        'expires_at': expires_at,
        'is_beta': bool(is_beta),
        'trial_hours': trial_hours
    }
    
    response = {
        'code': code,
        'is_beta': bool(is_beta),
        'trial_hours': trial_hours
    }
    if duration_minutes > 0:
        response['expires_at'] = expires_at
        response['duration_text'] = f'{duration_minutes} minutos' if duration_minutes < 60 else f'{duration_minutes // 60} horas'
    if is_beta:
        if trial_hours >= 24:
            days = trial_hours / 24.0
            response['trial_text'] = f"{int(days) if days.is_integer() else days} días"
        else:
            response['trial_text'] = f"{int(trial_hours) if trial_hours.is_integer() else trial_hours} horas"
    
    return jsonify(response)

@api_bp.route('/api/admin/invite', methods=['DELETE'])
@require_admin
def admin_delete_invite():
    """Invalidar todos los códigos de invitación tanto en DB como en memoria."""
    try:
        conn = get_db()
        c_db = conn.cursor()
        c_db.execute("DELETE FROM invites")
        conn.commit()
        conn.close()
        clear_invites_in_vault()
    except Exception as e:
        security_logger.error(f"Error deleting invites from DB: {e}")
    if '_invite_codes' in state.STREAM_TOKENS:
        state.STREAM_TOKENS['_invite_codes'] = {}
    return jsonify({'ok': True})

@api_bp.route('/api/admin/invite/validate', methods=['POST'])
def validate_invite_code():
    """Validar código de invitación sin consumirlo (persistente en base de datos)."""
    data = request.get_json() or {}
    code = data.get('code', '').strip().upper()
    
    if not code:
        return jsonify({'valid': False, 'error': 'Código requerido'}), 400
    
    code_data = None
    try:
        conn = get_db()
        c_db = conn.cursor()
        c_db.execute("SELECT * FROM invites WHERE code = ?", (code,))
        inv_row = c_db.fetchone()
        conn.close()
        if inv_row:
            if inv_row['used_at']:
                return jsonify({'valid': False, 'error': 'Código ya utilizado'}), 403
            code_data = {
                'expires_at': inv_row['expires_at'],
                'is_beta': bool(inv_row['is_beta']),
                'trial_hours': inv_row['trial_hours'] or 0
            }
    except Exception:
        pass

    if not code_data:
        codes = state.STREAM_TOKENS.get('_invite_codes', {})
        if code in codes:
            code_data = codes[code]
    
    if not code_data:
        return jsonify({'valid': False, 'error': 'Código inválido'}), 404
    
    if isinstance(code_data, dict) and code_data.get('expires_at'):
        if time.time() > code_data['expires_at']:
            if '_invite_codes' in state.STREAM_TOKENS and code in state.STREAM_TOKENS['_invite_codes']:
                del state.STREAM_TOKENS['_invite_codes'][code]
            return jsonify({'valid': False, 'error': 'Código expirado'}), 410
    
    response = {'valid': True}
    if isinstance(code_data, dict):
        if code_data.get('expires_at'):
            response['expires_at'] = code_data['expires_at']
        if code_data.get('is_beta'):
            response['is_beta'] = True
            trial_h = code_data.get('trial_hours', 0)
            response['trial_hours'] = trial_h
            if trial_h >= 24:
                days = trial_h / 24.0
                response['trial_text'] = f"{int(days) if days.is_integer() else days} días"
            else:
                response['trial_text'] = f"{int(trial_h) if trial_h.is_integer() else trial_h} horas"
    
    return jsonify(response)

@api_bp.route('/api/config/public', methods=['GET'])
def public_config():
    """Configuración pública expuesta al frontend (sin datos sensibles).
    Incluye el dominio público para Cast y otras settings no sensibles.
    """
    return jsonify({
        'cast_public_url': config.CAST_PUBLIC_URL,
    })

@api_bp.route('/api/admin/config', methods=['GET'])
@require_admin
def admin_get_config():
    """Obtener configuración actual (sin datos sensibles)."""
    runtime = _load_runtime_config()
    public_url = runtime.get('public_url', '') or getattr(config, 'PUBLIC_SERVER_URL', '') or getattr(config, 'CAST_PUBLIC_URL', '')
    return jsonify({
        'media_path': runtime.get('media_path', ''),
        'has_pin': bool(runtime.get('pin')),
        'public_url': public_url,
        'keep_disk_awake': bool(runtime.get('keep_disk_awake', False)),
    })

@api_bp.route('/api/admin/config', methods=['PUT'])
@require_admin
def admin_update_config():
    """Actualizar configuración (PIN, media_path, public_url o keep_disk_awake)."""
    data = request.get_json() or {}
    
    if 'media_path' in data and str(data.get('media_path') or '').strip():
        _apply_runtime_media_path(data['media_path'])
    
    if 'pin' in data and data['pin']:
        pin_msg = _new_pin_error(data['pin'])
        if pin_msg:
            return jsonify({'error': pin_msg}), 400
        _save_runtime_config('pin', str(data['pin']))

    if 'public_url' in data:
        raw_url = (data.get('public_url') or '').strip().rstrip('/')
        if raw_url and not raw_url.startswith(('http://', 'https://')):
            raw_url = f"https://{raw_url}"
        _save_runtime_config('public_url', raw_url)

    if 'keep_disk_awake' in data:
        _save_runtime_config('keep_disk_awake', bool(data.get('keep_disk_awake')))

    for cfg_key in ('spotify_client_id', 'spotify_client_secret', 'tmdb_api_key', 'lastfm_api_key', 'subdl_api_key'):
        val = (data.get(cfg_key) or '').strip()
        if val:
            _save_runtime_config(cfg_key, val)
            if cfg_key.startswith('spotify_'):
                _reset_spotify_token_cache()
    
    return jsonify({'ok': True})

def _check_second_step(email, code):
    """Comprueba el código con su propio límite por cuenta, para que no se pueda adivinar cambiando de IP."""
    key = '2fa:' + str(email).lower()
    if _check_rate_limit(key).get('locked'):
        return False
    if two_factor.verify(email, code):
        _clear_failed_attempts(key)
        return True
    _record_failed_attempt(key)
    return False


def _own_password_error(user_email, password):
    """None si es la contraseña actual de la cuenta (o si todavía no tiene ninguna); si no, la respuesta de error."""
    key = 'ownpass:' + str(user_email).lower()
    conn = get_db()
    row = conn.execute('SELECT pin_hash FROM users WHERE email = ? COLLATE NOCASE', (user_email,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Usuario no encontrado'}), 404
    if not row['pin_hash']:
        return None
    if _check_rate_limit(key).get('locked'):
        return jsonify({'error': 'Demasiados intentos. Espera 5 minutos.'}), 429
    if not verify_password(str(password or ''), row['pin_hash']):
        _record_failed_attempt(key)
        return jsonify({'error': 'Tu contraseña actual no es correcta'}), 403
    _clear_failed_attempts(key)
    return None


@api_bp.route('/api/auth/2fa', methods=['GET'])
def two_factor_status():
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401
    return jsonify({'enabled': two_factor.is_enabled(user_email), 'recovery_left': two_factor.recovery_left(user_email)})


@api_bp.route('/api/auth/2fa/setup', methods=['POST'])
def two_factor_setup():
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401
    err = _own_password_error(user_email, (request.get_json(silent=True) or {}).get('password'))
    if err:
        return err
    started = two_factor.begin_setup(user_email, user_email.split('@')[0])
    if not started:
        return jsonify({'error': 'El código en dos pasos ya está activo'}), 409
    return jsonify({'ok': True, **started})


@api_bp.route('/api/auth/2fa/confirm', methods=['POST'])
def two_factor_confirm():
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401
    codes = two_factor.confirm_setup(user_email, (request.get_json(silent=True) or {}).get('code'))
    if not codes:
        return jsonify({'error': 'El código no coincide. Revisa que la hora del teléfono sea automática e inténtalo otra vez.'}), 400
    security_logger.info(f'2 PASOS ACTIVADO: email={user_email} IP={_get_client_ip()}')
    return jsonify({'ok': True, 'recovery_codes': codes})


@api_bp.route('/api/auth/2fa/disable', methods=['POST'])
def two_factor_disable():
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401
    if not _check_second_step(user_email, (request.get_json(silent=True) or {}).get('code')):
        return jsonify({'error': 'Código incorrecto o ya usado'}), 403
    two_factor.remove(user_email)
    security_logger.warning(f'2 PASOS DESACTIVADO: email={user_email} IP={_get_client_ip()}')
    return jsonify({'ok': True})


@api_bp.route('/api/admin/users/<email>/2fa', methods=['DELETE'])
def admin_remove_two_factor(email):
    """Para quien perdió el teléfono: lo quita otro administrador, o cualquiera en el propio equipo con el PIN."""
    admin_err = _admin_error(request.get_json(silent=True) or {})
    if admin_err:
        return admin_err
    if email.startswith('perfil-'):
        conn = get_db()
        email = next((r[0] for r in conn.execute('SELECT email FROM users').fetchall() if hmac.compare_digest(_public_profile_id(r[0]), email)), email)
        conn.close()
    me = get_user_from_request(request)
    if me and me.lower() == email.lower():
        return jsonify({'error': 'Para quitarlo de tu cuenta usa Mi Cuenta y escribe un código'}), 400
    removed = two_factor.remove(email)
    security_logger.warning(f'2 PASOS QUITADO POR ADMIN: email={email} IP={_get_client_ip()}')
    return jsonify({'ok': True, 'removed': removed})


@api_bp.route('/api/admin/login-events', methods=['GET'])
@require_admin
def admin_login_events():
    events, failed_today = two_factor.recent_logins()
    return jsonify({'events': events, 'failed_today': failed_today})


@api_bp.route('/api/auth/login', methods=['POST'])
def auth_login():
    """Login por email + contraseña obligatoria."""
    try:
        # Get real client IP (handles Cloudflare)
        client_ip = _get_client_ip()
        
        # Check rate limit
        rate_check = _check_rate_limit(client_ip)
        if rate_check.get('locked'):
            return jsonify({
                "error": f"Demasiados intentos. Intenta en {rate_check['remaining']} segundos",
                "retry_after": rate_check['remaining']
            }), 429
        
        data = request.get_json() or {}
        email = data.get('email', '').strip()
        password = data.get('password', '')
        
        if not email:
            return jsonify({"error": "Email requerido"}), 400
        if not password:
            return jsonify({"error": "Contraseña requerida"}), 400
        
        conn = get_db()
        c = conn.cursor()
        c.execute("PRAGMA table_info(users)")
        cols = [r[1] for r in c.fetchall()]
        sel_cols = ['email', 'username', 'avatar_url', 'is_superadmin', 'pin_hash']
        if 'role' in cols: sel_cols.append('role')
        if 'trial_expires_at' in cols: sel_cols.append('trial_expires_at')
        if email.startswith('perfil-'):
            email = next(
                (r[0] for r in c.execute("SELECT email FROM users").fetchall() if hmac.compare_digest(_public_profile_id(r[0]), email)),
                email,
            )
        c.execute(f"SELECT {', '.join(sel_cols)} FROM users WHERE email = ?", (email,))
        user = c.fetchone()
        conn.close()

        # Misma respuesta (y mismo trabajo) exista o no la cuenta: no revelar cuáles hay
        stored = (user['pin_hash'] if user else '') or f"kraken:{'0' * 64}"
        dev_n, dev_t = _infer_device_from_ua(request.headers.get('User-Agent', ''), data.get('device_name', ''), data.get('device_type', ''))
        if not verify_password(password, stored) or not user:
            attempts = _record_failed_attempt(client_ip)
            two_factor.record_login(email, 'locked' if attempts >= MAX_LOGIN_ATTEMPTS else 'password', client_ip, dev_n)
            remaining = MAX_LOGIN_ATTEMPTS - attempts
            security_logger.warning(f'LOGIN FALLIDO: email={email} IP={client_ip} intentos={attempts}')
            return jsonify({
                "error": "Correo o contraseña incorrectos",
                "remaining_attempts": max(0, remaining)
            }), 401

        trial_expires_at = user['trial_expires_at'] if 'trial_expires_at' in user.keys() else None
        if trial_expires_at and time.time() > trial_expires_at:
            security_logger.warning(f'LOGIN BETA EXPIRADO: email={email} IP={client_ip}')
            two_factor.record_login(user['email'], 'expired', client_ip, dev_n)
            return jsonify({
                "error": "Tu período de prueba beta ha expirado. Contacta al administrador para renovar tu acceso.",
                "expired": True
            }), 403

        # Segundo paso: además de la contraseña hace falta el código de la app (o uno de recuperación)
        if two_factor.is_enabled(user['email']):
            code = str(data.get('code') or '').strip()
            if not code:
                return jsonify({
                    "error": "Esta cuenta usa código en dos pasos. En la TV, entra escaneando el QR desde tu teléfono.",
                    "two_factor_required": True
                }), 401
            if not _check_second_step(user['email'], code):
                attempts = _record_failed_attempt(client_ip)
                security_logger.warning(f'CÓDIGO 2 PASOS FALLIDO: email={user["email"]} IP={client_ip} intentos={attempts}')
                two_factor.record_login(user['email'], 'locked' if attempts >= MAX_LOGIN_ATTEMPTS else 'code', client_ip, dev_n)
                return jsonify({"error": "Código incorrecto o ya usado. Espera al siguiente e inténtalo otra vez.", "two_factor_required": True}), 401

        # Login successful - clear failed attempts
        _clear_failed_attempts(client_ip)
        two_factor.record_login(user['email'], 'ok', client_ip, dev_n)
        state.unrevoke_user_email(user['email'])

        user_role = user['role'] if 'role' in user.keys() and user['role'] else ('admin' if user['is_superadmin'] else 'user')
        token = create_token(user['email'], user['username'] or '', bool(user['is_superadmin']), expires_at=trial_expires_at, role=user_role)
        security_logger.info(f'LOGIN EXITOSO: email={email} IP={client_ip} username={user["username"]} role={user_role}')
        record_user_activity(
            event_type='login',
            user_email=user['email'],
            username=user['username'] or '',
            title='Inicio de sesión',
            subtitle=f'Rol: {user_role}',
            device_name=dev_n,
            device_type=dev_t,
            ip_address=client_ip,
            dedup_seconds=10,
        )
        return jsonify({
            'token': token,
            'email': user['email'],
            'username': user['username'],
            'avatar_url': user['avatar_url'],
            'is_superadmin': bool(user['is_superadmin']),
            'role': user_role,
            'trial_expires_at': trial_expires_at
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@api_bp.route('/api/auth/register', methods=['POST'])
def auth_register():
    """Registro de Admin (primer uso) o con código de invitación."""
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')
    invite_code = data.get('invite_code', '').strip().upper()

    if not username:
        return jsonify({"error": "Nombre requerido"}), 400
    valid, error_msg = validate_password_strength(password)
    if not valid:
        return jsonify({"error": error_msg}), 400
    
    conn = get_db()
    c = conn.cursor()
    
    # Verificar si ya hay admin
    c.execute("SELECT COUNT(*) FROM users WHERE is_superadmin = 1")
    has_admin = c.fetchone()[0] > 0
    
    if has_admin and not invite_code:
        # Ya hay admin, necesita código de invitación
        return jsonify({"error": "Se requiere código de invitación"}), 403
    
    role = 'user'
    trial_expires_at = None

    # Crear email local y verificar que no exista antes de consumir la invitación
    safe_name = username.lower().replace(' ', '_')
    email = f"{safe_name}@kraken.local"

    c.execute("SELECT email FROM users WHERE email = ? OR username = ? COLLATE NOCASE", (email, username))
    if c.fetchone():
        conn.close()
        return jsonify({"error": "Este nombre de usuario ya está registrado"}), 409

    if invite_code:
        code_data = None
        c.execute("SELECT * FROM invites WHERE code = ?", (invite_code,))
        inv_row = c.fetchone()
        if inv_row:
            if inv_row['used_at']:
                conn.close()
                return jsonify({"error": "Código de invitación ya utilizado"}), 403
            if inv_row['expires_at'] and time.time() > inv_row['expires_at']:
                conn.close()
                return jsonify({"error": "Código de invitación expirado"}), 403
            code_data = {
                'is_beta': bool(inv_row['is_beta']),
                'trial_hours': inv_row['trial_hours'] or 0
            }
        else:
            codes = state.STREAM_TOKENS.get('_invite_codes', {})
            if invite_code in codes:
                code_data = codes[invite_code]
                if isinstance(code_data, dict) and code_data.get('expires_at'):
                    if time.time() > code_data['expires_at']:
                        del state.STREAM_TOKENS['_invite_codes'][invite_code]
                        conn.close()
                        return jsonify({"error": "Código de invitación expirado"}), 403

        if not code_data:
            conn.close()
            return jsonify({"error": "Código de invitación inválido"}), 403
        
        if isinstance(code_data, dict):
            if code_data.get('is_beta') or code_data.get('trial_hours'):
                role = 'beta'
                trial_hours = float(code_data.get('trial_hours') or 72.0)
                trial_expires_at = time.time() + (trial_hours * 3600)

        c.execute("UPDATE invites SET used_at = ?, used_by = ? WHERE code = ?", (time.time(), email, invite_code))
        if '_invite_codes' in state.STREAM_TOKENS and invite_code in state.STREAM_TOKENS['_invite_codes']:
            del state.STREAM_TOKENS['_invite_codes'][invite_code]
    
    password_hash = hash_password(password)
    is_admin = 1 if not has_admin else 0
    if is_admin:
        role = 'admin'
        trial_expires_at = None

    raw_avatar = (data.get('avatar_url') or '').strip()
    avatar_url = raw_avatar if _is_valid_avatar_url(raw_avatar) else None

    c.execute("""
        INSERT INTO users (email, username, avatar_url, is_superadmin, pin_hash, created_at, role, trial_expires_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (email, username, avatar_url, is_admin, password_hash, time.time(), role, trial_expires_at))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()
    state.unrevoke_user_email(email)

    token = create_token(email, username, bool(is_admin), expires_at=trial_expires_at, role=role)
    return jsonify({
        'token': token,
        'email': email,
        'username': username,
        'avatar_url': avatar_url,
        'is_superadmin': bool(is_admin),
        'role': role,
        'trial_expires_at': trial_expires_at
    })

@api_bp.route('/api/auth/invite', methods=['POST'])
def auth_create_invite():
    """Genera código de invitación (solo Admin)."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({"error": "No autorizado"}), 401
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT is_superadmin FROM users WHERE email = ?", (user_email,))
    row = c.fetchone()
    conn.close()
    
    if not row or not row['is_superadmin']:
        return jsonify({"error": "Solo administradores pueden invitar"}), 403
    
    code = generate_invite_code()
    if '_invite_codes' not in state.STREAM_TOKENS:
        state.STREAM_TOKENS['_invite_codes'] = {}
    state.STREAM_TOKENS['_invite_codes'][code] = {
        'created_by': user_email,
        'created_at': time.time()
    }
    
    return jsonify({'code': code})

@api_bp.route('/api/auth/set_password', methods=['POST'])
def auth_set_password():
    """Establecer o cambiar contraseña."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({"error": "No autorizado"}), 401

    data = request.get_json() or {}
    new_password = data.get('password', '')

    valid, error_msg = validate_password_strength(new_password)
    if not valid:
        return jsonify({"error": error_msg}), 400
    # Una sesión olvidada abierta no debe bastar para quedarse con la cuenta
    err = _own_password_error(user_email, data.get('current_password'))
    if err:
        return err
    
    conn = get_db()
    password_hash = hash_password(new_password)
    conn.execute("UPDATE users SET pin_hash = ? WHERE email = ?", (password_hash, user_email))
    conn.commit()
    conn.close()
    _safe_persist_users_vault()
    
    return jsonify({"ok": True})

@api_bp.route('/api/auth/verify', methods=['GET'])
def auth_verify():
    """Verifica si el token actual es válido."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({"valid": False}), 401
    
    conn = get_db()
    c = conn.cursor()
    c.execute("PRAGMA table_info(users)")
    cols = [r[1] for r in c.fetchall()]
    sel_cols = ['email', 'username', 'avatar_url', 'is_superadmin']
    if 'role' in cols: sel_cols.append('role')
    if 'trial_expires_at' in cols: sel_cols.append('trial_expires_at')
    c.execute(f"SELECT {', '.join(sel_cols)} FROM users WHERE email = ?", (user_email,))
    user = c.fetchone()
    conn.close()
    
    if not user:
        return jsonify({"valid": False}), 401
    
    trial_expires_at = user['trial_expires_at'] if 'trial_expires_at' in user.keys() else None
    if trial_expires_at and time.time() > trial_expires_at:
        return jsonify({
            "valid": False,
            "expired": True,
            "error": "Tu período de prueba beta ha expirado."
        }), 403
    
    user_role = user['role'] if 'role' in user.keys() and user['role'] else ('admin' if user['is_superadmin'] else 'user')
    return jsonify({
        "valid": True,
        "email": user['email'],
        "username": user['username'],
        "avatar_url": user['avatar_url'],
        "is_superadmin": bool(user['is_superadmin']),
        "role": user_role,
        "trial_expires_at": trial_expires_at
    })

@api_bp.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    """Logout - invalidar token (blacklist por JTI)."""
    try:
        auth = request.headers.get('Authorization', '')
        user_email = get_user_from_request(request) or 'unknown'
        client_ip = _get_client_ip()

        if auth.startswith('Bearer '):
            token = auth[7:]
            # Extraer JTI del token para blacklist
            payload = verify_token(token)  # Antes de blacklist, para obtener jti
            if payload and 'jti' in payload:
                jti = payload['jti']
                state.blacklist_token_jti(jti)
                security_logger.info(f'LOGOUT: email={user_email} IP={client_ip} jti={jti[:8]}...')
            else:
                security_logger.info(f'LOGOUT (sin token válido): email={user_email} IP={client_ip}')
        else:
            security_logger.info(f'LOGOUT (sin Bearer): email={user_email} IP={client_ip}')

        return jsonify({"ok": True, "message": "Sesión cerrada correctamente"})
    except Exception as e:
        security_logger.error(f'LOGOUT ERROR: {e}')
        return jsonify({"ok": True})  # Siempre retornar ok para no revelar errores

@api_bp.route('/api/stream/token', methods=['POST'])
def generate_stream_token():
    data = request.get_json() or {}
    ok_auth, err_resp = _require_authenticated_or_local(data)
    if not ok_auth:
        return err_resp

    media_id = data.get('id')
    path = data.get('path')
    session_id = data.get('session_id')  # Opcional: asociar sesión al token

    # La interfaz filtra contenido +18, pero la emisión del token también debe
    # exigir el PIN: este endpoint puede invocarse directamente desde cualquier cliente.
    conn = None
    try:
        conn = get_db()
        if media_id is None and path:
            norm_path = str(path).replace('\\', '/').lstrip('/')
            base_fname = os.path.basename(norm_path)
            title_stem = os.path.splitext(base_fname)[0]
            row = conn.execute(
                """SELECT id FROM media WHERE rel_path = ? OR rel_path = ? OR rel_path LIKE ? ESCAPE '!' OR title = ? OR title LIKE ? ESCAPE '!'
                   ORDER BY (rel_path = ?) DESC, (filename = ?) DESC, (title = ?) DESC LIMIT 1""",
                (norm_path, norm_path.replace('/', '\\'), f"%{_like_children(base_fname)[:-2]}", title_stem,
                 f"%{_like_children(title_stem)[:-2]}%", norm_path, base_fname, title_stem)
            ).fetchone()
            if row:
                media_id = row['id']

        if media_id is None:
            return jsonify({'error': 'Media ID requerido'}), 400
        media_row = conn.execute(
            "SELECT * FROM media WHERE id = ? AND media_type = 'video'",
            (media_id,)
        ).fetchone()
        if not media_row:
            return jsonify({'error': 'Video no encontrado'}), 404

        user_email = get_user_from_request(request)
        user_row = conn.execute(
            'SELECT username, avatar_url, is_kid_mode, is_superadmin FROM users WHERE email = ?', (user_email,)
        ).fetchone() if user_email else None
        is_adult = bool(media_row['is_adult'])
        is_hidden = bool(media_row['is_hidden'])
        is_kid_mode = bool(user_row and user_row['is_kid_mode'])
        is_admin = bool(user_row and user_row['is_superadmin'])
        from services.video_tagger import is_kid_safe_video
        if is_kid_mode and (is_hidden or not is_kid_safe_video(media_row)):
            return jsonify({'error': 'Este contenido no está disponible en modo niños'}), 403
        pin_candidate = request.headers.get('X-Master-Pin') or data.get('pin') or ''
        adult_authorized = False
        if is_adult or is_hidden:
            if pin_candidate:
                ok_pin, locked_sec = _verify_master_pin_with_ratelimit(pin_candidate)
                if locked_sec:
                    return jsonify({'error': f'Demasiados intentos de PIN. Espera {locked_sec}s'}), 429
                adult_authorized = ok_pin
            if is_adult and not adult_authorized:
                return jsonify({'error': 'Se requiere el PIN maestro para este contenido'}), 403
            if is_hidden and not (adult_authorized or is_admin):
                return jsonify({'error': 'Contenido privado'}), 403
    except Exception as e:
        return jsonify({'error': f'No se pudo validar el contenido: {e}'}), 500
    finally:
        if conn:
            conn.close()
    
    import uuid
    import time

    caller_sid = str(data.get('caller_sid') or '').strip()
    dev_name = str(data.get('device_name') or '').strip()
    dev_type = str(data.get('device_type') or '').strip()
    u_name = (user_row['username'] if user_row and user_row['username'] else '') or ''
    u_avatar = (user_row['avatar_url'] if user_row and user_row['avatar_url'] else '') or ''

    with USERS_LOCK:
        active_entry = None
        if caller_sid and caller_sid in ACTIVE_USERS:
            active_entry = ACTIVE_USERS.get(caller_sid)
        elif session_id and session_id in ACTIVE_USERS:
            active_entry = ACTIVE_USERS.get(session_id)
            caller_sid = caller_sid or str(session_id)
        elif user_email:
            for a_sid, a_data in ACTIVE_USERS.items():
                if str(a_data.get('email') or '').strip().lower() == str(user_email).strip().lower():
                    active_entry = a_data
                    caller_sid = caller_sid or a_sid
                    break
        if active_entry:
            u_name = u_name or str(active_entry.get('name') or '').strip()
            u_avatar = u_avatar or str(active_entry.get('avatar') or '').strip()
            dev_name = dev_name or str(active_entry.get('device_name') or '').strip()
            dev_type = dev_type or str(active_entry.get('device_type') or '').strip()

    dev_name, dev_type = _infer_device_from_ua(request.headers.get('User-Agent', ''), dev_name, dev_type)
    media_title_tok = str(media_row['tmdb_title'] or media_row['title'] or '').strip()
    media_rel_tok = str(media_row['rel_path'] or '').replace('\\', '/').lstrip('/')

    token = str(uuid.uuid4())
    token_data = {
        'id': media_id,
        'expires': time.time() + (4 * 3600),  # Expira en 4 horas
        'sessions': [session_id] if session_id else [],
        'adult_authorized': adult_authorized,
        'user_email': user_email or '',
        'username': u_name,
        'avatar': u_avatar,
        'caller_sid': caller_sid,
        'device_name': dev_name,
        'device_type': dev_type,
        'ip_address': _get_client_ip(),
        'title': media_title_tok,
        'rel_path': media_rel_tok,
        'created_at': time.time(),
    }
    state.STREAM_TOKENS[token] = token_data

    return jsonify({'token': token, 'id': media_id})

# ============= PROGRESS TRACKING (Continue Watching) =============

def _extract_episode_meta(rel_path, title=''):
    """Devuelve ((season, episode), season_explicit) o (None, False)."""
    text = f"{rel_path or ''} {title or ''}"
    m1 = re.search(r'[Ss](\d{1,2})\s*[._\-\s]?[Ee](\d{1,3})', text)
    if m1:
        return ((int(m1.group(1)), int(m1.group(2))), True)
    m_x = re.search(r'\b(\d{1,2})x(\d{1,3})\b', text)
    if m_x:
        return ((int(m_x.group(1)), int(m_x.group(2))), True)
    m_t = re.search(r'(?:temporada|season|temp)\s*0*(\d{1,2})', text, re.I)
    m_e = re.search(r'(?:episodio|ep\.?|cap[ií]tulo|cap\.?)\s*0*(\d{1,3})', text, re.I)
    if m_t and m_e:
        return ((int(m_t.group(1)), int(m_e.group(1))), True)
    if m_e:
        return ((1, int(m_e.group(1))), False)
    return (None, False)


def _extract_episode_label(rel_path, title=''):
    nums, season_explicit = _extract_episode_meta(rel_path, title)
    if not nums:
        return ''
    s_num, e_num = nums
    return f"T{s_num}:E{e_num}" if season_explicit else f"Ep. {e_num}"


def _natural_episode_sort_key(rel_path, title=''):
    norm = str(rel_path or '').replace('\\', '/').lower()
    nat_tokens = [
        (0, int(tok), '') if tok.isdigit() else (1, 0, tok)
        for tok in re.split(r'(\d+)', norm)
        if tok
    ]
    nums, _ = _extract_episode_meta(rel_path, title)
    if nums:
        return (0, nums[0], nums[1], nat_tokens)
    return (1, 0, 0, nat_tokens)


def _series_folder_from_path(rel_path):
    norm = str(rel_path or '').replace('\\', '/').strip('/')
    folder = norm.rsplit('/', 1)[0] if '/' in norm else ''
    while folder:
        base = folder.rsplit('/', 1)[-1]
        if re.match(r'^(?:temporada|season|temp|s)\s*\d+$', base, re.I):
            folder = folder.rsplit('/', 1)[0] if '/' in folder else ''
        else:
            break
    return folder


def _series_group_key(row):
    tid = row['tmdb_id'] if 'tmdb_id' in row.keys() else None
    if tid is not None and str(tid).strip():
        return ('tmdb', str(tid).strip())
    folder = _series_folder_from_path(row['rel_path'])
    if folder:
        return ('folder', folder.lower())
    return ('media', str(row['id']))


def _format_continue_row(row, is_next_episode=False, overrides=None):
    src = overrides or {}
    dur = float(src.get('duration_seconds') if 'duration_seconds' in src else (row['duration_sec'] or row['duration_seconds'] or 0))
    prog = float(src.get('progress_seconds') if 'progress_seconds' in src else (row['progress_seconds'] or 0))
    last_watched = float(src.get('last_watched') if 'last_watched' in src else (row['last_watched'] or 0))
    rel_path = (row['rel_path'] or '').replace('\\', '/')
    title = row['title'] or row['filename'] or ''
    return {
        'id': row['id'],
        'rel_path': rel_path,
        'filename': row['filename'],
        'title': title,
        'tmdb_title': src.get('tmdb_title') or row['tmdb_title'],
        'tmdb_year': row['tmdb_year'],
        'tmdb_poster': src.get('tmdb_poster') or row['tmdb_poster'],
        'tmdb_backdrop': src.get('tmdb_backdrop') or row['tmdb_backdrop'],
        'tmdb_id': row['tmdb_id'],
        'tmdb_rating': row['tmdb_rating'],
        'tmdb_genres': row['tmdb_genres'],
        'tmdb_keywords': row['tmdb_keywords'] if 'tmdb_keywords' in row.keys() else '',
        'genre': row['genre'],
        'folder_type': row['folder_type'],
        'is_adult': bool(row['is_adult']),
        'progress_seconds': prog,
        'duration_seconds': dur,
        'last_watched': last_watched,
        'episode_label': _extract_episode_label(rel_path, title),
        'is_next_episode': bool(is_next_episode),
    }


def build_continue_watching_items(conn, user_email, limit=24, extra_where='', extra_args=()):
    """Construye la fila 'Seguir viendo' agrupando series y proponiendo el siguiente episodio."""
    c = conn.cursor()
    series_tmdb_ids = set()
    try:
        for tid_row in c.execute("""
            SELECT tmdb_id FROM media
            WHERE media_type = 'video' AND COALESCE(is_hidden, 0) = 0
              AND tmdb_id IS NOT NULL AND TRIM(CAST(tmdb_id AS TEXT)) != ''
            GROUP BY tmdb_id HAVING COUNT(*) > 1
        """).fetchall():
            series_tmdb_ids.add(str(tid_row['tmdb_id']).strip())
    except Exception:
        pass

    cols = {r[1] for r in c.execute("PRAGMA table_info(media)").fetchall()}
    kw_sel = "m.tmdb_keywords" if "tmdb_keywords" in cols else "NULL AS tmdb_keywords"

    base_q = f"""
        SELECT m.id, m.rel_path, m.filename, m.title, m.tmdb_title, m.tmdb_year,
               m.tmdb_poster, m.tmdb_backdrop, m.tmdb_id, m.tmdb_rating,
               m.tmdb_genres, {kw_sel}, m.genre, m.folder_type, m.is_adult, m.duration_sec,
               p.progress_seconds, p.duration_seconds, p.is_finished, p.last_watched
        FROM user_progress p
        JOIN media m ON m.id = p.media_id
        WHERE p.user_email = ?
          AND m.media_type = 'video'
          AND COALESCE(m.is_hidden, 0) = 0
          AND p.progress_seconds > 0
    """
    args = [user_email]
    if extra_where:
        base_q += extra_where
        args.extend(extra_args or ())
    base_q += " ORDER BY p.last_watched DESC"
    rows = c.execute(base_q, args).fetchall()

    items = []
    seen_series = set()
    seen_media = set()

    for row in rows:
        if len(items) >= limit:
            break
        media_id = row['id']
        if media_id in seen_media:
            continue

        dur = float(row['duration_sec'] or row['duration_seconds'] or 0)
        prog = float(row['progress_seconds'] or 0)
        ratio = (prog / dur) if dur > 0 else 0.0
        finished = bool(row['is_finished']) or (dur > 60 and ratio >= 0.93)

        tid_str = str(row['tmdb_id']).strip() if row['tmdb_id'] is not None else ''
        series_folder = _series_folder_from_path(row['rel_path'])
        is_series = bool(
            (tid_str and tid_str in series_tmdb_ids)
            or (str(row['folder_type'] or '').lower() == 'series' and (tid_str or series_folder))
        )

        if not is_series:
            if not finished and dur > 0 and 0.03 <= ratio < 0.93:
                seen_media.add(media_id)
                items.append(_format_continue_row(row, is_next_episode=False))
            continue

        skey = _series_group_key(row)
        if skey in seen_series:
            continue

        if not finished:
            if dur <= 0 or ratio < 0.03:
                # Si apenas abrió el episodio (< 3%), permite mirar episodios previos de la misma serie.
                continue
            seen_series.add(skey)
            seen_media.add(media_id)
            series_overrides = {}
            if not row['tmdb_poster'] or not row['tmdb_backdrop'] or not row['tmdb_title']:
                try:
                    if tid_str:
                        fb_row = c.execute(
                            """
                            SELECT tmdb_poster, tmdb_backdrop, tmdb_title FROM media
                            WHERE media_type = 'video' AND COALESCE(is_hidden, 0) = 0
                              AND tmdb_id = ? AND (tmdb_poster IS NOT NULL OR tmdb_backdrop IS NOT NULL OR tmdb_title IS NOT NULL)
                            LIMIT 1
                            """,
                            (tid_str,),
                        ).fetchone()
                    elif series_folder:
                        fb_row = c.execute(
                            """
                            SELECT tmdb_poster, tmdb_backdrop, tmdb_title FROM media
                            WHERE media_type = 'video' AND COALESCE(is_hidden, 0) = 0
                              AND LOWER(REPLACE(rel_path, '\\', '/')) LIKE LOWER(?)
                              AND (tmdb_poster IS NOT NULL OR tmdb_backdrop IS NOT NULL OR tmdb_title IS NOT NULL)
                            LIMIT 1
                            """,
                            (f"{series_folder}/%",),
                        ).fetchone()
                    else:
                        fb_row = None
                    if fb_row:
                        series_overrides = {
                            'tmdb_poster': row['tmdb_poster'] or fb_row['tmdb_poster'],
                            'tmdb_backdrop': row['tmdb_backdrop'] or fb_row['tmdb_backdrop'],
                            'tmdb_title': row['tmdb_title'] or fb_row['tmdb_title'],
                        }
                except Exception:
                    pass
            items.append(_format_continue_row(row, is_next_episode=False, overrides=series_overrides))
            continue

        # Episodio terminado: marcar serie como resuelta y buscar el siguiente episodio no visto
        seen_series.add(skey)
        if tid_str:
            ep_where = "m.tmdb_id = ?"
            ep_args = [user_email, tid_str]
        else:
            ep_where = "LOWER(REPLACE(m.rel_path, '\\', '/')) LIKE LOWER(?)"
            ep_args = [user_email, f"{series_folder}/%"]

        ep_q = f"""
            SELECT m.id, m.rel_path, m.filename, m.title, m.tmdb_title, m.tmdb_year,
                   m.tmdb_poster, m.tmdb_backdrop, m.tmdb_id, m.tmdb_rating,
                   m.tmdb_genres, m.genre, m.folder_type, m.is_adult, m.duration_sec,
                   p.progress_seconds, p.duration_seconds, p.is_finished, p.last_watched
            FROM media m
            LEFT JOIN user_progress p ON p.media_id = m.id AND p.user_email = ?
            WHERE {ep_where}
              AND m.media_type = 'video'
              AND COALESCE(m.is_hidden, 0) = 0
        """
        if extra_where:
            ep_q += extra_where
            ep_args.extend(extra_args or ())
        ep_rows = c.execute(ep_q, ep_args).fetchall()
        if not ep_rows:
            continue

        sorted_eps = sorted(ep_rows, key=lambda r: _natural_episode_sort_key(r['rel_path'], r['title']))
        curr_idx = next((i for i, er in enumerate(sorted_eps) if er['id'] == media_id), -1)
        if curr_idx < 0:
            continue

        next_ep = None
        for cand in sorted_eps[curr_idx + 1:]:
            c_dur = float(cand['duration_sec'] or cand['duration_seconds'] or 0)
            c_prog = float(cand['progress_seconds'] or 0)
            c_ratio = (c_prog / c_dur) if c_dur > 0 else 0.0
            c_fin = bool(cand['is_finished']) or (c_dur > 60 and c_ratio >= 0.93)
            if not c_fin:
                next_ep = cand
                break

        if next_ep is not None and next_ep['id'] not in seen_media:
            seen_media.add(next_ep['id'])
            n_dur = float(next_ep['duration_sec'] or next_ep['duration_seconds'] or 0)
            n_prog = float(next_ep['progress_seconds'] or 0)
            fb_poster = next_ep['tmdb_poster'] or row['tmdb_poster'] or next((er['tmdb_poster'] for er in ep_rows if er['tmdb_poster']), None)
            fb_backdrop = next_ep['tmdb_backdrop'] or row['tmdb_backdrop'] or next((er['tmdb_backdrop'] for er in ep_rows if er['tmdb_backdrop']), None)
            fb_title = next_ep['tmdb_title'] or row['tmdb_title'] or next((er['tmdb_title'] for er in ep_rows if er['tmdb_title']), None)
            items.append(_format_continue_row(
                next_ep,
                is_next_episode=(n_prog <= 0 or (n_dur > 0 and n_prog / n_dur < 0.03)),
                overrides={
                    'progress_seconds': n_prog,
                    'duration_seconds': n_dur,
                    'last_watched': float(row['last_watched'] or 0),
                    'tmdb_poster': fb_poster,
                    'tmdb_backdrop': fb_backdrop,
                    'tmdb_title': fb_title,
                },
            ))

    return items


@api_bp.route('/api/progress', methods=['POST'])
def save_progress():
    """Save watch progress for the current user. Called silently by ArtPlayer every ~10s and lifecycle events."""
    conn = None
    try:
        user_email = get_user_from_request(request) or 'anonymous'
        data = request.get_json() or {}
        media_id = data.get('media_id')
        progress = float(data.get('progress_seconds', 0))
        duration = float(data.get('duration_seconds', 0))
        force_finished = bool(data.get('force_finished'))

        if not media_id:
            return jsonify({"error": "Missing media_id"}), 400

        conn = get_db()
        c = conn.cursor()
        # La duración real la da el archivo: un reproductor puede informar una mayor mientras se convierte.
        row_dur = c.execute("SELECT duration_sec FROM media WHERE id = ?", (media_id,)).fetchone()
        file_duration = float(row_dur['duration_sec'] or 0) if row_dur else 0.0
        if file_duration > 0:
            duration = file_duration

        if force_finished and duration > 0 and progress < duration * 0.95:
            progress = duration

        is_finished = 1 if (force_finished or (duration > 60 and progress / duration >= 0.93)) else 0

        c.execute("""
            INSERT INTO user_progress (user_email, media_id, progress_seconds, duration_seconds, is_finished, last_watched)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_email, media_id) DO UPDATE SET
                progress_seconds = excluded.progress_seconds,
                duration_seconds = CASE WHEN ? OR excluded.duration_seconds > user_progress.duration_seconds THEN excluded.duration_seconds ELSE user_progress.duration_seconds END,
                is_finished = excluded.is_finished,
                last_watched = excluded.last_watched
        """, (user_email, media_id, progress, duration, is_finished, time.time(), 1 if file_duration > 0 else 0))
        if is_finished:
            row_m = c.execute("SELECT rel_path FROM media WHERE id = ?", (media_id,)).fetchone()
            if row_m and row_m['rel_path']:
                rel_clean = str(row_m['rel_path']).replace('\\', '/').strip().rstrip('/')
                c.execute(
                    "DELETE FROM user_watchlist WHERE LOWER(user_email) = LOWER(?) AND (item_key = ? OR media_path = ?)",
                    (user_email, rel_clean, rel_clean),
                )
        conn.commit()
        for ck in (user_email, f"{user_email}::kid", 'public', 'public::kid'):
            cached_bib = BIB_CACHE_BY_OWNER.get(ck)
            if cached_bib and isinstance(cached_bib.get('files'), list):
                for item in cached_bib['files']:
                    if str(item.get('id')) == str(media_id):
                        item['progress_seconds'] = progress
                        item['duration_seconds'] = duration if file_duration > 0 else max(float(item.get('duration_seconds') or 0), duration)
                        item['is_finished'] = bool(is_finished)
                        break
        return jsonify({
            "ok": True,
            "is_finished": bool(is_finished),
            "progress_seconds": progress,
            "duration_seconds": duration,
        })
    except Exception as e:
        print(f"Error saving progress: {e}")
        return jsonify({"ok": False, "error": str(e)}), 200
    finally:
        if conn:
            conn.close()


@api_bp.route('/api/progress/series')
def get_series_resume():
    """Get the resume point for a series (last watched episode for the current user).
       Query: ?tmdb_id=12345
    """
    conn = None
    try:
        user_email = get_user_from_request(request) or 'anonymous'
        tmdb_id = request.args.get('tmdb_id')

        if not tmdb_id:
            return jsonify({"error": "Missing tmdb_id"}), 400

        conn = get_db()
        c = conn.cursor()

        # Find all media items belonging to this series (by tmdb_id)
        c.execute("""
            SELECT m.id, m.rel_path, m.title, m.folder, m.tmdb_title, m.folder_type,
                   p.progress_seconds, p.duration_seconds, p.is_finished, p.last_watched
            FROM media m
            LEFT JOIN user_progress p ON p.media_id = m.id AND p.user_email = ?
            WHERE m.tmdb_id = ? AND m.media_type = 'video' AND COALESCE(m.is_hidden, 0) = 0
        """, (user_email, tmdb_id))
        rows = sorted(c.fetchall(), key=lambda r: _natural_episode_sort_key(r['rel_path'], r['title']))

        if not rows:
            return jsonify({"has_progress": False, "first_episode": None})

        # Find the last watched non-finished episode, or the first unfinished one
        last_watched = None
        first_unfinished = None
        all_episodes = []

        for row in rows:
            ep = {
                "id": row["id"],
                "path": row["rel_path"],
                "title": row["title"],
                "folder": row["folder"],
                "progress_seconds": row["progress_seconds"] or 0,
                "duration_seconds": row["duration_seconds"] or 0,
                "is_finished": bool(row["is_finished"]),
                "last_watched": row["last_watched"] or 0
            }
            all_episodes.append(ep)

            if ep["last_watched"] > 0:
                if last_watched is None or ep["last_watched"] > last_watched["last_watched"]:
                    last_watched = ep
            if not ep["is_finished"] and first_unfinished is None:
                first_unfinished = ep

        # Determine resume point
        resume_episode = None
        if last_watched and not last_watched["is_finished"]:
            resume_episode = last_watched
        elif last_watched and last_watched["is_finished"]:
            # Find the next episode after the last finished one
            idx = next((i for i, e in enumerate(all_episodes) if e["id"] == last_watched["id"]), -1)
            if idx >= 0 and idx + 1 < len(all_episodes):
                resume_episode = all_episodes[idx + 1]
        if not resume_episode:
            resume_episode = first_unfinished or all_episodes[0]

        return jsonify({
            "has_progress": last_watched is not None,
            "resume_episode": resume_episode,
            "total_episodes": len(all_episodes),
            "watched_count": sum(1 for e in all_episodes if e["is_finished"])
        })
    except Exception as e:
        print(f"Error getting series resume: {e}")
        return jsonify({"has_progress": False, "first_episode": None, "error": str(e)}), 200
    finally:
        if conn:
            conn.close()


@api_bp.route('/api/progress/continue-watching')
def get_continue_watching():
    """Return smart Continue Watching items for the current user, grouping series and suggesting next episode."""
    conn = None
    try:
        user_email = get_user_from_request(request) or 'anonymous'
        conn = get_db()
        account_kid_locked = False
        if user_email != 'anonymous':
            try:
                u_row = conn.execute("SELECT is_kid_mode FROM users WHERE email = ? COLLATE NOCASE", (user_email,)).fetchone()
                account_kid_locked = bool(u_row and u_row['is_kid_mode'])
            except Exception:
                pass
        is_kid_mode = account_kid_locked or (request.args.get('kid') in ('1', 'true', 'yes'))
        has_valid_pin = _has_valid_master_pin() and not is_kid_mode
        items = build_continue_watching_items(conn, user_email, limit=24)
        if not has_valid_pin:
            items = [it for it in items if not it.get('is_adult')]
        if is_kid_mode:
            from services.video_tagger import is_kid_safe_video
            items = [it for it in items if is_kid_safe_video(it)]
        return jsonify({"items": items, "is_kid_mode": is_kid_mode})
    except Exception as e:
        print(f"Error getting continue watching: {e}")
        return jsonify({"items": [], "error": str(e)}), 200
    finally:
        if conn:
            conn.close()


# ============= TMDB EXTENDED DETAILS (Live-Fetch) =============

@api_bp.route('/api/tmdb/details')
def tmdb_extended_details():
    """Get extended TMDB details (cast, overview, backdrop) without saving to DB.
       Query: ?id=12345&type=tv  (or type=movie)
    """
    tmdb_id = (request.args.get('id') or '').strip()
    media_type = (request.args.get('type') or 'tv').strip().lower()

    if not tmdb_id or not tmdb_id.isdigit():
        return jsonify({"error": "Invalid or missing id parameter"}), 400
    if media_type not in ('tv', 'movie'):
        return jsonify({"error": "Invalid type parameter"}), 400

    try:
        from services.video_tagger import get_tmdb_api_key, TMDB_BASE_URL
        tmdb_key = get_tmdb_api_key()

        # 1. Get main details + credits + keywords + videos + images in one call
        params = {
            'api_key': tmdb_key,
            'language': 'es-MX',
            'append_to_response': 'credits,keywords,videos,images,' + ('content_ratings' if media_type == 'tv' else 'release_dates'),
            'include_image_language': 'es,en,null'
        }

        endpoint = f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}"
        r = requests.get(endpoint, params=params, timeout=10)

        if r.status_code != 200:
            return jsonify({"error": "TMDB API error", "status": r.status_code}), 502

        data = r.json()
        from services.video_tagger import extract_movie_rating, extract_tv_rating
        content_rating = extract_tv_rating(data) if media_type == 'tv' else extract_movie_rating(data)

        # Extract cast (top 12)
        credits = data.get('credits', {})
        cast_raw = credits.get('cast', [])[:12]
        cast = [{
            'name': c.get('name', ''),
            'character': c.get('character', ''),
            'photo': f"https://image.tmdb.org/t/p/w185{c['profile_path']}" if c.get('profile_path') else None,
            'order': c.get('order', 99)
        } for c in cast_raw]

        # Extract crew (director / creator)
        crew_raw = credits.get('crew', [])
        directors = [c['name'] for c in crew_raw if c.get('job') in ('Director', 'Creator')][:3]

        # For TV shows, also grab creators from the main data
        if media_type == 'tv':
            creators = [c.get('name', '') for c in data.get('created_by', [])]
            if creators and not directors:
                directors = creators

        # Extract backdrop (prefer backdrop_path, fallback to first horizontal image)
        backdrop_path = data.get('backdrop_path')
        if not backdrop_path:
            img_list = data.get('images', {}).get('backdrops', [])
            if img_list and isinstance(img_list, list) and img_list[0].get('file_path'):
                backdrop_path = img_list[0]['file_path']
        backdrop = f"https://image.tmdb.org/t/p/w1280{backdrop_path}" if backdrop_path else None

        # Extract YouTube trailer
        def _pick_yt_trailer(videos_list):
            if not videos_list or not isinstance(videos_list, list):
                return None
            yt_videos = [v for v in videos_list if v.get('site') == 'YouTube' and v.get('key')]
            # 1. Trailer in Spanish
            t_es = next((v['key'] for v in yt_videos if v.get('type') == 'Trailer' and v.get('iso_639_1') in ('es', 'es-MX')), None)
            if t_es:
                return t_es
            # 2. Teaser in Spanish
            tz_es = next((v['key'] for v in yt_videos if v.get('type') == 'Teaser' and v.get('iso_639_1') in ('es', 'es-MX')), None)
            if tz_es:
                return tz_es
            # 3. Trailer in English
            t_en = next((v['key'] for v in yt_videos if v.get('type') == 'Trailer' and v.get('iso_639_1') == 'en'), None)
            if t_en:
                return t_en
            # 4. Any Trailer
            t_any = next((v['key'] for v in yt_videos if v.get('type') == 'Trailer'), None)
            if t_any:
                return t_any
            return yt_videos[0]['key'] if yt_videos else None

        trailer_key = _pick_yt_trailer(data.get('videos', {}).get('results', []))
        if not trailer_key:
            try:
                vr = requests.get(f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}/videos", params={'api_key': tmdb_key, 'language': 'en-US'}, timeout=5)
                if vr.status_code == 200:
                    trailer_key = _pick_yt_trailer(vr.json().get('results', []))
            except Exception:
                pass

        # Build response
        title = data.get('title') or data.get('name', '')
        overview = data.get('overview', '')
        genres = [g['name'] for g in data.get('genres', [])]
        year = (data.get('release_date') or data.get('first_air_date') or '')[:4]
        vote = data.get('vote_average', 0)
        seasons = data.get('number_of_seasons')
        episodes = data.get('number_of_episodes')

        # Extract collection, keywords and studios
        coll_raw = data.get('belongs_to_collection') or {}
        collection_info = None
        if coll_raw and isinstance(coll_raw, dict):
            c_name = re.sub(r'\s*[-–—]\s*Colecci[oó]n$', '', coll_raw.get('name') or '', flags=re.IGNORECASE).strip()
            collection_info = {
                'id': coll_raw.get('id'),
                'name': c_name,
                'poster': f"https://image.tmdb.org/t/p/w500{coll_raw['poster_path']}" if coll_raw.get('poster_path') else None
            }
        
        kw_obj = data.get('keywords') or {}
        kw_list = kw_obj.get('keywords') or kw_obj.get('results') or []
        keywords = [k.get('name', '').strip() for k in kw_list if isinstance(k, dict) and k.get('name')][:15]

        studios = []
        if media_type == 'tv':
            studios = [n.get('name', '').strip() for n in (data.get('networks') or []) if n.get('name')]
        if not studios:
            studios = [p.get('name', '').strip() for p in (data.get('production_companies') or []) if p.get('name')]

        return jsonify({
            "ok": True,
            "title": title,
            "overview": overview,
            "genres": genres,
            "year": year,
            "vote_average": round(vote, 1),
            "backdrop": backdrop,
            "cast": cast,
            "directors": directors,
            "seasons": seasons,
            "episodes": episodes,
            "collection": collection_info,
            "keywords": keywords,
            "studios": studios[:3],
            "trailer_key": trailer_key,
            "tagline": data.get('tagline') or '',
            "country": ', '.join((data.get('origin_country') or [])[:1]),
            "content_rating": content_rating or ''
        })

    except Exception as e:
        # El texto del error de red incluye la dirección completa, con la clave de TMDB
        print(f"Error fetching TMDB details: {type(e).__name__}")
        return jsonify({"error": "No se pudo consultar TMDB. Inténtalo de nuevo."}), 502


@api_bp.route('/library/update_video_meta', methods=['POST'])
def update_video_meta():
    data = request.get_json(silent=True) or {}
    path = data.get('path')
    is_virtual = data.get('is_virtual', False)

    admin_err = _admin_error(data)
    if admin_err:
        return admin_err

    paths_array = data.get('paths_array', [])
    if not path and not paths_array:
        return jsonify({'error': 'Falta path'}), 400

    from services.database import get_db

    # Solo se toca lo que llega en la petición: un campo ausente conserva su valor
    fields = {}
    for name in ('tmdb_title', 'tmdb_year', 'tmdb_genres', 'tmdb_overview'):
        if name in data:
            fields[name] = str(data.get(name) or '').strip()
    for name in (
        'tmdb_title_original', 'tmdb_director', 'tmdb_cast', 'tmdb_collection_name',
        'tmdb_tagline', 'tmdb_trailer', 'tmdb_keywords', 'tmdb_studio',
    ):
        if name in data:
            fields[name] = str(data.get(name) or '').strip() or None
    if 'tmdb_country' in data:
        fields['tmdb_country'] = str(data.get('tmdb_country') or '').strip().upper() or None
    if 'tmdb_vote_average' in data:
        try:
            fields['tmdb_vote_average'] = round(float(data.get('tmdb_vote_average') or 0.0), 1)
        except (TypeError, ValueError):
            fields['tmdb_vote_average'] = 0.0
    for name in ('tmdb_poster', 'tmdb_backdrop'):
        if str(data.get(name) or '').strip():
            fields[name] = str(data[name]).strip()
    try:
        tmdb_id = int(data.get('tmdb_id') or 0)
    except (TypeError, ValueError):
        tmdb_id = 0
    if tmdb_id > 0:
        fields['tmdb_id'] = tmdb_id
    if paths_array:
        # En lote, un campo en blanco significa "no cambiar"
        fields = {k: v for k, v in fields.items() if v}

    raw_rating = data.get('tmdb_rating')
    if raw_rating == 'VACIO':
        fields['tmdb_rating'] = None
    elif raw_rating or (not paths_array and raw_rating is not None):
        fields['tmdb_rating'] = raw_rating
    if data.get('is_adult') is not None:
        fields['is_adult'] = 1 if data.get('is_adult') else 0
    elif 'tmdb_rating' in fields:
        fields['is_adult'] = 1 if fields['tmdb_rating'] in config.expand_adult_ratings(config.ADULT_RATINGS) else 0

    if not fields and 'metadata_locked' not in data:
        return jsonify({'error': 'No hay ningún cambio que guardar'}), 400
    metadata_locked = 1 if data.get('metadata_locked', True) else 0
    fields['metadata_locked'] = metadata_locked

    conn = get_db()
    try:
        c = conn.cursor()
        updated = 0
        for target in (paths_array or [path]):
            clean_path = str(target or '').replace('\\', '/').strip('/')
            if not clean_path:
                continue
            where = "(rel_path = ? OR rel_path LIKE ? ESCAPE '!')"
            where_args = (clean_path, _like_children(clean_path))
            if tmdb_id > 0:
                # Es otro título: lo que el editor no muestra también era del anterior
                c.execute(
                    f"""UPDATE media SET tmdb_collection_id = NULL, tmdb_collection_poster = NULL, tmdb_keywords = NULL,
                        tmdb_studio = NULL, tmdb_alt_titles = NULL, tmdb_title_en = NULL
                        WHERE {where} AND COALESCE(tmdb_id, 0) != ?""",
                    where_args + (tmdb_id,),
                )
            c.execute(
                f"UPDATE media SET {', '.join(f'{k} = ?' for k in fields)} WHERE {where}",
                tuple(fields.values()) + where_args,
            )
            updated += c.rowcount

            if not paths_array:
                meta = {k: v for k, v in fields.items() if k not in ('is_adult', 'metadata_locked', 'tmdb_trailer')}
                meta['updated_at'] = time.time()
                insert = {'path': clean_path, 'tmdb_type': 'tv' if is_virtual else 'movie', **meta}
                c.execute(
                    f"INSERT INTO video_metadata ({', '.join(insert)}) VALUES ({', '.join('?' * len(insert))}) "
                    f"ON CONFLICT(path) DO UPDATE SET {', '.join(f'{k} = excluded.{k}' for k in meta)}",
                    tuple(insert.values()),
                )
        if not updated:
            conn.rollback()
            return jsonify({'error': 'Ese video no está en la biblioteca'}), 404
        conn.commit()

        # Limpiar cache
        global BIB_CACHE_BY_OWNER
        BIB_CACHE_BY_OWNER.clear()

        return jsonify({'success': True, 'updated': updated, 'metadata_locked': bool(metadata_locked)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@api_bp.route('/api/subtitles/search', methods=['GET'])
def search_online_subtitles():
    """Search SubDL first and retain Podnapisi as a best-effort fallback."""
    query = (request.args.get('query') or '').strip()
    year = (request.args.get('year') or '').strip()
    langs = (request.args.get('lang') or 'es,en').strip()

    if not query:
        return jsonify({'ok': False, 'error': 'Ingresa un título para buscar'}), 400

    # Limpiar tags tipo (1999) o [1080p] del query si vienen pegados
    clean_query = re.sub(r'[\(\[\{].*?[\)\]\}]', ' ', query).strip()
    clean_query = re.sub(r'\s+', ' ', clean_query) or query

    results = []
    provider_errors = []
    headers = {
        'Accept': 'application/json',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) KrakenMediaServer/4.99'
    }

    runtime = _load_runtime_config()
    subdl_key = (os.getenv('SUBDL_API_KEY') or runtime.get('subdl_api_key') or '').strip()

    if subdl_key:
        try:
            subdl_response = requests.get(
                'https://api.subdl.com/api/v2/subtitles/search',
                params={'film_name': clean_query, 'languages': langs, 'unpack': 1},
                headers={**headers, 'Authorization': f'Bearer {subdl_key}'},
                timeout=15
            )
            if subdl_response.status_code == 200:
                payload = subdl_response.json()
                for item in payload.get('subtitles', [])[:30]:
                    lang_code = str(item.get('lang') or item.get('language') or '').strip().lower().replace('_', '-')
                    if lang_code in {'spanish', 'español', 'castilian', 'spa', 'esp'} or lang_code.startswith(('es-', 'spa-')):
                        lang_code = 'es'
                    elif lang_code in {'english', 'inglés', 'eng', 'en-us', 'en-gb'}:
                        lang_code = 'en'

                    subtitle_id = item.get('n_id') or item.get('id')
                    direct_url = item.get('url') or item.get('download_url')
                    if isinstance(direct_url, str) and direct_url.startswith('/'):
                        direct_url = f'https://dl.subdl.com{direct_url}'
                    download_url = direct_url or (
                        f'https://api.subdl.com/api/v2/subtitles/{subtitle_id}/download?format=zip'
                        if subtitle_id else ''
                    )
                    if not download_url:
                        continue

                    results.append({
                        'id': str(subtitle_id or ''),
                        'title': clean_query,
                        'year': year,
                        'release': item.get('release_name') or item.get('name') or clean_query,
                        'lang': lang_code,
                        'downloads': item.get('downloads') or item.get('download_count') or 0,
                        'provider': 'SubDL',
                        'download_url': download_url
                    })
            else:
                detail = ''
                try:
                    detail = (subdl_response.json().get('error') or {}).get('message', '')
                except (ValueError, AttributeError):
                    pass
                provider_errors.append({
                    'provider': 'SubDL',
                    'message': detail or f'HTTP {subdl_response.status_code}'
                })
        except Exception as e:
            provider_errors.append({'provider': 'SubDL', 'message': str(e)})
    else:
        provider_errors.append({
            'provider': 'SubDL',
            'message': 'Falta configurar la API key de SubDL en Configuración > General.'
        })

    def _fetch_podnapisi(q, y=''):
        params = {'keywords': q, 'language': langs}
        if y and y.isdigit():
            params['year'] = y
        r = requests.get(
            'https://www.podnapisi.net/subtitles/search/advanced',
            params=params,
            headers=headers,
            timeout=10
        )
        r.raise_for_status()
        return r.json().get('data', [])

    def _needs_podnapisi_fallback():
        requested_languages = {code.strip().lower() for code in langs.split(',') if code.strip()}
        if requested_languages.intersection({'es', 'spa', 'spanish'}):
            return not any(str(item.get('lang') or '').lower().startswith(('es', 'spa')) for item in results)
        return not results

    try:
        # An English-only SubDL response is not complete for Kraken's default es,en search.
        data = _fetch_podnapisi(clean_query, year) if _needs_podnapisi_fallback() else []
        if not data and year:
            data = _fetch_podnapisi(clean_query, '') if _needs_podnapisi_fallback() else []

        for item in data[:30]:
            movie_info = item.get('movie') or {}
            releases = item.get('custom_releases') or []
            lang_code = (item.get('language') or 'es').lower()
            dl_path = item.get('download') or ''
            if not dl_path:
                continue
            dl_url = f"https://www.podnapisi.net{dl_path}" if dl_path.startswith('/') else dl_path
            stats = item.get('stats') or {}
            release_label = releases[0] if releases else (movie_info.get('title') or clean_query)
            results.append({
                'id': item.get('id', ''),
                'title': movie_info.get('title') or clean_query,
                'year': movie_info.get('year') or year or '',
                'release': release_label,
                'lang': lang_code,
                'downloads': stats.get('downloads', 0),
                'provider': 'Podnapisi',
                'download_url': dl_url
            })
    except Exception as e:
        provider_errors.append({'provider': 'Podnapisi', 'message': str(e)})
        print(f"⚠️ Error buscando subtítulos en Podnapisi: {e}")

    # Ordenar priorizando Español ('es') primero y luego mayor número de descargas
    results.sort(key=lambda x: (0 if x['lang'].startswith('es') else 1, -(x.get('downloads') or 0)))

    return jsonify({
        'ok': True,
        'results': results[:40],
        'query_used': clean_query,
        'provider_errors': provider_errors
    })


@api_bp.route('/api/subtitles/download', methods=['POST'])
def download_online_subtitle():
    """Descarga un archivo ZIP/SRT de subtítulos, lo convierte a UTF-8 y lo guarda junto al video."""
    import zipfile
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err
    video_path = (data.get('video_path') or '').strip()
    download_url = (data.get('download_url') or '').strip()
    lang = (data.get('lang') or 'es').strip().lower()

    if not video_path or not download_url:
        return jsonify({'ok': False, 'error': 'Faltan parámetros video_path o download_url'}), 400

    # Validar URL permitida
    parsed_download_url = urllib.parse.urlparse(download_url)
    allowed_hosts = {'www.podnapisi.net', 'dl.subdl.com', 'api.subdl.com'}
    if parsed_download_url.scheme != 'https' or parsed_download_url.hostname not in allowed_hosts:
        return jsonify({'ok': False, 'error': 'Proveedor de subtítulos no permitido'}), 400

    try:
        base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
        target = (base_dir / unquote(video_path).lstrip('/\\')).resolve()
        target.relative_to(base_dir)

        # Si el usuario abrió el editor sobre una carpeta virtual de película, buscar el primer video dentro
        if target.is_dir():
            video_exts = {'.mkv', '.mp4', '.avi', '.mov', '.webm', '.m4v'}
            vids = sorted([p for p in target.iterdir() if p.is_file() and p.suffix.lower() in video_exts])
            if not vids:
                return jsonify({'ok': False, 'error': 'No se encontró archivo de video en la carpeta'}), 404
            target = vids[0]
        elif not target.is_file():
            return jsonify({'ok': False, 'error': 'El archivo de video no existe en disco'}), 404

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) KrakenMediaServer/4.99'
        }
        if parsed_download_url.hostname == 'api.subdl.com':
            runtime = _load_runtime_config()
            subdl_key = (os.getenv('SUBDL_API_KEY') or runtime.get('subdl_api_key') or '').strip()
            if not subdl_key:
                return jsonify({'ok': False, 'error': 'Falta configurar la API key de SubDL en Kraken'}), 503
            headers['Authorization'] = f'Bearer {subdl_key}'
        resp = requests.get(download_url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return jsonify({'ok': False, 'error': f'Error HTTP {resp.status_code} al descargar subtítulo'}), 502

        raw_bytes = resp.content
        if 'json' in (resp.headers.get('Content-Type') or '').lower():
            try:
                download_payload = resp.json()
                resolved_url = download_payload.get('url') or download_payload.get('download_url')
                if not resolved_url:
                    return jsonify({'ok': False, 'error': download_payload.get('error', {}).get('message', 'SubDL no devolvió el archivo de subtítulos')}), 502
                parsed_resolved = urllib.parse.urlparse(resolved_url)
                if parsed_resolved.scheme != 'https' or parsed_resolved.hostname not in {'dl.subdl.com', 'api.subdl.com'}:
                    return jsonify({'ok': False, 'error': 'SubDL devolvió un enlace de descarga no permitido'}), 502
                file_response = requests.get(resolved_url, headers={'User-Agent': headers['User-Agent']}, timeout=20)
                file_response.raise_for_status()
                raw_bytes = file_response.content
            except (ValueError, requests.RequestException) as exc:
                return jsonify({'ok': False, 'error': f'No se pudo obtener el archivo de SubDL: {exc}'}), 502
        srt_bytes = None

        # Extraer .srt si viene en archivo .zip
        if zipfile.is_zipfile(io.BytesIO(raw_bytes)):
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                srt_names = [n for n in zf.namelist() if n.lower().endswith(('.srt', '.vtt', '.ass')) and not n.startswith('__MACOSX')]
                if not srt_names:
                    return jsonify({'ok': False, 'error': 'El ZIP descargado no contiene archivos .srt'}), 422
                # Preferir .srt
                srt_names.sort(key=lambda n: (0 if n.lower().endswith('.srt') else 1, len(n)))
                srt_bytes = zf.read(srt_names[0])
        else:
            srt_bytes = raw_bytes

        # Normalizar codificación a UTF-8 limpio
        if srt_bytes.startswith(b'\xef\xbb\xbf'):
            srt_bytes = srt_bytes[3:]
        try:
            text_utf8 = srt_bytes.decode('utf-8')
        except UnicodeDecodeError:
            try:
                text_utf8 = srt_bytes.decode('cp1252')
            except UnicodeDecodeError:
                text_utf8 = srt_bytes.decode('latin-1', errors='replace')
        text_utf8 = normalize_srt(text_utf8)

        lang_tag = 'es' if lang.startswith('es') else ('en' if lang.startswith('en') else lang[:3])
        out_filename = f"{target.stem}.{lang_tag}.srt"
        out_path = target.parent / out_filename
        out_path.write_text(text_utf8, encoding='utf-8')

        global BIB_CACHE_BY_OWNER
        BIB_CACHE_BY_OWNER.clear()

        return jsonify({
            'ok': True,
            'filename': out_filename,
            'saved_to': str(out_path.relative_to(base_dir)).replace('\\', '/')
        })
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500



# ══════════════════════════════════════════════════════════════════════════════
# SECURE EPHEMERAL SHARE LINKS (/share/<token>) — AUDIO & VIDEO (CINE SHARE)
# ══════════════════════════════════════════════════════════════════════════════

_SHARE_AUDIO_EXTS = ('.mp3', '.flac', '.m4a', '.wav', '.ogg', '.opus', '.aac')
_SHARE_VIDEO_EXTS = ('.mp4', '.mkv', '.webm', '.m4v', '.mov', '.avi')
_SHARE_EP_RE = re.compile(r'(?:S(\d{1,2})\s*[.\-_ ]?\s*E(\d{1,3})|\b(\d{1,2})x(\d{1,3})\b)', re.IGNORECASE)


def _extract_media_episode_info(row):
    """Detecta si una fila de media es capítulo y devuelve (is_episode, episode_label, series_name)."""
    def _g(key, default=''):
        try:
            v = row[key]
            return default if v is None else v
        except (KeyError, IndexError, TypeError):
            return default

    folder_type = str(_g('folder_type', '')).lower()
    rel_path = str(_g('rel_path', '')).replace('\\', '/')
    filename = str(_g('filename', '') or os.path.basename(rel_path))
    m = _SHARE_EP_RE.search(filename) or _SHARE_EP_RE.search(rel_path)
    ep_label = ''
    if m:
        s_num = int(m.group(1) or m.group(3) or 0)
        e_num = int(m.group(2) or m.group(4) or 0)
        ep_label = f"S{s_num:02d}E{e_num:02d}"
    is_ep = bool(ep_label) or folder_type == 'series'
    series_name = ''
    if is_ep:
        parts = [p for p in rel_path.split('/') if p]
        if len(parts) >= 3:
            # Quitar carpeta de temporada si existe
            parent = parts[-2]
            if re.match(r'^(?:temporadas?|seasons?|temp|s\d{1,2}|t\d{1,2}|ovas?|oads?|onas?|especiales?|specials?)$', parent, re.IGNORECASE):
                series_name = parts[-3]
            else:
                series_name = parent
        elif len(parts) == 2:
            series_name = parts[0]
        tmdb_t = str(_g('tmdb_title', '')).strip()
        if tmdb_t and not _SHARE_EP_RE.search(tmdb_t):
            series_name = tmdb_t
    return is_ep, ep_label, series_name


def _get_public_base_url():
    runtime = _load_runtime_config()
    public_url = (
        runtime.get('public_url')
        or getattr(config, 'PUBLIC_SERVER_URL', '')
        or getattr(config, 'CAST_PUBLIC_URL', '')
        or ''
    ).strip().rstrip('/')
    return public_url if public_url else request.host_url.rstrip('/')


def _resolve_share_video_cover_path(row, want_backdrop=False):
    """Busca tmdb_backdrop o tmdb_poster local dentro de THUMBNAILS_FOLDER."""
    def _g(key):
        try:
            return row[key]
        except (KeyError, IndexError, TypeError):
            return None

    candidates = []
    if want_backdrop:
        candidates.extend([_g('tmdb_backdrop'), _g('tmdb_poster')])
    else:
        candidates.extend([_g('tmdb_poster'), _g('tmdb_backdrop')])

    thumbs_root = Path(THUMBNAILS_FOLDER).resolve()
    for raw in candidates:
        val = str(raw or '').strip()
        if not val or val.startswith(('http://', 'https://')):
            continue
        fname = os.path.basename(val.replace('\\', '/'))
        if not fname:
            continue
        cand = (thumbs_root / fname).resolve()
        try:
            cand.relative_to(thumbs_root)
        except ValueError:
            continue
        if cand.is_file():
            return str(cand)
    return None


def _serve_safe_video_subtitle(full_video_path, video_rel_path, idx):
    """Sirve de forma segura un subtítulo externo o embebido por índice como WebVTT limpio."""
    import hashlib
    import subprocess
    from services.subtitles import normalize_vtt
    from routes.hls import _build_combined_subtitles, _find_external_subtitles
    from routes.hls import hls_transcoder

    if idx < 0:
        return Response("Subtítulo inválido", status=400)

    analysis = hls_transcoder.analyze_media(full_video_path) or {}
    subs = _build_combined_subtitles(
        full_video_path,
        media_id=None,
        token=None,
        video_rel_path=video_rel_path,
        analysis=analysis,
        prefer_srt=False,
    )
    if idx >= len(subs):
        return Response("Subtítulo no encontrado", status=404)

    chosen = subs[idx]
    raw_content = ''
    if chosen.get('external'):
        ext_list = _find_external_subtitles(full_video_path)
        target_ext = None
        for e in ext_list:
            if (chosen.get('stream_index') is not None and e.get('stream_index') == chosen.get('stream_index')) or (
                e.get('url') and e.get('url') == chosen.get('url')
            ):
                target_ext = e
                break
        if target_ext is None and idx < len(ext_list):
            target_ext = ext_list[idx]
        if target_ext and target_ext.get('url'):
            u = target_ext['url'].split('?', 1)[0]
            if u.startswith('/descargas/'):
                rel_sub = unquote(u[len('/descargas/'):]).lstrip('/\\')
                try:
                    sub_path = utils.validar_path(rel_sub)
                    if sub_path.is_file():
                        raw_content = sub_path.read_text(encoding='utf-8', errors='replace')
                except ValueError:
                    return Response("Acceso denegado", status=403)
    else:
        sub_index = None
        url_str = str(chosen.get('url') or '')
        m_idx = re.search(r'/subtitle/(\d+)\.', url_str)
        if m_idx:
            sub_index = int(m_idx.group(1))
        if sub_index is None:
            embedded = analysis.get('embedded_subtitles') or []
            for emb in embedded:
                if emb.get('stream_index') == chosen.get('stream_index'):
                    sub_index = int(emb.get('sub_index') or 0)
                    break
        if sub_index is None:
            return Response("Subtítulo embebido no disponible", status=404)

        subs_cache_dir = os.path.join(config.HLS_TEMP_DIR, "subs_cache")
        os.makedirs(subs_cache_dir, exist_ok=True)
        cache_key = hashlib.md5(f"{full_video_path}:{sub_index}:clean_v2.vtt".encode('utf-8', errors='ignore')).hexdigest()
        cached_file = os.path.join(subs_cache_dir, f"{cache_key}.vtt")
        if not os.path.isfile(cached_file) or os.path.getsize(cached_file) == 0:
            cmd = [
                config.FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
                "-i", full_video_path,
                "-map", f"0:s:{sub_index}",
                "-f", "webvtt",
                cached_file,
            ]
            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45, **kwargs)
            except Exception:
                return Response("Error extrayendo subtítulo", status=500)
        if os.path.isfile(cached_file) and os.path.getsize(cached_file) > 0:
            with open(cached_file, 'r', encoding='utf-8', errors='replace') as sf:
                raw_content = sf.read()

    if not raw_content.strip():
        return Response("Subtítulo vacío", status=404)

    cleaned = normalize_vtt(raw_content)
    resp = Response(cleaned, status=200, mimetype='text/vtt; charset=utf-8')
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Cache-Control'] = 'public, max-age=300'
    return resp


def _rewrite_public_subtitles(subs, prefix):
    """Reescribe URLs internas de subtítulos a un endpoint público seguro sin rutas del disco."""
    out = []
    for i, s in enumerate(subs or []):
        out.append({
            'index': i,
            'language': s.get('language') or 'und',
            'title': s.get('title') or s.get('label') or f'Subtítulo {i + 1}',
            'label': s.get('title') or s.get('label') or f'Subtítulo {i + 1}',
            'external': bool(s.get('external')),
            'url': f"{prefix}/{i}.vtt",
        })
    return out


@api_bp.route('/api/share/create', methods=['POST'])
def api_create_share_link():
    """Crea un enlace compartido temporal y seguro para reproducir una canción, película o capítulo sin login."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401

    data = request.get_json() or {}
    media_id = data.get('media_id')
    path = data.get('path')

    # [AUDIT P1] Validación estricta de duración en backend (1h a 168h / 7 días máximo)
    try:
        expires_in_hours = float(data.get('expires_in_hours', 24))
    except (TypeError, ValueError):
        return jsonify({'error': 'Duración inválida'}), 400

    if expires_in_hours < 1.0 or expires_in_hours > 168.0:
        return jsonify({'error': 'La duración del enlace debe estar entre 1 y 168 horas (7 días máximo)'}), 400

    conn = get_db()
    c = conn.cursor()

    cols = (
        "id, title, artist, album, rel_path, media_type, folder_type, is_adult, is_hidden, "
        "filename, duration_sec, tmdb_title, tmdb_year, tmdb_overview, folder"
    )
    media = None
    if media_id:
        try:
            c.execute(f"SELECT {cols} FROM media WHERE id = ?", (int(media_id),))
            media = c.fetchone()
        except Exception:
            pass
    if not media and path:
        norm = path.replace('\\', '/').lstrip('/')
        c.execute(
            f"SELECT {cols} FROM media WHERE rel_path = ? OR rel_path = ? OR filename = ?",
            (norm, path, os.path.basename(path)),
        )
        media = c.fetchone()

    if not media:
        conn.close()
        return jsonify({'error': 'Pista multimedia no encontrada'}), 404

    # [AUDIT P1] Prohibir estrictamente saltarse la protección de contenido oculto o +18
    if bool(media['is_hidden']) or bool(media['is_adult']):
        conn.close()
        return jsonify({'error': 'No se permite compartir contenido protegido o privado'}), 403

    media_type_raw = (media['media_type'] or '').lower()
    rel_path_lower = (media['rel_path'] or '').lower()
    is_audio_file = rel_path_lower.endswith(_SHARE_AUDIO_EXTS)
    is_video_file = rel_path_lower.endswith(_SHARE_VIDEO_EXTS)
    if media_type_raw == 'video' or is_video_file:
        resolved_type = 'video'
    elif media_type_raw == 'audio' or is_audio_file:
        resolved_type = 'audio'
    else:
        conn.close()
        return jsonify({'error': 'Tipo de archivo no permitido en enlaces públicos'}), 400

    actual_media_id = media['id']
    token = secrets.token_urlsafe(16)
    expires_at = time.time() + (expires_in_hours * 3600)

    c.execute("""
        INSERT INTO shared_links (token, media_id, created_by, created_at, expires_at, views_count, media_type)
        VALUES (?, ?, ?, ?, ?, 0, ?)
    """, (token, actual_media_id, user_email, time.time(), expires_at, resolved_type))
    conn.commit()
    conn.close()

    base_url = _get_public_base_url()
    share_url = f"{base_url}/share/{token}"
    is_ep, ep_label, series_name = _extract_media_episode_info(media) if resolved_type == 'video' else (False, '', '')

    token_masked = token[:4] + '...' + token[-4:]
    security_logger.info(
        f'SHARE LINK CREATED: by={user_email} token={token_masked} media_id={actual_media_id} type={resolved_type} exp_hours={expires_in_hours}'
    )
    return jsonify({
        'ok': True,
        'token': token,
        'share_url': share_url,
        'path': f"/share/{token}",
        'expires_at': expires_at,
        'duration_hours': expires_in_hours,
        'title': media['title'] or media['tmdb_title'] or media['filename'],
        'artist': (series_name or media['artist'] or ('Kraken Cine' if resolved_type == 'video' else 'Desconocido')),
        'media_type': resolved_type,
        'year': media['tmdb_year'] or '',
        'overview': media['tmdb_overview'] or '',
        'folder': media['folder'] or '',
        'is_episode': is_ep,
        'episode_label': ep_label,
    })


@api_bp.route('/api/share/list', methods=['GET'])
def api_list_shares():
    """Lista los enlaces compartidos del usuario actual o todos si es superadmin."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT is_superadmin FROM users WHERE email = ? COLLATE NOCASE", (user_email,))
    u = c.fetchone()
    is_admin = bool(u['is_superadmin']) if u else False

    sel = """
        SELECT s.*, m.title, m.artist, m.album, m.rel_path, m.folder, m.folder_type,
               m.tmdb_title, m.tmdb_year, m.filename
        FROM shared_links s
        LEFT JOIN media m ON s.media_id = m.id
    """
    if is_admin:
        c.execute(sel + " ORDER BY s.created_at DESC")
    else:
        c.execute(sel + " WHERE s.created_by = ? COLLATE NOCASE ORDER BY s.created_at DESC", (user_email,))

    rows = c.fetchall()
    conn.close()

    base_url = _get_public_base_url()
    now = time.time()
    items = []
    for r in rows:
        mtype = (r['media_type'] or 'audio').lower()
        is_ep, ep_label, series_name = _extract_media_episode_info(r) if mtype == 'video' else (False, '', '')
        items.append({
            'token': r['token'],
            'media_id': r['media_id'],
            'title': r['title'] or r['tmdb_title'] or 'Desconocido',
            'artist': (series_name or r['artist'] or ('Kraken Cine' if mtype == 'video' else 'Desconocido')),
            'album': r['album'] or '',
            'folder': r['folder'] or '',
            'tmdb_title': r['tmdb_title'] or '',
            'tmdb_year': r['tmdb_year'] or '',
            'is_episode': is_ep,
            'episode_label': ep_label,
            'created_by': r['created_by'],
            'created_at': r['created_at'],
            'expires_at': r['expires_at'],
            'is_expired': now > r['expires_at'],
            'views_count': r['views_count'] or 0,
            'media_type': mtype,
            'share_url': f"{base_url}/share/{r['token']}",
        })

    return jsonify({'items': items})


@api_bp.route('/api/share/<token>', methods=['DELETE'])
def api_delete_share(token):
    """Elimina o revoca un enlace compartido."""
    user_email = get_user_from_request(request)
    if not user_email:
        return jsonify({'error': 'No autorizado'}), 401

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT is_superadmin FROM users WHERE email = ? COLLATE NOCASE", (user_email,))
    u = c.fetchone()
    is_admin = bool(u['is_superadmin']) if u else False

    if is_admin:
        c.execute("DELETE FROM shared_links WHERE token = ?", (token,))
    else:
        c.execute("DELETE FROM shared_links WHERE token = ? AND created_by = ? COLLATE NOCASE", (token, user_email))

    deleted = c.rowcount > 0
    conn.commit()
    conn.close()

    security_logger.info(f'SHARE LINK REVOKED: by={user_email} token={token[:4]}... deleted={deleted}')
    return jsonify({'ok': True, 'deleted': deleted})


@api_bp.route('/share/<token>')
def share_player_view(token):
    """Página del reproductor web público standalone para enlaces compartidos (Audio o Cine Share Video)."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.*, m.title, m.artist, m.album, m.tmdb_title, m.tmdb_year, m.tmdb_overview,
               m.rel_path, m.duration_sec, m.filename, m.folder, m.folder_type,
               m.tmdb_poster, m.tmdb_backdrop
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    item = c.fetchone()

    template_file = os.path.join(config.BASE_DIR, 'templates', 'share_player.html')
    if not os.path.isfile(template_file):
        conn.close()
        return "Template de reproductor compartido no encontrado", 500

    with open(template_file, 'r', encoding='utf-8') as f:
        tpl_html = f.read()

    base_url = _get_public_base_url()
    share_url = f"{base_url}/share/{token}"
    cover_url = f"{base_url}/share/{token}/cover"
    backdrop_url = f"{base_url}/share/{token}/cover?kind=backdrop"

    now = time.time()
    if not item:
        conn.close()
        return render_template_string(
            tpl_html,
            is_expired=True,
            media_type='audio',
            title="Enlace no disponible",
            artist="Kraken",
            album="",
            year="",
            overview="",
            episode_label="",
            is_episode=False,
            series_name="",
            share_url=share_url,
            cover_url=f"{base_url}/static/default_cover.jpg",
            backdrop_url=f"{base_url}/static/default_cover.jpg",
        ), 404

    mtype = (item['media_type'] or 'audio').lower()
    if mtype not in ('audio', 'video'):
        mtype = 'video' if (item['rel_path'] or '').lower().endswith(_SHARE_VIDEO_EXTS) else 'audio'

    if now > item['expires_at']:
        conn.close()
        return render_template_string(
            tpl_html,
            is_expired=True,
            media_type=mtype,
            title=item['title'] or item['filename'],
            artist=item['artist'] or "Kraken",
            album=item['album'] or "",
            year=item['tmdb_year'] or "",
            overview="",
            episode_label="",
            is_episode=False,
            series_name="",
            share_url=share_url,
            cover_url=f"{base_url}/static/default_cover.jpg",
            backdrop_url=f"{base_url}/static/default_cover.jpg",
        ), 410

    c.execute("UPDATE shared_links SET views_count = COALESCE(views_count, 0) + 1 WHERE token = ?", (token,))
    conn.commit()
    conn.close()

    is_ep, ep_label, series_name = _extract_media_episode_info(item) if mtype == 'video' else (False, '', '')
    display_title = item['title'] or item['tmdb_title'] or item['filename']
    display_artist = (series_name or item['artist'] or ('Kraken Cine' if mtype == 'video' else 'Kraken System'))
    display_album = item['album'] or ''
    display_year = item['tmdb_year'] or ''
    display_overview = item['tmdb_overview'] or ''

    dev_n, dev_t = _infer_device_from_ua(request.headers.get('User-Agent', ''))
    record_user_activity(
        event_type='share_open',
        user_email=item['created_by'] or '',
        title=display_title,
        subtitle=f"Enlace /share ({mtype}) abierto · {display_artist}",
        media_path=item['rel_path'] or '',
        media_type=mtype,
        device_name=dev_n,
        device_type=dev_t,
        ip_address=_get_client_ip(),
        dedup_seconds=15,
    )

    return render_template_string(
        tpl_html,
        is_expired=False,
        token=token,
        media_type=mtype,
        title=display_title,
        artist=display_artist,
        album=display_album,
        year=display_year,
        overview=display_overview,
        episode_label=ep_label,
        is_episode=is_ep,
        series_name=series_name,
        share_url=share_url,
        cover_url=cover_url,
        backdrop_url=backdrop_url,
        duration_sec=item['duration_sec'] or 0,
        expires_at=item['expires_at'],
    )


def _stop_share_session(sid, media_id):
    """Detiene y borra una conversión abierta desde un enlace compartido de ese mismo video."""
    from routes.hls import stop_hls_session
    sid = (sid or '').strip()
    if not sid.startswith('shr_'):
        return False
    with state.HLS_LOCK:
        cand = state.HLS_SESSIONS.get(sid)
        if not cand or str(cand.get('media_id') or '') != str(media_id or ''):
            return False
    stop_hls_session(sid)
    return True


@api_bp.route('/share/<token>/stop', methods=['POST'])
def share_video_stop(token):
    """Avisa que se cerró la página compartida. Vale también con el enlace ya expirado."""
    conn = get_db()
    row = conn.execute("SELECT media_id FROM shared_links WHERE token = ?", (token,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Enlace no encontrado'}), 404
    return jsonify({'ok': True, 'stopped': _stop_share_session(request.args.get('sid'), row['media_id'])})


@api_bp.route('/share/<token>/playback')
def share_video_playback(token):
    """Inicializa reproducción segura (Direct Play o HLS) para un enlace compartido de video."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.expires_at, s.media_id, s.media_type, m.rel_path, m.title, m.duration_sec, m.is_adult, m.is_hidden
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    row = c.fetchone()
    conn.close()

    if not row:
        return jsonify({'error': 'Enlace no encontrado'}), 404
    now = time.time()
    if now > row['expires_at']:
        return jsonify({'error': 'Enlace expirado'}), 410
    if bool(row['is_adult']) or bool(row['is_hidden']):
        return jsonify({'error': 'Contenido protegido'}), 403

    rel_path = (row['rel_path'] or '').replace('\\', '/').lstrip('/')
    try:
        full_path = utils.validar_path(rel_path)
    except ValueError:
        return jsonify({'error': 'Acceso denegado'}), 403
    if not full_path.is_file():
        return jsonify({'error': 'Archivo no encontrado'}), 404

    from routes.hls import hls_transcoder
    from routes.hls import _launch_hls_or_direct, _build_combined_subtitles

    quality = hls_transcoder.normalize_quality(request.args.get('quality', 'original'))
    try:
        audio_track = max(0, int(request.args.get('audio_track', 0) or 0))
    except (TypeError, ValueError):
        audio_track = 0
    try:
        start_time = max(0.0, float(request.args.get('start', 0) or 0))
    except (TypeError, ValueError):
        start_time = 0.0

    # Si el reproductor pide cambiar calidad/audio, limpiar la sesión shr_ previa del mismo video
    _stop_share_session(request.args.get('prev_sid'), row['media_id'])

    # Emitir stream_token efímero atado únicamente a este media_id
    stream_tok = f"shr_{secrets.token_urlsafe(18)}"
    tok_exp = min(float(row['expires_at']), now + 14400.0)
    token_data = {
        'media_id': row['media_id'],
        'rel_path': rel_path,
        'expires': tok_exp,
        'max_expires': float(row['expires_at']),
        'adult_authorized': False,
        'user_email': '',
        'username': 'Invitado Share',
        'sessions': [],
        'share_token': token,
    }
    state.STREAM_TOKENS[stream_tok] = token_data

    analysis = hls_transcoder.analyze_media(str(full_path)) or {}
    ext = full_path.suffix.lower()
    can_direct_share = (
        quality == 'original'
        and audio_track == 0
        and ext in ('.mp4', '.m4v', '.webm')
        and bool(analysis.get('direct_play'))
        and not bool(analysis.get('needs_audio_transcode'))
    )

    if can_direct_share:
        raw_subs = _build_combined_subtitles(str(full_path), video_rel_path=rel_path, analysis=analysis)
        subs = _rewrite_public_subtitles(raw_subs, f"/share/{token}/subtitle")
        return jsonify({
            'ok': True,
            'direct_play': True,
            'url': f"/share/{token}/stream",
            'quality': quality,
            'duration': float(row['duration_sec'] or analysis.get('duration') or 0.0),
            'start_time': start_time,
            'audio_tracks': analysis.get('audio_tracks') or [],
            'selected_audio_track': 0,
            'subtitle_tracks': subs,
            'token': stream_tok,
        })

    session_id = f"shr_{secrets.token_hex(6)}"
    session_dir = os.path.join(config.HLS_TEMP_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    resp_data, status_code = _launch_hls_or_direct(
        session_id=session_id,
        session_dir=session_dir,
        full_video_path=str(full_path),
        video_path=rel_path,
        video_duration=float(row['duration_sec'] or analysis.get('duration') or 0.0),
        selected_audio_track=audio_track,
        start_time=start_time,
        media_id=row['media_id'],
        token=stream_tok,
        token_data=token_data,
        force_hls=True,
        client_ctx={
            'user_email': '',
            'username': 'Invitado Share',
            'device_name': 'Enlace Compartido',
            'device_type': 'web',
            'ip_address': _get_client_ip(),
        },
        media_title=row['title'] or full_path.name,
        quality=quality,
    )
    if status_code != 200:
        return jsonify(resp_data), status_code

    raw_url = str(resp_data.get('url') or '')
    if resp_data.get('direct_play'):
        resp_data['url'] = f"/share/{token}/stream"
    elif raw_url.startswith('/hls/') and 'token=' not in raw_url:
        resp_data['url'] = f"{raw_url}?token={stream_tok}"
    resp_data['subtitle_tracks'] = _rewrite_public_subtitles(
        resp_data.get('subtitle_tracks'), f"/share/{token}/subtitle"
    )
    resp_data['ok'] = True
    return jsonify(resp_data), 200


@api_bp.route('/share/<token>/subtitle/<int:idx>.vtt')
def share_video_subtitle(token, idx):
    """Sirve de forma segura un subtítulo WebVTT de un video compartido sin exponer rutas del disco."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.expires_at, m.rel_path, m.is_adult, m.is_hidden
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    row = c.fetchone()
    conn.close()

    if not row:
        return "Enlace no encontrado", 404
    if time.time() > row['expires_at']:
        return "Enlace expirado", 410
    if bool(row['is_adult']) or bool(row['is_hidden']):
        return "Acceso denegado", 403

    rel_path = (row['rel_path'] or '').replace('\\', '/').lstrip('/')
    try:
        full_path = utils.validar_path(rel_path)
    except ValueError:
        return "Acceso denegado", 403
    if not full_path.is_file():
        return "Archivo no encontrado", 404

    return _serve_safe_video_subtitle(str(full_path), rel_path, idx)


@api_bp.route('/share/<token>/stream')
def share_stream(token):
    """Streaming de audio o video seguro con soporte de Range 206 para el reproductor compartido."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.expires_at, m.rel_path, m.is_adult, m.is_hidden
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    row = c.fetchone()
    conn.close()

    if not row:
        return "Enlace no encontrado", 404
    if time.time() > row['expires_at']:
        return "Enlace expirado", 410
    if bool(row['is_adult']) or bool(row['is_hidden']):
        return "Acceso denegado", 403

    rel_path = row['rel_path'].replace('\\', '/').lstrip('/')
    base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
    target_path = (base_dir / rel_path).resolve()

    try:
        target_path.relative_to(base_dir)
    except ValueError:
        return "Acceso denegado", 403

    if not target_path.exists() or not target_path.is_file():
        return "Archivo multimedia no encontrado", 404

    from routes.media import serve_file_with_range, _resolve_media_mime
    mime_type = _resolve_media_mime(target_path)
    resp = serve_file_with_range(target_path, mime_type)
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp


@api_bp.route('/share/<token>/cover')
def share_cover(token):
    """Carátula/Póster/Backdrop seguro para el reproductor compartido."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.expires_at, s.media_type, m.rel_path, m.tmdb_poster, m.tmdb_backdrop
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    row = c.fetchone()
    conn.close()

    if not row:
        return "No disponible", 404
    if time.time() > row['expires_at']:
        return "Enlace expirado", 410

    want_backdrop = (request.args.get('kind') or '').strip().lower() == 'backdrop'
    mtype = (row['media_type'] or '').lower()
    if mtype == 'video' or (row['rel_path'] or '').lower().endswith(_SHARE_VIDEO_EXTS):
        img_path = _resolve_share_video_cover_path(row, want_backdrop=want_backdrop)
        if img_path:
            resp = send_file(img_path, conditional=True, max_age=86400)
            resp.headers['Access-Control-Allow-Origin'] = '*'
            return resp

    return caratula(row['rel_path'])


@api_bp.route('/share/<token>/lyrics')
def share_lyrics(token):
    """Letras seguras para el reproductor compartido."""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT s.expires_at, m.rel_path
        FROM shared_links s
        JOIN media m ON s.media_id = m.id
        WHERE s.token = ?
    """, (token,))
    row = c.fetchone()
    conn.close()

    if not row:
        return jsonify({'found': False, 'error': 'No disponible'}), 404
    if time.time() > row['expires_at']:
        return jsonify({'found': False, 'error': 'Enlace expirado'}), 410

    return lyrics(row['rel_path'], skip_access_check=True)

# ============================================================
# BACKGROUND AUTO-ENRICH WORKER (v5.0.2)
# ============================================================
def _start_auto_enrich_worker():
    def _run():
        time.sleep(12)  # Esperar inicio del servidor
        try:
            from services.database import get_db
            from services.video_tagger import get_movie_details, get_tv_details, extract_extended_tmdb_fields, download_poster, tmdb_group_filter
            import config

            conn = get_db()
            c = conn.cursor()
            c.execute('''
                SELECT DISTINCT tmdb_id, folder_type
                FROM media
                WHERE tmdb_id IS NOT NULL AND tmdb_id > 0
                  AND (tmdb_director IS NULL AND tmdb_cast IS NULL AND (tmdb_vote_average IS NULL OR tmdb_vote_average = 0))
                  AND media_type = 'video'
                  AND COALESCE(metadata_locked, 0) = 0
                LIMIT 250
            ''')
            rows = c.fetchall()
            if not rows:
                conn.close()
                return

            print(f"🚀 [Auto-Enrich] Detectados {len(rows)} títulos TMDB sin metadatos extendidos. Iniciando auto-completado...")
            updated = 0
            for r in rows:
                tid = r['tmdb_id']
                ftype = r['folder_type'] or 'movie'
                try:
                    time.sleep(0.15)
                    details = get_movie_details(tid) if ftype == 'movie' else get_tv_details(tid)
                    if not details:
                        continue
                    ext = extract_extended_tmdb_fields(details, 'movie' if ftype == 'movie' else 'tv')
                    coll_poster = None
                    if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
                        coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
                        if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                            download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
                        coll_poster = coll_file

                    c.execute(f'''
                        UPDATE media SET
                        tmdb_collection_id = ?,
                        tmdb_collection_name = ?,
                        tmdb_collection_poster = ?,
                        tmdb_director = ?,
                        tmdb_cast = ?,
                        tmdb_studio = ?,
                        tmdb_keywords = ?,
                        tmdb_vote_average = ?,
                        tmdb_country = ?,
                        tmdb_backdrop = ?
                        WHERE tmdb_id = ? AND media_type = 'video' {tmdb_group_filter(ftype)}
                    ''', (
                        ext.get('tmdb_collection_id'),
                        ext.get('tmdb_collection_name'),
                        coll_poster or ext.get('tmdb_collection_poster'),
                        ext.get('tmdb_director'),
                        ext.get('tmdb_cast'),
                        ext.get('tmdb_studio'),
                        ext.get('tmdb_keywords'),
                        ext.get('tmdb_vote_average'),
                        ext.get('tmdb_country'),
                        ext.get('tmdb_backdrop'),
                        tid
                    ))
                    conn.commit()
                    updated += 1
                except Exception as e:
                    print(f"⚠️ [Auto-Enrich] Error en tmdb_id {tid}: {e}")

            conn.close()
            if updated > 0:
                global BIB_CACHE_BY_OWNER
                BIB_CACHE_BY_OWNER.clear()
                print(f"✅ [Auto-Enrich] {updated} títulos enriquecidos en segundo plano.")
        except Exception as e:
            print(f"⚠️ [Auto-Enrich] Error general: {e}")

    threading.Thread(target=_run, daemon=True).start()


# ============= MODO FIESTA (Jukebox Colaborativo para Invitados) =============

def _get_party_base_url() -> str:
    """Devuelve la URL base (public_url o IP LAN) para que el QR y link de Modo Fiesta funcionen desde celulares."""
    try:
        runtime = _load_runtime_config()
        pub_url = (runtime.get("public_url") or getattr(config, "PUBLIC_SERVER_URL", "") or getattr(config, "CAST_PUBLIC_URL", "") or "").strip().rstrip("/")
        if pub_url:
            return pub_url
    except Exception:
        pass
    host_url = request.host_url.rstrip("/")
    if "127.0.0.1" in host_url or "localhost" in host_url:
        try:
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            lan_ip = s.getsockname()[0]
            s.close()
            default_port = str(os.environ.get('PORT') or getattr(config, 'SERVER_PORT', getattr(config, 'DEFAULT_PORT', 7777)))
            port = request.host.split(":")[1] if ":" in request.host else default_port
            return f"http://{lan_ip}:{port}"
        except Exception:
            pass
    return host_url

def _notify_party_host_sync(action='party_sync_now'):
    """Encola un ping de sincronización para el dispositivo anfitrión del Modo Fiesta."""
    try:
        from services.party_mode import party_manager
        host_sid = (party_manager.host_sid or '').strip()
        if not host_sid:
            return
        with USERS_LOCK:
            is_online = host_sid in ACTIVE_USERS
        if not is_online:
            return
        state.enqueue_session_command(
            host_sid,
            {
                'action': action,
                'time': time.time(),
                'from_name': 'Modo Fiesta',
                'from_email': '',
                'from_sid': ''
            },
            dedup_tail_action=action,
        )
    except Exception:
        pass


@api_bp.route('/api/party/toggle', methods=['POST'])
def party_toggle():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err
    enable = data.get('active')
    limit = data.get('limit_per_guest', 10)
    host_sid = data.get('host_sid')
    host_name = data.get('host_name')
    res = party_manager.toggle(enable=enable, limit_per_guest=limit, host_sid=host_sid, host_name=host_name)
    guest_url = f"{_get_party_base_url()}/fiesta"
    return jsonify({"ok": True, "guest_url": guest_url, **res})


@api_bp.route('/api/party/set-host', methods=['POST'])
def party_set_host():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err
    host_sid = str(data.get('host_sid') or '').strip()
    host_name = str(data.get('host_name') or '').strip()
    if not host_sid:
        return jsonify({"ok": False, "error": "host_sid requerido"}), 400
    res = party_manager.set_host(host_sid=host_sid, host_name=host_name)
    guest_url = f"{_get_party_base_url()}/fiesta"
    return jsonify({"ok": True, "guest_url": guest_url, **res})

@api_bp.route('/api/party/status')
def party_status():
    from services.party_mode import party_manager
    status = party_manager.get_status()
    guest_url = f"{_get_party_base_url()}/fiesta"
    return jsonify({"ok": True, "guest_url": guest_url, **status})

@api_bp.route('/fiesta')
def fiesta_page():
    from services.party_mode import party_manager
    code = request.args.get('code') or party_manager.code
    return render_template('party_guest.html', active=party_manager.active, code=code)

@api_bp.route('/api/party/search')
def party_search():
    from services.party_mode import party_manager
    from services.search_engine import smart_search_tracks

    if not party_manager.active:
        return jsonify({"ok": False, "error": "El Modo Fiesta está desactivado.", "items": []})
    q = (request.args.get('q') or '').strip()

    if q:
        cached_bib = BIB_CACHE_BY_OWNER.get('public') or next(iter(BIB_CACHE_BY_OWNER.values()), None)
        if cached_bib and isinstance(cached_bib.get('files'), list):
            candidates = [
                {
                    "id": f.get('id'),
                    "rel_path": f.get('path') or '',
                    "title": f.get('title') or '',
                    "artist": f.get('artist') or '',
                    "album": f.get('album') or '',
                    "duration_sec": f.get('duration_sec') or 0,
                    "play_count": f.get('play_count') or 0,
                    "rating": f.get('rating') or 0,
                }
                for f in cached_bib['files']
                if f.get('type') == 'audio' and not f.get('is_adult') and not f.get('is_hidden')
            ]
        else:
            conn = get_db()
            c = conn.cursor()
            c.execute('''
                SELECT rel_path, title, artist, album, duration_sec, id, play_count, rating
                FROM media
                WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0
            ''')
            candidates = [dict(r) for r in c.fetchall()]
            conn.close()
        rows = smart_search_tracks(candidates, q, limit=30)
    else:
        conn = get_db()
        c = conn.cursor()
        c.execute('''
            SELECT rel_path, title, artist, album, duration_sec, id
            FROM media
            WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0
            ORDER BY play_count DESC, rating DESC
            LIMIT 25
        ''')
        rows = c.fetchall()
        conn.close()

    items = []
    for r in rows:
        dur_sec = r['duration_sec'] or 0
        mins = int(dur_sec // 60)
        secs = int(dur_sec % 60)
        rel_path = (r['rel_path'] or '').replace('\\', '/')
        cover = f"/caratula/{rel_path}"
        items.append({
            "id": r['id'],
            "path": rel_path,
            "title": r['title'] or "Canción",
            "artist": r['artist'] or "Desconocido",
            "album": r['album'] or "",
            "duration": f"{mins}:{secs:02d}",
            "duration_sec": dur_sec,
            "cover": cover
        })
    return jsonify({"ok": True, "items": items})

@api_bp.route('/api/party/add', methods=['POST'])
def party_add():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    path = data.get('path')
    guest_name = data.get('guest_name', 'Invitado')
    guest_id = data.get('guest_id') or request.remote_addr or 'guest'

    if not path:
        return jsonify({"ok": False, "error": "Falta la ruta de la canción"}), 400

    conn = get_db()
    c = conn.cursor()
    norm_path = path.replace('\\', '/').lstrip('/')
    row = c.execute("SELECT rel_path, title, artist, album, duration_sec FROM media WHERE (rel_path = ? OR rel_path = ?) AND COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0", (norm_path, path)).fetchone()
    if not row:
        row = c.execute("SELECT rel_path, title, artist, album, duration_sec FROM media WHERE rel_path LIKE ? AND COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0 LIMIT 1", (f"%{norm_path}",)).fetchone()
    conn.close()

    if not row:
        return jsonify({"ok": False, "error": "Canción no encontrada en biblioteca"}), 404

    dur_sec = row['duration_sec'] or 0
    mins = int(dur_sec // 60)
    secs = int(dur_sec % 60)
    cover = f"/caratula/{row['rel_path'].replace(chr(92), '/')}"

    track_info = {
        "path": row['rel_path'].replace('\\', '/'),
        "title": row['title'] or "Canción",
        "artist": row['artist'] or "Desconocido",
        "album": row['album'] or "",
        "duration": f"{mins}:{secs:02d}",
        "duration_sec": dur_sec,
        "cover": cover
    }

    res = party_manager.add_to_queue(track_info, guest_name=guest_name, guest_id=guest_id)
    if res.get('ok'):
        _notify_party_host_sync('party_sync_now')
    return jsonify(res)

@api_bp.route('/api/party/vote', methods=['POST'])
def party_vote():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    item_id = data.get('item_id')
    guest_id = data.get('guest_id') or request.remote_addr or 'guest'
    if not item_id:
        return jsonify({"ok": False, "error": "Falta item_id"}), 400
    res = party_manager.vote_track(item_id, guest_id)
    if res.get('ok'):
        _notify_party_host_sync('party_sync_now')
    return jsonify(res)

@api_bp.route('/api/party/host-sync')
def party_host_sync():
    from services.party_mode import party_manager
    cursor = int(request.args.get('cursor', 0))
    res = party_manager.get_host_sync(cursor)
    return jsonify({"ok": True, **res})

@api_bp.route('/api/party/mark-consumed', methods=['POST'])
def party_mark_consumed():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err
    item_id = data.get('item_id')
    if item_id:
        party_manager.mark_consumed(item_id)
        _notify_party_host_sync('party_sync_now')
    return jsonify({"ok": True})

@api_bp.route('/api/party/clear', methods=['POST'])
def party_clear():
    from services.party_mode import party_manager
    ok, err = _require_authenticated_or_local(request.get_json(silent=True) or {})
    if not ok:
        return err
    party_manager.clear_queue()
    _notify_party_host_sync('party_sync_now')
    return jsonify({"ok": True})


_PARTY_YT_ID_RE = re.compile(r'^[A-Za-z0-9_-]{11}$')
_PARTY_MAX_EXT_DURATION = 600
_PARTY_CACHE_MAX_BYTES = 500 * 1024 * 1024
_PARTY_DL_SEM = threading.BoundedSemaphore(2)
_PARTY_SEARCH_RATE = {}
_PARTY_SEARCH_LOCK = threading.Lock()


def _party_check_web_search_rate(ip: str) -> bool:
    now = time.time()
    key = (ip or 'unknown').strip()
    with _PARTY_SEARCH_LOCK:
        hits = [ts for ts in _PARTY_SEARCH_RATE.get(key, []) if now - ts < 60.0]
        if len(hits) >= 8:
            _PARTY_SEARCH_RATE[key] = hits
            return False
        hits.append(now)
        _PARTY_SEARCH_RATE[key] = hits
        return True


def _find_party_cached_audio(yt_id: str):
    from services.party_mode import PARTY_CACHE_DIR
    if not _PARTY_YT_ID_RE.match(yt_id or '') or not os.path.isdir(PARTY_CACHE_DIR):
        return None
    for fname in os.listdir(PARTY_CACHE_DIR):
        if fname.startswith(f"{yt_id}.") and not fname.endswith('.part'):
            full = os.path.join(PARTY_CACHE_DIR, fname)
            if os.path.isfile(full) and os.path.getsize(full) > 0:
                return full
    return None


def _enforce_party_cache_quota(keep_yt_id: str = ''):
    from services.party_mode import PARTY_CACHE_DIR
    if not os.path.isdir(PARTY_CACHE_DIR):
        return
    files = []
    total = 0
    for fname in os.listdir(PARTY_CACHE_DIR):
        full = os.path.join(PARTY_CACHE_DIR, fname)
        if os.path.isfile(full):
            sz = os.path.getsize(full)
            mt = os.path.getmtime(full)
            files.append((mt, sz, fname, full))
            total += sz
    if total <= _PARTY_CACHE_MAX_BYTES:
        return
    files.sort(key=lambda x: x[0])
    for _, sz, fname, full in files:
        if keep_yt_id and fname.startswith(f"{keep_yt_id}."):
            continue
        try:
            os.remove(full)
            total -= sz
        except OSError:
            pass
        if total <= _PARTY_CACHE_MAX_BYTES:
            break


def _party_audio_mimetype(filepath: str) -> str:
    ext = os.path.splitext(filepath or '')[1].lower()
    return {
        '.m4a': 'audio/mp4', '.mp4': 'audio/mp4', '.aac': 'audio/aac',
        '.mp3': 'audio/mpeg', '.webm': 'audio/webm', '.ogg': 'audio/ogg',
        '.opus': 'audio/ogg', '.wav': 'audio/wav', '.flac': 'audio/flac',
    }.get(ext, 'audio/mp4')


def _party_ensure_browser_playable(yt_id: str):
    """Transcodifica a .m4a si YouTube entregó webm/opus (no reproducible en WebKit)."""
    found = _find_party_cached_audio(yt_id)
    if not found:
        return
    ext = os.path.splitext(found)[1].lower()
    if ext in ('.m4a', '.mp3', '.mp4', '.aac', '.wav'):
        return
    ffmpeg_bin = getattr(config, 'FFMPEG_PATH', None) or 'ffmpeg'
    out_path = os.path.join(os.path.dirname(found), f"{yt_id}.m4a")
    try:
        subprocess.run(
            [ffmpeg_bin, '-y', '-i', found, '-vn', '-c:a', 'aac', '-b:a', '160k',
             '-movflags', '+faststart', out_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True,
        )
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            try:
                os.remove(found)
            except OSError:
                pass
    except Exception:
        try:
            if os.path.isfile(out_path):
                os.remove(out_path)
        except OSError:
            pass


def _prepare_party_external_audio(item_id: str, yt_id: str):
    from services.party_mode import party_manager, PARTY_CACHE_DIR
    if not _PARTY_YT_ID_RE.match(yt_id or ''):
        party_manager.set_item_status(item_id, 'error', error='ID inválido')
        return
    with _PARTY_DL_SEM:
        try:
            existing = _find_party_cached_audio(yt_id)
            if existing:
                party_manager.set_item_status(item_id, 'ready', stream_url=f"/api/party/cache-stream/{yt_id}")
                _notify_party_host_sync('party_sync_now')
                return
            os.makedirs(PARTY_CACHE_DIR, exist_ok=True)
            ydl_opts = _build_ytdlp_base_opts()
            ydl_opts.update({
                'format': 'bestaudio[ext=m4a]/bestaudio[ext=mp4]/bestaudio',
                'outtmpl': os.path.join(PARTY_CACHE_DIR, f"{yt_id}.%(ext)s"),
                'noplaylist': True,
                'quiet': True,
                'no_warnings': True,
            })
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([f"https://www.youtube.com/watch?v={yt_id}"])
            _party_ensure_browser_playable(yt_id)
            _enforce_party_cache_quota(keep_yt_id=yt_id)
            if _find_party_cached_audio(yt_id):
                party_manager.set_item_status(item_id, 'ready', stream_url=f"/api/party/cache-stream/{yt_id}")
            else:
                party_manager.set_item_status(item_id, 'error', error='No se pudo descargar audio temporal')
        except Exception as e:
            party_manager.set_item_status(item_id, 'error', error=str(e)[:120])
        _notify_party_host_sync('party_sync_now')


@api_bp.route('/api/party/search-web')
def party_search_web():
    from services.party_mode import party_manager
    if not party_manager.active:
        return jsonify({"ok": False, "error": "El Modo Fiesta está desactivado.", "items": []})

    client_ip = _get_client_ip()
    if not _party_check_web_search_rate(client_ip):
        return jsonify({"ok": False, "error": "Espera unos segundos antes de buscar otra canción en línea.", "items": []}), 429

    q = (request.args.get('q') or '').strip()
    if len(q) < 2:
        return jsonify({"ok": False, "error": "Escribe al menos 2 caracteres.", "items": []})

    low_q = q.lower()
    if ('open.spotify.com/' in low_q or low_q.startswith('spotify:')) and ('spotify.com' in low_q or low_q.startswith('spotify:')):
        try:
            is_coll = ('/playlist/' in low_q or '/album/' in low_q or ':playlist:' in low_q or ':album:' in low_q)
            _, sp_tracks, _, _ = _extract_spotify_embed_tracks(url=q if is_coll else '', raw_text=q)
            items = []
            for tr in (sp_tracks or [])[:8]:
                t_title = (tr.get('title') or '').strip()
                t_artist = (tr.get('artist') or '').strip()
                if not t_title:
                    continue
                dur_ms = int(tr.get('duration_ms') or 0)
                dur_sec = max(0, dur_ms // 1000)
                if dur_sec > _PARTY_MAX_EXT_DURATION:
                    continue
                mins, secs = divmod(dur_sec, 60)
                items.append({
                    "source": "spotify",
                    "yt_id": "",
                    "spotify_query": f"{t_artist} - {t_title}".strip(' -'),
                    "source_url": tr.get('spotify_url') or q,
                    "title": t_title,
                    "artist": t_artist or "Spotify",
                    "duration": f"{mins}:{secs:02d}" if dur_sec > 0 else "Spotify",
                    "duration_sec": dur_sec,
                    "cover": tr.get('thumbnail') or "/assets/kraken-512.png",
                })
            return jsonify({"ok": True, "source": "spotify", "items": items})
        except Exception as e:
            return jsonify({"ok": False, "error": f"No se pudo leer Spotify: {e}", "items": []})

    try:
        search_opts = _build_ytdlp_base_opts()
        search_opts.update({
            'extract_flat': 'in_playlist',
            'ignoreerrors': True,
            'quiet': True,
            'no_warnings': True,
            'playlistend': 6,
        })
        items = []
        with yt_dlp.YoutubeDL(search_opts) as ydl:
            info = ydl.extract_info(f"ytsearch6:{q}", download=False)
        for entry in (info or {}).get('entries') or []:
            if not isinstance(entry, dict):
                continue
            vid = (entry.get('id') or '').strip()
            if not _PARTY_YT_ID_RE.match(vid):
                continue
            if entry.get('live_status') == 'is_live':
                continue
            dur_raw = entry.get('duration')
            dur_sec = int(float(dur_raw)) if dur_raw else 0
            if dur_sec > _PARTY_MAX_EXT_DURATION:
                continue
            mins, secs = divmod(dur_sec, 60)
            thumbs = entry.get('thumbnails') or []
            cover = entry.get('thumbnail') or (thumbs[-1].get('url') if thumbs and isinstance(thumbs[-1], dict) else '') or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            items.append({
                "source": "youtube",
                "yt_id": vid,
                "source_url": f"https://www.youtube.com/watch?v={vid}",
                "title": (entry.get('title') or 'Canción YouTube').strip(),
                "artist": (entry.get('uploader') or entry.get('channel') or 'YouTube').strip(),
                "duration": f"{mins}:{secs:02d}" if dur_sec > 0 else "--:--",
                "duration_sec": dur_sec,
                "cover": cover,
            })
        return jsonify({"ok": True, "source": "youtube", "items": items})
    except Exception as e:
        return jsonify({"ok": False, "error": f"Error buscando en YouTube: {e}", "items": []})


@api_bp.route('/api/party/add-external', methods=['POST'])
def party_add_external():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    if not party_manager.active:
        return jsonify({"ok": False, "error": "El Modo Fiesta está desactivado."}), 400

    yt_id = (data.get('yt_id') or '').strip()
    title = (data.get('title') or '').strip() or 'Canción'
    artist = (data.get('artist') or '').strip() or 'Desconocido'
    source = (data.get('source') or 'youtube').strip().lower()
    if source not in ('youtube', 'spotify'):
        source = 'youtube'
    source_url = (data.get('source_url') or '').strip()
    cover = (data.get('cover') or '').strip()
    guest_name = data.get('guest_name', 'Invitado')
    guest_id = data.get('guest_id') or _get_client_ip() or 'guest'
    dur_sec = int(data.get('duration_sec') or 0)

    if not yt_id:
        sp_query = (data.get('spotify_query') or f"{artist} - {title}").strip()
        try:
            cands = _find_spotify_youtube_candidates(artist, title, sp_query, is_audio_mode=True)
            if cands:
                yt_id = (cands[0].get('id') or '').strip()
                if not dur_sec and cands[0].get('duration'):
                    dur_sec = int(float(cands[0]['duration']))
        except Exception:
            yt_id = ''

    if not _PARTY_YT_ID_RE.match(yt_id):
        return jsonify({"ok": False, "error": "No se encontró un audio válido en YouTube para esa canción."}), 400
    if dur_sec > _PARTY_MAX_EXT_DURATION:
        return jsonify({"ok": False, "error": "La canción supera el límite de 10 minutos para Modo Fiesta."}), 400

    if not source_url:
        source_url = f"https://www.youtube.com/watch?v={yt_id}"
    if not cover:
        cover = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"
    mins, secs = divmod(max(0, dur_sec), 60)
    dur_label = data.get('duration') or (f"{mins}:{secs:02d}" if dur_sec > 0 else "--:--")

    cached_file = _find_party_cached_audio(yt_id)
    init_status = 'ready' if cached_file else 'preparing'
    stream_url = f"/api/party/cache-stream/{yt_id}"

    track_info = {
        "path": f"party_ext://{yt_id}",
        "title": title,
        "artist": artist,
        "album": "Modo Fiesta (Web)",
        "duration": dur_label,
        "duration_sec": dur_sec,
        "cover": cover,
        "source": source,
        "yt_id": yt_id,
        "source_url": source_url,
        "stream_url": stream_url,
        "status": init_status,
    }

    res = party_manager.add_to_queue(track_info, guest_name=guest_name, guest_id=guest_id)
    if res.get('ok'):
        party_manager.record_external_request({
            "title": title,
            "artist": artist,
            "duration": dur_label,
            "duration_sec": dur_sec,
            "cover": cover,
            "source": source,
            "yt_id": yt_id,
            "source_url": source_url,
            "guest_name": guest_name,
        })
        item = res.get('item') or {}
        if not cached_file and item.get('id'):
            threading.Thread(target=_prepare_party_external_audio, args=(item['id'], yt_id), daemon=True).start()
        _notify_party_host_sync('party_sync_now')
    return jsonify(res)


@api_bp.route('/api/party/cache-stream/<yt_id>')
def party_cache_stream(yt_id):
    if not _PARTY_YT_ID_RE.match(yt_id or ''):
        return jsonify({"error": "ID inválido"}), 400
    found = _find_party_cached_audio(yt_id)
    deadline = time.time() + 12.0
    while not found and time.time() < deadline:
        time.sleep(0.35)
        found = _find_party_cached_audio(yt_id)
    if not found:
        return jsonify({"error": "Audio temporal no disponible"}), 404
    mime = _party_audio_mimetype(found)
    size = os.path.getsize(found)
    range_header = request.headers.get('Range')
    base_headers = {
        'Accept-Ranges': 'bytes',
        'Access-Control-Allow-Origin': '*',
        'Cache-Control': 'no-store',
    }
    if not range_header:
        resp = send_file(found, mimetype=mime, conditional=True)
        for k, v in base_headers.items():
            resp.headers[k] = v
        return resp

    m = re.match(r'bytes=(\d*)-(\d*)', range_header)
    if not m or (not m.group(1) and not m.group(2)):
        r416 = Response("Invalid Range", 416)
        r416.headers['Content-Range'] = f'bytes */{size}'
        return r416
    if not m.group(1):
        start = max(0, size - int(m.group(2)))
        end = size - 1
    else:
        start = int(m.group(1))
        end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
    if start > end or start >= size:
        r416 = Response("Invalid Range", 416)
        r416.headers['Content-Range'] = f'bytes */{size}'
        return r416
    length = end - start + 1
    with open(found, 'rb') as fh:
        fh.seek(start)
        data = fh.read(length)
    resp = Response(data, 206, mimetype=mime)
    resp.headers['Content-Range'] = f'bytes {start}-{end}/{size}'
    resp.headers['Content-Length'] = str(len(data))
    for k, v in base_headers.items():
        resp.headers[k] = v
    return resp


@api_bp.route('/api/party/external-requests')
def party_external_requests():
    from services.party_mode import party_manager
    ok, err = _require_authenticated_or_local()
    if not ok:
        return err
    return jsonify({"ok": True, "items": party_manager.get_external_requests()})


@api_bp.route('/api/party/external-requests/dismiss', methods=['POST'])
def party_external_requests_dismiss():
    from services.party_mode import party_manager
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err
    req_id = str(data.get('id') or '').strip()
    clear_all = bool(data.get('clear_all'))
    return jsonify(party_manager.dismiss_external_request(req_id=req_id, clear_all=clear_all))


# ============= SALAS DE CINE & WATCH PARTY GRUPAL (STREAM COMPARTIDO + CINECLUB) =============

_ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate_room_code(length=6):
    existing = set()
    with state.WATCH_PARTY_LOCK:
        for r in state.WATCH_PARTY_ROOMS.values():
            c = str(r.get('room_code') or '').upper()
            if c:
                existing.add(c)
    for _ in range(40):
        code = ''.join(secrets.choice(_ROOM_CODE_ALPHABET) for _ in range(length))
        if code not in existing:
            return code
    return secrets.token_hex(3).upper()


def _normalize_room_code(code):
    return re.sub(r'[^A-Za-z0-9]', '', str(code or '')).upper()


def _find_room_by_code(code):
    norm = _normalize_room_code(code)
    if not norm:
        return None
    for r in state.WATCH_PARTY_ROOMS.values():
        if _normalize_room_code(r.get('room_code')) == norm:
            return r
    return None


def _serialize_watch_party_room(room):
    members_map = room.get('members') or {}
    members_list = [
        {
            'sid': m.get('sid', ''),
            'name': m.get('name', 'Usuario'),
            'role': m.get('role', 'guest'),
            'is_external_guest': bool(m.get('is_external_guest', False)),
            'buffering': bool(m.get('buffering', False)),
            'current_time': float(m.get('current_time') or 0.0),
            'last_ping': float(m.get('last_ping') or room.get('updated_at') or 0.0),
        }
        for m in members_map.values()
    ]
    room_code = str(room.get('room_code') or '').upper()
    share_url = f"{_get_public_base_url()}/sala/{room_code}" if room_code else ''
    return {
        'room_id': room.get('room_id', ''),
        'room_code': room_code,
        'share_url': share_url,
        'mode': room.get('mode', 'invite'),
        'host_sid': room.get('host_sid', ''),
        'host_name': room.get('host_name', 'Organizador'),
        'media_id': room.get('media_id'),
        'path': room.get('path', ''),
        'title': room.get('title', 'Película'),
        'hls_sid': room.get('hls_sid', ''),
        'quality': room.get('quality', 'original'),
        'audio_track': int(room.get('audio_track') or 0),
        'audio_label': room.get('audio_label', ''),
        'host_only_control': bool(room.get('host_only_control', True)),
        'guest_access': bool(room.get('guest_access', False)),
        'is_private': bool(room.get('is_private', False)),
        'locked': bool(room.get('locked', False)),
        'is_playing': bool(room.get('is_playing', True)),
        'current_time': float(room.get('current_time') or 0.0),
        'member_count': len(members_list),
        'members': members_list,
    }


def _append_room_event(room, event_type, payload):
    """Registra eventos/mensajes en la sala para invitados externos (polling ligero)."""
    events = room.setdefault('events', [])
    seq = int(room.get('event_seq') or 0) + 1
    room['event_seq'] = seq
    events.append({'seq': seq, 'type': event_type, 'time': time.time(), 'data': payload})
    if len(events) > 120:
        del events[:-120]
    return seq


def _revoke_room_guest_tokens(room_id, target_sid=None):
    revoked = []
    with state.WATCH_PARTY_LOCK:
        for gt, gd in list(state.WATCH_PARTY_GUEST_TOKENS.items()):
            if gd.get('room_id') != room_id:
                continue
            if target_sid and gd.get('sid') != target_sid:
                continue
            state.WATCH_PARTY_GUEST_TOKENS.pop(gt, None)
            revoked.append((gt, gd.get('stream_token', '')))
    for gt, st in revoked:
        state.revoke_stream_key(f"wp_guest:{gt}", ttl_sec=600)
        if st:
            state.revoke_stream_key(f"token:{st}", ttl_sec=600)
            state.STREAM_TOKENS.pop(st, None)
    return len(revoked)


def _sid_is_usable_by_requester(sid):
    """Nadie actúa en una sala en nombre de la pantalla de otra persona; el administrador sí puede."""
    with USERS_LOCK:
        owner = ((ACTIVE_USERS.get(sid) or {}).get('email') or '').strip().lower()
    if not owner:
        return True
    return owner == (get_user_from_request(request) or '').strip().lower() or _is_request_superadmin()


def _room_actor_sid(room, sid):
    """Quien maneja a distancia la pantalla anfitriona (el teléfono que controla la Mac) actúa como ella."""
    host_sid = room.get('host_sid')
    if sid not in (room.get('members') or {}) and REMOTE_CONTROL_LINKS.get(sid) == host_sid and _sid_is_usable_by_requester(host_sid):
        return host_sid
    return sid


def _fanout_watch_party_command(room, action_str, from_name, from_sid='', exclude_sids=()):
    excluded = set(exclude_sids or ())
    members_map = room.get('members') or {}
    targets = []
    with USERS_LOCK:
        for m_sid, m_obj in members_map.items():
            if m_obj and m_obj.get('is_external_guest'):
                continue
            if m_sid and m_sid not in excluded and m_sid not in targets:
                targets.append(m_sid)
            for c_sid, t_sid in list(REMOTE_CONTROL_LINKS.items()):
                if t_sid == m_sid and c_sid not in excluded and c_sid not in targets:
                    targets.append(c_sid)
                elif c_sid == m_sid and t_sid not in excluded and t_sid not in targets:
                    targets.append(t_sid)
    cmd = {
        'action': action_str,
        'time': time.time(),
        'from_name': from_name or 'Sala',
        'from_email': '',
        'from_sid': from_sid or '',
    }
    for t_sid in targets:
        state.enqueue_session_command(t_sid, cmd)
    return len(targets)


def _build_guest_playback_info(room, guest_token, stream_token):
    """Construye la información de reproducción del único stream maestro para un invitado Cineclub."""
    from routes.hls import hls_transcoder
    from routes.hls import _build_combined_subtitles

    code = str(room.get('room_code') or '').upper()
    hls_sid = str(room.get('hls_sid') or '').strip()
    rel_path = str(room.get('path') or '').replace('\\', '/').lstrip('/')
    quality = hls_transcoder.normalize_quality(room.get('quality') or 'original')
    sub_prefix = f"/api/watch-party/guest-subtitle/{code}"

    subs = []
    duration = 0.0
    if rel_path:
        try:
            full_path = utils.validar_path(rel_path)
            if full_path.is_file():
                analysis = hls_transcoder.analyze_media(str(full_path)) or {}
                duration = float(analysis.get('duration') or 0.0)
                raw_subs = _build_combined_subtitles(str(full_path), video_rel_path=rel_path, analysis=analysis)
                for i, s in enumerate(raw_subs or []):
                    subs.append({
                        'index': i,
                        'language': s.get('language') or 'und',
                        'title': s.get('title') or s.get('label') or f'Subtítulo {i + 1}',
                        'label': s.get('title') or s.get('label') or f'Subtítulo {i + 1}',
                        'external': bool(s.get('external')),
                        'url': f"{sub_prefix}/{i}.vtt?guest_token={guest_token}",
                    })
        except Exception:
            pass

    with state.HLS_LOCK:
        hls_active = bool(hls_sid and hls_sid in state.HLS_SESSIONS)

    if hls_active:
        return {
            'mode': 'hls',
            'direct_play': False,
            'shared_sid': hls_sid,
            'url': f"/hls/{hls_sid}/playlist.m3u8?token={stream_token}",
            'quality': quality,
            'audio_track': int(room.get('audio_track') or 0),
            'audio_label': room.get('audio_label', ''),
            'duration': duration,
            'current_time': float(room.get('current_time') or 0.0),
            'is_playing': bool(room.get('is_playing', True)),
            'subtitle_tracks': subs,
        }

    return {
        'mode': 'direct',
        'direct_play': True,
        'shared_sid': '',
        'url': f"/api/watch-party/guest-direct-stream?code={code}&guest_token={guest_token}",
        'quality': quality,
        'audio_track': int(room.get('audio_track') or 0),
        'audio_label': room.get('audio_label', ''),
        'duration': duration,
        'current_time': float(room.get('current_time') or 0.0),
        'is_playing': bool(room.get('is_playing', True)),
        'subtitle_tracks': subs,
    }


def _validate_guest_token(code, guest_token):
    """Valida code + guest_token para endpoints Cineclub y retorna (room, guest_entry, err_resp)."""
    gt = str(guest_token or '').strip()
    if not gt or state.is_stream_key_revoked(f"wp_guest:{gt}"):
        return None, None, (jsonify({'ok': False, 'kicked': True, 'error': 'La sala se cerró o ya no tienes acceso'}), 403)
    with state.WATCH_PARTY_LOCK:
        gd = state.WATCH_PARTY_GUEST_TOKENS.get(gt)
        if not gd:
            return None, None, (jsonify({'ok': False, 'kicked': True, 'error': 'Tu sesión expiró o fuiste expulsado'}), 403)
        room = state.WATCH_PARTY_ROOMS.get(gd.get('room_id'))
        if not room:
            return None, None, (jsonify({'ok': False, 'closed': True, 'error': 'La sala ya se cerró'}), 404)
        if code and _normalize_room_code(room.get('room_code')) != _normalize_room_code(code):
            return None, None, (jsonify({'ok': False, 'error': 'Código de sala no coincide'}), 403)
        g_sid = gd.get('sid')
        if g_sid not in (room.get('members') or {}):
            return None, None, (jsonify({'ok': False, 'kicked': True, 'error': 'Fuiste expulsado de la sala'}), 403)
        return room, dict(gd), None


@api_bp.route('/api/watch-party/create', methods=['POST'])
def watch_party_create():
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err

    host_sid = str(data.get('host_sid') or '').strip()
    if not host_sid:
        return jsonify({'ok': False, 'error': 'host_sid requerido'}), 400
    if not _sid_is_usable_by_requester(host_sid):
        return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 403

    mode = str(data.get('mode') or 'invite').strip().lower()
    if mode not in ('invite', 'room'):
        mode = 'invite'

    from routes.hls import hls_transcoder
    quality = hls_transcoder.normalize_quality(data.get('quality') or 'original')
    path = str(data.get('path') or '').strip()
    title = str(data.get('title') or 'Película').strip() or 'Película'
    media_id = data.get('media_id')
    hls_sid = str(data.get('hls_sid') or '').strip()
    audio_label = str(data.get('audio_label') or '').strip()
    try:
        audio_track = max(0, int(data.get('audio_track') or 0))
    except (TypeError, ValueError):
        audio_track = 0
    try:
        cur_time = max(0.0, float(data.get('time') or 0.0))
    except (TypeError, ValueError):
        cur_time = 0.0
    is_playing = bool(data.get('is_playing', True))
    host_only_control = bool(data.get('host_only_control', True)) if 'host_only_control' in data else True
    req_guest_access = bool(data.get('guest_access', mode == 'room')) if 'guest_access' in data else (mode == 'room')
    is_private = bool(data.get('is_private', False)) if mode == 'room' else True

    invite_sid = str(data.get('invite_sid') or '').strip()
    req_email = (get_user_from_request(request) or '').strip().lower()
    with USERS_LOCK:
        host_user = ACTIVE_USERS.get(host_sid) or {}
        host_name = str(data.get('host_name') or host_user.get('name') or 'Organizador').strip() or 'Organizador'
        if not req_email:
            req_email = (host_user.get('email') or '').strip().lower()
        inv_user = ACTIVE_USERS.get(invite_sid) if invite_sid else None
        inv_email = (inv_user.get('email') or '').strip().lower() if inv_user else ''

    is_adult_media = False
    conn = None
    try:
        conn = get_db()
        row = None
        if media_id is not None and str(media_id).strip() != '':
            row = conn.execute("SELECT id, rel_path, is_adult, is_hidden FROM media WHERE id = ?", (media_id,)).fetchone()
        if not row and path:
            norm_p = path.replace('\\', '/').lstrip('/')
            row = conn.execute(
                "SELECT id, rel_path, is_adult, is_hidden FROM media WHERE rel_path = ? OR rel_path = ? LIMIT 1",
                (norm_p, path),
            ).fetchone()
        if row:
            media_id = row['id']
            if not path:
                path = row['rel_path']
            is_adult_media = bool(row['is_adult']) or bool(row['is_hidden'])
    except Exception:
        pass
    finally:
        if conn:
            conn.close()

    if is_adult_media and req_guest_access and mode == 'room':
        if data.get('guest_access') is True:
            return jsonify({'ok': False, 'error': 'No se permite acceso sin cuenta para contenido +18 u oculto'}), 403
        req_guest_access = False

    stale_closed = []
    mode_promoted = False
    with state.WATCH_PARTY_LOCK:
        existing_room = None
        for r_id, r_obj in list(state.WATCH_PARTY_ROOMS.items()):
            if r_obj.get('host_sid') == host_sid:
                same_media = (
                    (media_id and r_obj.get('media_id') and str(r_obj.get('media_id')) == str(media_id))
                    or (path and r_obj.get('path') and r_obj.get('path').replace('\\', '/').lower() == path.replace('\\', '/').lower())
                )
                if same_media:
                    existing_room = r_obj
                else:
                    state.WATCH_PARTY_ROOMS.pop(r_id, None)
                    stale_closed.append(r_obj)

        if existing_room is not None:
            room = existing_room
            if mode == 'room' and room.get('mode') != 'room':
                room['mode'] = 'room'
                mode_promoted = True
            if mode == 'room' and not room.get('room_code'):
                room['room_code'] = _generate_room_code()
            if 'guest_access' in data:
                room['guest_access'] = False if is_adult_media else req_guest_access
            if 'is_private' in data:
                room['is_private'] = bool(data.get('is_private'))
            if 'quality' in data:
                room['quality'] = quality
            if hls_sid:
                room['hls_sid'] = hls_sid
            if 'audio_track' in data:
                room['audio_track'] = audio_track
            if audio_label:
                room['audio_label'] = audio_label
            if 'host_only_control' in data:
                room['host_only_control'] = host_only_control
            room['current_time'] = cur_time
            room['is_playing'] = is_playing
            room['is_adult'] = is_adult_media
            room['updated_at'] = time.time()
            room['members'][host_sid] = {
                'sid': host_sid,
                'name': host_name,
                'email': req_email,
                'role': 'host',
                'is_external_guest': False,
                'buffering': False,
                'current_time': cur_time,
                'last_ping': time.time(),
            }
        else:
            room_id = f"wp_{secrets.token_hex(4)}"
            room_code = _generate_room_code() if mode == 'room' else ''
            room = {
                'room_id': room_id,
                'room_code': room_code,
                'mode': mode,
                'host_sid': host_sid,
                'host_name': host_name,
                'host_email': req_email,
                'media_id': media_id,
                'path': path,
                'title': title,
                'hls_sid': hls_sid,
                'quality': quality,
                'audio_track': audio_track,
                'audio_label': audio_label,
                'host_only_control': host_only_control,
                'guest_access': False if is_adult_media else req_guest_access,
                'is_private': is_private,
                'locked': False,
                'is_playing': is_playing,
                'current_time': cur_time,
                'is_adult': is_adult_media,
                'created_at': time.time(),
                'updated_at': time.time(),
                'events': [],
                'event_seq': 0,
                'invited_sids': set(),
                'invited_emails': set(),
                'members': {
                    host_sid: {
                        'sid': host_sid,
                        'name': host_name,
                        'email': req_email,
                        'role': 'host',
                        'is_external_guest': False,
                        'buffering': False,
                        'current_time': cur_time,
                        'last_ping': time.time(),
                    }
                },
            }
            state.WATCH_PARTY_ROOMS[room_id] = room

        if invite_sid:
            room['invited_sids'].add(invite_sid)
        if inv_email:
            room['invited_emails'].add(inv_email)
        serialized = _serialize_watch_party_room(room)

    record_user_activity(
        event_type='watch_party',
        user_email=req_email,
        username=host_name,
        title=title,
        subtitle=f"Watch Party ({'Cineclub ' + serialized['room_code'] if mode == 'room' else 'Invitar 1 a 1'})",
        media_path=path,
        media_type='video',
        device_name=host_user.get('device_name', ''),
        device_type=host_user.get('device_type', ''),
        ip_address=_get_client_ip(),
        dedup_seconds=60,
    )

    for old_r in stale_closed:
        _revoke_room_guest_tokens(old_r.get('room_id'))
        closed_msg = json.dumps({'room_id': old_r.get('room_id'), 'reason': f'{host_name} cambió de película'})
        _fanout_watch_party_command(old_r, f'watch_party_closed_{closed_msg}', host_name, from_sid=host_sid, exclude_sids=(host_sid,))

    if mode_promoted:
        upd_msg = json.dumps({
            'event': 'settings',
            'room_id': serialized['room_id'],
            'room_code': serialized['room_code'],
            'share_url': serialized['share_url'],
            'mode': serialized['mode'],
            'host_only_control': serialized['host_only_control'],
            'guest_access': serialized['guest_access'],
            'locked': serialized['locked'],
            'quality': serialized['quality'],
            'members': serialized['members'],
        })
        _fanout_watch_party_command(room, f'watch_party_room_{upd_msg}', host_name, from_sid=host_sid, exclude_sids=(host_sid,))

    if invite_sid:
        inv_payload = json.dumps({
            'room_id': serialized['room_id'],
            'room_code': serialized['room_code'],
            'mode': serialized['mode'],
            'host_sid': host_sid,
            'host_name': host_name,
            'path': path,
            'title': title,
            'time': cur_time,
            'id': media_id,
            'hls_sid': serialized['hls_sid'],
            'quality': serialized['quality'],
            'audio_track': serialized['audio_track'],
            'host_only_control': serialized['host_only_control'],
        })
        recipient_sids = [invite_sid]
        if inv_email:
            with USERS_LOCK:
                for other_sid, other_data in ACTIVE_USERS.items():
                    if other_sid not in recipient_sids and other_sid != host_sid and (other_data.get('email') or '').strip().lower() == inv_email:
                        recipient_sids.append(other_sid)
        for rec_sid in recipient_sids:
            state.enqueue_session_command(rec_sid, {
                'action': f'invite_watch_party_{inv_payload}',
                'time': time.time(),
                'from_name': host_name,
                'from_email': req_email,
                'from_sid': host_sid,
            })

    return jsonify({'ok': True, 'room': serialized})


@api_bp.route('/sala/<code>')
def cinema_room_guest_page(code):
    """Página standalone de Sala Cineclub para invitados sin cuenta Kraken."""
    norm_code = _normalize_room_code(code)
    template_file = os.path.join(config.BASE_DIR, 'templates', 'cinema_room_guest.html')
    if not os.path.isfile(template_file):
        return "Template de Sala Cineclub no encontrado", 500
    with open(template_file, 'r', encoding='utf-8') as f:
        tpl_html = f.read()

    with state.WATCH_PARTY_LOCK:
        room = _find_room_by_code(norm_code)
        if not room:
            return render_template_string(
                tpl_html,
                room_found=False,
                room_code=norm_code,
                title="Sala no disponible",
                host_name="",
                guest_access=False,
                locked=False,
                share_url=f"{_get_public_base_url()}/sala/{norm_code}",
            ), 404
        room_snap = _serialize_watch_party_room(room)

    return render_template_string(
        tpl_html,
        room_found=True,
        room_code=room_snap['room_code'],
        title=room_snap['title'],
        host_name=room_snap['host_name'],
        guest_access=room_snap['guest_access'],
        locked=room_snap['locked'],
        quality=room_snap['quality'],
        host_only_control=room_snap['host_only_control'],
        member_count=room_snap['member_count'],
        share_url=room_snap['share_url'],
    )


@api_bp.route('/api/watch-party/guest-join', methods=['POST'])
def watch_party_guest_join():
    """Ingreso sin cuenta a una Sala Cineclub usando room_code y apodo."""
    data = request.get_json(silent=True) or {}
    code = _normalize_room_code(data.get('code') or data.get('room_code'))
    name = str(data.get('name') or '').strip()[:36] or 'Invitado'
    if not code:
        return jsonify({'ok': False, 'error': 'Código de sala requerido'}), 400

    with state.WATCH_PARTY_LOCK:
        room = _find_room_by_code(code)
        if not room:
            return jsonify({'ok': False, 'error': 'Sala no encontrada o cerrada'}), 404
        if not room.get('guest_access', False):
            return jsonify({'ok': False, 'error': 'Esta sala no permite acceso sin cuenta'}), 403
        if room.get('is_adult', False):
            return jsonify({'ok': False, 'error': 'Sala protegida: requiere cuenta autorizada'}), 403
        if room.get('locked', False):
            return jsonify({'ok': False, 'error': 'El organizador cerró la puerta de la sala'}), 403

        guest_sid = f"cine_{secrets.token_hex(6)}"
        guest_token = f"wpg_{secrets.token_urlsafe(20)}"
        stream_token = f"wps_{secrets.token_urlsafe(18)}"
        now = time.time()
        room_id = room['room_id']

        room['members'][guest_sid] = {
            'sid': guest_sid,
            'name': name,
            'email': '',
            'role': 'guest',
            'is_external_guest': True,
            'buffering': False,
            'current_time': float(room.get('current_time') or 0.0),
            'last_ping': now,
        }
        room['updated_at'] = now

        state.WATCH_PARTY_GUEST_TOKENS[guest_token] = {
            'room_id': room_id,
            'room_code': room.get('room_code', code),
            'sid': guest_sid,
            'name': name,
            'stream_token': stream_token,
            'created_at': now,
        }
        state.STREAM_TOKENS[stream_token] = {
            'media_id': room.get('media_id'),
            'rel_path': room.get('path', ''),
            'shared_sid': room.get('hls_sid', ''),
            'room_id': room_id,
            'expires': now + 14400.0,
            'adult_authorized': False,
            'user_email': '',
            'username': name,
            'sessions': [room.get('hls_sid')] if room.get('hls_sid') else [],
        }
        serialized = _serialize_watch_party_room(room)
        _append_room_event(room, 'member', {'event': 'joined', 'actor_name': name, 'members': serialized['members']})
        room_ref = dict(room)
        event_seq = int(room.get('event_seq') or 0)

    join_msg = json.dumps({
        'event': 'joined',
        'actor_sid': guest_sid,
        'actor_name': name,
        'room_id': serialized['room_id'],
        'room_code': serialized['room_code'],
        'mode': serialized['mode'],
        'host_only_control': serialized['host_only_control'],
        'guest_access': serialized['guest_access'],
        'locked': serialized['locked'],
        'quality': serialized['quality'],
        'members': serialized['members'],
    })
    _fanout_watch_party_command(room_ref, f'watch_party_room_{join_msg}', name, from_sid=guest_sid, exclude_sids=(guest_sid,))

    playback = _build_guest_playback_info(room_ref, guest_token, stream_token)
    return jsonify({
        'ok': True,
        'sid': guest_sid,
        'name': name,
        'guest_token': guest_token,
        'stream_token': stream_token,
        'event_seq': event_seq,
        'room': serialized,
        'playback': playback,
    })


@api_bp.route('/api/watch-party/guest-state', methods=['GET'])
def watch_party_guest_state():
    """Polling ligero de estado, eventos, chat y stream para invitados Cineclub."""
    code = request.args.get('code', '')
    guest_token = request.args.get('guest_token', '')
    try:
        since = int(request.args.get('since', 0) or 0)
    except (TypeError, ValueError):
        since = 0

    room, gd, err = _validate_guest_token(code, guest_token)
    if err:
        return err

    with state.WATCH_PARTY_LOCK:
        g_sid = gd['sid']
        if g_sid in (room.get('members') or {}):
            room['members'][g_sid]['last_ping'] = time.time()
        serialized = _serialize_watch_party_room(room)
        events = [ev for ev in (room.get('events') or []) if int(ev.get('seq') or 0) > since]
        seq = int(room.get('event_seq') or 0)
        room_ref = dict(room)

    stream_tok = gd.get('stream_token', '')
    playback = _build_guest_playback_info(room_ref, guest_token, stream_tok) if request.args.get('include_playback') == '1' else None
    resp = {
        'ok': True,
        'room': serialized,
        'events': events,
        'event_seq': seq,
        'server_time': time.time(),
    }
    if playback is not None:
        resp['playback'] = playback
    return jsonify(resp)


@api_bp.route('/api/watch-party/guest-ping', methods=['POST'])
def watch_party_guest_ping():
    """Mantiene viva la presencia del invitado y reporta su estado buffering/current_time."""
    data = request.get_json(silent=True) or {}
    room, gd, err = _validate_guest_token(data.get('code', ''), data.get('guest_token', ''))
    if err:
        return err

    try:
        cur_t = max(0.0, float(data.get('current_time') or 0.0))
    except (TypeError, ValueError):
        cur_t = 0.0
    is_buf = bool(data.get('buffering', False))

    with state.WATCH_PARTY_LOCK:
        m = (room.get('members') or {}).get(gd['sid'])
        if m:
            m['last_ping'] = time.time()
            m['buffering'] = is_buf
            m['current_time'] = cur_t
        room_snap = _serialize_watch_party_room(room)
    return jsonify({'ok': True, 'member_count': room_snap['member_count']})


@api_bp.route('/api/watch-party/guest-chat', methods=['POST'])
def watch_party_guest_chat():
    """Envía chat o reacción Danmaku desde un invitado Cineclub a toda la sala."""
    data = request.get_json(silent=True) or {}
    room, gd, err = _validate_guest_token(data.get('code', ''), data.get('guest_token', ''))
    if err:
        return err

    txt = str(data.get('text') or '').strip()[:300]
    if not txt:
        return jsonify({'ok': False, 'error': 'Mensaje vacío'}), 400
    is_reaction = bool(data.get('is_reaction', False))
    sender_name = gd.get('name') or 'Invitado'
    sender_sid = gd.get('sid')

    payload = {
        'room_id': room.get('room_id'),
        'sender': sender_name,
        'sender_sid': sender_sid,
        'text': txt,
        'is_reaction': is_reaction,
        'time': int(time.time() * 1000),
    }
    with state.WATCH_PARTY_LOCK:
        _append_room_event(room, 'reaction' if is_reaction else 'chat', payload)
        room_ref = dict(room)
        room_ref['members'] = dict(room.get('members') or {})

    prefix = 'party_reaction_' if is_reaction else 'party_chat_'
    _fanout_watch_party_command(room_ref, f"{prefix}{json.dumps(payload)}", sender_name, from_sid=sender_sid, exclude_sids=(sender_sid,))
    return jsonify({'ok': True, 'message': payload})


@api_bp.route('/api/watch-party/guest-direct-stream')
def watch_party_guest_direct_stream():
    """Sirve Direct Play con HTTP 206 al invitado Cineclub (0 procesos FFmpeg extra)."""
    code = request.args.get('code', '')
    guest_token = request.args.get('guest_token', '')
    room, _gd, err = _validate_guest_token(code, guest_token)
    if err:
        return err
    if room.get('is_adult', False):
        return "Acceso denegado", 403

    rel_path = str(room.get('path') or '').replace('\\', '/').lstrip('/')
    try:
        target = utils.validar_path(rel_path)
    except ValueError:
        return "Acceso denegado", 403
    if not target.is_file():
        return "Archivo no encontrado", 404

    from routes.media import serve_file_with_range, _resolve_media_mime
    resp = serve_file_with_range(target, _resolve_media_mime(target))
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp


@api_bp.route('/api/watch-party/guest-subtitle/<code>/<int:idx>.vtt')
def watch_party_guest_subtitle(code, idx):
    """Sirve subtítulos seguros WebVTT a invitados Cineclub."""
    guest_token = request.args.get('guest_token', '')
    room, _gd, err = _validate_guest_token(code, guest_token)
    if err:
        return err
    rel_path = str(room.get('path') or '').replace('\\', '/').lstrip('/')
    try:
        full_path = utils.validar_path(rel_path)
    except ValueError:
        return "Acceso denegado", 403
    if not full_path.is_file():
        return "Archivo no encontrado", 404
    return _serve_safe_video_subtitle(str(full_path), rel_path, idx)


@api_bp.route('/api/watch-party/join', methods=['POST'])
def watch_party_join():
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err

    room_id = str(data.get('room_id') or '').strip()
    host_sid_lookup = str(data.get('host_sid') or '').strip()
    room_code_lookup = _normalize_room_code(data.get('room_code') or data.get('code'))
    guest_sid = str(data.get('sid') or '').strip()
    if not guest_sid:
        return jsonify({'ok': False, 'error': 'sid requerido'}), 400

    req_email = (get_user_from_request(request) or '').strip().lower()
    with USERS_LOCK:
        guest_user = ACTIVE_USERS.get(guest_sid) or {}
        guest_name = str(data.get('name') or guest_user.get('name') or 'Invitado').strip() or 'Invitado'
        if not req_email:
            req_email = (guest_user.get('email') or '').strip().lower()

    with state.WATCH_PARTY_LOCK:
        room = state.WATCH_PARTY_ROOMS.get(room_id) if room_id else None
        if room is None and room_code_lookup:
            room = _find_room_by_code(room_code_lookup)
        if room is None and host_sid_lookup:
            for r_obj in state.WATCH_PARTY_ROOMS.values():
                if r_obj.get('host_sid') == host_sid_lookup:
                    room = r_obj
                    break
        if room is None:
            return jsonify({'ok': False, 'error': 'La sala ya no está activa'}), 404

        is_host = (guest_sid == room.get('host_sid'))
        matched_code = bool(room_code_lookup and _normalize_room_code(room.get('room_code')) == room_code_lookup)
        is_open_room = (room.get('mode') == 'room' and (not room.get('is_private', False) or matched_code))
        is_invited = (
            guest_sid in (room.get('invited_sids') or set())
            or (req_email and req_email in (room.get('invited_emails') or set()))
            or (req_email and req_email == (room.get('host_email') or '').lower())
        )
        if not (is_host or is_open_room or is_invited):
            return jsonify({'ok': False, 'error': 'Esta sala es privada: requiere código o invitación del organizador'}), 403
        if room.get('locked', False) and not is_host and not is_invited:
            return jsonify({'ok': False, 'error': 'La sala está cerrada por el organizador'}), 403

        role = 'host' if is_host else 'guest'
        already_in = guest_sid in (room.get('members') or {})
        now = time.time()
        room['members'][guest_sid] = {
            'sid': guest_sid,
            'name': guest_name,
            'email': req_email,
            'role': role,
            'is_external_guest': False,
            'buffering': False,
            'current_time': float(room.get('current_time') or 0.0),
            'last_ping': now,
        }
        room['updated_at'] = now
        serialized = _serialize_watch_party_room(room)
        if not already_in and not is_host:
            _append_room_event(room, 'member', {'event': 'joined', 'actor_name': guest_name, 'members': serialized['members']})
        room_ref = dict(room)

    if not already_in and not is_host:
        join_msg = json.dumps({
            'event': 'joined',
            'actor_sid': guest_sid,
            'actor_name': guest_name,
            'room_id': serialized['room_id'],
            'room_code': serialized['room_code'],
            'mode': serialized['mode'],
            'host_only_control': serialized['host_only_control'],
            'guest_access': serialized['guest_access'],
            'locked': serialized['locked'],
            'quality': serialized['quality'],
            'members': serialized['members'],
        })
        _fanout_watch_party_command(room_ref, f'watch_party_room_{join_msg}', guest_name, from_sid=guest_sid, exclude_sids=(guest_sid,))

    return jsonify({'ok': True, 'room': serialized})


@api_bp.route('/api/watch-party/leave', methods=['POST'])
def watch_party_leave():
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err

    room_id = str(data.get('room_id') or '').strip()
    sid = str(data.get('sid') or '').strip()
    if not sid:
        return jsonify({'ok': False, 'error': 'sid requerido'}), 400
    if not _sid_is_usable_by_requester(sid):
        return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 403

    closed_room = None
    left_room = None
    actor_name = 'Alguien'

    with state.WATCH_PARTY_LOCK:
        target_rooms = []
        if room_id and room_id in state.WATCH_PARTY_ROOMS:
            target_rooms.append(state.WATCH_PARTY_ROOMS[room_id])
        else:
            for r_obj in list(state.WATCH_PARTY_ROOMS.values()):
                if r_obj.get('host_sid') == sid or sid in (r_obj.get('members') or {}):
                    target_rooms.append(r_obj)

        for room in target_rooms:
            r_id = room.get('room_id')
            members = room.get('members') or {}
            if _room_actor_sid(room, sid) == room.get('host_sid'):
                actor_name = room.get('host_name', 'El organizador')
                closed_room = dict(room)
                closed_room['members'] = dict(members)
                state.WATCH_PARTY_ROOMS.pop(r_id, None)
            elif sid in members:
                removed = members.pop(sid, {})
                actor_name = removed.get('name') or actor_name
                room['updated_at'] = time.time()
                left_room = dict(room)
                left_room['members'] = dict(members)

    if closed_room is not None:
        _revoke_room_guest_tokens(closed_room.get('room_id'))
        closed_msg = json.dumps({
            'room_id': closed_room.get('room_id'),
            'reason': f'{actor_name} cerró la sala de Watch Party',
        })
        _fanout_watch_party_command(closed_room, f'watch_party_closed_{closed_msg}', actor_name, from_sid=sid, exclude_sids=(sid,))
        return jsonify({'ok': True, 'closed': True})

    if left_room is not None:
        serialized = _serialize_watch_party_room(left_room)
        left_msg = json.dumps({
            'event': 'left',
            'actor_sid': sid,
            'actor_name': actor_name,
            'room_id': serialized['room_id'],
            'room_code': serialized['room_code'],
            'mode': serialized['mode'],
            'host_only_control': serialized['host_only_control'],
            'members': serialized['members'],
        })
        _fanout_watch_party_command(left_room, f'watch_party_room_{left_msg}', actor_name, from_sid=sid, exclude_sids=(sid,))
        return jsonify({'ok': True, 'closed': False, 'room': serialized})

    return jsonify({'ok': True, 'closed': False})


@api_bp.route('/api/watch-party/control', methods=['POST'])
def watch_party_control():
    data = request.get_json(silent=True) or {}
    ok, err = _require_authenticated_or_local(data)
    if not ok:
        return err

    room_id = str(data.get('room_id') or '').strip()
    sid = str(data.get('sid') or '').strip()
    kind = str(data.get('kind') or '').strip().lower()
    allowed_kinds = ('sync', 'stream_changed', 'settings', 'chat', 'kick', 'lock_room', 'transfer_host', 'change_media', 'resync_all')
    if not room_id or not sid or kind not in allowed_kinds:
        return jsonify({'ok': False, 'error': 'Parámetros inválidos'}), 400
    if not _sid_is_usable_by_requester(sid):
        return jsonify({'ok': False, 'error': 'Ese dispositivo no está en tu cuenta'}), 403

    host_only_kinds = ('stream_changed', 'settings', 'kick', 'lock_room', 'transfer_host', 'change_media', 'resync_all')
    kicked_target_sid = None
    kicked_payload = None
    revoked_target_for_kick = False

    from routes.hls import hls_transcoder

    with state.WATCH_PARTY_LOCK:
        room = state.WATCH_PARTY_ROOMS.get(room_id)
        if not room:
            return jsonify({'ok': False, 'error': 'La sala ya no existe'}), 404
        members = room.get('members') or {}
        actor_sid = _room_actor_sid(room, sid)
        if actor_sid not in members:
            return jsonify({'ok': False, 'error': 'No perteneces a esta sala'}), 403

        is_host = (actor_sid == room.get('host_sid'))
        sender_name = str(data.get('sender_name') or members[actor_sid].get('name') or 'Participante').strip()

        if kind in host_only_kinds and not is_host:
            return jsonify({'ok': False, 'error': 'Solo el organizador puede ejecutar esta acción'}), 403

        if kind == 'sync' and room.get('host_only_control', True) and not is_host:
            return jsonify({'ok': False, 'error': 'Solo el organizador controla la reproducción en esta sala'}), 403

        room['updated_at'] = time.time()
        action_str = ''

        if kind == 'sync':
            sync_act = str(data.get('action') or '').strip().lower()
            if sync_act not in ('play', 'pause', 'seek'):
                return jsonify({'ok': False, 'error': 'Acción sync inválida'}), 400
            try:
                t_sec = max(0.0, float(data.get('time') or 0.0))
            except (TypeError, ValueError):
                t_sec = float(room.get('current_time') or 0.0)
            room['current_time'] = t_sec
            if sync_act == 'play':
                room['is_playing'] = True
            elif sync_act == 'pause':
                room['is_playing'] = False
            sync_payload = {
                'room_id': room_id,
                'action': sync_act,
                'time': t_sec,
                'sent_at': data.get('sent_at') or int(time.time() * 1000),
                'sender_name': sender_name,
                'sender_sid': sid,
            }
            _append_room_event(room, 'sync', sync_payload)
            action_str = f"watch_party_sync_{json.dumps(sync_payload)}"

        elif kind == 'resync_all':
            try:
                t_sec = max(0.0, float(data.get('time', room.get('current_time') or 0.0)))
            except (TypeError, ValueError):
                t_sec = float(room.get('current_time') or 0.0)
            if 'is_playing' in data:
                room['is_playing'] = bool(data.get('is_playing'))
            room['current_time'] = t_sec
            sync_payload = {
                'room_id': room_id,
                'action': 'resync',
                'time': t_sec,
                'is_playing': bool(room.get('is_playing', True)),
                'sent_at': int(time.time() * 1000),
                'sender_name': sender_name,
                'sender_sid': sid,
            }
            _append_room_event(room, 'sync', sync_payload)
            action_str = f"watch_party_sync_{json.dumps(sync_payload)}"

        elif kind == 'stream_changed':
            new_hls_sid = str(data.get('hls_sid') or '').strip()
            try:
                new_aud = max(0, int(data.get('audio_track') or 0))
            except (TypeError, ValueError):
                new_aud = 0
            try:
                t_sec = max(0.0, float(data.get('time') or 0.0))
            except (TypeError, ValueError):
                t_sec = float(room.get('current_time') or 0.0)
            aud_lbl = str(data.get('audio_label') or '').strip()
            if 'quality' in data:
                room['quality'] = hls_transcoder.normalize_quality(data.get('quality'))
            if new_hls_sid:
                room['hls_sid'] = new_hls_sid
                for gt, gd in state.WATCH_PARTY_GUEST_TOKENS.items():
                    if gd.get('room_id') == room_id:
                        st = gd.get('stream_token')
                        if st and st in state.STREAM_TOKENS:
                            state.STREAM_TOKENS[st]['shared_sid'] = new_hls_sid
                            state.STREAM_TOKENS[st]['sessions'] = [new_hls_sid]
            room['audio_track'] = new_aud
            room['audio_label'] = aud_lbl
            room['current_time'] = t_sec
            sc_payload = {
                'room_id': room_id,
                'hls_sid': room['hls_sid'],
                'quality': room.get('quality', 'original'),
                'audio_track': new_aud,
                'audio_label': aud_lbl,
                'time': t_sec,
                'is_playing': bool(room.get('is_playing', True)),
                'sender_name': sender_name,
                'sender_sid': sid,
            }
            _append_room_event(room, 'stream_changed', sc_payload)
            action_str = f"watch_party_stream_changed_{json.dumps(sc_payload)}"

        elif kind == 'settings':
            if 'host_only_control' in data:
                room['host_only_control'] = bool(data.get('host_only_control'))
            if 'guest_access' in data:
                want_ga = bool(data.get('guest_access'))
                if want_ga and room.get('is_adult', False):
                    return jsonify({'ok': False, 'error': 'No se permite acceso sin cuenta en contenido +18 u oculto'}), 403
                room['guest_access'] = want_ga
            if 'is_private' in data:
                room['is_private'] = bool(data.get('is_private'))
            if 'locked' in data:
                room['locked'] = bool(data.get('locked'))
            if 'quality' in data:
                room['quality'] = hls_transcoder.normalize_quality(data.get('quality'))
            if 'mode' in data and str(data.get('mode')) in ('invite', 'room'):
                room['mode'] = str(data.get('mode'))
                if room['mode'] == 'room' and not room.get('room_code'):
                    room['room_code'] = _generate_room_code()
            serialized_now = _serialize_watch_party_room(room)
            st_payload = {
                'event': 'settings',
                'actor_name': sender_name,
                'room_id': room_id,
                'room_code': serialized_now['room_code'],
                'share_url': serialized_now['share_url'],
                'mode': serialized_now['mode'],
                'host_only_control': serialized_now['host_only_control'],
                'guest_access': serialized_now['guest_access'],
                'is_private': serialized_now['is_private'],
                'locked': serialized_now['locked'],
                'quality': serialized_now['quality'],
                'members': serialized_now['members'],
            }
            _append_room_event(room, 'settings', st_payload)
            action_str = f"watch_party_room_{json.dumps(st_payload)}"

        elif kind == 'lock_room':
            room['locked'] = bool(data.get('locked', not room.get('locked', False)))
            serialized_now = _serialize_watch_party_room(room)
            st_payload = {
                'event': 'settings',
                'actor_name': sender_name,
                'room_id': room_id,
                'locked': serialized_now['locked'],
                'guest_access': serialized_now['guest_access'],
                'host_only_control': serialized_now['host_only_control'],
                'quality': serialized_now['quality'],
                'members': serialized_now['members'],
            }
            _append_room_event(room, 'settings', st_payload)
            action_str = f"watch_party_room_{json.dumps(st_payload)}"

        elif kind == 'kick':
            target_sid = str(data.get('target_sid') or '').strip()
            if not target_sid or target_sid == sid:
                return jsonify({'ok': False, 'error': 'target_sid inválido'}), 400
            removed = members.pop(target_sid, None)
            if not removed:
                return jsonify({'ok': False, 'error': 'El participante no está en la sala'}), 404
            kicked_target_sid = target_sid
            revoked_target_for_kick = True
            kicked_payload = {
                'room_id': room_id,
                'target_sid': target_sid,
                'reason': f'{sender_name} te expulsó de la sala',
            }
            serialized_now = _serialize_watch_party_room(room)
            left_payload = {
                'event': 'kicked',
                'actor_sid': target_sid,
                'actor_name': removed.get('name', 'Invitado'),
                'room_id': room_id,
                'members': serialized_now['members'],
            }
            _append_room_event(room, 'kicked', kicked_payload)
            action_str = f"watch_party_room_{json.dumps(left_payload)}"

        elif kind == 'transfer_host':
            target_sid = str(data.get('target_sid') or '').strip()
            target_m = members.get(target_sid)
            if not target_m or target_sid == sid:
                return jsonify({'ok': False, 'error': 'Participante destino inválido'}), 400
            if target_m.get('is_external_guest'):
                return jsonify({'ok': False, 'error': 'No se puede transferir el control a un invitado sin cuenta'}), 400
            members[sid]['role'] = 'guest'
            target_m['role'] = 'host'
            room['host_sid'] = target_sid
            room['host_name'] = target_m.get('name', 'Organizador')
            room['host_email'] = target_m.get('email', '')
            serialized_now = _serialize_watch_party_room(room)
            th_payload = {
                'event': 'host_transferred',
                'new_host_sid': target_sid,
                'new_host_name': room['host_name'],
                'room_id': room_id,
                'members': serialized_now['members'],
            }
            _append_room_event(room, 'settings', th_payload)
            action_str = f"watch_party_room_{json.dumps(th_payload)}"

        elif kind == 'change_media':
            new_media_id = data.get('media_id')
            new_path = str(data.get('path') or '').strip()
            new_title = str(data.get('title') or '').strip()
            new_hls_sid = str(data.get('hls_sid') or '').strip()
            new_quality = hls_transcoder.normalize_quality(data.get('quality') or room.get('quality') or 'original')
            try:
                new_aud = max(0, int(data.get('audio_track') or 0))
            except (TypeError, ValueError):
                new_aud = 0
            try:
                t_sec = max(0.0, float(data.get('time') or 0.0))
            except (TypeError, ValueError):
                t_sec = 0.0

            is_adult_new = False
            conn = None
            try:
                conn = get_db()
                row = None
                if new_media_id is not None and str(new_media_id).strip() != '':
                    row = conn.execute("SELECT id, rel_path, title, is_adult, is_hidden FROM media WHERE id = ?", (new_media_id,)).fetchone()
                if not row and new_path:
                    norm_p = new_path.replace('\\', '/').lstrip('/')
                    row = conn.execute("SELECT id, rel_path, title, is_adult, is_hidden FROM media WHERE rel_path = ? OR rel_path = ? LIMIT 1", (norm_p, new_path)).fetchone()
                if row:
                    new_media_id = row['id']
                    new_path = row['rel_path']
                    if not new_title:
                        new_title = row['title'] or os.path.basename(new_path)
                    is_adult_new = bool(row['is_adult']) or bool(row['is_hidden'])
            except Exception:
                pass
            finally:
                if conn:
                    conn.close()

            if is_adult_new and room.get('guest_access', False):
                return jsonify({'ok': False, 'error': 'No se puede reproducir contenido +18 u oculto en una sala con invitados sin cuenta'}), 403
            if not new_path and not new_media_id:
                return jsonify({'ok': False, 'error': 'media_id o path requerido'}), 400

            room['media_id'] = new_media_id
            room['path'] = new_path
            room['title'] = new_title or 'Video'
            room['hls_sid'] = new_hls_sid
            room['quality'] = new_quality
            room['audio_track'] = new_aud
            room['audio_label'] = str(data.get('audio_label') or '').strip()
            room['current_time'] = t_sec
            room['is_playing'] = bool(data.get('is_playing', True))
            room['is_adult'] = is_adult_new

            # Actualizar autorización de stream_tokens de todos los invitados externos
            for gt, gd in state.WATCH_PARTY_GUEST_TOKENS.items():
                if gd.get('room_id') == room_id:
                    st = gd.get('stream_token')
                    if st and st in state.STREAM_TOKENS:
                        state.STREAM_TOKENS[st]['media_id'] = new_media_id
                        state.STREAM_TOKENS[st]['rel_path'] = new_path
                        state.STREAM_TOKENS[st]['shared_sid'] = new_hls_sid
                        state.STREAM_TOKENS[st]['sessions'] = [new_hls_sid] if new_hls_sid else []

            cm_payload = {
                'room_id': room_id,
                'media_id': new_media_id,
                'path': new_path,
                'title': room['title'],
                'hls_sid': new_hls_sid,
                'quality': new_quality,
                'audio_track': new_aud,
                'audio_label': room['audio_label'],
                'time': t_sec,
                'is_playing': room['is_playing'],
                'sender_name': sender_name,
            }
            _append_room_event(room, 'change_media', cm_payload)
            action_str = f"watch_party_change_media_{json.dumps(cm_payload)}"

        elif kind == 'chat':
            txt = str(data.get('text') or '').strip()[:600]
            if not txt:
                return jsonify({'ok': False, 'error': 'Mensaje vacío'}), 400
            is_reaction = bool(data.get('is_reaction', False))
            chat_payload = {
                'room_id': room_id,
                'sender': sender_name,
                'sender_sid': sid,
                'text': txt,
                'is_reaction': is_reaction,
                'time': int(time.time() * 1000),
            }
            _append_room_event(room, 'reaction' if is_reaction else 'chat', chat_payload)
            prefix = 'party_reaction_' if is_reaction else 'party_chat_'
            action_str = f"{prefix}{json.dumps(chat_payload)}"

        serialized = _serialize_watch_party_room(room)
        room_ref = dict(room)
        room_ref['members'] = dict(members)

    if revoked_target_for_kick and kicked_target_sid:
        _revoke_room_guest_tokens(room_id, target_sid=kicked_target_sid)
        if not kicked_target_sid.startswith('cine_'):
            state.enqueue_session_command(kicked_target_sid, {
                'action': f"watch_party_kicked_{json.dumps(kicked_payload)}",
                'time': time.time(),
                'from_name': sender_name,
                'from_sid': sid,
            })

    delivered = _fanout_watch_party_command(room_ref, action_str, sender_name, from_sid=sid, exclude_sids=(sid,))
    return jsonify({'ok': True, 'delivered': delivered, 'room': serialized})


# ============= COMPARADOR DE PLAYLISTS SPOTIFY =============

def _normalize_track_str(value):
    """Normaliza títulos/artistas quitando acentos, ruido de remaster/feat y puntuación."""
    import unicodedata
    if not value:
        return ''
    text = str(value).replace('\xa0', ' ').strip()
    # Quitar extensiones de audio si vienen incluidas
    text = re.sub(r'\.(?:mp3|m4a|flac|wav|ogg|opus|aac)$', '', text, flags=re.IGNORECASE)
    # Quitar numeración inicial de pista ("01 - ", "02. ")
    text = re.sub(r'^\s*\d{1,3}\s*[-._)]\s+', '', text)
    # Quitar anotaciones comunes entre paréntesis/corchetes (feat, remaster, radio edit, etc.)
    text = re.sub(
        r'\s*[\(\[]\s*(?:feat\.?|ft\.?|with|remaster(?:ed)?|radio\s*edit|single\s*version|album\s*version|'
        r'official\s*(?:audio|video|lyric\s*video|music\s*video)|lyric\s*video|explicit|bonus\s*track|'
        r'deluxe(?:\s*edition)?|\d{4}\s*remaster(?:ed)?).*?[\)\]]',
        '',
        text,
        flags=re.IGNORECASE,
    )
    # Quitar sufijos tipo " - 2011 Remaster", " - Remastered", " - Radio Edit"
    text = re.sub(
        r'\s+-\s+(?:\d{4}\s+)?(?:remaster(?:ed)?(?:\s+\d{4})?|radio\s*edit|single\s*version|album\s*version|live\b).*$',
        '',
        text,
        flags=re.IGNORECASE,
    )
    # Normalizar acentos y minúsculas
    nfd = unicodedata.normalize('NFD', text)
    text = ''.join(ch for ch in nfd if unicodedata.category(ch) != 'Mn').lower()
    text = text.replace('&', ' and ')
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


MAX_SPOTIFY_TRACK_LOOKUPS = 600
_SPOTIFY_TRACK_META_CACHE = {}
_SPOTIFY_CACHE_LOCK = threading.RLock()
_SPOTIFY_CACHE_LOADED = False
_SPOTIFY_CACHE_FILE = os.path.join(_app_data_dir, 'spotify_track_cache.json')
_MAX_SPOTIFY_CACHE_ENTRIES = 5000
_SPOTIFY_TRACK_LINK_RE = re.compile(
    r'(?:open\.spotify\.com/(?:intl-[a-z-]+/)?(?:embed/)?|spotify:)track[/:]([A-Za-z0-9]{15,30})'
)


def _load_spotify_track_cache():
    """Carga una sola vez el caché persistente de pistas de Spotify desde disco."""
    global _SPOTIFY_CACHE_LOADED
    with _SPOTIFY_CACHE_LOCK:
        if _SPOTIFY_CACHE_LOADED:
            return
        _SPOTIFY_CACHE_LOADED = True
        try:
            if os.path.isfile(_SPOTIFY_CACHE_FILE):
                with open(_SPOTIFY_CACHE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    for k, v in data.items():
                        if isinstance(k, str) and isinstance(v, dict) and v.get('title'):
                            _SPOTIFY_TRACK_META_CACHE[k] = dict(v)
        except Exception:
            pass


def _save_spotify_track_cache():
    """Guarda en disco (de forma atómica) el caché de metadatos de tracks de Spotify."""
    with _SPOTIFY_CACHE_LOCK:
        try:
            if len(_SPOTIFY_TRACK_META_CACHE) > _MAX_SPOTIFY_CACHE_ENTRIES:
                excess = len(_SPOTIFY_TRACK_META_CACHE) - _MAX_SPOTIFY_CACHE_ENTRIES
                for k in list(_SPOTIFY_TRACK_META_CACHE.keys())[:excess]:
                    _SPOTIFY_TRACK_META_CACHE.pop(k, None)
            cache_dir = os.path.dirname(os.path.abspath(_SPOTIFY_CACHE_FILE))
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
            tmp_path = f"{_SPOTIFY_CACHE_FILE}.tmp_{os.getpid()}"
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(_SPOTIFY_TRACK_META_CACHE, f, ensure_ascii=False)
            os.replace(tmp_path, _SPOTIFY_CACHE_FILE)
        except Exception as e:
            print(f"⚠️ Warning guardando spotify_track_cache.json: {e}")


def _unescape_json_str(raw_s):
    """Decodifica escapes JSON Unicode/comillas sin corromper UTF-8."""
    if not raw_s:
        return ''
    try:
        return json.loads(f'"{raw_s}"')
    except (ValueError, TypeError):
        import html as html_lib
        return html_lib.unescape(raw_s)


def _spotify_uri_to_url(uri_or_id=''):
    """Convierte un URI, URL o ID de track de Spotify en https://open.spotify.com/track/<id>."""
    val = str(uri_or_id or '').strip()
    if not val:
        return ''
    m = _SPOTIFY_TRACK_LINK_RE.search(val)
    if m:
        return f"https://open.spotify.com/track/{m.group(1)}"
    if re.fullmatch(r'[A-Za-z0-9]{22}', val):
        return f"https://open.spotify.com/track/{val}"
    return ''


def _extract_spotify_image_url(obj, page_html=''):
    """Extrae la primera URL de carátula disponible de una entidad embed de Spotify o su HTML."""
    if isinstance(obj, dict):
        vi_imgs = (obj.get('visualIdentity') or {}).get('image')
        if isinstance(vi_imgs, list):
            for img in vi_imgs:
                if isinstance(img, dict) and img.get('url'):
                    return img['url']
        ca_imgs = (obj.get('coverArt') or {}).get('sources')
        if isinstance(ca_imgs, list):
            for img in ca_imgs:
                if isinstance(img, dict) and img.get('url'):
                    return img['url']
        album_imgs = ((obj.get('albumOfTrack') or {}).get('coverArt') or {}).get('sources')
        if isinstance(album_imgs, list):
            for img in album_imgs:
                if isinstance(img, dict) and img.get('url'):
                    return img['url']
        imgs = obj.get('images')
        if isinstance(imgs, list):
            for img in imgs:
                if isinstance(img, dict) and img.get('url'):
                    return img['url']
    if page_html:
        og_m = re.search(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            page_html,
            re.IGNORECASE,
        ) or re.search(
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            page_html,
            re.IGNORECASE,
        )
        if og_m:
            return og_m.group(1).strip()
        cdn_m = re.search(r'"url"\s*:\s*"(https://i\.scdn\.co/image/[^"]+)"', page_html)
        if cdn_m:
            return cdn_m.group(1)
    return ''


class _SpotifyRateController:
    """Controlador compartido de ritmo y enfriamiento ante HTTP 429 para consultas a Spotify."""

    def __init__(self, uncached_count=1):
        self._lock = threading.Lock()
        self.min_interval = 0.05 if uncached_count <= 30 else 0.18
        self.max_interval = 0.75
        self._next_allowed = 0.0
        self._cooldown_until = 0.0
        self._consecutive_429 = 0

    def wait_turn(self):
        with self._lock:
            now = time.monotonic()
            wake_at = max(now, self._next_allowed, self._cooldown_until)
            self._next_allowed = wake_at + self.min_interval
            delay = wake_at - now
        if delay > 0:
            time.sleep(delay)

    def on_rate_limited(self, retry_after_header=None):
        with self._lock:
            self._consecutive_429 += 1
            parsed_retry = None
            if retry_after_header is not None:
                try:
                    parsed_retry = float(str(retry_after_header).strip())
                except (TypeError, ValueError):
                    parsed_retry = None
            if parsed_retry is not None and parsed_retry > 60:
                return False
            if parsed_retry is not None:
                wait_sec = min(45.0, max(3.0, parsed_retry))
            else:
                wait_sec = min(30.0, 4.0 * (2 ** (self._consecutive_429 - 1)))
            self._cooldown_until = max(self._cooldown_until, time.monotonic() + wait_sec)
            self.min_interval = min(self.max_interval, max(0.25, self.min_interval * 1.35))
            return True

    def on_success(self):
        with self._lock:
            self._consecutive_429 = 0


def _resolve_spotify_track_id(track_id, session=None, pacer=None):
    """Obtiene título y artista de un track individual de Spotify vía embed/oembed (con caché persistente y reintentos)."""
    import html as html_lib

    tid = (track_id or '').strip()
    if not tid:
        return None
    _load_spotify_track_cache()
    with _SPOTIFY_CACHE_LOCK:
        cached = _SPOTIFY_TRACK_META_CACHE.get(tid)
        if cached:
            return dict(cached)

    embed_url = f'https://open.spotify.com/embed/track/{tid}'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept-Language': 'es-MX,es;q=0.9,en;q=0.8',
    }
    client = session or requests
    page_html = ''
    for attempt in range(4):
        if pacer is not None:
            pacer.wait_turn()
        try:
            resp = client.get(embed_url, headers=headers, timeout=10)
        except Exception:
            if attempt < 3:
                time.sleep(min(4.0, 0.8 * (attempt + 1)))
                continue
            resp = None
        if resp is None:
            break
        if resp.status_code == 429:
            retry_hdr = resp.headers.get('Retry-After') if hasattr(resp, 'headers') and resp.headers else None
            if pacer is not None:
                if not pacer.on_rate_limited(retry_hdr):
                    break
            else:
                parsed_r = None
                if retry_hdr is not None:
                    try:
                        parsed_r = float(str(retry_hdr).strip())
                    except (TypeError, ValueError):
                        parsed_r = None
                if parsed_r is not None and parsed_r > 60:
                    break
                time.sleep(min(20.0, max(2.0, parsed_r if parsed_r is not None else (3.0 * (attempt + 1)))))
            continue
        if resp.status_code in (500, 502, 503, 504):
            time.sleep(min(4.0, 0.8 * (attempt + 1)))
            continue
        if resp.status_code == 200:
            if pacer is not None:
                pacer.on_success()
            page_html = resp.text
            break
        break

    t_title = ''
    t_artist = ''
    t_thumb = ''
    duration_ms = 0

    if page_html:
        def _find_track_entity(obj):
            if isinstance(obj, dict):
                if obj.get('type') == 'track' and (obj.get('title') or obj.get('name')):
                    return obj
                for v in obj.values():
                    found = _find_track_entity(v)
                    if found:
                        return found
            elif isinstance(obj, list):
                for v in obj:
                    found = _find_track_entity(v)
                    if found:
                        return found
            return None

        next_match = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', page_html, re.DOTALL)
        if next_match:
            try:
                next_data = json.loads(next_match.group(1))
                entity = (
                    next_data.get('props', {})
                    .get('pageProps', {})
                    .get('state', {})
                    .get('data', {})
                    .get('entity')
                )
                if not isinstance(entity, dict) or not (entity.get('title') or entity.get('name')):
                    entity = _find_track_entity(next_data)
                if isinstance(entity, dict):
                    t_title = (entity.get('title') or entity.get('name') or '').replace('\xa0', ' ').strip()
                    t_artist = (entity.get('subtitle') or '').replace('\xa0', ' ').strip()
                    if not t_artist and isinstance(entity.get('artists'), list):
                        t_artist = ', '.join(
                            (a.get('name') or '').strip()
                            for a in entity.get('artists')
                            if isinstance(a, dict) and (a.get('name') or '').strip()
                        )
                    t_thumb = _extract_spotify_image_url(entity, page_html)
                    duration_ms = entity.get('duration') or 0
            except (ValueError, TypeError):
                pass

        if not t_thumb:
            t_thumb = _extract_spotify_image_url(None, page_html)

        if not t_title:
            tm = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.)+)"\s*,\s*"subtitle"\s*:\s*"((?:[^"\\]|\\.)*)"', page_html)
            if tm:
                t_title = html_lib.unescape(_unescape_json_str(tm.group(1))).replace('\xa0', ' ').strip()
                t_artist = html_lib.unescape(_unescape_json_str(tm.group(2))).replace('\xa0', ' ').strip()
            else:
                title_tag = re.search(r'<title>(.*?)</title>', page_html, re.IGNORECASE | re.DOTALL)
                if title_tag:
                    raw_t = html_lib.unescape(title_tag.group(1)).split('|')[0].strip()
                    if raw_t and 'spotify' not in raw_t.lower():
                        split_re = r'\s+-\s+(?:song(?:\s+and\s+lyrics)?\s+by|canci[oó]n(?:\s+y\s+letra)?\s+de)\s+'
                        if re.search(split_re, raw_t, flags=re.IGNORECASE):
                            parts = re.split(split_re, raw_t, maxsplit=1, flags=re.IGNORECASE)
                            t_title = parts[0].strip()
                            t_artist = parts[1].strip() if len(parts) > 1 else ''
                        else:
                            t_title = raw_t

    if not t_title:
        try:
            if pacer is not None:
                pacer.wait_turn()
            oembed_url = f'https://open.spotify.com/oembed?url=https://open.spotify.com/track/{tid}'
            oe_resp = client.get(oembed_url, headers=headers, timeout=8)
            if oe_resp.status_code == 200:
                oe_json = oe_resp.json() or {}
                oe_title = str(oe_json.get('title') or '').replace('\xa0', ' ').strip()
                if oe_title:
                    t_title = oe_title
                    t_artist = t_artist or ''
                    t_thumb = t_thumb or str(oe_json.get('thumbnail_url') or '').strip()
        except Exception:
            pass

    if not t_title:
        return None

    result = {
        'title': t_title,
        'artist': t_artist,
        'thumbnail': t_thumb,
        'duration_ms': duration_ms,
        'uri': f'spotify:track:{tid}',
        'spotify_url': f'https://open.spotify.com/track/{tid}',
    }
    with _SPOTIFY_CACHE_LOCK:
        if len(_SPOTIFY_TRACK_META_CACHE) >= _MAX_SPOTIFY_CACHE_ENTRIES:
            excess = len(_SPOTIFY_TRACK_META_CACHE) - _MAX_SPOTIFY_CACHE_ENTRIES + 1
            for k in list(_SPOTIFY_TRACK_META_CACHE.keys())[:excess]:
                _SPOTIFY_TRACK_META_CACHE.pop(k, None)
        _SPOTIFY_TRACK_META_CACHE[tid] = dict(result)
    return result


_SPOTIFY_TOKEN_CACHE = {'access_token': '', 'expires_at': 0.0}
_SPOTIFY_USER_TOKEN_CACHE = {
    'access_token': '',
    'expires_at': 0.0,
    'user_id': '',
    'display_name': '',
    'checked_at': 0.0,
}
_SPOTIFY_OAUTH_STATES = {}
_SPOTIFY_TOKEN_LOCK = threading.Lock()
_SPOTIFY_TLS = threading.local()


def _reset_spotify_token_cache():
    with _SPOTIFY_TOKEN_LOCK:
        _SPOTIFY_TOKEN_CACHE['access_token'] = ''
        _SPOTIFY_TOKEN_CACHE['expires_at'] = 0.0
        _SPOTIFY_USER_TOKEN_CACHE['access_token'] = ''
        _SPOTIFY_USER_TOKEN_CACHE['expires_at'] = 0.0
        _SPOTIFY_USER_TOKEN_CACHE['user_id'] = ''
        _SPOTIFY_USER_TOKEN_CACHE['display_name'] = ''
        _SPOTIFY_USER_TOKEN_CACHE['checked_at'] = 0.0


def _check_spotify_oauth_me(token, session=None):
    """Verifica si el token OAuth de usuario sigue válido contra /v1/me/playlists (scope playlist-read-private)."""
    if not token:
        return False, '', ''
    now = time.time()
    with _SPOTIFY_TOKEN_LOCK:
        if _SPOTIFY_USER_TOKEN_CACHE.get('user_id') and (now - float(_SPOTIFY_USER_TOKEN_CACHE.get('checked_at') or 0) < 600):
            return True, _SPOTIFY_USER_TOKEN_CACHE['user_id'], _SPOTIFY_USER_TOKEN_CACHE.get('display_name') or ''
    client = session or requests
    headers = {'Authorization': f'Bearer {token}'}
    try:
        pl_resp = client.get(
            'https://api.spotify.com/v1/me/playlists?limit=1',
            headers=headers,
            timeout=8,
        )
        if pl_resp.status_code in (401, 403):
            return False, '', ''
        if pl_resp.status_code == 200:
            uid = 'oauth_ok'
            dname = ''
            try:
                me_resp = client.get('https://api.spotify.com/v1/me', headers=headers, timeout=6)
                if me_resp.status_code == 200:
                    me = me_resp.json() or {}
                    uid = str(me.get('id') or 'oauth_ok').strip() or 'oauth_ok'
                    dname = str(me.get('display_name') or uid or '').strip()
            except Exception:
                pass
            with _SPOTIFY_TOKEN_LOCK:
                _SPOTIFY_USER_TOKEN_CACHE['user_id'] = uid
                _SPOTIFY_USER_TOKEN_CACHE['display_name'] = dname
                _SPOTIFY_USER_TOKEN_CACHE['checked_at'] = time.time()
            return True, uid, dname
        return None, '', ''
    except Exception:
        return None, '', ''


def _get_spotify_credentials():
    runtime = _load_runtime_config()
    cid = str(runtime.get('spotify_client_id') or os.getenv('SPOTIFY_CLIENT_ID', '') or '').strip()
    csec = str(runtime.get('spotify_client_secret') or os.getenv('SPOTIFY_CLIENT_SECRET', '') or '').strip()
    return cid, csec


def _get_spotify_refresh_token():
    runtime = _load_runtime_config()
    return str(runtime.get('spotify_refresh_token') or os.getenv('SPOTIFY_REFRESH_TOKEN', '') or '').strip()


def _get_spotify_oauth_redirect_uri():
    runtime = _load_runtime_config()
    pub = str(
        runtime.get('public_url')
        or getattr(config, 'PUBLIC_SERVER_URL', '')
        or getattr(config, 'CAST_PUBLIC_URL', '')
        or ''
    ).strip().rstrip('/')
    if pub.startswith('https://'):
        return f"{pub}/api/spotify/oauth/callback"
    active_port = int(os.environ.get('PORT') or os.environ.get('KRAKEN_PORT') or getattr(config, 'SERVER_PORT', 7777))
    return f"http://127.0.0.1:{active_port}/api/spotify/oauth/callback"


def _get_spotify_api_token(force_refresh=False):
    cid, csec = _get_spotify_credentials()
    if not cid or not csec:
        return ''
    now = time.time()
    with _SPOTIFY_TOKEN_LOCK:
        if (not force_refresh) and _SPOTIFY_TOKEN_CACHE['access_token'] and (_SPOTIFY_TOKEN_CACHE['expires_at'] - 60 > now):
            return _SPOTIFY_TOKEN_CACHE['access_token']

    try:
        resp = requests.post(
            'https://accounts.spotify.com/api/token',
            data={'grant_type': 'client_credentials'},
            auth=(cid, csec),
            timeout=10,
        )
        if resp.status_code != 200:
            print(f"⚠️ Spotify OAuth Client Credentials HTTP {resp.status_code}")
            return ''
        payload = resp.json() or {}
        tok = str(payload.get('access_token') or '').strip()
        exp = float(payload.get('expires_in') or 3600)
        if tok:
            with _SPOTIFY_TOKEN_LOCK:
                _SPOTIFY_TOKEN_CACHE['access_token'] = tok
                _SPOTIFY_TOKEN_CACHE['expires_at'] = time.time() + exp
        return tok
    except Exception as e:
        print(f"⚠️ Error obteniendo token Spotify API: {e}")
        return ''


def _get_spotify_user_token(force_refresh=False):
    """Obtiene access token de usuario usando spotify_refresh_token (OAuth 2026 para /playlists/{id}/items)."""
    cid, csec = _get_spotify_credentials()
    rtok = _get_spotify_refresh_token()
    if not cid or not csec or not rtok:
        return ''
    now = time.time()
    with _SPOTIFY_TOKEN_LOCK:
        if (not force_refresh) and _SPOTIFY_USER_TOKEN_CACHE['access_token'] and (_SPOTIFY_USER_TOKEN_CACHE['expires_at'] - 60 > now):
            return _SPOTIFY_USER_TOKEN_CACHE['access_token']

    try:
        resp = requests.post(
            'https://accounts.spotify.com/api/token',
            data={'grant_type': 'refresh_token', 'refresh_token': rtok},
            auth=(cid, csec),
            timeout=10,
        )
        if resp.status_code != 200:
            print(f"⚠️ Spotify User OAuth refresh HTTP {resp.status_code}")
            return ''
        payload = resp.json() or {}
        tok = str(payload.get('access_token') or '').strip()
        exp = float(payload.get('expires_in') or 3600)
        new_rtok = str(payload.get('refresh_token') or '').strip()
        if new_rtok and new_rtok != rtok:
            _save_runtime_config('spotify_refresh_token', new_rtok)
        if tok:
            with _SPOTIFY_TOKEN_LOCK:
                _SPOTIFY_USER_TOKEN_CACHE['access_token'] = tok
                _SPOTIFY_USER_TOKEN_CACHE['expires_at'] = time.time() + exp
        return tok
    except Exception as e:
        print(f"⚠️ Error renovando token OAuth de Spotify: {e}")
        return ''


@api_bp.route('/api/spotify/oauth/init', methods=['POST'])
def spotify_oauth_init():
    """Genera URL de autorización OAuth para conectar la cuenta de Spotify al servidor."""
    data = request.get_json(silent=True) or {}
    ok, err = _require_admin_or_local(data)
    if not ok:
        return err

    cid, csec = _get_spotify_credentials()
    if not cid or not csec:
        return jsonify({
            'ok': False,
            'error': 'Primero guarda tu Spotify Client ID y Client Secret.'
        }), 400

    redirect_uri = _get_spotify_oauth_redirect_uri()
    state_tok = secrets.token_urlsafe(24)
    now = time.time()
    with _SPOTIFY_TOKEN_LOCK:
        for k in list(_SPOTIFY_OAUTH_STATES.keys()):
            if now - _SPOTIFY_OAUTH_STATES[k].get('created_at', 0) > 600:
                _SPOTIFY_OAUTH_STATES.pop(k, None)
        _SPOTIFY_OAUTH_STATES[state_tok] = {
            'created_at': now,
            'redirect_uri': redirect_uri,
        }

    params = urllib.parse.urlencode({
        'client_id': cid,
        'response_type': 'code',
        'redirect_uri': redirect_uri,
        'scope': 'playlist-read-private playlist-read-collaborative user-read-private',
        'state': state_tok,
        'show_dialog': 'true',
    })
    return jsonify({
        'ok': True,
        'auth_url': f'https://accounts.spotify.com/authorize?{params}',
        'redirect_uri': redirect_uri,
    })


@api_bp.route('/api/spotify/oauth/callback', methods=['GET'])
def spotify_oauth_callback():
    """Recibe el código OAuth de Spotify, guarda refresh_token y cierra/notifica al modal."""
    import html as html_lib
    err_param = (request.args.get('error') or '').strip()
    if err_param:
        safe_err = html_lib.escape(err_param)
        return (
            f"<html><body style='background:#050608;color:#fca5a5;font-family:sans-serif;text-align:center;padding:48px;'>"
            f"<h2>Autorización de Spotify cancelada</h2><p>{safe_err}</p></body></html>",
            400,
        )

    state_tok = (request.args.get('state') or '').strip()
    code = (request.args.get('code') or '').strip()
    now = time.time()
    with _SPOTIFY_TOKEN_LOCK:
        st_entry = _SPOTIFY_OAUTH_STATES.pop(state_tok, None) if state_tok else None

    if not st_entry or (now - st_entry.get('created_at', 0) > 600) or not code:
        return (
            "<html><body style='background:#050608;color:#fca5a5;font-family:sans-serif;text-align:center;padding:48px;'>"
            "<h2>Estado OAuth inválido o expirado</h2><p>Vuelve a pulsar Conectar Cuenta de Spotify en Kraken.</p></body></html>",
            400,
        )

    cid, csec = _get_spotify_credentials()
    if not cid or not csec:
        return (
            "<html><body style='background:#050608;color:#fca5a5;font-family:sans-serif;text-align:center;padding:48px;'>"
            "<h2>Faltan credenciales</h2><p>Configura Client ID y Client Secret en Kraken primero.</p></body></html>",
            400,
        )

    try:
        tok_resp = requests.post(
            'https://accounts.spotify.com/api/token',
            data={
                'grant_type': 'authorization_code',
                'code': code,
                'redirect_uri': st_entry['redirect_uri'],
            },
            auth=(cid, csec),
            timeout=12,
        )
        if tok_resp.status_code != 200:
            safe_txt = html_lib.escape(tok_resp.text[:300])
            return (
                f"<html><body style='background:#050608;color:#fca5a5;font-family:sans-serif;text-align:center;padding:48px;'>"
                f"<h2>Spotify rechazó el intercambio (HTTP {tok_resp.status_code})</h2><p>{safe_txt}</p></body></html>",
                400,
            )
        payload = tok_resp.json() or {}
        access_tok = str(payload.get('access_token') or '').strip()
        refresh_tok = str(payload.get('refresh_token') or '').strip()
        exp = float(payload.get('expires_in') or 3600)
        if refresh_tok:
            _save_runtime_config('spotify_refresh_token', refresh_tok)
        if access_tok:
            with _SPOTIFY_TOKEN_LOCK:
                _SPOTIFY_USER_TOKEN_CACHE['access_token'] = access_tok
                _SPOTIFY_USER_TOKEN_CACHE['expires_at'] = time.time() + exp
    except Exception as e:
        safe_ex = html_lib.escape(str(e))
        return (
            f"<html><body style='background:#050608;color:#fca5a5;font-family:sans-serif;text-align:center;padding:48px;'>"
            f"<h2>Error de red con Spotify</h2><p>{safe_ex}</p></body></html>",
            502,
        )

    return """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Spotify Conectado — Kraken</title></head>
    <body style="background:#050608;color:#e4e4e7;font-family:-apple-system,BlinkMacSystemFont,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;text-align:center;padding:24px;">
        <div style="max-width:420px;background:#0f1217;border:1px solid rgba(16,185,129,0.4);border-radius:18px;padding:28px;box-shadow:0 20px 50px rgba(0,0,0,0.6);">
            <div style="font-size:40px;margin-bottom:10px;">✅</div>
            <h2 style="color:#34d399;margin:0 0 8px 0;">¡Spotify conectado con Kraken!</h2>
            <p style="font-size:13px;color:#a1a1aa;margin:0 0 18px 0;">Ya puedes importar playlists de más de 100 canciones. Puedes cerrar esta ventana y volver a Kraken.</p>
            <button onclick="window.close()" style="background:#10b981;color:#04110b;border:none;border-radius:10px;padding:10px 20px;font-weight:700;cursor:pointer;">Cerrar ventana</button>
        </div>
        <script>
            try { if (window.opener) window.opener.postMessage('kraken-spotify-oauth-ok', '*'); } catch (_) {}
            setTimeout(function() { try { window.close(); } catch (_) {} }, 1800);
        </script>
    </body></html>"""


@api_bp.route('/api/spotify/oauth/disconnect', methods=['POST'])
def spotify_oauth_disconnect():
    """Desconecta la autorización OAuth de Spotify guardada en el servidor."""
    data = request.get_json(silent=True) or {}
    ok, err = _require_admin_or_local(data)
    if not ok:
        return err
    _save_runtime_config('spotify_refresh_token', '')
    _reset_spotify_token_cache()
    return jsonify({'ok': True})


def _extract_spotify_api_tracks(kind, sp_id, max_tracks=2000):
    """Obtiene playlists o álbumes completos via Spotify Web API 2026 paginando más allá de 100 tracks."""
    _SPOTIFY_TLS.last_api_note = ''
    _SPOTIFY_TLS.last_owner_name = ''
    _SPOTIFY_TLS.last_total_hint = 0
    cid, csec = _get_spotify_credentials()
    if not cid or not csec:
        return None, None

    sess = requests.Session()

    if kind == 'playlist':
        token = _get_spotify_user_token()
        if not token:
            _SPOTIFY_TLS.last_api_note = 'needs_oauth'
            return None, None
        token_getter = _get_spotify_user_token
    else:
        token = _get_spotify_user_token() or _get_spotify_api_token()
        if not token:
            return None, None
        token_getter = (lambda force_refresh=False: _get_spotify_user_token(force_refresh=force_refresh) or _get_spotify_api_token(force_refresh=force_refresh))

    headers = {'Authorization': f'Bearer {token}'}
    base_ep = f"https://api.spotify.com/v1/{'playlists' if kind == 'playlist' else 'albums'}/{sp_id}"
    resp = sess.get(base_ep, headers=headers, timeout=12)
    if resp.status_code == 401:
        token = token_getter(force_refresh=True)
        if not token:
            _SPOTIFY_TLS.last_api_note = 'api_forbidden' if kind == 'playlist' else ''
            return None, None
        headers = {'Authorization': f'Bearer {token}'}
        resp = sess.get(base_ep, headers=headers, timeout=12)
    if resp.status_code != 200:
        if kind == 'playlist':
            if resp.status_code == 403:
                me_ok, _, _ = _check_spotify_oauth_me(token, session=sess)
                _SPOTIFY_TLS.last_api_note = 'foreign_playlist' if me_ok is True else 'api_forbidden'
            elif resp.status_code == 401:
                _SPOTIFY_TLS.last_api_note = 'api_forbidden'
            else:
                _SPOTIFY_TLS.last_api_note = 'api_error'
        return None, None

    data = resp.json() or {}
    pl_name = (data.get('name') or 'Playlist de Spotify').strip()
    collection_images = data.get('images') or []
    collection_thumb = (collection_images[0].get('url') if collection_images and isinstance(collection_images[0], dict) else '') or ''

    owner_obj = data.get('owner') or {}
    owner_id = str(owner_obj.get('id') or '').strip()
    owner_name = str(owner_obj.get('display_name') or owner_id or '').strip()
    inline_container = data.get('items') if isinstance(data.get('items'), dict) else (data.get('tracks') if isinstance(data.get('tracks'), dict) else {})
    total_hint = int((inline_container or {}).get('total') or 0)
    _SPOTIFY_TLS.last_owner_name = owner_name
    _SPOTIFY_TLS.last_total_hint = total_hint

    tracks = []

    def _append_page(page_obj):
        if not isinstance(page_obj, dict):
            return
        for raw_item in (page_obj.get('items') or []):
            if not isinstance(raw_item, dict):
                continue
            if kind == 'playlist':
                tr = raw_item.get('item') if isinstance(raw_item.get('item'), dict) else raw_item.get('track')
            else:
                tr = raw_item
            if not isinstance(tr, dict):
                continue
            t_title = (tr.get('name') or '').strip()
            if not t_title:
                continue
            artists = tr.get('artists') or []
            t_artist = ', '.join(str(a.get('name') or '').strip() for a in artists if isinstance(a, dict) and a.get('name')).strip()
            alb_imgs = ((tr.get('album') or {}).get('images') or []) if kind == 'playlist' else []
            t_thumb = (alb_imgs[0].get('url') if alb_imgs and isinstance(alb_imgs[0], dict) else '') or collection_thumb
            t_uri = tr.get('uri') or ''
            t_ext_url = ((tr.get('external_urls') or {}).get('spotify')) or _spotify_uri_to_url(t_uri or tr.get('id') or '')
            tracks.append({
                'title': t_title,
                'artist': t_artist,
                'thumbnail': t_thumb,
                'duration_ms': tr.get('duration_ms') or 0,
                'uri': t_uri,
                'spotify_url': t_ext_url,
            })
            if len(tracks) >= max_tracks:
                break

    if kind == 'playlist':
        # Endpoint 2026: GET /v1/playlists/{id}/items (con fallback a inline_container o /tracks)
        items_ep = f"https://api.spotify.com/v1/playlists/{sp_id}/items?limit=100"
        items_resp = sess.get(items_ep, headers=headers, timeout=12)
        if items_resp.status_code == 401:
            token = _get_spotify_user_token(force_refresh=True)
            if token:
                headers = {'Authorization': f'Bearer {token}'}
                items_resp = sess.get(items_ep, headers=headers, timeout=12)
        tracks_page = None
        if items_resp.status_code == 200:
            tracks_page = items_resp.json() or {}
        elif items_resp.status_code in (403, 404):
            if isinstance(inline_container, dict) and (inline_container.get('items') or []):
                tracks_page = inline_container
            elif items_resp.status_code == 404:
                items_resp = sess.get(f"https://api.spotify.com/v1/playlists/{sp_id}/tracks?limit=100", headers=headers, timeout=12)
                tracks_page = (items_resp.json() or {}) if items_resp.status_code == 200 else None

        if not tracks_page:
            if items_resp.status_code == 403:
                _SPOTIFY_TLS.last_api_note = 'foreign_playlist'
            elif items_resp.status_code == 401:
                _SPOTIFY_TLS.last_api_note = 'api_forbidden'
            else:
                _SPOTIFY_TLS.last_api_note = 'api_error'
            return None, None
    else:
        tracks_page = data.get('tracks') if isinstance(data.get('tracks'), dict) else {}

    _append_page(tracks_page)
    next_url = tracks_page.get('next')
    pages_fetched = 1
    while next_url and len(tracks) < max_tracks and pages_fetched < 25:
        p_resp = sess.get(next_url, headers=headers, timeout=12)
        if p_resp.status_code != 200:
            break
        p_data = p_resp.json() or {}
        _append_page(p_data)
        next_url = p_data.get('next')
        pages_fetched += 1

    return pl_name, tracks


def _extract_spotify_embed_tracks(url='', raw_text=''):
    """Extrae título y pistas de un enlace público de Spotify (playlist/álbum/tracks) o lista de texto."""
    import concurrent.futures
    import html as html_lib
    import threading

    playlist_name = 'Playlist de Spotify'
    tracks = []
    source_mode = 'text'
    unresolved_count = 0

    clean_url = (url or '').strip()
    if clean_url:
        try:
            _sp_parsed = urllib.parse.urlparse(clean_url)
            _sp_host = (_sp_parsed.hostname or '').strip().lower()
        except Exception:
            _sp_host = ''
        if _sp_parsed.scheme in ('http', 'https') and _sp_host in ('spotify.link', 'spoti.fi', 'sp.link'):
            try:
                cur_short = clean_url
                for _hop in range(4):
                    if not _is_public_http_url_safe(cur_short):
                        break
                    red_resp = requests.get(
                        cur_short,
                        headers={
                            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                        },
                        allow_redirects=False,
                        timeout=8,
                    )
                    loc = red_resp.headers.get('Location') or ''
                    red_resp.close()
                    if red_resp.status_code in (301, 302, 303, 307, 308) and loc:
                        cur_short = urllib.parse.urljoin(cur_short, loc)
                        loc_host = (urllib.parse.urlparse(cur_short).hostname or '').strip().lower()
                        if loc_host.endswith('spotify.com'):
                            clean_url = cur_short
                            if loc_host == 'open.spotify.com':
                                break
                            continue
                    break
            except Exception:
                pass

    pl_match = re.search(r'(?:open\.spotify\.com/(?:intl-[a-z-]+/)?|spotify:)(playlist|album)[/:]([A-Za-z0-9]+)', clean_url) if clean_url else None

    if clean_url and not pl_match:
        if _SPOTIFY_TRACK_LINK_RE.search(clean_url):
            raw_text = f"{clean_url}\n{raw_text}".strip() if (raw_text and raw_text.strip()) else clean_url
            clean_url = ''
        else:
            raise ValueError('Enlace inválido. Pega una URL de playlist, álbum o canciones de Spotify (ej. https://open.spotify.com/playlist/...).')

    if pl_match:
        kind, sp_id = pl_match.group(1), pl_match.group(2)
        api_name, api_tracks = _extract_spotify_api_tracks(kind, sp_id)
        if api_tracks:
            return (api_name or playlist_name), api_tracks, f'spotify_api_{kind}', unresolved_count

        embed_url = f'https://open.spotify.com/embed/{kind}/{sp_id}'
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept-Language': 'es-MX,es;q=0.9,en;q=0.8',
        }
        resp = requests.get(embed_url, headers=headers, timeout=15)
        if resp.status_code == 404:
            raise ValueError('Spotify no encontró esa playlist (puede ser privada o el enlace no existe).')
        if resp.status_code != 200:
            raise ValueError(f'Spotify respondió HTTP {resp.status_code}. Si la playlist es privada, pega las canciones abajo.')

        page_html = resp.text
        source_mode = f'spotify_{kind}'

        def _find_entity(obj):
            if isinstance(obj, dict):
                if isinstance(obj.get('trackList'), list):
                    return obj
                for v in obj.values():
                    found = _find_entity(v)
                    if found:
                        return found
            elif isinstance(obj, list):
                for v in obj:
                    found = _find_entity(v)
                    if found:
                        return found
            return None

        next_match = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', page_html, re.DOTALL)
        if next_match:
            try:
                next_data = json.loads(next_match.group(1))
                entity = (
                    next_data.get('props', {})
                    .get('pageProps', {})
                    .get('state', {})
                    .get('data', {})
                    .get('entity')
                )
                if not isinstance(entity, dict) or not isinstance(entity.get('trackList'), list):
                    entity = _find_entity(next_data)
                if isinstance(entity, dict):
                    playlist_name = (entity.get('name') or entity.get('title') or playlist_name).strip()
                    collection_thumb = _extract_spotify_image_url(entity, page_html)
                    for item in entity.get('trackList') or []:
                        if not isinstance(item, dict):
                            continue
                        t_title = (item.get('title') or '').replace('\xa0', ' ').strip()
                        t_artist = (item.get('subtitle') or '').replace('\xa0', ' ').strip()
                        t_uri = item.get('uri') or ''
                        if t_title:
                            tracks.append({
                                'title': t_title,
                                'artist': t_artist,
                                'thumbnail': _extract_spotify_image_url(item) or collection_thumb,
                                'duration_ms': item.get('duration') or 0,
                                'uri': t_uri,
                                'spotify_url': _spotify_uri_to_url(t_uri or item.get('id') or ''),
                            })
            except (ValueError, TypeError):
                pass

        # Fallback regex sobre HTML embed si no vino __NEXT_DATA__ completo
        if not tracks:
            collection_thumb = _extract_spotify_image_url(None, page_html)
            title_tag = re.search(r'<title>(.*?)</title>', page_html, re.IGNORECASE | re.DOTALL)
            if title_tag:
                raw_t = html_lib.unescape(title_tag.group(1)).split('|')[0].strip()
                if raw_t and 'spotify' not in raw_t.lower():
                    playlist_name = raw_t
            for tm in re.finditer(r'"title"\s*:\s*"((?:[^"\\]|\\.)+)"\s*,\s*"subtitle"\s*:\s*"((?:[^"\\]|\\.)*)"', page_html):
                t_title = html_lib.unescape(_unescape_json_str(tm.group(1))).replace('\xa0', ' ').strip()
                t_artist = html_lib.unescape(_unescape_json_str(tm.group(2))).replace('\xa0', ' ').strip()
                t_uri = ''
                obj_start = page_html.rfind('{', max(0, tm.start() - 400), tm.start())
                obj_end = page_html.find('}', tm.end(), min(len(page_html), tm.end() + 400))
                if obj_start != -1 and obj_end != -1:
                    uri_m = re.search(r'"uri"\s*:\s*"(spotify:track:[A-Za-z0-9]+)"', page_html[obj_start:obj_end + 1])
                    if uri_m:
                        t_uri = uri_m.group(1)
                if t_title:
                    tracks.append({
                        'title': t_title,
                        'artist': t_artist,
                        'thumbnail': collection_thumb,
                        'duration_ms': 0,
                        'uri': t_uri,
                        'spotify_url': _spotify_uri_to_url(t_uri),
                    })

    if raw_text and raw_text.strip():
        if not pl_match:
            playlist_name = 'Lista Importada'
        raw_entries = []
        unique_tids = []
        seen_tids = set()
        for tr in tracks:
            m_uri = _SPOTIFY_TRACK_LINK_RE.search(tr.get('spotify_url') or tr.get('uri') or '')
            if m_uri:
                seen_tids.add(m_uri.group(1))

        for raw_line in raw_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            lower_line = line.lower()
            if lower_line.startswith('track name,') or lower_line.startswith('spotify uri,'):
                continue

            tids_in_line = _SPOTIFY_TRACK_LINK_RE.findall(line)
            if tids_in_line:
                for tid in tids_in_line:
                    if tid not in seen_tids:
                        seen_tids.add(tid)
                        if len(unique_tids) < MAX_SPOTIFY_TRACK_LOOKUPS:
                            unique_tids.append(tid)
                            raw_entries.append({'_resolve_tid': tid})
                        else:
                            unresolved_count += 1
                continue

            # Quitar numeración inicial ("1. ", "01 - ")
            line = re.sub(r'^\s*\d+[.)]\s+', '', line)
            if ' - ' in line:
                left, right = line.split(' - ', 1)
                raw_entries.append({'title': right.strip(), 'artist': left.strip(), 'duration_ms': 0, 'uri': '', 'spotify_url': ''})
            else:
                raw_entries.append({'title': line, 'artist': '', 'duration_ms': 0, 'uri': '', 'spotify_url': ''})

        resolved_map = {}
        if unique_tids:
            if not pl_match:
                source_mode = 'spotify_tracks'
                if playlist_name == 'Lista Importada':
                    playlist_name = 'Canciones de Spotify'

            _load_spotify_track_cache()
            uncached_tids = []
            with _SPOTIFY_CACHE_LOCK:
                for tid in unique_tids:
                    cached = _SPOTIFY_TRACK_META_CACHE.get(tid)
                    if cached:
                        resolved_map[tid] = dict(cached)
                    else:
                        uncached_tids.append(tid)

            if uncached_tids:
                tls = threading.local()
                pacer = _SpotifyRateController(uncached_count=len(uncached_tids))
                workers = min(4, len(uncached_tids)) if len(uncached_tids) <= 40 else 3

                def _fetch_track(tid):
                    sess = getattr(tls, 'session', None)
                    if sess is None:
                        sess = requests.Session()
                        tls.session = sess
                    return tid, _resolve_spotify_track_id(tid, session=sess, pacer=pacer)

                newly_resolved = 0
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                    for tid, meta in executor.map(_fetch_track, uncached_tids):
                        if meta:
                            resolved_map[tid] = meta
                            newly_resolved += 1

                if newly_resolved > 0:
                    _save_spotify_track_cache()

        for entry in raw_entries:
            if '_resolve_tid' in entry:
                meta = resolved_map.get(entry['_resolve_tid'])
                if meta:
                    tracks.append(dict(meta))
                else:
                    unresolved_count += 1
            else:
                tracks.append(entry)

    return playlist_name, tracks, source_mode, unresolved_count


def _match_spotify_tracks_with_library(spotify_tracks):
    """Compara pistas de Spotify contra audio en kraken.db (maneja tags normales, invertidos y filename)."""
    from difflib import SequenceMatcher

    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT id, rel_path, filename, title, artist, album, duration_sec, bit_rate
        FROM media
        WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0
    """)
    rows = c.fetchall()
    conn.close()

    lib_entries = []
    exact_pair_map = {}
    token_index = {}

    for idx, r in enumerate(rows):
        rel_path = (r['rel_path'] or '').replace('\\', '/')
        filename = r['filename'] or os.path.basename(rel_path)
        title_raw = r['title'] or ''
        artist_raw = r['artist'] or ''
        base_name = os.path.splitext(filename)[0]

        n_title = _normalize_track_str(title_raw)
        n_artist = _normalize_track_str(artist_raw)
        n_file = _normalize_track_str(base_name)

        entry = {
            'id': r['id'],
            'path': rel_path,
            'filename': filename,
            'title': title_raw or base_name,
            'artist': artist_raw or 'Desconocido',
            'album': r['album'] or '',
            'bit_rate': int(r['bit_rate'] or 0),
            'n_title': n_title,
            'n_artist': n_artist,
            'n_file': n_file,
        }
        lib_entries.append(entry)

        if n_title and n_artist:
            exact_pair_map.setdefault((n_title, n_artist), idx)
            exact_pair_map.setdefault((n_artist, n_title), idx)

        for tok in set(f"{n_title} {n_artist} {n_file}".split()):
            if len(tok) >= 2:
                token_index.setdefault(tok, set()).add(idx)

    def _artist_similarity(sp_artists_list, lib_artist_str):
        if not sp_artists_list or not lib_artist_str:
            return 0.0
        best = 0.0
        for sp_a in sp_artists_list:
            if not sp_a:
                continue
            if sp_a == lib_artist_str or sp_a in lib_artist_str or lib_artist_str in sp_a:
                return 1.0
            best = max(best, SequenceMatcher(None, sp_a, lib_artist_str).ratio())
        return best

    def _title_similarity(sp_t, lib_t):
        if not sp_t or not lib_t:
            return 0.0
        if sp_t == lib_t:
            return 1.0
        if len(sp_t) >= 4 and (sp_t in lib_t or lib_t in sp_t):
            shorter, longer = (sp_t, lib_t) if len(sp_t) <= len(lib_t) else (lib_t, sp_t)
            if len(shorter) / max(1, len(longer)) >= 0.68:
                return 0.94
        return SequenceMatcher(None, sp_t, lib_t).ratio()

    results = []
    found_count = 0
    seen_matched_paths = set()
    seen_missing_keys = set()

    for pos, sp in enumerate(spotify_tracks):
        raw_title = sp.get('title') or ''
        raw_artist = sp.get('artist') or ''
        n_sp_title = _normalize_track_str(raw_title)
        n_sp_artist = _normalize_track_str(raw_artist)

        # Separar múltiples artistas de Spotify ("Artista 1, Artista 2")
        sp_artist_parts = [_normalize_track_str(a) for a in re.split(r'[,·;&]', raw_artist) if a.strip()]
        if n_sp_artist and n_sp_artist not in sp_artist_parts:
            sp_artist_parts.insert(0, n_sp_artist)
        primary_artist = sp_artist_parts[0] if sp_artist_parts else ''

        matched_idx = None
        best_score = 0.0

        # 1. Fast-path O(1) exacto (normal o invertido)
        for cand_a in sp_artist_parts:
            hit = exact_pair_map.get((n_sp_title, cand_a))
            if hit is not None:
                matched_idx = hit
                best_score = 1.0
                break

        # 2. Búsqueda por candidatos con índice invertido de tokens
        if matched_idx is None and n_sp_title:
            query_tokens = [tok for tok in f"{n_sp_title} {n_sp_artist}".split() if len(tok) >= 2]
            candidate_counts = {}
            for tok in query_tokens:
                for idx in token_index.get(tok, ()):
                    candidate_counts[idx] = candidate_counts.get(idx, 0) + 1

            # Tomar los top 60 candidatos con más palabras en común
            top_candidates = sorted(candidate_counts.items(), key=lambda kv: kv[1], reverse=True)[:60]
            for idx, _cnt in top_candidates:
                entry = lib_entries[idx]
                score = 0.0

                if sp_artist_parts:
                    # Caso normal: title vs n_title, artist vs n_artist
                    t1 = _title_similarity(n_sp_title, entry['n_title'])
                    a1 = _artist_similarity(sp_artist_parts, entry['n_artist'])
                    if t1 >= 0.82 and a1 >= 0.72:
                        score = max(score, 0.65 * t1 + 0.35 * a1)

                    # Caso invertido (común en la biblioteca: title=artista, artist=canción)
                    t2 = _title_similarity(n_sp_title, entry['n_artist'])
                    a2 = _artist_similarity(sp_artist_parts, entry['n_title'])
                    if t2 >= 0.82 and a2 >= 0.72:
                        score = max(score, 0.65 * t2 + 0.35 * a2)

                    # Caso filename ("01 - Artista - Canción"): evaluar similitud SOLO sobre la parte del título
                    if entry['n_file']:
                        exact_word_title = bool(
                            n_sp_title
                            and re.search(rf'(?:^|\s){re.escape(n_sp_title)}(?:\s|$)', entry['n_file'])
                        )
                        has_artist_in_file = any(
                            cand_a and re.search(rf'(?:^|\s){re.escape(cand_a)}(?:\s|$)', entry['n_file'])
                            for cand_a in sp_artist_parts
                        )
                        if exact_word_title and (has_artist_in_file or _artist_similarity(sp_artist_parts, entry['n_artist']) >= 0.75):
                            score = max(score, 0.93)
                        elif has_artist_in_file or _artist_similarity(sp_artist_parts, entry['n_artist']) >= 0.78:
                            file_title_rem = entry['n_file']
                            for cand_a in sorted(sp_artist_parts, key=len, reverse=True):
                                if cand_a:
                                    file_title_rem = re.sub(
                                        rf'(?:^|\s){re.escape(cand_a)}(?=\s|$)',
                                        ' ',
                                        file_title_rem,
                                    ).strip()
                            file_title_rem = re.sub(r'^(?:\d+\s+)+', '', file_title_rem).strip()
                            if file_title_rem:
                                f_title_sim = _title_similarity(n_sp_title, file_title_rem)
                                if f_title_sim >= 0.82:
                                    score = max(score, 0.65 * f_title_sim + 0.35 * 0.95)
                else:
                    # Sin artista (lista manual solo por título)
                    t_only = max(
                        _title_similarity(n_sp_title, entry['n_title']),
                        _title_similarity(n_sp_title, entry['n_file']),
                    )
                    if t_only >= 0.86:
                        score = max(score, t_only)

                if score > best_score:
                    best_score = score
                    if score >= 0.80:
                        matched_idx = idx

        match_obj = None
        is_dup = False
        if matched_idx is not None:
            m = lib_entries[matched_idx]
            found_count += 1
            is_dup = m['path'] in seen_matched_paths
            seen_matched_paths.add(m['path'])
            m_br = int(m.get('bit_rate') or 0)
            match_obj = {
                'path': m['path'],
                'filename': m['filename'],
                'title': m['title'],
                'artist': m['artist'],
                'album': m['album'],
                'bit_rate': m_br,
                'bitrate_kbps': int(round(m_br / 1000)) if m_br > 0 else 0,
                'score': round(best_score, 2),
            }
        else:
            sp_ref = str(sp.get('uri') or sp.get('spotify_url') or '')
            m_tid = _SPOTIFY_TRACK_LINK_RE.search(sp_ref)
            if m_tid:
                miss_key = ('sp_id', m_tid.group(1))
            elif n_sp_title or n_sp_artist:
                miss_key = ('txt', n_sp_title, n_sp_artist)
            else:
                miss_key = None
            if miss_key is not None:
                is_dup = miss_key in seen_missing_keys
                seen_missing_keys.add(miss_key)

        results.append({
            'index': pos + 1,
            'title': raw_title,
            'artist': raw_artist,
            'query': f"{raw_artist} - {raw_title}".strip(' -'),
            'uri': sp.get('uri') or '',
            'spotify_url': sp.get('spotify_url') or _spotify_uri_to_url(sp.get('uri') or ''),
            'found': match_obj is not None,
            'is_duplicate_in_playlist': is_dup,
            'match': match_obj,
        })

    return results, found_count


@api_bp.route('/api/spotify/check_playlist', methods=['POST'])
def spotify_check_playlist():
    """Analiza una playlist/álbum de Spotify (o texto) y detecta qué canciones existen en la biblioteca."""
    is_expired, exp_msg = _get_token_expiry_status(request)
    if is_expired:
        return jsonify({'ok': False, 'auth_expired': True, 'expired': True, 'error': exp_msg}), 403
    user_email = get_user_from_request(request)
    if not user_email and not _is_direct_local_request():
        return jsonify({'ok': False, 'error': 'Inicia sesión en Kraken para usar el comparador de Spotify.'}), 401

    data = request.get_json(silent=True) or {}
    url = (data.get('url') or '').strip()
    raw_text = (data.get('raw_text') or '').strip()

    if not url and not raw_text:
        return jsonify({'ok': False, 'error': 'Ingresa un enlace de Spotify o pega la lista de canciones.'}), 400

    _SPOTIFY_TLS.last_api_note = ''
    _SPOTIFY_TLS.last_owner_name = ''
    _SPOTIFY_TLS.last_total_hint = 0
    try:
        playlist_name, sp_tracks, source_mode, unresolved_count = _extract_spotify_embed_tracks(url=url, raw_text=raw_text)
    except ValueError as ve:
        return jsonify({'ok': False, 'error': str(ve)}), 400
    except Exception as e:
        return jsonify({'ok': False, 'error': f'No se pudo leer la playlist de Spotify: {e}'}), 502

    if not sp_tracks:
        return jsonify({
            'ok': False,
            'error': 'No se pudieron extraer canciones de ese enlace (puede ser privada, vacía o bloqueada temporalmente por Spotify). Prueba pegando los títulos en texto.'
        }), 404

    compared, found_count = _match_spotify_tracks_with_library(sp_tracks)
    total = len(compared)
    unique_found_count = len({t['match']['path'] for t in compared if t.get('found') and t.get('match')})
    duplicate_found_count = max(0, found_count - unique_found_count)
    missing_count = total - found_count
    unique_missing_count = sum(1 for t in compared if not t.get('found') and not t.get('is_duplicate_in_playlist'))
    duplicate_missing_count = max(0, missing_count - unique_missing_count)
    match_percent = round((found_count / total) * 100) if total else 0
    spotify_api_used = str(source_mode or '').startswith('spotify_api_')
    sp_total_hint = int(getattr(_SPOTIFY_TLS, 'last_total_hint', 0) or 0)
    sp_owner_name = str(getattr(_SPOTIFY_TLS, 'last_owner_name', '') or '')
    possibly_truncated_100 = (
        (not spotify_api_used)
        and source_mode in ('spotify_playlist', 'spotify_album')
        and (sp_total_hint > total if sp_total_hint > 0 else total == 100)
    )
    cid, csec = _get_spotify_credentials()
    has_sp_api = bool(cid and csec)
    has_sp_oauth = bool(_get_spotify_refresh_token())
    sp_api_note = '' if spotify_api_used else (getattr(_SPOTIFY_TLS, 'last_api_note', '') or '')

    return jsonify({
        'ok': True,
        'playlist_name': playlist_name,
        'source_mode': source_mode,
        'spotify_api_used': spotify_api_used,
        'possibly_truncated_100': possibly_truncated_100,
        'has_spotify_api': has_sp_api,
        'has_spotify_oauth': has_sp_oauth,
        'spotify_api_note': sp_api_note,
        'spotify_owner_name': sp_owner_name,
        'spotify_total_hint': sp_total_hint,
        'total': total,
        'found_count': found_count,
        'unique_found_count': unique_found_count,
        'duplicate_found_count': duplicate_found_count,
        'missing_count': missing_count,
        'unique_missing_count': unique_missing_count,
        'duplicate_missing_count': duplicate_missing_count,
        'match_percent': match_percent,
        'unresolved_count': unresolved_count,
        'tracks': compared,
    })


@api_bp.route('/api/spotify/create_playlist', methods=['POST'])
def spotify_create_playlist():
    """Crea (o actualiza) una playlist de Kraken con las rutas locales encontradas desde Spotify."""
    import uuid
    data = request.get_json(silent=True) or {}
    owner, err = _resolve_playlist_owner(data)
    if err:
        return err

    name = (data.get('name') or '').strip()
    paths = data.get('paths') or []

    if not name:
        return jsonify({'ok': False, 'error': 'Nombre de playlist requerido'}), 400
    clean_paths = [str(p).strip() for p in paths if str(p).strip()]
    if not clean_paths:
        return jsonify({'ok': False, 'error': 'No hay canciones disponibles para agregar a la playlist'}), 400

    conn = get_db()
    c = conn.cursor()
    try:
        path_col = _playlist_items_path_col(c)
        c.execute("SELECT id FROM playlists WHERE name = ? AND owner_email = ?", (name, owner))
        row = c.fetchone()
        if row:
            pl_id = row['id']
        else:
            pl_id = str(uuid.uuid4())
            c.execute(
                "INSERT INTO playlists (id, name, owner_email, created_at) VALUES (?, ?, ?, ?)",
                (pl_id, name, owner, time.time())
            )

        c.execute("SELECT MAX(position) FROM playlist_items WHERE playlist_id = ?", (pl_id,))
        max_pos = c.fetchone()[0]
        curr_pos = (max_pos + 1) if max_pos is not None else 0

        added = 0
        ignored = 0
        for p in clean_paths:
            c.execute(f"SELECT COUNT(*) FROM playlist_items WHERE playlist_id = ? AND {path_col} = ?", (pl_id, p))
            if c.fetchone()[0] == 0:
                c.execute(
                    f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)",
                    (pl_id, p, curr_pos)
                )
                added += 1
                curr_pos += 1
            else:
                ignored += 1

        conn.commit()
        _clear_library_caches()
        return jsonify({'ok': True, 'name': name, 'count': added, 'ignored': ignored, 'owner': owner})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    finally:
        conn.close()


def _dashboard_alerts(storage, beta_alerts):
    """Lo que necesita atención del administrador, con lo más grave primero."""
    alerts = []

    def add(level, text, action='', label=''):
        alerts.append({'level': level, 'text': text, 'action': action, 'label': label})

    if not storage['media_online']:
        add('error', 'No se encuentra el disco de la biblioteca. Conéctalo; mientras tanto no se puede reproducir nada.')
    elif 0 < storage['disk_free_gb'] < 20:
        add('warn', f"Quedan {storage['disk_free_gb']:.0f} GB libres en el disco de la biblioteca.", 'duplicates', 'Ver duplicados')
    if 0 < storage['temp_free_gb'] < 5:
        add('error', f"El servidor tiene {storage['temp_free_gb']:.1f} GB libres: no puede convertir videos hasta que tenga al menos 5 GB.")
    try:
        failed = two_factor.recent_logins(1)[1]
        if failed >= 3:
            add('warn', f'{failed} intentos fallidos de entrar en las últimas 24 horas.', 'users', 'Ver accesos')
    except Exception:
        pass
    if str(get_master_pin()) == _DEFAULT_RUNTIME['pin']:
        add('warn', 'Sigues usando el PIN de fábrica, que cualquiera puede conocer.', 'general', 'Cambiar PIN')
    if state.progress_status.get('engines_outdated'):
        add('warn', 'Los motores de descarga están desactualizados y pueden fallar.', 'downloader', 'Actualizar')
    ending = [b['username'] for b in beta_alerts if b['expiring_soon']]
    if ending:
        add('info', f"Caduca en menos de 24 horas: {', '.join(ending[:3])}{' y más' if len(ending) > 3 else ''}.", 'users', 'Ver usuarios')
    return alerts


def _dashboard_week(cur, now):
    """Lo más visto y quién usó más Kraken en los últimos 7 días (o desde donde alcance el registro)."""
    plays = "event_type IN ('play_audio', 'play_video') AND created_at > ?"
    since = now - 7 * 86400
    oldest = cur.execute('SELECT MIN(created_at) FROM user_activity_log').fetchone()[0] or now
    top = cur.execute(f"""SELECT MAX(title) AS title, MAX(subtitle) AS subtitle, MAX(event_type) AS event_type, COUNT(*) AS plays
        FROM user_activity_log WHERE {plays} AND title != ''
        GROUP BY COALESCE(NULLIF(media_path, ''), title) ORDER BY plays DESC, MAX(created_at) DESC LIMIT 5""", (since,)).fetchall()
    people = cur.execute(f"""SELECT MAX(username) AS username, COUNT(*) AS plays, MAX(created_at) AS last_at
        FROM user_activity_log WHERE {plays}
        GROUP BY COALESCE(NULLIF(lower(user_email), ''), lower(username)) ORDER BY plays DESC LIMIT 5""", (since,)).fetchall()
    return {'days': min(7, max(1, int((now - oldest) // 86400) + 1)), 'top': [dict(r) for r in top], 'people': [dict(r) for r in people]}


@api_bp.route('/api/admin/dashboard', methods=['GET'])
@require_admin
def admin_dashboard_telemetry():
    """Telemetría en vivo estilo Plex Dashboard (solo administrador)."""
    import platform as _platform
    now = time.time()

    activity_type_filter = (request.args.get('activity_type') or 'all').strip().lower()
    activity_user_filter = (request.args.get('activity_user') or '').strip().lower()
    try:
        activity_limit = max(10, min(100, int(request.args.get('activity_limit') or 40)))
    except (TypeError, ValueError):
        activity_limit = 40

    # 0. Salas Watch Party activas (para enriquecer tarjetas de stream)
    wp_by_host_sid = {}
    wp_by_hls_sid = {}
    wp_by_path = {}
    with state.WATCH_PARTY_LOCK:
        for r_id, room in list(getattr(state, 'WATCH_PARTY_ROOMS', {}).items()):
            members = room.get('members') or {}
            wp_snap = {
                'room_id': str(room.get('room_id') or r_id),
                'host_sid': str(room.get('host_sid') or ''),
                'hls_sid': str(room.get('hls_sid') or ''),
                'viewers_count': max(1, len(members)),
                'media_path': str(room.get('media_path') or '').replace('\\', '/').lower().strip('/'),
                'title': str(room.get('title') or ''),
            }
            if wp_snap['host_sid']:
                wp_by_host_sid[wp_snap['host_sid']] = wp_snap
            if wp_snap['hls_sid']:
                wp_by_hls_sid[wp_snap['hls_sid']] = wp_snap
            if wp_snap['media_path']:
                wp_by_path[wp_snap['media_path']] = wp_snap

    # 1. Sesiones HLS activas
    media_root = getattr(config, 'DOWNLOAD_FOLDER', None) or getattr(config, 'BASE_DIR', '.')
    hls_sessions_info = []
    hls_by_caller_sid = {}
    hls_by_norm_path = {}
    with state.HLS_LOCK:
        hls_snapshot = list(getattr(state, 'HLS_SESSIONS', {}).items())

    for h_sid, h_data in hls_snapshot:
        proc = h_data.get('process')
        alive = bool(proc is not None and proc.poll() is None)
        cur_vid = str(h_data.get('current_video') or '')
        rel_vid = str(h_data.get('rel_path') or '').replace('\\', '/').lstrip('/')
        if not rel_vid and cur_vid:
            try:
                rel_cand = os.path.relpath(cur_vid, media_root).replace('\\', '/')
                rel_vid = os.path.basename(cur_vid) if rel_cand.startswith('..') else rel_cand.lstrip('/')
            except ValueError:
                rel_vid = os.path.basename(cur_vid)
        norm_vid = rel_vid.lower().strip('/')
        norm_abs = cur_vid.replace('\\', '/').lower().strip('/')
        idle_sec = max(0, int(now - float(h_data.get('last_activity') or now)))
        caller_sid = str(h_data.get('caller_sid') or '').strip()
        h_entry = {
            'session_id': h_sid,
            'caller_sid': caller_sid,
            'video': os.path.basename(rel_vid or cur_vid) if (rel_vid or cur_vid) else h_sid,
            'title': str(h_data.get('title') or h_data.get('current_title') or (os.path.basename(rel_vid or cur_vid) if (rel_vid or cur_vid) else h_sid)),
            'path': rel_vid,
            'norm_path': norm_vid,
            'norm_abs': norm_abs,
            'alive': alive,
            'idle_sec': idle_sec,
            'duration': float(h_data.get('duration') or 0),
            'user_email': str(h_data.get('user_email') or ''),
            'username': str(h_data.get('username') or ''),
            'avatar': str(h_data.get('avatar') or ''),
            'device_name': str(h_data.get('device_name') or ''),
            'device_type': str(h_data.get('device_type') or 'desktop'),
            'ip_address': str(h_data.get('ip_address') or ''),
            'started_at': float(h_data.get('started_at') or 0),
        }
        hls_sessions_info.append(h_entry)
        if alive:
            if caller_sid:
                hls_by_caller_sid[caller_sid] = h_entry
            if norm_vid:
                hls_by_norm_path.setdefault(norm_vid, []).append(h_entry)

    # 2. Usuarios activos y streams en vivo
    streams = []
    online_devices = []
    unique_online_emails = set()
    active_sessions_count = 0
    matched_hls_sids = set()
    active_sid_set = set()
    with state.USERS_LOCK:
        users_snapshot = list(state.ACTIVE_USERS.items())

    for sid, u in users_snapshot:
        last_ping = float(u.get('last_ping') or 0)
        if now - last_ping > 45:
            continue
        active_sid_set.add(sid)
        active_sessions_count += 1
        email_raw = str(u.get('email') or '').strip()
        user_name = str(u.get('name') or email_raw or 'Usuario').strip()
        email_key = (email_raw or user_name or sid).lower()
        unique_online_emails.add(email_key)

        song = str(u.get('song') or '').strip()
        is_playing = bool(u.get('is_playing'))
        rel_path = str(u.get('path') or '').strip()
        norm_rel = rel_path.replace('\\', '/').lower().strip('/')
        media_type = str(u.get('media_type') or 'audio').lower()
        u_ip = str(u.get('ip') or '').strip()
        u_dev_name = str(u.get('device_name') or 'Navegador').strip()
        u_dev_type = str(u.get('device_type') or 'desktop').strip()

        online_devices.append({
            'session_id': sid,
            'user': user_name,
            'email': email_raw,
            'avatar': u.get('avatar') or '',
            'device_name': u_dev_name,
            'device_type': u_dev_type,
            'ip_address': u_ip,
            'is_playing': is_playing,
            'title': song if (is_playing or (song and song != 'Reproductor')) else '',
            'last_ping_ago_sec': max(0, int(now - last_ping)),
        })

        if not is_playing and (not song or song == 'Reproductor'):
            continue

        matched_hls = None
        if media_type == 'video':
            cand = hls_by_caller_sid.get(sid)
            if cand and (not norm_rel or cand['norm_path'] == norm_rel or cand['norm_abs'] == norm_rel or cand['norm_abs'].endswith('/' + norm_rel)):
                matched_hls = cand
            elif norm_rel:
                for h_cand in hls_sessions_info:
                    if not h_cand['alive']:
                        continue
                    nv = h_cand['norm_path']
                    na = h_cand['norm_abs']
                    if (nv and (nv == norm_rel or nv.endswith('/' + norm_rel) or norm_rel.endswith('/' + nv))) or (na and (na == norm_rel or na.endswith('/' + norm_rel))):
                        if not email_raw or not h_cand['user_email'] or h_cand['user_email'].lower() == email_raw.lower():
                            matched_hls = h_cand
                            break
                        if matched_hls is None:
                            matched_hls = h_cand

        is_hls = bool(matched_hls and matched_hls['alive'])
        matched_hls_sid = matched_hls['session_id'] if is_hls else ''
        if matched_hls_sid:
            matched_hls_sids.add(matched_hls_sid)

        wp_info = wp_by_host_sid.get(sid) or (wp_by_hls_sid.get(matched_hls_sid) if matched_hls_sid else None)
        if not wp_info and norm_rel:
            wp_cand = wp_by_path.get(norm_rel)
            if wp_cand and wp_cand.get('host_sid') == sid:
                wp_info = wp_cand

        cur_time = max(0.0, float(u.get('time') or 0))
        tot_dur = max(0.0, float(u.get('duration') or 0))
        pct = min(100, round((cur_time / tot_dur) * 100)) if tot_dur > 0 else 0

        streams.append({
            'session_id': sid,
            'hls_session_id': matched_hls_sid,
            'stream_key': sid,
            'can_stop': True,
            'is_orphan': False,
            'user': user_name,
            'email': email_raw,
            'avatar': u.get('avatar') or '',
            'device_name': u_dev_name,
            'device_type': u_dev_type,
            'ip_address': u_ip or (matched_hls.get('ip_address') if matched_hls else '') or '',
            'media_type': media_type,
            'title': song or (os.path.basename(rel_path) if rel_path else 'Reproduciendo'),
            'artist': u.get('artist') or '',
            'path': rel_path,
            'time': cur_time,
            'duration': tot_dur,
            'progress_pct': pct,
            'is_playing': is_playing,
            'playback_mode': 'Transcoding (HLS)' if is_hls else 'Direct Play',
            'is_transcoding': is_hls,
            'watch_party_room': wp_info['room_id'] if wp_info else '',
            'watch_party_viewers': wp_info['viewers_count'] if wp_info else 0,
        })

    # 2b. Sesiones HLS activas sin match directo en ACTIVE_USERS (TV/Roku sin radar activo o cliente desconectado)
    for h_entry in hls_sessions_info:
        if not h_entry['alive'] or h_entry['session_id'] in matched_hls_sids:
            continue
        caller_sid = h_entry.get('caller_sid') or ''
        is_orphan = not caller_sid or (caller_sid not in active_sid_set and h_entry['idle_sec'] > 15)
        wp_info = wp_by_hls_sid.get(h_entry['session_id'])
        h_user = h_entry.get('username') or h_entry.get('user_email') or 'Cliente HLS'
        h_dev = h_entry.get('device_name') or ('Proceso huérfano HLS' if is_orphan else 'Reproductor Video')
        streams.append({
            'session_id': caller_sid or h_entry['session_id'],
            'hls_session_id': h_entry['session_id'],
            'stream_key': f"hls:{h_entry['session_id']}",
            'can_stop': True,
            'is_orphan': is_orphan,
            'user': h_user,
            'email': h_entry.get('user_email') or '',
            'avatar': h_entry.get('avatar') or '',
            'device_name': h_dev,
            'device_type': h_entry.get('device_type') or 'desktop',
            'ip_address': h_entry.get('ip_address') or '',
            'media_type': 'video',
            'title': h_entry.get('title') or h_entry.get('video') or 'Transcoding HLS',
            'artist': 'Watch Party' if wp_info else ('Sin cliente conectado' if is_orphan else 'Transcoding HLS'),
            'path': h_entry.get('path') or '',
            'time': 0.0,
            'duration': h_entry.get('duration') or 0.0,
            'progress_pct': 0,
            'is_playing': True,
            'playback_mode': 'Transcoding (HLS)',
            'is_transcoding': True,
            'watch_party_room': wp_info['room_id'] if wp_info else '',
            'watch_party_viewers': wp_info['viewers_count'] if wp_info else 0,
            'idle_sec': h_entry['idle_sec'],
        })

    streams.sort(key=lambda s: (not bool(s.get('is_playing')), not bool(s.get('is_transcoding')), str(s.get('user') or '').lower()))

    # 3. Almacenamiento físico + catálogo SQLite + betas + actividad reciente
    media_root = getattr(config, 'DOWNLOAD_FOLDER', None) or getattr(config, 'BASE_DIR', '.')
    storage = {
        'media_path': media_root,
        'disk_total_gb': 0.0,
        'disk_used_gb': 0.0,
        'disk_free_gb': 0.0,
        'media_online': os.path.isdir(media_root),
        'temp_free_gb': 0.0,
        'disk_used_pct': 0,
        'audio_count': 0,
        'audio_gb': 0.0,
        'video_count': 0,
        'video_gb': 0.0,
        'playlists_count': 0,
    }
    try:
        storage['temp_free_gb'] = round(shutil.disk_usage(config.HLS_TEMP_DIR).free / (1024 ** 3), 2)
        # Sin el disco conectado se muestra vacío: antes salía el espacio de otro disco
        du = shutil.disk_usage(media_root)
        storage['disk_total_gb'] = round(du.total / (1024 ** 3), 2)
        storage['disk_used_gb'] = round(du.used / (1024 ** 3), 2)
        storage['disk_free_gb'] = round(du.free / (1024 ** 3), 2)
        storage['disk_used_pct'] = min(100, round((du.used / du.total) * 100)) if du.total else 0
    except Exception:
        pass

    total_users = 0
    week = {'days': 7, 'top': [], 'people': []}
    beta_alerts = []
    recent_activity = []
    activity_users = []
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("PRAGMA table_info(media)")
        m_cols = {r[1] for r in c.fetchall()}
        size_expr = "COALESCE(SUM(size_bytes), 0)" if 'size_bytes' in m_cols else "0"
        if 'media_type' in m_cols:
            c.execute(f"SELECT media_type, COUNT(*), {size_expr} FROM media GROUP BY media_type")
            for m_type, cnt, total_b in c.fetchall():
                gb = round((total_b or 0) / (1024 ** 3), 2)
                if m_type == 'audio':
                    storage['audio_count'] = int(cnt or 0)
                    storage['audio_gb'] = gb
                elif m_type == 'video':
                    storage['video_count'] = int(cnt or 0)
                    storage['video_gb'] = gb
        try:
            c.execute("SELECT COUNT(*) FROM playlists")
            storage['playlists_count'] = int((c.fetchone() or [0])[0] or 0)
        except Exception:
            pass

        c.execute("PRAGMA table_info(users)")
        u_cols = {r[1] for r in c.fetchall()}
        u_sel = ['email', 'username', 'is_superadmin']
        if 'role' in u_cols:
            u_sel.append('role')
        if 'trial_expires_at' in u_cols:
            u_sel.append('trial_expires_at')
        c.execute(f"SELECT {', '.join(u_sel)} FROM users")
        user_rows = c.fetchall()
        total_users = len(user_rows)
        for ur in user_rows:
            role_val = (ur['role'] if 'role' in u_cols and ur['role'] else ('admin' if ur['is_superadmin'] else 'user'))
            exp_ts = ur['trial_expires_at'] if 'trial_expires_at' in u_cols else None
            if role_val == 'beta' or exp_ts is not None:
                hours_left = ((float(exp_ts) - now) / 3600.0) if exp_ts else None
                beta_alerts.append({
                    'email': ur['email'],
                    'username': ur['username'] or ur['email'],
                    'hours_left': round(hours_left, 1) if hours_left is not None else None,
                    'is_expired': bool(hours_left is not None and hours_left <= 0),
                    'expiring_soon': bool(hours_left is not None and 0 < hours_left <= 24),
                })
        beta_alerts.sort(key=lambda x: (x['hours_left'] is None, x['hours_left'] if x['hours_left'] is not None else 10 ** 9))

        # 3b. Actividad global reciente desde user_activity_log (con filtros opcionales)
        total_act_log = 0
        try:
            c.execute("SELECT COUNT(*) FROM user_activity_log")
            total_act_log = int((c.fetchone() or [0])[0] or 0)
        except Exception:
            total_act_log = 0

        if total_act_log > 0:
            try:
                week = _dashboard_week(c, now)
            except Exception as exc:
                print(f'[Dashboard] No se pudo resumir la semana: {exc}')
            try:
                c.execute("""
                    SELECT MAX(lower(trim(user_email))) AS u_email, MAX(username) AS u_name
                    FROM user_activity_log
                    WHERE trim(user_email) != '' OR trim(username) != ''
                    GROUP BY COALESCE(NULLIF(lower(trim(user_email)), ''), lower(trim(username)))
                    ORDER BY u_name ASC
                """)
                for au in c.fetchall():
                    activity_users.append({
                        'email': au['u_email'] or '',
                        'username': au['u_name'] or au['u_email'] or 'Usuario',
                    })

                where_parts = []
                params = []
                if activity_type_filter and activity_type_filter != 'all':
                    if activity_type_filter == 'play':
                        where_parts.append("event_type IN ('play_audio', 'play_video')")
                    else:
                        where_parts.append("lower(event_type) = ?")
                        params.append(activity_type_filter)
                if activity_user_filter and activity_user_filter != 'all':
                    where_parts.append("(lower(user_email) = ? OR lower(username) = ?)")
                    params.extend([activity_user_filter, activity_user_filter])

                where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""
                params.append(activity_limit)
                c.execute(f"""
                    SELECT id, created_at, user_email, username, event_type, title, subtitle,
                           media_path, media_type, device_name, device_type, playback_mode, ip_address
                    FROM user_activity_log
                    {where_sql}
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                """, params)
                for r in c.fetchall():
                    m_path = r['media_path'] or ''
                    recent_activity.append({
                        'id': r['id'],
                        'created_at': r['created_at'],
                        'played_at': r['created_at'],
                        'user_email': r['user_email'] or '',
                        'username': r['username'] or r['user_email'] or 'Usuario',
                        'event_type': r['event_type'] or 'play_audio',
                        'title': r['title'] or (os.path.basename(m_path) if m_path else 'Actividad'),
                        'subtitle': r['subtitle'] or '',
                        'artist': r['subtitle'] or '',
                        'media_path': m_path,
                        'media_type': r['media_type'] or '',
                        'device_name': r['device_name'] or '',
                        'device_type': r['device_type'] or '',
                        'playback_mode': r['playback_mode'] or '',
                        'ip_address': r['ip_address'] or '',
                    })
            except Exception:
                pass
        elif activity_type_filter in ('all', 'play', 'play_audio', 'play_video'):
            try:
                c.execute("PRAGMA table_info(play_history)")
                ph_cols = {r[1] for r in c.fetchall()}
                has_user_email = 'user_email' in ph_cols
                if 'media_path' in ph_cols:
                    user_col = 'ph.user_email' if has_user_email else "'' AS user_email"
                    user_join = 'LEFT JOIN users u ON lower(ph.user_email) = lower(u.email)' if has_user_email else 'LEFT JOIN users u ON 1=0'
                    c.execute(f"""
                        SELECT {user_col}, ph.media_path, ph.played_at,
                               m.title AS media_title, m.artist AS media_artist, m.media_type AS media_type,
                               u.username AS username
                        FROM play_history ph
                        LEFT JOIN media m ON replace(ph.media_path, '\\', '/') = replace(m.rel_path, '\\', '/')
                        {user_join}
                        ORDER BY ph.played_at DESC
                        LIMIT ?
                    """, (activity_limit,))
                    for r in c.fetchall():
                        m_path = r['media_path'] or ''
                        m_type = r['media_type'] or ('video' if m_path.lower().endswith(('.mp4', '.mkv', '.avi', '.webm', '.mov')) else 'audio')
                        ev_t = 'play_video' if m_type == 'video' else 'play_audio'
                        if activity_type_filter not in ('all', 'play', ev_t):
                            continue
                        u_em = (r['user_email'] or '').lower()
                        u_nm = (r['username'] or r['user_email'] or 'Usuario')
                        if activity_user_filter and activity_user_filter not in (u_em, u_nm.lower()):
                            continue
                        recent_activity.append({
                            'username': u_nm,
                            'user_email': r['user_email'] or '',
                            'event_type': ev_t,
                            'title': r['media_title'] or os.path.basename(m_path) or 'Archivo',
                            'subtitle': r['media_artist'] or '',
                            'artist': r['media_artist'] or '',
                            'media_path': m_path,
                            'media_type': m_type,
                            'device_name': '',
                            'device_type': '',
                            'playback_mode': '',
                            'ip_address': '',
                            'played_at': r['played_at'],
                            'created_at': r['played_at'],
                        })
                elif 'track_path' in ph_cols:
                    user_col = 'ph.user_email' if has_user_email else "'' AS user_email"
                    user_join = 'LEFT JOIN users u ON lower(ph.user_email) = lower(u.email)' if has_user_email else 'LEFT JOIN users u ON 1=0'
                    title_col = 'COALESCE(m.title, ph.title)' if 'title' in ph_cols else 'm.title'
                    artist_col = 'COALESCE(m.artist, ph.artist)' if 'artist' in ph_cols else 'm.artist'
                    c.execute(f"""
                        SELECT {user_col}, ph.track_path AS media_path, ph.played_at,
                               {title_col} AS media_title, {artist_col} AS media_artist, m.media_type AS media_type,
                               u.username AS username
                        FROM play_history ph
                        LEFT JOIN media m ON replace(ph.track_path, '\\', '/') = replace(m.rel_path, '\\', '/')
                        {user_join}
                        ORDER BY ph.played_at DESC
                        LIMIT ?
                    """, (activity_limit,))
                    for r in c.fetchall():
                        m_path = r['media_path'] or ''
                        m_type = r['media_type'] or ('video' if m_path.lower().endswith(('.mp4', '.mkv', '.avi', '.webm', '.mov')) else 'audio')
                        ev_t = 'play_video' if m_type == 'video' else 'play_audio'
                        if activity_type_filter not in ('all', 'play', ev_t):
                            continue
                        u_em = (r['user_email'] or '').lower()
                        u_nm = (r['username'] or r['user_email'] or 'Usuario')
                        if activity_user_filter and activity_user_filter not in (u_em, u_nm.lower()):
                            continue
                        recent_activity.append({
                            'username': u_nm,
                            'user_email': r['user_email'] or '',
                            'event_type': ev_t,
                            'title': r['media_title'] or os.path.basename(m_path) or 'Archivo',
                            'subtitle': r['media_artist'] or '',
                            'artist': r['media_artist'] or '',
                            'media_path': m_path,
                            'media_type': m_type,
                            'device_name': '',
                            'device_type': '',
                            'playback_mode': '',
                            'ip_address': '',
                            'played_at': r['played_at'],
                            'created_at': r['played_at'],
                        })
            except Exception:
                pass
    finally:
        conn.close()

    load_avg = []
    load_label = ''
    try:
        load_avg = [round(x, 2) for x in os.getloadavg()]
        if load_avg:
            load_label = ' / '.join(str(x) for x in load_avg)
    except Exception:
        load_avg = []

    if not load_label:
        threads_cnt = threading.active_count()
        ram_pct = None
        if sys.platform == 'win32' and hasattr(ctypes, 'windll'):
            try:
                class _MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]
                mem_st = _MEMORYSTATUSEX()
                mem_st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem_st)):
                    ram_pct = int(mem_st.dwMemoryLoad)
            except Exception:
                ram_pct = None
        load_label = f"RAM {ram_pct}% · {threads_cnt} hilos" if ram_pct is not None else f"{threads_cnt} hilos activos"

    alive_hls_count = sum(1 for h in hls_sessions_info if h['alive'])
    expiring_betas = sum(1 for b in beta_alerts if b['expiring_soon'] or b['is_expired'])
    playing_streams = sum(1 for s in streams if s['is_playing'])

    return jsonify({
        'ok': True,
        'generated_at': now,
        'summary': {
            'total_users': total_users,
            'online_users': len(unique_online_emails),
            'active_sessions': active_sessions_count,
            'playing_streams': playing_streams,
            'hls_transcoding': alive_hls_count,
            'beta_users': len(beta_alerts),
            'expiring_betas': expiring_betas,
        },
        'streams': streams,
        'online_devices': online_devices,
        'storage': storage,
        'system': {
            'platform': f"{_platform.system()} ({_platform.machine()})",
            'cpu_count': os.cpu_count() or 1,
            'load_avg': load_avg,
            'load_label': load_label,
            'uptime_sec': max(0, int(now - float(getattr(state, 'SERVER_START_TIME', now)))),
            'rescan_status': dict(getattr(state, 'RESCAN_STATUS', {})),
            'download_status': {
                'active': bool(state.progress_status.get('active')),
                'percent': state.progress_status.get('percent', '0%'),
                'filename': state.progress_status.get('filename', ''),
                'details': state.progress_status.get('details', ''),
            },
            'hls_sessions': hls_sessions_info,
        },
        'alerts': _dashboard_alerts(storage, beta_alerts),
        'week': week,
        'beta_alerts': beta_alerts,
        'recent_activity': recent_activity,
        'activity_users': activity_users,
    })


def _stop_single_stream_internal(session_id='', hls_session_id='', target_email='', media_path='', reason='', log_event=True):
    """Detiene de forma segura una transmisión activa (HLS, Direct Play, Watch Party y cliente Radar)."""
    sid = str(session_id or '').strip()
    if sid.startswith('hls:') and not hls_session_id:
        hls_session_id = sid[4:].strip()
        sid = ''
    h_sid_target = str(hls_session_id or '').strip()
    email_target = str(target_email or '').strip().lower()
    norm_media = str(media_path or '').replace('\\', '/').lower().strip('/')
    reason_clean = str(reason or 'Stream detenido por el administrador').strip()[:160]
    stop_payload = json.dumps({'reason': reason_clean}, ensure_ascii=False)
    media_root = getattr(config, 'DOWNLOAD_FOLDER', None) or getattr(config, 'BASE_DIR', '.')

    # 1. Leer snapshot de ACTIVE_USERS si existe
    user_snap = None
    with state.USERS_LOCK:
        if sid and sid in state.ACTIVE_USERS:
            user_snap = dict(state.ACTIVE_USERS[sid])

    # 2. Localizar y terminar sesiones HLS asociadas
    matched_hls = []
    with state.HLS_LOCK:
        for h_k, h_v in list(getattr(state, 'HLS_SESSIONS', {}).items()):
            h_caller = str(h_v.get('caller_sid') or '').strip()
            h_rel_norm = str(h_v.get('rel_path') or '').replace('\\', '/').lower().strip('/')
            h_vid_norm = str(h_v.get('current_video') or '').replace('\\', '/').lower().strip('/')
            h_mail = str(h_v.get('user_email') or '').strip().lower()
            is_match = False
            if h_sid_target and h_k == h_sid_target:
                is_match = True
            elif sid and (h_k == sid or h_caller == sid):
                is_match = True
            elif email_target and h_mail == email_target and (
                not norm_media
                or h_rel_norm == norm_media
                or h_vid_norm == norm_media
                or h_vid_norm.endswith('/' + norm_media)
            ):
                is_match = True
            if is_match:
                popped = state.HLS_SESSIONS.pop(h_k, None)
                if popped:
                    matched_hls.append((h_k, popped))

    killed_hls = 0
    revoked_tokens = 0
    for h_k, h_data in matched_hls:
        killed_hls += 1
        if not sid and h_data.get('caller_sid'):
            sid = str(h_data.get('caller_sid')).strip()
            if not user_snap and sid:
                with state.USERS_LOCK:
                    if sid in state.ACTIVE_USERS:
                        user_snap = dict(state.ACTIVE_USERS[sid])
        if not email_target and h_data.get('user_email'):
            email_target = str(h_data.get('user_email')).strip().lower()
        if not norm_media:
            raw_rel = str(h_data.get('rel_path') or '').replace('\\', '/').lower().strip('/')
            if not raw_rel and h_data.get('current_video'):
                cur_v = str(h_data.get('current_video'))
                try:
                    rc = os.path.relpath(cur_v, media_root).replace('\\', '/')
                    raw_rel = (os.path.basename(cur_v) if rc.startswith('..') else rc).lower().strip('/')
                except ValueError:
                    raw_rel = os.path.basename(cur_v).lower().strip('/')
            norm_media = raw_rel

        state.terminate_ffmpeg_safely(h_data.get('process'))
        s_path = h_data.get('path')
        if s_path and os.path.exists(s_path):
            shutil.rmtree(s_path, ignore_errors=True)
        state.revoke_stream_key(f"hls:{h_k}", ttl_sec=60)
        h_tok = str(h_data.get('stream_token') or '').strip()
        if h_tok:
            state.STREAM_TOKENS.pop(h_tok, None)
            state.revoke_stream_key(f"token:{h_tok}", ttl_sec=60)
            revoked_tokens += 1

    # Resolver metadata efectiva para tokens/media/log
    if user_snap:
        if not email_target and user_snap.get('email'):
            email_target = str(user_snap.get('email')).strip().lower()
        if not norm_media and user_snap.get('path'):
            norm_media = str(user_snap.get('path')).replace('\\', '/').lower().strip('/')

    # 3. Revocar STREAM_TOKENS asociados + acceso Direct Play (aislado por dispositivo si hay sid)
    for tok, td in list(getattr(state, 'STREAM_TOKENS', {}).items()):
        if not isinstance(td, dict):
            continue
        td_sid = str(td.get('caller_sid') or '').strip()
        td_mail = str(td.get('user_email') or '').strip().lower()
        td_path = str(td.get('rel_path') or '').replace('\\', '/').lower().strip('/')
        tok_match = False
        if sid:
            if td_sid == sid:
                tok_match = True
            elif (not td_sid) and email_target and td_mail == email_target and norm_media and td_path == norm_media:
                tok_match = True
        elif email_target and td_mail == email_target and (not norm_media or td_path == norm_media):
            tok_match = True
        if tok_match:
            state.STREAM_TOKENS.pop(tok, None)
            state.revoke_stream_key(f"token:{tok}", ttl_sec=60)
            revoked_tokens += 1

    if email_target and norm_media:
        state.revoke_stream_key(f"media:{email_target}:{norm_media}", ttl_sec=45)

    # 4. Cerrar sala Watch Party si el usuario/HLS era anfitrión
    closed_rooms = 0
    wp_guests = []
    stopped_hls_keys = {hk for hk, _ in matched_hls}
    if h_sid_target:
        stopped_hls_keys.add(h_sid_target)
    with state.WATCH_PARTY_LOCK:
        for r_id, room in list(getattr(state, 'WATCH_PARTY_ROOMS', {}).items()):
            r_host = str(room.get('host_sid') or '').strip()
            r_hls = str(room.get('hls_sid') or '').strip()
            if (sid and r_host == sid) or (r_hls and r_hls in stopped_hls_keys):
                popped_room = state.WATCH_PARTY_ROOMS.pop(r_id, None)
                if popped_room:
                    closed_rooms += 1
                    for g_sid in (popped_room.get('members') or {}).keys():
                        if g_sid != r_host:
                            wp_guests.append((r_id, g_sid))

    for r_id, g_sid in wp_guests:
        payload = json.dumps({'room_id': r_id, 'reason': reason_clean})
        state.enqueue_session_command(g_sid, {'action': f'watch_party_closed_{payload}', 'from_name': 'SuperAdmin', 'from_sid': 'admin'})
        state.enqueue_session_command(g_sid, {'action': f'admin_force_stop_{stop_payload}', 'from_name': 'SuperAdmin', 'from_sid': 'admin'})

    # 5. Enviar comando de detención al cliente y limpiar estado PLAYING en ACTIVE_USERS
    dev_name = (user_snap or {}).get('device_name') or (matched_hls[0][1].get('device_name') if matched_hls else '') or ''
    dev_type = str((user_snap or {}).get('device_type') or (matched_hls[0][1].get('device_type') if matched_hls else '') or 'desktop').lower()
    u_name = (user_snap or {}).get('name') or (matched_hls[0][1].get('username') if matched_hls else '') or email_target or 'Usuario'
    u_ip = (user_snap or {}).get('ip') or (matched_hls[0][1].get('ip_address') if matched_hls else '') or ''
    if u_ip and norm_media:
        state.revoke_stream_key(f"media_ip:{u_ip}:{norm_media}", ttl_sec=45)
    media_title = (
        (user_snap or {}).get('song')
        or (matched_hls[0][1].get('title') or matched_hls[0][1].get('current_title') if matched_hls else '')
        or (os.path.basename(norm_media) if norm_media else 'Stream')
    )
    m_type = (user_snap or {}).get('media_type') or ('video' if matched_hls else '')
    p_mode = 'Transcoding (HLS)' if matched_hls else ('Direct Play' if user_snap else '')

    notified = False
    if sid:
        with state.USERS_LOCK:
            u_entry = state.ACTIVE_USERS.get(sid)
            if u_entry is not None:
                u_entry['is_playing'] = False
                u_entry['song'] = ''
                u_entry['artist'] = ''
                u_entry['path'] = ''
                notified = True
        state.enqueue_session_command(sid, {'action': f'admin_force_stop_{stop_payload}', 'from_name': 'SuperAdmin', 'from_sid': 'admin'})
        if dev_type in ('tv', 'roku', 'android_tv'):
            state.enqueue_session_command(sid, {'action': 'pause', 'from_name': 'SuperAdmin', 'from_sid': 'admin'})
            state.enqueue_session_command(sid, {'action': f'msg_🛑 {reason_clean}', 'from_name': 'SuperAdmin', 'from_sid': 'admin'})

    if log_event and (killed_hls or revoked_tokens or notified or closed_rooms or user_snap):
        record_user_activity(
            'stream_stopped',
            user_email=email_target,
            username=u_name,
            title=media_title,
            subtitle=reason_clean,
            media_path=norm_media,
            media_type=m_type,
            device_name=dev_name,
            device_type=dev_type,
            playback_mode=p_mode,
            ip_address=u_ip,
            dedup_seconds=0,
        )

    return {
        'session_id': sid,
        'hls_session_id': h_sid_target or (matched_hls[0][0] if matched_hls else ''),
        'killed_hls': killed_hls,
        'revoked_tokens': revoked_tokens,
        'closed_rooms': closed_rooms,
        'notified_client': notified,
        'title': media_title,
        'user': u_name,
    }


@api_bp.route('/api/admin/streams/stop', methods=['POST'])
@require_admin
def admin_stop_stream():
    """Detiene una reproducción activa específica (HLS, Direct Play, Watch Party o proceso huérfano)."""
    data = request.get_json(silent=True) or {}
    session_id = str(data.get('session_id') or '').strip()
    hls_session_id = str(data.get('hls_session_id') or '').strip()
    email = str(data.get('email') or '').strip()
    path = str(data.get('path') or '').strip()
    reason = str(data.get('reason') or 'Stream detenido por el administrador').strip()

    if not session_id and not hls_session_id and not email:
        return jsonify({'ok': False, 'error': 'Falta identificar el stream a detener'}), 400

    res = _stop_single_stream_internal(
        session_id=session_id,
        hls_session_id=hls_session_id,
        target_email=email,
        media_path=path,
        reason=reason,
        log_event=True,
    )
    security_logger.info(
        f"ADMIN STREAM STOPPED: sid={res['session_id']} hls={res['hls_session_id']} "
        f"killed_hls={res['killed_hls']} tokens={res['revoked_tokens']} rooms={res['closed_rooms']}"
    )
    return jsonify({'ok': True, 'stopped': res})


@api_bp.route('/api/admin/streams/stop-all', methods=['POST'])
@require_admin
def admin_stop_all_streams():
    """Detiene todos los streams activos y libera todos los procesos FFmpeg HLS de inmediato."""
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or 'Todos los streams detenidos por el administrador').strip()

    stopped_count = 0
    killed_hls_total = 0

    with state.USERS_LOCK:
        active_sids = [
            sid for sid, u in list(state.ACTIVE_USERS.items())
            if u.get('is_playing') or (str(u.get('song') or '').strip() and str(u.get('song') or '').strip() != 'Reproductor')
        ]

    for a_sid in active_sids:
        res = _stop_single_stream_internal(session_id=a_sid, reason=reason, log_event=False)
        stopped_count += 1
        killed_hls_total += int(res.get('killed_hls') or 0)

    with state.HLS_LOCK:
        remaining_hls = list(getattr(state, 'HLS_SESSIONS', {}).keys())

    for h_sid in remaining_hls:
        res = _stop_single_stream_internal(hls_session_id=h_sid, reason=reason, log_event=False)
        stopped_count += 1
        killed_hls_total += int(res.get('killed_hls') or 0)

    # Limpiar cualquier STREAM_TOKEN remanente para bloquear descargas/ranges colgados
    for tok in list(getattr(state, 'STREAM_TOKENS', {}).keys()):
        state.STREAM_TOKENS.pop(tok, None)
        state.revoke_stream_key(f"token:{tok}", ttl_sec=60)

    admin_email = get_user_from_request(request) or 'SuperAdmin'
    record_user_activity(
        'stream_stopped',
        user_email=admin_email,
        username='SuperAdmin',
        title=f"Detención global ({stopped_count} streams, {killed_hls_total} HLS)",
        subtitle=reason[:160],
        playback_mode='Global Stop',
        ip_address=_get_client_ip(),
        dedup_seconds=0,
    )
    security_logger.info(f"ADMIN STOP ALL STREAMS: by={admin_email} streams={stopped_count} hls={killed_hls_total}")
    return jsonify({
        'ok': True,
        'stopped_streams': stopped_count,
        'killed_hls': killed_hls_total,
    })


# ============================================================================
# WATCHLIST ("POR VER") + PODCASTS RSS + EDITOR AVANZADO DE VIDEO (FASE 1)
# ============================================================================

def _resolve_watchlist_user():
    email = get_user_from_request(request)
    return (email if (email and email != 'public') else 'anonymous').strip().lower()


@api_bp.route('/api/watchlist', methods=['GET'])
def api_get_watchlist():
    ok_auth, err_resp = _require_authenticated_or_local()
    if not ok_auth:
        return err_resp
    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT item_key, media_path, media_type, added_at FROM user_watchlist WHERE LOWER(user_email) = ? ORDER BY added_at DESC",
            (user_email,),
        ).fetchall()
        items = [dict(r) for r in rows]
        keys = [r['item_key'] for r in rows]
        return jsonify({'ok': True, 'items': items, 'keys': keys})
    finally:
        conn.close()


@api_bp.route('/api/watchlist/toggle', methods=['POST'])
def api_toggle_watchlist():
    data = request.get_json(silent=True) or {}
    ok_auth, err_resp = _require_authenticated_or_local(data)
    if not ok_auth:
        return err_resp

    raw_key = str(data.get('item_key') or data.get('media_path') or '').replace('\\', '/').strip().rstrip('/')
    raw_path = str(data.get('media_path') or raw_key).replace('\\', '/').strip().rstrip('/')
    media_type = str(data.get('media_type') or 'video').strip().lower() or 'video'
    if not raw_key:
        return jsonify({'ok': False, 'error': 'Falta item_key'}), 400

    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        exists = conn.execute(
            "SELECT 1 FROM user_watchlist WHERE LOWER(user_email) = ? AND item_key = ?",
            (user_email, raw_key),
        ).fetchone()
        if exists:
            conn.execute(
                "DELETE FROM user_watchlist WHERE LOWER(user_email) = ? AND item_key = ?",
                (user_email, raw_key),
            )
            in_watchlist = False
        else:
            conn.execute(
                """
                INSERT INTO user_watchlist (user_email, item_key, media_path, media_type, added_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_email, item_key) DO UPDATE SET
                    media_path = excluded.media_path,
                    added_at = excluded.added_at
                """,
                (user_email, raw_key, raw_path, media_type, time.time()),
            )
            in_watchlist = True
        conn.commit()
        rows = conn.execute(
            "SELECT item_key FROM user_watchlist WHERE LOWER(user_email) = ?",
            (user_email,),
        ).fetchall()
        keys = [r['item_key'] for r in rows]
        for ck in (user_email, f"{user_email}::kid", 'public', 'public::kid'):
            BIB_CACHE_BY_OWNER.pop(ck, None)
        return jsonify({'ok': True, 'in_watchlist': in_watchlist, 'item_key': raw_key, 'keys': keys})
    finally:
        conn.close()


@api_bp.route('/api/podcasts/search', methods=['GET'])
def api_podcasts_search():
    ok_auth, err_resp = _require_authenticated_or_local()
    if not ok_auth:
        return err_resp
    from services.podcasts import discover_podcasts, PODCAST_DISCOVERY_PRESETS
    q = (request.args.get('q') or '').strip()
    preset = (request.args.get('preset') or '').strip()
    country = (request.args.get('country') or 'MX').strip().upper()[:2] or 'MX'
    limit = request.args.get('limit', 36, type=int) or 36
    try:
        res = discover_podcasts(query=q, preset=preset, limit=limit, country=country)
        return jsonify({
            'ok': True,
            'recommended': res.get('recommended', []),
            'items': res.get('items', []),
            'presets': {k: v['label'] for k, v in PODCAST_DISCOVERY_PRESETS.items()},
        })
    except Exception as exc:
        return jsonify({'ok': False, 'error': str(exc), 'recommended': [], 'items': []}), 502


@api_bp.route('/api/podcasts/subscriptions', methods=['GET'])
def api_podcasts_subscriptions():
    ok_auth, err_resp = _require_authenticated_or_local()
    if not ok_auth:
        return err_resp
    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        subs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, feed_url, title, author, artwork_url, category, description, added_at "
                "FROM user_podcasts WHERE LOWER(user_email) = ? ORDER BY added_at DESC",
                (user_email,),
            ).fetchall()
        ]
        cont = [
            dict(r)
            for r in conn.execute(
                "SELECT episode_uid, feed_url, episode_title, audio_url, artwork_url, "
                "progress_seconds, duration_seconds, playback_rate, is_finished, updated_at "
                "FROM user_podcast_progress WHERE LOWER(user_email) = ? AND progress_seconds > 10 AND COALESCE(is_finished, 0) = 0 "
                "ORDER BY updated_at DESC LIMIT 20",
                (user_email,),
            ).fetchall()
        ]
        return jsonify({'ok': True, 'subscriptions': subs, 'continue_listening': cont})
    finally:
        conn.close()


@api_bp.route('/api/podcasts/subscribe', methods=['POST'])
def api_podcasts_subscribe():
    data = request.get_json(silent=True) or {}
    ok_auth, err_resp = _require_authenticated_or_local(data)
    if not ok_auth:
        return err_resp

    from services.podcasts import fetch_and_parse_rss
    feed_url = str(data.get('feed_url') or '').strip()
    if not feed_url or not _is_public_http_url_safe(feed_url):
        return jsonify({'ok': False, 'error': 'URL RSS inválida o no permitida'}), 400

    title = str(data.get('title') or '').strip()
    author = str(data.get('author') or '').strip()
    artwork_url = str(data.get('artwork_url') or '').strip()
    category = str(data.get('category') or '').strip()
    description = str(data.get('description') or '').strip()

    if not title:
        try:
            parsed = fetch_and_parse_rss(feed_url, _is_public_http_url_safe)
            feed_meta = parsed.get('feed') or {}
            title = feed_meta.get('title') or 'Podcast'
            author = author or feed_meta.get('author') or ''
            artwork_url = artwork_url or feed_meta.get('artwork_url') or ''
            category = category or feed_meta.get('category') or ''
            description = description or feed_meta.get('description') or ''
        except Exception as exc:
            return jsonify({'ok': False, 'error': str(exc)}), 400

    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO user_podcasts (user_email, feed_url, title, author, artwork_url, category, description, added_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_email, feed_url) DO UPDATE SET
                title = excluded.title,
                author = excluded.author,
                artwork_url = COALESCE(NULLIF(excluded.artwork_url, ''), user_podcasts.artwork_url),
                category = COALESCE(NULLIF(excluded.category, ''), user_podcasts.category)
            """,
            (user_email, feed_url, title, author, artwork_url, category, description, time.time()),
        )
        conn.commit()
        return jsonify({'ok': True, 'feed_url': feed_url, 'title': title})
    finally:
        conn.close()


@api_bp.route('/api/podcasts/unsubscribe', methods=['POST'])
def api_podcasts_unsubscribe():
    data = request.get_json(silent=True) or {}
    ok_auth, err_resp = _require_authenticated_or_local(data)
    if not ok_auth:
        return err_resp
    feed_url = str(data.get('feed_url') or '').strip()
    if not feed_url:
        return jsonify({'ok': False, 'error': 'Falta feed_url'}), 400
    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM user_podcasts WHERE LOWER(user_email) = ? AND feed_url = ?",
            (user_email, feed_url),
        )
        conn.commit()
        return jsonify({'ok': True})
    finally:
        conn.close()


@api_bp.route('/api/podcasts/feed', methods=['GET'])
def api_podcasts_feed():
    ok_auth, err_resp = _require_authenticated_or_local()
    if not ok_auth:
        return err_resp
    from services.podcasts import fetch_and_parse_rss
    feed_url = (request.args.get('feed_url') or '').strip()
    force = request.args.get('force') in ('1', 'true')
    try:
        parsed = fetch_and_parse_rss(feed_url, _is_public_http_url_safe, force=force)
    except ValueError as ve:
        return jsonify({'ok': False, 'error': str(ve)}), 400
    except Exception as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 502

    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        prog_rows = conn.execute(
            "SELECT episode_uid, progress_seconds, duration_seconds, playback_rate, is_finished, updated_at "
            "FROM user_podcast_progress WHERE LOWER(user_email) = ? AND feed_url = ?",
            (user_email, feed_url),
        ).fetchall()
        prog_map = {r['episode_uid']: dict(r) for r in prog_rows}
        sub_row = conn.execute(
            "SELECT 1 FROM user_podcasts WHERE LOWER(user_email) = ? AND feed_url = ?",
            (user_email, feed_url),
        ).fetchone()
    finally:
        conn.close()

    episodes_out = []
    for ep in parsed.get('episodes') or []:
        ep_copy = dict(ep)
        pr = prog_map.get(ep_copy['episode_uid'])
        if pr:
            ep_copy['progress_seconds'] = float(pr.get('progress_seconds') or 0)
            if not ep_copy.get('duration_seconds') and pr.get('duration_seconds'):
                ep_copy['duration_seconds'] = float(pr.get('duration_seconds') or 0)
            ep_copy['playback_rate'] = float(pr.get('playback_rate') or 1.0)
            ep_copy['is_finished'] = bool(pr.get('is_finished'))
        episodes_out.append(ep_copy)

    return jsonify({
        'ok': True,
        'feed': parsed.get('feed') or {},
        'subscribed': bool(sub_row),
        'episodes': episodes_out,
    })


@api_bp.route('/api/podcasts/progress', methods=['POST'])
def api_podcasts_progress():
    data = request.get_json(silent=True) or {}
    ok_auth, err_resp = _require_authenticated_or_local(data)
    if not ok_auth:
        return err_resp

    episode_uid = str(data.get('episode_uid') or '').strip()
    if not episode_uid:
        return jsonify({'ok': False, 'error': 'Falta episode_uid'}), 400

    feed_url = str(data.get('feed_url') or '').strip()
    episode_title = str(data.get('episode_title') or '').strip()
    audio_url = str(data.get('audio_url') or '').strip()
    artwork_url = str(data.get('artwork_url') or '').strip()
    progress_seconds = max(0.0, float(data.get('progress_seconds') or 0.0))
    duration_seconds = max(0.0, float(data.get('duration_seconds') or 0.0))
    playback_rate = max(0.5, min(3.0, float(data.get('playback_rate') or 1.0)))
    force_finished = bool(data.get('is_finished'))
    is_finished = 1 if (force_finished or (duration_seconds > 30 and progress_seconds / duration_seconds >= 0.96)) else 0

    user_email = _resolve_watchlist_user()
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO user_podcast_progress (
                user_email, episode_uid, feed_url, episode_title, audio_url, artwork_url,
                progress_seconds, duration_seconds, playback_rate, is_finished, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_email, episode_uid) DO UPDATE SET
                feed_url = COALESCE(NULLIF(excluded.feed_url, ''), user_podcast_progress.feed_url),
                episode_title = COALESCE(NULLIF(excluded.episode_title, ''), user_podcast_progress.episode_title),
                audio_url = COALESCE(NULLIF(excluded.audio_url, ''), user_podcast_progress.audio_url),
                artwork_url = COALESCE(NULLIF(excluded.artwork_url, ''), user_podcast_progress.artwork_url),
                progress_seconds = excluded.progress_seconds,
                duration_seconds = CASE WHEN excluded.duration_seconds > user_podcast_progress.duration_seconds THEN excluded.duration_seconds ELSE user_podcast_progress.duration_seconds END,
                playback_rate = excluded.playback_rate,
                is_finished = excluded.is_finished,
                updated_at = excluded.updated_at
            """,
            (
                user_email, episode_uid, feed_url, episode_title, audio_url, artwork_url,
                progress_seconds, duration_seconds, playback_rate, is_finished, time.time(),
            ),
        )
        conn.commit()
        return jsonify({'ok': True, 'is_finished': bool(is_finished), 'progress_seconds': progress_seconds})
    finally:
        conn.close()


def _save_video_artwork_image(img, clean_path, kind, suffix_seed=''):
    """Guarda Póster (2:3) o Backdrop (16:9) JPEG en THUMBNAILS_FOLDER y actualiza media/video_metadata con lock."""
    import hashlib as _hashlib
    os.makedirs(THUMBNAILS_FOLDER, exist_ok=True)
    seed = f"{clean_path}|{kind}|{suffix_seed or time.time()}"
    digest = _hashlib.md5(seed.encode('utf-8', errors='ignore')).hexdigest()[:16]
    filename = f"custom_{kind}_{digest}.jpg"
    dst_path = str(validar_path(filename, base=Path(THUMBNAILS_FOLDER).resolve()))

    if img.mode in ('RGBA', 'LA', 'P'):
        bg = Image.new('RGB', img.size, (10, 14, 22))
        if img.mode == 'P':
            img = img.convert('RGBA')
        if img.mode in ('RGBA', 'LA'):
            bg.paste(img, mask=img.split()[-1])
            img = bg
        else:
            img = img.convert('RGB')
    elif img.mode != 'RGB':
        img = img.convert('RGB')

    if kind == 'poster':
        # Recortar centro a relación 2:3 si es horizontal o muy cuadrada
        w, h = img.size
        target_ratio = 2.0 / 3.0
        cur_ratio = w / float(h or 1)
        if cur_ratio > target_ratio * 1.12:
            new_w = max(1, int(h * target_ratio))
            left = max(0, (w - new_w) // 2)
            img = img.crop((left, 0, left + new_w, h))
        img.thumbnail((900, 1350), Image.Resampling.LANCZOS)
        col_name = 'tmdb_poster'
    else:
        img.thumbnail((1600, 900), Image.Resampling.LANCZOS)
        col_name = 'tmdb_backdrop'

    tmp_path = dst_path + f".tmp.{os.getpid()}"
    img.save(tmp_path, 'JPEG', quality=88, optimize=True)
    os.replace(tmp_path, dst_path)

    conn = get_db()
    try:
        conn.execute(
            f"UPDATE media SET {col_name} = ?, metadata_locked = 1 WHERE rel_path = ? OR rel_path LIKE ? ESCAPE '!'",
            (filename, clean_path, _like_children(clean_path)),
        )
        conn.execute(
            f"""
            INSERT INTO video_metadata (path, {col_name}, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET {col_name} = excluded.{col_name}, updated_at = excluded.updated_at
            """,
            (clean_path, filename, time.time()),
        )
        conn.commit()
    finally:
        conn.close()

    global BIB_CACHE_BY_OWNER
    BIB_CACHE_BY_OWNER.clear()
    return filename


@api_bp.route('/api/video/upload_artwork', methods=['POST'])
def api_video_upload_artwork():
    if not _is_request_superadmin():
        return jsonify({'ok': False, 'error': 'Acción reservada para el administrador'}), 401

    clean_path = str(request.form.get('path') or '').replace('\\', '/').strip().rstrip('/')
    kind = str(request.form.get('kind') or 'poster').strip().lower()
    if kind not in ('poster', 'backdrop'):
        kind = 'poster'
    file_storage = request.files.get('file')
    if not clean_path or not file_storage:
        return jsonify({'ok': False, 'error': 'Falta path o archivo de imagen'}), 400

    raw_bytes = file_storage.read(12 * 1024 * 1024)
    if not raw_bytes or len(raw_bytes) > 10 * 1024 * 1024:
        return jsonify({'ok': False, 'error': 'Imagen vacía o mayor a 10 MB'}), 400

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            filename = _save_video_artwork_image(img, clean_path, kind)
        return jsonify({'ok': True, 'filename': filename, 'url': f'/caratula/{filename}', 'kind': kind})
    except Exception as exc:
        return jsonify({'ok': False, 'error': f'Imagen inválida: {exc}'}), 400


@api_bp.route('/api/video/capture_frame', methods=['POST'])
def api_video_capture_frame():
    data = request.get_json(silent=True) or {}
    if not _is_request_superadmin(data):
        return jsonify({'ok': False, 'error': 'Acción reservada para el administrador'}), 401

    raw_path = str(data.get('path') or '').replace('\\', '/').strip().rstrip('/')
    kind = str(data.get('kind') or 'backdrop').strip().lower()
    if kind not in ('poster', 'backdrop'):
        kind = 'backdrop'
    try:
        ts_sec = max(0.0, float(data.get('timestamp_sec') or 0.0))
    except (TypeError, ValueError):
        ts_sec = 0.0

    if not raw_path:
        return jsonify({'ok': False, 'error': 'Falta ruta del video'}), 400

    # Si es carpeta de serie/película, resolver el primer video dentro
    conn = get_db()
    target_rel = raw_path
    try:
        row = conn.execute(
            "SELECT rel_path FROM media WHERE media_type = 'video' AND (rel_path = ? OR rel_path LIKE ? ESCAPE '!') ORDER BY rel_path LIMIT 1",
            (raw_path, _like_children(raw_path)),
        ).fetchone()
        if row and row['rel_path']:
            target_rel = str(row['rel_path']).replace('\\', '/')
    finally:
        conn.close()

    try:
        abs_video = str(validar_path(target_rel, base=DOWNLOAD_FOLDER))
    except ValueError:
        return jsonify({'ok': False, 'error': 'Ruta de video no válida'}), 403
    if not os.path.isfile(abs_video):
        return jsonify({'ok': False, 'error': 'Archivo de video no encontrado en disco'}), 404

    os.makedirs(TEMP_FOLDER, exist_ok=True)
    tmp_frame = os.path.join(TEMP_FOLDER, f"cap_{os.getpid()}_{int(time.time() * 1000)}.jpg")
    cmd = [
        config.FFMPEG_PATH,
        '-y',
        '-ss', f"{ts_sec:.2f}",
        '-i', abs_video,
        '-frames:v', '1',
        '-q:v', '2',
        tmp_frame,
    ]
    popen_kw = {'stdout': subprocess.DEVNULL, 'stderr': subprocess.PIPE, 'timeout': 25}
    if sys.platform == 'win32':
        popen_kw['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)

    try:
        proc = subprocess.run(cmd, **popen_kw)
        if proc.returncode != 0 or not os.path.isfile(tmp_frame):
            return jsonify({'ok': False, 'error': 'No se pudo extraer fotograma del video'}), 500
        with Image.open(tmp_frame) as img:
            filename = _save_video_artwork_image(img, raw_path, kind, suffix_seed=f"{ts_sec:.2f}")
        return jsonify({'ok': True, 'filename': filename, 'url': f'/caratula/{filename}', 'kind': kind})
    except Exception as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 500
    finally:
        try:
            if os.path.isfile(tmp_frame):
                os.remove(tmp_frame)
        except OSError:
            pass


@api_bp.route('/api/video/tmdb_search_candidates', methods=['GET'])
def api_video_tmdb_candidates():
    if not _is_request_superadmin():
        return jsonify({'ok': False, 'error': 'Acción reservada para el administrador'}), 401
    q = (request.args.get('q') or '').strip()
    year = (request.args.get('year') or '').strip()
    media_type = 'tv' if (request.args.get('type') or '').strip().lower() in ('tv', 'series') else 'movie'
    if not q:
        return jsonify({'ok': True, 'candidates': []})
    api_key = get_tmdb_api_key()
    params = {'api_key': api_key, 'query': q, 'language': 'es-MX'}
    if year:
        params['first_air_date_year' if media_type == 'tv' else 'year'] = year
    try:
        r = requests.get(f"{TMDB_BASE_URL}/search/{media_type}", params=params, timeout=8)
        r.raise_for_status()
        raw = (r.json() or {}).get('results') or []
        out = []
        for item in raw[:6]:
            date_str = item.get('first_air_date') if media_type == 'tv' else item.get('release_date')
            out.append({
                'tmdb_id': item.get('id'),
                'type': media_type,
                'title': item.get('name') if media_type == 'tv' else item.get('title'),
                'original_title': item.get('original_name') if media_type == 'tv' else item.get('original_title'),
                'year': str(date_str or '')[:4],
                'overview': item.get('overview') or '',
                'poster_path': item.get('poster_path') or '',
                'backdrop_path': item.get('backdrop_path') or '',
                'vote_average': round(float(item.get('vote_average') or 0.0), 1),
            })
        return jsonify({'ok': True, 'candidates': out})
    except Exception as exc:
        print(f"Error buscando candidatos TMDB: {type(exc).__name__}")
        return jsonify({'ok': False, 'error': 'No se pudo consultar TMDB. Inténtalo de nuevo.', 'candidates': []}), 502


@api_bp.route('/api/seasonal/rows', methods=['GET'])
def api_seasonal_rows():
    ok_auth, err_resp = _require_authenticated_or_local()
    if not ok_auth:
        return err_resp

    from services.seasonal import get_active_season, build_seasonal_video_row, build_seasonal_music_row
    from services.video_tagger import is_kid_safe_video

    season_param = (request.args.get('season') or 'auto').strip().lower()
    active_season = get_active_season(override=season_param)
    if not active_season:
        return jsonify({'ok': True, 'season': '', 'video_row': None, 'music_row': None})

    user_email = get_user_from_request(request)
    account_kid_locked = False
    conn = get_db()
    try:
        if user_email:
            u_row = conn.execute(
                "SELECT is_kid_mode FROM users WHERE email = ? COLLATE NOCASE",
                (user_email,),
            ).fetchone()
            account_kid_locked = bool(u_row and u_row['is_kid_mode'])

        is_kid_mode = account_kid_locked or (request.args.get('kid') in ('1', 'true', 'yes'))
        has_valid_pin = _has_valid_master_pin() and not is_kid_mode

        cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
        kw_sel = "tmdb_keywords" if "tmdb_keywords" in cols else "'' AS tmdb_keywords"
        bd_sel = "tmdb_backdrop" if "tmdb_backdrop" in cols else "'' AS tmdb_backdrop"

        video_rows = conn.execute(
            f"SELECT id, rel_path, title, genre, folder_type, tmdb_id, tmdb_title, tmdb_year, "
            f"tmdb_overview, tmdb_genres, tmdb_poster, {bd_sel}, tmdb_rating, is_adult, {kw_sel} "
            "FROM media WHERE media_type = 'video' AND COALESCE(is_hidden, 0) = 0"
        ).fetchall()

        audio_rows = conn.execute(
            "SELECT id, rel_path, title, artist, album, genre, play_count, rating "
            "FROM media WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0"
        ).fetchall()
    finally:
        conn.close()

    videos = []
    seen_series = set()
    for r in video_rows:
        item = dict(r)
        item['path'] = item.get('rel_path', '')
        if item.get('is_adult') and not has_valid_pin:
            continue
        if is_kid_mode and not is_kid_safe_video(item):
            continue
        # Evitar repetir todos los episodios de una misma serie en el estante de temporada
        if (item.get('folder_type') or '').lower() == 'series':
            series_key = f"tmdb:{item.get('tmdb_id')}" if item.get('tmdb_id') else os.path.dirname(os.path.dirname(item['path']))
            if series_key in seen_series:
                continue
            seen_series.add(series_key)
        videos.append(item)

    tracks = []
    for r in audio_rows:
        t = dict(r)
        t['path'] = t.get('rel_path', '')
        tracks.append(t)

    video_row = build_seasonal_video_row(
        videos,
        season_key=active_season,
        limit=18,
        kid_safe_fn=(is_kid_safe_video if is_kid_mode else None),
    )
    music_row = build_seasonal_music_row(tracks, season_key=active_season, limit=24)

    return jsonify({
        'ok': True,
        'season': active_season,
        'is_kid_mode': is_kid_mode,
        'video_row': video_row,
        'music_row': music_row,
    })
