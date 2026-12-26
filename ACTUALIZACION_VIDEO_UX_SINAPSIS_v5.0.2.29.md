# 🎬 Actualización Video UX, Sinapsis Kraken y Guía APK Android TV (`v5.0.2.29`)

**Fecha:** 25 de noviembre de 2026  
**Versión:** `v5.0.2.29`  
**Alcance:** Web App / PWA, Modo TV Lite (`tv-lite.js`), Backend API para Android TV (`routes/tv_api.py`), revisión post-implementación y guía de compilación de `KrakenMS.apk` en Windows.

---

## 1. Cambios Implementados en `v5.0.2.29`

### A. Hero Banner Integrado ([`hero_series.js`](assets/js/hero_series.js) y [`video-catalog.js`](assets/js/video-catalog.js))
- **Sinopsis dentro del Hero:** Se integró la descripción (`inlineSummaryText` con `line-clamp-2 md:line-clamp-3`) directamente dentro de la tarjeta principal, eliminando el bloque inferior separado (`buildInfoBanner()` ya no se anexa al DOM).
- **Encuadre superior limpio:** El placeholder en `appendNetflixHero()` y la vista enriquecida en `renderSeriesHero()` usan flujo con `pt-20 sm:pt-28 md:pt-32`, recorte `object-[center_18%]` y doble degradado oscuro para evitar que se corte la parte superior del póster o backdrop.
- **Eyebrow unificado:** `_formatHeroEyebrow()` convierte categorías redundantes (`Todo`, `Peliculas`, `Series`) en `PELÍCULA DESTACADA` o `SERIE DESTACADA`.
- **Botonera compacta:** `Reproducir`/`Continuar`, `Tráiler`, `Más info`/`Info`, `Aleatorio` y `Episodios` ahora conviven en una sola fila responsiva (`flex-wrap items-center gap-2 sm:gap-2.5`).

### B. Cine Mixes Adaptativos en 1 Sola Fila — Opción A ([`video-catalog.js`](assets/js/video-catalog.js) y [`library-render.js`](assets/js/library-render.js))
- **Biblioteca más limpia:** Se sustituyeron los 4 rieles pesados de género por **1 sola fila horizontal** (`appendVideoSmartMixesRow`).
- **Contenido en portada general:** Mezcla tarjetas visuales generadas desde tu biblioteca real en 4 grupos balanceados + botón **`🎲 Otros Mixes`** (`rotateCineMixes()`):
  1. **13 Temáticas transversales (`CINE_THEME_CATALOG`)**: *Vampiros y Gótico*, *Cine de Culto*, *Mindfuck y Giros*, *Cyberpunk e IA*, *Zombis e Infección*, *Asesinos y Detectives*, *Brujas, Sectas y Posesión*, *Espacio y Aliens*, *Post-Apocalipsis*, *Atracos y Mafia*, *Artes Marciales y Samuráis*, *Monstruos y Kaijus* y *Humor Negro y Sátira*.
  2. **Directores y Estudios reales** (`Cine de ...`, `Sello ...`) detectados por metadatos TMDB.
  3. **Curados**: *Joyas Sin Ver (7.5+)*, *Cortas (< 98 min)* y *Clásicos 80s–90s*.
  4. **Mixes por Género** (`Mix Drama`, `Mix Terror`, etc.).
- **Modo Adaptativo por Género:** Al activar un género (`window.netflixGenreFilter`), la fila **cambia automáticamente** para mostrar únicamente los **subgéneros contextuales (`GENRE_SUBTHEMES_MAP`) y directores** de ese género, eliminando la barra duplicada de subtemáticas (`subthemePillsHtml`) del header sticky.
- **Visibilidad controlada:** Se oculta al buscar, al navegar carpetas o en las categorías `❤️ Favoritos`, `📚 Colecciones` y `🔞 Adult`. Cada tarjeta permite clic para filtrar (`selectCineMix`) o reproducir maratón directo (`playCineMixMarathon`).

### C. Flujo Interactivo `🧠 Sinapsis Kraken` ([`video-synapse.js`](assets/js/video-synapse.js), [`templates/index.html`](templates/index.html), [`sw.js`](sw.js))
- Accesible desde **¿Qué veo? → Sinapsis Kraken** y desde el botón **`Sinapsis`** junto a Cine Mixes.
- **Grafo neuronal SVG en vivo (`renderSynapseSvg`):** Muestra 4 etapas de nodos y axones iluminados progresivamente junto al contador dinámico `⚡ N resonando`.
- **Flujo multiselección de 4 pasos** filtrado contra los títulos reales en memoria (`window.libData.files`):
  1. **Vibra / Energía:** *Oscura / Tensa*, *Adrenalina / Acción*, *Sci-Fi / Mind-Bending*, *Ligera / Comedia*, *Drama / Emoción*, *Real / Documental*.
  2. **Ingredientes, temas o directores:** Píldoras dinámicas combinando temas de `CINE_THEME_CATALOG` y directores destacados disponibles en la vibra elegida, con contador real por píldora.
  3. **Formato y duración:** *Película*, *Serie*, *Corta (<95 min)*, *Épica (>120 min)*.
  4. **Pulso final de afinidad:** *Sin ver*, *Joya (7.5+)*, *Retro (<2005)*, *Reciente (2020+)*, *Audio Español*.
- **Pantalla de Revelación:** Calcula afinidad ponderada (`% MATCH`), presenta el **Match #1** con motivos, sinopsis y botones (`Reproducir`/`Ver Serie`, `Tráiler`, `Info`, `🔄 Recombinar`, `🎯 Aplicar al catálogo`) más **4 alternativas cercanas (#2–#5)**.

### D. Soporte Android TV (Web/TV Lite + Endpoints Backend) ([`tv-lite.js`](assets/js/tv-lite.js) y [`routes/tv_api.py`](routes/tv_api.py))
- **TV Lite / D-Pad (`tv-lite.js`):** Atrapa el foco D-Pad dentro de `#krk-video-synapse-modal` cuando está abierto y permite cerrarlo con `Escape` o `Backspace`. Todos los controles de Cine Mixes y Sinapsis incluyen la clase `.tv-focusable`.
- **Nuevos endpoints para cliente nativo Android TV (`routes/tv_api.py`):**
  - `GET /api/tv/cine-mixes` (acepta `?genre=<nombre>` para devolver subgéneros y directores del género activo).
  - `GET` / `POST /api/tv/synapse` (acepta `{ vibe, ingredients, format, affinity, seed }` y devuelve el ranking ponderado con `%`, motivos y metadatos).
  - Ambos utilizan `_tv_user_context`, `_apply_tv_visibility` (Modo Niños + PIN Maestro `X-Master-Pin` para `+18`) y progreso de usuario en `user_progress`.

---

## 2. Revisión Post-Implementación (Correcciones Verificadas)

Durante la auditoría de integración posterior a `v5.0.2.29` se detectaron y corrigieron **7 fallos reales**:
1. **`video-synapse.js` (Paso 2 Temas):** `CINE_THEME_CATALOG` usa la propiedad `.terms` (no `.keywords`), sus `.id` ya incluyen el prefijo `theme:` y `.icon` usa clases FontAwesome (`fa-*`). Se corrigió para leer `.terms`, normalizar acentos con NFD (`normStr`), evitar IDs duplicados (`theme:theme:...`) y renderizar iconos `<i class="fa-solid ...">`.
2. **`video-synapse.js` (Categoría `+18`):** Se corrigió la comprobación de `window.netflixCategoryFilter === 'adult'` a la variable real `window.netflixActiveCategory === '🔞 Adult'`.
3. **`video-synapse.js` (Tráilers):** Se corrigió la ruta `fetch` de `/api/tmdb/details/<id>?type=...` al endpoint real `/api/tmdb/details?id=<id>&type=...`.
4. **`video-synapse.js` (Botón Info en series sin TMDB):** Si una serie no tiene `tmdb_id`, `_synapseInfo()` abre directamente su carpeta con `openFolderPath()` en lugar de fallar en `showVideoInfoFromCard()`.
5. **`video-synapse.js` (Aplicar al catálogo):** `_synapseApplyToCatalog()` ahora entrega `items`, `label`, `fullLabel`, `icon: 'fa-brain'`, `gradient`, `border` y soporte de `parent.path` para series en `matchFn`, evitando errores en `appendVideoSmartMixesRow()` y coincidiendo correctamente con series multi-episodio.
6. **`video-catalog.js` (Chip activo y reset adulto):** El chip activo ya lee `.label || .title`, renderiza clases FontAwesome `fa-*` correctamente y limpia `netflixActiveCineMix` al intentar desbloquear `🔞 Adult`.
7. **`routes/tv_api.py` (Serialización TV):** `_tv_serialize_mix_item()` ahora expone los campos compatibles con el catálogo de `KrakenTV` (`id`, `path` apuntando a `series_path` en series, `episode_path`, `poster` con fallback a `rel_path`, `kind`, `vote_average`, `rating` y `series_path`).

---

## 3. Mapa de Archivos `.md` de las Últimas Interacciones

| Documento | Qué documenta |
|---|---|
| [`ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md`](ACTUALIZACION_VIDEO_UX_SINAPSIS_v5.0.2.29.md) | *(Este archivo)* Hero integrado, Cine Mixes adaptativos (Opción A), Sinapsis Kraken, endpoints Android TV `v5.0.2.29`, revisión técnica y guía para compilar `KrakenMS.apk` en Windows. |
| [`Cambios.md`](Cambios.md) | Bitácora cronológica general de cambios técnicos desde `v4.99` hasta `v5.0.2.29`. |
| [`AUDITORIA_COMPLETA_v5.0.2.28.md`](AUDITORIA_COMPLETA_v5.0.2.28.md) | Auditoría integral de 5 fases (23–24 nov 2026): protección anti-sleep para disco externo USB/Orico, atomicidad de config, SQLite por usuario, seguridad JWT/PIN `+18`, rendimiento para ~20,000 archivos, HLS/Chromecast y paridad macOS/Windows. |
| [`README.md`](README.md) y [`GUIA_DE_USUARIO.md`](GUIA_DE_USUARIO.md) | Visión general del servidor, puertos, APIs externas y manual completo de instalación Día Uno + uso diario (`v5.0.2.28`/`v5.0.2.29`). |
| [`PLAN_FILTROS_Y_CATALOGO_V5_0_2.md`](PLAN_FILTROS_Y_CATALOGO_V5_0_2.md) | Especificación de diseño original de filtros multicriterio, colecciones/sagas TMDB y motor de similitud (`v5.0.2`). |
| [`version5.md`](version5.md) | Cambios de `v5.0.1` a `v5.0.2.7`: per-user beta links, `/share`, Modo Fiesta, Ruleta, SQLite `WAL` y arquitectura nativa de `KrakenTV` (`NativeTvHomeView.kt`). |
| [`SESION_v4.99_ROADMAP_TV.md`](SESION_v4.99_ROADMAP_TV.md), [`HISTORIAL_TECNICO.md`](HISTORIAL_TECNICO.md), [`RELEASE_NOTES_v4.99.md`](RELEASE_NOTES_v4.99.md) | Base histórica de `v4.99` a `v5.0.0` (subtítulos Podnapisi/SubDL, extracción `.srt`, Karaoke LRC en TV, Spotify Connect/Jam y roadmap Roku). |

---

## 4. Qué se Necesita y Cómo Generar `KrakenMS.apk` (Android TV) desde Windows

### ¿Cuándo necesitas recompilar el APK?
- **Celulares / Tablets Android (PWA o WebView híbrido)** y **navegadores en Smart TV con `tv-lite.js`**: **NO requieren recompilar el APK**. Al servir el HTML/JS directamente desde este backend (`v5.0.2.29`), ya reciben el Hero integrado, Cine Mixes adaptativos y Sinapsis Kraken al recargar.
- **Smart TVs / Android TV Boxes (App Nativa `NativeTvHomeView.kt`):** En televisores (`isTelevision() == true`), `KrakenMS.apk` renderiza la interfaz nativa escrita en Kotlin. El servidor ya incluye `GET /api/tv/cine-mixes` y `POST /api/tv/synapse`, pero el proyecto fuente Kotlin (`KrakenTV`) **no vive dentro de este repositorio**: se mantiene en tu proyecto separado de Android Studio en Windows (`E:\Kraken Media Server\KrakenTV`).

### ¿Qué haría falta para compilarlo aquí en Mac (si quisieras hacerlo sin usar Windows)?
1. Traer la carpeta completa del proyecto **`KrakenTV`** (con `app/`, `build.gradle.kts`, `gradle/` y `gradlew`) a este Mac.
2. Instalar **JDK 17** + **Android SDK** (`compileSdk 37` y `Build-Tools 36.0.0`).
3. *(Opcional solo para Release Play/firmado propio)* Tu archivo keystore `.jks` y alias/contraseñas; para uso personal o LAN basta `:app:assembleDebug` (o firmar release con tu keystore existente).

---

### Instrucciones Paso a Paso para Compilar `KrakenMS.apk` en Windows

#### Paso 1: Verificar requisitos en tu PC Windows
1. Carpeta del proyecto Android TV: **`E:\Kraken Media Server\KrakenTV`** (según la estructura documentada en [`version5.md`](version5.md) y [`SESION_v4.99_ROADMAP_TV.md`](SESION_v4.99_ROADMAP_TV.md)).
2. **JDK 17** instalado (Temurin 17 o el *JetBrains Runtime / jbr* incluido dentro de Android Studio) y en tu `PATH` o `JAVA_HOME`.
3. **Android SDK** instalado (normalmente `C:\Users\<TuUsuario>\AppData\Local\Android\Sdk`) con:
   - **Android SDK Platform 37** (`compileSdk = 37`)
   - **Android SDK Build-Tools 36.0.0**
4. Verifica que exista `E:\Kraken Media Server\KrakenTV\local.properties` apuntando al SDK, por ejemplo:
   ```properties
   sdk.dir=C\:\\Users\\<TuUsuario>\\AppData\\Local\\Android\\Sdk
   ```
   *(El proyecto ya incluye Gradle Wrapper `9.8.2` con `gradlew.bat`).*

#### Paso 2: Integrar Cine Mixes y Sinapsis en `KrakenTV` (si quieres la UI nativa en TV)
El backend en `v5.0.2.29` ya expone estos 2 endpoints autenticados con `Authorization: Bearer <token>` (y opcionalmente `X-Master-Pin` para `+18`):

1. **`GET /api/tv/cine-mixes`** *(opcional `?genre=Terror`)*:
   ```json
   {
     "ok": true,
     "mode": "discovery", // o "adaptive_genre" cuando envías ?genre=
     "genre": null,
     "mixes": [
       {
         "id": "theme:vampires",
         "title": "Vampiros y Gótico",
         "icon": "🧛",
         "kind": "theme",
         "count": 8,
         "backdrop": "/w780...",
         "items": [
           {
             "id": 101,
             "path": "Cine/Pelicula.mp4",
             "episode_path": "Cine/Pelicula.mp4",
             "title": "Nosferatu",
             "year": 2024,
             "rating": 8.1,
             "vote_average": 8.1,
             "poster": "/poster.jpg",
             "backdrop": "/backdrop.jpg",
             "kind": "movie",
             "is_series": false,
             "series_path": null,
             "tmdb_id": 426063
           }
         ]
       }
     ]
   }
   ```
2. **`POST /api/tv/synapse`** *(o `GET /api/tv/synapse?vibe=dark&ingredients=theme:vampires&format=movie&affinity=top_rated`)*:
   - Cuerpo JSON `POST`:
     ```json
     {
       "vibe": ["dark"],
       "ingredients": ["theme:vampires"],
       "format": ["movie"],
       "affinity": ["top_rated"],
       "seed": 0
     }
     ```
   - Respuesta JSON:
     ```json
     {
       "ok": true,
       "total_pool": 320,
       "results": [
         {
           "id": 101,
           "path": "Cine/Pelicula.mp4",
           "title": "Nosferatu",
           "year": 2024,
           "rating": 8.1,
           "overview": "...",
           "poster": "/poster.jpg",
           "kind": "movie",
           "affinity_pct": 96,
           "reasons": ["dark", "Vampiros", "⭐ 8.1"]
         }
       ]
     }
     ```

En `E:\Kraken Media Server\KrakenTV\app\build.gradle.kts`, actualiza también la versión antes de compilar:
- Sube `versionCode` (por ejemplo `5` → `6` o superior al que tengas instalado).
- Actualiza `versionName = "5.0.2.29"`.

> 💡 **Tip:** Si abres un agente en la carpeta `E:\Kraken Media Server\KrakenTV` en Windows, puedes darle esta instrucción directa:
> *"Conecta `KrakenApi.kt` a `GET /api/tv/cine-mixes` (con `?genre=` al seleccionar género) y `POST /api/tv/synapse`. En `NativeTvHomeView.kt`, agrega una fila horizontal única de Cine Mixes sobre el grid de Video (adaptándose al género activo) y un diálogo modal D-Pad de 4 pasos para Sinapsis Kraken con botón en el menú lateral/barra superior. Sube `versionCode` y `versionName = \"5.0.2.29\"` en `app/build.gradle.kts`, compila `:app:assembleDebug` y copia el APK resultante a `E:\Kraken Media Server\KrakenMS.apk`."*

#### Paso 3: Compilar el APK desde PowerShell en Windows
Abre **PowerShell** (o la Terminal de Android Studio) en `E:\Kraken Media Server\KrakenTV`:

```powershell
cd "E:\Kraken Media Server\KrakenTV"

# (Solo si JAVA_HOME no apunta automáticamente a JDK 17)
# $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"

# Limpiar y compilar el APK Debug compatible con Android TV / TV Boxes (armeabi-v7a)
.\gradlew.bat clean :app:assembleDebug
```

Si quieres generar una versión **Release** (requiere `signingConfig` configurado en `build.gradle.kts`):
```powershell
.\gradlew.bat clean :app:assembleRelease
```

#### Paso 4: Copiar el binario e instalar / probar en tu TV
Una vez que Gradle termine con `BUILD SUCCESSFUL`:

```powershell
# Copiar el APK compilado a la carpeta raíz de distribución
Copy-Item ".\app\build\outputs\apk\debug\app-debug.apk" "E:\Kraken Media Server\KrakenMS.apk" -Force

# (Opcional) Instalar directo por ADB en tu Android TV o emulador
adb devices
adb install -r "E:\Kraken Media Server\KrakenMS.apk"
```

Si vas a probar contra el servidor corriendo en tu Mac por LAN/Túnel, asegúrate de tener levantado el servidor `v5.0.2.29` y verifica que `GET /api/tv/cine-mixes` responda `200 OK` tras iniciar sesión en la app.
