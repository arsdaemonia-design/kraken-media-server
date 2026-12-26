# Contexto y Resumen Completo de Conversación — Kraken Media Server

**Fecha del documento:** 2026-12-25  
**Rango de trabajo cubierto:** 2026-11-19 → 2026-12-16  
**Evolución de versión:** `v5.0.2.7` → **`v5.0.2.44.15`**  
**Estado actual en disco:** Código fuente, `KrakenRoku.zip` (`build_version=41`), `KrakenTV.apk` (`20015`), `KrakenMobile.apk` (`10015`) y `.dmg` macOS Apple Silicon (`v5.0.2.44.15`) compilados y verificados.

> [!NOTE]
> Este documento consolida el contexto técnico y cronológico completo de la conversación (`325` mensajes de usuario a lo largo de `v5.0.2.7` → `v5.0.2.44.15`) para poder retomar trabajo en futuras sesiones sin perder decisiones ni restricciones.

---

## 1. Resumen ejecutivo del estado actual (`v5.0.2.44.15`)

| Componente | Versión / Build actual | Artefacto | Tamaño | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **Servidor / Web / PWA** | `5.0.2.44.15` | `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.15.dmg` | `238 MB` | Compilado, prueba headless OK, `hdiutil verify: VALID` |
| **Android TV** | `5.0.2.44.15-tv` (`versionCode 20015`, `armeabi-v7a`) | `KrakenTV.apk` | `8.6 MB` | `apksigner verify` OK · Instalado en Smart TV (`192.168.68.59:5555`) |
| **Android Móvil** | `5.0.2.44.15-mobile` (`versionCode 10015`, `arm64-v8a`, `armeabi-v7a`) | `KrakenMobile.apk` | `8.6 MB` | `apksigner verify` OK · Pendiente instalar en celular (no estuvo en `adb devices`) |
| **Roku TV (BrightScript / SceneGraph)** | `5.0.41` (`build_version=41`) | `KrakenRoku.zip` | `736 KB` | `0` `SystemFont`/`scaleToFill`, 14 XML y `findNode` OK · Instalado en `70" PHILIPS Roku TV` (`192.168.68.53`) |

> [!IMPORTANT]
> **Pendiente en la Mac del servidor:** Actualizar `/Applications/Kraken Media Server.app` instalando `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.15.dmg` para que el servidor activo aplique el cambio de `routes/hls.py` (`audio_only_remux` solo para Roku) y sirva el frontend `v5.0.2.44.15`.

---

## 2. Cronología completa de trabajo por etapa

### Etapa A — Estabilidad macOS/Windows, Descargador, Calidad de Audio y Migración 4 TB (`2026-11-19` → `2026-11-20`, `v5.0.2.7` → `v5.0.2.8`)
- Verificación de compatibilidad de `yt-dlp` y ajustes cruzados **macOS (`darwin`) / Windows (`win32`)**.
- Lectura de calidad/bitrate real de archivos de audio, almacenamiento en SQLite y visualización en UI, más selector de calidad.
- Mejoras al **updater** y fallback de descarga sin detener la cola ante errores puntuales; revisión de manejo de PIN en descargas.
- Diagnóstico de `no such table: media` / desconexión del disco externo al mover archivos con Kraken abierto y migración de biblioteca de 4 TB (cambio de rutas y puertos).
- Revisión del buscador/comparador de **Spotify** (límite inicial de 100 pistas, control de velocidad/rate limit, separación de mixes por idioma y etiquetas de género).
- Revisión y corrección de cambios externos conflictivos (`config.py`, mixes/radio por similitud, sincronización del Modo Fiesta entre móvil y servidor).

### Etapa B — Búsqueda Heurística, Radar Remoto, Cuentas Beta, Perfiles/Seguridad y Podcasts (`2026-11-21` → `2026-11-23`, `v5.0.2.9` → `v5.0.2.28`)
- **Búsqueda heurística** (ej. tolerancia a variaciones ortográficas como `Faktoria` / `Factoría`).
- Auditoría de **cuentas beta**, expiración, permisos, notificaciones admin↔usuario y **Watch Together** / sincronización remota de video (incluyendo fallo donde el video se regresaba solo en sesión compartida).
- Optimización de carga de **thumbnails** (música y video) para eliminar el parpadeo/recarga cada 2 segundos provocado por el polling del Radar.
- Separación de UX entre escritorio, tablet y móvil.
- Rediseño del **dashboard principal / perfiles / panel admin unificado** y auditoría de seguridad para acceso externo.
- Soporte para **Spotify API > 100 canciones** (corrección en playlist creator y downloader para playlists grandes de 400–601 pistas).
- Correcciones visuales móviles (vertical, hitbox de la píldora del radar, vista *Continuar viendo* multiusuario).
- Actualización de **icono / branding Kraken** e investigación sobre enclosure externo Orico que entra en reposo y arquitectura de APK móvil nativa.

### Etapa C — Video Mode, HLS, Sinapsis, Filtros Mubi y Limpieza de Subtítulos (`2026-11-24` → `2026-11-26`, `v5.0.2.28` → `v5.0.2.34`)
- Auditoría profunda y mejoras de **Video Mode**, thumbnails de series, buscador de video y **HLS** (caché de transcodificación en disco interno para evitar escrituras constantes al NAS/Orico).
- **Rediseño de catálogos de video y Sinapsis:** eliminación de filas redundantes en inicio, Hero Banner, mixes dinámicos por género/subgénero, flujo **Sinapsis** tipo mapa cerebral ("últimos pensamientos") y paridad en Android TV.
- **Filtros estilo Mubi:** países y clasificación `+18` (ícono de mundo junto a *"¿Qué veo?"* y llama en filtros).
- **Limpieza masiva de subtítulos:** normalización e inferencia de idioma sobre ~24,000 archivos de subtítulos.
- Arranque de la app nativa **Roku TV (`KrakenRoku`)**: vinculación por código/QR, catálogo, música y ajustes de diseño inspirados en Android TV.

### Etapa D — Estabilización de Navegación Roku, Subtítulos Custom y Watch Together (`2026-11-27` → `2026-11-28`, `v5.0.2.35` → `v5.0.2.37`)
- Corrección de cierres al reproducir video en Roku, pérdida de foco D-Pad en fichas/filtros/reproductor, y búsqueda general.
- Motor de **subtítulos custom en Roku** (sombra, caja estilo Netflix, amarillo, tamaños) para evitar el cuadro por defecto.
- Parche en **invitaciones Watch Together / Ver conmigo** para no interrumpir a un usuario que tenía su video pausado y no aceptó la invitación.
- Ajustes de formato horizontal y análisis de roadmap frente a Plex (enfoque auto-hospedado sin VPS).

### Etapa E — Bóvedas, Podcasts RSS, Modo Niños, Temporadas y Dynamic Music (`2026-12-01` → `2026-12-03`, `v5.0.2.38` → `v5.0.2.43`)
- **Fase 1 de contenido ampliado:** **Podcasts RSS** (lectura de feeds públicos y suscripciones sin alterar tablas críticas) y reorganización de menús (barra inferior móvil: *General / Buscar / Fiesta*; OST fuera del menú principal).
- **Modo Niños** tipo Netflix (integrado en backend, web, Android y Roku).
- Corrección de radio de artista en búsqueda y scroll del reproductor móvil inferior.
- **Forzado de vista vertical** en teléfonos pequeños manteniendo horizontal en tablets y video.
- Revisión y limpieza de código guiada por `GEMINI hallazgos/` (`Dinamic music`, `temporada`, `Auditoria_Codigo_y_Limpieza.md`).
- **Estrategia post-Last.fm (1 dic 2026):** integración de metadatos/tags de **Spotify** en campo separado (`spoty tags`) para no sobrescribir géneros existentes.
- **Tema de temporada** activable/desactivable desde configuración y vista de música con botón desplegable de biblioteca bajo los mixes dinámicos.

### Etapa F — Separación `KrakenTV.apk` / `KrakenMobile.apk`, Login Móvil, Share y Modo Fiesta Web (`2026-12-04` → `2026-12-07`, `v5.0.2.44` → `v5.0.2.44.4`)
- Confirmación de bloqueo vertical móvil no afectando reproducción de video horizontal.
- **Separación de flavors Android** en `KrakenTV/app/build.gradle.kts`:
  - `tv` → `KrakenTV.apk` (`armeabi-v7a`, `IS_TV_FLAVOR = true`).
  - `mobile` → `KrakenMobile.apk` (`arm64-v8a`, `armeabi-v7a`, `IS_TV_FLAVOR = false`).
- **Login en `KrakenMobile.apk`**, límites diferenciados de caché offline (`500` PWA vs `1000` APK nativo) y eliminación de botón flotante redundante de nieve en móvil.
- Correcciones de **Compartir canción** en Android móvil (sin romper share en navegador), menú superior al entrar a *Ver más* de series y **artista clickable** desde reproductor y vista ampliada.
- **Modo Fiesta + búsqueda externa (Spotify/YT):** cuando una pista no existe en el servidor, permite agregarla desde web y administrarla en una cola/historial en Descargas; corrección de fallo al presionar *"Siguiente"* en reproducción web.
- **Auditoría de descargas de audio (`auditar.py`, `para_redescargar.txt`, `rutas_viejas.txt`):**
  - Detección de falsos MP3 320 kbps transcodificados desde flujos Opus/AAC de YouTube.
  - Cambio del pipeline para evitar doblete de archivos y pérdida lossy-to-lossy (sin usar cookies personales de YouTube Music por seguridad).
- **Letra sincronizada (renglón iluminado)** en el reproductor (móvil y desktop) con opción en configuración para prender/apagar.

### Etapa G — Carátulas, Modo Offline Nativo Android, Servidor Loopback y Logs (`2026-12-08` → `2026-12-14`, `v5.0.2.44.5` → `v5.0.2.44.13`)
- Bloqueo de acceso a modales de edición/admin cuando el usuario no es admin (ej. vista de carátulas grandes en video móvil).
- **Carátulas cuadradas oficiales y reparador en Mantenimiento** (`360×360` en `audio_cache/<md5>.jpg` e incrustación de metadata en archivos nuevos).
- **Migración y estabilización profunda del Modo Offline nativo Android (`v5.0.2.44.7` → `v5.0.2.44.12`):**
  - Diagnóstico de `Hallazgos_Offline_y_Reproduccion_2026-12-10.md` y `Resumen_Cambios_Offline_v5.0.2.44.8_2026-12-10.md`.
  - **Optimización de carga inicial** de biblioteca (`< 0.5 s` en lugar de ~10 s).
  - Bypass del Service Worker (`sw.js`) para `/descargas/` y `/caratula/` cuando `nativeOffline` o APK nativo (`?native=1`, `; wv)`) están activos, además de `if (url.origin !== self.location.origin) return;`.
  - **Validador estructural MP4** (`ftyp` + `moov`/`moof`) y `Accept-Encoding: identity` en `KrakenOfflineManager.kt`.
  - **Sistema de logs estructurados** (`kraken_errors.log`, `offline_errors.log`) con filtro en `_KrakenLoggingBridge` (`routes/api.py`) para ignorar ruido benigno de desconexiones de socket de Waitress (`Errno 32`, `54`, `64`, `Broken pipe`, `Host is down`, etc.).
  - **Descargas en segundo plano estilo Spotify en Android:** `KrakenDownloadQueue.kt` y `KrakenDownloadForegroundService.kt`.
  - **Corrección quirúrgica `v5.0.2.44.12`:**
    1. **`TypeError: Cannot read properties of undefined (reading 'gain')`** en `assets/js/audio-player.js`: re-resolución dinámica de `gainNode1`/`gainNode2` dentro de `playPromise.then()` y `.catch()` porque `initVisualizer()` corre en el evento `play`.
    2. **Telemetría real en `StallTimeout`:** captura de `readyState`, `networkState`, `paused`, `currentTime` y `src` **antes** de limpiar el `<audio>`.
    3. **Servidor HTTP loopback local `127.0.0.1` en `KrakenOfflineManager.kt`:** resuelve definitivamente el bug de doble `InputStream.skip(start)` en `AndroidStreamReaderURLLoader` de Chromium WebView al reproducir `.m4a` offline con `moov` al final. Expuesto vía `@JavascriptInterface getLocalPlaybackUrl(...)` en `MainActivity.kt` (nombre único sin sobrecarga).
    4. **Respaldo en `buildWebResourceResponse()`:** entrega `200 OK` desde offset `0` con `Accept-Ranges: bytes` en vez de `206` pre-posicionado manualmente.
    5. **Thumbnails y Auto-tag TMDB (`services/video_tagger.py`):** limpieza de años entre paréntesis e IDs `tmdb-...` / `tt...` en `clean_title_for_search()`, soporte `find_by_imdb_id()`, fallback sin año y por carpeta padre, y backfill de `tmdb_poster` faltante en `enrich_extended_tmdb_metadata_async()`.
    6. **Extracción rápida de frames FFmpeg (`routes/api.py` `caratula()`):** seek rápido de entrada (`-ss 00:00:45`, fallback `00:00:02`) en lugar de `-vf thumbnail=100`, y `Cache-Control: no-store, max-age=0` en `404`.
    7. Recarga forzada `cargarLib(true)` en `assets/js/tag-editor.js` y `assets/js/downloader-tools.js`.
- **Carátula ("previo") en notificación multimedia y pantalla de bloqueo Android (`v5.0.2.44.13`):**
  - Actualizado `KrakenAudioForegroundService.kt`, `MainActivity.kt` (`updateAudioPlaybackStateWithCover`) y `assets/js/audio-player.js`, priorizando archivo local offline (`KrakenOfflineManager.getLocalThumbFile`) con fallback HTTP autenticado vía `OkHttpClient`.

### Etapa H — Refactor Visual Interfaz (Fases 1–3), Fix Cambio de Audio Android/Roku e Instalación (`2026-12-16`, `v5.0.2.44.14` → `v5.0.2.44.15`)

#### `v5.0.2.44.14` (Fases 1–3)
- **Fase 1 (Backend HLS + Reproductor Roku):**
  - `routes/hls.py`: en Roku, fallback de MP4 con audio incompatible pasó de `force_transcode = True` a `force_hls = True` cuando el video es H.264 `<=1080p`, y se añadió `audio_only_remux`.
  - `routes/tv_api.py`: nuevo endpoint `GET /api/tv/media/<int:media_id>/tracks` devolviendo `audio_tracks` con validación auth/PIN/Kid Mode.
  - `KrakenRoku`: `KrakenPlayerView.brs`, `KrakenApiTask.brs` y `MainScene.brs` actualizados para `m.selectedAudioIdx`, `sendProgressNow(forceFinished)` al pausar/terminar/salir, `keepAudio` en fallback, `mediaTracks` y refresco inmediato de *Continuar viendo* al cerrar el reproductor.
- **Fase 2 (Refactor visual Roku):**
  - Incorporación de fuentes estáticas **Inter** (`KrakenRoku/fonts/Inter-Regular.ttf`, `Inter-SemiBold.ttf`, `Inter-Bold.ttf`).
  - Rediseño de `MainScene.{xml,brs}` (barra superior horizontal en lugar del sidebar izquierdo de `286px`, catálogo a 7 columnas, navegación D-Pad `mod 7`), `PosterItem.{xml,brs}` (`224×336` `scaleToFit` sobre `#0F172A` + barra de progreso), `ChipItem.xml` y `MovieDetailView.{xml,brs}` (selector previo `Audio: Auto`).
- **Fase 3 (Pulido visual Android TV + Fix seek al cambiar audio):**
  - Nuevo archivo `KrakenTV/app/src/main/java/com/kraken/tv/TvDesignTokens.kt`.
  - `NativeTvHomeView.kt`: `ScaleType.FIT_CENTER` + Glide `FitCenter()` en contenedores 2:3 `#0F172A`, botón Hero blanco estilo Prime Video y selector previo `Audio: Auto` en detalle de película.
  - `KrakenApi.kt`, `MainActivity.kt`, `SeriesDetailActivity.kt` y `PlayerActivity.kt`: `getMediaTracks`, `Playback.virtualVod`, `usesAbsoluteTimeline()` (`direct || virtual_vod`), `p.seekTo(resumePositionMs)` y preservación de `keepAudio` en `triggerTranscodeFallback()`.

#### `v5.0.2.44.15` (Cierre de Auditoría + Despliegue en TVs)
1. **Fix crítico HLS ([routes/hls.py](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/routes/hls.py#L653-L661)):**
   - Se restringió `audio_only_remux` (`use_virtual_vod = False`) únicamente a `is_roku_client`, para que **Android ExoPlayer (`KrakenTV` / `KrakenMobile`) y Web** conserven `use_virtual_vod = True` (`-output_ts_offset`, duración completa en seekbar y subtítulos `.srt` sincronizados al cambiar pista de audio).
2. **Fix botón `↺ Desde el inicio` ([MainActivity.kt](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/KrakenTV/app/src/main/java/com/kraken/tv/MainActivity.kt#L800-L801)):**
   - Firma cambiada a `fun play(video: TvVideo, startSeconds: Long = -1L, audioTrack: Int? = null)` con `val resume = if (startSeconds >= 0L) startSeconds else video.progressSeconds` (antes `0L` caía en `video.progressSeconds`).
3. **Migración completa de vistas secundarias Roku a `Inter-*.ttf` y `scaleToFit`/`scaleToZoom`:**
   - `KrakenRoku/manifest` actualizado a `build_version=41`.
   - Migrados: `NavItem.xml`, `MusicItem.xml` (`focusBorder` `232×232` dentro de celda `236px` y portada `224×224` `scaleToFit`), `ChipItem.brs` (soporte `wide` `260×50` para Sinapsis), `SynapseWizardView.{xml,brs}`, `SeriesDetailView.{xml,brs}` (espaciado chips `182px` + póster `scaleToFit`), `EpisodeItem.xml` (`scaleToZoom`), `SearchView.xml`, `LoginView.xml`, `MusicPlayerView.xml` (`coverImg` `scaleToFit`) y `KrakenPlayerView.{xml,brs}` (`applySubAppearance()` usando nodos `Font` con `Inter-Bold.ttf` en lugar de `SystemFont`).
   - Validación: `0` ocurrencias de `SystemFont` o `scaleToFill` en todo `KrakenRoku/`, 14 archivos XML parseados sin error y todos los `findNode(...)` verificados.
4. **Bump de versión a `5.0.2.44.15`:**
   - `sw.js`, `services/offline_template.py`, `templates/index.html`, `KrakenTV/app/build.gradle.kts` (`tv=20015`, `mobile=10015`) y `KrakenRoku/manifest` (`build_version=41`).
5. **Despliegue realizado en red local:**
   - **Android TV (`192.168.68.59:5555`, `Smart TV`, `armeabi-v7a`):** instalado `KrakenTV.apk` vía `adb install -r -d` (`Success`) y app relanzada.
   - **Roku TV (`192.168.68.53`, `70" PHILIPS Roku TV`):** subido `KrakenRoku.zip` (`753,757 bytes`) vía sesión preautenticada HTTP Digest (`GET /plugin_install` → `POST /plugin_install`, `200 OK`, `Install Success.`), app activa `Kraken TV` (`id="dev"`, `version="5.0.41"`).

---

## 3. Archivos más intervenidos en la conversación

Basado en el registro de ediciones de toda la conversación (`transcript.jsonl`):

| Área | Archivo | Ediciones aprox. |
| :--- | :--- | :---: |
| Backend principal | `routes/api.py`, `routes/tv_api.py`, `routes/hls.py`, `routes/media.py` | `231`, `50`, `33`, `10` |
| Servicios backend | `services/library.py`, `services/offline_template.py`, `services/database.py`, `services/video_tagger.py`, `services/hls_transcoder.py`, `services/genre_engine.py`, `services/podcasts.py` | `35`, `25`, `24`, `16`, `7`, `6`, `6` |
| App / Configuración | `app_offline.py`, `config.py`, `state.py`, `utils.py`, `app.py`, `generar_dmg_mac.command` | `26`, `19`, `12`, `11`, `10`, `16` |
| Frontend Web / PWA | `templates/index.html`, `assets/js/library-render.js`, `assets/js/audio-player.js`, `assets/js/radar-remote.js`, `assets/js/video-catalog.js`, `assets/js/downloader-tools.js`, `sw.js`, `assets/js/video-player.js`, `assets/js/admin-settings.js`, `assets/offline.js` | `168`, `94`, `93`, `85`, `60`, `59`, `52`, `40`, `36`, `29` |
| Android (`KrakenTV/`) | `NativeTvHomeView.kt`, `MainActivity.kt`, `KrakenApi.kt`, `KrakenOfflineManager.kt`, `build.gradle.kts`, `PlayerActivity.kt` (+ nuevos `TvDesignTokens.kt`, `KrakenDownloadQueue.kt`, `KrakenDownloadForegroundService.kt`, `KrakenAudioForegroundService.kt`) | `52`, `28`, `14`, `10`, `8`, `6` |
| Roku (`KrakenRoku/`) | `MainScene.{xml,brs}`, `KrakenPlayerView.{xml,brs}`, `MovieDetailView.{xml,brs}`, `SynapseWizardView.{xml,brs}`, `SeriesDetailView.{xml,brs}`, `KrakenApiTask.brs`, `MusicPlayerView.{xml,brs}`, `SearchView.{xml,brs}`, `manifest` | `53`, `28+`, `25`, `13+`, `11+`, `10`, `7+`, `7`, `6` |

---

## 4. Artefactos y documentos de referencia en el repositorio

### Instaladores actuales en disco
- [Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.15.dmg](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.15.dmg) (`238M`, `.sha256` presente)
- [KrakenTV.apk](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/KrakenTV.apk) (`8.6M`)
- [KrakenMobile.apk](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/KrakenMobile.apk) (`8.6M`)
- [KrakenRoku.zip](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/KrakenRoku.zip) (`736K`)

### Reportes y auditorías previas en `GEMINI hallazgos/`
- `Auditoria_Codigo_y_Limpieza.md`
- `Auditoria_Seguridad_y_Modo_Fiesta_YT.md`
- `Hallazgos_APK_Movil_Menu_y_Artista.md`
- `Hallazgos_Offline_y_Reproduccion_2026-12-10.md`
- `Plan_Modularizacion_api_py.md`
- `Propuesta_Diseno_Roku_AndroidTV_y_APK.md`
- `Resumen_Cambios_Offline_v5.0.2.44.8_2026-12-10.md`
- Carpetas `Dinamic music/`, `temporada/`, `refactor interfaz/`

---

## 5. Reglas operativas, rutas de herramientas y cuidados técnicos

- **Seguridad del entorno:**
  - NO leer, escribir ni modificar `/Volumes/NAS EDER/...`, `/Volumes/Kingston/...` ni `~/Library/Application Support/Kraken Media Server/...`.
  - NO matar ni reiniciar `/Applications/Kraken Media Server.app` y NO ejecutar `tests/test_new_features.py`.
  - NO ejecutar `adb uninstall com.kraken.tv` en teléfonos con música offline descargada; usar siempre `adb install -r -d`.
- **Restricciones de código:**
  - NO sobrecargar nombres de métodos `@JavascriptInterface` en Kotlin (cada método expuesto al WebView debe ser único).
  - NO incrustar `JSON.stringify(...)` dentro de atributos inline HTML `on*=`.
  - Mantener compatibilidad cruzada **macOS (`darwin`)** y **Windows (`win32`)**.
  - Al desplegar a Roku con contraseña Digest (`rokudev`), usar sesión preautenticada (`GET /plugin_install` antes de `POST /plugin_install`) para evitar `curl: (55) Broken pipe` durante la subida multipart.
- **Rutas de herramientas locales:**
  - `JAVA_HOME=/Users/ederzu/Android/jdk17/Contents/Home`
  - `ANDROID_HOME=/Users/ederzu/Android/sdk`
  - `apksigner`: `/Users/ederzu/Android/sdk/build-tools/36.0.0/apksigner`
  - `adb`: `/Users/ederzu/Android/sdk/platform-tools/adb`
  - `node`: `/Users/ederzu/.local/bin/node`
  - Python venv (con `PIL` y `requests`): `/Users/ederzu/Desktop/Kraken Media Server/venv/bin/python`
  - Build DMG: `KRAKEN_NO_OPEN_DIST=1 bash ./generar_dmg_mac.command <version>`

---

## 6. Siguientes pasos pendientes / por validar en uso real

1. **Actualizar servidor en Mac** instalando `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.15.dmg`.
2. **Probar en Android TV (`192.168.68.59`)** con el servidor ya actualizado:
   - Cambio de pista de audio a mitad de película (verificar seekbar con duración completa y subtítulos `.srt` sincronizados).
   - Botón `↺ Desde el inicio` en una película/episodio con progreso guardado.
   - Revisar `ScaleType.FIT_CENTER` y selector previo `Audio: Auto` en ficha.
3. **Instalar `KrakenMobile.apk` en el celular Android** (vía USB/ADB inalámbrico o `/descargar-apk`) y validar:
   - Reproducción offline `.m4a` vía servidor loopback `127.0.0.1` sin `StallTimeout` ni `TypeError ... gain`.
   - Carátula en notificación/pantalla de bloqueo (`v5.0.2.44.13+`).
   - Descargas en segundo plano estilo Spotify.
4. **Probar en Roku TV (`192.168.68.53`, `v5.0.41`):**
   - Tipografía `Inter` y proporciones `scaleToFit`/`scaleToZoom` en todas las vistas secundarias (Música, Series, Episodios, Buscar, Sinapsis, Login, Reproductor).
   - Selector de audio previo y dentro de `KrakenPlayerView`, tamaño de subtítulos (`Normal` / `Grande` con `Inter-Bold.ttf`) y refresco de *Continuar viendo* al salir.
5. **Pendientes opcionales para futuras fases:**
   - Redescarga/limpieza del lote auditado de falsos MP3 320 kbps (`para_redescargar.txt` / `rutas_viejas.txt`) si aún no se ejecutó.
   - Continuar modularización de `routes/api.py` según `GEMINI hallazgos/Plan_Modularizacion_api_py.md`.
   - Evaluar `KrakenMS.apk` antiguo en la raíz (`Dec 10`) y limpiar `.dmg` viejos en `dist/` (`v5.0.2.44.13`, `v5.0.2.44.14`) si ya no se necesitan.
