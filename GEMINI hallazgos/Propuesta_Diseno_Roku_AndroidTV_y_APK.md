# Kraken Media Server — Hallazgos y Propuesta de Diseño (Roku, Android TV y APK Android)

> **Modo de análisis:** Solo lectura sobre el repositorio actual (`v5.0.2.39`). No se modificó ningún archivo existente del proyecto.  
> **Referencias analizadas:** Interfaz de escritorio/web de Kraken (`templates/index.html`, `assets/css/kraken.css`, `assets/js/hero_series.js`), clientes actuales (`KrakenTV/`, `KrakenRoku/`), API de TV (`routes/tv_api.py`) y patrones de diseño de [Moonfin](https://github.com/Moonfin-Client) ([Moonfin Core](https://github.com/Moonfin-Client/Moonfin-Core), [Moonfin para Roku](https://github.com/Moonfin-Client/Roku), [Moonfin Smart TV](https://github.com/Moonfin-Client/Smart-TV) y [moonfin.io](https://moonfin.io/)).

---

## 1. Diagnóstico Actual: Por qué Escritorio se ve bien y TV todavía no convence

La versión `v5.0.2.39` ya cuenta con un backend muy completo (`routes/tv_api.py` con Watchlist, Sinapsis, Cine Mixes, Modo Niños, backdrops, similares, letras karaoke y música paginada) y ya dio un primer paso hacia la estética oscura OLED con acento esmeralda (`#10B981`). Sin embargo, al comparar la experiencia de escritorio con `KrakenTV` y `KrakenRoku`, hay **5 causas concretas** por las que las apps de TV todavía se sienten rígidas o menos pulidas:

| Aspecto | Escritorio (Mac / Windows) | Android TV (`KrakenTV/`) | Roku (`KrakenRoku/`) | Referencia [Moonfin](https://moonfin.io/) |
| :--- | :--- | :--- | :--- | :--- |
| **Estructura del Home** | Sidebar deslizable + header limpio + hero amplio + estantes/grid | Barra de filtros fija arriba + Hero en caja (`370dp` con borde) + **grid vertical de 5 columnas** | Sidebar fija de `286px` + Hero fijo arriba + **grid rígido de 6×2 abajo** (`y=582`) | **Hero full-bleed** sin bordes + **carruseles horizontales** (estilo *Carousel* / *Modern*) |
| **Identidad y Chrome** | Negro OLED (`#050505`), cristal (`backdrop-blur`), íconos FontAwesome limpios, wordmark metálico `KRAKΞN` | Mezcla íconos vectoriales (`ic_tv_*`) con emojis crudos (`🎬`, `🎵`, `✨`, `📋`, `🔀`, `🎧`); `SeriesDetailActivity` usa otro estilo visual que `NativeTvHomeView` | Fuentes del sistema de Roku (`LargeBoldSystemFont`) y píldoras PNG de ancho fijo (`136×34`, `240×48`) | Iconografía vectorial uniforme, fuentes propias y paneles translúcidos consistentes |
| **Foco y Movimiento** | Hover fluido, preview flotante, skeleton loaders (`.lazy-img`) | Escala simple (`1.05x`–`1.08x`) sobre `GradientDrawable` sin transiciones compartidas; texto plano `"Cargando..."` en lugar de skeletons | Foco funcional, pero cambio de backdrop abrupto y sin expansión de tarjeta enfocada | Crossfade suave de backdrop, tarjetas que revelan metadatos al enfocarse y *skeleton placeholders* |
| **Detalle de Película / Serie** | `hero_series.js` muestra reparto con fotos circulares clicables, tráiler, director, estudio y similares | Película abre un `Dialog` programático y Serie abre `SeriesDetailActivity` (dos estilos distintos); sin fotos de reparto | `MovieDetailView` tiene Frost pills, pero `SeriesDetailView` aún no adopta el mismo lenguaje visual | Vistas de detalle unificadas (*Frost*, *Spotlight*, *Minimalist*) compartidas entre películas y series |
| **Mantenibilidad UI** | HTML + Tailwind + CSS modular | `NativeTvHomeView.kt` tiene **3,785 líneas** construyendo vistas imperativas en código | `MainScene.brs` (**1,859 líneas**) + coordenadas fijas por píxel en XML | Arquitectura modular por componentes y tokens de tema |

---

## 2. Ideas de Diseño a Tomar de Moonfin (adaptadas a la identidad de Kraken)

No se trata de clonar [Moonfin](https://github.com/Moonfin-Client) ni perder el sello de Kraken (negro OLED `#050505`, verde esmeralda `#10B981` / `#34D399`, wordmark `KRAKΞN`, Sinapsis y Bóveda OST Nerd), sino de adoptar los principios que hacen que [Moonfin Core](https://github.com/Moonfin-Client/Moonfin-Core) y [Moonfin Roku](https://github.com/Moonfin-Client/Roku) se perciban como una app de streaming de primer nivel:

1. **Hero Full-Bleed Cinematográfico (sin "caja" ni marco):**
   - Inspirado en la barra destacada (*Featured Media Bar* estilo *Moonfin* / *Aya* de [Moonfin Roku](https://github.com/Moonfin-Client/Roku) y [Moonfin Smart TV](https://github.com/Moonfin-Client/Smart-TV)): el arte horizontal (`backdrop`) ocupa el 100 % del ancho superior y se funde suavemente hacia negro OLED (`#050505`) con doble viñeta (izquierda y abajo).
   - Eliminar el borde neón alrededor del Hero en Android TV y quitar la barra superior fija de filtros del Home; el Home debe respirar.
2. **Navegación Limpia (Top Bar Flotante o Rail Colapsable sin robar espacio):**
   - Inspirado en la navegación *Top* y *Sidebar* de [Moonfin](https://github.com/Moonfin-Client/Moonfin-Core): en el Home, una barra superior translúcida minimalista (`Inicio · Películas · Series · Música · Por ver · Sinapsis · Buscar` + avatar de perfil a la derecha) deja todo el lienzo `16:9` libre para el arte.
   - Si se prefiere sidebar lateral (como en Kraken escritorio), mantenerla **oculta o en rail delgado flotante** que aparezca solo al presionar izquierda, nunca robando `286px` fijos como hoy ocurre en Roku.
3. **Home Basado en Carruseles Horizontales ("Rows") en lugar de un Muro de Pósters:**
   - Inspirado en los *Carousel Home Rows* de [Moonfin Smart TV](https://github.com/Moonfin-Client/Smart-TV) y [Moonfin Roku](https://github.com/Moonfin-Client/Roku):
     - **Fila 1:** `Seguir viendo` (tarjetas `16:9` con barra de progreso esmeralda y tiempo restante).
     - **Fila 2:** `Recién agregados` (pósters `2:3` limpios, sin saturar texto debajo).
     - **Fila 3:** `Cine Mixes` y `Sagas / Colecciones`.
     - **Fila 4:** `Por ver` (Watchlist sincronizada).
     - **Fila 5+:** Filas por género favorito o `OST Nerd / Mi Música`.
   - Dejar el **Grid vertical completo + filtros** (Género, País, Orden, Modo Maratón) para cuando el usuario entra a la pestaña `Películas` o `Series`, tal como hace el escritorio.
4. **Panel Contextual Dinámico al Enfocar (Efecto "Spotlight / Carousel"):**
   - Al moverse por la fila activa con el control remoto, el fondo (`backdrop`) hace un *crossfade* suave (`250–350 ms`) al título enfocado y muestra título, año, calificación TMDB (`★`), resolución (`4K / 1080p`), duración y 2 líneas de sinopsis sin tener que abrir cada ficha.
5. **Unificación de Iconografía y Sistema de Tokens (Cero Emojis en la UI):**
   - Reemplazar todos los emojis de interfaz (`🎬`, `🎵`, `📋`, `🔀`, `🎧`, `✨`) en `KrakenTV` por los íconos vectoriales limpios que ya existen (o un set monocromático consistente con FontAwesome de escritorio).
   - Definir un archivo central de tokens (`KrakenTheme` en Android / `theme.brs` en Roku) con 2 o 3 presets seleccionables inspirados en el sistema de temas de [moonfin.io](https://moonfin.io/):
     - **Kraken OLED** (negro puro `#050505` + esmeralda `#10B981`, igual al escritorio).
     - **Kraken Glass / Frost** (superficies traslúcidas `#0B1220CC` con borde blanco sutil `15%` y brillo esmeralda).
     - **Noche Profunda** (contraste ultra bajo para cuarto oscuro).
6. **Pantallas de Detalle Estilo "Frost" + Reparto Visual:**
   - Unificar `MovieDetail` y `SeriesDetail` bajo el mismo diseño: backdrop superior amplio, póster flotante a la izquierda, título grande, píldoras Frost de metadatos (`★ 8.4`, `2024`, `4K`, `2h 14m`), botones principales (`▶ Reproducir / Reanudar`, `+ Por ver`, `Tráiler`), panel Frost de sinopsis, **carrusel circular de reparto** (reutilizando los datos de TMDB que ya usa `hero_series.js` en escritorio) y fila de **Títulos similares**.
7. **Pantalla de Inicio de Sesión + Selector "¿Quién está viendo?":**
   - Sustituir el formulario vertical gris de `activity_login.xml` por la experiencia del escritorio (`index.html`): logo `KRAKΞN` arriba, tarjetas visuales de perfiles al centro y panel de **QR Login** a la derecha con código de 6 caracteres.

### Boceto visual propuesto para Home (Android TV y Roku)

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ [KRAKΞN]   Inicio   Películas   Series   Música   Por ver   Sinapsis  🔍 👤 │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│   PELÍCULA DESTACADA                        (Backdrop Full-Bleed 16:9      │
│   BLADE RUNNER 2049                          con degradado OLED suave)     │
│   [★ 8.0]  [2017]  [4K]  [2h 44m]                                          │
│   Ciencia ficción · Misterio · Neo-noir                                    │
│   Un nuevo blade runner descubre un secreto enterrado hace mucho...        │
│                                                                            │
│   [ ▶ Reproducir ]   [ ⓘ Más info ]   [ + Por ver ]                        │
├────────────────────────────────────────────────────────────────────────────┤
│ Seguir viendo                                                              │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐           │
│ │  16:9 Thumb │ │  16:9 Thumb │ │  16:9 Thumb │ │  16:9 Thumb │  →        │
│ │ ██████░░░░  │ │ ████░░░░░░  │ │ ████████░░  │ │ ██░░░░░░░░  │           │
│ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘           │
│                                                                            │
│ Recién agregados                                                           │
│ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐         │
│ │ Poster │ │ Poster │ │ Poster │ │ Poster │ │ Poster │ │ Poster │  →      │
│ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘         │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Plan Específico para Android TV (`KrakenTV/`)

### Qué mantener (ya funciona bien)
- **Motor de reproducción nativo Media3 / ExoPlayer (`PlayerActivity.kt`):** Excelente decisión (es exactamente el mismo motor `media3 / ExoPlayer` que recomienda [Moonfin Core](https://moonfin.io/) para Android y Android TV).
- **Cliente HTTP y API (`KrakenApi.kt`, `SessionStore.kt`, `TvRadarManager.kt`):** Ya soporta paginación, HLS, audio tracks, subtítulos, Watchlist, Sinapsis, Modo Niños y Radar remoto.

### Qué cambiar en la capa visual
1. **Modularizar `NativeTvHomeView.kt` (3,785 líneas) — Idealmente migrando las pantallas UI a Jetpack Compose para TV (`androidx.tv:tv-material`):**
   - **Opción A (Recomendada a mediano plazo — Jetpack Compose for TV):** Permite construir el Hero full-bleed, carruseles (`TvLazyRow` / `LazyColumn`), animaciones de foco con elevación y halo esmeralda, *skeleton shimmer* y tarjetas Frost con una fracción del código actual y con una calidad visual mucho más cercana a [Moonfin Core](https://github.com/Moonfin-Client/Moonfin-Core) y Google TV. Se integra progresivamente dentro del mismo proyecto Kotlin existente sin reescribir `KrakenApi.kt` ni `PlayerActivity.kt`.
   - **Opción B (Evolución rápida sobre Android Views actuales):** Separar `NativeTvHomeView.kt` en módulos (`TvTopNavBar`, `TvHeroBanner`, `TvHomeRowsAdapter`, `TvLibraryGridView`, `TvDetailOverlay`), reemplazar el grid único del Home por filas horizontales (`RecyclerView` anidados con `RecycledViewPool` compartido), eliminar emojis del chrome, cargar una tipografía moderna (`Plus Jakarta Sans` o `Inter` en `res/font/`) y unificar `SeriesDetailActivity` con el diseño Frost de películas.
2. **Mejoras rápidas de alto impacto visual (independientes de A o B):**
   - **Tipografía propia** (`Inter` / `Outfit`) en lugar de Roboto por defecto.
   - **Limpieza de tarjetas:** Mostrar póster limpio con esquinas de `12dp`, halo de foco esmeralda sutil (`2dp` + sombra suave), insignia discreta solo cuando aporta valor (progreso o `4K` / `★`), y texto debajo únicamente en el elemento enfocado o con máximo 1 línea limpia.
   - **Skeleton loaders** en lugar de `statusBanner` de texto al cargar catálogo/música.
   - **Endpoint ligero de reparto para TV:** Exponer `cast` con URLs de foto (o usar `/api/tmdb/details`) para mostrar avatares circulares del reparto en `MovieDetail` y `SeriesDetail`, igual que en escritorio (`hero_series.js`).
   - **Rediseño de `LoginActivity`:** Pantalla oscura con QR grande a la derecha + selector de perfiles a la izquierda, reservando el login manual como botón secundario.

---

## 4. Plan Específico para Roku (`KrakenRoku/`)

Roku tiene restricciones claras de hardware y de SceneGraph (no tiene blur en tiempo real y la memoria de texturas es limitada), pero [Moonfin para Roku](https://github.com/Moonfin-Client/Roku) demuestra que se puede lograr una interfaz moderna respetando esos límites:

1. **Cambiar de Layout Rígido (Sidebar fija + Grid 6×2) a Top Bar + `RowList`:**
   - Reemplazar la barra lateral fija de `286px` en `MainScene.xml` por una **barra superior flotante minimalista** (estilo *Tabline/Top* de [Moonfin Roku](https://github.com/Moonfin-Client/Roku)) o un menú lateral ocultable con el botón `←` / `*`. Esto devuelve casi `300px` horizontales al Hero y a los pósters.
   - En `Inicio`, sustituir `MarkupGrid` fijo en `y=582` por un **`RowList` vertical de filas horizontales** (`Seguir viendo`, `Recién agregados`, `Cine Mixes`, `Por ver`, `Series`, `Películas`), haciendo que al bajar el foco el Hero se colapse suavemente con `Animation` (`Vector2DFieldInterpolator`).
   - Mantener `MarkupGrid` únicamente dentro de las secciones de exploración (`Películas`, `Series`, `Música`) cuando el usuario quiere filtrar todo el catálogo.
2. **Fuentes Personalizadas y Gráficos 9-Patch (`*.9.png`):**
   - Bundlear una fuente limpia en `KrakenRoku/fonts/` (p. ej. `Inter-Bold.ttf` y `Inter-Regular.ttf`) y sustituir `font:LargeBoldSystemFont` / `SmallSystemFont`. Solo este cambio transforma drásticamente la apariencia en pantalla grande.
   - Actualizar `generate_assets.py` para generar **9-patch PNGs** (`.9.png`) para píldoras Frost, botones y paneles, evitando tamaños rígidos (`136x34`, `240x48`) que recortan textos o dejan espacios vacíos.
3. **Crossfade Suave de Backdrop (Doble `Poster` A/B):**
   - En lugar de cambiar `heroBackdrop.uri` de golpe (lo cual produce parpadeo negro mientras carga la imagen), usar dos nodos `<Poster>` superpuestos (`backdropA` y `backdropB`) e interpolar `opacity` de `0 → 1` cuando `loadStatus = "ready"`.
4. **Unificar `SeriesDetailView.xml` con `MovieDetailView.xml`:**
   - Llevar las píldoras Frost codificadas por color, el panel translúcido de sinopsis y los botones con ícono de `MovieDetailView.xml` hacia `SeriesDetailView.xml`, y mejorar `EpisodeItem.xml` con miniaturas `16:9` más grandes, barra de progreso esmeralda y duración visible.
5. **Presupuesto de Memoria Roku:**
   - Mantener `loadWidth`/`loadHeight` acotados (`960×540` para backdrops, `220×330` para pósters) y `clearTextures()` al cerrar vistas para no saturar Roku Express o sticks de gama baja.

---

## 5. Estrategia para el APK de Android (Celular, Tablet y Android TV)

### Hallazgo clave en tu proyecto actual
Al revisar `KrakenTV/app/src/main/java/com/kraken/tv/MainActivity.kt`, **tu proyecto ya contiene la base para una app dual (Android Móvil + Android TV)**, similar al enfoque unificado de [Moonfin Core](https://github.com/Moonfin-Client/Moonfin-Core):
- Cuando corre en **Android TV** (`isTelevision() == true`), monta `NativeTvHomeController` (interfaz nativa D-pad).
- Cuando corre en **Celular / Tablet** (`isTelevision() == false`), monta un `WebView` que carga directamente tu interfaz Web/Escritorio responsiva (la cual **ya te gusta** y ya tiene barra inferior móvil, bloqueo vertical en teléfonos, fullscreen de audio y letras karaoke) y conecta `KrakenTvBridge` para que los videos se reproduzcan en **Media3 / ExoPlayer nativo** (sin las limitaciones de códecs MKV/HEVC del navegador).

### Bloqueadores exactos detectados en `KrakenTV/` que hoy impiden usarlo en celular Android

| Archivo | Estado actual | Problema en celulares / tablets | Cambio necesario |
| :--- | :--- | :--- | :--- |
| `KrakenTV/app/src/main/AndroidManifest.xml` | `android.software.leanback` con `android:required="true"` | **Impide instalar** el APK en teléfonos y tablets | Cambiar a `android:required="false"` |
| `KrakenTV/app/src/main/AndroidManifest.xml` | `MainActivity` solo tiene `LEANBACK_LAUNCHER` | El ícono **no aparece** en el launcher del teléfono | Agregar `<category android:name="android.intent.category.LAUNCHER" />` |
| `KrakenTV/app/src/main/AndroidManifest.xml` | `MainActivity` tiene `screenOrientation="landscape"` | **Fuerza horizontal** en celulares (choca con tu guardia vertical de `index.html`) | Usar `unspecified` en Manifest y fijar `SCREEN_ORIENTATION_SENSOR_LANDSCAPE` por código solo cuando `isTelevision()` sea `true` |
| `KrakenTV/app/build.gradle.kts` | `ndk { abiFilters += "armeabi-v7a" }` | Falta **`arm64-v8a`**; teléfonos modernos (Android 14/15/16) son 64-bit y pueden rechazar APKs 32-bit | Incluir `"arm64-v8a"` y `"armeabi-v7a"` (o generar APKs separados + universal) |
| `KrakenTV/app/build.gradle.kts` | `targetSdk = 28` | Dispositivos Android modernos muestran advertencias o bloqueos de SDK obsoleto al hacer sideload | Subir `targetSdk` a `34` o `35` y agregar `network_security_config.xml` para permitir `http://` en red local (`192.168.x.x`) sin perder HTTPS |
| `KrakenTV/app/build.gradle.kts` | Sin `signingConfigs` de `release` | Solo se generan APKs `debug` o `release` sin firmar | Configurar `keystore.jks` local (fuera de git) + tarea Gradle `:app:assembleRelease` |

### Comparativa de arquitecturas para el APK de Android

| Enfoque | Cómo funciona | Ventajas | Contras | Recomendación |
| :--- | :--- | :--- | :--- | :--- |
| **1. APK Unificado Híbrido (Evolucionando `KrakenTV/`)** | **Móvil/Tablet:** Tu UI Web (que ya te gusta) en `WebView` + reproducción de video en ExoPlayer nativo + servicio de audio nativo en segundo plano. **Android TV:** UI nativa rediseñada (Compose for TV o Views modulares) + ExoPlayer. | Aprovechas **el 100 %** de lo que ya existe (`KrakenTV/`, tu SDK local en `/Users/ederzu/Android/sdk`, y tu UI Web/Desktop). Un solo APK funciona en celular, tablet y TV. Rápido de entregar. | En móvil depende de que el servidor sea accesible (salvo caché PWA/offline); el audio en segundo plano requiere un servicio nativo (`MediaSession`) para que Android no pause el `WebView` al apagar la pantalla. | **Mejor opción inmediata** (máximo resultado con menor fricción). |
| **2. App 100 % Nativa Kotlin + Jetpack Compose (Móvil + TV)** | UI nativa separada para teléfono y TV compartiendo `KrakenApi.kt`, `PlayerActivity.kt` y capa de datos. | Rendimiento nativo total, descargas offline reales en almacenamiento Android, cero dependencia de WebView. | Requiere diseñar y mantener pantallas móviles nativas desde cero (Música, Podcasts, Sinapsis, Watchlist, Karaoke). | Buena opción **a largo plazo** si quieres modo offline pesado en celular. |
| **3. Cliente Multiplataforma Flutter (estilo [Moonfin Core](https://github.com/Moonfin-Client/Moonfin-Core))** | Un solo proyecto Dart/Flutter para Android, Android TV, iOS, Mac, Windows. | Una sola base de código para todas las plataformas. | Descarta tu UI de escritorio actual (que ya te gusta) y exige reescribir todo desde cero en Dart. | **No recomendada** dado que ya estás contento con Mac/Windows y ya tienes Kotlin + ExoPlayer funcionando. |

### Mejoras nativas recomendadas para que el APK en celular se sienta "app de verdad"
1. **Servicio de Audio en Segundo Plano (`MediaSessionService` con Media3):** Evita que Android mate la música o podcasts cuando bloqueas la pantalla; añade controles en pantalla de bloqueo, barra de notificaciones y Bluetooth/auto.
2. **Picture-in-Picture (PiP) en `PlayerActivity`:** Habilitar `supportsPictureInPicture="true"` cuando no sea TV.
3. **Splash Screen + Barra de Estado OLED (`#050505`):** Eliminar destellos blancos al abrir el APK y usar `edge-to-edge` respetando `safe-area-inset`.
4. **Script de compilación 1-clic en Mac (`generar_apk_android.command`):** Igual que `generar_dmg_mac.command`, compila con `./gradlew :app:assembleRelease`, firma el APK y deja el archivo listo en `dist/Kraken_Android_vX.Y.Z.apk` (ya tienes el Android SDK configurado en `KrakenTV/local.properties` → `/Users/ederzu/Android/sdk`).

---

## 6. Hoja de Ruta Sugerida (por Fases, sin romper nada)

1. **Fase A — Desbloqueo del APK Android (Móvil + Tablet + TV) [Rápida, 1–2 sesiones]:**
   - Corregir `AndroidManifest.xml` (`leanback required=false`, `LAUNCHER`, orientación dinámica), agregar `arm64-v8a` y subir `targetSdk`, configurar firma `release` y script `generar_apk_android.command`.
   - Probar el APK unificado en tu celular Android (UI Web + ExoPlayer nativo) y en tu Android TV.
2. **Fase B — Rediseño Visual "Kraken OLED + Frost" en Android TV [2–3 sesiones]:**
   - Separar el monolito `NativeTvHomeView.kt`, migrar Home a **Top Bar + Hero Full-Bleed + Carruseles horizontales (`Seguir viendo`, `Recién agregados`, `Cine Mixes`, `Por ver`)**.
   - Quitar emojis del chrome, cargar tipografía limpia, añadir *skeleton loaders*, unificar `MovieDetail` + `SeriesDetail` con reparto visual, y renovar `LoginActivity` (QR + perfiles).
3. **Fase C — Rediseño Visual en Roku (`KrakenRoku/`) [2 sesiones]:**
   - Sustituir la sidebar fija de `286px` por Top Bar / rail colapsable y pasar el Home a `RowList` con Hero colapsable.
   - Integrar fuente `.ttf` propia, 9-patch PNGs en `generate_assets.py`, crossfade A/B de backdrop y unificar `SeriesDetailView.xml` con estilo Frost.
4. **Fase D — Audio nativo en segundo plano + PiP en el APK móvil [1–2 sesiones]:**
   - Añadir `MediaSessionService` (Media3) para reproducir música y podcasts con pantalla apagada y controles Bluetooth/lockscreen.

---

## 7. Decisiones Clave Antes de Empezar a Codificar

Cuando decidas pasar a implementación, conviene definir 3 puntos rápidos:
1. **Android TV:** ¿Prefieres evolucionar las vistas actuales modularizándolas (más rápido) o migrar las pantallas de TV a **Jetpack Compose for TV** (más limpio y fluido a futuro)?
2. **Navegación en TV (Roku y Android TV):** ¿Prefieres **barra superior flotante** (máximo espacio para pósters y hero, estilo Apple TV / Moonfin Top) o **barra lateral colapsable** (más parecida a Kraken escritorio)?
3. **APK de Android:** ¿Arrancamos con el **APK unificado híbrido** (tu UI web + ExoPlayer nativo en móvil, y UI nativa en TV) o prefieres dos APKs separados (`KrakenMobile.apk` y `KrakenTV.apk`)?
