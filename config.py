import os
import sys
import json
import time
import threading

_RUNTIME_CFG_LOCK = threading.RLock()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# GitHub Repository for Auto-Update
GITHUB_REPO = "arsdaemonia-design/kraken-media-server"
USER_HOME = os.path.expanduser("~")

# ============= RUNTIME CONFIG (persistente, funciona en EXE y .app) =============
_env_appdata = (os.getenv('KRAKEN_APPDATA_DIR') or '').strip()
if _env_appdata:
    app_data_dir = os.path.abspath(_env_appdata)
    DEFAULT_MEDIA_PATH = os.path.join(USER_HOME, 'Music')
elif sys.platform == 'win32':
    app_data_dir = os.path.join(os.getenv('APPDATA') or os.path.expanduser('~'), 'Kraken Media Server')
    DEFAULT_MEDIA_PATH = os.path.join(USER_HOME, 'Music')
else:
    app_data_dir = os.path.join(os.path.expanduser('~'), 'Library', 'Application Support', 'Kraken Media Server')
    DEFAULT_MEDIA_PATH = os.path.join(USER_HOME, 'Music')

os.makedirs(app_data_dir, exist_ok=True)
ENGINES_PY_DIR = os.path.join(app_data_dir, 'engines', 'py')
ENGINES_BIN_DIR = os.path.join(app_data_dir, 'engines', 'bin')


class _ExternalEnginesFinder:
    """Prioriza yt_dlp y yt_dlp_ejs actualizados en ENGINES_PY_DIR sobre PyiFrozenImporter."""
    _PREFIXES = ('yt_dlp', 'yt_dlp_ejs')

    @classmethod
    def _matches(cls, fullname):
        return any(fullname == p or fullname.startswith(p + '.') for p in cls._PREFIXES)

    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        if not cls._matches(fullname):
            return None
        py_dir = ENGINES_PY_DIR
        if not py_dir or not os.path.isdir(py_dir):
            return None
        import importlib.machinery as _machinery
        search_paths = path if path is not None else [py_dir]
        return _machinery.PathFinder.find_spec(fullname, search_paths, target)


def ensure_external_engines_finder():
    if os.path.isdir(ENGINES_PY_DIR):
        if ENGINES_PY_DIR in sys.path:
            sys.path.remove(ENGINES_PY_DIR)
        sys.path.insert(0, ENGINES_PY_DIR)
    for f in list(sys.meta_path):
        if getattr(f, '__name__', '') == '_ExternalEnginesFinder':
            sys.meta_path.remove(f)
    sys.meta_path.insert(0, _ExternalEnginesFinder)


ensure_external_engines_finder()
RUNTIME_CONFIG_FILE = os.path.join(app_data_dir, 'runtime_config.json')

DEFAULT_PORT = 5000 if sys.platform == 'win32' else 7777

DEFAULT_RUNTIME = {
    'media_path': DEFAULT_MEDIA_PATH,
    'pin': '3041',
    'public_url': os.getenv('PUBLIC_SERVER_URL', ''),
    'port': DEFAULT_PORT
}

def _sanitize_platform_media_path(raw_path):
    """Evita usar rutas tipo D:\\... o F:\\... en macOS/Linux y evita anidar 'Kraken Media/Kraken Media'."""
    if not raw_path:
        return DEFAULT_MEDIA_PATH
    path_str = str(raw_path).strip().rstrip('/\\')
    if not path_str:
        return DEFAULT_MEDIA_PATH
    if sys.platform == 'win32' and len(path_str) == 2 and path_str[1] == ':':
        path_str += '\\'
    if sys.platform != 'win32' and len(path_str) >= 2 and path_str[1] == ':':
        return DEFAULT_MEDIA_PATH
    if sys.platform == 'win32' and path_str.startswith('/') and not path_str.startswith('//'):
        return DEFAULT_MEDIA_PATH
    # Si el usuario seleccionó directamente la subcarpeta 'Kraken Media', usar su carpeta padre
    if os.path.basename(path_str).lower() == 'kraken media':
        parent = os.path.dirname(path_str)
        if parent:
            path_str = parent
            if sys.platform == 'win32' and len(path_str) == 2 and path_str[1] == ':':
                path_str += '\\'
    return path_str

def load_runtime_config():
    with _RUNTIME_CFG_LOCK:
        if os.path.exists(RUNTIME_CONFIG_FILE):
            try:
                with open(RUNTIME_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'media_path' in data:
                        data['media_path'] = _sanitize_platform_media_path(data['media_path'])
                    return data
            except (json.JSONDecodeError, IOError):
                pass
    
    # Si no existe JSON, usar valores por defecto seguros
    return {
        'media_path': _sanitize_platform_media_path(os.getenv('KRAKEN_MEDIA_PATH', DEFAULT_RUNTIME['media_path'])),
        'pin': os.getenv('MASTER_PIN', DEFAULT_RUNTIME['pin']),
        'public_url': os.getenv('PUBLIC_SERVER_URL', DEFAULT_RUNTIME['public_url'])
    }

def save_runtime_config_sync(key, value):
    """Guarda de forma atómica y thread-safe en runtime_config.json."""
    with _RUNTIME_CFG_LOCK:
        if os.path.exists(RUNTIME_CONFIG_FILE):
            try:
                with open(RUNTIME_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                if not isinstance(config_data, dict):
                    config_data = {}
            except (json.JSONDecodeError, IOError):
                # Nunca sobrescribir un runtime_config existente corrupto transitoriamente con defaults
                return False
        else:
            config_data = load_runtime_config()
        config_data[key] = value
        os.makedirs(os.path.dirname(RUNTIME_CONFIG_FILE), exist_ok=True)
        tmp_path = RUNTIME_CONFIG_FILE + f'.tmp.{os.getpid()}.{threading.get_ident()}'
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, RUNTIME_CONFIG_FILE)
        return True

_runtime = load_runtime_config()
try:
    SERVER_PORT = int(os.getenv('PORT') or os.getenv('KRAKEN_PORT') or _runtime.get('port') or DEFAULT_PORT)
except (TypeError, ValueError):
    SERVER_PORT = DEFAULT_PORT

DEFAULT_LIBRARY_SUBFOLDERS = (
    'Musica',
    os.path.join('Video', 'Peliculas'),
    os.path.join('Video', 'Series'),
    os.path.join('Video', 'Anime'),
    os.path.join('OSTs', 'Anime OST'),
    os.path.join('OSTs', 'Video Game Music'),
    'thumbnails',
)


def is_unmounted_external_root(path):
    """True si `path` apunta a un disco externo/NAS desmontado (/Volumes/..., /mnt/..., o unidad de letra inexistente en Windows)."""
    if not path:
        return True
    p = os.path.normpath(str(path).strip())
    if sys.platform == 'win32':
        drive, _ = os.path.splitdrive(p)
        if drive and not os.path.exists(drive + '\\'):
            return True
        if p.startswith('\\\\'):
            parts = [seg for seg in p.lstrip('\\').split('\\') if seg]
            if len(parts) >= 2 and not os.path.exists('\\\\' + parts[0] + '\\' + parts[1]):
                return True
        return False
    for prefix in ('/Volumes/', '/mnt/', '/media/'):
        if p.startswith(prefix):
            rest = p[len(prefix):].split('/', 1)[0]
            if not rest:
                return True
            vol_root = prefix + rest
            if not os.path.exists(vol_root) or not os.path.isdir(vol_root):
                return True
            if prefix == '/Volumes/' and os.path.isdir('/Volumes') and not os.path.ismount(vol_root):
                # En /Volumes, cualquier carpeta real que no sea punto de montaje ni enlace al arranque indica disco desmontado
                if not os.path.islink(vol_root):
                    return True
    return False


def wait_for_external_media_path(download_folder, max_wait_sec=6.0):
    """Espera brevemente al arranque si un enclosure USB/Orico externo aún está despertando."""
    if not download_folder or 'unittest' in sys.modules or os.getenv('KRAKEN_NO_STARTUP_WAIT') == '1':
        return not is_unmounted_external_root(download_folder)
    p = os.path.normpath(str(download_folder))
    is_external = (
        p.startswith(('/Volumes/', '/mnt/', '/media/'))
        or (sys.platform == 'win32' and len(p) >= 2 and p[1] == ':' and p[0].upper() != 'C')
    )
    if not is_external:
        return True
    deadline = time.time() + max(0.0, float(max_wait_sec))
    first = True
    while True:
        if not is_unmounted_external_root(download_folder) and os.path.isdir(os.path.dirname(download_folder)):
            return True
        if time.time() >= deadline:
            return False
        if first:
            print(f"⏳ Esperando que despierte el disco externo ({os.path.dirname(download_folder)})...")
            first = False
        time.sleep(1.0)


def is_dir_writable(path):
    """Comprueba escritura real creando/borrando un archivo temporal (más fiable que os.access en Windows NTFS)."""
    if not path or is_unmounted_external_root(path) or not os.path.isdir(path):
        return False
    probe = os.path.join(path, f'.kraken_write_test_{os.getpid()}_{threading.get_ident()}')
    try:
        with open(probe, 'w', encoding='utf-8') as f:
            f.write('ok')
        os.remove(probe)
        return True
    except OSError:
        try:
            if os.path.exists(probe):
                os.remove(probe)
        except OSError:
            pass
        return False


def ensure_library_structure(download_folder):
    """Crea la estructura estándar de subcarpetas dentro de 'Kraken Media' si tiene escritura."""
    if is_unmounted_external_root(download_folder):
        return False
    try:
        os.makedirs(download_folder, exist_ok=True)
        if not is_dir_writable(download_folder):
            return False
        for rel_sub in DEFAULT_LIBRARY_SUBFOLDERS:
            os.makedirs(os.path.join(download_folder, rel_sub), exist_ok=True)
        return True
    except OSError:
        return False


# Media Paths - LEE DESDE JSON SI EXISTE
KRAKEN_MEDIA_PATH = _sanitize_platform_media_path(os.getenv('KRAKEN_MEDIA_PATH') or _runtime.get('media_path') or DEFAULT_MEDIA_PATH)
DOWNLOAD_FOLDER = os.path.join(KRAKEN_MEDIA_PATH, 'Kraken Media')
wait_for_external_media_path(DOWNLOAD_FOLDER, max_wait_sec=6.0)
_MEDIA_WRITABLE = ensure_library_structure(DOWNLOAD_FOLDER)

_WRITABLE_DATA_DIR = DOWNLOAD_FOLDER if _MEDIA_WRITABLE else app_data_dir
FILES_CACHE_FILE = os.path.join(_WRITABLE_DATA_DIR, 'cache_files.json')
THUMBNAILS_FOLDER = os.path.join(_WRITABLE_DATA_DIR, 'thumbnails')
HISTORY_FILE = os.path.join(_WRITABLE_DATA_DIR, 'historial.json')
RATINGS_FILE = os.path.join(_WRITABLE_DATA_DIR, 'ratings.json')
PLAYLISTS_FILE = os.path.join(_WRITABLE_DATA_DIR, 'playlists.json')
STATS_FILE = os.path.join(_WRITABLE_DATA_DIR, 'stats.json')
if getattr(sys, 'frozen', False) or sys.platform != 'win32':
    TEMP_FOLDER = os.path.join(app_data_dir, '_tmp')
else:
    TEMP_FOLDER = os.path.join(BASE_DIR, '_tmp')

# HLS Streaming Temp Directory
if _env_appdata:
    HLS_TEMP_DIR = os.path.join(app_data_dir, 'temp_streams')
elif sys.platform == "win32":
    HLS_TEMP_DIR = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'Kraken Media Server', 'temp_streams')
else:
    HLS_TEMP_DIR = os.path.join(os.path.expanduser('~'), 'Library', 'Application Support', 'Kraken Media Server', 'temp_streams')
os.makedirs(HLS_TEMP_DIR, exist_ok=True)

# HLS mode:
# - stream: arranque rapido (playlist incremental)
# - vod: espera a playlist final completa (seek/duracion estables)
HLS_MODE = os.getenv('HLS_MODE', 'stream').strip().lower()

# MPEG-TS remains the safe default; fMP4 can be enabled for isolated testing.
HLS_SEGMENT_TYPE = os.getenv('HLS_SEGMENT_TYPE', 'mpegts').strip().lower()
if HLS_SEGMENT_TYPE not in {'mpegts', 'fmp4'}:
    HLS_SEGMENT_TYPE = 'mpegts'

# FFmpeg/FFprobe/Deno Paths
_deno_name = 'deno.exe' if sys.platform == 'win32' else 'deno'
_ext_deno = os.path.join(ENGINES_BIN_DIR, _deno_name)
if getattr(sys, 'frozen', False):
    # Running as PyInstaller bundle
    bundle_dir = sys._MEIPASS
    _ffmpeg_name = 'ffmpeg.exe' if sys.platform == 'win32' else 'ffmpeg'
    _ffprobe_name = 'ffprobe.exe' if sys.platform == 'win32' else 'ffprobe'
    _bundled_ffmpeg = os.path.join(bundle_dir, _ffmpeg_name)
    _bundled_ffprobe = os.path.join(bundle_dir, _ffprobe_name)
    _bundled_deno = os.path.join(bundle_dir, _deno_name)
    FFMPEG_PATH = _bundled_ffmpeg if os.path.exists(_bundled_ffmpeg) else 'ffmpeg'
    FFPROBE_PATH = _bundled_ffprobe if os.path.exists(_bundled_ffprobe) else 'ffprobe'
    if os.path.exists(_ext_deno):
        DENO_PATH = _ext_deno
    elif os.path.exists(_bundled_deno):
        DENO_PATH = _bundled_deno
    else:
        DENO_PATH = None
else:
    FFMPEG_PATH = 'ffmpeg'
    FFPROBE_PATH = 'ffprobe'
    DENO_PATH = _ext_deno if os.path.exists(_ext_deno) else None

# Security - LEE DESDE JSON SI EXISTE
MASTER_PIN = os.getenv('MASTER_PIN', '3041')
SUPERADMIN_EMAIL = os.getenv('SUPERADMIN_EMAIL', 'arsdaemonia@gmail.com')
LASTFM_API_KEY = os.getenv('LASTFM_API_KEY', 'dfc4823f36b21278278f577357d8e7e7')


def get_runtime_config_value(key, default=''):
    """Lee una clave puntual desde runtime_config.json sin crear dependencias circulares."""
    cfg_path = os.path.join(app_data_dir, 'runtime_config.json')
    if not os.path.exists(cfg_path):
        return default
    try:
        with open(cfg_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        val = data.get(key)
        return val if val not in (None, '') else default
    except Exception:
        return default

# Cast / Public URL — usado para que Chromecast acceda a los streams via HTTPS
# El Chromecast no puede acceder a localhost, necesita una URL pública
CAST_PUBLIC_URL = os.getenv('CAST_PUBLIC_URL', '')
PUBLIC_SERVER_URL = os.getenv('PUBLIC_SERVER_URL', '')

# Timeout Configs
LASTFM_TIMEOUT = 3
FFPROBE_TIMEOUT = 25

# Radio / Recommendation Configs
RADIO_LIMIT = 50
SIMILARITY_SCORE_SAME_ARTIST = 60
SIMILARITY_SCORE_SAME_ALBUM = 40
SIMILARITY_SCORE_SIMILAR_GENRE = 20
SIMILARITY_SCORE_SIMILAR_RATING = 10

# Genre Mappings (canonical genres; specific styles listed before broad parent genres, without language suffixes)
GENRE_MAPPING = {
    # --- ROCK ---
    'Post-Punk': ['post-punk', 'post punk'],
    'Darkwave': ['darkwave', 'dark wave'],
    'Gothic Rock': ['gothic rock', 'goth rock'],
    'New Wave': ['new wave'],
    'Shoegaze': ['shoegaze', 'shoegazer'],
    'Dream Pop': ['dream pop', 'dreampop'],
    'Britpop': ['britpop', 'brit pop'],
    'Grunge': ['grunge'],
    'Glam Rock': ['glam rock'],
    'Garage Rock': ['garage rock', 'garage punk'],
    'Psychedelic Rock': ['psychedelic rock', 'psych rock', 'psychedelic', 'psicodelia'],
    'Progressive Rock': ['progressive rock', 'prog rock', 'prog-rock'],
    'Post-Rock': ['post-rock', 'post rock'],
    'Noise Rock': ['noise rock', 'noise'],
    'Art Rock': ['art rock'],
    'Hard Rock': ['hard rock'],
    'Classic Rock': ['classic rock', 'rock n roll', 'rock and roll', "rock 'n' roll", 'rockabilly', 'beat'],
    'Pop Rock': ['pop rock', 'power pop'],
    'Soft Rock': ['soft rock'],
    'Visual Kei': ['visual kei'],
    'Alternative Rock': ['alternative rock', 'alt-rock', 'alt rock', 'alternative', 'rock alternativo'],
    'Indie Rock': ['indie rock', 'indie', 'alternatif et inde', 'alternatif et indé'],
    'Rock': [
        'rock', 'rock en español', 'rock en espanol', 'rock argentino',
        'rock chileno', 'rock mexicano', 'rockmex', 'spanish rock',
        'latin rock', 'guacarrock',
    ],

    # --- PUNK / SKA ---
    'Hardcore Punk': ['hardcore punk', 'hardcore', 'post-hardcore', 'post hardcore', 'd-beat', 'd beat', 'nardcore', 'digital hardcore'],
    'Skate Punk': ['skate punk', 'skate rock'],
    'Ska Punk': ['ska punk', 'ska-punk', 'skacore', 'ska core'],
    'Pop Punk': ['pop punk', 'pop-punk'],
    'Punk Rock': ['punk rock', 'punk', 'proto-punk', 'proto punk', 'horror punk', 'anarcho-punk', 'anarcho punk', 'riot grrrl'],
    'Ska': ['ska'],

    # --- METAL ---
    'Deathcore': ['deathcore'],
    'Metalcore': ['metalcore'],
    'Death Metal': ['death metal', 'brutal death metal', 'melodic death metal'],
    'Black Metal': ['black metal'],
    'Thrash Metal': ['thrash metal', 'thrash'],
    'Doom Metal': ['doom metal', 'doom'],
    'Gothic Metal': ['gothic metal'],
    'Industrial Metal': ['industrial metal'],
    'Nu Metal': ['nu metal', 'new metal'],
    'Rapcore': ['rapcore', 'rap core'],
    'Alternative Metal': ['alternative metal'],
    'Heavy Metal': ['heavy metal', 'metal'],

    # --- POP ---
    'Indie Pop': ['indie pop', 'indiepop', 'spanish indie pop'],
    'Synth-Pop': ['synth-pop', 'synthpop', 'synth pop', 'minimal synth'],
    'Electropop': ['electropop', 'electro-pop'],
    'Art Pop': ['art pop'],
    'K-Pop': ['k-pop', 'kpop', 'korean pop'],
    'Pop': ['pop', 'latin pop', 'pop latino', 'international pop'],

    # --- ELECTRONIC / DANCE ---
    'House': ['house', 'deep house', 'tech house'],
    'Techno': ['techno', 'detroit techno', 'minimal techno'],
    'Dubstep': ['dubstep'],
    'Drum & Bass': ['drum and bass', 'dnb', 'drum n bass'],
    'Trance': ['trance', 'progressive trance', 'hard trance', 'psy-trance', 'psytrance'],
    'Ambient': ['ambient', 'ambient electronic'],
    'Chillwave': ['chillwave'],
    'Lo-Fi': ['lo-fi', 'lofi', 'lo fi'],
    'Dark Electro': ['dark electro'],
    'Industrial': ['industrial'],
    'IDM': ['idm', 'intelligent dance music'],
    'Breakbeat': ['breakbeat', 'breaks', 'breakcore'],
    'Eurodance': ['eurodance', 'euro dance', 'eurobeat'],
    'Dance': ['dance', 'dance music', 'disco'],
    'Electronic': ['electronic', 'electronica', 'electrónica', 'edm', 'electro', 'future funk'],

    # --- HIP-HOP / R&B / SOUL ---
    'Latin Trap': ['latin trap', 'trap latino'],
    'Trap': ['trap', 'trap music'],
    'Conscious Hip-Hop': ['conscious hip hop', 'conscious rap'],
    'Boom Bap': ['boom bap'],
    'Gangsta Rap': ['gangsta rap', 'gangster rap', 'g-funk', 'g funk'],
    'Cloud Rap': ['cloud rap'],
    'Hip-Hop': [
        'hip hop', 'hip-hop', 'rap', 'rap/hip hop', 'rap hip hop',
        'underground rap', 'rap mexicano', 'latin rap', 'horrorcore',
        'crunk', 'east coast rap', 'dirty south',
    ],
    'Neo Soul': ['neo soul', 'neo-soul'],
    'Funk': ['funk', 'soul & funk'],
    'Soul': ['soul'],
    'R&B': ['r&b', 'rnb', 'r and b', 'r&b/soul', 'r b soul', 'r and b soul'],

    # --- LATINO / REGIONAL / CANTAUTOR ---
    'Corridos Tumbados': ['corridos tumbados', 'tumbados'],
    'Corridos': ['corridos', 'corrido'],
    'Banda': ['banda', 'banda sinaloense', 'banda/grupero', 'banda grupero', 'grupero'],
    'Norteño': ['norteño', 'norteno'],
    'Ranchera': ['ranchera', 'rancheras'],
    'Regional Mexicano': ['regional mexicano', 'regional mexican', 'música mexicana', 'musica mexicana', 'traditional mexicano', 'regional'],
    'Reggaeton': ['reggaeton', 'reguetón', 'regueton', 'reggaeton latino', 'reggaeton mexicano'],
    'Salsa': ['salsa', 'boogaloo'],
    'Bachata': ['bachata'],
    'Cumbia': ['cumbia'],
    'Merengue': ['merengue'],
    'Vallenato': ['vallenato'],
    'Bolero': ['bolero'],
    'Balada': ['balada', 'ballad', 'latin ballad'],
    'Trova': ['trova', 'nueva trova'],
    'Cantautor': ['cantautor', 'singer-songwriter', 'singer songwriter'],
    'Tango': ['tango'],
    'Flamenco': ['flamenco'],
    'MPB': ['mpb', 'musica popular brasileira'],
    'Latin': ['latin', 'latino', 'tropical', 'bomba', 'rumba'],

    # --- REGGAE / RAIZ / JAZZ ---
    'Dancehall': ['dancehall'],
    'Dub': ['dub'],
    'Reggae': ['reggae', 'latin reggae', 'roots reggae'],
    'Country': ['country'],
    'Folk': ['folk', 'folk music'],
    'Blues': ['blues'],
    'Bebop': ['bebop'],
    'Smooth Jazz': ['smooth jazz'],
    'Jazz Fusion': ['jazz fusion', 'fusion'],
    'Jazz': ['jazz'],

    # --- CLASICA / OST ---
    'Video Game Music': ['video game music', 'vgm', 'video game soundtrack', 'touhou'],
    'Anime OST': ['anime ost', 'anime soundtrack'],
    'Soundtrack': ['soundtrack', 'film score', 'film scores', 'films/games', 'films games', 'ost'],
    'Opera': ['opera'],
    'Neoclassical': ['neoclassical', 'neo-classical'],
    'Classical': [
        'classical', 'classical music', 'música clasica', 'musica clasica',
        'música clásica', 'clasica', 'clásica', 'classique',
    ],
}

# Adult Vault Auto-Ratings (cargado dinámicamente desde runtime_config.json)
DEFAULT_ADULT_RATINGS = ['18', '18+', 'R18+', 'NC-17']


def expand_adult_ratings(ratings):
    """Si se bloquea '18', también sus equivalentes (NC-17, R18+): son la misma edad con otro nombre."""
    out = [str(r).strip() for r in (ratings or []) if str(r).strip()]
    if '18' in out or '18+' in out:
        out.extend(r for r in DEFAULT_ADULT_RATINGS if r not in out)
    return out


_cfg_adult_ratings = _runtime.get('adult_ratings')
ADULT_RATINGS = expand_adult_ratings(_cfg_adult_ratings if isinstance(_cfg_adult_ratings, list) else DEFAULT_ADULT_RATINGS)

# En macOS asegurar permisos de ejecución en scripts .command / .sh
if sys.platform == 'darwin' and not getattr(sys, 'frozen', False):
    for _mac_script in (
        'iniciar_mac.command',
        'instalar_servicio_mac.command',
        'generar_dmg_mac.command',
        'instalar_mac.sh',
    ):
        _script_path = os.path.join(BASE_DIR, _mac_script)
        if os.path.isfile(_script_path):
            try:
                _mode = os.stat(_script_path).st_mode
                if (_mode & 0o111) != 0o111:
                    os.chmod(_script_path, 0o755)
            except OSError:
                pass
