# Refactor de Interfaz y Reproductor — Kraken TV (Roku + Android TV)

> **IMPORTANTE**: Ningún archivo original del proyecto fue modificado. Todos los archivos en esta carpeta (`GEMINI hallazgos/refactor interfaz/`) son propuestas listas para revisar, validar e integrar con **Antigravity**.

## 1. Decisión Arquitectónica (Por qué NO clonar Moonfin)

- **Android TV (`KrakenTV`)**: Moonfin Core está hecho en Flutter para Jellyfin/Emby/Plex/Silo. `KrakenTV` ya es una app nativa en **Kotlin** muy completa e integrada a la API propia de Kraken (Sinapsis, Cine Mixes, Música/OST, Bóveda +18, Modo Niños, Watchlist, sidebar colapsable, ambient backdrop). Se mantiene su base y solo se aplica pulido visual + garantía de **carátulas completas 2:3**.
- **Roku (`KrakenRoku`)**: Moonfin Roku está hecho en BrighterScript sobre `jellyfin-roku` y acoplado a Jellyfin/Emby/Plex. Refactorizar directamente `KrakenRoku` es mucho más limpio y rápido que reescribir toda la integración con Kraken.

---

## 2. Objetivos del Refactor

1. **Estética moderna tipo Prime Video / Moonfin** con jerarquía tipográfica limpia, degradados cinematográficos y foco claro.
2. **Carátulas completas (2:3) sin recortes ni deformaciones**: todas las películas y series muestran su póster íntegro (`scaleToFit` en Roku, `FIT_CENTER` en contenedor 2:3 en Android TV).
3. **Arreglo definitivo de tipografía en Roku**: reemplazar `LargeBoldSystemFont` / `MediumBoldSystemFont` por fuentes `.ttf` reales en `KrakenRoku/fonts/`.
4. **Arreglo definitivo del reproductor Roku**:
   - Cambio de pista de **audio** funcional (sin resetear a `-1` en fallbacks y sin forzar re-encode completo de video cuando solo cambia el audio).
   - Guardado confiable de **avances (progreso)** en pausa, durante reproducción, al cerrar y al finalizar (`force_finished: true`), con refresco automático de *Seguir viendo* al volver al Home.

---

## 3. Mapa de Archivos Propuestos en esta Carpeta

| Archivo en `refactor interfaz/` | Archivo destino en el repo | Qué resuelve |
| :--- | :--- | :--- |
| `backend/hls_transcoder_audio_patch.md` | `services/hls_transcoder.py` | Evita re-encode de video innecesario al cambiar audio en Roku si el video es compatible (`-c:v copy` + audio AAC). |
| `roku/patches/KrakenPlayerView_audio_y_avances.brs` | `KrakenRoku/components/views/KrakenPlayerView.brs`<br>`KrakenRoku/components/tasks/KrakenApiTask.brs`<br>`KrakenRoku/components/MainScene.brs` | Preserva `audioIdx` en error/fallback y seek; guarda progreso en `paused`, `finished` (`force_finished`) y cierre seguro; recarga *Seguir viendo* al cerrar. |
| `roku/components/items/PosterItem.xml` | `KrakenRoku/components/items/PosterItem.xml` | Póster 2:3 completo (`scaleToFit`), tipografía `.ttf` controlada, barra de progreso inferior y anillo de foco limpio. |
| `roku/components/items/PosterItem.brs` | `KrakenRoku/components/items/PosterItem.brs` | Lógica de foco suave (`1.05x`), cálculo proporcional de barra de progreso y badges discretos. |
| `roku/components/MainScene.xml` | `KrakenRoku/components/MainScene.xml` | Barra superior limpia (libera los `286px` del sidebar fijo), Hero cinematográfico y tipografías `.ttf` reales. |
| `roku/components/views/MovieDetailView.xml` | `KrakenRoku/components/views/MovieDetailView.xml` | Ficha de película con tipografías `.ttf`, carátula completa `scaleToFit` y botón de **Audio** previo a reproducir. |
| `android_tv/TvDesignTokens.kt` | `KrakenTV/app/src/main/java/com/kraken/tv/TvDesignTokens.kt` | Tokens de diseño unificados con Roku, helper `createFullPosterImageView()` (carátulas completas 2:3) y barra de progreso. |
| `android_tv/PLAN_Y_CODIGO_ANDROID_TV.md` | `KrakenTV/app/src/main/java/com/kraken/tv/NativeTvHomeView.kt`<br>`KrakenTV/app/src/main/java/com/kraken/tv/SeriesDetailActivity.kt` | Guía y bloques Kotlin para pulir Hero, tarjetas con carátula completa, foco y selector de audio pre-reproducción. |

---

## 4. Requisito Previo para Roku: Fuentes `.ttf`

Crear la carpeta `KrakenRoku/fonts/` y agregar 3 pesos de **Inter** (o **Roboto** / **Outfit**, licencia OFL):
- `KrakenRoku/fonts/Inter-Regular.ttf`
- `KrakenRoku/fonts/Inter-SemiBold.ttf`
- `KrakenRoku/fonts/Inter-Bold.ttf`

*(Todos los XML propuestos para Roku referencian `pkg:/fonts/Inter-*.ttf`. Si eligen otra familia, solo renombrar el archivo o actualizar el `uri`.)*

---

## 5. Orden Recomendado de Integración para Antigravity

1. **Paso 1 (Backend)**: Revisar y aplicar `backend/hls_transcoder_audio_patch.md` en `services/hls_transcoder.py`. Probar cambio de audio en Roku con una película MKV/MP4 dual audio.
2. **Paso 2 (Roku Reproductor)**: Aplicar los fixes de `roku/patches/KrakenPlayerView_audio_y_avances.brs` en `KrakenPlayerView.brs`, `KrakenApiTask.brs` y `MainScene.brs`. Validar:
   - Cambio de audio persistente incluso tras seek o fallback.
   - Guardado de avance al pausar, salir con Back y terminar película/episodio.
   - Actualización inmediata de la fila *Seguir viendo* al cerrar el reproductor.
3. **Paso 3 (Roku UI)**: Copiar fuentes `.ttf` a `KrakenRoku/fonts/` e integrar `PosterItem.{xml,brs}`, `MovieDetailView.xml` y `MainScene.xml` (ajustando los bindings de navegación superior en `MainScene.brs`).
4. **Paso 4 (Android TV)**: Agregar `TvDesignTokens.kt` y aplicar las mejoras descritas en `android_tv/PLAN_Y_CODIGO_ANDROID_TV.md` sobre `NativeTvHomeView.kt` y `SeriesDetailActivity.kt`.
