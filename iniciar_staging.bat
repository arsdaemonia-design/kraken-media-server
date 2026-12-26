@echo off
setlocal
TITLE KRAKEN MEDIA SERVER - BUILD MODULAR EN PRUEBAS (PUERTO 5050)

echo =========================================================
echo   KRAKEN MEDIA SERVER - BUILD MODULAR EN PRUEBAS
echo   Puerto Local: http://localhost:5050
echo =========================================================
echo.

cd /d "%~dp0"

REM 1) Verificar entorno virtual
if not exist "venv\Scripts\python.exe" (
  echo [ERROR] No se encontro venv\Scripts\python.exe
  echo El banco de pruebas modular requiere su entorno virtual.
  echo Crea o restaura el venv antes de iniciar el servidor.
  pause
  exit /b 1
)

echo Iniciando servidor staging en puerto 5050...
echo Presiona Ctrl+C para detener el servidor de pruebas.
echo.

set PORT=5050
set KRAKEN_PORT=5050
set KRAKEN_HEADLESS=1

REM Iniciar con Python del venv (app_offline con PWA/Offline completo)
venv\Scripts\python.exe app_offline.py
pause
endlocal
