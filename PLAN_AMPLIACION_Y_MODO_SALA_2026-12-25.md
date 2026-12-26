# Plan de Ampliación y Evolución de Modo Sala — Kraken Media Server

**Fecha del documento:** 2026-12-25  
**Base técnica actual:** `v5.0.2.44.15` (Roku `build_version=41`, Android TV `20015`, Android Mobile `10015`)  
**Documento compañero:** [RESUMEN_CONVERSACION_2026-12-25.md](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/RESUMEN_CONVERSACION_2026-12-25.md)

> [!TIP]
> **Principio rector:** Todo este plan está diseñado para operar **100% autohospedado (BYOS — *Bring Your Own Storage*)** en tu propia Mac/PC con tus discos y **Cloudflare Tunnel**, **sin pagar VPS ni servidores centrales** (solo el equivalente a Plex Relay quedaría cubierto por tu propio túnel HTTPS sin límite de 2 Mbps).

---

## 1. Modo Sala & Watch Party (para compartir con amigos)

### 1.1 Qué ya está construido hoy (base real en el código)
- **Watch Party de Video y Modo Sala `3+` en Web/Móvil ([routes/api.py](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/routes/api.py#L10989-L11440), `assets/js/radar-remote.js`, `assets/js/video-player.js`):**
  - Endpoints activos:
    - `POST /api/watch-party/create` (crea sala `invite` o `room`, con `host_only_control`, `media_id`, `hls_sid`, `audio_track`)
    - `POST /api/watch-party/join`
    - `POST /api/watch-party/leave`
    - `POST /api/watch-party/control` (`sync`, `stream_changed`, `settings`, `chat`)
  - Serialización `_serialize_watch_party_room()` y fan-out `_fanout_watch_party_command()` con propagación a sesiones controladoras/remotas (`REMOTE_CONTROL_LINKS`).
  - **Stream HLS compartido (`shared_sid`)** para no duplicar transcodificaciones pesadas en el servidor.
  - Sincronización `play`, `pause`, `seek` y cambios de pista de audio del host, con protección contra ecos/bucles y contra auto-apertura de invitaciones no aceptadas.
  - **Chat estilo Teleparty** (panel lateral), barra de **reacciones rápidas / emojis** y toasts flotantes **Danmaku** sobre el video.
  - **Cine Remote** y **Segunda Pantalla Companion** en celular (ver chat/control sin decodificar video localmente).
  - Pruebas automatizadas existentes: `tests/test_watch_party_rooms.py` y `tests/test_beta_social_remote.py`.
- **Modo Fiesta de Música (`/api/party/*`):**
  - Jukebox colaborativo con `/api/party/toggle`, `search`, `add`, `vote`, `host-sync`, `clear`, búsqueda web externa (`/api/party/search-web`, `/api/party/add-external`), cache stream (`/api/party/cache-stream/<yt_id>`) y cola de revisión para descarga (`/api/party/external-requests`).
- **Base remota en Android TV (`KrakenTV`):**
  - `onRemotePlayMedia` para recibir órdenes remotas de video/música y barra básica de estado en el Radar.

### 1.2 Qué falta ampliar en Modo Sala (hoja de ruta)

#### Fase Sala-A — Paridad real Web ↔ Android TV ↔ Roku
- **Unirse a salas activas desde TV:**
  - Leer `watch_party_rooms` (ya expuesto en `/api/status` en [routes/api.py](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/routes/api.py#L5563-L5564)) y mostrar tarjetas *"Salas activas ahora"* en el inicio de `KrakenTV` y `KrakenRoku`.
  - Conectar `PlayerActivity.kt` (Android TV) y `KrakenPlayerView.brs` (Roku) al `hls_sid` compartido (`shared_sid`) y al endpoint `/api/watch-party/join` y `/api/watch-party/leave`.
- **Sincronización en vivo en reproductores nativos:**
  - Manejar comandos `watch_party_sync_` (`play`, `pause`, `seek`), `watch_party_stream_changed_` (cambio de audio del anfitrión) y `watch_party_closed_`.
  - Compensación de deriva usando `sent_at` (ej. si la diferencia con el host es `< 1.5 s`, no forzar `seek` para evitar micro-tirones; si es `>= 2 s`, re-alinear automáticamente).
- **Overlays en TV + Celular como Segunda Pantalla:**
  - Mostrar reacciones/emojis y mensajes cortos tipo *Danmaku* discretos en una esquina de la TV (sin tapar subtítulos).
  - Reutilizar el celular en modo *Companion* (teclado táctil para chat y emojis + control de volumen/pausa mientras ves en Android TV o Roku).

#### Fase Sala-B — Experiencia social y compartir con amigos
- **Invitación por enlace / código corto de sala:**
  - Generar un código de sala temporal (`KRN-4821` o URL firmada `/sala/<code>`) con expiración automática al cerrar la sala, para compartir por WhatsApp/Discord sin navegar menús.
  - Opción de **sala abierta** (visible en el Radar para amigos conectados) vs **sala privada con código/aprobación** del anfitrión.
- **Control flexible y moderación:**
  - Alternar en vivo entre *"Solo anfitrión controla"* (`host_only_control: true`, ya soportado en backend) y *"Control colaborativo"* (cualquiera puede pausar/adelantar, ideal para grupos chicos).
  - Botón para expulsar participante, transferir rol de anfitrión (*"Pasar el control a..."*) si quien abrió la sala se retira, y vista de estado de buffering/latencia de cada miembro (ej. *"⏳ Esperando a [Amigo]..."*).
- **Maratones y cola de sala:**
  - Cola de reproducción compartida para encadenar **siguiente episodio** de una serie o una lista de películas de noche de cine sin cerrar ni recrear la sala.
  - Votación rápida de *"¿Qué vemos?"* dentro de la sala reutilizando **Sinapsis Kraken**.

#### Fase Sala-C — Calidad para amigos externos y transporte WebSocket
- **Selector manual de bitrate (`Original` / `1080p 8M` / `720p 4M` / `480p`):**
  - Crítico cuando un amigo se une a la sala desde fuera de casa vía Cloudflare Tunnel con conexión limitada.
  - Idealmente mantener el stream principal sincronizado permitiendo variante de menor bitrate por invitado cuando sea necesario.
- **Evolución del Radar a WebSocket persistente (`wss://.../ws/radar`):**
  - Hoy Web/PWA usa `SSE + /status` cada ~2–3 s. Un solo WebSocket persistente (soportado nativamente por Cloudflare Tunnel sin abrir puertos) reduce latencia de sincronización en Modo Sala y baja el consumo de batería en `KrakenMobile.apk` y `KrakenTV.apk`.
- **Integración Modo Fiesta (música) + Modo Sala (cine):**
  - Mantener claras las dos experiencias bajo un lenguaje visual unificado (*Fiesta de Música* para jukebox/votaciones + solicitudes externas YT/Spotify con aprobación de descarga del anfitrión, y *Sala de Cine* para video sincronizado).

---

## 2. Plan de Ampliación por Fases del Ecosistema

### Fase 2 — Cierre de TVs (`KrakenTV` & `KrakenRoku`) y Endurecimiento de Podcasts
*(Cambios acotados: las APIs de backend ya existen en `routes/tv_api.py`)*
- **Watchlist (`🔖 Por ver`)** en Android TV y Roku: botón en detalle de película/serie + fila/sección dedicada consumiendo `/api/tv/watchlist` y `/api/tv/watchlist/toggle`.
- **Separación `Música` vs `OST Nerd`** en TVs pasando `?section=music|nerd|all`.
- **Botón rápido `👶 NIÑOS`** en el menú de ambas TVs (`?kid=1` en `routes/tv_api.py`).
- **Podcasts suscritos en TV** *(opcional)*: escuchar suscripciones y *Seguir escuchando* reutilizando el reproductor de audio nativo de TV.
- **Endurecimiento de `services/podcasts.py`:**
  - Caché de 30 minutos para búsquedas/presets de iTunes.
  - Soporte `ETag` / `Last-Modified` (`304 Not Modified`) para no re-descargar RSS sin cambios.
  - Saneo tolerante de XML mal formados (`&` sueltos, caracteres inválidos).
- **Backup estable** una vez validadas Fase 1 + Fase 2 en Mac, Android TV y Roku.

### Fase 3 — TV en Vivo (IPTV) + Watch Party Multiplataforma
- **Módulo nuevo desacoplado `routes/api_iptv.py`:**
  - Importación de listas `.m3u` y presets de canales públicos gratuitos (ej. `iptv-org` nacionales).
  - Favoritos por usuario, categorías y EPG opcional.
  - Mini-proxy HLS anti-CORS para reproducir streams en navegador/PWA además de Android TV y Roku.
- **Watch Party / Modo Sala en Android TV y Roku** (Fase Sala-A descrita arriba).

### Fase 4 — Libros (`.pdf` / `.epub`) y Audiolibros (`.m4b` + TTS local)
- **Tercer modo independiente (`📚 Lectura / Audiolibros`)** separado de Música y Video para no contaminar playlists ni Smart Mixes.
- **Módulo nuevo desacoplado `routes/api_books.py`:**
  - Lector **EPUB / PDF** en Web/Móvil con progreso de página/capítulo guardado en SQLite.
  - Reproductor de **Audiolibros `.m4b`** con memoria de minuto exacto en pistas largas (2+ horas), capítulos y velocidad persistente (`1.0x`, `1.25x`, `1.5x`, `2.0x`) por libro.
  - **Narrador IA local (opcional):** generación de audio a partir de novelas/libros usando TTS local en español latino (ej. Piper TTS) sin depender de APIs de pago.

---

## 3. Paridad con Plex (100% local, sin VPS)

| Función | Valor | Enfoque técnico sugerido |
| :--- | :--- | :--- |
| **Selector manual de calidad HLS** (`Original / 1080p / 720p / 480p`) | Muy alto | Opciones en `/api/hls/play` / `master.m3u8` usando `ffmpeg` local (VideoToolbox en Mac) |
| **Desfase de subtítulos en vivo (`-0.5s / +0.5s`)** | Alto | Reutilizar lógica de offset existente en letras karaoke, aplicada a cues VTT/SRT en reproductor de video |
| **Saltar capítulos / *Skip Intro* / *Skip Credits*** | Alto | Leer capítulos embebidos en `.mkv`/`.mp4` vía `ffprobe`; después añadir marcadores manuales o detección de huella de audio por serie |
| **Normalización de audio / *Night Mode*** | Medio-Alto | Filtro FFmpeg `dynaudnorm` / compresor dinámico en transcodificación 5.1 → estéreo para resaltar diálogos |
| **Descarga offline de Video** | Medio | Extender gestor offline nativo (`KrakenOfflineManager.kt`) con límites de espacio, expiración y borrado por episodio |
| **Descubrimiento local mDNS/Bonjour (`kraken.local`) y DLNA/UPnP** | Medio | Anuncio en red LAN para teles antiguas/consolas/VLC sin instalar app |
| ***Fix Match* TMDB en 1 clic** | Medio | Complemento opcional desde la ficha de película/serie para usuarios que no organizan primero con tinyMediaManager (`.nfo`) |
| **Integración asistentes de voz / Google Home** | Medio | Vía Bluetooth + cast/media session o acciones locales; evaluar Alexa (`alexa_handlers.py`) / Google Assistant |
| **Nuevos clientes** | Largo plazo | Apple TV (`tvOS`), LG `webOS` / Samsung `Tizen` (o mejora progresiva en navegadores de TV) |

---

## 4. Red Privada de Bibliotecas Compartidas ("Amigos de Servidor")

Idea explorada para convertir Kraken en una red privada federada entre amigos (con cuidado legal y de arquitectura):

### Principios de diseño y protección (BYOS neutral)
1. **Cero directorio central, cero búsqueda pública y cero descubrimiento global:** vínculo 100% por invitación bilateral manual (intercambio de código/llave aprobado por ambas partes).
2. **Límite estricto de amigos y regla anti-salto (anti-CDN):**
   - Si **A** es amigo de **B**, y **B** es amigo de **C**, **A nunca ve lo de C**.
   - El servidor de B nunca cachea ni retransmite archivos de A; el stream va siempre directo del dueño al usuario autorizado con token firmado y revocable en 1 clic.
3. **Solo streaming en bibliotecas ajenas (por defecto):** deshabilitar descarga masiva offline sobre contenido remoto compartido para evitar comportamiento de redistribución/P2P.
4. **Distribución self-hosted / open source:** cada usuario ejecuta su propia instancia, IP y almacenamiento (como Jellyfin / Audiobookshelf).

---

## 5. Deuda Técnica, Modularización y Publicación

- **Modularización segura de `routes/api.py`** (`14,275` líneas actuales) siguiendo [Plan_Modularizacion_api_py.md](file:///Users/ederzu/Desktop/Kraken%20Media%20Server/GEMINI%20hallazgos/Plan_Modularizacion_api_py.md):
  - Fachada ligera en `routes/api.py` + núcleo compartido `routes/api_core.py` (`api_bp`).
  - Extracción incremental un módulo por iteración: `api_podcasts.py` → `api_lyrics_share.py` → `api_party_remote.py` → `api_downloader.py` → `api_playlists_radio.py` → `api_video_meta.py` → `api_auth.py` → `api_admin.py` → `api_library.py`.
  - Los módulos futuros (`api_books.py`, `api_iptv.py`) ya nacen separados.
  - Correr suite de `tests/` tras cada extracción.
- **Publicación Android (Google Play):**
  - El proyecto `KrakenTV/` ya está separado en 2 `productFlavors` (`tv` y `mobile`), compatible con Play Store si se decide publicar (generar firma release keystore y `aab` separado del debug actual).
- **Mantenimiento de biblioteca y repo:**
  - Ejecutar/revisar redescarga del lote de falsos MP3 320 kbps (`para_redescargar.txt` / `rutas_viejas.txt`) si aún está pendiente.
  - Limpiar `KrakenMS.apk` antiguo (si ya fue reemplazado por `KrakenTV.apk` / `KrakenMobile.apk`) y `.dmg` previos (`v5.0.2.44.13`, `v5.0.2.44.14`).

---

## 6. Priorización Recomendada (Impacto vs Esfuerzo)

| Prioridad | Iniciativa | Esfuerzo | Impacto |
| :---: | :--- | :---: | :---: |
| **1** | **Selector de calidad HLS** (`Original / 1080p / 720p / 480p`) | Bajo-Medio | Muy alto (clave para amigos por túnel y Modo Sala) |
| **2** | **Desfase de subtítulos (`-0.5s / +0.5s`) + lectura de capítulos** | Bajo | Alto |
| **3** | **Fase 2 TVs:** *Por ver* (Watchlist) + `OST Nerd` + `👶 NIÑOS` + endurecimiento `podcasts.py` | Bajo-Medio | Alto |
| **4** | **Modo Sala Fase A & B:** Watch Party en `KrakenTV`/`KrakenRoku` + código/enlace de sala + cola de maratón | Medio-Alto | Muy alto (experiencia social diferencial) |
| **5** | **Modularización incremental de `routes/api.py`** | Medio (por partes) | Alto (mantenibilidad) |
| **6** | **WebSocket único para Radar/Salas** (`wss://.../ws/radar`) | Medio | Alto (batería móvil y latencia real-time) |
| **7** | **Fase 3:** IPTV (`.m3u` + proxy HLS + favoritos) | Medio | Medio |
| **8** | **Fase 4:** Libros (`.epub`/`.pdf`) y Audiolibros (`.m4b` + Piper TTS) | Alto | Medio-Alto |
| **9** | **Red privada "Amigos de Servidor"** (federación bilateral BYOS) | Alto | Alto (visión a largo plazo) |
