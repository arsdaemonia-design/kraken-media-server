# 🐙 Kraken Media Server — Documentación Técnica por Archivo (`v5.0.2.38` → `v5.0.2.39`)

Este documento resume **archivo por archivo** todo lo que se construyó, corrigió y empaquetó al cerrar **Fase 1 (Web + Servidor + macOS)** y **Fase 2 (Android TV + Roku + Podcasts + Modo Niños)**. Está pensado como mapa de referencia rápida para entender el código actual antes del refactor modular de la próxima semana.

---

## 1. Resumen Ejecutivo y Entregables Compilados (`v5.0.2.39`)

| Plataforma / Artefacto | Versión | Archivo de Salida | Estado |
| :--- | :--- | :--- | :--- |
| **macOS App & Instalador** | `v5.0.2.39` | `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.39.dmg` (`237 MB` + `.sha256`) | Compilado, firmado, smoke-test OK y `hdiutil verify VALID` |
| **Android TV** | `v5.0.2.39` (`versionCode 12`) | `KrakenMS.apk` (`8.6 MB`) | Compilado con Gradle e instalado en `192.168.68.56:5555` |
| **Roku TV** | `build_version=38` | `KrakenRoku.zip` (`266 KB`) | Empaquetado y desplegado en `192.168.68.55` |
| **Suite de Pruebas Automáticas** | — | 9 archivos `tests/test_*.py` | **72 / 72** pruebas pasando (`OK` en `2.297 s`) |

### Las 6 grandes líneas de cambio de esta etapa
1. **3 Bóvedas Contextuales (`MÚSICA | VIDEO | LIBROS`) + Bóveda OST Nerd (`Videojuegos / Anime / Cine & Series`)** con menú lateral y barra inferior móvil adaptables.
2. **Watchlist (`🔖 Por ver`)** sincronizada entre Web, Android TV y Roku TV (con auto-limpieza al terminar un título).
3. **Motor de Podcasts RSS + Apple Top Charts reales**: combina ranking público por país/categoría (`#1..#6 Recomendados · Más Escuchados`) + lista completa, lector XML tolerante a fallos, caché condicional `ETag`/`Last-Modified` y guardado de progreso por episodio.
4. **Soporte `.nfo` de tinyMediaManager/Kodi + Protección `metadata_locked`**: lee fichas y `poster`/`fanart` locales sin sobreescribir tus ediciones manuales.
5. **Modo Niños estricto (estilo Netflix Kids) + Toggle rápido `👶 NIÑOS`**: normalización de clasificaciones internacionales en SQLite + herramienta 1-clic **👶 Reparar Clasificaciones** y filtrado unificado en Web, `Seguir viendo`, Android TV y Roku (`Sinapsis` y `Similares` incluidos).
6. **Pulido móvil, reproductor fullscreen y estética Moonfin OLED en TVs**: letras karaoke inline animadas con auto-scroll y actualización al cambiar de pista, barra móvil limpia sin buscador fijo, bloqueo vertical automático en celulares (con horizontal automático al abrir video) y nuevo logo Kraken en Android TV.

---

## 2. Mapa de Arquitectura Actual

```mermaid
flowchart LR
    DB[("SQLite: kraken.db<br/>(media, user_watchlist,<br/>user_podcasts, user_progress)")]
    SVC["Servicios (services/)<br/>podcasts.py · nfo_reader.py<br/>video_tagger.py · library.py<br/>database.py · offline_template.py"]
    API["Blueprints Flask (routes/)<br/>api.py · tv_api.py · media.py · hls.py"]
    WEB["Web PWA (templates/ + assets/ + sw.js)<br/>Móvil · Tablet · Desktop · Offline"]
    ATV["Android TV (KrakenTV/)<br/>Kotlin + ExoPlayer"]
    ROKU["Roku TV (KrakenRoku/)<br/>BrightScript + SceneGraph"]

    DB <--> SVC
    SVC <--> API
    API <--> WEB
    API <--> ATV
    API <--> ROKU
```

---

## 3. Backend — Servicios (`services/`) archivo por archivo

### `[NUEVO]` `services/podcasts.py` (494 líneas)
Motor 100 % local para descubrimiento de podcasts y lectura de feeds RSS (sin servidores intermedios ni descargas de MP3; los episodios se reproducen directo desde la URL del creador).
- **`PODCAST_DISCOVERY_PRESETS`**: mapa de categorías (`top_mx`, `terror`, `comedia`, `historia`, `ciencia_tech`, `cine_cultura`) con términos de búsqueda e IDs oficiales de géneros de Apple Podcasts (p. ej. `terror` fusiona `1483` Ficción/Paranormal + `1488` True Crime).
- **`fetch_apple_top_podcasts(genre_ids, country, limit)`**: consulta los feeds RSS/JSON públicos de Apple Top Charts (`itunes.apple.com/{cc}/rss/toppodcasts/.../json`), intercala resultados si hay varios géneros, resuelve los `feedUrl` reales en lote mediante `itunes.apple.com/lookup?id=...` y cachea 60 minutos en `_CHARTS_CACHE` para evitar rate-limits.
- **`search_itunes_podcasts(...)` y `discover_podcasts(...)`**: combina el Top Chart del género (generando `recommended[:6]` con campo `rank`) más la búsqueda por término/categoría (generando `items` completos y deduplicados por `feed_url`). Caché de búsqueda de 30 min (`_SEARCH_CACHE`).
- **`_sanitize_xml_text()`, `parse_rss_xml()`, `fetch_and_parse_rss()`**: limpia BOM, caracteres de control y `&` sin escapar en XMLs rotos; parsea RSS 2.0 + namespace `<itunes:...>`; valida redirecciones con protección SSRF; limita descarga a `5 MB` y usa `ETag` / `Last-Modified` (`304 Not Modified`) sobre caché de 15 min (`_RSS_CACHE`).

### `[NUEVO]` `services/nfo_reader.py` (322 líneas)
Lector automático de metadatos locales generados por **tinyMediaManager** o **Kodi**.
- **`parse_video_nfo_and_artwork(video_path, thumbnails_folder)`**:
  - Busca `<pelicula>.nfo`, `movie.nfo` y `tvshow.nfo` / `episode.nfo`.
  - Extrae título, título original, año, sinopsis, tagline, géneros, directores, reparto, colección (`<set>`), puntuación (`<rating>`), `tmdbid` y `<trailer>`.
  - Normaliza países al código ISO de 2 letras (`_normalize_country_code`, p. ej. `México → MX`).
  - Normaliza `<mpaa>` / `<certification>` usando `normalize_rating()` de `services/video_tagger.py`.
  - Si se pasa `thumbnails_folder`, detecta `poster.jpg` / `fanart.jpg` / `backdrop.jpg` locales y los copia con nombre determinista `custom_poster_<hash>.jpg` y `custom_backdrop_<hash>.jpg` para servirlos desde `/caratula/...`.

### `[NUEVO]` `services/offline_template.py` (136 líneas)
Generador de la versión portable offline (`app_offline.py`) a partir de `templates/index.html`.
- Inyecta el botón **`#btn-offline-save`** anclado exactamente después de `id="fp-btn-lyrics-action"` dentro del reproductor fullscreen (`#fullscreen-player`), evitando el bug previo donde aparecía un botón duplicado gigante en la barra de escritorio.

### `[MODIFICADO]` `services/database.py` (1,530 líneas)
- **`_ensure_phase1_tables_and_columns(conn)`**:
  - Crea de forma idempotente las tablas `user_watchlist`, `user_podcasts`, `user_podcast_progress` y sus índices.
  - Agrega en `media` las columnas `metadata_locked INTEGER DEFAULT 0` y `tmdb_trailer TEXT DEFAULT NULL`.
  - Ejecuta una pasada ligera al arranque sobre `media.tmdb_rating` usando `normalize_rating()` para limpiar formatos sucios (`"Rated R for..."` → `"R"`, `"Not Rated"` → `NULL`, etc.) sin tocar filas con `metadata_locked = 1`.

### `[MODIFICADO]` `services/video_tagger.py` (1,033 líneas)
- **`normalize_rating(rating)`**: unifica certificaciones TMDB, MPAA, RTC México, TV y europeas a una escala consistente (`G`, `PG`, `B-15`, `PG-13`, `TV-14`, `16+`, `R`, `18+`, `NC-17`) o `None` si es `NR` / `Not Rated` / `Unrated`.
- **`is_kid_safe_video(item)`**: motor único compartido por Web y TV con lógica **Netflix Kids**:
  1. Bloqueo duro por `is_adult`, rutas `+18/xxx/hentai` o texto `UNRATED`/`NOT RATED`.
  2. Bloqueo duro por rating no infantil (`PG-13`, `B-15`, `TV-14`, `16+`, `R`, `18+`, `NC-17`).
  3. Bloqueo duro por géneros oscuros (`Terror`, `Horror`, `Thriller`, `Suspense`, `Suspenso`, `Crimen`, `Bélica`, `War`, `Erótico`, `Gore`, `Slasher`).
  4. Bloqueo duro por `tmdb_keywords` sensibles (`gore`, `slasher`, `hentai`, `ecchi`, `nudity`, `torture`, etc.).
  5. **Señal positiva obligatoria**: solo pasa si tiene género familiar explícito (`Familia/Kids/Infantil`), o rating `G`/`PG` limpio, o es archivo local sin TMDB dentro de carpeta infantil (`Infantil/Caricaturas/Disney/...`). Con esto dejan de colarse películas sin rating como *4bia*, *8 Mile*, *99 Moons* o animes adultos como *A Kite*.

### `[MODIFICADO]` `services/library.py` (1,100 líneas)
- **`_upsert_media_file(...)` y escaneo delta**: integran `parse_video_nfo_and_artwork()` respetando `CASE WHEN COALESCE(media.metadata_locked, 0) = 1` para no sobrescribir carátulas ni metadatos bloqueados manualmente.
- **Fix de auditoría (`v5.0.2.39`)**: inicializa `vm_resolution`, `vm_codec`, `vm_audio_codec` y `vm_audio_channels` antes de `if video_meta:` para evitar `UnboundLocalError` al indexar archivos de audio nuevos.
- **`generar_biblioteca_viva(owner_email)`**: expone `in_watchlist`, `metadata_locked` y `tmdb_trailer` en cada ítem servido al cliente web.

---

## 4. Backend — Rutas HTTP (`routes/`) archivo por archivo

### `[MODIFICADO]` `routes/api.py` (13,319 líneas)
- **Watchlist (`🔖 Por ver`)**: `GET /api/watchlist`, `POST /api/watchlist/toggle`, y limpieza automática cuando `/api/progress` marca un video como visto/terminado.
- **Podcasts**: `GET /api/podcasts/search` (devuelve `recommended` + `items`), `GET /api/podcasts/subscriptions` (suscripciones + episodios en progreso), `POST /api/podcasts/subscribe`, `POST /api/podcasts/unsubscribe`, `GET /api/podcasts/feed`, `POST /api/podcasts/progress`.
- **Ficha manual & arte**: `/library/update_video_meta` soporta `metadata_locked`; `POST /api/video/upload_artwork` permite subir póster o backdrop personalizado y bloquea automáticamente la ficha.
- **Modo Niños & reparación de DB**:
  - `filtrar_contenido_kid_mode(data)` ahora delega directamente en `is_kid_safe_video(f)`.
  - `build_continue_watching_items()` incluye `tmdb_keywords` (protegido con `PRAGMA table_info`) y `GET /api/progress/continue-watching` aplica el filtro cuando `?kid=1` o la cuenta tiene `is_kid_mode = 1`.
  - **`POST /api/admin/repair_kid_classifications`**: endpoint para SuperAdmin/PIN que normaliza ratings viejos, lee `.nfo` locales faltantes, agrupa por `(folder_type, tmdb_id)` único para consultar TMDB en paralelo (`ThreadPoolExecutor`) y devuelve el conteo real de títulos aptos para niños.
  - `auto_tag_library_videos` (Fase 2) también normaliza ratings y respeta `metadata_locked = 0`.
- **Letras & Radio Artista**: `/lyrics/<path>` ya no se conforma con letras planas incrustadas en `.m4a`/`.mp3` si no tienen timestamps — consulta LRCLIB para intentar conseguir versión karaoke sincronizada; se añadió alias `/api/radio/artist/<artist_name>`.
- **Orientación PWA dinámica (`GET /manifest.json`)**: detecta `User-Agent` para servir `"orientation": "portrait"` en teléfonos y `"orientation": "any"` en tablets y escritorio.

### `[MODIFICADO]` `routes/tv_api.py` (2,056 líneas)
- **`_tv_user_context()`**: detecta modo niños desde `users.is_kid_mode`, query `?kid=1` y JSON POST `"kid": true` (para Sinapsis).
- **Filtrado unificado con `is_kid_safe_video`**: aplicado en `tv_library_page` (`/api/tv/library`), `tv_backdrop` (`/api/tv/backdrop/<id>`), `tv_similar_titles` (`/api/tv/similar/<id>`), `tv_series_episodes` (`/api/tv/episodes`), `tv_continue_watching` (`/api/tv/continue-watching`) y `_tv_load_unique_video_pool` (`/api/tv/synapse`).
- **Watchlist TV & OST Nerd**: añade `/api/tv/watchlist`, `/api/tv/watchlist/toggle` y soporte `?section=nerd` en `/api/tv/music/library`.

### `[MODIFICADO]` `routes/media.py` (274 líneas)
- **`serve_file()`**: corrige el filtro de seguridad de rutas para que archivos/álbumes que empiezan con `...` (como `...Baby One More Time.mp3`) sí se puedan reproducir, manteniendo bloqueados (`403`) los archivos ocultos Unix (`.DS_Store`, `._*`, `.git`, `.`, `..`).

---

## 5. Frontend Web & PWA (`templates/`, `assets/`, `sw.js`) archivo por archivo

- **`templates/index.html` (1,969 líneas)**:
  - Menú lateral contextual en 3 modos (**MÚSICA | VIDEO | LIBROS**) moviendo herramientas administrativas (`Explorador`, `Descargar`, `Offline Files`, `Duplicados`) al Account Drawer.
  - Botón rápido **`👶 NIÑOS`** (`#nav-video-kids`) en el sidebar de Video.
  - Barra superior móvil simplificada: Fila 1 muestra título + botones compactos (*Funnel Video*, *Lupa Video*, *Ordenar*, *Selector múltiple*, *Play*); `#mobile-search-row` queda oculto en Audio Home y solo se abre desde *Buscar* o *Podcasts*.
  - `#mobile-bottom-nav` contextual (Audio: *General / Buscar / Fiesta*; Video: *General / Por ver / Favoritos / Sinapsis*).
  - Eliminados `#btn-shuffle` y `#btn-loop` de la barra mini móvil; tarjetas scrolleables en `#fullscreen-player` (`#fp-inline-lyrics-body` ampliado a `max-h-64 sm:max-h-72`); botón `#btn-repair-kids` (*👶 Clasificar Niños*); `#phone-portrait-lock-overlay` para celulares en horizontal sin video; cache-busting actualizado a `?v=5.0.2.39`.
- **`[NUEVO]` `assets/js/podcasts.js` (623 líneas)**:
  - Maneja `_podState`, los 8 cuadrados OLED de descubrimiento, búsqueda Apple en vivo, modal *Agregar RSS*, suscripciones y episodios en progreso.
  - Dibuja doble estante (**⭐ Recomendados · Más Escuchados** `#1..#6` + **📋 Lista Completa**) y el estante **🔥 Los Más Escuchados en México** en la portada de Podcasts.
- **`assets/js/audio-player.js` (2,636 líneas)**:
  - Aislamiento de podcasts con `_podcastAudioEl` fuera de WebAudio CORS (corrigió pausa de `togglePlay()` y error de carátula en `syncFullscreenPlayerCover()`).
  - **`syncFullscreenPlayerMetadata()`**: actualiza título, artista, calidad de audio, corazón (`#fp-like`), carátula y tarjeta de letra/cola en cuanto cambia la canción con el modal fullscreen abierto.
  - **`_updateInlineLyricsProgress()`**: anima la línea activa (`.fp-lyric-line.is-active`), hace auto-scroll suave tanto en letras sincronizadas `.lrc` como estimación proporcional en letras planas, y respeta una pausa de 4 s si el usuario scrollea con el dedo/rueda; siempre abre el modal en `scrollTop = 0`.
- **`assets/js/library-render.js` (3,699 líneas)**:
  - Rediseña las píldoras de Audio (`Todo | Música | OST Nerd | Podcasts | Audiolibros`) con íconos FontAwesome (`updateAudioSectionNav()`).
  - Controla la visibilidad contextual de `#mobile-search-row` y `#btn-mobile-search-toggle`.
  - Corrige click en artistas agrupados (`verArtista`) con fallback local si falla Last.fm/Spotify y fallback local en `crearRadioArtista()`.
  - Pasa `?kid=1` a `/api/progress/continue-watching` en `appendContinueWatchingSection()`.
- **`assets/js/state.js` (641 líneas)**:
  - Persiste y sincroniza `quickKidMode` (`toggleQuickKidMode()`), `toggleMobileSearchRow()`, `isPhoneViewportDevice()` y `applyPhoneOrientationPolicy()` (vertical en teléfonos, libre en tablets y horizontal automático al reproducir video).
- **`assets/js/video-player.js` (2,754 líneas) y `assets/js/app-init.js` (390 líneas)**:
  - Integran `applyPhoneOrientationPolicy(true)` al entrar en `playVideoMode()` y `applyPhoneOrientationPolicy(false)` (junto con `document.exitFullscreen()` si aplica) al salir en `exitVideoMode()`.
- **`assets/js/video-catalog.js` (3,029 líneas), `hero_series.js` (1,069 líneas), `tag-editor.js` (1,282 líneas), `admin-settings.js` (3,111 líneas), `downloader-tools.js`**:
  - Filtro de Watchlist `🔖 Por ver` y chip removible `👶 Modo Niños ✕` (`video-catalog.js`).
  - Renderizado de Hero con ficha manual sin `tmdb_id` y prioridad a backdrops locales personalizados (`hero_series.js`).
  - Mapeo correcto de `poster_path`/`backdrop_path` en buscador TMDB manual y nueva función `repararClasificacionesNinos()` (`tag-editor.js`).
  - Tarjeta **👶 Reparar Clasificaciones** dentro de *Configuración → Contenido Adulto* (`admin-settings.js`) y etiqueta de etapa `kid_classify` (`downloader-tools.js`).
- **`assets/css/kraken.css` (1,994 líneas) y `sw.js` (317 líneas)**:
  - Nuevos estilos `.audio-vault-pill` glass OLED, `.fp-lyric-line` / `.is-active` / `.is-past`, y `@media (orientation: landscape)` `#phone-portrait-lock-overlay` restringido estrictamente a pantallas táctiles de tamaño celular (`max-height: 500px`, `max-width: 980px`).
  - `sw.js` actualizado a `VERSION = '5.0.2.39'` incluyendo `/assets/js/podcasts.js` en `APP_SHELL`.

---

## 6. Clientes de TV (`KrakenTV/` y `KrakenRoku/`) archivo por archivo

### Android TV (`KrakenTV/`)
- **`KrakenTV/app/src/main/java/com/kraken/tv/KrakenApi.kt` (808 líneas)**: añade endpoints `watchlistKeys()`, `toggleWatchlist()`, soporte `?section=nerd` en `musicLibraryPage()`, y propaga `kidMode` (`?kid=1` / JSON `kid: true`) en `libraryPage`, `continueWatching`, `similarVideos` y `fetchSynapse`.
- **`KrakenTV/app/src/main/java/com/kraken/tv/NativeTvHomeView.kt` (3,785 líneas)**: estética Moonfin OLED con fondo ambiental (`ambientBackdropView`), Hero de `370dp` con píldoras Frost codificadas por color (`gold`/`cyan`/`emerald`/`slate`), secciones laterales `Por ver`, `OST Nerd` y `Niños: OFF/ON` propagado también al diálogo de detalle y al wizard de Sinapsis.
- **Iconos y versión (`KrakenTV/app/src/main/res/...` + `build.gradle.kts`)**: sustituye íconos XML viejos por PNGs generados desde `assets/kraken-1024.png` (`banner_320x180.png`, `ic_launcher.png`, `ic_kraken_icon.png`, `ic_kraken_logo.png`) y sube a `versionCode = 12`, `versionName = "5.0.2.39"`.

### Roku TV (`KrakenRoku/`)
- **`KrakenRoku/components/MainScene.xml` y `MainScene.brs` (1,859 líneas)**: backdrop full-bleed `1920x720` detrás de barra lateral translúcida esmeralda, pill de encabezado ampliada (`304px`) para evitar truncado, categorías `Por ver`, `OST Nerd` y `Niños: OFF/ON` sincronizados con `MovieDetailView` y `SynapseWizardView`.
- **`KrakenRoku/components/tasks/KrakenApiTask.brs` (759 líneas)**: añade soporte de Watchlist, música `?section=nerd` y parámetro `kidMode` en catálogo, `continue-watching`, `similar` y `synapse`.
- **`MovieDetailView.xml/brs`, `SynapseWizardView.xml/brs`, `PosterItem.xml/brs`, `generate_assets.py`, `manifest`**: tarjetas con marco/escala, píldoras Frost con color, botón `+ Por ver`, campo `<field id="kidMode" />` en vistas hijas y `build_version=38`.

---

## 7. Pruebas y Empaquetado

- **`[NUEVO]` `tests/test_phase1_vaults_watchlist_podcasts_nfo.py` (569 líneas)**: valida Watchlist Web/TV + auto-limpieza al finalizar, `.nfo` + arte local + protección `metadata_locked`, parser RSS y suscripción/progreso de Podcasts, Top Charts de Apple (mock HTTP), `normalize_rating` + `is_kid_safe_video` + `/api/admin/repair_kid_classifications`, filtro Modo Niños en `/biblioteca?kid=1` y `/api/tv/library?kid=1`, y `/manifest.json` por User-Agent (teléfono vs tablet).
- **Comando de verificación completa (72 tests)**:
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
- **`Kraken.spec`, `KrakenOffline.spec`, `generar_dmg_mac.command`**: actualizados con los módulos nuevos (`services.podcasts`, `services.nfo_reader`, `services.offline_template`, `podcasts.js`) y versión por defecto `5.0.2.39`.

---

## 8. Mapa Base para el Refactor Grande (Próxima Semana)

Los 4 archivos más grandes del repositorio concentran casi la mitad de la complejidad y son los mejores candidatos para dividir sin cambiar rutas públicas ni romper tests:

| Archivo Actual | Líneas | División Modular Sugerida |
| :--- | :---: | :--- |
| `routes/api.py` | **13,319** | `routes/auth_routes.py`, `routes/library_routes.py`, `routes/music_radio_routes.py`, `routes/lyrics_routes.py`, `routes/podcasts_routes.py`, `routes/watchlist_routes.py`, `routes/video_meta_routes.py`, `routes/admin_routes.py`, `routes/party_routes.py` |
| `KrakenTV/.../NativeTvHomeView.kt` | **3,785** | `TvSidebarView.kt`, `TvHeroBar.kt`, `TvMovieDetailDialog.kt`, `TvMusicScreen.kt`, `TvSynapseDialog.kt`, `TvThemeStyles.kt` |
| `assets/js/library-render.js` | **3,699** | `nav-chrome.js`, `audio-home-render.js`, `audio-list-render.js`, `artist-album-modals.js`, `video-continue-watching.js` |
| `assets/js/admin-settings.js` | **3,111** | `account-drawer.js`, `admin-users-invites.js`, `admin-dashboard.js`, `admin-adult-kids.js` |

---

## 9. Pendientes Anotados para el Refactor

- **Rotación horizontal de video en PWA Android (`/manifest.json` + `assets/js/state.js` + `assets/js/video-player.js`)**:
  - Problema detectado: en la PWA instalada en Android, `"orientation": "portrait"` en `/manifest.json` (`routes/api.py`) bloquea la app a nivel de sistema operativo e impide girar la pantalla al ver una película (en Chrome normal sí gira).
  - Solución planeada: cambiar `/manifest.json` a `"orientation": "any"`, mantener el bloqueo visual en vertical fuera de video con `#phone-portrait-lock-overlay`, y en `applyPhoneOrientationPolicy(true)` (`state.js`) usar `ori.unlock()` al abrir video y bloquear `'landscape'` únicamente al entrar en pantalla completa (`fullscreenchange`).
