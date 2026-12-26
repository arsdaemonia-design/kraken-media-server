# Kraken Media Server — Plan de Modularización Segura de `routes/api.py`

> **Estado actual:** `routes/api.py` concentra **13,319 líneas** y **149 rutas** (`@api_bp.route`).  
> **Objetivo:** Dividirlo por dominio sin cambiar ninguna URL pública, sin romper los clientes (Web, macOS, Windows, Android TV, Roku) y manteniendo pasando las **72 pruebas automáticas**.

---

## 1. Dependencias reales a preservar (mapa de imports)

Antes de mover código, hay que respetar qué otros archivos importan directamente desde `routes.api`:

| Archivo que importa | Símbolos importados desde `routes.api` |
| :--- | :--- |
| `app.py` | `api_bp`, `start_disk_keepawake_worker`, `_start_auto_enrich_worker` |
| `app_offline.py` | `start_disk_keepawake_worker`, `_start_auto_enrich_worker` |
| `routes/hls.py` | `get_master_pin`, `_is_request_superadmin`, `_is_direct_local_request` |
| `routes/media.py` | `_get_token_expiry_status`, `get_master_pin`, `_is_direct_local_request`, `_get_client_ip` |
| `routes/tv_api.py` | `caratula`, `get_master_pin`, `_get_token_expiry_status`, `build_continue_watching_items`, `_load_runtime_config`, `_get_client_ip`, `_check_rate_limit`, `_record_failed_attempt` |
| `services/library.py` | `_clear_library_caches` |
| `services/video_tagger.py` | `BIB_CACHE_BY_OWNER` |
| `services/database.py` y `services/audio_analyzer.py` | `import routes.api as ...` |
| **9 archivos en `tests/`** | `import routes.api as api_mod` y `from routes.api import get_master_pin` |

---

## 2. Arquitectura propuesta: Fachada + Blueprint compartido (`api_bp`)

En lugar de crear 10 blueprints nuevos que obliguen a reescribir `app.py`, `app_offline.py` y todos los tests, se usa un enfoque incremental de **cero riesgo**:

1. **Crear `routes/api_core.py`** con la instancia única `api_bp = Blueprint("api", __name__)` y los helpers/estado compartidos (`BIB_CACHE_BY_OWNER`, `_clear_library_caches`, `get_master_pin`, `_load_runtime_config`, validación de auth/rate-limit y workers).
2. **Crear submódulos por dominio** (`routes/api_*.py`) que importan `api_bp` desde `routes.api_core` y registran sus rutas con `@api_bp.route(...)`.
3. **Convertir `routes/api.py` en una fachada ligera** que:
   - Importa todos los submódulos `routes/api_*.py` para registrar sus rutas sobre `api_bp`.
   - Re-exporta `api_bp` y todos los símbolos listados en la tabla anterior (`from routes.api_core import ...`, `from routes.api_library import caratula, build_continue_watching_items`, etc.).
   - De esta forma, `import routes.api as api_mod` en los 9 archivos de tests y todos los imports internos siguen funcionando sin cambios.

---

## 3. División modular sugerida (149 rutas)

| Módulo nuevo | Dominio y rutas que agrupa | Rutas aprox. | Orden de extracción |
| :--- | :--- | :---: | :---: |
| `routes/api_core.py` | `api_bp`, cachés (`BIB_CACHE_BY_OWNER`, `_clear_library_caches`), auth/PIN helpers, rate-limit, `_load_runtime_config`, workers | Base | **Paso 1** |
| `routes/api_podcasts.py` | `/api/podcasts/*` | 6 | **Paso 2** (más aislado) |
| `routes/api_lyrics_share.py` | `/lyrics`, `/api/lyrics`, `/save_lyrics_to_file`, `/share/*`, `/api/share/*` | ~10 | **Paso 3** |
| `routes/api_party_remote.py` | `/api/party/*`, `/api/watch-party/*`, `/fiesta`, `/device/*`, `/control`, `/api/events` | ~18 | **Paso 4** |
| `routes/api_downloader.py` | `/descargar`, `/api/download`, `/analizar`, `/analyze/*`, `/api/spotify/*`, `/update_ytdlp`, `/api/updater` | ~14 | **Paso 5** |
| `routes/api_playlists_radio.py` | `/playlist/*`, `/radio`, `/api/radio/*`, `/similar`, `/api/artist/*`, `/api/stats`, `/log_play`, `/historial` | ~16 | **Paso 6** |
| `routes/api_video_meta.py` | `/api/video/*`, `/api/tmdb/*`, `/api/subtitles/*`, `/api/auto_tag*`, `/api/enrich_video_metadata`, `/api/update_video_ratings`, `/api/stream/*` | ~14 | **Paso 7** |
| `routes/api_auth.py` | `/api/auth/*`, `/api/setup/*`, `/api/user`, `/api/avatars`, `/api/status`, `/manifest.json` | ~11 | **Paso 8** |
| `routes/api_admin.py` | `/api/admin/*`, `/api/logs/*`, `/api/system/*`, `/api/settings`, `/api/config`, `/api/check_update` | ~25 | **Paso 9** |
| `routes/api_library.py` | `/biblioteca`, `/caratula`, `/api/caratula`, `/api/progress/*`, `/api/watchlist/*`, `/api/duplicates/*`, `/borrar*`, `/mover_archivo`, `/update_tags`, `/update_cover`, `/api/favorite`, `/clean_ghosts` | ~25 | **Paso 10** |

### Módulos futuros (ya nacen desacoplados)
- `routes/api_books.py` — Lector EPUB/PDF + progreso de lectura + Audiolibros `.M4B` / Piper TTS.
- `routes/api_iptv.py` — Listas M3U, EPG y proxy de canales en vivo.

---

## 4. Checklist de ejecución segura (paso a paso)

1. **Mover un solo módulo por commit/iteración** empezando por `api_podcasts.py` (el más independiente).
2. **Limpiar redundancias al mover cada bloque:**
   - Eliminar los 3 wrappers duplicados de subtítulos en `api_video_meta.py` e importar directo de `routes/hls.py`.
   - Evitar nuevos `except Exception: pass` silenciosos en los bloques migrados.
3. **Correr la suite completa tras cada extracción:**
   ```bash
   ./venv/bin/python3 -m unittest \
     tests/test_phase1_vaults_watchlist_podcasts_nfo.py \
     tests/test_watch_party_rooms.py \
     tests/test_beta_social_remote.py \
     tests/test_admin_dashboard_streams.py \
     tests/test_genre_engine.py \
     tests/test_lyrics_share_spotify.py \
     tests/test_radio_party_fixes.py \
     tests/test_search_engine.py \
     tests/test_subtitles.py
   ```
4. **Actualizar PyInstaller al cerrar el refactor:**
   - Añadir todos los módulos `routes.api_*` a `hiddenimports` en `Kraken.spec` y `KrakenOffline.spec` antes de compilar el siguiente `.dmg` (macOS) o `.exe` (Windows).
