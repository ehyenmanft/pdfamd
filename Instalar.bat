@echo off
chcp 65001 >nul
title Instalar - PDF a Markdown y Texto
cd /d "%~dp0"

echo.
echo  ============================================
echo   PDF a Markdown y Texto - Instalacion
echo  ============================================
echo.

if not exist "pdf2md\__init__.py" (
    echo  [X] Falta la carpeta "pdf2md". Descomprime de nuevo el ZIP
    echo      completo sin sacar archivos de su sitio.
    pause
    exit /b 1
)

python --version >nul 2>&1
if errorlevel 1 (
    echo  [X] No se encontro Python en este equipo.
    echo.
    echo      Descargalo desde https://www.python.org/downloads/
    echo      IMPORTANTE: en la primera pantalla del instalador marca
    echo      la casilla "Add python.exe to PATH".
    echo.
    start "" https://www.python.org/downloads/
    pause
    exit /b 1
)

echo  [1/3] Instalando componentes...
echo        Incluye el motor de OCR (unos 60 MB): la primera vez tarda.
echo.
python -m pip install --upgrade pip >nul 2>&1
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  [X] Fallo la instalacion de componentes.
    pause
    exit /b 1
)

echo.
echo  [2/3] Comprobando que todo carga...
python -c "import pdf2md, gui, cli" 2>nul
if errorlevel 1 (
    echo  [X] Algo no carga. Detalle:
    python -c "import pdf2md, gui, cli"
    pause
    exit /b 1
)
echo        OK

echo.
echo  [3/3] Estado del OCR:
python cli.py --check

echo.
echo  ============================================
echo   Listo. Abre "PDF a Markdown y Texto.bat"
echo  ============================================
echo.
echo   Los documentos escaneados ya se pueden leer.
echo   Si quieres que ademas conserve los acentos,
echo   ejecuta despues "Instalar OCR.bat" (opcional).
echo.
pause
