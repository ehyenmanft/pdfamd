# pdf2md — PDF → Markdown / TXT

Convertidor local, sin servicios en la nube. Un núcleo (`pdf2md/`) con dos
frentes: línea de comandos (`cli.py`) y ventana de escritorio (`gui.py`).

Qué conserva del original:

- **Títulos** con jerarquía (`#`, `##`, `###`…), deducida del tamaño de fuente
- **Listas** con y sin numeración, incluyendo sub-niveles por indentación
- **Tablas** en formato Markdown (`| … |`) o en columnas alineadas en `.txt`
- **Negritas, cursivas y monoespaciado** dentro del párrafo
- **Imágenes** extraídas a `assets/` y referenciadas en su posición
- **Texto dentro de las imágenes** (capturas, planos, diagramas) leído por OCR
  y volcado bajo la figura, además de usarse como texto alternativo
- **OCR** automático en páginas escaneadas, con motor incluido (sin instalar nada)

Y qué limpia: encabezados y pies repetidos, números de página, guiones de
corte de línea, párrafos partidos por el salto de línea.

---

## Para usar la aplicación en Windows

**Opción A — la más simple (para quien no programa).** Doble clic en
`Instalar.bat` una sola vez, y después en **`PDF a Markdown y Texto.bat`** cada
vez que quieras abrirla. El instalador avisa si falta Python y abre la página de
descarga.

**Opción B — un .exe portable.** Doble clic en `Crear ejecutable.bat`: genera
`dist\PDF a Markdown y Texto.exe`, un archivo único que se puede copiar a
cualquier PC con Windows y funciona sin instalar nada (el OCR sigue necesitando
Tesseract en el equipo donde se ejecute).

La ventana tiene cinco acciones y nada más que aprender:

| Botón | Qué hace |
|---|---|
| **Explorar** | Agrega PDFs a la lista (o arrástralos, si instalaste `tkinterdnd2`) |
| **Convertir** | Procesa la lista completa; doble clic en un archivo convierte solo ese |
| **Guardar** | Escribe en el archivo los cambios hechos en la vista previa |
| **Exportar** | Guarda una copia donde tú elijas, en `.md` o `.txt` |
| **Ubicar archivo** | Abre el Explorador de Windows con el archivo señalado |

El resultado aparece a la derecha en dos pestañas (Markdown y Texto) y **se puede
editar antes de guardar**. Por defecto los archivos quedan junto al PDF original,
con el mismo nombre; las imágenes van a una subcarpeta `assets`. La app recuerda
tus preferencias entre sesiones y avisa si intentas cerrar con cambios sin
guardar. Atajos: `Ctrl+O` explorar, `F5` convertir, `Ctrl+S` guardar, `Ctrl+E`
exportar, `Ctrl+L` ubicar, `Supr` quitar, `F1` ayuda.

---

## Instalación manual (desarrollo)

```bash
pip install -r requirements.txt
python main.py          # sin argumentos abre la ventana
python main.py doc.pdf  # con argumentos se comporta como la CLI
```

`pymupdf` es lo único obligatorio para PDFs con capa de texto. El OCR de
escaneos funciona sin instalar nada externo, y admite dos motores:

| Motor | Instalación | Acentos | Notas |
|---|---|---|---|
| `rapidocr` (incluido) | `pip`, modelos dentro del paquete | **no** | Captura bien; ~2 s/página |
| `tesseract` | binario externo | **sí**, con el idioma `spa` | Mejor resultado final en español |

En `auto` gana Tesseract si está instalado; si no, entra el incluido. Tesseract:

- **Windows** — `Instalar OCR.bat` (usa winget), o el instalador de UB Mannheim:
  <https://github.com/UB-Mannheim/tesseract/wiki>. **Marca «Spanish»** en la
  lista de idiomas: sin `spa` se traga las palabras acentuadas.
- **Linux** — `sudo apt install tesseract-ocr tesseract-ocr-spa`
- **macOS** — `brew install tesseract tesseract-lang`

La aplicación también acepta una copia **portátil**: si existe una carpeta
`tesseract\` junto a `main.py` (o junto al `.exe`), usa ese binario antes que
cualquier instalación del sistema.

Verificación rápida del entorno:

```bash
python cli.py --check
```

## Uso — CLI

```bash
python cli.py informe.pdf                      # → informe.md
python cli.py informe.pdf -f md,txt -o salida/ # ambos formatos
python cli.py documentos/ -r -f md             # lote recursivo
python cli.py escaneo.pdf --ocr force --lang spa --dpi 400
python cli.py libro.pdf --page-marks --wrap 90 -f txt
```

| Opción | Efecto |
|---|---|
| `-f, --format` | `md`, `txt` o `md,txt` |
| `-o, --out` | Carpeta de salida (por defecto, junto al PDF) |
| `-r, --recursive` | Recorre subcarpetas |
| `--ocr auto\|force\|off` | `auto` solo OCR-ea páginas sin capa de texto |
| `--engine auto\|rapidocr\|tesseract` | Motor de OCR |
| `--lang` | Idiomas de Tesseract, p. ej. `spa`, `spa+eng` |
| `--dpi` | Resolución de rasterizado para OCR (300 es buen punto) |
| `--no-images` / `--no-tables` | Desactiva esas etapas |
| `--no-ocr-images` | No leer el texto dentro de las imágenes |
| `--page-marks` | Inserta un separador por página |
| `--keep-headers` | No elimina encabezados/pies repetidos |
| `--wrap N` | Reajusta el `.txt` a N columnas |
| `--password` | PDF protegido |

## Uso — como librería

```python
from pdf2md import convert

res = convert("informe.pdf", out_dir="salida", formats=("md", "txt"), ocr="auto")
print(res.outputs, res.ocr_pages, res.images)
```

También están disponibles `convert_many()` para lotes y `to_markdown()` /
`to_text()` si quieres serializar tú mismo el árbol intermedio.

---

## Cómo funciona

Un PDF no guarda "esto es un H2": guarda glifos con posición, tamaño y peso.
Toda la calidad del `.md` sale de traducir esa evidencia tipográfica a
semántica. El pipeline tiene cuatro etapas desacopladas:

```
gui.py        ventana de escritorio  ─┐
cli.py        línea de comandos      ─┴→ convert.py (API única)

extract.py    PDF  → Blocks   (texto con metadatos de fuente, tablas, imágenes)
ocr.py        img  → Blocks   (RapidOCR o Tesseract, mismo formato que la nativa)
structure.py  Blocks → Elements (títulos, párrafos, listas)
render.py     Elements → Markdown / TXT
```

Que el OCR devuelva los mismos `Block` que la extracción nativa es lo que hace
que un PDF escaneado pase por exactamente el mismo detector de títulos y armado
de párrafos que uno digital — y también lo que permite cambiar de motor sin
tocar nada más.

El "tamaño de fuente", que no existe en una imagen, se infiere distinto según
el motor, porque cada uno entrega una geometría distinta:

- **Tesseract** da una caja por palabra: la **altura mediana** de esas cajas es
  estable y se convierte a puntos con un factor de 1.35.
- **RapidOCR** da una caja por línea completa, y ahí la altura depende de si la
  línea trae mayúsculas, tildes o letras con cola. Sirve mejor el **ancho medio
  de carácter** (`ancho / nº de caracteres × 2.05`), que sobre el documento de
  prueba estimó 20.1 / 15.6 / 9.7 puntos contra los reales 20 / 15 / 10.5. En
  líneas de menos de 8 caracteres el relleno de la caja domina, así que esas
  heredan la mediana de la página en vez de inventarse un tamaño.

**Texto dentro de las imágenes.** El OCR de página completa solo entra cuando
la página no tiene capa de texto, así que un PDF normal con una captura dentro
perdía todo el texto de esa captura. Ahora cada imagen extraída se pasa por el
motor por separado. Dos detalles que decidieron la calidad: las imágenes de
menos de 1500 px se amplían antes de leerlas (sube mucho el acierto), y los
fragmentos reconocidos se reagrupan en filas por solapamiento vertical —
midiendo el hueco horizontal para decidir si dos fragmentos son parte de la
misma frase o de columnas distintas. Sin ese reagrupado, la captura de una
tabla saldría con cada celda en su propio renglón.

Reglas clave en `structure.py`, por si necesitas ajustarlas:

- **Cuerpo de texto** = el tamaño más frecuente del documento, ponderado por
  cantidad de caracteres.
- **Título** = tamaño > cuerpo × 1.12 (× 1.35 en páginas OCR, donde la
  estimación es ruidosa), o negrita + línea corta sin puntuación final. Los
  tamaños que difieren menos de 8 % se agrupan en un mismo nivel.
- **Lista** = marcador al inicio de línea, pero solo si esa línea *empieza* una
  unidad lógica (primera del bloque, o la anterior terminó antes del margen
  derecho). Sin esa guarda, un párrafo justificado que se envuelve justo antes
  de "1. " se parte en pedazos.
- **Encabezado/pie repetido** = mismo texto, misma altura (± 6 pt) en ≥ 60 % de
  las páginas, y con fuente no mayor que el cuerpo — si no, se comería los
  títulos de sección que caen cerca del margen superior.

## Limitaciones conocidas

- Las tablas se detectan con `find_tables()` de PyMuPDF, que trabaja sobre las
  líneas de la tabla; las tablas **sin bordes** suelen salir como párrafos.
- En páginas OCR no hay detección de tablas: las celdas salen como líneas
  sueltas de texto.
- Leer el texto de las imágenes cuesta ~2 s por figura. En documentos con
  decenas de imágenes conviene desactivarlo (`--no-ocr-images`).
- El motor incluido devuelve el texto sin acentos y a veces junta dos palabras.
  Para documentos en español donde eso importe, usa Tesseract con `spa`.
- Fórmulas matemáticas salen como texto plano, no como LaTeX.
- La detección de columnas cubre el caso de dos columnas; maquetaciones de
  revista con tres o más caen al orden de lectura por posición vertical.
- La vista previa se recorta a 400 000 caracteres para que la ventana no se
  trabe; el archivo en disco siempre sale completo.

## Estructura del proyecto

```
Instalar.bat                  instala dependencias (usuario final)
Instalar OCR.bat              agrega Tesseract (opcional, para acentos)
Comprobar instalacion.bat     diagnostico de que falta
LEEME.txt                     guia en lenguaje llano
PDF a Markdown y Texto.spec   receta de empaquetado de PyInstaller
ejemplo/                      tres PDFs de prueba (digital, escaneado, con figura)
PDF a Markdown y Texto.bat    abre la ventana
Crear ejecutable.bat          genera el .exe portable con PyInstaller
main.py                       punto de entrada: sin argumentos → GUI, con → CLI
gui.py                        ventana de escritorio
cli.py                        línea de comandos
icono.ico                     ícono de la aplicación
pdf2md/                       núcleo reutilizable
```
