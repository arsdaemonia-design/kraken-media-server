# Plan de estabilidad y rendimiento de Kraken (26-12-2026)

Punto de partida: v5.0.2.44.20 (Roku build 47), sin commit. **En esta revisión no se cambió código.**
Versión propuesta para las correcciones: **5.0.2.44.21**.

> **Actualización (26-12-2026), v5.0.2.44.21 y Roku build 48:**
> - **Hecho 1.1:** bloqueo del servidor y avisos en vivo. En la prueba, 100 recargas ya no lo bloquean y la orden llega en 1 ms. También había un límite de 100 conexiones; ahora son 400.
> - **Corrección:** las órdenes a la web no "funcionaban por la consulta de respaldo": se perdían, porque el aviso en vivo las sacaba de la cola. Ahora llegan por las dos vías y no se ejecutan dos veces.
> - **Hecho:** catálogo de TV en una sola petición (antes, 60 títulos por vez) e índice de búsqueda web en segundo plano (de unos 460 ms de congelamiento a 10 ms, con 20.000 archivos).
> - **Hecho:** la Roku obedece al control remoto. Antes descartaba todo menos la sincronía de Salas. Falta probarlo en la TV.
> - **Hecho:** Mac y disco despiertos, pantallas de carga con tentáculos y botón "Volver" en el reproductor web. Falta probar lo del disco con el Orico real y sin Amphetamine.
> - **Pendiente:** el resto del plan. De 1.3 ya está el mínimo de 5 GB libres; falta pausar la conversión.
> - **Hecho en la .22:** 1.2 (Roku en Salas a media película; falta probarlo en la TV) y el índice por carpeta para subtítulos e imágenes. Detalle en `SESION_COLECCIONES_PIN_Y_DISPOSITIVOS_v5.0.2.44.22.md`.

## 1. Lo más importante

1. **El servidor se queda bloqueado hasta reiniciarlo.** Cada pestaña o app web que se abre y se cierra deja ocupado uno de los 32 puestos de trabajo del servidor. Al agotarse, deja de responder a todos, incluidas las TVs.
2. **Los avisos en vivo no llegan nunca.** Tienen la misma causa. El control remoto y las Salas solo funcionan por la consulta de respaldo, que va cada 2 segundos.
3. **Una Roku que entra a una Sala a media película puede cortarla a todos** (hallazgo B).
4. **"Original" recodifica el video aunque ya sea compatible,** y guarda la película entera en el disco sin límite.

La web, en cambio, va bien: no pierde memoria y busca rápido con 20.000 elementos.

**Mientras no esté corregido:** si Kraken deja de responder, hay que reiniciarlo. Conviene crear las Salas con Roku desde el principio de la película.

## 2. Cómo se midió

- Servidor aislado en la Mac, con base y carpetas temporales: 14.000 canciones y 6.000 videos. La biblioteca real tiene unos 21.000 archivos, así que el tamaño es parecido.
- Android TV real (TCL, Android 11, 939 MB de RAM) con la versión .18.
- Roku real con la build 46, usando la grabación de su consola.
- No se abrió la base real, ni los discos, ni se tocó la app instalada.

Los tiempos del servidor son en la propia Mac, sin red de por medio. Por Wi-Fi o por el túnel serán mayores.

## 3. Resultados

### Servidor

| Prueba | Resultado | Valoración |
|---|---|---|
| 31 pantallas conectadas a los avisos en vivo | `/status` en 1 ms | Bien |
| 32 pantallas | Nadie recibe respuesta | **Crítico** |
| Cerrar esas pantallas | Seguía bloqueado 2 h 29 min después | **Crítico** |
| Recargar una sola página cada 0,5 s | Bloqueado a las 35 recargas | **Crítico** |
| Enviar una orden en vivo | No llegó en 6 s (0 bytes) | **Crítico** |
| Lo mismo sin `send_bytes=65536` | Llega en 1 ms; se recupera 48 s después de cerrar | Confirma la causa |
| 34 películas directas abiertas a la vez | `/status` en 6 ms | Bien |
| `/biblioteca` (web) | 20,3 MB, 832 KB comprimida; 170 a 190 ms aunque esté en caché | Mejorable |
| 5 `/biblioteca` a la vez | `/status` espera 403 ms | Mejorable |
| `/api/tv/library` | 57 ms por página; 8 a la vez, 1,03 s | Mejorable |
| Subtítulo o imagen por `/descargas/` (30.000 filas) | 40 ms, frente a 0,01 ms de un video | Mejorable |
| Memoria | 81 MB al arrancar, 422 MB tras la carga | Vigilar |

### Conversión de video

Película de prueba: 1080p H.264 a 8 Mbps, con dos conversiones a la vez.

| Calidad | En 21 s de conversión |
|---|---|
| Original | 32 trozos (2 min de película), 113 MB |
| 720p | 32 trozos (2 min de película), 45 MB |

Va unas 6 veces más rápido que la reproducción y no se detiene. **Estimación, no medida:** una película de 2 horas en Original ocuparía unos 6 GB y se convertiría entera en unos 20 minutos, aunque se cierre a los 5. La carpeta se borra 20 minutos después de la última actividad.

### Web y escritorio

| Prueba | Resultado |
|---|---|
| Carga de la página, sin contar la biblioteca | 160 ms |
| Leer los datos de la biblioteca | 18 ms |
| Recarga completa | 730 a 780 ms, con unos 440 ms de pantalla congelada |
| Buscar | Bloqueos de menos de 100 ms |
| Cambiar 8 veces entre música y video | Elementos estables (unos 4.500) |
| Memoria | Sube a unos 310 MB y vuelve sola a 99 MB |

La app de escritorio muestra esta misma interfaz, pero su ventana no se midió aparte.

### Android TV

| Prueba | Resultado |
|---|---|
| Arranque en frío | 2,1 s la primera vez y 1,5 s la segunda |
| Memoria | 88 MB en Inicio y 135 MB tras recorrer filas |
| Fluidez al recorrer filas | 22 % de cuadros con retraso (124 de 565); el 1 % más lento, 250 ms |

Es una sola pasada. En ese momento otra app de la TV (`com.overdevs.at4k`) usaba un 30 % de procesador en segundo plano, así que parte del retraso puede venir de ahí.

### Roku

- Abre en alrededor de 1 segundo.
- 5 minutos y medio de video sin pausas de carga; tres saltos correctos.
- La consola avisa de imágenes más grandes que la pantalla: usa pósters de 1280×1920 como fondo cuando el título no tiene imagen horizontal.
- El catálogo se corta en 1.560 títulos. Hoy hay 665, así que todavía no afecta.

## 4. Plan

### Fase 1. Estabilidad (versión .21)

**1.1 Bloqueo del servidor y avisos en vivo (HECHO en .21)** · pequeño · riesgo bajo
- **Causa:** `send_bytes=65536` en `app.py:113` y `app_offline.py:130` retiene todo aviso hasta juntar 64 KB. Tampoco se detecta que la pantalla se fue. Está desde la .17 como mínimo.
- **Cambio:** quitar esa opción, enviar la señal de vida cada 10 s en vez de 25, y subir de 32 a 64 puestos.
- **Tope:** como máximo un tercio de los puestos para avisos en vivo, y uno por sesión. Si se llena, esa pantalla sigue con la consulta de respaldo.
- **Se acepta si:** una orden llega en menos de 200 ms; con 100 pantallas `/status` responde en menos de 50 ms; tras 200 recargas todo sigue funcionando; el servidor se libera en menos de 30 s.
- **Vigilar:** al funcionar por fin los avisos, comprobar que ninguna orden se ejecute dos veces (aviso y consulta de respaldo).

**1.2 Salas: solo el anfitrión mueve la conversión (B)** · mediano · riesgo medio
- **Causa:** `routes/hls.py`, protección de sala con `cur_base + 12`.
- **Cambio:** la petición de un invitado nunca reinicia FFmpeg. El salto del anfitrión se acepta aunque la sala todavía no tenga su nuevo tiempo.
- **Roku:** recibe una lista recortada desde donde hay video, con el tiempo de inicio ajustado.
- **No basta** con ampliar la ventana usando `_encoder_head`: el anfitrión recibiría más errores 409 al saltar.
- **Se acepta si:** una sala iniciada en 10:00 admite Roku, web y Android TV sin reiniciar la conversión, y el anfitrión salta sin errores. Requiere probar con la Roku real.

**1.3 Límite de la conversión en disco** · mediano · riesgo medio
- **Web y Android TV:** parar la conversión cuando vaya 5 minutos por delante y reanudarla cuando quede 1. El servidor ya sabe empezar desde cualquier trozo.
- **Roku:** usa otra lista que no permite parar; limitar la velocidad con `-readrate`, disponible en el FFmpeg incluido.
- **Además:** no iniciar conversiones con menos de 5 GB libres y mostrar un mensaje claro.
- **Se acepta si:** una película de 2 horas en Original no pasa de 1 GB en web y Android TV, y no hay pausas al seguir viendo.

### Fase 2. Velocidad del servidor (versión .21 o .22)

**2.1 `/biblioteca`** · mediano · riesgo medio
- Guardar la respuesta ya comprimida, por usuario y permisos, y responder "sin cambios" (304) si no hay nada nuevo.
- Los permisos (+18, ocultos, Modo Niños) deben formar parte de la clave. Un error ahí mostraría contenido restringido.
- **Meta:** menos de 20 ms en caché, y `/status` por debajo de 50 ms con 5 cargas a la vez.

**2.2 Catálogo de TV** · mediano · riesgo medio
- Cada página de 60 vuelve a leer y agrupar todos los videos. Con 665 títulos, la Roku repite ese trabajo 12 veces al abrir.
- Guardar el catálogo agrupado y añadir aparte el avance de cada usuario. Misma precaución con los permisos.
- **Meta:** menos de 10 ms por página.

**2.3 Permisos de subtítulos e imágenes (C)** · pequeño · riesgo bajo
- Guardar en memoria las rutas normalizadas por carpeta y renovarlas cuando cambie la biblioteca.
- **No usar `LIKE`:** SQLite no iguala `Á` con `á`, y un subtítulo sin video padre se trata como contenido sin restricción.
- **Meta:** menos de 1 ms, con las mismas pruebas de permisos.

**2.4 Menos consultas** · pequeño · depende de 1.1
- Con los avisos en vivo funcionando, bajar `/status` de cada 2 s a cada 10 s, y volver a 2 s si se cortan. No pasar de 20 s: a los 25 el servidor da la sesión por cerrada.

### Fase 3. Las TVs (Android .22 y Roku build 48)

**3.1 Android TV** · mediano · riesgo bajo
- Repetir la medición tres veces con la otra app cerrada, para saber cuánto es de Kraken.
- Actualizar solo las tarjetas que cambian (`notifyDataSetChanged` en `NativeTvHomeView.kt:1802` y `1918`).
- El reproductor actualiza todo cada 100 ms. Dejar eso solo para la letra sincronizada; en video basta cada 500 ms.
- Liberar imágenes cuando la TV avise de poca memoria. Hoy la app no atiende ese aviso.
- **Meta:** menos de 10 % de cuadros con retraso y menos de 130 MB.

**3.2 Roku** · pequeño · riesgo bajo
- Pedir los fondos a 1280×720 como máximo. El póster grande queda solo para las fichas.
- Cargar el catálogo según se avanza, en vez de todo al abrir; así desaparece el tope de 1.560.
- Probar el salto dentro de lo ya cargado, que sigue sin usarse en la TV real.

**3.3 Web** · pequeño · riesgo bajo
- Tras una descarga o un escaneo, actualizar solo lo que cambió en lugar de recargar todo. Quita los 440 ms de pantalla congelada.

### Fase 4. "Original" sin recodificar (aparte)

· grande · riesgo alto

- Hoy, en web y Android TV, el modo que permite saltar a cualquier punto recodifica siempre (`virtual_vod` en `_build_ffmpeg_hls_cmd`). Gasta procesador y pierde algo de calidad aunque el video ya sea H.264.
- Copiar el video exige que cada trozo empiece en un cuadro clave, y la lista actual supone trozos exactos de 4 s.
- **Propuesta:** hacer primero un prototipo con 5 películas reales variadas, y decidir con el resultado. No mezclarlo con las otras fases.

## 5. Orden recomendado

1. **Commit local de lo actual.** Hay unas 170 rutas sin guardar de varias sesiones; sin él no se puede volver atrás.
2. **1.1 sola,** con prueba de carga. Es el cambio más pequeño y el que más arregla.
3. **1.2, 1.3 y 2.3,** y empaquetar la .21.
4. Probar en la Mac, la Roku, la Android TV y el teléfono.
5. **2.1, 2.2, 2.4 y la fase 3** en la .22.
6. Prototipo de la fase 4.

Conviene guardar la prueba de carga en `tests/` para repetirla antes de cada versión: avisos en vivo, recargas, biblioteca y catálogo de TV.

## 6. Lo que no se midió

- El teléfono, Windows y la ventana de la app de escritorio.
- Reproducción prolongada en Android TV; estaba apagada al final de la revisión.
- Memoria del servidor durante días. Los 422 MB son tras unos minutos de carga.
- Fluidez de las animaciones web: el navegador estaba oculto y ese dato no sirve.
- Memoria y uso de procesador de la Roku: la TV no permite consultarlos desde la red.
- La Roku entrando a una Sala a media película. El fallo se reprodujo en el servidor, no en la TV.
- Uso por el túnel de internet.

## 7. Reglas que siguen vigentes

- No tocar los discos externos ni la carpeta de datos de Kraken.
- No cerrar la app instalada ni ejecutar `tests/test_new_features.py`.
- Android: instalar encima con `adb install -r -d`, nunca desinstalar.
- Sin commit ni push sin permiso.
