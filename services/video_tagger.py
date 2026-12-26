"""
Auto-tagger para videos usando TMDB API
Busca metadata de películas, series y anime automáticamente
Inspirado en Plex/Radarr/Sonarr
"""

import requests
import os
import re
import threading
import unicodedata
from pathlib import Path
import config

TMDB_API_KEY = "e0e4b911fdae8ee5cd6b64446f416da4"
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"


def get_tmdb_api_key():
    """Retorna la API key activa de TMDB (runtime_config -> env -> default)."""
    cfg_key = str(config.get_runtime_config_value('tmdb_api_key', '') or '').strip()
    if cfg_key:
        return cfg_key
    env_key = str(os.getenv('TMDB_API_KEY', '') or '').strip()
    return env_key or TMDB_API_KEY

# Cache simple para evitar consultas repetidas
_TMDB_CACHE = {}


def search_movie(title, year=None):
    """Busca una película en TMDB"""
    params = {
        'api_key': get_tmdb_api_key(),
        'query': title,
        'language': 'es-MX'
    }
    if year:
        params['year'] = year
    
    try:
        response = requests.get(f"{TMDB_BASE_URL}/search/movie", params=params, timeout=10)
        data = response.json()
        if data.get('results') and len(data['results']) > 0:
            return data['results'][0]
    except Exception as e:
        print(f"Error buscando película: {e}")
    return None


def search_tv_show(title, year=None):
    """Busca una serie de TV en TMDB"""
    params = {
        'api_key': get_tmdb_api_key(),
        'query': title,
        'language': 'es-MX'
    }
    if year:
        params['first_air_date_year'] = year
    
    try:
        response = requests.get(f"{TMDB_BASE_URL}/search/tv", params=params, timeout=10)
        data = response.json()
        if data.get('results') and len(data['results']) > 0:
            return data['results'][0]
    except Exception as e:
        print(f"Error buscando serie: {e}")
    return None


def get_movie_details(movie_id):
    """Obtiene detalles completos de una película incluyendo rating"""
    cache_key = f"movie_{movie_id}"
    if cache_key in _TMDB_CACHE:
        return _TMDB_CACHE[cache_key]

    api_key = get_tmdb_api_key()
    params = {
        'api_key': api_key,
        'language': 'es-MX',
        'append_to_response': 'credits,release_dates,keywords,translations'
    }

    try:
        response = requests.get(f"{TMDB_BASE_URL}/movie/{movie_id}", params=params, timeout=10)
        result = response.json()

        # Si el título o nombre de colección viene en alfabeto no latino (coreano, tailandés, japonés), pedir fallback en-US
        title_es = (result.get('title') or '').strip()
        coll_es = ((result.get('belongs_to_collection') or {}).get('name') or '').strip()
        if (title_es and not re.search(r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]', title_es)) or (coll_es and not re.search(r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]', coll_es)):
            try:
                en_resp = requests.get(f"{TMDB_BASE_URL}/movie/{movie_id}", params={'api_key': api_key, 'language': 'en-US'}, timeout=8)
                if en_resp.ok:
                    en_data = en_resp.json()
                    if title_es and not re.search(r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]', title_es) and en_data.get('title'):
                        result['title'] = en_data['title']
                    en_coll = (en_data.get('belongs_to_collection') or {}).get('name')
                    if coll_es and not re.search(r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]', coll_es) and en_coll and isinstance(result.get('belongs_to_collection'), dict):
                        result['belongs_to_collection']['name'] = en_coll
            except Exception:
                pass
        
        # Extraer rating de certificación
        rating = extract_movie_rating(result)
        result['content_rating'] = rating
        
        _TMDB_CACHE[cache_key] = result
        return result
    except Exception as e:
        print(f"Error obteniendo detalles: {e}")
        return None


def get_tv_details(tv_id):
    """Obtiene detalles completos de una serie incluyendo rating"""
    cache_key = f"tv_{tv_id}"
    if cache_key in _TMDB_CACHE:
        return _TMDB_CACHE[cache_key]

    params = {
        'api_key': get_tmdb_api_key(),
        'language': 'es-MX',
        'append_to_response': 'credits,content_ratings,keywords,translations'
    }

    try:
        response = requests.get(f"{TMDB_BASE_URL}/tv/{tv_id}", params=params, timeout=10)
        result = response.json()
        
        # Extraer rating de certificación
        rating = extract_tv_rating(result)
        result['content_rating'] = rating
        
        _TMDB_CACHE[cache_key] = result
        return result
    except Exception as e:
        print(f"Error obteniendo detalles: {e}")
        return None


def extract_extended_tmdb_fields(details: dict, media_type: str = 'movie') -> dict:
    """Extrae colección, directores, reparto principal, estudio, keywords, score y país de un payload TMDB."""
    if not details or not isinstance(details, dict):
        return {}

    # 1. Colección / Saga (solo películas)
    coll = details.get('belongs_to_collection') or {}
    collection_id = coll.get('id') if isinstance(coll, dict) else None
    collection_name = (coll.get('name') or '').strip() if isinstance(coll, dict) else None
    if collection_name:
        # Limpiar sufijos redundantes como " - Colección", " Collection" o " シリーズ"
        collection_name = re.sub(r'\s*[-–—]?\s*Colecci[oó]n$', '', collection_name, flags=re.IGNORECASE).strip()
        collection_name = re.sub(r'\s+Collection$', '', collection_name, flags=re.IGNORECASE).strip()
        collection_name = re.sub(r'\s*シリーズ$', '', collection_name).strip()
    collection_poster = coll.get('poster_path') if isinstance(coll, dict) else None

    # 2. Directores / Creadores
    credits = details.get('credits') or {}
    crew = credits.get('crew') or []
    directors = [c.get('name', '').strip() for c in crew if c.get('job') in ('Director', 'Series Director') and c.get('name')]
    if media_type == 'tv' or not directors:
        creators = [c.get('name', '').strip() for c in (details.get('created_by') or []) if c.get('name')]
        directors = list(dict.fromkeys(directors + creators))
    directors_str = ', '.join(directors[:3]) if directors else None

    # 3. Actores principales (Top 8)
    cast_raw = credits.get('cast') or []
    cast_names = [c.get('name', '').strip() for c in cast_raw[:8] if c.get('name')]
    cast_str = ', '.join(cast_names) if cast_names else None

    # 4. Estudio / Productora / Cadena (Top 2)
    studios = []
    if media_type == 'tv':
        studios = [n.get('name', '').strip() for n in (details.get('networks') or []) if n.get('name')]
    if not studios:
        studios = [p.get('name', '').strip() for p in (details.get('production_companies') or []) if p.get('name')]
    studio_str = ', '.join(studios[:2]) if studios else None

    # 5. Keywords / Sub-temáticas
    kw_obj = details.get('keywords') or {}
    kw_list = kw_obj.get('keywords') or kw_obj.get('results') or []
    keywords = [k.get('name', '').strip() for k in kw_list[:15] if isinstance(k, dict) and k.get('name')]
    keywords_str = ', '.join(keywords) if keywords else None

    # 6. Calificación y País/Idioma
    vote_avg = round(float(details.get('vote_average') or 0.0), 1)
    countries = details.get('origin_country') or [
        c.get('iso_3166_1') for c in (details.get('production_countries') or []) if c.get('iso_3166_1')
    ]
    country_str = ','.join([str(c) for c in countries[:2] if c]) or (details.get('original_language') or '').upper()
    backdrop_path = details.get('backdrop_path')

    # 7. Títulos (Original, Inglés, Alternativos) y Tagline
    title_original = (details.get('original_title') or details.get('original_name') or '').strip() or None
    title_es = (details.get('title') or details.get('name') or '').strip()
    orig_lang = (details.get('original_language') or '').strip().lower()
    tagline = (details.get('tagline') or '').strip() or None

    title_en = title_original if orig_lang == 'en' else None
    es_variants = []
    translations = (details.get('translations') or {}).get('translations') or []
    for tr in translations:
        if not isinstance(tr, dict):
            continue
        iso639 = (tr.get('iso_639_1') or '').lower()
        iso3166 = (tr.get('iso_3166_1') or '').upper()
        tr_data = tr.get('data') or {}
        tr_title = (tr_data.get('title') or tr_data.get('name') or '').strip()
        if not tr_title:
            continue
        if iso639 == 'en':
            if not title_en or iso3166 == 'US':
                title_en = tr_title
        elif iso639 == 'es' and iso3166 in ('MX', 'ES', ''):
            es_variants.append(tr_title)

    alt_candidates = []
    seen_alt = set()
    for cand in [title_es, title_original, title_en, *es_variants]:
        if cand and cand.lower() not in seen_alt:
            seen_alt.add(cand.lower())
            alt_candidates.append(cand)
    alt_titles_str = ' | '.join(alt_candidates) if alt_candidates else None

    kw_low = (keywords_str or '').lower()
    is_adult_hint = bool(details.get('adult')) or any(
        term in kw_low for term in ('softcore', 'sexploitation', 'pornography', 'unsimulated sex', 'erotica')
    )

    return {
        'tmdb_collection_id': collection_id,
        'tmdb_collection_name': collection_name or None,
        'tmdb_collection_poster': collection_poster,
        'tmdb_director': directors_str,
        'tmdb_cast': cast_str,
        'tmdb_studio': studio_str,
        'tmdb_keywords': keywords_str,
        'tmdb_vote_average': vote_avg,
        'tmdb_country': country_str or None,
        'tmdb_backdrop': backdrop_path,
        'tmdb_title_original': title_original,
        'tmdb_title_en': title_en,
        'tmdb_alt_titles': alt_titles_str,
        'tmdb_tagline': tagline,
        'is_adult_hint': is_adult_hint,
    }


def extract_movie_rating(tmdb_data):
    """Extrae el rating de certificación de película (MX > US > otros)"""
    release_dates = tmdb_data.get('release_dates', {}).get('results', [])
    
    # Buscar certificación MX primero, luego US, luego cualquiera
    for country in ['MX', 'US']:
        for entry in release_dates:
            if entry.get('iso_3166_1') == country:
                for release in entry.get('release_dates', []):
                    cert = release.get('certification')
                    if cert:
                        return normalize_rating(cert)
    
    # Si no encontramos, buscar cualquier certificación
    for entry in release_dates:
        for release in entry.get('release_dates', []):
            cert = release.get('certification')
            if cert:
                return normalize_rating(cert)
    
    return None


def extract_tv_rating(tmdb_data):
    """Extrae el rating de certificación de serie (MX > US > otros)"""
    content_ratings = tmdb_data.get('content_ratings', {}).get('results', [])
    
    # Buscar rating MX primero, luego US, luego cualquiera
    for country in ['MX', 'US']:
        for entry in content_ratings:
            if entry.get('iso_3166_1') == country:
                rating = entry.get('rating')
                if rating:
                    return normalize_rating(rating)
    
    # Si no encontramos, buscar cualquier rating
    for entry in content_ratings:
        rating = entry.get('rating')
        if rating:
            return normalize_rating(rating)
    
    return None


_UNRATED_TOKENS = frozenset({
    'NR', 'NOT RATED', 'UNRATED', 'UR', 'N/A', 'NA', 'NONE', 'UNKNOWN', 'NULL',
    'SIN CLASIFICAR', 'SIN RATING', 'S/C', 'PENDIENTE', 'TBD',
})

_RATING_CANONICAL_MAP = {
    # Todo público -> G
    'AA': 'G', 'A': 'G', 'G': 'G', 'TV-G': 'G', 'TVG': 'G', 'TV-Y': 'G', 'TVY': 'G',
    'ATP': 'G', 'ALL': 'G', 'TODOS': 'G', 'TP': 'G', 'APTA': 'G', '0': 'G', '0+': 'G',
    'U': 'G', 'L': 'G', 'LIVRE': 'G', 'TE': 'G',
    # Guía parental -> PG
    'B': 'PG', 'B-12': 'PG', 'B12': 'PG', 'PG': 'PG', 'TV-PG': 'PG', 'TVPG': 'PG',
    'TV-Y7': 'PG', 'TVY7': 'PG', 'TV-Y7-FV': 'PG', '6': 'PG', '6+': 'PG',
    '7': 'PG', '7+': 'PG', '8': 'PG', '8+': 'PG', '9': 'PG', '9+': 'PG', '10': 'PG', '10+': 'PG',
    # B-15
    'B-15': 'B-15', 'B15': 'B-15', 'B 15': 'B-15',
    # PG-13 / 12-15
    'PG-13': 'PG-13', 'PG13': 'PG-13', 'PG 13': 'PG-13',
    '12': 'PG-13', '12+': 'PG-13', '12A': 'PG-13',
    '13': 'PG-13', '13+': 'PG-13',
    '14': 'PG-13', '14+': 'PG-13', '14A': 'PG-13',
    '15': 'PG-13', '15+': 'PG-13', 'M': 'PG-13', 'MA15+': 'PG-13', 'R15+': 'PG-13',
    # TV-14
    'TV-14': 'TV-14', 'TV14': 'TV-14',
    # 16+
    '16': '16+', '16+': '16+',
    # R
    'C': 'R', 'R': 'R', 'TV-MA': 'R', 'TVMA': 'R', 'MA': 'R',
    # 18+
    '18': '18+', '18+': '18+', 'R18': '18+', 'R18+': '18+', '19': '18+', '19+': '18+', '21': '18+', '21+': '18+',
    # NC-17
    'D': 'NC-17', 'NC-17': 'NC-17', 'NC17': 'NC-17', 'X': 'NC-17', 'XXX': 'NC-17',
    'ADULT': 'NC-17', 'ADULTS ONLY': 'NC-17', 'AO': 'NC-17',
}

_KID_SAFE_RATINGS = frozenset({'G', 'PG'})
_KID_BLOCKED_RATINGS_CANON = frozenset({
    'PG-13', 'B-15', 'TV-14', '16', '16+', 'R', 'TV-MA', 'C', 'D',
    '18', '18+', 'R18+', 'R15+', 'MA15+', 'M', 'MA', 'NC-17', 'X',
})
_KID_DARK_GENRES = frozenset({
    'terror', 'horror', 'thriller', 'suspense', 'suspenso', 'crimen', 'crime',
    'belica', 'war', 'war & politics', 'erotico', 'erotica', 'erotic',
    'adult', 'adultos', 'gore', 'slasher',
})
_KID_DARK_KEYWORDS = (
    'gore', 'slasher', 'serial killer', 'hentai', 'ecchi', 'erotica', 'erotic',
    'softcore', 'sexploitation', 'nudity', 'sexual violence', 'rape', 'torture',
    'cannibal', 'snuff', 'prostitution', 'bdsm', 'porn',
)
_KID_POSITIVE_GENRES = frozenset({'familia', 'family', 'kids', 'infantil', 'ninos', 'children'})
_KID_FOLDER_HINTS = ('infantil', 'ninos', 'kids', 'disney', 'pixar', 'dreamworks', 'junior', 'caricaturas')
_ADULT_PATH_HINTS = ('+18', 'xxx', 'adultos', 'hentai', 'erotico', 'porn')


def _strip_accents_lower(text):
    norm = unicodedata.normalize('NFD', str(text or '').strip().lower())
    return ''.join(ch for ch in norm if unicodedata.category(ch) != 'Mn')


def normalize_rating(rating):
    """Normaliza certificaciones TMDB/.nfo/MPAA/RTC a escala estándar (G, PG, B-15, PG-13, TV-14, 16+, R, 18+, NC-17) o None."""
    if not rating:
        return None

    clean = re.sub(r'\s+', ' ', str(rating).strip()).upper()
    if not clean or clean in _UNRATED_TOKENS:
        return None

    # Extraer token de frases MPAA tipo "Rated PG-13 for strong violence"
    m_rated = re.match(r'^RATED\s+(NC-17|PG-13|TV-Y7(?:-FV)?|TV-PG|TV-14|TV-MA|TV-Y|TV-G|PG|G|R|X)\b', clean)
    if m_rated:
        clean = m_rated.group(1)
    else:
        clean = re.sub(
            r'^(?:MEXICO|MX|USA|US|UK|GB|ES|SPAIN|AR|CL|CO|PE|BR|DE|FR|IT|JP|KR|AU|CA|NL|SE|NO|RU|IN)\s*[:\-/]\s*',
            '',
            clean,
        ).strip()
        clean = re.sub(
            r'^(?:FSK|BBFC|MPAA|RTC|INCAA|ICAA|DJCTQ|KMRB|EIRIN)\s*[:\-]?\s*',
            '',
            clean,
        ).strip()
        clean = re.sub(r'\s*[\(\[].*?[\)\]]', '', clean).strip()
        # Conservar el prefijo de clasificación si viene seguido de descripción
        m_head = re.match(
            r'^(NC-17|PG-13|TV-Y7(?:-FV)?|TV-PG|TV-14|TV-MA|TV-Y|TV-G|B-15|B15|B-12|B12|MA15\+|R15\+|R18\+|\d{1,2}\+?|AA|A|B|C|D|G|PG|R|M|U|L|X|ATP)\b(?:\s+.*)?$',
            clean,
        )
        if m_head:
            clean = m_head.group(1)

    if not clean or clean in _UNRATED_TOKENS:
        return None

    mapped = _RATING_CANONICAL_MAP.get(clean)
    if mapped:
        return mapped

    m_num = re.match(r'^(\d{1,2})\+?$', clean)
    if m_num:
        age = int(m_num.group(1))
        if age <= 5:
            return 'G'
        if age <= 11:
            return 'PG'
        if age <= 15:
            return 'PG-13'
        if age <= 17:
            return '16+'
        return '18+'

    return clean


def is_kid_safe_video(item):
    """Reglas estrictas estilo Netflix Kids para filtrar videos (acepta dict o sqlite3.Row)."""
    if item is None:
        return False

    def _val(key, default=None):
        try:
            return item[key]
        except Exception:
            if hasattr(item, 'get'):
                return item.get(key, default)
            return default

    if bool(_val('is_adult')):
        return False

    path_raw = _strip_accents_lower(_val('rel_path') or _val('path') or '')
    if any(hint in path_raw for hint in _ADULT_PATH_HINTS):
        return False

    raw_rating = str(_val('tmdb_rating') or '').strip()
    raw_up = raw_rating.upper()
    if raw_up and ('UNRATED' in raw_up or 'NOT RATED' in raw_up):
        return False

    norm_rating = normalize_rating(raw_rating)
    if norm_rating:
        if norm_rating in _KID_BLOCKED_RATINGS_CANON or norm_rating not in _KID_SAFE_RATINGS:
            return False

    raw_genres_val = _val('genres')
    genres_parts = []
    if isinstance(raw_genres_val, (list, tuple, set)):
        genres_parts.extend(str(g) for g in raw_genres_val if g)
    for g_field in (_val('tmdb_genres'), _val('genre')):
        if g_field:
            genres_parts.extend(str(g_field).split(','))
    genre_tokens = {_strip_accents_lower(g) for g in genres_parts if str(g).strip()}

    if genre_tokens.intersection(_KID_DARK_GENRES):
        return False

    kw_norm = _strip_accents_lower(_val('tmdb_keywords') or '')
    if kw_norm and any(k in kw_norm for k in _KID_DARK_KEYWORDS):
        return False

    # Señal positiva obligatoria (evita pasar películas/animes sin rating como 8 Mile, 99 Moons o A Kite)
    if genre_tokens.intersection(_KID_POSITIVE_GENRES):
        return True
    if norm_rating in _KID_SAFE_RATINGS:
        return True

    tmdb_id_val = _val('tmdb_id')
    has_tmdb = bool(tmdb_id_val and str(tmdb_id_val).strip() not in ('', '0', 'None', 'none'))
    if not has_tmdb and not genre_tokens and any(hint in path_raw for hint in _KID_FOLDER_HINTS):
        return True

    return False


def download_poster(poster_path, thumbnails_folder, filename_base):
    """Descarga el poster y guarda localmente de forma atómica y segura para macOS/Windows."""
    if not poster_path:
        return None

    tmp_path = None
    try:
        import utils
        poster_url = f"{TMDB_IMAGE_BASE}{poster_path}"
        response = requests.get(poster_url, timeout=15)
        if response.status_code == 200:
            raw_base = utils.sanitize_name(filename_base or "poster")
            safe_name = re.sub(r'[\\/*?:"<>|\'`]+', '', raw_base).strip(' .')
            if not safe_name:
                safe_name = "poster"
            poster_filename = f"{safe_name}.jpg"
            poster_path_local = os.path.join(thumbnails_folder, poster_filename)
            os.makedirs(thumbnails_folder, exist_ok=True)
            tmp_path = f"{poster_path_local}.tmp.{os.getpid()}.{threading.get_ident()}"
            with open(tmp_path, 'wb') as f:
                f.write(response.content)
            os.replace(tmp_path, poster_path_local)
            tmp_path = None

            print(f"✅ Poster descargado: {poster_filename}")
            return poster_filename
    except Exception as e:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        print(f"❌ Error descargando poster: {e}")
    return None


# ============================================================
# FUNCIONES DE EXTRACCIÓN (NUEVAS)
# ============================================================

def extract_tmdb_id_from_path(file_path):
    """
    Busca TMDB ID en CUALQUIER parte de la ruta
    Soporta: (tmdb-123), {tmdb-123}, [tmdb=123], tmdb-123
    """
    path_str = str(file_path).replace('\\', '/')
    
    # Patrones a buscar en orden de prioridad
    patterns = [
        r'\(tmdb[-=_]?(\d+)\)',      # (tmdb-12345) o (tmdb=12345)
        r'\{tmdb[-=_]?(\d+)\}',      # {tmdb-12345}
        r'\[tmdb[-=_]?(\d+)\]',      # [tmdb=12345]
        r'(?i)tmdb[-=_](\d+)',       # tmdb-12345
    ]
    
    for pattern in patterns:
        match = re.search(pattern, path_str)
        if match:
            return int(match.group(1))
    
    return None


def extract_imdb_id_from_path(file_path):
    """Extrae un ID de IMDb (tt1234567) desde cualquier parte de la ruta."""
    match = re.search(r'(?i)\b(tt\d{6,10})\b', str(file_path or ''))
    return match.group(1).lower() if match else None


def find_by_imdb_id(imdb_id, is_series=None):
    """Resuelve una película o serie en TMDB a partir de un ID de IMDb."""
    if not imdb_id:
        return None
    try:
        r = requests.get(
            f"{TMDB_BASE_URL}/find/{imdb_id}",
            params={'api_key': get_tmdb_api_key(), 'external_source': 'imdb_id', 'language': 'es-MX'},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json() or {}
        movie_hits = data.get('movie_results') or []
        tv_hits = data.get('tv_results') or []
        if is_series is True and tv_hits:
            res = get_tv_details(tv_hits[0]['id'])
            if res:
                res['media_type'] = 'tv'
            return res
        if is_series is False and movie_hits:
            res = get_movie_details(movie_hits[0]['id'])
            if res:
                res['media_type'] = 'movie'
            return res
        if movie_hits:
            res = get_movie_details(movie_hits[0]['id'])
            if res:
                res['media_type'] = 'movie'
            return res
        if tv_hits:
            res = get_tv_details(tv_hits[0]['id'])
            if res:
                res['media_type'] = 'tv'
            return res
    except Exception as e:
        print(f"Error buscando IMDb ID {imdb_id} en TMDB: {e}")
    return None


def extract_year_from_path(file_path):
    """
    Extrae el año de la ruta (carpeta o nombre de archivo)
    Busca: (2010) o simplemente 2010
    """
    path_str = str(file_path)
    
    # Buscar año en paréntesis: (2010)
    match = re.search(r'\((\d{4})\)', path_str)
    if match:
        return int(match.group(1))
    
    # Buscar año libre: 2010
    match = re.search(r'\b(19\d{2}|20\d{2})\b', path_str)
    if match:
        return int(match.group(1))
    
    return None


def is_series_pattern(file_path):
    """
    Detecta si la ruta corresponde a una serie.
    Incluye carpetas Temporada/Season, categorías Series/Anime/Dorama y carpetas OVA/Special.
    """
    path_str = str(file_path).replace('\\', '/')
    if re.search(r'(?:^|/)((?:temporadas?|seasons?|temp)\b[\s._-]*\d*|s\d{1,2})(?:/|$)', path_str, re.IGNORECASE):
        return True
    if re.search(r'\b(?:temporada|season)\s*\d*\b', path_str, re.IGNORECASE):
        return True
    if re.search(r'(?:^|/)(?:series|anime|doramas?|k-?dramas?|tv[\s._-]?shows?)(?:/|$)', path_str, re.IGNORECASE):
        return True
    if re.search(r'(?:^|/)(?:ova|oad|ona|specials?|especiales)(?:\s*\d+)?(?:/|$)', path_str, re.IGNORECASE):
        return True
    return False


def is_series_episode(filename):
    """
    Detecta si el nombre del archivo es un episodio.
    Patrones: S01E01, 1x01, Episodio 1, Capítulo 1, Cap 1, Ep 1, 01.mkv, OVA/OAD/Especial.
    """
    filename_only = os.path.splitext(str(filename or ''))[0].strip()
    if not filename_only:
        return False

    episode_patterns = [
        r'S\d{1,2}\s*E\d{1,3}',                     # S01E01, S1E1, S01E100
        r'\b\d{1,2}x\d{1,3}\b',                     # 1x01, 02x03
        r'\bepisodio\s*\d+',                        # Episodio 1
        r'\bcap[ií]tulo\s*\d+',                    # Capítulo 1
        r'\bepisode\s*\d+',                         # Episode 1
        r'\b(?:cap|ep)\.?\s*\d+\b',                 # Cap 1, Ep. 02
        r'\b(?:ova|oad|especial(?:es)?)(?:\s*\d+)?\b',  # OVA, OAD, Especial 1
        r'^0\d{1,2}(?:$|[\s._-].*)',                # 01.mkv, 001.mkv, 01 - Pilot.mkv
        r'^\d{1,2}$',                               # 1.mkv, 12.mp4
        r'^\d{1,2}\s*[-_]\s*.*',                    # 1 - Pilot.mkv, 12_Title.mp4
    ]

    for pattern in episode_patterns:
        if re.search(pattern, filename_only, re.IGNORECASE):
            return True

    return False


def extract_series_name_from_path(file_path):
    """
    Extrae el nombre de la serie desde la estructura de carpetas
    Ignora: Video, Series, Anime, Peliculas, Season, Temporada
    """
    parts = Path(file_path).parts
    
    # Palabras a ignorar (categorías base)
    skip_words = {'video', 'series', 'anime', 'peliculas', 'movies', 'tv', 'documentales'}
    
    # Palabras que indican temporada (para ignorar)
    season_words = {'temporada', 'season', 'temp', 's0', 't0'}
    
    for part in parts:
        part_lower = part.lower()
        
        # Ignorar categorías base
        if part_lower in skip_words:
            continue
        
        # Ignorar carpetas de temporada
        if any(k in part_lower for k in season_words):
            continue
        
        # Ignorar si es solo un número de carpeta (1, 2, 3...)
        if re.match(r'^\d+$', part):
            continue
            
        # Limpiar TMDB ID del nombre
        clean_name = re.sub(r'\{[^}]*\}', '', part)
        clean_name = re.sub(r'\[[^\]]*\]', '', clean_name)
        clean_name = re.sub(r'\([^)]*\)', '', clean_name)  # También quitar paréntesis con año
        clean_name = clean_name.strip()
        
        if clean_name and len(clean_name) > 1:
            return clean_name
    
    return None


def get_series_folder_name(file_path):
    """
    Retorna el nombre EXACTO de la carpeta padre de la serie (con TMDB ID incluido).
    Ej: 'Dragon Ball (tmdb-12609)' → 'Dragon Ball (tmdb-12609)'
    """
    parts = Path(file_path).parts
    
    skip_words = {'video', 'series', 'anime', 'peliculas', 'movies', 'tv', 'documentales'}
    season_words = {'temporada', 'season', 'temp', 's0', 't0'}
    
    for part in parts:
        part_lower = part.lower()
        
        if part_lower in skip_words:
            continue
        
        if any(k in part_lower for k in season_words):
            continue
        
        if re.match(r'^\d+$', part):
            continue
        
        # Retornar nombre EXACTO de la carpeta (sin limpiar)
        if len(part) > 1:
            return part
    
    return None


def clean_title_for_search(title):
    """
    Limpia el título para búsqueda en TMDB
    Conserve el nombre limpio sin tags de calidad, años o IDs
    """
    # Obtener solo el nombre sin extensión
    title = os.path.splitext(title)[0]

    # Quitar etiquetas tmdb-ID e IDs de IMDb (tt1234567)
    title = re.sub(r'(?i)[\(\[\{]\s*tmdb[-=_]?\d+\s*[\)\]\}]', ' ', title)
    title = re.sub(r'(?i)\btmdb[-=_]\d+\b', ' ', title)
    title = re.sub(r'(?i)\btt\d{6,10}\b', ' ', title)

    # Quitar años entre paréntesis/corchetes/llaves (ej. (2013), (2011-2018))
    title = re.sub(r'[\(\[\{]\s*(?:19|20)\d{2}(?:\s*-\s*(?:19|20)?\d{2,4})?\s*[\)\]\}]', ' ', title)

    # Reemplazar puntos y guiones bajos por espacios
    title = title.replace('.', ' ').replace('_', ' ')

    # Quitar tags de calidad y otros unwanted
    trash = [
        '1080p', '720p', '480p', '4k', '2160p',
        'h264', 'h265', 'x264', 'x265', 'hevc',
        'bluray', 'webdl', 'web-dl', 'brrip', 'bdrip',
        'dual', 'latino', 'castellano', 'subtitulado',
        'remastered', 'dvdrip', 'hdrip', 'dvd', 'tv'
    ]

    for t in trash:
        title = re.sub(rf'(?i)\b{t}\b', '', title)

    # Quitar patrones de episodio del final
    title = re.sub(r'(?i)(s\d{1,2}e\d{1,2}|temporada\s*\d+|episode\s*\d+|ep\.?\s*\d+).*$', '', title)

    # Quitar año suelto al final
    title = re.sub(r'\s+(?:19|20)\d{2}\s*$', '', title)

    # Limpiar espacios y guiones múltiples
    title = re.sub(r'\s+-\s+', ' ', title)
    title = re.sub(r'\s+', ' ', title).strip(' -')

    return title


def detect_video_type(file_path):
    """
    Detecta si es película o serie basado en la estructura de carpetas y patrón del archivo.
    Serie: Si la ruta contiene carpeta de temporada/categoría de series o nombre de episodio.
    Movie: Todo lo demás.
    """
    if is_series_pattern(file_path):
        return 'series'
    if is_series_episode(os.path.basename(str(file_path or ''))):
        return 'series'

    return 'movie'


# ============================================================
# FUNCIÓN PRINCIPAL (REESCRITA)
# ============================================================

def auto_tag_video(file_path, video_type=None):
    """
    Auto-tagging folder-based (como Plex/Radarr)
    
    Flujo:
    1. Extraer TMDB ID de la ruta completa
    2. Detectar tipo (movie vs series) por estructura
    3. Si hay ID → consulta directa
    4. Si no hay ID → buscar por nombre
    
    Args:
        file_path: Ruta completa del archivo
        video_type: Forzar tipo ('movie', 'series', 'anime')
    
    Returns:
        dict con metadata o None
    """
    filename = os.path.basename(file_path)
    
    # 1. Extraer TMDB ID de la RUTA COMPLETA
    tmdb_id = extract_tmdb_id_from_path(file_path)
    
    # 2. Detectar tipo por estructura de carpetas
    if video_type is None:
        video_type = detect_video_type(file_path)
    
    is_series = (video_type in ['series', 'anime'])
    
    # 3. Extraer año de la ruta (para películas)
    year = extract_year_from_path(file_path)
    
    # 4. Extraer nombre de serie (si es serie)
    series_name = extract_series_name_from_path(file_path) if is_series else None
    
    result = None
    
    # === PLAN A: ID Directo (TMDB o IMDb, precisión 100%) ===
    if tmdb_id:
        print(f"🎯 ID encontrado en ruta: {tmdb_id} (tipo: {video_type})")
        
        if is_series:
            result = get_tv_details(tmdb_id)
            if result:
                result['media_type'] = 'tv'
        else:
            result = get_movie_details(tmdb_id)
            if result:
                result['media_type'] = 'movie'
    else:
        imdb_id = extract_imdb_id_from_path(file_path)
        if imdb_id:
            print(f"🎯 IMDb ID encontrado en ruta: {imdb_id} (tipo: {video_type})")
            result = find_by_imdb_id(imdb_id, is_series=is_series)
    
    # === PLAN B: Buscar por nombre ===
    if not result:
        if is_series and series_name:
            # Serie sin ID → buscar por nombre de serie
            print(f"🔍 Buscando serie: '{series_name}' (año: {year or 'N/A'})")
            search_result = search_tv_show(series_name, year)
            if not search_result and year:
                search_result = search_tv_show(series_name, None)
            if search_result:
                result = get_tv_details(search_result['id'])
                if result:
                    result['media_type'] = 'tv'
        else:
            # Película sin ID → buscar por nombre de archivo, luego sin año y luego por carpeta padre
            title = clean_title_for_search(filename)
            print(f"🔍 Buscando película: '{title}' (año: {year or 'N/A'})")
            search_result = search_movie(title, year)
            if not search_result and year:
                search_result = search_movie(title, None)
            if not search_result:
                parent_dir = os.path.basename(os.path.dirname(str(file_path)))
                if parent_dir and parent_dir.strip().lower() not in {'peliculas', 'movies', 'video', 'videos', 'cine', 'otros', 'descargas'}:
                    parent_title = clean_title_for_search(parent_dir)
                    if parent_title and parent_title.lower() != title.lower():
                        print(f"🔍 Fallback carpeta película: '{parent_title}' (año: {year or 'N/A'})")
                        search_result = search_movie(parent_title, year) or (search_movie(parent_title, None) if year else None)
            if search_result:
                result = get_movie_details(search_result['id'])
                if result:
                    result['media_type'] = 'movie'
    
    # === PLAN C: Fallback - episode sin ID ===
    if not result and is_series_episode(filename):
        title = clean_title_for_search(filename)
        print(f"🔍 Fallback episodio: '{title}'")
        search_result = search_tv_show(title) or search_movie(title)
        if search_result:
            if 'first_air_date' in search_result:
                result = get_tv_details(search_result['id'])
                if result:
                    result['media_type'] = 'tv'
            else:
                result = get_movie_details(search_result['id'])
                if result:
                    result['media_type'] = 'movie'
    
    # Resultado
    if result:
        print(f"✅ Éxito: {result.get('title') or result.get('name')}")
    else:
        print(f"❌ No encontrado en TMDB: {file_path}")
    
    return result


# ============================================================
# FUNCIÓN LEGACY (para compatibilidad)
# ============================================================

def extract_year_from_filename(filename):
    """Legacy: Extrae año del nombre del archivo"""
    match = re.search(r'\b(19\d{2}|20\d{2})\b', filename)
    if match:
        return int(match.group(1))
    return None


def extract_tmdb_id_from_filename(filename):
    """Legacy: Busca ID solo en el nombre del archivo"""
    match = re.search(r'(?i)tmdb[-=\s]*(\d+)', filename)
    if match:
        return match.group(1)
    return None


# ============================================================
# EXTRACCIÓN DE SUBTÍTULOS EMBEBIDOS (integración subti.py)
# ============================================================

TEXT_SUBTITLE_CODECS = {'subrip', 'srt', 'ass', 'ssa', 'webvtt', 'mov_text', 'text'}


def _clean_sub_lang(val: str) -> str:
    val = (val or "").strip() or "unknown"
    return re.sub(r'[\\/:*?"<>|.\s]+', "_", val)


def extract_embedded_subtitles_for_video(full_video_path: str) -> int:
    """
    Inspecciona las pistas de subtítulos de texto embebidas en `full_video_path`
    y extrae en una sola pasada de FFmpeg los archivos `{stem}.{lang}.{stream_index}.srt`
    que aún no existan en disco.
    Retorna la cantidad de archivos .srt nuevos creados.
    """
    import subprocess
    import json
    import config

    if not full_video_path or not os.path.isfile(full_video_path):
        return 0

    ffprobe_bin = getattr(config, 'FFPROBE_PATH', 'ffprobe') or 'ffprobe'
    ffmpeg_bin = getattr(config, 'FFMPEG_PATH', 'ffmpeg') or 'ffmpeg'
    kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}

    probe_cmd = [
        ffprobe_bin, "-v", "error",
        "-select_streams", "s",
        "-show_entries", "stream=index,codec_name:stream_tags=language",
        "-of", "json",
        full_video_path
    ]
    try:
        res = subprocess.run(probe_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, **kwargs)
        data = json.loads(res.stdout or "{}")
    except Exception as e:
        print(f"[Subti] Error ffprobe en {os.path.basename(full_video_path)}: {e}")
        return 0

    streams = data.get("streams") or []
    if not streams:
        return 0

    video_dir = os.path.dirname(full_video_path)
    video_stem = os.path.splitext(os.path.basename(full_video_path))[0]

    missing_targets = []
    for s in streams:
        codec = (s.get("codec_name") or "").lower()
        if codec not in TEXT_SUBTITLE_CODECS:
            continue
        idx = s.get("index")
        if idx is None:
            continue
        tags = s.get("tags") or {}
        lang = _clean_sub_lang(tags.get("language") or "unknown")
        out_srt = os.path.join(video_dir, f"{video_stem}.{lang}.{idx}.srt")
        if os.path.isfile(out_srt) and os.path.getsize(out_srt) > 0:
            continue
        missing_targets.append((idx, lang, out_srt))

    if not missing_targets:
        return 0

    # Extraer todas las pistas faltantes en una sola pasada de FFmpeg
    cmd = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-i", full_video_path]
    for idx, _lang, out_srt in missing_targets:
        cmd += ["-map", f"0:{idx}", "-c:s", "srt", out_srt]

    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, **kwargs)
    except Exception as e:
        print(f"[Subti] Error extrayendo subtítulos en {os.path.basename(full_video_path)}: {e}")

    created = 0
    for idx, lang, out_srt in missing_targets:
        if os.path.isfile(out_srt):
            if os.path.getsize(out_srt) > 0:
                created += 1
            else:
                try:
                    os.remove(out_srt)
                except OSError:
                    pass
    if created > 0:
        print(f"[Subti] Extraídos {created} subtítulos .srt para {os.path.basename(full_video_path)}")
    return created


_ENRICH_LOCK = threading.Lock()


def enrich_extended_tmdb_metadata_async():
    """
    Enriquece en segundo plano los videos que ya tienen tmdb_id en SQLite
    pero aún no tienen tmdb_director, tmdb_cast, tmdb_collection_name o tmdb_vote_average.
    Agrupa por (tmdb_id, folder_type) para hacer solo 1 petición por serie/película.
    """
    if not _ENRICH_LOCK.acquire(blocking=False):
        return
    try:
        import time
        import config
        from services.database import get_db
        conn = get_db()
        c = conn.cursor()
        c.execute('''
            SELECT DISTINCT tmdb_id, folder_type
            FROM media
            WHERE media_type = 'video'
              AND COALESCE(metadata_locked, 0) = 0
              AND tmdb_id IS NOT NULL AND tmdb_id > 0
              AND (tmdb_poster IS NULL OR tmdb_poster = ''
                   OR tmdb_director IS NULL OR tmdb_director = ''
                   OR tmdb_cast IS NULL OR tmdb_cast = ''
                   OR tmdb_vote_average IS NULL OR tmdb_vote_average = 0
                   OR tmdb_alt_titles IS NULL OR tmdb_alt_titles = '')
        ''')
        rows = c.fetchall()
        conn.close()
        if not rows:
            return

        print(f"[TMDB v5.0.2] Enriqueciendo {len(rows)} títulos únicos en segundo plano (Sagas, Directores, Reparto)...")
        updated_groups = 0
        for idx, row in enumerate(rows, 1):
            tmdb_id_val = row[0]
            f_type = row[1] or 'movie'
            try:
                time.sleep(0.15)
                details = get_tv_details(tmdb_id_val) if f_type in ('series', 'anime', 'tv') else get_movie_details(tmdb_id_val)
                if not details:
                    continue
                ext = extract_extended_tmdb_fields(details, 'tv' if f_type in ('series', 'anime', 'tv') else 'movie')
                poster_file_local = None
                if details.get('poster_path'):
                    poster_target = f"poster_{tmdb_id_val}.jpg"
                    if os.path.isfile(os.path.join(config.THUMBNAILS_FOLDER, poster_target)):
                        poster_file_local = poster_target
                    else:
                        poster_file_local = download_poster(details['poster_path'], config.THUMBNAILS_FOLDER, f"poster_{tmdb_id_val}")
                resolved_title = details.get('title') or details.get('name') or None
                raw_date = details.get('release_date') or details.get('first_air_date') or ''
                resolved_year = int(raw_date[:4]) if str(raw_date)[:4].isdigit() else None

                coll_poster = None
                if ext.get('tmdb_collection_poster') and ext.get('tmdb_collection_id'):
                    coll_file = f"collection_{ext['tmdb_collection_id']}.jpg"
                    if not os.path.exists(os.path.join(config.THUMBNAILS_FOLDER, coll_file)):
                        download_poster(ext['tmdb_collection_poster'], config.THUMBNAILS_FOLDER, f"collection_{ext['tmdb_collection_id']}")
                    coll_poster = coll_file

                wconn = get_db()
                wconn.execute('''
                    UPDATE media SET
                        tmdb_poster = COALESCE(NULLIF(tmdb_poster, ''), ?),
                        tmdb_title = COALESCE(NULLIF(tmdb_title, ''), ?),
                        tmdb_year = COALESCE(tmdb_year, ?),
                        tmdb_collection_id = COALESCE(?, tmdb_collection_id),
                        tmdb_collection_name = COALESCE(?, tmdb_collection_name),
                        tmdb_collection_poster = COALESCE(?, tmdb_collection_poster),
                        tmdb_director = COALESCE(?, tmdb_director),
                        tmdb_cast = COALESCE(?, tmdb_cast),
                        tmdb_studio = COALESCE(?, tmdb_studio),
                        tmdb_keywords = COALESCE(?, tmdb_keywords),
                        tmdb_vote_average = COALESCE(?, tmdb_vote_average),
                        tmdb_country = COALESCE(?, tmdb_country),
                        tmdb_backdrop = COALESCE(?, tmdb_backdrop),
                        tmdb_title_original = COALESCE(?, tmdb_title_original),
                        tmdb_title_en = COALESCE(?, tmdb_title_en),
                        tmdb_alt_titles = COALESCE(?, tmdb_alt_titles),
                        tmdb_tagline = COALESCE(?, tmdb_tagline)
                    WHERE tmdb_id = ? AND media_type = 'video'
                ''', (
                    poster_file_local,
                    resolved_title,
                    resolved_year,
                    ext.get('tmdb_collection_id'),
                    ext.get('tmdb_collection_name'),
                    coll_poster or ext.get('tmdb_collection_poster'),
                    ext.get('tmdb_director'),
                    ext.get('tmdb_cast'),
                    ext.get('tmdb_studio'),
                    ext.get('tmdb_keywords'),
                    ext.get('tmdb_vote_average'),
                    ext.get('tmdb_country'),
                    ext.get('tmdb_backdrop'),
                    ext.get('tmdb_title_original'),
                    ext.get('tmdb_title_en'),
                    ext.get('tmdb_alt_titles'),
                    ext.get('tmdb_tagline'),
                    tmdb_id_val
                ))
                wconn.commit()
                wconn.close()
                updated_groups += 1
                if updated_groups % 15 == 0:
                    try:
                        from routes.api import BIB_CACHE_BY_OWNER
                        BIB_CACHE_BY_OWNER.clear()
                    except Exception:
                        pass
            except Exception as e:
                print(f"[TMDB v5.0.2] Error enriqueciendo tmdb_id={tmdb_id_val}: {e}")

        try:
            from routes.api import BIB_CACHE_BY_OWNER
            BIB_CACHE_BY_OWNER.clear()
        except Exception:
            pass
        print(f"✅ [TMDB v5.0.2] Enriquecimiento completado: {updated_groups}/{len(rows)} títulos actualizados.")
    except Exception as e:
        print(f"[TMDB v5.0.2] Error general en enrich_extended_tmdb_metadata_async: {e}")
    finally:
        _ENRICH_LOCK.release()
