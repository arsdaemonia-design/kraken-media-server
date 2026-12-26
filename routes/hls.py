from flask import Blueprint, request, send_file, jsonify, Response
import os
import re
import math
import shutil
import hashlib
import subprocess
import threading
import state
import config
from services.hls_transcoder import HLSTranscoder, LOW_DISK_ERROR
from services.subtitles import (
    normalize_srt, normalize_vtt, normalize_subtitle_label, deduplicate_subtitle_tracks,
    subtitle_suffix, detect_language_from_text, read_subtitle_sample,
)

hls_bp = Blueprint("hls", __name__)

HLS_SEG_SECONDS = 4.0
# Una película larga puede ocupar varios GB mientras se ve.
HLS_MIN_FREE_BYTES = 5 * 1024 ** 3

hls_transcoder = HLSTranscoder(
    ffmpeg_path=config.FFMPEG_PATH,
    ffprobe_path=config.FFPROBE_PATH
)


def _write_virtual_vod_playlist(session_dir, video_duration, seg_ext='ts', hls_segment_type='mpegts'):
    """Genera un playlist HLS VOD completo upfront sobre la grilla de segmentos de 4s."""
    dur = max(1.0, float(video_duration or 0.0))
    total_segs = max(1, math.ceil(dur / HLS_SEG_SECONDS))
    is_fmp4 = (hls_segment_type or 'mpegts').strip().lower() == 'fmp4'
    lines = [
        "#EXTM3U",
        f"#EXT-X-VERSION:{7 if is_fmp4 else 3}",
        "#EXT-X-TARGETDURATION:5",
        "#EXT-X-MEDIA-SEQUENCE:0",
        "#EXT-X-PLAYLIST-TYPE:VOD",
        "#EXT-X-INDEPENDENT-SEGMENTS",
    ]
    if is_fmp4:
        lines.append('#EXT-X-MAP:URI="init.mp4"')
    for idx in range(total_segs):
        if idx == total_segs - 1:
            seg_dur = min(HLS_SEG_SECONDS, max(0.25, dur - (idx * HLS_SEG_SECONDS)))
        else:
            seg_dur = HLS_SEG_SECONDS
        lines.append(f"#EXTINF:{seg_dur:.3f},")
        lines.append(f"seg_{idx:05d}.{seg_ext}")
    lines.append("#EXT-X-ENDLIST")

    playlist_path = os.path.join(session_dir, "playlist.m3u8")
    tmp_path = playlist_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as pf:
        pf.write("\n".join(lines) + "\n")
    os.replace(tmp_path, playlist_path)
    return total_segs


def _playlist_from_segment(content, first):
    """La misma lista VOD, pero empezando en el segmento `first`."""
    if not first or first <= 0:
        return content
    out, pending = [], None
    for line in content.split('\n'):
        if line.startswith('#EXTINF'):
            pending = line
            continue
        seg = re.match(r'seg_(\d+)\.', line)
        if seg:
            if int(seg.group(1)) >= first:
                out += [pending, line]
            pending = None
        elif line.startswith('#EXT-X-MEDIA-SEQUENCE'):
            out.append(f'#EXT-X-MEDIA-SEQUENCE:{first}')
        else:
            out.append(line)
    return '\n'.join(out)


def _encoder_head(session):
    """Último segmento seguido ya escrito desde donde arrancó FFmpeg (recuerda dónde iba)."""
    base = int(session.get('current_seg_base', 0))
    head = max(base - 1, int(session.get('encoder_head', -1))) if session.get('encoder_head_base') == base else base - 1
    ext = session.get('seg_ext', 'ts')
    while os.path.isfile(os.path.join(session['path'], f"seg_{head + 1:05d}.{ext}")):
        head += 1
    session['encoder_head'], session['encoder_head_base'] = head, base
    return head


def _room_live_segment(session, room):
    """Segmento por donde va la sala, dentro de lo que FFmpeg ya tiene escrito."""
    base = int(session.get('current_seg_base', 0))
    host_seg = max(0, int(float((room or {}).get('current_time') or 0.0) // HLS_SEG_SECONDS))
    return max(base, min(host_seg, _encoder_head(session)))


def _is_room_guest(session_id, token):
    """True si quien pide es un invitado de la sala dueña de `session_id` (el organizador usa su propia dirección)."""
    if request.args.get('viewer') != 'guest' and not (token or '').startswith('wps_'):
        return False
    return state.get_room_by_hls_sid(session_id) is not None


def _wait_virtual_vod_segment(process, session_dir, seg_index, seg_ext='ts', hls_segment_type='mpegts', timeout_seconds=18.0, log_prefix='[HLS VOD]'):
    """Espera a que FFmpeg termine de escribir el segmento inicial seg_XXXXX."""
    import time as _time
    target_path = os.path.join(session_dir, f"seg_{int(seg_index):05d}.{seg_ext}")
    is_fmp4 = (hls_segment_type or 'mpegts').strip().lower() == 'fmp4'
    init_path = os.path.join(session_dir, "init.mp4") if is_fmp4 else None
    deadline = _time.time() + float(timeout_seconds or 18.0)

    while _time.time() < deadline:
        init_ok = (not init_path) or (os.path.isfile(init_path) and os.path.getsize(init_path) > 0)
        seg_ok = os.path.isfile(target_path) and os.path.getsize(target_path) > 0
        if init_ok and seg_ok:
            return True, None
        if process is not None and process.poll() is not None:
            if init_ok and os.path.isfile(target_path) and os.path.getsize(target_path) > 0:
                return True, None
            err_msg = f"FFmpeg terminó antes de generar seg_{int(seg_index):05d}.{seg_ext}"
            for log_name in (f"ffmpeg_{int(seg_index)}.log", "ffmpeg.log"):
                lp = os.path.join(session_dir, log_name)
                if os.path.isfile(lp):
                    try:
                        with open(lp, "r", encoding="utf-8", errors="ignore") as lf:
                            txt = lf.read().strip()
                            if txt:
                                err_msg = txt
                                break
                    except Exception:
                        pass
            print(f"{log_prefix} {err_msg}")
            return False, err_msg
        _time.sleep(0.12)
    return False, f"Timeout esperando segmento seg_{int(seg_index):05d}.{seg_ext}"

def _wait_hls_ready(process, session_dir, video_duration=0, hls_mode='stream', log_prefix='[HLS]'):
    """Espera a que HLS quede utilizable segun modo."""
    import time as _time

    def is_segment(filename):
        return filename.endswith(('.ts', '.m4s'))

    playlist_path = os.path.join(session_dir, "playlist.m3u8")
    mode = (hls_mode or 'stream').strip().lower()

    if mode == 'vod':
        # En modo VOD esperamos final completo de FFmpeg (timeline/seek estables).
        base_timeout = int(video_duration * 1.5) + 120 if video_duration else 1800
        timeout_seconds = max(300, min(14400, base_timeout))
        start = _time.time()

        while (_time.time() - start) < timeout_seconds:
            if process.poll() is not None:
                code = process.returncode
                if code == 0:
                    break
                stdout, stderr = process.communicate()
                error_msg = stderr.decode(errors='ignore') if stderr else "Unknown error"
                print(f"{log_prefix} FFmpeg fallo en VOD (exit {code}):\n{error_msg}")
                return False, f"FFmpeg error: {error_msg}"
            _time.sleep(0.5)

        if process.poll() is None:
            try:
                process.terminate()
            except Exception:
                pass
            return False, "Timeout esperando generacion HLS VOD completa"

        if not os.path.exists(playlist_path):
            return False, "No se genero playlist.m3u8 en modo VOD"
        segment_files = [f for f in os.listdir(session_dir) if is_segment(f)]
        if len(segment_files) < 1:
            return False, "No se generaron segmentos HLS en modo VOD"
        return True, None

    # STREAM mode (Inicio Protegido): preparar 3 segmentos iniciales (~15-30s) antes de entregar playlist
    # Con -c:v copy toma ~0.8s; si es re-encode lento, permite arrancar con 2 segmentos tras 4.5s.
    log_file = os.path.join(session_dir, "ffmpeg.log")
    start_wait = _time.time()
    for _ in range(150):
        elapsed = _time.time() - start_wait
        if os.path.exists(playlist_path) and os.path.getsize(playlist_path) > 20:
            segment_files = [f for f in os.listdir(session_dir) if is_segment(f)]
            if len(segment_files) >= 3 or (len(segment_files) >= 2 and elapsed >= 4.5) or (len(segment_files) >= 1 and process.poll() == 0):
                return True, None
        if process.poll() is not None:
            error_msg = "Unknown error"
            if os.path.exists(log_file):
                try:
                    with open(log_file, "r", encoding="utf-8", errors="ignore") as lf:
                        error_msg = lf.read().strip() or error_msg
                except Exception:
                    pass
            print(f"{log_prefix} FFmpeg murio durante generacion inicial:\n{error_msg}")
            return False, f"FFmpeg error: {error_msg}"
        _time.sleep(0.2)

    return False, "Timeout esperando generacion HLS (playlist/segmentos)"

_SUB_LANG_MAPPING = {
    'es': 'spa', 'spa': 'spa', 'esla': 'spa', 'lat': 'spa', 'la': 'spa', 'spanish': 'spa', 'espanol': 'spa',
    'en': 'eng', 'eng': 'eng', 'english': 'eng',
    'jp': 'jpn', 'jpn': 'jpn', 'ja': 'jpn',
    'pt': 'por', 'por': 'por', 'pb': 'por', 'pob': 'por',
    'fr': 'fra', 'fra': 'fra', 'fre': 'fra',
    'de': 'deu', 'deu': 'deu', 'ger': 'deu',
    'it': 'ita', 'ita': 'ita',
    'ru': 'rus', 'rus': 'rus',
    'ko': 'kor', 'kor': 'kor',
    'zh': 'zho', 'chi': 'zho', 'zho': 'zho',
}

_SUB_LANG_LABELS = {
    'spa': 'Español',
    'eng': 'Inglés',
    'jpn': 'Japonés',
    'por': 'Portugués',
    'fra': 'Francés',
    'deu': 'Alemán',
    'ita': 'Italiano',
    'rus': 'Ruso',
    'kor': 'Coreano',
    'zho': 'Chino',
}

def _parse_subtitle_suffix(video_base, subtitle_name):
    """Extrae (language_code, stream_index) de nombres como 'Video.spa.3.srt', 'Video)spa.srt' o 'subs.spa.srt'."""
    name_no_ext = os.path.splitext(subtitle_name)[0]
    if name_no_ext.lower().startswith(video_base.lower()):
        suffix = name_no_ext[len(video_base):].strip(" ._-()[]{}").lower()
    else:
        suffix = name_no_ext.strip(" ._-()[]{}").lower()
    if not suffix:
        return 'und', None

    tokens = [t for t in re.split(r'[._\-\s()\[\]]+', suffix) if t]
    stream_index = None
    if tokens and tokens[-1].isdigit():
        stream_index = int(tokens[-1])
        tokens = tokens[:-1]

    for token in reversed(tokens):
        if token in _SUB_LANG_MAPPING:
            return _SUB_LANG_MAPPING[token], stream_index

    return 'und', stream_index

def _infer_subtitle_language(video_base, subtitle_name):
    lang, _ = _parse_subtitle_suffix(video_base, subtitle_name)
    return lang

def _subtitle_matches_video_base(video_base, subtitle_name, single_video_in_dir=False):
    if single_video_in_dir:
        return True

    subtitle_base = os.path.splitext(subtitle_name)[0].lower()
    video_base_l = video_base.lower()
    if subtitle_base == video_base_l:
        return True

    if subtitle_base.startswith(video_base_l):
        rem = subtitle_base[len(video_base_l):]
        # Aceptar separador estándar (".es", "-spa", "_eng") o sufijo pegado tras paréntesis/corchete como "(tmdb-36800)spa"
        if rem[:1] in ('.', '_', '-', ' ') or video_base_l.endswith((')', ']', '}')):
            return True
        if rem.strip(' ._-') in _SUB_LANG_MAPPING:
            return True

    return False

_SUB_LANG_CONTENT_CACHE = {}


def _detect_external_sub_language(full_sub_path):
    """Detecta el idioma leyendo ~4 KB del .srt/.vtt (solo para pistas sin idioma); cacheado por (ruta, mtime)."""
    try:
        key = (full_sub_path, os.path.getmtime(full_sub_path))
    except OSError:
        return 'und'
    cached = _SUB_LANG_CONTENT_CACHE.get(key)
    if cached is not None:
        return cached
    lang = detect_language_from_text(read_subtitle_sample(full_sub_path))
    if len(_SUB_LANG_CONTENT_CACHE) > 20000:
        _SUB_LANG_CONTENT_CACHE.clear()
    _SUB_LANG_CONTENT_CACHE[key] = lang
    return lang


def _find_external_subtitles(full_video_path):
    video_dir = os.path.dirname(full_video_path)
    video_filename = os.path.basename(full_video_path)
    video_base = os.path.splitext(video_filename)[0]
    sub_dirs = [video_dir, os.path.join(video_dir, 'subs'), os.path.join(video_dir, 'subtitles')]
    supported_exts = {'.srt', '.vtt'}
    video_exts = {'.mp4', '.mkv', '.avi', '.webm', '.mov', '.flv', '.wmv', '.m4v'}
    found = []
    seen = set()

    single_video_in_dir = False
    if os.path.isdir(video_dir):
        try:
            import utils
            videos_in_dir = [
                f for f in os.listdir(video_dir)
                if not utils.is_ignored_os_entry(f) and os.path.splitext(f)[1].lower() in video_exts
            ]
            single_video_in_dir = (len(videos_in_dir) == 1)
        except OSError:
            pass

    for sub_dir in sub_dirs:
        if not os.path.isdir(sub_dir):
            continue

        import utils
        for entry in sorted(os.listdir(sub_dir)):
            if utils.is_ignored_os_entry(entry):
                continue
            ext = os.path.splitext(entry)[1].lower()
            if ext not in supported_exts:
                continue

            if not _subtitle_matches_video_base(video_base, entry, single_video_in_dir=single_video_in_dir):
                continue

            full_sub_path = os.path.join(sub_dir, entry)
            rel_sub_path = os.path.relpath(os.path.realpath(full_sub_path), os.path.realpath(config.DOWNLOAD_FOLDER)).replace('\\', '/')
            if rel_sub_path in seen:
                continue
            seen.add(rel_sub_path)

            language, stream_index = _parse_subtitle_suffix(video_base, entry)
            sub_suffix = subtitle_suffix(video_base, entry)
            norm_lang, clean_label = normalize_subtitle_label(lang_code=language, filename=sub_suffix)
            if norm_lang == 'und':
                detected = _detect_external_sub_language(full_sub_path)
                if detected != 'und':
                    norm_lang, clean_label = normalize_subtitle_label(lang_code=detected, filename=sub_suffix)

            found.append({
                "language": norm_lang,
                "stream_index": stream_index,
                "title": clean_label,
                "raw_filename": sub_suffix,
                "url": f'/descargas/{rel_sub_path}',
                "external": True
            })

    return found

def _build_combined_subtitles(full_video_path, media_id=None, token=None, video_rel_path=None, analysis=None, prefer_srt=False):
    """Combina subtítulos externos (.srt/.vtt) y subtítulos de texto incrustados en el MKV/MP4 sin duplicar pistas ya extraídas."""
    subs = _find_external_subtitles(full_video_path)
    if token:
        for s in subs:
            u = s.get("url") or ""
            if u.startswith("/descargas/") and "token=" not in u:
                s["url"] = f"{u}?token={token}"
    if not analysis:
        analysis = hls_transcoder.analyze_media(full_video_path) or {}
    embedded = analysis.get('embedded_subtitles', [])

    # Mapa por stream_index para enriquecer etiquetas de .srt extraídos por subti.py y evitar duplicados
    ext_by_stream_idx = {
        s['stream_index']: s for s in subs if s.get('stream_index') is not None
    }

    for emb in embedded:
        emb_stream_idx = emb.get('stream_index')
        emb_raw_title = (emb.get('raw_title') or emb.get('title') or '').strip()
        emb_lang = (emb.get('language') or '').strip()

        if emb_stream_idx is not None and emb_stream_idx in ext_by_stream_idx:
            # Ya existe el archivo .srt extraído en disco para este stream_index:
            # conservar el .srt externo (instantáneo) y enriquecer su etiqueta limpia (Latino/Forzados/SDH) sin nombres de páginas
            ext_entry = ext_by_stream_idx[emb_stream_idx]
            norm_lang, clean_label = normalize_subtitle_label(
                raw_title=emb_raw_title,
                lang_code=emb_lang if emb_lang not in ('', 'und') else ext_entry.get('language', ''),
                filename=ext_entry.get('raw_filename', ''),
            )
            ext_entry['language'] = norm_lang
            ext_entry['title'] = clean_label
            continue

        sub_idx = emb.get('sub_index', 0)
        sub_ext = "srt" if prefer_srt else "vtt"
        if media_id and token:
            sub_url = f"/api/hls/subtitle/{sub_idx}.{sub_ext}?id={media_id}&token={token}"
        elif video_rel_path:
            from urllib.parse import quote
            sub_url = f"/api/hls/subtitle/{sub_idx}.{sub_ext}?file={quote(video_rel_path)}"
        else:
            continue

        norm_lang, clean_label = normalize_subtitle_label(
            raw_title=emb_raw_title,
            lang_code=emb_lang,
        )
        subs.append({
            "language": norm_lang,
            "stream_index": emb_stream_idx,
            "title": clean_label,
            "url": sub_url,
            "external": False
        })

    for s in subs:
        s.pop('raw_filename', None)
    return deduplicate_subtitle_tracks(subs)


_SAFE_SID_RE = re.compile(r'^[A-Za-z0-9_-]{4,64}$')
_SAFE_HLS_FILE_RE = re.compile(r'^(?:playlist\.m3u8|init\.mp4|seg_\d+\.(?:ts|m4s))$')


def _is_valid_hls_sid(sid):
    return bool(sid and _SAFE_SID_RE.fullmatch(str(sid).strip()))


def _resolve_hls_client_context(token=None, token_data=None, caller_sid='', is_tv_client=False, is_roku_client=False):
    """Resuelve usuario, dispositivo e IP asociados a una reproducción HLS o Direct Play."""
    from services.auth import get_user_from_request, verify_token

    td = token_data if isinstance(token_data, dict) else {}
    user_email = str(td.get('user_email') or '').strip()
    username = str(td.get('username') or '').strip()
    avatar = str(td.get('avatar') or '').strip()
    c_sid = str(caller_sid or td.get('caller_sid') or '').strip()
    device_name = str(td.get('device_name') or '').strip()
    device_type = str(td.get('device_type') or '').strip()

    if not user_email:
        user_email = str(get_user_from_request(request) or '').strip()
    if not user_email and token and token not in state.STREAM_TOKENS:
        jwt_payload = verify_token(token)
        if jwt_payload:
            user_email = str(jwt_payload.get('email') or '').strip()
            username = username or str(jwt_payload.get('username') or '').strip()

    if c_sid or user_email:
        with state.USERS_LOCK:
            u_entry = state.ACTIVE_USERS.get(c_sid) if c_sid else None
            if not u_entry and user_email:
                for u_sid, cand in state.ACTIVE_USERS.items():
                    if str(cand.get('email') or '').strip().lower() == user_email.lower():
                        u_entry = cand
                        if not c_sid:
                            c_sid = u_sid
                        break
            if u_entry:
                user_email = user_email or str(u_entry.get('email') or '').strip()
                username = username or str(u_entry.get('name') or '').strip()
                avatar = avatar or str(u_entry.get('avatar') or '').strip()
                device_name = device_name or str(u_entry.get('device_name') or '').strip()
                device_type = device_type or str(u_entry.get('device_type') or '').strip()

    ua = (request.headers.get('User-Agent') or '').lower()
    if not device_type:
        if is_roku_client or 'roku' in ua:
            device_type = 'roku'
        elif is_tv_client or 'krakentv' in ua or 'okhttp' in ua or 'smarttv' in ua:
            device_type = 'tv'
        elif any(k in ua for k in ('iphone', 'ipad', 'android', 'mobile')):
            device_type = 'mobile'
        else:
            device_type = 'desktop'

    if not device_name:
        if device_type == 'roku':
            device_name = 'Roku TV'
        elif device_type == 'tv':
            device_name = 'Kraken TV'
        elif 'iphone' in ua:
            device_name = 'iPhone'
        elif 'ipad' in ua:
            device_name = 'iPad'
        elif 'android' in ua:
            device_name = 'Android'
        elif 'macintosh' in ua or 'mac os' in ua:
            device_name = 'macOS'
        elif 'windows' in ua:
            device_name = 'Windows'
        else:
            device_name = 'Navegador'

    remote = (request.remote_addr or '').strip()
    ip_addr = remote
    if remote in ('127.0.0.1', '::1', 'localhost'):
        ip_addr = (request.headers.get('CF-Connecting-IP') or '').strip() or (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip() or remote

    if not username:
        username = user_email.split('@')[0] if '@' in user_email else (user_email or device_name or 'Usuario')

    return {
        'user_email': user_email,
        'username': username,
        'avatar': avatar,
        'caller_sid': c_sid,
        'device_name': device_name,
        'device_type': device_type,
        'ip_address': ip_addr,
    }


def _serve_embedded_subtitle_fmt(sub_index, out_ext, ffmpeg_fmt, mime_type, normalizer):
    """Extrae al vuelo un subtítulo incrustado (SRT/ASS/VTT) al formato solicitado, lo limpia y lo cachea."""
    import time as _time
    from urllib.parse import unquote
    import utils

    media_id = request.args.get('id')
    token = request.args.get('token')
    video_path = request.args.get('file')

    if media_id and token:
        token_data = state.STREAM_TOKENS.get(token)
        if not token_data or _time.time() > token_data.get('expires', 0):
            return "Token inválido o expirado", 403
        try:
            from services.database import get_db
            conn = get_db()
            row = conn.execute("SELECT rel_path, is_adult FROM media WHERE id = ?", (media_id,)).fetchone()
            conn.close()
            if not row:
                return "Media not found", 404
            if bool(row['is_adult']) and not token_data.get('adult_authorized'):
                return "Se requiere PIN maestro", 403
            video_path = row['rel_path']
        except Exception as e:
            return f"DB error: {e}", 500
    elif video_path:
        from routes.media import _authorize_media_access
        video_path = unquote(video_path).lstrip('/\\')
        try:
            utils.validar_path(video_path)
        except ValueError:
            return "Ruta inválida", 403
        allowed, err_resp = _authorize_media_access(video_path, require_login=False)
        if not allowed:
            return err_resp
    else:
        return "Missing parameters", 400

    video_path = video_path.lstrip('/\\')
    try:
        full_video_path = str(utils.validar_path(video_path))
    except ValueError:
        return "Ruta inválida", 403
    if not os.path.isfile(full_video_path):
        return "File not found", 404

    subs_cache_dir = os.path.join(config.HLS_TEMP_DIR, "subs_cache")
    os.makedirs(subs_cache_dir, exist_ok=True)
    cache_key = hashlib.md5(f"{full_video_path}:{sub_index}:clean_v2.{out_ext}".encode('utf-8', errors='ignore')).hexdigest()
    cached_file = os.path.join(subs_cache_dir, f"{cache_key}.{out_ext}")

    if not os.path.isfile(cached_file) or os.path.getsize(cached_file) == 0:
        cmd = [
            config.FFMPEG_PATH, "-y", "-hide_banner", "-loglevel", "error",
            "-i", full_video_path,
            "-map", f"0:s:{sub_index}",
            "-f", ffmpeg_fmt,
            cached_file
        ]
        try:
            kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45, **kwargs)
        except Exception as e:
            print(f"[HLS Sub] Error extrayendo subtítulo {sub_index} ({out_ext}): {e}")
            return "Error extracting subtitle", 500

        if os.path.isfile(cached_file) and os.path.getsize(cached_file) > 0:
            try:
                with open(cached_file, "r", encoding="utf-8", errors="replace") as sf:
                    raw_sub = sf.read()
                cleaned_sub = normalizer(raw_sub)
                with open(cached_file, "w", encoding="utf-8") as sf:
                    sf.write(cleaned_sub)
            except Exception as e:
                print(f"[HLS Sub] Error limpiando {out_ext} {sub_index}: {e}")

    if not os.path.isfile(cached_file) or os.path.getsize(cached_file) == 0:
        return "Subtitle empty or unsupported", 404

    resp = send_file(cached_file, mimetype=mime_type, conditional=True)
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp


@hls_bp.route('/api/hls/subtitle/<int:sub_index>.vtt')
def serve_embedded_subtitle(sub_index):
    return _serve_embedded_subtitle_fmt(sub_index, "vtt", "webvtt", "text/vtt; charset=utf-8", normalize_vtt)


@hls_bp.route('/api/hls/subtitle/<int:sub_index>.srt')
def serve_embedded_subtitle_srt(sub_index):
    return _serve_embedded_subtitle_fmt(sub_index, "srt", "srt", "application/x-subrip; charset=utf-8", normalize_srt)


def _touch_hls_session(session_id, explicit_token=None):
    """Actualiza last_activity de la sesión HLS y extiende expiración del STREAM_TOKEN asociado."""
    import time as _time
    now = _time.time()
    with state.HLS_LOCK:
        sess = state.HLS_SESSIONS.get(session_id)
        if sess is not None:
            sess['last_activity'] = now
    if explicit_token:
        td = state.STREAM_TOKENS.get(explicit_token)
        if td:
            new_exp = max(td.get('expires', 0), now + 14400)
            if td.get('max_expires'):
                new_exp = min(float(td['max_expires']), new_exp)
            td['expires'] = new_exp
    for tok, td in list(state.STREAM_TOKENS.items()):
        try:
            if session_id in (td.get('sessions') or ()):
                new_exp = max(td.get('expires', 0), now + 14400)
                if td.get('max_expires'):
                    new_exp = min(float(td['max_expires']), new_exp)
                td['expires'] = new_exp
        except Exception:
            pass


def _launch_hls_or_direct(
    session_id,
    session_dir,
    full_video_path,
    video_path,
    video_duration,
    selected_audio_track,
    start_time,
    media_id=None,
    token=None,
    token_data=None,
    force_transcode=False,
    force_hls=False,
    downscale_1080=False,
    is_tv_client=False,
    is_roku_client=False,
    reconnected=False,
    client_ctx=None,
    media_title='',
    quality='original',
):
    """Inicia Direct Play o sesión HLS (Virtual VOD si conocemos duración; Stream/VOD fallback si no)."""
    quality = hls_transcoder.normalize_quality(quality)
    if quality != 'original':
        force_hls = True
    hls_mode = (config.HLS_MODE or 'stream').strip().lower()
    hls_segment_type = (config.HLS_SEGMENT_TYPE or 'mpegts').strip().lower()
    if hls_segment_type not in {'mpegts', 'fmp4'}:
        hls_segment_type = 'mpegts'
    seg_ext = 'm4s' if hls_segment_type == 'fmp4' else 'ts'

    analysis = hls_transcoder.analyze_media(full_video_path)
    if (not video_duration or float(video_duration) <= 0) and analysis:
        video_duration = float(analysis.get('duration') or 0.0)
    video_duration = float(video_duration or 0.0)

    if is_roku_client and analysis:
        roku_ok = (
            full_video_path.lower().endswith(('.mp4', '.m4v'))
            and analysis.get('video_codec') == 'h264'
            and not analysis.get('is_over_1080p')
            and not analysis.get('needs_audio_transcode')
        )
        if not roku_ok and analysis.get('direct_play'):
            if analysis.get('hls_can_copy_video') and not analysis.get('is_over_1080p'):
                force_hls = True
            else:
                force_transcode = True

    all_subs = _build_combined_subtitles(
        full_video_path,
        media_id=media_id,
        token=token,
        video_rel_path=video_path,
        analysis=analysis,
        prefer_srt=is_roku_client,
    )
    external_subs_only = [s for s in all_subs if s.get('external')]
    subtitle_url = external_subs_only[0]["url"] if external_subs_only else None

    has_custom_audio = False
    try:
        has_custom_audio = (selected_audio_track is not None and int(selected_audio_track) > 0)
    except (TypeError, ValueError):
        has_custom_audio = False

    # CRÍTICO PARA ROKU: nunca usar Virtual VOD (Roku sondea seg_00000.ts y mata el FFmpeg cuando start_seg > 0).
    # Cuando hay seek/cambio de audio en medio del video (start_time > 0), forzar re-encode HW rápido para corte exacto sin desfase A/V.
    if is_roku_client:
        use_virtual_vod = False
        if float(start_time or 0.0) > 0:
            force_transcode = True
    else:
        use_virtual_vod = bool(video_duration > 0)
    total_segs = max(1, math.ceil(video_duration / HLS_SEG_SECONDS)) if use_virtual_vod else 0
    start_seg = max(0, int(start_time // HLS_SEG_SECONDS)) if use_virtual_vod else 0
    if use_virtual_vod and start_seg >= total_segs:
        start_seg = max(0, total_segs - 1)
    aligned_start = float(start_seg * HLS_SEG_SECONDS) if use_virtual_vod else float(start_time or 0.0)

    process, audio_tracks, selected_audio_track, hls_error = hls_transcoder.start_hls_session(
        full_video_path,
        session_dir,
        selected_audio_index=selected_audio_track,
        hls_mode=hls_mode,
        hls_segment_type=hls_segment_type,
        start_time=start_time,
        force_transcode=force_transcode,
        downscale_1080=downscale_1080,
        is_tv_client=is_tv_client,
        start_seg=start_seg,
        virtual_vod=use_virtual_vod,
        precomputed_analysis=analysis,
        force_hls=force_hls,
        quality=quality,
        min_free_bytes=HLS_MIN_FREE_BYTES,
    )

    if process == "DIRECT":
        direct_url = f"/descargas/{video_path}" + (f"?token={token}" if token else "")
        if not reconnected:
            try:
                from services.database import record_user_activity
                ctx = client_ctx or {}
                record_user_activity(
                    event_type='play_video',
                    user_email=ctx.get('user_email', ''),
                    username=ctx.get('username', ''),
                    title=media_title or os.path.basename(full_video_path),
                    subtitle=os.path.dirname(video_path).replace('/', ' · '),
                    media_path=video_path,
                    media_type='video',
                    device_name=ctx.get('device_name', ''),
                    device_type=ctx.get('device_type', ''),
                    playback_mode='Direct Play',
                    ip_address=ctx.get('ip_address', ''),
                    dedup_seconds=90,
                )
            except Exception:
                pass
        resp = {
            "url": direct_url,
            "direct_play": True,
            "virtual_vod": False,
            "duration": video_duration,
            "start_time": start_time,
            "audio_tracks": audio_tracks,
            "selected_audio_track": selected_audio_track,
            "quality": quality,
            "session_id": session_id,
            "subtitle_url": subtitle_url,
            "subtitle_tracks": all_subs,
        }
        if reconnected:
            resp["reconnected"] = True
        return resp, 200

    if process is None:
        # La sesión no llega a registrarse: nadie más borraría esta carpeta hasta reiniciar.
        shutil.rmtree(session_dir, ignore_errors=True)
        if hls_error == LOW_DISK_ERROR:
            return {"error": hls_error, "low_disk": True}, 507
        return {"error": hls_error or "Failed to start transcoding"}, 500

    if use_virtual_vod:
        ready, ready_error = _wait_virtual_vod_segment(
            process=process,
            session_dir=session_dir,
            seg_index=start_seg,
            seg_ext=seg_ext,
            hls_segment_type=hls_segment_type,
            timeout_seconds=18.0,
            log_prefix='[HLS Reconnect VOD]' if reconnected else '[HLS VOD]',
        )
        if not ready:
            state.terminate_ffmpeg_safely(process)
            shutil.rmtree(session_dir, ignore_errors=True)
            return {"error": ready_error or "Timeout esperando generacion HLS Virtual VOD"}, 500
        _write_virtual_vod_playlist(
            session_dir,
            video_duration,
            seg_ext=seg_ext,
            hls_segment_type=hls_segment_type,
        )
    else:
        ready, ready_error = _wait_hls_ready(
            process=process,
            session_dir=session_dir,
            video_duration=video_duration,
            hls_mode=hls_mode,
            log_prefix='[HLS Reconnect]' if reconnected else '[HLS]',
        )
        if not ready:
            state.terminate_ffmpeg_safely(process)
            shutil.rmtree(session_dir, ignore_errors=True)
            return {"error": ready_error or "Timeout esperando generacion HLS"}, 500

    if token_data is not None:
        token_data.setdefault('sessions', [])
        if session_id not in token_data['sessions']:
            token_data['sessions'].append(session_id)

    ctx = client_ctx or {}
    with state.HLS_LOCK:
        state.HLS_SESSIONS[session_id] = {
            "path": session_dir,
            "process": process,
            "lock": threading.Lock(),
            "last_activity": state.time_module.time(),
            "started_at": state.time_module.time(),
            "audio_tracks": audio_tracks,
            "selected_audio_track": selected_audio_track,
            "current_video": full_video_path,
            "rel_path": video_path,
            "title": media_title or os.path.basename(full_video_path),
            "media_id": media_id,
            "stream_token": token or '',
            "user_email": ctx.get('user_email', ''),
            "username": ctx.get('username', ''),
            "avatar": ctx.get('avatar', ''),
            "caller_sid": ctx.get('caller_sid', ''),
            "device_name": ctx.get('device_name', ''),
            "device_type": ctx.get('device_type', ''),
            "ip_address": ctx.get('ip_address', ''),
            "duration": video_duration,
            "virtual_vod": use_virtual_vod,
            "total_segs": total_segs,
            "current_seg_base": start_seg,
            "seg_ext": seg_ext,
            "analysis": analysis,
            "force_transcode": force_transcode,
            "downscale_1080": downscale_1080,
            "is_tv_client": is_tv_client,
            "quality": quality,
            "hls_segment_type": hls_segment_type,
            "session_gen": 1,
        }

    if not reconnected:
        try:
            from services.database import record_user_activity
            record_user_activity(
                event_type='play_video',
                user_email=ctx.get('user_email', ''),
                username=ctx.get('username', ''),
                title=media_title or os.path.basename(full_video_path),
                subtitle=os.path.dirname(video_path).replace('/', ' · '),
                media_path=video_path,
                media_type='video',
                device_name=ctx.get('device_name', ''),
                device_type=ctx.get('device_type', ''),
                playback_mode='Transcoding (HLS)',
                ip_address=ctx.get('ip_address', ''),
                dedup_seconds=90,
            )
        except Exception:
            pass

    resp = {
        "url": f"/hls/{session_id}/playlist.m3u8",
        "virtual_vod": use_virtual_vod,
        "duration": video_duration,
        "start_time": aligned_start,
        "audio_tracks": audio_tracks,
        "selected_audio_track": selected_audio_track,
        "quality": quality,
        "session_id": session_id,
        "subtitle_url": subtitle_url,
        "subtitle_tracks": all_subs,
    }
    if token:
        resp["token"] = token
    if reconnected:
        resp["reconnected"] = True
    return resp, 200


@hls_bp.route('/api/hls/play')
def play_hls():
    import sqlite3
    import time as _time
    from urllib.parse import unquote

    media_id = request.args.get('id')
    token = request.args.get('token')
    video_path = request.args.get('file')  # Fallback legacy
    session_id = request.args.get('sid')
    shared_sid = (request.args.get('shared_sid') or '').strip()
    audio_track_raw = request.args.get('audio_track')
    start_raw = request.args.get('start')

    if not session_id or not _is_valid_hls_sid(session_id):
        return jsonify({"error": "Invalid session_id"}), 400

    start_time = 0.0
    if start_raw is not None:
        try:
            start_time = max(0.0, float(start_raw))
        except (TypeError, ValueError):
            start_time = 0.0

    token_data = None
    video_duration = 0
    media_title = ''

    if token and state.is_stream_key_revoked(f"token:{token}"):
        return jsonify({"error": "Reproducción detenida por el administrador"}), 403
    if state.is_stream_key_revoked(f"hls:{session_id}"):
        return jsonify({"error": "Sesión detenida por el administrador"}), 403

    # --- Nueva ruta: por ID + Token (Plex-style) ---
    if media_id and token:
        token_data = state.STREAM_TOKENS.get(token)
        if not token_data:
            return jsonify({"error": "Token inválido o expirado"}), 403
        if str(token_data.get('id')) != str(media_id):
            return jsonify({"error": "Token no corresponde al media solicitado"}), 403
        if _time.time() > token_data.get('expires', 0):
            state.STREAM_TOKENS.pop(token, None)
            return jsonify({"error": "Token expirado"}), 403

        # Buscar ruta real en la DB
        try:
            from services.database import get_db
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT rel_path, duration_sec, is_adult, title, tmdb_title FROM media WHERE id = ?", (media_id,))
            row = c.fetchone()
            conn.close()
            if not row:
                return jsonify({"error": f"ID {media_id} no encontrado en DB"}), 404
            if bool(row['is_adult']) and not token_data.get('adult_authorized'):
                return jsonify({"error": "Se requiere el PIN maestro para este contenido"}), 403
            video_path = row['rel_path']
            video_duration = row['duration_sec'] or 0
            media_title = (row['tmdb_title'] or row['title'] or '').strip()
        except Exception as e:
            return jsonify({"error": f"DB error: {str(e)}"}), 500

    # --- Fallback legacy: por file path (protegido contra path traversal y +18/privado) ---
    elif video_path:
        import utils
        from routes.api import _require_authenticated_or_local, _get_client_ip
        from routes.media import _authorize_media_access, canonical_rel_path, find_media_rows
        from services.auth import get_user_from_request

        auth_ok, auth_err = _require_authenticated_or_local()
        if not auth_ok:
            return auth_err

        video_path = unquote(video_path).lstrip('/\\')
        norm_vp = canonical_rel_path(video_path).lower()
        req_email = (get_user_from_request(request) or '').strip().lower()
        req_ip = _get_client_ip()
        if (
            (req_email and state.is_stream_key_revoked(f"media:{req_email}:{norm_vp}"))
            or (req_ip and state.is_stream_key_revoked(f"media_ip:{req_ip}:{norm_vp}"))
        ):
            return jsonify({"error": "Reproducción detenida por el administrador"}), 403
        try:
            utils.validar_path(video_path)
        except ValueError:
            return jsonify({"error": "Ruta inválida"}), 403
        allowed, err_resp = _authorize_media_access(video_path)
        if not allowed:
            return jsonify({"error": err_resp[0]}), err_resp[1]
        try:
            from services.database import get_db
            conn = get_db()
            try:
                rows = find_media_rows(conn, video_path)
            finally:
                conn.close()
            if rows:
                video_duration = rows[0]['duration_sec'] or 0
                media_title = (rows[0]['tmdb_title'] or rows[0]['title'] or '').strip()
                if not media_id:
                    media_id = rows[0]['id']
        except Exception as e:
            print(f"⚠️ No se pudo leer la ficha de {video_path}: {e}")
    else:
        return jsonify({"error": "Missing id+token or file parameter"}), 400

    video_path = video_path.lstrip('/\\').replace('\\', '/')

    import utils
    try:
        full_video_path = str(utils.validar_path(video_path))
    except ValueError:
        return jsonify({"error": "Ruta inválida"}), 403

    if not os.path.exists(full_video_path):
        return jsonify({"error": "Archivo no encontrado"}), 404

    ua = (request.headers.get('User-Agent') or '').lower()
    is_roku_client = request.args.get('client') == 'roku' or 'roku' in ua

    # --- Fast-path Sala / Watch Party: Reutilizar el MISMO stream HLS del organizador sin abrir otro FFmpeg ---
    if shared_sid and _is_valid_hls_sid(shared_sid):
        if state.is_stream_key_revoked(f"hls:{shared_sid}"):
            return jsonify({"error": "Sala detenida por el administrador"}), 403
        with state.HLS_LOCK:
            shared_sess = state.HLS_SESSIONS.get(shared_sid)
            shared_dir = shared_sess.get('path') if shared_sess else None
            shared_same_video = bool(
                shared_sess
                and shared_dir
                and os.path.isdir(shared_dir)
                and os.path.realpath(shared_sess.get('current_video') or '') == os.path.realpath(full_video_path)
            )
            shared_playlist_ok = bool(shared_same_video and os.path.isfile(os.path.join(shared_dir, "playlist.m3u8")))
            if shared_playlist_ok:
                if token_data is not None:
                    token_data.setdefault('sessions', [])
                    if shared_sid not in token_data['sessions']:
                        token_data['sessions'].append(shared_sid)
                shared_sess['last_activity'] = _time.time()
                shared_analysis = shared_sess.get('analysis')
                shared_dur = float(shared_sess.get('duration') or video_duration or 0.0)
                shared_vv = bool(shared_sess.get('virtual_vod'))
                shared_aud_tracks = list(shared_sess.get('audio_tracks') or [])
                shared_sel_aud = shared_sess.get('selected_audio_track', 0)
                shared_quality = shared_sess.get('quality', 'original')
                shared_base_seg = int(shared_sess.get('current_seg_base') or 0)

        if shared_playlist_ok:
            _touch_hls_session(shared_sid, explicit_token=token)
            try:
                from services.database import record_user_activity
                g_ctx = _resolve_hls_client_context(
                    token=token,
                    token_data=token_data,
                    caller_sid=(request.args.get('caller_sid') or '').strip(),
                    is_tv_client=False,
                    is_roku_client=is_roku_client,
                )
                record_user_activity(
                    event_type='play_video',
                    user_email=g_ctx.get('user_email', ''),
                    username=g_ctx.get('username', ''),
                    title=media_title or os.path.basename(full_video_path),
                    subtitle='Watch Party (Stream Compartido)',
                    media_path=video_path,
                    media_type='video',
                    device_name=g_ctx.get('device_name', ''),
                    device_type=g_ctx.get('device_type', ''),
                    playback_mode='Watch Party HLS',
                    ip_address=g_ctx.get('ip_address', ''),
                    dedup_seconds=90,
                )
            except Exception:
                pass
            all_subs = _build_combined_subtitles(
                full_video_path,
                media_id=media_id,
                token=token,
                video_rel_path=video_path,
                analysis=shared_analysis,
                prefer_srt=is_roku_client,
            )
            ext_subs = [s for s in all_subs if s.get('external')]
            shared_resp = {
                "url": f"/hls/{shared_sid}/playlist.m3u8?viewer=guest",
                "shared_stream": True,
                "virtual_vod": shared_vv,
                "duration": shared_dur,
                "start_time": start_time if shared_vv else float(shared_base_seg * HLS_SEG_SECONDS),
                "audio_tracks": shared_aud_tracks,
                "selected_audio_track": shared_sel_aud,
                "quality": shared_quality,
                "session_id": shared_sid,
                "subtitle_url": ext_subs[0]["url"] if ext_subs else None,
                "subtitle_tracks": all_subs,
            }
            if token:
                shared_resp["token"] = token
            if is_roku_client and shared_vv:
                # La Roku pide siempre el primer trozo de la lista. Si la sala va a media película ese trozo no
                # existe, así que recibe una lista que empieza donde ya hay video.
                first = _room_live_segment(shared_sess, state.get_room_by_hls_sid(shared_sid))
                if first > 0:
                    shared_resp["url"] += f"&from={first}"
                    shared_resp["virtual_vod"] = False
                    shared_resp["start_time"] = float(first * HLS_SEG_SECONDS)
            return jsonify(shared_resp), 200

    # Si `session_id` está protegido por una Sala activa y quien pide no es el organizador, usar un sid propio aislado
    caller_sid = (request.args.get('caller_sid') or '').strip()
    if state.is_hls_session_protected_by_room(session_id, caller_sid=caller_sid or session_id):
        import hashlib as _hl
        session_id = f"{session_id[:36]}_g_{_hl.md5(str(_time.time()).encode()).hexdigest()[:6]}"

    stop_hls_session(session_id)

    session_dir = os.path.join(config.HLS_TEMP_DIR, session_id)
    if os.path.exists(session_dir):
        shutil.rmtree(session_dir, ignore_errors=True)
    os.makedirs(session_dir, exist_ok=True)

    selected_audio_track = None
    if audio_track_raw is not None:
        try:
            selected_audio_track = int(audio_track_raw)
        except (TypeError, ValueError):
            selected_audio_track = None

    ua = (request.headers.get('User-Agent') or '').lower()
    is_roku_client = request.args.get('client') == 'roku' or 'roku' in ua
    is_tv_client = request.args.get('client') in ('tv', 'roku') or 'okhttp' in ua or 'krakentv' in ua or is_roku_client
    force_transcode = request.args.get('force_transcode') in ('1', 'true', 'True')
    force_hls = request.args.get('force_hls') in ('1', 'true', 'True')
    downscale_1080 = request.args.get('downscale_1080') in ('1', 'true', 'True')
    quality = hls_transcoder.normalize_quality(request.args.get('quality'))
    client_ctx = _resolve_hls_client_context(
        token=token,
        token_data=token_data,
        caller_sid=caller_sid,
        is_tv_client=is_tv_client,
        is_roku_client=is_roku_client,
    )

    payload, status_code = _launch_hls_or_direct(
        session_id=session_id,
        session_dir=session_dir,
        full_video_path=full_video_path,
        video_path=video_path,
        video_duration=video_duration,
        selected_audio_track=selected_audio_track,
        start_time=start_time,
        media_id=media_id,
        token=token,
        token_data=token_data,
        force_transcode=force_transcode,
        force_hls=force_hls,
        downscale_1080=downscale_1080,
        is_tv_client=is_tv_client,
        is_roku_client=is_roku_client,
        reconnected=False,
        client_ctx=client_ctx,
        media_title=media_title,
        quality=quality,
    )
    return jsonify(payload), status_code


@hls_bp.route('/api/hls/reconnect', methods=['POST'])
def reconnect_hls():
    """Reconectar una sesión HLS expirada o caída."""
    import sqlite3
    import time as _time
    import uuid as _uuid

    data = request.get_json(silent=True) or {}
    old_session_id = data.get('old_session_id')
    token = data.get('token')
    media_id = data.get('media_id')
    audio_track = data.get('audio_track')
    try:
        start_time = max(0.0, float(data.get('start_time') or 0.0))
    except (TypeError, ValueError):
        start_time = 0.0
    new_session_id = (data.get('new_session_id') or str(_uuid.uuid4())).strip()
    if not _is_valid_hls_sid(new_session_id):
        return jsonify({"error": "Invalid new_session_id"}), 400
    if token and state.is_stream_key_revoked(f"token:{token}"):
        return jsonify({"error": "Reproducción detenida por el administrador"}), 403
    if old_session_id and state.is_stream_key_revoked(f"hls:{old_session_id}"):
        return jsonify({"error": "Sesión detenida por el administrador"}), 403
    if old_session_id and not _is_valid_hls_sid(old_session_id):
        old_session_id = None

    video_path = None
    full_video_path = None
    video_duration = 0
    prev_ctx = None

    token_data = None
    if old_session_id:
        with state.HLS_LOCK:
            old_session = state.HLS_SESSIONS.get(old_session_id)
            if old_session:
                full_video_path = old_session.get('current_video')
                video_duration = old_session.get('duration', 0)
                prev_ctx = {
                    'user_email': old_session.get('user_email', ''),
                    'username': old_session.get('username', ''),
                    'avatar': old_session.get('avatar', ''),
                    'caller_sid': old_session.get('caller_sid', ''),
                    'device_name': old_session.get('device_name', ''),
                    'device_type': old_session.get('device_type', ''),
                    'ip_address': old_session.get('ip_address', ''),
                    'title': old_session.get('title', ''),
                    'quality': old_session.get('quality', 'original'),
                }
        if full_video_path:
            video_path = os.path.relpath(full_video_path, config.DOWNLOAD_FOLDER).replace('\\', '/')

    if not full_video_path and token:
        token_data = state.STREAM_TOKENS.get(token)
        if not token_data or _time.time() > token_data.get('expires', 0):
            return jsonify({"error": "Token inválido o expirado"}), 403
        target_mid = media_id or token_data.get('id')
        if media_id and str(token_data.get('id')) != str(media_id):
            return jsonify({"error": "Token no corresponde al media solicitado"}), 403

        try:
            from services.database import get_db
            import utils
            conn = get_db()
            c = conn.cursor()
            c.execute("SELECT rel_path, duration_sec, is_adult FROM media WHERE id = ?", (target_mid,))
            row = c.fetchone()
            conn.close()
            if row:
                if bool(row['is_adult']) and not token_data.get('adult_authorized'):
                    return jsonify({"error": "Se requiere el PIN maestro para este contenido"}), 403
                video_path = row['rel_path'].lstrip('/\\').replace('\\', '/')
                video_duration = row['duration_sec'] or 0
                full_video_path = str(utils.validar_path(video_path))
                if not media_id:
                    media_id = target_mid
        except ValueError:
            return jsonify({"error": "Ruta inválida"}), 403
        except Exception as e:
            return jsonify({"error": f"DB error: {str(e)}"}), 500

    if not full_video_path or not os.path.exists(full_video_path):
        return jsonify({"error": "Video no encontrado o eliminado"}), 404

    if old_session_id:
        stop_hls_session(old_session_id)
    stop_hls_session(new_session_id)

    session_dir = os.path.join(config.HLS_TEMP_DIR, new_session_id)
    if os.path.exists(session_dir):
        shutil.rmtree(session_dir, ignore_errors=True)
    os.makedirs(session_dir, exist_ok=True)

    selected_audio_track = None
    if audio_track is not None:
        try:
            selected_audio_track = int(audio_track)
        except (TypeError, ValueError):
            selected_audio_track = None

    ua = (request.headers.get('User-Agent') or '').lower()
    is_roku_client = request.args.get('client') == 'roku' or 'roku' in ua
    is_tv_client = request.args.get('client') in ('tv', 'roku') or 'okhttp' in ua or 'krakentv' in ua or is_roku_client
    force_transcode = request.args.get('force_transcode') in ('1', 'true', 'True')
    force_hls = request.args.get('force_hls') in ('1', 'true', 'True')
    downscale_1080 = request.args.get('downscale_1080') in ('1', 'true', 'True')
    quality = hls_transcoder.normalize_quality(data.get('quality') or (prev_ctx or {}).get('quality') or 'original')
    client_ctx = prev_ctx or _resolve_hls_client_context(
        token=token,
        token_data=token_data,
        caller_sid=str(data.get('caller_sid') or ''),
        is_tv_client=is_tv_client,
        is_roku_client=is_roku_client,
    )

    payload, status_code = _launch_hls_or_direct(
        session_id=new_session_id,
        session_dir=session_dir,
        full_video_path=full_video_path,
        video_path=video_path,
        video_duration=video_duration,
        selected_audio_track=selected_audio_track,
        start_time=start_time,
        media_id=media_id,
        token=token,
        token_data=token_data,
        force_transcode=force_transcode,
        force_hls=force_hls,
        downscale_1080=downscale_1080,
        is_tv_client=is_tv_client,
        is_roku_client=is_roku_client,
        reconnected=True,
        client_ctx=client_ctx,
        media_title=(prev_ctx or {}).get('title', ''),
        quality=quality,
    )
    return jsonify(payload), status_code


@hls_bp.route('/api/hls/status')
def hls_status():
    session_id = request.args.get('sid')
    token = request.args.get('token')
    if not session_id or not _is_valid_hls_sid(session_id):
        return jsonify({"ready": False, "segments": 0, "alive": False})

    with state.HLS_LOCK:
        session = state.HLS_SESSIONS.get(session_id)
        if not session:
            return jsonify({"ready": False, "segments": 0, "alive": False})
        session_dir = session.get('path', '')
        proc = session.get('process')
        is_vv = bool(session.get('virtual_vod'))

    if not session_dir or not os.path.exists(session_dir):
        return jsonify({"ready": False, "segments": 0, "alive": False})

    _touch_hls_session(session_id, explicit_token=token)
    alive = bool(proc and proc.poll() is None)
    segment_files = [f for f in os.listdir(session_dir) if f.endswith(('.ts', '.m4s'))]
    segment_count = len(segment_files)
    ready = segment_count >= (1 if is_vv else 2)

    # FFmpeg termina antes que la película: la sesión sigue siendo válida aunque el proceso ya no viva.
    return jsonify({"ready": ready, "segments": segment_count, "alive": alive, "session": True, "virtual_vod": is_vv})


@hls_bp.route('/api/hls/stop', methods=['POST'])
def stop_hls():
    from routes.api import _is_direct_local_request, _is_request_superadmin
    from services.auth import get_user_from_request

    session_id = request.args.get('sid')
    caller_sid = (request.args.get('caller_sid') or '').strip()

    if not session_id:
        return jsonify({"error": "Missing session_id"}), 400

    with state.HLS_LOCK:
        sess = state.HLS_SESSIONS.get(session_id)
        sess_email = str(sess.get('user_email') or '').strip().lower() if sess else ''
        sess_caller = str(sess.get('caller_sid') or '').strip() if sess else ''

    is_direct = _is_direct_local_request() and not request.headers.get('Authorization')
    req_email = (get_user_from_request(request) or '').strip().lower()
    if sess and not is_direct and not _is_request_superadmin():
        if req_email and sess_email and req_email != sess_email:
            return jsonify({"error": "No autorizado para detener esta sesión"}), 403
        if sess_caller and caller_sid and caller_sid != sess_caller:
            return jsonify({"error": "No autorizado para detener esta sesión"}), 403
        if (sess_email or sess_caller) and not req_email and not caller_sid:
            return jsonify({"error": "No autorizado para detener esta sesión"}), 403

    if state.is_hls_session_protected_by_room(session_id, caller_sid=caller_sid):
        return jsonify({"success": True, "shared_kept": True})

    stop_hls_session(session_id)
    return jsonify({"success": True})


def stop_hls_session(session_id):
    if not session_id:
        return
    with state.HLS_LOCK:
        session = state.HLS_SESSIONS.pop(session_id, None)
    if session:
        state.terminate_ffmpeg_safely(session.get('process'))
        s_path = session.get('path')
        if s_path and os.path.exists(s_path):
            try:
                shutil.rmtree(s_path, ignore_errors=True)
            except Exception as e:
                print(f"Error deleting HLS temp folder: {e}")


@hls_bp.route('/hls/<session_id>/<path:filename>')
def serve_hls_segment(session_id, filename):
    import time as _time
    from pathlib import Path

    if not _is_valid_hls_sid(session_id):
        return "Session not found", 404

    cast_token = request.args.get('token')
    if state.is_stream_key_revoked(f"hls:{session_id}") or (cast_token and state.is_stream_key_revoked(f"token:{cast_token}")):
        return "Reproducción detenida por el administrador", 403
    if cast_token and cast_token.startswith(('shr_', 'wps_')):
        token_data = state.STREAM_TOKENS.get(cast_token)
        if not token_data or _time.time() > float(token_data.get('expires', 0)):
            return "Token inválido o expirado", 403
        allowed_sessions = set(token_data.get('sessions') or ())
        if token_data.get('shared_sid'):
            allowed_sessions.add(token_data.get('shared_sid'))
        if session_id not in allowed_sessions:
            return "Token no válido para esta sesión", 403
    with state.HLS_LOCK:
        session = state.HLS_SESSIONS.get(session_id)

    if session is None:
        if not cast_token:
            return "Session not found", 404
        token_data = state.STREAM_TOKENS.get(cast_token)
        if not token_data or _time.time() > token_data.get('expires', 0):
            return "Token inválido o expirado", 403
        if session_id not in token_data.get('sessions', []):
            return "Token no válido para esta sesión", 403
        with state.HLS_LOCK:
            session = state.HLS_SESSIONS.get(session_id)

    if not session or not session.get('path'):
        return "Session not found", 404

    if not filename or not _SAFE_HLS_FILE_RE.fullmatch(filename):
        return "Archivo HLS no permitido", 403

    _touch_hls_session(session_id, explicit_token=cast_token)

    session_root = Path(session['path']).resolve()
    file_path = (session_root / filename).resolve()
    try:
        file_path.relative_to(session_root)
    except ValueError:
        return "Acceso denegado", 403

    seg_match = re.match(r'^seg_(\d+)\.(ts|m4s)$', filename)
    if seg_match and session.get('virtual_vod') and not (file_path.is_file() and file_path.stat().st_size > 0):
        req_seg = int(seg_match.group(1))
        total_segs = int(session.get('total_segs') or 0)
        if total_segs > 0 and req_seg >= total_segs:
            return "Segment out of range", 404
        if _is_room_guest(session_id, cast_token):
            # Solo el organizador mueve la conversión: si un invitado la reiniciara, cortaría el video a toda la sala.
            # Se espera sin tomar el candado, para no frenar al organizador cuando es él quien está saltando.
            near = int(session.get('current_seg_base', 0)) <= req_seg <= _encoder_head(session) + 5
            deadline = _time.time() + (12.0 if near else 6.0)
            while _time.time() < deadline and not (file_path.is_file() and file_path.stat().st_size > 0):
                _time.sleep(0.15)
            if not (file_path.is_file() and file_path.stat().st_size > 0):
                # 503 y no 409: hls.js reintenta con los 5xx y se rinde con los 4xx.
                return Response("La sala todavía no llega a esta parte", status=503, headers={'Retry-After': '2', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store'})
        seg_lock = session.setdefault('lock', threading.Lock())
        with seg_lock:
            if not (file_path.is_file() and file_path.stat().st_size > 0):
                proc = session.get('process')
                cur_base = int(session.get('current_seg_base', 0))
                alive = bool(proc and proc.poll() is None)
                # Esperar si FFmpeg está a punto de llegar. Se mide desde donde va, no desde donde empezó:
                # si no, pedir el siguiente trozo mataba y reiniciaba la conversión (tirones).
                if alive and cur_base <= req_seg <= max(cur_base, _encoder_head(session)) + 5:
                    deadline = _time.time() + 12.0
                    while _time.time() < deadline:
                        if file_path.is_file() and file_path.stat().st_size > 0:
                            break
                        if proc.poll() is not None:
                            break
                        _time.sleep(0.1)
                if not (file_path.is_file() and file_path.stat().st_size > 0):
                    # Seek / re-target FFmpeg bajo demanda desde el segmento solicitado
                    state.terminate_ffmpeg_safely(session.get('process'))
                    new_proc, _, _, _err = hls_transcoder.start_hls_session(
                        session['current_video'],
                        session['path'],
                        selected_audio_index=session.get('selected_audio_track'),
                        hls_mode='stream',
                        hls_segment_type=session.get('hls_segment_type', 'mpegts'),
                        force_transcode=bool(session.get('force_transcode')),
                        downscale_1080=bool(session.get('downscale_1080')),
                        is_tv_client=bool(session.get('is_tv_client')),
                        start_seg=req_seg,
                        virtual_vod=True,
                        precomputed_analysis=session.get('analysis'),
                        force_hls=True,
                        quality=session.get('quality', 'original'),
                    )
                    if new_proc and new_proc != "DIRECT":
                        session['process'] = new_proc
                        session['current_seg_base'] = req_seg
                        session['last_activity'] = _time.time()
                        _wait_virtual_vod_segment(
                            process=new_proc,
                            session_dir=session['path'],
                            seg_index=req_seg,
                            seg_ext=session.get('seg_ext', 'ts'),
                            hls_segment_type=session.get('hls_segment_type', 'mpegts'),
                            timeout_seconds=18.0,
                            log_prefix='[HLS Seek VOD]',
                        )

    if not file_path.is_file():
        return "File not found", 404
    file_path = str(file_path)
    
    if filename.endswith('.m3u8'):
        mimetype = 'application/vnd.apple.mpegurl'
        is_guest_view = request.args.get('viewer') == 'guest'
        extra = '&'.join(([f"token={cast_token}"] if cast_token else []) + (['viewer=guest'] if is_guest_view else []))
        if extra:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            if is_guest_view and session.get('virtual_vod'):
                content = _playlist_from_segment(content, request.args.get('from', 0, type=int))
            lines = content.strip().split('\n')
            rewritten = []
            for line in lines:
                stripped = line.strip()
                if stripped and not stripped.startswith('#'):
                    separator = '&' if '?' in stripped else '?'
                    line = f"{stripped}{separator}{extra}"
                rewritten.append(line)
            response = Response('\n'.join(rewritten), mimetype=mimetype)
        else:
            response = send_file(file_path, mimetype=mimetype, conditional=False, etag=False, max_age=0)
    elif filename.endswith('.ts'):
        mimetype = 'video/MP2T'
        response = send_file(file_path, mimetype=mimetype, conditional=False, etag=False, max_age=0)
    elif filename.endswith('.m4s'):
        mimetype = 'video/iso.segment'
        response = send_file(file_path, mimetype=mimetype, conditional=False, etag=False, max_age=0)
    elif filename.endswith('.mp4'):
        mimetype = 'video/mp4'
        response = send_file(file_path, mimetype=mimetype, conditional=False, etag=False, max_age=0)
    else:
        mimetype = 'application/octet-stream'
        response = send_file(file_path, mimetype=mimetype)
    
    response.headers['Access-Control-Allow-Origin'] = '*'
    is_room_segment = (
        filename.endswith(('.ts', '.m4s'))
        and state.get_room_by_hls_sid(session_id) is not None
    )
    if is_room_segment:
        # Segmentos inmutables de una sala activa: cacheable brevemente por navegador y Cloudflare Tunnel
        response.headers['Cache-Control'] = 'public, max-age=120'
    elif filename.endswith(('.m3u8', '.ts', '.m4s', '.mp4')):
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    return response
