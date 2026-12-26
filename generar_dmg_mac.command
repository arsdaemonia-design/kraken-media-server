#!/bin/bash
# Kraken Media Server v5.0.2 - Generador 1-clic de .app y .dmg para macOS
set -e
cd "$(dirname "$0")"

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

VERSION="${1:-5.0.2.44}"
UNAME_ARCH="$(uname -m)"
if [ "$UNAME_ARCH" = "arm64" ]; then
    FFMPEG_ARCH="arm64"
    CF_ARCH="darwin-arm64"
    DENO_ARCH="aarch64-apple-darwin"
    ARCH_LABEL="Apple-Silicon"
else
    FFMPEG_ARCH="amd64"
    CF_ARCH="darwin-amd64"
    DENO_ARCH="x86_64-apple-darwin"
    ARCH_LABEL="Intel"
fi

echo "========================================================"
echo " 🐙 KRAKEN MEDIA SERVER v${VERSION} — BUILD macOS (.app + .dmg)"
echo " Arquitectura detectada: ${ARCH_LABEL} (${UNAME_ARCH})"
echo "========================================================"

# 1. Activar o crear entorno virtual (venv)
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "⚠️ venv no encontrado. Ejecutando instalar_mac.sh primero..."
    bash ./instalar_mac.sh
    source venv/bin/activate
fi

if ! python3 -m PyInstaller --version >/dev/null 2>&1; then
    echo "📦 Instalando PyInstaller..."
    python3 -m pip install --upgrade pyinstaller
fi

# 2. Asegurar FFmpeg / FFprobe estáticos (portables sin depender de Homebrew dylibs)
_is_portable_bin() {
    local bin="$1"
    [ -x "$bin" ] || return 1
    if otool -L "$bin" | tail -n +2 | awk '{print $1}' | grep -v -E '^(/usr/lib/|/System/Library/)' | grep -q .; then
        return 1
    fi
    return 0
}

for tool in ffmpeg ffprobe; do
    if ! _is_portable_bin "./${tool}"; then
        echo "⬇️ Descargando ${tool} estático para macOS (${FFMPEG_ARCH})..."
        rm -f "./${tool}" "${tool}.zip"
        curl -fL --retry 3 "https://ffmpeg.martin-riedl.de/redirect/latest/macos/${FFMPEG_ARCH}/release/${tool}.zip" -o "${tool}.zip"
        unzip -o "${tool}.zip" >/dev/null
        rm -f "${tool}.zip"
        chmod +x "./${tool}"
    fi
done

echo "🎬 Verificando FFmpeg portable..."
./ffmpeg -version | head -n 1
./ffprobe -version | head -n 1
if otool -L ./ffmpeg | tail -n +2 | awk '{print $1}' | grep -v -E '^(/usr/lib/|/System/Library/)' | grep -q .; then
    echo "❌ ./ffmpeg depende de librerías externas; no es portable."
    exit 1
fi

# 3. Asegurar Cloudflared nativo
if [ ! -x "./cloudflared" ]; then
    echo "⬇️ Descargando cloudflared (${CF_ARCH})..."
    curl -fL --retry 3 "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-${CF_ARCH}.tgz" -o cloudflared.tgz
    tar -xzf cloudflared.tgz
    chmod +x ./cloudflared
    rm -f cloudflared.tgz
fi

# 3.5 Asegurar Deno portable (runtime JS para yt-dlp / YouTube EJS)
if ! _is_portable_bin "./deno"; then
    echo "⬇️ Descargando deno estático para macOS (${DENO_ARCH})..."
    rm -f "./deno" deno.zip
    curl -fL --retry 3 "https://github.com/denoland/deno/releases/latest/download/deno-${DENO_ARCH}.zip" -o deno.zip
    unzip -o deno.zip >/dev/null
    rm -f deno.zip
    chmod +x "./deno"
fi

echo "🦕 Verificando Deno portable..."
./deno --version | head -n 1
if otool -L ./deno | tail -n +2 | awk '{print $1}' | grep -v -E '^(/usr/lib/|/System/Library/)' | grep -q .; then
    echo "❌ ./deno depende de librerías externas; no es portable."
    exit 1
fi

# 4. Generar icono .icns desde assets/kraken-1024.png (o fallback a assets/kraken-512.png)
ICON_SRC=""
if [ -f "assets/kraken-1024.png" ]; then
    ICON_SRC="assets/kraken-1024.png"
elif [ -f "assets/kraken-512.png" ]; then
    ICON_SRC="assets/kraken-512.png"
fi
if [ -n "$ICON_SRC" ]; then
    echo "🎨 Generando assets/kraken.icns desde ${ICON_SRC}..."
    rm -rf Kraken.iconset
    mkdir -p Kraken.iconset
    for s in 16 32 64 128 256 512 1024; do
        sips -z $s $s "$ICON_SRC" --out "Kraken.iconset/tmp_${s}.png" >/dev/null
    done
    mv Kraken.iconset/tmp_16.png   Kraken.iconset/icon_16x16.png
    cp Kraken.iconset/tmp_32.png   Kraken.iconset/icon_16x16@2x.png
    mv Kraken.iconset/tmp_32.png   Kraken.iconset/icon_32x32.png
    cp Kraken.iconset/tmp_64.png   Kraken.iconset/icon_32x32@2x.png
    rm -f Kraken.iconset/tmp_64.png
    mv Kraken.iconset/tmp_128.png  Kraken.iconset/icon_128x128.png
    cp Kraken.iconset/tmp_256.png  Kraken.iconset/icon_128x128@2x.png
    mv Kraken.iconset/tmp_256.png  Kraken.iconset/icon_256x256.png
    cp Kraken.iconset/tmp_512.png  Kraken.iconset/icon_256x256@2x.png
    mv Kraken.iconset/tmp_512.png  Kraken.iconset/icon_512x512.png
    mv Kraken.iconset/tmp_1024.png Kraken.iconset/icon_512x512@2x.png
    iconutil -c icns Kraken.iconset -o assets/kraken.icns
    rm -rf Kraken.iconset
fi

# 5. Verificación rápida de sintaxis Python
echo "🔍 Verificando sintaxis de módulos Python..."
python3 -m py_compile \
    app.py app_offline.py config.py state.py utils.py alexa_handlers.py \
    routes/*.py services/*.py

# 6. Compilar Kraken Media Server.app con PyInstaller
echo "🏗️ Compilando Kraken Media Server.app..."
pyinstaller KrakenOffline.spec --noconfirm --clean

# 7. Limpiar atributos de cuarentena y firma ad-hoc
echo "🔏 Firmando .app (ad-hoc)..."
xattr -cr "dist/Kraken Media Server.app"
codesign --force --deep --sign - "dist/Kraken Media Server.app"
codesign --verify --deep --strict --verbose=2 "dist/Kraken Media Server.app"

# 8. Smoke test rápido de la app empaquetada
echo "🧪 Probando app empaquetada en modo headless..."
SMOKE_TMP="$(mktemp -d)"
mkdir -p "${SMOKE_TMP}/appdata" "${SMOKE_TMP}/media"
SMOKE_PORT="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')"
APP_BIN="dist/Kraken Media Server.app/Contents/MacOS/KrakenOffline"
KRAKEN_HEADLESS=1 KRAKEN_NO_STARTUP_WAIT=1 PORT="$SMOKE_PORT" KRAKEN_APPDATA_DIR="${SMOKE_TMP}/appdata" KRAKEN_MEDIA_PATH="${SMOKE_TMP}/media" "$APP_BIN" > "${SMOKE_TMP}/smoke.log" 2>&1 &
APP_PID=$!
SMOKE_OK=0
for i in $(seq 1 60); do
    if curl -fs "http://127.0.0.1:${SMOKE_PORT}/api/setup/status" >/dev/null 2>&1; then
        SMOKE_OK=1
        break
    fi
    if ! kill -0 $APP_PID 2>/dev/null; then
        break
    fi
    sleep 1
done
kill $APP_PID 2>/dev/null || true
wait $APP_PID 2>/dev/null || true
if [ "$SMOKE_OK" != "1" ]; then
    echo "❌ Smoke test falló. Log:"
    cat "${SMOKE_TMP}/smoke.log" || true
    rm -rf "$SMOKE_TMP"
    exit 1
fi
rm -rf "$SMOKE_TMP"
DENO_BIN="$(find "dist/Kraken Media Server.app" -name deno -type f -perm +111 | head -n 1)"
if [ -z "$DENO_BIN" ]; then
    echo "❌ deno no quedó empaquetado dentro de dist/Kraken Media Server.app"
    exit 1
fi
"$DENO_BIN" --version | head -n 1
echo "✅ App empaquetada responde correctamente"

# 9. Empaquetar .dmg + .sha256
DMG_NAME="Kraken_Media_Server_macOS_${ARCH_LABEL}_v${VERSION}.dmg"
echo "💿 Creando dist/${DMG_NAME}..."
rm -rf dmg_staging
mkdir -p dmg_staging
cp -R "dist/Kraken Media Server.app" dmg_staging/
cp instalar_servicio_mac.command dmg_staging/
chmod +x dmg_staging/instalar_servicio_mac.command
if [ -f "iniciar_tunel_mac.command" ]; then
    cp iniciar_tunel_mac.command dmg_staging/
    chmod +x dmg_staging/iniciar_tunel_mac.command
fi
cat > dmg_staging/LEEME.txt <<'EOF'
INSTALACION DE KRAKEN MEDIA SERVER EN macOS
Esta compilación usa firma local (ad-hoc).

1) Arrastra "Kraken Media Server.app" a Applications.
2) Si macOS muestra aviso de desarrollador no verificado, intenta abrirla y ve a
   Ajustes del Sistema > Privacidad y seguridad > "Abrir de todos modos"
   (o Control-clic > Abrir).
3) Opcional: ejecuta instalar_servicio_mac.command para iniciar Kraken al
   iniciar sesión en segundo plano.
4) Puerto por defecto: 7777 (si está ocupado elegirá otro).
EOF
ln -s /Applications dmg_staging/Applications

rm -f "dist/${DMG_NAME}" "dist/${DMG_NAME}.sha256"
hdiutil create -volname "Kraken Media Server v${VERSION}" -srcfolder dmg_staging -ov -format UDZO "dist/${DMG_NAME}"
hdiutil verify "dist/${DMG_NAME}"
(cd dist && shasum -a 256 "${DMG_NAME}" > "${DMG_NAME}.sha256")
rm -rf dmg_staging

echo ""
echo "🎉 ¡LISTO! Instalador generado en:"
echo "   dist/${DMG_NAME}"
echo "   dist/${DMG_NAME}.sha256"
if [ "${KRAKEN_NO_OPEN_DIST:-0}" != "1" ]; then
    open dist 2>/dev/null || true
fi
