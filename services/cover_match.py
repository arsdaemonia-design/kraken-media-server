"""Busca la portada oficial de una canción (Deezer e iTunes) y solo la acepta si coinciden artista y título."""
import difflib
import re
import time
import unicodedata

import requests

# Otra versión de la canción lleva otra portada: tienen que coincidir en las dos partes
_VERSIONS = {
    'remix': 'remix', 'rmx': 'remix', 'live': 'live', 'vivo': 'live', 'directo': 'live', 'unplugged': 'live',
    'karaoke': 'karaoke', 'instrumental': 'instrumental', 'acoustic': 'acoustic', 'acustico': 'acoustic', 'acustica': 'acoustic',
    'cover': 'cover', 'tribute': 'cover', 'tributo': 'cover', 'demo': 'demo', 'slowed': 'slowed', 'sped': 'sped', 'nightcore': 'sped',
}
_COMPILATION = re.compile(r'\b(hits|best of|lo mejor|exitos|greatest|now that|playlist|vol|various|essential|collection|top \d+|\d+ (songs|canciones))\b')
_itunes_paused_until = 0.0


class SourceUnavailable(Exception):
    """Ninguna de las dos fuentes respondió: no significa que la portada no exista."""


def _plain(text):
    text = unicodedata.normalize('NFKD', str(text or '')).casefold()
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[\W_]+', ' ', text).strip()


def _versions(text):
    return {_VERSIONS[w] for w in _plain(text).split() if w in _VERSIONS}


def _core(title):
    """Título sin «feat.», paréntesis ni coletillas de edición."""
    whole = title
    title = re.sub(r'[\(\[\{].*?[\)\]\}]', ' ', str(title or ''))
    title = re.sub(r'\b(feat|ft|featuring)\b\.?.*$', ' ', title, flags=re.IGNORECASE)
    title = re.sub(r'\s[-–]\s.*\b(remaster(ed)?|version|versión|edit|mix|remix|live|en vivo|mono|stereo|official|audio|video)\b.*$', ' ', title, flags=re.IGNORECASE)
    return _plain(title) or _plain(whole)


def _artists(name):
    parts = re.split(r'\s*(?:[,;/&+]|\bfeat\b\.?|\bft\b\.?|\bfeaturing\b|\bwith\b|\bcon\b|\band\b|\by\b|\bx\b|\bvs\b\.?)\s*', str(name or ''), flags=re.IGNORECASE)
    return {_plain(p) for p in [name, *parts] if _plain(p)}


def _same_title(a, b):
    if not a or not b:
        return False
    return a == b or (min(len(a), len(b)) >= 6 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.92)


def split_title(artist, title):
    """«Artista - Canción» dentro del título: devuelve las dos partes."""
    artist, title = str(artist or '').strip(), str(title or '').strip()
    if _plain(artist) in {'desconocido', 'unknown', 'unknown artist', 'varios', 'various artists'}:
        artist = ''
    if ' - ' in title:
        left, right = title.split(' - ', 1)
        if right.strip() and (not artist or _artists(left) & _artists(artist)):
            return artist or left.strip(), right.strip()
    return artist, title


def score(wanted, found):
    """Puntos de un resultado, o None si no es la misma canción. Ambos: artist, title, album, duration."""
    if not _same_title(_core(wanted['title']), _core(found['title'])):
        return None
    if not _artists(wanted['artist']) & _artists(found['artist']):
        return None
    if _versions(wanted['title']) != _versions(found['title']) or _versions(found['artist']) - _versions(wanted['artist']):
        return None
    points, album = 0, _core(found.get('album'))
    if album and album == _core(wanted.get('album')):
        points += 4
    if _COMPILATION.search(_plain(found.get('album'))) or {'karaoke', 'cover'} & _versions(found.get('album')):
        points -= 3
    a, b = float(wanted.get('duration') or 0), float(found.get('duration') or 0)
    if a and b:
        points += 2 if abs(a - b) <= 4 else (-2 if abs(a - b) > 25 else 0)
    return points


def _deezer(query):
    for attempt in range(2):
        data = requests.get('https://api.deezer.com/search', params={'q': query, 'limit': 15}, timeout=8).json() or {}
        if (data.get('error') or {}).get('code') == 4 and not attempt:  # demasiadas consultas seguidas
            time.sleep(5)
            continue
        break
    if data.get('error'):
        raise requests.RequestException('Deezer no respondió')
    for it in data.get('data') or []:
        album = it.get('album') or {}
        url = album.get('cover_xl') or album.get('cover_big')
        if url:
            yield {'title': it.get('title'), 'artist': (it.get('artist') or {}).get('name'), 'album': album.get('title'),
                   'duration': it.get('duration'), 'url': url, 'preview': album.get('cover_medium') or url, 'source': 'Deezer'}


def _itunes(query):
    global _itunes_paused_until
    if time.time() < _itunes_paused_until:
        raise requests.RequestException('iTunes en pausa')
    res = requests.get('https://itunes.apple.com/search', params={'media': 'music', 'entity': 'song', 'limit': 15, 'term': query}, timeout=8)
    if res.status_code != 200:
        _itunes_paused_until = time.time() + 60  # limita las consultas por minuto
        raise requests.RequestException('iTunes no respondió')
    for it in (res.json() or {}).get('results') or []:
        art = str(it.get('artworkUrl100') or '')
        if art:
            size = lambda n: re.sub(r'/\d+x\d+bb\.', f'/{n}x{n}bb.', art)
            yield {'title': it.get('trackName'), 'artist': it.get('artistName'), 'album': it.get('collectionName'),
                   'duration': (it.get('trackTimeMillis') or 0) / 1000, 'url': size(1200), 'preview': size(300), 'source': 'iTunes'}


def find_official(artist, title, album='', duration=0):
    """Mejor portada oficial de la canción, o None. Lanza SourceUnavailable si no hubo con quién consultar."""
    artist, title = split_title(artist, title)
    if not artist or not _core(title):
        return None
    wanted = {'artist': artist, 'title': title, 'album': album, 'duration': duration}
    main_artist = re.split(r'\s*[,;/&]\s*', artist)[0]
    extra = ' '.join(sorted(_versions(title)))
    query = f'{main_artist} {_core(title)} {extra}'.strip()
    answered = False
    for source in (_deezer, _itunes):
        try:
            found = [(score(wanted, c), -i, c) for i, c in enumerate(source(query))]
            answered = True
        except (requests.RequestException, ValueError):
            continue
        found = [f for f in found if f[0] is not None]
        if found:
            return max(found, key=lambda f: f[:2])[2]
    if not answered:
        raise SourceUnavailable('No se pudo consultar Deezer ni iTunes')
    return None
