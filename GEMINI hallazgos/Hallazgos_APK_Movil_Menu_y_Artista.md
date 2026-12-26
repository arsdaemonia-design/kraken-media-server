# Hallazgos APK Móvil (`KrakenMobile.apk`) — Menú Superior, Artista Clicable y Mejoras

> **Alcance:** Revisión de solo lectura sobre el flavor `mobile` de Android (`KrakenTV/app/src/`), `templates/index.html`, `assets/css/kraken.css` y los módulos JS (`hero_series.js`, `library-render.js`, `video-catalog.js`, `audio-player.js`, `state.js`, `playlists-batch.js`, `video-player.js`). **No se modificó ningún archivo del proyecto.**

---

## 1. Por qué se rompe el menú de arriba al entrar en "Ver más" / detalle de serie

En el flavor `mobile` (`KrakenTV/app/src/main/java/com/kraken/tv/MainActivity.kt`), la aplicación carga `templates/index.html` dentro de un `WebView` con `useWideViewPort = true` y `loadWithOverviewMode = true`.

El layout móvil depende de tres piezas acopladas:
- `<body>` fijo a pantalla completa sin scroll: `h-screen overflow-hidden flex` (`templates/index.html:34`).
- Barra superior global fija: `fixed top-0 left-0 w-full h-10 z-[500]` (`templates/index.html:147`).
- Contenedor principal `<main>`: `flex-1 min-w-0 flex flex-col h-full overflow-hidden mt-10` (`templates/index.html:253`), con `#mobile-header` (`shrink-0`) arriba y `#main-scroll` (`flex-1 overflow-y-auto`) abajo.

Al entrar en **"Ver más" / "Más info"** o al **detalle de una serie** ocurren **4 fallos combinados** que rompen el menú superior:

### Causa A — Se elimina `overflow-hidden` del `<body>` de forma permanente
- `<body>` nace con la clase `overflow-hidden` en `templates/index.html:34`.
- Cuando se abre el modal de información (`openHeroInfoModal` en `assets/js/hero_series.js:584`), ejecuta `document.body.classList.add('overflow-hidden')`.
- Al cerrarlo (`closeHeroInfoModal` en `assets/js/hero_series.js:591`), ejecuta **`document.body.classList.remove('overflow-hidden')`**.
- Como `<main>` tiene `h-full` (`100vh`) + `mt-10` (`40px`), su altura real es **`100vh + 40px`**. En cuanto `<body>` pierde `overflow-hidden`, el documento raíz vuelve a ser scrolleable vertical y horizontalmente, desplazando la barra superior y `#mobile-header` en el WebView.
- **Bug adicional en el mismo modal:** dentro de `openHeroInfoModal` (`hero_series.js:535`), el botón **"Regresar"** llama a `closeInlineVideoInfo()`, que no hace nada cuando se abrió como modal fallback (`#hero-info-modal`), dejando al usuario obligado a usar la `X` (`closeHeroInfoModal()`), que es la que dispara el `remove('overflow-hidden')`.

### Causa B — Desbordamiento horizontal en el detalle de serie (`#lib-container` pierde `overflow-x-hidden w-full`)
- En la portada de Video (`isRoot`), `assets/js/library-render.js:977` configura:
  ```js
  container.className = "flex flex-col gap-3 md:gap-8 pb-8 overflow-x-hidden w-full";
  ```
- Al entrar al detalle de una serie (`shouldForceVideoList === true`, profundidad de `currentPath >= 3`), `assets/js/library-render.js:1138` lo sobreescribe a:
  ```js
  container.className = "flex flex-col gap-2";
  ```
  Se pierden `overflow-x-hidden`, `w-full` y `min-w-0`.
- Ni `#main-scroll` (`templates/index.html:360`) ni `#view-library` (`templates/index.html:590`) tienen `overflow-x-hidden min-w-0`.
- Al renderizar `renderVideoDetailHeroAndSeasonControls()` (`assets/js/video-catalog.js:2591`) -> `renderSeriesHero(..., { fullInfo: true })`, el componente inyecta `buildSimilarsHtml()` (carrusel horizontal con tarjetas `w-[130px]`) y la fila de temporadas. En Android WebView con `useWideViewPort = true`, un hijo ancho dentro de un flex-column sin `min-w-0` / `overflow-x-hidden` ensancha el viewport y descuadra la barra superior y `#mobile-header`.

### Causa C — `scrollIntoView()` y `window.scrollTo()` desplazan el documento raíz en vez de `#main-scroll`
- `assets/js/hero_series.js:575`: `inlineHost.scrollIntoView({ behavior: 'smooth', block: 'start' })`
- `assets/js/library-render.js:1578`: `window.scrollTo({ top: 0, left: 0, behavior: 'auto' })` (scrollea `window`, no `#main-scroll`).
- En WebView de Android, `scrollIntoView()` intenta alinear el bloque en todos los contenedores con scroll ancestros; combinado con `<main class="h-full mt-10">` y la pérdida de `overflow-hidden` en `<body>`, empuja el header hacia arriba fuera de vista.

### Causa D — Cálculo de altura en `<main>` (`h-full mt-10`)
- `<main>` tiene `h-full` (100% de `h-screen`) sumado a `mt-10` (40px de margen superior), por lo que siempre rebasa el alto de la ventana en 40px. Cambiarlo a `h-[calc(100dvh-2.5rem)]` (o `pt-10` sin `mt-10`) elimina el excedente estructural.

---

## 2. Qué otras vistas pueden presentar el mismo problema

Todas estas vistas comparten exactamente alguno de los 3 patrones defectuosos anteriores (`body.classList.remove('overflow-hidden')`, falta de `overflow-x-hidden` en `#lib-container`, o `scrollIntoView()`):

| Vista / Acción | Archivo y línea | Problema exacto |
| :--- | :--- | :--- |
| **Modal de Colecciones / Sagas** | `assets/js/hero_series.js:948-951` | `closeCollectionModal()` ejecuta `document.body.classList.remove('overflow-hidden')`. |
| **Modal de Tráiler YouTube** | `assets/js/hero_series.js:1003-1008` | `closeTrailerModal()` ejecuta `document.body.classList.remove('overflow-hidden')`. |
| **Ruleta "¿Qué vemos hoy?"** | `assets/js/video-catalog.js:2739-2745` | `closeVideoRouletteModal()` ejecuta `document.body.classList.remove('overflow-hidden')`. |
| **Detalle de Película en carpeta** (`currentPath` profundidad >= 3) | `assets/js/library-render.js:1138` y `video-catalog.js:2519` | Usa el mismo bloque `shouldForceVideoList` sin `overflow-x-hidden w-full` y el mismo hero con `fullInfo: true`. |
| **Info inline desde tarjeta de Película** (`showVideoInfoFromCard`) | `assets/js/library-render.js:2647` y `hero_series.js:575` | Inserta `#video-info-inline-host` y llama a `inlineHost.scrollIntoView({ block: 'start' })`. |
| **Filtro por Actor / Director / Estudio** (`filterCatalogByPerson`) | `assets/js/hero_series.js:762-818` | Cierra modales (removiendo `overflow-hidden` de `body`) y luego llama a `grid.scrollIntoView({ block: 'start' })`. |
| **Salto a Temporada** (`goToSeason`) | `assets/js/state.js:653` | Llama a `el.scrollIntoView({ behavior: 'smooth', block: 'start' })`. |
| **Página de Artista** (`verArtista` / `renderArtistPage`) | `assets/js/library-render.js:3588, 3648, 3765` | Usa `container.className = "w-full animate-fade-in"` (sin `overflow-x-hidden`), hace `window.scrollTo({ top: 0 })` en vez de `#main-scroll.scrollTop = 0`, y busca `#mixes-container` (typo; el ID real es `#smart-mixes-container`). |
| **Explorador de Carpetas** (`renderFolderView`) | `assets/js/playlists-batch.js:730, 813` | No aplica `overflow-x-hidden` en `#lib-container` y usa una barra interna `sticky top-0` que puede encimarse visualmente con `#mobile-header`. |
| **Reproductor Video Fallback** (`exitVideoMode`) | `assets/js/video-player.js:1671, 2289` | Manipula `document.body.style.overflow = 'hidden'` y luego `''`; si antes un modal ya quitó la clase `overflow-hidden` del `<body>`, al salir queda desbloqueado. |

### Solución recomendada (para aplicar cuando decidas tocar código)
1. **Nunca quitar `overflow-hidden` de `<body>`:** usar una clase dedicada para modales (ej. `body.modal-open` o nada, ya que `<body>` siempre es `overflow-hidden`) en `hero_series.js` (`closeHeroInfoModal`, `closeCollectionModal`, `closeTrailerModal`) y `video-catalog.js` (`closeVideoRouletteModal`).
2. **Blindar el contenedor principal en `templates/index.html` y `kraken.css`:**
   - En `<main>`: sustituir `h-full ... mt-10` por `h-[calc(100dvh-2.5rem)] mt-10` (o `h-full pt-10` sin `mt-10`).
   - En `#main-scroll` y `#view-library`: añadir `overflow-x-hidden min-w-0`.
   - En `library-render.js:1138`: cambiar `"flex flex-col gap-2"` a `"flex flex-col gap-2 w-full min-w-0 overflow-x-hidden"`.
   - En `hero_series.js:155`: añadir `min-w-0 max-w-full overflow-x-hidden` al wrapper raíz que retorna `renderSeriesHero()`.
3. **Corregir botón "Regresar" en `openHeroInfoModal` (`hero_series.js:535`):** que llame a `closeInlineVideoInfo(); closeHeroInfoModal();`.
4. **Scrollear `#main-scroll` en vez de `window` / `scrollIntoView()`:** reemplazar `window.scrollTo` en `library-render.js:1578, 3765` por `document.getElementById('main-scroll').scrollTop = 0` y calcular el desplazamiento dentro de `#main-scroll` en lugar de `scrollIntoView()`.

---

## 3. Cómo hacer clicable el artista en el reproductor y en la vista ampliada (móvil + escritorio)

### Estado actual en el código
Actualmente ninguno de los 3 elementos que muestran el artista tiene evento `onclick`:
1. **Mini-player móvil (`templates/index.html:727`):**
   ```html
   <div onclick="openFullScreenPlayer()" class="flex items-center gap-2.5 flex-1 min-w-0 cursor-pointer">
       ...
       <p id="player-artist" class="text-[11px] text-emerald-400/90 truncate">KRAKEN SYSTEM</p>
   </div>
   ```
   Como está dentro del contenedor con `onclick="openFullScreenPlayer()"`, tocar el nombre del artista siempre abre el reproductor ampliado.
2. **Player bar escritorio (`templates/index.html:761`):**
   ```html
   <p id="player-artist-desktop" class="text-[10px] text-emerald-500 font-mono tracking-widest truncate opacity-80">READY</p>
   ```
   Además, `actualizarInterfazPlayer(file)` (`assets/js/audio-player.js:1299`) escribe `file.album ? "${file.artist} • ${file.album}" : file.artist`, por lo que no se debe leer `innerText` para navegar al artista.
3. **Reproductor ampliado / Fullscreen (`templates/index.html:889`):**
   ```html
   <p id="fp-artist" class="text-base sm:text-lg text-emerald-400 truncate">Ready to play</p>
   ```

### Diseño recomendado para implementarlo bien en móvil y escritorio
1. **Crear un helper central en `assets/js/audio-player.js`:** `window.openCurrentTrackArtist(event)`
   - Ejecuta `if (event) event.stopPropagation();` (clave en el mini-player móvil para que no dispare `openFullScreenPlayer()`).
   - Obtiene la pista actual desde `window._currentAudioTrackObj || (Array.isArray(playerQueue) && currentTrackIndex >= 0 ? playerQueue[currentTrackIndex] : null)` (con fallback a `window.KRAKEN_CONTROL_TARGET`).
   - Valida que no sea podcast (`track.isPodcast`), no sea video, y que `track.artist` sea válido (no vacío ni `'Desconocido'` / `'KRAKEN SYSTEM'` / `'READY'`).
   - Usa siempre **`track.artist`** (nunca el `innerText` concatenado con `• Álbum`).
   - Cierra overlays activos antes de navegar:
     - `closeFullScreenPlayer()` (si estaba en la vista ampliada).
     - Cierra `#queue-panel` si estaba abierto.
   - Si el usuario estaba en otra sección (Video, Descargador, Estadísticas, Libros), cambia a audio/biblioteca (`currentLibrary = 'audio'`, `ver('library')`) sin perder la reproducción en curso.
   - Invoca `verArtista(track.artist)`.
2. **Actualizar los 3 puntos en `templates/index.html`:**
   - **Mini-player móvil (`#player-artist`):** cambiar `<p>` a `<button type="button" id="player-artist" onclick="openCurrentTrackArtist(event)" class="block max-w-full text-left text-[11px] text-emerald-400/90 hover:text-emerald-300 active:underline truncate">KRAKEN SYSTEM</button>`.
   - **Player bar escritorio (`#player-artist-desktop`):** hacerlo clicable con `onclick="openCurrentTrackArtist(event)"` y `cursor-pointer hover:underline hover:text-emerald-300 transition` (idealmente separando el álbum en un `<span>` aparte o tomando siempre `track.artist` desde el helper).
   - **Reproductor ampliado (`#fp-artist`):** cambiar `<p>` a `<button type="button" id="fp-artist" onclick="openCurrentTrackArtist(event)" class="max-w-full mx-auto inline-flex items-center justify-center gap-1.5 text-base sm:text-lg text-emerald-400 hover:text-emerald-300 hover:underline active:opacity-75 truncate transition">Ready to play</button>`.
3. **Ajustes necesarios en `verArtista()` (`assets/js/library-render.js:3588-3645`):**
   - Corregir el typo de ID: hoy busca `document.getElementById('mixes-container')` (`library-render.js:3594`), pero el ID real en `templates/index.html:605` es **`smart-mixes-container`**. Sin esto, al abrir un artista desde el reproductor estando en el inicio de Música, las tarjetas de Smart Mixes quedan encima del Artist Hero.
   - Asegurar que `#mobile-header` sea visible y actualice `#lib-title-mobile` al nombre del artista (y que al pulsar "Volver a la biblioteca" restaure el título).
   - Cambiar `window.scrollTo({ top: 0, behavior: 'smooth' })` (`library-render.js:3765`) por `document.getElementById('main-scroll').scrollTop = 0`.

---

## 4. Qué se puede mejorar en el APK móvil y la experiencia Android

### A. Botón "Atrás" de Android incompleto (`KrakenTV/.../MainActivity.kt:475-525`)
El script de `KEYCODE_BACK` en `MainActivity.kt` solo intercepta `hero-info-modal`, `video-info-inline-host`, `main-sidebar`, dropdowns de categoría/género, `currentPath` y `currentView`.
- **Faltan:** `#fullscreen-player` (reproductor ampliado), `#queue-panel`, `#collection-modal`, `#krk-trailer-modal`, `#krk-video-roulette-modal`, `#story-card-modal`, `#share-modal`, `#kraken-menu-overlay` y `#krk-video-synapse-modal`.
- **Efecto actual:** si el usuario tiene el reproductor ampliado abierto y presiona el gesto/botón "Atrás" de Android, el WebView no cierra el reproductor y puede salirse de la app.

### B. Refresco de progreso al volver de ExoPlayer (`MainActivity.kt:45-52`)
- En `playerLauncher`:
  ```kotlin
  "if (typeof cargarLib === 'function' && window.currentLibrary === 'video' && !window.currentPath) { renderLib(); }"
  ```
- Si el usuario reproduce un episodio **desde dentro de una serie** (`window.currentPath` no está vacío), al cerrar ExoPlayer no se refresca ni el progreso ni el botón "Continuar T1:E2" de esa serie. Además, llama `renderLib()` sin pedir `/api/progress/series` ni limpiar `clearHeroCache()`.

### C. Notificación multimedia y `MediaSession` (`KrakenAudioForegroundService.kt`)
- **Sin carátula:** `updateAudioPlaybackState(isPlaying, title, artist)` no pasa la URL de la portada, por lo que la notificación y pantalla de bloqueo no muestran artwork (`METADATA_KEY_ALBUM_ART` / `setLargeIcon`).
- **Sin barra de progreso en Android 13+:** usa `PlaybackState.PLAYBACK_POSITION_UNKNOWN` y no recibe duración/posición actual.
- **Icono genérico:** usa `android.R.drawable.ic_media_play` como `setSmallIcon` en lugar de un ícono vectorial monocromático de Kraken.
- **Cierre limpio:** cuando el usuario cierra el reproductor web (`cerrarPlayer()`), el servicio en primer plano no recibe `ACTION_STOP`, dejando la notificación activa hasta cerrar la app.

### D. Preparación para Android 15+ (`targetSdk 35` / Edge-to-Edge) y WebView
- `KrakenTV/app/build.gradle.kts` compila con `compileSdk = 37` y `targetSdk = 34`. Al subir a `targetSdk = 35+`, Android impondrá *edge-to-edge* y la barra superior `fixed top-0 h-10` quedará debajo de la cámara/hora del sistema si no se aplican `WindowInsets` nativos en `MainActivity.kt` o `padding-top: env(safe-area-inset-top)` en CSS.
- En `MainActivity.kt:136`, `useWideViewPort = true` + `loadWithOverviewMode = true` amplifica cualquier desbordamiento horizontal del DOM. Conviene blindar `html, body { max-width: 100vw; overflow-x: hidden; }` en `kraken.css` y evaluar `loadWithOverviewMode = false`.
- En `LoginActivity.kt:187`, el QR de vinculación depende del servicio externo `https://api.qrserver.com/v1/create-qr-code/...`, lo cual falla en redes locales sin salida a internet; puede generarse localmente (o servirse desde Flask).

### E. Caché de assets y consistencia de versiones en WebView (`templates/index.html`)
- `templates/index.html` mezcla query strings `?v=5.0.2.7`, `?v=5.0.2.20`, `?v=5.0.2.35` y `?v=5.0.2.44`. Como el WebView usa `WebSettings.LOAD_DEFAULT`, al actualizar archivos como `auth.js` (`?v=5.0.2.35`) o `tv-lite.js` (`?v=5.0.2.35`), el APK móvil puede seguir ejecutando una copia vieja cacheada hasta borrar datos de la app. Unificar todos los `?v=` con una variable única inyectada desde Flask evita desincronizaciones.

### F. Mejoras rápidas de UX en móvil
- En la vista **Artist Hero** (`renderArtistPage`), agregar botón directo de **Radio del Artista** (`crearRadioArtista`) junto al botón de Play, ya que hoy solo existe en el menú de tarjetas/filas.
- En `verArtista()`, si el usuario abre un artista desde el reproductor en modo offline o red lenta, la espera de 5s del `fetch('/api/artist/...')` muestra solo un spinner antes de dibujar las canciones locales; se puede renderizar primero el hero + discografía local de inmediato e hidratar bio/foto/similares en segundo plano.
