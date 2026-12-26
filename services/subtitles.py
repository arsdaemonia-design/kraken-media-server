import html
import re
import unicodedata


_SRT_TIMING_RE = re.compile(
    r'^\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*'
    r'(\d{1,2}:\d{2}:\d{2}[,.]\d{1,3})(?:\s+.*)?\s*$'
)

_VTT_TIMING_RE = re.compile(
    r'^\s*((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*'
    r'((?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{1,3})(?:\s+(.*))?\s*$'
)

_BR_TAG_RE = re.compile(r'<\s*br\s*/?\s*>', re.IGNORECASE)
_ASS_OVERRIDE_RE = re.compile(r'\{\\[^}]*\}')
_VTT_TIMESTAMP_TAG_RE = re.compile(r'<\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3}>')
_HTML_SUB_TAG_RE = re.compile(
    r'</?(?:font|b|i|u|s|em|strong|span|div|p|c|v|lang|ruby|rt|sub|sup|h[1-6]|a|small|big|center|tt|strike|blink)(?=\s|>|/|\.)[^>]*>',
    re.IGNORECASE,
)

_LANG_ALIAS_TO_ISO = {
    'es': 'spa', 'spa': 'spa', 'esl': 'spa', 'esla': 'spa', 'lat': 'spa', 'la': 'spa',
    'spanish': 'spa', 'espanol': 'spa', 'castellano': 'spa', 'esp': 'spa',
    'en': 'eng', 'eng': 'eng', 'english': 'eng', 'ingles': 'eng',
    'pt': 'por', 'por': 'por', 'pb': 'por', 'pob': 'por', 'portuguese': 'por', 'portugues': 'por',
    'fr': 'fra', 'fra': 'fra', 'fre': 'fra', 'french': 'fra', 'frances': 'fra',
    'de': 'deu', 'deu': 'deu', 'ger': 'deu', 'german': 'deu', 'aleman': 'deu',
    'it': 'ita', 'ita': 'ita', 'italian': 'ita', 'italiano': 'ita',
    'ja': 'jpn', 'jp': 'jpn', 'jpn': 'jpn', 'japanese': 'jpn', 'japones': 'jpn',
    'ko': 'kor', 'kor': 'kor', 'korean': 'kor', 'coreano': 'kor',
    'zh': 'zho', 'chi': 'zho', 'zho': 'zho', 'chinese': 'zho', 'chino': 'zho',
    'ru': 'rus', 'rus': 'rus', 'russian': 'rus', 'ruso': 'rus',
    'ar': 'ara', 'ara': 'ara', 'arabic': 'ara', 'arabe': 'ara',
    'hi': 'hin', 'hin': 'hin', 'hindi': 'hin',
    'nl': 'nld', 'nld': 'nld', 'dut': 'nld', 'dutch': 'nld', 'neerlandes': 'nld', 'holandes': 'nld',
    'pl': 'pol', 'pol': 'pol', 'polish': 'pol', 'polaco': 'pol',
    'sv': 'swe', 'swe': 'swe', 'swedish': 'swe', 'sueco': 'swe',
    'tr': 'tur', 'tur': 'tur', 'turkish': 'tur', 'turco': 'tur',
    'und': 'und',
}

_ISO_TO_DISPLAY = {
    'spa': 'Español',
    'eng': 'Inglés',
    'por': 'Portugués',
    'fra': 'Francés',
    'deu': 'Alemán',
    'ita': 'Italiano',
    'jpn': 'Japonés',
    'kor': 'Coreano',
    'zho': 'Chino',
    'rus': 'Ruso',
    'ara': 'Árabe',
    'hin': 'Hindi',
    'nld': 'Neerlandés',
    'pol': 'Polaco',
    'swe': 'Sueco',
    'tur': 'Turco',
    'und': 'Subtítulo',
}

_URL_OR_DOMAIN_RE = re.compile(
    r'(?:https?://\S+|www\.[^\s\]]+|\b[a-z0-9][a-z0-9.-]*\.(?:com|net|org|tv|io|info|biz|cc|to|me|xyz|ws|co)\b)',
    re.IGNORECASE,
)

_VARIANT_PATTERNS = [
    ('Latino', re.compile(r'(?:latino|latam|es[-_]?(?:419|la|mx)|mexic|latin\s*america|\blat\b|\besla\b)', re.IGNORECASE)),
    ('España', re.compile(r'(?:castellano|espa[ñn]a|es[-_]?es|ib[eé]ric)', re.IGNORECASE)),
    ('Brasil', re.compile(r'(?:brasil|brazil|pt[-_]?br|\bpob\b)', re.IGNORECASE)),
    ('Forzados', re.compile(r'(?:forzad[oa]s?|forced|\bforz\b)', re.IGNORECASE)),
    ('SDH', re.compile(r'(?:\bsdh\b|hearing\s*impaired|sordos|closed\s*captions|\bcc\b)', re.IGNORECASE)),
    ('Comentarios', re.compile(r'(?:commentary|comentarios?)', re.IGNORECASE)),
    ('Carteles', re.compile(r'(?:\bsigns?\b(?:\s*(?:&|and|y|/)\s*songs?)?|carteles|letreros)', re.IGNORECASE)),
]

_SPANISH_CUE_RE = re.compile(
    r'(?:latino|castellano|espa[ñn]a|forzad[oa]s?|complet[oa]s?)',
    re.IGNORECASE,
)


def _strip_accents(value: str) -> str:
    nfkd = unicodedata.normalize('NFKD', value or '')
    return ''.join(ch for ch in nfkd if not unicodedata.combining(ch))


def clean_subtitle_text(text: str) -> str:
    """Limpia etiquetas HTML/WebVTT/ASS y decodifica entidades HTML en texto de subtítulos."""
    if not text:
        return ''
    cleaned = text.replace('\ufeff', '').replace('\x00', '')
    # Primero decodificar entidades (2 pasadas para &amp;lt;i&amp;gt;) y DESPUÉS quitar etiquetas,
    # así las etiquetas escapadas (&lt;i&gt;, &lt;font ...&gt;) también desaparecen.
    cleaned = html.unescape(html.unescape(cleaned)).replace('\u00a0', ' ')
    cleaned = _BR_TAG_RE.sub('\n', cleaned)
    cleaned = _ASS_OVERRIDE_RE.sub('', cleaned)
    cleaned = _VTT_TIMESTAMP_TAG_RE.sub('', cleaned)
    cleaned = _HTML_SUB_TAG_RE.sub('', cleaned)

    out_lines = []
    for line in cleaned.splitlines():
        collapsed = re.sub(r'[ \t]+', ' ', line).strip()
        if collapsed:
            out_lines.append(collapsed)
    return '\n'.join(out_lines)


def normalize_srt(text):
    """Rebuild SRT cues, tolerating blank lines between index, timing and text, and cleaning HTML/ASS tags."""
    lines = (text or '').replace('\ufeff', '').replace('\x00', '').splitlines()
    cues = []
    index = 0

    while index < len(lines):
        match = _SRT_TIMING_RE.match(lines[index])
        if not match:
            index += 1
            continue

        start, end = match.groups()
        index += 1
        cue_text = []
        while index < len(lines) and not _SRT_TIMING_RE.match(lines[index]):
            line = lines[index].strip('\ufeff\x00')
            if line.strip():
                next_line = index + 1
                while next_line < len(lines) and not lines[next_line].strip():
                    next_line += 1
                is_next_cue_index = line.strip().isdigit() and next_line < len(lines) and _SRT_TIMING_RE.match(lines[next_line])
                if not is_next_cue_index:
                    cleaned = clean_subtitle_text(line)
                    if cleaned:
                        cue_text.extend(cleaned.split('\n'))
            index += 1

        if cue_text:
            cues.append((start.replace('.', ','), end.replace('.', ','), cue_text))

    if not cues:
        return text

    return '\r\n\r\n'.join(
        f'{cue_index}\r\n{start} --> {end}\r\n' + '\r\n'.join(cue_text)
        for cue_index, (start, end, cue_text) in enumerate(cues, start=1)
    ) + '\r\n'


def normalize_vtt(text: str) -> str:
    """Clean WebVTT cues (stripping HTML/ASS/timestamp tags and entities) while preserving WEBVTT structure."""
    if not text:
        return text or ''
    lines = text.replace('\ufeff', '').replace('\x00', '').splitlines()
    if not lines:
        return text

    header_lines = []
    index = 0
    if lines[0].lstrip().startswith('WEBVTT'):
        header_lines.append(lines[0].strip())
        index = 1
        while index < len(lines) and lines[index].strip() and not _VTT_TIMING_RE.match(lines[index]):
            header_lines.append(lines[index].strip())
            index += 1
    else:
        header_lines.append('WEBVTT')

    cues = []
    pending_id = None
    while index < len(lines):
        raw_line = lines[index].strip('\ufeff\x00')
        stripped = raw_line.strip()
        if not stripped:
            pending_id = None
            index += 1
            continue

        if stripped.startswith(('NOTE', 'STYLE', 'REGION')) and not _VTT_TIMING_RE.match(raw_line):
            pending_id = None
            index += 1
            while index < len(lines) and lines[index].strip():
                index += 1
            continue

        match = _VTT_TIMING_RE.match(raw_line)
        if not match:
            pending_id = stripped
            index += 1
            continue

        start, end, settings = match.groups()
        timing = f"{start.replace(',', '.')} --> {end.replace(',', '.')}"
        if settings and settings.strip():
            timing = f"{timing} {settings.strip()}"

        cue_id = pending_id
        pending_id = None
        index += 1
        cue_text = []
        while index < len(lines) and lines[index].strip() and not _VTT_TIMING_RE.match(lines[index]):
            cleaned = clean_subtitle_text(lines[index])
            if cleaned:
                cue_text.extend(cleaned.split('\n'))
            index += 1

        if cue_text:
            block = [cue_id] if cue_id else []
            block.append(timing)
            block.extend(cue_text)
            cues.append('\n'.join(block))

    if not cues:
        return '\n'.join(header_lines) + '\n'

    return '\n'.join(header_lines) + '\n\n' + '\n\n'.join(cues) + '\n'


def normalize_subtitle_label(raw_title: str = "", lang_code: str = "", filename: str = "") -> tuple:
    """Unifica código ISO-639-2 y nombre legible eliminando URLs, páginas y tags de uploaders."""
    code_norm = _strip_accents((lang_code or '').strip().lower())
    code_norm = re.sub(r'[^a-z0-9_-]', '', code_norm)
    iso = _LANG_ALIAS_TO_ISO.get(code_norm, 'und')

    base_filename = re.sub(r'\.(?:srt|vtt|ass|ssa|sub)$', '', filename or '', flags=re.IGNORECASE)
    sanitized_title = _URL_OR_DOMAIN_RE.sub(' ', raw_title or '')
    sanitized_filename = _URL_OR_DOMAIN_RE.sub(' ', base_filename)
    combined = f"{sanitized_title} {sanitized_filename}".strip()

    combined = _JUNK_RE.sub(' ', combined)

    if iso == 'und' and combined:
        splitter = r'[._\-\s()\[\]{}|/\\,:;+]+'

        def _tokens(value):
            return [_strip_accents(t.lower()) for t in re.split(splitter, value) if t]

        # 1) Sufijo del archivo (ej. "es.forced"): se aceptan todos los alias.
        for tok in reversed(_tokens(sanitized_filename)):
            mapped = _LANG_ALIAS_TO_ISO.get(tok)
            if mapped and mapped != 'und':
                iso = mapped
                break
        # 2) Título de la pista: se ignoran alias ambiguos (de, it, la, hi...) que son palabras comunes.
        if iso == 'und':
            for tok in reversed(_tokens(sanitized_title)):
                if tok in _AMBIGUOUS_TITLE_ALIASES:
                    continue
                mapped = _LANG_ALIAS_TO_ISO.get(tok)
                if mapped and mapped != 'und':
                    iso = mapped
                    break

    if iso == 'und' and _SPANISH_CUE_RE.search(sanitized_title):
        iso = 'spa'

    lang_label = _ISO_TO_DISPLAY.get(iso, 'Subtítulo')

    variants = []
    for variant_name, pattern in _VARIANT_PATTERNS:
        if pattern.search(combined) and variant_name not in variants:
            variants.append(variant_name)

    # Desambiguar región: no mostrar Brasil si el idioma es Español, ni España/Latino si no aplica
    if iso == 'spa' and 'Brasil' in variants:
        variants.remove('Brasil')
    if iso == 'por' and 'España' in variants:
        variants.remove('España')

    label = f"{lang_label} ({' · '.join(variants)})" if variants else lang_label
    return iso, label


def deduplicate_subtitle_tracks(tracks: list) -> list:
    """Numera pistas con etiqueta idéntica (#1, #2...) manteniendo únicas sin sufijo."""
    if not tracks:
        return tracks
    counts = {}
    for t in tracks:
        title = t.get('title') or 'Subtítulo'
        counts[title] = counts.get(title, 0) + 1

    seen = {}
    for t in tracks:
        title = t.get('title') or 'Subtítulo'
        if counts.get(title, 0) > 1:
            idx = seen.get(title, 0) + 1
            seen[title] = idx
            t['title'] = f"{title} #{idx}"
    return tracks


_JUNK_RE = re.compile(
    r'\b(?:brrip|bdrip|bluray|blu-ray|webrip|web-dl|webdl|hdtv|dvdrip|x264|x265|h264|h265|hevc|aac|ac3|'
    r'1080p|720p|2160p|480p|yify|yts|rarbg|subdivx|opensubtitles|addic7ed|subscene|argenteam|tusubtitulo)\b',
    re.IGNORECASE,
)

# Alias de 1-3 letras que también son palabras comunes en títulos de películas/pistas.
_AMBIGUOUS_TITLE_ALIASES = {'de', 'it', 'la', 'hi', 'pl', 'sv', 'tr', 'nl', 'ar', 'lat', 'esp', 'pb', 'pob'}


def subtitle_suffix(video_base: str, subtitle_name: str) -> str:
    """Devuelve solo lo que va después del nombre base del video (ej. 'Peli (2020).es.forced.srt' -> 'es.forced')."""
    name_no_ext = re.sub(r'\.(?:srt|vtt|ass|ssa|sub)$', '', subtitle_name or '', flags=re.IGNORECASE)
    base = video_base or ''
    if base and name_no_ext.lower().startswith(base.lower()):
        name_no_ext = name_no_ext[len(base):]
    return name_no_ext.strip(' ._-()[]{}')


_STOPWORDS = {
    'spa': set('de la que el en los se del las un por con no una su para es al lo como más pero sus le ya este sí '
               'porque esta entre cuando muy sin sobre también me hasta hay donde quien desde todo nos todos uno les '
               'ni contra otros ese eso ante ellos esto antes algunos qué unos yo otro otra él tanto esa estos mucho '
               'nada muchos cual poco ella estar estas algo nosotros eres soy estoy tengo vamos gracias señor'.split()),
    'eng': set('the and to of in that is it you was for on are with as he be have this but not they at we what your '
               'there do so can just if my an will one all would about know i don\'t it\'s i\'m you\'re thank'.split()),
    'por': set('do da em um para com não uma os no se na por mais as dos como mas foi ao ele das tem seu sua ou ser '
               'quando muito há nos já está eu também só pelo pela até isso ela entre era depois sem mesmo aos ter '
               'seus quem nas esse eles estão você tinha foram essa nem suas meu minha têm numa havia seja qual será '
               'nós tenho lhe obrigado'.split()),
    'fra': set('le les des un une est que qui je tu il elle nous vous ils pas ne pour dans ce sur avec au plus mais '
               'suis sont êtes très être avoir merci monsieur'.split()),
    'ita': set('il lo gli che è un una per non con mi ti ci si sono ho hai ha ma come più questo questa della del dei '
               'grazie signore'.split()),
    'deu': set('der die das und ist nicht ich du er sie es wir ihr ein eine zu den mit von auf für dem sich auch war '
               'wie danke herr'.split()),
}
_WORD_RE = re.compile(r"[a-záéíóúñüçãõàâêôèùìòäöß']+", re.IGNORECASE)


def detect_language_from_text(sample: str) -> str:
    """Detecta idioma (ISO-639-2) por frecuencia de palabras comunes en ~4 KB de diálogo. 'und' si hay poca confianza."""
    text = clean_subtitle_text(sample or '').lower()
    tokens = _WORD_RE.findall(text)
    total = len(tokens)
    if total < 15:
        return 'und'

    scores = {code: 0 for code in _STOPWORDS}
    for tok in tokens:
        for code, words in _STOPWORDS.items():
            if tok in words:
                scores[code] += 1

    if '¿' in text or '¡' in text:
        scores['spa'] += 6
    scores['spa'] += min(text.count('ñ'), 10)
    scores['por'] += min(text.count('ã') + text.count('õ'), 10)
    scores['deu'] += min(text.count('ß'), 6)

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_code, best = ranked[0]
    second = ranked[1][1]
    if best >= max(6, 0.12 * total) and best >= 1.4 * second:
        return best_code
    return 'und'


def read_subtitle_sample(path: str, limit: int = 4096) -> str:
    """Lee como máximo `limit` bytes de un subtítulo y los decodifica (utf-8 → cp1252 → latin-1)."""
    try:
        with open(path, 'rb') as fh:
            raw = fh.read(limit)
    except OSError:
        return ''
    if raw.startswith(b'\xef\xbb\xbf'):
        raw = raw[3:]
    for trim in (0, 1, 2, 3):
        chunk = raw[:len(raw) - trim] if trim else raw
        try:
            return chunk.decode('utf-8')
        except UnicodeDecodeError:
            continue
    try:
        return raw.decode('cp1252')
    except UnicodeDecodeError:
        return raw.decode('latin-1', errors='replace')
