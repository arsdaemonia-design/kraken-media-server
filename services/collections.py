"""Colecciones de cine para las TVs: países, directores, sagas, temas y épocas, a partir de los datos TMDB de la biblioteca."""
import re

COUNTRY_NAMES = {
    'US': 'Estados Unidos', 'MX': 'México', 'JP': 'Japón', 'KR': 'Corea del Sur', 'FR': 'Francia', 'GB': 'Reino Unido',
    'ES': 'España', 'IT': 'Italia', 'DE': 'Alemania', 'CA': 'Canadá', 'AR': 'Argentina', 'BR': 'Brasil', 'CL': 'Chile',
    'CO': 'Colombia', 'PE': 'Perú', 'VE': 'Venezuela', 'UY': 'Uruguay', 'CU': 'Cuba', 'AU': 'Australia', 'NZ': 'Nueva Zelanda',
    'CN': 'China', 'HK': 'Hong Kong', 'TW': 'Taiwán', 'IN': 'India', 'SE': 'Suecia', 'DK': 'Dinamarca', 'NO': 'Noruega',
    'FI': 'Finlandia', 'IS': 'Islandia', 'PL': 'Polonia', 'RU': 'Rusia', 'IR': 'Irán', 'BE': 'Bélgica', 'NL': 'Países Bajos',
    'LU': 'Luxemburgo', 'AT': 'Austria', 'CH': 'Suiza', 'IE': 'Irlanda', 'TH': 'Tailandia', 'ID': 'Indonesia', 'TR': 'Turquía',
    'GR': 'Grecia', 'CZ': 'Rep. Checa', 'HU': 'Hungría', 'RO': 'Rumanía', 'UA': 'Ucrania', 'PT': 'Portugal', 'ZA': 'Sudáfrica',
    'IL': 'Israel', 'PH': 'Filipinas', 'VN': 'Vietnam', 'EG': 'Egipto', 'NG': 'Nigeria',
    'DO': 'República Dominicana', 'EC': 'Ecuador', 'BO': 'Bolivia', 'PY': 'Paraguay', 'CR': 'Costa Rica', 'GT': 'Guatemala',
    'BG': 'Bulgaria', 'EE': 'Estonia', 'LT': 'Lituania', 'LV': 'Letonia',
}

DECADES = (
    ('2020', 'Años 2020', 2020, 2029), ('2010', 'Años 2010', 2010, 2019), ('2000', 'Años 2000', 2000, 2009),
    ('1990', 'Años 90', 1990, 1999), ('1980', 'Años 80', 1980, 1989), ('1970', 'Años 70', 1970, 1979),
    ('classic', 'Clásicos', 1888, 1969),
)


# Se añaden a los temas de Cine Mixes. La web tiene la misma lista en assets/js/video-collections.js.
EXTRA_THEMES = (
    ('true_story', 'Basadas en hechos reales', '', ('based on true story', 'true story', 'biography', 'biopic', 'hechos reales', 'historia real')),
    ('heroes', 'Superhéroes', '', ('superhero', 'super power', 'based on comic', 'superheroe', 'superpoderes')),
    ('war', 'Cine bélico', '', ('world war ii', 'world war i', 'vietnam war', 'war', 'soldier', 'guerra mundial', 'soldado')),
    ('revenge', 'Venganza', '', ('revenge', 'vengeance', 'vigilante', 'venganza')),
    ('coming_of_age', 'Crecer y descubrirse', '', ('coming of age', 'teenager', 'high school', 'adolescente', 'adolescencia')),
    ('road', 'Viajes y carretera', '', ('road trip', 'road movie', 'journey', 'hitchhiker', 'carretera')),
    ('prison', 'Cárceles y fugas', '', ('prison', 'prison escape', 'jail', 'prisoner', 'carcel', 'prision')),
    ('music', 'Música y escenarios', '', ('musician', 'rock band', 'singer', 'musical', 'concert', 'cantante', 'banda de rock')),
    ('sports', 'Deporte y superación', '', ('sports', 'boxing', 'boxer', 'football', 'basketball', 'baseball', 'boxeo', 'boxeador', 'futbol')),
    ('christmas', 'Navidad', '', ('christmas', 'santa claus', 'navidad')),
)


def word_matcher(terms):
    """Palabras completas (con plural): «robo» no debe encontrar «robot»."""
    return re.compile(r'(?<![a-z0-9])(?:' + '|'.join(re.escape(t) for t in terms) + r')(?:e?s)?(?![a-z0-9])').search


def _split(value):
    seen = []
    for part in str(value or '').split(','):
        part = part.strip()
        if part and part not in seen:
            seen.append(part)
    return seen


def _group(pool, key):
    out = {}
    for item in pool:
        for value in key(item):
            out.setdefault(value, []).append(item)
    return out


def _by_size(groups, minimum, limit):
    found = [(k, v) for k, v in groups.items() if len(v) >= minimum]
    return sorted(found, key=lambda kv: (-len(kv[1]), str(kv[0])))[:limit]


def build(pool, themes):
    """[(id, título, [colección…])]. Cada colección lleva sus títulos en `items`, de mejor a peor nota."""
    pool = sorted(pool, key=lambda i: -i['_rating'])

    countries = [
        {'id': f'country:{code}', 'title': COUNTRY_NAMES[code], 'kind': 'country', 'items': items,
         'flag': f'/assets/flags/{code}.png'}
        for code, items in _by_size(_group(pool, lambda i: [c for c in _split(str(i.get('tmdb_country') or '').upper()) if c in COUNTRY_NAMES]), 2, 30)
    ]
    directors = [
        {'id': f'dir:{name}', 'title': name, 'kind': 'director', 'items': items}
        for name, items in _by_size(_group(pool, lambda i: _split(i.get('tmdb_director'))), 2, 20)
    ]
    sagas = []
    for sid, items in _by_size(_group(pool, lambda i: [i['tmdb_collection_id']] if i.get('tmdb_collection_id') else []), 2, 30):
        name = next((i.get('tmdb_collection_name') for i in items if i.get('tmdb_collection_name')), None)
        if name:
            # Una saga se ve en orden de estreno.
            sagas.append({'id': f'saga:{sid}', 'title': name, 'kind': 'saga', 'items': sorted(items, key=lambda i: i['_year'] or 9999),
                          'poster': next((i.get('tmdb_collection_poster') for i in items if i.get('tmdb_collection_poster')), None)})
    theme_list = []
    for tid, label, _icon, words in tuple(themes) + EXTRA_THEMES:
        found = word_matcher(words)
        items = [i for i in pool if found(i['_blob'])]
        if len(items) >= 2:
            theme_list.append({'id': f'theme:{tid}', 'title': label, 'kind': 'theme', 'items': items})
    theme_list.sort(key=lambda c: -len(c['items']))
    gems = [i for i in pool if i['_rating'] >= 7.5 and i['_any_unwatched']]
    if len(gems) >= 3:
        theme_list.insert(0, {'id': 'curated:gems', 'title': 'Joyas sin ver', 'kind': 'theme', 'items': gems})
    short = [i for i in pool if not i['_is_series'] and 0 < i['_dur_min'] <= 95]
    if len(short) >= 3:
        theme_list.insert(1, {'id': 'curated:short', 'title': 'De menos de 95 minutos', 'kind': 'theme', 'items': short})
    decades = []
    for did, label, first, last in DECADES:
        items = [i for i in pool if first <= i['_year'] <= last]
        if len(items) >= 3:
            decades.append({'id': f'decade:{did}', 'title': label, 'kind': 'decade', 'items': items})

    groups = [('countries', 'Cine del mundo', countries), ('directors', 'Directores', directors), ('sagas', 'Sagas', sagas),
              ('themes', 'Para ver según el tema', theme_list), ('decades', 'Por época', decades)]
    return [g for g in groups if g[2]]


def pick_art(collections):
    """Asigna a cada colección un título de portada sin repetirlo en la misma fila mientras haya otro."""
    used = set()
    for col in collections:
        with_art = [i for i in col['items'] if i.get('tmdb_backdrop') or i.get('tmdb_poster')] or col['items']
        cover = next((i for i in with_art if i['id'] not in used), with_art[0])
        used.add(cover['id'])
        col['cover'] = cover
