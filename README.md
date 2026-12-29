# 🐙 Kraken Media Server (`v5.0.2.44.26`)

[![Descargas](https://img.shields.io/github/downloads/arsdaemonia-design/kraken-media-server/total?label=descargas&color=d847ee&labelColor=0b0f17)](https://github.com/arsdaemonia-design/kraken-media-server/releases)

Kraken es un servidor de medios para tu casa. Organiza tu **música, películas, series y anime**, y los reproduce en la computadora, el celular, Android TV y Roku. Tus archivos se quedan en tu disco.

> 📘 **¿Quieres aprender a usarlo?** Lee la **[Guía de usuario](GUIA_DE_USUARIO.md)**: instalación, túnel, usuarios, contraseñas, APIs y todas las funciones paso a paso.
>
> Este README resume qué hace el proyecto, cómo está organizado y cómo se compila.

**Estado:** diciembre de 2026.

| Parte | Versión | Archivo |
| :--- | :--- | :--- |
| Servidor, web y app de Mac (Apple Silicon) | `5.0.2.44.26` | `Kraken_Media_Server_macOS_Apple-Silicon_v5.0.2.44.26.dmg` |
| Android TV y Google TV | `5.0.2.44.24` | `KrakenTV.apk` |
| Teléfono Android | `5.0.2.44.24` | `KrakenMobile.apk` |
| Roku | `5.0.50` | `KrakenRoku.zip` |
| Windows | Se genera en un PC con Windows | `generar_exe_windows.bat` |

La Mac o el PC es el servidor de todo lo demás: actualízalo primero.

## Índice

1. [Qué hace](#1-qué-hace)
2. [Novedades desde la 5.0.2.37](#2-novedades-desde-la-50237)
3. [Instalación rápida](#3-instalación-rápida)
4. [Puertos, datos y variables](#4-puertos-datos-y-variables)
5. [Usuarios, contraseñas y seguridad](#5-usuarios-contraseñas-y-seguridad)
6. [APIs externas](#6-apis-externas)
7. [Acceso remoto](#7-acceso-remoto)
8. [Cómo se reproduce el video](#8-cómo-se-reproduce-el-video)
9. [Qué puede hacer cada app](#9-qué-puede-hacer-cada-app)
10. [Estructura del proyecto](#10-estructura-del-proyecto)
11. [Compilar y probar](#11-compilar-y-probar)
12. [Límites conocidos](#12-límites-conocidos)
13. [Más documentación](#13-más-documentación)
14. [Publicar una versión](#14-publicar-una-versión)
15. [Apoya el proyecto](#15-apoya-el-proyecto)

---

## 1. Qué hace

**Música**
- Vistas por canción, álbum, artista, playlist y carpeta, y sección OST Nerd para bandas sonoras.
- Mixes automáticos que duran todo el día, y Radio Kraken por similitud.
- Letras sincronizadas, tarjetas para historias y controles en la pantalla de bloqueo.
- Playlists que empiezan con tus favoritas, lo más escuchado, un género o un artista.
- Importar playlists de Spotify comparándolas con tu biblioteca.
- Podcasts por RSS, con avance por episodio.
- Descarga para escuchar sin conexión.
- Ahorro de datos: 160, 96 o 64 kbps.

**Video**
- Pósters, sinopsis, reparto, sagas y tráilers de TMDB.
- Seguir viendo por usuario y siguiente episodio automático.
- Colecciones por país, director y tema.
- Sinapsis (recomendador), Ruleta y Maratón.
- Cambio de audio, calidad y subtítulos sin perder el minuto.
- Búsqueda de subtítulos en línea y ajuste de sincronía.

**En grupo**
- Salas de Cine con chat y reacciones, también para amigos sin cuenta.
- Enlaces temporales para compartir una canción, película o episodio.
- Modo Fiesta: tus invitados piden canciones y votan.
- Control remoto entre tus dispositivos.

**Administración**
- Usuarios permanentes y beta, invitaciones, Modo Niños y Bóveda +18.
- Panel **Estado del servidor** con avisos, reproducciones, actividad, lo más reproducido y consola.
- Descargador con `yt-dlp` y `SpotDL`, y edición de metadatos.

## 2. Novedades desde la 5.0.2.37

**TVs**
- Rediseño de Android TV y Roku: menú de iconos arriba, arte a pantalla completa y filas de pósters.
- Reproductores nuevos de video y de música, con letra sincronizada.
- Audio, subtítulos, calidad y siguiente episodio en ambas.
- Salas en ambas TVs. Desde Android TV también se crean y se comparte con QR.
- Catálogo completo en una sola petición, para abrir antes la biblioteca.
- Las órdenes del control remoto ahora también funcionan en Roku.

**Colecciones**
- Cine del mundo con banderas, Directores y temas. En las TVs, además, Sagas y Por época.

**Dispositivos**
- Cada cuenta conserva su lista de dispositivos, aunque estén apagados. Se pueden renombrar y quitar.
- La lista está en el Radar, y **Vincular TV** solo conecta pantallas. Solo el administrador ve y controla los dispositivos de otras personas.
- El reproductor de música muestra y maneja lo que suena en el dispositivo controlado.
- El control remoto confirma si la orden llegó.
- Se puede mandar un video en un minuto concreto, o música con su cola.

**Reproductor web**
- Selector de calidad de Original a 360p, menú en español, proporción de imagen y botón Volver visible mientras carga.
- Corregidos los cambios de audio y calidad que congelaban la imagen o perdían el minuto.
- La búsqueda y la selección de música ya no se quedan atrapadas en otra vista.

**Compartir y Salas**
- Enlaces temporales también para películas y episodios.
- Salas públicas o privadas, con código de 6 caracteres y entrada sin cuenta en `/sala/<código>`.
- Una sola conversión de video para toda la Sala.
- El chat y las reacciones aparecen sobre el video, también a pantalla completa y en Roku.
- Se puede abrir desde el celular la Sala del video que se ve en otra pantalla.
- Quien organiza puede cerrar la puerta, expulsar, pasar el control y cambiar de película.

**Seguridad**
- Administrar depende del rol de la cuenta. El PIN solo muestra contenido +18.
- La primera configuración solo se permite desde el servidor o la red local.

**Estabilidad**
- El servidor ya no se bloquea al abrir y cerrar muchas pestañas.
- Los archivos temporales se borran al cerrar el reproductor o la pestaña.
- No se empiezan conversiones con menos de 5 GB libres.
- Opción para mantener despiertos el equipo y el disco externo.
- Pantallas de carga que explican qué está pasando.

El detalle por versión está en [Cambios.md](Cambios.md).

## 3. Instalación rápida

**Mac:** abre el `.dmg`, arrastra la app a Aplicaciones y ábrela desde ahí. Desde el código:

```bash
bash ./instalar_mac.sh
bash ./iniciar_mac.command
```

**Windows:** ejecuta `fixer.bat` la primera vez y `launcher.bat` cada día.

**Después:** abre `http://127.0.0.1:7777` en Mac o `http://127.0.0.1:5000` en Windows, crea la cuenta de administrador, elige tu carpeta y pulsa **Sincronizar**.

**Teléfono:** instala `KrakenMobile.apk`. Al actualizar, instálalo encima: si desinstalas, se pierde la música descargada.

**Android TV:**

```bash
adb install -r -d KrakenTV.apk
```

**Roku:** con el modo desarrollador activado y la IP de tu TV:

```bash
bash KrakenRoku/instalar_roku.sh 192.168.1.50
```

Los pasos completos están en la [guía](GUIA_DE_USUARIO.md#12-instalar-el-servidor).

## 4. Puertos, datos y variables

| Entorno | Puerto |
| :--- | :---: |
| Mac | `7777` |
| Windows | `5000` |
| Windows, pruebas (`iniciar_staging.bat`) | `5050` |

El orden de prioridad es `PORT`, `KRAKEN_PORT`, `runtime_config.json` y el puerto por defecto. Si está ocupado, se prueban los 10 siguientes.

**Dónde guarda los datos**

| Qué | Dónde |
| :--- | :--- |
| Ajustes, claves y usuarios (Mac) | `~/Library/Application Support/Kraken Media Server/` |
| Ajustes, claves y usuarios (Windows) | `%APPDATA%\Kraken Media Server\` |
| Biblioteca (SQLite) | `<tu carpeta>/Kraken Media/kraken.db` |
| Trozos temporales de video | `temp_streams`, en la carpeta de ajustes |

En la carpeta de ajustes, `runtime_config.json` tiene la configuración y las claves, `users_vault.json` el respaldo de usuarios y `logs/` los registros. **No subas esa carpeta a ningún repositorio.**

**Variables de entorno opcionales**

| Variable | Para qué |
| :--- | :--- |
| `PORT`, `KRAKEN_PORT` | Puerto |
| `KRAKEN_MEDIA_PATH` | Carpeta de la biblioteca |
| `KRAKEN_APPDATA_DIR` | Carpeta de ajustes; útil para pruebas aisladas |
| `KRAKEN_HEADLESS=1` | Arrancar sin ventana |
| `PUBLIC_SERVER_URL`, `CAST_PUBLIC_URL` | Dirección pública y de Chromecast |
| `TMDB_API_KEY`, `LASTFM_API_KEY`, `SUBDL_API_KEY` | Claves de APIs |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REFRESH_TOKEN` | Spotify |

## 5. Usuarios, contraseñas y seguridad

| Rol | Qué puede hacer |
| :--- | :--- |
| Administrador | Todo: usuarios, ajustes, descargas, edición y borrado |
| Usuario | Ver, escuchar, sus playlists, Salas, Fiesta y enlaces |
| Beta | Lo mismo que un usuario, hasta que caduca |
| Invitado sin cuenta | Solo la Sala, la Fiesta o el enlace que recibió |

- **Contraseñas:** 8 caracteres como mínimo. Se guardan cifradas de forma irreversible (PBKDF2 con sal).
- **PIN +18:** de 4 a 8 números. No da permisos de administración.
- **Invitaciones:** códigos `KRK-XXXX` de un solo uso, permanentes o beta de 24 horas a 30 días.
- **Código en dos pasos:** opcional por cuenta (TOTP), con 8 códigos de recuperación.
- **Intentos fallidos:** 5 errores bloquean durante 5 minutos. El administrador ve los accesos recientes en **Usuarios**.
- **Sesiones:** duran 30 días. Al eliminar una cuenta se cierran al momento.
- **Contenido +18 u oculto:** no se puede compartir ni abrir a invitados sin cuenta.

Cómo cambiar o recuperar cada una: [guía, sección 1.7](GUIA_DE_USUARIO.md#17-contraseñas-y-pin).

**Este repositorio es público.** No guardes en él contraseñas, tokens, `runtime_config.json`, `.kraken_secret` ni exportaciones de tu biblioteca.

## 6. APIs externas

Se configuran en **Configuración → Servidor → APIs Externas y Servicios**, solo como administrador.

| Servicio | Para qué | Clave |
| :--- | :--- | :--- |
| [TMDB](https://www.themoviedb.org/settings/api) | Pósters, sinopsis, reparto, sagas y tráilers | Incluida; puedes usar la tuya |
| [Last.fm](https://www.last.fm/api/account/create) | Artistas similares y Radio Kraken | Incluida; puedes usar la tuya |
| [SubDL](https://subdl.com) | Subtítulos | Opcional |
| [Spotify](https://developer.spotify.com/dashboard) | Listas de más de 100 canciones | Opcional: Client ID, Client Secret y autorización |
| LRCLIB, Deezer, iTunes, MusicBrainz, Podnapisi | Letras, géneros, fotos y subtítulos | No necesitan |

Cómo obtener cada una: [guía, sección 1.8](GUIA_DE_USUARIO.md#18-claves-de-servicios-externos-apis).

## 7. Acceso remoto

Con un túnel de Cloudflare no hace falta abrir puertos en el router.

- **Dirección fija:** crea un túnel en Cloudflare Zero Trust que apunte a `http://127.0.0.1:7777` (Mac) o `http://127.0.0.1:5000` (Windows). En Mac, `iniciar_tunel_mac.command` pide el token la primera vez y lo guarda fuera del proyecto.
- **Dirección temporal:** `start_offline_tunnel.bat` en Windows.
- **Después:** escribe la dirección en **Configuración → Servidor → URL Pública**, para que la usen los enlaces, los QR y Chromecast.

Paso a paso: [guía, sección 1.9](GUIA_DE_USUARIO.md#19-entrar-desde-fuera-de-casa-túnel).

## 8. Cómo se reproduce el video

1. Si el dispositivo puede leer el archivo, se envía tal cual (`Direct Play`).
2. Si no, FFmpeg lo convierte a HLS mientras se ve. Pasa con muchos `.mkv`, al elegir otro audio o al bajar la calidad.
3. Los trozos van al disco interno del servidor y se borran al cerrar.

**No hace falta convertir la biblioteca a H.265:** ocuparía menos, pero más dispositivos necesitarían conversión al reproducirla.

## 9. Qué puede hacer cada app

| Función | Web y escritorio | Teléfono Android | Android TV | Roku |
| :--- | :---: | :---: | :---: | :---: |
| Películas, series y música | Sí | Sí | Sí | Sí |
| Audio, subtítulos y calidad | Sí | Sí | Sí | Sí |
| Colecciones | Sí | Sí | Sí | Sí |
| Entrar a Salas | Sí | Sí | Sí | Sí |
| Crear Salas | Sí | Sí | Sí | No |
| Compartir con enlace | Sí | Sí | Sí | No |
| Recibir órdenes del control remoto | Sí | Sí | Sí | Sí, menos volumen |
| Música sin conexión | Hasta 500 canciones | Sí | No | No |
| Administrar el servidor | Sí | Sí | No | No |

En iPhone se usa la web, con **Agregar a pantalla de inicio**.

## 10. Estructura del proyecto

| Ruta | Contenido |
| :--- | :--- |
| `app.py`, `app_offline.py` | Servidor y ventana de escritorio |
| `config.py`, `state.py`, `utils.py` | Configuración, estado en memoria y utilidades |
| `routes/` | API: general (`api.py`), video (`hls.py`), archivos (`media.py`) y TVs (`tv_api.py`) |
| `services/` | Biblioteca, base de datos, acceso, conversión, metadatos, subtítulos y colecciones |
| `templates/`, `assets/`, `sw.js` | Interfaz web y modo offline |
| `KrakenTV/` | App de Android en Kotlin, con versiones `tv` y `mobile` |
| `KrakenRoku/` | App de Roku en BrightScript y SceneGraph |
| `tests/` | Pruebas |

## 11. Compilar y probar

| Qué | Cómo |
| :--- | :--- |
| App de Mac (`.dmg`) | `bash generar_dmg_mac.command 5.0.2.44.26` |
| App de Windows (`.exe`) | `generar_exe_windows.bat`, en Windows |
| Android TV y teléfono | `bash generar_apk_android.command` |
| Roku | `KrakenRoku.zip` contiene la carpeta `KrakenRoku/` empaquetada |

**Pruebas:** usa siempre carpetas temporales con `KRAKEN_APPDATA_DIR` y `KRAKEN_MEDIA_PATH`, para no tocar tu biblioteca. No ejecutes `tests/test_new_features.py` en el equipo donde corre tu servidor.

## 12. Límites conocidos

- **Formatos:** la sincronización añade `mp3`, `m4a`, `wav`, `mp4`, `mkv` y `webm`. Otros, como `flac`, `ogg` o `avi`, no se añaden.
- **Roku:** no puede crear Salas ni recibir cambios de volumen.
- **Video sin conexión:** todavía no existe.
- **IPTV, audiolibros y libros:** solo hay pantallas de "próximamente".
- **Windows e Intel:** no hay instalador publicado de la `.23`.

## 13. Más documentación

- **[Guía de usuario](GUIA_DE_USUARIO.md)**
- [Registro de cambios](Cambios.md)
- [Android TV y teléfono](KrakenTV/README.md)
- [Página de Kraken](https://arsdaemonia-design.github.io/kraken-media-server/)

## 14. Publicar una versión

Al subir una etiqueta, GitHub Actions compila Mac (Apple Silicon e Intel), Windows, Android y Roku, y publica todo en [Releases](https://github.com/arsdaemonia-design/kraken-media-server/releases). La etiqueta debe coincidir con `OFFLINE_VERSION`:

```bash
git tag v5.0.2.44.26
```

```bash
git push origin v5.0.2.44.26
```

Los APK solo se adjuntan si el repositorio tiene el secreto `ANDROID_KEYSTORE_BASE64`: la firma de los APK anteriores, en base64. Con otra firma, Android no deja actualizar encima.

## 15. Apoya el proyecto

Si Kraken te sirve, puedes [invitarme un café en Ko-fi](https://ko-fi.com/I8J82DBPFP).
