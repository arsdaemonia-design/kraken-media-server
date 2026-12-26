#!/bin/bash
# Instala KrakenRoku.zip en una Roku en modo desarrollador.
# Uso: bash KrakenRoku/instalar_roku.sh [IP]
# La contraseña se escribe aquí y no se guarda ni aparece en la lista de procesos.
HOST="${1:-192.168.68.57}"
ZIP="$(cd "$(dirname "$0")/.." && pwd)/KrakenRoku.zip"
[ -f "$ZIP" ] || { echo "No encuentro $ZIP"; exit 1; }

code() { curl -s -o /dev/null -m 6 -w '%{http_code}' "$@"; }

printf 'Buscando la Roku en %s' "$HOST"
for _ in $(seq 1 20); do
    ST=$(code "http://$HOST/")
    [ "$ST" != "000" ] && break
    printf '.'; sleep 2
done
echo
[ "$ST" = "000" ] && { echo "La TV no responde. Enciéndela con el control y repite."; exit 1; }

read -r -s -p "Contraseña de desarrollador (no se ve al escribir): " PASS; echo
ESC=${PASS//\\/\\\\}; ESC=${ESC//\"/\\\"}
auth() { printf 'user = "rokudev:%s"\n' "$ESC"; }

ST=$(auth | code -K - --digest "http://$HOST/plugin_install")
case "$ST" in
    200) ;;
    401) echo "Contraseña incorrecta: la TV la rechazó."; exit 1 ;;
    000) echo "La TV dejó de responder. Pulsa un botón del control y repite."; exit 1 ;;
    *)   echo "Respuesta inesperada de la TV: $ST"; exit 1 ;;
esac

echo "Contraseña correcta. Enviando Kraken…"
for TRY in 1 2 3; do
    OUT=$(auth | curl -sS -K - --digest -m 120 -H 'Expect:' -F mysubmit=Install -F "archive=@\"$ZIP\"" "http://$HOST/plugin_install" 2>&1)
    if grep -qiE 'install success' <<<"$OUT"; then echo "Listo: Kraken quedó instalado."; exit 0; fi
    if grep -qi 'identical' <<<"$OUT"; then echo "La TV ya tenía esta misma versión."; exit 0; fi
    [ "$TRY" -lt 3 ] && { echo "Intento $TRY sin éxito, repito…"; sleep 2; }
done
echo "No se pudo instalar. Respuesta de la TV:"
sed 's/<[^>]*>//g' <<<"$OUT" | grep -iE 'fail|error|curl|compil' | head -8
exit 1
