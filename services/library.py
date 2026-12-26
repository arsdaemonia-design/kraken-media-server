import os
import re
import json
import time
import random
import sqlite3
import threading
from urllib.parse import unquote
import config
import state
import utils
from services.metadata import obtener_metadata_completa, extract_audio_tech_info
from services.media_analyzer import extract_video_metadata
from services.video_tagger import extract_tmdb_id_from_path

from services.database import get_db, init_db as init_db, ensure_db_schema

# Mapeo de carpetas a idiomas (basado en la estructura real del usuario)
LANG_FOLDER_MAP = {
    'es': [
        'español', 'espanol', 'spanish', 'latin',
        'banda', 'cumbia', 'reggaeton', 'salsa', 'bachata', 'regional',
        'tumbado', 'trap',
        'trova', 'protesta', 'mexa',
        'rap en español', 'rock antaño', 'español variado',
        'cuba', 'reggaeton oldie',
        'rap blanco',
        'indie',  # indie del usuario es en español
        'pop',  # pop sin especificar = español
    ],
    'en': [
        'english', 'inglés', 'ingles',  # carpetas que dicen explícitamente inglés
        'alternative', 'hip hop',
        'electro rock', 'electro alternative',
        'metal', 'oldies', 'oldies rock',
        'pop ingles', 'uju ingles',
        'rock pop',
    ],
    'world': [
        'internacional',  # Ska punk Internacional, Reggae Internacional, etc.
        'discograf', 'darkie',
    ],
    'ja': ['japanese', 'japonés', 'japones', 'anime', 'j-pop', 'jpop', 'j-rock'],
    'ko': ['korean', 'coreano', 'k-pop', 'kpop'],
    'fr': ['french', 'francés', 'frances'],
    'de': ['german', 'alemán', 'aleman', 'deutsch'],
    'pt': ['portuguese', 'portugués', 'portugues', 'brasileiro'],
}

def detect_language_from_folder(folder_path):
    """
    Detecta el idioma basándose en el nombre de la carpeta.
    Recorre CADA parte de la ruta buscando coincidencias.
    """
    if not folder_path or folder_path == '.':
        return 'unknown'
    
    parts = folder_path.lower().replace('\\', '/').split('/')
    
    for part in parts:
        for lang_code, keywords in LANG_FOLDER_MAP.items():
            for kw in keywords:
                if kw in part:
                    return lang_code
    
    return 'unknown'

def get_smart_folder_name(root_path):
    # Logica para agrupar temporadas en una sola serie
    folder_name = os.path.basename(root_path)
    parent_name = os.path.basename(os.path.dirname(root_path))
    
    # Si la carpeta actual parece una temporada, usar el padre como nombre de serie
    if re.match(r'^(?:(?:temporadas?|seasons?|temp)\b[\s._-]*\d*|[st]\d{1,2})$', folder_name.strip(), re.IGNORECASE):
        # Evitar usar "Video" o "Descargas" como nombre de serie
        if parent_name.lower() not in ['video', 'descargas', 'downloads']:
            return parent_name
    return folder_name


def is_theme_song(name, folder):
    """theme.mp3 junto a videos o en la carpeta de una serie es la sintonía (convención de Plex), no una canción."""
    if str(name).lower() not in ('theme.mp3', 'theme.m4a'):
        return False
    has_video = lambda d: any(e.lower().endswith(('.mp4', '.mkv', '.webm', '.avi', '.m4v')) for e in os.listdir(d))
    try:
        return has_video(folder) or any(has_video(e.path) for e in os.scandir(folder) if e.is_dir())
    except OSError:
        return False


def detect_folder_type(file_path):
    """
    Detecta si es movie o series basado en la estructura de carpetas y nombre del episodio.
    Usa límites de palabra para no confundir palabras como 'templo' o 'intemperie' con 'temp'.
    """
    path_str = str(file_path).replace('\\', '/')
    if re.search(r'(?:^|/)((?:temporadas?|seasons?|temp)\b[\s._-]*\d*|s\d{1,2}|ovas?|especiales?|specials?)(?:/|$)', path_str, re.IGNORECASE):
        return 'series'
    # Con número: "Temporada de Zopilotes" es una película
    if re.search(r'\b(?:temporada|season)\s*\d+\b', path_str, re.IGNORECASE):
        return 'series'
    parts = [p for p in path_str.split('/') if p]
    base_no_ext = os.path.splitext(parts[-1])[0] if parts else ''
    in_series_category = len(parts) >= 3 and any(cat in parts[1].lower() for cat in ('series', 'anime', 'dorama', 'telenovela', 'caricatura'))
    if in_series_category and len(parts) >= 4:
        return 'series'
    if re.search(r'(?:S\d{1,2}E\d{1,2}|\d{1,2}x\d{1,2}|(?:episodio|episode|cap[ií]tulo|cap\.?|ep\.?)\s*\d+)', base_no_ext, re.IGNORECASE):
        return 'series'
    if in_series_category and re.match(r'^(?:\d{1,4}(?:\s*[-–._].*)?|(?:ova|oad|special|especial)\s*\d*)$', base_no_ext, re.IGNORECASE):
        return 'series'
    return 'movie'


def _upsert_media_file(c, path, existing_genres=None, stat=None):
    """Extrae metadatos de un archivo multimedia en disco y hace upsert en la tabla `media`."""
    from services.genre_engine import is_junk_genre

    f = os.path.basename(path)
    root = os.path.dirname(path)
    rel_path = os.path.relpath(path, config.DOWNLOAD_FOLDER).replace('\\', '/')
    folder_name = os.path.relpath(root, config.DOWNLOAD_FOLDER).replace('\\', '/')
    serie_name = "Raíz" if folder_name == '.' else get_smart_folder_name(root)
    ext = f.rsplit('.', 1)[-1].lower() if '.' in f else ''

    if stat is None:
        stat = os.stat(path)

    meta = obtener_metadata_completa(path, f)

    # Restaurar el género modificado manualmente si existe y el actual es malo
    if existing_genres and rel_path in existing_genres:
        if is_junk_genre(meta.get('genre')):
            meta['genre'] = existing_genres[rel_path]

    tipo_archivo = 'video' if ext in ['mp4', 'webm', 'mkv'] else 'audio'

    # Extraer TMDB ID de la ruta y detectar tipo
    tmdb_id = extract_tmdb_id_from_path(rel_path)
    folder_type = detect_folder_type(rel_path) if tipo_archivo == 'video' else None

    # ═══ Extraer metadata técnica de video (v4.92) ═══
    video_meta = extract_video_metadata(path) if tipo_archivo == 'video' else None

    # Limpiar título - quitar TMDB ID, dejar solo el nombre limpio
    raw_title = meta['title'] or f
    clean_title = re.sub(r'\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?', '', raw_title, flags=re.IGNORECASE).strip()
    clean_title = re.sub(r'[\s\-_]+$', '', clean_title).strip()
    final_title = clean_title or f

    # Detect language from folder name
    lang = detect_language_from_folder(folder_name)

    vm_resolution = None
    vm_codec = None
    vm_audio_codec = meta.get('audio_codec')
    vm_audio_channels = int(meta.get('audio_channels') or 0)
    vm_audio_tracks = None
    vm_subtitle_tracks = None
    vm_bit_rate = int(meta.get('bit_rate') or 0)
    vm_aspect_ratio = None
    vm_frame_rate = 0.0
    vm_file_format = meta.get('file_format')
    if video_meta:
        vm_resolution = video_meta.get('video_resolution')
        vm_codec = video_meta.get('video_codec')
        vm_audio_codec = video_meta.get('audio_codec')
        vm_audio_channels = video_meta.get('audio_channels', 0)
        vm_audio_tracks = video_meta.get('audio_tracks')
        vm_subtitle_tracks = video_meta.get('subtitle_tracks')
        vm_bit_rate = video_meta.get('bit_rate', 0)
        vm_aspect_ratio = video_meta.get('aspect_ratio')
        vm_frame_rate = video_meta.get('frame_rate', 0.0)
        vm_file_format = video_meta.get('file_format')

    nfo_data = {}
    if tipo_archivo == 'video':
        try:
            from services.nfo_reader import parse_video_nfo_and_artwork
            nfo_data = parse_video_nfo_and_artwork(path, config.THUMBNAILS_FOLDER) or {}
        except Exception as nfo_err:
            print(f"⚠️ Warning leyendo NFO/arte local para {rel_path}: {nfo_err}")
    if not tmdb_id and nfo_data.get('tmdb_id'):
        tmdb_id = nfo_data.get('tmdb_id')

    nfo_rating = nfo_data.get('tmdb_rating') or None
    adult_ratings = set(getattr(config, 'ADULT_RATINGS', ['18', '18+']) or ['18', '18+'])
    nfo_is_adult = 1 if (nfo_rating and (nfo_rating in adult_ratings or nfo_rating.upper() in ('18', '18+', 'R18+', 'NC-17'))) else None

    c.execute('''
    INSERT INTO media (
        rel_path, filename, folder, full_folder, media_type,
        title, artist, album, genre, duration_sec, size_bytes, date_added, language,
        tmdb_id, folder_type,
        video_resolution, video_codec, audio_codec, audio_channels,
        audio_tracks, subtitle_tracks, bit_rate, aspect_ratio,
        frame_rate, file_format,
        tmdb_title, tmdb_title_original, tmdb_year, tmdb_overview, tmdb_genres,
        tmdb_rating, tmdb_country, tmdb_director, tmdb_cast, tmdb_collection_name,
        tmdb_vote_average, tmdb_poster, tmdb_backdrop, tmdb_trailer, is_adult
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, 0))
    ON CONFLICT(rel_path) DO UPDATE SET
    filename=excluded.filename, folder=excluded.folder,
    full_folder=excluded.full_folder, media_type=excluded.media_type,
    title=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN COALESCE(NULLIF(media.title, ''), excluded.title) ELSE excluded.title END,
    artist=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN COALESCE(NULLIF(media.artist, ''), excluded.artist) ELSE excluded.artist END,
    album=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN COALESCE(NULLIF(media.album, ''), excluded.album) ELSE excluded.album END,
    genre=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN COALESCE(NULLIF(media.genre, ''), excluded.genre) ELSE excluded.genre END,
    duration_sec=COALESCE(NULLIF(excluded.duration_sec, 0), media.duration_sec),
    size_bytes=excluded.size_bytes,
    language=excluded.language,
    tmdb_id=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_id ELSE COALESCE(NULLIF(excluded.tmdb_id, 0), media.tmdb_id) END,
    folder_type=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN COALESCE(NULLIF(media.folder_type, ''), excluded.folder_type) ELSE excluded.folder_type END,
    video_resolution=COALESCE(excluded.video_resolution, media.video_resolution),
    video_codec=COALESCE(excluded.video_codec, media.video_codec),
    audio_codec=COALESCE(excluded.audio_codec, media.audio_codec),
    audio_channels=COALESCE(NULLIF(excluded.audio_channels, 0), media.audio_channels),
    audio_tracks=COALESCE(excluded.audio_tracks, media.audio_tracks),
    subtitle_tracks=COALESCE(excluded.subtitle_tracks, media.subtitle_tracks),
    bit_rate=COALESCE(NULLIF(excluded.bit_rate, 0), media.bit_rate),
    aspect_ratio=COALESCE(excluded.aspect_ratio, media.aspect_ratio),
    frame_rate=COALESCE(NULLIF(excluded.frame_rate, 0.0), media.frame_rate),
    file_format=COALESCE(excluded.file_format, media.file_format),
    tmdb_title=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_title ELSE COALESCE(excluded.tmdb_title, media.tmdb_title) END,
    tmdb_title_original=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_title_original ELSE COALESCE(excluded.tmdb_title_original, media.tmdb_title_original) END,
    tmdb_year=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_year ELSE COALESCE(excluded.tmdb_year, media.tmdb_year) END,
    tmdb_overview=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_overview ELSE COALESCE(excluded.tmdb_overview, media.tmdb_overview) END,
    tmdb_genres=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_genres ELSE COALESCE(excluded.tmdb_genres, media.tmdb_genres) END,
    tmdb_rating=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_rating ELSE COALESCE(excluded.tmdb_rating, media.tmdb_rating) END,
    tmdb_country=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_country ELSE COALESCE(excluded.tmdb_country, media.tmdb_country) END,
    tmdb_director=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_director ELSE COALESCE(excluded.tmdb_director, media.tmdb_director) END,
    tmdb_cast=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_cast ELSE COALESCE(excluded.tmdb_cast, media.tmdb_cast) END,
    tmdb_collection_name=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_collection_name ELSE COALESCE(excluded.tmdb_collection_name, media.tmdb_collection_name) END,
    tmdb_vote_average=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_vote_average ELSE COALESCE(NULLIF(excluded.tmdb_vote_average, 0.0), media.tmdb_vote_average) END,
    tmdb_poster=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_poster ELSE COALESCE(excluded.tmdb_poster, media.tmdb_poster) END,
    tmdb_backdrop=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_backdrop ELSE COALESCE(excluded.tmdb_backdrop, media.tmdb_backdrop) END,
    tmdb_trailer=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.tmdb_trailer ELSE COALESCE(excluded.tmdb_trailer, media.tmdb_trailer) END,
    is_adult=CASE WHEN COALESCE(media.metadata_locked, 0) = 1 THEN media.is_adult ELSE COALESCE(?, media.is_adult) END
    ''', (
        rel_path, f, serie_name, folder_name, tipo_archivo,
        final_title, meta['artist'], meta['album'], meta['genre'],
        video_meta.get('duration_sec', 0) if video_meta else meta['duration'],
        stat.st_size, stat.st_mtime, lang,
        tmdb_id, folder_type,
        vm_resolution, vm_codec, vm_audio_codec, vm_audio_channels,
        vm_audio_tracks, vm_subtitle_tracks, vm_bit_rate, vm_aspect_ratio,
        vm_frame_rate, vm_file_format,
        nfo_data.get('tmdb_title'), nfo_data.get('tmdb_title_original'), nfo_data.get('tmdb_year'),
        nfo_data.get('tmdb_overview'), nfo_data.get('tmdb_genres'), nfo_rating,
        nfo_data.get('tmdb_country'), nfo_data.get('tmdb_director'), nfo_data.get('tmdb_cast'),
        nfo_data.get('tmdb_collection_name'), float(nfo_data.get('tmdb_vote_average') or 0.0),
        nfo_data.get('tmdb_poster'), nfo_data.get('tmdb_backdrop'), nfo_data.get('tmdb_trailer'),
        nfo_is_adult, nfo_is_adult,
    ))


def _relink_moved_files(c, missing_rows, new_paths):
    """
    Un archivo movido o renombrado fuera de Kraken aparece como "uno falta y otro es nuevo".
    Si la pareja es inequívoca (mismo tamaño y extensión, y mismo nombre o misma fecha) se conserva
    la ficha original con sus reproducciones, candado, favoritos y listas. Devuelve las rutas viejas resueltas.
    """
    if not missing_rows or not new_paths:
        return set()

    def _ext(p):
        return os.path.splitext(p)[1].lower()

    def _mtime(row):
        try:
            return float(row['date_added'] or 0)
        except (TypeError, ValueError):
            return 0.0  # fichas antiguas guardaron la fecha como texto

    new_by_key = {}
    for new_rel in new_paths:
        row = c.execute(
            "SELECT id, rel_path, filename, folder, full_folder, folder_type, language, size_bytes, date_added FROM media WHERE rel_path = ?",
            (new_rel,),
        ).fetchone()
        if row and int(row['size_bytes'] or 0) > 0:
            new_by_key.setdefault((_ext(new_rel), int(row['size_bytes'])), []).append(row)

    pairs = {}
    claims = {}
    for old in missing_rows:
        old_path = str(old['rel_path'])
        old_name = old_path.replace('\\', '/').rsplit('/', 1)[-1].lower()
        matches = [
            n for n in new_by_key.get((_ext(old_path), int(old['size_bytes'] or 0)), [])
            if str(n['filename'] or '').lower() == old_name
            or (_mtime(old) > 0 and abs(_mtime(n) - _mtime(old)) < 2.1)
        ]
        if len(matches) == 1:
            pairs[old_path] = matches[0]
            claims[matches[0]['id']] = claims.get(matches[0]['id'], 0) + 1

    playlist_cols = {r[1] for r in c.execute("PRAGMA table_info(playlist_items)").fetchall()}
    side_columns = [('playlist_items', col) for col in ('media_path', 'rel_path', 'track_path') if col in playlist_cols]
    side_columns += [('play_history', 'media_path'), ('play_history', 'track_path'),
                     ('user_favorites', 'media_path'), ('user_watchlist', 'media_path'), ('video_metadata', 'path')]

    relinked = set()
    for old_path, new in pairs.items():
        if claims[new['id']] != 1:
            continue
        new_path = new['rel_path']
        try:
            c.execute("SAVEPOINT relink")
            c.execute("PRAGMA defer_foreign_keys = ON")
            c.execute("DELETE FROM media WHERE id = ?", (new['id'],))
            c.execute(
                """UPDATE media SET rel_path = ?, filename = ?, folder = ?, full_folder = ?, language = ?, date_added = ?,
                       folder_type = CASE WHEN COALESCE(metadata_locked, 0) = 1 THEN folder_type ELSE ? END
                   WHERE rel_path = ?""",
                (new_path, new['filename'], new['folder'], new['full_folder'], new['language'], new['date_added'],
                 new['folder_type'], old_path),
            )
            for table, col in side_columns:
                try:
                    c.execute(f"UPDATE OR IGNORE {table} SET {col} = ? WHERE {col} = ?", (new_path, old_path))
                except sqlite3.OperationalError:
                    pass  # tabla o columna ausente en bases antiguas
            c.execute("RELEASE relink")
            relinked.add(old_path)
        except Exception as exc:
            c.execute("ROLLBACK TO relink")
            c.execute("RELEASE relink")
            print(f"⚠️ No se pudo conservar la ficha de {old_path}: {exc}")
    if relinked:
        print(f"🔀 {len(relinked)} archivos movidos fuera de Kraken conservaron su ficha.")
    return relinked


def index_downloaded_files(abs_paths):
    """Indexa archivos recién descargados directo en SQLite sin depender de RESCAN_LOCK/RESCAN_STATUS."""
    if not abs_paths:
        return 0
    valid_exts = {'mp3', 'm4a', 'wav', 'mp4', 'webm', 'mkv'}
    indexed = 0
    conn = None
    try:
        ensure_db_schema(force_check=True)
        conn = get_db()
        c = conn.cursor()
        base_abs = os.path.abspath(config.DOWNLOAD_FOLDER)
        for abs_path in abs_paths:
            if not abs_path or not os.path.isfile(abs_path):
                continue
            ext = os.path.splitext(abs_path)[1].lower().lstrip('.')
            if ext not in valid_exts:
                continue
            try:
                if os.path.commonpath([base_abs, os.path.abspath(abs_path)]) != base_abs:
                    continue
            except ValueError:
                continue
            try:
                _upsert_media_file(c, abs_path)
                indexed += 1
            except Exception as exc:
                print(f"⚠️ Error indexando descarga {abs_path}: {exc}")
        if indexed:
            conn.commit()
        return indexed
    except Exception as e:
        print(f"⚠️ Error en index_downloaded_files: {e}")
        return indexed
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def escanear_archivos_fisicos(finalize_status=True):
    """PASO 1 (DELTA): Lee disco y solo reprocesa archivos nuevos/modificados.

    Con finalize_status=False el estado queda activo ('cleaning') y quien llama debe
    marcarlo como terminado tras regenerar la biblioteca en memoria.
    """
    import state

    if not state.RESCAN_LOCK.acquire(blocking=False):
        print("⚠️ Escaneo físico omitido: ya hay un escaneo en curso")
        return []
    if state.RESCAN_STATUS.get("active"):
        state.RESCAN_LOCK.release()
        print(f"⚠️ Escaneo físico omitido: ya hay un proceso activo ({state.RESCAN_STATUS.get('stage')})")
        return []

    # Inicializar estado de escaneo (update in-place para no desincronizar referencias)
    start_ts = time.time()
    state.RESCAN_STATUS.clear()
    state.RESCAN_STATUS.update({
        "active": True,
        "stage": "counting",
        "total": 0,
        "processed": 0,
        "percent": 0,
        "current_file": "",
        "message": "Contando archivos...",
        "start_time": start_ts
    })

    print("📀 Iniciando escaneo físico de disco...")

    conn = None
    completed_ok = False
    try:
        # Guardia crítica anti-borrado: nunca escanear/purgar si el disco externo USB/NAS está desmontado o inaccesible
        if config.is_unmounted_external_root(config.DOWNLOAD_FOLDER) or not os.path.isdir(config.DOWNLOAD_FOLDER):
            print(f"⚠️ [SAFETY] Escaneo abortado: carpeta multimedia no montada o inaccesible ({config.DOWNLOAD_FOLDER})")
            state.RESCAN_STATUS["message"] = "No se encuentra el disco de la biblioteca. Conéctalo e inténtalo otra vez; no se borró nada."
            return []

        ensure_db_schema(force_check=True)
        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT rel_path, size_bytes, date_added, genre, video_resolution, audio_codec, tmdb_id, folder_type, bit_rate, tmdb_title, tmdb_poster, COALESCE(metadata_locked, 0) AS metadata_locked FROM media")
        existing_rows = {row['rel_path']: row for row in c.fetchall()}
        from services.genre_engine import is_junk_genre
        existing_genres = {
            rel_path: row['genre']
            for rel_path, row in existing_rows.items()
            if not is_junk_genre(row['genre'])
        }

        scanned_paths = set()
        unchanged_count = 0
        upserted_count = 0
        walk_errors = []

        def _on_walk_error(err):
            walk_errors.append(str(err))

        # Contar archivos totales primero
        total_files = 0
        for root, dirs, files in os.walk(config.DOWNLOAD_FOLDER, onerror=_on_walk_error):
            dirs[:] = [d for d in dirs if d.lower() != 'thumbnails' and not utils.is_ignored_os_entry(d)]
            if 'thumbnails' in root.lower().split(os.sep):
                continue
            for f in files:
                if utils.is_ignored_os_entry(f) or is_theme_song(f, root):
                    continue
                ext = f.split('.')[-1].lower()
                if ext in ['mp3', 'm4a', 'wav', 'mp4', 'webm', 'mkv']:
                    total_files += 1
                    if total_files % 100 == 0:
                        state.RESCAN_STATUS["total"] = total_files
                        state.RESCAN_STATUS["message"] = f"Contando archivos... ({total_files} encontrados)"

        state.RESCAN_STATUS["total"] = total_files
        state.RESCAN_STATUS["stage"] = "scanning"
        state.RESCAN_STATUS["message"] = f"Escaneando 0/{total_files} archivos..."

        processed = 0
        batch_size = 100  # Commit cada 100 archivos
        batch_count = 0
        last_progress_ts = 0.0

        for root, dirs, files in os.walk(config.DOWNLOAD_FOLDER, onerror=_on_walk_error):
            dirs[:] = [d for d in dirs if d.lower() != 'thumbnails' and not utils.is_ignored_os_entry(d)]
            if 'thumbnails' in root.lower().split(os.sep):
                continue

            folder_name = os.path.relpath(root, config.DOWNLOAD_FOLDER).replace('\\', '/')
            serie_name = "Raíz" if folder_name == '.' else get_smart_folder_name(root)

            for f in files:
                if utils.is_ignored_os_entry(f) or is_theme_song(f, root):
                    continue
                ext = f.split('.')[-1].lower()
                if ext not in ['mp3', 'm4a', 'wav', 'mp4', 'webm', 'mkv']:
                    continue

                processed += 1

                # Actualizar progreso en primer/último archivo, cada video (ffprobe es más lento) o cada >=0.25s
                now_ts = time.time()
                is_video_ext = ext in ['mp4', 'webm', 'mkv']
                if processed == 1 or processed == total_files or is_video_ext or (now_ts - last_progress_ts) >= 0.25:
                    percent = int((processed / total_files) * 100) if total_files > 0 else 0
                    state.RESCAN_STATUS["processed"] = processed
                    state.RESCAN_STATUS["percent"] = percent
                    state.RESCAN_STATUS["current_file"] = f
                    state.RESCAN_STATUS["message"] = f"{processed}/{total_files} ({percent}%) · {f[:45]}"
                    last_progress_ts = now_ts

                path = os.path.join(root, f)
                rel_path = os.path.relpath(path, config.DOWNLOAD_FOLDER).replace('\\', '/')
                scanned_paths.add(rel_path)

                try:
                    stat = os.stat(path)
                    existing = existing_rows.get(rel_path)

                    # Helper seguro para sqlite3.Row: retorna None si columna no existe
                    def _safe_get(row, key, default=None):
                        try:
                            return row[key]
                        except (KeyError, IndexError):
                            return default

                    # Delta skip: si tamaño y mtime no cambiaron, no reprocesar
                    # EXCEPCIÓN: Si es video y le faltan columnas de metadata, re-procesar completo
                    if existing:
                        same_size = int(_safe_get(existing, 'size_bytes', 0) or 0) == int(stat.st_size)
                        previous_mtime = float(_safe_get(existing, 'date_added', 0) or 0)
                        same_mtime = abs(previous_mtime - float(stat.st_mtime)) < 0.0001
                        if same_size and same_mtime:
                            ext_lower = ext.lower()
                            if ext_lower in ['mp4', 'webm', 'mkv']:
                                # v4.92: Re-escanear si faltan columnas de metadata técnica o tmdb_id en ruta
                                has_path_tmdb = bool(extract_tmdb_id_from_path(rel_path))
                                missing_tmdb = has_path_tmdb and not _safe_get(existing, 'tmdb_id')
                                if not _safe_get(existing, 'video_resolution') or missing_tmdb:
                                    # Necesita metadata nueva → NO hacer skip, caer al procesamiento
                                    pass
                                else:
                                    # Ya tiene metadata técnica completa → corregir folder_type ligero si cambió la detección (sin re-ejecutar ffprobe)
                                    expected_ft = detect_folder_type(rel_path)
                                    if not _safe_get(existing, 'metadata_locked') and (_safe_get(existing, 'folder_type') or '') != expected_ft:
                                        try:
                                            c.execute(
                                                "UPDATE media SET folder_type = ? WHERE rel_path = ? AND COALESCE(metadata_locked, 0) = 0",
                                                (expected_ft, rel_path),
                                            )
                                            batch_count += 1
                                        except Exception:
                                            pass
                                    # Revisar NFO/arte local ligero si falta título/póster y no está bloqueado
                                    if not _safe_get(existing, 'metadata_locked') and (not _safe_get(existing, 'tmdb_title') or not _safe_get(existing, 'tmdb_poster')):
                                        try:
                                            from services.nfo_reader import parse_video_nfo_and_artwork
                                            nfo_data = parse_video_nfo_and_artwork(path, config.THUMBNAILS_FOLDER) or {}
                                            if nfo_data:
                                                nfo_rating = nfo_data.get('tmdb_rating') or None
                                                adult_ratings = set(getattr(config, 'ADULT_RATINGS', ['18', '18+']) or ['18', '18+'])
                                                nfo_is_adult = 1 if (nfo_rating and (nfo_rating in adult_ratings or nfo_rating.upper() in ('18', '18+', 'R18+', 'NC-17'))) else None
                                                c.execute('''
                                                    UPDATE media SET
                                                        tmdb_id = COALESCE(NULLIF(?, 0), tmdb_id),
                                                        tmdb_title = COALESCE(?, tmdb_title),
                                                        tmdb_title_original = COALESCE(?, tmdb_title_original),
                                                        tmdb_year = COALESCE(?, tmdb_year),
                                                        tmdb_overview = COALESCE(?, tmdb_overview),
                                                        tmdb_genres = COALESCE(?, tmdb_genres),
                                                        tmdb_rating = COALESCE(?, tmdb_rating),
                                                        tmdb_country = COALESCE(?, tmdb_country),
                                                        tmdb_director = COALESCE(?, tmdb_director),
                                                        tmdb_cast = COALESCE(?, tmdb_cast),
                                                        tmdb_collection_name = COALESCE(?, tmdb_collection_name),
                                                        tmdb_vote_average = COALESCE(NULLIF(?, 0.0), tmdb_vote_average),
                                                        tmdb_poster = COALESCE(?, tmdb_poster),
                                                        tmdb_backdrop = COALESCE(?, tmdb_backdrop),
                                                        tmdb_trailer = COALESCE(?, tmdb_trailer),
                                                        is_adult = COALESCE(?, is_adult)
                                                    WHERE rel_path = ? AND COALESCE(metadata_locked, 0) = 0
                                                ''', (
                                                    nfo_data.get('tmdb_id'),
                                                    nfo_data.get('tmdb_title'), nfo_data.get('tmdb_title_original'),
                                                    nfo_data.get('tmdb_year'), nfo_data.get('tmdb_overview'),
                                                    nfo_data.get('tmdb_genres'), nfo_rating,
                                                    nfo_data.get('tmdb_country'), nfo_data.get('tmdb_director'),
                                                    nfo_data.get('tmdb_cast'), nfo_data.get('tmdb_collection_name'),
                                                    float(nfo_data.get('tmdb_vote_average') or 0.0),
                                                    nfo_data.get('tmdb_poster'), nfo_data.get('tmdb_backdrop'),
                                                    nfo_data.get('tmdb_trailer'), nfo_is_adult, rel_path,
                                                ))
                                                batch_count += 1
                                        except Exception:
                                            pass
                                    unchanged_count += 1
                                    continue
                            else:
                                # No es video → saltar solo si ya tiene bitrate guardado
                                if int(_safe_get(existing, 'bit_rate', 0) or 0) > 0:
                                    unchanged_count += 1
                                    continue

                    _upsert_media_file(c, path, existing_genres=existing_genres, stat=stat)
                    upserted_count += 1
                    batch_count += 1

                    # Commit en lotes para mejor rendimiento
                    if batch_count >= batch_size:
                        conn.commit()
                        batch_count = 0

                except Exception as e:
                    print("Error indexando archivo:", rel_path, e)

        # Commit final de lotes pendientes
        if batch_count > 0:
            conn.commit()

        # Eliminar de la base de datos los archivos que ya no existen en disco
        # PROTECCIÓN ANTI-WIPE: si el disco externo se desconectó, hubo errores de lectura E/S,
        # o devolvió 0 archivos sobre una DB con >=20 registros, jamás borrar filas existentes.
        state.RESCAN_STATUS["stage"] = "cleaning"
        state.RESCAN_STATUS["current_file"] = ""
        state.RESCAN_STATUS["message"] = "Limpiando archivos inexistentes..."

        deleted_count = 0
        disk_unhealthy = (
            bool(walk_errors)
            or config.is_unmounted_external_root(config.DOWNLOAD_FOLDER)
            or not os.path.isdir(config.DOWNLOAD_FOLDER)
            or (len(existing_rows) >= 20 and len(scanned_paths) == 0)
        )
        if disk_unhealthy:
            print(
                f"⚠️ [SAFETY] Se omitió el borrado de registros ausentes "
                f"(walk_errors={len(walk_errors)}, scanned={len(scanned_paths)}, db={len(existing_rows)})."
            )
        else:
            missing = [
                dp for dp in existing_rows.keys()
                if dp not in scanned_paths and str(dp).replace('\\', '/') not in scanned_paths
            ]
            relinked = _relink_moved_files(
                c, [existing_rows[dp] for dp in missing], [p for p in scanned_paths if p not in existing_rows]
            )
            for dp in missing:
                if dp in relinked:
                    continue
                c.execute("DELETE FROM media WHERE rel_path = ?", (dp,))
                deleted_count += 1

        conn.commit()
        conn.close()
        conn = None

        # Finalizar estado
        elapsed = time.time() - start_ts
        summary_msg = (
            f"Completado en {elapsed:.1f}s · {len(scanned_paths)} archivos ({upserted_count} nuevos/actualizados)"
        )
        state.RESCAN_STATUS["processed"] = processed
        state.RESCAN_STATUS["current_file"] = ""
        state.RESCAN_STATUS["last_summary"] = summary_msg
        if finalize_status:
            state.RESCAN_STATUS["active"] = False
            state.RESCAN_STATUS["stage"] = "done"
            state.RESCAN_STATUS["percent"] = 100
            state.RESCAN_STATUS["message"] = summary_msg
        else:
            state.RESCAN_STATUS["active"] = True
            state.RESCAN_STATUS["stage"] = "cleaning"
            state.RESCAN_STATUS["percent"] = 99
            state.RESCAN_STATUS["message"] = "Actualizando índice en memoria..."
        completed_ok = True

        print(
            f"✅ Escaneo físico terminado. "
            f"{len(scanned_paths)} encontrados | "
            f"{upserted_count} actualizados | "
            f"{unchanged_count} sin cambios | "
            f"{deleted_count} eliminados."
        )
        return []
    except Exception as e:
        print(f"❌ Error crítico en escaneo físico: {e}")
        state.RESCAN_STATUS["active"] = False
        state.RESCAN_STATUS["stage"] = "error"
        state.RESCAN_STATUS["current_file"] = ""
        state.RESCAN_STATUS["message"] = f"Error en escaneo: {e}"
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        if not completed_ok and state.RESCAN_STATUS.get("active"):
            state.RESCAN_STATUS["active"] = False
            state.RESCAN_STATUS["stage"] = "error"
            state.RESCAN_STATUS["current_file"] = ""
        try:
            state.RESCAN_LOCK.release()
        except RuntimeError:
            pass


def _safe_num(val, default=0.0):
    """Convierte valores numéricos opcionales (None, '', etc.) a float de forma segura."""
    if val is None or val == '':
        return float(default)
    try:
        return float(val)
    except (TypeError, ValueError):
        return float(default)


def recalcular_mixes(files):
    """Regenera los mixes inteligentes basados en la biblioteca actual, historial y análisis Librosa (BPM/Energía)."""
    audio_only = [f for f in files if f.get('type') == 'audio']
    
    if not audio_only:
        return []
    
    smart_mixes = []
    now_ts = time.time()

    # 1. Para Ti Hoy (Recomendaciones basadas en artistas/géneros más escuchados y pistas afines aún poco exploradas)
    top_played = sorted([f for f in audio_only if _safe_num(f.get('play_count')) > 0],
                        key=lambda x: (_safe_num(x.get('play_count')), _safe_num(x.get('last_played'))), reverse=True)
    if top_played:
        fav_artists = {(f.get('artist') or '').strip().lower() for f in top_played[:25]
                       if (f.get('artist') or '').strip().lower() not in ('desconocido', 'unknown', '')}
        fav_genres = {(f.get('genre') or '').strip().lower() for f in top_played[:25]
                      if (f.get('genre') or '').strip().lower() not in ('otros', 'unknown', 'desconocido', '')}
        discover_candidates = [
            f for f in audio_only
            if _safe_num(f.get('play_count')) <= 2 and (
                ((f.get('artist') or '').strip().lower() in fav_artists) or
                ((f.get('genre') or '').strip().lower() in fav_genres)
            )
        ]
        if len(discover_candidates) >= 10:
            random.shuffle(discover_candidates)
            discover_mix = (discover_candidates[:35] + random.sample(top_played[:min(len(top_played), 30)], min(15, len(top_played))))[:50]
            random.shuffle(discover_mix)
            smart_mixes.append({
                'id': 'smart_discover',
                'name': 'Para Ti Hoy',
                'icon': 'fa-wand-magic-sparkles',
                'color': 'text-pink-400',
                'files': [x['path'] for x in discover_mix],
                'cover': discover_mix[0]['path']
            })

    # 2. Top 50 Más Escuchadas
    top = top_played[:50]
    if top:
        smart_mixes.append({
            'id': 'smart_top50',
            'name': 'Top 50 Más Escuchadas',
            'icon': 'fa-fire',
            'color': 'text-orange-500',
            'files': [x['path'] for x in top],
            'cover': top[0]['path']
        })

    # 3. Alta Energía & Ritmo (Librosa BPM >= 118 o Energy >= 55 + respaldo por géneros intensos)
    high_energy_genres = {'rock', 'metal', 'electronic', 'electrónica', 'dance', 'edm', 'hip-hop', 'rap', 'pop', 'punk', 'industrial', 'synthwave'}
    upbeat = [
        f for f in audio_only
        if (_safe_num(f.get('bpm')) >= 118 and _safe_num(f.get('energy')) >= 40)
        or (_safe_num(f.get('energy')) >= 60)
        or (_safe_num(f.get('bpm')) == 0 and any(g in (f.get('genre') or '').lower() for g in high_energy_genres))
    ]
    if len(upbeat) >= 10:
        upbeat_analyzed = [f for f in upbeat if _safe_num(f.get('bpm')) > 0]
        upbeat_fallback = [f for f in upbeat if _safe_num(f.get('bpm')) == 0]
        random.shuffle(upbeat_analyzed)
        random.shuffle(upbeat_fallback)
        upbeat_sel = (upbeat_analyzed + upbeat_fallback)[:50]
        smart_mixes.append({
            'id': 'smart_energy',
            'name': 'Alta Energía & Ritmo',
            'icon': 'fa-bolt',
            'color': 'text-amber-400',
            'files': [x['path'] for x in upbeat_sel],
            'cover': upbeat_sel[0]['path']
        })

    # 4. Chill & Noche (Librosa BPM 60-108 y energía suave + respaldo acústico/ambient/ost)
    chill_genres = {'ambient', 'chill', 'acoustic', 'jazz', 'classical', 'clásica', 'lo-fi', 'lofi', 'soundtrack', 'ost', 'soul', 'r&b', 'indie', 'folk'}
    chill = [
        f for f in audio_only
        if (0 < _safe_num(f.get('bpm')) <= 108 and 0 < _safe_num(f.get('energy')) <= 55)
        or (_safe_num(f.get('bpm')) == 0 and any(g in (f.get('genre') or '').lower() for g in chill_genres))
    ]
    if len(chill) >= 10:
        chill_analyzed = [f for f in chill if _safe_num(f.get('bpm')) > 0]
        chill_fallback = [f for f in chill if _safe_num(f.get('bpm')) == 0]
        random.shuffle(chill_analyzed)
        random.shuffle(chill_fallback)
        chill_sel = (chill_analyzed + chill_fallback)[:50]
        smart_mixes.append({
            'id': 'smart_chill',
            'name': 'Chill & Noche',
            'icon': 'fa-moon',
            'color': 'text-indigo-400',
            'files': [x['path'] for x in chill_sel],
            'cover': chill_sel[0]['path']
        })
    
    # 5. Joyas Olvidadas (canciones con play_count >= 2 o favoritas rating >= 1, no escuchadas en 21 días)
    three_weeks_ago = now_ts - (21 * 86400)
    gems = [
        f for f in audio_only
        if (_safe_num(f.get('rating')) >= 1 or _safe_num(f.get('play_count')) >= 2)
        and (_safe_num(f.get('last_played')) < three_weeks_ago)
    ]
    if not gems:
        two_weeks_ago = now_ts - (14 * 86400)
        gems = [
            f for f in audio_only
            if _safe_num(f.get('play_count')) >= 1 and _safe_num(f.get('last_played')) < two_weeks_ago
        ]
    if gems:
        random.shuffle(gems)
        smart_mixes.append({
            'id': 'smart_gems',
            'name': 'Joyas Olvidadas',
            'icon': 'fa-gem',
            'color': 'text-purple-400',
            'files': [x['path'] for x in gems[:50]],
            'cover': gems[0]['path']
        })
    
    # 6. Radar de Novedades (últimos 14 días o las 50 más recientes agregadas)
    two_weeks_ago = now_ts - (14 * 86400)
    new_f = sorted([f for f in audio_only if _safe_num(f.get('date')) > two_weeks_ago],
                   key=lambda x: _safe_num(x.get('date')), reverse=True)[:50]
    if not new_f:
        new_f = sorted(audio_only, key=lambda x: _safe_num(x.get('date')), reverse=True)[:50]
    if new_f:
        smart_mixes.append({
            'id': 'smart_new',
            'name': 'Radar de Novedades',
            'icon': 'fa-rss',
            'color': 'text-emerald-400',
            'files': [x['path'] for x in new_f],
            'cover': new_f[0]['path']
        })
    
    # 7. Radio Kraken (aleatorio)
    rnd = list(audio_only)
    random.shuffle(rnd)
    rnd = rnd[:50]
    
    smart_mixes.append({
        'id': 'smart_shuffle',
        'name': 'Radio Kraken',
        'icon': 'fa-broadcast-tower',
        'color': 'text-cyan-400',
        'files': [x['path'] for x in rnd],
        'cover': rnd[0]['path'] if rnd else ''
    })
    
    state.MIXES_CACHE = smart_mixes
    return smart_mixes

def generar_biblioteca_viva(owner_email='public'):
    """Fetches all indexed items from SQLite to serve to the client."""
    print("📚 Cargando biblioteca viva desde la base de datos SQLite...")
    conn = get_db()
    c = conn.cursor()
    
    # Obtenemos TODOS los archivos y sus estadísticas de SQLite
    c.execute('''
        SELECT id, rel_path, filename, folder, full_folder, media_type,
               title, artist, album, genre, duration_sec, size_bytes, date_added,
               rating, play_count, last_played, language, folder_type, tmdb_id,
               tmdb_title, tmdb_year, tmdb_overview, tmdb_genres, tmdb_poster, tmdb_rating, is_adult, is_hidden,
               bpm, energy,
               video_resolution, video_codec, audio_codec, audio_channels, audio_tracks, subtitle_tracks,
               bit_rate, file_format,
               tmdb_collection_id, tmdb_collection_name, tmdb_collection_poster,
               tmdb_director, tmdb_cast, tmdb_studio, tmdb_keywords, tmdb_vote_average, tmdb_country, tmdb_backdrop,
               tmdb_title_original, tmdb_title_en, tmdb_alt_titles, tmdb_tagline,
               COALESCE(metadata_locked, 0) AS metadata_locked, tmdb_trailer
        FROM media
        ORDER BY folder, title
    ''')
    rows = c.fetchall()

    # Mapa de favoritos por usuario (con respaldo al rating global legacy si no existe override del usuario)
    fav_map = {}
    try:
        target_fav_user = (owner_email or 'public').strip().lower()
        c.execute(
            "SELECT media_path, is_favorite FROM user_favorites WHERE LOWER(user_email) = ?",
            (target_fav_user,),
        )
        for fr in c.fetchall():
            norm_fp = (fr['media_path'] or '').replace('\\', '/')
            if norm_fp:
                fav_map[norm_fp] = 1 if int(fr['is_favorite'] or 0) == 1 else 0
    except Exception:
        pass

    # Watchlist ("Por ver") por usuario
    watchlist_keys = set()
    try:
        target_wl_user = (owner_email if (owner_email and owner_email != 'public') else 'anonymous').strip().lower()
        c.execute(
            "SELECT item_key, media_path FROM user_watchlist WHERE LOWER(user_email) = ?",
            (target_wl_user,),
        )
        for wr in c.fetchall():
            for raw_k in (wr['item_key'], wr['media_path']):
                norm_k = str(raw_k or '').replace('\\', '/').strip().rstrip('/')
                if norm_k:
                    watchlist_keys.add(norm_k)
    except Exception:
        pass

    # Progreso de visualización para filtros Sin Ver / En progreso / Vistas
    progress_map = {}
    try:
        target_progress_user = owner_email if (owner_email and owner_email != 'public') else 'anonymous'
        c.execute(
            "SELECT media_id, progress_seconds, duration_seconds, is_finished, last_watched FROM user_progress WHERE user_email = ?",
            (target_progress_user,),
        )
        for pr in c.fetchall():
            progress_map[pr['media_id']] = pr
    except Exception:
        pass
    
    # Obtenemos playlist information map: { rel_path: [pl_name1, pl_name2] }
    try:
        c.execute('''
            SELECT p.name AS playlist_name, pi.rel_path
            FROM playlists p
            LEFT JOIN playlist_items pi ON pi.playlist_id = p.id
            WHERE p.owner_email = ?
            ORDER BY p.name, pi.position
        ''', (owner_email,))
    except Exception:
        # Fresh/older databases used media_path; expose the same API shape.
        c.execute('''
            SELECT p.name AS playlist_name, pi.media_path AS rel_path
            FROM playlists p
            LEFT JOIN playlist_items pi ON pi.playlist_id = p.id
            WHERE p.owner_email = ?
            ORDER BY p.name, pi.position
        ''', (owner_email,))
    playlist_rows = c.fetchall()

    # Duplicate metadata is advisory and only affects the visual badge.
    c.execute('''
        SELECT media_id, MIN(kind) AS duplicate_kind, MAX(confidence) AS duplicate_confidence
        FROM duplicate_candidates
        WHERE decision IS NULL
        GROUP BY media_id
    ''')
    duplicate_rows = c.fetchall()
    duplicate_map = {r['media_id']: r for r in duplicate_rows}
    
    # Obtenemos la información raw de playlists para mandarla al cliente como formato clásico json
    playlists_dict = {}

    conn.close()
    
    playlist_map = {}
    for r in playlist_rows:
        playlist_name = r['playlist_name']
        rel_path = r['rel_path']

        if playlist_name not in playlists_dict:
            playlists_dict[playlist_name] = []

        if not rel_path:
            continue

        playlists_dict[playlist_name].append(rel_path)
        if rel_path not in playlist_map:
            playlist_map[rel_path] = []
        playlist_map[rel_path].append(playlist_name)

    artist_tree = {}
    genre_set = set()
    folders = set()
    total_size = 0
    final_files = []

    for row in rows:
        # Hidden files remain indexed for recovery and duplicate review, but are
        # not exposed in the normal library views.
        if row['is_hidden']:
            continue
        if utils.is_ignored_os_entry(row['filename']) or utils.is_ignored_os_path(row['rel_path']):
            continue
        # Reconstruir el diccionario que el cliente espera
        is_video = (row['media_type'] == 'video')
        display_title = row['title']
        if is_video and (not display_title or re.match(r"^(?:ingles|latino|castellano|español|dual|subs?)[\]\)]*$", str(display_title).strip(), re.I)):
            base = os.path.splitext(row['filename'] or os.path.basename(row['rel_path'] or ''))[0]
            cleaned = re.sub(r"\[.*?\]|\(.*?\)", "", base).strip()
            cleaned = re.sub(r"\b(?:720p|1080p|2160p|4k|x264|x265|hevc|web-dl|webrip|bluray|nf|amzn)\b", "", cleaned, flags=re.I).strip()
            cleaned = re.sub(r"(\w)_(\w)", r"\1'\2", cleaned)
            cleaned = re.sub(r"_(\d+)", r"'\1", cleaned)
            cleaned = re.sub(r"\s+", " ", cleaned).strip(" -_")
            display_title = cleaned or base
        norm_rel_path = (row['rel_path'] or '').replace('\\', '/')
        rating_val = fav_map[norm_rel_path] if norm_rel_path in fav_map else (row['rating'] or 0)
        f = {
            'id': row['id'],
            'path': norm_rel_path,
            'filename': row['filename'],
            'folder': row['folder'],
            'full_folder': (row['full_folder'] or '').replace('\\', '/'),
            'type': row['media_type'],
            'title': display_title,
            'artist': row['artist'],
            'album': row['album'],
            'genre': row['tmdb_genres'] if is_video and row['tmdb_genres'] else row['genre'],
            'duration_sec': row['duration_sec'] or 0,
            'size_bytes': row['size_bytes'] or 0,
            'date': row['date_added'] or 0,
            'rating': rating_val,
            'play_count': row['play_count'] or 0,
            'last_played': row['last_played'] or 0,
            'language': row['language'] or '',
        }
        if is_video:
            f['folder_type'] = row['folder_type']
            for col in (
                'tmdb_id', 'tmdb_title', 'tmdb_year', 'tmdb_overview', 'tmdb_genres',
                'tmdb_poster', 'tmdb_rating', 'is_adult', 'video_resolution', 'video_codec',
                'audio_codec', 'audio_channels', 'audio_tracks', 'subtitle_tracks',
                'tmdb_collection_id', 'tmdb_collection_name', 'tmdb_collection_poster',
                'tmdb_director', 'tmdb_cast', 'tmdb_studio', 'tmdb_keywords',
                'tmdb_vote_average', 'tmdb_country', 'tmdb_backdrop',
                'tmdb_title_original', 'tmdb_title_en', 'tmdb_alt_titles', 'tmdb_tagline',
                'metadata_locked', 'tmdb_trailer'
            ):
                try:
                    val = row[col]
                    if val is not None and val != '':
                        f[col] = val
                except (KeyError, IndexError):
                    pass
            f['metadata_locked'] = bool(f.get('metadata_locked'))
            norm_clean = norm_rel_path.rstrip('/')
            norm_parts = [p for p in norm_clean.split('/') if p]
            in_wl = norm_clean in watchlist_keys
            if not in_wl and len(norm_parts) >= 3:
                show_root = '/'.join(norm_parts[:3])
                in_wl = show_root in watchlist_keys or (show_root + '/') in watchlist_keys
            f['in_watchlist'] = in_wl
            prog = progress_map.get(row['id'])
            if prog:
                f['progress_seconds'] = prog['progress_seconds'] or 0
                f['duration_seconds'] = prog['duration_seconds'] or f.get('duration_sec', 0)
                f['is_finished'] = bool(prog['is_finished'])
                f['last_watched'] = float(prog['last_watched'] or 0)
        else:
            f['bpm'] = round(float(row['bpm'] or 0.0), 1)
            f['energy'] = round(float(row['energy'] or 0.0), 1)
            br = int(row['bit_rate'] or 0)
            ext_fmt = os.path.splitext(row['filename'] or row['rel_path'] or '')[1].lower().lstrip('.')
            f['bit_rate'] = br
            f['bitrate_kbps'] = int(round(br / 1000)) if br > 0 else 0
            f['audio_codec'] = row['audio_codec'] or ext_fmt or ''
            f['file_format'] = row['file_format'] or ext_fmt or ''
        duplicate = duplicate_map.get(row['id'])
        if duplicate:
            f['duplicate_kind'] = duplicate['duplicate_kind']
            f['duplicate_confidence'] = duplicate['duplicate_confidence']
        
        rel_path = f['path']
        f['playlists'] = playlist_map.get(rel_path, [])
        f['size'] = f"{f['size_bytes']/(1024*1024):.1f} MB"
        f['duration'] = utils.format_duration(f['duration_sec'])
        
        if f['type'] == 'audio':
            art = f['artist']; alb = f['album'] or "Sencillos"
            if art not in artist_tree: artist_tree[art] = set()
            artist_tree[art].add(alb)
            
            # Crear campo separado para mixes (con idioma) sin tocar el género visible
            LANG_LABELS = {
                'es': 'Español', 'pt': 'Español', 'it': 'Español',
                'en': 'Inglés',
                'world': 'World',
                'ja': 'Japonés', 'ko': 'Coreano',
                'fr': 'Francés', 'de': 'Alemán'
            }
            lang_label = LANG_LABELS.get(f['language'])
            
            if f['genre'] and f['genre'] not in ['Otros', 'Unknown', ''] and lang_label:
                f['genre_lang'] = f"{f['genre']} ({lang_label})"
            else:
                f['genre_lang'] = f['genre']
            
        if f['genre']: genre_set.add(f['genre'])
        if f['full_folder'] != '.': folders.add(f['full_folder'])
        total_size += f['size_bytes']
        final_files.append(f)

    # El ordenamiento ya se hace por base de datos, pero aseguramos la estructura
    final_artist_tree = {k: sorted(list(v)) for k, v in artist_tree.items()}

    if not state.MIXES_CACHE:
        recalcular_mixes(final_files)
        
    return {
        "files": final_files, 
        "folders": sorted(list(folders)), 
        "artist_tree": final_artist_tree, 
        "genres": sorted(list(genre_set)), 
        "playlists": playlists_dict, 
        "smart_mixes": state.MIXES_CACHE,
        "total_size": f"{total_size/(1024*1024*1024):.2f} GB"
    }

_AUDIO_BACKFILL_LOCK = threading.Lock()


def backfill_audio_bitrates_async():
    """Rellena en segundo plano bit_rate, codec, canales y formato para audios antiguos sin esos datos."""
    if not _AUDIO_BACKFILL_LOCK.acquire(blocking=False):
        return 0
    updated_total = 0
    conn = None
    try:
        conn = get_db()
        c = conn.cursor()
        rows = c.execute(
            "SELECT id, rel_path FROM media WHERE media_type = 'audio' AND COALESCE(bit_rate, 0) <= 0"
        ).fetchall()
        if not rows:
            return 0

        batch = 0
        for row in rows:
            rel_p = (row['rel_path'] or '').replace('\\', '/').lstrip('/')
            if not rel_p or utils.is_ignored_os_path(rel_p):
                continue
            full_path = os.path.join(config.DOWNLOAD_FOLDER, *rel_p.split('/'))
            if not os.path.isfile(full_path):
                continue
            tech = extract_audio_tech_info(full_path)
            if tech.get('bit_rate', 0) > 0:
                c.execute(
                    "UPDATE media SET bit_rate = ?, audio_codec = ?, audio_channels = ?, file_format = ? WHERE id = ?",
                    (
                        tech['bit_rate'],
                        tech['audio_codec'],
                        tech['audio_channels'],
                        tech['file_format'],
                        row['id'],
                    )
                )
                updated_total += 1
                batch += 1
                if batch >= 100:
                    conn.commit()
                    batch = 0

        if batch > 0:
            conn.commit()

        if updated_total > 0:
            state.BIB_CACHE = None
            try:
                from routes.api import _clear_library_caches
                _clear_library_caches()
            except Exception:
                pass
            print(f"🎧 Bitrate actualizado en {updated_total} pista(s) de audio.")
        return updated_total
    except Exception as e:
        print(f"⚠️ Warning en backfill de bitrate de audio: {e}")
        return updated_total
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        try:
            _AUDIO_BACKFILL_LOCK.release()
        except RuntimeError:
            pass


def clean_playlists():
    # Playlists are now cleaned dynamically as part of the SQLite constraints,
    # or not strictly cleaned but normalized. This is effectively done in `init_db` now.
    pass

def ensure_media_folders():
    for folder in [config.DOWNLOAD_FOLDER, config.THUMBNAILS_FOLDER, config.TEMP_FOLDER]:
        if not os.path.exists(folder):
            os.makedirs(folder)
            
    for f in [config.HISTORY_FILE, config.RATINGS_FILE, config.PLAYLISTS_FILE, config.STATS_FILE]:
        if not os.path.exists(f):
            with open(f, 'w', encoding='utf-8') as outfile: json.dump({}, outfile)
    clean_playlists()
