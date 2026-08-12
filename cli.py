#!/usr/bin/env python3
"""CLI de pdf2md.

Ejemplos:
    python cli.py informe.pdf
    python cli.py *.pdf -f md,txt -o salida/
    python cli.py carpeta/ -r --ocr force --lang spa
    python cli.py escaneo.pdf --ocr auto --dpi 400 --no-images
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from pdf2md import convert_many, find_pdfs
from pdf2md.ocr import ENGINES, available_langs, check_available, engine_label, find_tesseract, rapidocr_ready


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pdf2md",
        description="Convierte PDF a Markdown y/o texto plano, con OCR opcional.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("inputs", nargs="*", help="Archivos PDF o carpetas")
    p.add_argument("-o", "--out", help="Carpeta de salida (por defecto: junto al PDF)")
    p.add_argument(
        "-f",
        "--format",
        default="md",
        help="Formatos separados por coma: md, txt (por defecto: md)",
    )
    p.add_argument("-r", "--recursive", action="store_true", help="Recorrer subcarpetas")
    p.add_argument(
        "--ocr",
        choices=("auto", "force", "off"),
        default="auto",
        help="auto: solo si la página no tiene texto; force: siempre; off: nunca",
    )
    p.add_argument(
        "--engine",
        choices=ENGINES,
        default="auto",
        help="Motor de OCR: auto (Tesseract si está, si no el incluido), "
             "rapidocr (incluido), tesseract (mejor en español)",
    )
    p.add_argument("--lang", default="spa+eng", help="Idiomas de Tesseract (spa+eng)")
    p.add_argument("--dpi", type=int, default=300, help="Resolución de rasterizado OCR")
    p.add_argument("--no-images", action="store_true", help="No extraer imágenes")
    p.add_argument(
        "--no-ocr-images",
        action="store_true",
        help="No leer el texto que haya dentro de las imágenes",
    )
    p.add_argument("--no-tables", action="store_true", help="No detectar tablas")
    p.add_argument(
        "--page-marks", action="store_true", help="Insertar separadores de página"
    )
    p.add_argument(
        "--keep-headers",
        action="store_true",
        help="No eliminar encabezados/pies repetidos",
    )
    p.add_argument("--wrap", type=int, default=0, help="Ancho de columna para .txt")
    p.add_argument("--password", help="Contraseña del PDF")
    p.add_argument("-q", "--quiet", action="store_true")
    p.add_argument("--check", action="store_true", help="Verificar el entorno y salir")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.check:
        err = check_available(args.engine)
        print("OCR:", err if err else f"OK — se usará {engine_label(args.engine)}")
        print("  motor incluido (rapidocr):", "disponible" if rapidocr_ready() else "no instalado")
        path = find_tesseract()
        print("  tesseract:", path or "no encontrado")
        langs = available_langs()
        if langs:
            print("  idiomas de Tesseract:", ", ".join(langs))
            if "spa" not in langs:
                print("  ! falta el idioma «spa»: los acentos saldrán mal")
        return 0 if not err else 1

    if not args.inputs:
        print("Indica al menos un archivo o carpeta.", file=sys.stderr)
        return 1

    pdfs = find_pdfs(args.inputs, recursive=args.recursive)
    if not pdfs:
        print("No se encontraron archivos PDF.", file=sys.stderr)
        return 1

    formats = [f.strip() for f in args.format.split(",") if f.strip()]
    last = [""]

    def progress(msg: str, frac: float) -> None:
        if args.quiet:
            return
        line = f"\r  {frac * 100:5.1f}%  {msg[:70]:<70}"
        sys.stderr.write(line)
        sys.stderr.flush()
        last[0] = msg

    if not args.quiet:
        print(f"{len(pdfs)} archivo(s) a convertir\n")

    start = time.time()
    results = convert_many(
        pdfs,
        out_dir=args.out,
        formats=formats,
        ocr=args.ocr,
        engine=args.engine,
        lang=args.lang,
        dpi=args.dpi,
        images=not args.no_images,
        ocr_images=not args.no_ocr_images,
        tables=not args.no_tables,
        page_marks=args.page_marks,
        drop_repeating=not args.keep_headers,
        wrap=args.wrap,
        password=args.password,
        progress=progress,
    )

    if not args.quiet:
        sys.stderr.write("\r" + " " * 80 + "\r")

    failed = 0
    for res in results:
        name = os.path.basename(res.source)
        if not res.ok:
            failed += 1
            print(f"  ✗ {name}: {res.error}", file=sys.stderr)
            continue
        extra = []
        if res.ocr_pages:
            extra.append(f"OCR ({res.ocr_engine}) en {len(res.ocr_pages)} pág.")
        if res.images:
            leidas = f", {res.ocr_images} con texto" if res.ocr_images else ""
            extra.append(f"{len(res.images)} imagen(es){leidas}")
        tail = f"  ({', '.join(extra)})" if extra else ""
        print(f"  ✓ {name} → {', '.join(os.path.basename(o) for o in res.outputs)}{tail}")
        for w in res.warnings:
            print(f"      ! {w}", file=sys.stderr)

    if not args.quiet:
        print(f"\nListo en {time.time() - start:.1f}s — {len(results) - failed} ok, {failed} con error")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
