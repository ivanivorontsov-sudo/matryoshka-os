import io
import os
import zipfile

OPEN_FONTS = (
    "Liberation Serif",
    "Liberation Sans",
    "Liberation Mono",
    "Carlito",
    "PT Serif",
    "PT Sans",
    "DejaVu Sans",
    "DejaVu Serif",
    "DejaVu Sans Mono",
)

DEFAULT_SERIF = "Liberation Serif"
DEFAULT_SANS = "Liberation Sans"
DEFAULT_MONO = "Liberation Mono"
DEFAULT_UI = "Liberation Sans"
DEFAULT_MATH = "DejaVu Serif"

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")

_QT_REGISTERED = False

_OOXML_REPLACEMENTS = (
    ("Calibri Light", "Carlito"),
    ("Calibri", "Carlito"),
    ("Cambria Math", "DejaVu Serif"),
    ("Cambria", "PT Serif"),
    ("Times New Roman", "Liberation Serif"),
    ("Arial", "Liberation Sans"),
    ("Courier New", "Liberation Mono"),
    ("Segoe UI", "Liberation Sans"),
    ("Verdana", "DejaVu Sans"),
    ("Tahoma", "DejaVu Sans"),
    ("Georgia", "PT Serif"),
)


def bundled_font_paths():
    if not os.path.isdir(FONT_DIR):
        return []
    return [
        os.path.join(FONT_DIR, name)
        for name in sorted(os.listdir(FONT_DIR))
        if name.lower().endswith((".ttf", ".otf"))
    ]


def register_qt_fonts():
    global _QT_REGISTERED
    if _QT_REGISTERED:
        return True
    try:
        from PyQt6.QtGui import QFontDatabase, QGuiApplication
        if QGuiApplication.instance() is None:
            return False
        for path in bundled_font_paths():
            QFontDatabase.addApplicationFont(path)
        _QT_REGISTERED = True
        return True
    except Exception:
        return False


def find_pdf_font():
    candidates = [
        os.path.join(FONT_DIR, "DejaVuSans.ttf"),
        os.path.join(FONT_DIR, "LiberationSans-Regular.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    raise RuntimeError("нет открытого шрифта с кириллицей для PDF")


def sanitize_ooxml_fonts(raw, kind="letter"):
    prefixes = {
        "letter": ("word/theme/", "word/fontTable.xml", "word/styles.xml", "word/settings.xml"),
        "book": ("xl/theme/", "xl/styles.xml"),
        "deck": ("ppt/theme/", "ppt/slideMasters/"),
    }.get(kind, ())
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename.endswith(".xml") and any(info.filename.startswith(p) or info.filename == p for p in prefixes):
                text = data.decode("utf-8")
                for old, new in _OOXML_REPLACEMENTS:
                    text = text.replace(old, new)
                data = text.encode("utf-8")
            zout.writestr(info, data)
    return out.getvalue()
