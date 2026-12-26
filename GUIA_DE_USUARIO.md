# 📘 Kraken Media Server — Guía Completa de Usuario y Día Uno (`v5.0.2.37`)

Bienvenido a la guía oficial de **Kraken Media Server**. Está dividida en dos partes:
- **[Parte 1 — Guía Día Uno y Administración](#-parte-1--guía-día-uno-y-administración)** *(para quien instala y administra el servidor)*
- **[Parte 2 — Guía de Uso Diario para Todos los Usuarios](#-parte-2--guía-de-uso-diario-para-todos-los-usuarios)** *(para disfrutar música, video, playlists de Spotify, modo offline, Watch Party, Modo Fiesta y TV)*

---

## 🛠 Parte 1 — Guía Día Uno y Administración

### 1.1 Requisitos del Servidor
* **Sistema operativo:** macOS (Apple Silicon / Intel) o Windows 10/11 (64 bits).
* **Almacenamiento:** Disco local, externo USB/SSD o unidad de red NAS donde vivan tus archivos de música y video.
* **Herramientas incluidas o requeridas:**
  * El instalador `.dmg` de macOS y el paquete PyInstaller ya empacan **FFmpeg**, **FFprobe** y **Deno**.
  * En instalación desde código fuente, ejecuta `instalar_mac.sh` (macOS) o `fixer.bat` (Windows) para dejar listo el entorno virtual (`venv`) y dependencias.

### 1.2 Cómo instalar y arrancar en Día Uno

#### En macOS
1. Abre el instalador **`Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.37.dmg`** y arrastra **Kraken Media Server.app** a `Aplicaciones`.
2. La primera vez que la abras, si macOS bloquea la app por firma local ad-hoc:
   * Ve a **Ajustes del Sistema → Privacidad y seguridad** y pulsa **Abrir de todos modos** (o haz clic derecho sobre la app → **Abrir**).
3. *(Opcional — inicio automático en segundo plano)*: ejecuta **`instalar_servicio_mac.command`** para registrar el servicio LaunchAgent al iniciar sesión.
4. Si corres desde el código fuente del repositorio:
   * Primera vez: `bash ./instalar_mac.sh`
   * Arranque normal: `bash ./iniciar_mac.command`

#### En Windows
1. **Con scripts del repositorio (Recomendado para actualizaciones directas):**
   * Primera vez: haz doble clic en **`fixer.bat`** para crear `venv`, instalar paquetes y verificar herramientas.
   * Uso diario: ejecuta **`launcher.bat`** (abre Kraken Desktop con el **Modo Offline PWA** habilitado) o **`iniciar_webview.bat`**.
   * Pruebas paralelas sin afectar el servidor principal: ejecuta **`iniciar_staging.bat`** (levanta en puerto `5050`).
2. **Para compilar ejecutable propio (`.exe`):**
   * Ejecuta **`generar_exe_windows.bat`** en tu PC Windows; generará `dist\KrakenOffline\KrakenOffline.exe` listo para usar o empaquetar.

### 1.3 Mapa de Puertos y Red

Kraken detecta el puerto siguiendo esta prioridad:
`Variable PORT` → `Variable KRAKEN_PORT` → `runtime_config.json["port"]` → `Puerto por defecto según sistema`

| Sistema / Modo | Puerto por defecto | Acceso Local | Acceso Red Casa (LAN) |
| :--- | :---: | :--- | :--- |
| **macOS** (`Kraken Media Server.app`, `iniciar_mac.command`) | **`7777`** | `http://127.0.0.1:7777` | `http://<IP-de-tu-Mac>:7777` |
| **Windows** (`launcher.bat`, `KrakenOffline.exe`) | **`5000`** | `http://127.0.0.1:5000` | `http://<IP-de-tu-PC>:5000` |
| **Windows Staging** (`iniciar_staging.bat`) | **`5050`** | `http://127.0.0.1:5050` | `http://<IP-de-tu-PC>:5050` |

> Si el puerto principal está ocupado, `resolve_port()` prueba automáticamente los 10 puertos siguientes (`7778`, `5001`, etc.) e imprime la URL final activa en consola.

### 1.4 Asistente Inicial (Primer Ingreso)
La primera vez que entres verás la pantalla de **Configuración Inicial**:
1. **Usuario Admin y Avatar:** elige un avatar de Kraken, tu nombre de usuario y una contraseña segura (**mínimo 8 caracteres**).
2. **PIN para contenido +18:** de **4 a 8 números**. Solo sirve para mostrar el contenido `+18` en cada dispositivo.
   * Administrar (*Servidor*, *Usuarios*, borrar, mover, editar, descargar al servidor) depende de tu **cuenta de administrador**, no del PIN.
   * Si vienes de una versión anterior y nunca lo cambiaste, sigues con el de fábrica: cámbialo en *Ajustes → Servidor y Rutas*.
3. **Ruta de Archivos (`media_path`):** selecciona tu disco o carpeta raíz (ej. `/Volumes/NAS EDER` en macOS o `D:\Mis Discos` en Windows). Kraken trabajará sobre la subcarpeta **`Kraken Media`** dentro de esa ruta (o directamente sobre esa carpeta si ya se llama `Kraken Media`).
4. **Estructura recomendada dentro de `Kraken Media/`:**
   ```text
   Kraken Media/
   ├── Musica/
   │   ├── Artista/Album/01 - Cancion.mp3
   │   └── ...
   ├── OSTs/                     # Bandas sonoras (se muestran en Modo OST Nerd)
   └── Videos/
       ├── Peliculas/
       │   └── Inception (2010) [tmdb-27205]/Inception.mkv
       └── Series/
           └── Breaking Bad [tmdb-1396]/Season 01/S01E01.mkv
   ```
   > 💡 Tip: poner `[tmdb-ID]` en la carpeta mejora la precisión al 100%, aunque **`Auto-Tag TMDB`** también busca automáticamente por nombre y año.
5. **Primer Escaneo:** al entrar con tu cuenta Admin, abre el menú lateral (☰) o menú de usuario (arriba a la derecha) y pulsa **Sincronizar** para indexar toda tu colección en `kraken.db`. Luego ve a **Descargar → Historial** (o catálogo de Video) y corre **Auto-Tag TMDB** para poblar carátulas, sinopsis, sagas y tráilers.

### 1.5 Guía Paso a Paso: Cómo Sacar y Configurar Todas las APIs

Todas las credenciales se configuran desde **Avatar (arriba derecha) → Configuración → Servidor → APIs Externas y Servicios** (solo SuperAdmin). Se guardan en `runtime_config.json` en el servidor y **nunca se envían al navegador**.

#### 1. Spotify Web API *(Opcional — Desbloquea playlists de >100 canciones)*
Sin autorización, Spotify solo expone en modo público hasta 100 canciones por enlace (*embed*). Desde 2026, Spotify exige autenticación **OAuth de usuario** sobre el endpoint `/v1/playlists/{id}/items` para leer listas completas (**hasta 2,000 canciones**):
1. Abre Kraken en **Configuración → Servidor → APIs Externas y Servicios** y copia la **Redirect URI** que aparece en la tarjeta de Spotify (ejemplo: `https://tu-dominio.com/api/spotify/oauth/callback` o `http://127.0.0.1:7777/api/spotify/oauth/callback`).
2. Ve a [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), inicia sesión y abre tu App (o pulsa **Create app** marcando **Web API**):
   * En **Settings → Redirect URIs**, pega la **Redirect URI** que copiaste de Kraken y pulsa **Add** → **Save**. *(Spotify no acepta `localhost`, siempre usa tu dominio `https://...` o `127.0.0.1`)*.
   * En **Settings → Basic Information**, copia **Client ID** y pulsa **View client secret** para copiar **Client Secret**.
   * Si tu App está en **Development Mode**, asegúrate de tener Spotify Premium en esa cuenta (o agregarte en **User Management** del Dashboard).
3. En Kraken pega **Client ID** y **Client Secret** y pulsa **`Conectar Cuenta de Spotify`**:
   * ⚠️ **No necesitas User ID**; tras autorizar una sola vez, Kraken guarda el `refresh_token` en el servidor y la insignia cambiará a **`Spotify API Conectada ✓`** tanto en Ajustes como en el Descargador. Si pegas una playlist pública de **otro usuario** con más de 100 canciones y Spotify limita el endpoint por Development Mode, guárdala en tu propia cuenta en Spotify (*⋯ → Agregar a otra playlist → Nueva playlist*) o pega las pistas en texto.

#### 2. TMDB API (v3) *(Pósters, Sagas, Reparto y Tráilers)*
- Kraken ya incluye una **clave integrada** funcionando desde el día uno.
- Si deseas usar tu propia clave personal gratuita:
  1. Regístrate en [themoviedb.org](https://www.themoviedb.org/).
  2. Ve a **Ajustes → API** ([themoviedb.org/settings/api](https://www.themoviedb.org/settings/api)) y solicita una clave **Developer**.
  3. Copia tu **Clave de la API (v3 auth)** y pégala en **API key de TMDB** en Kraken.

#### 3. Last.fm API *(Artistas Similares y Radio Kraken)*
- Kraken ya incluye una **clave integrada** funcionando desde el día uno.
- Si prefieres tu propia clave:
  1. Entra a [last.fm/api/account/create](https://www.last.fm/api/account/create).
  2. Crea una aplicación rápida (el Callback URL puede quedar vacío) y copia la **API Key** generada en **API key de Last.fm**.

#### 4. SubDL API *(Opcional — Subtítulos Online `.srt`)*
1. Regístrate gratis en [subdl.com](https://subdl.com).
2. Ve a tu perfil / panel de API y copia tu **API Key**.
3. Pégala en **API key de SubDL** durante el asistente inicial o en **Configuración → Servidor**.

#### APIs públicas automáticas (no requieren llave)
- **LRCLIB** (letras sincronizadas `.lrc`), **Deezer / iTunes / MusicBrainz** (fotos y géneros musicales), **Podnapisi** (respaldo de subtítulos) y **GitHub Releases** (aviso de actualización).

### 1.6 Dashboard en Vivo, Consola Integrada y Administración
Desde **Avatar (arriba derecha) → Configuración** (solo visible para SuperAdmin):
* **📊 Dashboard en Vivo:** muestra en tiempo real los streams activos (usuario, dispositivo, IP, **Direct Play** vs **Transcoding HLS**, Watch Party y sesiones HLS huérfanas) con botones **Detener** y **Detener Todos** para cortar reproducciones y liberar FFmpeg ante saturación; **Actividad Reciente Global** filtrable por usuario y evento (*Audio*, *Video*, *Logins*, *Compartidos*, *Watch Party*, *Detenidos*); uso de disco **Música vs Video**; RAM/CPU; expiración Beta y **💻 Consola del Servidor en Vivo** responsiva.
* **👥 Usuarios e 🎟️ Invitaciones:**
  * Crea usuarios directos o genera códigos **`KRK-XXXX`** de tipo **Permanente** o **Beta Temporal** (de 24 horas hasta 30 días).
  * Puedes extender horas (`+24h`, `+3d`, `+7d`), convertir a permanente o eliminar cualquier usuario (la eliminación revoca su sesión JWT en vivo al instante).
* **🔒 Bóveda +18:** define clasificaciones de edad restringidas o marca títulos específicos como privados para exigir PIN Maestro tanto en la web como en Android TV.

### 1.7 Acceso Remoto (Cloudflare Tunnel y Google Cast)
1. Para acceso rápido con URL HTTPS temporal: ejecuta **`iniciar_tunel_mac.command`** (macOS) o **`start_offline_tunnel.bat`** (Windows).
2. Para dominio propio permanente (ej. `https://kraken.tudominio.com`):
   * Crea un túnel Cloudflare Zero Trust apuntando a `http://127.0.0.1:7777` (Mac) o `http://127.0.0.1:5000` (Windows).
   * Pega tu URL `https://tu-dominio.com` en **Configuración → Servidor → URL Pública / Dominio** y guarda.
   * Con esto, los enlaces `/share/...`, los códigos QR de `/fiesta` y **Google Cast / Chromecast** funcionarán tanto dentro como fuera de tu red Wi-Fi.

### 1.8 Respaldo y Logs de Diagnóstico
Si vas a migrar de computadora, respalda estas rutas:
- **macOS AppData:** `~/Library/Application Support/Kraken Media Server/`
- **Windows AppData:** `%APPDATA%\Kraken Media Server\`
  *(Contienen `runtime_config.json`, `users_vault.json`, `logs/security.log` y `startup_error.log`)*.
- **Base de datos de biblioteca:** `<carpeta_media>/Kraken Media/kraken.db`.

---

## 🎧 Parte 2 — Guía de Uso Diario para Todos los Usuarios

### 2.1 Cómo Entrar a Kraken
* **En PC o Celular:** abre el enlace del servidor en tu navegador.
  * Elige tu tarjeta de perfil en **"¿Quién está viendo?"** e ingresa tu contraseña.
  * Si recibiste un código **`KRK-XXXX`**, pulsa **"Tengo código de invitación"** para crear tu cuenta y elegir tu avatar.
  * También puedes pulsar **QR Login** y autorizar la sesión desde otro dispositivo donde ya estés conectado.
* **Instalar en tu celular como App (PWA):** en Chrome (Android) o Safari (iOS), usa **"Agregar a pantalla de inicio"** / **"Instalar aplicación"**.

### 2.2 Música, Reproductor Móvil y Controles del Sistema
* **Explora tu música:** cambia entre las pestañas **Todo**, **Tracks**, **Albums**, **Artists** y **Playlists**, o abre el menú lateral (☰) para ir a **❤️ Mis Favoritos**, **Explorador** (carpetas), **OST Nerd** o **Offline Files**.
* **Mixes automáticos:** *Para Ti Hoy*, *Top 50*, *Alta Energía & Ritmo*, *Chill & Noche*, *Joyas Olvidadas*, *Radar de Novedades* y *Radio Kraken*.
* **Barra de Reproducción Móvil (anclada abajo):**
  * Diseño vertical limpio sin etiquetas de kbps encima del título: arriba verás **❤️ Favorito**, **➕ Agregar a Playlist**, el botón **⋮** estilo Spotify y **⌄ Minimizar** (en escritorio y pantalla completa sigues viendo el formato y bitrate).
  * Al tocar **⋮** accedes de forma limpia a: **Ver Letras**, **Guardar offline** *(en modo PWA/Offline)*, **Cola de reproducción**, **Dispositivos / Conectar** y **Compartir enlace**.
* **Controles nativos del sistema (macOS, Windows y Android):** sin necesidad de instalar APK móvil, Kraken envía carátula, título, artista, estado y barra de tiempo interactiva al **Centro de Control / Barra de menús en macOS**, al reproductor **SMTC en Windows** y a la **notificación / pantalla de bloqueo en Android** (también desde Chrome o PWA instalada).
* **Letras Karaoke y Story Cards HD:** abre **Ver Letras** para seguir verso por verso con ajuste de desfase (`±0.5s`), buscar manualmente en LRCLIB o pegar/guardar `.lrc`; pulsa el icono de historia en el reproductor o en Letras para crear una tarjeta **`1080×1920` JPG** lista para Instagram/WhatsApp.

### 2.3 Playlists Propias e Importar desde Spotify (Sin Descargar)
* Crea playlists personalizadas desde el menú lateral o usando **➕ Agregar a Playlist** directo en el reproductor o sobre cualquier canción.
* **Importar Playlist de Spotify a tu Cuenta:**
  1. Abre **Avatar (arriba derecha) → Importar Playlist Spotify** *(o desde Configuración → Importar de Spotify / Playlists)*.
  2. Pega el enlace de la playlist/álbum público de Spotify, o pega la lista en texto (`"Artista - Canción"`) / CSV si supera 100 temas y el servidor no tiene Spotify Web API configurada.
  3. Pulsa **Comparar Playlist**: verás qué porcentaje existe en Kraken y podrás pulsar **Crear Playlist en Mi Cuenta** para guardarla lista para reproducir y descargar offline en un clic.

### 2.4 Escuchar Sin Internet (Modo Offline PWA)
1. En el menú lateral (☰) puedes descargar cualquier playlist completa (incluyendo **❤️ Mis Favoritos**) o canciones individuales pulsando **Offline** / **Guardar offline**.
2. Kraken descarga hasta **500 canciones** en tu navegador/PWA (3 descargas simultáneas, con progreso guardado si cierras la app o cancelas).
3. En la barra superior del menú lateral, activa el interruptor **Status: Online → Offline** para navegar y escuchar tu música descargada en avión, carretera o sin datos móviles.

### 2.5 Películas, Series, Sinapsis 2.0 y Subtítulos Personalizables
Al cambiar a **🎬 Video** tienes herramientas rápidas y limpias en la cabecera:
1. **Categorías y Géneros:** alterna entre *Todo*, *Películas*, *Series*, *Favoritos*, carpetas, géneros y la fila dinámica de **Cine Mixes** verticales (`2:3`) por temáticas, subgéneros y directores.
2. **🌍 Países (Estilo MUBI):** botón de mundo junto a `¿Qué veo?` para explorar tu cine por país de origen con bandera y contador.
   * **Colecciones:** en la portada de Video hay filas de **Cine del mundo** (banderas), **Directores** y **Para ver según el tema**. Al abrir una ves su portada y todos tus títulos. En Android TV y Roku también hay **Sagas** y **Por época**.
3. **Embudo de Filtros (`⚙️` junto al buscador):** despliega en un menú translúcido todas las opciones avanzadas:
   * **Tamaño de tarjetas (`S / M / L`)** y **Ordenar por** (*Recientes*, *Mejor nota*, *Más nuevas*, *Clásicas*, *A-Z*, *Más cortas*)
   * **Agrupar Sagas** (junta franquicias como *Harry Potter* o *Toy Story* en 1 tarjeta)
   * **Calidad y Estado** (`❤️ Mis Favoritos`, `✨ 4K UHD`, `🇲🇽 Español`, `🆕 Sin ver`, `⭐ Top 7.5+`, `🔥 Erótico / +18`)
   * **Época / Década** y **Duración**
4. **✨ ¿Qué veo? y 🧠 Sinapsis Kraken 2.0:** herramientas para elegir qué ver sin perder tiempo:
   * **🧠 Sinapsis Kraken (6 pasos + 🌌 Mapa Cerebral):** responde 6 preguntas rápidas de ánimo/ritmo para revelar tu Match ideal (con memoria para no repetir películas ya descartadas) o explora tu **Mapa Cerebral** neuronal con las conexiones de lo que has visto.
   * **Descubre hoy**, **🎲 Ruleta** interactiva y **🔀 Maratón** continuo.

Dentro de cualquier ficha de película/serie puedes ver su **tráiler en YouTube**, reparto clicable por **actor o director** y películas similares. Desde **Configuración → Subtítulos** (o directo en el reproductor) puedes ajustar en vivo el **tamaño**, **estilo** (*Netflix*, *Sombra suave*, *Amarillo clásico*), **color**, **fuente** y **posición elevada** de los subtítulos limpios.

* **Seguir viendo inteligente (Multi-Usuario y Series):** cada perfil guarda automáticamente su progreso al pausar, adelantar o cerrar. En **Series**, Kraken muestra una sola tarjeta con el capítulo en curso (`T1:E2`) y, cuando terminas un episodio (≥90% o al concluir), prepara automáticamente el **Siguiente episodio** hasta completar la serie (en Web, Android TV y Roku).

### 2.6 Radar, Control Remoto y Watch Party 2.0 (Invitar Amigo + Modo Sala `3+`)
* Abre el **Radar** desde el **botón compacto en la barra superior** *(en celular)* o desde la **píldora flotante** en la esquina inferior derecha *(en escritorio)* para ver tus equipos activos, salas de cine abiertas y amigos conectados:
  * **Tus propios dispositivos:** controla reproducción (Play/Pausa/Siguiente/Anterior) y ajusta el **volumen remoto** de tu PC, tablet o TV desde tu celular.
  * **Segunda Pantalla (`Cine Remote`):** cuando ves una película en PC o TV, tu celular se sincroniza para cambiar audio, subtítulos, volumen y adelantar/atrasar al instante.
  * **🍿 Watch Party 2.0 (Botón de Fiesta dentro del reproductor o en el Radar):**
    1. **Pestaña `Invitar Amigo` (`1 a 1`):** envía invitación directa a uno o varios amigos conectados; la película **nunca** se abre sola en su pantalla a menos que pulsen explícitamente **Unirse**.
    2. **Pestaña `Modo Sala (3+)`:** abre una sala grupal visible en **Salas de Cine en Vivo** dentro del Radar para que entren 3 o más amigos en 1 clic. Todos comparten **el mismo stream HLS del servidor** (sin abrir múltiples procesos FFmpeg), y con **`🔒 Control del organizador`** activo solo el anfitrión pausa, adelanta o cambia el idioma de audio para todo el grupo, mientras cada invitado elige libremente sus **subtítulos**, **volumen**, **pantalla completa** y participa en el **chat en vivo + reacciones Danmaku**.

### 2.7 🎉 Modo Fiesta (`/fiesta`) y 🔗 Enlaces Compartidos (`/share`)
* **Modo Fiesta:** cuando el anfitrión activa **Fiesta** en Música y muestra el QR, cualquier persona presente puede escanearlo desde su celular, poner su nombre, pedir canciones del catálogo y votar con **🔥** para que suenen antes.
* **Enlaces Compartidos (`/share/<token>`):** envía una canción con enlace temporal (1 hora a 7 días), genera su código **QR**, consulta sus visitas o revócalo en **Mis enlaces activos** dentro del modal de Compartir.

### 2.8 Ver en Smart TV (`KrakenMS.apk` en Android TV y `KrakenRoku.zip` en Roku OS)
* **Android TV / Google TV (`KrakenMS.apk`):**
  1. Instala y abre **`KrakenMS.apk`** en tu televisor Android TV / Google TV.
  2. Escanea el **Código QR** en pantalla desde tu celular o escribe el código de 6 dígitos en `/tv-verify`.
  3. Disfruta la interfaz **OLED cinematográfica** con sidebar lateral, Hero `16:9`, filtros por País/Orden/Género, **Sinapsis**, menú **`Aa Subtítulos`** personalizable en vivo y adaptación automática de video.
* **Roku TV / Roku OS (`KrakenRoku.zip`):**
  1. Activa el Modo Desarrollador en tu Roku (`Home 3×, Up 2×, Right, Left, Right, Left, Right`), abre `http://<IP-de-tu-Roku>` en tu navegador y sube **`KrakenRoku.zip`** en *Development Application Installer*.
  2. Conecta la URL de tu servidor Kraken e inicia sesión con tu cuenta: tendrás catálogo OLED completo de Películas, Series y Música, rieles rápidos de similares y temporadas, **Sinapsis**, reproductor de video con OSD de 2 filas y subtítulos `.srt` limpios, y reproductor de música con **karaoke `.lrc` sincronizado**.

---

### ❓ Solución Rápida para Usuarios
* **No me deja descargar canciones offline con datos móviles:** Kraken pide confirmación cuando no estás en Wi-Fi para cuidar tu plan de datos; acepta el aviso o descarga en Wi-Fi.
* **Mi cuenta Beta expiró:** pide al administrador que renueve tu tiempo o pase tu perfil a permanente desde **Usuarios**.
* **No veo una película que acabo de pedir:** espera a que el administrador ejecute **Sincronizar** o verifica si tienes el **Modo Niños** activo.
* **La página tarda en abrir en red móvil:** espera unos segundos mientras `#loader` descarga el catálogo completo; si supera 14s verás botones de **Reintentar** o **Continuar en segundo plano**.
