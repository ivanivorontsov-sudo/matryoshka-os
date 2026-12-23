import os
import sys
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("su.matryoshka.office")
    except Exception:
        pass
try:
    root = installdir
except NameError:
    root = scriptdir
os.environ.setdefault("MATRYOSHKA_OFFICE_ROOT", root)
pkg = os.path.join(root, "pkgs")
qt = os.path.join(pkg, "PyQt6", "Qt6")
plugins = os.path.join(qt, "plugins")
if os.path.isdir(plugins):
    os.environ["QT_PLUGIN_PATH"] = plugins
    os.environ.setdefault("QT_QPA_PLATFORM_PLUGIN_PATH", os.path.join(plugins, "platforms"))
