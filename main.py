#!/usr/bin/env python3
"""Punto de entrada único.

Sin argumentos abre la ventana; con argumentos se comporta como la CLI. Así el
mismo .exe sirve para el usuario que hace doble clic y para quien lo llama
desde una tarea programada o un .bat.
"""

import os
import sys

# Al ejecutar por doble clic (o desde un acceso directo) el directorio actual
# puede ser cualquiera, y entonces `import pdf2md` no encuentra el paquete.
# Anclar la carpeta del propio script evita ese fallo.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)


def _falta_paquete(exc: ModuleNotFoundError) -> int:
    """Mensaje legible cuando falta el paquete o una dependencia."""
    faltante = exc.name or "desconocido"
    if faltante == "pdf2md":
        detalle = (
            "No se encuentra la carpeta «pdf2md».\n\n"
            "Junto a main.py debe existir una subcarpeta llamada pdf2md con\n"
            "estos archivos dentro: __init__.py, convert.py, extract.py,\n"
            "models.py, ocr.py y render.py.\n\n"
            "Si están sueltos en la misma carpeta que main.py, créala y\n"
            "muévelos dentro."
        )
    else:
        detalle = (
            f"Falta el componente «{faltante}».\n\n"
            "Ejecuta Instalar.bat (o «pip install -r requirements.txt»)."
        )

    try:  # si hay entorno gráfico, mostrarlo en una ventana
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("No se puede iniciar", detalle)
        root.destroy()
    except Exception:
        pass

    print(detalle, file=sys.stderr)
    return 1


def main() -> int:
    try:
        if len(sys.argv) > 1:
            from cli import main as cli_main

            return cli_main()

        from gui import main as gui_main

        gui_main()
        return 0
    except ModuleNotFoundError as exc:
        return _falta_paquete(exc)


if __name__ == "__main__":
    raise SystemExit(main())
