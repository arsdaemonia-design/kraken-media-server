# Sesión: rediseño de las TVs y revisión de reproductores (v5.0.2.44.19)

**Fecha:** 25 de diciembre de 2026
**Versión de partida:** 5.0.2.44.17 (Roku build 43)
**Versión final:** 5.0.2.44.19 (Roku build 46)
**Continúa a:** [RESUMEN_CONVERSACION_2026-12-25.md](RESUMEN_CONVERSACION_2026-12-25.md) y [PLAN_AMPLIACION_Y_MODO_SALA_2026-12-25.md](PLAN_AMPLIACION_Y_MODO_SALA_2026-12-25.md)

Este documento explica qué se cambió, por qué, cómo se comprobó y qué queda sin comprobar. La última sección es el punto de partida para revisar descargas, offline, APIs, miniaturas y metadatos.

---

## 1. Estado al cerrar la sesión

| Sistema | Versión | Archivo | Estado |
| :--- | :--- | :--- | :--- |
| Servidor, web y escritorio (macOS Apple Silicon) | 5.0.2.44.19 | `dist/Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.19.dmg` | Generado. **Falta instalarlo**: la Mac sigue usando la 5.0.2.44.17 |
| Android TV | 5.0.2.44.19-tv (código 20019) | `KrakenTV.apk` | La TV tiene la 5.0.2.44.18, con el mismo código: en la .19 solo cambia el número |
| Teléfono Android | 5.0.2.44.19-mobile (código 10019) | `KrakenMobile.apk` | Generado. **Falta instalarlo y probarlo en un teléfono** |
| Roku | 5.0.46 | `KrakenRoku.zip` | **Instalada y probada** en la TV: el audio cambia y los saltos arrancan donde deben |

**El orden importa:** el `.dmg` es también el servidor que alimenta las TVs. Los arreglos de conversión de video, duraciones y mixes no llegan a ningún dispositivo hasta instalarlo.

### Cómo instalar

1. **Mac:** cierra Kraken, abre el `.dmg` y arrastra la app a Aplicaciones, reemplazando la anterior.
2. **Roku:** enciende la TV y ejecuta el instalador. Pide la contraseña de desarrollador y no la guarda.

   ```bash
   bash KrakenRoku/instalar_roku.sh
   ```

   Si la TV cambió de IP, se añade al final: `bash KrakenRoku/instalar_roku.sh 192.168.68.XX`.
3. **Teléfono:** instala `KrakenMobile.apk` encima de la versión actual. **No desinstales antes:** se perdería la música offline.
4. **Android TV:** es opcional, porque la .18 instalada funciona igual.

---

## 2. Respaldo

- Al empezar, `KrakenRoku/` y `KrakenTV/` nunca se habían guardado en git, y casi todo lo hecho desde la 5.0.2 estaba sin commit.
- Se creó el commit local `7b8fe8f` en la rama `respaldo/v5.0.2.44.17`. No se subió a GitHub.
- **Todo lo descrito en este documento es posterior a ese commit y sigue sin guardar en git.**

---

## 3. Android TV

### Por qué no aparecían Sala ni Compartir
- **Compartir** estaba oculto a propósito en la versión de TV.
- **Modo Sala** nunca se había hecho en el reproductor nativo.
- Ahora el reproductor tiene Audio, Subtítulos, Calidad, Sala, Compartir (con código QR) y Siguiente episodio.

### Diseño nuevo
Inspirado en Moonfin, con el negro OLED, el verde esmeralda y el logo de Kraken. No se copió código ni gráficos de ese proyecto.
- Menú de iconos arriba, arte a pantalla completa y filas de pósters.
- Fichas de película y serie, reproductor de video y reproductor de música rediseñados.
- El foco siempre es blanco; el verde queda para la marca y los estados activos.
- Mezclas de música renombradas: "Reproducir todo", "Para ti hoy" y "Radio Kraken".

### Fallos corregidos
- La app no detectaba el final: la música no avanzaba y los episodios se quedaban en el último cuadro.
- Se perdía el lugar en la cuadrícula al volver de un video.
- El foco saltaba a otra fila.
- Las películas terminadas se reanudaban en el último segundo.
- Aparecía "null" en los datos y había etiquetas cortadas.
- La barra de música salía deformada.

### Comprobado en la TV real
Inicio, fichas, buscador, Sinapsis, video, música con letra, Salas y cuenta, sin cierres inesperados. **No se llegó a crear una sala ni un enlace para compartir desde la TV.**

Archivos principales: `NativeTvHomeView.kt`, `PlayerActivity.kt`, `SeriesDetailActivity.kt`, `KrakenApi.kt`, `PlayerQueue.kt`, y los nuevos `TvUi.kt`, `CinemaRoom.kt` y `QrCode.kt`.

---

## 4. Roku

### Los 7 fallos de la auditoría inicial (builds 44 y 45)
1. La segunda fila de pósters salía cortada en Inicio.
2. Al pulsar Atrás mientras cargaba un video, este podía arrancar oculto y seguir sonando.
3. El avance podía guardarse en la película equivocada.
4. Al cerrar un video se perdía el lugar y se volvía a Inicio.
5. OST Nerd no pasaba de la primera página.
6. El foco desaparecía al elegir el filtro "Playlists" en Música.
7. El botón Atrás nunca salía de la app.

### También en esas builds
- Mismo diseño que Android TV, con nuevo reproductor de música y sin cajas cuadradas en episodios, acceso y Sinapsis.
- Siguiente episodio automático y selector de calidad.
- La búsqueda incluye música y siempre empieza vacía.
- Se puede **entrar** a Salas desde la lista o con código. **No se pueden crear salas desde la Roku.**
- Sinapsis enviaba opciones que el servidor no reconocía.
- La música podía saltar de canción sin fin si todas fallaban.

### Audio y adelantar (build 46, probado en la TV)

**Cambiar de inglés a latino no hacía nada.** La consola de la TV mostró que se elegía la opción 1 pero se pedía la pista 0. El servidor enviaba bien los números; se perdían dentro de la app. Ahora la app usa la posición en la lista, que es como el servidor numera las pistas. El mecanismo exacto por el que se perdía el número no quedó demostrado.

**El video se atascaba al adelantar.** Había dos causas:
- La Roku trataba el video en conversión como una emisión en directo y empezaba varios segundos más adelante de lo pedido.
- Al pulsar otra vez mientras cargaba, calculaba el salto desde el segundo 0.

Qué hace ahora:
- Recuerda el punto pedido mientras carga y corrige el arranque si la TV se adelanta.
- Salta al instante si esa parte ya está convertida. Si la TV no responde en 7 segundos, reinicia el video en ese punto.
- Al mantener pulsado, avanza a pasos de 15, 30 y 60 segundos.

**Comprobado en la TV** con "Mentes peligrosas" (4 pistas de audio):
- La consola mostró la pista correcta en cada cambio, y el usuario confirmó que se oye el idioma elegido.
- Tres saltos (a 9:41, 10:52 y 9:53) arrancaron en el punto pedido, y después siguió 5 minutos y medio sin pausas de carga.
- **Sin comprobar:** el salto instantáneo dentro de lo ya cargado. En la consola (puerto 8085) aparece como `salto directo a`.

### Instalador
`KrakenRoku/instalar_roku.sh` espera a que la TV responda, comprueba la contraseña antes de enviar y avisa del resultado. El comando `curl` anterior fallaba a mitad del envío.

---

## 5. Búsqueda atrapada (web y escritorio)

**Problema:** al buscar en música o video, los resultados viejos podían aparecer encima de otra vista.

**Causa:** las respuestas que llegaban tarde se dibujaban aunque ya se hubiera cambiado de sección, y el texto del buscador seguía filtrando sin que se notara.

**Solución:** cada vista tiene ahora un número (`krkBeginView` en `state.js`). Si la vista cambió, la respuesta se descarta. El buscador se vacía al cambiar de sección (`krkResetSearchInputs`).

---

## 6. Reproductor de video (ArtPlayer)

Afecta a la web, el celular y la app de escritorio. Todo en `assets/js/video-player.js`.

| Problema | Causa | Solución |
| :--- | :--- | :--- |
| En los MP4, volver al audio original congelaba el video en 0:00 y sin sonido | El reproductor de la conversión seguía conectado al volver al archivo original | `prepareStreamSwitch` lo desconecta antes de cambiar |
| En la app de escritorio, cambiar de calidad podía perder el segundo en que ibas | ArtPlayer regresa a 0 en cada cambio y el código corregía demasiado tarde | `switchStreamTo` comprueba que el video quede en el segundo pedido |
| Tras una reconexión podía volver el audio inicial | Se enviaba la primera pista y no la elegida | Se envía la pista elegida |
| El ajuste de subtítulos del usuario se borraba al saltar o cambiar de pista | Siempre se ponía en 0 | Solo se toca el ajuste automático |

**Añadido al reproductor:**
- Menú en español.
- Proporción de imagen y ajuste de sincronía de los subtítulos.
- Barra de progreso mínima cuando se ocultan los controles.
- Bloqueo de pantalla en el celular.

**Comprobado** con un MP4 y un MKV de 10 minutos con dos pistas de audio de tono distinto:
- **WebKit** (el motor de la app de escritorio): los dos archivos, 14 pasos correctos entre audio, calidad y saltos.
- **Chromium:** los dos archivos completos, midiendo el tono para confirmar la pista. El MKV se probó directamente con la app empaquetada en el `.dmg`.

---

## 7. Conversión de video en el servidor (HLS)

Archivo: `routes/hls.py`.

- **Tirones en conversiones lentas:** el servidor medía la distancia desde donde *empezó* la conversión y no desde donde *iba*. Tras los primeros 20 segundos, pedir el trozo siguiente podía reiniciar FFmpeg. Ahora mide desde el último trozo escrito (`_encoder_head`) y espera si está cerca. Un salto lejano sigue reiniciando la conversión en ese punto, como debe.
- **"Sesión expirada" en pausas largas:** al terminar la conversión, el servidor respondía que la sesión ya no estaba viva y el reproductor dejaba de mantenerla. Ahora se distingue entre "la conversión terminó" y "la sesión existe".

Afectaba a la web, el escritorio y Android TV. La prueba nueva `tests/test_hls_encoder_window.py` cubre los dos casos, y falla si se quita el arreglo de los tirones.

### Duraciones infladas
El servidor guardaba la duración que informaba el reproductor, que durante una conversión puede ser mayor que la real: por ejemplo, 36 minutos en un episodio de 23. Ahora manda la duración del archivo (`routes/api.py` y `routes/tv_api.py`).

---

## 8. Reproductor de música y podcasts

Archivo: `assets/js/audio-player.js`.

- **Canciones cortadas al final:** el fundido se adelantaba 2,5 segundos aunque no pudiera mezclar. Ahora solo actúa entre canciones y cuando el navegador lo permite.
- **Podcasts y audiolibros:** ya no se cortan antes del final, y al terminar el último episodio no empieza a sonar música.
- **Avance de podcast equivocado:** al pasar de un episodio a otro, el avance del primero podía guardarse en el segundo.
- **Aleatorio:** repetía canciones antes de haber puesto todas. Ahora recorre la cola completa sin repetir.
- **Silenciar:** se perdía al pasar de canción, porque se alternan dos reproductores y solo se silenciaba uno.
- **Quitar la primera canción de la cola:** se saltaba la siguiente.
- **Listas grandes:** se cargan 50 canciones y el resto un segundo después. Si en ese momento se elegía otra música, el resto se mezclaba en la cola nueva. *Corregido por lectura del código; no hay prueba específica.*

**Comprobado en el navegador:** paso de una canción a otra, aleatorio, silencio, quitar de la cola, y podcasts que retoman donde iban y llegan hasta el final.

---

## 9. Mixes

Archivos: `assets/js/dynamic-music.js`, `assets/js/library-render.js` y `services/library.py`.

- **Estables durante el día:** antes cambiaban cada vez que se redibujaba la pantalla.
- **Cambian a medianoche local:** usaban la hora universal, así que en México cambiaban por la tarde.
- **Más variados:** hay un tope de canciones por artista y nunca suenan dos seguidas del mismo si hay variedad. Se verificó con 2,000 mixes simulados.
- **Top 50 real:** ordenaba primero por favoritas y luego por reproducciones. Ahora manda el número de reproducciones.
- **Mix de Favoritas:** la tarjeta prometía las de la sección y reproducía las de toda la biblioteca.
- **Arranque más rápido:** para armar un mix se recorre la biblioteca una sola vez, no una vez por canción.
- **Copia vieja en el navegador:** varios archivos conservaban una etiqueta de versión antigua, y los navegadores habrían seguido usando los mixes anteriores. Ahora todas las etiquetas llevan 5.0.2.44.19.

---

## 10. Interfaz web y de escritorio

- Botones y filtros con forma de píldora, y un solo color de marca.
- Las cuatro cajas de estadísticas pasaron a ser una sola línea.
- Avisos más discretos, con un máximo de dos a la vez.
- El año ya no se repite en los títulos.
- Títulos de episodio legibles en el celular.
- Carátula de respaldo en el reproductor cuando falta la original.

---

## 11. Pruebas

- **98 pruebas en 15 suites**, todas correctas, con carpetas temporales y sin tocar la biblioteca real.
- `test_beta_social_remote` ya fallaba en el respaldo, porque buscaba el número de versión escrito de otra forma. Se actualizó esa comprobación.
- `tests/test_new_features.py` **no se ejecutó**, por la regla del proyecto. Su `test_04` espera un error 400 al compartir video, algo que ahora está permitido, así que previsiblemente fallará.
- **App empaquetada:** arrancó aislada, con la versión correcta y con los mismos archivos que el código fuente. El `.dmg` pasó la verificación de macOS. No se probó su ventana: se usó desde el navegador.
- Roku no tiene compilador en esta Mac. El código pasa un validador propio, que revisa la estructura y las referencias, no el comportamiento.

---

## 12. Lista para probar

**Mac, después de instalar el `.dmg`**
- [ ] Película con dos audios: cambiar a latino, volver a inglés y comprobar que sigue en el mismo segundo.
- [ ] Cambiar a 720p y volver a Original a mitad de película.
- [ ] Pausar más de 10 minutos y continuar.
- [ ] Buscar una canción, pasar a Video y comprobar que no queda nada de la búsqueda.
- [ ] Reproducir un mix y activar Aleatorio.

**Roku (build 46 instalada)**
- [x] Cambiar de inglés a latino.
- [x] Adelantar y retroceder.
- [ ] Dejar correr un minuto y retroceder 15 segundos: debe ser casi inmediato.
- [ ] Mantener pulsado adelantar.
- [ ] Entrar a una sala con código.

**Android TV**
- [ ] Crear una sala.
- [ ] Compartir una película con el QR.

**Teléfono**
- [ ] Instalar encima y comprobar que la música offline sigue ahí.

---

## 13. Pendientes conocidos

- **Clave en GitHub:** `.kraken_secret` está en el historial del repositorio. Esta Mac usa otra, pero una instalación de Windows pudo heredarla. Conviene cambiarla.
- **Guardar en git** todo lo hecho desde `7b8fe8f`.
- **Crear salas desde la Roku:** no existe todavía.
- **Espacio temporal:** la conversión de una película puede avanzar muy por delante de lo que se está viendo y ocupar disco. No se cambió.
- `KrakenMS.apk` es una copia de la versión 5.0.2.44.16 y no se actualizó.

---

## 14. Próxima sesión: descargas, offline, APIs, miniaturas y metadatos

> **Actualización:** esa sesión ya se hizo en esta misma carpeta. Encontró 36 fallos y corrigió los 16 críticos y altos; quedan 12 medios y 8 bajos. Sus cambios son **posteriores al `.dmg` y a los APK 5.0.2.44.19**, así que esos paquetes no los incluyen. Las 98 pruebas pasan con los cambios de ambas sesiones juntos. Lo que sigue es el punto de partida original.

**Esta sección no contiene fallos encontrados.** Es el mapa de dónde está cada cosa y qué conviene comprobar.

### Dónde está cada parte

| Tema | Archivos |
| :--- | :--- |
| Descargas | `routes/api.py` (`/descargar`, `/api/download/folders`), `routes/media.py` (`/descargas/<archivo>`), `assets/js/downloader-tools.js` |
| Offline en web | `sw.js`, `services/offline_template.py` |
| Offline en teléfono | `KrakenOfflineManager.kt`, `KrakenDownloadQueue.kt`, `KrakenDownloadForegroundService.kt` |
| APIs | `routes/api.py` (15,357 líneas), `routes/tv_api.py`, `routes/hls.py`, `routes/media.py`; 202 rutas en total |
| Miniaturas | `/caratula/`, `/proxy_thumb`, `/update_cover`, `/api/video/upload_artwork` en `routes/api.py`; `/api/tv/thumbnail/` y `/api/tv/music/cover/` en `routes/tv_api.py` |
| Metadatos | `services/metadata.py`, `video_tagger.py`, `nfo_reader.py`, `artist_metadata.py`, `lastfm.py`, `audio_analyzer.py`, `genre_engine.py`; `/update_tags`, `/api/enrich_video_metadata`, `/api/tmdb/details`; `assets/js/tag-editor.js` |

### Qué comprobar
1. **Descargas:** interrupciones, reintentos, duplicados, archivos a medias y permisos por usuario.
2. **Offline:** que lo descargado sobreviva a una actualización, suene sin red y no llene el disco.
3. **APIs:** permisos de cada ruta, límites de uso, respuestas ante errores y servicios externos caídos.
4. **Miniaturas:** imágenes faltantes o repetidas, tamaño, caché y tiempo de carga.
5. **Metadatos:** coincidencias equivocadas, campos vacíos, ediciones manuales que se pisan y series mal agrupadas.

### Reglas que siguen vigentes
- No leer ni escribir en `/Volumes/NAS EDER`, `/Volumes/Kingston` ni `~/Library/Application Support/Kraken Media Server`.
- No cerrar ni reiniciar `/Applications/Kraken Media Server.app`.
- No ejecutar `tests/test_new_features.py`.
- No poner `JSON.stringify` dentro de atributos `on*=`.
- No sobrecargar métodos `@JavascriptInterface`.
- No romper el modo offline (`127.0.0.1`) ni `sw.js`.
- En Android, instalar siempre encima con `adb install -r -d`; nunca desinstalar.
- Correr las pruebas con `HOME`, `KRAKEN_APPDATA_DIR` y `KRAKEN_MEDIA_PATH` temporales.

### Mensaje para abrir la próxima sesión

> Lee `SESION_REDISENO_TV_Y_REPRODUCTORES_v5.0.2.44.19.md`, sobre todo las secciones 13 y 14. Audita descargas, offline, APIs, miniaturas y metadatos, en ese orden. Primero dime qué encontraste y después corregimos.
