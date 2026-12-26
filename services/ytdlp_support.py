"""Ajustes de yt-dlp para que una descarga aguante cortes de red y nunca guarde un archivo incompleto."""
import re

import state

# Desde código, yt-dlp no reintenta nada y salta en silencio los trozos que fallan:
# los 10 reintentos solo vienen de serie en el programa de terminal.
RETRIES = 10

_FRIENDLY_ERRORS = (
    (r'not a bot|confirm you.re not', 'YouTube está limitando las descargas desde esta red. Espera un rato y actualiza los motores en el Descargador.'),
    (r'HTTP Error 429|too many requests', 'El sitio pide una pausa por demasiadas descargas. Espera unos minutos e inténtalo otra vez.'),
    (r'confirm your age|age.restricted|inappropriate for some users', 'El video tiene restricción de edad y el sitio exige iniciar sesión.'),
    (r'private video', 'El video es privado.'),
    (r'members.only|join this channel', 'El video es solo para miembros del canal.'),
    (r'not available in your country|geo.?restrict|blocked it in your country', 'El video no está disponible en tu país.'),
    (r'copyright', 'El video se retiró por derechos de autor.'),
    (r'video unavailable|has been removed|no longer available|does not exist|HTTP Error 404', 'El video ya no está disponible.'),
    (r'unsupported url', 'Ese enlace no es compatible.'),
    (r'requested format is not available|only images are available|signature|nsig|challenge', 'No se encontró un formato descargable. Actualiza los motores en el Descargador e inténtalo otra vez.'),
    (r'no space left|errno 28', 'El disco de la biblioteca está lleno.'),
    (r'HTTP Error 403', 'El sitio rechazó la descarga. Si se repite, actualiza los motores en el Descargador.'),
    (r'getaddrinfo|name or service|nodename nor servname|network is unreachable|failed to resolve', 'Sin conexión a internet.'),
    (r'HTTP Error 5\d\d|timed? ?out|connection (?:reset|aborted|refused)|remote end closed|bytes read|fragment', 'La conexión se cortó y no se pudo completar la descarga.'),
)

_TRANSIENT = re.compile(
    r'HTTP Error (?:403|408|5\d\d)|timed? ?out|connection (?:reset|aborted|refused)|remote end closed|bytes read|fragment|incomplete',
    re.IGNORECASE,
)


def friendly_error(message):
    """Explicación en español de los fallos habituales, o '' si no se reconoce."""
    for pattern, text in _FRIENDLY_ERRORS:
        if re.search(pattern, message or '', re.IGNORECASE):
            return text
    return ''


def is_transient(error):
    """Fallos que suelen pasar al volver a pedir el video: los enlaces de descarga caducan."""
    return bool(_TRANSIENT.search(str(error or '')))


class DownloadLogger:
    """Avisa si los motores ya no resuelven la protección del sitio: aún descarga, pero con menos calidad o más lento."""

    def debug(self, message):
        pass

    info = debug

    def warning(self, message):
        if 'challenge solving failed' in str(message):
            state.progress_status['engines_outdated'] = True
        print(f'[yt-dlp] {str(message)[:300]}')

    error = warning


def _retry_wait(n):
    if state.stop_download:
        raise RuntimeError('Stop')
    return min(2 ** n, 10)


def resilient_options():
    return {
        'retries': RETRIES,
        'fragment_retries': RETRIES,
        'file_access_retries': 5,
        'extractor_retries': 3,
        'skip_unavailable_fragments': False,
        'socket_timeout': 30,
        'retry_sleep_functions': {'http': _retry_wait, 'fragment': _retry_wait},
    }


_STEP_LABELS = {
    'Merger': 'Uniendo video y audio...',
    'ExtractAudio': 'Convirtiendo el audio...',
    'VideoRemuxer': 'Preparando el video...',
}


def postprocessor_hook(d):
    label = _STEP_LABELS.get(d.get('postprocessor'))
    if label and d.get('status') == 'started':
        state.progress_status['details'] = label
