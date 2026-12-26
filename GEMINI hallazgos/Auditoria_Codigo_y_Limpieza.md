# Kraken Media Server — Auditoría de Código, Duplicados y Limpieza (`v5.0.2.39`)

> **Alcance:** Auditoría estática de solo lectura sobre Python (`routes/`, `services/`, raíz), Frontend Web (`templates/index.html`, `assets/js/`, `assets/css/kraken.css`, `sw.js`), Android TV (`KrakenTV/`) y Roku (`KrakenRoku/`). No se modificó ningún archivo del repositorio.

---

## 1. Lo que está sano (verificado)

- **Python:** 0 errores de sintaxis; 0 rutas Flask en conflicto (las rutas con mismo path separan métodos `GET`/`PUT` o `POST`/`DELETE`, y `/sw.js` vive en apps distintas: `app_offline.py` vs. `routes/media.py`).
- **JavaScript (`assets/js/`):** 0 funciones globales duplicadas entre los 19 módulos.
- **PWA (`sw.js` vs. `templates/index.html`):** Sincronía 100 % entre los archivos en disco, los `<script>` cargados en `index.html` y `APP_SHELL` en `sw.js`.
- **HTML (`templates/index.html`):** 0 atributos `id="..."` duplicados.
- **Roku (`KrakenRoku/`):** 0 funciones `.brs` duplicadas y 0 componentes `.xml` huérfanos.

---

## 2. Hallazgos concretos (código muerto, duplicado y deuda técnica)

### A. Android TV (`KrakenTV/`)
| Archivo | Hallazgo | Acción sugerida |
| :--- | :--- | :--- |
| `BrowseFragment.kt` (`56.6 KB`) y `LibraryGridActivity.kt` (`11.1 KB`) | **Código muerto:** 0 referencias en el proyecto y ausentes de `AndroidManifest.xml`. | Eliminar ambos archivos. |
| `MainActivity.kt` | Contiene `loadWebInterface()` + `KrakenTvBridge` para móvil, pero `AndroidManifest.xml` exige `leanback required="true"` y no tiene `LAUNCHER` móvil. | Extraer esa base a `KrakenMobile/` y dejar `KrakenTV` 100 % TV. |
| `NativeTvHomeView.kt` (`showMasterPinDialog`) | `hint`, `setTextColor` y `setHintTextColor` están asignados dos veces seguidas en el mismo `EditText`. | Limpiar líneas duplicadas al modularizar el archivo (`3,785` líneas). |
| `NativeTvHomeView.kt` vs. `SeriesDetailActivity.kt` | Películas usan `Dialog` programático y series usan Activity XML con estética distinta. | Unificar en una sola vista de detalle estilo Frost. |

### B. Backend Python (`routes/` y `services/`)
| Ubicación | Hallazgo | Acción sugerida |
| :--- | :--- | :--- |
| `services/library.py:80` y `services/video_tagger.py:511` | **`extract_tmdb_id_from_path()` duplicada** con prácticamente la misma lógica y regex. | Dejar una sola implementación (p. ej. en `services/video_tagger.py` o `utils.py`) e importarla. |
| `services/database.py:328` y `services/library.py:1092` | **Colisión de nombre `init_db()`:** una inicializa SQLite y la otra crea carpetas y JSONs legacy (`HISTORY_FILE`, `RATINGS_FILE`, `PLAYLISTS_FILE`, `STATS_FILE`). | Renombrar la de `services/library.py` a `ensure_media_folders()` (o retirar JSONs si ya todo vive en SQLite). |
| `routes/api.py:5343–5352` vs. `routes/hls.py:205–247` | Wrappers redundantes (`_infer_subtitle_language`, `_subtitle_matches_video_base`, `_find_external_subtitles`) que solo reenvían a `routes/hls.py`. | Importar directo desde `routes/hls.py`. |
| `routes/api.py` y `services/database.py` | **Excepciones silenciadas:** `73` bloques `except ...: pass` (y 1 `except:` desnudo) en `routes/api.py`; `36` en `services/database.py`. | Al menos registrar en log (`logger.debug`) los casos críticos para no ocultar fallos al sumar Libros e IPTV. |
| `routes/api.py` (`13,319` líneas) | Monolito muy grande para seguir agregando módulos nuevos. | Crear **blueprints nuevos** (`routes/books_routes.py`, `routes/iptv_routes.py`) en lugar de sumar más código a `api.py`. |

### C. Frontend Web (`templates/index.html` y `assets/css/kraken.css`)
| Archivo | Hallazgo | Acción sugerida |
| :--- | :--- | :--- |
| `templates/index.html` | **`#share-card-container` muerto:** 0 referencias en `assets/js/` (reemplazado por `#story-card-modal`). | Eliminar bloque HTML oculto (`380×600`). |
| `templates/index.html` | `</div>` de cierre extra antes de `</aside>` y dos contenedores vacíos (`<div class="p-4 border-t ..."></div>` y `<div class="fixed bottom-6 right-6 ..."></div>`). | Limpiar etiquetas sobrantes. |
| `templates/index.html` | Query strings `?v=` mezclados (`5.0.2.7`, `5.0.2.20`, `5.0.2.35`, `5.0.2.39`). | Inyectar una única variable Jinja `{{ app_version }}` desde Flask. |
| `assets/css/kraken.css` | **14 selectores top-level repetidos** (`#player-bar` ×4, `#kraken-story-canvas` ×4, `.filter-chip` ×3, `.cine-header` ×3, `#main-sidebar` ×2, etc.) y **4 reglas huérfanas para `#sidebar`** (en el HTML el ID real es `#main-sidebar`). | Consolidar reglas repetidas y corregir `#sidebar` → `#main-sidebar`. |

### D. Limpieza en la raíz del proyecto
- **3 bases de datos vacías (`0 bytes`):** `database.db`, `kraken.db`, `library.db`.
- **Exports antiguos en raíz:** `export_media.json` (`8.0 MB`), `export_playlists.json` (`51 KB`), `export_historial.json` (`1.4 KB`) y `exportar_db_a_json.py`.
- **Duplicados de documentación/instalador:** `Readme.txt` viejo junto a `README.md`, y `kraken_installer.iss` junto a `kraken_installer_safe.iss`.

---

## 3. Recomendación antes de Libros, Audiolibros e IPTV

1. Hacer una **limpieza rápida de 1 pasada** (borrar código muerto en `KrakenTV/`, deduplicar `extract_tmdb_id_from_path`, limpiar `#share-card-container` y `#sidebar` en CSS, y archivar/borrar archivos de 0 bytes y exports viejos).
2. Implementar **Libros, Audiolibros e IPTV en archivos nuevos e independientes** (`routes/books_routes.py`, `routes/iptv_routes.py`, `services/books.py`, `services/iptv.py`, `assets/js/books.js`, `assets/js/iptv.js`) para no engordar los 4 monolitos actuales.
