import io
import os
import tempfile
import unittest
import zipfile

from matryoshka_office import exchange, fonts, layout, wstyles
from matryoshka_office.book import Book
from matryoshka_office.deck import Deck
from matryoshka_office.letter import Letter

PROPRIETARY = (
    "Calibri",
    "Cambria",
    "Arial",
    "Times New Roman",
    "Segoe UI",
    "Courier New",
    "Verdana",
    "Tahoma",
    "Georgia",
)


class OpenFontsTests(unittest.TestCase):
    def test_bundled_fonts_and_licenses(self):
        paths = fonts.bundled_font_paths()
        self.assertGreaterEqual(len(paths), 30)
        lic_dir = os.path.join(fonts.FONT_DIR, "licenses")
        self.assertTrue(os.path.isdir(lic_dir))
        lics = os.listdir(lic_dir)
        for req in (
            "LICENSE-Liberation-OFL.txt",
            "LICENSE-Carlito-OFL.txt",
            "LICENSE-PTSans-OFL.txt",
            "LICENSE-PTSerif-OFL.txt",
            "LICENSE-DejaVu.txt",
        ):
            self.assertIn(req, lics)

    def test_new_documents_have_no_proprietary_fonts(self):
        for raw, label in (
            (Letter.new().save_bytes(), "letter"),
            (Book.new().save_bytes(), "book"),
            (Deck.new().save_bytes(), "deck"),
        ):
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                for name in zf.namelist():
                    if not name.endswith(".xml"):
                        continue
                    text = zf.read(name).decode("utf-8", "ignore")
                    for bad in PROPRIETARY:
                        self.assertNotIn(bad, text, "%s/%s contains %s" % (label, name, bad))

    def test_existing_doc_preserves_font_name_and_renders_open_substitute(self):
        doc = Letter.new()
        doc.insert_paragraph(0, "Проверка кириллицы")
        doc.set_font(0, name="Calibri", size=12)
        saved = doc.save_bytes()
        reopened = Letter.from_bytes(saved)
        info = reopened.structure()["paragraphs"][0]["fonts"][0]
        self.assertEqual(info["name"], "Calibri")
        self.assertEqual(wstyles.real_family("Calibri"), "Carlito")
        self.assertEqual(wstyles.real_family("Times New Roman"), "Liberation Serif")
        self.assertEqual(wstyles.real_family("Arial"), "Liberation Sans")
        self.assertEqual(wstyles.real_family("Cambria"), "PT Serif")
        f, _fm = layout.qfont("Calibri", 12)
        self.assertEqual(f.family(), "Carlito")

    def test_android_html_has_only_open_fonts(self):
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        html_path = os.path.join(here, "android", "app", "src", "main", "assets", "www", "index.html")
        with open(html_path, encoding="utf-8") as fh:
            text = fh.read()
        for bad in PROPRIETARY:
            self.assertNotIn(bad, text)
        for fam in fonts.OPEN_FONTS:
            self.assertIn(fam, text)

    def test_pdf_export_uses_bundled_open_font(self):
        font_path = fonts.find_pdf_font()
        self.assertTrue(font_path.startswith(fonts.FONT_DIR))
        doc = Letter.new()
        doc.insert_paragraph(0, "Матрёшка Офис: открытые шрифты и кириллица")
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, "out.pdf")
            exchange.export_pdf(doc, pdf)
            self.assertTrue(os.path.exists(pdf))
            self.assertGreater(os.path.getsize(pdf), 500)

    def test_desktop_font_picker_lists_only_open_fonts(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from matryoshka_office import session, ui
        layout.ensure_qt()
        doc = Letter.new()
        doc.insert_paragraph(0, "Текст с кириллицей")
        win = ui.MainWindow(session.Session(doc))
        try:
            items = [win.view.font_box.itemText(i) for i in range(win.view.font_box.count())]
            self.assertEqual(tuple(items), fonts.OPEN_FONTS)
            for bad in PROPRIETARY:
                self.assertNotIn(bad, items)
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
