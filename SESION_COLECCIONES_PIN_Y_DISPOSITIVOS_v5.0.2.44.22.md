# Sesión v5.0.2.44.22: PIN, dispositivos, control remoto y colecciones (26-12-2026)

Roku build 49 · Android TV 20022 · móvil 10022. Parte del commit local `e7cfb83` (.21).

## 1. PIN y administración
- Descargar, editar y borrar depende de ser **administrador**. El PIN ya no da esos permisos.
- El PIN (4 a 8 números) solo muestra el contenido +18, en cada dispositivo.
- **Efecto a tener en cuenta:** quien usaba el PIN para descargar o editar sin ser administrador ya no puede.

## 2. Lista fija de dispositivos (`services/devices.py`, `/api/devices`)
- Cada cuenta conserva sus dispositivos aunque estén apagados, con nombre editable y opción de quitarlos.
- El administrador ve además los conectados de otras personas. Nadie más puede controlarlos.
- La Roku tiene ahora un identificador fijo; antes creaba uno nuevo en cada arranque.

## 3. Control remoto
- Interfaz nueva en `assets/js/devices.js`, con acuse de recibo: *Enviando*, *Recibido* o *No respondió*.
- Se puede mandar un video desde el segundo en que ibas, música con su cola, cambiar episodio, audio y subtítulos, y seguir en este dispositivo.
- La Roku no permite cambiar el volumen desde la app, así que ahí no se muestra.
- Los subtítulos se numeraban distinto en el control y en el reproductor: podía activarse otro. Corregido.

## 4. Colecciones
- **Web:** filas *Cine del mundo* (banderas), *Directores* y *Para ver según el tema*. Al abrir una se muestra su portada y se vuelve a la misma fila.
- **TVs:** las mismas, más *Sagas* y *Por época*, desde `/api/tv/collections` (`services/collections.py`). Con `?id=` devuelve los títulos de una. Respeta +18 y el modo Niños.
- Hay 10 temas nuevos. Los de la web y las TVs se mantienen a mano en dos sitios: `assets/js/video-collections.js` y `EXTRA_THEMES`.
- Las banderas son dibujos propios simplificados (`KrakenRoku/generate_flags.py` → `assets/flags/`): los emojis no se ven en Windows ni en Roku.
- Los temas buscaban trozos de palabra: "robo" encontraba "robot" y "cult" encontraba "dificultad". Ahora buscan palabras completas.
- **Requiere el servidor .22.** Con uno anterior, las TVs funcionan igual pero sin estas filas.

## 5. Otros fallos corregidos
- **Selección de música atrapada:** buscar, seleccionar y abrir una playlist ya no reproduce la selección anterior. La playlist respeta su orden guardado.
- **Salas (`routes/hls.py`):** un invitado ya no puede reiniciar la conversión de todos, y la Roku recibe la lista desde donde hay video.
- **Subtítulos e imágenes (`routes/media.py`):** índice por carpeta en memoria, en vez de recorrer toda la tabla en cada petición.
- **Android TV:** en una TV lenta, cerrar el reproductor tarda y ExoPlayer lo avisa como error. La app lo tomaba por un fallo del video y podía quitar los subtítulos o pedir otra conversión al saltar o cambiar de audio.

## Añadido en la 5.0.2.44.23 (solo servidor y web; las apps de Android y Roku no cambian)
- **Temporales de video:** cerrar la pestaña de golpe, o salir de un enlace compartido, detiene la conversión y borra su carpeta al momento (`pagehide` en `video-player.js` y `share_player.html`; `POST /share/<token>/stop`). Antes esperaba 20 minutos. En una Sala no se borra, porque la usan los demás.
- **Poco espacio:** con menos de 5 GB libres no se empieza una conversión (`HLS_MIN_FREE_BYTES` en `routes/hls.py`, respuesta 507 con `low_disk`). Los videos que no necesitan conversión se ven igual, y los que ya están en marcha no se cortan.
- Las conversiones que fallan al empezar ya no dejan su carpeta en disco.
- Los temporales siguen en el disco interno de la Mac (`HLS_TEMP_DIR`). Sin hacer: pausar la conversión cuando va muy por delante (punto 1.3 del plan).

## 6. Qué se probó
| Dónde | Qué | Resultado |
| :--- | :--- | :--- |
| Servidor | 124 pruebas de 19 suites (sin `test_new_features.py`) | Pasan |
| Web | Selección, control remoto y colecciones, en escritorio y tamaño móvil, con biblioteca de prueba | Bien |
| Android TV real | Colecciones, volver a la tarjeta, y 14 órdenes remotas: abrir en un segundo dado, pausa, saltos, episodio, audio, subtítulos y cola | Bien. Acuse en 0,05 a 1,2 s |
| Roku | Solo validador estático | **Sin probar en la TV** |
| Teléfono | Solo compila | **Sin probar** |

La prueba en la Android TV usó una copia aparte (`com.kraken.tv.prueba`) contra un servidor de prueba, y ya se quitó.

## 7. Pendiente
- Probar en la Roku: filas de colecciones, control remoto y entrar a una Sala a media película.
- Probar Mac y Orico sin Amphetamine.
- Resto de `PLAN_ESTABILIDAD_Y_RENDIMIENTO_2026-12-26.md` (1.2 y la búsqueda de subtítulos ya están hechos).
- `.kraken_secret` sigue en el historial de GitHub.
- TV en vivo (IPTV): sería una versión aparte.
