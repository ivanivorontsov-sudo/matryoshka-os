# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only

import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from matryoshka_office import ai, theme

ai.CONF = os.path.join(tempfile.mkdtemp(), "office-ai.json")
from matryoshka_office.__init__ import __version__
from matryoshka_office.session import new


class ThemeTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(__version__, "1.3.0")

    def test_contrast_aa(self):
        for name, pal in (("dark", theme.DARK), ("light", theme.LIGHT)):
            for fg, bg in theme.text_pairs(pal):
                ratio = theme.contrast(fg, bg)
                self.assertGreaterEqual(ratio, 4.5, "%s %s on %s = %.2f" % (name, fg, bg, ratio))

    def test_qss_covers_widgets(self):
        sheet = theme.qss(theme.DARK)
        for name in ("QLabel", "QTextEdit", "QPlainTextEdit", "QCheckBox", "QRadioButton",
                     "QSpinBox", "QFontComboBox", "QMenu", "QToolTip", "QProgressBar",
                     "QAbstractItemView", "QMessageBox", "QComboBox QAbstractItemView"):
            self.assertIn(name, sheet, name)


class PdfTests(unittest.TestCase):
    def test_merge_two_pages(self):
        from reportlab.pdfgen.canvas import Canvas
        from matryoshka_office.pdftools import merge
        folder = tempfile.mkdtemp()
        a = os.path.join(folder, "a.pdf")
        b = os.path.join(folder, "b.pdf")
        dest = os.path.join(folder, "out.pdf")
        for path, text in ((a, "AAAA"), (b, "BBBB")):
            c = Canvas(path, pagesize=(200, 200))
            c.drawString(40, 100, text)
            c.showPage()
            c.save()
        merge([a, b], dest)
        data = Path(dest).read_bytes()
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(os.path.getsize(dest), os.path.getsize(a))


class HangTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _window(self):
        from matryoshka_office.ui import MainWindow
        return MainWindow(new("letter"))

    def test_probe_missing_key_and_ollama(self):
        err = ai.probe({"id": "openai", "name": "OpenAI", "key": "", "base": "https://api.openai.com/v1", "type": "openai"}, timeout=1)
        self.assertTrue(err and "ключ" in err.lower())
        err = ai.probe({"id": "ollama", "name": "Ollama", "key": "", "base": "http://127.0.0.1:1/v1", "type": "openai"}, timeout=1)
        self.assertTrue(err and "Ollama" in err)

    def test_send_does_not_block_and_cancel_works(self):
        from PyQt6.QtWidgets import QApplication
        started = threading.Event()
        release = threading.Event()

        def fake(messages, prov, timeout=45, cancel=None, **_kw):
            started.set()
            end = time.time() + 8
            while time.time() < end:
                if cancel is not None and cancel.is_set():
                    raise ai.Cancelled("запрос отменён")
                if release.wait(0.05):
                    return '{"say": "готово", "actions": []}'
            return '{"say": "поздно", "actions": []}'

        win = self._window()
        original = ai.chat
        original_probe = ai.probe
        ai.chat = fake
        ai.probe = lambda prov, timeout=3: None
        try:
            dock = win.dock
            dock.input.setPlainText("сделай заголовок")
            t0 = time.time()
            dock.send()
            elapsed = time.time() - t0
            self.assertLess(elapsed, 0.4, "send() блокирует UI-поток: %.2f с" % elapsed)
            self.assertTrue(dock._busy_flag)
            deadline = time.time() + 3
            while not started.is_set() and time.time() < deadline:
                QApplication.processEvents()
                time.sleep(0.02)
            self.assertTrue(started.is_set())
            fired = []
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(50, lambda: fired.append(True))
            wait = time.time() + 1
            while not fired and time.time() < wait:
                QApplication.processEvents()
                time.sleep(0.01)
            self.assertTrue(fired, "таймер Qt не сработал — UI всё ещё завис")
            dock.cancel_ask()
            wait = time.time() + 3
            while dock._busy_flag and time.time() < wait:
                QApplication.processEvents()
                time.sleep(0.02)
            self.assertFalse(dock._busy_flag)
            self.assertIn("отменён", dock.log.toPlainText().lower())
        finally:
            ai.chat = original
            ai.probe = original_probe
            release.set()
            win.close()

    def test_missing_model_message_in_dock(self):
        from PyQt6.QtWidgets import QApplication
        win = self._window()
        dock = win.dock
        idx = dock.prov.findData("ollama")
        dock.prov.setCurrentIndex(max(0, idx))
        for item in dock.settings["providers"]:
            if item["id"] == "ollama":
                item["base"] = "http://127.0.0.1:1/v1"
        dock.input.setPlainText("привет")
        dock.send()
        wait = time.time() + 5
        while dock._busy_flag and time.time() < wait:
            QApplication.processEvents()
            time.sleep(0.05)
        text = dock.log.toPlainText()
        self.assertIn("Ollama", text)
        self.assertNotIn("завис", text.lower())
        win.close()


class TabsCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_tabs_and_palette(self):
        from matryoshka_office.ui import MainWindow
        from matryoshka_office.commands import collect, Palette
        win = MainWindow(new("letter"))
        self.assertEqual(win._tabs.count(), 1)
        win._add_tab(new("book"))
        self.assertEqual(win._tabs.count(), 2)
        self.assertEqual(win.session.doc.kind, "book")
        win._tabs.setCurrentIndex(0)
        self.assertEqual(win.session.doc.kind, "letter")
        names = [n for n, _g, _a in collect(win)]
        self.assertTrue(any("Сохранить" in n for n in names))
        self.assertTrue(any("тема" in n.lower() for n in names))
        pal = Palette(win)
        pal.search.setText("сохранить")
        self.assertGreater(pal.list.count(), 0)
        pal.close()
        win.close()

    def test_pageless_mode(self):
        from matryoshka_office.ui import MainWindow
        win = MainWindow(new("letter"))
        area = win.view
        self.assertIn("Без страниц", [area.mode.itemText(i) for i in range(area.mode.count())])
        area.mode.setCurrentIndex(2)
        self.assertTrue(area.pages.canvas.pageless)
        win.close()
