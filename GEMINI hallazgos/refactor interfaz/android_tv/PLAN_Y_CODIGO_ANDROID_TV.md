# Propuesta de Pulido Visual — Android TV (`KrakenTV`)

`KrakenTV` ya está muy bien implementado en Kotlin nativo (`NativeTvHomeView.kt`, `SeriesDetailActivity.kt`, `PlayerActivity.kt`). **No se recomienda reescribirlo ni migrarlo a Moonfin/Flutter.**

Este documento detalla mejoras puntuales de alto impacto visual para alinearlo con el estilo **Prime Video / Moonfin** y con el nuevo `KrakenRoku`, respetando la regla principal de **mostrar siempre carátulas completas**.

---

## 1. Carátulas Completas 2:3 sin Recortes (`NativeTvHomeView.kt`)

Actualmente, varias tarjetas de póster en `NativeTvHomeView.kt` usan `ImageView.ScaleType.CENTER_CROP` (líneas ~1320, 2231, 2271, 2540, 2742, 3071, 3279, 3418, 3520, 3612), lo que recorta bordes o títulos cuando el arte tiene proporciones ligeramente distintas a 2:3.

### Cambio propuesto
- Integrar `TvDesignTokens.kt` (incluido en esta carpeta).
- En las tarjetas de películas, series y *Seguir viendo*, reemplazar el `ImageView` con `CENTER_CROP` por `TvDesignTokens.createFullPosterContainer(activity, widthDp = 148, progressPercent = pct)` que usa `ScaleType.FIT_CENTER` dentro de un contenedor 2:3 con fondo `#0F172A` y esquinas redondeadas.
- Dejar `ScaleType.CENTER_CROP` **únicamente** para los backdrops panorámicos 16:9 (Hero y detalle).

---

## 2. Hero Cinematográfico Más Limpio (Estilo Prime Video)

En el encabezado Hero de `NativeTvHomeView.kt`:
- **Degradado doble**: combinar degradado izquierdo (`#FF05070B` -> `#CC05070B` -> `#0005070B`) + degradado inferior (`#0005070B` -> `#FF05070B`) para que el backdrop brille a la derecha y el texto a la izquierda tenga contraste perfecto.
- **Jerarquía de botones**:
  - Botón principal **Reproducir** en blanco sólido (`#FFFFFF`) con texto oscuro (`#05070B`) — al igual que Prime Video y el nuevo `MainScene.xml` de Roku — para que destaque inmediatamente sobre cualquier backdrop.
  - Botones secundarios (**+ Por ver**, **Detalles**) en estilo frost translúcido (`#CC1E293B` con borde `#33FFFFFF`).
- **Foco con animación suave**: al enfocar una tarjeta de película/serie, escalar a `1.06f` con `animate().scaleX(1.06f).scaleY(1.06f).setDuration(140)` y aplicar `TvDesignTokens.makePosterBorderDrawable(ctx, focused = true)`.

---

## 3. Barra de Progreso en "Seguir viendo"

En la tira horizontal de *Seguir viendo*:
- Mostrar la carátula completa 2:3 (sin recortar) con la barra de progreso esmeralda (`#10B981`) en la parte inferior del póster (ya implementada dentro de `TvDesignTokens.createFullPosterContainer`).
- Mostrar debajo solo 2 líneas limpias:
  1. Título (o `S01E04 · Título`) en `#F8FAFC`.
  2. Tiempo restante (`Quedan 34 min`) en `#94A3B8`.

---

## 4. Paridad con Roku: Selector Rápido de Idioma Pre-Reproducción

En los diálogos de detalle de película (`NativeTvHomeView.kt`) y en `SeriesDetailActivity.kt`:
- Agregar un botón compacto de **Audio** junto a *Reproducir* y *+ Por ver* (igual que en `MovieDetailView.xml` de Roku) que permita elegir la pista de idioma antes de abrir `PlayerActivity`, pasando el índice elegido en el `Intent` (`EXTRA_AUDIO_TRACK_INDEX`).

---

## Checklist para Antigravity (Android TV)

- [ ] Copiar `TvDesignTokens.kt` a `KrakenTV/app/src/main/java/com/kraken/tv/`.
- [ ] Cambiar `ScaleType.CENTER_CROP` -> `ScaleType.FIT_CENTER` (con contenedor 2:3 `#0F172A`) en todas las tarjetas de carátula de `NativeTvHomeView.kt` y `SeriesDetailActivity.kt` (mantener `CENTER_CROP` solo en backdrops 16:9).
- [ ] Actualizar botón principal del Hero a alto contraste (`#FFFFFF` / texto `#05070B`) y bordes de foco con `makePosterBorderDrawable`.
- [ ] Compilar APK con `./generar_apk_android.command` y verificar en TV/emulador que ninguna carátula se recorta.
