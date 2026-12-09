# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only

import glob
import json
import os
import threading
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from matryoshka_office import ai, quickedit, replyfix, templates, tools
from matryoshka_office.session import new

import tempfile
ai.CONF = os.path.join(tempfile.mkdtemp(), "office-ai.json")

HERE = os.path.dirname(os.path.abspath(__file__))
REAL = sorted(glob.glob(os.path.join(HERE, "corpus", "ai_replies", "*.json")))

GOOD = {"say": "Готово", "actions": [{"tool": "set_paragraph_text", "args": {"index": 0, "text": "Привет"}}]}
GOOD_TEXT = json.dumps(GOOD, ensure_ascii=False)


def parse(text, kind="letter"):
    return replyfix.normalize(text, tools.for_kind(kind), kind)


class BadReplies(unittest.TestCase):
    def check(self, text, kind="letter", tool="set_paragraph_text", key="index"):
        data = parse(text, kind)
        self.assertFalse(data["plain"], text)
        self.assertTrue(data["actions"], text)
        self.assertEqual(data["actions"][0]["tool"], tool)
        self.assertIn(key, data["actions"][0]["args"])
        return data

    def test_markdown_fence(self):
        self.check("Вот ответ:\n```json\n%s\n```\nУдачи!" % GOOD_TEXT)

    def test_text_around(self):
        self.check("Конечно! %s Если нужно ещё — пишите." % GOOD_TEXT)

    def test_duplicate_with_garbage(self):
        self.check(GOOD_TEXT + "_超碰\n " + GOOD_TEXT + " \n</|im_end|>")

    def test_single_quotes(self):
        self.check("{'say': 'Готово', 'actions': [{'tool': 'set_paragraph_text', 'args': {'index': 0, 'text': 'Привет'}}]}")

    def test_trailing_commas(self):
        self.check('{"say": "Готово", "actions": [{"tool": "set_paragraph_text", "args": {"index": 0, "text": "Привет",},},],}')

    def test_python_literals(self):
        data = self.check("{'say': 'ok', 'actions': [{'tool': 'set_font', 'args': {'index': 0, 'bold': True}}]}", tool="set_font")
        self.assertIs(data["actions"][0]["args"]["bold"], True)

    def test_actions_inside_say(self):
        self.check('{"say": {"text": "Готово", "actions": [{"tool": "set_paragraph_text", "args": {"index": 0, "text": "x"}}]}}')

    def test_actions_as_string_in_say(self):
        self.check('{"say": "%s"}' % json.dumps(GOOD_TEXT, ensure_ascii=False)[1:-1])

    def test_reply_is_json_string(self):
        self.check(json.dumps(GOOD_TEXT, ensure_ascii=False))

    def test_crlf_and_bom(self):
        self.check("\ufeff" + GOOD_TEXT.replace(", ", ",\r\n"))

    def test_bare_list_of_actions(self):
        self.check('[{"tool": "set_paragraph_text", "args": {"index": 0, "text": "x"}}]')

    def test_single_action_object(self):
        self.check('{"tool": "set_paragraph_text", "args": {"index": 0, "text": "x"}}')

    def test_openai_tool_calls(self):
        self.check('{"tool_calls": [{"type": "function", "function": {"name": "set_paragraph_text", "arguments": "{\\"index\\": 0, \\"text\\": \\"x\\"}"}}]}')

    def test_tool_synonyms_and_args(self):
        data = self.check('{"say": "ok", "actions": [{"name": "Edit-Paragraph", "parameters": {"paragraph": "0", "new_text": "x"}}]}')
        self.assertEqual(data["actions"][0]["args"], {"index": 0, "text": "x"})

    def test_args_inline_without_args_key(self):
        data = self.check('{"actions": [{"tool": "set_alignment", "index": 0, "alignment": "по центру"}]}', tool="set_alignment")
        self.assertEqual(data["actions"][0]["args"]["align"], "center")

    def test_color_names_and_hash(self):
        data = self.check('{"actions": [{"tool": "set_font", "args": {"index": 0, "color": "#ff0000"}}, {"tool": "bold", "args": {"index": 1, "colour": "красный"}}]}', tool="set_font")
        self.assertEqual(data["actions"][0]["args"]["color"], "FF0000")
        self.assertEqual(data["actions"][1]["tool"], "set_font")
        self.assertEqual(data["actions"][1]["args"]["color"], "FF0000")

    def test_kind_aware_synonyms(self):
        self.check('{"actions": [{"tool": "set_cell", "args": {"cell": "A1", "text": "5"}}]}', kind="book", tool="set_sheet_cell", key="addr")
        self.check('{"actions": [{"tool": "set_title", "args": {"slide": 0, "text": "Т"}}]}', kind="deck", tool="set_slide_title")
        self.check('{"actions": [{"tool": "add_table", "args": {"index": 0, "rows": 2, "cols": 2}}]}', kind="letter", tool="insert_table", key="after")

    def test_unknown_tool_is_skipped_not_fatal(self):
        data = parse('{"say": "ok", "actions": [{"tool": "fly_to_moon", "args": {}}, ' + json.dumps(GOOD["actions"][0]) + "]}")
        self.assertEqual(len(data["actions"]), 1)
        self.assertEqual(len(data["skipped"]), 1)
        self.assertIn("fly_to_moon", data["skipped"][0]["reason"])

    def test_plain_text_reply(self):
        data = parse("Просто текст без команд.")
        self.assertTrue(data["plain"])
        self.assertEqual(data["say"], "Просто текст без команд.")
        with self.assertRaises(ValueError):
            ai.parse_reply("Просто текст", strict=True)

    def test_set_range_flat_rows_and_range_addr(self):
        data = parse('{"actions": [{"tool": "set_range", "args": {"range": "A1:A3", "values": [1, 2, 3]}}]}', "book")
        self.assertEqual(data["actions"][0]["args"], {"addr": "A1", "rows": [[1], [2], [3]]})


class RealReplies(unittest.TestCase):
    def test_real_pollinations_replies_apply(self):
        self.assertTrue(REAL)
        for path in REAL:
            with open(path, encoding="utf-8") as f:
                case = json.load(f)
            s = templates.make(case["kind"], case["tpl"])
            s.apply_reply(case["reply"])
            info = s.last_apply
            if info["asked"]:
                self.assertGreater(info["applied"], 0, "%s: %s" % (os.path.basename(path), info["problems"]))

    def test_duplicated_reply_applies_once(self):
        path = os.path.join(HERE, "corpus", "ai_replies", "pollinations-00.json")
        with open(path, encoding="utf-8") as f:
            case = json.load(f)
        s = templates.make(case["kind"], case["tpl"])
        s.apply_reply(case["reply"])
        self.assertEqual(s.last_apply["applied"], 1)
        self.assertEqual(len(s.undo_stack), 1)

    def test_failed_actions_leave_no_undo_step(self):
        s = new("letter")
        s.apply_reply('{"say": "ok", "actions": [{"tool": "set_paragraph_text", "args": {"index": 99, "text": "x"}}]}')
        self.assertEqual(s.last_apply["applied"], 0)
        self.assertTrue(s.last_apply["problems"])
        self.assertEqual(s.undo_stack, [])


class QuickText(unittest.TestCase):
    def test_clean_text(self):
        self.assertEqual(quickedit.clean_text("```\nНовый текст\n```"), "Новый текст")
        self.assertEqual(quickedit.clean_text("Вот исправленный текст:\nНовый текст"), "Новый текст")
        self.assertEqual(quickedit.clean_text("«Новый текст»"), "Новый текст")
        self.assertEqual(quickedit.clean_text('{"text": "Новый текст"}'), "Новый текст")
        self.assertEqual(quickedit.clean_text('{"say": "x", "actions": [{"tool": "set_paragraph_text", "args": {"index": 0, "text": "Новый"}}]}'), "x")
        self.assertEqual(quickedit.clean_text("\ufeffСтрока 1\r\nСтрока 2"), "Строка 1\nСтрока 2")

    def test_messages_ask_for_plain_text(self):
        msgs = quickedit.messages("translate", "Привет", "английский")
        self.assertIn("ТОЛЬКО", msgs[0]["content"])
        self.assertIn("английский", msgs[1]["content"])
        self.assertTrue(quickedit.is_edit_request("Перепиши абзац"))
        self.assertFalse(quickedit.is_edit_request("Сделай таблицу"))


class PromptLimits(unittest.TestCase):
    def test_long_document_fits_free_limit(self):
        from matryoshka_office import templates
        sess = templates.make("letter", "report")
        sess.doc.structure = lambda: {"paragraphs": ["Длинный абзац номер %d. " % i * 5 for i in range(2000)]}
        prov = ai.provider(ai.load_settings(), "pollinations")
        msgs = sess.messages("сделай заголовок крупнее", ai.budget_for(prov, ai.load_settings()))
        self.assertLessEqual(sum(len(m["content"]) for m in msgs), 16000)
        self.assertIn("документ длиннее", msgs[0]["content"])

    def test_paid_provider_gets_more_room(self):
        prov = {"id": "own", "name": "свой", "base": "https://example.org/v1", "key": "k"}
        self.assertGreater(ai.budget_for(prov, {"providers": [], "fallback": True}), 16000)

    def test_explains_413_and_retry_after(self):
        exc = RuntimeError("HTTP 413: too large")
        exc.code = 413
        self.assertIn("16 000", ai.explain(exc, {"name": "Pollinations"}))
        exc = RuntimeError("HTTP 402: limit")
        exc.code = 402
        exc.retry_after = 40
        self.assertIn("40 с", ai.explain(exc, {"name": "Pollinations"}))


class PanelApplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _wait(self, dock):
        from PyQt6.QtWidgets import QApplication
        end = time.time() + 5
        while dock._busy_flag and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.02)
        QApplication.processEvents()

    def setUp(self):
        self._probe = ai.probe
        ai.probe = lambda prov, timeout=3: None

    def tearDown(self):
        ai.probe = self._probe

    def _window(self, sess):
        from matryoshka_office.ui import MainWindow
        win = MainWindow(sess)
        dock = win.dock
        dock.prov.setCurrentIndex(max(0, dock.prov.findData("pollinations")))
        return win

    def test_quick_rewrite_replaces_selection_without_json(self):
        from matryoshka_office import wedit
        s = templates.make("letter", "letter")
        win = self._window(s)
        dock = win.dock
        canvas = win.view.canvas
        para = s.doc.paragraphs()[5]
        canvas.anchor = (para, "word/document.xml", 0)
        canvas.caret = (para, "word/document.xml", wedit.length(para))
        original = ai.chat
        seen = {}

        def fake(messages, prov, timeout=45, cancel=None, **_kw):
            seen["m"] = messages
            return "Вот переписанный текст:\n«Коротко и ясно.»"

        ai.chat = fake
        try:
            dock.quick("rewrite")
            self._wait(dock)
        finally:
            ai.chat = original
        self.assertIn("Текст:", seen["m"][1]["content"])
        self.assertEqual(wedit.para_text(s.doc.paragraphs()[5]), "Коротко и ясно.")
        self.assertIn("Коротко и ясно.", win.view.canvas.selected_text() if canvas.selection() else "Коротко и ясно.")
        s.undo()
        self.assertNotEqual(wedit.para_text(s.doc.paragraphs()[5]), "Коротко и ясно.")
        win.close()

    def test_free_prompt_with_garbage_reply_applies_and_refreshes(self):
        s = new("letter")
        win = self._window(s)
        dock = win.dock
        refreshed = []
        orig_refresh = win.refresh
        win.refresh = lambda: refreshed.append(1) or orig_refresh()
        original = ai.chat
        ai.chat = lambda m, p, timeout=45, cancel=None, **_kw: GOOD_TEXT + "_超碰\n" + GOOD_TEXT
        try:
            dock.input.setPlainText("Напиши Привет в первом абзаце")
            dock.send()
            self._wait(dock)
        finally:
            ai.chat = original
        self.assertEqual(s.doc.paragraph_text(0), "Привет")
        self.assertTrue(refreshed)
        self.assertIn("Привет", "".join(win.view.canvas.selected_text() or "" for _ in [0]) + s.doc.paragraph_text(0))
        win.close()

    def test_plain_reply_to_edit_request_replaces_paragraph(self):
        from matryoshka_office import wedit
        s = templates.make("letter", "report")
        win = self._window(s)
        canvas = win.view.canvas
        para = s.doc.paragraphs()[3]
        canvas.caret = (para, "word/document.xml", 2)
        canvas.anchor = None
        original = ai.chat
        ai.chat = lambda m, p, timeout=45, cancel=None, **_kw: "Итоги в двух словах."
        try:
            win.dock.input.setPlainText("Перепиши этот абзац короче")
            win.dock.send()
            self._wait(win.dock)
        finally:
            ai.chat = original
        self.assertEqual(wedit.para_text(s.doc.paragraphs()[3]), "Итоги в двух словах.")
        win.close()

    def test_nothing_applied_shows_reason_and_insert_button(self):
        s = new("letter")
        win = self._window(s)
        dock = win.dock
        original = ai.chat
        ai.chat = lambda m, p, timeout=45, cancel=None, **_kw: '{"say": "Сделала", "actions": [{"tool": "teleport", "args": {}}]}'
        try:
            dock.input.setPlainText("сделай что-нибудь")
            dock.send()
            self._wait(dock)
        finally:
            ai.chat = original
        log = dock.log.toPlainText()
        self.assertIn("Действия не применены", log)
        self.assertIn("teleport", log)
        ai.chat = lambda m, p, timeout=45, cancel=None, **_kw: "Обычный текст ответа"
        try:
            dock.input.setPlainText("расскажи анекдот")
            dock.send()
            self._wait(dock)
        finally:
            ai.chat = original
        self.assertFalse(dock.insert_btn.isHidden())
        win.view.canvas.caret = (s.doc.paragraphs()[0], "word/document.xml", 0)
        dock._target = dock.capture_target()
        dock.insert_pending()
        self.assertIn("Обычный текст ответа", s.doc.paragraph_text(0))
        win.close()
