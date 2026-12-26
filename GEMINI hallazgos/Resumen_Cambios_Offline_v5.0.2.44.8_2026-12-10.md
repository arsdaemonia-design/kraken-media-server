# Resumen de Reparación Offline y Reproducción — Kraken Media Server (`v5.0.2.44.8`)

- **Fecha:** 2026-12-10
- **Proyecto:** Kraken Media Server (Android `KrakenMobile.apk` + Web/PWA + Servidor macOS)
- **Versión anterior:** `5.0.2.44.7`
- **Versión actual:** `5.0.2.44.8`
- **Alcance:** 8 archivos modificados (~100–120 líneas quirúrgicas en total)

---

## 1. Problema reportado

Al guardar canciones/playlists en modo Offline (por ejemplo la playlist `2.0❤️` con 77 canciones en `KrakenMobile.apk`) e intentar reproducirlas:

1. En **modo Offline**, el reproductor fallaba y saltaba las canciones consecutivamente (`"No se pudo reproducir ..., saltando..."`).
2. Al **salir del modo Offline y volver a Online**, esas mismas canciones seguían sin reproducirse ni en Offline ni en Online, quedando completamente inutilizables hasta limpiar datos o reinstalar.

---

## 2. Diagnóstico técnico (causas raíz)

El fallo no provenía de un único punto, sino de la combinación de cuatro comportamientos que se retroalimentaban:

1. **Secuestro del tráfico en modo Online (`MainActivity.kt`):**
   Aunque el usuario desactivara el modo Offline, `interceptOfflineRequest` seguía interceptando las peticiones a `/descargas/` y devolviendo el archivo guardado en el almacenamiento local del teléfono. Si ese archivo estaba corrupto o mal servido, la canción nunca llegaba al servidor en línea y fallaba también en Online.

2. **Manejo incorrecto de rangos HTTP y validación incompleta al descargar (`KrakenOfflineManager.kt`):**
   - El motor multimedia de Chromium/WebView solicita rangos sufijo (`Range: bytes=-N`) para leer metadatos o índices al final del archivo de audio. `buildWebResourceResponse` interpretaba el inicio vacío como `0`, devolviendo un rango inválido en lugar de los últimos `N` bytes (o un `416 Range Not Satisfiable`), lo que provocaba errores de decodificación.
   - El posicionamiento del stream usaba un bucle con `fis.skip(...)` en vez de posicionamiento exacto por canal (`fis.channel.position(start)`).
   - `downloadToFile` renombraba el archivo temporal `.tmp` al destino final sin validar primero con `isExistingMediaFileValid` ni verificar que el tamaño fuera mayor a `0`, permitiendo que respuestas truncadas o HTML/JSON quedaran registradas como audio válido en disco.

3. **Doble salto del Service Worker en Android nativo (`sw.js`):**
   - Aun cuando la app Android usaba almacenamiento nativo (`nativeOffline`), el Service Worker seguía interceptando `/descargas/` y `/caratula/`, agregando un salto innecesario y pudiendo devolver respuestas `504` espurias.
   - En modo PWA, `buildRangeResponse` tampoco contemplaba correctamente los rangos sufijo (`bytes=-N`) ni devolvía `416` en rangos fuera de límite.

4. **Descargas en paralelo sin control y caché PWA permisiva (`assets/offline.js`):**
   - En Android nativo, `batchDownloadTracks` lanzaba descargas concurrentes que podían saturar el bridge y el disco durante lotes grandes (77+ canciones).
   - En modo PWA, `fetchWithAbortTimeout` no adjuntaba los headers de autenticación offline (`_getOfflineAuthHeaders()`) y `cacheTrackRobust` no validaba estrictamente `Content-Type`, tamaño mínimo (`>= 4096` bytes) ni consistencia contra `Content-Length`.

---

## 3. Detalle de cambios aplicados (`v5.0.2.44.8`)

### 3.1. Android nativo (`KrakenTV`)

#### `KrakenTV/app/src/main/java/com/kraken/tv/MainActivity.kt` (~2 líneas)
- En `interceptOfflineRequest`, se agregó la regla:
  ```kotlin
  if (!offlineOnly && reqUrl.contains("_retry=1")) return null
  ```
- **Efecto:** cuando estás en modo Online y el reproductor detecta un fallo y reintenta con `_retry=1`, el WebView deja pasar la petición directamente al servidor remoto en lugar de insistir con una copia local dañada.

#### `KrakenTV/app/src/main/java/com/kraken/tv/KrakenOfflineManager.kt` (~25 líneas)
- **`buildWebResourceResponse`:**
  - Soporte completo para rangos sufijo `bytes=-N` (calculando `start = (totalLen - suffixLen).coerceAtLeast(0L)` y `end = totalLen - 1L`).
  - Respuesta HTTP `416 Range Not Satisfiable` con encabezado `Content-Range: bytes */$totalLen` cuando el rango solicitado es inválido o `totalLen <= 0`.
  - Reemplazo del bucle `fis.skip(...)` por posicionamiento directo exacto mediante `fis.channel.position(start)`.
- **`downloadToFile`, `downloadByUrls` y `downloadCoverQuiet`:**
  - `downloadToFile` ahora recibe `ext: String = ""` e `isThumb: Boolean = false`.
  - Antes de renombrar el archivo `.tmp` a su ruta definitiva, se valida que:
    1. `tmp.length() > 0L`
    2. Si el servidor envió `Content-Length`, `tmp.length() >= expectedLen`
    3. Si es archivo multimedia (`!isThumb`), pase `isExistingMediaFileValid(tmp, ext)` (tamaño mínimo de 4096 bytes para audio y descarte de cabeceras HTML/JSON).
  - Si falla cualquier comprobación, el `.tmp` se borra y la descarga retorna `false` sin contaminar el índice offline.

---

### 3.2. Service Worker y motor Offline Web/PWA

#### `sw.js` (~25 líneas)
- Versión actualizada a **`5.0.2.44.8`**.
- Bypass directo en `/descargas/` y `/caratula/` cuando `nativeOffline` está activo, evitando doble interceptación y errores `504` sobre archivos manejados por Android.
- Soporte de rangos sufijo `bytes=-N` y respuesta `416` en `buildRangeResponse` para reproducción estable en navegadores y PWA.

#### `assets/offline.js` (~25 líneas)
- **`fetchWithAbortTimeout`:** ahora incluye `_getOfflineAuthHeaders()` para asegurar que las descargas autenticadas no reciban páginas de login o errores JSON.
- **`cacheTrackRobust` (PWA):** validación estricta de `Content-Type`, tamaño mínimo del blob (`>= 4096` bytes) y verificación contra `Content-Length` antes de guardar en Cache Storage.
- **`batchDownloadTracks` (Android nativo):** se cambió a descarga secuencial (`maxConcurrency = 1`) con una pausa breve de `20 ms` entre pistas para evitar saturación en lotes grandes.

---

### 3.3. Reproductor de audio y diagnóstico

#### `assets/js/audio-player.js` (~17 líneas)
- En `playTrack`: durante el reintento silencioso (`isSilentRetry`) cuando el usuario **no** está en modo Offline, se añade `_retry=1` a `targetSrc` para forzar el bypass de copias locales corruptas en Android.
- En `_handleAudioPlaybackFailure`: se añadió el parámetro `errInfo` para registrar en consola `[AUDIO_ERROR]` (título, ruta, estado offline, código y mensaje) y mostrar el código de error real en el toast (por ejemplo `[E3]` o `[E4]`).
- En `playPromise.catch`: se pasa el objeto de error `e` al manejador de fallos.

#### `assets/js/library-render.js` (1 línea)
- Al capturar el evento `error` del elemento `<audio>`, se pasa `el.error` como cuarto argumento a `window._handleAudioPlaybackFailure(seq, cur, retry, el.error)`.

---

### 3.4. Versionado del servidor y plantilla

#### `templates/index.html` (3 líneas)
- Actualización de las 3 referencias de versión de `5.0.2.44.7` a `5.0.2.44.8`.

#### `services/offline_template.py` (1 línea)
- `OFFLINE_VERSION = "5.0.2.44.8"`.

---

## 4. Verificación realizada

- **`services/offline_template.py`:** verificado con `python3 -m py_compile services/offline_template.py` — **sin errores**.
- **JavaScript (`sw.js`, `assets/offline.js`, `assets/js/audio-player.js`, `assets/js/library-render.js`):** revisados directamente en edición; `node` no se encuentra instalado en el PATH de esta Mac para ejecutar `node --check`.
- **Kotlin (`MainActivity.kt`, `KrakenOfflineManager.kt`):** se compilan y validan al generar el APK con Gradle mediante `generar_apk_android.command`.
- **Nota sobre `git diff --stat`:** el repositorio ya tenía cambios previos sin commit y mezclas de saltos de línea (CRLF/LF) en varios archivos JS/HTML; los cambios propios de esta reparación fueron únicamente las ~100–120 líneas detalladas arriba.

---

## 5. Pasos para compilar, instalar y probar

1. **Recompilar el APK de Android:**
   Ejecuta `generar_apk_android.command` en la raíz del proyecto para compilar `KrakenMobile.apk` con los cambios de `MainActivity.kt` y `KrakenOfflineManager.kt`, e instálalo en tu teléfono.
2. **Reiniciar el servidor en tu Mac:**
   Reinicia Kraken Media Server para que sirva la nueva versión de `sw.js`, `offline.js`, `audio-player.js`, `library-render.js` e `index.html`.
3. **Verificar la versión en pantalla:**
   Abre la app y confirma en la vista Offline que aparezca **`OFFLINE V5.0.2.44.8`**.
4. **Limpiar archivos corruptos previos (una sola vez):**
   Toca **Limpiar Offline** para eliminar los archivos que se descargaron dañados con versiones anteriores.
5. **Prueba completa:**
   - Vuelve a descargar tu playlist (ej. `2.0❤️`).
   - Activa modo Offline y reproduce varias canciones (incluyendo saltos y barra de progreso/seek).
   - Desactiva modo Offline (vuelve a Online) y verifica que las canciones reproduzcan sin bloqueos.

---

## 6. Guía rápida de códigos de diagnóstico en el reproductor

Si alguna pista vuelve a fallar, el aviso mostrará un código entre corchetes que indica exactamente dónde ocurrió el problema:

| Código | Significado (`MediaError`) | Qué revisar |
| :--- | :--- | :--- |
| `[E1]` | `MEDIA_ERR_ABORTED` | Reproducción cancelada por el usuario o cambio rápido de pista. |
| `[E2]` | `MEDIA_ERR_NETWORK` | Error de red, servidor caído, token expirado o respuesta 4xx/5xx. |
| `[E3]` | `MEDIA_ERR_DECODE` | Archivo corrupto, truncado o rango HTTP mal servido al decodificar. |
| `[E4]` | `MEDIA_ERR_SRC_NOT_SUPPORTED` | Formato no soportado, respuesta HTML/JSON en lugar de audio o URL 404. |
