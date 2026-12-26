import requests
import json
import os
import time
import re
import config
from services.database import get_db
from services.genre_engine import normalize_genre


_LEGACY_DEFAULT_LASTFM_KEY = 'dfc4823f36b21278278f577357d8e7e7'


def has_explicit_lastfm_api_key():
    """True solo si el usuario configuró su propia key (Pro) en runtime_config o entorno."""
    cfg_key = str(config.get_runtime_config_value('lastfm_api_key', '') or '').strip()
    if cfg_key and cfg_key != _LEGACY_DEFAULT_LASTFM_KEY:
        return True
    env_key = str(os.getenv('LASTFM_API_KEY', '') or '').strip()
    return bool(env_key and env_key != _LEGACY_DEFAULT_LASTFM_KEY)


def get_lastfm_api_key():
    """Retorna la API key activa de Last.fm (runtime_config -> env -> config default)."""
    cfg_key = str(config.get_runtime_config_value('lastfm_api_key', '') or '').strip()
    if cfg_key:
        return cfg_key
    env_key = str(os.getenv('LASTFM_API_KEY', '') or '').strip()
    return env_key or getattr(config, 'LASTFM_API_KEY', '')


def _ensure_similar_artists_table(conn):
    conn.execute('''
        CREATE TABLE IF NOT EXISTS similar_artists (
            artist_name TEXT PRIMARY KEY,
            similar_json TEXT,
            updated_at REAL
        )
    ''')


def get_cached_similar_artists(artist_name):
    """Devuelve un set en minúsculas de artistas similares cacheados en SQLite (sin red)."""
    if not artist_name or str(artist_name).strip().casefold() in ('', 'desconocido', 'unknown', 'various artists'):
        return set()
    conn = None
    try:
        conn = get_db()
        _ensure_similar_artists_table(conn)
        row = conn.execute(
            "SELECT similar_json FROM similar_artists WHERE LOWER(artist_name) = LOWER(?) LIMIT 1",
            (str(artist_name).strip(),)
        ).fetchone()
        if not row or not row['similar_json']:
            return set()
        parsed = json.loads(row['similar_json'])
        if not isinstance(parsed, list):
            return set()
        return {str(name).strip().casefold() for name in parsed if str(name).strip()}
    except Exception:
        return set()
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def get_similar_artists(artist_name):
    """
    Obtiene artistas similares desde SQLite, proveedor gratuito (Deezer /related + local)
    y solo consulta Last.fm si el usuario configuró una key propia.
    """
    if not artist_name or artist_name == 'Desconocido':
        return []

    try:
        from services.artist_metadata import get_similar_artists_free
        free_list = get_similar_artists_free(artist_name)
        if free_list:
            return free_list
    except Exception as exc:
        print(f"⚠️ Fallback libre de similares falló para {artist_name}: {exc}")

    if not has_explicit_lastfm_api_key():
        return []

    conn = None
    try:
        conn = get_db()
        _ensure_similar_artists_table(conn)
        c = conn.cursor()

        c.execute("SELECT similar_json, updated_at FROM similar_artists WHERE artist_name = ?", (artist_name,))
        row = c.fetchone()
        if row and (time.time() - (row['updated_at'] or 0) < (30 * 86400)):
            return json.loads(row['similar_json'] or '[]')

        data = get_lastfm_data('artist.getsimilar', {'artist': artist_name, 'limit': 20})
        similar_names = []
        if data and 'similarartists' in data:
            artists = data['similarartists'].get('artist', [])
            similar_names = [a['name'] for a in artists if isinstance(a, dict) and a.get('name')]

        c.execute('''
            INSERT OR REPLACE INTO similar_artists (artist_name, similar_json, updated_at)
            VALUES (?, ?, ?)
        ''', (artist_name, json.dumps(similar_names), time.time()))
        conn.commit()
        return similar_names
    except Exception as e:
        print(f"⚠️ Error obteniendo artistas similares para {artist_name}: {e}")
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def get_best_lastfm_image(images):
    if not images:
        return None
    # Last.fm devuelve un placeholder genérico desde ~2020 (hash: 2a96cbd8b46e442fc41c2b86b821562f)
    LASTFM_PLACEHOLDER = '2a96cbd8b46e442fc41c2b86b821562f'
    for img in reversed(images):
        url = img.get('#text')
        if url and LASTFM_PLACEHOLDER not in url:
            return url.replace('http://', 'https://', 1)
    return None


def get_artist_image_deezer(artist_name):
    """Obtiene la imagen del artista desde Deezer (gratis, sin API key)"""
    try:
        r = requests.get(
            'https://api.deezer.com/search/artist',
            params={'q': artist_name, 'limit': 1},
            timeout=config.LASTFM_TIMEOUT
        )
        data = r.json()
        if data.get('data') and len(data['data']) > 0:
            result = data['data'][0]
            # Verificar que el nombre coincida razonablemente
            if result.get('name', '').lower().strip() == artist_name.lower().strip():
                return result.get('picture_xl') or result.get('picture_big') or result.get('picture_medium')
    except Exception as e:
        print(f"⚠️ Error Deezer image ({artist_name}): {e}")
    return None


def get_deezer_artist_genre(artist_name):
    """Return a canonical Deezer album genre, if one is available."""
    from services.genre_engine import deezer_genres
    genre = normalize_genre(deezer_genres(artist_name))
    return genre if genre != 'Otros' else None


def get_musicbrainz_genres(artist_name, track_title=None):
    """Obtiene tags/generos de MusicBrainz usando el motor canonico de generos."""
    if not artist_name or artist_name == 'Desconocido':
        return []
    from services.genre_engine import musicbrainz_genres
    raw_tags = musicbrainz_genres(artist_name)
    out = []
    for item in raw_tags or []:
        if isinstance(item, dict) and item.get('name'):
            out.append(item['name'])
        elif isinstance(item, str) and item.strip():
            out.append(item.strip())
    return out


def get_lastfm_data(method, params):
    """Función genérica para Last.fm"""
    base_params = {
        'api_key': get_lastfm_api_key(),
        'format': 'json',
        'method': method
    }
    base_params.update(params)
    try:
        response = requests.get("https://ws.audioscrobbler.com/2.0/", params=base_params, timeout=config.LASTFM_TIMEOUT)
        return response.json()
    except Exception as e:
        print(f"⚠️ Error Last.fm ({method}): {e}")
        return None
