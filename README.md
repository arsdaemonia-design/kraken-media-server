# 🐙 Kraken Media Server — Documentación Principal (`v5.0.2.37`)

**Kraken Media Server** es un servidor multimedia autohospedado para organizar, descubrir, sincronizar y reproducir tu biblioteca de **música, películas, series y anime**. Incluye una **Web App / PWA adaptable** (escritorio, móvil y modo Offline sin internet), **aplicación nativa de escritorio** para macOS (`.app`/`.dmg`) y Windows (`KrakenOffline.exe`), acceso remoto con **Cloudflare Tunnel**, y aplicaciones nativas OLED para **Android TV / Google TV (`KrakenMS.apk`)** y **Roku OS (`KrakenRoku.zip`)**.

> 📘 **¿Buscas el manual paso a paso?** Revisa la **[Guía Completa de Usuario y Día Uno (`GUIA_DE_USUARIO.md`)](GUIA_DE_USUARIO.md)**, la **[Actualización Video UX, Sinapsis y Guía APK (`ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md`)](ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md)** y el **[Registro de Cambios (`Cambios.md`)](Cambios.md)**.  
> **Estado actual:** `v5.0.2.37` (Noviembre de 2026).

---

## Índice

1. [Qué ofrece Kraken](#1-qué-ofrece-kraken)
2. [Puertos, Red y Archivos de Configuración](#2-puertos-red-y-archivos-de-configuración)
3. [Instalación y Configuración Día Uno (macOS y Windows)](#3-instalación-y-configuración-día-uno-macos-y-windows)
4. [Música: Colección, Mixes, Spotify (>100 temas), Favoritos y `/share`](#4-música-colección-mixes-spotify-100-temas-favoritos-y-share)
5. [🎉 Modo Fiesta Colaborativo (`/fiesta`)](#5--modo-fiesta-colaborativo-fiesta)
6. [🎬 Video: Catálogo TMDB, Sagas, Ruleta, Maratón y Barra Compacta](#6--video-catálogo-tmdb-sagas-ruleta-maratón-y-barra-compacta)
7. [🍿 Radar en Vivo, Control Remoto con Volumen, Cine Remote y Watch Party](#7--radar-en-vivo-control-remoto-con-volumen-cine-remote-y-watch-party)
8. [📊 Dashboard de Administración, Consola en Vivo y Estadísticas](#8--dashboard-de-administración-consola-en-vivo-y-estadísticas)
9. [Subtítulos y Descargador (`yt-dlp` / `SpotDL`)](#9-subtítulos-y-descargador-yt-dlp--spotdl)
10. [Usuarios, Roles, Invitaciones Beta y Bóveda +18](#10-usuarios-roles-invitaciones-beta-y-bóveda-18)
11. [🔌 APIs Externas y Guía para Credenciales (Spotify, TMDB, Last.fm, SubDL)](#11--apis-externas-y-guía-para-credenciales-spotify-tmdb-lastfm-subdl)
12. [📺 Smart TVs Nativas (`KrakenMS.apk` Android TV & `KrakenRoku.zip` Roku OS) vs Celulares PWA](#12--smart-tvs-nativas-krakenmsapk-android-tv--krakenrokuzip-roku-os-vs-celulares-pwa)
13. [Modo Offline PWA, Cloudflare Tunnel y Solución de Problemas](#13-modo-offline-pwa-cloudflare-tunnel-y-solución-de-problemas)
14. [Documentación Relacionada](#14-documentación-relacionada)

---

## 1. Qué ofrece Kraken

- **Biblioteca Musical Avanzada:** Escaneo con Mutagen (MP3, FLAC, M4A, OGG, WAV, OPUS, AAC, WMA), búsqueda instantánea tolerante a errores y sin acentos, **❤️ Mis Favoritos**, **Smart Mixes** por BPM/energía e historial, **OST Nerd**, letras sincronizadas `.lrc`, reproductor móvil vertical limpio estilo Spotify con menú `⋮`, integración completa **OS Media Session** (carátula, barra de progreso y salto en macOS, Windows y Android), crossfade y modo **Offline PWA** hasta 500 canciones.
- **Importación, Comparación y Descarga de Playlists de Spotify:** Cualquier usuario (y el SuperAdmin) puede pegar una URL de playlist/álbum o lista en texto/CSV para comparar qué canciones ya existen en el servidor, detectar repetidas automáticamente y crear la playlist directo en su cuenta. Al configurar **Spotify Web API (OAuth)**, tanto el comparador como el **Descargador** soportan playlists de **más de 100 canciones** con paginación y deduplicación automática.
- **Catálogo de Video Inteligente (TMDB), Sinapsis 2.0 y "Seguir viendo":** Pósters HD, *backdrops* 16:9, calificación `★ TMDB`, fila **Seguir viendo** aislada por usuario con avance automático al **Siguiente episodio**, **Cine Mixes** dinámicos estilo póster (`2:3`), **Sinapsis Kraken 2.0** (asistente neuronal de 6 pasos + **🌌 Mapa Cerebral** interactivo), filtro de **Países estilo MUBI (`🌍`)**, filtro **`🔥 Erótico / +18`**, agrupación de **Sagas**, **Ruleta**, **Maratón** y **Tráilers de YouTube**.
- **Streaming Adaptativo, Subtítulos Limpios & Stream Compartido HLS:** *Direct Play / Remux* sin pérdida en PC, navegador y Roku/Android TV compatibles (`HTTP 206` Range), transcodificación HLS acelerada por hardware con motor unificado de **subtítulos limpios** (doble decodificación HTML/ASS/VTT y estilos personalizables en vivo), y **reutilización de un único stream FFmpeg (`shared_sid`)** para salas grupales sin multiplicar carga en el servidor.
- **Experiencia Social y Remota en Tiempo Real (SSE + Radar):** Control remoto entre tus propios dispositivos (incluyendo **volumen remoto**, **Kraken Cine Remote** como segunda pantalla y transferencia de cola), **Watch Party 2.0** en dos modalidades (**Invitar Amigo `1 a 1`** y **Modo Sala `3+`** abierta en el Radar con **`🔒 Control del organizador`**, chat grupal y reacciones flotantes **Danmaku**), **🎉 Modo Fiesta (`/fiesta`)** con QR y votaciones `🔥`, y enlaces compartidos efímeros **`/share/<token>`**.
- **Seguridad, Multi-Usuario y Dashboard estilo Plex:** Autenticación JWT con perfiles y colores de acento, **Invitaciones Permanentes y Beta Temporales**, **Modo Niños**, **Bóveda +18** con PIN Maestro, Dashboard en vivo con telemetría de red/disco/streams y **Consola del Servidor en Vivo** responsiva (accesible solo para SuperAdmin).

---

## 2. Puertos, Red y Archivos de Configuración

### Puertos por defecto
Kraken resuelve el puerto al arrancar siguiendo este orden de prioridad:
`PORT` (env) → `KRAKEN_PORT` (env) → `runtime_config.json["port"]` → `DEFAULT_PORT`:

| Entorno / Script | Puerto por defecto | Notas |
| :--- | :---: | :--- |
| **macOS** (`app_offline.py`, `app.py`, `.dmg` / `.app`) | **`7777`** | Evita conflicto con AirPlay Receiver de macOS (puerto `5000`). |
| **Windows** (`launcher.bat`, `app_offline.py`, `app.py`, `KrakenOffline.exe`) | **`5000`** | Estándar LAN de escritorio y túneles Windows. |
| **Windows Staging / Pruebas** (`iniciar_staging.bat`) | **`5050`** | Instancia aislada para pruebas paralelas sin tocar el puerto `5000`. |
| **Respaldo automático (`resolve_port`)** | **Hasta `+10` intentos** | Si el puerto está ocupado, busca automáticamente el siguiente libre (`7778`, `5001`, etc.). |

### Dónde guarda Kraken sus datos críticos
* **macOS AppData:** `~/Library/Application Support/Kraken Media Server/`
* **Windows AppData:** `%APPDATA%\Kraken Media Server\`
  * `runtime_config.json`: PIN Maestro, ruta activa de medios, `public_url`, puertos y llaves de APIs (Spotify, TMDB, Last.fm, SubDL).
  * `users_vault.json`: respaldo persistente de usuarios, roles, avatares e invitaciones.
  * `logs/security.log`: auditoría de accesos y administración.
  * `startup_error.log`: registro automático ante errores críticos de inicio.
* **Base de datos de biblioteca:** `<ruta_media>/Kraken Media/kraken.db` (SQLite en modo `WAL`).

---

## 3. Instalación y Configuración Día Uno (macOS y Windows)

### Opción A — macOS (Recomendado `.dmg` o desde código fuente)
1. **Con instalador `.dmg`:**
   - Abre `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.37.dmg` y arrastra **Kraken Media Server.app** a `Aplicaciones`.
   - En el primer arranque, si macOS muestra aviso de desarrollador no verificado: **Ajustes del Sistema → Privacidad y seguridad → Abrir de todos modos** (o clic derecho → *Abrir*).
   - Opcional: ejecuta `instalar_servicio_mac.command` para iniciar Kraken automáticamente al encender sesión (en modo *headless*).
2. **Desde código fuente en macOS:**
   ```bash
   bash ./instalar_mac.sh
   bash ./iniciar_mac.command
   ```

### Opción B — Windows (`launcher.bat` o `.exe`)
1. **Primera vez / reparación de entorno (`venv`, FFmpeg, Deno):** ejecuta `fixer.bat`.
2. **Arranque diario en escritorio (con Modo Offline incluido):** ejecuta **`launcher.bat`** (o `iniciar_webview.bat`).
3. **Generar ejecutable e instalador en Windows:** ejecuta **`generar_exe_windows.bat`** dentro de Windows para compilar `dist\KrakenOffline\KrakenOffline.exe` con PyInstaller.
4. **Instancia de pruebas sin afectar producción:** ejecuta **`iniciar_staging.bat`** (puerto `5050`).

### Asistente de Primera Configuración (Día Uno)
Al abrir `http://127.0.0.1:<puerto>` sin usuarios registrados:
1. Crea tu cuenta de **SuperAdmin** (usuario, avatar y contraseña de al menos 8 caracteres).
2. Define el **PIN para contenido +18** (de 4 a 8 números). Administrar el servidor depende de tu cuenta de administrador, no del PIN.
3. Elige tu **carpeta de biblioteca** (ejemplo macOS: `/Volumes/MiDisco`, ejemplo Windows: `D:\Mis Discos`; Kraken organiza dentro la carpeta `Kraken Media` con subcarpetas de música y videos).
4. *(Opcional)* Configura tu **URL Pública** (`https://kraken.tudominio.com`) si usarás Cloudflare Tunnel y tu **API key de SubDL** para subtítulos.
5. Al entrar, abre el menú de cuenta (arriba derecha) o la barra lateral y pulsa **Sincronizar** para indexar tu colección en `kraken.db`.

---

## 4. Música: Colección, Mixes, Spotify (>100 temas), Favoritos y `/share`

- **Navegación:** Vistas **Todo**, **Tracks**, **Albums**, **Artists** y **Playlists**, además de acceso directo a **Explorador de carpetas** desde el menú lateral.
- **Mixes Inteligentes (*Mixes para ti*):** *Mis Favoritos*, *Para Ti Hoy*, *Top 50 Más Escuchadas*, *Alta Energía & Ritmo*, *Chill & Noche*, *Joyas Olvidadas*, *Radar de Novedades* y *Radio Kraken*.
- **Reproductor Móvil Limpio y Controles del Sistema (Media Session):** Anclado al borde inferior en pantallas móviles sin badges saturados, con **❤️ Favorito**, **➕ Agregar a Playlist** y menú **⋮** (*Ver Letras*, *Guardar offline*, *Cola*, *Dispositivos* y *Compartir*). Envía automáticamente título, artista, carátula, estado y barra de tiempo interactiva a los reproductores del sistema en **macOS (Centro de Control / Barra de Menús)**, **Windows (SMTC)** y **Android (notificación y pantalla de bloqueo)** sin requerir APK móvil.
- **Letras Karaoke `.lrc`, Buscador LRCLIB y Story Cards HD (`.jpg` `1080×1920`):** Lectura prioritaria de `.lrc` *sidecar*, tags embebidos (MP3, M4A, FLAC, OGG, OPUS) y LRCLIB automático o manual con editor y ajuste de desfase (`±0.5s`); generación instantánea en Canvas 2D de tarjetas verticales `.jpg` (`Blur`, `OLED` o `Neón`) con portada o versos para compartir en historias.
- **Importar de Spotify (Admin y Usuarios Normales):**
  - Disponible en **Configuración → Importar de Spotify**, **Mi Cuenta → Importar Playlist Spotify**, **Playlists** y el **Descargador** (con insignia sincronizada de estado API).
  - Con **Spotify Web API** configurada lee playlists propias/colaborativas y álbumes de **más de 100 canciones** (paginación automática) e identifica canciones duplicadas (`Repetida en Spotify`); si una playlist pertenece a otro usuario y Spotify la restringe a 100 pistas en Development Mode, Kraken lo diagnostica claramente como playlist ajena con pasos para importarla completa.
- **Enlaces Compartidos Efímeros (`/share/<token>`):** Modal con código QR, gestión/revocación de enlaces activos y reproductor público autónomo con OpenGraph, Media Session y letras `.lrc` sincronizadas.

---

## 5. 🎉 Modo Fiesta Colaborativo (`/fiesta`)

Desde **Mi Música**, pulsa **`🎉 Fiesta`** para generar un QR y link público (`/fiesta`). Tus invitados entran con un apodo (sin contraseña), buscan música en tu biblioteca y votan con **`🔥`**. Kraken sincroniza la sala cada **4 segundos**, inyectando automáticamente los temas más votados justo después de la canción actual.

---

## 6. 🎬 Video: Catálogo TMDB, Cine Mixes, Sinapsis 2.0, Países MUBI y Sagas

En **Video**, el encabezado combina una barra limpia de estética cuadrada con herramientas de descubrimiento instantáneo:
1. **Categorías y Géneros:** Todo, Películas, Series, favoritos, carpetas, géneros y fila dinámica de **Cine Mixes** (`2:3`) por temáticas (*Cyberpunk*, *Mindfuck*, *Cine de Culto*, directores y subgéneros).
2. **🌍 Países (Estilo MUBI):** Selector junto a `¿Qué veo?` que lista los países reales de tu biblioteca con bandera y contador, combinable con cualquier filtro. La portada añade filas de **Cine del mundo**, **Directores** y **temas**; en las TVs, también **Sagas** y **Por época** (`/api/tv/collections`).
3. **Embudo de Filtros (`⚙️` junto al buscador):** Unifica **Tamaño de tarjetas (`S / M / L`)**, **Ordenar por**, **Agrupar Sagas**, **Calidad/Estado** (`❤️ Favoritos`, `✨ 4K UHD`, `🇲🇽 Español`, `🆕 Sin ver`, `⭐ Top 7.5+`, `🔥 Erótico / +18`), **Época / Década** y **Duración**.
4. **✨ ¿Qué veo? y 🧠 Sinapsis Kraken 2.0:** Incluye **Sinapsis Kraken** (cuestionario neuronal de 6 pasos con memoria anti-repetición y pestaña **🌌 Mapa Cerebral** interactiva), **Descubre hoy**, **🎲 Ruleta** y **🔀 Maratón**.

Para enriquecer pósters, sagas, países, reparto y tráilers, usa **`Auto-Tag TMDB`** desde Administración / Historial.

- **Seguir viendo (Multi-Usuario y Series Inteligentes):** Cada cuenta conserva su propio progreso sincronizado entre Web, Android TV y Roku. En películas retoma en el segundo exacto; en **Series** muestra una sola tarjeta por show con el episodio actual (`T1:E2`) y, al terminar un capítulo (≥90% o al finalizar), sugiere automáticamente el **Siguiente episodio** hasta concluir el final de temporada/serie.

---

## 7. 🍿 Radar en Vivo, Control Remoto, Watch Party 2.0 y Modo Sala (`3+`)

- **Radar Compacto (Barra superior en móvil / Dock flotante en escritorio):** Muestra tus sesiones activas (incluyendo Android TV y Roku), amigos en línea y salas abiertas:
  - **Mis Dispositivos:** Control de Play/Pausa, Siguiente/Anterior y **slider de volumen remoto**.
  - **Salas de Cine en Vivo:** Lista las salas grupales abiertas para entrar en 1 clic sin esperar invitación.
  - **Usuarios en Línea:** Enviar canción (`Jam`) o invitar a **`🍿 Watch Party`**.
- **Kraken Cine Remote:** Controla desde tu celular una película abierta en tu PC o TV (`seek`, audio, subtítulos y volumen) con chat compañero separado del modo fiesta.
- **Watch Party 2.0 (Invitar Amigo `1 a 1` + Modo Sala `3+` con Stream Único):**
  - **Opt-In estricto:** Ninguna invitación interrumpe o abre videos sin que el invitado pulse explícitamente **Unirse**.
  - **Modo Invitar Amigo (`1 a 1`):** Invitación privada directa a uno o varios amigos en línea.
  - **Modo Sala (`3+` espectadores):** Crea una sala pública en el Radar donde todos los participantes comparten **un único proceso FFmpeg y los mismos segmentos HLS (`shared_sid`)**, ahorrando CPU y ancho de banda de disco.
  - **🔒 Control del organizador:** Activado por defecto en salas para evitar choques de peticiones (solo quien organiza pausa, adelanta o cambia el idioma de audio —re-sincronizando automáticamente a toda la sala—, mientras cada invitado controla libremente sus propios **subtítulos**, **volumen**, **pantalla completa** y **chat / reacciones Danmaku**).

---

## 8. 📊 Dashboard de Administración, Consola en Vivo y Estadísticas

Desde **Mi Cuenta (arriba derecha) → Configuración** (panel unificado por rol):
- **Todos los usuarios:** ven *Mi Cuenta*, *Experiencia de reproducción*, *Subtítulos*, *Importar de Spotify* y *Acerca de Kraken*.
- **Solo SuperAdmin:** además accede a:
  - **📊 Dashboard en Vivo:** Streams activos (*Direct Play* vs *Transcoding HLS*, dispositivo, IP, Watch Party y detección de procesos HLS huérfanos) con botones **Detener** y **Detener Todos** (`POST /api/admin/streams/stop` / `stop-all`), **Actividad Reciente Global** persistente (`play_audio`, `play_video`, `login`, `share_open`, `watch_party`, `stream_stopped`) filtrable por usuario y tipo de evento, espacio en disco Audio/Video, RAM/CPU, caducidad Beta y **💻 Consola del Servidor en Vivo** responsiva.
  - **⚙️ Servidor:** Ruta de archivos, URL pública, PIN Maestro, Código especial `+18` y **APIs Externas y Servicios**.
  - **👥 Usuarios / 🎟️ Invitaciones / 🔒 Bóveda +18:** Alta, edición, renovación beta, expulsión inmediata en vivo y filtros de edad.
- **Estadísticas de Biblioteca (`📊` en barra superior):** Resumen en 3 pestañas (*Música*, *Video*, *Global*).

---

## 9. Subtítulos y Descargador (`yt-dlp` / `SpotDL`)

- **Subtítulos Limpios y Personalizables:** Detección precisa de `.srt`/`.vtt` locales (por sufijo real y muestreo de idioma), extracción embebida en `.mkv`, limpieza profunda de etiquetas HTML/ASS/WebVTT, descarga online vía **SubDL** y **Podnapisi**, y personalización en vivo de tamaño responsivo, fuente, color, posición elevada y estilo (*Netflix*, *Sombra suave*, *Amarillo clásico*) en Web y TV.
- **Descargador (Solo SuperAdmin):** Permite descargar audio o video desde URLs compatibles (`yt-dlp`, YouTube, listas de Spotify con soporte OAuth >100 pistas, detección de `REPETIDA` y exclusión automática en *Marcar faltantes*) directamente a la carpeta destino elegida e indexarlo al finalizar.

---

## 10. Usuarios, Roles, Invitaciones Beta y Bóveda +18

- **Roles:** *Administrador (SuperAdmin)*, *Usuario estándar* e *Invitado Beta Temporal* (24h, 48h, 72h, 7d, 14d, 30d).
- **Aislamiento de seguridad:** Las rutas administrativas (`/api/admin/*`, `/api/logs`, `/descargar`, `/analizar`, `/api/duplicates`, `/clean_ghosts`), rutas físicas del servidor y datos sensibles de configuración están protegidos por sesión/PIN; cada usuario administra únicamente su perfil y sus propias playlists.
- **Modo Niños y Bóveda +18:** Oculta contenido restringido en web y Android TV salvo desbloqueo explícito con PIN Maestro.

---

## 11. 🔌 APIs Externas y Guía para Credenciales (Spotify, TMDB, Last.fm, SubDL)

Todas las APIs con llave se configuran directamente desde **Configuración → Servidor → APIs Externas y Servicios** (solo Administrador), o mediante variables de entorno, guardándose en `runtime_config.json` sin enviarse jamás al navegador:

| API / Servicio | Para qué sirve | Qué credenciales pide | Cómo obtenerlas gratis |
| :--- | :--- | :--- | :--- |
| **Spotify Web API** *(Opcional)* | Importar playlists y álbumes públicos de **más de 100 canciones** (hasta 2,000 temas vía `/v1/playlists/{id}/items`). *Sin ella usa lectura embed de hasta 100 temas o texto pegado.* | **`Client ID`**, **`Client Secret`** + autorización **OAuth** de 1 clic *(⚠️ **NO** pide User ID)* | 1. En [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) crea o abre tu App (**Web API**).<br>2. En **Settings → Redirect URIs** pega la URL exacta que te muestra Kraken (`https://<tu-dominio>/api/spotify/oauth/callback` o `http://127.0.0.1:<puerto>/api/spotify/oauth/callback`) y guarda.<br>3. Copia **Client ID** y **Client Secret** (*View client secret*) en Kraken y pulsa **Conectar Cuenta de Spotify**. *(En apps en Development Mode requiere cuenta Premium y tener tu usuario en User Management).* |
| **TMDB API (v3)** | Pósters, *backdrops*, sinopsis, calificaciones, sagas, directores, reparto y tráilers de YouTube. | `API Key` v3 *(ya incluye clave integrada; opcionalmente usa la tuya)* | En [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) solicita una clave gratuita **Developer**. |
| **Last.fm API** | Artistas similares, biografías y motor de **Radio Kraken**. | `API Key` *(ya incluye clave integrada; opcionalmente usa la tuya)* | En [last.fm/api/account/create](https://www.last.fm/api/account/create) genera tu API key al instante. |
| **SubDL API** *(Opcional)* | Búsqueda y descarga automática de subtítulos `.srt` en películas y series. | `API Key` de SubDL | Crea una cuenta gratuita en [subdl.com](https://subdl.com) y copia tu API key desde tu perfil. |

Además, Kraken usa automáticamente **APIs públicas sin clave**:
- **LRCLIB** (letras sincronizadas `.lrc`), **Deezer / iTunes / MusicBrainz** (géneros musicales e imágenes de artistas), **Podnapisi** (respaldo de subtítulos) y **GitHub Releases API** (verificación de nuevas versiones).

---

## 12. 📺 Smart TVs Nativas (`KrakenMS.apk` Android TV & `KrakenRoku.zip` Roku OS) vs Celulares PWA

- **Android TV / Google TV (`KrakenMS.apk`):** App nativa en Kotlin con estética **OLED cinematográfica** que consume `/api/tv/*` ([routes/tv_api.py](routes/tv_api.py)): Login por **Código QR (`/tv-verify`)**, sidebar colapsable vectorial, Hero `16:9` sin marco, filtros *Sinapsis / Ordenar / País*, pósters HD (`?hd=1`), ficha con similares, reproductor con menú **`Aa Subtítulos`** en vivo, música y validación automática de cuentas Beta/PIN `+18`.
- **Roku OS / Roku TV (`KrakenRoku/`, `KrakenRoku.zip`):** Canal nativo en **BrightScript + SceneGraph (`1920×1080` FHD)** con navegación D-Pad `floatingFocus` sin bloqueos, rieles horizontales deslizantes para similares y temporadas, *Direct Play* automático en `.mp4`/`.m4v` H.264+AAC `<=1080p` y HLS transparente para `.mkv`, OSD estilo Moonfin de 2 filas con renderizador propio de subtítulos `.srt`/`.vtt` limpios, selector de audio, reproductor musical OLED con **karaoke `.lrc` de 7 líneas**, Sinapsis de 4 pasos y presencia en vivo en el Radar de Kraken.
- **Teléfonos y Tablets Android / iOS:** No requieren APK; utilizan la **Web App / PWA** directamente desde Safari/Chrome (*"Agregar a pantalla de inicio"*), heredando al instante cada actualización del servidor incluyendo el ícono adaptativo, **Modo Offline** y carátula + controles de reproducción en la notificación y pantalla de bloqueo.

---

## 13. Modo Offline PWA, Cloudflare Tunnel y Solución de Problemas

### Modo Offline PWA
- Desde el menú lateral, activa la pastilla **Offline** o descarga canciones/playlists (hasta **500 pistas**) mediante el Service Worker (`sw.js`, caché `kraken-offline-media-v1` + IndexedDB con descargas en paralelo 3× y checkpoints continuos).

### Cloudflare Tunnel y Chromecast
- **Túnel rápido:** ejecuta `iniciar_tunel_mac.command` (macOS) o `start_offline_tunnel.bat` (Windows).
- **Dominio propio:** apunta tu túnel Zero Trust a `http://127.0.0.1:<puerto>` y pega `https://tu-dominio.com` en **Configuración → Servidor → URL Pública / Dominio**. Esto hace que `/share`, `/fiesta`, QR y **Google Cast** usen tu dominio seguro HTTPS.

### Solución Rápida de Problemas
| Síntoma | Solución |
| :--- | :--- |
| **Error o cierre al abrir la app de escritorio** | Revisa `startup_error.log` dentro de AppData (`~/Library/Application Support/Kraken Media Server/` o `%APPDATA%\Kraken Media Server\`). |
| **El QR de `/fiesta` o `/share` muestra IP local en vez de dominio** | Guarda tu URL (`https://...`) en **Configuración → Servidor → URL Pública / Dominio**. |
| **Importación de Spotify se corta en 100 canciones** | Configura tu `Client ID` y `Client Secret` en **Configuración → Servidor → APIs Externas**, o pega la lista como texto/CSV en el cuadro inferior. |
| **Subtítulos o tráilers no cargan en TV/Móvil** | Ejecuta **`Auto-Tag TMDB`**, verifica `ffmpeg`/`ffprobe` y configura tu API key de **SubDL**. |

---

## 14. Documentación Relacionada

- **[Actualización Video UX, Sinapsis Kraken y Guía APK Windows (`ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md`)](ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md)** *(Últimos cambios `v5.0.2.29`, auditoría de integración y guía paso a paso para compilar `KrakenMS.apk` en Windows)*
- **[Auditoría Técnica Integral y Anti-Sleep USB/Orico (`AUDITORIA_COMPLETA_v5.0.2.28.md`)](AUDITORIA_COMPLETA_v5.0.2.28.md)** *(Auditoría de 5 fases: almacenamiento externo, seguridad, rendimiento y TLS/HLS)*
- **[Guía Completa de Usuario y Día Uno (`GUIA_DE_USUARIO.md`)](GUIA_DE_USUARIO.md)** *(Manual detallado para Administrador e Invitados)*
- **[Registro Cronológico de Cambios (`Cambios.md`)](Cambios.md)**
- [Plan Maestro de Filtros y Catálogo (`PLAN_FILTROS_Y_CATALOGO_V5_0_2.md`)](PLAN_FILTROS_Y_CATALOGO_V5_0_2.md)
- [Documentación Técnica v5.0.1 & v5.0.2 (`version5.md`)](version5.md)
- [Sesión y Roadmap Android TV / Roku (`SESION_v4.99_ROADMAP_TV.md`)](SESION_v4.99_ROADMAP_TV.md)
- [Historial Técnico y Arquitectura (`HISTORIAL_TECNICO.md`)](HISTORIAL_TECNICO.md)
- [Notas de Versión v4.99 (`RELEASE_NOTES_v4.99.md`)](RELEASE_NOTES_v4.99.md)
