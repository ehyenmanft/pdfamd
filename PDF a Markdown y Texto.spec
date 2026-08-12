# -*- mode: python ; coding: utf-8 -*-
"""Receta de empaquetado para PyInstaller.

Se usa un .spec en vez de una línea de opciones larga porque aquí el
descubrimiento de módulos es explícito: `pdf2md` es un paquete local y el
análisis automático puede no seguirlo (los imports de `gui` y `cli` viven
dentro de una función). Declararlo a mano elimina esa clase de fallo.

Uso:  python -m PyInstaller --noconfirm --clean "PDF a Markdown y Texto.spec"
"""

import os

from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(SPECPATH)  # noqa: F821 - lo inyecta PyInstaller

datas, binaries, hiddenimports = collect_all("pymupdf")

# El paquete local y los dos frentes, importados de forma diferida en main.py
hiddenimports += collect_submodules("pdf2md")
hiddenimports += ["pdf2md", "gui", "cli"]

# Dependencias opcionales: si no están instaladas, la app funciona igual
for optional in ("rapidocr_onnxruntime", "onnxruntime", "tkinterdnd2", "pytesseract", "PIL"):
    try:
        d, b, h = collect_all(optional)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(  # noqa: F821
    ["main.py"],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas + [("icono.ico", ".")],
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pandas", "matplotlib", "scipy", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PDF a Markdown y Texto",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon="icono.ico",
)
