@echo off
chcp 65001 >nul
title Comprobar instalacion
cd /d "%~dp0"
echo.
echo  Diagnostico de PDF a Markdown y Texto
echo  ------------------------------------
echo.
echo  Carpeta: %~dp0
echo.

python --version 2>nul || echo  [X] Python no encontrado
if not exist "pdf2md\__init__.py" (echo  [X] Falta la carpeta pdf2md) else (echo  [OK] Carpeta pdf2md presente)
if not exist "main.py" (echo  [X] Falta main.py) else (echo  [OK] main.py presente)
echo.
echo  Componentes:
python -c "import pymupdf; print('  [OK] pymupdf', pymupdf.__version__)" 2>nul || echo   [X] pymupdf no instalado - ejecuta Instalar.bat
python -c "import pdf2md; print('  [OK] paquete pdf2md', pdf2md.__version__)" 2>nul || echo   [X] no se puede importar pdf2md
python -c "import tkinter; print('  [OK] interfaz grafica disponible')" 2>nul || echo   [X] tkinter no disponible
python -c "import tkinterdnd2; print('  [OK] arrastrar y soltar')" 2>nul || echo   [--] arrastrar y soltar no instalado (opcional)
echo.
echo  Lector de escaneos (OCR):
python cli.py --check 2>nul || echo   [--] OCR no disponible (opcional)
echo.
pause
