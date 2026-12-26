# Kraken TV (Android)

Cliente Android TV nativo para el backend Flask de Kraken. La app usa Leanback para navegación con D-pad y Media3/ExoPlayer para HLS. El catálogo se carga en segundo plano en páginas de hasta 60 títulos; Glide solicita y decodifica pósteres a 185×278 RGB_565.

## Conexión

1. Instala y abre la app en Android TV.
2. Inicia sesión con el nombre de usuario y contraseña de Kraken; también puedes escribir el correo si la cuenta usa uno. El backend TV actualizado busca por username y conserva el acceso por correo para compatibilidad.
3. Escribe la URL de tu propia instancia Kraken en el formulario. La app no viene apuntada a un servidor del desarrollador.
4. La biblioteca agrupa los episodios en una tarjeta por serie usando la carpeta anterior a `Season`/`Temporada`; también funciona como fallback si un backend anterior devuelve episodios sueltos. Al abrir la tarjeta, la app deja elegir temporada y episodio. El reproductor solicita token de streaming, crea su sesión HLS y presenta las pistas de subtítulos recibidas del servidor.
5. En la fila **Explorar** puedes buscar por título, año, género o ruta de biblioteca; filtrar por categoría de Kraken, películas/series y género; y ordenar por relevancia, título o año. Los filtros se aplican localmente después de cargar las páginas; **Limpiar filtros** vuelve a mostrar todo.
6. La interfaz usa carruseles de carteles, navegación lateral y una paleta oscura con acento Kraken para facilitar su lectura en pantalla grande. La búsqueda y los selectores se pueden manejar con el control remoto y el teclado en pantalla.

El PIN maestro se conserva solo en memoria mientras la app está abierta. Al desbloquear Adult Vault, la app lo envía como `X-Master-Pin`; el backend filtra contenido +18 en la biblioteca y valida el PIN cuando emite tokens para reproducirlo.

## Compilar

Abrir el directorio del proyecto en Android Studio con Android SDK 37 instalado y JDK compatible. Desde PowerShell también se puede ejecutar `.\gradlew.bat :app:assembleDebug`. El proyecto usa Kotlin integrado de AGP 9. El paquete filtra ABI a `armeabi-v7a`; `minSdk` es 24. El `targetSdk` se conserva en 28 por ahora para no cambiar el comportamiento del sistema sin probarlo en televisores; debe revisarse antes de una publicación comunitaria.

El proyecto incluye Gradle Wrapper 9.8.2 (`gradlew` y `gradlew.bat`). El APK debug se compiló con Android SDK 37 y Build Tools 36.0.0 y se instaló en el AVD Android TV. Se corrigió el tema AppCompat que cerraba el reproductor al abrirlo. El usuario ya confirmó reproducción de un video; faltan pruebas de pistas, progreso y perfiles.

## Contratos del backend usados

- `POST /api/auth/login` y `GET /api/auth/verify` con bearer token.
- `GET /api/tv/library?offset=0&limit=60` devuelve películas y series agrupadas en páginas compactas; los pósteres de series usan la ruta de la serie antes de la carpeta de temporada.
- Cada elemento incluye su categoría de biblioteca y géneros TMDB cuando están disponibles para filtrar el catálogo en la app.
- `GET /api/tv/episodes?path=...` devuelve los episodios de una serie con filtros de modo niños y PIN maestro.
- `GET /api/tv/poster/<path>` crea una caché JPEG 185×278 para reducir tráfico y memoria en TV.
- `POST /api/stream/token` y `GET /api/hls/play` crean la reproducción.
- `/hls/<sid>/playlist.m3u8`, `/descargas/...` y URLs de subtítulos devueltas por HLS alimentan Media3.
- `POST /api/progress` guarda progreso; `POST /api/hls/stop?sid=...` libera la sesión al salir.

La selección de audio reinicia la sesión HLS con `audio_track` y conserva la posición. Las pistas de subtítulos se cambian desde los controles de Media3. La biblioteca musical todavía no está integrada en Kraken TV.
