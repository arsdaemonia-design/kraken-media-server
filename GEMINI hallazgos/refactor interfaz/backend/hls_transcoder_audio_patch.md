# Patch Propuesto — Backend HLS (`services/hls_transcoder.py`)

## Diagnóstico del Problema en Roku al Cambiar de Audio

Cuando el usuario cambia de pista de audio en Roku (`KrakenPlayerView.brs`), el cliente llama a `/api/hls/play?...&client=roku&audio_track=N&force_hls=1`.

En `services/hls_transcoder.py` (alrededor de la línea 238):
```python
needs_video_reencode = (
    bool(virtual_vod)
    or force_transcode
    or not analysis.get('hls_can_copy_video')
    ...
)
```

Porque `virtual_vod=True` se activa cuando el video tiene duración conocida, **cualquier cambio de audio dispara un re-encode completo de video**, lo que:
1. Retarda varios segundos el arranque del primer segmento (`seg_00000.ts`).
2. Provoca timeouts o errores en el nodo `Video` de Roku.
3. Dispara el fallback de error en Roku (que además reseteaba `audioIdx` a `-1`).

---

## Cambio Propuesto en `services/hls_transcoder.py`

### 1. Permitir `-c:v copy` cuando el cambio es solo de audio y el video es compatible con Roku

Cuando `force_hls_for_audio` está activo (o `selected_audio_index > 0`), pero `force_transcode` es `False` y `analysis.get('hls_can_copy_video')` es `True` (H.264 / HEVC compatible y sin necesidad de downscale 4K):
- **NO** forzar `virtual_vod=True` si eso obliga a re-encodear video; o bien permitir `virtual_vod` con `-c:v copy` cuando `start_seg == 0` y solo se transcodifica el audio a AAC estéreo (`-c:a aac -ac 2 -b:a 192k`).

Ejemplo de lógica recomendada en `start_hls_session()` (alrededor de las líneas 395–430):

```python
# Detectar si solo estamos entrando a HLS para cambiar pista de audio
audio_only_remux = (
    force_hls_for_audio
    and not force_transcode
    and bool(analysis.get('hls_can_copy_video'))
    and not downscale_1080
)

# Si es remux solo de audio en Roku, evitar virtual_vod forzado que obliga re-encode de video
effective_virtual_vod = False if audio_only_remux else bool(virtual_vod)
```

### 2. Verificar mapeo explícito de la pista de audio en `_build_ffmpeg_command()`

Asegurar que cuando `selected_audio_index` es válido (`>= 0`), FFmpeg mapee exactamente esa pista relativa de audio y la convierta a AAC estéreo compatible con Roku:

```python
audio_map = f"0:a:{normalized_audio_index}?"
# En el comando FFmpeg:
# "-map", "0:v:0",
# "-map", audio_map,
# "-c:v", "copy"  (si not needs_video_reencode)
# "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-ar", "48000"
```

### 3. Devolver `selected_audio_track` verificado en la respuesta de `/api/hls/play`

Confirmar que el JSON que recibe `KrakenApiTask.brs` siempre incluya:
- `selected_audio_track`: índice entero realmente aplicado por FFmpeg.
- `audio_tracks`: arreglo normalizado con `{ index, language, title, codec, channels }` para que tanto Roku como Android TV muestren etiquetas limpias (`Español Latino · 5.1`, `Inglés · EAC3`, etc.).

---

## Resultado Esperado

- Cambiar de idioma en Roku pasa de tardar ~8–15s (o fallar por timeout) a arrancar en **~1–2 segundos** remuxeando el video sin pérdida de calidad y transcodificando únicamente la pista de audio elegida a AAC.
