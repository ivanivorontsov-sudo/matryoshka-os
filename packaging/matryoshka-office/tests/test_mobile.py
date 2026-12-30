# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Телефонный редактор открывает письмо, таблицу и презентацию без PyQt."""

import json
import os
import sys
import tempfile
import unittest

from matryoshka_office import mobileapi


def call(method, **args):
    return json.loads(mobileapi.dispatch(method, json.dumps(args, ensure_ascii=False)))


class MobileEditor(unittest.TestCase):
    def test_python_side_does_not_load_qt(self):
        import subprocess
        env = dict(os.environ)
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        code = "import sys, json; from matryoshka_office import mobileapi; mobileapi.dispatch('new_doc', json.dumps({'kind':'letter'})); mobileapi.dispatch('new_doc', json.dumps({'kind':'deck'})); assert 'PyQt6' not in sys.modules"
        proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_letter_opens_and_keeps_paragraphs(self):
        res = call("new_doc", kind="letter")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["data"]["kind"], "letter")
        self.assertTrue(res["data"]["paragraphs"])
        res = call("set_paragraph", index=0, text="Привет, телефон")
        self.assertEqual(res["data"]["paragraphs"][0]["text"], "Привет, телефон")
        self.assertGreaterEqual(res["data"]["statistics"]["words"], 2)
        res = call("insert_paragraph", text="Вторая строка")
        texts = [p["text"] for p in res["data"]["paragraphs"]]
        self.assertIn("Вторая строка", texts)
        res = call("undo")
        self.assertNotIn("Вторая строка", [p["text"] for p in res["data"]["paragraphs"]])
        saved = call("write_temp", suffix="письмо.docx")
        self.assertTrue(saved["ok"], saved)
        self.assertTrue(os.path.isfile(saved["data"]["path"]))
        again = call("open_file", path=saved["data"]["path"])
        self.assertEqual(again["data"]["kind"], "letter")
        self.assertEqual(again["data"]["paragraphs"][0]["text"], "Привет, телефон")

    def test_book_and_deck_open(self):
        book = call("new_doc", kind="book")
        self.assertTrue(book["ok"], book)
        self.assertEqual(book["data"]["kind"], "book")
        self.assertTrue(book["data"]["grid"]["grid"])
        cell = book["data"]["grid"]["grid"][0][0]
        edited = call("set_cell", addr=cell["addr"], value="120", sheet=book["data"]["grid"]["sheet"])
        self.assertEqual(str(edited["data"]["grid"]["grid"][0][0]["display"]), "120")
        deck = call("new_doc", kind="deck")
        self.assertTrue(deck["ok"], deck)
        self.assertEqual(deck["data"]["kind"], "deck")
        self.assertGreaterEqual(len(deck["data"]["slides"]), 1)
        titled = call("set_slide", index=0, title="Доклад", body="Первый тезис")
        shapes = titled["data"]["slides"][0]["shapes"]
        joined = "\n".join(s["text"] for s in shapes)
        self.assertIn("Доклад", joined)
        self.assertIn("Первый тезис", joined)
        path = os.path.join(tempfile.mkdtemp(), "слайды.pptx")
        raw = mobileapi._bytes()
        with open(path, "wb") as fh:
            fh.write(raw)
        opened = call("open_file", path=path)
        self.assertEqual(opened["data"]["kind"], "deck")
        self.assertIn("Доклад", opened["data"]["slides"][0]["shapes"][0]["text"])


if __name__ == "__main__":
    unittest.main()
