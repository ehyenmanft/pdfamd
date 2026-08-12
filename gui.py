#!/usr/bin/env python3
"""Interfaz de escritorio de pdf2md.

Pensada para que cualquier persona en Windows la abra y la use sin leer nada:
barra de herramientas con las acciones principales, lista de archivos a la
izquierda, vista previa editable a la derecha, y todo lo técnico (OCR, DPI,
idiomas) plegado en un panel de opciones que no estorba.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, font as tkfont, messagebox, ttk
from typing import Dict, List, Optional

from pdf2md import __version__, convert_many, find_pdfs
from pdf2md.ocr import (
    available_langs,
    check_available,
    engine_label,
    find_tesseract,
    rapidocr_ready,
    resolve_engine,
)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    HAS_DND = True
except Exception:  # pragma: no cover - dependencia opcional
    HAS_DND = False

APP_NAME = "PDF a Markdown y Texto"
PREVIEW_LIMIT = 400_000  # caracteres; evita colgar la ventana con PDFs enormes

TESSERACT_URL = "https://github.com/UB-Mannheim/tesseract/wiki"

BG = "#f4f5f7"
ACCENT = "#1a2340"


# --------------------------------------------------------------------------- #
# preferencias persistentes
# --------------------------------------------------------------------------- #
def config_path() -> str:
    base = (
        os.environ.get("APPDATA")
        or os.path.expanduser("~/.config")
    )
    folder = os.path.join(base, "pdf2md")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "config.json")


def load_config() -> dict:
    try:
        with open(config_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_config(data: dict) -> None:
    try:
        with open(config_path(), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    except Exception:
        pass


def reveal_in_explorer(path: str) -> None:
    """Abre el explorador de archivos con el archivo seleccionado."""
    path = os.path.normpath(path)
    if not os.path.exists(path):
        messagebox.showwarning("No encontrado", f"Ya no existe:\n{path}")
        return
    if sys.platform.startswith("win"):
        subprocess.Popen(["explorer", "/select,", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def open_path(path: str) -> None:
    """Abre un archivo o carpeta con la aplicación predeterminada."""
    if not os.path.exists(path):
        return
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# --------------------------------------------------------------------------- #
class Preview:
    """Contenido convertido de un PDF, con estado de edición."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.text: Dict[str, str] = {}      # "md" / "txt" -> contenido
        self.paths: Dict[str, str] = {}     # "md" / "txt" -> archivo escrito
        self.dirty: Dict[str, bool] = {"md": False, "txt": False}
        self.info = ""
        self.error: Optional[str] = None


# --------------------------------------------------------------------------- #
class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg = load_config()
        self.files: List[str] = []
        self.previews: Dict[str, Preview] = {}
        self.queue: queue.Queue = queue.Queue()
        self.running = False
        self.current: Optional[str] = None

        root.title(APP_NAME)
        root.geometry("1080x700")
        root.minsize(880, 560)
        root.configure(bg=BG)
        self._set_icon()

        self._init_vars()
        self._build_styles()
        self._build_menu()
        self._build_toolbar()
        self._build_body()
        self._build_statusbar()
        self._bind_keys()

        self._check_environment()
        self.root.after(80, self._drain)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if not self.cfg.get("seen_welcome"):
            self.root.after(300, self.show_help)

    # ------------------------------------------------------------- variables
    def _init_vars(self) -> None:
        c = self.cfg
        self.var_md = tk.BooleanVar(value=c.get("md", True))
        self.var_txt = tk.BooleanVar(value=c.get("txt", True))
        self.var_img = tk.BooleanVar(value=c.get("images", True))
        self.var_ocrimg = tk.BooleanVar(value=c.get("ocr_images", True))
        self.var_tbl = tk.BooleanVar(value=c.get("tables", True))
        self.var_marks = tk.BooleanVar(value=c.get("page_marks", False))
        self.var_same = tk.BooleanVar(value=c.get("same_folder", True))
        self.var_ocr = tk.StringVar(value=c.get("ocr", "auto"))
        self.var_engine = tk.StringVar(value=c.get("engine", "auto"))
        self.var_lang = tk.StringVar(value=c.get("lang", "spa+eng"))
        self.var_dpi = tk.IntVar(value=c.get("dpi", 300))
        self.var_out = tk.StringVar(value=c.get("out_dir", ""))
        self.var_status = tk.StringVar(value="Listo")
        self.var_count = tk.StringVar(value="Sin archivos")

    def _set_icon(self) -> None:
        for name in ("icono.ico", "icon.ico"):
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
            if os.path.exists(path):
                try:
                    self.root.iconbitmap(path)
                    return
                except Exception:
                    pass

    def _build_styles(self) -> None:
        style = ttk.Style()
        for theme in ("vista", "clam", "default"):
            try:
                style.theme_use(theme)
                break
            except tk.TclError:
                continue
        style.configure("Tool.TButton", padding=(14, 9), font=("Segoe UI", 10))
        style.configure(
            "Go.TButton", padding=(18, 9), font=("Segoe UI", 10, "bold")
        )
        style.configure("Card.TFrame", background="white", relief="flat")
        style.configure("TLabelframe", background=BG)
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"))
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG)
        style.configure("TCheckbutton", background=BG)
        style.configure("Hint.TLabel", foreground="#6b7280", font=("Segoe UI", 9))
        style.configure("Status.TLabel", foreground="#374151", font=("Segoe UI", 9))

    # ------------------------------------------------------------------ menú
    def _build_menu(self) -> None:
        bar = tk.Menu(self.root)

        m_file = tk.Menu(bar, tearoff=0)
        m_file.add_command(label="Explorar…", accelerator="Ctrl+O", command=self.explorar)
        m_file.add_command(label="Agregar carpeta…", command=self.agregar_carpeta)
        m_file.add_separator()
        m_file.add_command(label="Guardar", accelerator="Ctrl+S", command=self.guardar)
        m_file.add_command(label="Exportar como…", accelerator="Ctrl+E", command=self.exportar)
        m_file.add_separator()
        m_file.add_command(label="Ubicar archivo", accelerator="Ctrl+L", command=self.ubicar)
        m_file.add_command(label="Abrir carpeta de salida", command=self.abrir_salida)
        m_file.add_separator()
        m_file.add_command(label="Salir", command=self._on_close)
        bar.add_cascade(label="Archivo", menu=m_file)

        m_tools = tk.Menu(bar, tearoff=0)
        m_tools.add_command(label="Convertir", accelerator="F5", command=self.convertir)
        m_tools.add_command(label="Convertir solo el seleccionado", command=lambda: self.convertir(True))
        m_tools.add_separator()
        m_tools.add_command(label="Quitar seleccionados", accelerator="Supr", command=self.quitar)
        m_tools.add_command(label="Vaciar lista", command=self.vaciar)
        m_tools.add_separator()
        m_tools.add_command(label="Comprobar OCR (Tesseract)", command=self.comprobar_ocr)
        bar.add_cascade(label="Herramientas", menu=m_tools)

        m_help = tk.Menu(bar, tearoff=0)
        m_help.add_command(label="Cómo se usa", accelerator="F1", command=self.show_help)
        m_help.add_command(label="Mejorar el OCR (Tesseract)", command=lambda: webbrowser.open(TESSERACT_URL))
        m_help.add_separator()
        m_help.add_command(label="Acerca de", command=self.show_about)
        bar.add_cascade(label="Ayuda", menu=m_help)

        self.root.config(menu=bar)

    # ------------------------------------------------------------- toolbar
    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        bar.pack(fill="x")

        self.btn_explorar = ttk.Button(bar, text="Explorar", style="Tool.TButton", command=self.explorar)
        self.btn_explorar.pack(side="left")

        self.btn_convertir = ttk.Button(bar, text="Convertir", style="Go.TButton", command=self.convertir)
        self.btn_convertir.pack(side="left", padx=(8, 0))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=10, pady=2)

        self.btn_guardar = ttk.Button(bar, text="Guardar", style="Tool.TButton", command=self.guardar, state="disabled")
        self.btn_guardar.pack(side="left")

        self.btn_exportar = ttk.Button(bar, text="Exportar", style="Tool.TButton", command=self.exportar, state="disabled")
        self.btn_exportar.pack(side="left", padx=(8, 0))

        self.btn_ubicar = ttk.Button(bar, text="Ubicar archivo", style="Tool.TButton", command=self.ubicar, state="disabled")
        self.btn_ubicar.pack(side="left", padx=(8, 0))

        ttk.Button(bar, text="Ayuda", style="Tool.TButton", command=self.show_help).pack(side="right")

    # ---------------------------------------------------------------- cuerpo
    def _build_body(self) -> None:
        paned = ttk.PanedWindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        # ---- izquierda: archivos + opciones
        left = ttk.Frame(paned)
        paned.add(left, weight=1)

        box = ttk.LabelFrame(left, text=" Archivos PDF ", padding=8)
        box.pack(fill="both", expand=True)

        self.hint = ttk.Label(box, style="Hint.TLabel", text=self._hint_text())
        self.hint.pack(anchor="w", pady=(0, 6))

        holder = ttk.Frame(box)
        holder.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(
            holder,
            selectmode="extended",
            activestyle="none",
            font=("Segoe UI", 10),
            borderwidth=1,
            relief="solid",
            highlightthickness=0,
            selectbackground="#dbe4ff",
            selectforeground="#111827",
        )
        sb = ttk.Scrollbar(holder, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Double-Button-1>", lambda e: self.convertir(True))
        self.listbox.bind("<Button-3>", self._context_menu)

        if HAS_DND:
            self.listbox.drop_target_register(DND_FILES)
            self.listbox.dnd_bind("<<Drop>>", self._on_drop)

        row = ttk.Frame(box)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Agregar carpeta…", command=self.agregar_carpeta).pack(side="left")
        ttk.Button(row, text="Quitar", command=self.quitar).pack(side="left", padx=6)
        ttk.Button(row, text="Vaciar", command=self.vaciar).pack(side="left")

        self._build_options(left)

        # ---- derecha: vista previa
        right = ttk.Frame(paned)
        paned.add(right, weight=2)

        prev_box = ttk.LabelFrame(right, text=" Vista previa (editable) ", padding=8)
        prev_box.pack(fill="both", expand=True)

        self.tabs = ttk.Notebook(prev_box)
        self.tabs.pack(fill="both", expand=True)
        self.views: Dict[str, tk.Text] = {}
        for key, label in (("md", "Markdown (.md)"), ("txt", "Texto (.txt)")):
            frame = ttk.Frame(self.tabs)
            self.tabs.add(frame, text=label)
            mono = tkfont.Font(family="Consolas", size=10)
            text = tk.Text(
                frame,
                wrap="word",
                undo=True,
                font=mono,
                borderwidth=0,
                highlightthickness=0,
                padx=10,
                pady=8,
                background="white",
                insertbackground=ACCENT,
            )
            vs = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
            text.configure(yscrollcommand=vs.set)
            text.pack(side="left", fill="both", expand=True)
            vs.pack(side="right", fill="y")
            text.bind("<<Modified>>", lambda e, k=key: self._on_edit(k))
            self.views[key] = text

        self._set_preview_placeholder()

    def _build_options(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text=" Opciones ", padding=8)
        box.pack(fill="x", pady=(10, 0))

        r1 = ttk.Frame(box)
        r1.pack(fill="x")
        ttk.Label(r1, text="Generar:").pack(side="left")
        ttk.Checkbutton(r1, text="Markdown", variable=self.var_md).pack(side="left", padx=(8, 0))
        ttk.Checkbutton(r1, text="Texto", variable=self.var_txt).pack(side="left", padx=(8, 0))

        r2 = ttk.Frame(box)
        r2.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(r2, text="Imágenes", variable=self.var_img).pack(side="left")
        ttk.Checkbutton(r2, text="Tablas", variable=self.var_tbl).pack(side="left", padx=(8, 0))
        ttk.Checkbutton(r2, text="Separar páginas", variable=self.var_marks).pack(side="left", padx=(8, 0))

        r2b = ttk.Frame(box)
        r2b.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(
            r2b, text="Leer el texto dentro de las imágenes", variable=self.var_ocrimg
        ).pack(side="left")

        r3 = ttk.Frame(box)
        r3.pack(fill="x", pady=(6, 0))
        ttk.Label(r3, text="Texto escaneado:").pack(side="left")
        self.ocr_box = ttk.Combobox(r3, textvariable=self.var_ocr, width=10, state="readonly",
                                    values=("auto", "force", "off"))
        self.ocr_box.pack(side="left", padx=(8, 0))
        ttk.Label(r3, text="Motor:").pack(side="left", padx=(12, 0))
        self.engine_box = ttk.Combobox(
            r3, textvariable=self.var_engine, width=11, state="readonly",
            values=("auto", "rapidocr", "tesseract"),
        )
        self.engine_box.pack(side="left", padx=(6, 0))

        r3b = ttk.Frame(box)
        r3b.pack(fill="x", pady=(6, 0))
        ttk.Label(r3b, text="Idioma:").pack(side="left")
        self.lang_box = ttk.Combobox(r3b, textvariable=self.var_lang, width=11,
                                     values=("spa+eng", "spa", "eng"))
        self.lang_box.pack(side="left", padx=(6, 0))
        ttk.Label(r3b, text="DPI:").pack(side="left", padx=(12, 0))
        ttk.Spinbox(r3b, from_=150, to=600, increment=50, width=5,
                    textvariable=self.var_dpi).pack(side="left", padx=(6, 0))
        self.ocr_note = ttk.Label(box, style="Hint.TLabel", text="")
        self.ocr_note.pack(anchor="w", pady=(6, 0))

        ttk.Separator(box, orient="horizontal").pack(fill="x", pady=8)

        r4 = ttk.Frame(box)
        r4.pack(fill="x")
        ttk.Checkbutton(r4, text="Guardar junto al PDF original",
                        variable=self.var_same, command=self._toggle_out).pack(side="left")

        self.out_row = ttk.Frame(box)
        self.out_row.pack(fill="x", pady=(6, 0))
        ttk.Label(self.out_row, text="Carpeta:").pack(side="left")
        self.out_entry = ttk.Entry(self.out_row, textvariable=self.var_out)
        self.out_entry.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(self.out_row, text="…", width=3, command=self.elegir_salida).pack(side="left")
        self._toggle_out()

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self.root, padding=(12, 4, 12, 8))
        bar.pack(fill="x")
        ttk.Label(bar, textvariable=self.var_count, style="Status.TLabel").pack(side="left")
        self.progress = ttk.Progressbar(bar, mode="determinate", maximum=100, length=220)
        self.progress.pack(side="right")
        ttk.Label(bar, textvariable=self.var_status, style="Status.TLabel").pack(
            side="right", padx=(0, 12)
        )

    def _bind_keys(self) -> None:
        self.root.bind("<Control-o>", lambda e: self.explorar())
        self.root.bind("<Control-s>", lambda e: self.guardar())
        self.root.bind("<Control-e>", lambda e: self.exportar())
        self.root.bind("<Control-l>", lambda e: self.ubicar())
        self.root.bind("<F5>", lambda e: self.convertir())
        self.root.bind("<F1>", lambda e: self.show_help())
        self.listbox.bind("<Delete>", lambda e: self.quitar())

    # ----------------------------------------------------------- entorno/OCR
    def _check_environment(self) -> None:
        err = check_available("auto")
        self.ocr_available = err is None

        options = ["auto"]
        if rapidocr_ready():
            options.append("rapidocr")
        if find_tesseract():
            options.append("tesseract")
        self.engine_box.configure(values=tuple(options) or ("auto",))
        if self.var_engine.get() not in options:
            self.var_engine.set("auto")

        if not self.ocr_available:
            self.var_ocr.set("off")
            self.ocr_box.configure(values=("off",))
            self.ocr_note.configure(text="Sin OCR: los PDFs escaneados no se pueden leer.")
            self.var_status.set("OCR no disponible")
            return

        langs = available_langs()
        if langs:
            base = ["spa+eng", "spa", "eng"]
            self.lang_box.configure(values=base + [l for l in langs if l not in base])

        activo = engine_label(self.var_engine.get())
        if resolve_engine(self.var_engine.get()) == "tesseract" and "spa" not in langs:
            self.ocr_note.configure(
                text="Tesseract sin el idioma «spa»: los acentos saldrán mal."
            )
        elif resolve_engine(self.var_engine.get()) == "rapidocr":
            self.ocr_note.configure(
                text="Motor incluido: lee todo, pero devuelve el texto sin acentos."
            )
        else:
            self.ocr_note.configure(text="")
        self.var_status.set(f"Listo — OCR: {activo}")

    def comprobar_ocr(self) -> None:
        err = check_available("auto")
        if err:
            if messagebox.askyesno(
                "OCR no disponible",
                f"{err}\n\n¿Abrir la página de descarga de Tesseract?\n\n"
                "Sin OCR la aplicación funciona igual, pero no puede leer PDFs "
                "escaneados (los que son una foto de la hoja).",
            ):
                webbrowser.open(TESSERACT_URL)
            return
        langs = available_langs()
        detalle = [f"Se usará: {engine_label(self.var_engine.get())}", ""]
        detalle.append(
            "Motor incluido: " + ("disponible" if rapidocr_ready() else "no instalado")
        )
        detalle.append("Tesseract: " + (find_tesseract() or "no encontrado"))
        if langs:
            detalle.append("Idiomas de Tesseract: " + ", ".join(langs))
            if "spa" not in langs:
                detalle.append("")
                detalle.append("Falta el idioma «spa». Vuelve a ejecutar el instalador "
                               "de Tesseract y marca «Spanish», o los acentos saldrán mal.")
        messagebox.showinfo("Estado del OCR", "\n".join(detalle))

    # ------------------------------------------------------------- archivos
    def _hint_text(self) -> str:
        if HAS_DND:
            return "Arrastra aquí tus PDFs, o usa el botón Explorar."
        return "Usa el botón Explorar para agregar tus PDFs."

    def _on_drop(self, event) -> None:
        paths = self.root.tk.splitlist(event.data)
        self._add(find_pdfs(list(paths), recursive=True))

    def explorar(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Selecciona uno o varios PDF",
            initialdir=self.cfg.get("last_dir", os.path.expanduser("~")),
            filetypes=[("Documentos PDF", "*.pdf"), ("Todos los archivos", "*.*")],
        )
        if paths:
            self.cfg["last_dir"] = os.path.dirname(paths[0])
            self._add(list(paths))

    def agregar_carpeta(self) -> None:
        folder = filedialog.askdirectory(
            title="Selecciona una carpeta con PDFs",
            initialdir=self.cfg.get("last_dir", os.path.expanduser("~")),
        )
        if folder:
            self.cfg["last_dir"] = folder
            found = find_pdfs([folder], recursive=True)
            if not found:
                messagebox.showinfo("Sin PDFs", "No se encontraron archivos PDF en esa carpeta.")
            self._add(found)

    def _add(self, paths: List[str]) -> None:
        added = 0
        for p in paths:
            if p.lower().endswith(".pdf") and p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", "   " + os.path.basename(p))
                added += 1
        if added:
            self._update_count()
            if self.listbox.size() and not self.listbox.curselection():
                self.listbox.selection_set(0)
                self._on_select()

    def quitar(self) -> None:
        for i in sorted(self.listbox.curselection(), reverse=True):
            self.previews.pop(self.files[i], None)
            self.listbox.delete(i)
            del self.files[i]
        self._update_count()
        self.current = None
        self._set_preview_placeholder()
        self._refresh_buttons()

    def vaciar(self) -> None:
        if self.files and not messagebox.askyesno("Vaciar lista", "¿Quitar todos los archivos de la lista?"):
            return
        self.listbox.delete(0, "end")
        self.files.clear()
        self.previews.clear()
        self.current = None
        self._update_count()
        self._set_preview_placeholder()
        self._refresh_buttons()

    def _update_count(self) -> None:
        n = len(self.files)
        done = sum(1 for f in self.files if f in self.previews and not self.previews[f].error)
        if not n:
            self.var_count.set("Sin archivos")
        else:
            self.var_count.set(f"{n} archivo(s) · {done} convertido(s)")

    def _context_menu(self, event) -> None:
        index = self.listbox.nearest(event.y)
        if index < 0 or index >= len(self.files):
            return
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self._on_select()
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Convertir este", command=lambda: self.convertir(True))
        menu.add_command(label="Ubicar archivo", command=self.ubicar)
        menu.add_command(label="Abrir el PDF", command=lambda: open_path(self.files[index]))
        menu.add_separator()
        menu.add_command(label="Quitar de la lista", command=self.quitar)
        menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------ selección
    def _on_select(self, event=None) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        path = self.files[sel[0]]
        if path == self.current:
            return
        self.current = path
        self._load_preview(path)
        self._refresh_buttons()

    def _load_preview(self, path: str) -> None:
        prev = self.previews.get(path)
        if prev is None:
            self._set_preview_placeholder(
                f"{os.path.basename(path)}\n\n"
                "Todavía no se ha convertido.\nPulsa «Convertir» para verlo aquí."
            )
            return
        if prev.error:
            self._set_preview_placeholder(f"No se pudo convertir:\n\n{prev.error}")
            return
        for key, view in self.views.items():
            content = prev.text.get(key)
            view.configure(state="normal")
            view.delete("1.0", "end")
            if content is None:
                view.insert(
                    "1.0",
                    "Este formato no se generó.\nMárcalo en Opciones y vuelve a convertir.",
                )
                view.configure(state="disabled")
            else:
                view.insert("1.0", content[:PREVIEW_LIMIT])
                if len(content) > PREVIEW_LIMIT:
                    view.insert("end", "\n\n[… vista previa recortada; el archivo en disco está completo]")
                    view.configure(state="disabled")
            view.edit_modified(False)
        self.var_status.set(prev.info or "Convertido")

    def _set_preview_placeholder(self, msg: str = "") -> None:
        default = (
            "1.  Agrega tus PDFs con «Explorar»"
            + ("  (o arrástralos a la lista)" if HAS_DND else "")
            + "\n2.  Pulsa «Convertir»\n"
            "3.  Revisa el resultado aquí y edítalo si hace falta\n"
            "4.  «Guardar» para conservar los cambios, «Exportar» para "
            "llevártelo a otra carpeta"
        )
        for view in self.views.values():
            view.configure(state="normal")
            view.delete("1.0", "end")
            view.insert("1.0", msg or default)
            view.edit_modified(False)
            view.configure(state="disabled")

    def _on_edit(self, key: str) -> None:
        view = self.views[key]
        if not view.edit_modified():
            return
        view.edit_modified(False)
        prev = self.previews.get(self.current or "")
        if prev and key in prev.text:
            prev.dirty[key] = True
            self.var_status.set("Cambios sin guardar")
            self._refresh_buttons()

    def _refresh_buttons(self) -> None:
        prev = self.previews.get(self.current or "")
        ready = bool(prev and not prev.error)
        self.btn_exportar.configure(state="normal" if ready else "disabled")
        self.btn_guardar.configure(
            state="normal" if ready and any(prev.dirty.values()) else "disabled"
        )
        self.btn_ubicar.configure(state="normal" if self.current else "disabled")

    # ------------------------------------------------------------- acciones
    def _toggle_out(self) -> None:
        state = "disabled" if self.var_same.get() else "normal"
        for child in self.out_row.winfo_children():
            try:
                child.configure(state=state)
            except tk.TclError:
                pass

    def elegir_salida(self) -> None:
        folder = filedialog.askdirectory(title="Carpeta donde guardar los resultados")
        if folder:
            self.var_out.set(folder)
            self.var_same.set(False)
            self._toggle_out()

    def abrir_salida(self) -> None:
        prev = self.previews.get(self.current or "")
        if prev and prev.paths:
            open_path(os.path.dirname(next(iter(prev.paths.values()))))
            return
        folder = self.var_out.get() or (
            os.path.dirname(self.files[0]) if self.files else ""
        )
        if folder and os.path.isdir(folder):
            open_path(folder)
        else:
            messagebox.showinfo("Sin carpeta", "Todavía no hay resultados que mostrar.")

    def ubicar(self) -> None:
        """Abre el explorador en el archivo convertido; si no hay, en el PDF."""
        prev = self.previews.get(self.current or "")
        if prev and prev.paths:
            key = self._active_tab()
            reveal_in_explorer(prev.paths.get(key) or next(iter(prev.paths.values())))
        elif self.current:
            reveal_in_explorer(self.current)

    def _active_tab(self) -> str:
        try:
            return "md" if self.tabs.index(self.tabs.select()) == 0 else "txt"
        except Exception:
            return "md"

    def guardar(self) -> None:
        """Escribe en disco las ediciones hechas en la vista previa."""
        prev = self.previews.get(self.current or "")
        if not prev or prev.error:
            return
        saved = []
        for key, view in self.views.items():
            if key not in prev.text or not prev.dirty.get(key):
                continue
            content = view.get("1.0", "end-1c")
            path = prev.paths.get(key)
            if not path:
                continue
            try:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(content)
                prev.text[key] = content
                prev.dirty[key] = False
                saved.append(os.path.basename(path))
            except OSError as exc:
                messagebox.showerror("Error al guardar", f"{path}\n\n{exc}")
                return
        if saved:
            self.var_status.set("Guardado: " + ", ".join(saved))
        self._refresh_buttons()

    def exportar(self) -> None:
        """Guardar como… en cualquier carpeta y formato."""
        prev = self.previews.get(self.current or "")
        if not prev or prev.error:
            return
        key = self._active_tab()
        if key not in prev.text:
            key = next(iter(prev.text))
        stem = os.path.splitext(os.path.basename(prev.source))[0]
        path = filedialog.asksaveasfilename(
            title="Exportar como",
            initialfile=f"{stem}.{key}",
            defaultextension=f".{key}",
            initialdir=self.cfg.get("last_export", self.cfg.get("last_dir", os.path.expanduser("~"))),
            filetypes=[("Markdown", "*.md"), ("Texto plano", "*.txt"), ("Todos", "*.*")],
        )
        if not path:
            return
        content = self.views[key].get("1.0", "end-1c")
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
        except OSError as exc:
            messagebox.showerror("Error al exportar", str(exc))
            return
        self.cfg["last_export"] = os.path.dirname(path)
        self.var_status.set(f"Exportado a {os.path.basename(path)}")
        if messagebox.askyesno("Exportado", f"Se guardó en:\n{path}\n\n¿Abrir la carpeta?"):
            reveal_in_explorer(path)

    # ------------------------------------------------------------ conversión
    def convertir(self, only_selected: bool = False) -> None:
        if self.running:
            return
        if not self.files:
            messagebox.showinfo(
                "Sin archivos",
                "Primero agrega al menos un PDF con el botón «Explorar».",
            )
            return

        targets = self.files
        if only_selected:
            sel = self.listbox.curselection()
            targets = [self.files[i] for i in sel] or self.files

        formats = [f for f, v in (("md", self.var_md), ("txt", self.var_txt)) if v.get()]
        if not formats:
            messagebox.showinfo("Sin formato", "Marca al menos «Markdown» o «Texto» en Opciones.")
            return

        unsaved = [p for p, v in self.previews.items() if any(v.dirty.values())]
        if unsaved and not messagebox.askyesno(
            "Cambios sin guardar",
            "Hay ediciones sin guardar en la vista previa que se perderán al "
            "volver a convertir.\n\n¿Continuar de todas formas?",
        ):
            return

        out_dir = None if self.var_same.get() else (self.var_out.get() or None)
        if out_dir and not os.path.isdir(out_dir):
            try:
                os.makedirs(out_dir, exist_ok=True)
            except OSError as exc:
                messagebox.showerror("Carpeta inválida", str(exc))
                return

        self.running = True
        self.btn_convertir.configure(state="disabled", text="Convirtiendo…")
        self.progress["value"] = 0

        kwargs = dict(
            out_dir=out_dir,
            formats=formats,
            ocr=self.var_ocr.get() if self.ocr_available else "off",
            engine=self.var_engine.get(),
            lang=self.var_lang.get().strip() or "eng",
            dpi=int(self.var_dpi.get()),
            images=self.var_img.get(),
            ocr_images=self.var_ocrimg.get(),
            tables=self.var_tbl.get(),
            page_marks=self.var_marks.get(),
        )
        threading.Thread(
            target=self._worker, args=(list(targets), kwargs), daemon=True
        ).start()

    def _worker(self, files: List[str], kwargs: dict) -> None:
        def progress(msg: str, frac: float) -> None:
            self.queue.put(("progress", (msg, frac)))

        try:
            results = convert_many(files, progress=progress, **kwargs)
            self.queue.put(("done", results))
        except Exception as exc:  # pragma: no cover
            self.queue.put(("failed", str(exc)))

    def _drain(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "progress":
                    msg, frac = payload
                    self.progress["value"] = frac * 100
                    self.var_status.set(msg)
                elif kind == "done":
                    self._finish(payload)
                elif kind == "failed":
                    messagebox.showerror("Error inesperado", payload)
                    self._reset()
        except queue.Empty:
            pass
        self.root.after(80, self._drain)

    def _finish(self, results) -> None:
        errors: List[str] = []
        warnings: List[str] = []

        for res in results:
            prev = Preview(res.source)
            if not res.ok:
                prev.error = res.error
                errors.append(f"• {os.path.basename(res.source)}: {res.error}")
            else:
                for path in res.outputs:
                    key = "md" if path.lower().endswith(".md") else "txt"
                    prev.paths[key] = path
                    try:
                        with open(path, encoding="utf-8") as fh:
                            prev.text[key] = fh.read()
                    except OSError:
                        prev.text[key] = ""
                bits = [f"{res.n_pages} página(s)"]
                if res.ocr_pages:
                    bits.append(f"OCR ({res.ocr_engine}) en {len(res.ocr_pages)}")
                if res.images:
                    leidas = f", {res.ocr_images} con texto" if res.ocr_images else ""
                    bits.append(f"{len(res.images)} imagen(es){leidas}")
                prev.info = " · ".join(bits)
                warnings.extend(res.warnings)
            self.previews[res.source] = prev

        # marca visual de convertido en la lista
        for i, path in enumerate(self.files):
            prev = self.previews.get(path)
            name = os.path.basename(path)
            mark = "   " if prev is None else ("✕  " if prev.error else "✓  ")
            self.listbox.delete(i)
            self.listbox.insert(i, mark + name)
        if self.current in self.files:
            idx = self.files.index(self.current)
            self.listbox.selection_set(idx)

        self._update_count()
        ok = sum(1 for r in results if r.ok)
        self.var_status.set(f"{ok} de {len(results)} convertido(s)")

        if self.current is None and self.files:
            self.current = self.files[0]
        if self.current:
            self._load_preview(self.current)

        self._reset()

        if warnings:
            messagebox.showwarning("Aviso", "\n".join(dict.fromkeys(warnings)))
        if errors:
            messagebox.showerror(
                "Algunos archivos fallaron", "\n".join(errors[:10])
            )

    def _reset(self) -> None:
        self.running = False
        self.progress["value"] = 0
        self.btn_convertir.configure(state="normal", text="Convertir")
        self._refresh_buttons()

    # ----------------------------------------------------------------- ayuda
    def show_help(self) -> None:
        self.cfg["seen_welcome"] = True
        win = tk.Toplevel(self.root)
        win.title("Cómo se usa")
        win.geometry("560x430")
        win.transient(self.root)
        win.configure(bg="white")

        text = tk.Text(win, wrap="word", font=("Segoe UI", 10), borderwidth=0,
                       padx=18, pady=16, background="white")
        text.pack(fill="both", expand=True)
        text.tag_configure("h", font=("Segoe UI", 12, "bold"), spacing1=10, spacing3=6)
        text.tag_configure("b", font=("Segoe UI", 10, "bold"))

        text.insert("end", "Convertir un PDF a texto\n", "h")
        text.insert("end",
            "1. Pulsa Explorar y elige uno o varios PDF"
            + (" (también puedes arrastrarlos a la lista).\n" if HAS_DND else ".\n")
            + "2. Pulsa Convertir.\n"
            "3. El resultado aparece a la derecha, en las pestañas Markdown y Texto.\n\n")

        text.insert("end", "Los botones\n", "h")
        for name, desc in (
            ("Explorar", "agrega archivos PDF a la lista."),
            ("Convertir", "procesa todos los de la lista (doble clic en uno para hacer solo ese)."),
            ("Guardar", "escribe en el archivo los cambios que hayas hecho en la vista previa."),
            ("Exportar", "guarda una copia donde tú elijas, en .md o .txt."),
            ("Ubicar archivo", "abre el Explorador de Windows con el archivo señalado."),
        ):
            text.insert("end", f"{name}: ", "b")
            text.insert("end", f"{desc}\n")

        text.insert("end", "\n¿Dónde quedan los archivos?\n", "h")
        text.insert("end",
            "Por defecto, en la misma carpeta del PDF original, con el mismo "
            "nombre y extensión .md o .txt. Las imágenes van a una subcarpeta "
            "«assets». Si prefieres otra carpeta, desmarca «Guardar junto al PDF "
            "original» en Opciones.\n")

        text.insert("end", "\nPDFs escaneados\n", "h")
        text.insert("end",
            "Si el PDF es una foto o escaneo de la hoja, no tiene texto que "
            "copiar. La opción «Texto escaneado: auto» lo detecta sola y lo lee "
            "con reconocimiento óptico (OCR). Eso requiere instalar Tesseract "
            "por separado; encuéntralo en el menú Ayuda.\n")

        text.configure(state="disabled")
        ttk.Button(win, text="Entendido", command=win.destroy).pack(pady=(0, 14))

    def show_about(self) -> None:
        messagebox.showinfo(
            "Acerca de",
            f"{APP_NAME}\nVersión {__version__}\n\n"
            "Convierte PDF a Markdown y texto plano conservando títulos, "
            "listas, tablas e imágenes.\n\n"
            "Funciona sin conexión: ningún archivo sale de este equipo.",
        )

    # ----------------------------------------------------------------- cierre
    def _on_close(self) -> None:
        if any(any(p.dirty.values()) for p in self.previews.values()):
            answer = messagebox.askyesnocancel(
                "Cambios sin guardar",
                "Hay ediciones sin guardar en la vista previa.\n\n¿Guardarlas antes de salir?",
            )
            if answer is None:
                return
            if answer:
                self.guardar()

        self.cfg.update(
            {
                "md": self.var_md.get(),
                "txt": self.var_txt.get(),
                "images": self.var_img.get(),
                "ocr_images": self.var_ocrimg.get(),
                "tables": self.var_tbl.get(),
                "page_marks": self.var_marks.get(),
                "same_folder": self.var_same.get(),
                "ocr": self.var_ocr.get(),
                "engine": self.var_engine.get(),
                "lang": self.var_lang.get(),
                "dpi": int(self.var_dpi.get()),
                "out_dir": self.var_out.get(),
            }
        )
        save_config(self.cfg)
        self.root.destroy()


def main() -> None:
    root = TkinterDnD.Tk() if HAS_DND else tk.Tk()
    try:
        from ctypes import windll  # nitidez en pantallas de alta resolución

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
