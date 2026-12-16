# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Ярлыки установщика открывают письмо, таблицу или презентацию."""

import importlib
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MATRYOSHKA_RECENT_FILE", os.path.join(tempfile.mkdtemp(), "recent.json"))

from PyQt6.QtWidgets import QApplication, QLabel

from matryoshka_office.session import new

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(HERE, "windows", "installer.cfg.in")
PREAMBLE = os.path.join(HERE, "windows", "preamble.py")

APP = QApplication.instance() or QApplication([])


def _cfg():
    section = None
    app_name = ""
    found = []
    with open(CFG, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith(("#", ";")):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip()
                continue
            if "=" not in line or section is None:
                continue
            key, val = (part.strip() for part in line.split("=", 1))
            if section == "Application" and key == "name":
                app_name = val
            if key == "entry_point":
                found.append((section, val))
    return app_name, found


def _argv_for(section, app_name):
    if section == "Application":
        return [app_name.replace(" ", "_") + ".launch.pyw"]
    if section.startswith("Shortcut "):
        return [section[len("Shortcut "):].replace(" ", "_") + ".launch.pyw"]
    if section.startswith("Command "):
        return [os.path.join("bin", section[len("Command "):] + ".exe")]
    raise AssertionError(section)


def _load(entry):
    module_name, func_name = entry.split(":")
    module = importlib.import_module(module_name)
    func = getattr(module, func_name)
    if not callable(func):
        raise AssertionError("%s is not callable" % entry)
    return func


def _call(entry, argv):
    func = _load(entry)
    caught = {}
    old_argv = sys.argv
    old_exec = QApplication.exec
    sys.argv = list(argv)

    def fake_exec(*_a, **_k):
        wins = [w for w in QApplication.topLevelWidgets() if type(w).__name__ == "MainWindow" and w.isVisible()]
        caught["win"] = wins[-1]
        return 0

    QApplication.exec = fake_exec
    try:
        try:
            func()
        except SystemExit as exc:
            caught["code"] = exc.code
        else:
            caught["code"] = "returned"
    finally:
        QApplication.exec = old_exec
        sys.argv = old_argv
    return caught


def _close(win):
    win.close()
    win.deleteLater()
    APP.processEvents()


class InstallerEntryPoints(unittest.TestCase):
    def test_each_cfg_entry_point_imports_and_opens_its_editor(self):
        app_name, found = _cfg()
        self.assertEqual(app_name, "Матрёшка Офис")
        self.assertEqual([item[0] for item in found], [
            "Application",
            "Shortcut Письмо",
            "Shortcut Таблицы",
            "Shortcut Презентации",
            "Command matryoshka-office",
            "Command matryoshka-pismo",
            "Command matryoshka-tablitsy",
            "Command matryoshka-prezentacii",
        ])
        self.assertEqual({item[1] for item in found}, {
            "matryoshka_office.ui:main",
            "matryoshka_office.launchers:pismo",
            "matryoshka_office.launchers:tablitsy",
            "matryoshka_office.launchers:prezentacii",
        })
        expect = {
            "Application": ("letter", False),
            "Shortcut Письмо": ("letter", False),
            "Shortcut Таблицы": ("book", False),
            "Shortcut Презентации": ("deck", False),
            "Command matryoshka-office": ("letter", True),
            "Command matryoshka-pismo": ("letter", False),
            "Command matryoshka-tablitsy": ("book", False),
            "Command matryoshka-prezentacii": ("deck", False),
        }
        editors = {"letter": "Письмо", "book": "Таблицы", "deck": "Презентации"}
        blanks = {"letter": "Новый документ", "book": "Новая книга", "deck": "Новая презентация"}
        for section, entry in found:
            kind, start = expect[section]
            caught = _call(entry, _argv_for(section, app_name))
            self.assertEqual(caught.get("code"), 0, section)
            win = caught["win"]
            try:
                self.assertEqual(win.session.doc.kind, kind, section)
                self.assertIn(editors[kind], win.quick.title.text(), section)
                self.assertIn(blanks[kind], win.windowTitle(), section)
                on_start = win.start is not None and win.pages.currentWidget() is win.start
                self.assertEqual(on_start, start, section)
                if start:
                    self.assertGreater(len(win.start.cards), 0)
                    self.assertTrue(any("Добро пожаловать" in lab.text() for lab in win.start.findChildren(QLabel)))
            finally:
                _close(win)

    def test_shortcut_opens_the_file_it_was_given(self):
        folder = tempfile.mkdtemp()
        files = {
            "letter": os.path.join(folder, "письмо.docx"),
            "book": os.path.join(folder, "таблица.xlsx"),
            "deck": os.path.join(folder, "показ.pptx"),
        }
        for kind, path in files.items():
            new(kind).save(path)
        cases = (
            ("matryoshka_office.launchers:pismo", ["Письмо.launch.pyw", files["letter"]], "letter", files["letter"]),
            ("matryoshka_office.launchers:tablitsy", ["Таблицы.launch.pyw", files["book"]], "book", files["book"]),
            ("matryoshka_office.launchers:prezentacii", ["Презентации.launch.pyw", files["deck"]], "deck", files["deck"]),
            ("matryoshka_office.launchers:prezentacii", ["Презентации.launch.pyw", files["letter"]], "letter", files["letter"]),
            ("matryoshka_office.launchers:pismo", ["Письмо.launch.pyw", files["book"]], "book", files["book"]),
            ("matryoshka_office.ui:main", ["Матрёшка_Офис.launch.pyw", files["deck"]], "deck", files["deck"]),
        )
        for entry, argv, kind, path in cases:
            caught = _call(entry, argv)
            self.assertEqual(caught.get("code"), 0, argv)
            win = caught["win"]
            try:
                self.assertEqual(win.session.doc.kind, kind, argv)
                self.assertEqual(os.path.abspath(win.session.path), os.path.abspath(path), argv)
                on_start = win.start is not None and win.pages.currentWidget() is win.start
                self.assertFalse(on_start, argv)
            finally:
                _close(win)


class CommandPreamble(unittest.TestCase):
    def test_plugins_from_installdir_or_scriptdir(self):
        with open(PREAMBLE, encoding="utf-8") as fh:
            src = fh.read()
        root = tempfile.mkdtemp()
        plugins = os.path.join(root, "pkgs", "PyQt6", "Qt6", "plugins")
        os.makedirs(os.path.join(plugins, "platforms"))
        saved = {key: os.environ.get(key) for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH")}

        def run(ns):
            os.environ.pop("QT_PLUGIN_PATH", None)
            os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
            env = {"__builtins__": __builtins__}
            env.update(ns)
            exec(src, env)

        try:
            run({"installdir": root})
            self.assertEqual(os.environ["QT_PLUGIN_PATH"], plugins)
            self.assertEqual(os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"], os.path.join(plugins, "platforms"))
            run({"scriptdir": root})
            self.assertEqual(os.environ["QT_PLUGIN_PATH"], plugins)
            run({"scriptdir": root, "installdir": root})
            self.assertEqual(os.environ["QT_PLUGIN_PATH"], plugins)
        finally:
            for key, val in saved.items():
                if val is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = val


if __name__ == "__main__":
    unittest.main()
