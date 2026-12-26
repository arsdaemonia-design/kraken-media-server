#!/bin/bash
# Kraken Media Server v5.0.2 - Servicio de usuario al iniciar sesión (LaunchAgent)
# Uso: doble clic, o `./instalar_servicio_mac.command` (instalar) / `... --desinstalar`
set -e
cd "$(dirname "$0")"

LABEL="com.kraken.mediaserver"
PLIST_DIR="$HOME/Library/LaunchAgents"
PLIST_PATH="$PLIST_DIR/$LABEL.plist"
LOG_DIR="$HOME/Library/Application Support/Kraken Media Server/logs"
DOMAIN="gui/$(id -u)"

if [ "$1" = "--desinstalar" ]; then
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST_PATH"
    echo "🗑️  Servicio $LABEL eliminado."
    exit 0
fi

mkdir -p "$PLIST_DIR" "$LOG_DIR"

echo "========================================================"
echo " 🐙 KRAKEN MEDIA SERVER - SERVICIO EN SEGUNDO PLANO EN macOS"
echo "========================================================"

APP_BIN="/Applications/Kraken Media Server.app/Contents/MacOS/KrakenOffline"
if [ -x "$APP_BIN" ]; then
    PROGRAM_ARGS="<string>/usr/bin/caffeinate</string><string>-ims</string><string>${APP_BIN}</string>"
    WORK_DIR="/Applications/Kraken Media Server.app/Contents/MacOS"
    echo "✅ Usando app instalada: /Applications/Kraken Media Server.app"
elif [ -x "$(pwd)/venv/bin/python3" ]; then
    PROGRAM_ARGS="<string>/usr/bin/caffeinate</string><string>-ims</string><string>$(pwd)/venv/bin/python3</string><string>$(pwd)/app_offline.py</string>"
    WORK_DIR="$(pwd)"
    echo "✅ Usando entorno Python en: $WORK_DIR"
else
    echo "⚠️ No se encontró /Applications/Kraken Media Server.app ni ./venv."
    echo "   Arrastra la app a /Applications primero (o ejecuta ./instalar_mac.sh)."
    exit 1
fi

# KRAKEN_HEADLESS=1: sin ventana (si no, cerrar la ventana provocaría que KeepAlive la reabra).
cat > "$PLIST_PATH" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>${LABEL}</string>
    <key>ProgramArguments</key>
    <array>${PROGRAM_ARGS}</array>
    <key>WorkingDirectory</key><string>${WORK_DIR}</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
        <key>PORT</key><string>7777</string>
        <key>KRAKEN_HEADLESS</key><string>1</string>
    </dict>
    <key>RunAtLoad</key><true/>
    <key>KeepAlive</key><true/>
    <key>ThrottleInterval</key><integer>10</integer>
    <key>StandardOutPath</key><string>${LOG_DIR}/kraken_stdout.log</string>
    <key>StandardErrorPath</key><string>${LOG_DIR}/kraken_stderr.log</string>
</dict>
</plist>
EOF

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST_PATH"
launchctl enable "$DOMAIN/$LABEL"

echo ""
echo "✅ Servicio activo ($LABEL): arranca al iniciar sesión y se reinicia si falla."
echo "   • Se detiene al cerrar sesión; no inicia antes del login del usuario."
echo "   • Kraken usa localhost:7777 por defecto; revisa los logs para confirmar el puerto efectivo."
echo "   • Logs: $LOG_DIR"
echo "   • Quitar: ./instalar_servicio_mac.command --desinstalar"
echo ""
echo "ℹ️  Este LaunchAgent requiere una sesión de usuario activa; el inicio automático"
echo "   es opcional y reduce la seguridad física del equipo. AirPlay puede ocupar 5000."
