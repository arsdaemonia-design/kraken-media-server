#!/bin/bash
# Kraken Media Server v5.0.2 - Lanzador de Cloudflare Tunnel para macOS
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

TOKEN_DIR="$HOME/Library/Application Support/Kraken Media Server"
TOKEN_FILE="$TOKEN_DIR/.cloudflared_token"
mkdir -p "$TOKEN_DIR"

CF_BIN=""
if [ -x "./cloudflared" ]; then
    CF_BIN="./cloudflared"
elif command -v cloudflared >/dev/null 2>&1; then
    CF_BIN="$(command -v cloudflared)"
else
    echo "❌ No se encontró cloudflared en esta carpeta ni en PATH."
    echo "   Descárgalo o instala con: brew install cloudflared"
    exit 1
fi

if [ "$1" = "--reset" ]; then
    rm -f "$TOKEN_FILE"
    echo "🗑️  Token anterior borrado."
fi

if [ -f "$TOKEN_FILE" ]; then
    CF_TOKEN="$(cat "$TOKEN_FILE" | tr -d '\r\n')"
else
    echo "========================================================"
    echo " ☁️  KRAKEN MEDIA SERVER - CLOUDFLARE TUNNEL (macOS)"
    echo "========================================================"
    echo ""
    echo "Pega el token de tu túnel de Cloudflare Zero Trust"
    echo "(Networks > Tunnels > tu túnel > Configure > Token):"
    read -r -s -p "Token: " CF_TOKEN
    echo ""
    if [ -z "$CF_TOKEN" ]; then
        echo "❌ Token vacío. Cancelado."
        exit 1
    fi
    printf '%s' "$CF_TOKEN" > "$TOKEN_FILE"
    chmod 600 "$TOKEN_FILE"
    echo "✅ Token guardado de forma segura en: $TOKEN_FILE"
    echo "   (Para cambiarlo después, ejecuta: ./iniciar_tunel_mac.command --reset)"
fi

echo "🚀 Conectando túnel de Cloudflare (apunta tu Public Hostname a http://127.0.0.1:7777)..."
exec caffeinate -ims "$CF_BIN" tunnel --no-autoupdate run --token "$CF_TOKEN"
