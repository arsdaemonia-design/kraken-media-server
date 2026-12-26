#!/bin/bash
# Kraken Media Server v5.0.2.44 - Generador 1-clic de APKs Android (TV + Móvil)
set -e
cd "$(dirname "$0")"

export JAVA_HOME="${JAVA_HOME:-/Users/ederzu/Android/jdk17/Contents/Home}"
export PATH="$JAVA_HOME/bin:$PATH"

echo "========================================================"
echo " 📱📺 KRAKEN ANDROID — COMPILANDO APKs (TV + MÓVIL)"
echo "========================================================"

cd KrakenTV
./gradlew assembleTvDebug assembleMobileDebug

cd ..
cp KrakenTV/app/build/outputs/apk/tv/debug/app-tv-debug.apk KrakenTV.apk
cp KrakenTV/app/build/outputs/apk/tv/debug/app-tv-debug.apk KrakenMS.apk
cp KrakenTV/app/build/outputs/apk/mobile/debug/app-mobile-debug.apk KrakenMobile.apk

echo ""
echo "✅ APKs listos en la raíz del proyecto:"
ls -lh KrakenTV.apk KrakenMobile.apk KrakenMS.apk
