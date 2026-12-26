# Imágenes y caché en Kraken TV

Esta nota explica de dónde salen los carteles que se ven en Kraken TV, dónde se guardan las copias y qué hacer cuando cambia una imagen.

## Resumen

- Los carteles de películas y series **no están incluidos en el APK**. Kraken TV los descarga de la instancia de Kraken configurada por cada usuario.
- El APK sí incluye un dibujo provisional (`app/src/main/res/drawable/poster_placeholder.xml`) para mostrar mientras Glide carga una imagen o cuando la petición falla.
- El servidor conserva las miniaturas originales y genera una copia reducida para TV. La app conserva además su caché normal de imágenes mediante Glide.

## Recorrido de una imagen

1. `GET /api/tv/library` devuelve cada elemento con `poster` y `path`.
2. `PosterPresenter` construye una URL para `GET /api/tv/poster/<poster>`; si no hay `poster`, usa el `path` del elemento. Codifica cada segmento para admitir espacios y caracteres especiales.
3. Glide solicita la URL del servidor y muestra el resultado en una tarjeta de `185 × 278` píxeles. La decodificación usa `RGB_565` para reducir memoria y no anima el cambio del cartel.
4. `tv_poster()` busca primero su derivado optimizado en caché. Si no existe, obtiene la fuente mediante `caratula()`, convierte la imagen a JPEG de `185 × 278` y guarda el resultado en la caché de TV.

## Ubicación en Kraken

En el backend, `config.THUMBNAILS_FOLDER` se define como `DOWNLOAD_FOLDER/thumbnails`. `DOWNLOAD_FOLDER` depende de la configuración de esa instancia; por eso la ruta absoluta cambia entre instalaciones.

Dentro de esa carpeta pueden existir:

- Carteles descargados desde TMDB u otra metadata, normalmente asociados a `tmdb_poster` en la base de datos.
- Miniaturas de video generadas por Kraken, normalmente con el nombre base del archivo multimedia y extensión `.jpg`.
- `tv_cache/`: derivados pequeños que crea `/api/tv/poster/`. El nombre de cada JPEG es el SHA-256 de la ruta que se pidió, no el nombre visible de la película.
- `audio_cache/`: caché de carátulas musicales que usa la ruta general `caratula`; Kraken TV todavía no integra la biblioteca musical.

La caché de TV se genera bajo demanda cuando un cliente pide un cartel. No descarga ni recalcula todo el catálogo al iniciar la app. La respuesta derivada se sirve como JPEG; el código establece una política de caché larga (`max-age=31536000`) y, al crear el archivo, `immutable`.

## De dónde sale el cartel elegido

Para cada película o serie, el catálogo intenta usar la imagen de metadata TMDB. Para una serie también busca una miniatura de carpeta con el nombre de la serie. Si no encuentra ninguna, la ruta del catálogo puede terminar apuntando a un archivo de episodio; entonces `caratula()` devuelve una miniatura ya generada para ese video o crea una extrayendo un fotograma con FFmpeg.

Por eso algunas tarjetas de series pueden mostrar un fotograma en vez de un póster oficial. La app está mostrando la imagen que Kraken le entrega; la falta de una carátula de serie suele indicar que no hay un póster propio disponible o asociado en la biblioteca del servidor.

Si no se puede descargar o decodificar la imagen, Kraken TV muestra el placeholder local de Kraken.

## Caché en Android TV

Kraken TV usa Glide, que mantiene su caché normal en memoria y almacenamiento privado de la aplicación. El proyecto no define una carpeta pública para los carteles ni los guarda junto al APK. Glide limpia esa caché según sus políticas internas y el espacio disponible.

Actualizar el catálogo vuelve a solicitar los elementos de la biblioteca, pero una URL de imagen igual puede reutilizar una copia cacheada. La caché del servidor también identifica el derivado por ruta: reemplazar el archivo de origen manteniendo la misma ruta puede dejar visible el derivado anterior.

## Si reemplazaste un póster y no cambia

1. Comprueba primero que el nuevo archivo esté dentro de `DOWNLOAD_FOLDER/thumbnails` y que Kraken lo tenga asociado al elemento.
2. Limpia la entrada correspondiente en `DOWNLOAD_FOLDER/thumbnails/tv_cache/`. Si no conoces el nombre SHA-256, puedes borrar el contenido de `tv_cache`; Kraken lo regenerará al volver a pedir las imágenes.
3. Actualiza el catálogo en Kraken TV. Si el dispositivo aún muestra la imagen anterior, fuerza el cierre y vuelve a abrir la app o limpia la caché de la aplicación desde Android.

No borres las carpetas de miniaturas originales para refrescar `tv_cache`: son fuentes usadas también por otras partes de Kraken.

## Endpoints y código relacionados

- Android: `app/src/main/java/com/kraken/tv/BrowseFragment.kt` (`PosterPresenter`).
- Android: `app/src/main/res/drawable/poster_placeholder.xml`.
- Backend: `routes/api.py` (`tv_library_page`, `caratula` y `tv_poster`).
- Configuración del backend: `config.py` (`THUMBNAILS_FOLDER`).
