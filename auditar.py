# -*- coding: utf-8 -*-
import os
from mutagen.mp3 import MP3

RUTA_MUSICA = "/Volumes/NAS EDER/Kraken Media/Musica"
falsos_320 = []
total_mp3 = 0

if not os.path.exists(RUTA_MUSICA):
    print("No se encuentra el NAS. Verifica que este montado en Finder.")
    exit(1)

print(f"Escaneando {RUTA_MUSICA}...")

for root, _, files in os.walk(RUTA_MUSICA):
    for file in files:
        if file.startswith("._"):
            continue
        if file.lower().endswith(".mp3"):
            total_mp3 += 1
            ruta_completa = os.path.join(root, file)
            try:
                audio = MP3(ruta_completa)
                bitrate = audio.info.bitrate // 1000
                sample_rate = audio.info.sample_rate
                
                if sample_rate == 48000 and bitrate >= 310:
                    artista = str(audio.tags.get("TPE1", "")) if audio.tags else ""
                    titulo = str(audio.tags.get("TIT2", "")) if audio.tags else ""
                    query = f"{artista} - {titulo}" if (artista and titulo) else os.path.splitext(file)[0]
                    falsos_320.append((ruta_completa, query))
                    
                if total_mp3 % 250 == 0:
                    print(f"Revisados {total_mp3} MP3... ({len(falsos_320)} falsos 320 detectados)")
            except Exception as e:
                print(f"Error leyendo {file}: {e}")

with open("para_redescargar.txt", "w", encoding="utf-8") as f:
    for _, query in falsos_320:
        f.write(f"{query}\n")

with open("rutas_viejas.txt", "w", encoding="utf-8") as f:
    for ruta, _ in falsos_320:
        f.write(f"{ruta}\n")

print(f"\nTerminado. MP3 revisados: {total_mp3} | Falsos 320 detectados: {len(falsos_320)}")
