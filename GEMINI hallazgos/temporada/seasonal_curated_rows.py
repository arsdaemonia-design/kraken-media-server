"""
Kraken Media Server — Curador de Películas y Música de Temporada (Muestra)
--------------------------------------------------------------------------
Pensado para vivir como módulo independiente (p. ej. services/seasonal.py)
y exponerse en GET /api/seasonal/rows (Web + Android TV + Roku).
Respeta el filtro de Modo Niños (is_kid_safe_video) existente en Kraken.
"""

from datetime import datetime
import hashlib
import random


SEASON_RULES = {
    "winter": {
        "months": {12, 1},
        "video_title": "Especial de Invierno y Navidad",
        "video_eyebrow": "TEMPORADA INVERNAL",
        "video_keywords": [
            "christmas", "navidad", "santa", "noel", "winter", "invierno",
            "snow", "nieve", "grinch", "elf", "polar", "holiday", "año nuevo",
            "new year", "home alone", "mi pobre angelito", "klaus", "krampus",
        ],
        "video_genres_boost": ["familia", "animación", "fantasía", "comedia"],
        "music_title": "Banda Sonora de Invierno & Navidad",
        "music_keywords": [
            "christmas", "navidad", "xmas", "winter", "invierno", "jingle",
            "silent night", "noche de paz", "santa", "snow", "villancico",
            "holiday", "noel", "feliz navidad",
        ],
        "music_genres_fallback": ["jazz", "acoustic", "lo-fi", "classical", "ambient", "chill"],
    },
    "halloween": {
        "months": {10},
        "video_title": "Maratón de Terror y Suspenso",
        "video_eyebrow": "ESPECIAL OCTUBRE",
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
    "valentine": {
        "months": {2},
        "video_title": "Cine Romántico y Clásicos",
        "video_eyebrow": "FEBRERO",
        "video_keywords": ["romance", "love", "amor", "wedding", "boda", "heart"],
        "video_genres_boost": ["romance", "drama", "comedia"],
        "music_title": "Románticas & Baladas",
        "music_keywords": ["love", "amor", "corazón", "beso", "romance", "ballad"],
        "music_genres_fallback": ["r&b", "soul", "pop", "bolero", "balada", "acoustic"],
    },
}


def get_active_season(now=None, override=None):
    if override and override in SEASON_RULES:
        return override
    month = (now or datetime.now()).month
    for key, rule in SEASON_RULES.items():
        if month in rule["months"]:
            return key
    return None


def _daily_rng(salt=""):
    day_key = datetime.now().strftime("%Y-%m-%d") + ":" + salt
    seed = int(hashlib.sha256(day_key.encode("utf-8")).hexdigest()[:12], 16)
    return random.Random(seed)


def build_seasonal_video_row(videos, season_key=None, limit=18, kid_safe_fn=None):
    """Filtra y puntúa películas/series locales para el estante de temporada."""
    key = get_active_season(override=season_key)
    if not key:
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
            str(v.get("path") or ""),
        ]).lower()
        genres = str(v.get("tmdb_genres") or v.get("genre") or "").lower()

        score = 0
        for kw in rule["video_keywords"]:
            if kw in haystack:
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


def build_seasonal_music_row(tracks, season_key=None, limit=24):
    """Arma un estante musical de temporada con fallback a géneros afines si hay pocos villancicos/temáticos."""
    key = get_active_season(override=season_key)
    if not key:
        return None
    rule = SEASON_RULES[key]
    direct_matches = []
    fallback_matches = []

    for t in tracks:
        haystack = " ".join([
            str(t.get("title") or ""),
            str(t.get("album") or ""),
            str(t.get("artist") or ""),
            str(t.get("path") or ""),
        ]).lower()
        genre = str(t.get("genre") or "").lower()

        if any(kw in haystack for kw in rule["music_keywords"]):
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
