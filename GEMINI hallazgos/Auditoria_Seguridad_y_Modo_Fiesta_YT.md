# Auditoría de Seguridad y Propuesta de Modo Fiesta + YouTube/Spotify

**Proyecto:** Kraken Media Server  
**Alcance:** Revisión defensiva de código fuente (solo lectura, sin modificaciones al proyecto) + diseño arquitectónico para búsqueda/reproducción/descarga en Modo Fiesta.

---

## 1. Resumen de la Auditoría de Seguridad

El proyecto ya cuenta con buenas bases defensivas en varias áreas críticas:
- **Path Traversal controlado:** `validar_path()` en `utils.py` usa `Path.resolve().relative_to()`, y `routes/media.py` / `routes/hls.py` bloquean segmentos ocultos y extensiones sensibles (`.db`, `.py`, `.env`, `.key`, etc.).
- **Protección SSRF sólida:** `_is_public_http_url_safe()` en `routes/api.py` (usada en `/proxy_thumb`, `/update_cover` y `services/podcasts.py`) rechaza IPs privadas/loopback y valida cada salto de redirección.
- **Sin ejecución de shell insegura:** No se detectaron usos de `shell=True`, `os.system()`, `eval()` ni `exec()` en el backend; `subprocess.run` usa listas de argumentos.
- **Hashing y firma de tokens:** `services/auth.py` usa `PBKDF2-HMAC-SHA256` (100,000 iteraciones + salt de 16 bytes) y verifica firmas JWT con `hmac.compare_digest` más soporte de lista negra por `jti`.
- **Escape básico en Modo Fiesta:** `templates/party_guest.html` escapa títulos, artistas y `guest_name` con `escapeHtml()`.

> **Nota sobre pruebas automatizadas:** En este entorno macOS no se encontró un `venv` local ni `pytest`/`flask` en el Python del sistema, por lo que no fue posible ejecutar la suite `tests/` automáticamente desde consola. La verificación se realizó mediante auditoría estática completa del código, configuración y estado de Git.

---

## 2. Hallazgos Priorizados por Severidad

### Crítico

#### 1. `.kraken_secret` y exports rastreados en Git + secretos hardcodeados en código
- **Ubicación:**
  - `.kraken_secret` en la raíz (rastreado en Git según `git ls-files`, permisos `-rwxr-xr-x` / `0755`).
  - `export_media.json`, `export_playlists.json`, `export_historial.json` (rastreados en Git).
  - `config.py` (L63, L286–288) y `routes/api.py` (L86): `MASTER_PIN` por defecto `'3041'`, `SUPERADMIN_EMAIL` (`arsdaemonia@gmail.com`) y `LASTFM_API_KEY` (`dfc4823f36b21278278f577357d8e7e7`).
- **Impacto:** Cualquiera con acceso al repositorio o a una copia del proyecto puede leer `.kraken_secret` (en instalaciones que migraron ese secreto) y forjar tokens JWT válidos con privilegios de `is_superadmin: true`. El PIN por defecto `'3041'` facilita el acceso administrativo si el usuario no lo cambió.
- **Remediación:**
  1. Sacar `.kraken_secret` y los `export_*.json` del índice de Git (`git rm --cached`), rotar el secreto en `app_data_dir/.kraken_secret` y limpiar el historial si el repo es o será público.
  2. Ajustar permisos del archivo de secreto a `0o600` al crearlo en `services/auth.py`.
  3. Eliminar el PIN por defecto `'3041'` (exigir definirlo en `/api/setup/firsttime`) y guardar el PIN maestro como hash (`hash_password`) en `runtime_config.json`, no en texto plano.
  4. Mover `LASTFM_API_KEY` y `SUPERADMIN_EMAIL` exclusivamente a variables de entorno / `runtime_config.json`.

---

### Alto

#### 2. Fuerza bruta al PIN Maestro por omisión de rate-limit en 11+ endpoints
- **Ubicación:**
  - `routes/api.py`: `/api/duplicates/scan` (L3574), `/api/duplicates/hide` (L3658), `/api/system/pick_folder` (L5881), `/analyze/start` (L6111), rutas de auto-tag/ratings/TMDB (L6141, L6327, L6968, L7054), `/api/admin/adult/item` (L7687), `/api/admin/adult/list` (L7715).
  - `routes/hls.py` (L506) y `routes/tv_api.py` (L122).
- **Impacto:** Aunque existe `_verify_master_pin_with_ratelimit()`, estos endpoints comparan el PIN directamente (`!= get_master_pin()`), sin bloqueo por intentos fallidos ni comparación en tiempo constante. Un PIN de 4 dígitos (10,000 combinaciones) puede adivinarse en segundos contra cualquiera de estas rutas.
- **Remediación:** Reemplazar todas las comparaciones directas de PIN por `_verify_master_pin_with_ratelimit()` (o centralizar la validación en un decorador `@require_master_pin`).

#### 3. Endpoints sin autenticación y exposición de sesiones activas (`/status` y `/control`)
- **Ubicación:**
  - `routes/api.py`: `/status`, `/control`, `/api/stats`, `/historial`, `/log_play`, `/api/audio/quality`, `/similar/<path>`, `/api/radio/artist/<artist>`, `/api/autotag_library/status`, `/api/duplicates/status`, `/api/updater/status`, `/caratula/<path>`.
- **Impacto:**
  - `/status` devuelve `online_users` (correos, nombres, `session_id`, dispositivos, canción actual) y `watch_party_rooms` sin exigir autenticación.
  - `/control` permite acciones de `_SOCIAL_ACTION_PREFIXES` (`msg_`, `emoji_`, `recommend_`, `party_chat_`, `watch_party_sync_`, etc.) sin JWT ni PIN. Al conocer los `session_id` desde `/status`, un tercero en la red o túnel puede enviar notificaciones/mensajes o interferir en Watch Parties ajenas.
  - `/log_play` y `/api/audio/quality` permiten modificar SQLite sin autenticación.
  - `/caratula/<path>` no llama a `_authorize_media_access()`, pudiendo exponer carátulas de contenido privado o de la Bóveda +18.
  - `/api/autotag_library/status` expone rutas locales del servidor (`backup_path`).
- **Remediación:** Exigir `_require_authenticated_or_local()` en `/status`, `/api/stats`, `/historial`, `/log_play`, `/api/audio/quality`, `/similar/*` y acciones sociales de `/control`; exigir `_require_admin_or_local()` en los endpoints de estado interno (`/api/autotag_library/status`, `/api/duplicates/status`, `/api/updater/status`); aplicar `_authorize_media_access()` también en `/caratula/`.

#### 4. Fallo abierto ("fail-open") y acceso abierto en LAN en `routes/media.py`
- **Ubicación:** `routes/media.py`, función `_authorize_media_access()` (L57–133).
- **Impacto:**
  - El bloque `except Exception: pass` (L130–131) termina devolviendo `(True, None)`. Si SQLite está momentáneamente bloqueado, se omiten las validaciones de Bóveda +18, `is_hidden` y Modo Niños.
  - Si un archivo en `DOWNLOAD_FOLDER` todavía no está indexado en la tabla `media` (`if not row: return True, None`), se sirve igualmente.
  - En red local sin cabeceras de proxy (`not is_proxied_remote`), cualquier dispositivo en la misma Wi-Fi puede descargar archivos de `/stream/` y `/descargas/` sin autenticarse.
- **Remediación:** Cambiar el `except Exception:` a **fail-closed** (`return False, ("Error verificando permisos", 503)`), y considerar exigir token/sesión incluso en LAN (salvo excepción explícita para Modo Fiesta o enlace compartido `/share/<token>`).

---

### Medio

#### 5. Modo Fiesta sin validación de código de sala y cuotas manipulables desde cliente
- **Ubicación:** `routes/api.py` (L9926–10068) y `services/party_mode.py`.
- **Impacto:**
  - Aunque `party_manager.code` se genera, ningún endpoint (`/api/party/status`, `/api/party/search`, `/api/party/add`, `/api/party/vote`) exige ni valida ese código.
  - El límite de canciones por invitado (`limit_per_guest`) y los votos únicos confían en el `guest_id` enviado por el cliente en el JSON, por lo que cualquier invitado puede enviar distintos `guest_id` y saltarse el límite o inflar votos.
  - La consulta SQL de fallback en `/api/party/search` (L9963–9978) no filtra `COALESCE(is_hidden, 0) = 0 AND COALESCE(is_adult, 0) = 0`.
- **Remediación:** Validar `code` en todas las rutas de invitado, derivar o vincular el `guest_id` a una cookie `HttpOnly` firmada + rate-limit por `_get_client_ip()`, y filtrar explícitamente `is_hidden = 0 AND is_adult = 0` en `/api/party/search` y `/api/party/add`.

#### 6. Exposición del puente `@JavascriptInterface` en el WebView de Android
- **Ubicación:** `KrakenTV/app/src/main/java/com/kraken/tv/MainActivity.kt` (L143, L157, L170) y `AndroidManifest.xml` (`usesCleartextTraffic="true"`).
- **Impacto:** `shouldOverrideUrlLoading` devuelve `false` para cualquier URL mientras `KrakenMobile` / `KrakenTV` está inyectado en el WebView con `MIXED_CONTENT_ALWAYS_ALLOW`. Si el usuario navega a una página externa dentro del WebView, ese sitio tendría acceso al puente nativo.
- **Remediación:** Restringir `shouldOverrideUrlLoading` para permitir dentro del WebView únicamente el host configurado del servidor Kraken, abriendo cualquier otro dominio en el navegador externo (`Intent.ACTION_VIEW`), y desactivar `MIXED_CONTENT_ALWAYS_ALLOW` cuando se usa HTTPS.

#### 7. Ausencia de cabeceras de seguridad HTTP y CORS abierto (`*`)
- **Ubicación:** `app.py`, `routes/media.py`, `routes/hls.py`, `routes/api.py`.
- **Impacto:** Falta de `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer` y `CSP`. Además, `Access-Control-Allow-Origin: *` permite que cualquier web externa en el navegador del usuario consuma recursos multimedia del servidor local si conoce la URL.
- **Remediación:** Agregar un hook `@app.after_request` en `app.py` con cabeceras de seguridad base y limitar CORS a orígenes permitidos (o solo a los endpoints de Chromecast/subtítulos que realmente lo requieran).

---

## 3. Arquitectura: Modo Fiesta + Buscador/Reproducción/Descarga desde YouTube y Spotify

**Conclusión:** Sí es completamente viable, y ya tienes el ~70% de la infraestructura construida en `routes/api.py`:
- `_build_ytdlp_base_opts()` + `yt_dlp` + `deno` + `ffmpeg`.
- `_extract_spotify_embed_tracks()` y `_match_spotify_tracks_with_library()` (para detectar qué canciones ya tienes en disco).
- `_find_spotify_youtube_candidates()` (para buscar el mejor match de audio en YouTube).
- Cola en tiempo real de Modo Fiesta (`services/party_mode.py` + `party_sync_now`).

### Comparativa de Enfoques

| Enfoque | Cómo funciona | Ventajas | Desventajas |
| :--- | :--- | :--- | :--- |
| **A. Stream temporal (Proxy/Cache rápido)** | Busca en YT con `yt-dlp`, descarga solo el audio M4A/Opus (sin recodificar) a `_tmp/party_cache/` y lo reproduce en el host. | Tarda solo 2–4s; 100% compatible con tu reproductor actual (volumen, cola, Android/desktop); no ensucia tu biblioteca. | Usa algo de disco temporal (~3–4 MB/canción) que se limpia al cerrar la fiesta. |
| **B. Descarga permanente a biblioteca** | Usa tu pipeline `/descargar` hacia una carpeta `Musica/Fiesta/` e indexa en SQLite. | Queda guardado y etiquetado para siempre. | Más lento (conversión MP3 + metadata + rescan); los invitados pueden llenar tu biblioteca con música que no quieres. |
| **C. YouTube IFrame en el host** | Incrusta el reproductor web oficial de YouTube para pistas externas. | Sin descargas locales en el servidor. | Anuncios sin Premium; mala reproducción en segundo plano en móvil; rompe la cola unificada y el ecualizador. |

### Diseño Recomendado: Enfoque Híbrido (Cache Rápido + "Guardar si me gustó")

1. **Búsqueda en dos pasos en `/fiesta`:**
   - Al escribir, primero busca en tu biblioteca local (instantáneo).
   - Si no aparece lo que buscan, se muestra un botón **"Buscar en YouTube"** (disparado por clic, nunca en `oninput`, para no saturar `yt-dlp` ni sufrir bloqueos de YouTube).
   - Además, una pestaña/botón **"Pegar link de Spotify"** que llame a un endpoint ligero (`/api/party/spotify-preview`) usando `_extract_spotify_embed_tracks` + `_match_spotify_tracks_with_library`: muestra las canciones de la playlist marcando cuáles ya están en tu disco y deja al invitado elegir hasta su límite (`limit_per_guest`), evitando que alguien mande a descargar 300 canciones de golpe.

2. **Reproducción + Descarga bajo demanda en segundo plano:**
   - Al pedir una canción externa, se añade a `party_manager.queue` con `source: "youtube"`, `yt_id: "..."` y `status: "preparing"`.
   - Un worker dedicado de Modo Fiesta (1 o 2 hilos máximo) descarga únicamente `bestaudio[ext=m4a]/bestaudio` **sin recodificar a MP3** en `_tmp/party_cache/<yt_id>.m4a` (tarda ~2–4 segundos).
   - Mientras suena la canción actual en el host, la siguiente canción externa ya terminó de prepararse y se sirve desde un endpoint dedicado `/api/party/cache-stream/<yt_id>`.
   - En el panel del anfitrión, cada pista externa en la cola o historial muestra un botón **"Guardar en mi biblioteca"**, que la mueve a `Musica/` y ejecuta `_write_downloaded_audio_tags()` + `index_downloaded_files()`. Al desactivar Modo Fiesta, `_tmp/party_cache/` se purga automáticamente.

### Controles de Seguridad Obligatorios para esta Función
Antes de permitir que invitados disparen búsquedas/descargas externas, conviene implementar estas 5 barreras:
1. **Validar `code` de sala** en todos los endpoints `/api/party/*`.
2. **Switch del anfitrión:** opción explícita *"Permitir música externa (YouTube/Spotify)"* apagada por defecto.
3. **Validación estricta de entrada:** aceptar únicamente IDs de YouTube (`^[A-Za-z0-9_-]{11}$`) o URLs de `open.spotify.com` (nunca pasar URLs arbitrarias del invitado directo a `yt-dlp`, para evitar SSRF hacia la red interna a través de extractores genéricos).
4. **Límites duros por IP y globales:** máximo 10 min de duración por pista (evita livestreams o compilaciones de 8 horas), cuota de peticiones externas por IP (ej. 5 búsquedas/min, máx. 3 pistas externas activas por invitado) y tope total de caché (ej. 500 MB en `_tmp/party_cache/`).
5. **Términos de uso:** considerar que la extracción directa de audio de YouTube puede contravenir sus Términos de Servicio; mantener esta función estrictamente para uso privado/local.
