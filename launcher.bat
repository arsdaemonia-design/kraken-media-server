@echo off
setlocal
TITLE KRAKEN MANAGER (Modo Remoto + Tunel Cloudflare - Puerto 5000)
echo ==========================================
echo   INICIANDO KRAKEN + TUNEL CLOUDFLARE
echo   (Entorno Oficial - Puerto 5000)
echo ==========================================

cd /d "%~dp0"

set PORT=5000
set KRAKEN_PORT=5000

if not exist "venv\Scripts\python.exe" (
  echo [ERROR] No se encontro venv\Scripts\python.exe
  echo Crea el entorno virtual o ejecuta fixer.bat primero.
  pause
  exit /b 1
)

echo Verificando dependencias...
venv\Scripts\python.exe -c "import flask, mutagen, yt_dlp, requests, langdetect" >nul 2>&1
if errorlevel 1 (
  if exist "requirements.txt" (
    venv\Scripts\python.exe -m pip install -r requirements.txt
  ) else (
    venv\Scripts\python.exe -m pip install mutagen yt-dlp flask requests flask-compress langdetect
  )
)

echo Iniciando Kraken (con Modo Offline PWA) en puerto 5000...
start "Kraken Server (Puerto 5000)" /D "%~dp0" cmd /k "set PORT=5000 & set KRAKEN_PORT=5000 & set KRAKEN_HEADLESS=1 & venv\Scripts\python.exe app_offline.py"

timeout /t 5 /nobreak >nul
start http://127.0.0.1:5000

echo.
echo =====================================================
echo  CONECTANDO AL SATELITE...
echo  COPIA EL LINK QUE TERMINA EN .trycloudflare.com
echo =====================================================
echo.

if not exist "%~dp0cloudflared-windows-amd64.exe" (
  echo [AVISO] No se encontro cloudflared-windows-amd64.exe en %~dp0
  pause
  exit /b 1
)

"%~dp0cloudflared-windows-amd64.exe" tunnel --url http://127.0.0.1:5000

pause
endlocal
