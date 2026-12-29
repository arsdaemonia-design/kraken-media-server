"""
Kraken Media Server — Curador de Películas y Música de Temporada (services/seasonal.py)
Regla 86/14: 86% del año OLED puro; activa ventanas cortas por fecha o override manual.
Respeta el filtro de Modo Niños (is_kid_safe_video) existente en Kraken.
"""

from datetime import datetime
from functools import lru_cache
import hashlib
import random
import re
import unicodedata


# Ventanas cortas 86/14 alineadas con assets/js/seasonal.js
SEASON_WINDOWS = (
    ("spring",    3,  20, 26),
    ("summer",    6,  20, 28),
    ("autumn",    9,  22, 28),
    ("halloween", 10, 24, 31),
    ("muertos",   11, 1,  3),
    ("winter",    12, 12, 28),
)


SEASON_RULES = {
    "winter": {
        "video_title": "Especial de Invierno y Navidad",
        "video_eyebrow": "TEMPORADA INVERNAL",
        "video_keywords": [
            "christmas", "navidad", "santa claus", "santa clause", "noel", "winter", "invierno",
            "snow", "nieve", "grinch", "elf", "polar", "holiday", "año nuevo",
            "new year", "home alone", "mi pobre angelito", "klaus", "krampus",
        ],
        "video_genres_boost": ["familia", "animación", "fantasía", "comedia"],
        "music_title": "Banda Sonora de Invierno & Navidad",
        "music_keywords": [
            "christmas", "navidad", "xmas", "winter", "invierno", "jingle",
            "silent night", "noche de paz", "santa claus", "santa baby", "santa tell me",
            "snow", "let it snow", "villancico", "holidays", "noel",
        ],
        "music_genres_fallback": ["jazz", "acoustic", "lo-fi", "classical", "ambient", "chill"],
    },
    "halloween": {
        "video_title": "Maratón de Terror y Suspenso",
        "video_eyebrow": "ESPECIAL HALLOWEEN",
        "video_keywords": [
            "halloween", "horror", "terror", "vampire", "vampiro", "zombie",
            "ghost", "fantasma", "witch", "bruja", "slasher", "occult",
            "haunted", "exorcist", "monster", "monstruo", "dracula",
        ],
        "video_genres_boost": ["terror", "horror", "suspense", "misterio", "thriller"],
        "music_title": "Noche Oscura & Synthwave",
        "music_keywords": [
            "halloween", "monster", "ghost", "thriller", "spooky", "witch",
            "dark", "nightmare", "vampire", "gothic",
        ],
        "music_genres_fallback": ["synthwave", "darkwave", "gothic", "metal", "soundtrack"],
    },
    "muertos": {
        "video_title": "Día de Muertos & Tradición",
        "video_eyebrow": "1–3 DE NOVIEMBRE",
        "video_keywords": [
            "coco", "muertos", "cempasuchil", "book of life", "libro de la vida",
            "macario", "catrina", "leyenda", "xolo", "almas", "altar", "ofrenda",
            "ghost", "spirit", "espiritu", "espíritu", "calavera",
        ],
        "video_genres_boost": ["animación", "familia", "fantasía", "misterio"],
        "music_title": "Recuerdos, Rancheras & Raíz",
        "music_keywords": [
            "muertos", "llorona", "recuerdame", "recuérdame", "calavera",
            "catrina", "mariachi", "cempasuchil", "ofrenda",
        ],
        "music_genres_fallback": ["ranchera", "mariachi", "bolero", "folk", "regional", "acoustic"],
    },
    "spring": {
        "video_title": "Cine Luminoso de Primavera",
        "video_eyebrow": "EQUINOCCIO DE PRIMAVERA",
        "video_keywords": [
            "spring", "primavera", "blossom", "sakura", "flower", "flor",
            "garden", "jardín", "adventure", "aventura", "nature", "naturaleza",
        ],
        "video_genres_boost": ["aventura", "animación", "comedia", "familia", "romance"],
        "music_title": "Vibra Fresca de Primavera",
        "music_keywords": [
            "spring", "primavera", "sun", "sol", "bloom", "flower", "flor", "morning",
        ],
        "music_genres_fallback": ["indie", "pop", "folk", "bossa", "acoustic", "funk"],
    },
    "summer": {
        "video_title": "Aventuras y Bloque de Verano",
        "video_eyebrow": "SOLSTICIO DE VERANO",
        "video_keywords": [
            "summer", "verano", "beach", "playa", "ocean", "océano", "island",
            "isla", "surf", "road trip", "vacation", "vacaciones", "sun", "tiburón",
        ],
        "video_genres_boost": ["acción", "aventura", "comedia", "animación"],
        "music_title": "Sol, Carretera & Verano",
        "music_keywords": [
            "summer", "verano", "sun", "beach", "playa", "ocean", "heat", "island", "tropical",
        ],
        "music_genres_fallback": ["dance", "pop", "reggae", "latin", "funk", "electronic"],
    },
    "autumn": {
        "video_title": "Tardes de Otoño & Misterio",
        "video_eyebrow": "EQUINOCCIO DE OTOÑO",
        "video_keywords": [
            "autumn", "otoño", "fall", "leaf", "hoja", "forest", "bosque",
            "mystery", "misterio", "rain", "lluvia", "school", "academia",
        ],
        "video_genres_boost": ["misterio", "drama", "fantasía", "suspense"],
        "music_title": "Acústico & Café de Otoño",
        "music_keywords": [
            "autumn", "otoño", "november", "september", "rain", "lluvia", "coffee",
        ],
        "music_genres_fallback": ["folk", "indie", "jazz", "acoustic", "lo-fi", "soul"],
    },
    "valentine": {
        "video_title": "Cine Romántico y Clásicos",
        "video_eyebrow": "ESPECIAL ROMANCE",
        "video_keywords": ["romance", "love", "amor", "wedding", "boda", "heart"],
        "video_genres_boost": ["romance", "drama", "comedia"],
        "music_title": "Románticas & Baladas",
        "music_keywords": ["love", "amor", "corazón", "beso", "romance", "ballad"],
        "music_genres_fallback": ["r&b", "soul", "pop", "bolero", "balada", "acoustic"],
    },
}


def get_active_season(now=None, override=None):
    """Resuelve la temporada activa por defecto todo el año (o 'off' / estación manual)."""
    if override is not None:
        ov = str(override).strip().lower()
        if ov == "off":
            return None
        if ov and ov != "auto":
            return ov if ov in SEASON_RULES else None
    dt = now or datetime.now()
    m = dt.month
    d = dt.day
    if m == 10 and 20 <= d <= 31:
        return "halloween"
    if m == 11 and 1 <= d <= 3:
        return "muertos"
    if m == 12 or m <= 2:
        return "winter"
    if 3 <= m <= 5:
        return "spring"
    if 6 <= m <= 8:
        return "summer"
    return "autumn"


def _plain(text):
    text = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


@lru_cache(maxsize=None)
def _word_patterns(keywords):
    """Palabras completas (con plural): "sol" no debe encontrar "solo" ni "rain" encontrar "train"."""
    return tuple(re.compile(rf"(?<![a-z0-9]){re.escape(_plain(kw))}(?:e?s)?(?![a-z0-9])") for kw in keywords)


def _daily_rng(salt=""):
    day_key = datetime.now().strftime("%Y-%m-%d") + ":" + salt
    seed = int(hashlib.sha256(day_key.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def build_seasonal_video_row(videos, season_key=None, limit=18, kid_safe_fn=None, now=None):
    """Filtra y puntúa películas/series locales para el estante de temporada."""
    key = get_active_season(now=now, override=season_key)
    if not key or key not in SEASON_RULES:
        return None
    rule = SEASON_RULES[key]
    scored = []

    for v in videos:
        if kid_safe_fn and not kid_safe_fn(v):
            continue
        haystack = " ".join([
            str(v.get("title") or ""),
            str(v.get("tmdb_title") or ""),
            str(v.get("tmdb_keywords") or ""),
            str(v.get("tmdb_overview") or ""),
            str(v.get("path") or v.get("rel_path") or ""),
        ])
        haystack = _plain(haystack)
        genres = str(v.get("tmdb_genres") or v.get("genre") or "").lower()

        score = 0
        for word in _word_patterns(tuple(rule["video_keywords"])):
            if word.search(haystack):
                score += 5
        if score > 0:
            for g in rule["video_genres_boost"]:
                if g in genres:
                    score += 1
            scored.append((score, v))

    if not scored:
        return None

    rng = _daily_rng(f"video:{key}")
    rng.shuffle(scored)
    scored.sort(key=lambda pair: pair[0], reverse=True)

    return {
        "season": key,
        "eyebrow": rule["video_eyebrow"],
        "title": rule["video_title"],
        "items": [item for _, item in scored[:limit]],
    }


def build_seasonal_music_row(tracks, season_key=None, limit=24, now=None):
    """Arma un estante musical de temporada con fallback a géneros afines."""
    key = get_active_season(now=now, override=season_key)
    if not key or key not in SEASON_RULES:
        return None
    rule = SEASON_RULES[key]
    direct_matches = []
    fallback_matches = []

    for t in tracks:
        # Sin artista ni ruta: "Cartel de Santa" o "Snow Patrol" no son música de temporada
        haystack = _plain(" ".join(str(t.get(k) or "") for k in ("title", "album", "genre")))
        genre = str(t.get("genre") or "").lower()

        if any(word.search(haystack) for word in _word_patterns(tuple(rule["music_keywords"]))):
            direct_matches.append(t)
        elif any(g in genre for g in rule["music_genres_fallback"]):
            fallback_matches.append(t)

    rng = _daily_rng(f"music:{key}")
    rng.shuffle(direct_matches)
    rng.shuffle(fallback_matches)

    combined = direct_matches[:limit]
    if len(combined) < limit:
        combined.extend(fallback_matches[: (limit - len(combined))])

    if not combined:
        return None

    return {
        "season": key,
        "title": rule["music_title"],
        "direct_count": len(direct_matches),
        "items": combined,
    }
