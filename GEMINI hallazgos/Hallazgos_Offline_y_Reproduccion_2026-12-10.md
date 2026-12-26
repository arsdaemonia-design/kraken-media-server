# Hallazgos: Fallas de Modo Offline, Reproducción de Audio y Waitress

**Fecha:** 2026-12-10  
**Proyecto:** Kraken Media Server (`v5.0.2` / `Offline v5.0.2.38+`)  
**Alcance:** Revisión en solo lectura de `assets/offline.js`, `sw.js`, `assets/js/audio-player.js`, `assets/js/library-render.js`, `KrakenTV/app/src/main/java/com/kraken/tv/KrakenOfflineManager.kt`, `MainActivity.kt` y `routes/api.py`.

---

## 1. Crash silencioso en `assets/offline.js` que rompe el modo Offline en Android

- **Ubicación:** `assets/offline.js` (L144–146 vs L256 y L260)
- **Código actual:**
  ```js
  function applyOfflineModeToSw() {
      const enabled = isOfflineModeEnabled();
      const nativeOffline = hasNativeOfflineBridge();
      const br = getNativeOfflineBridge();
  ```
- **Problema:** `hasNativeOfflineBridge()` y `getNativeOfflineBridge()` **no existen**; en el archivo fueron definidas como `_isNativeAndroidOffline()` (L260) y `_getNativeOfflineBridge()` (L256).
- **Impacto:**
  - Lanza `ReferenceError: hasNativeOfflineBridge is not defined` en el arranque (`initOfflineBootstrap`, L66), al reanudar la app (`recoverOnResume`, L36) y al alternar el switch Offline (`setOfflineMode`, L102).
  - En `initOfflineBootstrap()`, el `try/catch` captura el error y **aborta antes de ejecutar `initOfflineDb()`, `refreshOfflineList()`, `hookOfflineRender()` y `attachOfflineAudioLoader()`**.
  - El Service Worker (`sw.js`) nunca recibe `nativeOffline: true` ni el bridge de Android recibe `setOfflineMode(enabled)`. En modo Offline en Android, si una pista está guardada en disco nativo (`KrakenOfflineManager`) y no en Cache API del SW, `sw.js` (`serveMediaRequest`, L170) responde **`504 Offline mode`** antes de que la petición llegue a `shouldInterceptRequest()` de Android, bloqueando toda la playlist.
- **Solución propuesta:**
  - Reemplazar `hasNativeOfflineBridge()` por `_isNativeAndroidOffline()` y `getNativeOfflineBridge()` por `_getNativeOfflineBridge()` en `applyOfflineModeToSw()`.

---

## 2. Doble manejador de error y condición de carrera en `playTrack()` (saltos en Mac local y doble toast)

- **Ubicación:**
  - `assets/js/audio-player.js` (L1079–1086 y L1124–1132)
  - `assets/js/library-render.js` (L388–403)
- **Problema:**
  1. En `audio-player.js:1079–1086`, se asigna `nextAudio.src = targetSrc; nextAudio.currentTime = 0;` **antes** de incrementar `window._playTrackSeq`. Además, asignar `currentTime = 0` inmediatamente tras cambiar `src` (cuando el elemento aún está en `HAVE_NOTHING`) o durante la limpieza de `currAudio` (`removeAttribute('src'); load()`) puede disparar un evento `error` transitorio incluso en Mac local.
  2. Cuando falla una carga, **dos handlers compiten para la misma pista**:
     - `library-render.js:388` (`error` listener): muestra `⚠️ Error cargando "<título>", saltando…`, incrementa `window._consecutivePlayErrors` (+1) y programa `playNext()` a los 350 ms.
     - `audio-player.js:1124` (`playPromise.catch`): **no verifica `window._lastAudioErrorSeq === myPlaySeq`**, muestra `⚠️ No se pudo reproducir "<título>", saltando…`, vuelve a incrementar `window._consecutivePlayErrors` (+1) y programa un **segundo** `playNext()` a los 350 ms.
  3. `window._consecutivePlayErrors` solo se resetea a `0` dentro de `playPromise.then()` (L1090). Como cada error suma **+2**, tras solo 2 canciones fallidas el contador supera `3` y el reproductor deja de recuperarse automáticamente hasta que otra canción logra reproducirse bien.
- **Solución propuesta:**
  - Incrementar `window._playTrackSeq` **antes** de modificar `nextAudio.src`, y evitar asignar `nextAudio.currentTime = 0` inmediatamente antes de que haya metadata (al cambiar `src`, el navegador ya arranca en `0`).
  - En `audio-player.js` (`playPromise.catch`), comprobar `if (window._lastAudioErrorSeq === myPlaySeq) return;` para no duplicar toasts, contadores ni saltos `playNext()`.
  - Resetear `window._consecutivePlayErrors = 0` cuando el usuario selecciona manualmente una canción (`playNow` / `jumpToTrack` / `playOfflineTrack`).
  - Antes de saltar una pista por error transitorio en modo Online, hacer un reintento silencioso único (ej. recargando `src` con un parámetro cache-buster o tras 250 ms) antes de rendirse y pasar a la siguiente.

---

## 3. Pistas "fantasma" tras borrar descargas offline (quedan rotas hasta reiniciar)

- **Ubicación:**
  - `assets/offline.js`: `clearOfflineCache()` (L797–821) y `removeTrackRobust()` (L587–602)
  - `sw.js`: `REMOVE_TRACK` (L312–322)
  - `KrakenTV/app/src/main/java/com/kraken/tv/KrakenOfflineManager.kt`: `downloadToFile()` (L207–225) y `extractRelPathFromUrl()` (L74–84)
- **Problemas:**
  1. **`clearOfflineCache()` no limpia el almacenamiento nativo de Android:** borra `caches` e `IndexedDB`, pero nunca llama al bridge nativo para eliminar `getExternalFilesDir("offline")/media/*`, `thumbs/*` e `index.json`. Por eso `MainActivity.interceptOfflineRequest()` sigue sirviendo archivos locales viejos o corruptos aunque la UI diga que no hay descargas.
  2. **`cache.delete(url)` sin `{ ignoreSearch: true }`:** en `removeTrackRobust()` (`assets/offline.js:599`) y `sw.js:317` se elimina la URL exacta, mientras que `serveMediaRequest()` (`sw.js:160`) busca con `{ ignoreSearch: true }`. Si la pista se guardó con `?token=...` (o sin él), `delete()` no borra la entrada y el archivo sigue interceptándose desde el Service Worker.
  3. **Descargas corruptas aceptadas en Android:** `KrakenOfflineManager.downloadToFile()` guarda cualquier HTTP 200 sin validar `Content-Type` (`audio/*` o `application/octet-stream`). Si el servidor devolvió HTML (ej. sesión expirada) o un archivo truncado con `length > 0`, `downloadByUrls()` lo da por válido y lo sirve roto siempre.
  4. **Caracteres `+` en rutas de Android:** `extractRelPathFromUrl()` usa `URLDecoder.decode(tail, "UTF-8")`, que convierte `+` literales en espacio (`' '`), provocando desajuste de `sha1(relPath)` en canciones con `+` en el nombre.
- **Solución propuesta:**
  - Agregar `clearAllOffline()` en `KrakenOfflineManager.kt` + bridge en `MainActivity.kt` e invocarlo desde `clearOfflineCache()`.
  - Usar `{ ignoreSearch: true }` en todos los `mediaCache.delete(url, { ignoreSearch: true })` tanto en `assets/offline.js` como en `sw.js`.
  - Validar `Content-Type` en `KrakenOfflineManager.downloadToFile()` (rechazar `text/html` / `application/json` en descargas de audio) y verificar `Content-Length` cuando esté presente.
  - En `extractRelPathFromUrl()`, usar `android.net.Uri.decode(tail)` en lugar de `URLDecoder.decode` para no corromper el símbolo `+`.

---

## 4. Intercepción pesada de `/descargas/` en `sw.js` (afecta Android WebView y Mac local)

- **Ubicación:** `sw.js` (L131–178, `buildRangeResponse` y `serveMediaRequest`)
- **Problema:**
  - `serveMediaRequest()` intercepta **todas** las peticiones a `/descargas/`, incluso en modo Online en Mac local.
  - Cuando existe en `OFFLINE_MEDIA_CACHE` y llega una cabecera `Range`, `buildRangeResponse()` ejecuta `await cached.arrayBuffer()`, cargando el archivo de audio completo en RAM en cada solicitud `Range`. En Android WebView (o con pistas FLAC/largas) esto genera picos de memoria, cortes y errores de decodificación.
- **Solución propuesta:**
  - Usar `const blob = await cached.blob(); const chunk = blob.slice(start, end + 1);` en lugar de `cached.arrayBuffer()` para evitar copiar el archivo completo en memoria en cada `Range`.
  - En modo Online, cuando la pista **no** está en `OFFLINE_MEDIA_CACHE`, dejar pasar la petición sin modificarla (o no interceptar `/descargas/` innecesariamente si no está cacheada y el modo offline está apagado).

---

## 5. Crash de Waitress en el servidor (`AssertionError: Connection is a "hop-by-hop" header`)

- **Ubicación:** `routes/api.py` (L1125)
- **Código actual:**
  ```python
  resp = Response(_event_stream(), mimetype='text/event-stream')
  resp.headers['Cache-Control'] = 'no-cache, no-transform'
  resp.headers['X-Accel-Buffering'] = 'no'
  resp.headers['Connection'] = 'keep-alive'
  return resp
  ```
- **Problema:** Waitress aplica estrictamente PEP 3333 (WSGI), que prohíbe a la aplicación definir encabezados *hop-by-hop* como `Connection`. Cada conexión al stream SSE dispara `AssertionError` en `waitress/task.py:424`.
- **Solución propuesta:** Eliminar la línea `resp.headers['Connection'] = 'keep-alive'` en `routes/api.py:1125`.

---

## Checklist rápido de parches recomendados

- [ ] `assets/offline.js`: corregir `hasNativeOfflineBridge` / `getNativeOfflineBridge` en `applyOfflineModeToSw()`.
- [ ] `assets/offline.js` + `sw.js`: agregar `{ ignoreSearch: true }` al borrar pistas de `OFFLINE_MEDIA_CACHE`.
- [ ] `assets/offline.js` + `KrakenOfflineManager.kt` + `MainActivity.kt`: agregar borrado nativo en `clearOfflineCache()`, validar `Content-Type` en `downloadToFile()` y cambiar `URLDecoder.decode` por `Uri.decode`.
- [ ] `assets/js/audio-player.js` + `assets/js/library-render.js`: mover incremento de `_playTrackSeq` antes de `nextAudio.src`, deduplicar error entre `error` y `playPromise.catch`, y resetear `_consecutivePlayErrors` en selección manual.
- [ ] `sw.js`: cambiar `cached.arrayBuffer()` por `cached.blob().slice(...)` en `buildRangeResponse()`.
- [ ] `routes/api.py`: eliminar `resp.headers['Connection'] = 'keep-alive'` (L1125).

---

## 6. Verificación de los cambios de la sesión anterior (`v5.0.2.44`)

Revisión directa contra el código fuente actual para validar qué quedó bien implementado y qué quedó roto o pendiente:

### Lo que SÍ quedó bien implementado
- **Cierre de administración para usuarios no-admin:**
  - `assets/js/tag-editor.js` (`abrirEditorMasivo`, `confirmarBorradoMasivo`, `abrirMover`, `borrar`): verifican `isCurrentUserSuperAdmin()` antes de abrir modales o pedir PIN.
  - `assets/js/playlists-batch.js` (`openContextMenu`, `ctxAction`): ocultan las opciones de editar/mover/eliminar y validan `isAdminAct` antes de ejecutarlas.
  - `assets/js/auth.js` (`syncRoleBasedUI`) + `templates/index.html`: ocultan `#batch-btn-edit`, `#batch-btn-delete`, descarga, rescan y duplicados para no-admin.
  - `assets/js/library-render.js`: oculta el botón de editar en tarjetas (`createCard`). *(Nota menor: en `createListRow`, L3392 calcula `editBtn`, aunque no se inserta en el HTML).*
- **Vista de video móvil fija en 2 columnas grandes:**
  - `assets/js/state.js` (`videoZoomLevels` L67–71), `assets/js/video-catalog.js` (`.krk-video-grid` L1775, L2314) y `assets/css/kraken.css` (L313–317 con `repeat(2, minmax(0, 1fr)) !important` debajo de `767px`) están correctamente aplicados.
- **Carátulas oficiales cuadradas en descargas nuevas (`routes/api.py` L2495–2610, L3315–3360):**
  - Prioridad `Spotify -> iTunes (600×600) -> Deezer (1000×1000) -> recorte 1:1 de YouTube`, normalizado a JPEG 500×500 (~30–45 KB), con validación SSRF (`_is_public_http_url_safe`).
  - Incrusta `covr` en `.m4a`, `APIC` en `.mp3` y `Picture` en `.flac`, actualiza `audio_cache`, limpia `_NO_COVER_CACHE` y elimina el `.webp/.jpg` temporal de `yt-dlp`.
  - *Detalle menor:* en canciones de YouTube cuyo título no tiene formato `"Artista - Título"`, `art_q` queda vacío y la búsqueda en iTunes/Deezer se hace solo con el título, lo que puede dar un match menos preciso en títulos genéricos.
- **Reparador de carátulas (`repair_covers` en `routes/api.py:5630` y `tag-editor.js:931`):**
  - Implementado con vista previa, barra de progreso y botón de detener; omite archivos que ya traen carátula incrustada (`_audio_has_embedded_cover`), incluyendo `.m4a` que ya traían miniatura rectangular de YouTube.

### Lo que SÍ quedó roto o pendiente
- **Bug crítico en `assets/offline.js:145–146`:** Aunque `MainActivity.kt`, `KrakenOfflineManager.kt` y `sw.js` (`v5.0.2.44.5`) tienen el candado doble de Modo Offline implementado, `applyOfflineModeToSw()` llama a `hasNativeOfflineBridge()` y `getNativeOfflineBridge()` (funciones inexistentes), provocando el fallo descrito en la **Sección 1**.
- **Pendientes de seguridad de la auditoría anterior:** `/api/system/pick_folder`, `/device/control/link`, rutas POST de `/playlist/*`, `/api/hls/reconnect` y endpoints con comparación directa de PIN Maestro sin *rate-limit* siguen pendientes (ver `Auditoria_Seguridad_y_Modo_Fiesta_YT.md`).

---

## 7. Guía de reparación paso a paso (y el porqué de cada cambio)

### Paso 1 — Arreglar el arranque del Modo Offline en Android (`assets/offline.js`)
- **Qué hacer:** En `applyOfflineModeToSw()` (`assets/offline.js:144–146`), cambiar:
  - `hasNativeOfflineBridge()` → `_isNativeAndroidOffline()`
  - `getNativeOfflineBridge()` → `_getNativeOfflineBridge()`
- **Por qué:** Esas dos funciones nunca fueron definidas con el nombre sin guion bajo. Mientras lancen `ReferenceError`, `initOfflineBootstrap()` se aborta antes de abrir IndexedDB o registrar listeners, y el Service Worker (`sw.js`) cree que `nativeOffline` es `false` y bloquea con `504` incluso las canciones sí descargadas en el teléfono.

### Paso 2 — Evitar el doble salto de canción y el bloqueo progresivo (`assets/js/audio-player.js` y `assets/js/library-render.js`)
- **Qué hacer:**
  1. En `assets/js/audio-player.js`, mover `const myPlaySeq = (window._playTrackSeq = (window._playTrackSeq || 0) + 1);` **antes** de asignar `nextAudio.src = targetSrc`, y quitar `nextAudio.currentTime = 0` inmediato tras cambiar `src`.
  2. Al inicio de `playPromise.catch()` (`audio-player.js:1124`), agregar `if (window._lastAudioErrorSeq === myPlaySeq) return;` antes de sumar a `_consecutivePlayErrors`, mostrar el toast o llamar a `playNext()`.
  3. Resetear `window._consecutivePlayErrors = 0` al inicio de `playNow()`, `jumpToTrack()` y `playOfflineTrack()`.
- **Por qué:** Hoy un solo error dispara dos handlers distintos (`error` en `library-render.js` + `catch()` en `audio-player.js`), duplicando toasts, saltando 2 veces y sumando +2 al límite de 3 errores consecutivos. Además, tocar `currentTime = 0` antes de `loadedmetadata` o durante la limpieza del reproductor previo (`currAudio.load()`) dispara errores falsos en Mac y Android, que desaparecen cuando regresas manualmente a la canción.

### Paso 3 — Eliminar canciones "fantasma" tras borrar descargas (`assets/offline.js`, `sw.js`, `KrakenOfflineManager.kt`, `MainActivity.kt`)
- **Qué hacer:**
  1. En `assets/offline.js:599` y `sw.js:317` (`REMOVE_TRACK`), pasar `{ ignoreSearch: true }` en `mediaCache.delete(url, { ignoreSearch: true })`.
  2. Crear `clearAllOffline(ctx)` en `KrakenOfflineManager.kt` (borrando `media/`, `thumbs/` e `index.json`), exponerlo en `KrakenTvBridge` (`MainActivity.kt`) y llamarlo dentro de `clearOfflineCache()` en `assets/offline.js`.
  3. En `KrakenOfflineManager.downloadToFile()`, validar que el `Content-Type` de la respuesta no sea `text/html` ni `application/json` antes de mover `.tmp` a destino final.
  4. En `KrakenOfflineManager.extractRelPathFromUrl()`, cambiar `URLDecoder.decode(tail, "UTF-8")` por `android.net.Uri.decode(tail)`.
- **Por qué:** Si no se usa `ignoreSearch: true`, las entradas cacheadas con `?token=...` nunca se borran del SW; si `clearOfflineCache()` no borra los archivos en disco de Android, el WebView los sigue interceptando aunque la UI parezca vacía; y si se guarda una respuesta HTML de error como `.mp3`, la pista queda corrupta hasta borrar archivos o reiniciar. `Uri.decode` evita que un `+` en el título se convierta en espacio y rompa el hash SHA-1 del archivo.

### Paso 4 — Reducir consumo de RAM en peticiones `Range` del Service Worker (`sw.js`)
- **Qué hacer:** En `buildRangeResponse()` (`sw.js:131`), reemplazar `await cached.arrayBuffer()` por `const blob = await cached.blob(); const chunk = blob.slice(start, end + 1);` (y si no está en caché ni en modo offline, no interceptar innecesariamente en Mac).
- **Por qué:** Leer el `arrayBuffer()` completo copia todo el archivo de audio en memoria en cada salto o petición `Range` del reproductor, lo que en Android WebView o archivos pesados provoca cortes y errores de decodificación transitorios.

### Paso 5 — Quitar header prohibido por Waitress (`routes/api.py`)
- **Qué hacer:** Eliminar `resp.headers['Connection'] = 'keep-alive'` en `routes/api.py:1125` y subir `OFFLINE_VERSION` en `templates/index.html` y `sw.js` tras aplicar todos los parches para forzar actualización del Service Worker en clientes.
- **Por qué:** PEP 3333 prohíbe a las apps WSGI enviar headers *hop-by-hop* (`Connection`), motivo del `AssertionError` constante en `waitress/task.py:424` visible en tu consola en vivo.
