import sqlite3
import os
import sys
import json
import time
import threading
from pathlib import Path
import config

USERS_VAULT_PATH = os.path.join(config.app_data_dir, 'users_vault.json')
_VAULT_LOCK = threading.RLock()
_INIT_DB_LOCK = threading.RLock()
_ENSURING_SCHEMA = threading.local()
_WAL_CONFIGURED_PATHS = set()
_REATTACH_LOCK = threading.Lock()
_LAST_REATTACH_CHECK = 0.0

# Ensure download folder exists; fallback DB to app_data_dir if media drive is read-only or unmounted
_db_writable = False
if not config.is_unmounted_external_root(config.DOWNLOAD_FOLDER):
    try:
        os.makedirs(config.DOWNLOAD_FOLDER, exist_ok=True)
        _db_writable = config.is_dir_writable(config.DOWNLOAD_FOLDER)
    except OSError:
        _db_writable = False

if _db_writable:
    DB_PATH = os.path.join(config.DOWNLOAD_FOLDER, 'kraken.db')
else:
    os.makedirs(config.app_data_dir, exist_ok=True)
    DB_PATH = os.path.join(config.app_data_dir, 'kraken.db')
    print(f"⚠️ Carpeta multimedia no disponible o en solo lectura ({config.DOWNLOAD_FOLDER}). Usando DB local en: {DB_PATH}")


def _schema_is_ready(conn):
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='media' LIMIT 1"
        ).fetchone()
        return row is not None
    except Exception:
        return False


def _try_recover_displaced_db(target_db_path):
    """If kraken.db was accidentally dragged into a subfolder of DOWNLOAD_FOLDER, move it back."""
    try:
        base_dir = getattr(config, 'DOWNLOAD_FOLDER', None)
        if not base_dir or not os.path.isdir(base_dir):
            return False
        target_abs = os.path.abspath(target_db_path)
        base_abs = os.path.abspath(base_dir)
        candidates = []
        for root, dirs, files in os.walk(base_abs):
            rel = os.path.relpath(root, base_abs)
            depth = 0 if rel == '.' else len(Path(rel).parts)
            if depth >= 3:
                dirs[:] = []
            else:
                dirs[:] = [
                    d for d in dirs
                    if d.lower() != 'thumbnails' and not d.startswith('.')
                ]
            if 'kraken.db' in files:
                cand_abs = os.path.abspath(os.path.join(root, 'kraken.db'))
                if cand_abs == target_abs:
                    continue
                try:
                    sz = os.path.getsize(cand_abs)
                    mtime = os.path.getmtime(cand_abs)
                except OSError:
                    continue
                if sz <= 16384:
                    continue
                c_conn = None
                try:
                    c_conn = sqlite3.connect(cand_abs, timeout=5.0)
                    if _schema_is_ready(c_conn):
                        candidates.append((mtime, sz, cand_abs))
                except Exception:
                    pass
                finally:
                    if c_conn is not None:
                        try:
                            c_conn.close()
                        except Exception:
                            pass
        if not candidates:
            return False
        candidates.sort(reverse=True)
        best_cand = candidates[0][2]
        for suffix in ('-wal', '-shm'):
            stale = target_abs + suffix
            if os.path.exists(stale):
                try:
                    os.remove(stale)
                except OSError:
                    pass
        os.makedirs(os.path.dirname(target_abs), exist_ok=True)
        os.replace(best_cand, target_abs)
        print(f"♻️ Base de datos recuperada automáticamente desde subcarpeta: {best_cand} -> {target_abs}")
        return True
    except Exception as rec_err:
        print(f"⚠️ Warning intentando recuperar kraken.db desplazado: {rec_err}")
        return False


def ensure_db_schema(force_check=False):
    """Ensure DB_PATH exists and contains required schema (auto-heals empty/replaced DBs)."""
    with _INIT_DB_LOCK:
        if not force_check:
            try:
                if os.path.exists(DB_PATH) and os.path.getsize(DB_PATH) > 16384:
                    return True
            except OSError:
                pass

        schema_ok = False
        if os.path.exists(DB_PATH):
            check_conn = None
            try:
                check_conn = sqlite3.connect(DB_PATH, timeout=10.0)
                schema_ok = _schema_is_ready(check_conn)
            except Exception:
                schema_ok = False
            finally:
                if check_conn is not None:
                    try:
                        check_conn.close()
                    except Exception:
                        pass

        if not schema_ok:
            recovered = _try_recover_displaced_db(DB_PATH)
            if not recovered:
                print(f"⚠️ Base de datos vacía o sin tabla 'media' detectada en {DB_PATH}. Inicializando esquema automáticamente...")
            init_db(sync_vault=True)
        else:
            try:
                cache_conn = sqlite3.connect(DB_PATH, timeout=10.0)
                cache_conn.execute('''CREATE TABLE IF NOT EXISTS artist_genre_cache (
                    artist_key TEXT PRIMARY KEY, artist_name TEXT, genre TEXT NOT NULL,
                    source TEXT NOT NULL, raw_tags_json TEXT, updated_at REAL NOT NULL)''')
                cache_conn.execute('''CREATE TABLE IF NOT EXISTS similar_artists (
                    artist_name TEXT PRIMARY KEY, similar_json TEXT, updated_at REAL)''')
                _ensure_phase1_tables_and_columns(cache_conn)
                cache_conn.commit()
                cache_conn.close()
            except Exception as exc:
                print(f"⚠️ No se pudo verificar tablas auxiliares: {exc}")
        return True


def _ensure_phase1_tables_and_columns(conn):
    """Crea tablas independientes (watchlist, podcasts) y columnas opcionales de bloqueo manual de forma idempotente."""
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS user_watchlist (
        user_email TEXT NOT NULL,
        item_key TEXT NOT NULL,
        media_path TEXT DEFAULT '',
        media_type TEXT DEFAULT 'video',
        added_at REAL NOT NULL,
        PRIMARY KEY (user_email, item_key)
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS user_podcasts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT NOT NULL,
        feed_url TEXT NOT NULL,
        title TEXT NOT NULL,
        author TEXT DEFAULT '',
        artwork_url TEXT DEFAULT '',
        category TEXT DEFAULT '',
        description TEXT DEFAULT '',
        added_at REAL NOT NULL,
        UNIQUE(user_email, feed_url)
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS user_podcast_progress (
        user_email TEXT NOT NULL,
        episode_uid TEXT NOT NULL,
        feed_url TEXT DEFAULT '',
        episode_title TEXT DEFAULT '',
        audio_url TEXT DEFAULT '',
        artwork_url TEXT DEFAULT '',
        progress_seconds REAL DEFAULT 0,
        duration_seconds REAL DEFAULT 0,
        playback_rate REAL DEFAULT 1.0,
        is_finished INTEGER DEFAULT 0,
        updated_at REAL NOT NULL,
        PRIMARY KEY (user_email, episode_uid)
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS artist_cache (
        artist_key TEXT PRIMARY KEY,
        artist_name TEXT NOT NULL,
        bio TEXT DEFAULT '',
        image_file TEXT DEFAULT '',
        image_url TEXT DEFAULT '',
        spotify_id TEXT DEFAULT '',
        spotify_followers INTEGER DEFAULT 0,
        spotify_tags TEXT DEFAULT '[]',
        tags_json TEXT DEFAULT '[]',
        similar_json TEXT DEFAULT '[]',
        source TEXT DEFAULT '',
        updated_at REAL DEFAULT 0,
        similar_updated_at REAL DEFAULT 0
    )
    ''')
    for col_name, col_type in (
        ("metadata_locked", "INTEGER DEFAULT 0"),
        ("tmdb_trailer", "TEXT DEFAULT NULL"),
    ):
        try:
            c.execute(f"ALTER TABLE media ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass
    for idx_sql in (
        "CREATE INDEX IF NOT EXISTS idx_user_watchlist_user ON user_watchlist(user_email)",
        "CREATE INDEX IF NOT EXISTS idx_user_podcasts_user ON user_podcasts(user_email)",
        "CREATE INDEX IF NOT EXISTS idx_user_podcast_prog_user ON user_podcast_progress(user_email, updated_at DESC)",
    ):
        try:
            c.execute(idx_sql)
        except sqlite3.OperationalError:
            pass

    # Normalizar certificaciones existentes en media de forma idempotente (sin bloquear arranque si la tabla es mínima)
    try:
        cols = {r[1] for r in c.execute("PRAGMA table_info(media)").fetchall()}
        if {"id", "tmdb_rating", "media_type"}.issubset(cols):
            from services.video_tagger import normalize_rating
            adult_ratings = set(getattr(config, 'ADULT_RATINGS', ['18', '18+']) or ['18', '18+'])
            has_adult_col = "is_adult" in cols
            has_lock_col = "metadata_locked" in cols
            lock_sel = ", COALESCE(metadata_locked, 0) AS metadata_locked" if has_lock_col else ", 0 AS metadata_locked"
            rows = c.execute(
                f"SELECT id, tmdb_rating{lock_sel} FROM media WHERE media_type = 'video' AND tmdb_rating IS NOT NULL AND TRIM(tmdb_rating) != ''"
            ).fetchall()
            for r in rows:
                rid = r[0]
                raw = r[1]
                locked = bool(r[2])
                norm = normalize_rating(raw)
                if norm != raw:
                    c.execute("UPDATE media SET tmdb_rating = ? WHERE id = ?", (norm, rid))
                if has_adult_col and (not locked) and norm and (norm in adult_ratings):
                    c.execute("UPDATE media SET is_adult = 1 WHERE id = ? AND COALESCE(is_adult, 0) = 0", (rid,))
    except Exception:
        pass


def maybe_reattach_media_db():
    """Si Kraken arrancó con el disco externo dormido y usó fallback local, re-engancha la DB real en cuanto el disco despierta."""
    global DB_PATH, _LAST_REATTACH_CHECK
    if 'unittest' in sys.modules:
        return False
    now = time.time()
    if (now - _LAST_REATTACH_CHECK) < 10.0:
        return False
    fallback_db = os.path.abspath(os.path.join(config.app_data_dir, 'kraken.db'))
    if os.path.abspath(DB_PATH) != fallback_db:
        return False
    target_dir = getattr(config, 'DOWNLOAD_FOLDER', '')
    if not target_dir or os.path.abspath(target_dir) == os.path.abspath(config.app_data_dir):
        return False
    with _REATTACH_LOCK:
        _LAST_REATTACH_CHECK = time.time()
        if config.is_unmounted_external_root(target_dir):
            return False
        target_db = os.path.join(target_dir, 'kraken.db')
        if not os.path.isfile(target_db) or not config.is_dir_writable(target_dir):
            return False
        DB_PATH = target_db
        config.THUMBNAILS_FOLDER = os.path.join(target_dir, 'thumbnails')
        config.FILES_CACHE_FILE = os.path.join(target_dir, 'cache_files.json')
        config.HISTORY_FILE = os.path.join(target_dir, 'historial.json')
        config.RATINGS_FILE = os.path.join(target_dir, 'ratings.json')
        config.PLAYLISTS_FILE = os.path.join(target_dir, 'playlists.json')
        config.STATS_FILE = os.path.join(target_dir, 'stats.json')
        print(f"✅ Disco externo despertó: DB re-enganchada a {DB_PATH}")
        try:
            import routes.api as _api_mod
            _api_mod.DOWNLOAD_FOLDER = target_dir
            _api_mod.THUMBNAILS_FOLDER = config.THUMBNAILS_FOLDER
            _api_mod.FILES_CACHE_FILE = config.FILES_CACHE_FILE
            _api_mod.HISTORY_FILE = config.HISTORY_FILE
            _api_mod.RATINGS_FILE = config.RATINGS_FILE
            _api_mod.PLAYLISTS_FILE = config.PLAYLISTS_FILE
            _api_mod.STATS_FILE = config.STATS_FILE
            _api_mod._clear_library_caches()
        except Exception:
            pass
        return True


def get_db():
    """Get database connection with row factory, foreign_keys, WAL concurrency and busy_timeout."""
    global DB_PATH
    maybe_reattach_media_db()

    active_path = DB_PATH
    db_dir = os.path.dirname(os.path.abspath(active_path))
    if db_dir and config.is_unmounted_external_root(db_dir):
        fallback_db = os.path.join(config.app_data_dir, 'kraken.db')
        if os.path.abspath(active_path) != os.path.abspath(fallback_db):
            print(f"⚠️ Disco externo desmontado ({db_dir}). Usando DB de respaldo local temporal.")
            DB_PATH = fallback_db
            active_path = fallback_db
            db_dir = os.path.dirname(os.path.abspath(active_path))

    if not getattr(_ENSURING_SCHEMA, 'active', False):
        try:
            needs_check = (not os.path.exists(active_path)) or (os.path.getsize(active_path) <= 16384)
        except OSError:
            needs_check = True
        if needs_check:
            _ENSURING_SCHEMA.active = True
            try:
                ensure_db_schema(force_check=True)
            finally:
                _ENSURING_SCHEMA.active = False

    if db_dir and not config.is_unmounted_external_root(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout = 30000")
        # Keep foreign_keys OFF so rescans never cascade-wipe playlist_items or break unindexed play_history inserts.
        abs_db = os.path.abspath(DB_PATH)
        if abs_db not in _WAL_CONFIGURED_PATHS:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            _WAL_CONFIGURED_PATHS.add(abs_db)
    except Exception:
        pass
    return conn


def init_db(sync_vault=True, source_db_paths=None):
    """Initialize SQLite database with required tables."""
    with _INIT_DB_LOCK:
        prev_active = getattr(_ENSURING_SCHEMA, 'active', False)
        _ENSURING_SCHEMA.active = True
        try:
            return _init_db_unlocked(sync_vault=sync_vault, source_db_paths=source_db_paths)
        finally:
            _ENSURING_SCHEMA.active = prev_active


def _init_db_unlocked(sync_vault=True, source_db_paths=None):
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir and not config.is_unmounted_external_root(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    try:
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except Exception:
        pass
    c = conn.cursor()
    
    # Create tables
    c.execute('''
    CREATE TABLE IF NOT EXISTS media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rel_path TEXT UNIQUE NOT NULL,
        filename TEXT NOT NULL,
        folder TEXT NOT NULL,
        full_folder TEXT NOT NULL,
        media_type TEXT NOT NULL,
        title TEXT,
        artist TEXT,
        album TEXT,
        genre TEXT,
        duration_sec INTEGER DEFAULT 0,
        size_bytes INTEGER DEFAULT 0,
        date_added REAL DEFAULT (datetime('now')),
        rating INTEGER DEFAULT 0,
        play_count INTEGER DEFAULT 0,
        last_played REAL,
        language TEXT DEFAULT 'unknown',
        bpm REAL DEFAULT 0.0,
        energy REAL DEFAULT 0.0,
        folder_type TEXT DEFAULT NULL,
        tmdb_id INTEGER DEFAULT 0,
        tmdb_title TEXT DEFAULT NULL,
        tmdb_year TEXT DEFAULT NULL,
        tmdb_overview TEXT DEFAULT NULL,
        tmdb_genres TEXT DEFAULT NULL,
        tmdb_poster TEXT DEFAULT NULL
    )
    ''')
    c.execute('''CREATE TABLE IF NOT EXISTS artist_genre_cache (
        artist_key TEXT PRIMARY KEY, artist_name TEXT, genre TEXT NOT NULL,
        source TEXT NOT NULL, raw_tags_json TEXT, updated_at REAL NOT NULL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS similar_artists (
        artist_name TEXT PRIMARY KEY, similar_json TEXT, updated_at REAL
    )''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        email TEXT PRIMARY KEY,
        sid TEXT,
        username TEXT,
        avatar_url TEXT,
        theme_color TEXT,
        is_superadmin BOOLEAN DEFAULT 0,
        created_at REAL DEFAULT (datetime('now')),
        pin_hash TEXT DEFAULT NULL
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS playlists (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        owner_email TEXT,
        created_at REAL DEFAULT (datetime('now')),
        share_token TEXT,
        UNIQUE(name, owner_email)
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS playlist_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        playlist_id TEXT NOT NULL,
        media_path TEXT NOT NULL,
        position INTEGER DEFAULT 0,
        FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
        FOREIGN KEY (media_path) REFERENCES media(rel_path) ON DELETE CASCADE
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS play_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT,
        media_path TEXT NOT NULL,
        track_path TEXT,
        title TEXT,
        artist TEXT,
        duration_sec REAL DEFAULT 0,
        played_at REAL DEFAULT (datetime('now')),
        duration_watched INTEGER DEFAULT 0,
        FOREIGN KEY (media_path) REFERENCES media(rel_path) ON DELETE CASCADE
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS user_activity_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at REAL NOT NULL,
        user_email TEXT DEFAULT '',
        username TEXT DEFAULT '',
        event_type TEXT NOT NULL,
        title TEXT DEFAULT '',
        subtitle TEXT DEFAULT '',
        media_path TEXT DEFAULT '',
        media_type TEXT DEFAULT '',
        device_name TEXT DEFAULT '',
        device_type TEXT DEFAULT '',
        playback_mode TEXT DEFAULT '',
        ip_address TEXT DEFAULT ''
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS user_favorites (
        user_email TEXT NOT NULL,
        media_path TEXT NOT NULL,
        is_favorite INTEGER NOT NULL DEFAULT 1,
        updated_at REAL,
        PRIMARY KEY (user_email, media_path)
    )
    ''')

    c.execute('''
    CREATE TABLE IF NOT EXISTS user_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT NOT NULL,
        media_id INTEGER NOT NULL,
        progress_seconds REAL DEFAULT 0,
        duration_seconds REAL DEFAULT 0,
        is_finished INTEGER DEFAULT 0,
        last_watched REAL DEFAULT 0,
        UNIQUE(user_email, media_id)
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS downloads_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        uid TEXT UNIQUE NOT NULL,
        filename TEXT,
        title TEXT,
        url TEXT,
        status TEXT DEFAULT 'completed',
        details TEXT,
        error TEXT,
        date REAL DEFAULT (datetime('now'))
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS video_metadata (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT UNIQUE NOT NULL,
        tmdb_title TEXT,
        tmdb_year TEXT,
        tmdb_overview TEXT,
        tmdb_genres TEXT,
        tmdb_poster TEXT,
        tmdb_id INTEGER,
        tmdb_type TEXT,
        updated_at REAL DEFAULT (datetime('now'))
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS shared_links (
        token TEXT PRIMARY KEY,
        media_id INTEGER NOT NULL,
        created_by TEXT,
        created_at REAL DEFAULT (datetime('now')),
        expires_at REAL NOT NULL,
        views_count INTEGER DEFAULT 0,
        media_type TEXT DEFAULT 'audio',
        FOREIGN KEY (media_id) REFERENCES media(id) ON DELETE CASCADE
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS invites (
        code TEXT PRIMARY KEY,
        created_at REAL NOT NULL,
        duration_minutes INTEGER DEFAULT 0,
        expires_at REAL,
        is_beta BOOLEAN DEFAULT 0,
        trial_hours REAL DEFAULT 0,
        used_at REAL,
        used_by TEXT
    )
    ''')
    
    conn.commit()
    
    # Add 'language' column to media table if it doesn't exist
    try:
        c.execute("ALTER TABLE media ADD COLUMN language TEXT DEFAULT 'unknown'")
    except sqlite3.OperationalError:
        pass # Column already exists
    
    # Add 'bpm' and 'energy' columns for Librosa analysis
    try:
        c.execute("ALTER TABLE media ADD COLUMN bpm REAL DEFAULT 0.0")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN energy REAL DEFAULT 0.0")
    except sqlite3.OperationalError:
        pass
    
    # Add 'folder_type' column for video classification (movie vs series)
    try:
        c.execute("ALTER TABLE media ADD COLUMN folder_type TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    
    # Add TMDB columns to media table (for videos)
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_id INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_title TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_year TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_overview TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_genres TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_poster TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    
    try:
        c.execute("ALTER TABLE playlists ADD COLUMN owner_email TEXT")
        c.execute("DROP INDEX IF EXISTS sqlite_autoindex_playlists_1") # Remove old unique constraint on name
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_playlist_name_owner ON playlists(name, owner_email)")
    except sqlite3.OperationalError:
        pass # Columns/indices exist
    
    try:
        c.execute("ALTER TABLE playlists ADD COLUMN share_token TEXT")
    except sqlite3.OperationalError:
        pass # Column already exists

    # Modo Niños - columnas para control parental
    try:
        c.execute("ALTER TABLE media ADD COLUMN tmdb_rating TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass # Column already exists

    try:
        c.execute("ALTER TABLE users ADD COLUMN is_kid_mode BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Column already exists

    # Adult Vault — columna para contenido restringido para adultos
    try:
        c.execute("ALTER TABLE media ADD COLUMN is_adult BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Column already exists

    # Manual library hiding is separate from parental/adult filtering.
    try:
        c.execute("ALTER TABLE media ADD COLUMN is_hidden BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass # Column already exists

    # Columnas extendidas TMDB v5.0.2 (Colecciones, Director, Reparto, Estudio, Keywords, Score, País)
    extended_tmdb_cols = [
        ("tmdb_collection_id", "INTEGER DEFAULT NULL"),
        ("tmdb_collection_name", "TEXT DEFAULT NULL"),
        ("tmdb_collection_poster", "TEXT DEFAULT NULL"),
        ("tmdb_director", "TEXT DEFAULT NULL"),
        ("tmdb_cast", "TEXT DEFAULT NULL"),
        ("tmdb_studio", "TEXT DEFAULT NULL"),
        ("tmdb_keywords", "TEXT DEFAULT NULL"),
        ("tmdb_vote_average", "REAL DEFAULT 0.0"),
        ("tmdb_country", "TEXT DEFAULT NULL"),
        ("tmdb_backdrop", "TEXT DEFAULT NULL"),
        ("tmdb_title_original", "TEXT DEFAULT NULL"),
        ("tmdb_title_en", "TEXT DEFAULT NULL"),
        ("tmdb_alt_titles", "TEXT DEFAULT NULL"),
        ("tmdb_tagline", "TEXT DEFAULT NULL"),
        ("tmdb_rating", "TEXT DEFAULT NULL"),
    ]
    for col_name, col_type in extended_tmdb_cols:
        try:
            c.execute(f"ALTER TABLE media ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass
        try:
            c.execute(f"ALTER TABLE video_metadata ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass

    # Duplicate detection is advisory: no file is deleted automatically.
    c.execute('''
        CREATE TABLE IF NOT EXISTS duplicate_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_key TEXT NOT NULL,
            media_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            confidence REAL DEFAULT 0,
            reason TEXT,
            content_hash TEXT,
            decision TEXT DEFAULT NULL,
            created_at REAL DEFAULT (datetime('now')),
            UNIQUE(group_key, media_id)
        )
    ''')

    # ═══ Video Technical Metadata Columns (v4.92) ═══
    # Estas columnas almacenan info técnica extraída por ffprobe durante el escaneo.
    # Beneficio: NO necesita hacer ffprobe en cada reproducción, la info ya está en DB.
    video_columns = [
        ("video_resolution", "TEXT DEFAULT NULL"),     # 480p, 720p, 1080p, 4K, etc.
        ("video_codec", "TEXT DEFAULT NULL"),           # h264, hevc, av1, vp9, etc.
        ("audio_codec", "TEXT DEFAULT NULL"),           # aac, ac3, dts, flac, opus, etc.
        ("audio_channels", "INTEGER DEFAULT 0"),        # 2 (stereo), 6 (5.1), 8 (7.1)
        ("audio_tracks", "TEXT DEFAULT NULL"),          # JSON: [{"language":"es","title":"Español"},...]
        ("subtitle_tracks", "TEXT DEFAULT NULL"),       # JSON: [{"language":"en","title":"English"},...]
        ("bit_rate", "INTEGER DEFAULT 0"),              # Bitrate total del archivo en kbps
        ("aspect_ratio", "TEXT DEFAULT NULL"),          # 16:9, 2.35:1, 4:3, etc.
        ("frame_rate", "REAL DEFAULT 0.0"),             # 24, 29.97, 30, 60, etc.
        ("file_format", "TEXT DEFAULT NULL"),           # mp4, mkv, webm, etc.
    ]

    for col_name, col_type in video_columns:
        try:
            c.execute(f"ALTER TABLE media ADD COLUMN {col_name} {col_type}")
            print(f"  ✓ Added column: {col_name}")
        except sqlite3.OperationalError:
            pass # Column already exists

    # Create video_metadata table if not exists
    try:
        c.execute('''
        CREATE TABLE IF NOT EXISTS video_metadata (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE NOT NULL,
            tmdb_title TEXT,
            tmdb_year TEXT,
            tmdb_overview TEXT,
            tmdb_genres TEXT,
            tmdb_poster TEXT,
            tmdb_id INTEGER,
            tmdb_type TEXT,
            updated_at REAL DEFAULT (datetime('now'))
        )
        ''')
    except sqlite3.OperationalError:
        pass # Table already exists
    
    # Backward-compatible users table migrations (old installs may miss these columns)
    user_columns = [
        ("sid", "TEXT"),
        ("username", "TEXT"),
        ("avatar_url", "TEXT"),
        ("theme_color", "TEXT"),
        ("is_superadmin", "BOOLEAN DEFAULT 0"),
        ("created_at", "REAL"),
        ("pin_hash", "TEXT DEFAULT NULL"),
        ("role", "TEXT DEFAULT 'user'"),
        ("trial_expires_at", "REAL DEFAULT NULL"),
    ]
    
    for col_name, col_type in user_columns:
        try:
            c.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            # Column already exists or table absent in very old schema.
            pass

    for col_name, col_type in (
        ("track_path", "TEXT"),
        ("title", "TEXT"),
        ("artist", "TEXT"),
        ("duration_sec", "REAL DEFAULT 0"),
    ):
        try:
            c.execute(f"ALTER TABLE play_history ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass
    
    _ensure_phase1_tables_and_columns(conn)
    conn.commit()
    
    # Automatically migrate from JSON if the DB was just created
    # We check if media table is empty to be absolutely sure
    c.execute("SELECT COUNT(*) FROM media")
    count = c.fetchone()[0]
    
    if count == 0:
        print("🛠️ Migrando datos de JSON a SQLite...")
        _migrate_json_to_sqlite(conn)
    
    # Create performance indexes for faster queries
    _create_media_path_counter(c)
    _create_performance_indexes(c)

    # Purgar registros fantasma AppleDouble (._*) o basura oculta del SO ya indexados
    try:
        import utils
        c.execute("""
            SELECT id, rel_path, filename FROM media
            WHERE filename LIKE '.%'
               OR rel_path LIKE '.%'
               OR rel_path LIKE '%/.%'
               OR rel_path LIKE '%\\.%'
               OR lower(rel_path) LIKE '%__macosx%'
        """)
        stale_ids = [
            r[0] for r in c.fetchall()
            if utils.is_ignored_os_entry(r[2]) or utils.is_ignored_os_path(r[1])
        ]
        if stale_ids:
            for idx in range(0, len(stale_ids), 500):
                chunk = stale_ids[idx:idx + 500]
                placeholders = ','.join(['?'] * len(chunk))
                try:
                    c.execute(f"DELETE FROM duplicate_candidates WHERE media_id IN ({placeholders})", chunk)
                except sqlite3.OperationalError:
                    pass
                c.execute(f"DELETE FROM media WHERE id IN ({placeholders})", chunk)
            print(f"🧹 Purgados {len(stale_ids)} registros ocultos/AppleDouble (._*) de la base de datos.")
    except Exception as purge_err:
        print(f"⚠️ Warning purgando registros ocultos de media: {purge_err}")

    conn.commit()

    # Migración ligera (una sola vez): re-normalizar nombres de subtítulos guardados en media.subtitle_tracks
    try:
        _normalize_subtitle_tracks_migration(conn)
    except Exception as sub_mig_err:
        print(f"⚠️ Warning migrando subtitle_tracks: {sub_mig_err}")

    conn.close()

    if sync_vault:
        try:
            sync_users_vault(source_db_paths=source_db_paths)
        except Exception as e:
            print(f"⚠️ Warning sincronizando users_vault: {e}")


def _normalize_subtitle_tracks_migration(conn, force=False):
    """Re-normaliza media.subtitle_tracks (idioma + etiqueta limpia, sin nombres de páginas). Idempotente y sin ffprobe."""
    import json
    from services.subtitles import normalize_subtitle_label, deduplicate_subtitle_tracks

    name = 'subtitle_tracks_normalize_v1'
    conn.execute("CREATE TABLE IF NOT EXISTS kraken_migrations (name TEXT PRIMARY KEY, applied_at REAL)")
    if not force and conn.execute("SELECT 1 FROM kraken_migrations WHERE name = ?", (name,)).fetchone():
        return 0

    rows = conn.execute(
        "SELECT id, subtitle_tracks FROM media "
        "WHERE subtitle_tracks IS NOT NULL AND subtitle_tracks != '' AND subtitle_tracks != '[]'"
    ).fetchall()

    updates = []
    for row in rows:
        media_id, raw_json = row[0], row[1]
        try:
            tracks = json.loads(raw_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(tracks, list):
            continue
        cleaned = []
        for t in tracks:
            if not isinstance(t, dict):
                continue
            raw_title = (t.get('raw_title') if t.get('raw_title') is not None else t.get('title')) or ''
            norm_lang, label = normalize_subtitle_label(raw_title=str(raw_title), lang_code=str(t.get('language') or ''))
            item = dict(t)
            item['language'] = norm_lang
            item['title'] = label
            item['raw_title'] = str(raw_title)
            cleaned.append(item)
        cleaned = deduplicate_subtitle_tracks(cleaned)
        new_json = json.dumps(cleaned, ensure_ascii=False)
        if new_json != raw_json:
            updates.append((new_json, media_id))

    for idx in range(0, len(updates), 500):
        conn.executemany("UPDATE media SET subtitle_tracks = ? WHERE id = ?", updates[idx:idx + 500])
    conn.execute("INSERT OR REPLACE INTO kraken_migrations (name, applied_at) VALUES (?, strftime('%s','now'))", (name,))
    conn.commit()
    if updates:
        print(f"🧹 Subtítulos normalizados en {len(updates)} videos (migración única).")
    return len(updates)


def _create_media_path_counter(cursor):
    """Contador que cambia solo cuando se agrega, quita o renombra un archivo: invalida el índice de rutas en memoria."""
    cursor.execute("CREATE TABLE IF NOT EXISTS media_path_version (id INTEGER PRIMARY KEY CHECK (id = 1), v INTEGER NOT NULL)")
    # Arranca al azar para que otra base en la misma ruta no se confunda con la anterior.
    cursor.execute("INSERT OR IGNORE INTO media_path_version (id, v) VALUES (1, abs(random() % 1000000000000))")
    for name, event in (('ins', 'INSERT'), ('del', 'DELETE'), ('upd', 'UPDATE OF rel_path')):
        cursor.execute(f"CREATE TRIGGER IF NOT EXISTS trg_media_path_{name} AFTER {event} ON media "
                       "BEGIN UPDATE media_path_version SET v = v + 1 WHERE id = 1; END")


def _create_performance_indexes(cursor):
    """Create indexes to speed up common queries."""
    indexes = [
        # Existing indexes
        ("idx_media_type", "media(media_type)"),
        ("idx_media_folder", "media(folder)"),
        ("idx_media_genre", "media(genre)"),
        ("idx_media_tmdb_id", "media(tmdb_id)"),
        ("idx_media_folder_type", "media(folder_type)"),
        ("idx_playlist_items_playlist", "playlist_items(playlist_id)"),
        ("idx_playlist_items_media", "playlist_items(media_path)"),
        ("idx_history_user", "play_history(user_email)"),
        ("idx_history_played", "play_history(played_at)"),
        ("idx_activity_created", "user_activity_log(created_at DESC)"),
        ("idx_activity_user", "user_activity_log(user_email)"),
        ("idx_activity_type", "user_activity_log(event_type)"),
        ("idx_user_favorites_user", "user_favorites(user_email, is_favorite)"),
        # NEW indexes (v4.92) - Búsqueda y stats optimizadas
        ("idx_media_title", "media(title)"),             # Búsqueda por título (search bar)
        ("idx_media_artist", "media(artist)"),           # Filtro por artista
        ("idx_media_rel_path", "media(rel_path)"),       # Lookups directos (UNIQUE ya indexa, pero explícito)
        ("idx_media_play_count", "media(play_count)"),   # Top played, stats, más reproducidas
        ("idx_media_media_type_title", "media(media_type, title)"),  # Composite: búsqueda filtrada por tipo
        ("idx_media_genre_type", "media(genre, media_type)"),        # Composite: filtro género + tipo (música vs video)
        ("idx_media_hidden", "media(is_hidden)"),                    # Ocultos manualmente
        ("idx_duplicate_group", "duplicate_candidates(group_key)"),  # Grupos de revisión
        ("idx_duplicate_media", "duplicate_candidates(media_id)"),  # Distintivos en biblioteca
    ]
    
    for idx_name, idx_def in indexes:
        try:
            cursor.execute(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {idx_def}")
            print(f"  OK Index {idx_name} created/verified")
        except sqlite3.OperationalError as e:
            # Skip if column doesn't exist yet
            print(f"  WARN Index {idx_name} skipped: {e}")


def record_user_activity(
    event_type,
    user_email='',
    username='',
    title='',
    subtitle='',
    media_path='',
    media_type='',
    device_name='',
    device_type='',
    playback_mode='',
    ip_address='',
    dedup_seconds=60,
):
    """Registra un evento global de actividad de usuario en SQLite con deduplicación y retención acotada."""
    import time as _time
    if not event_type:
        return False
    conn = None
    try:
        now_ts = _time.time()
        clean_email = str(user_email or '').strip()
        clean_user = str(username or '').strip()
        clean_path = str(media_path or '').strip().replace('\\', '/').lstrip('/')
        clean_type = str(event_type or '').strip()

        conn = get_db()
        c = conn.cursor()

        if not clean_user and clean_email and clean_email not in ('local', 'guest'):
            u_row = c.execute(
                "SELECT username FROM users WHERE lower(email) = lower(?) LIMIT 1",
                (clean_email,),
            ).fetchone()
            if u_row and u_row['username']:
                clean_user = str(u_row['username']).strip()

        if not clean_user:
            clean_user = clean_email.split('@')[0] if '@' in clean_email else (clean_email or 'Usuario')

        if dedup_seconds and dedup_seconds > 0 and clean_path:
            cutoff = now_ts - float(dedup_seconds)
            dup = c.execute(
                """
                SELECT id FROM user_activity_log
                WHERE event_type = ? AND lower(user_email) = lower(?) AND media_path = ? AND created_at >= ?
                ORDER BY id DESC LIMIT 1
                """,
                (clean_type, clean_email, clean_path, cutoff),
            ).fetchone()
            if dup:
                return False

        c.execute(
            """
            INSERT INTO user_activity_log (
                created_at, user_email, username, event_type, title, subtitle,
                media_path, media_type, device_name, device_type, playback_mode, ip_address
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now_ts,
                clean_email,
                clean_user,
                clean_type,
                str(title or '').strip()[:240],
                str(subtitle or '').strip()[:240],
                clean_path[:500],
                str(media_type or '').strip()[:32],
                str(device_name or '').strip()[:120],
                str(device_type or '').strip()[:32],
                str(playback_mode or '').strip()[:64],
                str(ip_address or '').strip()[:64],
            ),
        )
        last_id = c.lastrowid or 0
        if last_id % 50 == 0:
            c.execute(
                "DELETE FROM user_activity_log WHERE id NOT IN (SELECT id FROM user_activity_log ORDER BY id DESC LIMIT 1000)"
            )
        conn.commit()
        return True
    except Exception as e:
        print(f"⚠️ Warning en record_user_activity ({event_type}): {e}")
        return False
    finally:
        if conn:
            conn.close()


def _migrate_json_to_sqlite(conn):
    c = conn.cursor()
    
    # 1. Migrate cache_files.json
    cache_path = getattr(config, 'FILES_CACHE_FILE', os.path.join(config.DOWNLOAD_FOLDER, 'cache_files.json'))
    if os.path.exists(cache_path):
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
            for item in cache_data:
                c.execute('''
                INSERT OR REPLACE INTO media (
                    rel_path, filename, folder, full_folder, media_type,
                    title, artist, album, genre, duration_sec, size_bytes, date_added, language
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    str(item.get('path', '')).replace('\\', '/').lstrip('/'),
                    item.get('name', ''),
                    item.get('folder', ''),
                    str(item.get('full_folder', '')).replace('\\', '/'),
                    item.get('type', ''),
                    item.get('title', ''),
                    item.get('artist', ''),
                    item.get('album', ''),
                    item.get('genre', ''),
                    item.get('duration_sec', 0),
                    0, # size_bytes default
                    item.get('date_added', 0),
                    'unknown'
                ))
            print(f"✅ Migrados {len(cache_data)} archivos multimedia a SQLite.")
        except Exception as e:
            print(f"⚠️ Error migrando cache_files.json: {e}")
    
    # 2. Migrate ratings.json
    ratings_path = getattr(config, 'RATINGS_FILE', os.path.join(config.DOWNLOAD_FOLDER, 'ratings.json'))
    if os.path.exists(ratings_path):
        try:
            with open(ratings_path, 'r', encoding='utf-8') as f:
                ratings_data = json.load(f)
            # ratings_data is a dict { rel_path: 1 } (or 5)
            for path, rating in ratings_data.items():
                c.execute("UPDATE media SET rating = ? WHERE rel_path = ?", (rating, path))
            print("✅ Calificaciones migradas.")
        except Exception as e:
            print(f"⚠️ Error migrando ratings.json: {e}")
    
    # 3. Migrate stats.json
    stats_path = getattr(config, 'STATS_FILE', os.path.join(config.DOWNLOAD_FOLDER, 'stats.json'))
    if os.path.exists(stats_path):
        try:
            with open(stats_path, 'r', encoding='utf-8') as f:
                stats_data = json.load(f)
            # stats_data is a dict { rel_path: { 'count': int, 'last_played': float } }
            for path, data in stats_data.items():
                if isinstance(data, dict):
                    c.execute("UPDATE media SET play_count = ?, last_played = ? WHERE rel_path = ?",
                        (data.get('count', 0), data.get('last_played', 0), path))
            print("✅ Estadísticas de reproducción migradas.")
        except Exception as e:
            print(f"⚠️ Error migrando stats.json: {e}")
    
    # 4. Migrate playlists.json
    playlists_path = getattr(config, 'PLAYLISTS_FILE', os.path.join(config.DOWNLOAD_FOLDER, 'playlists.json'))
    if os.path.exists(playlists_path):
        try:
            with open(playlists_path, 'r', encoding='utf-8') as f:
                playlists_data = json.load(f)
            # playlists_data is a dict { "Playlist Name": ["path1", "path2"] }
            
            import uuid
            for pl_name, tracks in playlists_data.items():
                if not isinstance(tracks, list): continue
                
                pl_id = str(uuid.uuid4())
                pl_date = time.time()
                
                try:
                    c.execute("INSERT OR IGNORE INTO playlists (id, name, created_at) VALUES (?, ?, ?)",
                        (pl_id, pl_name, pl_date))
                    
                    # Insert items (auto-detect media_path vs legacy rel_path column + normalize Windows \)
                    pi_cols = [r[1] for r in c.execute("PRAGMA table_info(playlist_items)").fetchall()]
                    path_col = 'rel_path' if 'rel_path' in pi_cols else 'media_path'
                    position = 0
                    for path in tracks:
                        norm_p = str(path or '').replace('\\', '/').lstrip('/')
                        c.execute(f"INSERT INTO playlist_items (playlist_id, {path_col}, position) VALUES (?, ?, ?)",
                            (pl_id, norm_p, position))
                        position += 1
                except sqlite3.IntegrityError:
                    print(f"⚠️ Playlist ignorada por nombre duplicado: {pl_name}")
            
            print(f"✅ Migradas {len(playlists_data)} playlists a SQLite.")
        except Exception as e:
            print(f"⚠️ Error migrando playlists.json: {e}")
    
    # 5. Migrate historial.json
    history_path = getattr(config, 'HISTORY_FILE', os.path.join(config.DOWNLOAD_FOLDER, 'historial.json'))
    if os.path.exists(history_path):
        try:
            with open(history_path, 'r', encoding='utf-8') as f:
                history_data = json.load(f)
            # history_data is { "uid": { "title": "...", "filename": "...", "date": ... } }
            for uid, item in history_data.items():
                if not isinstance(item, dict): continue
                c.execute('''
                INSERT OR REPLACE INTO downloads_history (
                    uid, filename, title, url, status, details, error, date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    uid,
                    item.get('filename', ''),
                    item.get('title', ''),
                    item.get('url', ''),
                    item.get('status', 'completed'),
                    item.get('details', ''),
                    item.get('error', ''),
                    item.get('date', 0)
                ))
            print(f"✅ Migrado el historial de {len(history_data)} descargas.")
        except Exception as e:
            print(f"⚠️ Error migrando historial.json: {e}")
    
    conn.commit()
    print("🎉 Migración a SQLite completada exitosamente.")


def _user_record_score(u):
    """Puntúa qué tan completo es un registro de usuario para evitar sobrescribir cuentas reales con esqueletos."""
    if not isinstance(u, dict):
        return -1
    score = 0
    if u.get('pin_hash'):
        score += 10
    if u.get('is_superadmin'):
        score += 5
    if u.get('avatar_url'):
        score += 2
    username = str(u.get('username') or '').strip()
    if username and username not in ('Invitado', 'Usuario', 'Anónimo'):
        score += 1
    return score


def _load_users_vault():
    default_vault = {"users": {}, "invites": {}, "deleted_emails": [], "invites_cleared_at": 0.0}
    if not os.path.exists(USERS_VAULT_PATH):
        return default_vault
    try:
        with open(USERS_VAULT_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return default_vault
        return {
            "users": data.get("users") if isinstance(data.get("users"), dict) else {},
            "invites": data.get("invites") if isinstance(data.get("invites"), dict) else {},
            "deleted_emails": data.get("deleted_emails") if isinstance(data.get("deleted_emails"), list) else [],
            "invites_cleared_at": float(data.get("invites_cleared_at") or 0.0),
        }
    except (json.JSONDecodeError, OSError):
        return default_vault


def _save_users_vault(vault_data):
    os.makedirs(os.path.dirname(USERS_VAULT_PATH), exist_ok=True)
    tmp_path = USERS_VAULT_PATH + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(vault_data, f, indent=2, ensure_ascii=False)
    for attempt in range(3):
        try:
            os.replace(tmp_path, USERS_VAULT_PATH)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(0.05)


def _normalize_vault_user(row_dict):
    email = str(row_dict.get('email') or '').strip()
    if not email:
        return None
    is_admin = 1 if row_dict.get('is_superadmin') else 0
    role = row_dict.get('role') or ('admin' if is_admin else 'user')
    return {
        "email": email,
        "sid": row_dict.get('sid'),
        "username": row_dict.get('username'),
        "avatar_url": row_dict.get('avatar_url'),
        "theme_color": row_dict.get('theme_color'),
        "is_superadmin": is_admin,
        "created_at": row_dict.get('created_at') if row_dict.get('created_at') is not None else time.time(),
        "pin_hash": row_dict.get('pin_hash'),
        "is_kid_mode": 1 if row_dict.get('is_kid_mode') else 0,
        "role": role,
        "trial_expires_at": row_dict.get('trial_expires_at'),
        "updated_at": float(row_dict.get('updated_at') or 0.0),
    }


def _read_db_users_and_invites(db_path):
    """Lee usuarios e invitaciones de cualquier archivo SQLite sin fallar en discos de solo lectura."""
    if not db_path or not os.path.isfile(db_path):
        return [], []

    abs_db = os.path.abspath(db_path)
    db_uri = Path(abs_db).as_uri()
    attempts = [
        lambda: sqlite3.connect(abs_db, timeout=5.0),
        lambda: sqlite3.connect(f"{db_uri}?mode=ro", uri=True, timeout=5.0),
        lambda: sqlite3.connect(f"{db_uri}?mode=ro&immutable=1", uri=True, timeout=5.0),
    ]
    conn = None
    for opener in attempts:
        try:
            conn = opener()
            conn.row_factory = sqlite3.Row
            tables = {
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            users_rows = []
            invites_rows = []
            if 'users' in tables:
                for r in conn.execute("SELECT * FROM users").fetchall():
                    norm = _normalize_vault_user(dict(r))
                    if norm:
                        users_rows.append(norm)
            if 'invites' in tables:
                for r in conn.execute("SELECT * FROM invites").fetchall():
                    d = dict(r)
                    code = str(d.get('code') or '').strip().upper()
                    if code:
                        d['code'] = code
                        invites_rows.append(d)
            return users_rows, invites_rows
        except sqlite3.Error:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
    return [], []


def _merge_user_into_vault(vault_users, incoming, prefer_on_tie=False):
    norm = _normalize_vault_user(incoming)
    if not norm:
        return False
    key = norm["email"].lower()
    existing = vault_users.get(key)
    if not existing:
        vault_users[key] = norm
        return True

    new_score = _user_record_score(norm)
    old_score = _user_record_score(existing)
    new_updated = float(norm.get('updated_at') or 0.0)
    old_updated = float(existing.get('updated_at') or 0.0)

    # Un registro sin sello de tiempo (DB vieja de otro disco) nunca pisa a uno completo ya guardado,
    # salvo que sea estrictamente más completo.
    stale_incoming = old_updated > 0 and new_updated == 0 and old_score >= 10
    overwrite = (
        new_score > old_score
        or (not stale_incoming and new_score >= old_score and new_updated > old_updated)
        or (not stale_incoming and prefer_on_tie and new_score == old_score and new_score >= 10 and new_updated >= old_updated)
    )

    if overwrite:
        merged = dict(norm)
        merged['updated_at'] = max(old_updated, new_updated)
        # Conservar campos útiles previos si el registro entrante viene sin ellos
        for field in ('avatar_url', 'sid', 'theme_color', 'pin_hash', 'username'):
            if not merged.get(field) and existing.get(field):
                merged[field] = existing[field]
        if existing.get('is_superadmin') and not merged.get('is_superadmin') and new_score < 15:
            merged['is_superadmin'] = 1
            if not merged.get('role') or merged.get('role') == 'user':
                merged['role'] = 'admin'
        vault_users[key] = merged
        return True
    return False


def _merge_invite_into_vault(vault_invites, inv, cleared_at=0.0):
    code = str(inv.get('code') or '').strip().upper()
    if not code:
        return False
    created_at = float(inv.get('created_at') or 0.0)
    if cleared_at > 0 and created_at > 0 and created_at <= cleared_at:
        return False
    existing = vault_invites.get(code)
    normalized = {
        "code": code,
        "created_at": inv.get('created_at') or time.time(),
        "duration_minutes": int(inv.get('duration_minutes') or 0),
        "expires_at": inv.get('expires_at'),
        "is_beta": 1 if inv.get('is_beta') else 0,
        "trial_hours": float(inv.get('trial_hours') or 0),
        "used_at": inv.get('used_at'),
        "used_by": inv.get('used_by'),
    }
    if not existing:
        vault_invites[code] = normalized
        return True
    if normalized.get('used_at') and not existing.get('used_at'):
        vault_invites[code] = normalized
        return True
    return False


def _apply_vault_to_active_db(vault_data):
    """Inserta o repara en DB_PATH los usuarios e invitaciones almacenados en users_vault.json."""
    vault_users = vault_data.get("users") or {}
    vault_invites = vault_data.get("invites") or {}
    deleted_set = {str(e).strip().lower() for e in (vault_data.get("deleted_emails") or []) if e}

    invites_cleared_at = float(vault_data.get("invites_cleared_at") or 0.0)

    if not vault_users and not vault_invites and not deleted_set and invites_cleared_at <= 0:
        return

    conn = get_db()
    c = conn.cursor()
    dirty = False
    try:
        # Purgar usuarios borrados que sigan existiendo en este disco (nunca superadmins)
        for del_email in deleted_set:
            c.execute(
                "DELETE FROM users WHERE email = ? COLLATE NOCASE AND COALESCE(is_superadmin, 0) = 0",
                (del_email,)
            )
            if c.rowcount > 0:
                dirty = True
        for key, vu in vault_users.items():
            if not isinstance(vu, dict) or key in deleted_set:
                continue
            email = vu.get("email")
            if not email:
                continue
            c.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email,))
            existing_row = c.fetchone()
            if not existing_row:
                c.execute("""
                    INSERT INTO users (
                        email, sid, username, avatar_url, theme_color,
                        is_superadmin, created_at, pin_hash, is_kid_mode, role, trial_expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    email,
                    vu.get('sid'),
                    vu.get('username'),
                    vu.get('avatar_url'),
                    vu.get('theme_color'),
                    1 if vu.get('is_superadmin') else 0,
                    vu.get('created_at') or time.time(),
                    vu.get('pin_hash'),
                    1 if vu.get('is_kid_mode') else 0,
                    vu.get('role') or ('admin' if vu.get('is_superadmin') else 'user'),
                    vu.get('trial_expires_at'),
                ))
                dirty = True
            else:
                existing_dict = dict(existing_row)
                synced_fields = ('pin_hash', 'username', 'avatar_url', 'theme_color',
                                 'is_superadmin', 'is_kid_mode', 'role', 'trial_expires_at')

                def _norm_field(name, src):
                    val = src.get(name)
                    if name in ('is_superadmin', 'is_kid_mode'):
                        return 1 if val else 0
                    return val or None

                fields_differ = any(_norm_field(f, vu) != _norm_field(f, existing_dict) for f in synced_fields)
                needs_repair = (
                    (not existing_dict.get('pin_hash') and bool(vu.get('pin_hash')))
                    or (not existing_dict.get('is_superadmin') and bool(vu.get('is_superadmin')))
                    or (_user_record_score(vu) > _user_record_score(existing_dict))
                    or (fields_differ and _user_record_score(vu) >= _user_record_score(existing_dict))
                )
                if needs_repair:
                    c.execute("""
                        UPDATE users SET
                            username = COALESCE(?, username),
                            avatar_url = COALESCE(?, avatar_url),
                            theme_color = COALESCE(?, theme_color),
                            is_superadmin = ?,
                            created_at = COALESCE(created_at, ?),
                            pin_hash = COALESCE(?, pin_hash),
                            is_kid_mode = ?,
                            role = COALESCE(?, role),
                            trial_expires_at = ?
                        WHERE email = ? COLLATE NOCASE
                    """, (
                        vu.get('username') or existing_dict.get('username'),
                        vu.get('avatar_url') or existing_dict.get('avatar_url'),
                        vu.get('theme_color') or existing_dict.get('theme_color'),
                        1 if (vu.get('is_superadmin') or existing_dict.get('is_superadmin')) else 0,
                        vu.get('created_at') or time.time(),
                        vu.get('pin_hash') or existing_dict.get('pin_hash'),
                        1 if vu.get('is_kid_mode') else 0,
                        vu.get('role') or existing_dict.get('role') or ('admin' if vu.get('is_superadmin') else 'user'),
                        vu.get('trial_expires_at'),
                        email,
                    ))
                    dirty = True

        for code, inv in vault_invites.items():
            if not isinstance(inv, dict):
                continue
            c.execute("SELECT code, used_at FROM invites WHERE code = ?", (code,))
            ex_inv = c.fetchone()
            if not ex_inv:
                c.execute("""
                    INSERT OR IGNORE INTO invites (
                        code, created_at, duration_minutes, expires_at, is_beta, trial_hours, used_at, used_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    code,
                    inv.get('created_at') or time.time(),
                    int(inv.get('duration_minutes') or 0),
                    inv.get('expires_at'),
                    1 if inv.get('is_beta') else 0,
                    float(inv.get('trial_hours') or 0),
                    inv.get('used_at'),
                    inv.get('used_by'),
                ))
                dirty = True
            elif inv.get('used_at') and not ex_inv['used_at']:
                c.execute(
                    "UPDATE invites SET used_at = ?, used_by = ? WHERE code = ?",
                    (inv.get('used_at'), inv.get('used_by'), code)
                )
                dirty = True

        if invites_cleared_at > 0:
            c.execute("DELETE FROM invites WHERE COALESCE(created_at, 0) <= ?", (invites_cleared_at,))
            if c.rowcount > 0:
                dirty = True

        if dirty:
            conn.commit()
    finally:
        conn.close()


def sync_users_vault(source_db_paths=None):
    """Sincroniza usuarios e invitaciones entre DBs existentes, users_vault.json y la DB activa."""
    with _VAULT_LOCK:
        vault = _load_users_vault()
        deleted_set = {str(e).strip().lower() for e in vault.get('deleted_emails', []) if e}
        vault_changed = False

        active_abs = os.path.abspath(DB_PATH) if DB_PATH else ''
        historical_candidates = []
        for cand in [
            os.path.join(config.DEFAULT_MEDIA_PATH, 'Kraken Media', 'kraken.db'),
            os.path.join(config.app_data_dir, 'kraken.db'),
            os.path.join(config.DOWNLOAD_FOLDER, 'kraken.db'),
        ]:
            if cand and os.path.abspath(cand) != active_abs and cand not in historical_candidates:
                historical_candidates.append(cand)

        explicit_sources = []
        for cand in (source_db_paths or []):
            if cand and os.path.abspath(cand) != active_abs and cand not in explicit_sources:
                explicit_sources.append(cand)

        cleared_at = float(vault.get('invites_cleared_at') or 0.0)

        def _ingest(db_cand, prefer_on_tie):
            nonlocal vault_changed
            users_rows, invites_rows = _read_db_users_and_invites(db_cand)
            for u in users_rows:
                # Usuarios borrados nunca se reimportan; se purgan al aplicar el vault.
                if u['email'].lower() in deleted_set:
                    continue
                if _merge_user_into_vault(vault['users'], u, prefer_on_tie=prefer_on_tie):
                    vault_changed = True
            for inv in invites_rows:
                if _merge_invite_into_vault(vault['invites'], inv, cleared_at=cleared_at):
                    vault_changed = True

        # 1. Rutas explícitas (p. ej. DB origen al cambiar de carpeta): son la fuente más fresca
        for db_cand in explicit_sources:
            _ingest(db_cand, prefer_on_tie=True)

        # 2. DB activa: no pisa cuentas completas ya conocidas (la DB de un disco viejo puede estar desactualizada)
        if DB_PATH:
            _ingest(DB_PATH, prefer_on_tie=False)

        # 3. Candidatos históricos (solo completan lo que falte)
        for db_cand in historical_candidates:
            _ingest(db_cand, prefer_on_tie=False)

        if vault_changed or not os.path.exists(USERS_VAULT_PATH):
            _save_users_vault(vault)

        # 4. Asegurar que DB_PATH tenga todos los usuarios e invitaciones del vault
        _apply_vault_to_active_db(vault)
        return vault


def persist_active_users_to_vault():
    """Guarda el estado actual de users e invites de DB_PATH en users_vault.json."""
    with _VAULT_LOCK:
        vault = _load_users_vault()
        deleted_set = {str(e).strip().lower() for e in vault.get('deleted_emails', []) if e}
        users_rows, invites_rows = _read_db_users_and_invites(DB_PATH)
        cleared_at = float(vault.get('invites_cleared_at') or 0.0)
        now_ts = time.time()
        for u in users_rows:
            email_key = u['email'].lower()
            u['updated_at'] = now_ts
            if _user_record_score(u) >= 10:
                if email_key in deleted_set:
                    deleted_set.discard(email_key)
                    vault['deleted_emails'] = sorted(deleted_set)
                _merge_user_into_vault(vault['users'], u, prefer_on_tie=True)
            elif email_key not in deleted_set:
                _merge_user_into_vault(vault['users'], u, prefer_on_tie=False)
        for inv in invites_rows:
            _merge_invite_into_vault(vault['invites'], inv, cleared_at=cleared_at)
        _save_users_vault(vault)


def delete_user_from_vault(email):
    """Elimina un usuario borrado de users_vault.json para que no reaparezca al cambiar de disco."""
    key = str(email or '').strip().lower()
    if not key:
        return
    with _VAULT_LOCK:
        vault = _load_users_vault()
        vault['users'].pop(key, None)
        deleted_set = {str(e).strip().lower() for e in vault.get('deleted_emails', []) if e}
        deleted_set.add(key)
        vault['deleted_emails'] = sorted(deleted_set)
        _save_users_vault(vault)


def clear_invites_in_vault():
    """Limpia invitaciones guardadas cuando el administrador invalida todos los códigos."""
    with _VAULT_LOCK:
        vault = _load_users_vault()
        vault['invites'] = {}
        vault['invites_cleared_at'] = time.time()
        _save_users_vault(vault)
