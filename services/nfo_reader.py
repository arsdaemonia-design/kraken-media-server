"""
Lector nativo de archivos .nfo y arte local generados por tinyMediaManager / Kodi.
Compatible con macOS y Windows, sin dependencias externas de red.
"""

import hashlib
import os
import re
import xml.etree.ElementTree as ET
from PIL import Image

_SEASON_DIR_RE = re.compile(
    r'^(?:season|temporada|temp|s)\s*0*\d+$',
    re.IGNORECASE,
)

_IMAGE_EXTS = ('.jpg', '.jpeg', '.png', '.webp')

_COUNTRY_ISO_MAP = {
    'mexico': 'MX', 'méxico': 'MX',
    'united states': 'US', 'united states of america': 'US', 'usa': 'US', 'ee.uu.': 'US', 'estados unidos': 'US',
    'japan': 'JP', 'japón': 'JP', 'japon': 'JP',
    'spain': 'ES', 'españa': 'ES',
    'france': 'FR', 'francia': 'FR',
    'united kingdom': 'GB', 'uk': 'GB', 'reino unido': 'GB', 'england': 'GB',
    'germany': 'DE', 'alemania': 'DE',
    'italy': 'IT', 'italia': 'IT',
    'south korea': 'KR', 'korea': 'KR', 'corea del sur': 'KR',
    'canada': 'CA', 'canadá': 'CA',
    'argentina': 'AR',
    'brazil': 'BR', 'brasil': 'BR',
    'colombia': 'CO',
    'chile': 'CL',
    'china': 'CN',
    'hong kong': 'HK',
    'taiwan': 'TW', 'taiwán': 'TW',
    'india': 'IN',
    'russia': 'RU', 'rusia': 'RU',
    'australia': 'AU',
    'ireland': 'IE', 'irlanda': 'IE',
    'sweden': 'SE', 'suecia': 'SE',
    'denmark': 'DK', 'dinamarca': 'DK',
    'norway': 'NO', 'noruega': 'NO',
    'poland': 'PL', 'polonia': 'PL',
    'thailand': 'TH', 'tailandia': 'TH',
    'belgium': 'BE', 'bélgica': 'BE',
    'netherlands': 'NL', 'países bajos': 'NL',
    'switzerland': 'CH', 'suiza': 'CH',
    'austria': 'AT',
    'portugal': 'PT',
    'new zealand': 'NZ', 'nueva zelanda': 'NZ',
}


def _read_xml_tolerant(nfo_path):
    """Lee un archivo XML/.nfo tolerando BOM UTF-8, codificación latin-1 y caracteres sueltos."""
    raw = None
    for enc in ('utf-8-sig', 'utf-8', 'latin-1'):
        try:
            with open(nfo_path, 'r', encoding=enc) as f:
                raw = f.read()
            break
        except (UnicodeDecodeError, OSError):
            continue
    if not raw or '<' not in raw:
        return None
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        try:
            cleaned = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)', '&amp;', raw)
            return ET.fromstring(cleaned)
        except ET.ParseError:
            return None


def _text_of(root, *tags):
    for tag in tags:
        el = root.find(tag)
        if el is not None and el.text:
            val = el.text.strip()
            if val:
                return val
    return ''


def _normalize_country_code(raw_country):
    if not raw_country:
        return ''
    parts = [p.strip() for p in re.split(r'[,;/|]', raw_country) if p.strip()]
    codes = []
    for p in parts[:2]:
        low = p.lower()
        if low in _COUNTRY_ISO_MAP:
            codes.append(_COUNTRY_ISO_MAP[low])
        elif len(p) == 2 and p.isalpha():
            codes.append(p.upper())
        else:
            codes.append(p[:2].upper() if len(p) >= 2 else p.upper())
    return ','.join(dict.fromkeys(codes))


def _find_first_existing(search_dirs, basenames):
    for d in search_dirs:
        if not d or not os.path.isdir(d):
            continue
        for base in basenames:
            for ext in _IMAGE_EXTS:
                cand = os.path.join(d, base + ext)
                if os.path.isfile(cand):
                    return cand
    return None


def _cache_local_artwork(src_path, thumbnails_dir, prefix, key_seed):
    """Convierte/copia una imagen local a JPEG en thumbnails_dir solo si falta o cambió en disco."""
    if not src_path or not os.path.isfile(src_path) or not thumbnails_dir:
        return None
    try:
        os.makedirs(thumbnails_dir, exist_ok=True)
        digest = hashlib.md5(key_seed.encode('utf-8', errors='ignore')).hexdigest()[:16]
        dst_name = f"custom_{prefix}_{digest}.jpg"
        dst_path = os.path.join(thumbnails_dir, dst_name)
        src_mtime = os.path.getmtime(src_path)
        if os.path.isfile(dst_path) and os.path.getmtime(dst_path) >= src_mtime:
            return dst_name

        tmp_path = dst_path + f".tmp.{os.getpid()}"
        with Image.open(src_path) as img:
            if img.mode in ('RGBA', 'LA', 'P'):
                bg = Image.new('RGB', img.size, (10, 14, 22))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                if img.mode in ('RGBA', 'LA'):
                    bg.paste(img, mask=img.split()[-1])
                    img = bg
                else:
                    img = img.convert('RGB')
            elif img.mode != 'RGB':
                img = img.convert('RGB')
            max_dim = (900, 1350) if prefix == 'poster' else (1600, 900)
            img.thumbnail(max_dim, Image.Resampling.LANCZOS)
            img.save(tmp_path, 'JPEG', quality=88, optimize=True)
        os.replace(tmp_path, dst_path)
        return dst_name
    except Exception:
        return None


def parse_video_nfo_and_artwork(video_abs_path, thumbnails_dir=None):
    """
    Lee metadatos de tinyMediaManager/Kodi (.nfo) y arte local (poster.jpg / fanart.jpg)
    junto al archivo de video (o carpeta padre de serie).
    Retorna un diccionario con campos compatibles con la tabla `media`.
    """
    if not video_abs_path:
        return {}

    video_dir = os.path.dirname(os.path.abspath(video_abs_path))
    stem = os.path.splitext(os.path.basename(video_abs_path))[0]
    dir_name = os.path.basename(video_dir)
    parent_dir = os.path.dirname(video_dir) if _SEASON_DIR_RE.match(dir_name) else ''

    search_dirs = [video_dir]
    if parent_dir and os.path.isdir(parent_dir):
        search_dirs.append(parent_dir)

    result = {}

    # 1. Buscar y parsear .nfo (prioridad: <video>.nfo > movie.nfo > tvshow.nfo)
    nfo_path = None
    nfo_candidates = [
        os.path.join(video_dir, f"{stem}.nfo"),
        os.path.join(video_dir, "movie.nfo"),
        os.path.join(video_dir, "tvshow.nfo"),
    ]
    if parent_dir:
        nfo_candidates.append(os.path.join(parent_dir, "tvshow.nfo"))

    for cand in nfo_candidates:
        if os.path.isfile(cand):
            nfo_path = cand
            break

    # Para episodios individuales dentro de carpeta de serie: combinar show .nfo si existe
    show_nfo = None
    if parent_dir and os.path.isfile(os.path.join(parent_dir, "tvshow.nfo")):
        show_nfo = os.path.join(parent_dir, "tvshow.nfo")
    elif os.path.isfile(os.path.join(video_dir, "tvshow.nfo")) and nfo_path != os.path.join(video_dir, "tvshow.nfo"):
        show_nfo = os.path.join(video_dir, "tvshow.nfo")

    def _parse_root(path_item, is_show=False):
        root = _read_xml_tolerant(path_item)
        if root is None:
            return
        if not is_show:
            title_val = _text_of(root, 'title')
            if title_val:
                result.setdefault('tmdb_title', title_val)
            orig_val = _text_of(root, 'originaltitle', 'showtitle')
            if orig_val:
                result.setdefault('tmdb_title_original', orig_val)
        else:
            show_title = _text_of(root, 'title', 'showtitle')
            if show_title:
                result['tmdb_title'] = show_title
            orig_val = _text_of(root, 'originaltitle')
            if orig_val:
                result.setdefault('tmdb_title_original', orig_val)

        year_val = _text_of(root, 'year')
        if not year_val:
            prem = _text_of(root, 'premiered', 'aired', 'releasedate')
            m_y = re.search(r'(19\d{2}|20\d{2})', prem)
            if m_y:
                year_val = m_y.group(1)
        if year_val:
            result.setdefault('tmdb_year', year_val[:4])

        plot_val = _text_of(root, 'plot', 'outline')
        if plot_val:
            result.setdefault('tmdb_overview', plot_val)

        tagline_val = _text_of(root, 'tagline')
        if tagline_val:
            result.setdefault('tmdb_tagline', tagline_val)

        mpaa_val = _text_of(root, 'mpaa', 'certification')
        if mpaa_val:
            from services.video_tagger import normalize_rating
            norm_mpaa = normalize_rating(mpaa_val)
            if norm_mpaa:
                result.setdefault('tmdb_rating', norm_mpaa)

        genres = [g.text.strip() for g in root.findall('genre') if g.text and g.text.strip()]
        if genres:
            result.setdefault('tmdb_genres', ', '.join(dict.fromkeys(genres)))

        countries = [c.text.strip() for c in root.findall('country') if c.text and c.text.strip()]
        if countries:
            iso = _normalize_country_code(', '.join(countries))
            if iso:
                result.setdefault('tmdb_country', iso)

        directors = [d.text.strip() for d in root.findall('director') if d.text and d.text.strip()]
        if directors:
            result.setdefault('tmdb_director', ', '.join(dict.fromkeys(directors[:3])))

        actors = []
        for actor_el in root.findall('actor'):
            name_el = actor_el.find('name')
            if name_el is not None and name_el.text and name_el.text.strip():
                actors.append(name_el.text.strip())
        if actors:
            result.setdefault('tmdb_cast', ', '.join(dict.fromkeys(actors[:8])))

        set_el = root.find('set')
        if set_el is not None:
            set_name = ''
            name_child = set_el.find('name')
            if name_child is not None and name_child.text:
                set_name = name_child.text.strip()
            elif set_el.text:
                set_name = set_el.text.strip()
            if set_name:
                result.setdefault('tmdb_collection_name', set_name)

        rating_val = 0.0
        raw_r = _text_of(root, 'rating')
        if not raw_r:
            for r_el in root.findall('.//ratings/rating'):
                v_el = r_el.find('value')
                if v_el is not None and v_el.text:
                    raw_r = v_el.text.strip()
                    if (r_el.get('name') or '').lower() in ('tmdb', 'imdb', 'default'):
                        break
        try:
            if raw_r:
                rating_val = round(float(raw_r.replace(',', '.')), 1)
        except ValueError:
            rating_val = 0.0
        if rating_val > 0:
            result.setdefault('tmdb_vote_average', rating_val)

        tmdb_raw = _text_of(root, 'tmdbid')
        if not tmdb_raw:
            for uid_el in root.findall('uniqueid'):
                if (uid_el.get('type') or '').lower() == 'tmdb' and uid_el.text:
                    tmdb_raw = uid_el.text.strip()
                    break
        try:
            if tmdb_raw and int(tmdb_raw) > 0:
                result.setdefault('tmdb_id', int(tmdb_raw))
        except ValueError:
            pass

        trailer_val = _text_of(root, 'trailer')
        if trailer_val:
            result.setdefault('tmdb_trailer', trailer_val)

    if show_nfo:
        _parse_root(show_nfo, is_show=True)
    if nfo_path:
        _parse_root(nfo_path, is_show=(os.path.basename(nfo_path).lower() == 'tvshow.nfo'))

    # 2. Detectar póster y backdrop locales (tMM / Kodi)
    if thumbnails_dir:
        poster_src = _find_first_existing(search_dirs, [f"{stem}-poster", "poster", "folder", "cover"])
        if poster_src:
            seed = parent_dir if (parent_dir and os.path.dirname(poster_src) == parent_dir) else os.path.join(video_dir, stem)
            cached_poster = _cache_local_artwork(poster_src, thumbnails_dir, 'poster', seed)
            if cached_poster:
                result['tmdb_poster'] = cached_poster

        backdrop_src = _find_first_existing(search_dirs, [f"{stem}-fanart", "fanart", "backdrop"])
        if backdrop_src:
            seed = parent_dir if (parent_dir and os.path.dirname(backdrop_src) == parent_dir) else os.path.join(video_dir, stem)
            cached_backdrop = _cache_local_artwork(backdrop_src, thumbnails_dir, 'backdrop', seed)
            if cached_backdrop:
                result['tmdb_backdrop'] = cached_backdrop

    return result
