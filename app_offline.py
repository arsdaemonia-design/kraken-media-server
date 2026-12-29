import os
import threading
import sys
import traceback
import tempfile
import webbrowser
import shutil
import time

try:
    import webview
    PYWEBVIEW_AVAILABLE = True
except ImportError:
    PYWEBVIEW_AVAILABLE = False

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
from flask import send_file, render_template_string

# Nuevos imports modulares
import config
from app import app
from services import library, database
from services.offline_template import (
    APP_VERSION, OFFLINE_VERSION, OFFLINE_LIMIT, GITHUB_REPO,
    inject_offline_template as _inject_template,
)
from state import cleanup_inactive_users, cleanup_old_hls_sessions
from utils import serve_waitress, check_ffmpeg, resolve_port
import alexa_handlers
from flask import make_response

# Nota: El blueprint hls_bp ya está registrado en app.py al importar


def offline_index():
    template_path = os.path.join(config.BASE_DIR, 'templates', 'index.html')
    with open(template_path, 'r', encoding='utf-8') as f:
        html = f.read()

    # Inicializar MY_EMAIL vacío por defecto hasta que auth.js verifique sesión válida
    html = html.replace('<head>', '<head>\n<script>window.MY_EMAIL = window.MY_EMAIL || "";</script>', 1)

    html = _inject_template(html)
    response = make_response(html)
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# Overrides the media index to serve the offline-injected template
app.view_functions['media.index'] = offline_index

@app.route('/sw.js')
def service_worker():
    sw_path = os.path.join(config.BASE_DIR, 'sw.js')
    response = send_file(sw_path, mimetype='application/javascript')
    response.headers['Cache-Control'] = 'no-cache'
    return response


def _open_browser_soon(url: str, delay_seconds: float = 1.2):
    def _open():
        try:
            webbrowser.open(url)
        except Exception:
            pass

    timer = threading.Timer(delay_seconds, _open)
    timer.daemon = True
    timer.start()


def main(open_browser: bool = True):
    check_ffmpeg()
    database.init_db()
    library.generar_biblioteca_viva()

    print("ðŸ™  KRAKEN V4 - OFFLINE (Private Playlists Edition)")
    print("ðŸ§¹ Iniciando Radar de Usuarios...")
    try:
        from services.video_tagger import enrich_extended_tmdb_metadata_async
        threading.Thread(target=enrich_extended_tmdb_metadata_async, daemon=True).start()
    except Exception as e:
        print(f"No se pudo iniciar enriquecimiento TMDB en segundo plano: {e}")

    try:
        threading.Thread(target=library.backfill_audio_bitrates_async, daemon=True).start()
    except Exception as e:
        print(f"No se pudo iniciar análisis de bitrate de audio: {e}")

    radar_thread = threading.Thread(target=cleanup_inactive_users, daemon=True)
    radar_thread.start()

    try:
        from routes.api import start_disk_keepawake_worker, _start_auto_enrich_worker
        start_disk_keepawake_worker()
        _start_auto_enrich_worker()
    except Exception as e:
        print(f"No se pudo iniciar workers en segundo plano: {e}")

    print("ðŸ§¹ Iniciando limpiador de sesiones HLS...")
    if os.path.exists(config.HLS_TEMP_DIR):
        try:
            shutil.rmtree(config.HLS_TEMP_DIR)
            os.makedirs(config.HLS_TEMP_DIR, exist_ok=True)
            print("âœ… Limpieza de streams temporales completada")
        except Exception as e:
            print(f"âš ï¸  No se pudo limpiar temp_streams: {e}")
    hls_cleanup_thread = threading.Thread(target=cleanup_old_hls_sessions, daemon=True)
    hls_cleanup_thread.start()

    port = resolve_port(int(os.environ.get('PORT', os.environ.get('KRAKEN_PORT', config.SERVER_PORT))))
    os.environ['PORT'] = str(port)
    os.environ['KRAKEN_PORT'] = str(port)
    headless = os.environ.get('KRAKEN_HEADLESS', '').lower() in ('1', 'true', 'yes')

    def _serve_http():
        try:
            serve_waitress(app, port)
            return
        except Exception as exc:
            print(f"Waitress no disponible ({exc}); usando servidor Flask integrado.")
        app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)

    if headless:
        # Modo servidor (LaunchAgent / pruebas de CI): sin ventana, sin navegador.
        print(f"Kraken headless escuchando en http://0.0.0.0:{port}")
        _serve_http()
    elif PYWEBVIEW_AVAILABLE:
        # Arrancar WSGI Waitress en un hilo daemon
        flask_thread = threading.Thread(
            target=_serve_http,
            daemon=True
        )
        flask_thread.start()
        # Esperar a que el servidor levante
        time.sleep(1.5)
        # Abrir ventana nativa pywebview
        window = webview.create_window(
            'Kraken Media Server',
            f'http://127.0.0.1:{port}',
            width=1400,
            height=900,
            resizable=True,
            min_size=(800, 600),
            maximized=True
        )
        # Sin esto pywebview borra los datos de la ventana en cada arranque: se perdían los ajustes
        # y el equipo aparecía como un dispositivo nuevo cada vez.
        keep = {'private_mode': False}
        if sys.platform == 'win32':
            keep['storage_path'] = os.path.join(config.app_data_dir, 'ventana')
        webview.start(**keep)
    else:
        # Fallback: abrir en navegador externo
        if open_browser:
            _open_browser_soon(f'http://127.0.0.1:{port}')
        _serve_http()

def _write_startup_error_log(exc: Exception):
    """Guarda el traceback completo de un fallo crítico de arranque para diagnóstico."""
    tb_text = traceback.format_exc()
    candidate_dirs = [
        getattr(config, 'app_data_dir', '') or getattr(config, 'APP_DATA_DIR', ''),
        os.path.expanduser('~/Library/Logs') if sys.platform == 'darwin' else '',
        tempfile.gettempdir(),
    ]
    for base_dir in candidate_dirs:
        if not base_dir:
            continue
        try:
            os.makedirs(base_dir, exist_ok=True)
            log_path = os.path.join(base_dir, 'startup_error.log')
            with open(log_path, 'a', encoding='utf-8') as lf:
                lf.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] STARTUP CRASH: {exc}\n{tb_text}\n")
            print(f"❌ Error crítico al iniciar Kraken. Registro guardado en: {log_path}")
            return log_path
        except Exception:
            continue
    print(f"❌ Error crítico al iniciar Kraken:\n{tb_text}")
    return None


if __name__ == '__main__':
    try:
        main(open_browser=True)
    except Exception as exc:
        _write_startup_error_log(exc)
        sys.exit(1)
