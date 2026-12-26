"""
Kraken Media Server — Metadatos de Artistas sin Last.fm Pro (services/artist_metadata.py)
----------------------------------------------------------------------------------------
Reemplaza Last.fm (API de pago desde dic 2026) con una cascada 100% gratuita + Spotify opcional,
persistida en SQLite (`artist_cache`) y con retratos WebP optimizados en `THUMBNAILS_FOLDER`:

  - Foto HD:    Spotify API (opcional) -> TheAudioDB -> Deezer  -> guardado como artist_<hash>.webp
  - Biografía:  TheAudioDB (ES/EN) -> Wikipedia REST API (es/en)
  - Géneros:    spotify_tags en columna aparte (nunca sobrescribe media.genre) + TheAudioDB + SQLite local
  - Similares:  Deezer /artist/{id}/related (gratis) -> afinidad local por género en `media`
"""

import hashlib
import io
import json
import os
import re
import time
import unicodedata
from urllib.parse import quote

from PIL import Image
import requests

import config
from services.database import get_db

_ARTIST_TTL_SECONDS = 30 * 86400
_HTTP_TIMEOUT = 4
_USER_AGENT = 'KrakenMediaServer/5.0 (self-hosted media server)'
_GENERIC_ARTISTS = {'', 'desconocido', 'unknown', 'various artists', 'varios artistas', 'va'}


def _artist_cache_key(name):
    raw = str(name or '').strip()
    if not raw:
        return ''
    nfkd = unicodedata.normalize('NFKD', raw)
    stripped = ''.join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', stripped).strip().lower()


def _ensure_artist_cache_table(conn):
    conn.execute('''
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


def _safe_json_list(raw):
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def _get_thumbs_dir():
    return getattr(config, 'THUMBNAILS_FOLDER', None) or 'thumbnails'


def _download_and_save_artist_webp(image_url, artist_key):
    """Descarga una foto de artista y la guarda optimizada (máx 640x640 WebP) en THUMBNAILS_FOLDER."""
    if not image_url or not artist_key:
        return ''
    thumbs_dir = _get_thumbs_dir()
    os.makedirs(thumbs_dir, exist_ok=True)
    digest = hashlib.sha1(artist_key.encode('utf-8')).hexdigest()[:12]
    filename = f"artist_{digest}.webp"
    dest_path = os.path.join(thumbs_dir, filename)
    try:
        resp = requests.get(
            image_url,
            headers={'User-Agent': _USER_AGENT},
            timeout=_HTTP_TIMEOUT,
        )
        if resp.status_code != 200 or not resp.content:
            return ''
        with Image.open(io.BytesIO(resp.content)) as img:
            rgb = img.convert('RGB')
            rgb.thumbnail((640, 640))
            tmp_path = dest_path + '.tmp'
            rgb.save(tmp_path, format='WEBP', quality=80, method=4)
            os.replace(tmp_path, dest_path)
        return filename
    except Exception as exc:
        print(f"⚠️ Error guardando retrato WebP ({artist_key}): {exc}")
        return ''


def fetch_spotify_artist(artist_name, spotify_token_fn=None):
    """Consulta Spotify /v1/search?type=artist si hay token configurado. Devuelve None si no aplica."""
    if not spotify_token_fn or not artist_name:
        return None
    try:
        token = spotify_token_fn()
    except Exception:
        token = ''
    if not token:
        return None
    try:
        resp = requests.get(
            'https://api.spotify.com/v1/search',
            params={'q': artist_name, 'type': 'artist', 'limit': 5},
            headers={'Authorization': f'Bearer {token}'},
            timeout=_HTTP_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        items = ((resp.json() or {}).get('artists') or {}).get('items') or []
        if not items:
            return None
        target_key = _artist_cache_key(artist_name)
        best = None
        for cand in items:
            if _artist_cache_key(cand.get('name')) == target_key:
                best = cand
                break
        if best is None:
            best = max(items, key=lambda c: int(c.get('popularity') or 0))
            # Evitar falsos positivos de nombre completamente distinto
            cand_key = _artist_cache_key(best.get('name'))
            if target_key not in cand_key and cand_key not in target_key:
                return None

        images = best.get('images') or []
        # Escoger imagen grande pero razonable (primera >= 600px)
        image_url = images[0].get('url', '') if images else ''
        followers = int(((best.get('followers') or {}).get('total')) or 0)
        sp_tags = [str(g).strip() for g in (best.get('genres') or []) if str(g).strip()]
        return {
            'spotify_id': str(best.get('id') or '').strip(),
            'name': str(best.get('name') or artist_name).strip(),
            'image_url': image_url,
            'followers': followers,
            'spotify_tags': sp_tags,
        }
    except Exception as exc:
        print(f"⚠️ Error Spotify artist ({artist_name}): {exc}")
        return None


def fetch_theaudiodb_artist(artist_name):
    """Consulta TheAudioDB gratuito (clave pública comunitaria '2') para bio ES/EN, foto y género."""
    if not artist_name:
        return None
    try:
        resp = requests.get(
            'https://www.theaudiodb.com/api/v1/json/2/search.php',
            params={'s': artist_name},
            headers={'User-Agent': _USER_AGENT},
            timeout=_HTTP_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        artists = (resp.json() or {}).get('artists') or []
        if not artists:
            return None
        art = artists[0]
        target_key = _artist_cache_key(artist_name)
        cand_key = _artist_cache_key(art.get('strArtist'))
        if target_key and cand_key and (target_key not in cand_key and cand_key not in target_key):
            return None

        bio_es = str(art.get('strBiographyES') or '').strip()
        bio_en = str(art.get('strBiographyEN') or '').strip()
        img = str(art.get('strArtistThumb') or art.get('strArtistFanart') or '').strip()
        tags = []
        for k in ('strGenre', 'strStyle'):
            val = str(art.get(k) or '').strip()
            if val and val.lower() not in ('none', 'other', 'null'):
                tags.append(val)
        return {
            'name': str(art.get('strArtist') or artist_name).strip(),
            'bio_es': bio_es,
            'bio_en': bio_en,
            'image_url': img,
            'tags': tags,
        }
    except Exception as exc:
        print(f"⚠️ Error TheAudioDB ({artist_name}): {exc}")
        return None


def fetch_wikipedia_bio(artist_name):
    """Obtiene resumen biográfico gratuito desde Wikipedia REST API (ES primero, fallback EN)."""
    if not artist_name:
        return ''
    candidates = [str(artist_name).strip()]
    for lang in ('es', 'en'):
        for title in candidates:
            encoded = quote(title.replace(' ', '_'), safe='')
            try:
                resp = requests.get(
                    f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{encoded}",
                    headers={'User-Agent': _USER_AGENT},
                    timeout=_HTTP_TIMEOUT,
                )
                if resp.status_code != 200:
                    continue
                payload = resp.json() or {}
                if payload.get('type') == 'disambiguation':
                    continue
                extract = str(payload.get('extract') or '').strip()
                if len(extract) > 40:
                    return extract
            except Exception:
                continue
    return ''


def fetch_deezer_artist_and_related(artist_name):
    """Busca artista en Deezer y obtiene foto HD + artistas similares vía /artist/{id}/related (gratis)."""
    if not artist_name:
        return None
    try:
        resp = requests.get(
            'https://api.deezer.com/search/artist',
            params={'q': artist_name, 'limit': 3},
            timeout=_HTTP_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        items = (resp.json() or {}).get('data') or []
        if not items:
            return None
        target_key = _artist_cache_key(artist_name)
        best = None
        for cand in items:
            if _artist_cache_key(cand.get('name')) == target_key:
                best = cand
                break
        if best is None:
            best = items[0]
            cand_key = _artist_cache_key(best.get('name'))
            if target_key not in cand_key and cand_key not in target_key:
                return None

        img = str(best.get('picture_xl') or best.get('picture_big') or best.get('picture_medium') or '').strip()
        related = []
        dz_id = best.get('id')
        if dz_id:
            try:
                rel_resp = requests.get(
                    f"https://api.deezer.com/artist/{dz_id}/related",
                    params={'limit': 12},
                    timeout=_HTTP_TIMEOUT,
                )
                if rel_resp.status_code == 200:
                    for rel_art in ((rel_resp.json() or {}).get('data') or [])[:12]:
                        rname = str(rel_art.get('name') or '').strip()
                        if rname and _artist_cache_key(rname) != target_key:
                            related.append(rname)
            except Exception:
                pass
        return {
            'name': str(best.get('name') or artist_name).strip(),
            'image_url': img,
            'similar': related,
        }
    except Exception as exc:
        print(f"⚠️ Error Deezer artist ({artist_name}): {exc}")
        return None


def _get_local_artist_genres(conn, artist_name):
    """Extrae géneros ya guardados en la biblioteca `media` para este artista (sin sobrescribir nada)."""
    try:
        rows = conn.execute(
            "SELECT DISTINCT genre FROM media "
            "WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 "
            "AND LOWER(TRIM(artist)) = LOWER(TRIM(?)) "
            "AND genre IS NOT NULL AND TRIM(genre) != '' "
            "AND LOWER(TRIM(genre)) NOT IN ('otros', 'unknown', 'desconocido', 'generos') "
            "LIMIT 6",
            (artist_name,),
        ).fetchall()
        out = []
        for r in rows:
            g = str(r['genre'] if hasattr(r, 'keys') else r[0] or '').strip()
            if g and g not in out:
                out.append(g)
        return out
    except Exception:
        return []


def _find_local_similar_artists(conn, artist_name, limit=8):
    """Fallback offline: otros artistas de la biblioteca local que comparten género con el artista."""
    local_genres = _get_local_artist_genres(conn, artist_name)
    if not local_genres:
        return []
    primary_genre = local_genres[0].split(',')[0].strip()
    if not primary_genre:
        return []
    try:
        rows = conn.execute(
            "SELECT DISTINCT artist FROM media "
            "WHERE media_type = 'audio' AND COALESCE(is_hidden, 0) = 0 "
            "AND LOWER(TRIM(artist)) != LOWER(TRIM(?)) "
            "AND TRIM(COALESCE(artist, '')) != '' "
            "AND LOWER(TRIM(artist)) NOT IN ('desconocido', 'unknown', 'various artists') "
            "AND LOWER(COALESCE(genre, '')) LIKE ? "
            "ORDER BY play_count DESC LIMIT ?",
            (artist_name, f"%{primary_genre.lower()}%", int(limit)),
        ).fetchall()
        return [str(r['artist'] if hasattr(r, 'keys') else r[0]).strip() for r in rows]
    except Exception:
        return []


def _save_similar_artists_table(conn, artist_name, similar_list):
    if not artist_name or not isinstance(similar_list, list):
        return
    try:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS similar_artists (
                artist_name TEXT PRIMARY KEY,
                similar_json TEXT,
                updated_at REAL
            )
        ''')
        conn.execute(
            "INSERT OR REPLACE INTO similar_artists (artist_name, similar_json, updated_at) VALUES (?, ?, ?)",
            (artist_name, json.dumps(similar_list, ensure_ascii=False), time.time()),
        )
    except Exception:
        pass


def get_similar_artists_free(artist_name, ttl_seconds=_ARTIST_TTL_SECONDS):
    """Obtiene artistas similares desde SQLite o Deezer /related + fallback local (sin Last.fm)."""
    clean_name = str(artist_name or '').strip()
    key = _artist_cache_key(clean_name)
    if not key or key in _GENERIC_ARTISTS:
        return []

    conn = None
    try:
        conn = get_db()
        _ensure_artist_cache_table(conn)
        now = time.time()

        row = conn.execute(
            "SELECT similar_json, similar_updated_at FROM artist_cache WHERE artist_key = ?",
            (key,),
        ).fetchone()
        if row and (now - float(row['similar_updated_at'] or 0) < ttl_seconds):
            cached = _safe_json_list(row['similar_json'])
            if cached:
                return cached

        dz = fetch_deezer_artist_and_related(clean_name) or {}
        similar = [s for s in (dz.get('similar') or []) if s]
        if not similar:
            similar = _find_local_similar_artists(conn, clean_name, limit=8)

        _save_similar_artists_table(conn, clean_name, similar)
        if row:
            conn.execute(
                "UPDATE artist_cache SET similar_json = ?, similar_updated_at = ? WHERE artist_key = ?",
                (json.dumps(similar, ensure_ascii=False), now, key),
            )
        conn.commit()
        return similar
    except Exception as exc:
        print(f"⚠️ Error obteniendo similares gratuitos ({clean_name}): {exc}")
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def get_artist_profile(artist_name, spotify_token_fn=None, force_refresh=False):
    """
    Devuelve ficha completa del artista leyendo `artist_cache` (SQLite) + imagen WebP local.
    Solo consulta APIs externas la primera vez (o cuando expira el TTL de 30 días).
    """
    clean_name = str(artist_name or '').strip()
    key = _artist_cache_key(clean_name)
    if not key or key in _GENERIC_ARTISTS:
        return {
            'name': clean_name or 'Artista',
            'bio': '',
            'image': '',
            'similar': [],
            'tags': [],
            'spotify_tags': [],
            'followers': 0,
            'source': 'local',
            'cached': False,
        }

    thumbs_dir = _get_thumbs_dir()
    now = time.time()
    conn = None

    try:
        conn = get_db()
        _ensure_artist_cache_table(conn)
        row = conn.execute(
            "SELECT * FROM artist_cache WHERE artist_key = ?",
            (key,),
        ).fetchone()

        if row and not force_refresh and (now - float(row['updated_at'] or 0) < _ARTIST_TTL_SECONDS):
            img_file = str(row['image_file'] or '').strip()
            img_exists = bool(img_file and os.path.isfile(os.path.join(thumbs_dir, img_file)))
            image_out = f"/caratula/{img_file}" if img_exists else str(row['image_url'] or '')
            tags_out = _safe_json_list(row['tags_json'])
            sp_tags_out = _safe_json_list(row['spotify_tags'])
            # Mezclar tags de visualización sin modificar jamás lo guardado
            display_tags = list(dict.fromkeys((tags_out + sp_tags_out)))[:5]
            return {
                'name': str(row['artist_name'] or clean_name),
                'bio': str(row['bio'] or ''),
                'image': image_out,
                'similar': _safe_json_list(row['similar_json']),
                'tags': display_tags,
                'spotify_tags': sp_tags_out,
                'followers': int(row['spotify_followers'] or 0),
                'source': str(row['source'] or 'cache'),
                'cached': True,
            }

        # Cache miss / expirado -> resolver en cascada gratuita + Spotify opcional
        sp = fetch_spotify_artist(clean_name, spotify_token_fn=spotify_token_fn)
        tdb = fetch_theaudiodb_artist(clean_name)
        dz = fetch_deezer_artist_and_related(clean_name)

        sources = []
        if sp:
            sources.append('spotify')
        if tdb:
            sources.append('theaudiodb')
        if dz:
            sources.append('deezer')

        display_name = (sp and sp.get('name')) or (tdb and tdb.get('name')) or (dz and dz.get('name')) or clean_name

        bio = ''
        if tdb:
            bio = tdb.get('bio_es') or ''
        if not bio:
            wiki_bio = fetch_wikipedia_bio(display_name)
            if wiki_bio:
                bio = wiki_bio
                sources.append('wikipedia')
        if not bio and tdb:
            bio = tdb.get('bio_en') or ''

        raw_img_url = (
            (sp and sp.get('image_url'))
            or (tdb and tdb.get('image_url'))
            or (dz and dz.get('image_url'))
            or ''
        )
        img_file = _download_and_save_artist_webp(raw_img_url, key) if raw_img_url else ''
        image_out = f"/caratula/{img_file}" if img_file else raw_img_url

        local_genres = _get_local_artist_genres(conn, clean_name)
        tdb_tags = (tdb and tdb.get('tags')) or []
        base_tags = list(dict.fromkeys(local_genres + tdb_tags))[:5]
        sp_tags = (sp and sp.get('spotify_tags')) or []
        followers = int((sp and sp.get('followers')) or 0)
        spotify_id = str((sp and sp.get('spotify_id')) or '')

        similar = (dz and dz.get('similar')) or []
        if not similar:
            similar = _find_local_similar_artists(conn, clean_name, limit=8)

        source_str = '+'.join(sources) if sources else 'local'
        saved_at = now
        if not bio or not raw_img_url or not sources:
            # Alguna fuente falló: no pisar lo que ya había y volver a intentarlo en unas horas
            saved_at = now - _ARTIST_TTL_SECONDS + 6 * 3600
            if row:
                bio = bio or str(row['bio'] or '')
                if not raw_img_url:
                    raw_img_url = str(row['image_url'] or '')
                    img_file = str(row['image_file'] or '')
                    img_exists = bool(img_file and os.path.isfile(os.path.join(thumbs_dir, img_file)))
                    image_out = f"/caratula/{img_file}" if img_exists else raw_img_url
                spotify_id = spotify_id or str(row['spotify_id'] or '')
                followers = followers or int(row['spotify_followers'] or 0)
                sp_tags = sp_tags or _safe_json_list(row['spotify_tags'])
                base_tags = base_tags or _safe_json_list(row['tags_json'])
                if not dz:
                    similar = _safe_json_list(row['similar_json']) or similar
                if not sources:
                    display_name = str(row['artist_name'] or display_name)
                    source_str = str(row['source'] or source_str)
        conn.execute(
            '''
            INSERT OR REPLACE INTO artist_cache (
                artist_key, artist_name, bio, image_file, image_url,
                spotify_id, spotify_followers, spotify_tags, tags_json,
                similar_json, source, updated_at, similar_updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                key,
                display_name,
                bio,
                img_file,
                raw_img_url,
                spotify_id,
                followers,
                json.dumps(sp_tags, ensure_ascii=False),
                json.dumps(base_tags, ensure_ascii=False),
                json.dumps(similar, ensure_ascii=False),
                source_str,
                saved_at,
                saved_at,
            ),
        )
        if similar:
            _save_similar_artists_table(conn, clean_name, similar)
        conn.commit()

        display_tags = list(dict.fromkeys(base_tags + sp_tags))[:5]
        return {
            'name': display_name,
            'bio': bio,
            'image': image_out,
            'similar': similar,
            'tags': display_tags,
            'spotify_tags': sp_tags,
            'followers': followers,
            'source': source_str,
            'cached': False,
        }
    except Exception as exc:
        print(f"⚠️ Error en get_artist_profile ({clean_name}): {exc}")
        return {
            'name': clean_name,
            'bio': '',
            'image': '',
            'similar': [],
            'tags': [],
            'spotify_tags': [],
            'followers': 0,
            'source': 'fallback',
            'cached': False,
        }
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
