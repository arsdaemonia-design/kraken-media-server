# Auditoría de Kraken: descargas, offline, APIs, miniaturas y metadatos

> ## Estado al 25-12-2026: corregidos los 36 fallos
> Sin commit. La app de `/Applications` no los tiene hasta recompilarla; los de Android necesitan una APK nueva. Las líneas citadas abajo son las de antes de corregir.
>
> | Fallos | Qué cambió |
> |---|---|
> | 1 | `mover_archivo` responde 409 si el destino ya existe |
> | 2 | `_authorize_media_access` (media.py) ignora mayúsculas, `//` y forma Unicode, cubre subtítulos y HLS, y niega si la BD falla. Un archivo que aún no está en la biblioteca solo lo abre admin, PIN o el equipo local |
> | 3 | Todos los PIN pasan por límite: `_master_pin_error` (acciones) y `_check_header_master_pin` (PIN adjunto en cada petición; cuenta solo PIN malos distintos) |
> | 4, 5 | TMDB: errores no se guardan ni se cachean; películas y series separadas (`tmdb_group_filter`); candado respetado; pósters `poster_tv_` / `poster_movie_` |
> | 6 a 9 | Una descarga a la vez (409), cancelar es definitivo, cada elemento falla por separado, y todo se baja en `.kraken_dl_*` y se mueve al terminar |
> | 10, 11 | `sw.js`: lo descargado suena si falla la red aunque el Modo Offline esté apagado; una actualización a medias no se instala |
> | 12, 13 | Android: "Quitar" borra el archivo y la copia buena se conserva hasta tener la nueva |
> | 14 | Primer arranque solo desde el equipo o la red local |
> | 15 | QR: hace falta `poll_token`. Sin él (apps ya instaladas) solo se acepta la misma IP que pidió el código |
> | 16 | El escaneo respeta el candado en audio y reconoce archivos movidos fuera de Kraken |
> | 17 a 36 | Tabla completa en `SESION_AUDITORIA_CORRECCIONES_Y_UI_2026-12-25.md`, sección 3 |
>
> **Comprobado:** reproducciones repetidas en servidor aislado, 98 pruebas de `tests/` (sin `test_new_features.py`) y compilación Kotlin de TV y teléfono.
> **Sin comprobar:** teléfono, TV, Roku, navegador real, YouTube y TMDB reales.
> **Límites conocidos:** la app Android sigue pidiendo la imagen del QR a api.qrserver.com (el código solo ya no da la sesión); un archivo movido *y* renombrado después de editarse puede perder su ficha; lo que "Quitar" dejó antes en el teléfono no se limpia solo.


Fecha: 2026-12-25. Base: v5.0.2.44.19, con los cambios sin commit de la carpeta. No se modificó código.

**Cómo se probó.** Servidor cargado con `HOME`, `KRAKEN_APPDATA_DIR` y `KRAKEN_MEDIA_PATH` temporales, `venv/bin/python` y la red bloqueada. "Remoto" es una petición con cabecera `CF-Connecting-IP`, como llegan por el túnel de Cloudflare. yt-dlp y TMDB se sustituyeron por respuestas simuladas. `sw.js` y una función de `offline.js` se ejecutaron en Node.

**Etiquetas.** [Reproducido] = se ejecutó y falló. [Lectura] = se ve en el código, pero no se ejecutó. Todo lo de Android es lectura, porque no compilé ni usé un teléfono.

**Sin cubrir.** No corrí la suite de `tests/`, no probé en TVs, teléfono ni Roku, y no miré la base de datos real.

---

## Crítica

### 1. Mover un archivo puede destruir otro con el mismo nombre [Reproducido]
- `routes/api.py:1958` (`mover_archivo`)
- **Reproducir:** tener `A2/s.mp3` y `B2/s.mp3` en la biblioteca y mover el primero a `B2`. Responde 400 "UNIQUE constraint failed", devuelve `A2/s.mp3` a su sitio y `B2/s.mp3` ya no existe. Si el destino no está en la base de datos, responde `ok` y lo reemplaza.
- **Causa:** `rename` sobrescribe en silencio, y la marcha atrás no puede recuperar lo borrado.
- **Corrección:** si el destino existe, responder 409 y no tocar nada.

### 2. El bloqueo +18, los ocultos y el Modo Niños se saltan cambiando la ruta [Reproducido]
- `routes/media.py:96-100` y `131`; `routes/hls.py:953`
- **Reproducir:** con sesión de un usuario en Modo Niños, `/descargas/Video/adult.mkv` da 403. `/descargas/Video/ADULT.MKV` y `/descargas/Video//adult.mkv` dan 200 con el archivo completo. También pasa con ocultos y en `/api/audio/stream`. En `/api/hls/play` la variante pasa el control y llega al análisis del video (mi archivo de prueba no era un video real).
- **Causa:** la base de datos compara texto exacto, pero el disco de Mac ignora mayúsculas. Si no encuentra la fila, permite el acceso. También lo permite si la base de datos da error (probado con "database is locked").
- **Corrección:** resolver la ruta real, buscar sin distinguir mayúsculas y con Unicode normalizado, y negar cuando no haya fila o haya error. La excepción serían los archivos recién descargados y solo para administrador o acceso local.

### 3. El PIN maestro se puede adivinar sin límite de intentos [Reproducido]
- `routes/api.py:4023`, `7496`, `7582` y `routes/media.py:74-76`
- **Reproducir:** 30 PIN malos seguidos, remoto y sin sesión, en `/api/duplicates/scan`, `/api/enrich_video_metadata`, `/api/update_video_ratings` y `/descargas/x?pin=`. Siempre 401, nunca bloqueo, y el bueno se acepta. En `/mover_archivo` el bloqueo sí salta tras 5 fallos.
- **Mismo código, sin probar:** `routes/api.py:4107`, `6639`, `6669`, `6855` y `8243`.
- **Por qué importa:** el PIN de fábrica tiene 4 dígitos (10 000 combinaciones) y permite borrar archivos.
- **Corrección:** usar `_verify_master_pin_with_ratelimit` en todas.

---

## Alta

### 4. Un error de TMDB se guarda como si fuera un resultado bueno [Reproducido]
- `services/video_tagger.py:109` y `136`; escritura en `routes/api.py`, `auto_tag_library_videos`
- **Reproducir:** serie ya etiquetada, sin póster de carpeta, y TMDB respondiendo 429. Tras el auto-tag, un episodio pierde ID, título, sinopsis, clasificación y director, y el resumen dice `found: 1`. El error queda en memoria hasta reiniciar.
- **Corrección:** comprobar el código HTTP y que venga `id`; no guardar ni cachear errores.

### 5. Películas y series con el mismo número de TMDB se mezclan, y se ignora el candado [Reproducido]
- `services/video_tagger.py:1082`; mismo patrón en `routes/api.py:7206`, `7631` y `10716`
- **Reproducir:** una película y una serie con ID 1399, más una fila con candado y director propio. Tras el enriquecimiento, las tres quedan con el director, el reparto y la nota de la serie.
- **Causa:** en TMDB, el ID de película y el de serie son numeraciones distintas. El `UPDATE` filtra solo por número.
- **Alcance:** corre solo, al arrancar el servidor.
- **Corrección:** filtrar también por tipo y por `metadata_locked = 0`. Separar los archivos `poster_<id>.jpg` por tipo.

### 6. Cancelar una descarga se puede deshacer solo [Reproducido]
- `routes/api.py:3254-3256`
- **Reproducir:** cancelar una lista de 3 y enviar `/descargar` con un PIN incorrecto, incluso remoto y sin sesión. Responde 401, pero la lista cancelada continúa y se bajan las 3.
- **Corrección:** borrar la señal de cancelar después de validar el PIN, y que cada trabajo tenga la suya.

### 7. Dos descargas a la vez se pisan [Reproducido]
- `routes/api.py:3252`
- **Reproducir:** iniciar una lista lenta y luego otra. La primera sigue bajando, pero la pantalla marca `active: False` y mezcla los completados (`[0, 0, 1]`).
- **Corrección:** cola con un trabajo activo, o responder 409 si ya hay uno.

### 8. Un elemento mal formado deja la descarga "en curso" para siempre [Reproducido]
- `routes/api.py:3396`
- **Reproducir:** `items: [{"url": 123}]`. El hilo muere y `active` no vuelve a `False`.
- **Corrección:** meter esas líneas en el `try` por elemento y añadir un `finally` general.

### 9. Una descarga cortada deja trozos que entran en la biblioteca [Reproducido]
- `routes/api.py:3370`
- **Reproducir:** cortar un video a mitad. Quedan `Peli X.f137.mp4` y `Peli X.f140.m4a`, y el escaneo los agrega como títulos.
- **Además:** la limpieza borra imágenes ajenas que empiecen igual. `Peli Y.poster.jpg` y `Peli Y.fanart.png`, puestas a mano, desaparecieron.
- **Corrección:** descargar en una carpeta temporal por trabajo y mover solo el archivo final.

### 10. Lo descargado en la web no suena sin red si no se activó antes el Modo Offline [Reproducido]
- `sw.js:200`
- **Reproducir:** canción en caché, red caída, interruptor apagado: "Failed to fetch". Con el interruptor encendido, 200.
- **Corrección:** si la red falla, buscar en lo descargado. En Android no aplica: el reproductor prueba primero el archivo local.

### 11. Actualizar con mala conexión rompe la app sin red [Reproducido]
- `sw.js:104` y `128`
- **Reproducir:** instalar una versión nueva fallando 2 de cada 3 archivos. Se guardan 16, se borra la caché anterior completa y sin red `state.js` da 504.
- **Además:** los iconos (`webfonts`) no están en la lista inicial.
- **Corrección:** exigir los archivos esenciales para instalar y conservar la caché vieja hasta tener la nueva completa.

### 12. Android: "Quitar" no borra el archivo [Lectura; hash comprobado aparte]
- `KrakenOfflineManager.kt:505`
- **Qué pasa:** el archivo se guarda con el hash de `Audio/a.mp3`, pero al quitar se busca el hash de la URL completa. Calculé ambos y no coinciden. La canción sale de la lista y sigue ocupando espacio.
- **Corrección:** `candidateKeys(relPath)`. Conviene una limpieza única de los que ya sobran.

### 13. Android: borra la copia buena antes de tener la nueva [Lectura]
- `KrakenOfflineManager.kt:292`
- **Qué pasa:** si el tamaño difiere más de 64 KB del registrado, por ejemplo tras cambiar la carátula, elimina el archivo local y luego descarga. Si falla, la canción se pierde.
- **Corrección:** quitar ese borrado. La función ya baja a `.tmp` y reemplaza al final.

### 14. Primer arranque abierto a cualquiera [Reproducido]
- `routes/api.py:6481`
- **Reproducir:** sin administrador creado, un `POST` remoto a `/api/setup/firsttime` crea una cuenta de superadministrador y devuelve su token.
- **Alcance:** solo mientras no exista un administrador. En un servidor ya configurado responde 403.
- **Corrección:** aceptar solo conexiones locales, o un código mostrado en la pantalla del servidor.

### 15. El inicio con QR entrega la sesión a quien tenga el código [Reproducido]
- `routes/tv_api.py:1415`; `LoginActivity.kt:189`
- **Reproducir:** aprobar un código y consultar `/api/tv/qr/poll?code=...` desde otra IP y sin `poll_token`. Devuelve el token de sesión.
- **Además:** la app de TV envía la dirección con el código a `api.qrserver.com`, un tercero, para dibujar el QR [Lectura].
- **Corrección:** exigir `poll_token` siempre y generar el QR en el dispositivo. Antes hay que revisar que TV y Roku ya lo envíen.

### 16. El escaneo pisa ediciones manuales [Reproducido]
- `services/library.py:193` y `530`
- **Reproducir (WAV):** editar título y artista responde `ok`; tras el siguiente escaneo vuelve a "w / Desconocido".
- **Reproducir (candado):** una canción con `metadata_locked = 1` también se sobrescribe con las etiquetas del archivo.
- **Reproducir (mover en Finder):** la fila se borra y se crea otra. Se pierden reproducciones (42 pasó a 0) y candado.
- **Corrección:** respetar el candado en audio, activarlo al editar y reconocer archivos movidos por tamaño y duración antes de borrar la fila.

---

## Media

### 17. Títulos mutilados al indexar [Reproducido]
- `services/metadata.py:259`
- `Birthday` queda `Birtay`, `Withdrawal` queda `Witrawal`, `Left. Right` queda `Le Right`. Quita "HD" y "ft." dentro de palabras.
- **Corrección:** exigir palabra completa y reescanear los afectados.

### 18. Editar una serie cambia otras de nombre parecido [Reproducido]
- `routes/api.py:9602`; mismo patrón en `9566`, `15125` y `15193`
- Guardar `Show_A` también cambió `ShowXA`, porque `_` es comodín en SQL.
- **Además:** los campos que no se envían quedan vacíos, y la edición por lotes responde `metadata_locked: true` sin poner el candado.
- **Corrección:** escapar `_` y `%`, tocar solo lo enviado y guardar el candado de verdad.

### 19. Películas y series mal reconocidas [Reproducido en la detección]
- `services/video_tagger.py:632`, `653-656` y `692-693`
- `Un dia muy especial`, `9`, `12 - Monkeys` y `007 Skyfall` se toman como series.
- `Blade Runner 2049.mkv` se busca como "Blade Runner" con año 2049.
- `Doramas/Goblin` busca "Doramas". `The Tempest` y `24` se quedan sin nombre.
- **Además [Lectura]:** se acepta el primer resultado de TMDB sin comparar título ni año (`video_tagger.py:35-70`).
- **Corrección:** decidir por carpeta antes que por nombre, ampliar la lista de categorías y puntuar título y año.

### 20. `/api/auto_tag_video` siempre falla y deja la base bloqueada [Reproducido]
- `routes/api.py:6792`
- Da 500 porque `video_metadata` no tiene la columna `tmdb_rating`. La conexión queda abierta y la siguiente escritura dio "database is locked".
- **Alcance:** no encontré ninguna pantalla que use esta ruta.
- **Corrección:** crear la columna y cerrar la conexión en un `finally`, o retirar la ruta.

### 21. `/api/update_video_ratings` da error en cada video [Reproducido]
- `routes/api.py:7552-7554`
- Usa `.get()` sobre una fila de SQLite. Tampoco encontré pantallas que la usen.
- **Corrección:** `video['tmdb_title']`.

### 22. Sin red, la ficha del artista se vacía por 30 días [Reproducido]
- `services/artist_metadata.py:497`
- Una biografía guardada y vencida se reemplaza por texto vacío, y ese vacío cuenta como válido 30 días.
- **Corrección:** si todas las fuentes fallan, conservar lo anterior y reintentar pronto.

### 23. Las TVs no ven carátulas nuevas [Reproducido]
- `routes/tv_api.py:781`, `811`, `1105` y `1126`
- Tras cambiar un póster, la web muestra el nuevo y la TV el viejo. Si una canción no tenía carátula, o el archivo no estaba disponible en ese momento, la TV recibe 404 hasta reiniciar.
- **Corrección:** comparar la fecha del original, borrar las copias al cambiar la carátula y no recordar fallos de disco.

### 24. Carátulas equivocadas [Reproducido]
- `routes/api.py:2470` y `2512`
- `tmdb-12` muestra `Otra_1234.jpg`. `S01E01.mkv` de dos series distintas muestra la misma imagen si existe `S01E01.jpg`. `Halo (2003)` toma `Halo_555.jpg`.
- **Corrección:** comparar el ID completo y usar la ruta, no el nombre suelto.

### 25. Un video dañado o ausente relanza FFmpeg en cada visita [Reproducido]
- `routes/api.py`, `caratula()`
- 3 peticiones lanzaron FFmpeg 6 veces, también con un archivo inexistente. Cada petición puede ocupar hasta 35 s uno de los 4 turnos.
- **Corrección:** comprobar que existe y recordar el fallo unos minutos.

### 26. Información visible sin iniciar sesión, desde fuera [Reproducido]
- `routes/api.py:7834`: `/api/auth/users` lista correos, roles y quién es administrador. La pantalla de inicio puede depender de esto.
- `routes/api.py:1521` y `1678`: `/historial` y `/api/stats`.
- `routes/api.py:4235`: `/api/radio/artist/...` incluye rutas de canciones ocultas.
- `routes/api.py:9328`: `/api/tmdb/details` muestra la clave de TMDB dentro del error cuando falla la red.
- **Corrección:** pedir sesión, no enviar correos en la lista pública, filtrar ocultos y devolver errores genéricos.

### 27. El historial de descargas se pierde o miente [Reproducido]
- `utils.py:21-33`: un `historial.json` cortado se lee como vacío y la siguiente descarga lo reemplaza (8 entradas pasaron a 1).
- `routes/api.py:1866`: el borrado masivo no lo limpia, así que lo borrado sigue como "ya descargado".
- `assets/js/downloader-tools.js:711`: "Olvidar" llama a `/borrar_historial`, que no existe (404).
- **Corrección:** guardar con archivo temporal y reemplazo, limpiar al borrar y crear la ruta.

### 28. Android: otros riesgos offline [Lectura]
- `KrakenOfflineManager.kt:247`: puede elegir un `.tmp` a medio bajar como si fuera la canción.
- `KrakenOfflineManager.kt:434`: "verificar" borra los `.tmp` de descargas activas.
- **Corrección:** excluir `.tmp` y no limpiar mientras haya descargas.

---

## Baja

29. **Descarga web colgada** [Reproducido], `assets/offline.js:513`: el límite de tiempo se cancela al llegar las cabeceras. Con límite de 1 s seguía colgada a los 6 s, y ya no se puede cancelar. Mantenerlo hasta terminar el contenido.
30. **Playlist offline recortada** [Lectura], `assets/offline.js:1397`: repetir la descarga y cancelar guarda solo las pistas procesadas. Unir con la lista anterior.
31. **Mover pierde el favorito** [Reproducido], `routes/api.py:1972`: `user_favorites` conserva la ruta vieja. Actualizarla en la misma operación.
32. **Duplicados** [Reproducido], `routes/api.py:3457`: bajar de nuevo lo mismo crea "Rep - Canal.m4a" junto a "Rep.m4a". Comparar el ID de origen.
33. **Nombres problemáticos** [Reproducido], `utils.py:35`: `.hack` se guarda, pero `/descargas` lo bloquea con 403; 300 letras hacen fallar la descarga. Quitar puntos iniciales y limitar el largo.
34. **"Guardado" que no se guardó** [Reproducido], `routes/api.py:2100` y `2078`: editar un MP3 de solo lectura responde `ok`. `update_cover` metió texto como carátula y contó un archivo inexistente. Informar los fallos y validar la imagen.
35. **`/historial?limit=abc` da 500** [Reproducido], `routes/api.py:1521`. Validar el número.
36. **El inicio de sesión revela qué cuentas existen** [Reproducido], `routes/api.py:8479`: 404 si no existe y 401 si la clave es mala. Usar el mismo mensaje.

---

## Descartado al probar
- Listar la carpeta de miniaturas en cada fallo: 7 ms con 5000 archivos. No urge.

## Orden sugerido
1. Puntos 1, 2 y 3: pérdida de archivos y permisos. Cambios pequeños.
2. Puntos 4, 5, 16, 17 y 18: dejan de dañar metadatos. Conviene respaldar `kraken.db` antes.
3. Puntos 6 a 9 y 27: descargas.
4. Puntos 10 a 13 y 28: offline. Android necesita un APK nuevo.
5. El resto.
