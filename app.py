from flask import Flask
from flask_compress import Compress
import threading
import sys
import webbrowser
import shutil
import os

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Modules
import config
from routes.api import api_bp
from routes.media import media_bp
from routes.hls import hls_bp
from routes.tv_api import tv_bp
from services import library, database
from utils import check_ffmpeg, resolve_port
from state import cleanup_inactive_users, cleanup_old_hls_sessions
import alexa_handlers

app = Flask(__name__)
Compress(app)

# Register Blueprints
app.register_blueprint(api_bp)
app.register_blueprint(media_bp)
app.register_blueprint(hls_bp)
app.register_blueprint(tv_bp)

# Register Alexa Handlers
alexa_handlers.setup_alexa(app)


def _open_browser_soon(url: str, delay_seconds: float = 1.2):
    def _open():
        try:
            webbrowser.open(url)
        except Exception:
            pass

    timer = threading.Timer(delay_seconds, _open)
    timer.daemon = True
    timer.start()


def run_server(open_browser: bool = False):
    check_ffmpeg()
    database.init_db()

    print("🐙  KRAKEN V5.0.2 - SERVIDOR MULTIMEDIA (Modular Edition)")

    print("📚 Precargando biblioteca...")
    library.generar_biblioteca_viva()
    print("✅ Biblioteca lista")

    try:
        from services.video_tagger import enrich_extended_tmdb_metadata_async
        threading.Thread(target=enrich_extended_tmdb_metadata_async, daemon=True).start()
    except Exception as e:
        print(f"⚠️ No se pudo iniciar enriquecimiento TMDB en segundo plano: {e}")

    try:
        threading.Thread(target=library.backfill_audio_bitrates_async, daemon=True).start()
    except Exception as e:
        print(f"⚠️ No se pudo iniciar análisis de bitrate de audio: {e}")

    print("🧹 Iniciando Radar de Usuarios...")
    radar_thread = threading.Thread(target=cleanup_inactive_users, daemon=True)
    radar_thread.start()

    try:
        from routes.api import start_disk_keepawake_worker, _start_auto_enrich_worker
        start_disk_keepawake_worker()
        _start_auto_enrich_worker()
    except Exception as e:
        print(f"⚠️ No se pudo iniciar workers en segundo plano: {e}")

    print("🧹 Iniciando limpiador de sesiones HLS...")
    # Limpiar folder temporal HLS al iniciar
    if os.path.exists(config.HLS_TEMP_DIR):
        try:
            shutil.rmtree(config.HLS_TEMP_DIR)
            os.makedirs(config.HLS_TEMP_DIR, exist_ok=True)
            print("✅ Limpieza de streams temporales completada")
        except Exception as e:
            print(f"⚠️  No se pudo limpiar temp_streams: {e}")
    # Iniciar thread de cleanup de HLS
    hls_cleanup_thread = threading.Thread(target=cleanup_old_hls_sessions, daemon=True)
    hls_cleanup_thread.start()

    port = resolve_port(int(os.environ.get('PORT', os.environ.get('KRAKEN_PORT', config.SERVER_PORT))))
    os.environ['PORT'] = str(port)
    os.environ['KRAKEN_PORT'] = str(port)
    if open_browser:
        _open_browser_soon(f"http://127.0.0.1:{port}")

    debug = os.environ.get('FLASK_DEBUG', os.environ.get('KRAKEN_DEBUG', 'False')).lower() in ('true', '1')
    print(f"🚀 Kraken Media Server v5.0.2.38 (Modular) escuchando en http://127.0.0.1:{port} (LAN: http://0.0.0.0:{port}) [Debug: {debug}]")
    if not debug:
        try:
            from waitress import serve
            serve(
                app,
                host='0.0.0.0',
                port=port,
                threads=32,
                channel_timeout=120,
                send_bytes=65536,
            )
            return
        except Exception as exc:
            print(f"⚠️ Waitress no disponible ({exc}); usando servidor Flask integrado.")
    app.run(host='0.0.0.0', port=port, debug=debug, use_reloader=False)

if __name__ == '__main__':
    run_server(open_browser=False)
