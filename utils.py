import logging
import os
import json
import re
import shutil
import threading
from pathlib import Path
import config

BASE_PATH = Path(config.DOWNLOAD_FOLDER).resolve()

def validar_path(user_path, base=None):
    """
    Previene directory traversal y accesos fuera del directorio permitido.
    """
    try:
        effective_base = Path(config.DOWNLOAD_FOLDER).resolve() if base is None else Path(base).resolve()
        requested = (effective_base / user_path).resolve()
        requested.relative_to(effective_base)
        return requested
    except Exception:
        raise ValueError(f"Ruta inválida: {user_path}")

def load_json(filepath):
    if not os.path.exists(filepath): return {}
    try:
        with open(filepath, 'r', encoding='utf-8') as f: return json.load(f)
    except ValueError as e:
        # Archivo cortado: apartarlo para no perderlo y usar la última copia buena
        print("Error cargando JSON:", filepath, e)
        try:
            os.replace(filepath, f"{filepath}.corrupt")
        except OSError:
            pass
        try:
            with open(f"{filepath}.bak", 'r', encoding='utf-8') as f: data = json.load(f)
            shutil.copyfile(f"{filepath}.bak", filepath)
            return data
        except Exception:
            return {}
    except Exception as e:
        print("Error cargando JSON:", filepath, e)
        return {}

def save_json(filepath, data):
    """Escribe en un temporal y reemplaza: un corte a mitad nunca deja el archivo a medias."""
    tmp = f"{filepath}.tmp.{os.getpid()}.{threading.get_ident()}"
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(filepath):
            shutil.copyfile(filepath, f"{filepath}.bak")
        os.replace(tmp, filepath)
        return True
    except Exception as e:
        print("Error guardando JSON:", filepath, e)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False

def sanitize_name(name):
    if not name:
        return "sin_titulo"

    # Elimina caracteres peligrosos para el sistema de archivos
    name = re.sub(r'[\\/*?:"<>|\'`]', "", name)

    # Normaliza espacios
    name = re.sub(r'\s+', ' ', name).strip()

    # Un punto inicial lo vuelve archivo oculto y /descargas lo bloquea ("...And Justice" sí es válido)
    if not re.match(r'\.{3}[^.]', name):
        name = name.lstrip('. ')

    # El disco admite 255 bytes por nombre: dejar sitio para la extensión y los sufijos
    if len(name.encode('utf-8')) > 200:
        name = name.encode('utf-8')[:200].decode('utf-8', errors='ignore').strip()

    # Evita nombres vacíos
    return name if name else "sin_titulo"

def format_duration(seconds):
    if not seconds: return "0:00"
    try: m, s = divmod(int(seconds), 60); return f"{m}:{s:02d}"
    except Exception as e:
        print("Error formateando duración:", seconds, e)
        return "0:00"

import subprocess
import sys
import shutil

def _bundle_root():
    meipass = getattr(sys, '_MEIPASS', None)
    if getattr(sys, 'frozen', False) and meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent


def _wire_bundled_ffmpeg_to_path():
    root = _bundle_root()
    candidates = []
    engines_bin = getattr(config, 'ENGINES_BIN_DIR', None)
    if engines_bin:
        candidates.append(Path(engines_bin))
    candidates.extend([root, root / '_internal', Path.cwd()])
    app_data = getattr(config, 'app_data_dir', None)
    if app_data:
        candidates.append(Path(app_data))
    deno_home_bin = Path.home() / '.deno' / 'bin'
    if sys.platform == 'darwin':
        # Rutas estándar de Homebrew en Apple Silicon (/opt/homebrew/bin) e Intel (/usr/local/bin)
        candidates.extend([Path('/opt/homebrew/bin'), Path('/usr/local/bin')])
        for extra_dir in ('/opt/homebrew/bin', '/usr/local/bin', str(deno_home_bin)):
            if os.path.isdir(extra_dir) and extra_dir not in os.environ.get('PATH', ''):
                os.environ['PATH'] = extra_dir + os.pathsep + os.environ.get('PATH', '')
    candidates.append(deno_home_bin)

    ffmpeg_names = ['ffmpeg.exe', 'ffmpeg'] if sys.platform == 'win32' else ['ffmpeg']
    ffprobe_names = ['ffprobe.exe', 'ffprobe'] if sys.platform == 'win32' else ['ffprobe']
    deno_names = ['deno.exe', 'deno'] if sys.platform == 'win32' else ['deno']
    ffmpeg_bin = None
    ffprobe_bin = None
    deno_bin = None

    for folder in candidates:
        for name in ffmpeg_names:
            f1 = folder / name
            if ffmpeg_bin is None and f1.is_file():
                ffmpeg_bin = f1
        for name in ffprobe_names:
            f2 = folder / name
            if ffprobe_bin is None and f2.is_file():
                ffprobe_bin = f2
        for name in deno_names:
            f3 = folder / name
            if deno_bin is None and f3.is_file():
                deno_bin = f3

    if ffmpeg_bin:
        os.environ['FFMPEG_BINARY'] = str(ffmpeg_bin)
        config.FFMPEG_PATH = str(ffmpeg_bin)
        ffmpeg_dir = str(ffmpeg_bin.parent)
        if ffmpeg_dir not in os.environ.get('PATH', ''):
            os.environ['PATH'] = ffmpeg_dir + os.pathsep + os.environ.get('PATH', '')

    if ffprobe_bin:
        os.environ['FFPROBE_BINARY'] = str(ffprobe_bin)
        config.FFPROBE_PATH = str(ffprobe_bin)

    if deno_bin:
        config.DENO_PATH = str(deno_bin)
        deno_dir = str(deno_bin.parent)
        if deno_dir not in os.environ.get('PATH', ''):
            os.environ['PATH'] = deno_dir + os.pathsep + os.environ.get('PATH', '')

    try:
        from routes import hls as hls_routes
        if hasattr(hls_routes, 'hls_transcoder'):
            hls_routes.hls_transcoder.ffmpeg = config.FFMPEG_PATH
            hls_routes.hls_transcoder.ffprobe = config.FFPROBE_PATH
    except Exception:
        pass


def detect_js_runtimes():
    """Detecta runtimes JS compatibles con yt-dlp (deno, node, bun, quickjs)."""
    if not getattr(config, 'DENO_PATH', None):
        _wire_bundled_ffmpeg_to_path()

    runtimes = {}
    deno_path = getattr(config, 'DENO_PATH', None)
    if deno_path and not os.path.isfile(deno_path):
        deno_path = None
    if not deno_path:
        deno_path = shutil.which('deno')
    if deno_path:
        runtimes['deno'] = {'path': deno_path}

    node_path = shutil.which('node')
    if node_path:
        runtimes['node'] = {'path': node_path}

    bun_path = shutil.which('bun')
    if bun_path:
        runtimes['bun'] = {'path': bun_path}

    qjs_path = shutil.which('qjs') or shutil.which('quickjs')
    if qjs_path:
        runtimes['quickjs'] = {'path': qjs_path}

    return runtimes


def get_lan_ip():
    """Detecta la IP local (LAN/Wi-Fi) del equipo sin enviar paquetes externos."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return '127.0.0.1'
    finally:
        s.close()


def _is_useful_waitress_log(record):
    """En macOS, waitress avisa cada vez que alguien cierra una conexión. Es normal y tapaba los errores reales."""
    return 'unhandled incoming priority event' not in record.getMessage()


def serve_waitress(app, port, host='0.0.0.0'):
    """
    Arranca el servidor web (bloquea hasta que termina).
    No usar send_bytes: retiene los avisos en vivo (/api/events) hasta juntar esos bytes y nunca
    detecta que la pantalla se cerró, así que su hilo queda ocupado para siempre.
    """
    from waitress import serve
    from state import SERVER_THREADS
    logging.getLogger('waitress').addFilter(_is_useful_waitress_log)
    try:
        # macOS abre las apps con solo 256 archivos/conexiones permitidos.
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        wanted = 4096 if hard == resource.RLIM_INFINITY else min(4096, hard)
        if soft < wanted:
            resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
    except (ImportError, ValueError, OSError):
        pass
    serve(
        app,
        host=host,
        port=port,
        threads=SERVER_THREADS,
        channel_timeout=120,
        connection_limit=400,  # por defecto son 100 y cada navegador abre varias
        asyncore_use_poll=True,
    )


def resolve_port(preferred=7777, max_tries=10):
    """Devuelve un puerto libre empezando por `preferred`.

    Evita puertos ocupados (como el 5000 por AirPlay Receiver en macOS) y avisa claramente
    en consola tanto la URL local como la URL de red local (LAN).
    """
    import socket
    lan_ip = get_lan_ip()
    for candidate in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                if sys.platform == 'win32' and hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(('0.0.0.0', candidate))
            except OSError:
                continue
        if candidate != preferred:
            print(f"⚠️ Puerto {preferred} ocupado. Usando puerto {candidate}.")
        print(f"Puerto local de Kraken: http://127.0.0.1:{candidate}")
        print(f"Red local (LAN/Wi-Fi):  http://{lan_ip}:{candidate}")
        return candidate
    raise OSError(f"No hay puertos libres entre {preferred} y {preferred + max_tries - 1}.")


_IGNORED_OS_EXACT = frozenset({
    '.ds_store', '.localized', '.volumeicon.icns',
    '.trashes', '.spotlight-v100', '.fseventsd', '.temporaryitems',
    '.documentrevisions-v100', '.git', '.svn', '.hg',
    'thumbs.db', 'desktop.ini', '__macosx',
    '$recycle.bin', 'system volume information',
    '@eadir', '#recycle', '.kraken_keepawake',
})
_IGNORED_OS_PREFIXES = (
    '._',
    '.com.apple.',
    '.pkinstallsandboxmanager',
    '.kraken_write_test_',
    '.kraken_dl_',
)


def is_ignored_os_entry(name):
    """True solo para basura/metadatos del SO (AppleDouble ._*, .DS_Store, .Trashes, Thumbs.db), sin ocultar canciones reales que empiecen con punto."""
    clean = str(name or '').strip()
    if not clean:
        return True
    low = clean.lower()
    if low in _IGNORED_OS_EXACT:
        return True
    return any(low.startswith(pref) for pref in _IGNORED_OS_PREFIXES)


def is_ignored_os_path(rel_path):
    """True si cualquier segmento de la ruta pertenece a basura/metadatos ocultos del SO."""
    raw = str(rel_path or '').strip()
    if not raw:
        return False
    for part in raw.replace('\\', '/').split('/'):
        if not part or part == '.':
            continue
        if is_ignored_os_entry(part):
            return True
    return False


def check_ffmpeg():
    _wire_bundled_ffmpeg_to_path()
    ffmpeg_cmd = getattr(config, 'FFMPEG_PATH', 'ffmpeg') or 'ffmpeg'
    kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        subprocess.run([ffmpeg_cmd, '-version'], capture_output=True, check=True, **kwargs)
    except (subprocess.CalledProcessError, FileNotFoundError):
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True, **kwargs)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠️ Error: FFmpeg no está instalado o no se encontró en el PATH.")
            if not getattr(sys, 'frozen', False):
                sys.exit(1)
