"""Canonical music genre normalization and multi-provider resolution."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
from difflib import SequenceMatcher

import requests
import config

JUNK_GENRES = {
    'music', 'música', 'musica', 'people & blogs', 'entertainment', 'film & animation',
    'gaming', 'howto & style', 'education', 'sports', 'comedy', 'news & politics',
    'nonprofits & activism', 'otros', 'other', 'all', 'unknown', 'desconocido', 'generos',
    'general', 'sin género', 'sin genero', 'everything', 'fun', 'world', 'musiques du monde',
    'amérique latine', 'latin music', 'mexico', 'mexican', 'spanish', 'colombia', 'argentina',
    'chile', 'cuban', 'cuba', 'puerto rico', 'usa', 'american', 'canadian', 'france', 'german',
    'italian', 'greek', 'peru', 'panama', 'guatemala', 'south african', 'african', 'new york',
    'female vocalists', 'male vocalists', 'seen live', 'favorite', 'favorites', '60s', '70s',
    '80s', '90s', '00s', 'acoustic', 'experimental', 'dreamy', 'rich parents', 'ot7', 'insite',
    'tranzas', 'lupillo rivera', 'los tigrillos', 'el 24', 'alamut', 'kids',
}

BROAD_FALLBACK_GENRES = {
    'Rock', 'Pop', 'Electronic', 'Latin', 'Hip-Hop', 'Heavy Metal', 'Folk',
}

_ALIASES = {
    'musica clasica': 'Classical',
    'clasica': 'Classical',
    'classique': 'Classical',
    'alternatif et inde': 'Indie Rock',
    'indie': 'Indie Rock',
    'alternative': 'Alternative Rock',
    'hip hop': 'Hip-Hop',
    'rap': 'Hip-Hop',
    'rap hip hop': 'Hip-Hop',
    'rnb': 'R&B',
    'r and b soul': 'R&B',
    'r b soul': 'R&B',
    'musica mexicana': 'Regional Mexicano',
    'regional mexican': 'Regional Mexicano',
    'traditional mexicano': 'Regional Mexicano',
    'rock chileno': 'Rock',
    'rock mexicano': 'Rock',
    'rockmex': 'Rock',
    'rock en espanol': 'Rock',
    'spanish rock': 'Rock',
    'latin rock': 'Rock',
    'rock argentino': 'Rock',
    'latin pop': 'Pop',
    'pop latino': 'Pop',
    'international pop': 'Pop',
    'singer songwriter': 'Cantautor',
    'synthpop': 'Synth-Pop',
    'punk': 'Punk Rock',
    'films games': 'Soundtrack',
    'film scores': 'Soundtrack',
    'latin music': 'Otros',
}

_KNOWN_COMPOUND = {
    'r&b', 'r&b/soul', 'drum & bass', 'rock en español', 'rock en espanol',
    'films/games', 'rap/hip hop', 'soul & funk', 'banda/grupero',
}

_AUDIO_FILE_EXTENSIONS = {
    '.mp3', '.m4a', '.mp4', '.flac', '.ogg', '.opus', '.wav', '.aac', '.wma',
}

_FOLDER_GENRE_RULES = (
    ('video game music', 'Video Game Music'),
    ('anime ost', 'Anime OST'),
)


def canonical_key(value) -> str:
    """Normalize text by stripping accents, lowercasing, and collapsing punctuation."""
    text = unicodedata.normalize('NFKD', str(value or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


# Backward-compatible private alias
_key = canonical_key

_JUNK_KEYS = frozenset(canonical_key(item) for item in JUNK_GENRES)
_KNOWN_COMPOUND_KEYS = frozenset(canonical_key(item) for item in _KNOWN_COMPOUND)


def _build_synonym_map() -> dict[str, str]:
    syn_map: dict[str, str] = {}
    for canonical, synonyms in config.GENRE_MAPPING.items():
        c_key = canonical_key(canonical)
        if c_key:
            syn_map.setdefault(c_key, canonical)
        for syn in synonyms:
            s_key = canonical_key(syn)
            if s_key:
                syn_map.setdefault(s_key, canonical)
    for alias_key, target in _ALIASES.items():
        if target != 'Otros':
            syn_map.setdefault(canonical_key(alias_key), target)
    return syn_map


_SYNONYM_MAP = _build_synonym_map()


def is_junk_genre(value) -> bool:
    """Return True if value is empty, generic placeholder, YouTube category, or non-genre tag."""
    key = canonical_key(value)
    return (not key) or (key in _JUNK_KEYS)


def infer_folder_genre(rel_path_or_folder: str | None) -> str | None:
    """Infer an unambiguous genre only for dedicated OST folders."""
    raw = str(rel_path_or_folder or '').strip().replace('\\', '/')
    if not raw or raw == '.':
        return None
    ext = os.path.splitext(raw)[1].lower()
    folder_part = os.path.dirname(raw) if ext in _AUDIO_FILE_EXTENSIONS else raw
    folder_key = canonical_key(folder_part)
    if not folder_key:
        return None
    for needle, genre in _FOLDER_GENRE_RULES:
        if needle in folder_key:
            return genre
    return None


def _split_tags(raw):
    if isinstance(raw, (tuple, list)) and len(raw) == 2 and isinstance(raw[1], (int, float)):
        return [raw]
    if isinstance(raw, (list, tuple, set)):
        out = []
        for item in raw:
            if isinstance(item, dict):
                name = item.get('name') or item.get('tag')
                if name:
                    out.append((name, item.get('count', 0)))
            elif isinstance(item, (tuple, list)) and len(item) >= 2 and isinstance(item[1], (int, float)):
                out.append((item[0], item[1]))
            else:
                out.extend(_split_tags(item))
        return out
    value = str(raw or '').strip()
    if not value:
        return []
    if canonical_key(value) in _KNOWN_COMPOUND_KEYS:
        return [value]
    out = []
    # Split coarse delimiters first so compound sub-tokens like "Films/Games" or "Banda/Grupero" stay intact.
    for segment in re.split(r'\s*[;|,]\s*', value):
        seg = segment.strip()
        if not seg:
            continue
        if canonical_key(seg) in _KNOWN_COMPOUND_KEYS:
            out.append(seg)
            continue
        for sub in re.split(r'\s*/\s*', seg):
            sub_clean = sub.strip()
            if sub_clean:
                out.append(sub_clean)
    return out


def normalize_genre(raw_tags) -> str:
    """Map raw genre tags to one canonical genre; specific subgenres beat broad parent genres."""
    tags = _split_tags(raw_tags)
    if any(isinstance(t, tuple) for t in tags):
        tags = sorted(
            tags,
            key=lambda t: int(t[1] or 0) if isinstance(t, tuple) else 0,
            reverse=True,
        )
    values = []
    for item in tags:
        tag = item[0] if isinstance(item, tuple) else item
        key = canonical_key(tag)
        if not key or key in _JUNK_KEYS:
            continue
        mapped = _SYNONYM_MAP.get(key)
        if mapped:
            values.append(mapped)
    for genre in values:
        if genre not in BROAD_FALLBACK_GENRES:
            return genre
    return values[0] if values else 'Otros'


_MB_LOCK = threading.Lock()
_MB_LAST = 0.0
_PROVIDER_LOCKS = {
    'itunes': threading.Lock(),
    'deezer': threading.Lock(),
}
_DEEZER_LAST = 0.0
_ITUNES_LAST = 0.0
_ITUNES_BACKOFF_UNTIL = 0.0


def _deezer_get(url, params=None):
    global _DEEZER_LAST
    with _PROVIDER_LOCKS['deezer']:
        if _DEEZER_LAST > 0:
            delay = 0.35 - (time.monotonic() - _DEEZER_LAST)
            if delay > 0:
                time.sleep(delay)
        response = requests.get(url, params=params, timeout=5)
        _DEEZER_LAST = time.monotonic()
    response.raise_for_status()
    return response.json()


def _mb_get(url, params):
    global _MB_LAST
    with _MB_LOCK:
        if _MB_LAST > 0:
            delay = 1.1 - (time.monotonic() - _MB_LAST)
            if delay > 0:
                time.sleep(delay)
        response = requests.get(
            url,
            params=params,
            headers={'User-Agent': 'KrakenMediaServer/5.0.2 (https://kraken.ederzu.com)'},
            timeout=5,
        )
        _MB_LAST = time.monotonic()
    response.raise_for_status()
    return response.json()


def musicbrainz_genres(artist: str) -> list:
    """Query MusicBrainz v2 for sorted artist genres/tags."""
    if not artist or canonical_key(artist) in {'desconocido', 'unknown', 'various artists', 'varios'}:
        return []
    try:
        data = _mb_get(
            'https://musicbrainz.org/ws/2/artist/',
            {'query': f'artist:"{artist}"', 'fmt': 'json', 'limit': 3},
        )
        items = data.get('artists') or []
        items.sort(
            key=lambda a: (
                SequenceMatcher(None, canonical_key(artist), canonical_key(a.get('name'))).ratio(),
                int(a.get('score', 0) or 0),
            ),
            reverse=True,
        )
        if not items or int(items[0].get('score', 0) or 0) < 85:
            return []
        tags = items[0].get('genres') or items[0].get('tags') or []
        if tags:
            return sorted(tags, key=lambda t: int(t.get('count', 0) or 0), reverse=True)
        mbid = items[0].get('id')
        if mbid:
            detail = _mb_get(
                f'https://musicbrainz.org/ws/2/artist/{mbid}',
                {'fmt': 'json', 'inc': 'genres+tags'},
            )
            return sorted(
                detail.get('genres') or detail.get('tags') or [],
                key=lambda t: int(t.get('count', 0) or 0),
                reverse=True,
            )
    except Exception:
        pass
    return []


def itunes_genres(artist: str, title: str = '') -> list[str]:
    """Query Apple iTunes Search API with rate limiting and automatic 403/429 backoff."""
    global _ITUNES_LAST, _ITUNES_BACKOFF_UNTIL
    if not artist:
        return []
    query_term = f'{artist} {title}'.strip()
    entity = 'song' if title and title.strip() else 'musicArtist'
    try:
        with _PROVIDER_LOCKS['itunes']:
            now = time.monotonic()
            if now < _ITUNES_BACKOFF_UNTIL:
                return []
            if _ITUNES_LAST > 0:
                delay = 2.2 - (now - _ITUNES_LAST)
                if delay > 0:
                    time.sleep(delay)
            resp = requests.get(
                'https://itunes.apple.com/search',
                params={'term': query_term, 'entity': entity, 'limit': 5, 'country': 'MX'},
                timeout=5,
            )
            _ITUNES_LAST = time.monotonic()
            if resp.status_code in (403, 429):
                _ITUNES_BACKOFF_UNTIL = _ITUNES_LAST + 30.0
                return []
        resp.raise_for_status()
        data = resp.json()
        results = data.get('results') or []
        wanted_key = canonical_key(artist)
        matched = [
            x for x in results
            if SequenceMatcher(None, wanted_key, canonical_key(x.get('artistName'))).ratio() >= 0.65
        ]
        return [x.get('primaryGenreName') for x in matched if x.get('primaryGenreName')]
    except Exception:
        return []


def deezer_genres(artist: str) -> list[str]:
    """Query Deezer artist -> recent albums -> album genre tags."""
    if not artist:
        return []
    try:
        search = (_deezer_get('https://api.deezer.com/search/artist', {'q': artist, 'limit': 5}) or {}).get('data') or []
        if not search:
            return []
        wanted_key = canonical_key(artist)
        match = max(
            search,
            key=lambda x: SequenceMatcher(None, wanted_key, canonical_key(x.get('name'))).ratio(),
        )
        if SequenceMatcher(None, wanted_key, canonical_key(match.get('name'))).ratio() < 0.65:
            return []
        albums = (_deezer_get(f"https://api.deezer.com/artist/{match['id']}/albums", {'limit': 3}) or {}).get('data') or []
        genres: list[str] = []
        for album in albums:
            details = _deezer_get(f"https://api.deezer.com/album/{album['id']}") or {}
            genres.extend(
                x.get('name')
                for x in (details.get('genres') or {}).get('data', [])
                if x.get('name')
            )
        return genres
    except Exception:
        return []


def resolve_remote_genre(artist: str, title: str = '') -> tuple[str, str]:
    """Resolve genre lazily across MusicBrainz -> iTunes -> Deezer -> TheAudioDB/Spotify cache (+ Last.fm solo con key propia)."""
    broad: tuple[str, str] | None = None
    providers = [
        ('MusicBrainz', lambda: musicbrainz_genres(artist)),
        ('iTunes', lambda: itunes_genres(artist, title)),
        ('Deezer', lambda: deezer_genres(artist)),
    ]
    for source, loader in providers:
        tags = loader()
        genre = normalize_genre(tags)
        if genre != 'Otros' and genre not in BROAD_FALLBACK_GENRES:
            return genre, source
        if genre in BROAD_FALLBACK_GENRES and broad is None:
            broad = (genre, source)

    # Fallback gratuito 1: TheAudioDB (sin API key requerida)
    try:
        from services.artist_metadata import fetch_theaudiodb_artist, _artist_cache_key
        tdb = fetch_theaudiodb_artist(artist)
        if tdb and tdb.get('tags'):
            tdb_genre = normalize_genre(tdb['tags'])
            if tdb_genre != 'Otros' and tdb_genre not in BROAD_FALLBACK_GENRES:
                return tdb_genre, 'TheAudioDB'
            if tdb_genre in BROAD_FALLBACK_GENRES and broad is None:
                broad = (tdb_genre, 'TheAudioDB')
    except Exception:
        pass

    # Fallback gratuito 2: tags cacheados de Spotify en artist_cache (solo lectura si no está vacío)
    try:
        from services.artist_metadata import _artist_cache_key, _safe_json_list
        from services.database import get_db
        akey = _artist_cache_key(artist)
        if akey:
            c_conn = get_db()
            try:
                c_row = c_conn.execute(
                    "SELECT spotify_tags FROM artist_cache WHERE artist_key = ?",
                    (akey,),
                ).fetchone()
                sp_tags = _safe_json_list(c_row['spotify_tags'] if c_row else [])
                if sp_tags:
                    sp_genre = normalize_genre(sp_tags)
                    if sp_genre != 'Otros' and sp_genre not in BROAD_FALLBACK_GENRES:
                        return sp_genre, 'Spotify'
                    if sp_genre in BROAD_FALLBACK_GENRES and broad is None:
                        broad = (sp_genre, 'Spotify')
            finally:
                c_conn.close()
    except Exception:
        pass

    # Fallback heredado: Last.fm solo si el usuario tiene key propia configurada
    try:
        from services.lastfm import get_lastfm_data, has_explicit_lastfm_api_key
        if has_explicit_lastfm_api_key():
            data = get_lastfm_data('artist.gettoptags', {'artist': artist, 'autocorrect': 1}) or {}
            tags = data.get('toptags', {}).get('tag', [])
            if isinstance(tags, dict):
                tags = [tags]
            tags = sorted(tags, key=lambda t: int(t.get('count', 0) or 0), reverse=True)
            filtered = [(t.get('name'), t.get('count', 0)) for t in tags if int(t.get('count', 0) or 0) >= 10]
            genre = normalize_genre(filtered or tags)
            if genre != 'Otros' and genre not in BROAD_FALLBACK_GENRES:
                return genre, 'Last.fm'
            if genre in BROAD_FALLBACK_GENRES and broad is None:
                broad = (genre, 'Last.fm')

            if title and (broad is None or broad[1] == 'Last.fm'):
                track = get_lastfm_data('track.gettoptags', {'artist': artist, 'track': title, 'autocorrect': 1}) or {}
                t_tags = track.get('toptags', {}).get('tag', [])
                if isinstance(t_tags, dict):
                    t_tags = [t_tags]
                t_tags = sorted(t_tags, key=lambda t: int(t.get('count', 0) or 0), reverse=True)
                t_filtered = [(t.get('name'), t.get('count', 0)) for t in t_tags if int(t.get('count', 0) or 0) >= 10]
                t_genre = normalize_genre(t_filtered or t_tags)
                if t_genre != 'Otros' and t_genre not in BROAD_FALLBACK_GENRES:
                    return t_genre, 'Last.fm'
                if t_genre in BROAD_FALLBACK_GENRES and broad is None:
                    broad = (t_genre, 'Last.fm')
    except Exception:
        pass

    return broad or ('Otros', 'Local')


def lookup_cached_artist_genre(conn, artist: str) -> tuple[str, str] | None:
    """Return cached (genre, source) for an artist if still within TTL."""
    cache_key = canonical_key(artist)
    if not cache_key:
        return None
    try:
        row = conn.execute(
            'SELECT genre, source, updated_at FROM artist_genre_cache WHERE artist_key = ?',
            (cache_key,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    if not row:
        return None
    genre = row['genre'] if isinstance(row, sqlite3.Row) else row[0]
    source = row['source'] if isinstance(row, sqlite3.Row) else row[1]
    updated_at = float((row['updated_at'] if isinstance(row, sqlite3.Row) else row[2]) or 0.0)
    ttl = 7 * 86400 if genre == 'Otros' else 90 * 86400
    if time.time() - updated_at < ttl:
        return genre, source
    return None


def save_cached_artist_genre(conn, artist: str, genre: str, source: str, raw_tags=None) -> None:
    """Persist an artist's resolved genre into artist_genre_cache."""
    cache_key = canonical_key(artist)
    if not cache_key:
        return
    try:
        conn.execute(
            'INSERT OR REPLACE INTO artist_genre_cache '
            '(artist_key, artist_name, genre, source, raw_tags_json, updated_at) '
            'VALUES (?, ?, ?, ?, ?, ?)',
            (cache_key, artist, genre, source, json.dumps(raw_tags or []), time.time()),
        )
    except sqlite3.OperationalError:
        pass


def lookup_db_artist_consensus(conn, artist: str) -> str | None:
    """Return the dominant valid genre already stored in media for this artist."""
    wanted = canonical_key(artist)
    if not wanted or wanted in {'desconocido', 'unknown', 'various artists', 'varios'}:
        return None
    raw_tokens = [tok for tok in re.split(r'\s+', str(artist or '').strip()) if tok]
    ascii_token = next(
        (tok for tok in raw_tokens if len(tok) >= 3 and tok.isascii() and tok.isalnum()),
        None,
    )
    try:
        if ascii_token:
            escaped = ascii_token.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            rows = conn.execute(
                "SELECT artist, genre FROM media WHERE media_type = 'audio' "
                "AND artist IS NOT NULL AND genre IS NOT NULL AND artist LIKE ? ESCAPE '\\'",
                (f'%{escaped}%',),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT artist, genre FROM media WHERE media_type = 'audio' AND artist IS NOT NULL AND genre IS NOT NULL"
            ).fetchall()
    except sqlite3.OperationalError:
        return None
    counts: dict[str, int] = {}
    for row in rows:
        row_artist = row['artist'] if isinstance(row, sqlite3.Row) else row[0]
        row_genre = row['genre'] if isinstance(row, sqlite3.Row) else row[1]
        if canonical_key(row_artist) != wanted:
            continue
        norm = normalize_genre(row_genre)
        if norm != 'Otros':
            counts[norm] = counts.get(norm, 0) + 1
    if not counts:
        return None
    best_genre, best_count = max(counts.items(), key=lambda kv: kv[1])
    return best_genre if best_count >= 1 else None
