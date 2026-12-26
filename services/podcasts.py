"""
Motor de Podcasts (RSS + Directorio público Apple Podcasts / iTunes).
100% local usando librería estándar (xml.etree.ElementTree) + requests, sin API keys ni VPS.
"""

import hashlib
import html
from itertools import zip_longest
import re
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
import requests

_RSS_CACHE = {}
_RSS_CACHE_LOCK = threading.Lock()
_RSS_CACHE_TTL_SEC = 900  # 15 minutos
_SEARCH_CACHE = {}
_SEARCH_CACHE_LOCK = threading.Lock()
_SEARCH_CACHE_TTL_SEC = 1800  # 30 minutos (evita rate limits de iTunes)
_CHARTS_CACHE = {}
_CHARTS_CACHE_LOCK = threading.Lock()
_CHARTS_CACHE_TTL_SEC = 3600  # 60 minutos para Top Charts de Apple Podcasts
_MAX_RSS_BYTES = 5 * 1024 * 1024

_ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
_CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"

PODCAST_DISCOVERY_PRESETS = {
    "top_mx": {"label": "🔥 Top México", "term": "podcast mexico", "country": "MX", "genre_id": "", "chart_genres": [""]},
    "terror": {"label": "👻 Terror y Misterio", "term": "paranormal leyendas misterio", "country": "MX", "genre_id": "", "chart_genres": ["1483", "1488"]},
    "comedia": {"label": "😂 Comedia", "term": "comedia standup", "country": "MX", "genre_id": "1303", "chart_genres": ["1303"]},
    "historia": {"label": "🏛️ Historia y Cultura", "term": "historia documental", "country": "MX", "genre_id": "1487", "chart_genres": ["1487", "1324"]},
    "ciencia_tech": {"label": "💻 Ciencia y Tech", "term": "tecnologia ciencia", "country": "MX", "genre_id": "1318", "chart_genres": ["1318", "1533"]},
    "cine_cultura": {"label": "🎬 Cine y Reseñas", "term": "cine peliculas series", "country": "MX", "genre_id": "1309", "chart_genres": ["1309"]},
}


def _strip_html(raw_html):
    if not raw_html:
        return ""
    txt = html.unescape(str(raw_html))
    txt = re.sub(r"<\s*br\s*/?\s*>", "\n", txt, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def _parse_duration_sec(raw_dur):
    """Convierte itunes:duration ('1:15:30', '42:10' o '2530') a segundos enteros."""
    if not raw_dur:
        return 0
    s = str(raw_dur).strip()
    if s.isdigit():
        return max(0, int(s))
    parts = [p.strip() for p in s.split(":") if p.strip().isdigit()]
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return 0


def _first_text(el, *tags):
    if el is None:
        return ""
    for tag in tags:
        child = el.find(tag)
        if child is not None and child.text:
            val = child.text.strip()
            if val:
                return val
    return ""


def _itunes_image(el):
    if el is None:
        return ""
    img_el = el.find(f"{{{_ITUNES_NS}}}image")
    if img_el is not None:
        href = (img_el.get("href") or img_el.text or "").strip()
        if href:
            return href
    img_std = el.find("image")
    if img_std is not None:
        url_el = img_std.find("url")
        if url_el is not None and url_el.text and url_el.text.strip():
            return url_el.text.strip()
    return ""


def fetch_apple_top_podcasts(genre_ids=None, country="MX", limit=25):
    """Lee Apple Podcasts RSS Top Charts públicos (más escuchados) y resuelve sus RSS feedUrl en lote."""
    cc = re.sub(r"[^a-z]", "", (country or "MX").strip().lower())[:2] or "mx"
    raw_gids = list(genre_ids) if genre_ids is not None else [""]
    gids = [str(g or "").strip() for g in raw_gids] or [""]
    norm_limit = max(1, min(50, int(limit or 25)))

    cache_key = (cc, tuple(gids), norm_limit)
    now = time.time()
    with _CHARTS_CACHE_LOCK:
        cached = _CHARTS_CACHE.get(cache_key)
        if cached and (now - cached["ts"]) < _CHARTS_CACHE_TTL_SEC:
            return [dict(item) for item in cached["data"]]

    per_genre_limit = min(50, max(15, norm_limit))
    headers = {"User-Agent": "KrakenMediaServer/5.0"}
    per_genre_entries = []
    for gid in gids:
        url = (
            f"https://itunes.apple.com/{cc}/rss/toppodcasts/limit={per_genre_limit}/genre={gid}/json"
            if gid
            else f"https://itunes.apple.com/{cc}/rss/toppodcasts/limit={per_genre_limit}/json"
        )
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            payload = resp.json() if resp.content else {}
            feed_obj = payload.get("feed") or {}
            raw_entries = feed_obj.get("entry") or []
            if isinstance(raw_entries, dict):
                raw_entries = [raw_entries]
        except Exception:
            raw_entries = []

        parsed_list = []
        for idx, entry in enumerate(raw_entries, start=1):
            if not isinstance(entry, dict):
                continue
            im_id = str((entry.get("id") or {}).get("attributes", {}).get("im:id") or "").strip()
            if not im_id:
                continue
            imgs = entry.get("im:image") or []
            if isinstance(imgs, dict):
                imgs = [imgs]
            art_url = ""
            if imgs:
                art_url = str((imgs[-1] or {}).get("label") or "").strip()
            parsed_list.append({
                "im_id": im_id,
                "chart_rank": idx,
                "title": str((entry.get("im:name") or {}).get("label") or "").strip(),
                "author": str((entry.get("im:artist") or {}).get("label") or "").strip(),
                "summary": _strip_html((entry.get("summary") or {}).get("label") or "")[:320],
                "artwork_url": art_url,
                "category": str((entry.get("category") or {}).get("attributes", {}).get("label") or "").strip(),
            })
        per_genre_entries.append(parsed_list)

    interleaved = []
    seen_ids = set()
    for row_tuple in zip_longest(*per_genre_entries):
        for entry in row_tuple:
            if not entry:
                continue
            im_id = entry["im_id"]
            if im_id in seen_ids:
                continue
            seen_ids.add(im_id)
            interleaved.append(entry)

    if not interleaved:
        return []

    lookup_map = {}
    all_ids = [e["im_id"] for e in interleaved[:50]]
    for start in range(0, len(all_ids), 25):
        chunk = all_ids[start:start + 25]
        try:
            lresp = requests.get(
                "https://itunes.apple.com/lookup",
                params={"id": ",".join(chunk), "country": cc.upper(), "entity": "podcast"},
                headers=headers,
                timeout=10,
            )
            lresp.raise_for_status()
            ljson = lresp.json() if lresp.content else {}
            for item in ljson.get("results") or []:
                cid = str(item.get("collectionId") or item.get("trackId") or "").strip()
                if cid:
                    lookup_map[cid] = item
        except Exception:
            continue

    results = []
    seen_feeds = set()
    for entry in interleaved:
        l_item = lookup_map.get(entry["im_id"]) or {}
        feed_url = str(l_item.get("feedUrl") or "").strip()
        if not feed_url:
            continue
        feed_key = feed_url.lower().rstrip("/")
        if feed_key in seen_feeds:
            continue
        seen_feeds.add(feed_key)
        results.append({
            "rank": len(results) + 1,
            "chart_rank": entry["chart_rank"],
            "title": str(l_item.get("collectionName") or l_item.get("trackName") or entry["title"] or "Podcast").strip(),
            "author": str(l_item.get("artistName") or entry["author"] or "").strip(),
            "feed_url": feed_url,
            "artwork_url": str(l_item.get("artworkUrl600") or l_item.get("artworkUrl100") or entry["artwork_url"] or "").strip(),
            "category": str(l_item.get("primaryGenreName") or entry["category"] or "").strip(),
            "track_count": int(l_item.get("trackCount") or 0),
            "summary": entry["summary"],
            "is_top_chart": True,
        })
        if len(results) >= norm_limit:
            break

    with _CHARTS_CACHE_LOCK:
        if len(_CHARTS_CACHE) > 80:
            _CHARTS_CACHE.clear()
        _CHARTS_CACHE[cache_key] = {"ts": now, "data": [dict(x) for x in results]}
    return results


def search_itunes_podcasts(query="", preset="", limit=24, country="MX"):
    """Consulta el directorio público gratuito de Apple Podcasts / iTunes con caché TTL de 30 min."""
    q_clean = str(query or "").strip()
    preset_key = str(preset or "").strip().lower()
    preset_cfg = PODCAST_DISCOVERY_PRESETS.get(preset_key)
    if not q_clean and preset_cfg:
        q_clean = preset_cfg["term"]
        country = preset_cfg.get("country") or country
    if not q_clean:
        q_clean = PODCAST_DISCOVERY_PRESETS["top_mx"]["term"]

    norm_country = (country or "MX").upper()
    norm_limit = max(1, min(50, int(limit or 24)))
    genre_id = (preset_cfg.get("genre_id") or "") if (preset_cfg and not query) else ""
    cache_key = (q_clean.lower(), norm_country, genre_id, norm_limit)
    now = time.time()
    with _SEARCH_CACHE_LOCK:
        cached = _SEARCH_CACHE.get(cache_key)
        if cached and (now - cached["ts"]) < _SEARCH_CACHE_TTL_SEC:
            return cached["data"]

    params = {
        "media": "podcast",
        "entity": "podcast",
        "country": norm_country,
        "limit": norm_limit,
        "term": q_clean,
    }
    if genre_id:
        params["genreId"] = genre_id

    resp = requests.get(
        "https://itunes.apple.com/search",
        params=params,
        headers={"User-Agent": "KrakenMediaServer/5.0"},
        timeout=10,
    )
    resp.raise_for_status()
    payload = resp.json() if resp.content else {}
    results = []
    seen_feeds = set()
    for item in payload.get("results") or []:
        feed_url = str(item.get("feedUrl") or "").strip()
        if not feed_url:
            continue
        feed_key = feed_url.lower().rstrip("/")
        if feed_key in seen_feeds:
            continue
        seen_feeds.add(feed_key)
        results.append({
            "title": str(item.get("collectionName") or item.get("trackName") or "Podcast").strip(),
            "author": str(item.get("artistName") or "").strip(),
            "feed_url": feed_url,
            "artwork_url": str(item.get("artworkUrl600") or item.get("artworkUrl100") or "").strip(),
            "category": str(item.get("primaryGenreName") or "").strip(),
            "track_count": int(item.get("trackCount") or 0),
        })
    with _SEARCH_CACHE_LOCK:
        if len(_SEARCH_CACHE) > 200:
            _SEARCH_CACHE.clear()
        _SEARCH_CACHE[cache_key] = {"ts": now, "data": results}
    return results


def discover_podcasts(query="", preset="", limit=36, country="MX"):
    """Combina Apple Top Charts (recomendados por popularidad) con el catálogo completo."""
    q_clean = str(query or "").strip()
    preset_key = str(preset or "").strip().lower()
    preset_cfg = PODCAST_DISCOVERY_PRESETS.get(preset_key)
    norm_limit = max(1, min(60, int(limit or 36)))
    norm_country = (country or (preset_cfg.get("country") if preset_cfg else "MX") or "MX").upper()

    if q_clean:
        items = search_itunes_podcasts(query=q_clean, limit=norm_limit, country=norm_country)
        recommended = []
        if len(items) >= 6:
            recommended = sorted(
                items,
                key=lambda x: (1 if int(x.get("track_count") or 0) >= 5 else 0, int(x.get("track_count") or 0)),
                reverse=True,
            )[:4]
        return {"recommended": recommended, "items": items}

    if preset_cfg:
        chart_genres = preset_cfg.get("chart_genres") or [""]
        chart_items = []
        search_items = []
        try:
            chart_items = fetch_apple_top_podcasts(genre_ids=chart_genres, country=norm_country, limit=25)
        except Exception:
            chart_items = []
        try:
            search_items = search_itunes_podcasts(
                query=preset_cfg["term"], preset=preset_key, limit=24, country=norm_country
            )
        except Exception:
            search_items = []

        merged = []
        seen_feeds = set()
        for src in (chart_items, search_items):
            for it in src:
                furl = str(it.get("feed_url") or "").strip()
                if not furl:
                    continue
                fkey = furl.lower().rstrip("/")
                if fkey in seen_feeds:
                    continue
                seen_feeds.add(fkey)
                merged.append(dict(it))
                if len(merged) >= norm_limit:
                    break
            if len(merged) >= norm_limit:
                break

        recommended = [dict(x) for x in (chart_items[:6] if chart_items else merged[:6])]
        return {"recommended": recommended, "items": merged}

    # Sin query ni preset -> Top México general
    chart_items = fetch_apple_top_podcasts(genre_ids=[""], country=norm_country, limit=norm_limit)
    return {"recommended": [dict(x) for x in chart_items[:6]], "items": chart_items}


def _sanitize_xml_text(xml_str):
    """Limpia BOM, caracteres de control XML inválidos y ampersands sin escapar."""
    cleaned = re.sub(r"^\ufeff", "", xml_str.strip())
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", cleaned)
    cleaned = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", cleaned)
    return cleaned


def parse_rss_xml(xml_text, feed_url):
    """Parsea XML RSS 2.0 + namespace itunes y devuelve {feed, episodes}."""
    if isinstance(xml_text, (bytes, bytearray)):
        try:
            xml_str = bytes(xml_text).decode("utf-8-sig")
        except UnicodeDecodeError:
            xml_str = bytes(xml_text).decode("latin-1", errors="ignore")
    else:
        xml_str = str(xml_text or "")
    cleaned = _sanitize_xml_text(xml_str)
    root = ET.fromstring(cleaned)
    channel = root.find("channel")
    if channel is None:
        raise ValueError("El RSS no contiene un canal válido (<channel>)")

    feed_title = _first_text(channel, "title") or "Podcast"
    feed_author = _first_text(channel, f"{{{_ITUNES_NS}}}author", "managingEditor", "author")
    feed_desc = _strip_html(_first_text(channel, "description", f"{{{_ITUNES_NS}}}summary"))
    feed_art = _itunes_image(channel)

    cat_names = []
    for cat_el in channel.findall(f"{{{_ITUNES_NS}}}category"):
        t = (cat_el.get("text") or "").strip()
        if t:
            cat_names.append(t)
    feed_cat = ", ".join(dict.fromkeys(cat_names[:2]))

    episodes = []
    for idx, item in enumerate(channel.findall("item")[:120]):
        enc = item.find("enclosure")
        audio_url = (enc.get("url") or "").strip() if enc is not None else ""
        enc_type = (enc.get("type") or "").lower() if enc is not None else ""
        if not audio_url:
            continue
        if enc_type and enc_type.startswith("video/"):
            # Admitir si también sirve como stream multimedia estándar solo si es mp4/m4a; omitir torrents/etc.
            if not any(audio_url.lower().split("?", 1)[0].endswith(ext) for ext in (".mp3", ".m4a", ".ogg", ".opus", ".aac", ".mp4")):
                continue

        ep_title = _first_text(item, "title") or f"Episodio {idx + 1}"
        guid_raw = _first_text(item, "guid") or audio_url
        uid_src = f"{feed_url}|{guid_raw}"
        episode_uid = hashlib.sha256(uid_src.encode("utf-8", errors="ignore")).hexdigest()[:32]

        ep_desc = _strip_html(
            _first_text(item, f"{{{_CONTENT_NS}}}encoded", "description", f"{{{_ITUNES_NS}}}summary")
        )
        ep_dur = _parse_duration_sec(_first_text(item, f"{{{_ITUNES_NS}}}duration"))
        ep_pub = _first_text(item, "pubDate")
        ep_art = _itunes_image(item) or feed_art

        episodes.append({
            "episode_uid": episode_uid,
            "title": ep_title,
            "description": ep_desc[:600],
            "audio_url": audio_url,
            "artwork_url": ep_art,
            "duration_seconds": ep_dur,
            "pub_date": ep_pub,
            "feed_url": feed_url,
            "feed_title": feed_title,
            "author": feed_author,
        })

    return {
        "feed": {
            "feed_url": feed_url,
            "title": feed_title,
            "author": feed_author,
            "description": feed_desc[:800],
            "artwork_url": feed_art,
            "category": feed_cat,
        },
        "episodes": episodes,
    }


def fetch_and_parse_rss(feed_url, url_validator_fn, force=False):
    """Descarga con protección SSRF + límite 5MB y cachea el feed RSS por 15 minutos."""
    clean_url = str(feed_url or "").strip()
    if not clean_url or not url_validator_fn(clean_url):
        raise ValueError("URL de feed RSS inválida o no permitida")

    now = time.time()
    prev_cached = None
    with _RSS_CACHE_LOCK:
        prev_cached = _RSS_CACHE.get(clean_url)
        if not force and prev_cached and (now - prev_cached["ts"]) < _RSS_CACHE_TTL_SEC:
            return prev_cached["data"]

    cur_url = clean_url
    resp = None
    headers = {"User-Agent": "KrakenMediaServer/5.0 (+PodcastRSS)"}
    if prev_cached and not force:
        if prev_cached.get("etag"):
            headers["If-None-Match"] = prev_cached["etag"]
        if prev_cached.get("last_modified"):
            headers["If-Modified-Since"] = prev_cached["last_modified"]
    for _hop in range(4):
        if not url_validator_fn(cur_url):
            raise ValueError("Redirección RSS no permitida")
        resp = requests.get(cur_url, headers=headers, stream=True, timeout=12, allow_redirects=False)
        if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("Location"):
            cur_url = urllib.parse.urljoin(cur_url, resp.headers.get("Location"))
            resp.close()
            resp = None
            continue
        break

    if resp is not None and resp.status_code == 304 and prev_cached:
        resp.close()
        with _RSS_CACHE_LOCK:
            prev_cached["ts"] = now
        return prev_cached["data"]

    if resp is None or resp.status_code >= 400:
        if resp is not None:
            resp.close()
        raise RuntimeError("No se pudo descargar el feed RSS")

    etag = (resp.headers.get("ETag") or "").strip()
    last_mod = (resp.headers.get("Last-Modified") or "").strip()
    buf = bytearray()
    try:
        for chunk in resp.iter_content(chunk_size=65536):
            if not chunk:
                continue
            buf.extend(chunk)
            if len(buf) > _MAX_RSS_BYTES:
                raise ValueError("Feed RSS demasiado grande")
    finally:
        resp.close()

    parsed = parse_rss_xml(bytes(buf), clean_url)
    with _RSS_CACHE_LOCK:
        if len(_RSS_CACHE) > 200:
            _RSS_CACHE.clear()
        _RSS_CACHE[clean_url] = {
            "ts": now,
            "data": parsed,
            "etag": etag,
            "last_modified": last_mod,
        }
    return parsed
