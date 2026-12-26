# Sesión del 25-12-2026: auditoría, correcciones, base de datos e interfaz

Base: v5.0.2.44.19, sin commit. Continúa `SESION_REDISENO_TV_Y_REPRODUCTORES_v5.0.2.44.19.md`.

## 1. Estado

| Bloque | Estado |
|---|---|
| Auditoría de descargas, offline, APIs, miniaturas y metadatos | Terminada: 36 fallos |
| Fallos 1 a 36 | **Corregidos**, sin commit |
| Modo Niños y clasificación por edad (4.2) | **Corregido** en el código; las fichas ya guardadas necesitan "reparar clasificaciones" |
| Fallos de interfaz (5) | **Corregidos**; el rediseño sigue pendiente |
| Títulos mal clasificados en la base (4.1) | **Corregidos** el 26-12-2026 (sección 8) |

**Al compilar hay que subir la versión.** Los navegadores guardan los archivos por número de versión; si se repite 5.0.2.44.19 pueden seguir usando los viejos.

La app de `/Applications` no tiene las correcciones hasta recompilarla. Las de Android necesitan una APK nueva.

## 2. Corregido (1 a 16)

| Nº | Qué cambió | Archivos |
|---|---|---|
| 1 | Mover un archivo ya no pisa otro con el mismo nombre (409) | `routes/api.py` |
| 2 | +18, ocultos y Modo Niños no se saltan cambiando mayúsculas, `//` o acentos; cubre subtítulos y HLS | `routes/media.py`, `routes/hls.py` |
| 3 | Límite de intentos en todos los usos del PIN maestro | `routes/api.py`, `routes/media.py` |
| 4, 5 | Un error de TMDB no borra datos; películas y series con el mismo número no se mezclan; se respeta el candado | `services/video_tagger.py`, `routes/api.py` |
| 6 a 9 | Una descarga a la vez, cancelar es definitivo, un elemento malo no traba la lista, los trozos no entran en la biblioteca | `routes/api.py`, `utils.py` |
| 10, 11 | Lo descargado suena si se cae la red; una actualización a medias no se instala | `sw.js`, `assets/offline.js` |
| 12, 13 | Android: "Quitar" borra el archivo; la copia buena se conserva hasta tener la nueva | `KrakenOfflineManager.kt` |
| 14 | El primer administrador solo se crea desde el equipo o la red local | `routes/api.py` |
| 15 | El QR exige `poll_token`; ver el código no basta para entrar | `routes/tv_api.py`, `assets/js/auth.js`, `KrakenApi.kt`, `LoginActivity.kt` |
| 16 | El escaneo respeta el candado y reconoce archivos movidos fuera de Kraken | `services/library.py` |

**Comprobado (1 a 36):** reproducciones en un servidor aislado (81 comprobaciones para 17 a 36, Modo Niños aparte), 98 pruebas de `tests/` (sin `test_new_features.py`), compilación de Android para TV y teléfono, y la interfaz en el navegador a 1360×860, 1024×768 y 375×812 con datos inventados.

**Sin comprobar:** teléfono, TV y Roku reales, YouTube y TMDB reales, y `sw.js` en un navegador (el panel de pruebas no admite service workers; se probó en Node).

**Límites conocidos**
- Un archivo copiado a mano no lo abren los usuarios normales hasta el siguiente escaneo.
- Un archivo editado y luego movido *y* renombrado fuera de Kraken puede perder su ficha.
- Lo que "Quitar" dejó antes en el teléfono no se limpia solo.
- Android pide la imagen del QR a `api.qrserver.com`.

## 3. Corregido (17 a 36)

| Nº | Qué cambió | Archivos |
|---|---|---|
| 17 | "HD", "4K", "ft." solo se quitan como palabra completa | `services/metadata.py` |
| 18 | Editar una serie no toca otras de nombre parecido; solo cambia lo enviado; el lote sí pone el candado; al cambiar de ficha se limpia lo del título anterior | `routes/api.py` |
| 19 | Decide la carpeta antes que el nombre; TMDB se elige por título y año, y si nada se parece no se pone ficha | `services/video_tagger.py`, `services/library.py` |
| 20, 21 | Las dos rutas funcionan y no dejan la base bloqueada | `routes/api.py`, `services/database.py` |
| 22 | Si fallan las fuentes se conserva la ficha del artista y se reintenta en 6 horas | `services/artist_metadata.py` |
| 23 | Las TVs ven la carátula nueva en unos 10 minutos como máximo | `routes/tv_api.py` |
| 24 | ID completo, póster por carpeta exacta y, si hay duda, ninguno | `routes/api.py` |
| 25 | Un video sin imagen posible no relanza FFmpeg durante 15 minutos | `routes/api.py` |
| 26 | Sin sesión no se ven correos, roles, historial ni estadísticas; la clave de TMDB ya no sale en los errores | `routes/api.py` |
| 27 | Historial con guardado seguro y copia `.bak`; borrar en lote lo limpia; "Olvidar" funciona | `utils.py`, `routes/api.py` |
| 28 | Android ignora los `.tmp` y solo limpia los abandonados (30 min) | `KrakenOfflineManager.kt` |
| 29, 30 | Límite por falta de datos, también durante el contenido; la playlist offline no se recorta | `assets/offline.js` |
| 31 | Mover conserva el favorito | `routes/api.py` |
| 32 | No baja dos veces el mismo origen a la misma carpeta (vale para lo descargado desde ahora) | `routes/api.py` |
| 33 | Sin punto inicial y con largo máximo | `utils.py` |
| 34 | Avisa de lo que no se guardó y valida la imagen; la carátula de un video va por ruta, no por nombre | `routes/api.py`, `tag-editor.js` |
| 35, 36 | Número validado; mismo mensaje exista o no la cuenta | `routes/api.py` |

También: `LoginActivity.kt` ya lee el correo donde lo envía el servidor, y `theme.mp3` de una serie no cuenta como canción.

**Efectos a tener en cuenta**
- Los títulos ya mutilados se arreglan al volver a leer el archivo, no solos.
- Un título que TMDB no reconoce con claridad queda sin ficha: se busca desde el editor.
- El primer escaneo puede pasar a película algún título que estaba como serie (*Temporada de Zopilotes*), si no tiene candado.

## 4. Base de datos

Se leyó solo `kraken.db`, en modo de solo lectura, y solo las tablas de medios. No se escribió nada ni se miraron usuarios. La base está íntegra: 16,063 canciones, 4,305 episodios y 623 películas.

### 4.1 Mal clasificados

| Elemento | Problema | Corrección propuesta |
|---|---|---|
| *Darwin's Yearbook*, 155 episodios | Son las temporadas 1 a 6 de Gumball con la ficha de su derivada (104987) | Usar 37606 |
| *El Increíble Mundo de Gumball* T2 a T6, 204 episodios | Sin ficha ni póster. Tampoco aparecen en Modo Niños | Aplicar 37606, que ya tiene la T1 |
| *Obi-Wan Kenobi*, 6 episodios | Tiene la ficha del documental "El regreso del Jedi" | Buscar la serie en TMDB |
| *Las cintas de Charles Manson*, 3 episodios | Tiene la ficha de Jeffrey Dahmer (209167) | Buscar la correcta |
| *Temporada de Zopilotes* (2009) | Película guardada como serie por la palabra "Temporada" | Pasar a película |
| *It (Eso)* (1990) | Comparte ficha con la de 2017 (346364) | Buscar la de 1990 |
| *Caníbales* (1988) | Tiene la ficha de la película de 2014 (171424) | Confirmar cuál es el archivo |
| *Dragon Ball Super Beerus Lat*, 5 episodios | Sin ficha | Aplicar 62715 si son de esa serie |
| 3 cortos de *Rick and Morty* | El número de la carpeta parece de IMDb, no de TMDB | Buscar por título |
| *Pancho Villa toma Zacatecas*, *La Boquilla*, *The Image* | Sin ficha | Buscar por título o llenar a mano |
| *Landlock* | El título se muestra en japonés | Poner "Landlock" |
| `Criminal Minds/theme.mp3` | Cuenta como canción sin artista | Excluir `theme.mp3` del escaneo |

Gumball está dos veces: 155 archivos (30 GB) y 240 archivos (65 GB). Conviene comparar antes de borrar. *Los ríos de color púrpura 2* también está dos veces.

### 4.2 Clasificación por edad (lo más importante)

> **Corregido en el código.** Los dos lados usan el mismo filtro, "B" es PG-13, NC-17 es +18, y se reconocen `+16`, `M/12` y `Κ-12`. "PG" solo pasa si es familiar, infantil o de animación. Para permitir un título a mano, ponle clasificación G en el editor. Lo que sigue describe cómo estaba.

- **Modo Niños deja ver películas que no son para niños.** Con el filtro actual pasan *Y tu mamá también*, *Matrix*, *Venom*, *Nuremberg* y *Con ánimo de amar*. En la base figuran como "PG". Una causa posible es que la "B" mexicana (12 años o más) se convierte a "PG" en `services/video_tagger.py:345`.
- **Hay dos filtros distintos.** El catálogo usa uno estricto, pero abrir el archivo por su dirección usa una lista corta (`routes/media.py:47`). Por esa vía un usuario en Modo Niños puede abrir unos 94 títulos que el catálogo no considera aptos, más 215 archivos sin ficha.
- **2 películas NC-17 no están marcadas +18:** *Love* y *Los soñadores*. `config.py:482` solo cuenta "18" y "18+".
- `Κ-12`, `+16`, `M/12` y `AP` no se reconocen. 24 películas y 337 episodios no tienen clasificación.

**Propuesta:** usar el filtro estricto en ambos lados, pasar "B" a PG-13, tratar NC-17 como +18 y añadir una lista de títulos permitidos o bloqueados a mano.

### 4.3 Datos incompletos

- 212 videos sin póster (205 son de Gumball y otras series sin ficha) y 262 sin imagen de fondo.
- 55 títulos sin sinopsis.
- 6 videos sin duración ni resolución: 2 de *House of Ashur*, 3 de *Malcolm* y *El aro* (2002). Conviene comprobar que abren.
- El póster de *1974: la posesión de Altair* es un enlace externo; sin internet no se ve.

### 4.4 Música

- 66 artistas escritos de varias formas: Salón Victoria / Salon Victoria, Babasónicos / Babasonicos, Héctor / Hector Lavoe.
- 509 grupos de posibles duplicados (unos 5.7 GB). Muchos son la misma canción en discos distintos: no borrar en automático.
- 1,008 canciones sin álbum, 105 géneros distintos y 352 en "Otros".
- Artistas dudosos: "01", "Grupo Kual?" y "ChekeDjVillanuevaVEVO".

## 5. Interfaz

Se revisó en un navegador, a 1360×860 y 375×812, con títulos reales y carátulas inventadas. Las apps nativas de Android, TV y Roku no se revisaron aquí.

### 5.0 Qué quedó hecho

- **Tarjetas:** letra y minuto de la canción correcta, portada a 1080 px, color tomado de la portada, versos que se eligen tocándolos, texto que se ajusta sin cortarse, álbum, Descargar y Compartir separados, textos en español.
- **Miniaturas:** tamaño grande (`?size=lg`), los mixes prueban otra canción si falta la portada, y las sagas otra película.
- **Fichas:** aplicar un resultado de TMDB cambia todos los campos; el buscador va primero; el PIN viaja solo en la cabecera; se ven duración, clasificación y resolución; ya no aparece "(tmdb-…)".
- **Música:** título en dos renglones, letra en vivo en su propia fila, botones de 44 px en el teléfono y logotipo cuando no hay portada.
- **Video en el teléfono:** todos los controles caben a 375 px.

**Pendiente (rediseño):** formato cuadrado, copiar imagen, pantalla completa en dos columnas en PC, guardar las imágenes de fondo en el servidor, texto alternativo, pantalla "Por revisar", y botones de ±10 s en video.

Lo que sigue es la revisión original, antes de corregir.

### 5.1 Tarjetas para compartir (`assets/js/lyrics-share.js`)

**Fallos**
1. **Letra de otra canción** [Reproducido]. Con el panel de letra abierto, si compartes una canción distinta a la que suena, la tarjeta lleva su título y su carátula, pero la letra de la que suena (línea 1469).
2. **Minuto de otra canción** [Reproducido]. El tiempo, la barra y los versos elegidos salen siempre de la que suena (línea 1510).
3. Si no suena nada, muestra "LIVE" y "HI-RES" en lugar del tiempo, con la barra al 45%.
4. Dice "HI-RES" aunque el archivo sea MP3, y "NOW PLAYING" aunque no esté sonando.
5. Portada borrosa: se dibuja a 720 px, pero el servidor la entrega a 360 (`routes/api.py:2582`).
6. Un verso largo se corta a los 3 renglones aunque sobre espacio.

**Mejoras**
- Sacar los colores de la portada. Hoy "Esmeralda" y "Neon" usan un acento fijo.
- Elegir los versos tocándolos en la letra, en vez de avanzar uno por uno.
- Mostrar el álbum y ajustar el tamaño de la letra al espacio.
- Formato cuadrado además del vertical.
- Botones separados: Compartir, Descargar y Copiar imagen. En PC, "Compartir" descarga sin avisar antes.
- Textos en español y sin "KRAKEN OS".

### 5.2 Miniaturas

- **Póster equivocado por número parecido** (fallo 24): `routes/api.py:2527` busca el ID como texto suelto, así que `tmdb-12` acepta un póster `..._1234.jpg`.
- **Un solo tamaño para todo:** 360 px en audio. Alcanza en listas, pero no en pantalla completa ni en tarjetas. Propuesta: `?size=` con 360 y 1080.
- **Las imágenes de fondo dependen de internet:** 664 de 676 títulos la piden a TMDB. Los pósters sí están guardados. Propuesta: guardarlas también.
- **Huecos negros:** un mix cuya canción no tiene portada queda en negro; las sagas sin imagen muestran un icono genérico. Propuesta: usar la portada de otra canción o película del grupo.
- Ninguna de las 67 imágenes de la portada de Música tiene texto alternativo.

### 5.3 Fichas de TMDB

- **Ficha mezclada:** al aplicar un candidato en el editor cambian título, año, sinopsis, nota e imágenes, pero se quedan reparto, director, géneros, clasificación, frase, saga y tráiler del título anterior (`assets/js/tag-editor.js:176`).
- La búsqueda de candidatos está al final del formulario. Debería ser lo primero, con vista previa del antes y el después.
- El PIN viaja en la dirección de esa búsqueda (`tag-editor.js:142`). Debe ir solo en la cabecera.
- La ficha no muestra duración, clasificación, resolución ni idiomas. Esos datos ya están en la base, salvo donde falten.
- Una serie sin ficha muestra el nombre crudo de la carpeta ("... WEB-DL Latino 1080p Serie..."), y las que sí tienen muestran "(tmdb-82728)" arriba. Propuesta: limpiar el nombre y ofrecer "Buscar ficha" ahí mismo.
- Falta una pantalla "Por revisar" con lo de la sección 4.

### 5.4 Reproductor de música

- **Barra inferior en PC:** a 1360 px el título queda en "Hooked On A Fe...", el artista en "Gee..." y la letra en vivo en "LE...", con espacio libre al lado. Propuesta: mover favorito, letra, descarga y compartir a la derecha, y dar ese espacio al texto.
- **Pantalla completa en PC:** una columna de unos 420 px; la letra queda abajo, fuera de vista. Propuesta: portada grande a la izquierda y letra o cola a la derecha.
- Abrir el panel de letra tapa el final de la barra de tiempo.
- El título se corta. Propuesta: dos renglones o desplazamiento.
- **Botones chicos en el teléfono:** anterior y siguiente miden 19×36 px; aleatorio, repetir, favorito y cola, entre 18 y 24 px de ancho. Lo cómodo son 44×44.

### 5.5 Reproductor de video web

- **Controles fuera de pantalla en el teléfono** [Reproducido]: a 375 px, episodios, ajustes, ventana flotante y pantalla completa quedan a la derecha del borde (de 409 a 617 px). No se puede poner pantalla completa ni cambiar ajustes con el teléfono vertical. Afecta al navegador; la app de Android usa su propio reproductor.
- Propuesta: en vertical dejar reproducir, tiempo, ajustes y pantalla completa, y pasar el resto a un menú.
- El título repite lo mismo dos veces y se corta. Mostrar "Serie · T1:E3 · Título" o solo la película.
- Añadir botones de ±10 s y el título arriba.

## 6. Qué sigue

1. Recompilar la app de Mac y la APK con un número de versión nuevo, y probar en teléfono, TV y Roku.
2. Usar "reparar clasificaciones" con la app ya recompilada.
3. El rediseño pendiente de 5.0.

## 7. Reglas para la próxima sesión

- No tocar `/Volumes/NAS EDER`, `/Volumes/Kingston` ni la carpeta de datos de Kraken. La lectura de `kraken.db` fue una excepción pedida para esta revisión.
- No cerrar ni reiniciar la app instalada. No ejecutar `tests/test_new_features.py`.
- Probar con `HOME`, `KRAKEN_APPDATA_DIR` y `KRAKEN_MEDIA_PATH` temporales y `venv/bin/python`.
- Sin commit ni push sin permiso.
- En Android, instalar encima con `adb install -r -d`; nunca desinstalar.

## 8. Corrección de la base (26-12-2026)

Respaldo previo: `/Volumes/NAS EDER/Kraken Media/kraken.db.bak_titulos_20261226_000145`

**Corregido y con candado:** Gumball T2 a T6 (204 episodios, ficha 37606), *Dragon Ball Super Beerus Lat* (5, ficha 62715), *Temporada de Zopilotes* (ahora película, sin sinopsis ni póster) y *Landlock* (2, solo el título).

**Segunda tanda, también con candado** (16 videos). Respaldo previo: `/Volumes/NAS EDER/Kraken Media/kraken.db.bak_titulos_20261226_021239`

| Título | Ficha | Nota |
|---|---|---|
| *Obi-Wan Kenobi* (6) | serie 92830 | |
| *Las cintas de Charles Manson* (3) | serie 330320 | |
| *It (Eso)* (1990) | datos de la miniserie 19614 | Sigue como película y sin número: como película, 19614 es otro título |
| *The Image* (1975) | película 67018 | NC-17, marcada +18 |
| 3 cortos de *Rick and Morty* | especiales T0 E20, E22 y E23 de la serie 60625 | Sin número, como películas, con el póster de la serie |
| *Pancho Villa toma Zacatecas*, *La Boquilla* | no están en TMDB | Solo título y año; falta sinopsis y póster |

Pósters nuevos en `thumbnails/`: `poster_tv_92830`, `poster_tv_330320`, `poster_tv_19614` y `poster_movie_67018`. `poster_movie_90164` quedó sin uso.

**Candado:** la versión instalada lo respeta al escanear y al etiquetar en automático (revisado en su código).

**Queda:** decidir si se borra una de las dos copias de *Los ríos de color púrpura 2*, y la música de 4.4.

**Regla del usuario (26-12-2026): mandan los números TMDB del nombre de carpeta y archivo; los puso a mano.** Las propuestas de 4.1 que los contradicen quedan anuladas. *Darwin's Yearbook* (155, ficha 104987) y `Caníbales (1988)` (171424) volvieron a su estado anterior. Respaldo previo a devolverlas: `/Volumes/NAS EDER/Kraken Media/kraken.db.bak_titulos_20261226_021433`

Los números de los 3 cortos de *Rick and Morty* son de IMDb (en TMDB dan 404); su ficha se obtuvo a partir de ellos. Los demás videos con número en la ruta coinciden con su ficha.
