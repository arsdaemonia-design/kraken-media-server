"""Android TV catalog endpoints. Playback remains on Kraken's shared HLS API."""

import hashlib
import io
import json
import mimetypes
import os
import re
import threading
import time
import unicodedata
import requests

from urllib.parse import quote
from flask import Blueprint, jsonify, make_response, request, send_file
from PIL import Image

import config
from routes.api import caratula, _check_header_master_pin, _get_token_expiry_status
from services import collections as collections_service
from services.auth import get_user_from_request
from services.database import get_db
from services.video_tagger import is_kid_safe_video

tv_bp = Blueprint("tv_api", __name__)

# Semáforo para limitar decodificación/extracción concurrente de carátulas y evitar sobrecarga de disco/RAM
_COVER_EXTRACT_SEM = threading.BoundedSemaphore(4)


def _source_stamp(response):
    """
    Fecha exacta del original que devuelve caratula(), o None si no la trae.
    Last-Modified solo llega al segundo; el ETag de send_file empieza por la fecha con decimales.
    """
    stamp = getattr(response, "last_modified", None)
    if not stamp:
        return None
    seconds = stamp.timestamp()
    try:
        exact = float((response.get_etag()[0] or "").split("-")[0])
        if abs(exact - seconds) < 2:
            return exact
    except (TypeError, ValueError):
        pass
    return seconds


def _derivative_is_current(cache_path, stamp):
    """La copia reducida lleva la misma fecha que su original: si cambia la portada, deja de valer."""
    try:
        return stamp is not None and abs(os.path.getmtime(cache_path) - stamp) < 0.001
    except OSError:
        return False


def _send_derivative(cache_path, stamp=None):
    if stamp is not None:
        try:
            os.utime(cache_path, (stamp, stamp))
        except OSError:
            pass
    response = send_file(cache_path, mimetype="image/jpeg", conditional=True, max_age=600)
    response.headers["Cache-Control"] = "public, max-age=600, must-revalidate"
    return response



def _norm_search_text(value):
    """Strip diacritics/accents and lowercase text for flexible TV search."""
    if not value:
        return ""
    nfd = unicodedata.normalize("NFD", str(value))
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return stripped.casefold()

_KID_BLOCKED_RATINGS = (
    "PG-13", "B-15", "R", "NC-17", "TV-14", "TV-MA", "18", "16", "16+", "18+",
    "MA15+", "M", "C", "D", "MA", "R18+", "R15+",
)


def _tv_genres(*values):
    """Normalize genre metadata from both current and legacy database fields."""
    genres = []
    for value in values:
        if not value:
            continue
        if isinstance(value, (list, tuple, set)):
            candidates = value
        else:
            text = str(value).strip()
            try:
                decoded = json.loads(text) if text.startswith("[") else None
            except (TypeError, ValueError):
                decoded = None
            candidates = decoded if isinstance(decoded, list) else re.split(r"[,;|]", text)
        for candidate in candidates:
            genre = str(candidate).strip()
            if genre and genre.casefold() not in {"otros", "unknown", "desconocido", "generos"}:
                if genre.casefold() not in {item.casefold() for item in genres}:
                    genres.append(genre)
    return genres


def _tv_library_category(parts, fallback):
    """Skip the structural Video/ container and return the user's library folder."""
    if parts and parts[0].casefold() in {"video", "videos", "media"}:
        if len(parts) > 1 and parts[1].strip():
            return parts[1].strip()
    if parts and parts[0].strip():
        return parts[0].strip()
    return fallback or "Videos"


_SEASON_DIR_RE = re.compile(
    r"^(?:(?:temporadas?|seasons?|temp(?:orada)?)(?:\b|[\s._-]*\d+)|[st]\d{1,2}(?:$|[\s._-])|(?:ovas?|oads?|onas?|especiales?|specials?)(?:\b|[\s._-]*\d+))",
    re.IGNORECASE,
)
_SERIES_CAT_RE = re.compile(
    r"^(?:series|anime|doramas?|k-?dramas?|tv[\s._-]?shows?|caricaturas?)$",
    re.IGNORECASE,
)
_EXPLICIT_EPISODE_RE = re.compile(
    r"(?:S\d{1,2}\s*E\d{1,3}|\b\d{1,2}x\d{1,3}\b|\bepisodio\s*\d+|\bcap[ií]tulo\s*\d+|\bepisode\s*\d+|\b(?:cap|ep)\.?\s*\d+\b)",
    re.IGNORECASE,
)


def _row_get(row, key, default=None):
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def _is_series_row(row, parts=None):
    """Unified series detection shared by TV library, similar titles, backdrop, and episodes."""
    from services.video_tagger import is_series_pattern, is_series_episode

    rel_path = str(_row_get(row, "rel_path") or _row_get(row, "path") or "").replace("\\", "/").strip("/")
    if parts is None:
        parts = [p for p in rel_path.split("/") if p]
    else:
        parts = [p for p in parts if p]
    if len(parts) < 2:
        return False

    folder_type = str(_row_get(row, "folder_type") or "").strip().lower()
    if folder_type == "series":
        return True

    # Season/OVA/Special folder anywhere above filename -> definitely a series
    if any(_SEASON_DIR_RE.match(p) for p in parts[:-1]):
        return True

    filename = parts[-1]
    if is_series_pattern(rel_path):
        # Avoid classifying a standalone movie inside Video/Anime/Movie.mp4 as a series
        cat_idx = next((i for i, p in enumerate(parts[:-1]) if _SERIES_CAT_RE.match(p)), -1)
        if cat_idx >= 0 and len(parts) >= cat_idx + 3:
            # e.g. Video/Series/ShowName/ep.mp4 or Video/Anime/ShowName/ep.mp4
            return True
        if is_series_episode(filename):
            return True

    # Explicit S01E01 / 1x01 / Episodio N / Cap N pattern even outside a Series folder
    base_no_ext = os.path.splitext(filename)[0]
    if _EXPLICIT_EPISODE_RE.search(base_no_ext):
        return True

    return False


def _tv_series_root(parts):
    """Return the series directory before its first season directory (preserving disk casing)."""
    clean_parts = [p for p in parts if p]
    for index, part in enumerate(clean_parts[:-1]):
        if _SEASON_DIR_RE.match(part):
            if index:
                return "/".join(clean_parts[:index])
    # Preserve support for older libraries without a named season directory.
    return "/".join(clean_parts[:3]) if len(clean_parts) >= 3 else "/".join(clean_parts[:-1])


def _season_bucket_key(series_path, rel_path):
    """Return a normalized key identifying the season bucket for an episode."""
    rel_clean = str(rel_path or "").replace("\\", "/").strip("/")
    sp_clean = str(series_path or "").replace("\\", "/").strip("/")
    if sp_clean and rel_clean.casefold().startswith((sp_clean + "/").casefold()):
        relative = rel_clean[len(sp_clean):].strip("/")
    else:
        relative = rel_clean
    path_parts = [p for p in relative.split("/") if p]
    if len(path_parts) > 1:
        raw_season = path_parts[0]
        if raw_season.lower() in {"temporadas", "seasons", "season"} and len(path_parts) > 2:
            raw_season = path_parts[1]
        return raw_season.strip().casefold() or "__root__"
    return "__root__"


def _clean_tv_episode_title(raw_title, filename):
    """Normalize episode titles when the database holds raw language or codec tags."""
    text = str(raw_title or "").strip()
    if not text or re.match(r"^(?:ingles|latino|castellano|español|dual|subs?)[\]\)]*$", text, re.IGNORECASE):
        base = os.path.splitext(os.path.basename(filename))[0]
        cleaned = re.sub(r"\[.*?\]|\(.*?\)", "", base).strip()
        cleaned = re.sub(r"\b(?:720p|1080p|2160p|4k|x264|x265|hevc|web-dl|webrip|bluray|nf|amzn)\b", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"(\w)_(\w)", r"\1'\2", cleaned)
        cleaned = re.sub(r"_(\d+)", r"'\1", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" -_")
        return cleaned or base
    return text


def _tv_user_context(conn):
    is_expired, _ = _get_token_expiry_status(request)
    if is_expired:
        return None, False, False
    email = get_user_from_request(request)
    if not email:
        return None, False, False
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    sel = "email, is_kid_mode, trial_expires_at" if "trial_expires_at" in cols else "email, is_kid_mode"
    user = conn.execute(f"SELECT {sel} FROM users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
    if not user:
        return None, False, False
    if "trial_expires_at" in cols and user["trial_expires_at"] and time.time() > float(user["trial_expires_at"]):
        return None, False, False
    body_kid = False
    if request.method == "POST":
        jbody = request.get_json(silent=True)
        if isinstance(jbody, dict):
            body_kid = jbody.get("kid") in (True, 1, "1", "true", "yes")
    kid_mode = bool(user["is_kid_mode"]) or request.args.get("kid") in ("1", "true", "yes") or body_kid
    has_pin = _check_header_master_pin(request.headers.get("X-Master-Pin")) and not kid_mode
    return user["email"], kid_mode, has_pin


def _apply_tv_visibility(query, args, kid_mode, has_pin):
    if kid_mode or not has_pin:
        query += " AND COALESCE(is_adult, 0) = 0"
    if kid_mode:
        placeholders = ",".join("?" for _ in _KID_BLOCKED_RATINGS)
        query += f" AND UPPER(TRIM(COALESCE(tmdb_rating, ''))) NOT IN ({placeholders})"
        args.extend(_KID_BLOCKED_RATINGS)
    return query, args


@tv_bp.route("/api/tv/library")
def tv_library_page():
    """Return a paginated TV catalog with episodes grouped into series cards."""
    try:
        offset = max(0, int(request.args.get("offset", 0)))
        # Cada página relee todo el catálogo: una TV que lo quiere entero debe poder pedirlo de una vez.
        limit = min(1000, max(1, int(request.args.get("limit", 40))))
    except (TypeError, ValueError):
        return jsonify({"error": "offset/limit inválidos"}), 400

    conn = get_db()
    try:
        _email, kid_mode, has_pin = _tv_user_context(conn)
        if not _email:
            return jsonify({"error": "Sesión requerida"}), 401

        cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
        has_backdrop_col = "tmdb_backdrop" in cols
        has_country_col = "tmdb_country" in cols
        backdrop_sel = "m.tmdb_backdrop" if has_backdrop_col else "NULL AS tmdb_backdrop"
        country_sel = "m.tmdb_country" if has_country_col else "NULL AS tmdb_country"

        query = f"""
            SELECT m.id, m.tmdb_id, m.rel_path, m.filename, m.title, m.tmdb_title, m.tmdb_year,
                   m.tmdb_overview, m.tmdb_poster, {backdrop_sel}, m.tmdb_genres, m.genre,
                   m.folder_type, m.is_adult, m.tmdb_rating,
                   m.tmdb_collection_id, m.tmdb_collection_name, m.tmdb_collection_poster,
                   m.tmdb_director, m.tmdb_cast, m.tmdb_studio, m.tmdb_keywords,
                   m.tmdb_vote_average, {country_sel}, m.duration_sec, m.video_resolution,
                   COALESCE(up.progress_seconds, 0) AS progress_seconds
            FROM media m
            LEFT JOIN user_progress up ON up.media_id = m.id AND up.user_email = ?
            WHERE m.media_type = 'video' AND COALESCE(m.is_hidden, 0) = 0
        """
        query, args = _apply_tv_visibility(query, [_email], kid_mode, has_pin)
        rows = conn.execute(query + " ORDER BY COALESCE(m.tmdb_title, m.title, m.filename), m.id", args).fetchall()

        catalog = {}
        season_sets = {}
        genre_options = set()
        country_options = set()
        for row in rows:
            if kid_mode and not is_kid_safe_video(row):
                continue
            rel_path = (row["rel_path"] or "").replace("\\", "/").strip("/")
            parts = [p for p in rel_path.split("/") if p]
            row_genres = _tv_genres(row["tmdb_genres"], row["genre"])
            genre_options.update(row_genres)
            row_country = str(row["tmdb_country"] or "").strip()
            for c_code in row_country.split(","):
                c_clean = c_code.strip().upper()
                if len(c_clean) == 2:
                    country_options.add(c_clean)
            is_series = _is_series_row(row, parts)
            series_path = _tv_series_root(parts) if is_series else None
            # Keep original disk casing in "path" (watchlist compatibility), fold only internal map key
            key = f"series:{series_path.casefold()}" if is_series else f"video:{row['id']}"

            if is_series and key in catalog:
                catalog[key]["episode_count"] += 1
                season_sets[key].add(_season_bucket_key(catalog[key]["series_path"], rel_path))
                catalog[key]["season_count"] = max(1, len(season_sets[key]))
                if not catalog[key].get("poster") and row["tmdb_poster"]:
                    catalog[key]["poster"] = row["tmdb_poster"]
                if not catalog[key].get("backdrop") and row["tmdb_backdrop"]:
                    catalog[key]["backdrop"] = row["tmdb_backdrop"]
                if not catalog[key].get("overview") and row["tmdb_overview"]:
                    catalog[key]["overview"] = row["tmdb_overview"]
                if not catalog[key].get("year") and row["tmdb_year"]:
                    catalog[key]["year"] = row["tmdb_year"]
                if not catalog[key].get("country") and row_country:
                    catalog[key]["country"] = row_country
                if not catalog[key].get("resolution") and row["video_resolution"]:
                    catalog[key]["resolution"] = row["video_resolution"]
                if not catalog[key].get("vote_average") and row["tmdb_vote_average"]:
                    catalog[key]["vote_average"] = row["tmdb_vote_average"]
                if float(row["progress_seconds"] or 0) > float(catalog[key].get("progress_seconds") or 0):
                    catalog[key]["progress_seconds"] = int(row["progress_seconds"] or 0)
                catalog[key]["genres"] = list(dict.fromkeys(catalog[key]["genres"] + [
                    genre for genre in row_genres
                ]))
                continue

            poster = row["tmdb_poster"]
            if is_series and not poster:
                series_poster = os.path.basename(series_path) + ".jpg"
                if os.path.isfile(os.path.join(config.THUMBNAILS_FOLDER, series_poster)):
                    poster = series_poster

            if is_series:
                season_sets[key] = {_season_bucket_key(series_path, rel_path)}

            catalog[key] = {
                "id": row["id"],
                "tmdb_id": row["tmdb_id"],
                "title": row["tmdb_title"] or (os.path.basename(series_path) if is_series else row["title"]) or row["filename"],
                "path": series_path if is_series else rel_path,
                "poster": poster or row["rel_path"],
                "backdrop": row["tmdb_backdrop"],
                "overview": row["tmdb_overview"],
                "category": "Series" if is_series else (row["folder_type"] or "Videos"),
                "library_category": _tv_library_category(parts, row["folder_type"]),
                "year": row["tmdb_year"],
                "genres": row_genres,
                "country": row_country or None,
                "duration_seconds": 0 if is_series else int(row["duration_sec"] or 0),
                "progress_seconds": int(row["progress_seconds"] or 0),
                "is_adult": bool(row["is_adult"]),
                "kind": "series" if is_series else "movie",
                "episode_count": 1 if is_series else 0,
                "season_count": 1 if is_series else 0,
                "series_path": series_path,
                "collection_id": row["tmdb_collection_id"],
                "collection_name": row["tmdb_collection_name"],
                "collection_poster": row["tmdb_collection_poster"],
                "director": row["tmdb_director"],
                "cast": row["tmdb_cast"],
                "studio": row["tmdb_studio"],
                "keywords": row["tmdb_keywords"],
                "vote_average": row["tmdb_vote_average"],
                "resolution": row["video_resolution"],
            }

        items = list(catalog.values())
        total = len(items)
        page = items[offset:offset + limit]
        next_offset = offset + len(page)
        adult_exists = False if kid_mode else bool(conn.execute(
            "SELECT 1 FROM media WHERE media_type = 'video' AND COALESCE(is_adult, 0) = 1 LIMIT 1"
        ).fetchone())
        return jsonify({
            "items": page,
            "offset": offset,
            "limit": limit,
            "total": total,
            "next_offset": next_offset if next_offset < total else None,
            "has_adult_vault": adult_exists,
            "adult_unlocked": bool(has_pin and not kid_mode),
            "is_kid_mode": kid_mode,
            "genres": sorted(genre_options, key=str.casefold),
            "countries": sorted(country_options),
            "categories": sorted({item["library_category"] for item in items}, key=str.casefold),
            "types": ["movie", "series"],
        })
    finally:
        conn.close()


@tv_bp.route("/api/tv/backdrop/<int:media_id>")
def tv_backdrop(media_id):
    """Resolve a single wide TMDB image for the TV hero after checking visibility."""
    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401
        cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
        bd_col = "tmdb_backdrop" if "tmdb_backdrop" in cols else "NULL AS tmdb_backdrop"
        kw_col = "tmdb_keywords" if "tmdb_keywords" in cols else "NULL AS tmdb_keywords"
        row = conn.execute(
            f"SELECT tmdb_id, folder_type, is_adult, tmdb_rating, is_hidden, rel_path, title, tmdb_title, tmdb_genres, genre, {kw_col}, {bd_col} FROM media WHERE id = ? AND media_type = 'video'",
            (media_id,),
        ).fetchone()
        if not row or row["is_hidden"]:
            return jsonify({"url": None}), 404
        if (row["is_adult"] and (kid_mode or not has_pin)) or (
            kid_mode and not is_kid_safe_video(row)
        ):
            return jsonify({"error": "Contenido no disponible"}), 403
        local_bd = str(row["tmdb_backdrop"] or "").strip()
        if local_bd:
            if local_bd.startswith("http://") or local_bd.startswith("https://") or local_bd.startswith("/caratula/"):
                return jsonify({"url": local_bd})
            if local_bd.startswith("/"):
                return jsonify({"url": f"https://image.tmdb.org/t/p/w1280{local_bd}"})
            return jsonify({"url": f"/caratula/{quote(local_bd, safe='')}"})
        tmdb_id = row["tmdb_id"]
        if not tmdb_id:
            return jsonify({"url": None})
        from services.video_tagger import get_tmdb_api_key, TMDB_BASE_URL

        bd_parts = [p for p in str(row["rel_path"] or "").replace("\\", "/").strip("/").split("/") if p]
        media_type = "tv" if _is_series_row(row, bd_parts) else "movie"
        response = requests.get(
            f"{TMDB_BASE_URL}/{media_type}/{tmdb_id}",
            params={"api_key": get_tmdb_api_key(), "language": "es-MX"},
            timeout=8,
        )
        if response.status_code != 200:
            return jsonify({"url": None})
        backdrop_path = response.json().get("backdrop_path")
        if not backdrop_path:
            return jsonify({"url": None})
        return jsonify({"url": f"https://image.tmdb.org/t/p/w1280{backdrop_path}"})
    except requests.RequestException:
        return jsonify({"url": None})
    finally:
        conn.close()




@tv_bp.route("/api/tv/similar/<int:media_id>")
def tv_similar_titles(media_id):
    """Return up to 12 similar titles from the user's video library based on collection, director, genres, and cast."""
    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401
        ref = conn.execute(
            """SELECT id, rel_path, tmdb_id, title, tmdb_title, tmdb_collection_id, tmdb_collection_name,
                      tmdb_director, tmdb_cast, tmdb_studio, tmdb_keywords, tmdb_genres, genre, tmdb_year, folder_type
               FROM media WHERE id = ? AND media_type = 'video'""",
            (media_id,),
        ).fetchone()
        if not ref:
            return jsonify({"items": []})

        query = """
            SELECT id, rel_path, tmdb_id, filename, title, tmdb_title, tmdb_year,
                   tmdb_poster, tmdb_genres, genre, folder_type, is_adult, tmdb_rating,
                   tmdb_collection_id, tmdb_collection_name, tmdb_director, tmdb_cast,
                   tmdb_studio, tmdb_keywords, tmdb_vote_average
            FROM media
            WHERE media_type = 'video' AND id != ? AND COALESCE(is_hidden, 0) = 0
        """
        query, args = _apply_tv_visibility(query, [media_id], kid_mode, has_pin)
        rows = conn.execute(query, args).fetchall()

        ref_parts = [p for p in (ref["rel_path"] or "").replace("\\", "/").strip("/").split("/") if p]
        ref_is_series = _is_series_row(ref, ref_parts)
        ref_series_path = _tv_series_root(ref_parts) if ref_is_series else None
        ref_tmdb_id = int(ref["tmdb_id"] or 0)
        seen_entities = set()
        if ref_series_path:
            seen_entities.add(f"series:{ref_series_path.casefold()}")
        if ref_tmdb_id > 0:
            seen_entities.add(f"tmdb:{'series' if ref_is_series else 'movie'}:{ref_tmdb_id}")

        ref_coll = str(ref["tmdb_collection_id"] or ref["tmdb_collection_name"] or "").strip().lower()
        ref_directors = {d.strip().lower() for d in str(ref["tmdb_director"] or "").split(",") if d.strip()}
        ref_cast = {c.strip().lower() for c in str(ref["tmdb_cast"] or "").split(",") if c.strip()}
        ref_genres = {g.strip().lower() for g in _tv_genres(ref["tmdb_genres"], ref["genre"])}
        ref_keywords = {k.strip().lower() for k in str(ref["tmdb_keywords"] or "").split(",") if k.strip()}

        scored = []
        for r in rows:
            if kid_mode and not is_kid_safe_video(r):
                continue
            r_rel = (r["rel_path"] or "").replace("\\", "/").strip("/")
            r_parts = [p for p in r_rel.split("/") if p]
            r_is_series = _is_series_row(r, r_parts)
            r_series_path = _tv_series_root(r_parts) if r_is_series else None
            r_tmdb_id = int(r["tmdb_id"] or 0)
            r_entity_key = f"series:{r_series_path.casefold()}" if r_is_series else f"video:{r['id']}"
            r_tmdb_key = f"tmdb:{'series' if r_is_series else 'movie'}:{r_tmdb_id}" if r_tmdb_id > 0 else None

            if r_entity_key in seen_entities or (r_tmdb_key and r_tmdb_key in seen_entities):
                continue

            score = 0
            reason = "Recomendado"
            r_coll = str(r["tmdb_collection_id"] or r["tmdb_collection_name"] or "").strip().lower()
            if ref_coll and r_coll and (ref_coll == r_coll):
                score += 85
                reason = "Misma Saga / Colección"
            r_directors = {d.strip().lower() for d in str(r["tmdb_director"] or "").split(",") if d.strip()}
            common_dir = ref_directors.intersection(r_directors)
            if common_dir:
                score += 45
                if score < 85:
                    reason = f"Del director {list(common_dir)[0].title()}"
            r_kw = {k.strip().lower() for k in str(r["tmdb_keywords"] or "").split(",") if k.strip()}
            common_kw = ref_keywords.intersection(r_kw)
            if common_kw:
                score += min(len(common_kw) * 20, 60)
            r_cast = {c.strip().lower() for c in str(r["tmdb_cast"] or "").split(",") if c.strip()}
            common_cast = ref_cast.intersection(r_cast)
            if common_cast:
                score += min(len(common_cast) * 18, 54)
                if score < 45:
                    reason = f"Con {list(common_cast)[0].title()}"
            r_genres = {g.strip().lower() for g in _tv_genres(r["tmdb_genres"], r["genre"])}
            common_genres = ref_genres.intersection(r_genres)
            if common_genres:
                score += len(common_genres) * 15
                if score < 40 and not ref_coll and not common_dir:
                    reason = f"Género: {list(common_genres)[0].title()}"

            if score >= 18:
                seen_entities.add(r_entity_key)
                if r_tmdb_key:
                    seen_entities.add(r_tmdb_key)
                scored.append({
                    "id": r["id"],
                    "title": r["tmdb_title"] or (os.path.basename(r_series_path) if r_is_series else r["title"]) or r["filename"],
                    "path": r_series_path if r_is_series else r_rel,
                    "kind": "series" if r_is_series else "movie",
                    "poster": r["tmdb_poster"] or r["rel_path"],
                    "year": r["tmdb_year"],
                    "vote_average": r["tmdb_vote_average"],
                    "score": score,
                    "reason": reason
                })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return jsonify({"items": scored[:12]})
    finally:
        conn.close()


@tv_bp.route("/api/tv/episodes")
def tv_series_episodes():
    """Return seasons and episodes for the selected series directory, with progress and metadata."""
    series_path = request.args.get("path", "").replace("\\", "/").strip("/")
    parts = series_path.split("/")
    if not series_path or any(part in ("", ".", "..") for part in parts):
        return jsonify({"error": "Ruta de serie inválida"}), 400

    conn = get_db()
    try:
        _email, kid_mode, has_pin = _tv_user_context(conn)
        if not _email:
            return jsonify({"error": "Sesión requerida"}), 401

        cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
        kw_sel = "m.tmdb_keywords" if "tmdb_keywords" in cols else "NULL AS tmdb_keywords"
        query = f"""
            SELECT m.id, m.rel_path, m.filename, m.title, m.folder_type, m.is_adult, m.tmdb_rating,
                   m.tmdb_poster, m.tmdb_id, m.tmdb_title, m.tmdb_overview, m.tmdb_year,
                   m.tmdb_genres, {kw_sel}, m.genre, m.duration_sec,
                   p.progress_seconds, p.duration_seconds, p.is_finished, p.last_watched
            FROM media m
            LEFT JOIN user_progress p ON p.media_id = m.id AND p.user_email = ?
            WHERE m.media_type = 'video'
              AND substr(replace(m.rel_path, '\\', '/'), 1, ?) = ? COLLATE NOCASE
              AND COALESCE(m.is_hidden, 0) = 0
        """
        args = [_email, len(series_path) + 1, series_path + "/"]
        query, args = _apply_tv_visibility(query, args, kid_mode, has_pin)
        rows = conn.execute(query + " ORDER BY m.rel_path LIMIT 500", args).fetchall()

        # Fallback por tmdb_id si la ruta de carpeta varió o no coincidió por prefijo
        raw_tmdb_param = request.args.get("tmdb_id")
        if not rows and raw_tmdb_param:
            try:
                tmdb_id_val = int(raw_tmdb_param)
            except (TypeError, ValueError):
                tmdb_id_val = 0
            if tmdb_id_val > 0:
                fb_query = f"""
                    SELECT m.id, m.rel_path, m.filename, m.title, m.folder_type, m.is_adult, m.tmdb_rating,
                           m.tmdb_poster, m.tmdb_id, m.tmdb_title, m.tmdb_overview, m.tmdb_year,
                           m.tmdb_genres, {kw_sel}, m.genre, m.duration_sec,
                           p.progress_seconds, p.duration_seconds, p.is_finished, p.last_watched
                    FROM media m
                    LEFT JOIN user_progress p ON p.media_id = m.id AND p.user_email = ?
                    WHERE m.media_type = 'video'
                      AND m.tmdb_id = ?
                      AND COALESCE(m.is_hidden, 0) = 0
                """
                fb_args = [_email, tmdb_id_val]
                fb_query, fb_args = _apply_tv_visibility(fb_query, fb_args, kid_mode, has_pin)
                fb_rows = conn.execute(fb_query + " ORDER BY m.rel_path LIMIT 500", fb_args).fetchall()
                rows = [
                    r for r in fb_rows
                    if _is_series_row(r, [p for p in str(r["rel_path"] or "").replace("\\", "/").strip("/").split("/") if p])
                ]
                if rows:
                    first_parts = [p for p in str(rows[0]["rel_path"] or "").replace("\\", "/").strip("/").split("/") if p]
                    series_path = _tv_series_root(first_parts)

        if kid_mode:
            rows = [r for r in rows if is_kid_safe_video(r)]

        episodes = []
        series_info = {
            "title": os.path.basename(series_path),
            "overview": None,
            "year": None,
            "genres": [],
            "poster": None,
            "backdrop_url": None,
            "tmdb_id": None
        }

        for row in rows:
            if not series_info["overview"] and row["tmdb_overview"]:
                series_info["overview"] = row["tmdb_overview"]
            if not series_info["year"] and row["tmdb_year"]:
                series_info["year"] = row["tmdb_year"]
            if (series_info["title"] == os.path.basename(series_path) or not series_info["title"]) and row["tmdb_title"]:
                series_info["title"] = row["tmdb_title"]
            if not series_info["poster"] and row["tmdb_poster"]:
                series_info["poster"] = row["tmdb_poster"]
            if not series_info["tmdb_id"] and row["tmdb_id"]:
                series_info["tmdb_id"] = row["tmdb_id"]
            if not series_info["genres"] and (row["tmdb_genres"] or row["genre"]):
                series_info["genres"] = _tv_genres(row["tmdb_genres"], row["genre"])

        if not series_info["poster"]:
            series_poster = os.path.basename(series_path) + ".jpg"
            if os.path.isfile(os.path.join(config.THUMBNAILS_FOLDER, series_poster)):
                series_info["poster"] = series_poster

        if series_info["tmdb_id"]:
            try:
                from services.video_tagger import get_tmdb_api_key, TMDB_BASE_URL
                tmdb_resp = requests.get(
                    f"{TMDB_BASE_URL}/tv/{series_info['tmdb_id']}",
                    params={"api_key": get_tmdb_api_key(), "language": "es-MX"},
                    timeout=3
                )
                if tmdb_resp.status_code == 200:
                    bd = tmdb_resp.json().get("backdrop_path")
                    if bd:
                        series_info["backdrop_url"] = f"https://image.tmdb.org/t/p/w1280{bd}"
                    if not series_info["overview"]:
                        series_info["overview"] = tmdb_resp.json().get("overview")
            except Exception:
                pass

        last_watched_ep = None
        first_unfinished_ep = None

        for row in rows:
            rel_path = (row["rel_path"] or "").replace("\\", "/").strip("/")
            if rel_path.casefold().startswith((series_path + "/").casefold()):
                relative = rel_path[len(series_path):].strip("/")
            else:
                relative = rel_path
            path_parts = relative.split("/")
            raw_season = path_parts[0] if len(path_parts) > 1 else "Episodios"
            if path_parts and path_parts[0].lower() in {"temporadas", "seasons", "season"} and len(path_parts) > 2:
                raw_season = path_parts[1]

            s_match = re.search(r'(?:temporada|seasons?|temp|s|t)\s*0*(\d+)', raw_season, re.IGNORECASE)
            if s_match and not re.match(r'^(?:ovas?|oads?|onas?|especiales?|specials?)\b', raw_season, re.IGNORECASE):
                season = f"Temporada {int(s_match.group(1))}"
                season_num = int(s_match.group(1))
            elif re.match(r'^(?:ovas?|oads?|onas?|especiales?|specials?)\b', raw_season, re.IGNORECASE):
                season = raw_season
                season_num = 0
            else:
                season = raw_season if raw_season.lower() not in {"series", "videos"} else "Episodios"
                season_num = None

            filename = os.path.splitext(os.path.basename(rel_path))[0]
            display_title = _clean_tv_episode_title(row["title"], rel_path)

            ep_match = re.search(r'[sS]\d+[eE](\d+)', filename)
            if ep_match:
                ep_num = int(ep_match.group(1))
            else:
                alt_match = re.search(r'\b(?:e|ep|cap|capitulo)\s*0*(\d+)\b', filename, re.IGNORECASE)
                ep_num = int(alt_match.group(1)) if alt_match else None

            progress_sec = row["progress_seconds"] or 0
            dur_sec = row["duration_sec"] or row["duration_seconds"] or 0
            is_finished = bool(row["is_finished"])
            last_watched = row["last_watched"] or 0

            ep_obj = {
                "id": row["id"],
                "title": display_title,
                "path": rel_path,
                "season": season,
                "season_number": season_num,
                "episode_number": ep_num,
                "thumbnail": f"/api/tv/thumbnail/{rel_path}",
                "poster": row["tmdb_poster"] or rel_path,
                "progress_seconds": progress_sec,
                "duration_seconds": dur_sec,
                "is_finished": is_finished,
                "last_watched": last_watched,
            }
            episodes.append(ep_obj)

            if last_watched > 0:
                if last_watched_ep is None or last_watched > last_watched_ep["last_watched"]:
                    last_watched_ep = ep_obj
            if not is_finished and first_unfinished_ep is None and progress_sec > 0:
                first_unfinished_ep = ep_obj

        resume_ep = None
        if last_watched_ep and not last_watched_ep["is_finished"]:
            resume_ep = last_watched_ep
        elif last_watched_ep and last_watched_ep["is_finished"]:
            idx = next((i for i, e in enumerate(episodes) if e["id"] == last_watched_ep["id"]), -1)
            if idx >= 0 and idx + 1 < len(episodes):
                resume_ep = episodes[idx + 1]
        if not resume_ep and episodes:
            resume_ep = first_unfinished_ep or episodes[0]

        season_count = max(1, len({e["season"] for e in episodes})) if episodes else 0
        return jsonify({
            "items": episodes,
            "series_path": series_path,
            "series_title": series_info["title"],
            "overview": series_info["overview"],
            "year": series_info["year"],
            "genres": series_info["genres"],
            "poster": series_info["poster"],
            "backdrop_url": series_info["backdrop_url"],
            "resume_episode": resume_ep,
            "season_count": season_count,
            "episode_count": len(episodes),
        })
    finally:
        conn.close()


@tv_bp.route("/api/tv/continue-watching")
def tv_continue_watching():
    """Return smart resumable items (and next series episodes) while applying TV vault visibility rules."""
    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401

        from routes.api import build_continue_watching_items
        extra_where, extra_args = _apply_tv_visibility("", [], kid_mode, has_pin)
        raw_items = build_continue_watching_items(
            conn, email, limit=24, extra_where=extra_where, extra_args=extra_args
        )
        if kid_mode:
            raw_items = [r for r in raw_items if is_kid_safe_video(r)]
        items = []
        for row in raw_items:
            path = (row["rel_path"] or "").replace("\\", "/").strip("/")
            base_title = row["tmdb_title"] or row["title"] or row["filename"]
            ep_lbl = row.get("episode_label") or ""
            disp_title = (
                f"{base_title} ({ep_lbl})"
                if (ep_lbl and ep_lbl.lower() not in str(base_title or "").lower())
                else base_title
            )
            items.append({
                "id": row["id"],
                "title": disp_title,
                "path": path,
                "poster": row["tmdb_poster"] or path,
                "category": row["folder_type"] or "Videos",
                "year": row["tmdb_year"],
                "genres": [g.strip() for g in (row["tmdb_genres"] or row["genre"] or "").split(",") if g.strip()],
                # This is a resumable episode/file, not a series card; the TV client must play it directly.
                "kind": "resume",
                "is_adult": bool(row["is_adult"]),
                "progress_seconds": row["progress_seconds"],
                "duration_seconds": row["duration_seconds"],
                "episode_label": ep_lbl,
                "is_next_episode": bool(row.get("is_next_episode")),
            })
        return jsonify({"items": items})
    finally:
        conn.close()


@tv_bp.route("/api/tv/poster/<path:filename>")
def tv_poster(filename):
    """Serve a cached 185x278 (or 300x450 with ?hd=1) JPEG derivative for TV clients."""
    decoded = filename.lstrip("/\\")
    is_hd = str(request.args.get("hd") or "").strip() in ("1", "true", "yes")
    target_size = (300, 450) if is_hd else (185, 278)
    suffix = "_hd.jpg" if is_hd else ".jpg"
    cache_dir = os.path.join(config.THUMBNAILS_FOLDER, "tv_cache")
    cache_path = os.path.join(cache_dir, hashlib.sha256(decoded.encode("utf-8", errors="ignore")).hexdigest() + suffix)
    source = make_response(caratula(decoded))
    if source.status_code != 200:
        # Original no disponible ahora (disco dormido): vale la copia que haya
        return _send_derivative(cache_path) if os.path.isfile(cache_path) else source
    stamp = _source_stamp(source)
    if _derivative_is_current(cache_path, stamp):
        source.close()
        return _send_derivative(cache_path)
    try:
        source.direct_passthrough = False
        raw_image = source.get_data()
        source.close()
        os.makedirs(cache_dir, exist_ok=True)
        with Image.open(io.BytesIO(raw_image)) as image:
            image = image.convert("RGB")
            image.thumbnail(target_size, Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", target_size, (12, 18, 17))
            canvas.paste(image, ((target_size[0] - image.width) // 2, (target_size[1] - image.height) // 2))
            canvas.save(cache_path, "JPEG", quality=86 if is_hd else 82, optimize=True)
        return _send_derivative(cache_path, stamp)
    except Exception:
        return source


@tv_bp.route("/api/tv/thumbnail/<path:filename>")
def tv_thumbnail(filename):
    """Serve a 16:9 cached 320x180 JPEG thumbnail for TV episode cards."""
    decoded = filename.lstrip("/\\")
    cache_dir = os.path.join(config.THUMBNAILS_FOLDER, "tv_thumbs")
    cache_path = os.path.join(cache_dir, hashlib.sha256(decoded.encode("utf-8", errors="ignore")).hexdigest() + ".jpg")
    source = make_response(caratula(decoded))
    if source.status_code != 200:
        # Original no disponible ahora (disco dormido): vale la copia que haya
        return _send_derivative(cache_path) if os.path.isfile(cache_path) else source
    stamp = _source_stamp(source)
    if _derivative_is_current(cache_path, stamp):
        source.close()
        return _send_derivative(cache_path)
    try:
        source.direct_passthrough = False
        raw_image = source.get_data()
        source.close()
        os.makedirs(cache_dir, exist_ok=True)
        with Image.open(io.BytesIO(raw_image)) as image:
            image = image.convert("RGB")
            target_w, target_h = 320, 180
            img_w, img_h = image.size
            scale = max(target_w / img_w, target_h / img_h)
            new_w, new_h = int(img_w * scale), int(img_h * scale)
            image = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
            left = (new_w - target_w) // 2
            top = (new_h - target_h) // 2
            image = image.crop((left, top, left + target_w, top + target_h))
            image.save(cache_path, "JPEG", quality=82, optimize=True)
        return _send_derivative(cache_path, stamp)
    except Exception:
        return source


@tv_bp.route("/api/tv/music/library")
def tv_music_library_page():
    """Return a small, authenticated page of audio tracks for Kraken TV."""
    try:
        offset = max(0, int(request.args.get("offset", 0)))
        limit = min(60, max(1, int(request.args.get("limit", 40))))
    except (TypeError, ValueError):
        return jsonify({"error": "offset/limit inválidos"}), 400

    query_text = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    genre = request.args.get("genre", "").strip()
    section = request.args.get("section", "all").strip().lower()
    if section not in ("music", "nerd", "all"):
        section = "all"
    conn = get_db()
    conn.create_function("norm_text", 1, _norm_search_text)
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida o expirada"}), 401

        where = ["media_type = 'audio'", "COALESCE(is_hidden, 0) = 0", "lower(replace(rel_path, '\\', '/')) NOT LIKE 'audiolibros/%'", "lower(rel_path) NOT LIKE '%.m4b'"]
        args = []
        if section == "nerd":
            where.append("(lower(replace(rel_path, '\\', '/')) LIKE 'osts/%' OR lower(COALESCE(genre, '')) IN ('video game music', 'anime ost'))")
        elif section == "music":
            where.append("(lower(replace(rel_path, '\\', '/')) NOT LIKE 'osts/%' AND lower(COALESCE(genre, '')) NOT IN ('video game music', 'anime ost'))")
        args = []
        if query_text:
            tokens = [t for t in _norm_search_text(query_text).split() if t]
            for tok in tokens:
                where.append(
                    "(norm_text(title) LIKE ? OR norm_text(artist) LIKE ? OR norm_text(album) LIKE ? OR norm_text(rel_path) LIKE ?)"
                )
                pattern = f"%{tok}%"
                args.extend([pattern] * 4)
        if category:
            # Library names are top-level folders relative to Kraken's media root.
            cat_backslash = category.replace("/", "\\")
            where.append("(rel_path = ? OR rel_path LIKE ? OR rel_path = ? OR rel_path LIKE ?)")
            args.extend([category, f"{category}/%", cat_backslash, f"{cat_backslash}\\%"])
        if genre:
            where.append("genre LIKE ?")
            args.append(f"%{genre}%")

        where_sql = " AND ".join(where)
        total = conn.execute(f"SELECT COUNT(*) FROM media WHERE {where_sql}", args).fetchone()[0]
        rows = conn.execute(
            f"""SELECT id, rel_path, filename, title, artist, album, genre,
                       duration_sec, play_count
                FROM media WHERE {where_sql}
                ORDER BY COALESCE(artist, ''), COALESCE(album, ''), COALESCE(title, filename), id
                LIMIT ? OFFSET ?""",
            [*args, limit, offset],
        ).fetchall()

        categories = []
        genres = []
        playlists = []
        if offset == 0:
            category_rows = conn.execute(
                "SELECT DISTINCT substr(replace(rel_path, '\\', '/'), 1, instr(replace(rel_path, '\\', '/') || '/', '/') - 1) AS cat FROM media WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0"
            ).fetchall()
            categories = sorted({
                (row["cat"] or "").strip()
                for row in category_rows
                if (row["cat"] or "").strip()
            }, key=str.casefold)
            genre_rows = conn.execute(
                "SELECT DISTINCT genre FROM media WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 AND genre IS NOT NULL AND TRIM(genre) != ''"
            ).fetchall()
            genres = sorted({part.strip() for row in genre_rows for part in re.split(r"[,;|]", row["genre"] or "") if part.strip()}, key=str.casefold)
            playlist_columns = {row["name"] for row in conn.execute("PRAGMA table_info(playlist_items)").fetchall()}
            playlist_path_col = "rel_path" if "rel_path" in playlist_columns else "media_path"
            playlist_rows = conn.execute(
                f"""SELECT p.id, p.name,
                           COUNT(pi.id) AS track_count,
                           (SELECT pi2.{playlist_path_col}
                            FROM playlist_items pi2
                            WHERE pi2.playlist_id = p.id
                            ORDER BY pi2.position, pi2.id
                            LIMIT 1) AS first_rel_path
                    FROM playlists p
                    LEFT JOIN playlist_items pi ON pi.playlist_id = p.id
                    WHERE p.owner_email = ?
                    GROUP BY p.id, p.name
                    ORDER BY p.name COLLATE NOCASE""",
                (email,),
            ).fetchall()
            fav_row = conn.execute(
                """SELECT COUNT(*) AS cnt,
                          (SELECT m.rel_path FROM media m
                           LEFT JOIN user_favorites uf
                             ON LOWER(uf.user_email) = LOWER(?)
                            AND replace(uf.media_path, '\\', '/') = replace(m.rel_path, '\\', '/')
                           WHERE m.media_type = 'audio'
                             AND COALESCE(uf.is_favorite, m.rating, 0) = 1
                             AND COALESCE(m.is_hidden, 0) = 0
                           ORDER BY COALESCE(m.artist, ''), COALESCE(m.title, m.filename), m.id
                           LIMIT 1) AS first_rel
                   FROM media m
                   LEFT JOIN user_favorites uf
                     ON LOWER(uf.user_email) = LOWER(?)
                    AND replace(uf.media_path, '\\', '/') = replace(m.rel_path, '\\', '/')
                   WHERE m.media_type = 'audio'
                     AND COALESCE(uf.is_favorite, m.rating, 0) = 1
                     AND COALESCE(m.is_hidden, 0) = 0""",
                (email, email),
            ).fetchone()
            if fav_row and fav_row["cnt"] and int(fav_row["cnt"]) > 0:
                fav_cover = (fav_row["first_rel"] or "").replace("\\", "/").strip("/")
                playlists.append({
                    "id": "__favorites__",
                    "name": "❤️ Mis Favoritos",
                    "track_count": int(fav_row["cnt"]),
                    "cover": f"/api/tv/music/cover/{fav_cover}" if fav_cover else None,
                })
            for playlist in playlist_rows:
                cover_rel = (playlist["first_rel_path"] or "").replace("\\", "/").strip("/")
                playlists.append({
                    "id": playlist["id"],
                    "name": playlist["name"],
                    "track_count": playlist["track_count"],
                    "cover": f"/api/tv/music/cover/{cover_rel}" if cover_rel else None,
                })
        items = []
        for row in rows:
            rel_path = (row["rel_path"] or "").replace("\\", "/").strip("/")
            items.append({
                "id": row["id"],
                "path": rel_path,
                "title": row["title"] or row["filename"],
                "artist": row["artist"] or "Artista desconocido",
                "album": row["album"] or "Sencillos",
                "genre": row["genre"] or "",
                "duration_seconds": row["duration_sec"] or 0,
                "play_count": row["play_count"] or 0,
                "mime_type": mimetypes.guess_type(row["filename"] or rel_path)[0] or "audio/mpeg",
                "cover": f"/api/tv/music/cover/{rel_path}",
                "library_category": rel_path.split("/")[0] if rel_path else "Música",
            })
        next_offset = offset + len(items)
        return jsonify({
            "items": items,
            "offset": offset,
            "limit": limit,
            "total": total,
            "next_offset": next_offset if next_offset < total else None,
            "categories": categories,
            "genres": genres,
            "playlists": playlists,
        })
    finally:
        conn.close()


@tv_bp.route("/api/tv/music/playlists/<playlist_id>")
def tv_music_playlist_page(playlist_id):
    """Return one of the authenticated user's audio playlists, preserving order."""
    try:
        offset = max(0, int(request.args.get("offset", 0)))
        limit = min(60, max(1, int(request.args.get("limit", 50))))
    except (TypeError, ValueError):
        return jsonify({"error": "offset/limit inválidos"}), 400

    conn = get_db()
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida o expirada"}), 401

        if playlist_id == "__favorites__":
            base_fav_sql = """FROM media m
                LEFT JOIN user_favorites uf
                  ON LOWER(uf.user_email) = LOWER(?)
                 AND replace(uf.media_path, '\\', '/') = replace(m.rel_path, '\\', '/')
                WHERE m.media_type = 'audio'
                  AND COALESCE(uf.is_favorite, m.rating, 0) = 1
                  AND COALESCE(m.is_hidden, 0) = 0"""
            count = conn.execute(f"SELECT COUNT(*) {base_fav_sql}", (email,)).fetchone()[0]
            rows = conn.execute(
                f"""SELECT m.id, m.rel_path, m.filename, m.title, m.artist, m.album,
                           m.genre, m.duration_sec
                    {base_fav_sql}
                    ORDER BY COALESCE(m.artist, ''), COALESCE(m.title, m.filename), m.id
                    LIMIT ? OFFSET ?""",
                (email, limit, offset),
            ).fetchall()
            items = []
            for row in rows:
                rel_path = (row["rel_path"] or "").replace("\\", "/").strip("/")
                items.append({
                    "id": row["id"], "path": rel_path,
                    "title": row["title"] or row["filename"],
                    "artist": row["artist"] or "Artista desconocido",
                    "album": row["album"] or "Sencillos", "genre": row["genre"] or "",
                    "duration_seconds": row["duration_sec"] or 0,
                    "mime_type": mimetypes.guess_type(row["filename"] or rel_path)[0] or "audio/mpeg",
                    "cover": f"/api/tv/music/cover/{rel_path}",
                    "library_category": rel_path.split("/")[0] if rel_path else "Música",
                })
            next_offset = offset + len(items)
            return jsonify({
                "playlist_id": "__favorites__", "playlist_name": "❤️ Mis Favoritos",
                "items": items, "offset": offset, "limit": limit,
                "total": count, "next_offset": next_offset if next_offset < count else None,
            })

        playlist = conn.execute(
            "SELECT id, name FROM playlists WHERE id = ? AND owner_email = ?",
            (playlist_id, email),
        ).fetchone()
        if not playlist:
            return jsonify({"error": "Playlist no encontrada"}), 404

        playlist_columns = {row["name"] for row in conn.execute("PRAGMA table_info(playlist_items)").fetchall()}
        playlist_path_col = "rel_path" if "rel_path" in playlist_columns else "media_path"
        base_sql = f"""FROM playlist_items pi
            JOIN media m ON m.rel_path = pi.{playlist_path_col}
            WHERE pi.playlist_id = ? AND m.media_type = 'audio'
                AND COALESCE(m.is_hidden, 0) = 0"""
        count = conn.execute(f"SELECT COUNT(*) {base_sql}", (playlist_id,)).fetchone()[0]
        rows = conn.execute(
            f"""SELECT m.id, m.rel_path, m.filename, m.title, m.artist, m.album,
                       m.genre, m.duration_sec
                {base_sql} ORDER BY pi.position, pi.id LIMIT ? OFFSET ?""",
            (playlist_id, limit, offset),
        ).fetchall()
        items = []
        for row in rows:
            rel_path = (row["rel_path"] or "").replace("\\", "/").strip("/")
            items.append({
                "id": row["id"], "path": rel_path,
                "title": row["title"] or row["filename"],
                "artist": row["artist"] or "Artista desconocido",
                "album": row["album"] or "Sencillos", "genre": row["genre"] or "",
                "duration_seconds": row["duration_sec"] or 0,
                "mime_type": mimetypes.guess_type(row["filename"] or rel_path)[0] or "audio/mpeg",
                "cover": f"/api/tv/music/cover/{rel_path}",
                "library_category": rel_path.split("/")[0] if rel_path else "Música",
            })
        next_offset = offset + len(items)
        return jsonify({
            "playlist_id": playlist["id"], "playlist_name": playlist["name"],
            "items": items, "offset": offset, "limit": limit,
            "total": count, "next_offset": next_offset if next_offset < count else None,
        })
    finally:
        conn.close()


@tv_bp.route("/api/tv/music/cover/<path:filename>")
def tv_music_cover(filename):
    """Serve a cached square derivative of a cover for the TV music catalog."""
    decoded = filename.replace("\\", "/").strip("/")
    # caratula() ya guarda en disco la portada a 360 px y recuerda cuáles no tienen;
    # una segunda copia aquí era la que dejaba a las TVs con la portada vieja.
    audio_hash = hashlib.md5(decoded.lower().encode("utf-8", errors="ignore")).hexdigest()
    cached = os.path.join(config.THUMBNAILS_FOLDER, "audio_cache", f"{audio_hash}.jpg")
    if os.path.isfile(cached):
        return _send_derivative(cached)
    with _COVER_EXTRACT_SEM:
        source = make_response(caratula(decoded))
    source.headers["Cache-Control"] = "public, max-age=600, must-revalidate" if source.status_code == 200 else "public, max-age=300"
    return source


@tv_bp.route("/api/tv/music/stream/<int:media_id>")
def tv_music_stream(media_id):
    """Stream one indexed audio file after validating the user's TV session."""
    conn = get_db()
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida o expirada"}), 401
        row = conn.execute(
            "SELECT rel_path FROM media WHERE id = ? AND media_type = 'audio' AND COALESCE(is_hidden, 0) = 0",
            (media_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "Pista no disponible"}), 404
        root = os.path.realpath(config.DOWNLOAD_FOLDER)
        path = os.path.realpath(os.path.join(root, row["rel_path"]))
        try:
            inside_root = os.path.commonpath((os.path.normcase(root), os.path.normcase(path))) == os.path.normcase(root)
        except ValueError:
            inside_root = False
        if not inside_root or not os.path.isfile(path):
            return jsonify({"error": "Archivo no disponible"}), 404
        response = send_file(path, conditional=True, etag=True, max_age=0)
        response.headers["Cache-Control"] = "private, no-store"
        return response
    finally:
        conn.close()


@tv_bp.route("/api/tv/music/lyrics/<int:media_id>")
@tv_bp.route("/api/tv/music/lyrics")
def tv_music_lyrics(media_id=None):
    """Return synchronized LRC and plain lyrics for Android TV / Karaoke."""
    conn = get_db()
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida o expirada"}), 401
        row = None
        rel_path = request.args.get("path", "").strip().replace("\\", "/").strip("/")
        query_title = request.args.get("title", "").strip()
        query_artist = request.args.get("artist", "").strip()

        if media_id is not None and media_id > 0:
            row = conn.execute(
                "SELECT rel_path, title, artist, album, duration_sec FROM media WHERE id = ? AND media_type = 'audio' AND COALESCE(is_hidden, 0) = 0",
                (media_id,),
            ).fetchone()
        elif rel_path:
            row = conn.execute(
                "SELECT rel_path, title, artist, album, duration_sec FROM media WHERE rel_path = ? AND media_type = 'audio' AND COALESCE(is_hidden, 0) = 0",
                (rel_path,),
            ).fetchone()

        artist = (row["artist"] if row else query_artist) or ""
        title = (row["title"] if row else query_title) or ""
        album = (row["album"] if row else "") or ""
        duration_sec = (row["duration_sec"] if row else 0) or 0
        actual_rel_path = (row["rel_path"] if row else rel_path) or ""

        root = os.path.realpath(config.DOWNLOAD_FOLDER)
        path = os.path.realpath(os.path.join(root, actual_rel_path)) if actual_rel_path else ""
        if path:
            try:
                if os.path.commonpath([root, path]) != root:
                    return jsonify({"error": "Acceso denegado"}), 403
            except ValueError:
                return jsonify({"error": "Ruta inválida"}), 400

        synced_text = ""
        plain_text = ""

        # 1. Local .lrc sidecar file
        if path:
            lrc_path = os.path.splitext(path)[0] + ".lrc"
            if os.path.isfile(lrc_path):
                try:
                    with open(lrc_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read().strip()
                        if "[" in content and "]" in content:
                            synced_text = content
                        else:
                            plain_text = content
                except Exception:
                    pass

        # 2. Local audio metadata tags
        if not synced_text and not plain_text and path and os.path.isfile(path):
            try:
                if path.lower().endswith(".mp3"):
                    from mutagen.id3 import ID3
                    audio = ID3(path)
                    for key in audio.keys():
                        if key.startswith("USLT") or key.startswith("SYLT"):
                            text = str(audio[key].text).strip()
                            if "[" in text and "]" in text:
                                synced_text = text
                            else:
                                plain_text = text
                            break
                elif path.lower().endswith((".m4a", ".mp4")):
                    from mutagen.mp4 import MP4
                    audio = MP4(path)
                    if "\xa9lyr" in audio:
                        text = str(audio["\xa9lyr"][0]).strip()
                        if "[" in text and "]" in text:
                            synced_text = text
                        else:
                            plain_text = text
                elif path.lower().endswith(".flac"):
                    from mutagen.flac import FLAC
                    audio = FLAC(path)
                    for tag_key in ("lyrics", "unsyncedlyrics", "LYRICS", "UNSYNCEDLYRICS"):
                        if tag_key in audio and audio[tag_key]:
                            text = str(audio[tag_key][0]).strip()
                            if "[" in text and "]" in text:
                                synced_text = text
                            else:
                                plain_text = text
                            break
            except Exception:
                pass

        # 3. Internet via lrclib.net
        if not synced_text and not plain_text:
            if artist and title and artist.casefold() not in {"artista desconocido", "unknown"}:
                clean_artist = artist.split("•")[0].split(":")[0].strip()
                clean_title = re.sub(r"\(.*feat.*\)|\[.*\]|\(.*\)", "", title, flags=re.IGNORECASE).strip()
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KrakenMediaServer/2.0"}
                url = "https://lrclib.net/api/get"
                try:
                    params = {"artist_name": artist, "track_name": title}
                    if album:
                        params["album_name"] = album
                    if duration_sec:
                        params["duration"] = duration_sec
                    r = requests.get(url, params=params, headers=headers, timeout=6)
                    if r.status_code != 200 and (clean_artist != artist or clean_title != title):
                        params["artist_name"] = clean_artist
                        params["track_name"] = clean_title
                        r = requests.get(url, params=params, headers=headers, timeout=6)
                    if r.status_code == 200:
                        data = r.json()
                        synced_text = data.get("syncedLyrics") or ""
                        plain_text = data.get("plainLyrics") or ""
                except Exception as e:
                    print(f"Error fetching TV lyrics: {e}")

        has_sync = bool(synced_text and "[" in synced_text and "]" in synced_text)
        found = bool(has_sync or plain_text)
        return jsonify({
            "found": found,
            "has_sync": has_sync,
            "synced_text": synced_text,
            "plain_text": plain_text or (synced_text if not has_sync else ""),
            "title": title,
            "artist": artist
        })
    finally:
        conn.close()


# ==============================================================================
# KRAKEN TV — VINCULACIÓN POR CÓDIGO QR (ESTILO NETFLIX / PLEX)
# ==============================================================================
import secrets
import threading
import time
from flask import render_template_string
from services.auth import create_token

TV_QR_SESSIONS = {}
_TV_QR_LOCK = threading.Lock()


def _clean_expired_qrs():
    now = time.time()
    with _TV_QR_LOCK:
        expired = [k for k, v in list(TV_QR_SESSIONS.items()) if v.get("expires", 0) < now]
        for k in expired:
            TV_QR_SESSIONS.pop(k, None)
        if len(TV_QR_SESSIONS) > 200:
            # Podar las sesiones más antiguas por seguridad contra saturación de memoria
            oldest = sorted(TV_QR_SESSIONS.items(), key=lambda kv: kv[1].get("expires", 0))
            for k, _ in oldest[:len(TV_QR_SESSIONS) - 200]:
                TV_QR_SESSIONS.pop(k, None)


def _resolve_qr_base_url():
    """Obtiene la URL base ideal (pública o IP LAN) para que el celular pueda abrir el QR."""
    from routes.api import _load_runtime_config
    runtime = _load_runtime_config()
    pub_url = (runtime.get("public_url") or getattr(config, "PUBLIC_SERVER_URL", "") or "").strip().rstrip("/")
    if pub_url:
        return pub_url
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


@tv_bp.route("/api/tv/qr/init", methods=["POST"])
def tv_qr_init():
    from routes.api import _get_client_ip
    _clean_expired_qrs()
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    with _TV_QR_LOCK:
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        while code in TV_QR_SESSIONS:
            code = "".join(secrets.choice(alphabet) for _ in range(6))
        poll_token = secrets.token_urlsafe(24)
        TV_QR_SESSIONS[code] = {
            "status": "pending",
            "user_data": None,
            "poll_token": poll_token,
            "client_ip": _get_client_ip(),
            "expires": time.time() + 300
        }

    base_url = _resolve_qr_base_url()
    verify_url = f"{base_url}/tv-verify?code={code}"

    return jsonify({
        "code": code,
        "poll_token": poll_token,
        "verify_url": verify_url,
        "expires_in": 300
    })


@tv_bp.route("/api/tv/qr/poll", methods=["GET"])
def tv_qr_poll():
    from routes.api import _get_client_ip, _check_rate_limit, _record_failed_attempt
    client_ip = _get_client_ip()
    rate_check = _check_rate_limit(f"tvqr:{client_ip}")
    if rate_check.get("locked"):
        return jsonify({"status": "rate_limited", "retry_after": rate_check["remaining"]}), 429

    _clean_expired_qrs()
    code = (request.args.get("code") or "").strip().upper()
    req_poll_token = (request.args.get("poll_token") or "").strip()

    with _TV_QR_LOCK:
        data = TV_QR_SESSIONS.get(code)
        if not data or data["expires"] < time.time():
            TV_QR_SESSIONS.pop(code, None)
            _record_failed_attempt(f"tvqr:{client_ip}")
            return jsonify({"status": "expired"}), 404

        # El código se ve en pantalla: no basta para recibir la sesión. Hace falta el poll_token que solo
        # conoce la pantalla que lo pidió. Las apps instaladas antes de este cambio no lo envían, así que
        # sin él solo se acepta la misma IP que generó el código.
        expected_poll = data.get("poll_token") or ""
        if req_poll_token:
            poll_ok = bool(expected_poll) and secrets.compare_digest(req_poll_token.encode(), expected_poll.encode())
        else:
            poll_ok = bool(client_ip) and client_ip == data.get("client_ip")
        if not poll_ok:
            _record_failed_attempt(f"tvqr:{client_ip}")
            return jsonify({"status": "forbidden"}), 403

        if data["status"] == "approved" and data.get("user_data"):
            user_data = data["user_data"]
            TV_QR_SESSIONS.pop(code, None)
            return jsonify({
                "status": "approved",
                "redirect": "/",
                "token": user_data.get("token"),
                "email": user_data.get("email"),
                "username": user_data.get("username"),
                "avatar_url": user_data.get("avatar_url"),
                "is_superadmin": user_data.get("is_superadmin", False),
                "role": user_data.get("role", "user")
            })

    return jsonify({"status": "pending"})


@tv_bp.route("/api/tv/qr/approve", methods=["POST"])
def tv_qr_approve():
    _clean_expired_qrs()
    payload = request.get_json(silent=True) or {}
    code = (payload.get("code") or request.args.get("code") or "").strip().upper()
    with _TV_QR_LOCK:
        data = TV_QR_SESSIONS.get(code)
        if not data or data["expires"] < time.time():
            return jsonify({"ok": False, "error": "El código QR expiró. Genera uno nuevo en la TV."}), 404

    email = get_user_from_request(request)
    if not email:
        return jsonify({"ok": False, "error": "Primero inicia sesión en Kraken desde este dispositivo."}), 401

    conn = get_db()
    try:
        c = conn.cursor()
        c.execute("PRAGMA table_info(users)")
        cols = [r[1] for r in c.fetchall()]
        sel_cols = ["email", "username", "avatar_url", "is_superadmin"]
        if "role" in cols:
            sel_cols.append("role")
        if "trial_expires_at" in cols:
            sel_cols.append("trial_expires_at")
        row = c.execute(f"SELECT {', '.join(sel_cols)} FROM users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Usuario no encontrado"}), 404

        role = row["role"] if "role" in row.keys() and row["role"] else ("admin" if row["is_superadmin"] else "user")
        trial_exp = row["trial_expires_at"] if "trial_expires_at" in row.keys() else None
        if trial_exp and time.time() > float(trial_exp):
            return jsonify({"ok": False, "error": "Tu período de prueba beta ha expirado."}), 403
        tv_token = create_token(row["email"], row["username"] or "", bool(row["is_superadmin"]), expires_at=trial_exp, role=role)

        data["user_data"] = {
            "token": tv_token,
            "email": row["email"],
            "username": row["username"] or row["email"].split("@")[0],
            "avatar_url": row["avatar_url"],
            "is_superadmin": bool(row["is_superadmin"]),
            "role": role
        }
        data["status"] = "approved"
        try:
            from services.database import record_user_activity
            record_user_activity(
                event_type='login',
                user_email=row["email"],
                username=data["user_data"]["username"],
                title='Inicio de sesión TV (QR)',
                subtitle=f'Rol: {role}',
                device_name='Kraken TV (QR)',
                device_type='tv',
                ip_address=request.remote_addr or '',
                dedup_seconds=10,
            )
        except Exception:
            pass
        return jsonify({"ok": True, "status": "approved", "username": data["user_data"]["username"]})
    finally:
        conn.close()


@tv_bp.route("/tv-verify", methods=["GET"])
def tv_verify_page():
    _clean_expired_qrs()
    code = (request.args.get("code") or "").strip().upper()
    return render_template_string("""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Vincular Kraken TV</title>
    <style>
        * { box-sizing: border-box; }
        body {
            background: radial-gradient(circle at top, #062e22 0%, #050505 65%);
            color: #ffffff;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
        }
        .card {
            text-align: center;
            padding: 32px 26px;
            border: 1px solid rgba(16, 185, 129, 0.35);
            border-radius: 22px;
            background: rgba(9, 13, 22, 0.92);
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.75), 0 0 30px rgba(16, 185, 129, 0.12);
            max-width: 380px;
            width: 100%;
        }
        .logo { width: 72px; height: 72px; margin-bottom: 10px; filter: drop-shadow(0 0 12px rgba(16,185,129,0.5)); }
        h2 { color: #10B981; letter-spacing: 3px; margin: 0 0 6px 0; font-size: 20px; }
        .sub { color: #94A3B8; font-size: 14px; margin-bottom: 20px; line-height: 1.4; }
        .code-input {
            width: 100%;
            text-align: center;
            font-size: 28px;
            font-weight: 800;
            letter-spacing: 8px;
            background: #0f172a;
            border: 1px solid rgba(16, 185, 129, 0.4);
            padding: 14px;
            border-radius: 12px;
            margin: 12px 0 20px 0;
            color: #10B981;
            text-transform: uppercase;
            outline: none;
        }
        .user-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(16, 185, 129, 0.12);
            border: 1px solid rgba(16, 185, 129, 0.3);
            color: #A7F3D0;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 13px;
            font-weight: 600;
            margin-bottom: 14px;
        }
        .btn {
            width: 100%;
            padding: 15px;
            background: #10B981;
            color: #050505;
            font-weight: 800;
            font-size: 16px;
            border: none;
            border-radius: 12px;
            cursor: pointer;
            transition: transform 0.15s, background 0.15s;
        }
        .btn:hover { background: #34D399; }
        .btn:active { transform: scale(0.98); }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        .msg { margin-top: 14px; font-size: 13px; min-height: 20px; }
        .err { color: #F87171; }
        .ok { color: #34D399; font-weight: bold; }
        .login-box { display: none; margin-top: 14px; text-align: left; }
        .field {
            width: 100%;
            padding: 12px 14px;
            border-radius: 10px;
            border: 1px solid rgba(255,255,255,0.15);
            background: rgba(255,255,255,0.06);
            color: #fff;
            margin-bottom: 10px;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="card" id="main-card">
        <img src="/assets/kraken-512.png?v=5.0.2.35" class="logo" alt="Kraken">
        <h2>KRAKEN TV</h2>
        <p class="sub" id="desc-text">¿Autorizar inicio de sesión en tu pantalla con este código?</p>
        <div id="user-badge-wrap"></div>
        <input id="code-box" class="code-input" maxlength="6" value="{{ code }}" placeholder="------">

        <div id="quick-login-form" class="login-box">
            <p style="color:#CBD5E1;font-size:12px;margin:0 0 8px 0;text-align:center;">Inicia sesión para autorizar la pantalla:</p>
            <input id="login-user" class="field" type="text" placeholder="Tu usuario (ej. Skaso)">
            <input id="login-pass" class="field" type="password" placeholder="Tu contraseña">
        </div>

        <button id="authorize-btn" class="btn" onclick="autorizarTv()">Autorizar Pantalla</button>
        <div id="status-msg" class="msg"></div>
    </div>

    <script>
        const AUTH_KEY = 'kraken_auth_token';
        const USER_KEY = 'kraken_user';
        let token = localStorage.getItem(AUTH_KEY) || '';
        function escHtml(s) {
            return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
        }

        try {
            const u = JSON.parse(localStorage.getItem(USER_KEY) || '{}');
            if (token && (u.username || u.email)) {
                document.getElementById('user-badge-wrap').innerHTML =
                    '<div class="user-pill">👤 Conectado como <b>' + escHtml(u.username || u.email) + '</b></div>';
            } else {
                document.getElementById('quick-login-form').style.display = 'block';
            }
        } catch (_) {
            if (!token) document.getElementById('quick-login-form').style.display = 'block';
        }

        async function autorizarTv() {
            const btn = document.getElementById('authorize-btn');
            const msg = document.getElementById('status-msg');
            const code = (document.getElementById('code-box').value || '').trim().toUpperCase();
            if (!code || code.length < 4) {
                msg.className = 'msg err';
                msg.textContent = 'Ingresa el código de 6 letras que aparece en la TV.';
                return;
            }

            btn.disabled = true;
            msg.className = 'msg';
            msg.textContent = 'Vinculando pantalla...';

            try {
                if (!token) {
                    const rawUser = (document.getElementById('login-user').value || '').trim();
                    const password = document.getElementById('login-pass').value || '';
                    if (!rawUser || !password) {
                        msg.className = 'msg err';
                        msg.textContent = 'Ingresa tu usuario y contraseña.';
                        btn.disabled = false;
                        return;
                    }
                    let email = rawUser;
                    if (!email.includes('@')) {
                        try {
                            const uRes = await fetch('/api/auth/users');
                            const uData = await uRes.json();
                            const found = (uData.users || []).find(x => (x.username || '').toLowerCase() === rawUser.toLowerCase());
                            email = found ? found.email : (rawUser.toLowerCase().replace(/\\s+/g, '_') + '@kraken.local');
                        } catch (_) {
                            email = rawUser.toLowerCase().replace(/\\s+/g, '_') + '@kraken.local';
                        }
                    }
                    const lRes = await fetch('/api/auth/login', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ email, password })
                    });
                    const lData = await lRes.json();
                    if (!lData.token) {
                        msg.className = 'msg err';
                        msg.textContent = lData.error || 'Credenciales incorrectas';
                        btn.disabled = false;
                        return;
                    }
                    token = lData.token;
                    localStorage.setItem(AUTH_KEY, token);
                    localStorage.setItem(USER_KEY, JSON.stringify(lData));
                }

                const res = await fetch('/api/tv/qr/approve', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify({ code })
                });
                const data = await res.json();
                if (res.status === 401) {
                    token = '';
                    localStorage.removeItem(AUTH_KEY);
                    document.getElementById('quick-login-form').style.display = 'block';
                    msg.className = 'msg err';
                    msg.textContent = 'Tu sesión expiró, ingresa tu usuario y contraseña.';
                    btn.disabled = false;
                    return;
                }
                if (!data.ok) {
                    msg.className = 'msg err';
                    msg.textContent = data.error || 'No se pudo autorizar el código.';
                    btn.disabled = false;
                    return;
                }

                document.getElementById('main-card').innerHTML = `
                    <div style="font-size:52px;margin-bottom:10px;">✅</div>
                    <h2 style="color:#10B981;">¡TV VINCULADA!</h2>
                    <p style="color:#CBD5E1;font-size:15px;line-height:1.5;margin-top:12px;">
                        Tu pantalla ya inició sesión automáticamente como <b>${escHtml(data.username || 'tu cuenta')}</b>.<br><br>
                        Ya puedes cerrar esta ventana.
                    </p>
                `;
            } catch (e) {
                msg.className = 'msg err';
                msg.textContent = 'Error de conexión con el servidor.';
                btn.disabled = false;
            }
        }
    </script>
</body>
</html>""", code=code)


_TV_CINE_THEMES = (
    ("vampires", "Vampiros", "🧛", ("vampire", "vampiro", "dracula", "nosferatu", "bloodsucker", "coven")),
    ("cult", "Cine de Culto", "🕯️", ("cult", "culto", "surreal", "bizarre", "midnight movie", "underground")),
    ("mindfuck", "Mindfuck", "🌀", ("mindfuck", "twist", "time loop", "parallel universe", "simulation", "dream", "paranoia")),
    ("cyberpunk", "Cyberpunk", "🦾", ("cyberpunk", "hacker", "cyborg", "android", "dystopia", "neon", "virtual reality")),
    ("zombies", "Zombies", "🧟", ("zombie", "undead", "muertos vivientes", "outbreak", "infected", "apocalypse")),
    ("serial_killers", "Asesinos Seriales", "🔪", ("serial killer", "asesino en serie", "slasher", "psychopath", "manhunt")),
    ("occult", "Ocultismo", "🔮", ("occult", "ocultismo", "demon", "demonio", "exorcism", "witch", "bruja", "satanic")),
    ("space", "Espacio Profundo", "🚀", ("space", "espacio", "astronaut", "alien", "galaxy", "planet", "interstellar")),
    ("post_apoc", "Post-Apocalipsis", "☢️", ("post-apocalyptic", "wasteland", "survival", "nuclear", "ruins")),
    ("heist", "Atracos & Robos", "💎", ("heist", "robbery", "atraco", "con artist", "bank", "casino")),
    ("martial_arts", "Artes Marciales", "🥋", ("martial arts", "kung fu", "karate", "samurai", "ninja", "dojo")),
    ("monsters", "Monstruos", "🦖", ("monster", "kaiju", "creature", "beast", "werewolf", "godzilla")),
    ("dark_comedy", "Humor Negro", "🖤", ("dark comedy", "black comedy", "humor negro", "satire", "absurd")),
)

_TV_GENRE_SUBTHEMES = {
    "terror": (
        ("Slasher", ("slasher", "killer", "mask", "masked")),
        ("Sobrenatural", ("ghost", "haunted", "demon", "paranormal", "spirit", "curse")),
        ("Psicológico", ("psychological", "paranoia", "madness", "delusion")),
        ("Vampiros", ("vampire", "vampiro", "dracula")),
        ("Zombies", ("zombie", "undead", "infected")),
    ),
    "ciencia ficcion": (
        ("Cyberpunk", ("cyberpunk", "hacker", "android", "dystopia", "neon")),
        ("Espacio", ("space", "astronaut", "galaxy", "alien", "planet")),
        ("Viajes en el Tiempo", ("time travel", "time loop", "timeline")),
        ("IA & Robots", ("artificial intelligence", "robot", "android", "ai")),
    ),
    "accion": (
        ("Artes Marciales", ("martial arts", "kung fu", "samurai", "ninja")),
        ("Espionaje", ("spy", "espionage", "agent", "cia", "assassin")),
        ("Bélica", ("war", "soldier", "military", "battle")),
    ),
    "thriller": (
        ("Asesinos", ("serial killer", "murder", "detective")),
        ("Mindfuck", ("twist", "conspiracy", "paranoia", "mystery")),
        ("Atracos", ("heist", "robbery", "crime", "cartel")),
    ),
    "drama": (
        ("Biográfico", ("biography", "based on", "true story")),
        ("Familiar", ("family", "father", "mother", "brother")),
        ("Histórico", ("history", "historical", "period", "war")),
    ),
}

_TV_SYNAPSE_VIBES = {
    "dark": ("terror", "horror", "thriller", "suspense", "crimen", "crime", "misterio", "mystery"),
    "adrenaline": ("accion", "action", "aventura", "adventure", "belica", "war", "western"),
    "mind": ("ciencia ficcion", "science fiction", "sci-fi", "fantasia", "fantasy", "mindfuck", "cyberpunk"),
    "laugh": ("comedia", "comedy", "animacion", "animation", "familia", "family"),
    "emotion": ("drama", "romance", "historia", "history", "musica", "music"),
    "doc": ("documental", "documentary", "biografia", "biography"),
}


def _tv_load_unique_video_pool(conn, email, kid_mode, has_pin):
    """Load deduplicated visible video titles with progress metadata for TV discovery endpoints."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(media)").fetchall()}
    optional_cols = (
        "tmdb_backdrop", "tmdb_keywords", "tmdb_director",
        "tmdb_studio", "tmdb_country", "audio_tracks", "language",
        "tmdb_collection_id", "tmdb_collection_name", "tmdb_collection_poster",
    )
    extra_cols = [f"m.{c}" for c in optional_cols if c in cols]
    extra_sql = (", " + ", ".join(extra_cols)) if extra_cols else ""

    query = (
        f"SELECT m.id, m.rel_path AS path, m.filename, m.title, m.folder_type, m.genre, m.duration_sec, m.tmdb_id, "
        f"m.tmdb_title, m.tmdb_year, m.tmdb_overview, m.tmdb_poster, "
        f"m.tmdb_genres, m.tmdb_vote_average, m.tmdb_rating, m.is_adult{extra_sql}, "
        f"COALESCE(up.progress_seconds, 0) AS progress_seconds, COALESCE(up.is_finished, 0) AS is_finished, COALESCE(up.last_watched, 0) AS last_watched "
        f"FROM media m "
        f"LEFT JOIN user_progress up ON up.media_id = m.id AND up.user_email = ? "
        f"WHERE m.media_type = 'video' AND COALESCE(m.is_hidden, 0) = 0"
    )
    args = [email]
    query, args = _apply_tv_visibility(query, args, kid_mode, has_pin)
    rows = conn.execute(query, args).fetchall()

    pool = {}
    for row in rows:
        item = dict(row)
        if kid_mode and not is_kid_safe_video(item):
            continue
        norm_path = str(item.get("path") or "").replace("\\", "/")
        parts = [p for p in norm_path.split("/") if p]
        is_series = (item.get("folder_type") == "series") or any(
            re.match(r"^(?:temporadas?|seasons?|s\d{1,2})\b", p, re.IGNORECASE) for p in parts[:-1]
        )
        tmdb_id = item.get("tmdb_id")
        if is_series:
            series_root = _tv_series_root(parts)
            key = f"series:{tmdb_id}" if tmdb_id else f"series:{series_root.casefold()}"
        else:
            key = f"movie:{tmdb_id}" if tmdb_id else f"movie:{norm_path.casefold()}"

        prog = float(item.get("progress_seconds") or 0)
        finished = bool(item.get("is_finished"))
        lw = float(item.get("last_watched") or 0)
        if key not in pool:
            item["_is_series"] = is_series
            item["_series_path"] = _tv_series_root(parts) if is_series else None
            item["_rel_path"] = norm_path.strip("/")
            item["_any_unwatched"] = (not finished) and prog < 60
            item["_all_finished"] = finished
            item["_last_watched"] = lw
            item["_blob"] = _norm_search_text(" ".join(str(x or "") for x in (
                item.get("tmdb_title"), item.get("title"), item.get("tmdb_genres"),
                item.get("genre"), item.get("tmdb_keywords"), item.get("tmdb_overview"),
                item.get("tmdb_director"), item.get("tmdb_studio"),
            )))
            item["_genres"] = _tv_genres(item.get("tmdb_genres"), item.get("genre"))
            item["_genres_norm"] = [_norm_search_text(g) for g in item["_genres"]]
            try:
                item["_year"] = int(str(item.get("tmdb_year") or "")[:4])
            except (TypeError, ValueError):
                item["_year"] = 0
            try:
                item["_rating"] = float(item.get("tmdb_vote_average") or 0)
            except (TypeError, ValueError):
                item["_rating"] = 0.0
            item["_dur_min"] = round(float(item.get("duration_sec") or 0) / 60.0)
            audio_blob = _norm_search_text(f"{item.get('audio_tracks') or ''} {item.get('language') or ''}")
            item["_has_es"] = bool(re.search(r"\b(?:es|spa|lat|esp|spanish|espanol|castellano|latino)\b", audio_blob))
            pool[key] = item
        else:
            cur = pool[key]
            if (not finished) and prog < 60:
                cur["_any_unwatched"] = True
            if not finished:
                cur["_all_finished"] = False
            if lw > float(cur.get("_last_watched") or 0):
                cur["_last_watched"] = lw
            if not cur.get("tmdb_backdrop") and item.get("tmdb_backdrop"):
                cur["tmdb_backdrop"] = item["tmdb_backdrop"]
            if not cur.get("tmdb_poster") and item.get("tmdb_poster"):
                cur["tmdb_poster"] = item["tmdb_poster"]

    return list(pool.values())


def _tv_serialize_mix_item(item):
    is_series = bool(item.get("_is_series"))
    rel_path = item.get("_rel_path") or str(item.get("path") or "").replace("\\", "/").strip("/")
    series_path = item.get("_series_path")
    title = item.get("tmdb_title") or (os.path.basename(series_path) if is_series and series_path else item.get("title")) or item.get("filename") or os.path.basename(rel_path)
    return {
        "id": item.get("id"),
        "path": series_path if is_series and series_path else rel_path,
        "episode_path": rel_path,
        "title": title,
        "year": item.get("_year") or None,
        "rating": round(item.get("_rating") or 0, 1),
        "vote_average": round(item.get("_rating") or 0, 1),
        "poster": item.get("tmdb_poster") or rel_path,
        "backdrop": item.get("tmdb_backdrop"),
        "kind": "series" if is_series else "movie",
        "is_series": is_series,
        "series_path": series_path,
        "tmdb_id": item.get("tmdb_id"),
        "country": item.get("tmdb_country"),
        "last_watched": float(item.get("_last_watched") or 0),
    }


@tv_bp.route("/api/tv/cine-mixes", methods=["GET"])
def tv_cine_mixes():
    """Return adaptive Cine Mixes for Android TV (supports ?genre= and optional ?country=)."""
    genre_filter = (request.args.get("genre") or "").strip()
    genre_norm = _norm_search_text(genre_filter)
    country_filter = (request.args.get("country") or "").strip().upper()

    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"ok": False, "error": "Unauthorized"}), 401
        pool = _tv_load_unique_video_pool(conn, email, kid_mode, has_pin)
    finally:
        conn.close()

    if country_filter:
        pool = [
            it for it in pool
            if country_filter in [c.strip().upper() for c in str(it.get("tmdb_country") or "").split(",") if c.strip()]
        ]

    mixes = []
    if genre_norm:
        genre_pool = [it for it in pool if any(genre_norm in g for g in it["_genres_norm"])]
        subthemes = _TV_GENRE_SUBTHEMES.get(genre_norm, ())
        for label, kws in subthemes:
            found = collections_service.word_matcher(kws)
            matched = [it for it in genre_pool if found(it["_blob"])]
            if matched:
                matched.sort(key=lambda x: x["_rating"], reverse=True)
                bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in matched if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
                mixes.append({
                    "id": f"sub:{_norm_search_text(label)}",
                    "title": label,
                    "icon": "🎬",
                    "kind": "subgenre",
                    "count": len(matched),
                    "backdrop": bg,
                    "items": [_tv_serialize_mix_item(m) for m in matched[:80]],
                })

        dir_map = {}
        for it in genre_pool:
            for d in str(it.get("tmdb_director") or "").split(","):
                d_clean = d.strip()
                if d_clean:
                    dir_map.setdefault(d_clean, []).append(it)
        for d_name, d_items in sorted(dir_map.items(), key=lambda kv: len(kv[1]), reverse=True)[:4]:
            if len(d_items) >= 2:
                bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in d_items if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
                mixes.append({
                    "id": f"dir:{d_name}",
                    "title": d_name,
                    "icon": "🎥",
                    "kind": "director",
                    "count": len(d_items),
                    "backdrop": bg,
                    "items": [_tv_serialize_mix_item(m) for m in d_items[:80]],
                })
        return jsonify({"ok": True, "mode": "adaptive_genre", "genre": genre_filter, "mixes": mixes})

    # General mode: Themes + Top Directors + Curated + Top Genres
    for tid, label, icon, kws in _TV_CINE_THEMES:
        found = collections_service.word_matcher(kws)
        matched = [it for it in pool if found(it["_blob"])]
        if len(matched) >= 2:
            matched.sort(key=lambda x: x["_rating"], reverse=True)
            bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in matched if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
            mixes.append({
                "id": f"theme:{tid}",
                "title": label,
                "icon": icon,
                "kind": "theme",
                "count": len(matched),
                "backdrop": bg,
                "items": [_tv_serialize_mix_item(m) for m in matched[:80]],
            })

    dir_map = {}
    for it in pool:
        for d in str(it.get("tmdb_director") or "").split(","):
            d_clean = d.strip()
            if d_clean:
                dir_map.setdefault(d_clean, []).append(it)
    for d_name, d_items in sorted(dir_map.items(), key=lambda kv: len(kv[1]), reverse=True)[:5]:
        if len(d_items) >= 3:
            bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in d_items if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
            mixes.append({
                "id": f"dir:{d_name}",
                "title": d_name,
                "icon": "🎥",
                "kind": "director",
                "count": len(d_items),
                "backdrop": bg,
                "items": [_tv_serialize_mix_item(m) for m in d_items[:80]],
            })

    top_rated = sorted([it for it in pool if it["_rating"] >= 7.5], key=lambda x: x["_rating"], reverse=True)
    if len(top_rated) >= 3:
        bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in top_rated if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
        mixes.append({
            "id": "curated:gems",
            "title": "Joyas 7.5+",
            "icon": "⭐",
            "kind": "curated",
            "count": len(top_rated),
            "backdrop": bg,
            "items": [_tv_serialize_mix_item(m) for m in top_rated[:80]],
        })

    genre_map = {}
    for it in pool:
        for g in it["_genres"]:
            genre_map.setdefault(g, []).append(it)
    for g_name, g_items in sorted(genre_map.items(), key=lambda kv: len(kv[1]), reverse=True)[:4]:
        if len(g_items) >= 3:
            bg = next((m.get("tmdb_backdrop") or m.get("tmdb_poster") for m in g_items if m.get("tmdb_backdrop") or m.get("tmdb_poster")), None)
            mixes.append({
                "id": f"genre:{g_name}",
                "title": g_name,
                "icon": "🏷️",
                "kind": "genre",
                "count": len(g_items),
                "backdrop": bg,
                "items": [_tv_serialize_mix_item(m) for m in g_items[:80]],
            })

    return jsonify({"ok": True, "mode": "discovery", "genre": None, "mixes": mixes[:14]})


@tv_bp.route("/api/tv/collections", methods=["GET"])
def tv_collections():
    """Filas de colecciones sin sus títulos; con ?id= devuelve una sola, con todos ellos."""
    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"ok": False, "error": "Unauthorized"}), 401
        pool = _tv_load_unique_video_pool(conn, email, kid_mode, has_pin)
    finally:
        conn.close()
    groups = collections_service.build(pool, _TV_CINE_THEMES)

    def _card(col):
        cover = _tv_serialize_mix_item(col["cover"])
        return {"id": col["id"], "title": col["title"], "kind": col["kind"], "count": len(col["items"]), "flag": col.get("flag"),
                "poster": col.get("poster") or cover["poster"], "backdrop": cover["backdrop"]}

    wanted = (request.args.get("id") or "").strip()
    for _gid, _title, cols in groups:
        collections_service.pick_art(cols)
        for col in cols:
            if wanted and col["id"] == wanted:
                items = []
                for item in col["items"][:300]:
                    data = _tv_serialize_mix_item(item)
                    data.update(genres=item["_genres"], overview=item.get("tmdb_overview"))
                    items.append(data)
                return jsonify({"ok": True, "collection": {**_card(col), "items": items}})
    if wanted:
        return jsonify({"ok": False, "error": "Esa colección ya no existe"}), 404
    return jsonify({"ok": True, "groups": [{"id": gid, "title": title, "items": [_card(c) for c in cols]} for gid, title, cols in groups]})


@tv_bp.route("/api/tv/synapse", methods=["GET", "POST"])
def tv_synapse():
    """Score and recommend titles for Android TV using the Sinapsis Kraken pill model."""
    payload = request.get_json(silent=True) or {}
    vibes = payload.get("vibe") or ([v for v in (request.args.get("vibe") or "").split(",") if v])
    ingredients = payload.get("ingredients") or ([v for v in (request.args.get("ingredients") or "").split(",") if v])
    formats = payload.get("format") or ([v for v in (request.args.get("format") or "").split(",") if v])
    affinities = payload.get("affinity") or ([v for v in (request.args.get("affinity") or "").split(",") if v])
    try:
        seed = int(payload.get("seed") or request.args.get("seed") or 0)
    except (TypeError, ValueError):
        seed = 0

    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"ok": False, "error": "Unauthorized"}), 401
        pool = _tv_load_unique_video_pool(conn, email, kid_mode, has_pin)
    finally:
        conn.close()

    theme_lookup = {tid: (label, kws) for tid, label, _icon, kws in _TV_CINE_THEMES}
    scored = []
    for idx, item in enumerate(pool):
        score = 0.0
        max_possible = 0.0
        reasons = []

        if vibes:
            max_possible += 35.0
            for v in vibes:
                kws = _TV_SYNAPSE_VIBES.get(str(v).strip(), ())
                if any(k in item["_blob"] or any(k in g for g in item["_genres_norm"]) for k in kws):
                    score += 35.0
                    reasons.append(str(v))
                    break

        if ingredients:
            max_possible += 30.0
            hits = 0
            for ing in ingredients:
                ing_s = str(ing)
                if ing_s.startswith("theme:"):
                    tid = ing_s[6:]
                    if tid in theme_lookup and any(k in it_kw for it_kw in [item["_blob"]] for k in theme_lookup[tid][1]):
                        hits += 1
                        reasons.append(theme_lookup[tid][0])
                elif ing_s.startswith("dir:"):
                    d_norm = _norm_search_text(ing_s[4:])
                    if d_norm and d_norm in _norm_search_text(item.get("tmdb_director")):
                        hits += 1
                        reasons.append(ing_s[4:])
            if hits:
                score += min(30.0, 22.0 + hits * 4.0)

        if formats:
            max_possible += 18.0
            fmt_hit = False
            for f in formats:
                if f == "movie" and not item["_is_series"]:
                    fmt_hit = True
                elif f == "series" and item["_is_series"]:
                    fmt_hit = True
                elif f == "short" and not item["_is_series"] and 0 < item["_dur_min"] <= 95:
                    fmt_hit = True
                elif f == "epic" and not item["_is_series"] and item["_dur_min"] >= 120:
                    fmt_hit = True
            if fmt_hit:
                score += 18.0

        if affinities:
            max_possible += 17.0
            aff_hits = 0
            for a in affinities:
                if a == "unwatched" and (item["_any_unwatched"] or not item["_all_finished"]):
                    aff_hits += 1
                    reasons.append("Sin ver")
                elif a == "top_rated" and item["_rating"] >= 7.5:
                    aff_hits += 1
                    reasons.append(f"⭐ {item['_rating']:.1f}")
                elif a == "retro" and 0 < item["_year"] < 2005:
                    aff_hits += 1
                elif a == "recent" and item["_year"] >= 2020:
                    aff_hits += 1
                elif a == "audio_es" and item["_has_es"]:
                    aff_hits += 1
                    reasons.append("Audio ES")
            if aff_hits:
                score += min(17.0, 10.0 + aff_hits * 3.5)

        if item["_rating"] > 0:
            score += min(5.0, item["_rating"] * 0.5)
        if item["_any_unwatched"]:
            score += 2.5

        jitter = (((idx * 2654435761 + seed * 40503) & 0xFFFFFFFF) % 100) / 100.0
        total = score + (jitter * (6.0 if seed > 0 else 1.2))
        if max_possible > 0:
            affinity_pct = round(max(55, min(99, 68 + min(1.0, score / (max_possible + 7.0)) * 31)))
        else:
            affinity_pct = round(max(60, min(98, 80 + min(18.0, (item["_rating"] or 6.5) * 1.8))))

        entry = _tv_serialize_mix_item(item)
        entry["overview"] = item.get("tmdb_overview")
        entry["affinity_pct"] = affinity_pct
        entry["reasons"] = reasons[:3]
        entry["_score"] = total
        scored.append(entry)

    scored.sort(key=lambda x: x["_score"], reverse=True)
    results = []
    for entry in scored[:12]:
        entry.pop("_score", None)
        results.append(entry)

    return jsonify({"ok": True, "total_pool": len(pool), "results": results})


@tv_bp.route("/api/tv/watchlist", methods=["GET"])
def tv_watchlist_list():
    conn = get_db()
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401
        rows = conn.execute(
            "SELECT item_key, media_path, media_type, added_at FROM user_watchlist WHERE LOWER(user_email) = LOWER(?) ORDER BY added_at DESC",
            (email,),
        ).fetchall()
        return jsonify({"ok": True, "keys": [r["item_key"] for r in rows], "items": [dict(r) for r in rows]})
    finally:
        conn.close()


@tv_bp.route("/api/tv/watchlist/toggle", methods=["POST"])
def tv_watchlist_toggle():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        email, _, _ = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401
        raw_key = str(data.get("item_key") or data.get("media_path") or "").replace("\\", "/").strip().rstrip("/")
        raw_path = str(data.get("media_path") or raw_key).replace("\\", "/").strip().rstrip("/")
        if not raw_key:
            return jsonify({"error": "Falta item_key"}), 400
        exists = conn.execute(
            "SELECT 1 FROM user_watchlist WHERE LOWER(user_email) = LOWER(?) AND item_key = ?",
            (email, raw_key),
        ).fetchone()
        if exists:
            conn.execute(
                "DELETE FROM user_watchlist WHERE LOWER(user_email) = LOWER(?) AND item_key = ?",
                (email, raw_key),
            )
            in_watchlist = False
        else:
            conn.execute(
                "INSERT INTO user_watchlist (user_email, item_key, media_path, media_type, added_at) VALUES (?, ?, ?, 'video', ?) ON CONFLICT(user_email, item_key) DO UPDATE SET added_at = excluded.added_at",
                (email.lower(), raw_key, raw_path, time.time()),
            )
            in_watchlist = True
        conn.commit()
        return jsonify({"ok": True, "in_watchlist": in_watchlist, "item_key": raw_key})
    finally:
        conn.close()


@tv_bp.route("/api/tv/media/<int:media_id>/tracks", methods=["GET"])
def tv_media_tracks(media_id):
    """Devuelve pistas de audio disponibles antes de iniciar reproducción en TV/Roku."""
    import utils
    from routes.hls import hls_transcoder

    conn = get_db()
    try:
        email, kid_mode, has_pin = _tv_user_context(conn)
        if not email:
            return jsonify({"error": "Sesión requerida"}), 401

        row = conn.execute(
            "SELECT id, rel_path, media_type, is_adult, is_hidden, tmdb_rating, tmdb_genres, genre, tmdb_keywords FROM media WHERE id = ?",
            (media_id,),
        ).fetchone()
        if not row or (row["media_type"] or "").lower() != "video":
            return jsonify({"error": "Video no encontrado"}), 404
        if bool(row["is_hidden"]):
            return jsonify({"error": "Contenido oculto"}), 403
        if bool(row["is_adult"]) and (kid_mode or not has_pin):
            return jsonify({"error": "Requiere PIN maestro"}), 403
        if kid_mode and not is_kid_safe_video(row):
            return jsonify({"error": "No apto para Modo Niños"}), 403

        rel_path = (row["rel_path"] or "").replace("\\", "/").lstrip("/")
        try:
            full_video_path = str(utils.validar_path(rel_path))
        except ValueError:
            return jsonify({"error": "Ruta inválida"}), 403
        if not os.path.isfile(full_video_path):
            return jsonify({"error": "Archivo no encontrado en disco"}), 404

        analysis = hls_transcoder.analyze_media(full_video_path) or {}
        audio_tracks = analysis.get("audio_tracks") or []
        return jsonify({
            "ok": True,
            "media_id": media_id,
            "audio_tracks": audio_tracks,
            "selected_audio_track": 0,
        })
    finally:
        conn.close()


