import os
pkg = os.path.join(scriptdir, "pkgs")
qt = os.path.join(pkg, "PyQt6", "Qt6")
plugins = os.path.join(qt, "plugins")
if os.path.isdir(plugins):
    os.environ["QT_PLUGIN_PATH"] = plugins
    os.environ.setdefault("QT_QPA_PLATFORM_PLUGIN_PATH", os.path.join(plugins, "platforms"))
