import os
import re
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, TCON
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen import File as MutagenFile
from langdetect import detect, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

# Force consistent results for language detection
DetectorFactory.seed = 0

def detect_language(title, artist, album):
    """
    Inteligencia heurística para adivinar el idioma de una pista.
    Prioriza el TÍTULO sobre artista/álbum porque los nombres de artistas
    suelen tener palabras en inglés sin importar el idioma de la canción.
    """
    # Idiomas romance que se confunden fácilmente entre sí
    ROMANCE_LANGS = {'es', 'pt', 'it', 'ca', 'gl', 'ro'}
    
    def _detect_best(text):
        """Detecta idioma con sesgo hacia español para romances."""
        if not text or len(text.strip()) < 3:
            return None
        try:
            from langdetect import detect_langs
            results = detect_langs(text)
            if not results:
                return None
            top = results[0]
            # Si es romance con baja confianza, preferir español
            if top.lang in ROMANCE_LANGS and top.prob < 0.85:
                return 'es'
            return top.lang
        except LangDetectException:
            return None
    
    # PASO 1: Intentar solo con el título (más confiable)
    if title and len(title.strip()) >= 8:
        result = _detect_best(title)
        if result:
            return result
    
    # PASO 2: Si el título es muy corto, usar título + álbum (sin artista)
    # Los nombres de artistas causan muchos falsos positivos
    fallback_text = f"{title} {album}".strip()
    if fallback_text and len(fallback_text) >= 8:
        result = _detect_best(fallback_text)
        if result:
            return result
    
    # PASO 3: Último recurso, usar todo
    full_text = f"{title} {artist} {album}".strip()
    result = _detect_best(full_text)
    return result or 'unknown'

_PRIMARY_COLLAB_RE = re.compile(
    r'(?:\s*;\s*|\s*,\s*|\s+(?:feat\.?|ft\.?|featuring|with|x)\s+)',
    re.IGNORECASE,
)


def _split_primary_collab(text):
    """Return lead artist when a valid non-empty collaboration separator exists."""
    match = _PRIMARY_COLLAB_RE.search(text)
    if not match:
        return None
    lead = text[:match.start()].strip()
    tail = text[match.end():].strip()
    if lead and tail and lead.casefold() != text.casefold():
        return lead
    return None


def clean_artist_name(artist_raw):
    """Limpia nombres de artistas múltiples y devuelve el principal."""
    full = re.sub(r'\s+', ' ', str(artist_raw or '')).strip()
    if not full:
        return ""
    return _split_primary_collab(full) or full


def extract_artist_candidates(artist_raw):
    """Return full credited name first, then primary collab lead, then ampersand lead."""
    full = re.sub(r'\s+', ' ', str(artist_raw or '')).strip()
    if not full:
        return []
    candidates = [full]
    lead = _split_primary_collab(full)
    if lead:
        candidates.append(lead)
    amp_match = re.search(r'\s+&\s+', full)
    if amp_match:
        amp_lead = full[:amp_match.start()].strip()
        amp_tail = full[amp_match.end():].strip()
        if amp_lead and amp_tail and amp_lead.casefold() != full.casefold():
            candidates.append(amp_lead)
    return list(dict.fromkeys(candidates))

def write_genre_to_file(file_path, genre):
    """
    Escribe el género en el archivo físico (.mp3, .m4a, .flac, etc.)
    Retorna: (success: bool, error_msg: str)
    """
    try:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.mp3':
            try:
                audio = EasyID3(file_path)
                audio['genre'] = genre
                audio.save()
                return (True, "")
            except Exception as e1:
                try:
                    audio = ID3(file_path)
                    audio.add(TCON(encoding=3, text=genre))
                    audio.save()
                    return (True, "")
                except Exception as e2:
                    return (False, f"EasyID3: {e1} | ID3: {e2}")
        elif ext in ['.m4a', '.mp4']:
            try:
                audio = MP4(file_path)
                audio['\xa9gen'] = [genre]
                audio.save()
                return (True, "")
            except Exception as e:
                return (False, f"MP4 error: {e}")
        else:
            try:
                audio = MutagenFile(file_path, easy=True)
                if audio is None:
                    return (False, "Mutagen no puede leer este formato")
                audio['genre'] = genre
                audio.save()
                return (True, "")
            except Exception as e:
                return (False, f"Mutagen error: {e}")
    except Exception as e:
        return (False, f"Error general: {e}")

_AUDIO_CODEC_MAP = {
    'mp3': 'mp3',
    'm4a': 'aac',
    'mp4': 'aac',
    'aac': 'aac',
    'wav': 'pcm',
    'flac': 'flac',
    'ogg': 'vorbis',
    'opus': 'opus',
}


def _read_audio_info_fields(audio_file, ext):
    clean_ext = (ext or '').lower().lstrip('.')
    info = getattr(audio_file, 'info', None) if audio_file else None
    bit_rate = 0
    sample_rate = 0
    audio_channels = 0
    if info is not None:
        try:
            bit_rate = int(getattr(info, 'bitrate', 0) or 0)
        except (TypeError, ValueError):
            bit_rate = 0
        try:
            sample_rate = int(getattr(info, 'sample_rate', 0) or 0)
        except (TypeError, ValueError):
            sample_rate = 0
        try:
            audio_channels = int(getattr(info, 'channels', 0) or 0)
        except (TypeError, ValueError):
            audio_channels = 0
        if bit_rate <= 0 and sample_rate > 0 and audio_channels > 0:
            try:
                bps = int(getattr(info, 'bits_per_sample', 0) or 0)
            except (TypeError, ValueError):
                bps = 0
            if bps > 0:
                bit_rate = int(sample_rate * bps * audio_channels)
    codec = _AUDIO_CODEC_MAP.get(clean_ext, clean_ext or None)
    return {
        'bit_rate': max(0, bit_rate),
        'sample_rate': max(0, sample_rate),
        'audio_channels': max(0, audio_channels),
        'file_format': clean_ext or None,
        'audio_codec': codec,
    }


def extract_audio_tech_info(path):
    """Lee bitrate, sample_rate, canales, formato y codec de un archivo de audio con Mutagen."""
    ext = os.path.splitext(path)[1].lower().lstrip('.')
    try:
        audio_file = MutagenFile(path)
    except Exception:
        audio_file = None
    return _read_audio_info_fields(audio_file, ext)


def obtener_metadata_completa(path, filename):
    nombre_base = os.path.splitext(filename)[0]
    ext = os.path.splitext(filename)[1].lower().lstrip('.')
    meta = {
        'artist': 'Desconocido',
        'title': nombre_base,
        'album': '',
        'genre': 'Otros',
        'duration': 0,
        'bit_rate': 0,
        'audio_channels': 0,
        'audio_codec': _AUDIO_CODEC_MAP.get(ext, ext or None),
        'file_format': ext or None,
    }
    try:
        audio_file = MutagenFile(path)
        if audio_file and hasattr(audio_file.info, 'length'):
            meta['duration'] = int(audio_file.info.length)
        tech = _read_audio_info_fields(audio_file, ext)
        meta['bit_rate'] = tech['bit_rate']
        meta['audio_channels'] = tech['audio_channels']
        meta['audio_codec'] = tech['audio_codec']
        meta['file_format'] = tech['file_format']
        if filename.lower().endswith('.mp3'):
            audio = MP3(path, ID3=EasyID3)
            if 'artist' in audio: meta['artist'] = audio['artist'][0]
            if 'title' in audio: meta['title'] = audio['title'][0]
            if 'album' in audio: meta['album'] = audio['album'][0]
            if 'genre' in audio: meta['genre'] = audio['genre'][0]
        elif filename.lower().endswith(('.m4a', '.mp4')):
            audio = MP4(path)
            if '\xa9ART' in audio: meta['artist'] = audio['\xa9ART'][0]
            if '\xa9nam' in audio: meta['title'] = audio['\xa9nam'][0]
            if '\xa9alb' in audio: meta['album'] = audio['\xa9alb'][0]
            if '\xa9gen' in audio: meta['genre'] = audio['\xa9gen'][0]
        elif audio_file:
            tags = MutagenFile(path, easy=True)
            if tags:
                for field in ('artist', 'title', 'album', 'genre'):
                    values = tags.get(field)
                    if values:
                        meta[field] = values[0]
    except Exception as e:
        print("Error leyendo metadata:", path, e)
        
    # Limpiar cadenas corruptas de Mutagen (si el archivo tiene ID3 tags mal codificados con \ufffd)
    for key in ['artist', 'title', 'album']:
        if meta[key] and '\ufffd' in meta[key]:
            if key == 'artist': meta['artist'] = 'Desconocido'
            elif key == 'title': meta['title'] = nombre_base
            elif key == 'album': meta['album'] = ''

    if meta['artist'] == 'Desconocido' and " - " in nombre_base:
        partes = nombre_base.split(" - ")
        meta['artist'] = partes[0].strip()
        if meta['title'] == nombre_base: meta['title'] = " - ".join(partes[1:]).strip()
    
    basura = [r"\(.*Official.*\)", r"\(.*Video.*\)", r"Official Video", r"Video Oficial", r"\bHD\b", r"\bHQ\b", r"\b4K\b", r"\bft\.", r"\bfeat\.", r"\(.*Letra.*\)"]
    for b in basura: meta['title'] = re.sub(b, "", meta['title'], flags=re.IGNORECASE).strip()
    raw_genre = str(meta.get('genre') or '').strip()
    try:
        from services.genre_engine import is_junk_genre, normalize_genre
        if is_junk_genre(raw_genre):
            meta['genre'] = 'Otros'
        else:
            norm_genre = normalize_genre(raw_genre)
            meta['genre'] = norm_genre if norm_genre != 'Otros' else raw_genre
    except Exception:
        meta['genre'] = raw_genre or 'Otros'
    return meta
