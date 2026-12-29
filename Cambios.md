# Kraken Media Server - DocumentaciÃ³n

## Â¿QuÃ© es Kraken?

Kraken es un servidor multimedia local con modo online/offline. Permite:
- Reproducir mÃºsica y videos desde tu biblioteca local
- Descargar contenido de YouTube, Spotify y otras fuentes
- Streaming de video via HLS con transcodificaciÃ³n
- Modo offline con PWA
- Acceso via LAN o Cloudflare tunnel

## Versión Actual
- **v5.0.2.44.30** (2026-12-29)
  - Lo que se borra de la biblioteca va a la Papelera: una canción, varias o una carpeta. Si no se puede, el archivo se queda y se explica por qué.
  - Duplicados: en lote solo se seleccionan copias idénticas, y el servidor las compara de nuevo justo antes de borrar.
  - Duplicados: se sugiere conservar la copia de mejor calidad, se puede cambiar, y sus playlists, favoritos e historial pasan a ella.
  - Duplicados: se respetan títulos como "7 Years" o "Live Forever" y los escritos en japonés, coreano o cirílico, y las sugerencias descartadas no vuelven.
- **v5.0.2.44.29** (2026-12-29)
  - Corregir portadas: busca la oficial de una canción, de varias o de toda la biblioteca, enseña antes y después, y se puede deshacer.
  - Las portadas de Deezer e iTunes solo se aceptan si coinciden el artista y el título, y se guardan a mayor tamaño (hasta 1080 px).
- **v5.0.2.44.28** (2026-12-29)
  - Al actualizar, la web y la app usan el código nuevo desde la primera vez; antes la primera apertura podía seguir con el de la versión anterior.
  - Al controlar otro aparato, la barra verde del reproductor avanza junto con la canción y el volumen ya no queda cortado.
  - La tarjeta para historia usa la misma portada que el reproductor.
- **v5.0.2.44.27** (2026-12-29)
  - Menú de usuario rediseñado: accesos grandes para dispositivos, sin conexión, carpetas y ecualizador, y sin entradas repetidas.
  - Ecualizador de música con siete bandas y ajustes listos; se guarda en cada dispositivo.
  - Explorador de carpetas nuevo: portadas, tamaño, orden, y reproducir o mezclar una carpeta completa.
  - Cabecera de Música y Video más compacta, con todos los filtros en un mismo estilo.
  - Mixes de video sin portadas repetidas ni duplicar las filas de temas y directores; países al final y diez banderas nuevas.
  - Fila **Tus playlists** en el inicio de Música, cabecera propia en cada playlist y buscador para añadir canciones.
  - Selección múltiple nueva: funciona en inicio, artistas, carpetas, playlists, películas y episodios, con botones grandes y sin recargar la vista.
  - Dentro de una playlist, la barra superior solo deja volver, buscar, ordenar y seleccionar.
  - Playlists en el celular con portada grande y canciones en lista; la flecha de descarga muestra el avance y queda verde al terminar.
  - Una playlist vacía ya muestra sus botones para añadir canciones o borrarla.
  - Al controlar otro aparato, las radios de artista, Radio Kraken y el botón de reproducir de un artista suenan allá, también en las TVs. Los maratones de video mandan la lista completa a la Mac, la web y el teléfono.
  - El gorro navideño del logo ya no sale cortado.
  - Inicio de Música sin cajas: todas las filas empiezan en la misma línea y con el mismo título.
  - Artistas del día, radios y mixes usan la misma tarjeta que las playlists.
  - Página del artista rediseñada, con reproducir, mezclar, radio y reproducir cada álbum.
  - Configuración: Servidor y Rutas, Usuarios, Invitaciones y Bóveda +18 se veían apretadas en PC; corregido.
  - La lista de temporada busca palabras completas y ya no mira el nombre del artista ("Cartel de Santa" no es Navidad).
  - La app de escritorio conserva sus ajustes y la sesión al cerrarla; antes se registraba como un dispositivo nuevo en cada arranque.
  - El Radar junta los navegadores apagados repetidos y sin nombre propio.
  - Menú de canción rediseñado, con cola, playlist, favorita y reproducir a continuación.
  - La vista previa de los videos muestra 10 segundos sin sonido. El fragmento se crea la primera vez y se guarda, con un máximo de 500 MB para todos.
  - La ficha de una película ya no deja la biblioteca debajo; al regresar vuelve al mismo punto.
- **v5.0.2.44.26** (2026-12-26)
  - La consola ya no se llena de avisos "unhandled incoming priority event", que solo indicaban conexiones cerradas.
  - Los enlaces compartidos y los invitados sin cuenta vuelven a recibir canciones y videos que no necesitan conversión.
  - Las portadas buscadas también se guardan dentro de los `.m4a`.
- **v5.0.2.44.25** (2026-12-26)
  - Reproductor de música a pantalla completa rediseñado: portada más grande, barra superior fija y sin barras de desplazamiento a la vista.
  - La letra se ve mucho más grande, en el reproductor y a pantalla completa, y tocar un verso salta a él también al controlar otro aparato.
  - Tarjeta para historia: versos a gran tamaño (de 1 a 6), logo de Kraken y botones de descargar y compartir siempre visibles.
  - **Estado del servidor** sustituye al Dashboard: avisos, lo más reproducido en 7 días y la fecha en la actividad. Con el disco desconectado ya no muestra el espacio de otro disco.
  - Código en dos pasos por cuenta, con códigos de recuperación, y registro de accesos para el administrador.
  - Cambiar la contraseña pide la actual.
  - **Poner la biblioteca al día** reúne los etiquetadores en un solo panel, con progreso y botón para detener. Dos procesos ya no se pisan.
  - Las playlists pueden empezar con favoritas, lo más escuchado, un género o un artista.
  - Adornos de temporada nuevos, con movimiento propio en cada una.
  - Panel de descargas rediseñado: resultados más claros, progreso siempre visible y botón Descargar fijo, también en el celular.
  - Descargas: reintentos automáticos, nunca se guarda un video incompleto, errores explicados en español y vuelta atrás si una actualización de motores falla.
  - Al completar videos, los títulos +18 se ocultan en el momento.
  - Corregir géneros respeta las canciones bloqueadas, conserva la fecha de las canciones y se detiene si no hay internet.
  - Sincronizar avisa si el disco de la biblioteca no está conectado.
- **v5.0.2.44.24** (2026-12-26, Roku build 50)
  - La lista fija de dispositivos está en el Radar; **Vincular TV** solo conecta pantallas.
  - Solo el administrador ve y controla dispositivos de otras personas.
  - El reproductor de música refleja y maneja lo que suena en el dispositivo controlado.
  - El chat y las reacciones de las Salas aparecen sobre el video, también en pantalla completa y en Roku.
  - Una Sala abierta desde el celular toma el video de la pantalla que controla.
- **v5.0.2.44.23** (2026-12-26)
  - Los archivos temporales de video se borran también al cerrar la pestaña o salir de un enlace compartido.
  - Con menos de 5 GB libres no se empiezan conversiones nuevas y se muestra un aviso.
  - README y guía de usuario reescritos.
- **v5.0.2.44.22** (2026-12-26, Roku build 49)
  - Colecciones por país, director y tema en web, Android TV y Roku.
  - Lista de dispositivos por cuenta y control remoto con confirmación.
  - Administrar depende del rol; el PIN solo muestra contenido +18.
  - Corregidas la selección de música atrapada y la entrada de invitados a Salas ya empezadas.
- **v5.0.2.44.21** (2026-12-26, Roku build 48)
  - El servidor ya no se bloquea al abrir y cerrar pestañas, y los avisos en vivo llegan.
  - Catálogo completo de las TVs en una sola petición, pantallas de carga y botón Volver en el reproductor web.
  - Las órdenes del control remoto funcionan en Roku.
- **v5.0.2.44.18 a .20** (2026-12-25 y 26)
  - Rediseño de Android TV y Roku, y revisión de los reproductores, HLS, música y mixes.
- **v5.0.2.44.17** (2026-12-25)
  - Calidad de video y ahorro de datos en música, enlaces para compartir video y Salas de Cine para amigos sin cuenta.
- **v5.0.2.37** (2026-11-28)
  - **Dashboard en Vivo 2.0: Actividad Global y Control Remoto de Streams (`state.py`, `services/database.py`, `routes/api.py`, `routes/hls.py`, `routes/media.py`, `routes/tv_api.py`, `assets/js/admin-settings.js`, `assets/js/video-player.js`, `assets/js/audio-player.js`, `assets/js/radar-remote.js`, `KrakenTV/`)**:
    - **Actividad Global Reciente (`user_activity_log` + `record_user_activity()`):** nueva tabla SQLite con retención acotada (1,000 filas) y deduplicación para auditar reproducciones (`play_audio` / `play_video` con dispositivo y modo Direct Play vs HLS), inicios de sesión web/TV QR (`login`), aperturas de enlaces compartidos (`share_open`), creación de salas (`watch_party`) y cortes administrativos (`stream_stopped`), filtrables en el Dashboard por tipo de evento y usuario sin perder posición ni menú activo en los auto-refrescos de 5 s.
    - **Detección de sesiones HLS huérfanas y Detención Individual / Global (`POST /api/admin/streams/stop` y `/stop-all`):** correlación por `caller_sid` y `rel_path` entre Web/TV/Roku y `HLS_SESSIONS` + `WATCH_PARTY_ROOMS`; botones **Detener** (por `stream_key`) y **Detener Todos** que matan el FFmpeg activo, limpian temporales, revocan `STREAM_TOKENS` y Direct Play HTTP 206 (`REVOKED_STREAM_KEYS` por token, usuario y `media_ip`), cierran salas Watch Party anfitrionas y envían `admin_force_stop_` (JSON) a Web y `KrakenTV` (con fallback `pause` + `msg_` para clientes TV/Roku instalados).
  - **Letras Karaoke `.lrc`, Story Cards HD `.jpg` en Canvas 2D y Enlaces `/share/<token>` (`routes/api.py`, `assets/js/lyrics-share.js`, `templates/share_player.html`, `templates/index.html`, `sw.js`)**:
    - **Karaoke & Editor LRCLIB:** soporte unificado de `.lrc` *sidecar* + tags incrustados (MP3/M4A/FLAC/OGG/OPUS), buscador manual `/api/lyrics/search`, editor en cajón lateral con guardado que preserva timestamps o limpia `.lrc` obsoleto si se guarda letra plana, control de desfase (`-0.5s / 0.0s / +0.5s`) y controles móviles integrados.
    - **Story Cards HD `1080×1920` en Canvas 2D (JPG):** reemplazo definitivo de `html2canvas.min.js` por un renderizador nativo Canvas 2D en 3 temas (`blur`, `oled`, `neon`) con modos *Portada* y *Letras*, selector de fragmentos y compartición nativa o descarga directa `.jpg`.
    - **Compartir `/share/<token>` mejorado:** modal unificado con código QR, pestaña **Mis enlaces activos** (vistas y revocación `COLLATE NOCASE`), barra de progreso táctil, OS Media Session y metadatos OpenGraph sin dependencias externas.
  - **Diagnóstico Preciso Spotify Web API 2026 (`routes/api.py`, `assets/js/downloader-tools.js`, `templates/index.html`)**:
    - Verificación de OAuth vía `/v1/me/playlists?limit=1` (más scope `user-read-private` en nuevos OAuth), distinción clara entre playlists ajenas bloqueadas por Spotify Development Mode (`foreign_playlist`) vs credenciales/OAuth inválidos (`api_forbidden`), e insignia sincronizada de estado API tanto en el comparador como en el panel principal del Descargador.
  - **Blindaje de Seguridad Integral (`routes/api.py`, `routes/media.py`, `routes/hls.py`, `assets/js/audio-player.js`, `assets/js/video-player.js`)**:
    - Endurecimiento de `_is_direct_local_request()` validando cabeceras de proxy/túnel (`X-Real-IP`, `Forwarded`, `X-Forwarded-Host`, etc.) **y** hostname local en `request.host`.
    - Bloqueo de descargas remotas anónimas en `/descargas/*`, rama legacy `/api/hls/play?file=` y cierre no autorizado en `/api/hls/stop`; propagación de token JWT desde `<audio>` y fallback `<video>`.
    - Protección anti-fuerza bruta (`_verify_master_pin_with_ratelimit`) en endpoints legacy (`/api/delete_folder_batch`, `/mover_archivo`, `/update_tags`, `/actualizar_cache`, `/api/system/network`, `/api/spotify/check_playlist`).
    - Bloqueo de comandos reservados (`admin_force_stop_`, `auth_expired`, `force_logout_`) para usuarios no admin en `/control`, validación SSRF/redirecciones/tamaño/MIME en `/update_cover`, y restricción estricta a archivos de audio autorizados en `/save_lyrics_to_file` y `/lyrics/<path>`.
- **v5.0.2.35** (2026-11-27)
  - **Watch Party 2.0: Fix de Auto-Join + Modo Invitar Privado + Modo Sala Grupal (`3+` espectadores) con Stream HLS Único Compartido (`state.py`, `routes/hls.py`, `routes/api.py`, `assets/js/video-player.js`, `assets/js/radar-remote.js`, `assets/js/app-init.js`, `templates/index.html`, `tests/test_watch_party_rooms.py`)**:
    - **Fix de invitaciones no aceptadas y secuestro de reproducción:** eliminado `kraken_sync_watch_party` de `localStorage` (evitando sesiones fantasma al recargar), `sendWatchPartyInvite()` ya no agrega invitados pendientes a `participants` antes de aceptar, recepción estrictamente *opt-in* para `watch_party_sync_` y `party_chat_` (`window.KRAKEN_SYNC_WATCH_PARTY`), separación del chat de Segunda Pantalla (`window._companionChatTargetSid`) y limpieza automática al cerrar el reproductor (`stopWatchParty({ silent: true })` en `exitVideoMode()`).
    - **Stream HLS Único Compartido (`shared_sid` en `/api/hls/play`):** cuando 3 o más usuarios ven una película juntos, los invitados se conectan al mismo `/hls/<shared_sid>/playlist.m3u8` del anfitrión reutilizando los segmentos `.ts` con **cero procesos FFmpeg adicionales**, validando individualmente el `token`, Modo Niños y PIN `+18` de cada invitado (`os.path.realpath`), y sirviendo subtítulos limpios propios por espectador.
    - **Guardias Anti-Colisión de Segmentos y Cierre:** `/api/hls/stop` verifica `is_hls_session_protected_by_room()` y devuelve `shared_kept: true` para que un invitado que cierra su pestaña jamás mate el stream grupal; `serve_hls_segment` rechaza con `HTTP 409` peticiones desfasadas de invitados fuera de la ventana del anfitrión para evitar reiniciar el FFmpeg compartido; `cleanup_inactive_users()` cierra la sala y avisa `watch_party_closed_` si el anfitrión se desconecta.
    - **Modal Unificado, Radar de Salas en Vivo y `🔒 Control del organizador`:** ventana de 2 pestañas (**Invitar Amigo** `1 a 1` | **Modo Sala (3+)** pública en Radar), sección **Salas de Cine en Vivo** en el Radar (`watch_party_rooms` en `/status`), endpoints `POST /api/watch-party/create|join|leave|control` con difusión de chat/reacciones *Danmaku* a `3+` miembros, y candado **Control del organizador** activado por defecto (solo el anfitrión pausa, adelanta o cambia pista de audio re-enganchando a todos vía `attachToSharedWatchPartyStream`, mientras los invitados conservan subtítulos, volumen, pantalla completa y chat).
  - **KrakenRoku v2: Motor de Foco 2D Nativo, Rieles Deslizantes, Reproductor Moonfin OSD y Karaoke LRC (`KrakenRoku/`, `KrakenRoku.zip`)**:
    - **Navegación D-Pad sin bloqueos ni bucles infinitos:** migración de todas las cuadrículas (`MainScene`, `SeriesDetailView`, `SearchView`, `SynapseWizardView`) a `floatingFocus` sin wrap vertical/horizontal, memoria de columna y área activa (`m.lastGridCol`, `m.lastContentArea`), reemplazo de grillas secundarias por rieles horizontales deslizantes (`simClip`/`simTrack` en `MovieDetailView` y `seasonClip`/`seasonTrack` en `SeriesDetailView`), nodos hoja `<Group id="focusAnchor" focusable="true" />` en las 8 vistas para liberar el foco nativo de `MarkupGrid`, modal OLED propio `pickerModal` para *Ordenar / País / Cuenta* y cierre seguro `dlg.close = true` en `StandardKeyboardDialog`.
    - **Video, Audio, Subtítulos y Radar en Roku:** nuevo `utils.brs` a prueba de crashes, OSD estilo Moonfin de 2 filas con motor propio de subtítulos `.srt`/`.vtt` limpios, limpieza de etiquetas de audio (`SoundHandler`/`GPAC`) con cambio de pista nativo o fallback HLS `forceTranscode`, `MusicPlayerView` OLED con letras `.lrc` sincronizadas de 7 líneas, búsqueda global sin acentos y latido en vivo en el Radar (`GET /status`).
  - **Empaquetado macOS aislado (`config.py`, `generar_dmg_mac.command`, `KrakenOffline.spec`)**: variable `KRAKEN_APPDATA_DIR` para aislar el *smoke test* headless durante la creación del `.dmg` sin tocar `~/Library/Application Support/Kraken Media Server/` ni `temp_streams` activos.
- **v5.0.2.34** (2026-11-26)
  - **KrakenRoku (`KrakenRoku/`, `KrakenRoku.zip`)**: Nuevo canal nativo para Roku OS en BrightScript + SceneGraph (`1920×1080` FHD) con estética OLED idéntica a `KrakenTV` (Sidebar lateral, Hero `16:9`, filtros Ordenar/País/Géneros, cuadrícula de pósters HD, ficha de película con similares, series por temporadas/episodios, búsqueda en vivo, Sinapsis 4 pasos y reproductor nativo con selector de subtítulos `.srt` limpios y audio).
  - **Soporte Roku en Backend (`routes/hls.py`)**: Reconocimiento de `client=roku` (Direct Play estricto solo `.mp4`/`.m4v` H.264+AAC `<=1080p`, HLS para `.mkv`/otros), nuevo endpoint `/api/hls/subtitle/<idx>.srt` limpio y `?token=` en subtítulos externos.
  - **Pulidos Web y Android TV**: Limpieza de estilos residuales al cambiar `buildSubtitleStyle()` en vivo (`assets/js/admin-settings.js`) y desactivación inicial de pistas internas en Direct Play de `KrakenTV` (`PlayerActivity.kt`) hasta elegir una pista limpia.
- **v5.0.2.33** (2026-11-26)
  - **Limpieza y unificación de subtítulos (`services/subtitles.py`, `routes/hls.py`, `routes/media.py`)**:
    - Decodificación `html.unescape()` (2 pasadas) antes de eliminar etiquetas HTML/ASS/WebVTT, eliminando también etiquetas escapadas (`&lt;i&gt;`, `&lt;font&gt;`).
    - Detección de idioma basada únicamente en sufijo del subtítulo (`subtitle_suffix`) y metadatos reales, evitando falsos positivos por palabras del título (`It`, `de`, `La`, `BRRip`, `Director's Cut`), más detección automática por contenido (~4 KB) cuando una pista llega sin idioma (`und`).
    - Migración única ligera e idempotente (`_normalize_subtitle_tracks_migration`) en `services/database.py` para limpiar `media.subtitle_tracks` sin reescanear la biblioteca.
  - **Estilos y tamaños de subtítulos en Web/Móvil (`assets/js/admin-settings.js`, `assets/css/kraken.css`)**:
    - Tamaños responsivos más grandes (`clamp()`), nuevos estilos (`Sombra suave`, `Netflix`, `Amarillo clásico`), selector de color, fuente y posición elevada (`krk-sub-raised`), aplicándose en vivo al reproductor.
  - **KrakenTV (`v5.0.2.33`, `versionCode 7`)**:
    - Nuevo menú `Aa Subtítulos` en `PlayerActivity.kt` (`SubtitlePrefs.kt`) con selector de pista limpia, tamaño (`+25%` en Mediano), estilo y color en vivo (`CaptionStyleCompat`), ocultando pistas crudas en Direct Play y conservando subtítulos al pasar a transcodificación.
- **v5.0.2.32** (2026-11-26)
  - **Sinapsis Kraken (`assets/js/video-synapse.js`)**: Footer fijo (`shrink-0`) en 1 fila dentro de `flex-col` con cuerpo `overflow-y-auto` y barra de progreso `Paso X/6`, garantizando que `Siguiente →` / `🧠 Revelar Match →` nunca se recorten en pantallas pequeñas.
  - **KrakenTV v5.0.2.32 (Rediseño OLED cinematográfico)**:
    - Sidebar colapsable con icono `ic_kraken_icon`, 13 iconos vectoriales monocromáticos (`VectorDrawable`), gradiente `#FA05070B -> #EB080D15`, indicador esmeralda de `3dp` y animación suave.
    - Hero `16:9` de `300dp` sin marco con viñeta dual, sinopsis y metadata TMDB (`overview`, `backdrop`, `country`, `vote_average`, `resolution`).
    - Barra de filtros sobria (`8dp` dark glass) con `Sinapsis`, `Ordenar ▾`, `País ▾` y géneros, más asistente D-Pad `showKrakenSynapseWizard()` de 4 pasos.
    - Tarjetas sin marco con póster HD (`?hd=1`, `12dp`), barra de progreso esmeralda y modal OLED `showMovieDetailDialog()` con títulos similares (`/api/tv/similar/<id>`), además de diálogos OLED para PIN `+18` y Cuenta.
  - **Backend TV (`routes/tv_api.py`)**: Enriquecimiento de `/api/tv/library` (`overview`, `backdrop`, `country`, `duration_seconds`, `progress_seconds`, `countries`), `/api/tv/backdrop/<id>` y `/api/tv/poster/<path>?hd=1`.
- **v5.0.2.31** (2026-11-26)
  - **Filtro de Países estilo MUBI (`🌍` junto a `¿Qué veo?`)**: Nuevo botón cuadrado con icono de mundo junto a `¿Qué veo?` que lista dinámicamente los países reales de tu biblioteca (`tmdb_country`) con bandera y contador, combinable con Género, Década, Duración y Ordenamiento, más soporte `?country=` en `/api/tv/cine-mixes`.
  - **Filtro `🔥 Erótico / +18` en el embudo de Filtros**: Detecta películas por `is_adult`, clasificación (`NC-17`/`18+`/`X`/`D`) y keywords eróticas de TMDB (`tmdb_keywords`), más bandera `is_adult_hint` en `extract_extended_tmdb_fields()` de `services/video_tagger.py`.
- **v5.0.2.30** (2026-11-25)
  - **Header con embudo y estética cuadrada**: Movido el botón de Filtros junto al buscador como icono de embudo (`#video-filter-funnel-mobile` / `#video-filter-funnel-desktop`), liberando la fila móvil para `Películas ⌄`, `Géneros ⌄` y `¿Qué veo? ⌄`, con botones `rounded-lg` unificados al estilo del menú lateral en header y Hero.
  - **Cine Mixes estilo Netflix**: Tarjetas verticales tipo póster (`2:3`, `tmdb_poster` prioritario) con insignias y botón de maratón cuadrados.
  - **Sinapsis Kraken 2.0 + Mapa Cerebral**: Cuestionario ampliado a 6 pasos con memoria anti-repetición (`localStorage`) + botón `👎 Ya la vi / Otra`, y nueva pestaña **🌌 Mapa Cerebral** (*Últimos pensamientos* + Universo Sináptico interactivo con mini-carátulas, axones SVG y fecha exacta `last_watched`).
  - **Android TV (`KrakenTV` v5.0.2.30)**: Integración nativa de `/api/tv/cine-mixes` y `/api/tv/synapse` en `KrakenApi.kt` y `NativeTvHomeView.kt`, y compilación de `KrakenMS.apk`.
- **v5.0.2.29** (2026-11-25)
  - **Hero Banner integrado**: Sinopsis integrada dentro de la tarjeta (`line-clamp-2 md:line-clamp-3`), espacio superior limpio para el arte, eyebrow unificado (`PELÍCULA DESTACADA` / `SERIE DESTACADA`) y botones compactos en 1 fila.
  - **Cine Mixes adaptativos (Opción A)**: Reemplazo de los 4 rieles pesados de género por 1 sola fila horizontal de mixes dinámicos (Temáticas como *Vampiros*, *Cine de Culto*, *Cyberpunk*, *Mindfuck*, Directores, Curados y Géneros) que se adapta automáticamente a subgéneros y directores al elegir un género.
  - **Sinapsis Kraken (`video-synapse.js`)**: Flujo interactivo de 4 pasos con grafo SVG neuronal en vivo, conteo dinámico de resonancia y recomendación híbrida con Match #1 + alternativas.
  - **Soporte Android TV**: Navegación D-Pad (`tv-lite.js`) para Cine Mixes y Sinapsis Kraken, más endpoints `GET /api/tv/cine-mixes` y `POST /api/tv/synapse` en `routes/tv_api.py` (compatibles con `TvCatalogItem`).
  - **Auditoría & Documentación**: Correcciones de integración en `video-synapse.js` (`terms`, iconos `fa-*`, `netflixActiveCategory`, `/api/tmdb/details?id=`, aplicar al catálogo con series) y nueva guía [`ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md`](ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md) con instrucciones para compilar `KrakenMS.apk` en Windows.
- **v5.0.2.28** (2026-11-23)

---

# Hotfix Tecnico (2026-04-18) - Chromecast + HLS Estabilidad

## 1) Chromecast: causa real del error `loadMedia` (session null)

### Sintoma
- En consola:
  `artplayer-plugin-chromecast.js ... TypeError: Cannot read properties of null (reading 'loadMedia')`

### Causa raiz
- El plugin intentaba ejecutar `session.loadMedia(...)` cuando la sesion de Cast aun no estaba disponible o regresaba `null` tras `requestSession()`.
- Ademas, el player local estaba usando URL de Cast (dominio publico) en lugar de URL local para reproduccion normal.

### Fix aplicado
- **Plugin de Cast endurecido** (`assets/artplayer-plugin-chromecast.js`):
  - Validacion defensiva antes de `loadMedia`.
  - Si `requestSession()` no entrega sesion valida, intenta `getCurrentSession()`.
  - Si sigue nulo, lanza error controlado (`"Cast session is null"`).
- **Separacion de URLs en frontend** (`templates/index.html`):
  - `playbackUrl` para reproduccion local (ArtPlayer en navegador).
  - `castUrl` para Chromecast (dominio publico + token).
  - El plugin Cast recibe explicitamente `url: castUrl`.

## 2) HLS: fixes de robustez aplicados

- `routes/hls.py`:
  - Correccion de caso donde `token_data` podia quedar indefinido en reconexion.
  - Reescritura de playlist `.m3u8` con `Response(...)` dedicado.
  - Espera de arranque mas robusta: no solo playlist, tambien al menos 1 segmento `.ts`.
  - Mensaje de timeout mas descriptivo: `playlist/segmentos`.

## 3) Estado VOD (importante)

- Se confirma que VOD sigue sensible cuando se fuerza comportamiento "full timeline" desde inicio.
- Tu enfoque actual (chunks, inicio de stream/autoplay y salto de siguiente episodio a 15s) es valido para seguir iterando sin romper playback.
- Pendiente tecnico principal: consolidar una ruta VOD que no choque con flujo live-like de HLS en sesiones largas.

## 4) Archivos impactados en este hotfix

- `assets/artplayer-plugin-chromecast.js`
- `templates/index.html`
- `routes/hls.py`

---

# Cambios Recientes (v4.92 - 2026-04-17)

## ðŸŽ¬ Fix HLS - Auto-play con Buffer y Blindaje Next Episode

### Problema
- Con HLS, el video cargaba segmentos incrementalmente
- El safety net `currentTime >= duration - 0.5` disparaba "Siguiente episodio" al inicio
- Porque con live streaming, `duration` representa el "live edge" (~3-30s desde el inicio)
- El overlay de "Siguiente episodio" aparecÃ­a muy temprano (30s antes del "fin ficticio")

### SoluciÃ³n Implementada

**1. Buffer Wait antes de Play (templates/index.html)**
- **Cambio:** Handler `m3u8` en `artConfig.customType`
- **Comportamiento nuevo:**
  - `autoStart: false` - HLS no empieza hasta tener buffer suficiente
  - Espera 30 segundos de buffer local antes de iniciar reproduccion
  - Timeout de 90s si no alcanza el buffer (forza inicio)
- **Beneficio:** `art.duration` se estabiliza antes de reproducir, evitando falsos positivos

**2. RemociÃ³n de liveSyncDurationCount**
- **Archivo:** `templates/index.html` lÃ­nea ~6176
- **Antes:** `liveSyncDurationCount: 3, liveMaxLatencyDurationCount: 5` (configuraciÃ³n para live streams)
- **DespuÃ©s:** Eliminados (no aplican para VOD-like HLS)

**3. Safety Net con Guard de Tiempo**
- **Archivo:** `templates/index.html` lÃ­nea ~6717
- **Cambio:** Agregado `(Date.now() - _watchStartedAt) >= 30000` como condiciÃ³n extra
- **Efecto:** El safety net no dispara si pasaron menos de 30s de reproduccion

**4. Buffer Poller sin art.play()**
- **Archivo:** `templates/index.html` lÃ­nea ~6456
- **Cambio:** El poller solo oculta el loader, no llama `art.play()` (lo controla el m3u8 handler)

### Archivos Modificados
- `templates/index.html` - m3u8 customType handler, safety net, buffer poller

---

# Cambios Recientes (v4.91 - 2026-04-11)

## ðŸ”� Auth Security Hardening

### Password Validation (MÃ­nimo 8 caracteres)
- **Archivo:** `services/auth.py`
- **FunciÃ³n:** `validate_password_strength(password)`
- **Validaciones:**
  - MÃ­nimo 8 caracteres (antes 4)
  - Bloqueo de contraseÃ±as comunes (password123, qwerty12, krakenadmin, etc.)
  - DetecciÃ³n de secuencias simples (0123456789, qwerty, asdfghjkl)
- **Aplicado en endpoints:**
  - `/api/auth/login` - Login
  - `/api/auth/register` - Registro
  - `/api/auth/set_password` - Cambio de contraseÃ±a
  - `/api/admin/users` (POST) - Crear usuario
  - `/api/admin/users/<email>/password` (PUT) - Reset password
  - `/api/setup/firsttime` - Setup inicial

### Rate Limiting (Anti-Fuerza Bruta)
- **Archivo:** `routes/api.py`
- **Constantes:**
  - `MAX_LOGIN_ATTEMPTS = 5` - Intentos mÃ¡ximos antes de bloqueo
  - `LOCKOUT_DURATION = 300` - 5 minutos de bloqueo
- **Funciones:**
  - `_record_failed_attempt(ip)` - Registra intento fallido
  - `_clear_failed_attempts(ip)` - Limpia en login exitoso
  - `_check_rate_limit(ip)` - Verifica si IP estÃ¡ bloqueada
- **Comportamiento:**
  - 5 intentos fallidos â†’ bloqueo de 5 minutos
  - Respuesta 429 con `retry_after` en segundos
  - Logs de seguridad con IP y email

### Token Blacklist (Logout Seguro)
- **Archivos:** `state.py`, `services/auth.py`, `routes/api.py`
- **ImplementaciÃ³n:**
  - Cada token JWT ahora tiene `jti` (unique ID via uuid4)
  - Logout agrega JTI a `TOKEN_BLACKLIST` en memoria
  - `verify_token()` checkea blacklist antes de aceptar token
  - Thread-safe con `BLACKLIST_LOCK`
- **Limpieza:** LÃ­mite de 10,000 JTIs en memoria (purge preventivo)
- **Flujo completo:**
  ```
  Login â†’ create_token(jti=uuid4) â†’ verify_token(jti) â†’ Logout â†’ blacklist(jti) â†’ verify_token(jti) = None
  ```

### Security Audit Logs
- **Archivo:** `routes/api.py`
- **UbicaciÃ³n:** `%APPDATA%\Kraken Media Server\logs\security.log`
- **Formato:** `2026-04-11 18:30:00 | INFO | LOGIN EXITOSO: email=X IP=Y username=Z`
- **Eventos registrados:**
  - `LOGIN EXITOSO` - Login con email, IP, username
  - `LOGIN FALLIDO` - Login fallido con email, IP, intentos
  - `LOGOUT` - Logout con email, IP, JTI (primeros 8 chars)
  - `USER CREATED` - CreaciÃ³n de usuario con email, username
  - `USER DELETED` - EliminaciÃ³n de usuario con email
  - `PASSWORD RESET` - Reset de contraseÃ±a con email
  - `PIN ADMIN BYPASS` - Uso de master PIN en admin con email, IP, endpoint
- **Logger dual:** Archivo + consola (prefijo `[SECURITY]`)

### Fix AppData Path
- **Bug:** `NameError: name '_app_data_dir' is not defined`
- **Causa:** Variable usada en lÃ­nea 38 antes de definirse en lÃ­nea 53
- **SoluciÃ³n:** Movido bloque `RUNTIME CONFIG HELPERS` antes del `Security Audit Logger`
- **Commit:** `2d1d1b7`

---

## ðŸŽ¬ HLS Streaming Improvements

### Reconnection Endpoint
- **Archivo:** `routes/hls.py`
- **Endpoint:** `POST /api/hls/reconnect`
- **Funcionalidad:**
  - Recupera sesiÃ³n HLS expirada usando `old_session_id` o `token + media_id`
  - Busca `full_video_path` de sesiÃ³n anterior o DB
  - Crea nueva sesiÃ³n HLS manteniendo posiciÃ³n
  - Limpia sesiÃ³n antigua automÃ¡ticamente
  - Soporta selecciÃ³n de audio track
- **Request:**
  ```json
  {
    "old_session_id": "session-abc",
    "token": "stream-token-xyz",
    "media_id": 123,
    "audio_track": 1,
    "new_session_id": "session-def"
  }
  ```
- **Response:** Mismo formato que `/api/hls/play` con `"reconnected": true`

### Token Authentication para Chromecast
- **Archivos:** `routes/hls.py`, `state.py`
- **Cambios:**
  - Tokens ahora trackean `sessions: []` (lista de session IDs asociadas)
  - `/api/hls/<session_id>/<filename>` acepta `?token=XXX` para Chromecast
  - Playlist rewrite: segmentos `.ts` incluyen token automÃ¡ticamente
  - ValidaciÃ³n de token + session matching antes de servir archivos
- **Flujo Chromecast:**
  ```
  Frontend â†’ /api/stream/token â†’ token â†’ Cast â†’ /hls/session/seg.ts?token=xxx â†’ Validado â†’ Play
  ```

### HLS Timeout Increase
- **Archivo:** `state.py`, `routes/hls.py`
- **Cambio:** `max_inactive_seconds` de 600s (10 min) â†’ 1200s (20 min)
- **Motivo:** Dar mÃ¡s tiempo para pausas largas sin destruir sesiÃ³n FFmpeg

### Status Endpoint Enhancement
- **Endpoint:** `GET /api/hls/status?sid=XXX`
- **Nuevo campo:** `"alive": true/false` (indica si sesiÃ³n existe y estÃ¡ activa)
- **Response completo:** `{"ready": bool, "segments": int, "alive": bool}`

---

## ðŸŒ� Cast / Public URL

### CAST_PUBLIC_URL Config
- **Archivo:** `config.py`
- **Variable:** `CAST_PUBLIC_URL = os.getenv('CAST_PUBLIC_URL', 'https://kraken.ederzu.com')`
- **Uso:** Chromecast necesita URL pÃºblica accesible (no localhost)
- **Endpoint:** `GET /api/config/public` expone esta URL al frontend

### Chromecast Plugin Fix
- **Archivo:** `assets/artplayer-plugin-chromecast.js`
- **Cambio:** Check `window.__krakenCastReady` antes de inicializar Cast API
- **Motivo:** Prevenir errores de doble inicializaciÃ³n

---

## ðŸ“Š Files Modified

| Archivo | Cambios | LÃ­neas |
|---------|---------|--------|
| `routes/api.py` | Security logger, rate limiting, password validation, audit logging, PIN bypass, public config endpoint | +200 |
| `services/auth.py` | JTI tokens, password strength validation, uuid/re imports | +70 |
| `state.py` | Token blacklist functions, thread-safe locks | +30 |
| `routes/hls.py` | Reconnection endpoint, token auth en segmentos, session tracking | +180 |
| `config.py` | CAST_PUBLIC_URL variable | +4 |
| `assets/artplayer-plugin-chromecast.js` | Cast init fix | +2 |
| `templates/index.html` | Auth UI improvements (sesiÃ³n anterior) | +300 |

---

## ðŸ§ª Testing Notes

- **Password validation:** Rechaza contraseÃ±as <8 chars, comunes, secuencias
- **Rate limiting:** 5 intentos â†’ 5 min lockout por IP
- **Token blacklist:** Logout invalida token permanentemente
- **Security logs:** `%APPDATA%\Kraken Media Server\logs\security.log`
- **HLS reconnect:** Recupera sesiÃ³n tras expiraciÃ³n sin perder posiciÃ³n
- **Chromecast:** Funciona con token en segmentos HLS

---

# Cambios Recientes (v4.90 - 2026-04-10)

## Estabilizacion General y Recuperacion de Estado
- Consolidacion de cambios de la semana en `master` con respaldo en GitHub.
- Build validado con `KrakenOffline.spec` y compilacion exitosa del instalador Inno Setup.
- Limpieza tecnica de artefactos locales (`__pycache__`, `*.pyc`, carpeta `build`) manteniendo `dist` final.

## Reparaciones UI/UX en Header y Video
- Correccion de duplicado de boton `Select` en vista audio desktop.
- Reubicacion de `Select/Todos` junto a pills en vista video principal.
- Fix de dropdowns `Categorias/Generos` en video: se elimino conflicto por IDs duplicados desktop/mobile y se paso a manejo por `data-*` + contexto del evento.
- Ajuste de espaciado (margin/padding/gap) en mobile y desktop para recuperar densidad visual.
- En vista detalle de serie:
  - Se ocultaron pills de filtros globales que no aplicaban en ese contexto.
  - Se mantuvo `Subir un nivel` funcional en formato barra compacta para evitar bloque visual gigante.

## Reproductor y Cast (Hardening)
- Fix de colision de nombre `screen` que rompia `exitVideoMode()` por sombreado de variable.
- Ajuste de llamadas de orientacion con `window.screen.orientation` para evitar errores de scope.
- Inicializacion de Cast reforzada con flujo de contexto mas robusto y tolerante a disponibilidad parcial.
- Estado actual: boton/flujo Cast mejorado, pero sigue sujeto a restricciones de red/origen/HTTPS del entorno de despliegue.

## Verificacion Tecnica Realizada
- `py_compile` exitoso en modulos clave.
- Pruebas de humo:
  - `test_imports.py` OK
  - `test_server.py` OK
- Build final:
  - `PyInstaller -y KrakenOffline.spec` OK
  - Instalador generado: `dist/Kraken_Media_Server_Installer_v4.90.exe`

---

# Cambios Recientes (v4.88 - 2026-04-09)

## ðŸŽ¨ OptimizaciÃ³n de Interfaz y UX (Header Unificado)
- **Cabecera Persistente:** Se refactorizÃ³ el `desktop-header` para que la barra de bÃºsqueda y los filtros de gÃ©nero sean omnipresentes. Ya no desaparecen al entrar en modo Video.
- **Fix de MenÃºs Desplegables:** Corregido el error de "clipping" donde los menÃºs de ordenamiento se cortaban en mÃ³vil. Se eliminÃ³ el scroll horizontal forzado y se permitiÃ³ el wrap de elementos.
- **Limpieza de UI:** Eliminada la fila de gÃ©neros redundante dentro del contenedor de video, centralizando todo el control en el header superior.

## ðŸ“Š RediseÃ±o de EstadÃ­sticas (Premium Dashboard)
- **Sistema de 4 Cajas Independientes:** Nuevo layout con estÃ©tica "Netflix-Glass" usando gradientes y efectos de hover.
  - **Caja 1 (Mis EstadÃ­sticas / Artistas):** Dividida internamente con un botÃ³n de acceso al panel maestro y conteo de artistas.
  - **Caja 2 (MÃºsica):** Conteo total de canciones con acento en color esmeralda.
  - **Caja 3 (PelÃ­culas):** Conteo de tÃ­tulos/carpetas Ãºnicos de cine.
  - **Caja 4 (Series):** Conteo de tÃ­tulos Ãºnicos de series.
- **Visibilidad de Archivos:** Se mantuvo el conteo total de archivos de video (ej. "2,121 archivos") para control de volumen de la biblioteca.

## ðŸ”€ ReproducciÃ³n Aleatoria Mejorada
- **Series Shuffle (Modo MaratÃ³n):**
  - Nuevo botÃ³n **"Aleatorio"** en el banner Hero de las series.
  - ImplementaciÃ³n de `playShuffleSeries` en `assets/js/hero_series.js`.
  - Escaneo recursivo de episodios + Algoritmo Fisher-Yates.
  - CreaciÃ³n automÃ¡tica de cola de 20 episodios.
- **MaratÃ³n de Video Global:** OptimizaciÃ³n de la lÃ³gica para que respete los filtros activos y se limite a 10 elementos, evitando sobrecarga del reproductor.
- **Fix de Referencia CrÃ­tico:** Corregido error donde la cola de reproducciÃ³n no se actualizaba al usar `window.playerQueue` (cambiado a referencia global directa).

## ðŸ› ï¸� Mejoras TÃ©cnicas Adicionales
- **ConsolidaciÃ³n de `playerQueue`:** SincronizaciÃ³n de las variables de estado del reproductor entre los mÃ³dulos externos (`hero_series.js`) y el nÃºcleo de la aplicaciÃ³n (`index.html`).
- **OptimizaciÃ³n de `renderLibraryStats`:** RefactorizaciÃ³n de la lÃ³gica de detecciÃ³n de pelÃ­culas/series basada en la estructura de carpetas y metadatos de TMDB.

## ðŸŽ¬ Motor de Video y HLS (Core Streaming v2.0)
- **AceleraciÃ³n por Hardware (GPU):**
  - ImplementaciÃ³n de detecciÃ³n automÃ¡tica de hardware para transcodificaciÃ³n en tiempo real.
  - Soporte nativo para **NVIDIA NVENC** (Windows) y **Apple VideoToolbox** (Mac/Silicon).
  - ReducciÃ³n drÃ¡stica del uso de CPU y latencia durante el streaming de archivos de alta resoluciÃ³n.
- **GestiÃ³n Avanzada de Audio:**
  - Mapeo inteligente de metadatos: los cÃ³digos de idioma se transforman en nombres legibles (EspaÃ±ol, JaponÃ©s, InglÃ©s, etc.).
  - Cambio de pista de audio "en caliente" sincronizado con la posiciÃ³n actual del reproductor.
  - NormalizaciÃ³n forzada a **AAC EstÃ©reo (192k)** para mÃ¡xima compatibilidad, eliminando fallos en navegadores al reproducir audios 5.1 o DTS.
- **SubtÃ­tulos Externos AutomÃ¡ticos:**
  - Escaneo de archivos `.srt` y `.vtt` en la raÃ­z del video y en subcarpetas de soporte (`/subs`, `/subtitles`).
  - IntegraciÃ³n directa en el selector de pistas del ArtPlayer.
- **Inteligencia DirectPlay:** Algoritmo de bypass automÃ¡tico que detecta cuÃ¡ndo un archivo (MP4/WebM) es 100% compatible para saltarse la transcodificaciÃ³n y reproducirse al instante.

## ðŸ› ï¸� Herramientas de Mantenimiento
- **Kraken Media Doctor (`doctor_videos.py`):** Nueva utilidad independiente para optimizar archivos MP4 mediante el flag `faststart`.
  - Permite que los videos en formato MP4 comiencen la reproducciÃ³n instantÃ¡neamente (DirectPlay) sin necesidad de descargar el archivo completo primero.
  - Proceso seguro: usa una copia temporal y reemplaza el original solo si la optimizaciÃ³n es exitosa.

## ðŸ”’ Sistema de Control Parental (Kid Mode)
- **Modo NiÃ±os por Usuario:** Cada usuario puede activar/desactivar el modo niÃ±os desde el panel de administraciÃ³n.
  - Columna `is_kid_mode` en tabla `users` para persistencia por usuario.
  - Toggle visual en el panel de administraciÃ³n de usuarios.
- **Filtrado de Contenido por Rating:**
  - Ratings bloqueados automÃ¡ticamente: `PG-13`, `R`, `NC-17`, `TV-14`, `TV-MA`, `18`, `16`, `16+`, `18+`, `MA15+`, `M`, `C`, `D`, `MA`, `R18+`, `R15+`.
  - Contenido permitido: `G`, `PG`, y contenido sin clasificar (asume seguro).
  - FunciÃ³n `filtrar_contenido_kid_mode()` en `routes/api.py` que filtra la biblioteca en tiempo real.
- **ExtracciÃ³n AutomÃ¡tica de Ratings:** El sistema extrae automÃ¡ticamente el rating de certificaciÃ³n desde TMDB API:
  - Para pelÃ­culas: endpoint `release_dates` con prioridad MX > US > otros.
  - Para series: endpoint `content_ratings` con prioridad MX > US > otros.
  - Guardado en columna `tmdb_rating` de la tabla `media`.
- **VisualizaciÃ³n de Ratings:**
  - Badges de rating visibles en las tarjetas de contenido.
  - Colores diferenciados: rojo para contenido restringido, verde para todo pÃºblico.
  - Soporte para mÃºltiples sistemas de clasificaciÃ³n (MPAA, BBFC, CERO, etc.).

## ðŸŽ¨ Mejoras en la Vista de Video (Netflix-Style)
- **RediseÃ±o Completo de la Vista de Video:**
  - Nueva interfaz tipo Netflix con hero banner dinÃ¡mico.
  - Botones de acciÃ³n reorganizados: "Reproducir", "Aleatorio", "Episodios", "MÃ¡s informaciÃ³n".
  - EliminaciÃ³n de elementos duplicados en cabecera para reducir ruido visual.
- **Hero Banner Premium:**
  - Backdrop de TMDB con gradientes superpuestos.
  - InformaciÃ³n enriquecida: aÃ±o, rating de estrellas, nÃºmero de temporadas.
  - GÃ©neros como chips visuales.
  - Carrusel del reparto principal con fotos de actores.
  - Sinopsis con lÃ­mite de lÃ­neas y botÃ³n "MÃ¡s informaciÃ³n".
- **BotonerÃ­a Contextual Inteligente:**
  - Series: BotÃ³n "Reproducir" (abre lista de episodios), "Aleatorio" (modo maratÃ³n), "Episodios".
  - PelÃ­culas: BotÃ³n "Reproducir" (play directo), "MÃ¡s informaciÃ³n".
  - DetecciÃ³n automÃ¡tica de tipo de contenido vÃ­a `folder_type`.

## ðŸ“º Reproductor de Video Mejorado
- **Continuar ReproducciÃ³n (Resume Playback):**
  - Tracking de progreso guardado cada 10 segundos vÃ­a API `/api/progress`.
  - Soporte para modo fallback (reproductor nativo) y ArtPlayer/HLS.
  - BotÃ³n "Continuar" en hero con barra de progreso visual y etiqueta del episodio.
  - Funciona para series (muestra temporada y episodio) y pelÃ­culas.
- **Metadatas Enriquecidas en Reproductor:**
  - TÃ­tulo dinÃ¡mico en controles del player.
  - InformaciÃ³n de temporada/episodio para series.
  - Soporte para cambio de pista de audio "en caliente" manteniendo posiciÃ³n actual.
- **IntegraciÃ³n de Thumbnails:**
  - Sistema de carÃ¡tulas `tmdb_poster` priorizado sobre thumbnails generados.
  - Fallback a thumbnails FFmpeg para videos sin metadata TMDB.
  - Posters de series guardados por carpeta (no por episodio individual).

---

# Cambios Recientes (v4.86 - 2026-04-01)

## Sistema TMDB Folder-Based (Video Auto-Tagging)

### ImplementaciÃ³n Completa
Sistema folder-based para videos inspirado en Plex/Radarr/Sonarr, con extracciÃ³n automÃ¡tica de TMDB IDs desde cualquier parte de la ruta.

### Nuevas Funciones Backend (`services/video_tagger.py`)
- **`extract_tmdb_id_from_path(file_path)`**: Extrae TMDB ID de carpeta, subcarpetas o nombre de archivo. Soporta formatos: `(tmdb-123)`, `{tmdb-123}`, `[tmdb=123]`, `tmdb-123`
- **`detect_folder_type(file_path)`**: Detecta `movie` vs `series` automÃ¡ticamente basado en presencia de `Temporada` o `Season` en la ruta
- **`is_series_episode(filename)`**: Detecta patrones de episodios (`S01E01`, `1x01`, `Episodio 1`, `CapÃ­tulo 1`)
- **`extract_series_name(file_path)`**: Extrae nombre de serie desde estructura de carpetas
- **Cache en memoria**: Evita consultas repetidas a API de TMDB para la misma serie

### Cambios Backend (`services/library.py`)
- Scanner extrae `tmdb_id` de la ruta completa
- Scanner detecta `folder_type` (`movie` o `series`)
- Limpieza de tÃ­tulos: quita automÃ¡ticamente `(tmdb-XXXXX)` del nombre
- Guarda en DB: `tmdb_id`, `folder_type`, `tmdb_title`, `tmdb_poster`, `tmdb_genres`, etc.

### Cambios Backend (`routes/api.py`)
- Endpoint `/api/auto_tag_library_videos` usa `folder_type` de DB para determinar `/movie/` o `/tv/`
- NO sobreescribe el campo `title` (respeta naming del usuario)
- Solo llena campos `tmdb_*`: `tmdb_title`, `tmdb_poster`, `tmdb_genres`, `tmdb_overview`

### Nuevas Columnas en DB (`services/database.py`)
```sql
ALTER TABLE media ADD COLUMN folder_type TEXT DEFAULT NULL;
ALTER TABLE media ADD COLUMN tmdb_id INTEGER DEFAULT 0;
ALTER TABLE media ADD COLUMN tmdb_title TEXT DEFAULT NULL;
ALTER TABLE media ADD COLUMN tmdb_year TEXT DEFAULT NULL;
ALTER TABLE media ADD COLUMN tmdb_overview TEXT DEFAULT NULL;
ALTER TABLE media ADD COLUMN tmdb_genres TEXT DEFAULT NULL;
ALTER TABLE media ADD COLUMN tmdb_poster TEXT DEFAULT NULL;
```

### Cambios Frontend (`templates/index.html`)
- **Nueva funciÃ³n `getCoverUrl(f)`**: Prioriza `tmdb_poster` sobre bÃºsqueda por path
- **Movie vs Series**: Usa `folder_type === 'movie'` para 1-click play
- **Hero Banner**: Usa `tmdb_poster` si existe para el cover
- **Player Modal**: Usa `tmdb_poster` si existe
- **TÃ­tulos**: Usa `tmdb_title` si existe, fallback a `title`

### Flujo Completo
1. **Scanner**: Extrae ID â†’ Detecta tipo â†’ Limpia tÃ­tulo â†’ Guarda
2. **Auto-Tag**: Usa ID â†’ Consulta TMDB â†’ Descarga poster â†’ Guarda metadata
3. **Frontend**: Usa `tmdb_poster` â†’ Muestra cover â†’ 1-click si es movie

### Problemas Encontrados y Solucionados

#### Problema 1: TÃ­tulos con ID Residual
- **SÃ­ntoma**: PelÃ­culas mostraban `(tmdb-28968)` como tÃ­tulo
- **Causa**: Scanner no limpiaba el ID del nombre de archivo
- **SoluciÃ³n**: Agregar regex para limpiar `\s*[\(\[\{]?tmdb[-_]?\d+[\)\]\}]?` del tÃ­tulo antes de guardar

#### Problema 2: Frontend NO Usaba `folder_type`
- **SÃ­ntoma**: PelÃ­culas requerÃ­an 2 clics
- **Causa**: CondiciÃ³n `f.type === 'folder' && f.folder_type === 'movie'` nunca se cumplÃ­a
- **SoluciÃ³n**: Cambiar a solo checar `f.folder_type === 'movie'` sin importar `f.type`

#### Problema 3: Posters NO Visibles
- **SÃ­ntoma**: Posters descargados no aparecÃ­an en UI
- **Causa**: Frontend buscaba `thumbnails/filename.jpg` pero tagger guardÃ³ como `thumbnails/tmdb_title.jpg`
- **SoluciÃ³n**: Crear `getCoverUrl(f)` que prioriza `tmdb_poster` sobre bÃºsqueda por path

### Rendimiento
- **936 videos** en biblioteca
- **934 con TMDB ID** (99.8%)
- **934 con poster** (99.8%)
- **Tiempo para 100 videos con ID**: ~10-30 segundos
- **Tiempo para 100 videos sin ID**: ~3-5 minutos
- **Rate limit hits**: 0 (gracias a cache)

### DocumentaciÃ³n
- Archivo: `ANALISIS_TMDB_TAGGING.md` (500+ lÃ­neas)
- Incluye: problemas, soluciones, flujos, mÃ©tricas

---

# Cambios Recientes (v4.87 - 2026-04-01)

## Sistema de AutenticaciÃ³n Completo (JWT-based) + Seguridad

### Resumen
ImplementaciÃ³n de sistema de login similar a Plex/Netflix: usuarios con contraseÃ±a, tokens JWT, gestiÃ³n de invitaciones, panel de administraciÃ³n completo, y protecciÃ³n contra ataques de fuerza bruta.

### ðŸ”� Seguridad Implementada

#### Rate Limiting (Anti-Fuerza Bruta)
- **UbicaciÃ³n:** `routes/api.py`, lÃ­neas ~2640-2700
- **Funcionamiento:**
  - 5 intentos mÃ¡ximos por IP
  - Lockout de 5 minutos despuÃ©s de intentos fallidos
  - Limpia intentos despuÃ©s de 1 hora de inactividad
  - Detecta IP desde `X-Forwarded-For` (Cloudflare) o `request.remote_addr`
- **Respuestas:**
  - `429 Too Many Requests` cuando estÃ¡ bloqueado
  - `remaining_attempts` en respuesta para frontend
- **Logging:** Consola muestra bloqueos y intentos

#### Sistema JWT (Tokens)
- Tokens firmados con HMAC-SHA256 (30 dÃ­as de duraciÃ³n)
- Sin dependencias externas
- Secreto guardado en `.kraken_secret` (generado automÃ¡ticamente)

#### Hash de ContraseÃ±as
- PBKDF2 con 100,000 iteraciones
- Salt aleatorio por cada contraseÃ±a
- Almacenado en columna `pin_hash` de tabla `users`

### Nuevos Archivos Backend

#### `services/auth.py`
- **Funciones principales:**
  - `create_token(user_email, username, is_superadmin)` - Crea token firmado
  - `verify_token(token)` - Verifica firma y expiraciÃ³n
  - `hash_password(password)` - Hash con PBKDF2
  - `verify_password(password, stored_hash)` - Verifica hash
  - `generate_invite_code()` - CÃ³digos tipo `KRK-XXXX`
  - `get_user_from_request(request)` - Extrae email desde Bearer token

### Cambios Backend (`routes/api.py`)

#### Decoradores de Seguridad
```python
@require_master_pin  # Requiere PIN maestro (para config global)
@require_admin       # Requiere usuario admin logueado (JWT)
```

#### Endpoints de Admin (Protegidos con `@require_admin`)
| Endpoint | MÃ©todo | DescripciÃ³n |
|----------|--------|-------------|
| `/api/admin/users` | GET | Lista todos los usuarios |
| `/api/admin/users` | POST | Crea usuario directamente |
| `/api/admin/users/<email>` | DELETE | Elimina usuario |
| `/api/admin/users/<email>/password` | PUT | Resetea contraseÃ±a |
| `/api/admin/invite` | POST | Genera cÃ³digo de invitaciÃ³n |
| `/api/admin/invite` | DELETE | Invalida todos los cÃ³digos |
| `/api/admin/invite/validate` | POST | Valida cÃ³digo sin consumirlo |
| `/api/admin/config` | PUT | Actualiza PIN/media_path |

#### Endpoints de AutenticaciÃ³n (PÃºblicos con Rate Limiting)
- `/api/auth/login` - Login con rate limiting (5 intentos â†’ 5 min lockout)
- `/api/auth/register` - Registro (pÃºblico con cÃ³digo de invitaciÃ³n)
- `/api/auth/verify` - Verifica token JWT
- `/api/auth/set_password` - Cambia contraseÃ±a de usuario
- `/api/auth/logout` - Logout

#### Endpoints de Setup
- `/api/setup/status` - Detecta si necesita configuraciÃ³n inicial
- `/api/setup/firsttime` - Primera configuraciÃ³n (crea admin)

### Cambios Frontend (`templates/index.html`)

#### Pantalla de Login (Netflix-style)
- "Â¿QuiÃ©n estÃ¡ viendo?" con grid de usuarios
- Input de contraseÃ±a por usuario
- ValidaciÃ³n de cÃ³digos de invitaciÃ³n antes de mostrar formulario

#### Panel de AdministraciÃ³n
- **3 Tabs:**
  1. **General:** Cambiar media_path y PIN maestro
  2. **Usuarios:** CRUD completo (crear, eliminar, resetear password)
  3. **Invitaciones:** Generar cÃ³digos con duraciÃ³n configurable
- **DuraciÃ³n de cÃ³digos:** Nunca expira, 5 min, 1 hora, 24 horas, 1 semana
- **Carga automÃ¡tica:** Lista usuarios al entrar al tab

#### Mejoras Visuales
- Avatar por defecto: ðŸ�™ cuando no hay imagen
- Manejo de errores en imÃ¡genes: fallback a iniciales
- Gradiente de colores en avatares

### Base de Datos

Tabla `users` (estructura existente):
```sql
- email (TEXT PRIMARY KEY)
- username (TEXT)
- pin_hash (TEXT) -- Ahora guarda hash de contraseÃ±a PBKDF2
- is_superadmin (INTEGER)
- avatar_url (TEXT)
- created_at (REAL)
```

**Nota:** La tabla NO tiene columna `id` - el cÃ³digo la detecta dinÃ¡micamente.

### Flujos de Uso

#### Primera ConfiguraciÃ³n
1. Abrir Kraken â†’ detecta sin admin
2. Formulario: username, password, PIN maestro, media_path
3. POST `/api/setup/firsttime` â†’ admin creado

#### Login Normal
1. Pantalla "Â¿QuiÃ©n estÃ¡ viendo?"
2. Click usuario â†’ input contraseÃ±a
3. POST `/api/auth/login` (con rate limiting)
4. Token guardado en localStorage
5. Auto-inyecciÃ³n de Bearer token en todos los fetch

#### Crear Usuario (Admin)
1. Click engrane â†’ PIN maestro
2. Tab "Usuarios" â†’ formulario username + password
3. POST `/api/admin/users` â†’ usuario creado

#### Usar CÃ³digo de InvitaciÃ³n
1. Login â†’ "Tengo cÃ³digo de invitaciÃ³n"
2. POST `/api/admin/invite/validate` â†’ valida sin consumir
3. Si vÃ¡lido â†’ formulario registro
4. POST `/api/auth/register` â†’ cÃ³digo consumido

### Problemas Solucionados

#### 1. Error 500 al listar usuarios
- **Causa:** Tabla `users` no tenÃ­a columna `id`
- **SoluciÃ³n:** DetecciÃ³n dinÃ¡mica de columnas

#### 2. Error 401 en generar cÃ³digos
- **Causa:** Endpoints usaban `@require_master_pin` pero frontend no enviaba PIN
- **SoluciÃ³n:** Cambiar a `@require_admin` (usa JWT)

#### 3. CÃ³digo de invitaciÃ³n no validado
- **Causa:** Se aceptaba cualquier cÃ³digo sin validar
- **SoluciÃ³n:** Endpoint `/api/admin/invite/validate` antes de mostrar formulario

#### 4. Rate limiting en login
- **Riesgo:** Bots podÃ­an intentar fuerza bruta
- **SoluciÃ³n:** 5 intentos â†’ 5 minutos lockout

### Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `services/auth.py` | NUEVO - Sistema JWT completo |
| `routes/api.py` | +25 endpoints, decoradores, rate limiting |
| `templates/index.html` | +600 lÃ­neas - Login, panel admin, seguridad |
| `Cambios.md` | Este documento |

### Para ProducciÃ³n (ExposiciÃ³n Internet)

Aunque Kraken estÃ¡ tras Cloudflare, se agregÃ³:
- âœ… Rate limiting nativo (5 intentos â†’ lockout)
- âœ… ContraseÃ±as hasheadas con PBKDF2
- âœ… Tokens JWT firmados
- âœ… Logs de seguridad en consola

**RecomendaciÃ³n Cloudflare adicional:**
- Activa "Rate Limiting" en dashboard
- Agrega WAF rule para `/api/admin/*`
- Considera agregar "JS Challenge" en rutas de login

---



### Resumen
ImplementaciÃ³n de sistema de login similar a Plex/Netflix: usuarios con contraseÃ±a, tokens JWT, gestiÃ³n de invitaciones, y panel de administraciÃ³n completo.

### Nuevos Archivos Backend

#### `services/auth.py`
- **AutenticaciÃ³n con JWT-like** (HMAC-SHA256, sin dependencias externas)
- **Funciones principales:**
  - `create_token(user_email, username, is_superadmin)` - Crea token firmado (expira en 30 dÃ­as)
  - `verify_token(token)` - Verifica firma y expiraciÃ³n
  - `hash_password(password)` - Hash con PBKDF2 (100k iteraciones, salted)
  - `verify_password(password, stored_hash)` - Verifica contra hash almacenado
  - `generate_invite_code()` - Genera cÃ³digos tipo `KRK-XXXX` (ej. `KRK-A3F9`)
  - `get_user_from_request(request)` - Extrae email desde header Authorization Bearer
- **Secreto persistente:** Guardado en `.kraken_secret` (generado automÃ¡ticamente)

### Cambios Backend (`routes/api.py`)

#### Nuevos Decoradores (lÃ­neas ~2390-2423)
- `@require_master_pin` - Requiere PIN maestro (para operaciones crÃ­ticas)
- `@require_admin` - Requiere usuario admin autenticado (usa token JWT)

#### Nuevos Endpoints de Admin

| Endpoint | MÃ©todo | DescripciÃ³n |
|----------|--------|-------------|
| `/api/admin/users` | GET | Lista todos los usuarios (panel admin) |
| `/api/admin/users` | POST | Crea usuario nuevo (con cÃ³digo de invitaciÃ³n) |
| `/api/admin/users/<email>` | DELETE | Elimina usuario |
| `/api/admin/users/<email>/password` | PUT | Resetea contraseÃ±a |
| `/api/admin/invite` | POST | Genera cÃ³digo de invitaciÃ³n (con duraciÃ³n opcional) |
| `/api/admin/invite` | DELETE | Invalida todos los cÃ³digos |
| `/api/admin/config` | GET | Obtiene configuraciÃ³n actual |
| `/api/admin/config` | PUT | Actualiza PIN maestro y media_path |

#### Endpoints de AutenticaciÃ³n
- `/api/auth/users` (GET) - Lista usuarios para pantalla de login
- `/api/auth/login` (POST) - Login con email + contraseÃ±a
- `/api/auth/register` (POST) - Registro (primer admin o con invitaciÃ³n)
- `/api/auth/verify` (GET) - Verifica si token JWT es vÃ¡lido
- `/api/auth/logout` (POST) - Logout (invalida token en backend)
- `/api/auth/set_password` (POST) - Cambia contraseÃ±a del usuario actual

#### Endpoints de Setup Actualizados
- `/api/setup/status` (GET) - Devuelve si necesita configuraciÃ³n inicial
- `/api/setup/firsttime` (POST) - Crea primer admin con username + password + PIN maestro

#### Sistema de PIN Maestro
- `get_master_pin()` - Lee PIN desde `runtime_config.json` (no de config.py)
- `_load_runtime_config()` - Carga configuraciÃ³n persistente
- `_save_runtime_config(key, value)` - Guarda en JSON + sincroniza con config.py

### Cambios Frontend (`templates/index.html`)

#### Sistema de Login (Nueva Pantalla)
```javascript
// Archivo: index.html, lÃ­neas ~1453-1694

// Pantalla "Â¿QuiÃ©n estÃ¡ viendo?" (Netflix-style)
- Grid de usuarios con avatares
- Click en usuario â†’ input de contraseÃ±a
- Soporta contraseÃ±a vacÃ­a (solo para usuarios sin contraseÃ±a configurada)

// Funciones principales:
- showAuthScreen() - Muestra pantalla de selecciÃ³n de usuario
- renderUsers(users) - Renderiza grid de usuarios
- selectUser(email) - Selecciona usuario y muestra input de contraseÃ±a
- loginUser(email, password) - POST a /api/auth/login
- submitRegister() - Registro de nuevo usuario
```

#### Panel de ConfiguraciÃ³n (Admin)

**3 Tabs:**
1. **General:** Cambiar media_path y PIN maestro
2. **Usuarios:** Ver, crear, eliminar, resetear contraseÃ±as
3. **Invitaciones:** Generar cÃ³digos (con selector de duraciÃ³n)

**Funciones:**
- `showSettingsPanel()` - Detecta si es primera vez o panel admin
- `showFirstTimeSetup()` - Pantalla de configuraciÃ³n inicial (username + password + PIN)
- `showAdminPanel()` - Panel completo de administraciÃ³n
- `showSettingsTab(tab)` - Cambia entre tabs
- `loadAdminUsers()` - Carga lista de usuarios
- `adminCreateUser()` - Crea usuario nuevo
- `adminDeleteUser(email)` - Elimina usuario
- `adminResetPassword(email)` - Resetea contraseÃ±a
- `adminGenerateInvite()` - Genera cÃ³digo con duraciÃ³n configurable
- `adminClearInvites()` - Invalida todos los cÃ³digos

#### Selector de DuraciÃ³n de CÃ³digos
```html
<select id="invite-duration">
  <option value="0">Nunca expira</option>
  <option value="5">5 minutos</option>
  <option value="60">1 hora</option>
  <option value="1440">24 horas</option>
  <option value="10080">1 semana</option>
</select>
```

#### Sistema de Tokens (Auto-inyecciÃ³n)
```javascript
// Override de fetch para inyectar Bearer token automÃ¡ticamente
const originalFetch = window.fetch;
window.fetch = function(url, options = {}) {
  const token = localStorage.getItem('kraken_auth_token');
  if (token && url.startsWith('/')) {
    options.headers = options.headers || {};
    options.headers['Authorization'] = 'Bearer ' + token;
  }
  return originalFetch.call(this, url, options);
};
```

#### Avatar por Defecto
- Si usuario tiene `avatar_url` â†’ muestra imagen
- Si no tiene avatar â†’ muestra inicial del nombre o ðŸ�™ (logo Kraken)
- Manejo de error: `onerror` fallback a iniciales

### Cambios en la Base de Datos

Tabla `users` (ya existÃ­a):
```sql
-- Columnas relevantes para auth:
- email (TEXT PRIMARY KEY)
- username (TEXT)
- pin_hash (TEXT) -- AHORA: guarda hash de contraseÃ±a (PBKDF2)
- is_superadmin (INTEGER)
- avatar_url (TEXT)
- created_at (REAL)
```

### Flujos de Uso

#### Primera ConfiguraciÃ³n (Setup Inicial)
1. Abrir Kraken â†’ detecta que no hay admin
2. Mostrar pantalla "ConfiguraciÃ³n inicial"
3. Pedir: username, password, PIN maestro, media_path
4. POST a `/api/setup/firsttime`
5. Crear admin + guardar PIN en JSON
6. Login automÃ¡tico

#### Login Normal
1. Pantalla "Â¿QuiÃ©n estÃ¡ viendo?" con usuarios
2. Click en usuario â†’ input de contraseÃ±a
3. POST a `/api/auth/login`
4. Guardar token en localStorage
5. Mostrar biblioteca

#### Crear Usuario Nuevo (desde Admin)
1. Click en engrane â†’ ingresar PIN maestro
2. Tab "Usuarios" â†’ click "Crear"
3. Ingresar: username, password
4. POST a `/api/admin/users`
5. O: generar cÃ³digo de invitaciÃ³n (Tab "Invitaciones")

#### Usar CÃ³digo de InvitaciÃ³n
1. Usuario externo recibe cÃ³digo (ej. `KRK-A3F9`)
2. En login, click "Tengo cÃ³digo de invitaciÃ³n"
3. Ingresar: cÃ³digo, username, password
4. POST a `/api/auth/register`
5. CÃ³digo se consume (un solo uso)

### Problemas Encontrados y Soluciones

#### Problema 1: Error 401 al generar cÃ³digos
- **Causa:** Endpoints usaban `@require_master_pin` en lugar de `@require_admin`
- **SoluciÃ³n:** Cambiar todos los endpoints de admin a usar `@require_admin` (usa token JWT)

#### Problema 2: Avatar no se veÃ­a
- **Causa:** ImÃ¡genes de avatar fallaban silenciosamente
- **SoluciÃ³n:** Agregar `onerror` handler que fallback a iniciales o ðŸ�™

#### Problema 3: PIN pedido dos veces
- **Causa:** Frontend pasaba PIN como parÃ¡metro a funciones, pero backend requerÃ­a header
- **SoluciÃ³n:** Auto-inyecciÃ³n de Bearer token en `window.fetch`, funciones sin parÃ¡metro `pin`

### Archivos Modificados

| Archivo | Cambios |
|---------|---------|
| `services/auth.py` | NUEVO - Sistema JWT |
| `routes/api.py` | +15 endpoints, decoradores `@require_admin` y `@require_master_pin` |
| `templates/index.html` | +500 lÃ­neas - Login, panel admin, gestiÃ³n de usuarios |
| `Cambios.md` | Este documento |

### Notas para Build

**TODO listo para v4.87:**
- âœ… Backend: Python OK
- âœ… Frontend: HTML/JS OK
- âœ… DB: Usa tabla `users` existente
- âœ… Config: PIN maestro en `runtime_config.json`

**Testing:**
1. Borrar DB de usuarios (o tabla completa)
2. Abrir Kraken â†’ debe mostrar setup inicial
3. Crear admin â†’ login automÃ¡tico
4. Click engrane â†’ panel admin
5. Generar cÃ³digo â†’ copiar
6. Abrir ventana incÃ³gnita â†’ usar cÃ³digo â†’ crear usuario

---



## Fixes Visuales y Funcionales (UI / UX)
- **Netflix View (Breadcrumbs Fix)**: Se restaurÃ³ la navegaciÃ³n de migas de pan superior. Al hacer clic en "Video" (`currentPath === 'Video'`), la vista Netflix no se reinicia a carpetas vainilla, manteniendo fluido el entorno grÃ¡fico premium.
- **Barra de BÃºsqueda Netflix**: Se eliminÃ³ el `input` inline de la cabecera Netflix en favor del buscador global, resolviendo definitivamente el problema de pÃ©rdida de foco al re-renderizar la UI (Analizado en `ANALISIS_VIDEO_SEARCH.md`).
- **TÃ­tulos Limpios (Regex)**: Se aÃ±adiÃ³ un mecanismo dinÃ¡mico en el renderizado de `createCard()` para purgar automÃ¡ticamente cualquier residuo de etiquetas `(tmdb-xxxxx)` extraÃ­das de los filenames o id3 tags (Afecta tanto a TÃ­tulos principales como a subtÃ­tulos de Artista).
- **IntegraciÃ³n de TMDB GÃ©neros**: Los gÃ©neros inyectados por la API externa (`tmdb_genres`) ahora son asimilados nativamente durante el armado de `media_type === 'video'`, sincronizando automÃ¡ticamente las etiquetas de la tarjeta y el filtro principal de pills.

## Core LÃ³gica de Agrupamiento
- **Independencia de PelÃ­culas**: Las pelÃ­culas ya no son falsamente envueltas en estructuras virtuales `type: 'folder'` cuando residen en carpetas profundas, permitiendo que todas sus acciones nativas (Play instantÃ¡neo, Favoritos, Listas) apunten fÃ­sicamente a sus `.mp4` correspondientes sin que el API colapse.

---

# Cambios Recientes (v4.83 - 2026-03-29)

## Video View Redesign (Biblioteca de Video)
- **CategorÃ­as: Dropdown â†’ Pills** (scroll horizontal en mÃ³vil)
  - Pill activo: glow/borde emerald
  - Al cambiar categorÃ­a, se resetea el filtro de gÃ©nero
- **GÃ©neros: Carousels â†’ Grid plano + chips**
  - Se muestran TODOS los shows en un solo grid
  - Chips de gÃ©nero arriba (solo si hay >1 gÃ©nero)
  - â€œTodosâ€� resetea el filtro
- **Directorios de Video: layout forzado a lista**
  - Si `currentLibrary === 'video'`, el contenedor usa `flex flex-col` (ignora grid/list toggle)
  - Temporadas/episodios y archivos sueltos renderizan con `createEpisodeRow()`

## MÃºsica
- **Zoom de mÃºsica: REVERTIDO** âœ… (`zoomLevels` restaurados; grid intacto)

## Escaneo â€œUltra RÃ¡pidoâ€� (OptimizaciÃ³n Delta)
- Skip inteligente comparando `mtime` + `size_bytes` (bÃºsquedas O(1) con `set`/`Set`)
- Merge de gÃ©neros: protege gÃ©neros editados manualmente si el re-escaneo regresa vacÃ­os

## Builds / DistribuciÃ³n
- Windows Installer (Inno Setup 6): `dist\\Kraken_Media_Server_Installer_v4.83.exe`
- Windows EXE: `dist\\Kraken_Windows_EXE_v4.83.zip`
- Mac: `dist\\Kraken_Mac_v4.83.zip` (y carpeta `dist\\Kraken_Mac\\`)

## Notas
- Release notes: `RELEASE_NOTES_v4.83.md` (legacy: `RELEASE_NOTES_v4.8.md`).

---

# Cambios Recientes (2026-03-25)

## 1. Runtime Config - Fix persistencia en EXE

### Problema
El EXE compilado con PyInstaller leÃ­a config.py desde el bundle (_MEIPASS), lo cual revertÃ­a cualquier cambio al reiniciar la app.

### SoluciÃ³n implementada
- Se crea `runtime_config.json` en `%APPDATA%\Kraken Media Server\`
- `config.py` ahora lee valores desde el JSON
- Los cambios se sincronizan en ambos archivos (JSON + config.py local)
- Solo el JSON se usa en modo EXE (evita error de permisos en Program Files)

### Archivos modificados
- `config.py` - LÃ³gica de load/save runtime config
- `routes/api.py` - Endpoints /api/setup y /api/settings escriben en JSON

### UbicaciÃ³n del JSON
- Windows: `C:\Users\USER\AppData\Roaming\Kraken Media Server\runtime_config.json`
- Mac: `~/Library/Application Support/Kraken Media Server/runtime_config.json`

---

## 2. Consola Integrada (Debug)

### DescripciÃ³n
Barra verde al final de la pÃ¡gina que al hacer click abre una konsola mostrando logs del servidor.

### CaracterÃ­sticas
- Barra visible abajo centro (estilo matrix verde)
- Muestra hasta 500 lÃ­neas de logs
- BotÃ³n para maximizar, cerrar y limpiar
- Escape de caracteres HTML (< >)

### Archivos modificados
- `routes/api.py` - Buffer de consola + endpoint /api/logs
- `templates/index.html` - Barra y panel de consola

### Endpoints
- `GET /api/logs` - Devuelve array de logs
- `POST /api/logs/clear` - Limpia el buffer

---

## 3. Downloader Mejorado

### Batch URLs
- Ahora acepta mÃºltiples URLs separadas por coma o salto de lÃ­nea
- El backend procesa cada URL y combina los resultados

### Velocidad de descarga (Concurrent Fragments)
- Selector nuevo: Normal / 2x / 4x
- Usa la opciÃ³n `concurrentfragments` de yt-dlp
- Descarga fragmentos en paralelo para mayor velocidad

### LÃ­mite de carga aumentado
- Ahora carga hasta 100 elementos inicial (antes 20)
- Incrementa de 100 en 100 al "Cargar mÃ¡s"

### Fix bug selections
- Seleccionar todo ya no reinicia la lista
- Las selecciones se mantienen al cargar mÃ¡s resultados

### Archivos modificados
- `routes/api.py` - LÃ³gica batch + concurrentfragments
- `app_tail.py` - UI selector velocidad + fixes

---

## 4. Launcher Silencioso (VBS)

### DescripciÃ³n
Archivo `iniciar_kraken.vbs` para ejecutar el BAT sin mostrar ventana de CMD.

### Uso
Ejecutar `iniciar_kraken.vbs` en vez de `launcher.bat`

### CÃ³digo
```vbscript
' Kraken Media Server - Launcher Silencioso
CreateObject("Wscript.Shell").Run """%~dp0launcher.bat""", 0, False
```

### Archivos creados
- `iniciar_kraken.vbs` (fuente + dist)

---

## 5. Build y DistribuciÃ³n

### Paquetes generados
- `dist/Kraken_Windows_v4.8.zip` - Portable Windows (.bat)
- `dist/Kraken_Mac_v4.8.zip` - Portable Mac
- `dist/Kraken_Windows_EXE_v4.8.zip` - EXE compilado (PyInstaller)
- `dist/Kraken_Media_Server_Installer_v4.8.exe` - Instalador Inno Setup

### Spec file (PyInstaller)
```spec
a = Analysis(
    ['app_offline.py'],
    ...
    hiddenimports=['flask', 'yt_dlp', 'mutagen', 'PIL', 'requests', ...]
)
pyz = PYZ(a.pure)
exe = EXE(pyz, ..., console=False, name='KrakenOffline')
```

### Comando build
```bat
pyinstaller --onedir --name KrakenOffline app_offline.py --add-data ...
```

---

## Notas tÃ©cnicas

### Rutas de archivos
- Videos: `D:\Skazo\Music\...` (configurable)
- Thumbnails: `{media_path}\thumbnails\`
- Temp HLS: `%LOCALAPPDATA%\Kraken Media Server\temp_streams\`
- Runtime config: `%APPDATA%\Kraken Media Server\runtime_config.json`

### Dependencias principales
- Flask + Flask-Compress
- yt-dlp
- mutagen
- Pillow (PIL)
- pywebview
- ffmpeg + ffprobe

### Modos de operaciÃ³n
- **Online**: Requiere internet, acceso via Cloudflare tunnel
- **Offline**: Sin internet, todo cacheado (PWA)
- **LAN**: Red local, sin internet, acceso por IP

---

## Pendiente / Por probar
- [ ] Probar batch URLs con mÃºltiples enlaces
- [ ] Probar selector de velocidad 2x/4x
- [ ] Test de instalaciÃ³n limpia
- [ ] Validar que el runtime config funciona en EXE instalado

---

# ðŸ“‹ RESUMEN RELEASE v4.8

## Paquetes disponibles
| Paquete | DescripciÃ³n |
|---------|-------------|
| `Kraken_Windows_v4.8.zip` | Portable Windows (.bat) |
| `Kraken_Windows_EXE_v4.8.zip` | EXE compilado (PyInstaller) |
| `Kraken_Mac_v4.8.zip` | Portable Mac |

## Features principales

### ðŸŽ¬ Video Streaming (HLS)
- Transcoding on-the-fly para compatibilidad con MKV
- Direct Play para MP4/Webm nativos
- ArtPlayer avanzado con PiP, velocidad, screenshots, gestos tÃ¡ctiles

### ðŸ’» App de escritorio (pywebview)
- Flask en hilo secundario
- WebView2 (Edge Chromium)
- Fallback a navegador externo

### ðŸ“± Offline Support
- LibrerÃ­as locales: hls.min.js, artplayer.js, tailwind.min.js, fontawesome.min.css, html2canvas.min.js

### âš™ï¸� Mejoras del downloader
- MÃºltiples URLs separadas por coma o salto de lÃ­nea
- Selector de velocidad: Normal / 2x / 4x
- 100 items por pÃ¡gina (antes 20)

### ðŸ�› Fixes
- Runtime config persistente en EXE (%APPDATA%)
- Consola de debug integrada (estilo matrix verde)
- Launcher silencioso VBS (sin ventana CMD)

### ðŸŽ¨ Admin
- Setup Wizard (primer uso)
- Settings Panel (cambiar email/PIN)
Audio Selector Robusto (ArtPlayer + HLS)

Se aÃ±adiÃ³ cambio de pista de audio estable incluso cuando el navegador no expone audioTracks.
Nuevo parÃ¡metro audio_track en /api/hls/play.
Reinicio controlado de sesiÃ³n HLS al cambiar pista, manteniendo tiempo de reproducciÃ³n.
Se devolviÃ³ selected_audio_track desde backend para sincronizar UI.
Fix crÃ­tico para pistas AC3/5.1

Se corrigiÃ³ error Unsupported channel layout "6 channels".
En transcodificaciÃ³n HLS el audio ahora se fuerza a AAC estÃ©reo (-ac 2) para mÃ¡xima compatibilidad.
Resultado: cambio de audio funcionando en archivos que antes daban 500.
Etiquetas de audio mejoradas (tipo VLC)

Se mejorÃ³ parseo de metadatos de pistas (title, language_code, channels, codec).
Labels mÃ¡s humanos (ej. EspaÃ±ol, JaponÃ©s) con detalle tÃ©cnico opcional (AAC 2.0, AC3 5.1).
Dedupe automÃ¡tico cuando hay pistas con nombres repetidos.
SubtÃ­tulos externos (estado previo consolidado)

DetecciÃ³n de subtÃ­tulos externos en carpeta del video, subs/ y subtitles/.
Soporte de selector en settings de ArtPlayer para tracks externos.
OptimizaciÃ³n de re-scan de biblioteca (alta ganancia)

services/library.py ahora usa escaneo delta:
si size_bytes + mtime no cambia, no reprocesa metadata.
scanned_paths pasÃ³ de lista a set (elimina cuello O(NÂ²) en limpieza).
OptimizaciÃ³n de playlists en generar_biblioteca_viva: de N+1 queries a query Ãºnica.
Backup de seguridad creado: services/library.py.bak_pre_delta.
Mejoras adicionales recomendadas (siguientes pasos)

Invalidar BIB_CACHE_BY_OWNER automÃ¡ticamente en endpoints de editar metadata / playlists / borrar.
AÃ±adir modo â€œSimple/Completoâ€� para labels de audio en UI.
Agregar menÃº rÃ¡pido de subtÃ­tulos (tamaÃ±o/color/fondo/posiciÃ³n) persistido en localStorage.
Medir tiempos antes/despuÃ©s de /actualizar_cache para dejar benchmark real.

---

# ImplementaciÃ³n: Streaming por ID + Token (Plex-Style) â€” v4.87

## Resumen
Se migrÃ³ el motor de reproducciÃ³n de video de **rutas fÃ­sicas expuestas** a un sistema de **IDs de base de datos + Tokens temporales**, similar a la arquitectura de Plex, Netflix y Amazon Prime Video. Las URLs de streaming ya no revelan la estructura de carpetas del servidor.

## Archivos Modificados

### `state.py` (1 lÃ­nea)
- Se agregÃ³ `STREAM_TOKENS = {}` como diccionario global en memoria para almacenar tokens activos con su ID de media asociado y timestamp de expiraciÃ³n.

### `services/library.py` (1 lÃ­nea)
- Se agregÃ³ `'id': row['id']` al diccionario `f` que se envÃ­a al frontend, exponiendo el Primary Key de SQLite de cada archivo multimedia.

### `routes/api.py` (18 lÃ­neas)
- **Nuevo endpoint `POST /api/stream/token`**: Recibe `{id: <media_id>}` en JSON. Genera un UUID v4 como token, lo almacena en `state.STREAM_TOKENS` con expiraciÃ³n de 4 horas, y devuelve `{token, id}` al frontend.

### `routes/hls.py` (40 lÃ­neas)
- **RefactorizaciÃ³n de `play_hls()`**: Ahora acepta dos modos:
  - **Modo nuevo (Plex-style)**: Recibe `id` + `token`. Valida token contra `state.STREAM_TOKENS`, verifica expiraciÃ³n, busca `rel_path` en SQLite por ID.
  - **Modo legacy (fallback)**: Si recibe `file=` sin `id`/`token`, funciona como antes.
- **Validaciones**: Token invÃ¡lido â†’ 403, Token expirado â†’ 403 (auto-elimina), ID no en DB â†’ 404.

### `templates/index.html` (32 lÃ­neas)
- **`playVideoMode(file)`** â†’ `async function` para soportar `await`.
- **Nuevo flujo**: Pide token primero (`POST /api/stream/token`), luego llama HLS con `id+token`.
- **Fix tÃ­tulos anidados**: `parts[2]` â†’ `parts[Math.max(0, parts.length - 2)]` (dinÃ¡mico).

## Flujo de ReproducciÃ³n
```
Click â†’ playVideoMode(file)
  â†’ POST /api/stream/token {id: 455}
  â†’ Backend genera UUID con TTL 4h
  â†’ GET /api/hls/play?id=455&token=abc123&sid=default
  â†’ Backend valida token â†’ busca rel_path en DB â†’ sirve video
```

## Seguridad
- Sin token vÃ¡lido: 403 Forbidden
- Token expirado: auto-elimina, 403
- Token de otro ID: 403
- Rutas fÃ­sicas del disco nunca se exponen en URL

## Pruebas Esenciales Pendientes
- [ ] Reproducir pelÃ­cula (1-click desde vista Netflix)
- [ ] Reproducir episodio de serie (navegando carpetas)
- [ ] Verificar que mÃºsica sigue funcionando normal (no usa tokens)
- [ ] Verificar Chromecast/Cast (token viaja en URL del HLS)
- [ ] Verificar expiraciÃ³n de tokens despuÃ©s de 4 horas
- [ ] Probar con archivo con caracteres especiales en el nombre


---

# v4.87 - 2026-04-01 (Build Final)

## Novedades Principales

### 1. Sistema de Autenticacion Completo (JWT)
- Login con email + contrasena (estilo Netflix/Plex)
- Tokens JWT firmados con HMAC-SHA256 (30 dias)
- Contrasenas hasheadas con PBKDF2 (100k iteraciones)
- Sistema de usuarios con roles (admin/usuario)

### 2. Panel de Administracion
- Gestion completa de usuarios (CRUD)
- Generacion de codigos de invitacion
- Duracion configurable de codigos (5 min -> 1 semana)
- Cambio de PIN maestro y media_path
- Todo protegido con autenticacion JWT

### 3. Seguridad Anti-Fuerza Bruta
- Rate limiting: 5 intentos -> 5 minutos de bloqueo
- Deteccion de IP correcta (Cloudflare: CF-Connecting-IP)
- Logging de intentos fallidos en consola
- Limpieza automatica despues de 1 hora

---

## Cambios Completos

### Rate Limiting (NUEVO)

Configuracion:
- MAX_LOGIN_ATTEMPTS = 5 (intentos maximos)
- LOCKOUT_DURATION = 300 (5 minutos de bloqueo)

Flujo:
1. Usuario intenta login
2. Verifica si IP esta bloqueada -> 429 si bloqueado
3. Contrasena incorrecta -> registra intento
4. 5 intentos fallidos -> bloquea IP por 5 min
5. Login exitoso -> limpia intentos anteriores

Deteccion de IP (soporta Cloudflare):
`python
def _get_client_ip():
    return request.headers.get('CF-Connecting-IP') or \
           request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or \
           request.remote_addr or 'unknown'
`

### Endpoints de Auth

| Endpoint | Metodo | Proteccion | Descripcion |
|----------|--------|-----------|-------------|
| /api/auth/users | GET | Publico | Lista usuarios para login |
| /api/auth/login | POST | Rate Limit | Login con contrasena |
| /api/auth/register | POST | Publico | Registro con codigo |
| /api/auth/verify | GET | JWT | Verifica token valido |
| /api/auth/set_password | POST | JWT | Cambiar contrasena |
| /api/auth/logout | POST | JWT | Logout |

### Endpoints Admin (requieren JWT de admin)

| Endpoint | Metodo | Descripcion |
|----------|--------|-------------|
| /api/admin/users | GET | Lista todos usuarios |
| /api/admin/users | POST | Crea usuario |
| /api/admin/users/<email> | DELETE | Elimina usuario |
| /api/admin/users/<email>/password | PUT | Resetea contrasena |
| /api/admin/invite | POST | Genera codigo |
| /api/admin/invite/validate | POST | Valida codigo |
| /api/admin/invite | DELETE | Invalida todos |
| /api/admin/config | PUT | Actualiza config |

---

## Problemas Resueltos

1. Error 500 al listar usuarios
   - Causa: Tabla users no tinha columna id
   - Solucion: Deteccion dinamica de columnas

2. Error 401 al generar codigos
   - Causa: Endpoints usaban @require_master_pin
   - Solucion: Cambiar a @require_admin

3. Codigo de invitacion no validado
   - Causa: No habia validacion previa
   - Solucion: Endpoint /api/admin/invite/validate

4. Rate limiting no detectaba IP real
   - Causa: No usaba CF-Connecting-IP
   - Solucion: _get_client_ip() con soporte Cloudflare

---

## Para Produccion

Capas de Seguridad:

| Capa | Proteccion |
|------|------------|
| Cloudflare | WAF, DDoS |
| Kraken Backend | Rate limit nativo |
| JWT Tokens | Firma HMAC-SHA256 |
| Contrasenas | PBKDF2 (100k iteraciones) |

---

## Archivos Modificados

| Archivo | Tipo | Descripcion |
|---------|------|-------------|
| services/auth.py | NUEVO | Sistema JWT completo |
| routes/api.py | MODIFICADO | Endpoints, decoradores, rate limiting |
| templates/index.html | MODIFICADO | Login, panel admin |

---

## PRUEBAS PENDIENTES v4.87

- [ ] Test login con usuario valido
- [ ] Test login con contrasena incorrecta (verificar rate limit)
- [ ] Test crear usuario desde panel admin
- [ ] Test eliminar usuario
- [ ] Test generar codigo de invitacion
- [ ] Test usar codigo de invitacion
- [ ] Test cerrar sesion
- [ ] Test login despues de lockout

---

## BUILD INFO

- Version: 4.87
- Fecha: 2026-04-01
- Estado: Listo para testing

---

# v4.87.1 - 2026-04-02 (Hotfix UX + Playback + Update + Cast)

## Novedades Principales

### 1. Vista de detalle unificada en Video (Series/Peliculas)
- Se consolido la experiencia de detalle para evitar duplicados al abrir "Mas informacion".
- La vista de series mantiene banner + info + selector de temporada + lista de episodios en el mismo flujo.
- Se corrigio el flujo de peliculas para entrar a detalle desde card sin romper el layout general.

### 2. UX del Hero en detalle
- Ajustes de botones en hero (Reproducir / Episodios / Mas informacion segun contexto).
- Eliminacion de elementos duplicados en cabecera cuando la informacion ya se muestra abajo.
- Limpieza del header de video (menos ruido visual en modo detalle).

### 3. Continue Watching (progreso real)
- Se completo el tracking de progreso para modo fallback (reproductor nativo), no solo ArtPlayer/HLS.
- Ahora el heartbeat de progreso se detiene correctamente al terminar o salir de reproduccion.
- Se habilito logica de "Continuar" tambien para peliculas en hero cuando existe progreso valido.

### 4. Banner de "Nueva version" corregido
- Fix backend en `/api/check_update`: ya no devuelve update siempre.
- Comparacion semantica de version (ej: 4.10 > 4.9) en backend y frontend.
- Se envia version local en query para validar correctamente si realmente existe update.

### 5. Cast (Chromecast) reforzado
- Inicializacion explicita de Google Cast con `__onGCastApiAvailable`.
- Setup de `CastContext` con `DEFAULT_MEDIA_RECEIVER_APP_ID`.
- Fallback seguro: si SDK/plugin no estan listos, no rompe el player y se desactiva plugin de forma controlada.

---

## Archivos Modificados (Hotfix)

| Archivo | Tipo | Descripcion |
|---------|------|-------------|
| templates/index.html | MODIFICADO | UX video detalle, cast init, update check semantico, progreso fallback |
| assets/js/hero_series.js | MODIFICADO | Logica de accion "Continuar" (series + peliculas) |
| routes/api.py | MODIFICADO | `/api/check_update` con comparacion de version real |
| app_offline.py | MODIFICADO | Version bump a 4.87 |

---

## Build y Distribucion

- PyInstaller ejecutado con `KrakenOffline.spec`.
- Installer generado con Inno Setup (`kraken_installer.iss`).
- Resultado:
  - `dist/KrakenOffline/KrakenOffline.exe`
  - `dist/Kraken_Media_Server_Installer_v4.87.exe`
- Se actualizaron archivos en `dist/Kraken_Mac` para mantener consistencia del paquete.

---

## Estado

- Version base de release: 4.87
- Hotfix aplicado: 4.87.1 (fecha 2026-04-02)
- Estado: Listo para validacion final de UX y Cast en dispositivos reales

---

# Cambios Recientes (v4.91 - 2026-04-11)

## SesiÃ³n de Trabajo: HLS Keepalive + Cast Fix + ReconexiÃ³n

### Resumen
ImplementaciÃ³n de mejoras crÃ­ticas al sistema de streaming HLS: timeout extendido a 20 minutos, soporte para Chromecast via dominio pÃºblico, reconexiÃ³n automÃ¡tica de sesiones expiradas, y keepalive ping durante pausas.

### ðŸŽ¯ Cambios en Backend

#### `state.py` â€” Timeout HLS Extendido
- **Cambio:** `max_inactive_seconds` de 600s â†’ 1200s (20 minutos)
- **FunciÃ³n:** `cleanup_old_hls_sessions()`
- **RazÃ³n:** Permite pausas largas sin destruir la sesiÃ³n FFmpeg (evita reconexiones molestas)
- **Log mejorado:** Mensaje ahora indica ">20 min sin actividad"

#### `config.py` â€” Dominio PÃºblico para Cast
- **Nueva variable:** `CAST_PUBLIC_URL = os.getenv('CAST_PUBLIC_URL', 'https://kraken.ederzu.com')`
- **UbicaciÃ³n:** LÃ­neas 98-100, junto a configuraciones de URL del servidor
- **RazÃ³n:** Chromecast no puede acceder a localhost; necesita URL pÃºblica accesible via HTTPS

#### `routes/hls.py` â€” Endpoint de ReconexiÃ³n + Cleanup Duplicado
- **Nuevo endpoint:** `POST /api/hls/reconnect`
  - Permite crear nueva sesiÃ³n HLS desde video ya conocido
  - Recupera `full_video_path` desde token o sesiÃ³n anterior
  - Limpia sesiÃ³n antigua antes de crear nueva
  - Soporta selecciÃ³n de pista de audio
  - Retorna nueva URL HLS + token + session_id
  - Endpoint resiliente: valida token, media_id, existencia de archivo
- **FunciÃ³n duplicada actualizada:** `cleanup_old_hls_sessions()` al final del archivo tambiÃ©n usa 1200s
- **Respuesta mejorada:** `hls_status` ahora incluye campo `alive: true/false`

#### `routes/api.py` â€” Endpoint de ConfiguraciÃ³n PÃºblica
- **Nuevo endpoint:** `GET /api/config/public`
- **Respuesta:**
  ```json
  {
    "cast_public_url": "https://kraken.ederzu.com"
  }
  ```
- **RazÃ³n:** Frontend necesita leer dominio pÃºblico para construir URLs de Cast accesibles desde cualquier dispositivo

### ðŸŽ¨ Cambios en Frontend

#### `templates/index.html` â€” Cast Fix + Keepalive + ReconexiÃ³n

##### 1. AutoJoinPolicy Mejorado
- **Cambio:** `ORIGIN_SCOPED` â†’ `TAB_AND_ORIGIN_SCOPED`
- **UbicaciÃ³n:** InicializaciÃ³n de Cast (`castContext.setOptions()`)
- **RazÃ³n:** Permite que mÃºltiples tabs del mismo origen se unan a la misma sesiÃ³n Cast

##### 2. Dominio PÃºblico para Cast
- **Carga automÃ¡tica:** `fetch('/api/config/public')` durante `DOMContentLoaded`
- **Variable global:** `window.__krakenPublicUrl` (sanitizada con `.replace(/\/+$/, '')`)
- **Uso:** ConstrucciÃ³n de URLs de Cast ahora usa `publicOrigin = window.__krakenPublicUrl || window.location.origin`
- **Resultado:** Chromecast accede a `https://kraken.ederzu.com` en vez de `http://localhost:xxxx`

##### 3. Keepalive Ping para Sesiones HLS
- **Funciones:** `startHlsKeepalive()` y `stopHlsKeepalive()`
- **Intervalo:** Cada 60 segundos durante video pausado
- **Endpoint:** `GET /api/hls/status?sid=XXX`
- **LÃ³gica:**
  - Inicia automÃ¡ticamente en evento `pause`
  - Se detiene en evento `play`
  - Si `status.alive === false`, limpia intervalo automÃ¡ticamente
- **Resultado:** Mantiene `last_activity` vivo, evita cleanup prematuro por inactividad

##### 4. ReconexiÃ³n Graceful
- **DetecciÃ³n de error:** Listener `art.on('error')` filtra errores HLS (network, manifest, timeout, 403, 404)
- **Overlay de reconexiÃ³n:** UI elegante con blur backdrop + botÃ³n "Reconectar"
- **Flujo de reconexiÃ³n:**
  1. Usuario hace clic en "Reconectar"
  2. `POST /api/hls/reconnect` con `old_session_id`, `token`, `media_id`, `audio_track`
  3. Backend crea nueva sesiÃ³n HLS
  4. Frontend actualiza URL con `art.switchUrl(newUrl)`
  5. Overlay se elimina, keepalive se reinicia
- **Manejo de errores:** Si falla, botÃ³n cambia a "Error â€” cerrar y reabrir" con fondo rojo
- **ProtecciÃ³n contra doble reconexiÃ³n:** Variable `_reconnecting` evita reconexiones simultÃ¡neas

### ðŸ“‹ Lista de Tareas Completadas

- [x] `state.py` â€” Cambiar timeout HLS de 600s a 1200s (20 min)
- [x] `config.py` â€” Agregar `CAST_PUBLIC_URL`
- [x] `routes/hls.py` â€” Endpoint `/api/hls/reconnect` + token en segmentos
- [x] `routes/api.py` â€” Endpoint `/api/config/public` para exponer `CAST_PUBLIC_URL`
- [x] `templates/index.html` â€” `autoJoinPolicy` + dominio pÃºblico para Cast + keepalive ping + reconexiÃ³n

### ðŸ”§ Archivos Modificados

| Archivo | LÃ­neas Afectadas | Tipo de Cambio |
|---------|------------------|----------------|
| `state.py` | LÃ­nea 40 | Timeout default |
| `config.py` | LÃ­neas 98-100 | Nueva variable |
| `routes/hls.py` | LÃ­neas 218-355, 460 | Nuevo endpoint + cleanup |
| `routes/api.py` | LÃ­neas 3086-3093 | Nuevo endpoint pÃºblico |
| `templates/index.html` | LÃ­neas 30, 1525-1534, 6014-6016, 6356-6478 | Cast fix + keepalive + reconexiÃ³n |

### ðŸŽ¯ Beneficios para el Usuario

1. **Pausas largas sin reconexiÃ³n:** 20 minutos de inactividad antes de destruir sesiÃ³n (vs 10 min anterior)
2. **Chromecast funcional:** URLs pÃºblicas accesibles desde cualquier dispositivo, no solo localhost
3. **ReconexiÃ³n automÃ¡tica:** Si sesiÃ³n expira, overlay elegante permite reconectar con 1 clic
4. **Sesiones estables:** Keepalive mantiene sesiÃ³n viva durante pausas largas (pausa para contestar telÃ©fono, etc.)

### âš ï¸� Notas TÃ©cnicas

- **Token en segmentos HLS:** Los segmentos ahora incluyen token en URL para validaciÃ³n
- **Cleanup duplicado:** FunciÃ³n `cleanup_old_hls_sessions()` existe en `state.py` y `routes/hls.py`; ambas usan 1200s
- **Compatibilidad Cast:** Requiere HTTPS en dominio pÃºblico para funcionar en producciÃ³n
- **Keepalive silencioso:** Errores de red durante pausa son silenciados para no spamear consola

---

## 2026-05-03 21:23 — Refactor UI Video (Fase A + inicio Fase B)

### Contexto
Se inició la unificación de la vista de video (estilo Netflix) para reducir acoplamiento en `renderLib()` sin romper funciones existentes de audio/video.

### Cambios aplicados

#### 1) Estado unificado de video (Fase A)
- **Archivo:** `templates/index.html`
- **Nuevo estado central:** `videoUIState`
  - `mode`, `activeCategory`, `genreFilter`, `gridRenderLimit`, `recommendationsOpen`, `search`, `pathDepth`, `detailView`.
- **Compatibilidad hacia atrás:** se crearon bindings con `Object.defineProperty` para mantener funcionando código legado que usa:
  - `window.netflixActiveCategory`
  - `window.netflixGenreFilter`
  - `window.netflixGridRenderLimit`
- **Sincronización derivada por render:** `syncVideoDerivedState()` se ejecuta antes de `_renderLibActual()`.

#### 2) Integración de estado en flujos clave
- `goHome()` resetea estado visual de video (`genreFilter`, `recommendationsOpen`, `gridRenderLimit`).
- `setLibraryMode('video')` normaliza límite de grid.
- `navigateUp()` actualiza categoría activa vía estado.
- `toggleRecommendations()` sincroniza `videoUIState.recommendationsOpen`.

#### 3) Extracción de lógica de filtros Netflix (Fase B parcial)
- **Nueva función:** `setupNetflixRootFilters(categoriesArray, genresArray)`
- Centraliza handlers y dropdowns de root video:
  - `filterByGenre`
  - `changeNetflixCategory`
  - `toggleCategoryDropdown`
  - `toggleGenreDropdown`
  - `toggleRecommendations`
  - `hideDropdownByType`
- Devuelve HTML de menús:
  - `categoryMenuHtml`
  - `genreMenuHtml`

#### 4) Extracción de recomendaciones
- **Nueva función:** `appendNetflixRecommendationsSection(container, uniqueShows)`
- Se movió fuera de `renderLib()`:
  - construcción de filas por género
  - flechas/scroll horizontal desktop
  - inyección de bloque `#recommendations-section`

### Resultado
- Se redujo complejidad del bloque root de video sin cambiar UX.
- Audio no se vio afectado en pruebas manuales.
- Base lista para siguiente fase: extraer `Hero + Grid + Load More` en función dedicada.

---
## 2026-05-03 21:51 — Refactor UI Video (avance adicional)

### Cambios aplicados en esta iteración

#### 1) Hero + Grid extraídos a helpers
- **Archivo:** `templates/index.html`
- **Nuevas funciones:**
  - `appendNetflixHero(container, heroItem)`
  - `appendNetflixGrid(container, showsToDisplay)`
- **Resultado:** el root de video dejó de tener bloques inline largos para hero y paginado de cards.

#### 2) Maratón modularizado
- **Nueva función:** `setupNetflixMarathon(uniqueShows)`
- Se reemplazó la definición inline de `window.shuffleVideoMarathon` dentro del root por una llamada directa al helper.
- **Resultado:** menos lógica embebida en `renderLib()` y misma UX de botón `Maratón`.

#### 3) Estado de render de video centralizado
- **Nueva función:** `getVideoRenderState(searchValue)`
- Centraliza flags usados en enrutado de video:
  - `isRoot`
  - `isSearching`
  - `shouldForceVideoList`
  - `isEpisodeQuery`

#### 4) Búsqueda root de video extraída
- **Nuevas funciones:**
  - `buildVideoRootSearchEntities(filtered, searchValue, activeCategory)`
  - `renderVideoRootSearchResults(container, filtered, searchValue)`
- Se reemplazó la rama inline `isSearching && isRoot && !isEpisodeQuery` por llamada a helper.
- **Resultado:** cache y ranking se mantienen, pero el flujo queda desacoplado.

#### 5) Catálogo root de Netflix extraído
- **Nueva función:** `buildNetflixRootCatalog(filtered)`
- Centraliza:
  - normalización de paths de video
  - categorías disponibles
  - categoría activa por defecto
  - `uniqueShows`
  - `genresArray`
- Se reemplazó bloque inline grande del root por:
  - `const { categoriesArray, uniqueShows, genresArray } = buildNetflixRootCatalog(filtered);`

### Resultado de arquitectura
- `renderLib()` quedó significativamente más corto en la rama de video.
- Se preservó comportamiento funcional (sin cambios de UX intencionales).
- Audio permanece sin cambios de lógica.

---

## 2026-05-03 22:50 - Refactor UI Video (Fase C Final) y Mejoras MÃ³viles

### Contexto
Tercera y Ãºltima etapa de la unificaciÃ³n del render de video. AdemÃ¡s, se aplicaron mejoras visuales al reproductor y la experiencia mÃ³vil estilo Netflix.

### Cambios de Arquitectura en Video
- **ExtracciÃ³n de Cabeceras:**
  - `renderVideoPathHeader(container, shouldForceVideoList)` (tÃ­tulo + botÃ³n subir adaptativo).
  - `renderVideoDetailHeroAndSeasonControls(container, filtered)` (hero detalle + selector de temporada + acciones).
- **ExtracciÃ³n de Directorios:**
  - `buildVideoDirectoryGroups(filtered, isSearching)`
  - `renderVideoFolderGroups(container, groups, shouldForceVideoList)`
- **Resultado:** `renderLib()` ahora es casi 100% orquestador en la rama de video, llamando a funciones modulares y limpias.

### Cambios Visuales y de UX (Netflix/Plex Style)
- **Sidebar Global (Drawer):**
  - El menÃº lateral dejÃ³ de ser persistente. Ahora es un "drawer" (overlay) que se abre y cierra (`sidebar-open`).
  - AÃ±adido botÃ³n hamburguesa en desktop.
  - Cierre con la tecla `Esc` y al dar clic fuera del menÃº (backdrop blur).
  - IntegraciÃ³n fluida: el drawer se oculta automÃ¡ticamente al iniciar reproducciÃ³n de video.
- **Reproductor de Video (`#player-bar`):**
  - Se eliminÃ³ el margen lateral izquierdo (`md:ml-64`) ya que el menÃº no ocupa espacio en el flujo normal.
  - Se ajustÃ³ el reproductor para no superponerse a la consola del desarrollador, elevÃ¡ndolo ligeramente (`bottom-[24px]`) y reestableciendo el botÃ³n y panel de consola a sus ubicaciones anteriores en la parte inferior (`bottom:0` y `bottom:24px`).
- **Vista MÃ³vil (EstadÃ­sticas):**
  - Se escondieron las estadÃ­sticas de reproducciÃ³n (`#lib-stats`) en un acordeÃ³n desplegable para mantener la interfaz inicial mÃ¡s limpia y Ã¡gil.

### Estabilizacin Global de Navegacin y UI (04-Mayo-2026)
- **Barra Superior Persistente:**
  - Implementacin de una barra superior fija de 40px con el logo de Kraken centrado y estética metálica.
  - Consolidacin del botn de men hamburguesa como elemento global en la barra superior para Desktop y Mvil.
- **Rediseo de Controles de Librera:**
  - Reubicacin de los botones de Vista (Grid/List) y el Switch de Offline en la parte superior de la sidebar.
  - Implementacin de un **Switch tipo Pastilla (Pill Toggle)** robusto basado en CSS nativo para garantizar animaciones fluidas y estados claros en dispositivos mviles.
  - Optimizacin de tamaos de botones (40px) para mejorar la usabilidad tctil en celulares.
- **Correcciones de Estructura y UX:**
  - Resolucin de solapamientos de capas (z-index) entre la barra superior y el men lateral.
  - Limpieza de headers redundantes en las vistas de msica y video para una interfaz ms despejada.
  - Sincronizacin mejorada del estado Offline mediante eventos globales y gestin de localStorage.
# Historial de Cambios - Kraken Media Server

## [v4.90] - 2026-05-05 (Actual)
### 🔞 Adult Vault & Seguridad
- **Sistema de Bóveda Oculta**: Implementación de capa de seguridad lógica para ocultar contenido sensible de la biblioteca principal.
- **Acceso por Palabra Secreta**: Nueva "Puerta Trasera" en el panel de configuración. Al ingresar la palabra secreta `adult` en el campo de "Código Especial", se revela el panel de administración de la bóveda.
- **Filtrado Dinámico de API**: El endpoint `/api/biblioteca` ahora filtra automáticamente ítems marcados como `is_adult` a menos que se valide el PIN maestro en los headers.
- **Categoría Virtual 🔞**: Integración en el catálogo tipo Netflix de una categoría exclusiva para contenido adulto, visible únicamente bajo sesión administrativa.

### 🛠️ Mejoras de Backend & Fixes
- **Fix Edición Masiva**: Corregido error 400 (Bad Request) que impedía actualizar metadata de múltiples archivos simultáneamente ("Falta path").
- **Auto-Tagging Inteligente**: El sistema ahora marca automáticamente como `is_adult` cualquier contenido cuyo rating (TMDB) coincida con los filtros configurados por el usuario.
- **Persistencia de Configuración**: Sincronización total entre `config.py` y el frontend para mantener los filtros de ratings seleccionados.
- **Base de Datos**: Migración de la tabla `media` para incluir soporte nativo para el flag de contenido restringido.

### 🌐 Red & Conectividad
- **Acceso LAN Desbloqueado**: Modificada la configuración de `app_offline.py` para permitir conexiones desde la red local (0.0.0.0) en lugar de solo localhost, permitiendo el uso de Kraken en dispositivos móviles dentro de casa a máxima velocidad.

#### Contexto Técnico del Control Remoto (14-Jul-2026)
- **Idea base**:
  - Kraken ya detectaba varios dispositivos por usuario, pero solo permitía mandar comandos sueltos a un `sid`.
  - Esta fase convirtió ese comportamiento en un modo de control manual más estable, sin romper la independencia natural entre PC, celular y tablet.
- **1. El controlador no reemplaza al reproductor**:
  - Cada dispositivo sigue con su propia cola, su propio estado y su propia reproducción.
  - El link `controller_sid -> target_sid` solo define quién puede mandar acciones remotas a quién.
- **2. El heartbeat publica estado enriquecido**:
  - En cada `/status`, el cliente ahora reporta:
    - si está reproduciendo
    - volumen
    - tipo de media (`audio` / `video`)
    - modo de librería
    - nombre y tipo de dispositivo
  - Eso permite que el equipo controlador vea el estado real del otro dispositivo sin mezclar sesiones.
- **3. Los comandos dejaron de pisarse**:
  - Antes `PENDING_COMMANDS[target_sid]` guardaba una sola orden.
  - Ahora cada destino recibe una cola (`remote_commands`), para que varios toques rápidos como `pause`, `next`, `seek` o `vol+` no se pierdan.
- **4. El frontend separa control de reproducción local**:
  - `Controlar dispositivo` enlaza equipos para mandar acciones.
  - `Reproducir aquí` sigue siendo el comportamiento local normal de Kraken.
  - Así no se rompe el caso donde PC, celular y tablet usan la misma cuenta pero hacen cosas distintas al mismo tiempo.
- **5. Widget remoto + modal del radar**:
  - El radar sigue agrupando por usuario, pero dentro del modal ahora se puede elegir la sesión concreta.
  - Una vez enlazado, aparece un widget flotante con estado y controles del destino.
- **6. Compatibilidad audio/video**:
  - `play/pause`, volumen y seek intentan resolver primero si hay video activo y, si no, usan el player de audio.
    - `artist`
    - `type`
  - Ese payload se manda al destino por el mismo canal remoto ya existente (`/control` -> `remote_commands`).
  - El dispositivo destino interpreta `play_media_...` y trata de localizar el archivo dentro de su propia biblioteca.
  - Si lo encuentra, llama a `playNow(path)` y arranca la reproducci�n normal del lado remoto.
  - Si no encuentra match exacto y es audio, intenta un fallback simple para no perder el intento de reproducci�n.
- **Por qu� se hizo as�**:
  - No era buena idea compartir la cola o la memoria entre equipos.
  - Esta soluci�n reutiliza el �ndice normal de Kraken y mantiene la independencia por dispositivo.
  - Permite mandar una canci�n o video espec�fico sin obligar sincronizaci�n total entre sesiones.

#### Pr�xima Evoluci�n Recomendada: Dispositivo de Reproducci�n Activo
- **Idea**:
  - Lo actual es un modo de control manual y env�o expl�cito.
  - Lo siguiente ser�a un modo m�s c�modo: elegir un `dispositivo de reproducci�n activo`.
- **Comportamiento esperado**:
  - `Sin destino activo`: tocar una canci�n reproduce localmente.
  - `Destino remoto activo`: tocar una canci�n reproduce directamente en ese dispositivo remoto.
  - `Modo control`: sigue disponible para play/pause/seek/next/volumen sin alterar por fuerza el comportamiento de tocar.
- **Ventaja**:
  - Ya no necesitar�as pulsar `mandar` cada vez.
  - Bastar�a con decir: `mi salida actual es la PC`, y desde ah� todo lo que elijas en el celular se lanzar�a en la PC.
- **Por qu� conviene como capa adicional**:
  - Porque no reemplaza el modo actual ni rompe el flujo local.
  - Solo agrega una redirecci�n opcional en el momento de elegir contenido.
#### Correccion de inicio HLS y pantalla completa (08-Sep-2026)
- **Inicio HLS mas robusto**: la carga de segmentos comienza inmediatamente; el reproductor espera aproximadamente 8 segundos de buffer antes de iniciar, con un margen de arranque de 20 segundos para redes lentas.
- **Prevencion de saltos falsos**: `playNext()` ya no se ejecuta si el video nunca llego a reproducirse. Esto protege los casos donde falla el manifiesto, la red no entrega segmentos o la sesion HLS se reconecta.
- **Recuperacion lenta**: si el buffer tarda mas de 20 segundos, se muestra un aviso pero la comprobacion continua para permitir que el video arranque cuando la red se recupere.
- **Pantalla completa unificada**: el boton externo usa ArtPlayer cuando el video corre por HLS y conserva el fallback nativo para reproducciones directas. Tambien se limpian los estilos al salir con `Escape`.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Correccion de reproduccion para MKV con AC-3 en Windows (08-Sep-2026)
- **Caso reproducido**: `Anticristo (2009) - (tmdb-17609).mkv` contiene video H.264 1080p y dos pistas de audio AC-3 5.1. VLC lo reproduce, pero el navegador requiere convertir el audio a AAC.
- **Causa real**: al detectar el encoder `h264_nvenc`, el backend imprimia el simbolo Unicode `✓`. En la consola Windows `cp1252`, ese log provocaba `UnicodeEncodeError` antes de iniciar FFmpeg.
- **Correccion**: se reemplazaron esos simbolos por mensajes ASCII en `services/hls_transcoder.py`. La sesion ya inicia FFmpeg, crea la playlist y genera segmentos HLS correctamente.
- **Validacion**: se comprobo el mismo archivo con la ruta real de transcodificacion y se generaron segmentos activos sin que el proceso terminara.
- **Archivos tocados**: `services/hls_transcoder.py`. No se hizo push ni commit.
#### HLS progresivo para peliculas con timeline completo (08-Sep-2026)
- **Problema observado**: Opera reproducia el MKV directamente, mientras Kraken podia quedarse en el primer tramo de la pelicula porque la playlist se servia como `stream` y parecia una transmision viva.
- **Cambio de playlist**: el modo progresivo ahora usa `-hls_playlist_type event`. Esto permite comenzar con los primeros segmentos y continuar ampliando la misma linea de tiempo hasta completar la pelicula.
- **Duracion completa**: al terminar FFmpeg, la playlist conserva todos los segmentos y queda lista para seek/reanudacion como VOD.
- **Cache corregida**: las respuestas `playlist.m3u8` se sirven con `no-store` para evitar que el navegador reutilice una playlist parcial.
- **Archivos tocados**: `services/hls_transcoder.py`, `routes/hls.py`. No se hizo push ni commit.
#### Correccion de estado de video en heartbeat (08-Sep-2026)
- **Problema observado**: los logs mostraban siempre `time=0`, `duration=0` e `is_playing=false` porque el frontend buscaba el video en `#video-screen`, un contenedor que ya no existe.
- **Correccion**: el heartbeat y el progreso ahora buscan el video en `#cine-screen video`, `#artplayer-container video` y `#main-video`.
- **Resultado**: el control remoto, el progreso de usuario y los logs `/status` reflejaran el estado real de ArtPlayer/HLS o del fallback nativo.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Mejor manejo cuando el navegador rechaza el inicio HLS (08-Sep-2026)
- **Problema observado**: HLS podia tener segmentos disponibles, pero `video.play()` podia ser rechazado por el navegador despues de la carga asincrona. El loader quedaba visible y parecia que la pelicula estaba congelada.
- **Correccion visual**: si el inicio automatico es rechazado, Kraken oculta el loader, muestra un aviso y permite iniciar desde el control de reproduccion.
- **Diagnostico HLS**: se agregaron logs de errores fatales de red y media, con recuperacion automatica para errores recuperables.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Reencode de video cuando el audio necesita transcodificacion (08-Sep-2026)
- **Diagnostico confirmado**: el navegador solicitaba repetidamente `seg_000.ts` y `seg_001.ts`, sin avanzar a `seg_002.ts`. La sesion HLS permanecia viva, pero el primer tramo no era aceptado correctamente por el decodificador del navegador.
- **Causa probable corregida**: el flujo anterior copiaba el H.264 del MKV y solo convertia el audio AC-3. Eso podia dejar timestamps o puntos de entrada incompatibles para HLS.js.
- **Cambio**: cuando el audio necesita transcodificacion, FFmpeg ahora tambien reencodea el video a H.264 con perfil Main, GOP estable y puntos de entrada cada 2 segundos.
- **Validacion**: `Anticristo (2009)` genero segmentos continuos con video H.264 Main y audio AAC; el proceso permanecio activo sin errores.
- **Costo**: esta ruta consume mas GPU/CPU que copiar el video, pero solo se aplica a archivos que no pueden reproducirse directamente en navegador.
- **Archivos tocados**: `services/hls_transcoder.py`. No se hizo push ni commit.
#### Cache desactivada para segmentos HLS (08-Sep-2026)
- **Problema observado**: la sesion recibia `200` para los primeros segmentos y luego `304` al revalidar `seg_000.ts` y `seg_001.ts`, quedando HLS.js atrapado en el inicio.
- **Correccion**: playlists y segmentos ahora se sirven con `conditional=False`, sin ETag y con `Cache-Control: no-store`, para que cada solicitud reciba el contenido actual completo.
- **Objetivo**: evitar que respuestas `304` sin cuerpo interfieran con el avance entre fragmentos mientras FFmpeg genera la pelicula.
- **Archivos tocados**: `routes/hls.py`. No se hizo push ni commit.
#### Arranque HLS basado en fragmentos anexados (08-Sep-2026)
- **Problema observado**: la playlist y los primeros dos segmentos llegaban con `200`, pero el navegador permanecia en `is_playing=false` y no solicitaba `seg_002.ts`.
- **Correccion**: el reproductor ahora inicia tambien al recibir dos eventos `FRAG_BUFFERED` de HLS.js, sin depender exclusivamente de `video.buffered`.
- **Configuracion corregida**: se usa la opcion oficial `autoStartLoad` de HLS.js en lugar de la clave obsoleta `autoStart`.
- **Resultado esperado**: una vez anexados los primeros fragmentos, el elemento `<video>` debe comenzar y HLS.js continuar solicitando los siguientes segmentos.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Refresco del playlist HLS durante la transcodificacion (08-Sep-2026)
- **Diagnostico confirmado**: en `sess_te2mbikyg` FFmpeg genero continuamente `seg_000.ts` hasta al menos `seg_168.ts`, por lo que el archivo y la transcodificacion estaban bien. El navegador solo solicito el playlist inicial y los primeros segmentos; por eso quedaba mostrando una duracion corta (`24.024` segundos) y se detenia.
- **Resultado de la prueba**: el temporizador que llamaba `startLoad()` cada 4 segundos hizo que HLS.js volviera a pedir `seg_001.ts` y `seg_002.ts`, reiniciando su ventana de carga cerca del segundo 11.9. Esto genero el aviso de decodificacion aunque FFmpeg siguiera produciendo segmentos.
- **Correccion final**: se retiro el temporizador. HLS.js conserva `autoStartLoad` y su mecanismo nativo de recarga de playlists, sin reiniciar la posicion de carga durante la reproduccion.
- **Configuracion conservada**: se mantiene desactivado el modo de baja latencia y se mantiene `liveDurationInfinity: false`, para que la duracion de la pelicula pueda crecer sin tratarla como una transmision infinita.
- **Diagnostico adicional**: se agrego el evento `LEVEL_LOADED`, que registra si el playlist sigue vivo, su duracion acumulada y el ultimo segmento visible para HLS.js.
- **Limpieza**: ya no existe un temporizador externo que pueda interferir con el estado interno de HLS.js.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Soporte experimental para segmentos HLS fMP4 (09-Sep-2026)
- **Objetivo**: probar una alternativa mas robusta que MPEG-TS para timestamps y Media Source Extensions, sin migrar a DASH ni cambiar el reproductor.
- **Flag reversible**: `HLS_SEGMENT_TYPE=mpegts` conserva el comportamiento actual. Para probar fMP4 se puede iniciar Kraken con `HLS_SEGMENT_TYPE=fmp4`.
- **Implementacion fMP4**: FFmpeg usa `-hls_segment_type fmp4`, genera `init.mp4` y segmentos `seg_###.m4s`.
- **Servidor**: Flask entrega `init.mp4`, `.m4s` y `.ts` con MIME correcto y sin cache. La espera inicial y `/api/hls/status` reconocen ambos tipos de segmento.
- **Alcance**: la playlist sigue siendo HLS `EVENT`; este cambio puede mejorar decodificacion y timestamps, pero no garantiza arranque desde el segundo 0.
- **Archivos tocados**: `config.py`, `services/hls_transcoder.py`, `routes/hls.py`. No se hizo push ni commit.
#### Mejoras visuales de biblioteca de video y continuidad (09-Sep-2026)
- **Seguir viendo persistente**: se agrego `GET /api/progress/continue-watching`, que consulta el progreso de videos incompletos guardado por usuario y evita depender del cache del navegador.
- **Carrusel de continuidad**: la vista raiz de video muestra una fila `Seguir viendo` con poster, porcentaje visto y boton para reanudar desde el segundo guardado.
- **Reanudacion segura**: al elegir una tarjeta de continuidad, el reproductor espera a tener una duracion valida antes de aplicar el seek. En HLS no fuerza el seek mientras el inicio protegido todavia esta preparando el stream.
- **Progreso en tarjetas**: las tarjetas de video muestran una barra de avance cuando hay progreso disponible.
- **Preview informativo**: en escritorio, al pasar el cursor sobre una tarjeta con TMDB se carga bajo demanda el backdrop de TMDB. No se reproduce video y se desactiva en movil o dispositivos sin hover.
- **Skeleton de caratulas**: las imagenes lazy muestran un shimmer hasta que terminan de cargar; los errores tambien cierran el estado de carga.
- **Atajos del reproductor**: `Space`/`K` play-pause, flechas izquierda/derecha seek de 10 segundos, flechas arriba/abajo volumen, `M` mute y `F` pantalla completa. No interfieren con inputs ni dialogos.
- **Accesibilidad de movimiento**: se respeta `prefers-reduced-motion` para animaciones, transiciones y skeletons.
- **Compatibilidad**: los cambios de tarjeta y preview viven en el flujo de video; no cambian el layout ni la reproduccion de audio. El preview se oculta en movil.
- **Archivos tocados**: `templates/index.html`, `routes/api.py`. No se hizo push ni commit.
#### Salida activa y preferencias de subtitulos (09-Sep-2026)
- **Salida activa persistente**: el dispositivo remoto elegido se guarda localmente y se restaura solo si sigue en linea; si desaparece, se limpia automaticamente.
- **Sincronizacion del radar**: el radar ahora actualiza el destino remoto cuando cambia su estado o deja de estar disponible.
- **Cambio rapido de salida**: el widget permite abrir de nuevo el selector y elegir otro dispositivo, y el modal incluye `Usar este equipo como salida`.
- **Preferencias de subtitulos**: los tamanos quedan en `18`, `22`, `28` y `36 px`, aumentando 2 px respecto a la configuracion anterior en cada nivel.
- **Archivos tocados**: `templates/index.html`. No se hizo push ni commit.
#### Preparacion de release v4.98 (10-Sep-2026)
- Se unificaron las versiones de `app_offline.py`, `templates/index.html`, `README.md` e Inno Setup en `4.98`.
- Se generara el ejecutable offline con `KrakenOffline.spec` y el instalador con `kraken_installer.iss`.
- Este release incluye las mejoras de continuidad de video, salida activa remota, subtitulos y UI documentadas arriba.
#### Deteccion segura de posibles duplicados (11-Sep-2026)
- Se agrego un detector bajo demanda para audio que separa `Mismo contenido` (hash SHA-256) de `Posible duplicado` (artista, titulo y duracion aproximada).
- Las variantes con marcadores como `Acoustic`, `Live`, `Remix`, `Instrumental`, `Unplugged`, `Demo`, `Remaster`, `Cover` y similares no se mezclan automaticamente.
- Se agrego el panel `Posibles duplicados`, accesible desde el menu lateral, con acciones explicitas para conservar, ocultar/restaurar o eliminar cada archivo. No hay borrado automatico.
- Los archivos ocultos permanecen indexados para poder restaurarlos, pero dejan de mostrarse en la biblioteca normal.
- Las tarjetas de la biblioteca muestran un distintivo de duplicado pendiente de revision.
- Al eliminar un archivo se limpian tambien sus referencias en playlists, historial, progreso de reproduccion y candidatos de duplicado.
- El escaneo se ejecuta en segundo plano y solo calcula hashes para archivos que ya comparten tamano y duracion, reduciendo el impacto sobre la biblioteca.
- **Archivos tocados**: `services/database.py`, `services/duplicates.py`, `services/library.py`, `routes/api.py`, `templates/index.html`. No se hizo push ni commit.
- El panel de duplicados ahora distribuye cada grupo en columnas independientes en escritorio y conserva una sola columna en movil para facilitar la comparacion.
- Se agrego paginacion de 60 grupos por tanda y un boton `Cargar mas grupos` para evitar saturar el navegador cuando el informe contiene cientos de grupos.
- La revision visual de duplicados se reorganizo: cada grupo muestra el original como tarjeta de referencia y sus duplicados en una lista vertical, con datos compactos de artista, album, duracion, peso y ruta.
- La seleccion de duplicados ahora es global entre grupos y tandas cargadas; se agregaron `Seleccionar cargados`, `Limpiar seleccion` y `Borrar seleccionados` con una sola confirmacion y PIN.
- Los grupos se separan en `Identicos confirmados` y un apartado colapsado para `Album distinto o posible duplicado`; la seleccion rapida solo marca los identicos confirmados para reducir el riesgo de borrar una edicion valida.
- Se corrigio el panel de duplicados para conservar el scroll interno, cargar todas las tandas sin mensajes de estado engañosos y registrar correctamente la seleccion individual de cada checkbox.
- Se unifico el desplazamiento en un solo contenedor que incluye los grupos y `Cargar mas grupos`, evitando que el panel corte la lista por tener scrolls anidados.
- La coincidencia fuerte ahora considera mismo artista/titulo, album, tamano y una diferencia maxima de 2 segundos en duracion; los casos con album diferente siguen protegidos en revision manual.
- Se corrigio la lectura de caratulas embebidas en MP3: ahora se acepta cualquier frame ID3 `APIC:*`, incluyendo claves descriptivas generadas por distintos etiquetadores.
- Se corrigio el lazy loading de caratulas: ahora se comprueba el atributo `src` real antes de cargar `data-src`, evitando que algunos navegadores consideren cargada la URL de la pagina y muestren el fallback generico.
- Se ajusto tambien el callback del `IntersectionObserver`, que conservaba la condicion anterior y podia impedir la carga al entrar la tarjeta en pantalla.
- El auto-tagger de generos ahora reutiliza el mapeo controlado de Kraken para no tomar cualquier tag secundario como genero principal; solo procesa `Otros`, vacios o `Unknown`.
- Se agrego Deezer como segunda opinion cuando Last.fm no entrega un genero reconocido, sin modificar archivos que ya tienen un genero valido.
- La radio por similitud ahora da mayor peso al mismo genero, manteniendo artista y album como señales adicionales, para evitar saltos aleatorios entre estilos distintos.
- Cuando los tags del artista no son suficientes, el auto-tagger consulta tambien la cancion concreta en Last.fm antes de usar Deezer; al terminar invalida el cache de mixes para que las radios se reconstruyan con los nuevos generos.
- La radio por similitud agrega una proteccion de coherencia: con un genero valido, ordena primero coincidencias del mismo genero, despues canciones sin genero y deja otros estilos como fallback final.
- MusicBrainz se agrego como primera fuente del auto-tagger para buscar la grabacion concreta por artista y titulo, y luego el artista; Last.fm y Deezer quedan como respaldos. Se mantiene la regla de no tocar generos ya validos.
- Se corrigio el auto-tagger para validar contra el mismo PIN maestro persistente que usa el resto de Kraken (`runtime_config.json`), evitando la discrepancia entre `3041` y el valor antiguo de `config.py`.

#### Mejoras de recomendaciones de video, subtitulos y reproduccion (16-17-Oct-2026)
- **Inicio de video**: la portada de peliculas y series ahora muestra una seleccion diaria de hasta cuatro generos de la biblioteca, estable durante el dia y rotativa al siguiente. `Ver todo` abre el catalogo existente con el filtro de genero correspondiente; la cuadrilla completa sigue debajo y no se reemplaza.
- **Subtitulos online**: se agrego SubDL v2 como proveedor principal configurable desde Ajustes y se conserva Podnapisi como respaldo, incluyendo avisos de proveedor cuando la busqueda no devuelve resultados. Las busquedas normalizan etiquetas de idioma y consideran si falta Espanol antes de dar por completa una respuesta en Ingles.
- **Descarga y lectura de SRT**: se admiten enlaces de descarga de SubDL con validacion de hosts, extraccion de SRT desde ZIP y normalizacion de subtitulos con indices o saltos de linea irregulares sin alterar sus marcas de tiempo. La entrega de SRT evita cache para que los cambios se reflejen al probarlos.
- **Analisis HLS**: `HLSTranscoder` separa compatibilidad de reproduccion directa de compatibilidad de copia en HLS, detecta subtitulos de texto incrustados y conserva los datos de analisis para el reproductor. Los H.264 compatibles pueden copiarse a segmentos en vez de recodificarse; si FFmpeg termina inmediatamente durante esa ruta, se reintenta con recodificacion. Se ajustaron los segmentos a 4 s y se escriben temporalmente antes de publicarlos para evitar que el servidor lea un segmento incompleto. El seek de inicio se pasa a FFmpeg.
- **Analisis musical**: BPM y energia se calculan sobre una muestra de 35 s desde el segundo 15 para reducir el efecto de intros silenciosas, con fallback al inicio en pistas cortas. Se calibra energia a una escala 1-100, se priorizan canciones mas escuchadas y favoritas, y el cache de mixes/biblioteca se invalida por lotes al guardar resultados.
- **Orden del repositorio**: scripts de reparacion puntuales y copias antiguas se trasladaron a `_archive`; los specs de PyInstaller dejaron de incluir fuentes antiguas ya retiradas. No se incluyeron datos locales ni artefactos de compilacion en el control de versiones.
- **Build v4.99**: compilados `dist/Kraken/Kraken.exe`, `dist/KrakenOffline/KrakenOffline.exe` y `dist/Kraken_Media_Server_Installer_v4.99.exe`. El spec principal usa `app.py` como entrypoint modular y el spec offline elimina una referencia `collections.deque` que PyInstaller no podia resolver como modulo.
- **Validacion pendiente de usuario**: la compilacion termino correctamente, pero la compatibilidad final de subtitulos y HLS debe probarse con archivos representativos en Kraken.

#### Release v4.99.1, Gestos del Reproductor y Ecosistema Android TV (18-20-Oct-2026)
- **Gestos del reproductor en pantalla completa**: se implementaron gestos tactiles estilo YouTube en `templates/index.html`. Doble toque en el tercio izquierdo para retroceder 10 segundos, doble toque en el tercio derecho para adelantar 10 segundos (ambos acumulables con indicador numerico visual HUD), y doble toque en el tercio central para alternar pausa y reproduccion con efecto de onda (ripple).
- **Auto-ocultado de controles en pantalla completa**: la barra inferior de controles, el titulo y el boton volver ahora se ocultan automaticamente tras 4 segundos de inactividad, evitando que se queden visibles en dispositivos tactiles y tabletas debido a estados de hover residuales.
- **Limpieza de titulos en reproductor**: se eliminaron extensiones de archivo y sufijos de identificadores TMDB de la barra superior del reproductor.
- **Compilacion de instalador v4.99.1**: actualizado `kraken_installer.iss` a version 4.99.1 y generado `dist/Kraken_Media_Server_Installer_v4.99.1.exe`.
- **API liviana para Android TV (`GET /api/tv/library`)**: implementado en `routes/api.py` con paginacion compacta (1 a 60 elementos), validacion JWT Bearer en `Authorization` (sin cookie en `get_user_from_request()`), soporte de modo ninos y proteccion de contenido para adultos mediante cabecera `X-Master-Pin`.
- **Cache de miniaturas para TV (`GET /api/tv/poster/<path>`)**: implementado en `routes/api.py`. Redimensiona caratulas a 185x278 JPEG (calidad 82; ~18 KB fue una muestra, no un tamaño garantizado) y las cachea en `THUMBNAILS_FOLDER/tv_cache` con cabeceras `Cache-Control: public, max-age=31536000, immutable`. Se corrigio el manejo de passthrough de Flask (`source.direct_passthrough = False`). La conversión actual es síncrona dentro de la petición y esta ruta no valida Bearer explícitamente.
- **Seguridad en tokens de reproduccion (+18)**: en `POST /api/stream/token` y `routes/hls.py`, los videos marcados como adultos validan el PIN maestro antes de emitir el token y al iniciar el streaming HLS (`adult_authorized`), devolviendo 403 Forbidden si no esta autorizado.
- **Cliente nativo Android TV (`KrakenTV`)**: creado en `../KrakenTV` con Kotlin, AndroidX Leanback y Media3 (ExoPlayer), arquitectura solo armeabi-v7a y manifiesto LEANBACK_LAUNCHER, navegacion por D-Pad; <80 MB queda como meta de diseno pendiente de medir.
- **Limpieza y orden documental**: se archivaron documentos antiguos de diagnostico, analisis y notas de versiones previas a v4.99 en `_archive/docs_historicos/`, y se actualizo el `README.md` central con la documentacion del tunel Cloudflare, arquitectura de TV y estado del proyecto.

#### Auditoria y ampliacion documental (20-Oct-2026)
- Se reemplazo el README raiz por una guia de usuario ampliada con instalacion, primera configuracion, funciones de biblioteca, Cloudflare Tunnel, dominio propio, Google Cast, privacidad y resolucion de problemas.
- Se agrego HISTORIAL_TECNICO.md con arquitectura, cronologia de avances, fallos y correcciones HLS, limites de la auditoria y una lista de validaciones recomendadas antes de distribuir.
- Se corrigieron afirmaciones no respaldadas: autenticacion Bearer de /api/tv/library, procesamiento sincrono de miniaturas, ausencia del smoke script en Git y cifras de memoria/tamano como objetivos o muestras, no garantias.
- KrakenTV incluye Gradle Wrapper 9.8.2; se instaló Android SDK 37/Build Tools 36.0.0 y se generó el APK debug. La validación visual sigue pendiente porque el AVD de teléfono quedó offline y no hay AVD Android TV configurado.

#### Acceso Android TV por usuario o correo (20-Oct-2026)
- La pantalla KrakenTV ofrece el campo `Usuario o correo` y conserva la entrada original. El endpoint `/api/auth/login` mantiene el acceso por email y busca también por `username` sin distinguir mayúsculas/minúsculas.
- Si el usuario coincide con varias cuentas, el endpoint devuelve 409 y pide iniciar con correo para evitar elegir una cuenta ambigua.
- La base local confirma que `Skaso` tiene asociado `arsdaemonia@gmail.com`; la dirección `skaso@kraken.local` no coincide con ese registro y provocaba el 404 `Usuario no encontrado`.

#### Android TV: cierre del reproductor y catálogo de series (20-Oct-2026)
- Se corrigió el tema de `PlayerActivity`: `AppCompatActivity` estaba heredando `Theme.Leanback`, por lo que Android lanzaba `IllegalStateException: You need to use a Theme.AppCompat theme` al iniciar el video. El reproductor ahora usa un tema `Theme.AppCompat.NoActionBar` dedicado.
- `/api/tv/library` ahora agrupa los episodios por la ruta de la serie, conserva paginación sobre las tarjetas únicas y prioriza la carátula TMDB guardada; cuando no existe usa la miniatura nombrada como la carpeta de la serie si está disponible.
- Se agregó `GET /api/tv/episodes?path=...` para mostrar los episodios de una serie al abrir su tarjeta, conservando filtros de contenido oculto, modo niños y PIN maestro.
- Kraken TV muestra la serie como una sola tarjeta; al seleccionarla obtiene sus episodios y permite iniciar el reproductor. El servidor que atiende al cliente debe ejecutar este backend actualizado para ofrecer el nuevo contrato.
- El APK debug se recompiló e instaló en el AVD Android TV. El usuario confirmó que un video ya reproduce; quedan pendientes pruebas adicionales de HLS, pistas, reanudación y perfiles de contenido.

#### Android TV: navegación por temporadas y catálogo visual (20-Oct-2026)
- Se corrigió la detección de la carpeta raíz de serie para rutas con temporadas anidadas: el grupo termina antes de la carpeta `Season`/`Temporada`, en lugar de agrupar por una profundidad fija de tres segmentos. `/api/tv/episodes` acepta ahora rutas de serie de distintas profundidades, manteniendo la validación de segmentos y filtros de acceso.
- El endpoint de episodios usa el nombre del archivo multimedia sin extensión para diferenciarlos cuando el campo `title` del catálogo contiene el título general de la serie. KrakenTV normaliza nombres como `Season 1` y `Temporada 1` para presentarlos en una sola temporada.
- KrakenTV sigue cargando todas las páginas en segundo plano, agrega episodios sueltos como una sola tarjeta por serie y permite seleccionar temporada y episodio. Se oscureció el fondo y se adaptó el color de los diálogos al tema Kraken.
- Verificación local: `:app:assembleDebug` completó y el APK se instaló/abrió en el AVD Android TV. El catálogo muestra carruseles de películas y series. La revisión detectó que varias portadas de serie siguen siendo oscuras o genéricas; revisar el origen de sus posters y metadatos en Kraken antes de atribuirlo al render del cliente.

#### Versión 5.0.0 & 5.0.1 — Arquitectura Modular, Watch Party & Control Cinemático (22-Oct-2026)
- **Modularización del Backend**: división de `app.py` en blueprints independientes (`routes/api.py`, `routes/media.py`, `routes/hls.py`, `routes/tv_api.py`) y servicios modulares (`services/library.py`, `services/database.py`, `services/auth.py`, `services/hls_transcoder.py`). Limpieza y estructuración del frontend en módulos JavaScript (`assets/js/`).
- **Watch Party y Salas Compartidas**:
  - Control de sincronización remota bidireccional entre anfitrión y participantes (Play, Pause, Seek).
  - Danmaku de chat interactivo en pantalla de video: renderizado de reacciones con super-emojis (56px) con animación `emojiPopBounce`, y mensajes de texto estilizados con avatar y animación de entrada/salida flotante.
  - El Danmaku se muestra estrictamente en la pantalla que reproduce el video (`isVideoActiveHere`).
  - Barra rápida de emojis integrada en los controles del reproductor web que se auto-oculta tras 3 segundos o en pantalla completa.
  - Modo Control / Móvil de acompañamiento: rescate mediante píldora flotante persistente ("Chat con Nico / Watch Party") únicamente visible en el dispositivo remoto cuando no está reproduciendo video, permitiendo reabrir el chat o los controles fácilmente.
- **Cliente Android TV (KrakenTV v5.0.1)**:
  - Soporte en `TvRadarManager.kt` para procesar comandos de Watch Party (`party_chat_` y `watch_party_sync_`).
  - Actualizado `versionCode = 3`, `versionName = "5.0.1"`.
  - APK compilado y distribuido en `dist/KrakenMS_v5.0.1.apk`.
- **Caché persistente y Cache-Busting**:
  - Incremento global a versión `5.0.1` (`window.APP_VERSION = "5.0.1"`, `OFFLINE_VERSION = "5.0.1"`).
  - Etiquetas `<script>` y `<link>` versionadas con `?v=5.0.1` en `index.html`.
  - Service Worker `sw.js` v5.0.1 con soporte para borrado automático de cachés obsoletas (`kraken-app-*` y `kraken-offline-*`).
- **Instalador de Windows**:
  - Generado instalador `dist/Kraken_Media_Server_Installer_v5.0.1.exe` mediante Inno Setup 6, empaquetando el ejecutable `KrakenOffline.exe` actualizado con PyInstaller.

#### Versión 5.0.2 (v5.0.2.1 – v5.0.2.7) — Catálogo Inteligente TMDB, Modo Fiesta Colaborativo, Ruleta, Tráilers y Estadísticas Globales (08-Nov-2026)
- **Enriquecimiento Extendido TMDB (`services/database.py`, `routes/api.py`)**:
  - Nuevas columnas en tabla `media`: `tmdb_backdrop`, `tmdb_director`, `tmdb_cast`, `tmdb_studio`, `tmdb_collection_id`, `tmdb_collection_name`, `tmdb_collection_poster`, `tmdb_vote_average` y `trailer_key`.
  - Extracción automática de tráiler oficial de YouTube (`append_to_response=videos`, prioridad `es-MX` -> `en-US` y `Trailer` -> `Teaser`) durante `auto_tag_library_videos()` y bajo demanda en `GET /api/video/trailer/<id>`.
  - Calificación `★ TMDB` visible en todas las tarjetas de películas y series; botón `Auto-Tag TMDB` reubicado exclusivamente al panel de Historial/Mantenimiento.
- **Navegación Avanzada de Video, Hero de Director/Actor, Similares y Sagas (`assets/js/video-catalog.js`, `assets/js/hero_series.js`)**:
  - Popover unificado `⚙️ Filtros` con filtros por Década, Duración, Calidad/Estado y Agrupación de Sagas (`📚 Agrupar Sagas`), más selector de ordenamiento.
  - Al filtrar por Director, Actor o Estudio se ocultan los carruseles generales de Explora y se despliega un **Hero Banner de Director/Actor** con su filmografía local y una fila de **Recomendadas similares**.
  - En el modal de *Más Información* se agregó la fila horizontal **"Más títulos similares"** calculada por afinidad de géneros, director, saga y década.
  - Corrección de la agrupación de sagas (`tmdb_coll_${id}`) para agrupar únicamente franquicias oficiales de TMDB y secuelas numéricas verificadas, evitando falsos positivos por primera palabra.
  - **Preview Hover Global (`#krk-global-hover-preview`)**: portal flotante en `document.body` con posicionamiento dinámico que evita recortes por `overflow-x-auto` en los carruseles y se desactiva automáticamente en pantallas móviles/táctiles (`< 768px`).
  - Priorización de `tmdb_backdrop` horizontal 16:9 y encuadre superior `object-[center_18%]` en Hero Banners y modales de detalle.
- **🎬 Tráiler Oficial Integrado y 🎲 Ruleta Interactiva ("¿Qué vemos hoy?")**:
  - Modal reproductor 16:9 (`openTrailerModal`) invocable desde el Hero Banner, el modal de detalle de película/serie y la Ruleta, con fallback directo a búsqueda en YouTube si TMDB no registra video.
  - Modal interactivo `openVideoRouletteModal()` con filtros por Tipo (Todo/Películas/Series), Género y Estado (Solo no vistas), animación tipo *slot-machine* y acciones directas para reproducir o ver el tráiler.
- **❤️ Mis Favoritos (Música y Video) y 📊 Estadísticas en 3 Pestañas**:
  - Entrada fija `❤️ Mis Favoritos` en la barra lateral de Música (`abrirFavoritosAudio()`) sincronizada con *Mixes Para Ti*, y categoría/filtro `❤️ Favoritos` en Video con botón de corazón en tarjetas y modales.
  - Rediseño del modal de Estadísticas (`/api/stats` y `downloader-tools.js`) en 3 pestañas: **🎵 Música**, **🎬 Video** y **🌐 Resumen Global** (con cálculo de GB en disco por categoría y actividad reciente). Se retiró el botón redundante de Estadísticas del menú lateral.
- **🎉 Modo Fiesta Colaborativo (`/fiesta`)**:
  - Nuevo servicio `services/party_mode.py` (`PartyModeManager` con `threading.RLock()`), endpoints `/api/party/*` y vista web móvil para invitados `templates/party_guest.html`.
  - Botón de encendido rápido en la barra superior de Música tanto en escritorio (`#btn-party-desktop`) como en móvil (`#btn-party-mobile`) con indicador `EN VIVO` pulsante, Código QR y enlace automático vía `public_url` (`https://kraken.ederzu.com/fiesta`) o IP LAN.
  - Sincronización en tiempo real (`syncPartyQueueToPlayer` en `downloader-tools.js` y `/api/party/mark-consumed` en `audio-player.js`) que inyecta las canciones pedidas por los invitados directamente en `playerQueue` del anfitrión, ordenadas dinámicamente por votos `🔥` e iniciando la reproducción automáticamente si el reproductor estaba detenido.

#### Sesión 18–19-Nov-2026: Unificación macOS Apple Silicon, Bóveda de Usuarios, Comparador de Spotify y Ajustes Unificados
- **Port Nativo y Empaquetado para macOS Apple Silicon (`arm64`) (`config.py`, `app.py`, `KrakenOffline.spec`, `generar_dmg_mac.command`, `iniciar_mac.command`, `instalar_mac.sh`, `instalar_servicio_mac.command`)**:
  - Unificación de la rama `mac-support` con `master` en `/Users/ederzu/Desktop/Kraken Media Server`, entorno Python 3.12 (`uv` + `venv`) y binarios estáticos `arm64` (`ffmpeg`/`ffprobe` con aceleración `h264_videotoolbox` / `hevc_videotoolbox` y `cloudflared`).
  - Puerto por defecto ajustado a `7777` (evitando conflicto con AirPlay Receiver en `5000`), configuración de túnel Cloudflare (`kraken.ederzu.com`) y asignación automática de permisos `0o755` en scripts `.command`/`.sh` desde `config.py`.
  - Nuevo script `generar_dmg_mac.command` para construir `Kraken Media Server.app` con PyInstaller, firmarlo ad-hoc, ejecutar smoke test headless y empaquetar `.dmg` + `.sha256`.
- **Bóveda de Usuarios e Invitaciones Multi-Disco (`services/database.py`, `routes/api.py`)**:
  - Sincronización mediante `users_vault.json` con `updated_at`, `deleted_emails` e `invites_cleared_at` para conservar usuarios, contraseñas, avatares e invitaciones al cambiar de disco duro sin regresar al setup inicial ni resucitar cuentas/invitaciones eliminadas.
  - Eliminada la inserción fantasma de usuarios sin `pin_hash` desde `/status`.
- **Comparador de Playlists de Spotify (`/api/spotify/*`, `routes/api.py`, `assets/js/admin-settings.js`)**:
  - Verificación contra la biblioteca local aceptando URLs de Spotify (incluidos enlaces cortos `spotify.link`/`spoti.fi`/`sp.link`) o texto pegado, creación de playlist local o copia de enlaces de canciones faltantes.
  - Límite de búsqueda `MAX_SPOTIFY_TRACK_LOOKUPS = 150` con banner de aviso `unresolved_count`, decodificación UTF-8 (`_unescape_json_str`) y validaciones de autenticación anti-spoofing.
- **Ajustes Unificados, Progreso de Escaneo y Correcciones de UI (`assets/js/admin-settings.js`, `services/library.py`, `state.py`, `assets/js/video-catalog.js`, `assets/js/app-init.js`)**:
  - Modal unificado de configuración de usuario y administrador (preferencias de subtítulos y agrupación de sagas persistida en `kraken_group_collections`).
  - Bloqueo de concurrencia `RESCAN_LOCK`, estado final sincronizado (`finalize_status`) y barra de progreso automática en la barra lateral también cuando el escaneo inicia en segundo plano tras configurar carpeta.
  - Fallback de carátula de series (`<Serie>_<id>.jpg`) en búsqueda/caratula, bloqueo de atajos de teclado sobre `INPUT`/`TEXTAREA`/`SELECT`/`isContentEditable` y protección del bucle de 2 s ante fallos de descarga.

#### Sesión 19–20-Nov-2026: Motor de Géneros, Búsqueda Fonética, Radio/Mixes y Modo Fiesta
- **Motor de Géneros Musicales (`services/genre_engine.py`, `services/metadata.py`)**:
  - Resolución jerárquica de géneros con prioridad a etiquetas específicas frente a genéricas, limpieza de basura de YouTube Music y normalización de alias.
  - Consulta en cascada con respaldo iTunes -> MusicBrainz -> Deezer (con backoff ante HTTP 429 y fallback por álbum), además de inferencia aislada por carpeta respetando acentos.
- **Búsqueda Tolerante a Errores (`services/search_engine.py`, `routes/api.py`)**:
  - Búsqueda fonética y por distancia Damerau-Levenshtein (estilo Spotify) integrada también en `/api/party/search`.
- **Radio Inteligente, Artistas Similares y Estabilidad de Biblioteca (`services/audio_analyzer.py`, `services/lastfm.py`, `services/database.py`, `routes/api.py`)**:
  - Tabla `similar_artists` creada tanto en bases nuevas como existentes para potenciar recomendaciones en caché, aislamiento de OST, topes por artista para evitar mezcla aleatoria y corrección de familias de idioma/género.
  - Endpoint de similares e indexado de descargas funcional incluso con `autotag` activo; cabeceras `no-store` en `/biblioteca` y `SO_REUSEADDR` al resolver puerto.
  - Seguimiento y cambio de `host_sid` en `PartyModeManager` junto con `/api/party/toggle` y `/api/party/set-host`.
- **Pruebas unitarias agregadas**: `tests/test_genre_engine.py`, `tests/test_search_engine.py` y `tests/test_radio_party_fixes.py`.

#### Sesión 20-Nov-2026: Tiempo Real (SSE), Control Remoto/Watch Party, Seguridad Beta y Rendimiento de Miniaturas (`v5.0.2.8` – `v5.0.2.13`)
- **Tiempo Real SSE, Control Remoto Multi-Dispositivo y Watch Party (`routes/api.py`, `assets/js/radar-remote.js`, `assets/js/app-init.js`)**:
  - Canal SSE `/api/events` (`stream_session_events`) conectado desde `window.initKrakenRealtimeEvents()` más empuje inmediato de estado (`window.pushKrakenStatusNow()`) para reducir latencia en control remoto y sincronización de Watch Party sin perder el respaldo del radar cada 2 s.
  - Entrega multi-sesión/multi-dispositivo para acciones sociales (`send_song`, invitaciones de Watch Party, comandos `/control`, `/device/control/link` y `/device/control/unlink`), permitiendo que cuentas admin y usuarios beta interactúen correctamente sin pérdida de mensajes ni estados residuales al desvincular (`clearPlaybackTarget()` limpia también `window._activeCineRemoteData.targetSid`).
- **Endurecimiento de Cuentas Beta y Seguridad (`services/auth.py`, `routes/api.py`, `assets/js/admin-settings.js`, `assets/js/auth.js`)**:
  - Bloqueo consistente de cuentas beta expiradas en `/status`, `/biblioteca` y `/control`.
  - Invalidación inmediata de JWT al eliminar un usuario y expulsión en vivo de sesiones activas vía SSE.
  - Invitaciones beta con `0` horas configuradas por defecto a 72 horas y rechazo de emisores no autenticados en control/vinculación.
- **Corrección del Bucle de Recarga cada 2 s y Rendimiento de Miniaturas (`v5.0.2.13`)**:
  - **Fin de recargas infinitas**: `state.py` y `routes/api.py` exponen `completed_at` en el estado de descargas; `assets/js/app-init.js` rastrea `_lastHandledDownloadDoneKey` y actualiza `#dl-percent = '100%'` para recargar `cargarLib()`/`cargarHistorial()` únicamente una vez al terminar una descarga activa, manteniendo intacto el radar de usuarios, control remoto, Alexa y progreso de escaneo de biblioteca.
  - **Scroll fluido y portadas estables en Música (`assets/js/library-render.js`, `assets/js/audio-player.js`, `assets/js/playlists-batch.js`)**: `IntersectionObserver` ampliado a `rootMargin: '600px 250px'`, listeners `load`/`error` registrados antes de asignar `img.src`, `decoding="async"`, portadas determinísticas en `genreMixes`/`artistMixes`, `renderHorizontalMixRow()` en una sola pasada con carga diferida y eliminación de `backdrop-blur` en elementos repetidos por tarjeta.
  - **Catálogo de Video incremental (`assets/js/video-catalog.js`)**: `loadMoreNetflixGrid()` inserta únicamente el nuevo lote en `#netflix-catalog-grid` sin reconstruir toda la vista.
  - **Caché dedicada y miniaturas optimizadas (`sw.js`, `routes/api.py`)**: caché persistente `kraken-thumbs-v1` para `/caratula/` conservada entre actualizaciones, extracción de carátulas embebidas en `.flac` (`mutagen.flac`) y miniaturas FFmpeg de video ajustadas a `scale=640:-2 -q:v 4`.
- **Empaquetado y Pruebas (`tests/test_beta_social_remote.py`, `generar_dmg_mac.command`)**:
  - Suite de pruebas `tests/test_beta_social_remote.py` (32 tests totales aprobados junto con `test_genre_engine.py`, `test_search_engine.py` y `test_radio_party_fixes.py`).
  - Instalador macOS Apple Silicon generado y verificado: `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.dmg` (`268M`, SHA-256 `481e13db510968a5b812843b11748c0757b1298855b62124739ef0f4d7b652de`).

#### Sesión 21-Nov-2026: Watch Party Estabilidad, UX Móvil y Fase 1 Modo Offline PWA (`v5.0.2.14` – `v5.0.2.15`)
- **Estabilidad de Watch Party (`assets/js/radar-remote.js`)**:
  - El *drift sync* silencioso ahora requiere un desfase `> 8.0 s` en **2 lecturas consecutivas** (`_wpDriftStreak >= 2`), enfriamiento de `18000 ms` y verificación de `!activeVid.seeking`, evitando regresiones inesperadas de ~10 s por latencia o micro-buffering remoto.
  - Guard unificado `_releaseWatchPartyRemoteSyncGuard()` que espera el evento `seeked` (hasta `2500 ms`) en `applyWatchPartySync`, `startWatchParty` y `resyncWatchParty`.
- **Navegación y UX Móvil (`assets/js/state.js`, `assets/js/audio-player.js`, `assets/js/library-render.js`, `assets/js/downloader-tools.js`, `assets/js/video-catalog.js`, `templates/index.html`)**:
  - Cierre automático del sidebar drawer al elegir **Música/Video**, cambiar de vista (`ver`), abrir playlists, favoritos o aplicar filtros/carpetas.
  - Nuevo loader en página dentro de `#lib-container` al abrir la biblioteca (`_renderLibraryLoadingState`), con aviso de carga lenta a los `14 s` y botones de **Reintentar** y **Recargar página**.
  - Corrección de márgenes móviles en banner y chat de Watch Party, danmaku, menús desplegables de video (`max-w-[calc(100vw-24px)]`), toasts y `<main class="... min-w-0">`, además de mostrar versión dinámica en `#cast-status-top`.
- **Fase 1 — Playlists Offline y Modo Offline PWA (`sw.js`, `assets/offline.js`, `assets/js/auth.js`, `assets/js/downloader-tools.js`, `assets/js/app-init.js`)**:
  - Service Worker `sw.js` con caché persistente `kraken-offline-media-v1`, migración desde cachés `kraken-offline-*` previas y respuestas `206 Partial Content` (`buildRangeResponse`) para reproducción y búsqueda en audio cacheado.
  - Reparado el botón móvil `#btn-offline-playlist-mobile` (anclado en `#btn-select-mode-mobile`), soporte para **Mis Favoritos** y nombres con `:`, eliminación de funciones duplicadas en `downloader-tools.js` y fallback directo a `Cache Storage` (`cacheTrackRobust` / `removeTrackRobust`).
  - Implementado `setOfflineMode()`, confirmación en datos móviles en `canDownloadOffline()`, botón **Quitar** para playlists offline en `#view-offline`, pausa automática de `/status` sin red y arranque offline autenticado en `auth.js` cuando hay sesión previa guardada.
- **Fase 2 — Rediseño de Perfiles, Radar Compacto + Panel en Vivo con Volumen y Sidebar Limpio (`v5.0.2.16`)**:
  - **Perfiles (`routes/api.py`, `templates/index.html`, `assets/js/auth.js`)**: `/api/auth/users` expone `theme_color`; las tarjetas de *"¿Quién está viendo?"* ahora usan cajas cuadradas redondeadas (`rounded-2xl`) optimizadas para los avatares `128×128`, paleta de acento por usuario, máximo 6 perfiles visibles inicialmente y barra expandible **"Mostrar más perfiles"** cuando existan más de 6.
  - **Radar Compacto, Panel en Vivo y Volumen Remoto (`assets/js/radar-remote.js`)**: `#user-radar-panel` muestra 1 píldora compacta con avatares encimados, contador de conectados y pila rápida al hover/tap; al tocar abre `showRadarActivityPanel()` con **Mis Dispositivos** (control de reproducción + slider de volumen por dispositivo propio usando `handleDeviceVolumeInput` / `sendRemoteVolume`) y **Usuarios en Línea** (acceso directo a Watch Party y Jam). También se añadió volumen y transporte rápido en `showConnectModal()`.
  - **Sidebar limpio e Historial en Descargar (`templates/index.html`, `assets/js/downloader-tools.js`, `assets/js/audio-player.js`, `app_offline.py`)**: el **Historial** pasó a ser la 3.ª pestaña dentro de **Descargar** (`#dl-tab-history` / `#dl-panel-history`, con redirección retrocompatible desde `ver('history')`), las herramientas del pie (`Sincronizar`, `Duplicados`, `Ajustes`) se compactaron en 1 sola fila y `app_offline.py` ancla `nav-offline` y `view-offline` a la nueva estructura.
- **Fase 3 — Dashboard Admin estilo Plex, Menú de Cuenta + Configuraciones Unificadas por Rol e Importador Spotify para Usuarios (`v5.0.2.17`)**:
  - **Telemetría Admin en Vivo (`state.py`, `routes/api.py`, `tests/test_beta_social_remote.py`)**: nuevo endpoint `GET /api/admin/dashboard` protegido con `@require_admin` (`401`/`403` para usuarios no administradores), que agrega streams activos (`Direct Play` vs `Transcoding HLS` cruzado con `HLS_SESSIONS`), espacio en disco (`shutil.disk_usage`) y desglose Audio/Video en SQLite, salud del sistema (`uptime`, carga CPU, sesiones FFmpeg, rescan/descarga), alertas de expiración beta y actividad reciente (`play_history`).
  - **Detección por Rol y Menú de Cuenta (`assets/js/auth.js`, `assets/js/app-init.js`, `templates/index.html`)**: helpers `isCurrentUserSuperAdmin()` y `syncRoleBasedUI()` sincronizados tras `/api/auth/verify`; botón `#topbar-account-btn` en la barra superior que abre `openKrakenAccountDrawer()` con accesos rápidos por rol (ocultando **Descargar**, **Sincronizar**, **Duplicados** y herramientas de Administración a cuentas normales/beta).
  - **Configuraciones Estilo Plex + Dashboard en Vivo (`assets/js/admin-settings.js`)**: rediseño completo del modal unificado en 2 paneles en escritorio y lista con drill-down en móvil (`Configuraciones` + buscador + `Mi Cuenta`, `Experiencia de reproducción`, `Subtítulos`, `Importar de Spotify`, `Acerca de Kraken`, y para SuperAdmin `Dashboard en Vivo` con auto-refresco de 5 s, `Servidor y Rutas`, `Usuarios`, `Invitaciones`, `Bóveda +18`).
  - **Importador Spotify sin Descargador (`assets/js/downloader-tools.js`, `assets/js/playlists-batch.js`)**: `checkSpotifyPlaylist({ source: 'user' })` y `renderSpotifyMatchResults()` permiten a cualquier usuario comparar links o texto de Spotify y crear playlists en su cuenta desde **Configuración -> Importar de Spotify**, **Mi Cuenta -> Importar Playlist Spotify** o **Mis Playlists -> Importar**, ocultando las acciones de descarga cuando no aplica.
- **Reproductor Móvil, Radar Flotante, Modo Offline Resiliente y Auditoría Fases 2–3 (`v5.0.2.18`)**:
  - **Reproductor móvil sin encimamiento (`templates/index.html`, `app_offline.py`, `assets/js/audio-player.js`)**: Fila 1 limpia con carátula + título/artista/calidad (`#player-quality`) + Like + Cerrar, y nueva Fila 4 exclusiva para Letra, Descarga Offline (`#btn-offline-save`), Compartir, Conectar y Cola (`#queue-count` sincronizado en todas las rutas), más `min-w-0` en búsqueda móvil para alojar el botón `Offline` de playlists.
  - **Posición dinámica del Radar (`assets/js/radar-remote.js`, `assets/js/state.js`)**: `#user-radar-panel` detecta la visibilidad y altura real de `#player-bar` (`syncRadarPanelPosition()` + `MutationObserver`) para evitar colisiones con el reproductor móvil y la barra inferior `CONSOLE`, y expone `window.LAST_USERS_DATA` al dibujar el radar para el menú de cuenta.
  - **Modo Offline PWA sin bloqueos y descargas 3× más rápidas (`assets/offline.js`, `sw.js`, `assets/js/auth.js`)**:
    - Eliminado el bloqueo de pantalla completa al salir/volver a la app (`#loader` `z-[100000]` ya no se reabre tras `600 ms` ni durante reproducción offline; guardia en `visibilitychange`/`pageshow`/`focus` + arranque inmediato en offline con timeouts en `/api/config/public` y `/api/auth/verify`).
    - Descarga directa en caché con `AbortController` (timeout `45 s`), concurrencia paralela (`OFFLINE_DOWNLOAD_CONCURRENCY = 3`), *Wake Lock* de pantalla durante descarga por lotes, guardado incremental (checkpoint cada 3 pistas y al cancelar/perder red), reconexión automática de IndexedDB tras suspensión en segundo plano y botón **Cancelar** inmediato que aborta peticiones activas y cierra `#offline-batch-modal`.
  - **Auditoría Dashboard Admin (`routes/api.py`, `assets/js/admin-settings.js`, `tests/test_beta_social_remote.py`)**: compatibilidad dual con esquemas `media_path` y `track_path` de `play_history` en `GET /api/admin/dashboard` y formateo seguro `_formatDashPlayedAt()` para marcas de tiempo numéricas o ISO.
- **Seguridad Externa y de Usuarios, Paridad Windows y Mejoras Android TV (`v5.0.2.19`)**:
  - **Hardening de Seguridad Externa y por Usuario (`routes/media.py`, `app_offline.py`, `routes/api.py`, `assets/js/auth.js`)**:
    - Bloqueo explícito de `kraken.db`, `.json`, `.py`, `.log`, `.bak` y archivos ocultos/sistema en `/descargas/` y `/stream/`; eliminación del precargado de `config.SUPERADMIN_EMAIL` en `window.MY_EMAIL` para visitantes anónimos (`auth.js` inicializa `window.MY_EMAIL`/`window.MY_IS_SUPERADMIN` desde la sesión verificada en `localStorage` y limpia al mostrar login).
    - Protección SSRF con `_is_public_http_url_safe()` y validación de redirecciones y `Content-Type` en `/proxy_thumb` y `/update_cover`.
    - Autorización estricta y aislamiento por usuario (`_resolve_playlist_owner`, `_require_admin_or_local`, `_require_authenticated_or_local`) en playlists (`/playlist/*`, `/api/spotify/*`, `/biblioteca`), perfil propio (`/api/user/profile`), favoritos (`/api/favorite/toggle`), subtítulos, logs/escáner/duplicados (`/api/logs`, `/analizar`, `/api/duplicates`, `/clean_ghosts`), rutas físicas en `/save_lyrics_to_file`, `/lyrics`, `/api/delete_folder_batch`, `/borrar_masivo` y ocultamiento de `current_media_path` en `/api/setup/status` para clientes externos no administradores.
  - **Paridad Total en Windows y Construcción `.exe` (`services/offline_template.py`, `routes/media.py`, `routes/api.py`, `assets/js/admin-settings.js`, `app.py`, `KrakenOffline.spec`, `Kraken.spec`, `launcher.bat`, `iniciar_staging.bat`, `generar_exe_windows.bat`)**:
    - Inyección idempotente `inject_offline_template()` compartida entre `app.py` (`routes/media.py`) y `app_offline.py`; `launcher.bat` e `iniciar_staging.bat` (puerto `5050`) unificados con Modo Offline; nuevo `generar_exe_windows.bat` + `hiddenimports` completos (`mutagen.flac` y `services.*`) en `.spec`.
    - Dashboard Admin en Windows con lectura de RAM e hilos (`GlobalMemoryStatusEx`) vía `system.load_label`, normalización de `\` en `play_history` y apertura de Ajustes en Modo Offline sin error de red.
  - **Mejoras Backend Android TV / APK (`routes/tv_api.py`)**: playlist virtual automática `"❤️ Mis Favoritos"` (`__favorites__`) en `/api/tv/music/library` y `/api/tv/music/playlists/__favorites__`, bloqueo de cuentas eliminadas o beta expiradas en `/api/tv/*` y `/api/tv/qr/approve`, lectura de letras `.flac` y protección de rutas Windows en `tv_music_stream` (sin requerir recompilar `KrakenMS.apk`).

#### Sesión 22-Nov-2026: Estabilidad de Arranque, Consola en Dashboard, Reproductor Spotify Móvil, APIs Unificadas y Documentación (`v5.0.2.20` – `v5.0.2.21`)
- **Fix Crítico de Arranque y Diagnóstico (`services/library.py`, `app_offline.py`)**:
  - Agregado `_safe_num()` en `recalcular_mixes()` y normalización de valores SQLite `NULL` (`last_played`, `rating`, `play_count`, `date`, `duration_sec`, `size_bytes`, `bpm`, `energy`) en `generar_biblioteca_viva()`, eliminando el crash `TypeError: '<' not supported between instances of 'NoneType' and 'float'` al iniciar con canciones marcadas con rating/reproducciones sin `last_played`.
  - Agregado `_write_startup_error_log()` en `app_offline.py` para registrar tracebacks críticos en `startup_error.log`.
- **Pantalla de Perfiles Opaca y Pantalla de Carga Móvil Real (`templates/index.html`, `assets/js/auth.js`, `assets/js/downloader-tools.js`, `assets/js/library-render.js`)**:
  - Fondo opaco explícito (`#050608` + gradiente radial opaco) en `#kraken-auth-screen` y tarjetas `bg-[#0f1217]` en `renderUsers()`, evitando transparencias de la biblioteca detrás.
  - Reemplazado el apagado ciego de `8000 ms` por helpers `showAppLoader()` / `hideAppLoader()`: `#loader` permanece visible durante la carga real de `/biblioteca?fresh=1` tras iniciar sesión, muestra botones de recuperación (`Reintentar` / `Continuar en segundo plano`) a los `14 s` en `#loader-slow-actions` si la red es lenta y solo se oculta al terminar `renderLib()` o fallar.
- **Consola Integrada al Dashboard de Admin (`assets/js/console.js`, `assets/js/admin-settings.js`, `templates/index.html`)**:
  - Eliminados `#console-bar` y `#console-panel` fijos de la parte inferior en Web/Móvil.
  - Integrada la tarjeta responsiva **"Consola del Servidor en Vivo"** dentro de `#content-dashboard` (solo SuperAdmin), con botones de **Pausar/Reanudar**, **Copiar** y **Limpiar**, y polling automático sincronizado al abrir/cerrar la pestaña del Dashboard.
- **Reproductor Móvil Compacto Anclado + Menú `⋮` Estilo Spotify (`templates/index.html`, `assets/js/audio-player.js`, `services/offline_template.py`, `assets/offline.js`, `assets/js/radar-remote.js`)**:
  - `#player-bar` en móvil ahora queda anclado abajo (`bottom-0`) en 3 filas limpias, conservando en la barra superior **❤️ Favorito**, **➕ Agregar a Playlist** (`openCurrentTrackPlaylistModal()`) y **⋮ Más opciones** (`#mobile-player-more-menu` con efecto cristal esmerilado *blur*, que agrupa *Ver Letras*, *Guardar offline*, *Cola*, *Dispositivos / Conectar* y *Compartir enlace*), ajustando la altura del botón flotante de Radar en móvil.
- **Configuración Unificada de APIs en Dashboard + Paginación Spotify >100 Canciones (`config.py`, `services/video_tagger.py`, `services/lastfm.py`, `routes/tv_api.py`, `routes/api.py`, `assets/js/admin-settings.js`, `assets/js/downloader-tools.js`)**:
  - Tarjeta **"APIs Externas y Servicios"** en **Configuración → Servidor** para administrar desde un solo lugar **Spotify Web API** (`Client ID` + `Client Secret`, aclarando que no requiere User ID), **TMDB API**, **Last.fm API** y **SubDL API**, exponiendo en `/api/setup/status` únicamente banderas booleanas `has_*`.
  - Soporte oficial de **Spotify Web API (OAuth Client Credentials)** en `_extract_spotify_api_tracks()` con paginación automática (`next`) para comparar e importar playlists y álbumes completos de más de 100 canciones, con fallback transparente a *embed* y aviso informativo `cap100Note` en la interfaz cuando un enlace público alcanza el límite de 100 sin credenciales configuradas.
- **Botonería Simplificada de Video con Efecto Cristal Borroso (`assets/js/video-catalog.js`, `assets/js/library-render.js`, `templates/index.html`)**:
  - Consolidados los 8 controles previos de `video-pills-row` en 4 píldoras limpias en una sola fila móvil (`Categorías`, `Géneros`, `Filtros` —con *Tamaño S/M/L*, *Ordenar*, *Agrupar Sagas*, *Calidad*, *Década*, *Duración*— y `✨ ¿Qué veo?` —con *Descubre hoy*, *Ruleta* y *Maratón*—), corrigiendo clases `/98` inválidas de Tailwind por efecto esmerilado oscuro (`rgba(14,16,21,0.84)` + `backdrop-filter: blur(22px)`).
- **Documentación Integral y Empaquetado (`README.md`, `GUIA_DE_USUARIO.md`, `tests/test_beta_social_remote.py`, `generar_dmg_mac.command`)**:
  - Actualizado `README.md` con puertos (`5000`/`7777`/`5050`), configuración Día Uno, todas las funciones actuales y tabla de APIs; creada la guía completa **`GUIA_DE_USUARIO.md`** (Parte 1 Admin/Día Uno y Parte 2 Uso Diario); ampliadas las pruebas unitarias a 35 casos en `tests/test_beta_social_remote.py` y compilado el instalador macOS Apple Silicon **`v5.0.2.21`**.
- **Spotify Web API 2026 OAuth de Usuario + Endpoint `/v1/playlists/{id}/items` (`v5.0.2.22`) (`routes/api.py`, `assets/js/admin-settings.js`, `assets/js/downloader-tools.js`, `README.md`, `GUIA_DE_USUARIO.md`)**:
  - **Causa corregida:** Spotify Web API 2026 retiró el campo `tracks` bajo *Client Credentials*, responde `403` en `/v1/playlists/{id}/tracks` y exige autenticación OAuth de usuario (`401`) en el nuevo endpoint `/v1/playlists/{id}/items`.
  - **Flujo OAuth completo en servidor:** implementados `POST /api/spotify/oauth/init`, `GET /api/spotify/oauth/callback` (protegido con estado CSRF de un solo uso y persistencia segura de `spotify_refresh_token` en `runtime_config.json`) y `POST /api/spotify/oauth/disconnect`, además de `_get_spotify_user_token()` con renovación automática.
  - **Paginación 2026 >100 temas:** `_extract_spotify_api_tracks()` ahora consulta `/v1/playlists/{id}/items?limit=100` (leyendo tanto `raw_item['item']` como `raw_item['track']`) y expone en UI la **Redirect URI** copiable, estado en 3 niveles (`Conectada ✓ (+100 temas)`, `Falta autorizar OAuth`, `Sin configurar`), botón de 1 clic **"Conectar Cuenta de Spotify"** y mensajes de diagnóstico precisos (`needs_oauth`, `api_forbidden`).
- **Fix Atributos HTML OAuth + Precisión en Comparación Spotify (`v5.0.2.23`) (`assets/js/admin-settings.js`, `assets/js/downloader-tools.js`, `routes/api.py`)**:
  - Eliminado `JSON.stringify(...)` dentro de `onclick="..."` en botones **Copiar** de Redirect URI y enlace OAuth (usando `copyTextQuick` sobre `#spotify-redirect-uri-text` y `window._lastSpotifyOAuthUrl`), evitando cierre prematuro de comillas en HTML.
  - En `_match_spotify_tracks_with_library()` se evalúa la similitud por nombre de archivo únicamente sobre la porción del título (tras retirar el nombre de artista), eliminando falsos positivos cuando el artista es largo y el título es corto.
  - Exposición y visualización en UI de `unique_found_count`, `duplicate_found_count` e insignia **`Repetida en Spotify`**, además de aviso explícito de duplicadas omitidas al crear la playlist.
- **Paridad Total Spotify en Descargador + Deduplicación de Faltantes (`v5.0.2.24`) (`routes/api.py`, `assets/js/downloader-tools.js`, `templates/index.html`, `services/offline_template.py`, `sw.js`, `tests/test_beta_social_remote.py`)**:
  - **Descargador (`POST /analizar` + `#dl-panel-downloader`):** agregada detección de pistas repetidas (`is_duplicate_in_list`), insignia **`REPETIDA`**, desglose de pistas únicas vs. repetidas e indicador **`Spotify API ✓`** en `#dl-summary-badges`, banner `#dl-spotify-note` cuando un enlace alcanza el límite de 100 temas sin OAuth, y exclusión automática de repetidas en `Marcar faltantes` (`selectMissingDownloads()`) y `Seleccionar todos` (`toggleSelectAll()`).
  - **Comparador / Importador (`_match_spotify_tracks_with_library`, `/api/spotify/check_playlist`, `renderSpotifyMatchResults()`):** marcada también la repetición entre canciones **faltantes** (`is_duplicate_in_playlist`, `unique_missing_count`, `duplicate_missing_count`) para evitar seleccionar, enviar al descargador o copiar links duplicados, además de evitar colisiones de `id` en el botón *Crear Playlist* entre pestañas.
- **Pulido UI Móvil Vertical + Fix Hitbox Invisible del Radar (`v5.0.2.25`) (`templates/index.html`, `assets/js/library-render.js`, `assets/js/audio-player.js`, `assets/js/radar-remote.js`, `assets/js/playlists-batch.js`, `assets/css/kraken.css`, `services/offline_template.py`, `sw.js`)**:
  - **Lista de música y mini-reproductor móvil limpios:** ocultado el badge de bitrate (`· 320 kbps` / `M4A · 320 kbps`) en filas de lista vertical y mini-barra móvil (`#player-bar`) para evitar que corte nombres de artistas; conservado en Escritorio (`hidden md:inline-flex` / `#player-quality-desktop`) y Reproductor a Pantalla Completa (`#fp-quality`). Ajustadas además las reglas CSS de `#player-bar` en móvil (`32px × 32px` en botones superiores, ancho completo conservado en `#mobile-player-more-menu button` y sin padding duplicado).
  - **Descargador y encabezado responsive:** ocultado el encabezado superior de Música/Video (`#mobile-header` / `#desktop-header`) en vistas ajenas a la biblioteca (`downloader`, `stats`, `offline`) desde `ver()`, y apilado el campo `#url-input` arriba de los botones `Pegar` + `ANALIZAR` en pantallas angostas (`flex-col sm:flex-row`).
  - **Radar sin flotantes estorbando ni hitbox fantasma:** movido el Radar móvil al botón compacto `#topbar-radar-btn` en la barra superior (ocultando `#user-radar-panel` flotante en móvil), añadido **`Explorador`** (`#nav-folders`) directo en el menú lateral (`renderFolderView()` ahora cambia de vista automáticamente), y corregido el *hitbox* gigante invisible de `#krk-radar-peek` en Escritorio (`hidden absolute` + `pointer-events-none` en el contenedor del dock y `onmouseenter` estricto sobre la píldora visible).
- **Reparación Integral de "Seguir viendo" Multi-Usuario + Series Inteligentes + Auditoría Video Mode (`v5.0.2.26`) (`assets/js/hero_series.js`, `assets/js/video-player.js`, `assets/js/library-render.js`, `assets/js/radar-remote.js`, `routes/api.py`, `routes/tv_api.py`, `services/library.py`, `tests/test_beta_social_remote.py`)**:
  - **Fix crítico de guardado de progreso (`NaN`):** corregido `_resolveActiveVideoDuration()` en `hero_series.js` (y `knownTotalDuration` en `video-player.js`) que evaluaban `Number("45:12")` como `NaN` e impedían enviar `POST /api/progress`; añadido `flushVideoProgressNow()` al **pausar**, **hacer seek**, **cerrar (`exitVideoMode` / `pagehide`)** y **terminar/saltar episodio** (`force_finished: true`), limpiando también `_progressCache` y `BIB_CACHE_BY_OWNER[user]`.
  - **"Seguir viendo" inteligente para Series (Web + Android TV):** agregado `build_continue_watching_items()` compartido entre `/api/progress/continue-watching` y `/api/tv/continue-watching` con orden natural de episodios (`Cap 2` antes de `Cap 10`), máximo **1 tarjeta por serie**, etiqueta de capítulo (`T1:E2` / `Ep. 2`), sugerencia automática del **Siguiente episodio** al terminar el anterior (desapareciendo al concluir el capítulo final), aislamiento estricto de `user_progress` por usuario en `generar_biblioteca_viva()`, tarjeta completa clicable con `backdrop` horizontal en `appendContinueWatchingSection()` y reanudación exacta desde `buildActionButton()`.
  - **Auditoría de Reproductor de Video:** limpieza previa de sesión HLS/FFmpeg/ArtPlayer al cambiar de capítulo sin pasar por `exitVideoMode()`, reconexión HLS preservando `start_time` y nuevo `session_id`, corrección de tecla `F` en fullscreen (sin mostrar controles legacy sobre ArtPlayer), botón **Chat** oculto fuera de Watch Party, eliminación del botón redundante de cerrar en barra inferior y botón **`✕`** en el aviso de *Siguiente Episodio* para cancelar el auto-avance.
- **Nuevo Logo Oficial Multi-Plataforma + Carátula/Controles OS Media Session + Fixes Preventivos (`v5.0.2.27`) (`assets/kraken-*.png`, `assets/kraken*.ico`, `assets/kraken.icns`, `assets/apple-touch-icon.png`, `generar_dmg_mac.command`, `templates/index.html`, `routes/api.py`, `routes/tv_api.py`, `sw.js`, `assets/js/audio-player.js`, `assets/js/library-render.js`, `assets/js/radar-remote.js`, `assets/js/admin-settings.js`, `README.md`, `GUIA_DE_USUARIO.md`)**:
  - **Renovación de Identidad Visual en Todas las Plataformas:** integrado el nuevo logo Kraken en alta resolución (`assets/kraken-1024.png`, `kraken-512.png`, `kraken-192.png`, `kraken-maskable-512.png` para íconos adaptativos Android PWA, `apple-touch-icon.png` `180×180` para iOS, `kraken.ico`/`kraken-512.ico`/`kraken_setup.ico`/`kraken-512-setup.ico` multi-resolución para Windows e instalador, y `kraken.icns` nativo `1024×1024` Retina en `generar_dmg_mac.command`), reemplazando `kraken.svg` en pantalla de login, topbar, loader, configuración y `/tv-verify` con cache-busting `?v=5.0.2.27`.
  - **Reproductor Nativo del Sistema Operativo (macOS, Windows y Android sin APK móvil):** corregido `actualizarInterfazPlayer()` en `assets/js/audio-player.js` (que antes enviaba `artwork: []` porque leía un campo inexistente `file.cover`) para entregar la carátula real absoluta (`/caratula/...` con fallback automático al nuevo logo si la pista no tiene portada embebida), sincronizar `playbackState` (`playing`/`paused`), barra de progreso real (`setPositionState`) y controles de arrastre/salto (`seekto`, `seekbackward`, `seekforward`, `previoustrack`, `nexttrack`) en Centro de Control de macOS, SMTC de Windows y notificación/pantalla de bloqueo de Android.
  - **3 Fixes Preventivos de Auditoría:** estado activo persistente de `#nav-folders` en `updateAudioSectionNav()`, normalización segura de URLs `tmdb_poster` en `appendContinueWatchingSection()`, y actualización garantizada del contador `#topbar-radar-count` en móvil antes del *early return* de `drawUserRadar()`.
  - **Documentación y Empaquetado:** actualizados `README.md`, `GUIA_DE_USUARIO.md` y `Cambios.md` hasta `v5.0.2.27`, y compilado instalador macOS Apple Silicon **`v5.0.2.27`**.
- **Auditoría Integral 5 Fases: Anti-Sleep USB/Orico + HLS Virtual VOD + Video Mode + Rendimiento Waitress + Paridad Windows (`v5.0.2.28`) (`config.py`, `utils.py`, `state.py`, `app.py`, `app_offline.py`, `routes/api.py`, `routes/media.py`, `routes/hls.py`, `routes/tv_api.py`, `services/*.py`, `assets/js/*.js`, `assets/css/kraken.css`, `assets/offline.js`, `sw.js`, `templates/index.html`, `Kraken.spec`, `KrakenOffline.spec`)**:
  - **Fase 1 — Protección USB/Orico, Anti-Wipe, Seguridad y Paridad Windows:** añadido guardia anti-wipe (`is_unmounted_external_root`, `wait_for_external_media_path`, rechazo de borrado masivo cuando `disk == 0` y protección `COALESCE` en upserts) + *keep-awake* periódico configurables desde **Configuración → Servidor** (`#settings-keep-disk-awake`) para evitar que discos externos USB se suspendan y desconecten `kraken.db`; migrado esquema completo de `play_history` + `user_favorites`; corregido `_get_or_create_secret()` en AppData, `/alexa` en loopback, `/control` + `/device/control/link` + `/api/stream/token` + `/api/stats` con validación JWT/PIN estricta, `/descargas/` soportando archivos `_`-prefijados y bloqueando contenido `+18` sin autorización, y `SO_EXCLUSIVEADDRUSE` en Windows.
  - **Fase 2 — Motor HLS Virtual VOD (`routes/hls.py`, `services/hls_transcoder.py`, `assets/js/video-player.js`):** generación upfront de `playlist.m3u8` VOD completo sobre segmentos de 4s con `-ss` antes de `-i`, `-output_ts_offset`, keyframes alineados (`force_key_frames`) y *retargeting* bajo demanda por rango de segmentos sin interrumpir Direct Play en MP4/WebM/M4V ni VideoToolbox/x264.
  - **Fase 3 — UX, XSS, Favoritos por Usuario y Offline PWA:** añadida tabla aislada `user_favorites` por usuario con respaldo automático de `media.rating == 1` en Web y Android TV; corregido `escapeStr`/`escapeHtml`/`safeDecodePath`, z-index de modales/toasts, `logout()`, `#queue-count-mobile`, `repairPlaylists()` sin recargas destructivas, y Service Worker `sw.js` con persistencia real de `offlineMode`, rutas normalizadas y *App Shell* completo (`hls.min.js`, `artplayer.js`, etc.).
  - **Fase 4 — Rendimiento ~20k Ítems, Waitress WSGI y Limpieza de Paquetes:** servidor WSGI **Waitress** multi-hilo (`threads=32`) en `app.py`/`app_offline.py`, semáforo FFmpeg `_FFMPEG_THUMB_SEM`, indexación incremental (`libByPathMap`), actualización en vivo O(1) de progreso sin invalidar cachés completos, pausa de `requestAnimationFrame` en `drawVisualizer()`, filtrado de assets de diseño pesados en `.spec` y validaciones sintácticas/binarias en `generar_exe_windows.bat` y `generar_dmg_mac.command`.
  - **Fase 5 — Video Mode, Series/Anime Thumbnails y Búsqueda Unificada:** detección ampliada de series (`Series/`, `Anime/`, `Dorama/`, `Cap`, `Ep`, `01.mkv`, `OVA`/`Especial`), nombres de póster sanitizados multiplataforma (`os.replace`) y guardados correctamente en `media.tmdb_poster`, extracción única de frames de episodio en `video_frames/{md5}.jpg` vía `?frame=1` evitando colisiones entre `S01E01.mkv`, fallback de artwork en *Seguir viendo*, búsqueda en vivo integrada dentro de la vista Netflix sin perder categoría/filtros (con botón limpiar y `Escape`), corrección de clics en películas sueltas vs. carpetas y opción *"Todas las temporadas"* en detalle de series.
  - **Pruebas y Documentación:** ampliada la suite segura a **41 pruebas** en `tests/`, actualizados `README.md`, `GUIA_DE_USUARIO.md` y `Cambios.md`, y compilado + verificado instalador **`v5.0.2.28`**.

#### Sesión 25–27-Nov-2026: Sinapsis 2.0 + Mapa Cerebral, Filtros MUBI, Subtítulos Unificados, KrakenTV OLED, Canal Nativo Roku OS y Watch Party Modo Sala 3+ (`v5.0.2.29` – `v5.0.2.35`)
- **Video UX, Cine Mixes, Sinapsis Kraken 2.0, Mapa Cerebral y Filtros MUBI (`v5.0.2.29` – `v5.0.2.32`) (`assets/js/video-synapse.js`, `assets/js/video-catalog.js`, `assets/js/library-render.js`, `services/video_tagger.py`, `routes/tv_api.py`, `templates/index.html`)**:
  - **Hero e Interfaz Cuadrada:** sinopsis integrada dentro del Hero Banner, embudo de filtros junto al buscador (`#video-filter-funnel-mobile` / `#video-filter-funnel-desktop`), selector **`🌍 Países` estilo MUBI** con banderas reales de la biblioteca (`tmdb_country`), filtro **`🔥 Erótico / +18`** en el embudo (combinando `is_adult`, clasificaciones y keywords TMDB) y fila dinámica de **Cine Mixes** verticales `2:3` (temáticas, directores, curados y géneros).
  - **Sinapsis Kraken 2.0 + `🌌 Mapa Cerebral`:** asistente neuronal ampliado a 6 pasos con footer fijo sin recortes en pantallas chicas, memoria anti-repetición, botón `👎 Ya la vi / Otra` y pestaña interactiva **Mapa Cerebral** con axones SVG, mini-carátulas e historial *Últimos pensamientos*.
- **Motor Unificado de Subtítulos Limpios y Estilos en Vivo (`v5.0.2.33` – `v5.0.2.34`) (`services/subtitles.py`, `services/database.py`, `routes/hls.py`, `routes/media.py`, `assets/js/admin-settings.js`, `assets/css/kraken.css`)**:
  - Doble `html.unescape()` antes de limpiar etiquetas HTML/ASS/WebVTT, detección precisa de idioma por sufijo real (`subtitle_suffix`) + muestreo de contenido (~4 KB) evitando falsos positivos por palabras del título, migración ligera `_normalize_subtitle_tracks_migration`, endpoint `.srt` limpio `/api/hls/subtitle/<idx>.srt` y personalización en vivo de tamaño responsivo, fuente, color, posición elevada y estilos (*Netflix*, *Sombra suave*, *Amarillo clásico*) en Web y `KrakenTV`.
- **Ecosistema Nativo Smart TV: Android TV OLED (`KrakenMS.apk`) + Canal Nativo Roku OS (`KrakenRoku/`, `KrakenRoku.zip`) (`v5.0.2.32` – `v5.0.2.35`)**:
  - **Android TV (`KrakenTV`):** rediseño OLED cinematográfico (sidebar vectorial colapsable, Hero `16:9` sin marco, filtros `Sinapsis / Ordenar / País`, pósters HD `?hd=1`, modal de detalle con similares y menú `Aa Subtítulos` en `PlayerActivity.kt`).
  - **Roku OS (`KrakenRoku`):** canal nativo completo en BrightScript + SceneGraph FHD `1920×1080` con soporte `client=roku` en backend (`routes/hls.py`), grillas `floatingFocus` sin bucles infinitos, rieles deslizantes horizontales en similares/temporadas, nodos `focusAnchor` + modal OLED `pickerModal`, reproductor con OSD estilo Moonfin + subtítulos `.srt`/`.vtt`, pistas de audio limpias, reproductor musical con karaoke `.lrc` de 7 líneas, búsqueda global sin acentos y presencia en el Radar.
- **Watch Party 2.0: Opt-In Estricto + Modo Sala Grupal (`3+`) con Stream HLS Único Compartido y Control del Organizador (`v5.0.2.35`) (`state.py`, `routes/hls.py`, `routes/api.py`, `assets/js/video-player.js`, `assets/js/radar-remote.js`, `assets/js/app-init.js`, `tests/test_watch_party_rooms.py`)**:
  - Corregido el auto-join involuntario al recibir invitaciones con un video pausado; creado modal de 2 pestañas (**Invitar Amigo** | **Modo Sala 3+**) y sección **Salas de Cine en Vivo** en el Radar; implementado `shared_sid` en `/api/hls/play` para que 3 o más espectadores compartan **un único proceso FFmpeg y los mismos segmentos `.ts`** con guardias anti-colisión en `/api/hls/stop` (`shared_kept`) y `serve_hls_segment` (`HTTP 409`), más candado **`🔒 Control del organizador`** (pausa, seek y cambio de audio sincronizado exclusivos del anfitrión; subtítulos, volumen y chat libres por espectador), validado con 20 pruebas automatizadas y empaquetado en **`Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.35.dmg`**.
