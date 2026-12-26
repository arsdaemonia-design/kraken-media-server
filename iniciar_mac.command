#!/bin/bash
# Kraken Media Server v5.0.2 - Lanzador para Mac
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "🐙 Levantando Kraken Media Server v5.0.2 en Mac..."

# Activar venv si existe
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "⚠️ venv no encontrado. Ejecutando instalar_mac.sh primero..."
    bash ./instalar_mac.sh
    source venv/bin/activate
fi

# Iniciar servidor (evitando suspensión de disco/red con caffeinate en macOS)
echo "🚀 Kraken usa el puerto 7777 por defecto (si está ocupado indicará el alternativo)."
# Mantiene despiertos el sistema y los discos en corriente, pero permite apagar la pantalla.
caffeinate -ims python3 app_offline.py
