# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
import io
import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from openpyxl.cell.rich_text import CellRichText

from matryoshka_office import binfmt, compat, paste, recover
from matryoshka_office.book import Book
from matryoshka_office.deck import Deck
from matryoshka_office.letter import Letter
from matryoshka_office.session import Session

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus")


def raw(name):
    with open(os.path.join(HERE, name), "rb") as f:
        return f.read()


def sales():
    B = Book.new()
    rows = [
        ("Регион", "Товар", "Дата", "Сумма", "Себестоимость"),
        ("Север", "Чай", date(2024, 1, 10), 100, 40),
        ("Юг", "Чай", date(2024, 2, 5), 50, 20),
        ("Север", "Кофе", date(2024, 4, 1), 300, 120),
        ("Юг", "Кофе", date(2024, 5, 20), 200, 90),
        ("Север", "Чай", date(2024, 7, 2), 25, 10),
    ]
    for r in rows:
        B.sheet().append(r)
    return B


def values(ws):
    return [list(r) for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)]


class PivotPlus(unittest.TestCase):
    def test_filter_eq(self):
        B = sales()
        B.pivot_table("A1:E6", "Товар", "Сумма", filters=("Регион", "eq", "Север"), dest="Ф")
        rows = values(B.wb["Ф"])
        self.assertEqual(rows[0][0], "Названия строк")
        data = {r[0]: r[1] for r in rows[1:]}
        self.assertEqual(data["Чай"], 125)
        self.assertEqual(data["Кофе"], 300)
        self.assertEqual(data["Общий итог"], 425)
        spec = B.pivots()[0]
        self.assertTrue(spec["filters"])

    def test_date_group_and_calc_and_refresh(self):
        B = sales()
        B.pivot_table("A1:E6", "Дата", "Маржа", group=("Дата", "quarter"),
                      calc={"Маржа": "Сумма-Себестоимость"}, dest="Г")
        data = {r[0]: r[1] for r in values(B.wb["Г"])[1:]}
        self.assertEqual(data["2024 К1"], 90)
        self.assertEqual(data["2024 К2"], 290)
        self.assertEqual(data["2024 К3"], 15)
        self.assertEqual(data["Общий итог"], 395)
        spec = B.pivots()[0]
        self.assertEqual(spec["group"]["by"], "quarter")
        self.assertEqual(spec["calc"][0]["name"], "Маржа")
        B.sheet("Лист1")["D2"] = 200
        B.dirty = True
        B = Book.from_bytes(B.save_bytes())
        self.assertIn("СводнаяТаблица", B.refresh_pivots())
        data = {r[0]: r[1] for r in values(B.wb["Г"])[1:]}
        self.assertEqual(data["2024 К1"], 190)

    def test_filter_in_and_month(self):
        B = sales()
        B.pivot_table("A1:E6", "Дата", "Сумма", filters={"Регион": ["Север"]}, group={"Дата": "month"}, dest="М")
        data = {r[0]: r[1] for r in values(B.wb["М"])[1:]}
        self.assertEqual(data["2024-01"], 100)
        self.assertEqual(data["2024-04"], 300)
        self.assertEqual(data["2024-07"], 25)
        self.assertNotIn("2024-02", data)


class LegacyFontsPictures(unittest.TestCase):
    def test_doc_font_table(self):
        names = binfmt.doc_fonts(raw("SampleDoc.doc"))
        joined = " ".join(names).lower()
        self.assertTrue(names, "таблица шрифтов пуста")
        self.assertTrue("calibri" in joined or "times" in joined or "arial" in joined or "cambria" in joined, names)
        L = binfmt.doc_to_letter(raw("SampleDoc.doc"))
        self.assertIn("I am a test document", L.find_text())
        import zipfile
        xml = zipfile.ZipFile(io.BytesIO(L.save_bytes())).read("word/document.xml")
        self.assertTrue(b"w:rFonts" in xml or b"w:sz" in xml or b"w:color" in xml)
        self.assertTrue(b"Arial Black" in xml or b"Calibri" in xml or b"Times New Roman" in xml)
        self.assertTrue(b"548DD4" in xml or b"w:color" in xml)

    def test_doc_pictures(self):
        pics = binfmt.doc_pictures(raw("two_images.doc"))
        self.assertGreaterEqual(len(pics), 2, "ожидал jpg и png из two_images.doc")
        kinds = {ext for ext, blob in pics}
        self.assertTrue("jpg" in kinds or "jpeg" in kinds, kinds)
        self.assertIn("png", kinds)
        for ext, blob in pics:
            if ext == "png":
                self.assertTrue(blob.startswith(b"\x89PNG"))
            else:
                self.assertTrue(blob.startswith(b"\xff\xd8"))
        L = binfmt.doc_to_letter(raw("two_images.doc"))
        self.assertGreaterEqual(len(L.images()), 2)

    def test_ppt_fonts_and_png(self):
        fonts = binfmt.ppt_fonts(raw("Single_Coloured_Page_With_Fonts_and_Alignments.ppt"))
        self.assertTrue(fonts, "шрифты из FontEntityAtom не прочитались")
        pics = binfmt.ppt_pictures(raw("ppt_with_png.ppt"))
        self.assertTrue(pics, "рисунок из ppt_with_png.ppt не извлечён")
        self.assertTrue(any(ext == "png" and blob.startswith(b"\x89PNG") for ext, blob in pics))
        D, n = binfmt.ppt_to_deck(raw("ppt_with_png.ppt"))
        self.assertGreaterEqual(n, 1)
        found = False
        for slide in D.prs.slides:
            for shape in slide.shapes:
                if getattr(shape, "image", None) is not None or shape.shape_type is not None and "PICTURE" in str(shape.shape_type):
                    found = True
        self.assertTrue(found or any("image" in (p or "") for p in D.prs.part.package.parts), "картинка не попала в pptx")


class RichAndPaste(unittest.TestCase):
    def test_set_rich_parts(self):
        B = Book.new()
        B.set_rich("A1", [("Красный ", {"color": "#C00000", "bold": True}), ("синий", {"color": "#0040C0", "italic": True})])
        B = Book.from_bytes(B.save_bytes())
        v = B.sheet()["A1"].value
        self.assertEqual(type(v).__name__, "CellRichText")
        self.assertIn("Красный", str(v))
        self.assertIn("синий", str(v))
        from matryoshka_office.sheetview import rich_html
        html = rich_html(v)
        self.assertIn("C00000", html.upper().replace("#", ""))
        self.assertIn("font-weight:bold", html)

    def test_smart_paste_html_csv_types(self):
        B = Book.new()
        html = "<table><tr><td>1</td><td>2,5</td><td>2024-03-01</td></tr><tr><td>да</td><td>нет</td><td>текст</td></tr></table>"
        msg = B.paste_table(html, "B2")
        self.assertIn("2×3", msg)
        ws = B.sheet()
        self.assertEqual(ws["B2"].value, 1)
        self.assertEqual(ws["C2"].value, 2.5)
        self.assertEqual(getattr(ws["D2"].value, "year", None), 2024)
        self.assertEqual(ws["B3"].value, True)
        self.assertEqual(ws["C3"].value, False)
        self.assertEqual(ws["D3"].value, "текст")
        B2 = Book.new()
        B2.paste_table("10;20;30\n40;50;60", "A1")
        self.assertEqual(B2.sheet()["C2"].value, 60)
        self.assertEqual(paste.parse("a\tb\n1\t2"), [["a", "b"], [1, 2]])


class CompatRecover(unittest.TestCase):
    def test_compatibility_report(self):
        B = Book.new()
        B.set_cell("A1", "=_xlfn.XLOOKUP(1,B1:B2,C1:C2)")
        issues = B.compatibility()
        codes = {i["code"] for i in issues}
        self.assertTrue("xlfn" in codes or any("XLOOKUP" in i["message"] for i in issues), issues)
        text = compat.report(issues)
        self.assertIn("совместимости", text.casefold())
        L = Letter.new()
        self.assertIsInstance(L.compatibility(), list)
        self.assertTrue(compat.report(L.compatibility()))
        issues = compat.inspect(Book.new())
        self.assertIsInstance(issues, list)

    def test_crash_recover(self):
        root = tempfile.mkdtemp(prefix="office-recover-")
        old = os.environ.get("MATRYOSHKA_RECOVER_DIR")
        os.environ["MATRYOSHKA_RECOVER_DIR"] = root
        try:
            B = Book.new()
            B.set_cell("A1", "черновик")
            sess = Session(B, path=None)
            entry = recover.save(sess)
            self.assertTrue(entry)
            items = recover.pending()
            self.assertEqual(len(items), 1)
            data, meta = recover.load_bytes(entry)
            B2 = Book.from_bytes(data)
            self.assertEqual(B2.sheet()["A1"].value, "черновик")
            recover.clear(entry_id=entry)
            self.assertEqual(recover.pending(), [])
        finally:
            if old is None:
                os.environ.pop("MATRYOSHKA_RECOVER_DIR", None)
            else:
                os.environ["MATRYOSHKA_RECOVER_DIR"] = old


class SpeedFlags(unittest.TestCase):
    def test_evaluate_skips_when_no_formulas(self):
        B = Book.new()
        B.sheet()["A1"] = 1
        B.sheet()["A2"] = 2
        self.assertFalse(B.has_formulas())
        self.assertEqual(B.evaluate(), {})
        B.set_cell("A3", "=A1+A2")
        self.assertTrue(B.has_formulas())


if __name__ == "__main__":
    unittest.main()
