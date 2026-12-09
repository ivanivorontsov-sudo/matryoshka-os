# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only

import os
import ssl
import tempfile
import time
import unittest
import urllib.error

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from matryoshka_office import ai, recent, templates, theme
from matryoshka_office.session import new

ai.CONF = os.path.join(tempfile.mkdtemp(), "office-ai.json")
os.environ["MATRYOSHKA_RECENT_FILE"] = os.path.join(tempfile.mkdtemp(), "recent.json")


class Network(unittest.TestCase):
    def test_free_provider_default_and_chain(self):
        st = ai.load_settings()
        self.assertEqual(st["prov"], "pollinations")
        ids = [p["id"] for p in ai.chain(st, ai.provider(st, "llm7"))]
        self.assertEqual(ids, ["llm7", "pollinations"])
        self.assertEqual([p["id"] for p in ai.chain(st, ai.provider(st, "openai"))], ["openai"])
        st["fallback"] = False
        self.assertEqual(len(ai.chain(st, ai.provider(st, "pollinations"))), 1)

    def test_fallback_switches_provider(self):
        calls = []

        def fake(messages, prov, timeout=45, cancel=None, **_kw):
            calls.append(prov["id"])
            if prov["id"] == "pollinations":
                err = RuntimeError("HTTP 429: quota")
                err.code = 429
                raise err
            return "ok"

        old_chat, old_probe = ai.chat, ai.probe
        ai.chat, ai.probe = fake, (lambda prov, timeout=3: None)
        switched = []
        try:
            reply, used = ai.chat_any([], ai.provider(ai.load_settings(), "pollinations"), settings=ai.load_settings(), on_switch=switched.append)
        finally:
            ai.chat, ai.probe = old_chat, old_probe
        self.assertEqual(reply, "ok")
        self.assertEqual(used["id"], "llm7")
        self.assertEqual(calls, ["pollinations", "llm7"])
        self.assertEqual(switched[0]["id"], "llm7")

    def test_all_fail_gives_reasons(self):
        def fake(messages, prov, timeout=45, cancel=None, **_kw):
            err = RuntimeError("не удалось получить ответ модели")
            err.cause = urllib.error.URLError(ssl.SSLCertVerificationError("certificate verify failed: unable to get local issuer certificate"))
            raise err

        old_chat, old_probe = ai.chat, ai.probe
        ai.chat, ai.probe = fake, (lambda prov, timeout=3: None)
        try:
            with self.assertRaises(ai.AiError) as ctx:
                ai.chat_any([], ai.provider(ai.load_settings()), settings=ai.load_settings())
        finally:
            ai.chat, ai.probe = old_chat, old_probe
        text = str(ctx.exception)
        self.assertIn("Pollinations", text)
        self.assertIn("LLM7", text)
        self.assertIn("сертификат", text.lower())

    def test_explain_codes(self):
        for code, word in ((401, "ключ"), (429, "предел"), (503, "сервис")):
            err = RuntimeError("HTTP %d" % code)
            err.code = code
            self.assertIn(word, ai.explain(err, {"name": "X"}).lower())
        self.assertIn("время", ai.explain(TimeoutError("timed out"), {"name": "X"}).lower())

    def test_ssl_context_uses_certifi(self):
        import certifi
        ai._CTX.clear()
        ctx = ai.ssl_context()
        self.assertIsInstance(ctx, ssl.SSLContext)
        self.assertEqual(ai.ca_file(), certifi.where())
        self.assertGreater(len(ctx.get_ca_certs()), 50)

    def test_probe_skips_tcp_when_routed(self):
        old = os.environ.get("https_proxy")
        os.environ["https_proxy"] = "http://127.0.0.1:9"
        try:
            self.assertIsNone(ai.probe({"id": "x", "name": "X", "base": "https://example.invalid/v1", "type": "openai", "key": "k"}, timeout=1))
        finally:
            if old is None:
                os.environ.pop("https_proxy", None)
            else:
                os.environ["https_proxy"] = old

    def test_check_report(self):
        old_chat, old_probe = ai.chat, ai.probe
        ai.chat, ai.probe = (lambda m, p, timeout=20, cancel=None, **_kw: "готов"), (lambda prov, timeout=3: None)
        try:
            rows = ai.check(ai.load_settings())
        finally:
            ai.chat, ai.probe = old_chat, old_probe
        self.assertTrue(all(r["ok"] for r in rows))
        self.assertIn("✓", ai.check_report(rows))
        self.assertIn("Сертификаты", ai.check_report(rows))


class Templates(unittest.TestCase):
    def test_all_templates_build_and_save(self):
        for kind, key, _title, _icon, _fn in templates.TEMPLATES:
            s = templates.make(kind, key)
            self.assertEqual(s.doc.kind, kind)
            self.assertTrue(s.doc.save_bytes()[:2] == b"PK")
            self.assertEqual(s.undo_stack, [])

    def test_recent(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "a.docx")
        new("letter").save(path)
        recent.add(path)
        recent.add(path)
        items = recent.items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["kind"], "letter")
        recent.forget(path)
        self.assertEqual(recent.items(), [])


class Shell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self, sess, **kw):
        from matryoshka_office.ui import MainWindow
        return MainWindow(sess, **kw)

    def test_ribbon_tabs_per_kind(self):
        win = self._win(new("letter"))
        self.assertEqual(win.ribbon.tab_titles(), ["Текст", "Добавить", "Страница", "Проверка", "Экран"])
        self.assertTrue(win.menuBar().isHidden())
        win._add_tab(new("book"))
        self.assertIn("Расчёт", win.ribbon.tab_titles())
        win._add_tab(new("deck"))
        self.assertIn("Оформление", win.ribbon.tab_titles())
        win._tabs.setCurrentIndex(0)
        self.assertIn("Страница", win.ribbon.tab_titles())
        win.close()

    def test_contextual_table_and_image_tabs(self):
        from matryoshka_office import wedit
        s = templates.make("letter", "report")
        s.doc.insert_table(1, 2, 2, [["а", "б"], ["в", "г"]])
        win = self._win(s)
        self.assertNotIn("Таблица: ячейки", win.ribbon.tab_titles())
        tbl = s.doc.body().find(wedit.w("tbl"))
        win.view.canvas.caret = (tbl.find(".//" + wedit.w("p")), "word/document.xml", 0)
        win.view._sync()
        self.assertIn("Таблица: ячейки", win.ribbon.tab_titles())
        self.assertIn("Таблица: вид", win.ribbon.tab_titles())
        win.view.canvas.caret = (s.doc.paragraphs()[0], "word/document.xml", 0)
        win.view._sync()
        self.assertNotIn("Таблица: ячейки", win.ribbon.tab_titles())
        win.close()

    def test_table_tab_inserts_row(self):
        from matryoshka_office import wedit
        s = new("letter")
        s.doc.insert_table(0, 2, 2, [["а", "б"], ["в", "г"]])
        win = self._win(s)
        tbl = s.doc.body().find(wedit.w("tbl"))
        win.view.canvas.caret = (tbl.find(".//" + wedit.w("p")), "word/document.xml", 0)
        win.view._sync()
        act = next(a for t, g, a in win.ribbon.actions if t == "Вставить снизу")
        act.trigger()
        self.assertEqual(len(s.doc.body().find(wedit.w("tbl")).findall(wedit.w("tr"))), 3)
        win.close()

    def test_palette_finds_ribbon_commands(self):
        from matryoshka_office.commands import Palette, collect
        win = self._win(new("letter"))
        names = [n for n, _g, _a in collect(win)]
        self.assertIn("Оглавление", names)
        self.assertIn("Проверить подключение к ИИ", names)
        pal = Palette(win)
        pal.search.setText("добавить рисунок")
        self.assertGreater(pal.list.count(), 0)
        pal.close()
        win.close()

    def test_start_screen_and_template(self):
        win = self._win(new("letter"), start=True)
        self.assertIs(win.pages.currentWidget(), win.start)
        self.assertEqual(len(win.start.cards), len(templates.TEMPLATES))
        win.open_template("book", "budget")
        self.assertIs(win.pages.currentWidget(), win.workspace)
        self.assertEqual(win.session.doc.kind, "book")
        self.assertEqual(win._tabs.count(), 2)
        win.close()

    def test_status_counters_and_zoom(self):
        win = self._win(templates.make("letter", "report"))
        self.assertIn("Слов", win.status_panel.counters.text())
        win.status_panel.slider.setValue(150)
        self.assertAlmostEqual(win.view.canvas.zoom, 1.5, places=2)
        win._add_tab(templates.make("deck", "pitch"))
        self.assertIn("Слайд 1 из 5", win.status_panel.counters.text())
        win.close()

    def test_book_selection_stats(self):
        from PyQt6.QtCore import QItemSelection, QItemSelectionModel
        win = self._win(templates.make("book", "budget"))
        grid = win.view.grids["Лист1"]
        grid.selectionModel().select(QItemSelection(grid.model().index(1, 1), grid.model().index(2, 1)), QItemSelectionModel.SelectionFlag.ClearAndSelect)
        text = win.view.selection_stats()
        self.assertIn("Сумма: 50 000", text)
        self.assertIn("Количество: 2", text)
        win.close()

    def test_theme_switch_keeps_aa_and_updates(self):
        win = self._win(new("letter"))
        before = theme.name()
        win.toggle_theme()
        self.assertNotEqual(theme.name(), before)
        for pal in (theme.DARK, theme.LIGHT):
            for fg, bg in theme.text_pairs(pal):
                self.assertGreaterEqual(theme.contrast(fg, bg), 4.5)
        win.toggle_theme()
        win.close()

    def test_letter_to_slides(self):
        win = self._win(templates.make("letter", "report"))
        n = win.dock.make_slides()
        self.assertGreaterEqual(n, 3)
        self.assertEqual(win.session.doc.kind, "deck")
        self.assertEqual(len(win.session.doc.prs.slides), n)
        win.close()

    def test_slide_paint_and_thumbnail(self):
        from matryoshka_office import slidepaint
        s = templates.make("deck", "pitch")
        s.doc.add_table(1, 2, 2, [["а", "б"], ["в", "г"]])
        pm = slidepaint.thumbnail(s.doc, 1, 160)
        self.assertFalse(pm.isNull())
        img = pm.toImage()
        colors = {img.pixel(x, y) for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}
        self.assertGreater(len(colors), 3)

    def test_icons_render(self):
        from matryoshka_office import icons
        for key in icons.SHAPES:
            self.assertFalse(icons.pixmap(key, 24, theme.current()).isNull(), key)

    def test_check_button_runs_in_thread(self):
        from PyQt6.QtWidgets import QApplication
        old_chat, old_probe = ai.chat, ai.probe
        ai.chat, ai.probe = (lambda m, p, timeout=20, cancel=None, **_kw: "готов"), (lambda prov, timeout=3: None)
        try:
            win = self._win(new("letter"))
            win.dock.check()
            end = time.time() + 5
            while not win.dock.check_btn.isEnabled() and time.time() < end:
                QApplication.processEvents()
                time.sleep(0.02)
        finally:
            ai.chat, ai.probe = old_chat, old_probe
        self.assertIn("✓", win.dock.log.toPlainText())
        self.assertIn("доступен", win.dock.state.text())
        win.close()

    def test_web_chat_opens_without_xdg(self):
        from PyQt6.QtGui import QDesktopServices
        opened = []
        old = QDesktopServices.openUrl
        QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url.toString()) or True)
        try:
            win = self._win(new("letter"))
            win.dock.open_site(ai.SITES[0]["id"])
        finally:
            QDesktopServices.openUrl = old
        self.assertTrue(opened and opened[0].startswith("http"))
        win.close()
