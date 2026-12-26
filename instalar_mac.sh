#!/bin/bash
# Kraken Media Server v5.0.2 - Instalador para macOS (Modo Código Fuente / Servidor)
set -e
cd "$(dirname "$0")"

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "🍏 Iniciando instalación de Kraken Media Server v5.0.2 en Mac..."

# 1. Verificar FFmpeg (con soporte VideoToolbox nativo de macOS)
if ! command -v ffmpeg >/dev/null 2>&1; then
    if command -v brew >/dev/null 2>&1; then
        echo "🎬 Instalando FFmpeg y Cloudflared vía Homebrew..."
        brew install ffmpeg cloudflared
    else
        echo "⚠️ FFmpeg no detectado y Homebrew no está instalado."
        echo "   Instala Homebrew desde https://brew.sh o usa el instalador .dmg de Kraken."
    fi
fi

# 1.5 Verificar runtime JavaScript (Deno) para yt-dlp / YouTube
if ! command -v deno >/dev/null 2>&1 && ! command -v node >/dev/null 2>&1 && ! command -v bun >/dev/null 2>&1 && ! command -v qjs >/dev/null 2>&1 && [ ! -x "./deno" ]; then
    UNAME_ARCH="$(uname -m)"
    if [ "$UNAME_ARCH" = "arm64" ]; then
        DENO_ARCH="aarch64-apple-darwin"
    else
        DENO_ARCH="x86_64-apple-darwin"
    fi
    echo "🦕 Descargando Deno portable para yt-dlp (${DENO_ARCH})..."
    curl -fL --retry 3 "https://github.com/denoland/deno/releases/latest/download/deno-${DENO_ARCH}.zip" -o deno.zip && \
        unzip -o deno.zip >/dev/null && rm -f deno.zip && chmod +x ./deno || \
        echo "⚠️ No se pudo descargar Deno automáticamente; YouTube puede limitar formatos."
fi

# 2. Crear venv si no existe
if [ ! -d "venv" ]; then
    echo "📦 Creando entorno virtual (venv)..."
    python3 -m venv venv
fi

# 3. Activar y actualizar pip
source venv/bin/activate
echo "🆙 Actualizando pip, wheel y setuptools..."
pip install --upgrade pip wheel setuptools

# 4. Instalar dependencias
if [ -f "requirements.txt" ]; then
    echo "📥 Instalando librerías desde requirements.txt..."
    pip install -r requirements.txt
else
    echo "⚠️ requirements.txt no encontrado. Instalando básicas..."
    pip install flask flask-compress mutagen Pillow requests yt-dlp pywebview langdetect librosa numpy
fi

chmod +x iniciar_mac.command instalar_servicio_mac.command 2>/dev/null || true

echo ""
echo "✅ Instalación completada."
echo "   • Para abrir Kraken con ventana nativa: doble clic en iniciar_mac.command"
echo "   • Para ejecutar Kraken en segundo plano al iniciar sesión: instalar_servicio_mac.command"
