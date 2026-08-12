@echo off
chcp 65001 >nul
title Crear ejecutable - PDF a Markdown y Texto
cd /d "%~dp0"

echo.
echo  ============================================
echo   Crear ejecutable portable (.exe)
echo  ============================================
echo.

if not exist "pdf2md\__init__.py" (
    echo  [X] Falta la carpeta "pdf2md". Descomprime de nuevo el ZIP
    echo      completo sin sacar archivos de su sitio.
    pause
    exit /b 1
)

echo  [1/3] Comprobando que el programa carga...
python -c "import pdf2md, gui, cli" 2>nul
if errorlevel 1 (
    echo.
    echo  [X] El programa no carga todavia. Detalle:
    echo.
    python -c "import pdf2md, gui, cli"
    echo.
    echo      Ejecuta primero Instalar.bat
    pause
    exit /b 1
)
echo        OK

echo.
echo  [2/3] Instalando PyInstaller...
python -m pip install --upgrade pyinstaller
if errorlevel 1 (
    echo  [X] No se pudo instalar PyInstaller.
    pause
    exit /b 1
)

echo.
echo  [3/3] Generando el ejecutable ^(tarda unos minutos^)...
echo.
python -m PyInstaller --noconfirm --clean "PDF a Markdown y Texto.spec"

echo.
if exist "dist\PDF a Markdown y Texto.exe" (
    echo  ============================================
    echo   Listo: dist\PDF a Markdown y Texto.exe
    echo  ============================================
    echo.
    echo   Portable: copialo donde quieras. Abrelo ahora
    echo   para comprobar que funciona.
    echo.
    echo   El OCR de escaneos sigue necesitando Tesseract
    echo   instalado en el equipo donde se ejecute.
    explorer dist
) else (
    echo  [X] No se genero el ejecutable. Revisa los mensajes de arriba.
)
pause
