# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Автосохранение: режимы, атомарная запись, черновик нового документа, настройки."""

import json
import os
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = tempfile.mkdtemp(prefix="office-autosave-")
os.environ["MATRYOSHKA_AUTOSAVE_FILE"] = os.path.join(ROOT, "autosave.json")
os.environ["MATRYOSHKA_AUTOSAVE_DRAFT_DIR"] = os.path.join(ROOT, "drafts")
os.environ["MATRYOSHKA_RECOVER_DIR"] = os.path.join(ROOT, "recover")
os.environ.setdefault("MATRYOSHKA_RECENT_FILE", os.path.join(ROOT, "recent.json"))
os.environ["MATRYOSHKA_AUTOSAVE_DEBOUNCE_MS"] = "80"

from PyQt6.QtWidgets import QApplication, QLabel, QRadioButton

from matryoshka_office import autosave, mobileapi, recover
from matryoshka_office.__init__ import __version__
from matryoshka_office.session import Session, new, open_path
from matryoshka_office.ui import AutosaveDialog, MainWindow

APP = QApplication.instance() or QApplication([])


def _letter_text(path):
    from matryoshka_office.letter import Letter
    with open(path, "rb") as fh:
        return Letter.from_bytes(fh.read()).paragraph_text(0)


class SettingsTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(__version__, "1.3.4")

    def test_defaults_and_persist(self):
        if os.path.exists(autosave.settings_path()):
            os.remove(autosave.settings_path())
        got = autosave.load()
        self.assertEqual(got["mode"], "change")
        self.assertEqual(got["interval"], 30)
        saved = autosave.save_settings({"mode": "interval", "interval": 12})
        self.assertEqual(saved, {"mode": "interval", "interval": 12})
        again = autosave.load()
        self.assertEqual(again["mode"], "interval")
        self.assertEqual(again["interval"], 12)
        autosave.save_settings({"mode": "off", "interval": 2})
        self.assertEqual(autosave.load()["interval"], 5)
        autosave.save_settings({"mode": "nope", "interval": 99999})
        self.assertEqual(autosave.load()["mode"], "change")
        self.assertEqual(autosave.load()["interval"], 3600)


class AtomicSaveTests(unittest.TestCase):
    def test_failed_write_keeps_original(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "письмо.docx")
        sess = new("letter")
        sess.doc.set_paragraph_text(0, "исходный текст")
        sess.save(path)
        before = open(path, "rb").read()
        sess.doc.set_paragraph_text(0, "новый текст")
        os.chmod(folder, 0o555)
        try:
            with self.assertRaises(OSError):
                sess.save(keep_live=True)
            self.assertEqual(open(path, "rb").read(), before)
            self.assertEqual(_letter_text(path), "исходный текст")
        finally:
            os.chmod(folder, 0o755)

    def test_atomic_replace_writes_full_file(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "книга.xlsx")
        sess = new("book")
        sess.doc.set_cell("A1", "раз")
        sess.save(path)
        sess.doc.set_cell("A1", "два")
        autosave.persist(sess, keep_live=True)
        opened = open_path(path)
        self.assertEqual(opened.doc.sheet().cell(1, 1).value, "два")
        self.assertFalse(recover.is_dirty(sess))


class ModeTests(unittest.TestCase):
    def _saved(self, kind, change):
        folder = tempfile.mkdtemp()
        ext = {"letter": ".docx", "book": ".xlsx", "deck": ".pptx"}[kind]
        path = os.path.join(folder, "файл" + ext)
        sess = new(kind)
        sess.save(path)
        change(sess)
        return sess, path

    def test_off_does_not_write(self):
        sess, path = self._saved("letter", lambda s: s.doc.set_paragraph_text(0, "правка"))
        before = open(path, "rb").read()
        autosave.save_settings({"mode": "off", "interval": 30})
        result = autosave.run(sess)
        self.assertEqual(result["state"], "off")
        self.assertEqual(open(path, "rb").read(), before)
        self.assertTrue(recover.is_dirty(sess))

    def test_change_and_interval_write_letter_book_deck(self):
        autosave.save_settings({"mode": "change", "interval": 30})
        sess, path = self._saved("letter", lambda s: s.doc.set_paragraph_text(0, "письмо авто"))
        para = sess.doc.paragraphs()[0]
        undo_len = len(sess.undo_stack)
        sess.snapshot()
        result = autosave.run(sess)
        self.assertEqual(result["state"], "saved")
        self.assertEqual(_letter_text(path), "письмо авто")
        self.assertIs(sess.doc.paragraphs()[0], para)
        self.assertGreaterEqual(len(sess.undo_stack), undo_len)
        autosave.save_settings({"mode": "interval", "interval": 8})
        sess, path = self._saved("book", lambda s: s.doc.set_cell("B2", "таблица авто"))
        result = autosave.run(sess)
        self.assertEqual(result["state"], "saved")
        self.assertEqual(open_path(path).doc.sheet().cell(2, 2).value, "таблица авто")
        sess, path = self._saved("deck", lambda s: s.doc.add_slide("заголовок и текст", "слайд авто", "текст"))
        result = autosave.run(sess)
        self.assertEqual(result["state"], "saved")
        opened = open_path(path)
        titles = [slide.shapes.title.text if slide.shapes.title is not None else "" for slide in opened.doc.prs.slides]
        self.assertTrue(any("слайд авто" in (t or "") for t in titles))

    def test_new_document_writes_draft_without_path(self):
        autosave.save_settings({"mode": "change", "interval": 30})
        sess = new("letter")
        sess.doc.set_paragraph_text(0, "черновик письма")
        self.assertIsNone(sess.path)
        result = autosave.run(sess)
        self.assertEqual(result["state"], "draft")
        self.assertTrue(result["draft"])
        self.assertTrue(os.path.isfile(result["path"]))
        self.assertIsNone(sess.path)
        self.assertEqual(_letter_text(result["path"]), "черновик письма")
        book = new("book")
        book.doc.set_cell("A1", "черновик книги")
        draft = autosave.run(book)
        self.assertEqual(draft["state"], "draft")
        self.assertEqual(open_path(draft["path"]).doc.sheet().cell(1, 1).value, "черновик книги")
        deck = new("deck")
        deck.doc.add_slide("заголовок и текст", "черновик слайда", "")
        draft = autosave.run(deck)
        self.assertEqual(draft["state"], "draft")
        self.assertTrue(os.path.isfile(draft["path"]))


class WindowTests(unittest.TestCase):
    def _window(self, session):
        win = MainWindow(session)
        win.show()
        APP.processEvents()
        return win

    def test_settings_dialog_and_status(self):
        autosave.save_settings({"mode": "change", "interval": 30})
        win = self._window(new("letter"))
        try:
            labels = [w.text() for w in win.findChildren(QLabel)]
            self.assertTrue(any("Автосохранение" in (win.status_panel.save_state.text() or "") for _ in [0]))
            dlg = AutosaveDialog(win, win._autosave_settings)
            radios = [r.text() for r in dlg.findChildren(QRadioButton)]
            self.assertIn("При изменении документа", radios)
            self.assertIn("Каждые", radios)
            self.assertIn("Выключено", radios)
            dlg.interval.setChecked(True)
            dlg.seconds.setValue(15)
            self.assertEqual(dlg.values(), {"mode": "interval", "interval": 15})
            win._apply_autosave_settings(dlg.values())
            self.assertEqual(autosave.load()["mode"], "interval")
            self.assertEqual(autosave.load()["interval"], 15)
            self.assertIn("15", win.status_panel.save_state.text())
            names = []
            for act in win.menuBar().actions():
                menu = act.menu()
                if menu is None:
                    continue
                names.extend(a.text() for a in menu.actions())
            self.assertIn("Автосохранение…", names)
            win.show_start()
            APP.processEvents()
            self.assertIn("autosave", win.start.nav_buttons)
        finally:
            win.close()
            win.deleteLater()
            APP.processEvents()

    def test_change_mode_saves_after_pause_and_keeps_undo(self):
        autosave.save_settings({"mode": "change", "interval": 30})
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "пауза.docx")
        sess = new("letter")
        sess.save(path)
        win = self._window(sess)
        try:
            canvas = win.view.canvas
            para = sess.doc.paragraphs()[0]
            caret_before = canvas.caret
            sess.snapshot()
            sess.doc.set_paragraph_text(0, "после паузы")
            win.note_edit()
            deadline = time.time() + 2
            while time.time() < deadline:
                APP.processEvents()
                time.sleep(0.05)
                if _letter_text(path) == "после паузы":
                    break
            self.assertEqual(_letter_text(path), "после паузы")
            self.assertIs(sess.doc.paragraphs()[0], para)
            self.assertEqual(canvas.caret, caret_before)
            self.assertTrue(sess.undo_stack)
            self.assertIn("Сохранено", win.status_panel.save_state.text())
        finally:
            win.close()
            win.deleteLater()
            APP.processEvents()

    def test_off_mode_in_window_does_not_save(self):
        autosave.save_settings({"mode": "off", "interval": 30})
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "выкл.docx")
        sess = new("letter")
        sess.doc.set_paragraph_text(0, "начало")
        sess.save(path)
        win = self._window(open_path(path))
        try:
            win.session.doc.set_paragraph_text(0, "не писать")
            win.note_edit()
            win._run_autosave()
            APP.processEvents()
            self.assertEqual(_letter_text(path), "начало")
        finally:
            win.close()
            win.deleteLater()
            APP.processEvents()

    def test_new_window_document_does_not_need_save_as(self):
        autosave.save_settings({"mode": "change", "interval": 30})
        win = self._window(new("letter"))
        try:
            win.session.doc.set_paragraph_text(0, "без файла")
            win.note_edit()
            win._run_autosave()
            APP.processEvents()
            self.assertIsNone(win.session.path)
            drafts = os.listdir(autosave.draft_dir())
            self.assertTrue(drafts)
            self.assertIn("Черновик", win.status_panel.save_state.text())
        finally:
            win.close()
            win.deleteLater()
            APP.processEvents()


class MobileAutosaveTests(unittest.TestCase):
    def call(self, method, **args):
        return json.loads(mobileapi.dispatch(method, json.dumps(args, ensure_ascii=False)))

    def test_mobile_modes_and_draft(self):
        autosave.save_settings({"mode": "change", "interval": 20})
        loaded = self.call("autosave_settings")
        self.assertTrue(loaded["ok"], loaded)
        self.assertEqual(loaded["data"]["mode"], "change")
        changed = self.call("set_autosave_settings", mode="interval", interval=9)
        self.assertEqual(changed["data"]["interval"], 9)
        self.call("new_doc", kind="letter")
        self.call("set_paragraph", index=0, text="телефон черновик")
        draft = self.call("autosave")
        self.assertTrue(draft["ok"], draft)
        self.assertEqual(draft["data"]["state"], "draft")
        self.assertTrue(os.path.isfile(draft["data"]["path"]))
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "тел.docx")
        raw = mobileapi._bytes()
        with open(path, "wb") as fh:
            fh.write(raw)
        self.call("open_file", path=path)
        self.call("set_paragraph", index=0, text="телефон файл")
        saved = self.call("autosave")
        self.assertEqual(saved["data"]["state"], "saved")
        self.assertEqual(_letter_text(path), "телефон файл")
        self.call("set_autosave_settings", mode="off", interval=9)
        self.call("set_paragraph", index=0, text="не должно записаться")
        off = self.call("autosave")
        self.assertEqual(off["data"]["state"], "off")
        self.assertEqual(_letter_text(path), "телефон файл")
        self.call("new_doc", kind="book")
        self.call("set_cell", addr="A1", value="77")
        self.call("set_autosave_settings", mode="change", interval=9)
        book = self.call("autosave")
        self.assertEqual(book["data"]["state"], "draft")
        self.call("new_doc", kind="deck")
        self.call("set_slide", index=0, title="Телефон", body="слайд")
        deck = self.call("autosave")
        self.assertEqual(deck["data"]["state"], "draft")



class IconAndAssocTests(unittest.TestCase):
    def test_app_and_window_icon(self):
        from matryoshka_office import icons
        path = icons.app_icon_path()
        self.assertIsNotNone(path)
        self.assertTrue(os.path.isfile(path))
        ic = icons.app_icon()
        self.assertFalse(ic.isNull())
        win = MainWindow(new("letter"))
        try:
            self.assertFalse(win.windowIcon().isNull())
        finally:
            win.close()
            win.deleteLater()
            APP.processEvents()

    def test_nsis_registered_apps_and_open_with(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        nsi = open(os.path.join(root, "windows", "installer.nsi"), encoding="utf-8").read()
        self.assertIn("Software\\RegisteredApplications", nsi)
        self.assertIn("Software\\Matryoshka\\Office\\Capabilities", nsi)
        self.assertIn("FileAssociations", nsi)
        self.assertIn("OpenWithProgids", nsi)
        self.assertIn("matryoshka-pismo.exe", nsi)
        self.assertIn("matryoshka-tablitsy.exe", nsi)
        self.assertIn("matryoshka-prezentacii.exe", nsi)
        self.assertNotIn('WriteRegStr SHCTX "Software\\Classes\\.docx" ""', nsi)
        self.assertNotIn('WriteRegStr SHCTX "Software\\Classes\\.xlsx" ""', nsi)
        self.assertNotIn('WriteRegStr SHCTX "Software\\Classes\\.pptx" ""', nsi)

    def test_autosave_preserves_symlink_and_respects_readonly(self):
        folder = tempfile.mkdtemp()
        real = os.path.join(folder, "real.docx")
        link = os.path.join(folder, "link.docx")
        sess = new("letter")
        sess.doc.set_paragraph_text(0, "до")
        sess.save(real)
        os.symlink(real, link)
        sess2 = open_path(link)
        sess2.doc.set_paragraph_text(0, "после")
        autosave.persist(sess2, keep_live=True)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(_letter_text(real), "после")
        os.chmod(real, 0o444)
        try:
            sess2.doc.set_paragraph_text(0, "запрет")
            with self.assertRaises(PermissionError):
                autosave.persist(sess2, keep_live=True)
        finally:
            os.chmod(real, 0o644)


if __name__ == "__main__":
    unittest.main()
