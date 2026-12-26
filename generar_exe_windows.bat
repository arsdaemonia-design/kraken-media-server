@echo off
setlocal
TITLE KRAKEN MEDIA SERVER - GENERADOR EXE E INSTALADOR WINDOWS

echo =========================================================
echo   KRAKEN MEDIA SERVER - COMPILAR .EXE + INSTALADOR WIN
echo =========================================================
echo.

cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
  echo [ERROR] No se encontro venv\Scripts\python.exe
  echo Ejecuta fixer.bat o instala el entorno virtual primero.
  pause
  exit /b 1
)

echo [1/3] Verificando PyInstaller y binarios Windows...
for %%B in (ffmpeg.exe ffprobe.exe deno.exe) do (
  if not exist "%%B" (
    echo [ERROR] Falta el binario requerido para Windows: %%B
    pause
    exit /b 1
  )
)
venv\Scripts\python.exe -m py_compile app.py app_offline.py config.py state.py utils.py alexa_handlers.py routes\api.py routes\media.py routes\hls.py routes\tv_api.py services\*.py
if errorlevel 1 (
  echo [ERROR] Fallo verificacion de sintaxis Python.
  pause
  exit /b 1
)
venv\Scripts\python.exe -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
  echo Instalando PyInstaller en venv...
  venv\Scripts\python.exe -m pip install pyinstaller
)

echo [2/3] Compilando KrakenOffline.exe con KrakenOffline.spec...
venv\Scripts\python.exe -m PyInstaller --noconfirm --clean KrakenOffline.spec
if errorlevel 1 (
  echo [ERROR] Fallo la compilacion de PyInstaller.
  pause
  exit /b 1
)

echo.
echo [OK] Ejecutable generado en: dist\KrakenOffline\KrakenOffline.exe

echo [3/3] Buscando Inno Setup Compiler (ISCC.exe)...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if defined ISCC (
  echo Compilando instalador con "%ISCC%"...
  "%ISCC%" kraken_installer.iss
  if errorlevel 1 (
    echo [AVISO] ISCC fallo al generar el instalador.
  ) else (
    echo [OK] Instalador generado en: dist\Kraken_Media_Server_Installer_v5.0.2.exe
  )
) else (
  echo [INFO] Inno Setup 6 no detectado. Se genero dist\KrakenOffline\KrakenOffline.exe listo para usar.
)

echo.
pause
endlocal
