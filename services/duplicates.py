"""Safe, advisory duplicate detection for the local media library."""

import hashlib
import re
import threading
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import config
from services.database import get_db
from services.trash import TrashError, move_to_trash
from utils import validar_path


VARIANT_MARKERS = (
    "acoustic", "acustic", "acustico", "acustica", "live", "remix", "mix", "instrumental",
    "unplugged", "extended", "radio edit", "radio version", "demo",
    "remaster", "remastered", "remasterizado", "version", "edit", "dub", "alternate", "cover",
    "en vivo", "en directo", "karaoke", "rework", "bootleg", "session"
)
_MARKER_RE = re.compile(r"(?:^| )(?:" + "|".join(VARIANT_MARKERS) + r")(?= |$)")
MAX_DURATION_SPREAD = 2  # segundos entre la copia más corta y la más larga de un grupo

SCAN_STATUS = {
    "active": False,
    "stage": "idle",
    "percent": 0,
    "groups": 0,
    "items": 0,
    "error": None,
    "missing": 0,
    "unreadable": 0,
    "problems": [],
    "finished_at": None,
}
_SCAN_LOCK = threading.Lock()


def _set_status(**values):
    with _SCAN_LOCK:
        SCAN_STATUS.update(values)


def get_scan_status():
    with _SCAN_LOCK:
        return dict(SCAN_STATUS)


def _normalize(value):
    """Texto comparable: sin mayúsculas, signos ni acentos latinos, pero con cualquier alfabeto intacto."""
    out = []
    latin = False
    for ch in unicodedata.normalize("NFKD", str(value or "").casefold()):
        if unicodedata.combining(ch):
            # Un acento latino sobra; en japonés, coreano o cirílico la marca forma parte de la letra
            if not latin:
                out.append(ch)
            continue
        latin = ch.isalpha() and "LATIN" in unicodedata.name(ch, "")
        out.append(ch if unicodedata.category(ch)[0] in "LNM" else " ")
    text = " ".join("".join(out).split())
    # Títulos hechos solo de signos ("★", "???"): se comparan tal cual
    return unicodedata.normalize("NFC", text) or " ".join(str(value or "").casefold().split())


def _strip_track_number(value):
    """Quita "01 - ", "1. ", "03 " o "1-04 "; deja títulos como "7 Years", "99 Luftballons" o "19-2000"."""
    text = str(value or "").strip()
    match = re.match(r"(?:\d{1,2}-\d{2}[\s._-]+|0\d{1,2}[\s._)-]+|\d{1,3}\s*[.)]\s+|\d{1,3}\s+[-–—]\s+)(.*)$", text, re.S)
    return match.group(1) if match and any(ch.isalpha() for ch in match.group(1)) else text


def _stem(row):
    return Path(str(row["filename"] or row["rel_path"] or "")).stem


def _song_title(row):
    return _normalize(_strip_track_number(row["title"] or _stem(row)))


def _text_has_variant(value):
    """"Tema (Live)", "Tema - Live at Wembley" o "Tema Remix" son otra versión; "Live Forever" es un título."""
    text = str(value or "")
    inside = re.findall(r"[(\[{]([^)\]}]*)[)\]}]", text)
    outside = re.sub(r"[(\[{][^)\]}]*[)\]}]", " ", text)
    pieces = inside + re.split(r"\s[-–—]\s", outside)[1:]
    if any(_MARKER_RE.search(_normalize(piece)) for piece in pieces):
        return True
    words = _normalize(outside)
    return any(words.endswith(" " + marker) for marker in VARIANT_MARKERS)


def _has_variant_marker(row):
    title, artist = _song_title(row), _normalize(row["artist"])
    if row["title"] and _text_has_variant(_strip_track_number(row["title"])):
        return True
    if _text_has_variant(row["album"]) or re.search(r"\blive (?:at|in|from|on)\b|\b(?:unplugged|karaoke)\b", _normalize(row["album"])):
        return True
    # Del nombre del archivo solo cuenta lo que sobra después de quitar artista y título
    rest = " " + _normalize(_strip_track_number(_stem(row))) + " "
    if row["title"]:
        for known in (title, artist):
            if known:
                rest = rest.replace(" " + known + " ", " ", 1)
        return bool(_MARKER_RE.search(rest.rstrip()))
    name = _strip_track_number(_stem(row))
    head, dash, tail = name.partition(" - ")
    return _text_has_variant(tail if dash and _normalize(head) == artist else name)


def _file_path(rel_path):
    """Ruta absoluta dentro de la biblioteca; ValueError si se sale de ella."""
    parts = [p for p in str(rel_path or "").replace("\\", "/").split("/") if p]
    if not parts:
        raise ValueError("Ruta vacía")
    validar_path("/".join(parts))
    return Path(config.DOWNLOAD_FOLDER).joinpath(*parts)


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _add_candidate(cursor, group_key, row, kind, confidence, reason, content_hash, decision):
    cursor.execute(
        """INSERT OR REPLACE INTO duplicate_candidates
           (group_key, media_id, kind, confidence, reason, content_hash, decision, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (group_key, row["id"], kind, confidence, reason, content_hash, decision, time.time()),
    )


def _cluster_by_duration(entries):
    """Grupos cuya diferencia total no pasa del límite: 180, 182 y 184 no acaban juntas."""
    clusters = []
    for row, duration in sorted(entries, key=lambda item: item[1]):
        if not clusters or duration - clusters[-1][0][1] > MAX_DURATION_SPREAD:
            clusters.append([])
        clusters[-1].append((row, duration))
    return clusters


def scan_duplicates():
    """Build exact and probable audio duplicate candidates without changing media files."""
    _set_status(active=True, stage="loading", percent=1, groups=0, items=0, error=None,
                missing=0, unreadable=0, problems=[])
    conn = None
    missing, unreadable, problems = 0, 0, []

    def note_problem(row, exc):
        if len(problems) < 20:
            problems.append(f'{row["rel_path"]}: {exc}')

    try:
        if not Path(config.DOWNLOAD_FOLDER).is_dir():
            raise RuntimeError("No se encuentra la carpeta de la biblioteca. ¿Está conectado el disco?")
        conn = get_db()
        rows = conn.execute(
            """SELECT id, rel_path, filename, title, artist, album, duration_sec
               FROM media WHERE media_type = 'audio'"""
        ).fetchall()

        # El tamaño se lee del disco: el de la base puede estar desactualizado.
        by_size = defaultdict(list)
        marks, paths, seen_files = {}, {}, set()
        for index, row in enumerate(rows):
            try:
                path = _file_path(row["rel_path"])
                stat = path.stat()
            except FileNotFoundError:
                missing += 1
                continue
            except (OSError, ValueError) as exc:
                unreadable += 1
                note_problem(row, exc)
                continue
            if stat.st_ino:
                if (stat.st_dev, stat.st_ino) in seen_files:
                    continue  # otra ruta al mismo archivo: no es una copia
                seen_files.add((stat.st_dev, stat.st_ino))
            marks[row["id"]] = "stat:%d:%d" % (stat.st_size, stat.st_mtime_ns)
            paths[row["id"]] = path
            if stat.st_size > 0:
                by_size[stat.st_size].append(row)
            if index % 200 == 0:
                _set_status(percent=1 + int(index / len(rows) * 4), missing=missing, unreadable=unreadable)
        if rows and not paths:
            raise RuntimeError("No se encontró ningún archivo de la biblioteca. ¿Está conectado el disco?")

        _set_status(stage="hashing", percent=5, missing=missing, unreadable=unreadable)
        hashes = {}
        exact_groups = defaultdict(list)
        to_hash = [row for items in by_size.values() if len(items) > 1 for row in items]
        for index, row in enumerate(to_hash, 1):
            try:
                file_hash = _sha256(paths[row["id"]])
                hashes[row["id"]] = file_hash
                exact_groups[file_hash].append(row)
            except OSError as exc:
                unreadable += 1
                note_problem(row, exc)
            _set_status(percent=min(55, 5 + int(index / len(to_hash) * 50)), unreadable=unreadable)

        # Lo que ya decidió el usuario sigue valiendo mientras el archivo sea el mismo
        decisions = {}
        for old in conn.execute(
                "SELECT media_id, kind, content_hash, decision, created_at FROM duplicate_candidates WHERE decision IS NOT NULL"):
            decisions[(old["media_id"], old["kind"])] = old

        def decision_for(row, kind, fingerprint):
            old = decisions.get((row["id"], kind))
            if not old:
                return None
            if old["content_hash"]:
                return old["decision"] if old["content_hash"] == fingerprint else None
            # Análisis anteriores no guardaban la marca de los posibles duplicados
            changed_at = int(marks[row["id"]].rsplit(":", 1)[1]) / 1e9
            try:
                return old["decision"] if changed_at <= float(old["created_at"]) else None
            except (TypeError, ValueError):
                return None

        conn.execute("DELETE FROM duplicate_candidates")
        group_count = 0
        item_count = 0
        cursor = conn.cursor()

        for file_hash, items in exact_groups.items():
            if len(items) < 2:
                continue
            group_key = "exact:" + file_hash
            for row in items:
                _add_candidate(cursor, group_key, row, "exact", 1.0, "Mismo contenido byte a byte",
                               file_hash, decision_for(row, "exact", file_hash))
                item_count += 1
            group_count += 1

        _set_status(stage="comparing", percent=65)
        probable_groups = defaultdict(list)
        for row in rows:
            duration = float(row["duration_sec"] or 0)
            if row["id"] not in paths or duration <= 0:
                continue  # sin duración conocida no hay con qué comparar
            title = _song_title(row)
            artist = _normalize(row["artist"])
            if title and artist and not _has_variant_marker(row):
                probable_groups[(artist, title)].append((row, duration))

        for key, entries in probable_groups.items():
            if len(entries) < 2:
                continue
            for cluster_index, cluster in enumerate(_cluster_by_duration(entries)):
                if len(cluster) < 2:
                    continue
                # Exact groups already provide the stronger classification.
                non_exact = []
                for row, _duration in cluster:
                    row_hash = hashes.get(row["id"])
                    if not any(row_hash and row_hash == hashes.get(other["id"])
                               for other, _ in cluster if other["id"] != row["id"]):
                        non_exact.append(row)
                if len(non_exact) < 2:
                    continue
                group_key = "probable:%s:%s:%s" % (key[0], key[1], cluster_index)
                for other in non_exact:
                    mark = marks[other["id"]]
                    _add_candidate(cursor, group_key, other, "probable", 0.82,
                                   "Mismo artista, título y duración aproximada", mark,
                                   decision_for(other, "probable", mark))
                group_count += 1
                item_count += len(non_exact)

        conn.commit()
        _set_status(active=False, stage="done", percent=100, groups=group_count, items=item_count,
                    missing=missing, unreadable=unreadable, problems=problems, finished_at=time.time())
        return {"groups": group_count, "items": item_count, "missing": missing, "unreadable": unreadable}
    except Exception as exc:
        if conn:
            conn.rollback()
        _set_status(active=False, stage="error", error=str(exc), missing=missing, unreadable=unreadable,
                    problems=problems, finished_at=time.time())
        raise
    finally:
        if conn:
            conn.close()


def start_scan():
    with _SCAN_LOCK:
        if SCAN_STATUS["active"]:
            return False
        SCAN_STATUS.update({"active": True, "stage": "starting", "percent": 0,
                            "groups": 0, "items": 0, "error": None})
    threading.Thread(target=scan_duplicates, name="duplicate-scan", daemon=True).start()
    return True


# ─── Qué copia conviene conservar ────────────────────────────────────────────

LOSSLESS_EXTS = {'.flac', '.wav', '.aif', '.aiff', '.alac', '.ape', '.wv'}
LOSSLESS_CODECS = {'flac', 'alac', 'wav', 'pcm', 'ape', 'wavpack'}
_TAG_FIELDS = ('title', 'artist', 'album', 'genre')
_EMPTY_TAGS = {'', 'unknown', 'desconocido', 'artista desconocido', 'sin album', 'sin álbum', 'unknown artist', 'unknown album'}


def quality_info(row):
    """Datos para comparar copias: si existe, si es sin pérdida, su bitrate y sus etiquetas."""
    ext = Path(str(row['filename'] or row['rel_path'] or '')).suffix.lower()
    codec = str(row['audio_codec'] or '').lower()
    try:
        path = _file_path(row['rel_path'])
        size = path.stat().st_size if path.is_file() else None
    except (OSError, ValueError):
        size = None
    bitrate = int(row['bit_rate'] or 0)
    duration = float(row['duration_sec'] or 0)
    if bitrate <= 0 and size and duration > 0:
        bitrate = int(size * 8 / duration)
    return {
        'exists': size is not None,
        'real_size': size,
        'format': ext.lstrip('.').upper() or codec.upper(),
        'lossless': ext in LOSSLESS_EXTS or codec in LOSSLESS_CODECS or codec.startswith('pcm'),
        'bitrate_kbps': int(round(bitrate / 1000)),
        'tag_count': sum(str(row[f] or '').strip().lower() not in _EMPTY_TAGS for f in _TAG_FIELDS),
    }


def keeper_rank(row, info, kept=False):
    """Orden de preferencia (menor es mejor) para sugerir la copia que se conserva."""
    return (not info['exists'], not kept, bool(row['is_hidden']), not info['lossless'],
            -info['bitrate_kbps'], -info['tag_count'], len(str(row['rel_path'] or '')), str(row['rel_path'] or ''))


# ─── Borrado comprobado ──────────────────────────────────────────────────────

# Un borrado a la vez: dos peticiones cruzadas no pueden borrar cada una la copia que conserva la otra.
DELETE_LOCK = threading.RLock()


def _stat_signature(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns


def _path_forms(rel_path):
    raw = str(rel_path or '')
    slash = raw.replace('\\', '/')
    return tuple(dict.fromkeys((raw, slash, slash.replace('/', '\\'))))


def transfer_references(conn, old, new):
    """
    Pasa a la copia conservada (`new`) lo que apuntaba a la que se borra (`old`) y quita su ficha.
    No confirma la transacción: lo hace quien llama, cuando el archivo ya está en la Papelera.
    """
    c = conn.cursor()
    olds = _path_forms(old['rel_path'])
    marks = ','.join('?' * len(olds))
    target = new['rel_path']
    news = _path_forms(target)
    new_marks = ','.join('?' * len(news))
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def columns(table):
        return {r[1] for r in c.execute(f'PRAGMA table_info({table})')} if table in tables else set()

    # Playlists: se conserva el puesto, y si la otra copia ya estaba en la lista no se repite
    cols = columns('playlist_items')
    col = next((x for x in ('media_path', 'rel_path', 'track_path') if x in cols), None)
    if col:
        present = {r[0] for r in c.execute(f'SELECT playlist_id FROM playlist_items WHERE {col} IN ({new_marks})', news)}
        for item_id, playlist_id in c.execute(
                f'SELECT rowid, playlist_id FROM playlist_items WHERE {col} IN ({marks}) ORDER BY rowid', olds).fetchall():
            if playlist_id in present:
                c.execute('DELETE FROM playlist_items WHERE rowid = ?', (item_id,))
            else:
                c.execute(f'UPDATE playlist_items SET {col} = ? WHERE rowid = ?', (target, item_id))
                present.add(playlist_id)

    cols = columns('play_history')
    if {'user_email', 'played_at', 'media_path'} <= cols:
        c.execute(f"""DELETE FROM play_history WHERE media_path IN ({marks}) AND EXISTS (
                SELECT 1 FROM play_history k WHERE k.media_path IN ({new_marks})
                AND k.user_email IS play_history.user_email AND k.played_at IS play_history.played_at)""", olds + news)
    for table, names in (('play_history', ('media_path', 'track_path')), ('user_activity_log', ('media_path',))):
        for name in names:
            if name in columns(table):
                c.execute(f'UPDATE {table} SET {name} = ? WHERE {name} IN ({marks})', (target,) + olds)

    if 'user_favorites' in tables:
        for fav in c.execute(f'SELECT rowid, user_email, is_favorite FROM user_favorites WHERE media_path IN ({marks})', olds).fetchall():
            same = c.execute(f'SELECT rowid, is_favorite FROM user_favorites WHERE user_email = ? AND media_path IN ({new_marks})',
                             (fav[1],) + news).fetchone()
            if same:
                if (fav[2] or 0) > (same[1] or 0):
                    c.execute('UPDATE user_favorites SET is_favorite = ? WHERE rowid = ?', (fav[2], same[0]))
                c.execute('DELETE FROM user_favorites WHERE rowid = ?', (fav[0],))
            else:
                c.execute('UPDATE user_favorites SET media_path = ? WHERE rowid = ?', (target, fav[0]))

    if 'user_watchlist' in tables:
        c.execute(f'UPDATE user_watchlist SET media_path = ? WHERE media_path IN ({marks})', (target,) + olds)
        c.execute(f'UPDATE OR IGNORE user_watchlist SET item_key = ? WHERE item_key IN ({marks})', (target,) + olds)
        c.execute(f'DELETE FROM user_watchlist WHERE item_key IN ({marks})', olds)

    if 'user_progress' in tables:
        for row in c.execute('SELECT rowid, user_email, last_watched FROM user_progress WHERE media_id = ?', (old['id'],)).fetchall():
            same = c.execute('SELECT rowid, last_watched FROM user_progress WHERE user_email = ? AND media_id = ?',
                             (row[1], new['id'])).fetchone()
            if same and (same[1] or 0) >= (row[2] or 0):
                c.execute('DELETE FROM user_progress WHERE rowid = ?', (row[0],))
                continue
            if same:
                c.execute('DELETE FROM user_progress WHERE rowid = ?', (same[0],))
            c.execute('UPDATE user_progress SET media_id = ? WHERE rowid = ?', (new['id'], row[0]))

    if 'shared_links' in tables:
        c.execute('UPDATE shared_links SET media_id = ? WHERE media_id = ?', (new['id'], old['id']))

    c.execute("""UPDATE media SET
            rating = CASE WHEN COALESCE(rating, 0) = 0 THEN ? ELSE rating END,
            play_count = COALESCE(play_count, 0) + ?,
            last_played = NULLIF(MAX(COALESCE(last_played, 0), ?), 0)
        WHERE id = ?""", (old['rating'] or 0, old['play_count'] or 0, old['last_played'] or 0, new['id']))
    c.execute('DELETE FROM duplicate_candidates WHERE media_id = ?', (old['id'],))
    c.execute('DELETE FROM media WHERE id = ?', (old['id'],))


def _why_not_identical(old_path, keep_path, hashes):
    """Motivo por el que no se puede borrar `old_path`, o None si es idéntico a la copia conservada."""
    if not keep_path.is_file():
        return 'La copia que se iba a conservar ya no está en el disco'
    if not old_path.is_file():
        return 'El archivo ya no está en el disco'
    if old_path.samefile(keep_path):
        return 'Es el mismo archivo que la copia conservada, no otra copia'
    before = _stat_signature(old_path)
    if before[0] != _stat_signature(keep_path)[0]:
        return 'Ya no es idéntico a la copia conservada'
    for path in (keep_path, old_path):
        signature = _stat_signature(path)
        if hashes.get(path, (None,))[0] != signature:
            hashes[path] = (signature, _sha256(path))
    if hashes[old_path][1] != hashes[keep_path][1]:
        return 'Ya no es idéntico a la copia conservada'
    # Nada debe haber cambiado mientras se leían
    if _stat_signature(old_path) != hashes[old_path][0] or _stat_signature(keep_path) != hashes[keep_path][0]:
        return 'El archivo cambió mientras se comprobaba'
    return None


def _why_not_reviewed(conn, old, new, old_path, keep_path):
    """Lo mismo para un "posible duplicado", que no es idéntico: ambos deben seguir como en el análisis."""
    if not keep_path.is_file():
        return 'La copia que se iba a conservar ya no está en el disco'
    if not old_path.is_file():
        return 'El archivo ya no está en el disco'
    if old_path.samefile(keep_path):
        return 'Es el mismo archivo que la copia conservada, no otra copia'
    pair = conn.execute("""SELECT a.content_hash, b.content_hash FROM duplicate_candidates a
        JOIN duplicate_candidates b ON a.group_key = b.group_key
        WHERE a.kind = 'probable' AND a.media_id = ? AND b.media_id = ?""", (old['id'], new['id'])).fetchone()
    if not pair:
        return 'Ya no figuran juntos en el análisis. Vuelve a analizar la biblioteca'
    if pair[0] != file_mark(old_path) or pair[1] != file_mark(keep_path):
        return 'Alguna de las copias cambió después del análisis. Vuelve a analizar la biblioteca'
    return None


def file_mark(path):
    """Marca barata de un archivo: cambia si se modifica su contenido."""
    return 'stat:%d:%d' % _stat_signature(path)


def delete_duplicates(groups, allow_different=False, on_deleted=None):
    """
    Envía copias a la Papelera comprobando cada una justo antes de borrarla.

    `groups`: [{'keep_id': id, 'delete_ids': [id, ...]}]. La copia conservada de cualquier grupo nunca se
    borra, aunque venga en la lista. `allow_different` permite un único "posible duplicado" confirmado a mano.
    `on_deleted(conn, vieja, conservada)` limpia lo que no está en la base (carátulas, archivos JSON).
    """
    plan = []
    for group in groups or []:
        keep_id = int(group['keep_id'])
        plan.append((keep_id, list(dict.fromkeys(int(i) for i in group.get('delete_ids') or []))))
    if allow_different and sum(len(ids) for _, ids in plan) != 1:
        raise ValueError('Los posibles duplicados se borran de uno en uno')
    protected = {keep_id for keep_id, _ in plan}
    results, hashes = [], {}

    with DELETE_LOCK:
        conn = get_db()
        try:
            def fetch(media_id):
                return conn.execute("SELECT * FROM media WHERE id = ? AND media_type = 'audio'", (media_id,)).fetchone()

            for keep_id, delete_ids in plan:
                for media_id in delete_ids:
                    result = {'id': media_id, 'path': '', 'ok': False, 'status': 'skipped', 'message': ''}
                    results.append(result)
                    trashed = False
                    try:
                        old = fetch(media_id)
                        new = fetch(keep_id)
                        result['path'] = old['rel_path'] if old else ''
                        if media_id in protected:
                            result.update(status='kept', message='Es la copia que se conserva: no se borró')
                            continue
                        if not old or not new:
                            result['message'] = ('El archivo ya no está en la biblioteca' if not old
                                                 else 'La copia que se iba a conservar ya no está en la biblioteca')
                            continue
                        if conn.execute("SELECT 1 FROM duplicate_candidates WHERE media_id = ? AND decision = 'keep'", (media_id,)).fetchone():
                            result.update(status='kept', message='Marcaste este archivo para conservarlo')
                            continue
                        old_path, keep_path = _file_path(old['rel_path']), _file_path(new['rel_path'])
                        problem = (_why_not_reviewed(conn, old, new, old_path, keep_path) if allow_different
                                   else _why_not_identical(old_path, keep_path, hashes))
                        if problem:
                            result['message'] = problem
                            continue
                        # Primero se prepara la base y al final se mueve el archivo: si la Papelera falla, no cambia nada
                        conn.execute('BEGIN IMMEDIATE')
                        transfer_references(conn, old, new)
                        move_to_trash(old_path)
                        trashed = True
                        conn.commit()
                        result.update(ok=True, status='deleted', message='En la Papelera', kept_path=new['rel_path'])
                    except TrashError as exc:
                        conn.rollback()
                        result.update(status='error', message=str(exc))
                    except Exception as exc:
                        conn.rollback()
                        where = ' El archivo está en la Papelera, pero no se actualizó la biblioteca' if trashed else ' No se borró'
                        result.update(status='error', message=f'{exc}.{where}')
                    if result['ok'] and on_deleted:
                        try:
                            on_deleted(conn, old, new)
                        except Exception as exc:
                            print(f'[Duplicados] Limpieza pendiente de {result["path"]}: {exc}')
        finally:
            conn.close()
    return results
