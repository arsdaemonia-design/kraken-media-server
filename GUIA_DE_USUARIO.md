# Kraken Media Server: guía de usuario (`v5.0.2.44.29`)

Esta guía explica cómo instalar Kraken, configurarlo y usar cada función. No necesitas saber programar.

- **[Parte 1. Administración](#parte-1-administración):** para quien instala y cuida el servidor.
- **[Parte 2. Uso diario](#parte-2-uso-diario):** para todas las personas que ven o escuchan algo.
- **[Problemas frecuentes](#problemas-frecuentes)**

> **Sobre las contraseñas:** esta guía no contiene ninguna clave real. Las tuyas las eliges tú y no conviene escribirlas en archivos del proyecto, porque el repositorio es público.

---

# Parte 1. Administración

## 1.1 Qué necesitas

- **Un equipo que se quede encendido:** Mac o PC con Windows 10/11 de 64 bits. Ese equipo es el servidor.
- **Un disco con tus archivos:** interno, USB, SSD o de red.
- **Espacio libre en el disco interno:** al menos 5 GB. Kraken lo usa de forma temporal cuando tiene que convertir un video.

La versión `5.0.2.44.29` tiene instalador para Mac con Apple Silicon. En Windows se usa desde los scripts del proyecto o generando el `.exe` en ese equipo.

## 1.2 Instalar el servidor

### En Mac
1. Cierra Kraken si ya estaba abierto.
2. Abre `Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.29.dmg` y arrastra **Kraken Media Server** a **Aplicaciones**. Si te pregunta, reemplaza la anterior: tus usuarios y ajustes no se borran.
3. Ábrela desde Aplicaciones, no desde el `.dmg`.
4. Si macOS la bloquea la primera vez: **Ajustes del Sistema → Privacidad y seguridad → Abrir de todos modos**.

**Para que arranque sola al iniciar sesión**, ejecuta `instalar_servicio_mac.command`. Funciona sin ventana. Para quitarlo:

```bash
./instalar_servicio_mac.command --desinstalar
```

**Desde el código fuente:** `bash ./instalar_mac.sh` la primera vez y `bash ./iniciar_mac.command` cada día.

### En Windows
1. **Primera vez:** doble clic en `fixer.bat`. Prepara el entorno y las herramientas.
2. **Cada día:** `launcher.bat` o `iniciar_webview.bat`.
3. **Para crear el `.exe`:** ejecuta `generar_exe_windows.bat` en un PC con Windows. Queda en `dist\KrakenOffline\KrakenOffline.exe`.
4. **Para probar sin tocar el servidor principal:** `iniciar_staging.bat` usa el puerto `5050`.

## 1.3 Direcciones y puertos

| Dónde corre | Puerto | En el mismo equipo | Desde otro equipo de tu casa |
| :--- | :---: | :--- | :--- |
| Mac | `7777` | `http://127.0.0.1:7777` | `http://IP-de-tu-Mac:7777` |
| Windows | `5000` | `http://127.0.0.1:5000` | `http://IP-de-tu-PC:5000` |
| Windows, pruebas | `5050` | `http://127.0.0.1:5050` | `http://IP-de-tu-PC:5050` |

Si el puerto está ocupado, Kraken prueba los 10 siguientes. La dirección para tu red, con su código QR, aparece en el menú de tu cuenta.

## 1.4 Primera configuración

Hazla **desde el propio servidor o desde tu red local**. Por seguridad no se permite desde internet.

1. **Cuenta de administrador:** nombre, avatar y contraseña de 8 caracteres o más.
2. **PIN para contenido +18:** de 4 a 8 números.
3. **Carpeta de tu biblioteca:** elige el disco o la carpeta. Kraken trabaja dentro de una subcarpeta llamada `Kraken Media`.
4. **Opcional:** URL pública, si vas a entrar desde fuera de casa, y clave de SubDL para subtítulos.
5. **Sincroniza:** abre el menú de tu cuenta y pulsa **Sincronizar** para leer tus archivos.
6. **Completa la biblioteca:** en el mismo menú, pulsa **Poner la biblioteca al día** (ver [1.5](#15-cómo-ordenar-tus-archivos)). Consulta TMDB.

## 1.5 Cómo ordenar tus archivos

Kraken crea estas carpetas:

```text
Kraken Media/
├── Musica/
│   └── Artista/Album/01 - Cancion.mp3
├── OSTs/
│   ├── Anime OST/
│   └── Video Game Music/
└── Video/
    ├── Peliculas/
    │   └── Inception (2010) [tmdb-27205]/Inception.mkv
    ├── Series/
    │   └── Breaking Bad [tmdb-1396]/Season 01/S01E01.mkv
    └── Anime/
```

- **`[tmdb-NÚMERO]`** en el nombre de la carpeta indica exactamente qué título es. El número está en la dirección de su página en themoviedb.org. Si no lo pones, Kraken busca por nombre y año.
- **Subtítulos:** deja el `.srt` o `.vtt` junto al video y con el mismo nombre.
- **Letras:** deja el `.lrc` junto a la canción y con el mismo nombre.
- **Formatos que Sincronizar añade a la biblioteca:** `mp3`, `m4a` y `wav` en audio; `mp4`, `mkv` y `webm` en video. Otros, como `flac`, `ogg` o `avi`, no aparecen por ahora.
- **No hace falta convertir tu biblioteca a H.265.** Kraken ya adapta lo que un dispositivo no puede leer.

### Poner la biblioteca al día

Abre tu avatar → **Poner la biblioteca al día**. Solo lo ve el administrador. Marca lo que quieras y pulsa **Empezar**:

| Tarea | Qué hace |
| :--- | :--- |
| **Buscar archivos nuevos** | Añade lo nuevo y quita lo que ya no está en el disco. Es lo mismo que **Sincronizar** |
| **Completar películas y series** | Póster, sinopsis, reparto, sagas y subtítulos que falten |
| **Clasificar para niños** | Completa la edad recomendada que usa el Modo Niños |
| **Corregir géneros de música** | Completa los que faltan y une los repetidos. Antes guarda una copia de la base de datos (conserva las 5 últimas) |
| **Corregir portadas de música** | Abre una revisión aparte: busca la portada oficial y te enseña antes y después |

- Las tareas van una tras otra en el servidor: puedes cerrar la ventana o detenerlas. Si las detienes, lo hecho se conserva.
- Los videos y canciones bloqueados no se tocan.
- Un género que escribiste tú se conserva, salvo que sea otra forma de escribir uno conocido: "Rock Alternativo" pasa a "Alternative Rock".
- Si no quieres que Kraken modifique tus archivos de música, desmarca **Guardar los géneros también dentro de cada canción**.

**Corregir portadas.** Sirve para las canciones sin portada, con la miniatura ancha de YouTube o con esa miniatura recortada:

1. **Una canción:** abre su menú (tres puntos) → **Corregir portada**. **Varias:** selecciónalas y pulsa **Portadas**. **Todas:** avatar → **Poner la biblioteca al día** → **Corregir portadas de música**.
2. Kraken busca en Deezer e iTunes y solo propone una portada si coinciden el artista y el título.
3. Marca las que quieras y pulsa **Cambiar**. Hasta ese momento no se modifica nada.
4. Para volver atrás, usa **Deshacer el último cambio de portadas** en la misma ventana. Se conservan los 3 últimos.

## 1.6 Usuarios y permisos

Se administran en **Configuración → Usuarios** e **Invitaciones**.

| | Administrador | Usuario | Beta | Invitado sin cuenta |
| :--- | :---: | :---: | :---: | :---: |
| Ver y escuchar | Sí | Sí | Sí, hasta que caduque | Solo lo compartido |
| Playlists, favoritos y progreso propios | Sí | Sí | Sí | No |
| Crear Salas, Fiesta y enlaces | Sí | Sí | Sí | No |
| Descargar al servidor, editar, mover y borrar | Sí | No | No | No |
| Usuarios, ajustes del servidor y panel en vivo | Sí | No | No | No |

**Agregar a alguien**
1. Abre **Invitaciones** y elige **Permanente** o **Beta temporal** (de 24 horas a 30 días).
2. Elige cuánto dura el código: 1 hora, 24 horas, 1 semana o sin caducidad.
3. Envía el código `KRK-XXXX`. Sirve una sola vez.
4. La persona pulsa **Tengo código de invitación** y crea su nombre, avatar y contraseña.

**Administrar cuentas existentes**
- Cambia el nombre, el avatar o la contraseña.
- Alarga una cuenta beta o hazla permanente.
- Activa el **Modo Niños**, que solo muestra contenido familiar. No se puede poner al administrador.
- Elimina la cuenta: sus sesiones se cierran al momento.

## 1.7 Contraseñas y PIN

Son cosas distintas:

| | Para qué sirve | Reglas | Dónde se cambia |
| :--- | :--- | :--- | :--- |
| **Contraseña** | Entrar con tu cuenta | 8 caracteres o más; no acepta las más comunes | Tu avatar → **Perfil** |
| **PIN +18** | Mostrar el contenido +18 en un dispositivo | De 4 a 8 números | Configuración → **Servidor** |
| **Código de invitación** | Crear una cuenta | Un solo uso | Configuración → **Invitaciones** |
| **Código de Sala** | Entrar a una Sala de Cine | 6 caracteres | Se crea con cada Sala |
| **Contraseña de desarrollador de Roku** | Instalar Kraken en la Roku | La eliges en la TV | En la propia Roku |

- **Administrar depende de tu cuenta, no del PIN.** Conocer el PIN no permite borrar ni editar nada.
- **Cambia el PIN de fábrica.** Si vienes de una versión antigua y nunca lo cambiaste, Configuración → Servidor te lo avisa.
- **Cambiar tu contraseña:** Kraken pide también la actual.
- **Alguien olvidó su contraseña:** el administrador le pone una nueva en **Usuarios**.
- **Olvidaste el PIN:** el administrador escribe uno nuevo; no pide el anterior.
- **El administrador olvidó su contraseña:** no hay recuperación por correo. Si queda un dispositivo con la sesión abierta, cámbiala ahí desde **Perfil**.
- **Intentos fallidos:** tras 5 errores hay que esperar 5 minutos.
- **La sesión dura 30 días.** Después hay que volver a entrar.

### Código en dos pasos

Además de la contraseña, pide un código de 6 números que cambia cada 30 segundos en tu teléfono. Es opcional para cada cuenta y muy recomendable para la de administrador.

1. Abre **Configuración → Mi Cuenta → Código en dos pasos** y pulsa **Activar**.
2. Escanea el QR con Google Authenticator, Microsoft Authenticator o Contraseñas de Apple.
3. Escribe el código que te muestre.
4. Guarda los 8 códigos de recuperación fuera del teléfono. Cada uno sirve una sola vez.

- **TVs:** las que ya estaban conectadas siguen igual. Para conectar una nueva, usa el QR.
- **Perdiste el teléfono:** entra con un código de recuperación, o pide a otro administrador que lo quite en **Usuarios**.
- **Eres el único administrador y no tienes códigos:** abre Kraken en la computadora del servidor, elige tu perfil, entra con tu contraseña y pulsa **No tengo mi teléfono**. Ahí se quita con el PIN.

### Accesos recientes

En **Configuración → Usuarios** ves quién entró, desde qué equipo, y los intentos fallidos. Si aparecen intentos que no reconoces, cambia la contraseña y activa el código en dos pasos.

## 1.8 Claves de servicios externos (APIs)

Una clave de API es un permiso gratuito para que Kraken consulte otro servicio. Se pegan en **Configuración → Servidor → APIs Externas y Servicios**. Se guardan en el servidor y no se envían al navegador.

| Servicio | Para qué | ¿Hace falta? |
| :--- | :--- | :--- |
| TMDB | Pósters, sinopsis, reparto, sagas y tráilers | Ya viene incluida; puedes usar la tuya |
| Last.fm | Artistas similares y Radio Kraken | Ya viene incluida; puedes usar la tuya |
| SubDL | Buscar subtítulos | Opcional |
| Spotify | Importar listas de más de 100 canciones | Opcional |

**TMDB:** crea una cuenta en [themoviedb.org](https://www.themoviedb.org/), entra a [Ajustes → API](https://www.themoviedb.org/settings/api), solicita una clave **Developer** y copia la **Clave de la API (v3 auth)**.

**Last.fm:** entra a [last.fm/api/account/create](https://www.last.fm/api/account/create), crea una aplicación (la URL de retorno puede quedar vacía) y copia la **API Key**.

**SubDL:** regístrate en [subdl.com](https://subdl.com) y copia la **API Key** de tu perfil.

**Spotify:**
1. En Kraken, copia la **Redirect URI** de la tarjeta de Spotify.
2. En [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), crea una app con **Web API**.
3. En **Settings → Redirect URIs**, pega la dirección, pulsa **Add** y guarda. Spotify no acepta `localhost`: usa `127.0.0.1` o tu dominio `https`.
4. Copia el **Client ID** y el **Client Secret** en Kraken.
5. Pulsa **Conectar Cuenta de Spotify** y autoriza.

En modo de desarrollo, Spotify pide una cuenta Premium y que tu usuario esté en **User Management**. Si una lista ajena se queda en 100 canciones, cópiala a una lista tuya o pega las canciones como texto.

**Sin clave:** LRCLIB (letras), Deezer, iTunes y MusicBrainz (géneros y fotos), Podnapisi (subtítulos).

## 1.9 Entrar desde fuera de casa (túnel)

Un túnel de Cloudflare da a tu servidor una dirección `https` sin abrir puertos en el router. Cualquiera que tenga la dirección verá la pantalla de acceso, así que usa contraseñas fuertes.

### Opción A. Dirección fija con tu dominio (recomendada)
Necesitas un dominio administrado en Cloudflare.

1. En el panel de Cloudflare Zero Trust, abre **Networks → Tunnels** y crea un túnel.
2. Añade un **Public Hostname**, por ejemplo `kraken.tudominio.com`, que apunte a `http://127.0.0.1:7777` en Mac o `http://127.0.0.1:5000` en Windows.
3. Copia el **token** del túnel. Trátalo como una contraseña.
4. En Mac, ejecuta esto. Pide el token una vez y lo guarda en la carpeta de datos de Kraken, solo para tu usuario:

   ```bash
   ./iniciar_tunel_mac.command
   ```

   Para cambiar el token:

   ```bash
   ./iniciar_tunel_mac.command --reset
   ```

   En Windows, usa el comando de instalación que muestra Cloudflare al crear el túnel.
5. En Kraken, escribe `https://kraken.tudominio.com` en **Configuración → Servidor → URL Pública** y guarda.

### Opción B. Dirección temporal
Sirve para probar. La dirección cambia cada vez y termina en `.trycloudflare.com`.

- **Windows:** `start_offline_tunnel.bat`. Necesita `cloudflared-windows-amd64.exe` en la carpeta del proyecto.
- **Mac**, con Kraken abierto:

  ```bash
  cloudflared tunnel --url http://127.0.0.1:7777
  ```

### Para qué sirve la URL Pública
Con ella, los enlaces compartidos, los QR de Fiesta, las Salas sin cuenta y Chromecast usan tu dominio. Si solo usas Kraken en casa, déjala vacía.

## 1.10 Ajustes del servidor

En **Configuración → Servidor**:

- **Ruta de Archivos:** el disco o la carpeta de tu biblioteca.
- **URL Pública:** tu dominio o túnel.
- **Mantener despiertos el equipo y el disco (USB / Orico):** actívalo para que la computadora no se duerma y el disco no se apague mientras Kraken esté abierto. **Viene apagado.** La pantalla sí puede apagarse.
- **PIN +18** y **APIs Externas**.

**Bóveda +18:** elige qué clasificaciones de edad se ocultan y qué títulos esconder a mano. Lo oculto solo aparece con el PIN y no se puede compartir por enlace.

## 1.11 Panel en vivo

**Configuración → Estado del servidor** muestra:

- **Avisos** de lo que necesita atención: disco desconectado, poco espacio, intentos fallidos de entrar, PIN de fábrica, motores de descarga viejos o cuentas por caducar. Si no hay ninguno, dice "Todo en orden".
- Qué se reproduce ahora, en qué equipo y si se está convirtiendo, con botón para detenerlo.
- La actividad reciente, lo más reproducido y quién usa más Kraken en los últimos 7 días.
- Espacio de la biblioteca, con **Poner al día** y **Duplicados**.
- La consola del servidor, cerrada hasta que la abras.

## 1.12 Descargar música y video al servidor

Solo para administradores, en **Administración → Descargador (YT / Spotify)**:
1. Pega uno o varios enlaces y pulsa **Analizar**.
2. Marca lo que quieras, o pulsa **Seleccionar faltantes**. Kraken señala lo que ya tienes. Puedes cambiar el nombre de cada archivo.
3. Elige el formato y la carpeta, y pulsa **Descargar**. Al terminar se añade a la biblioteca.

- **Si la conexión falla,** Kraken reintenta solo. Un video incompleto cuenta como error y no entra en la biblioteca.
- **Las que fallan** quedan marcadas en rojo, con el motivo, para volver a intentarlas.
- **Actualizar motores:** púlsalo cada mes, o cuando YouTube falle o baje poca calidad. Si la versión nueva no funciona, Kraken vuelve a la anterior.
- Hace falta al menos 1 GB libre. Las transmisiones en vivo se descargan cuando terminan.

Descarga solo contenido que tengas derecho a guardar.

## 1.13 Qué pasa con los archivos temporales

Cuando un dispositivo no puede leer un video, Kraken lo convierte mientras lo ves y guarda trozos en el **disco interno** del servidor.

- Se borran al cerrar el reproductor, la pestaña o el enlace compartido.
- Si se corta la luz o la red, se borran tras 20 minutos sin actividad.
- En una Sala se conservan mientras la Sala los use.
- Con menos de 5 GB libres, Kraken no empieza conversiones nuevas y avisa. Los videos que no necesitan conversión se siguen viendo.
- El ahorro de datos de música guarda copias pequeñas, con un máximo de 500 MB en total.

## 1.14 Respaldo

Guarda copia de estas dos cosas:

| Qué | Dónde |
| :--- | :--- |
| Usuarios, ajustes y claves (Mac) | `~/Library/Application Support/Kraken Media Server/` |
| Usuarios, ajustes y claves (Windows) | `%APPDATA%\Kraken Media Server\` |
| Base de datos de la biblioteca | `Kraken Media/kraken.db`, en tu disco |

La primera carpeta contiene claves: no la subas a internet. Los registros de errores están ahí, en `logs/` y `startup_error.log`.

---

# Parte 2. Uso diario

## 2.1 Entrar

- **Con tu cuenta:** abre la dirección de Kraken, elige tu perfil y escribe tu contraseña.
- **Con invitación:** pulsa **Tengo código de invitación**.
- **Con QR:** pulsa **QR Login** y autoriza desde un dispositivo donde ya hayas entrado.

**Instalarlo en el celular**
- **Android, app propia:** instala `KrakenMobile.apk`. Guarda música para escucharla sin conexión.
- **iPhone o Android, desde el navegador:** usa **Agregar a pantalla de inicio**.

> Para actualizar `KrakenMobile.apk`, instala la nueva **encima**. Si desinstalas la app, pierdes la música descargada.

## 2.2 Música

- **Secciones:** Todo, Tracks, Albums, Artists y Playlists. En el menú lateral están Mis Favoritos y tus playlists.
- **Carpetas:** abre tu avatar → **Carpetas** para ver la biblioteca tal como está en el disco. Puedes ordenar por nombre, fecha o tamaño, y reproducir o mezclar una carpeta completa.
- **Ecualizador:** abre tu avatar → **Ecualizador**, o el botón de controles del reproductor. Elige un ajuste o mueve las bandas. Se guarda en cada dispositivo y solo cambia la música que suena en él.
- **Mixes:** Para Ti Hoy, Top 50, Alta Energía & Ritmo, Chill & Noche, Joyas Olvidadas, Radar de Novedades y Radio Kraken. Duran todo el día y cambian a medianoche.
- **Reproductor:** favoritos, playlist, cola, aleatorio, repetir, letra y compartir. En el celular, el resto está en el botón **⋮**.
- **Letras:** siguen la canción verso por verso. Puedes corregir el desfase, buscar otra letra o pegar la tuya.
- **Tarjetas para historias:** crea una imagen vertical con la portada o un verso.
- **Controles del sistema:** funcionan desde la pantalla de bloqueo, el Centro de Control de Mac y Windows.

**Ahorrar datos:** en **Configuración → Tu Cuenta → Experiencia de reproducción** elige Original, Normal (160 kbps), Ahorro (96) o Ahorro Extremo (64). La música descargada siempre suena en calidad original.

## 2.3 Playlists y Spotify

- **Dónde están:** en la fila **Tus playlists** del inicio de Música y en el menú lateral.
- **Crear:** pulsa **Nueva**. Puedes elegir las canciones una por una, o empezar con tus favoritas, lo más escuchado, un género o un artista.
- **Añadir:** dentro de la playlist, pulsa **Añadir canciones**. Desde cualquier canción, abre **⋮** → **Playlist**.
- **Cambiar nombre, compartir o borrar:** abre el botón **⋯** de la playlist. Borrarla no borra las canciones.
- **Seleccionar varias:** mantén pulsada una canción en el celular, o pulsa **Seleccionar**. Con el ratón, Mayús + clic marca un rango. Abajo aparecen Reproducir, A la cola, Playlist y Favoritas; dentro de una playlist, también Quitar. Editar y Eliminar son solo del administrador.
- **Menú de una canción o video:** botón **⋮**, o clic derecho con el ratón.
- **Importar de Spotify:** abre tu avatar → **Importar de Spotify**, pega el enlace y pulsa **Comparar Playlist**. Kraken muestra qué canciones hay en la biblioteca y crea la lista con ellas. No descarga nada.
- También puedes pegar una lista de texto con el formato `Artista - Canción`.

## 2.4 Podcasts

En **Descubrir Podcasts** busca por nombre, mira los más populares o pega la dirección RSS. Kraken recuerda en qué minuto quedó cada episodio.

## 2.5 Música sin conexión

1. En una playlist, pulsa la **flecha hacia abajo**: el anillo muestra el avance y queda verde cuando todo está guardado. Si añades canciones, púlsala otra vez para guardar las que faltan. En una canción suelta, usa el botón de descarga del reproductor.
2. Espera a que termine. Si no estás en Wi-Fi, Kraken pregunta antes de gastar datos.
3. Activa **Modo Offline** en el menú lateral para usar solo lo descargado.

En el navegador caben hasta 500 canciones. El video todavía no se puede descargar al celular.

## 2.6 Películas y series

- **Seguir viendo:** cada cuenta tiene su propio avance, compartido entre web, celular y TVs. En las series muestra el episodio que toca.
- **Por ver:** guarda títulos para después.
- **Filtros:** género, país, década, duración, 4K, español, sin ver y mejor calificadas. También puedes agrupar sagas y cambiar el tamaño de las tarjetas.
- **Colecciones:** filas de **Cine del mundo** con banderas, **Directores** y **temas**. En las TVs también hay **Sagas** y **Por época**.
- **¿Qué veo?:** Descubre hoy, Ruleta y Maratón.
- **Sinapsis:** responde unas preguntas y Kraken te recomienda algo. El Mapa Cerebral muestra cómo se conecta lo que has visto.
- **Ficha:** tráiler, reparto, director y títulos similares.

## 2.7 El reproductor de video

| Botón | Qué hace |
| :--- | :--- |
| **Volver** | Sale del video. Funciona también mientras carga |
| **Audio** | Cambia el idioma sin perder el minuto |
| **Subtítulos** | Elige idioma, busca en línea y ajusta la sincronía |
| **Calidad** | Original, 1080p, 720p, 480p o 360p |
| **Proporción** | Ajusta la imagen a la pantalla |
| **Compartir** | Crea un enlace temporal |
| **Ver Juntos / Sala** | Invita a alguien o abre una Sala |

- Con internet lento, baja la **Calidad**. El valor por defecto se elige en **Configuración → Tu Cuenta**.
- El aspecto de los subtítulos (tamaño, estilo, color, letra y posición) se cambia en **Configuración → Subtítulos**.
- Al terminar un episodio, sigue el siguiente.

## 2.8 Tus dispositivos y el control remoto

Abre el **Radar**: es el botón de arriba con los usuarios en línea. También se abre desde el icono de dispositivos del reproductor de música.

- **Tu lista:** cada cuenta conserva sus dispositivos aunque estén apagados. Puedes cambiarles el nombre o quitarlos.
- **Controlar otro dispositivo:** tócalo en la lista. Con video se abre el control remoto: pausa, saltos, episodio, audio, subtítulos y volumen.
- **Con música,** el reproductor de abajo muestra lo que suena en el otro equipo y lo maneja: adelantar, siguiente, aleatorio, repetir, cola y volumen. Arriba dice **Controlas** y el nombre del dispositivo. Los mixes, radios y playlists que elijas también suenan allá, con toda su lista. Los podcasts no: se escuchan en el equipo donde los abres.
- **Enviar algo:** manda un video o tu música con su cola a otra pantalla.
- **Traer la reproducción aquí:** sigue en este equipo lo que sonaba en otro.
- **Confirmación:** verás *Enviando*, *Recibido* o *No respondió*.

**Vincular TV,** dentro del Radar, solo sirve para iniciar sesión en una pantalla con su código o su QR.

**Dispositivos de otras personas:** solo el administrador los ve y los controla, y aparecen al abrir a esa persona en el Radar. Los demás usuarios solo ven quién está en línea y qué reproduce.

Kraken debe estar abierto en el dispositivo que quieres controlar. En Roku no se puede cambiar el volumen, porque la TV no lo permite.

## 2.9 Ver algo en grupo

**Invitar a un amigo:** en el reproductor, pulsa **Ver Juntos / Sala → Invitar Amigo**. A la otra persona no se le abre nada hasta que acepte.

**Crear una Sala de Cine**
1. Abre la película o el episodio en la web o el celular.
2. Pulsa **Ver Juntos / Sala** y elige **Modo Sala (3+)**.
3. Ajusta las opciones:
   - **Control del organizador:** solo tú pausas, adelantas y cambias idioma, o todos pueden.
   - **Sala Privada:** no aparece en el menú; se entra con código o invitación.
   - **Entrada sin cuenta:** crea un enlace para amigos que no usan Kraken.
   - **Calidad de la Sala:** es la misma para todos.
4. Pulsa **Abrir Sala Cineclub** y comparte el código, el enlace o el QR.

**Desde el celular, con el video en otra pantalla:** si estás controlando la Mac o la Android TV, abre la Sala desde el celular. Toma la película y el minuto de esa pantalla, y desde el celular la administras y usas el chat.

**Chat y reacciones:** los mensajes aparecen sobre el video, también a pantalla completa. En las TVs se leen, pero no se escriben.

**Entrar a una Sala**
- **Con cuenta:** menú **Salas de Cine**, o **Salas** en la barra inferior del celular. Si es privada, escribe su código.
- **Sin cuenta:** abre el enlace `/sala/CÓDIGO` y escribe un apodo.
- **En las TVs:** entra desde la lista o con el código. En Android TV también puedes crear una Sala; en Roku, solo entrar.

**Si eres quien organiza,** puedes cerrar la puerta, expulsar, pasar el control, volver a sincronizar a todos y cambiar de película sin que nadie salga. Cada invitado maneja su volumen, sus subtítulos y el chat.

## 2.10 Compartir con enlace

1. Pulsa **Compartir** en una canción, película o episodio.
2. Elige cuánto dura: de 1 hora a 7 días.
3. Envía el enlace o el QR.

Quien lo recibe no necesita cuenta y solo ve ese título. En video puede elegir calidad, audio y subtítulos. En **Mis Enlaces**, dentro de la misma ventana, ves las visitas y puedes anularlo. El contenido +18 u oculto no se puede compartir.

## 2.11 Modo Fiesta

En Música, pulsa **Fiesta** y muestra el QR. Tus invitados entran sin cuenta, piden canciones y votan. Las más votadas suenan después de la actual.

## 2.12 Android TV y Google TV

**Instalar:** usa `KrakenTV.apk`. Con la depuración activada en la TV:

```bash
adb install -r -d KrakenTV.apk
```

**Entrar:** escribe la dirección del servidor y escanea el QR con el celular, o abre `/tv-verify` y escribe el código de 6 caracteres. También puedes usar tu nombre y contraseña.

**Qué tiene:** Inicio, Películas, Series, Música, OST Nerd, Colecciones, Por ver, Buscar y Sinapsis. El reproductor tiene Audio, Subtítulos, Calidad, Sala, Compartir con QR y Siguiente episodio. En **Cuenta** están el PIN +18, el Modo Niños y la calidad de música.

## 2.13 Roku

**Preparar la TV, una sola vez:** en el control pulsa Inicio 3 veces, Arriba 2 veces, Derecha, Izquierda, Derecha, Izquierda, Derecha. Activa el modo desarrollador y elige una contraseña.

**Instalar desde la Mac:** cambia la dirección por la de tu Roku. La contraseña se pide al momento y no se guarda.

```bash
bash KrakenRoku/instalar_roku.sh 192.168.1.50
```

**Instalar desde el navegador:** abre `http://IP-de-tu-Roku` y sube `KrakenRoku.zip`.

**Entrar:** escribe la dirección del servidor y vincula la TV desde el celular, o usa tu nombre y contraseña.

**Qué tiene:** lo mismo que Android TV, salvo crear Salas y compartir enlaces. La búsqueda incluye música, y el reproductor de música muestra la letra sincronizada.

---

# Problemas frecuentes

| Qué pasa | Qué hacer |
| :--- | :--- |
| No aparece una película nueva | Pide a quien administra que pulse **Sincronizar**. Revisa el formato (sección 1.5) y si tienes activo el Modo Niños |
| Faltan pósters o sinopsis | Usa **Poner la biblioteca al día** (sección 1.5) o añade `[tmdb-NÚMERO]` a la carpeta |
| El video se detiene a ratos | Baja la **Calidad** |
| "El servidor tiene poco espacio libre" | Libera espacio en el disco interno del servidor |
| El disco o la Mac se duermen | Activa **Mantener despiertos el equipo y el disco** en Configuración → Servidor |
| Las TVs no muestran Colecciones | Actualiza también el servidor a la `5.0.2.44.22` o posterior |
| "No respondió" en el control remoto | Abre Kraken en ese dispositivo y revisa su conexión |
| El instalador de Roku no conecta | Enciende la TV y comprueba su IP, que puede cambiar |
| La Roku rechaza la contraseña | Es la del modo desarrollador, no la de Kraken |
| "Tu período de prueba ha expirado" | Pide que alarguen tu cuenta o la hagan permanente |
| Los enlaces muestran una IP y no tu dominio | Escribe tu **URL Pública** en Configuración → Servidor |
| Spotify solo trae 100 canciones | Conecta Spotify (sección 1.8) o pega la lista como texto |
| La app de escritorio no abre | Revisa `startup_error.log` (sección 1.14) |

**Próximamente:** TV en vivo (IPTV), audiolibros y libros aparecen en el menú, pero todavía no funcionan.
