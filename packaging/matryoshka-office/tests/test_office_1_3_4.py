import json
import os
import tempfile
import unittest

if not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QMainWindow

from matryoshka_office import __version__, ai, mobileapi, webchat
from matryoshka_office.assistant import AiDock
from matryoshka_office.book import Book
from matryoshka_office.deck import Deck
from matryoshka_office.letter import Letter
from matryoshka_office.session import Session

_APP = None


def _app():
    global _APP
    if QApplication.instance() is None:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    _APP = QApplication.instance() or QApplication(["matryoshka-office"])
    return _APP


class TestWebChatCore(unittest.TestCase):
    def test_version_and_sites(self):
        self.assertEqual(__version__, "1.3.6")
        ids = [s["id"] for s in webchat.SITES]
        self.assertIn("gemini", ids)
        self.assertEqual(ids[0], "gemini")
        gemini = webchat.site_by_id("gemini")
        self.assertEqual(gemini["url"], "https://gemini.google.com/app")
        joined = " ".join(s["name"] + " " + s["url"] for s in webchat.SITES).lower()
        for bad in ("microsoft", "copilot", "vpn", "proxy"):
            self.assertNotIn(bad, joined)
        self.assertEqual(ai.PROVIDERS[0]["id"], "webchat")
        ch = ai.chain(ai.load_settings(), ai.PROVIDERS[0])
        self.assertTrue(all(p.get("id") != "webchat" for p in ch))

    def test_build_prompt_all_kinds(self):
        for doc, marker in (
            (Letter.new(), "insert_paragraph"),
            (Book.new(), "set_sheet_cell"),
            (Deck.new(), "add_slide"),
        ):
            sess = Session(doc, None)
            prompt = webchat.build_prompt(sess, "Сделай заголовок", step=0, history=[])
            self.assertIn("Сделай заголовок", prompt)
            self.assertIn(marker, prompt)
            self.assertIn('"actions"', prompt)
            self.assertIn('"done"', prompt)

    def test_extract_and_parse_step(self):
        raw = 'Вот результат:\n```json\n{"say": "Готово", "done": false, "actions": [{"tool": "add_paragraph", "args": {"text": "Привет из Gemini"}}]}\n```'
        step = webchat.parse_step(raw, kind="letter")
        self.assertEqual(step["say"], "Готово")
        self.assertFalse(step["done"])
        self.assertEqual(len(step["actions"]), 1)
        self.assertEqual(step["actions"][0]["tool"], "insert_paragraph")
        self.assertEqual(step["actions"][0]["args"]["text"], "Привет из Gemini")

    def test_aidock_webchat_edits_letter_book_deck_and_undo(self):
        _app()
        refreshed = []
        edited = []

        class FakeHost(QMainWindow):
            def __init__(self, sess):
                super().__init__()
                self.session = sess
                self.ai_dock = None

            def refresh(self):
                refreshed.append(self.session.doc.kind)

            def note_edit(self):
                edited.append(self.session.doc.kind)

        cases = (
            (
                Letter.new(),
                '{"say": "Добавил абзац", "done": true, "actions": [{"tool": "insert_paragraph", "args": {"text": "Тест Письмо Gemini"}}]}',
                lambda d: any("Тест Письмо Gemini" in "".join(p.itertext()) for p in d.paragraphs()),
            ),
            (
                Book.new(),
                '{"say": "Заполнил ячейку", "done": true, "actions": [{"tool": "set_sheet_cell", "args": {"addr": "A1", "value": "Итого Gemini"}}]}',
                lambda d: d.sheet(None)["A1"].value == "Итого Gemini",
            ),
            (
                Deck.new(),
                '{"say": "Добавил слайд", "done": true, "actions": [{"tool": "add_slide", "args": {"title": "Слайд Gemini", "body": "Текст"}}]}',
                lambda d: any("Слайд Gemini" in getattr(sh, "text", "") for sl in d.prs.slides for sh in sl.shapes),
            ),
        )
        for doc, reply, check in cases:
            sess = Session(doc, None)
            host = FakeHost(sess)
            dock = AiDock(host)
            dock._web_active = True
            dock._web_task = "правка"
            dock._web_step = 0
            dock._web_history = []
            dock._on_webchat_reply(reply, "Google Gemini")
            self.assertTrue(check(doc))
            self.assertIn(doc.kind, refreshed)
            self.assertIn(doc.kind, edited)
            self.assertTrue(sess.undo())
            self.assertFalse(check(doc))

    def test_mobileapi_webchat_flow(self):
        res = json.loads(mobileapi.dispatch("ai_sites", "{}"))
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["sites"][0]["id"], "gemini")
        self.assertIn("window.__pp", res["data"]["capture_js"])

        mobileapi.dispatch("new_doc", json.dumps({"kind": "letter"}))
        pr = json.loads(mobileapi.dispatch("ai_prompt", json.dumps({"prompt": "Добавь приветствие"})))
        self.assertTrue(pr["ok"])
        self.assertIn("Добавь приветствие", pr["data"]["prompt"])

        reply = json.dumps({
            "say": "Добавил приветствие",
            "done": True,
            "actions": [{"tool": "insert_paragraph", "args": {"text": "Привет Android Gemini"}}],
        })
        ap = json.loads(mobileapi.dispatch("ai_apply", json.dumps({"reply": reply})))
        self.assertTrue(ap["ok"])
        self.assertEqual(ap["data"]["applied"], 1)
        self.assertTrue(ap["data"]["done"])
        texts = [p["text"] for p in ap["data"]["view"]["paragraphs"]]
        self.assertIn("Привет Android Gemini", texts)

        un = json.loads(mobileapi.dispatch("undo", "{}"))
        self.assertTrue(un["ok"])
        texts_after = [p["text"] for p in un["data"]["paragraphs"]]
        self.assertNotIn("Привет Android Gemini", texts_after)

    def test_webengine_available_and_window_created(self):
        if not webchat.webengine_available():
            self.skipTest("PyQt6-WebEngine не установлен")
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            self.skipTest("QtWebEngine требует дисплей")
        _app()
        with tempfile.TemporaryDirectory() as td:
            old = os.environ.get("XDG_DATA_HOME")
            os.environ["XDG_DATA_HOME"] = td
            try:
                win = webchat.create_window(site_id="gemini")
                self.assertIsNotNone(win)
                self.assertEqual(win._site_id, "gemini")
                self.assertEqual(win.site_box.currentData(), "gemini")
                win.close()
            finally:
                if old is None:
                    os.environ.pop("XDG_DATA_HOME", None)
                else:
                    os.environ["XDG_DATA_HOME"] = old



    def test_mobileapi_sync_letter_and_run_tool(self):
        mobileapi.dispatch("new_doc", json.dumps({"kind": "letter"}))
        sy = json.loads(mobileapi.dispatch("sync_letter", json.dumps({
            "paragraphs": [
                {"text": "Заголовок документа", "style": "Heading1"},
                {"text": "Основной текст на листе", "style": "Normal"},
            ]
        })))
        self.assertTrue(sy["ok"])
        self.assertEqual([p["text"] for p in sy["data"]["paragraphs"]], ["Заголовок документа", "Основной текст на листе"])
        rt = json.loads(mobileapi.dispatch("run_tool", json.dumps({"tool": "set_alignment", "args": {"index": 0, "align": "center"}})))
        self.assertTrue(rt["ok"])

        mobileapi.dispatch("new_doc", json.dumps({"kind": "book"}))
        bf = json.loads(mobileapi.dispatch("run_tool", json.dumps({"tool": "set_formula", "args": {"addr": "B1", "formula": "=1+2"}})))
        self.assertTrue(bf["ok"])

        mobileapi.dispatch("new_doc", json.dumps({"kind": "deck"}))
        dt = json.loads(mobileapi.dispatch("run_tool", json.dumps({"tool": "set_theme", "args": {"name": "матрёшка"}})))
        self.assertTrue(dt["ok"])


if __name__ == "__main__":
    unittest.main()
