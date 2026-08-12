@echo off
chcp 65001 >nul
title Mejorar el OCR - Tesseract
cd /d "%~dp0"

echo.
echo  ============================================
echo   Mejorar el OCR (opcional)
echo  ============================================
echo.
echo   La aplicacion YA lee documentos escaneados con
echo   su motor incluido. Este paso agrega Tesseract,
echo   que ademas conserva los acentos del espanol.
echo.
echo   Sin acentos:  "Evaluacion de patologias"
echo   Con acentos:  "Evaluacion de patologias" con tildes
echo.

python -c "from pdf2md.ocr import find_tesseract; p=find_tesseract(); print('  Ya instalado en: '+p if p else '  Todavia no esta instalado.')" 2>nul
echo.

where winget >nul 2>&1
if errorlevel 1 goto MANUAL

echo   Se instalara automaticamente con winget.
echo   Windows pedira permiso de administrador.
echo.
pause
winget install --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto MANUAL

echo.
echo   Comprobando...
python cli.py --check
echo.
echo   Si en la lista de idiomas no aparece "spa", vuelve a
echo   ejecutar el instalador de Tesseract desde el menu Inicio
echo   y marca "Spanish" en la lista de idiomas.
echo.
pause
exit /b 0

:MANUAL
echo.
echo   Instalacion manual:
echo.
echo     1. Se abrira la pagina de descarga.
echo     2. Baja el instalador de 64 bits.
echo     3. Durante la instalacion, en "Additional language data",
echo        MARCA la casilla "Spanish". Es lo que da los acentos.
echo     4. Deja marcada la opcion de anadirlo al PATH.
echo.
start "" https://github.com/UB-Mannheim/tesseract/wiki
echo   Cuando termines, ejecuta "Comprobar instalacion.bat".
echo.
pause
