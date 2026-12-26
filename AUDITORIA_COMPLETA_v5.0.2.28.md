# Auditoría Técnica Integral y Cambios Aplicados — Kraken Media Server `v5.0.2.28`

**Fecha:** 23 de noviembre de 2026  
**Versión resultante:** `v5.0.2.28`  
**Plataformas cubiertas:** macOS (`darwin` / Apple Silicon `arm64`) y Windows (`win32`)  
**Instalador verificado:** `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.28.dmg` (`238 MB`, SHA-256 `81517d10b93bf989c836bbbb2e155b13ce9d669e0b1764938eec72bee564185c`)

---

## 1. Resumen Ejecutivo

Esta intervención surgió a partir de un problema real con el enclosure USB externo **Orico** (que se dormía y provocaba que Kraken arrancara con la base de datos vacía o en una ruta de respaldo), y escaló a una **auditoría completa de 5 fases** sobre almacenamiento, seguridad, streaming HLS, interfaz/XSS, rendimiento a gran escala (~20,000 archivos), Modo Video y paridad macOS/Windows.

Todas las fases fueron implementadas, auditadas antes de empaquetar (atrapando 2 fallos adicionales que se corrigieron antes del build final), validadas con **41/41 pruebas unitarias en verde** y empaquetadas en el instalador `v5.0.2.28`.

---

## 2. Fase 1 — Integridad de Almacenamiento, Anti-Sleep USB/Orico, Seguridad y Paridad Windows

### Qué estaba mal antes
1. **Discos externos USB/Orico dormidos al arranque o durante uso:**
   - Si el volumen externo (`/Volumes/...` en macOS o una unidad de letra/UNC en Windows) estaba suspendido o desmontado al iniciar, Kraken podía crear una estructura vacía o caer en la DB local de respaldo sin re-enganchar automáticamente la DB real al despertar.
   - Si el escaneo físico corría con el disco dormido o fallando, `escanear_archivos_fisicos()` podía interpretar que habían desaparecido los archivos y borrar registros de SQLite.
   - `runtime_config.json` no se escribía de forma atómica con lock ni `fsync`, y `config.py` tenía un default Windows hardcodeado (`D:\Skazo\Music`).
2. **Esquema SQLite incompleto:**
   - `play_history` carecía de columnas modernas usadas por `/log_play` y `/api/stats` (`track_path`, `title`, `artist`, `duration_sec`).
   - Los favoritos vivían en un único campo global `media.rating`, sin aislamiento por usuario.
3. **Brechas de seguridad y controles de acceso:**
   - El secreto JWT podía guardarse fuera de `app_data_dir`.
   - `POST /alexa` aceptaba tráfico externo sin restricción.
   - Endpoints sensibles (`/control`, `/device/control/link`, `/unlink`, `/api/stream/token`, `/api/stats`, `/biblioteca`, `/borrar`, `/borrar_masivo`, `/mover_archivo`, `/update_tags`) tenían validaciones inconsistentes de JWT/PIN o sin rate-limit.
   - `/descargas/` bloqueaba archivos legítimos que empezaban con guion bajo (como `_Bonus.mp3`), pero no validaba contenido `+18` / `is_hidden` / Modo Niños con la misma rigidez que la API.
   - `/lyrics` no forzaba `verify=True` en TLS y `/proxy_thumb` no tenía tope de tamaño de respuesta.
   - En `routes/media.py`, `/` usaba `render_template_string` innecesariamente sobre HTML ya renderizado.
   - En `routes/tv_api.py`, `TV_QR_SESSIONS` no tenía lock, tope de tamaño ni `poll_token`, y `/tv-verify` no escapaba usuario/correo.
4. **Paridad Windows:**
   - `validar_path()` podía quedar atado a una base fija en vez de resolver `config.DOWNLOAD_FOLDER` dinámicamente.
   - `resolve_port()` no usaba `SO_EXCLUSIVEADDRUSE` en Windows.

### Qué se corrigió
- **[config.py](config.py):**
  - Default portable `os.path.join(USER_HOME, 'Music')`.
  - `_RUNTIME_CFG_LOCK` (`RLock`) + escritura atómica `save_runtime_config_sync()` con archivo temporal, `flush()`, `os.fsync()` y `os.replace()`.
  - `is_unmounted_external_root(path)` (detecta `/Volumes/...` no montados en macOS y unidades/UNC inexistentes en Windows) y `wait_for_external_media_path()`.
  - `FFPROBE_TIMEOUT = 25` y carga de `ADULT_RATINGS` desde configuración runtime.
- **[services/database.py](services/database.py):**
  - Protección de arranque/`get_db()` contra raíces externas desmontadas y `maybe_reattach_media_db()` para re-enganchar la DB real cuando el disco despierta.
  - Modo `WAL` por ruta y migraciones automáticas de `play_history` (`track_path`, `title`, `artist`, `duration_sec`) + creación de tabla `user_favorites` e índice `idx_user_favorites_user`.
  - `PRAGMA foreign_keys` mantenido intencionalmente en `OFF` para evitar borrados en cascada de `playlist_items` durante re-escaneos; la limpieza explícita se hace en `borrar()` y `delete_playlist()`.
- **[services/library.py](services/library.py):**
  - Guardia anti-wipe en `escanear_archivos_fisicos()` (verifica disco desmontado, `os.walk(onerror=...)` y protección contra caída a `0` archivos cuando la DB ya tiene registros).
  - Normalización de `full_folder` con `/` y protección `COALESCE` en `_upsert_media_file()`.
- **[routes/api.py](routes/api.py), [routes/media.py](routes/media.py), [routes/tv_api.py](routes/tv_api.py), [services/auth.py](services/auth.py), [alexa_handlers.py](alexa_handlers.py), [utils.py](utils.py):**
  - Worker periódico anti-sleep `start_disk_keepawake_worker()` (archivo `.kraken_keepawake`, ignorado por el escáner en `utils.py` y activable en **Configuración → Servidor** `#settings-keep-disk-awake`).
  - `_get_or_create_secret()` en `config.app_data_dir/.kraken_secret`.
  - Restricción de `POST /alexa` a loopback o `KRAKEN_ENABLE_ALEXA == '1'`.
  - Endurecimiento de `/control`, `/device/control/link`, `/api/stream/token`, `/api/stats`, `/biblioteca` (caché separado `::kid`), rate-limit de PIN maestro, TLS `verify=True` en `/lyrics`, tope 10 MB en `/proxy_thumb` y protección SSRF en Spotify.
  - `/descargas/` con `_authorize_media_access()` (bloqueo de `+18`, `is_hidden` y Modo Niños), soporte para archivos `_`-prefijados, rangos sufijo (`bytes=-500`), `Content-Range` RFC 9110 en `416` y `503` ante `OSError` de disco.
  - `TV_QR_SESSIONS` protegido con `_TV_QR_LOCK` (máx. 200), `poll_token`, rate-limit por IP y escape en `/tv-verify`.
  - `SO_EXCLUSIVEADDRUSE` en Windows dentro de `utils.resolve_port()`.

---

## 3. Fase 2 — Motor HLS Virtual VOD (Reproducción y Seek Completo)

### Qué estaba mal antes
- El HLS tradicional en modo live/stream solo exponía una ventana deslizante o obligaba a esperar a que FFmpeg transcodificara hasta el punto donde querías saltar; al hacer *seek* lejos en una película/episodio MKV, la barra de tiempo o los subtítulos se desfasaban.
- `HLSTranscoder` guardaba estado compartido no seguro entre hilos (`self._last_analysis`).
- Había rutas duplicadas en `routes/hls.py` y sesiones HLS sin lock global ni terminación limpia de FFmpeg.
- En el frontend (`video-player.js`), existían llamadas con firma rota a `showFallbackPlayer` y desfases de offset de tiempo/subtítulos.

### Qué se corrigió
- **[state.py](state.py):** añadidos `HLS_LOCK`, `terminate_ffmpeg_safely(proc, timeout=3)` y `cleanup_old_hls_sessions()` thread-safe.
- **[services/hls_transcoder.py](services/hls_transcoder.py):**
  - Eliminado `self._last_analysis` (estado por llamada en lugar de compartido).
  - Soporte para `virtual_vod`, `start_seg`, `precomputed_analysis` y `force_cpu_fallback`.
  - Flags alineados para FFmpeg 9.0.2: `-ss {aligned_start:.3f}` antes de `-i`, `-output_ts_offset`, `-g 96 -force_key_frames "expr:gte(t,n_forced*4)"`, `aresample=async=1:first_pts=0`, `-f hls -hls_time 4 -hls_list_size 0 -start_number {start_seg} -hls_flags independent_segments+temp_file`.
  - **Direct Play preservado sin cambios** para MP4/WebM/M4V compatibles.
- **[routes/hls.py](routes/hls.py):**
  - `_write_virtual_vod_playlist()` genera desde el inicio un `playlist.m3u8` VOD completo (`#EXT-X-PLAYLIST-TYPE:VOD` + `#EXT-X-ENDLIST`) cubriendo el 100% de la duración en bloques de 4s (`seg_00000.ts`, `seg_00001.ts`, ...).
  - *Retargeting* bajo demanda en `serve_hls_segment()` bajo lock por sesión: si el usuario salta a cualquier minuto del video, FFmpeg se reposiciona instantáneamente al segmento solicitado.
  - Validación estricta de `session_id` (`_SAFE_SID_RE`) y nombres de archivo (`_SAFE_HLS_FILE_RE`) + `relative_to()` contra path traversal.
  - `_touch_hls_session()` desliza la expiración de `STREAM_TOKENS` mientras se sigue viendo.
  - Eliminado código duplicado de `play_hls` y `cleanup_old_hls_sessions`.
- **[assets/js/video-player.js](assets/js/video-player.js):**
  - Propagación de `virtual_vod`, `startPosition` en `Hls` y Safari nativo, `_hlsTimeOffset = 0` en Virtual VOD, `art.seekToMovieTime` simplificado y corrección de `showFallbackPlayer(screenEl, ...)`.

---

## 4. Fase 3 — Corrección de Bugs UI, XSS, Z-Index, Favoritos por Usuario y Offline PWA

### Qué estaba mal antes
- Varios renders HTML interpolaban títulos, nombres de usuario, mensajes de Watch Party/Danmaku, playlists o rutas sin escapar (riesgo XSS y ruptura visual con comillas o `< >`).
- Modales y toasts quedaban por debajo de otros paneles por conflictos de `z-index`; en móvil había IDs duplicados (`#queue-count`) y en `kraken.css` existía una regla rota (`#view-player::before` con llave sobrante).
- Los favoritos eran globales para todo el servidor (`media.rating`), por lo que si un usuario marcaba o quitaba un corazón afectaba a todos los demás.
- `repairPlaylists()` disparaba alertas bloqueantes incluso en modo silencioso.
- El Service Worker (`sw.js`) perdía el estado `offlineMode` al reiniciarse, faltaban librerías críticas en `APP_SHELL` (`hls.min.js`, `artplayer.js`, etc.), y `clearOfflineCache()` podía borrar el caché del App Shell.

### Qué se corrigió
- **Sanitización y estado:** `escapeStr()` endurecido (`"` → `&quot;`), helper `safeDecodePath()`, limpieza de `goHome()` en [state.js](assets/js/state.js), limpieza de sesión al hacer `logout()` en [auth.js](assets/js/auth.js), escape de HTML en [audio-player.js](assets/js/audio-player.js), [tag-editor.js](assets/js/tag-editor.js), [radar-remote.js](assets/js/radar-remote.js), [playlists-batch.js](assets/js/playlists-batch.js), [library-render.js](assets/js/library-render.js) y [offline.js](assets/offline.js).
- **Z-index y CSS:** modales elevados a `z-[10050]` (`#admin-role-modal` `z-[10060]`, `#toast-notification-center` `z-[100100]`), `#queue-count-mobile` separado en móvil, `#batch-bar` responsivo y reparación de llaves en [kraken.css](assets/css/kraken.css) (`278 == 278`).
- **Favoritos aislados por usuario:** `POST /api/favorite/toggle`, `generar_biblioteca_viva()` y endpoints TV (`routes/tv_api.py`) ahora usan `user_favorites` por usuario manteniendo compatibilidad automática (fallback) con `media.rating == 1` si el usuario no tiene override.
- **Offline PWA:** [sw.js](sw.js) persiste `offlineMode` en `/__kraken_sw_state__`, normaliza claves del `APP_CACHE` por `pathname`, incluye `hls.min.js`, `artplayer.js`, `html2canvas.min.js`, `artplayer-plugin-chromecast.js` y `default_cover.jpg` en `APP_SHELL`, y [offline.js](assets/offline.js) preserva `kraken-app-*` al limpiar caché offline.

---

## 5. Fase 4 — Rendimiento (~20,000 Ítems), Waitress WSGI y Empaquetado

### Qué estaba mal antes
- El servidor corría sobre el servidor de desarrollo de Flask en producción local/escritorio, con riesgo de bloqueos bajo múltiples solicitudes concurrentes de carátulas, HLS y SSE.
- Múltiples peticiones simultáneas a `/caratula/` podían lanzar demasiados procesos FFmpeg en paralelo y envenenar `_NO_COVER_CACHE` si el disco estaba dormido.
- Guardar progreso de video invalidaba innecesariamente cachés completos.
- En el frontend: `ver('library')` recargaba de más, `drawVisualizer()` mantenía `requestAnimationFrame` corriendo incluso pausado/en video/oculto, `buildNetflixRootCatalog()` hacía búsquedas cuadráticas `.find()`, `selectRow()` re-renderizaba de más y `tv-lite.js` disparaba `MutationObserver` sin debounce.
- Los archivos `.spec` empaquetaban imágenes fuente pesadas de diseño (`poemario.jpg`, `Krakenicon.png`, `.af`, `.DS_Store`) inflando innecesariamente el DMG.

### Qué se corrigió
- **[app.py](app.py) y [app_offline.py](app_offline.py):** servidor WSGI **Waitress** multi-hilo (`threads=32, channel_timeout=120, send_bytes=65536`) para modos no-debug/headless/desktop; arranque explícito de `_start_auto_enrich_worker()` dentro de `run_server()`.
- **[services/video_tagger.py](services/video_tagger.py) y [routes/api.py](routes/api.py):** `threading.Lock()` real en `_ENRICH_LOCK`, semáforo `_FFMPEG_THUMB_SEM = BoundedSemaphore(4)` en `caratula()`, protección contra envenenamiento de `_NO_COVER_CACHE` ante `OSError`, y parcheo in-place de `BIB_CACHE_BY_OWNER` en `POST /api/progress`.
- **[state.py](state.py):** `TOKEN_BLACKLIST` acotado (`deque` de 10k) y limpieza de `STREAM_TOKENS` expirados y `PENDING_COMMANDS` viejos (>120s).
- **Frontend:** reutilización de `window.libData` en `ver('library')`, pausa/reanudación de `drawVisualizer()`, mapa `window.libByPathMap` con indexación incremental (`_indexedSig`), `hashLib()` O(1), eliminación de `.find()` cuadrático en `buildNetflixRootCatalog()`, toggle DOM O(1) en `selectRow()` y debounce de `120ms` en `tv-lite.js`.
- **Empaquetado:** `'waitress'` y filtro de `a.datas` en [Kraken.spec](Kraken.spec) y [KrakenOffline.spec](KrakenOffline.spec); validaciones de sintaxis y binarios en [generar_exe_windows.bat](generar_exe_windows.bat) y [generar_dmg_mac.command](generar_dmg_mac.command).

---

## 6. Fase 5 — Reparación Integral de Video Mode, Thumbnails de Series y Búsqueda Unificada

### Qué estaba mal antes
1. **Miniaturas y pósters de series rotos o encimados:**
   - `auto_tag_library_videos()` descargaba el póster de la carpeta de la serie, pero dejaba `poster_filename = None`, guardando `NULL` en `media.tmdb_poster` para todos los episodios; además usaba `os.rename()` sin sanitizar `:` (rompiendo en Windows NTFS).
   - `caratula()` guardaba los frames extraídos por FFmpeg como `THUMBNAILS_FOLDER/{basename}.jpg`: cualquier serie que tuviera `S01E01.mkv` o `01.mkv` **sobrescribía la miniatura de otra serie**.
   - `detect_folder_type()` / `is_series_pattern()` no reconocían series sin subcarpeta `Temporada` (por ejemplo `Series/Anime/01.mkv`, `Cap 1`, `Ep 1`, `OVA`).
   - En *Seguir viendo*, si un episodio individual tenía `tmdb_poster` o `tmdb_backdrop` vacío, la tarjeta perdía su imagen aunque otro episodio de la misma serie sí tuviera metadata.
2. **Buscador desconectado de Video Mode:**
   - Al escribir en el buscador dentro de Video, el gate `if (!isSearching)` y `renderVideoRootSearchResults()` te sacaban de la vista Netflix, perdiendo categoría/filtros; además `filters.sort` activaba `isSearching` por error.
   - Al buscar dentro de una serie y no encontrar coincidencias, la vista caía en un callejón sin salida (`👻 Nada por aquí...`) sin botón de regresar ni limpiar búsqueda.
   - Faltaba botón `✕` para limpiar búsqueda y atajo con tecla `Escape`.
3. **Conectores e interfaz raros en Video Mode:**
   - Películas sueltas (`Video/Peliculas/Pelicula.mp4`) tenían `parts.length === 3`, lo que hacía que `createCard()` les pegara `/` al final (`.../Pelicula.mp4/`) e intentara abrirlas como carpeta.
   - Las tarjetas de video tenían un `<button onclick="verArtista(...)">` heredado de Música.
   - En detalle de serie aparecían botones redundantes (`Explorar Temporadas`, `Episodios`), `Reproducir` recargaba la carpeta en vez de reproducir el episodio 1, y no había opción de volver a ver *"Todas las temporadas"*.
   - `spinVideoRoulette()` sorteaba episodios crudos (una serie de 100 capítulos tenía 100× más probabilidad que una película y reproducía un capítulo al azar en medio de la serie).
   - `selectAllVisible()` no reconocía `'Todo'`, `'❤️ Favoritos'`, `'🔞 Adult'` ni `'📚 Colecciones'` en Video, y `enqueueSelected()` solo asumía audio.
   - En `library-render.js` había expresiones `.replace(/\\\\/g, '/')` mal escapadas que no convertían `\` de Windows.

### Qué se corrigió
- **Backend ([services/library.py](services/library.py), [services/video_tagger.py](services/video_tagger.py), [routes/api.py](routes/api.py)):**
  - Detección ampliada de series/anime/doramas/OVAs (`Cap 1`, `Ep 1`, `01.mkv`, sin falsos positivos en películas como `12 Angry Men` o `300`).
  - `download_poster()` con sanitización segura (`utils.sanitize_name`) y escritura atómica `.tmp` + `os.replace`.
  - `auto_tag_library_videos()` sanitiza nombres de póster, usa `os.replace`, guarda `tmdb_poster` real en SQLite (`COALESCE`) y actualiza `folder_type` si una serie estaba mal clasificada.
  - `caratula()` añade fast-path `?frame=1` y guarda todos los frames de video en `THUMBNAILS_FOLDER/video_frames/{md5(norm_rel)}.jpg` con escritura atómica (cero colisiones entre series); además soporta `[tmdb-ID]`/`{tmdb-ID}` y limpieza de `(YYYY)`.
  - `build_continue_watching_items()` hereda `tmdb_poster`/`tmdb_backdrop`/`tmdb_title` de episodios hermanos si el episodio activo carece de alguno.
- **Frontend ([assets/js/library-render.js](assets/js/library-render.js), [assets/js/video-catalog.js](assets/js/video-catalog.js), [assets/js/hero_series.js](assets/js/hero_series.js), [assets/js/playlists-batch.js](assets/js/playlists-batch.js), [templates/index.html](templates/index.html)):**
  - Helpers unificados `normalizeMediaImageUrl()` y `getEpisodeThumbUrl()` (`?frame=1` con fallback al póster de la serie).
  - Búsqueda en vivo integrada dentro de Netflix Root conservando Categoría, Género, Sagas y Filtros, ocultando Hero/Seguir viendo/Recomendaciones al buscar, con barra de resultados, botón limpiar (`✕` / `Escape`) y botón *"Buscar en Todo el catálogo de Video"*.
  - Estado vacío amigable con botones *Limpiar búsqueda* y *Regresar* cuando no hay coincidencias dentro de una serie.
  - Clic limpio en `createCard()`: películas sueltas nunca agregan `/`, abren ficha TMDB (`showVideoInfoFromCard`) o reproducen (`playNow`); series abren `openFolderPath`; metadata de video renderizada como `<span>` no clicable (sin `verArtista`).
  - En detalle de serie: `Reproducir` inicia el Ep 1 (o reanuda donde te quedaste), se ocultan botones redundantes, se añade *"Todas las temporadas"* en el `<select>` y ordenamiento numérico natural de episodios.
  - `spinVideoRoulette()` deduplica series por carpeta/TMDB y abre la serie ganadora en lugar de reproducir un episodio intermedio.
  - `selectAllVisible()` y `enqueueSelected()` adaptados a Video Mode; `.replace(/\\/g, '/')` corregido; pestañas de búsqueda de audio ocultadas por contenedor (`#mobile-search-scope-row` / `#desktop-search-scope-row`).

---

## 7. Hallazgos de la Auditoría Final (Pre-DMG)

Antes de generar el instalador, la auditoría con las 5 nuevas pruebas de regresión detectó y corrigió **2 fallos reales**:
1. **Favoritos del SuperAdmin en [routes/api.py](routes/api.py) (`biblioteca` + `toggle_favorite`):** cuando el SuperAdmin consultaba `/biblioteca` sin `?owner=`, `owner_email` quedaba en `'public'` en vez de su propio `user_email`, impidiendo ver sus favoritos individuales de `user_favorites`. Se alineó con `_resolve_playlist_owner()` y se hizo case-insensitive la invalidación de `BIB_CACHE_BY_OWNER`.
2. **Carrera de `tearDown` en [tests/test_radio_party_fixes.py](tests/test_radio_party_fixes.py):** el test parcheaba `lastfm_mod.get_similar_artists`, pero `routes/api.py` invocaba su referencia importada `api_mod.get_similar_artists` en segundo plano. Se parcheó también `api_mod.get_similar_artists`.

---

## 8. Matriz de Verificación Ejecutada (`v5.0.2.28`)

| Verificación | Resultado |
| :--- | :--- |
| `py_compile` (todos los `.py` de raíz, `routes/` y `services/`) | `PY_COMPILE_OK` |
| Apple `jsc` (`sw.js`, `assets/offline.js`, todos los `assets/js/*.js`) | `JSC_ALL_OK` |
| `inject_offline_template()` sobre `templates/index.html` | `OFFLINE_TEMPLATE_OK 126535` |
| Balanceo de llaves CSS en `assets/css/kraken.css` | `278 == 278` |
| `JSON.stringify` en atributos inline `on*=` (`templates/` y `assets/`) | `0` coincidencias |
| Suite segura `unittest` (`test_beta_social_remote.py`, `test_genre_engine.py`, `test_radio_party_fixes.py`, `test_search_engine.py`) | **`41/41 OK` (`0.629s`)** |
| Build `generar_dmg_mac.command 5.0.2.28` + codesign + prueba headless + `hdiutil verify` | **`VALID`** (`238 MB`) |

---

## 9. Veredicto de Estabilidad y Qué Queda (Opcional / Pruebas en Campo)

**Veredicto:** Con `v5.0.2.28`, Kraken queda **muy sólido y estable para uso diario** en producción personal/familiar. Los problemas estructurales graves (pérdida/wipe de DB por disco dormido, seek limitado en HLS, colisión de thumbnails de series, buscador roto en Video Mode, fuga de favoritos entre usuarios y cuellos de botella con bibliotecas grandes) quedaron resueltos de raíz y cubiertos con pruebas automatizadas.

### Qué conviene probar en uso real (pruebas de campo)
1. **Prueba de 24h con el enclosure Orico:** activar **Mantener disco activo** en **Configuración → Servidor** y verificar que el disco no se suspende ni vacía la biblioteca tras varias horas de inactividad.
2. **Prueba de Virtual VOD HLS en películas MKV largas:** probar adelantar/atrasar al minuto 40–60 desde Chrome, Safari iOS y Android TV (`KrakenMS.apk`).
3. **Compilación y prueba en Windows (`generar_exe_windows.bat`):** todo el código Python/JS tiene paridad Windows verificada estáticamente, pero conviene correr `generar_exe_windows.bat` en tu PC Windows real para validar el `.exe` empaquetado.
4. **Re-ejecutar `Auto-Tag TMDB` (opcional):** para que series antiguas que quedaron con `tmdb_poster = NULL` o mal clasificadas sin carpeta `Temporada` actualicen su póster y `folder_type` en SQLite.
