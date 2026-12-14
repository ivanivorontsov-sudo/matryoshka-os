# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Каретка на масштабе экрана, клик по ячейке и разбор ответа нейросети в письмо, таблицу и слайды."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from matryoshka_office import compose, render, wedit
from matryoshka_office.book import Book
from matryoshka_office.deck import Deck
from matryoshka_office.letter import Letter
from matryoshka_office.session import Session
from matryoshka_office.ui import MainWindow

APP = QApplication.instance() or QApplication([])

GLUED = """# План на неделю
Что сделать в первую очередь

## Понедельник
- Купить хлеб
- Позвонить поставщику

## Смета
| Товар | Сумма |
| --- | --- |
| Хлеб | 80 |
| Молоко | 120 |
"""


def _ink_box(img):
    minx = miny = 10 ** 9
    maxx = maxy = -1
    step = 1
    for y in range(0, img.height(), step):
        for x in range(0, img.width(), step):
            color = img.pixelColor(x, y)
            if color.red() < 240 or color.green() < 240 or color.blue() < 240:
                minx = min(minx, x)
                miny = min(miny, y)
                maxx = max(maxx, x)
                maxy = max(maxy, y)
    return minx, miny, maxx, maxy


class ScreenScale(unittest.TestCase):
    def test_glyphs_stay_on_their_advances_at_hidpi(self):
        doc = Letter.new()
        doc.set_paragraph_text(0, "Привет мир")
        from matryoshka_office import layout as L
        engine = L.Engine(doc)
        page = engine.run()[0]
        line = next(it for it in page.items if isinstance(it, L.Line))
        frags = [f for f in line.frags if f.kind == "text"]
        zoom, dpr = 1.25, 2.0
        img = render.page_image(page, zoom, render.Options(markup=False), engine, dpr)
        minx, miny, maxx, maxy = _ink_box(img)
        scale = zoom * dpr
        expect_x0 = line.x * scale
        expect_x1 = (line.x + sum(f.w for f in frags)) * scale
        expect_y0 = line.y * scale
        expect_y1 = (line.y + line.h) * scale
        self.assertAlmostEqual(minx, expect_x0, delta=scale * 3)
        self.assertAlmostEqual(maxx, expect_x1, delta=scale * 4)
        self.assertGreaterEqual(miny, expect_y0 - scale * 2)
        self.assertLessEqual(maxy, expect_y1 + scale * 2)
        logical_end = maxx / dpr
        caret_end = (line.x + sum(f.w for f in frags)) * zoom
        self.assertAlmostEqual(logical_end, caret_end, delta=6)

    def test_caret_stays_at_the_end_of_the_typed_word(self):
        doc = Letter.new()
        doc.set_paragraph_text(0, "")
        win = MainWindow(Session(doc))
        canvas = win.view.canvas
        para = doc.paragraphs()[0]
        canvas.caret = (para, "word/document.xml", 0)
        for ch in "Мир":
            canvas.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, 0, Qt.KeyboardModifier.NoModifier, ch))
        self.assertEqual(wedit.para_text(doc.paragraphs()[0]), "Мир")
        k, x, y, h = canvas.caret_rect()
        line = canvas.find_line(doc.paragraphs()[0], 3)[1]
        self.assertEqual(y, line.y)
        self.assertAlmostEqual(x, canvas.x_of(line, 3), delta=0.5)
        self.assertGreater(x, line.x + 8)
        win.close()

    def test_click_lands_in_the_cell_under_the_pointer(self):
        doc = Letter.new()
        doc.insert_table(0, 2, 3, [["А", "Б", "В"], ["1", "2", "3"]])
        win = MainWindow(Session(doc))
        canvas = win.view.canvas
        from matryoshka_office import layout as L
        cells = []
        for it in canvas.pages[0].items:
            if isinstance(it, L.Line) and getattr(it, "cell", None) and it.cell[1] == 0:
                cells.append(it)
        self.assertGreaterEqual(len(cells), 3)
        rect = canvas.rects[0]
        for line in cells[:3]:
            pos = QPointF(rect.left() + (line.x + 6) * canvas.zoom, rect.top() + (line.y + line.h * 0.5) * canvas.zoom)
            hit = canvas.hit(pos)
            self.assertIsNotNone(hit)
            self.assertIs(hit[0], line.para)
        win.close()


class ComposedDocuments(unittest.TestCase):
    def test_letter_headings_are_separate_paragraphs(self):
        doc = Letter.new()
        n = compose.write_letter(doc, GLUED, replace=True)
        self.assertGreaterEqual(n, 6)
        styles = []
        texts = []
        for i, p in enumerate(doc.paragraphs()):
            texts.append(wedit.para_text(p))
            ppr = p.find(wedit.w("pPr"))
            sid = ""
            if ppr is not None and ppr.find(wedit.w("pStyle")) is not None:
                sid = ppr.find(wedit.w("pStyle")).get(wedit.w("val")) or ""
            styles.append(sid)
            self.assertNotIn("\n", wedit.para_text(p))
        self.assertIn("Heading1", styles)
        self.assertIn("Heading2", styles)
        self.assertIn("План на неделю", texts)
        self.assertIn("Понедельник", texts)
        self.assertIn("Купить хлеб", texts)
        self.assertTrue(doc.tables())
        grid, _merges = doc.table_matrix(0)
        self.assertEqual(grid[0][:2], ["Товар", "Сумма"])
        self.assertEqual(grid[1][0], "Хлеб")
        again = Letter.from_bytes(doc.save_bytes())
        self.assertGreater(len(again.paragraphs()), 4)
        self.assertNotIn("План на неделюПонедельник", "\n".join(again.paragraph_text(i) for i in range(len(again.paragraphs()))))

    def test_pollinations_blob_applied_as_actions_does_not_glue(self):
        import json
        s = Session(Letter.new())
        reply = json.dumps({"say": "Готово", "actions": [
            {"tool": "set_paragraph_text", "args": {"index": 0, "text": "# Отчёт\nКратко о деле.\n\n## Итог\n- Первый пункт\n- Второй пункт"}},
        ]}, ensure_ascii=False)
        s.apply_reply(reply)
        texts = [s.doc.paragraph_text(i) for i in range(len(s.doc.paragraphs()))]
        self.assertEqual(texts, ["Отчёт", "Кратко о деле.", "Итог", "Первый пункт", "Второй пункт"])
        self.assertTrue(all("\n" not in t for t in texts))

    def test_deck_is_real_slides_not_one_blob(self):
        deck = Deck.new()
        n = compose.write_deck(deck, GLUED, replace=True)
        self.assertGreaterEqual(n, 3)
        titles = [s.shapes.title.text if s.shapes.title is not None else "" for s in deck.prs.slides]
        self.assertIn("План на неделю", titles)
        self.assertIn("Понедельник", titles)
        body = []
        for slide in deck.prs.slides:
            for shape in slide.placeholders:
                if shape.has_text_frame and (slide.shapes.title is None or shape.shape_id != slide.shapes.title.shape_id):
                    body.append(shape.text_frame.text)
        joined = "\n".join(body)
        self.assertIn("Купить хлеб", joined)
        self.assertIn("Позвонить поставщику", joined)
        self.assertGreater(len(deck.prs.slides[1].placeholders[1].text_frame.paragraphs), 1)
        tables = [shape for slide in deck.prs.slides for shape in slide.shapes if getattr(shape, "has_table", False)]
        self.assertTrue(tables)
        self.assertEqual(tables[0].table.cell(0, 0).text, "Товар")
        Deck.from_bytes(deck.save_bytes())

    def test_sheet_is_a_table_with_header(self):
        book = Book.new()
        n = compose.write_book(book, GLUED, replace=True)
        self.assertGreaterEqual(n, 3)
        ws = book.sheet()
        self.assertEqual(ws["A1"].value, "Товар")
        self.assertEqual(ws["B1"].value, "Сумма")
        self.assertEqual(ws["A2"].value, "Хлеб")
        self.assertTrue(ws["A1"].font.bold)
        self.assertTrue(str(ws["A1"].font.color.rgb).upper().endswith("FFFFFF"))
        self.assertEqual(ws.freeze_panes, "A2")
        self.assertIsNotNone(ws.auto_filter.ref)
        self.assertGreater(ws.column_dimensions["A"].width, 8)
        again = Book.from_bytes(book.save_bytes())
        self.assertEqual(again.sheet()["B3"].value, 120)


if __name__ == "__main__":
    unittest.main()
