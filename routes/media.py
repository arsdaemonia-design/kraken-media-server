from flask import Blueprint, request, send_file, Response, render_template_string, make_response
import os
import re
import threading
import mimetypes
import unicodedata
from pathlib import Path
from urllib.parse import unquote
import config
from services.subtitles import normalize_srt, normalize_vtt
from services.offline_template import inject_offline_template

media_bp = Blueprint("media", __name__)

CHUNK_SIZE = 1024 * 1024  # 1 MB por bloque para streaming constante en RAM

_BLOCKED_MEDIA_EXTENSIONS = {
    '.db', '.db-wal', '.db-shm', '.db-journal', '.sqlite', '.sqlite3',
    '.json', '.py', '.pyc', '.pyo', '.spotdl', '.bak', '.log',
    '.ini', '.cfg', '.env', '.pem', '.key',
}


@media_bp.route('/')
def index():
    # Carga el template aplicando también la inyección PWA/Offline para Windows y app.py
    template_path = os.path.join(config.BASE_DIR, 'templates', 'index.html')
    with open(template_path, 'r', encoding='utf-8') as f:
        html = f.read()
    html = html.replace('<head>', '<head>\n<script>window.MY_EMAIL = window.MY_EMAIL || "";</script>', 1)
    html = inject_offline_template(html)
    response = make_response(html)
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@media_bp.route('/sw.js')
def serve_sw():
    sw_path = os.path.join(config.BASE_DIR, 'sw.js')
    if os.path.isfile(sw_path):
        response = send_file(sw_path, mimetype='application/javascript')
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        return response
    return "Service Worker not found", 404

_INTERNAL_BLOCKED_DIRS = {'_tmp', '_internal', '__pycache__'}

# Archivos que acompañan a un video/canción: no tienen fila propia, heredan la restricción del título.
_SIDECAR_EXTENSIONS = {
    '.srt', '.vtt', '.ass', '.ssa', '.sub', '.lrc', '.txt', '.nfo',
    '.jpg', '.jpeg', '.png', '.webp', '.gif',
}


def canonical_rel_path(rel_path):
    """Ruta relativa sin '//', '.', '..' ni barras invertidas (no cambia mayúsculas)."""
    out = []
    for part in str(rel_path or '').replace('\\', '/').split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            if out:
                out.pop()
            continue
        out.append(part)
    return '/'.join(out)


def _rel_match_key(rel_path):
    """Clave de comparación equivalente a la del disco (APFS/exFAT/NTFS ignoran mayúsculas y forma Unicode)."""
    folded = unicodedata.normalize('NFC', canonical_rel_path(rel_path)).casefold()
    return unicodedata.normalize('NFC', folded)


_PATH_INDEX = {'tag': None, 'by_key': {}, 'by_stem': {}}
_PATH_INDEX_LOCK = threading.Lock()


def _media_path_index(conn):
    """
    Rutas de la biblioteca ya normalizadas, en memoria. Se rehace solo cuando cambia alguna ruta
    (contador `media_path_version`); sin ese contador se recalcula siempre, nunca se usa algo viejo.
    """
    try:
        # El contador se lee antes que las rutas: si algo cambia entre medias, la próxima petición rehace el índice.
        version = conn.execute("SELECT v FROM media_path_version WHERE id = 1").fetchone()
        db_file = conn.execute("PRAGMA database_list").fetchone()[2]
        tag = (db_file, version[0]) if version and db_file else None
    except Exception:
        tag = None
    with _PATH_INDEX_LOCK:
        if tag is not None and _PATH_INDEX['tag'] == tag:
            return _PATH_INDEX['by_key'], _PATH_INDEX['by_stem']
        by_key, by_stem = {}, {}
        for pos, row in enumerate(conn.execute("SELECT id, rel_path FROM media").fetchall()):
            row_key = _rel_match_key(row['rel_path'])
            by_key.setdefault(row_key, []).append((pos, row['id']))
            by_stem.setdefault(os.path.splitext(row_key)[0], []).append((pos, row['id']))
        _PATH_INDEX.update(tag=tag, by_key=by_key, by_stem=by_stem)
        return by_key, by_stem


def find_media_rows(conn, rel_path):
    """
    Filas de `media` que corresponden a una ruta pedida, sin que un cambio de mayúsculas,
    '//' o la forma Unicode las oculte. Para subtítulos/imágenes devuelve las del título que acompañan.
    """
    canon = canonical_rel_path(rel_path)
    if not canon:
        return []
    ext = os.path.splitext(canon)[1].lower()
    is_sidecar = ext in _SIDECAR_EXTENSIONS
    if not is_sidecar:
        forms = {canon, unicodedata.normalize('NFC', canon), unicodedata.normalize('NFD', canon)}
        forms |= {f.replace('/', '\\') for f in forms}
        marks = ','.join('?' for _ in forms)
        rows = conn.execute(f"SELECT * FROM media WHERE rel_path IN ({marks})", tuple(forms)).fetchall()
        if rows:
            return rows

    key = _rel_match_key(canon)
    by_key, by_stem = _media_path_index(conn)
    if is_sidecar:
        # "Peli.es.srt" acompaña a "Peli" y a "Peli.es": se prueba cada corte en un punto.
        hits = [hit for i, ch in enumerate(key) if ch == '.' for hit in by_stem.get(key[:i], ())]
    else:
        hits = by_key.get(key, [])
    ids = [media_id for _pos, media_id in sorted(hits)]
    rows = []
    for media_id in ids[:50]:
        found = conn.execute("SELECT * FROM media WHERE id = ?", (media_id,)).fetchone()
        if found:
            rows.append(found)
    return rows


def _authorize_media_access(norm_rel, require_login=True):
    """
    Valida expiración de sesión, Bóveda +18, is_hidden y Modo Niños para descargas directas.
    Si no se puede comprobar (error de BD) o el archivo no está en la biblioteca, se niega.
    """
    import time as _time
    import state
    from services.auth import get_user_from_request
    from services.video_tagger import is_kid_safe_video
    from routes.api import _get_token_expiry_status, _check_header_master_pin, _is_direct_local_request, _get_client_ip
    from services.database import get_db

    norm_rel = canonical_rel_path(norm_rel)

    is_exp, exp_msg = _get_token_expiry_status(request)
    if is_exp:
        return False, (exp_msg or "Sesión expirada", 403)

    stream_tok = (request.args.get('token') or request.args.get('stoken') or '').strip()
    if stream_tok and state.is_stream_key_revoked(f"token:{stream_tok}"):
        return False, ("Reproducción detenida por el administrador", 403)
    tok_data = state.STREAM_TOKENS.get(stream_tok) if stream_tok else None
    if tok_data and _time.time() > tok_data.get('expires', 0):
        state.STREAM_TOKENS.pop(stream_tok, None)
        tok_data = None

    pin = (request.headers.get('X-Master-Pin') or request.args.get('pin') or '').strip()
    has_valid_pin = _check_header_master_pin(pin)

    user_email = get_user_from_request(request)
    if user_email and state.is_stream_key_revoked(f"media:{user_email.lower()}:{norm_rel.lower()}"):
        return False, ("Reproducción detenida por el administrador", 403)
    client_ip = _get_client_ip()
    if client_ip and state.is_stream_key_revoked(f"media_ip:{client_ip}:{norm_rel.lower()}"):
        return False, ("Reproducción detenida por el administrador", 403)
    is_proxied_remote = any(
        request.headers.get(h)
        for h in ('CF-Connecting-IP', 'X-Forwarded-For', 'CF-Ray', 'Forwarded', 'X-Real-IP')
    )
    if require_login and is_proxied_remote and not user_email and not tok_data and not has_valid_pin:
        return False, ("Autenticación requerida", 401)
    is_direct_local = _is_direct_local_request() and not request.headers.get('Authorization')

    conn = None
    try:
        conn = get_db()
        rows = find_media_rows(conn, norm_rel)
        is_adult = any(bool(r['is_adult']) for r in rows)
        is_hidden = any(bool(r['is_hidden']) for r in rows)

        is_kid = False
        is_admin = False
        if user_email:
            u_row = conn.execute(
                "SELECT is_kid_mode, is_superadmin FROM users WHERE email = ? COLLATE NOCASE",
                (user_email,),
            ).fetchone()
            if u_row:
                is_kid = bool(u_row['is_kid_mode'])
                is_admin = bool(u_row['is_superadmin'])

        if not rows and os.path.splitext(norm_rel)[1].lower() not in _SIDECAR_EXTENSIONS:
            # Fuera de la biblioteca no hay clasificación que comprobar: solo administrador o equipo local.
            if (is_admin and not is_kid) or is_direct_local:
                return True, None
            return False, ("No encontrado", 404)

        # Mismo filtro que el catálogo infantil: lo que no se muestra tampoco se abre por su dirección
        kid_blocked = is_adult or is_hidden or any(
            r['media_type'] == 'video' and not is_kid_safe_video(r) for r in rows
        )
        if is_kid and kid_blocked:
            return False, ("Contenido restringido en Modo Niños", 403)

        # Token de reproducción de este mismo título, emitido tras validar el PIN maestro
        tok_ok = bool(
            tok_data
            and str(tok_data.get('id')) in {str(r['id']) for r in rows}
            and tok_data.get('adult_authorized')
        )
        if is_hidden and not (tok_ok or is_admin or has_valid_pin or is_direct_local):
            return False, ("Contenido privado", 403)

        if is_adult:
            if not (tok_ok or has_valid_pin or is_admin or is_direct_local):
                return False, ("Se requiere PIN maestro para contenido +18", 403)
    except Exception as exc:
        print(f"⚠️ No se pudo comprobar el acceso a {norm_rel}: {exc}")
        return False, ("Recurso temporalmente no disponible", 503)
    finally:
        if conn:
            conn.close()
    return True, None


@media_bp.route('/stream/<path:filename>')
@media_bp.route('/descargas/<path:filename>')
def serve_file(filename):
    try:
        decoded = unquote(filename).lstrip('/\\')
        base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
        requested = (base_dir / decoded).resolve()
        
        # Evita directory traversal
        requested.relative_to(base_dir)

        rel_parts = [p for p in decoded.replace('\\', '/').split('/') if p]
        low_name = requested.name.lower()
        low_ext = requested.suffix.lower()

        def _is_blocked_dot_segment(seg):
            if seg in ('.', '..') or seg.startswith('._'):
                return True
            # Permitir títulos legítimos que empiezan con puntos suspensivos ("...Baby One More Time", "...And Justice For All")
            if seg.startswith('...') and len(seg) > 3 and seg[3] != '.':
                return False
            return seg.startswith('.')

        if (
            any(_is_blocked_dot_segment(part) or part.lower() in _INTERNAL_BLOCKED_DIRS for part in rel_parts)
            or low_name.startswith('kraken.db')
            or '.bak_genres_' in low_name
            or low_ext in _BLOCKED_MEDIA_EXTENSIONS
        ):
            return "Acceso denegado", 403
    except ValueError:
        return "Acceso denegado", 403
    except Exception as e:
        print("Intento inválido en serve_file:", e)
        return "Acceso denegado", 403

    norm_rel = decoded.replace('\\', '/').lstrip('/')
    allowed, err_resp = _authorize_media_access(norm_rel)
    if not allowed:
        return err_resp

    try:
        if not requested.exists():
            base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
            resolved_alt = None
            for form in ('NFC', 'NFD'):
                cand_rel = unicodedata.normalize(form, decoded)
                if cand_rel == decoded:
                    continue
                try:
                    cand = (base_dir / cand_rel).resolve()
                    cand.relative_to(base_dir)
                    if cand.exists():
                        resolved_alt = cand
                        break
                except Exception:
                    continue
            if resolved_alt is not None:
                requested = resolved_alt
            else:
                return "No encontrado", 404

        if requested.suffix.lower() in ('.srt', '.vtt'):
            raw = requested.read_bytes()
            if raw.startswith(b'\xef\xbb\xbf'):
                raw = raw[3:]
            try:
                text_utf8 = raw.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    text_utf8 = raw.decode('cp1252')
                except UnicodeDecodeError:
                    text_utf8 = raw.decode('latin-1', errors='replace')
            if requested.suffix.lower() == '.srt':
                text_utf8 = normalize_srt(text_utf8)
            else:
                text_utf8 = normalize_vtt(text_utf8)
            sub_mime = 'text/vtt; charset=utf-8' if requested.suffix.lower() == '.vtt' else 'text/plain; charset=utf-8'
            resp = Response(text_utf8.encode('utf-8'), mimetype=sub_mime)
            resp.headers['Access-Control-Allow-Origin'] = '*'
            resp.headers['Cache-Control'] = 'no-cache'
            return resp

        mime_type = _resolve_media_mime(requested)
        return serve_file_with_range(requested, mime_type)
    except OSError as e:
        print("Error de lectura en serve_file:", e)
        return "Recurso temporalmente no disponible", 503
    except Exception as e:
        print("Error inesperado en serve_file:", e)
        return "Error interno de streaming", 500


def _resolve_media_mime(p: Path) -> str:
    """Tipo del archivo. También lo usan los enlaces compartidos y los invitados de las Salas (routes/api.py)."""
    ext = p.suffix.lower()
    override = {
        '.m4a': 'audio/mp4',
        '.mp3': 'audio/mpeg',
        '.aac': 'audio/aac',
        '.ogg': 'audio/ogg',
        '.opus': 'audio/ogg',
        '.flac': 'audio/flac',
        '.wav': 'audio/wav',
    }.get(ext)
    return override or mimetypes.guess_type(str(p))[0] or 'application/octet-stream'


def serve_file_with_range(requested: Path, mime_type: str):
    """Sirve un archivo local con soporte completo HTTP 206 Partial Content / Accept-Ranges."""
    range_header = request.headers.get('Range')
    if not range_header:
        response = send_file(str(requested), mimetype=mime_type, conditional=True)
        response.headers['Accept-Ranges'] = 'bytes'
        response.headers['Access-Control-Allow-Origin'] = '*'
        return response

    size = requested.stat().st_size
    match = re.match(r'bytes=(\d*)-(\d*)', range_header)
    if not match or (not match.group(1) and not match.group(2)):
        resp416 = Response("Invalid Range", 416)
        resp416.headers['Content-Range'] = f'bytes */{size}'
        return resp416

    if not match.group(1):
        suffix_len = int(match.group(2))
        start = max(0, size - suffix_len)
        end = size - 1
    else:
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
        end = min(end, size - 1)
    if start > end or start >= size:
        resp416 = Response("Invalid Range", 416)
        resp416.headers['Content-Range'] = f'bytes */{size}'
        return resp416

    length = end - start + 1

    def generate_chunks(file_path, offset, total_bytes):
        remaining = total_bytes
        with open(file_path, 'rb') as f:
            f.seek(offset)
            while remaining > 0:
                read_size = min(CHUNK_SIZE, remaining)
                chunk = f.read(read_size)
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    response = Response(
        generate_chunks(requested, start, length),
        206,
        mimetype=mime_type,
        direct_passthrough=True
    )
    response.headers['Content-Range'] = f'bytes {start}-{end}/{size}'
    response.headers['Accept-Ranges'] = 'bytes'
    response.headers['Content-Length'] = str(length)
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response


_AUDIO_QUALITY_KBPS = {
    'original': 0,
    'normal': 160,
    'saver': 96,
    'ultra': 64,
}

import threading as _threading
_AUDIO_TRANSCODE_LOCKS = {}
_AUDIO_TRANSCODE_LOCKS_GUARD = _threading.Lock()


@media_bp.route('/api/audio/stream')
def audio_saver_stream():
    """Streaming de audio con ahorro de datos cacheado (.m4a +faststart) y HTTP 206 Range completo."""
    import hashlib
    import subprocess
    import state
    from services.database import get_db

    raw_path = (request.args.get('path') or '').strip()
    media_id = (request.args.get('id') or '').strip()
    quality = (request.args.get('quality') or 'original').strip().lower()
    if quality not in _AUDIO_QUALITY_KBPS:
        quality = 'original'

    db_bit_rate = 0
    if media_id and not raw_path:
        try:
            conn = get_db()
            row = conn.execute("SELECT rel_path, bit_rate FROM media WHERE id = ?", (int(media_id),)).fetchone()
            conn.close()
            if row:
                raw_path = row['rel_path'] or ''
                db_bit_rate = int(row['bit_rate'] or 0)
        except Exception:
            pass

    if not raw_path:
        return "Falta parámetro path o id", 400

    decoded = unquote(raw_path).replace('\\', '/').lstrip('/')
    base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
    try:
        requested = (base_dir / decoded).resolve()
        requested.relative_to(base_dir)
    except ValueError:
        return "Acceso denegado", 403

    allowed, err_resp = _authorize_media_access(decoded)
    if not allowed:
        return err_resp

    if not requested.exists() or not requested.is_file():
        return "No encontrado", 404

    ext = requested.suffix.lower()
    orig_mime = {
        '.m4a': 'audio/mp4',
        '.mp3': 'audio/mpeg',
        '.aac': 'audio/aac',
        '.ogg': 'audio/ogg',
        '.opus': 'audio/ogg',
        '.flac': 'audio/flac',
        '.wav': 'audio/wav',
    }.get(ext) or mimetypes.guess_type(str(requested))[0] or 'audio/mpeg'

    target_kbps = _AUDIO_QUALITY_KBPS[quality]
    if quality == 'original' or target_kbps <= 0:
        return serve_file_with_range(requested, orig_mime)

    if db_bit_rate <= 0:
        try:
            conn = get_db()
            row = conn.execute(
                "SELECT bit_rate FROM media WHERE rel_path = ? OR rel_path = ? LIMIT 1",
                (decoded, decoded.replace('/', '\\')),
            ).fetchone()
            conn.close()
            if row:
                db_bit_rate = int(row['bit_rate'] or 0)
        except Exception:
            pass

    orig_kbps = (db_bit_rate / 1000.0) if db_bit_rate > 0 else 0.0
    if orig_kbps > 0 and orig_kbps <= target_kbps * 1.15:
        resp = serve_file_with_range(requested, orig_mime)
        resp.headers['X-Kraken-Audio-Quality'] = 'original'
        return resp

    st = requested.stat()
    cache_dir = os.path.join(config.HLS_TEMP_DIR, 'audio_saver_cache')
    os.makedirs(cache_dir, exist_ok=True)
    cache_key = hashlib.sha256(f"{requested}|{st.st_mtime}|{quality}".encode('utf-8', errors='ignore')).hexdigest()
    cached_path = Path(cache_dir) / f"{cache_key}.m4a"

    if not cached_path.is_file() or cached_path.stat().st_size == 0:
        with _AUDIO_TRANSCODE_LOCKS_GUARD:
            k_lock = _AUDIO_TRANSCODE_LOCKS.setdefault(cache_key, _threading.Lock())
        with k_lock:
            if not cached_path.is_file() or cached_path.stat().st_size == 0:
                tmp_path = cached_path.with_suffix(f".tmp.{os.getpid()}.{_threading.get_ident()}.m4a")
                cmd = [
                    config.FFMPEG_PATH, '-y', '-hide_banner', '-loglevel', 'error',
                    '-i', str(requested),
                    '-vn',
                    '-c:a', 'aac',
                    '-b:a', f'{target_kbps}k',
                    '-movflags', '+faststart',
                    str(tmp_path),
                ]
                kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
                try:
                    proc = subprocess.run(cmd, capture_output=True, timeout=60, **kwargs)
                    if proc.returncode == 0 and tmp_path.is_file() and tmp_path.stat().st_size > 0:
                        os.replace(tmp_path, cached_path)
                        state.cleanup_audio_saver_cache(cache_dir=cache_dir)
                    else:
                        if tmp_path.exists():
                            try:
                                tmp_path.unlink()
                            except OSError:
                                pass
                        return serve_file_with_range(requested, orig_mime)
                except Exception as exc:
                    print(f"[AudioSaver] Error FFmpeg ({quality}): {exc}")
                    if tmp_path.exists():
                        try:
                            tmp_path.unlink()
                        except OSError:
                            pass
                    return serve_file_with_range(requested, orig_mime)

    try:
        os.utime(cached_path, None)
    except OSError:
        pass
    resp = serve_file_with_range(cached_path, 'audio/mp4')
    resp.headers['X-Kraken-Audio-Quality'] = f'{quality}-{target_kbps}k'
    return resp

# Fragmentos cortos y sin sonido para la vista previa. Se crean de uno en uno para no quitarle fuerza a la reproducción.
_CLIP_SEM = threading.BoundedSemaphore(1)
_CLIP_FAILED = {}
_CLIP_SECONDS = 10
_CLIP_MAX_BYTES = 500 * 1024 * 1024
_CLIP_MIN_FREE_BYTES = 2 * 1024 ** 3


def _build_video_clip(source, target, duration):
    """Guarda en `target` unos segundos de `source` a 640 px de ancho. Devuelve True si quedó listo."""
    import subprocess
    import state
    start = int(duration * 0.22) if duration > 90 else 0
    tmp = target.with_suffix(f'.tmp.{os.getpid()}.mp4')
    cmd = [
        config.FFMPEG_PATH, '-y', '-nostdin', '-hide_banner', '-loglevel', 'error', '-ss', str(start), '-i', str(source),
        '-t', str(_CLIP_SECONDS), '-map', '0:v:0', '-an', '-sn', '-dn', '-vf', 'fps=24,scale=640:-2',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', '-maxrate', '900k', '-bufsize', '1800k',
        '-pix_fmt', 'yuv420p', '-threads', '2', '-movflags', '+faststart', str(tmp),
    ]
    kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=60, **kwargs)
        if proc.returncode == 0 and tmp.is_file() and tmp.stat().st_size > 1024:
            os.replace(tmp, target)
            state.cleanup_audio_saver_cache(cache_dir=str(target.parent), max_bytes=_CLIP_MAX_BYTES, ext='.mp4')
            return True
    except Exception as exc:
        print(f"[Vista previa] No se pudo crear el fragmento: {exc}")
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return False


@media_bp.route('/api/video/clip/<int:media_id>')
def video_clip(media_id):
    """Fragmento de la vista previa. Responde 202 mientras se prepara."""
    import hashlib
    import shutil
    import time
    from services.database import get_db

    conn = get_db()
    try:
        row = conn.execute("SELECT rel_path, size_bytes, duration_sec FROM media WHERE id = ? AND media_type = 'video'", (media_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return "No encontrado", 404
    rel = canonical_rel_path(row['rel_path'])
    allowed, err_resp = _authorize_media_access(rel)
    if not allowed:
        return err_resp

    # La clave sale de la base de datos: si el fragmento ya existe no hace falta despertar el disco
    key = hashlib.sha256(f"{rel}|{row['size_bytes']}|v1".encode('utf-8', errors='ignore')).hexdigest()
    folder = Path(config.THUMBNAILS_FOLDER) / 'clips'
    clip = folder / f'{key}.mp4'
    if clip.is_file():
        try:
            os.utime(clip, None)
        except OSError:
            pass
        resp = send_file(str(clip), mimetype='video/mp4', conditional=True)
        resp.headers['Cache-Control'] = 'private, max-age=86400'
        return resp

    if time.time() - _CLIP_FAILED.get(key, 0) < 900:
        return "Sin vista previa", 404
    waiting = Response('', status=202, headers={'Cache-Control': 'no-store'})
    if not _CLIP_SEM.acquire(blocking=False):
        return waiting
    started = False
    try:
        folder.mkdir(parents=True, exist_ok=True)
        base_dir = Path(config.DOWNLOAD_FOLDER).resolve()
        source = (base_dir / rel).resolve()
        source.relative_to(base_dir)
        if not source.is_file() or shutil.disk_usage(folder).free < _CLIP_MIN_FREE_BYTES:
            return "Sin vista previa", 404

        def work():
            try:
                if not _build_video_clip(source, clip, float(row['duration_sec'] or 0)):
                    _CLIP_FAILED[key] = time.time()
            finally:
                _CLIP_SEM.release()

        threading.Thread(target=work, daemon=True, name='video-clip').start()
        started = True
        return waiting
    except (OSError, ValueError):
        return "Sin vista previa", 404
    finally:
        if not started:
            _CLIP_SEM.release()


@media_bp.route('/avatars/<path:filename>')
def serve_avatar(filename):
    try:
        avatars_dir = Path(config.BASE_DIR) / 'assets' / 'avatars'
        requested = (avatars_dir / filename).resolve()
        requested.relative_to(avatars_dir.resolve())
        if not requested.exists():
            return "No encontrado", 404
        return send_file(str(requested), conditional=True)
    except Exception as e:
        return "Acceso denegado", 403
