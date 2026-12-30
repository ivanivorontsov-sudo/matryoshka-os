import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

from lxml import etree
from PIL import Image
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PInches, Pt as PPt

from matryoshka_office import mobileapi, slideview
from matryoshka_office.deck import Deck
from matryoshka_office.letter import Letter


def _build_rich_docx():
    doc = docx.Document()
    title_st = doc.styles["Title"]
    title_st.font.name = "Liberation Sans"
    title_st.font.size = Pt(20)
    title_st.font.bold = True
    title_st.font.color.rgb = RGBColor(0xA6, 0x2B, 0x2B)

    p0 = doc.add_paragraph("ХРОНИКИ УМНОГО ЧАЙНИКА", style="Title")
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER

    p1 = doc.add_paragraph()
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p1.add_run("Подзаголовок курсивом")
    r1.italic = True
    r1.font.color.rgb = RGBColor(0x75, 0x75, 0x75)
    ppr1 = p1._p.get_or_add_pPr()
    pbdr1 = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single")
    bot.set(qn("w:sz"), "12")
    bot.set(qn("w:space"), "6")
    bot.set(qn("w:color"), "B83B3B")
    pbdr1.append(bot)
    ppr1.append(pbdr1)

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p2.paragraph_format.left_indent = Inches(0.25)
    r2 = p2.add_run("Красное выделение")
    r2.italic = True
    r2.font.color.rgb = RGBColor(0x6E, 0x1F, 0x1F)
    rpr2 = r2._r.get_or_add_rPr()
    hl = OxmlElement("w:highlight")
    hl.set(qn("w:val"), "yellow")
    rpr2.append(hl)
    ppr2 = p2._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F7ECEC")
    ppr2.append(shd)
    pbdr2 = OxmlElement("w:pBdr")
    lft = OxmlElement("w:left")
    lft.set(qn("w:val"), "single")
    lft.set(qn("w:sz"), "24")
    lft.set(qn("w:space"), "10")
    lft.set(qn("w:color"), "C0392B")
    pbdr2.append(lft)
    ppr2.append(pbdr2)

    fd, path = tempfile.mkstemp(suffix=".docx")
    os.close(fd)
    doc.save(path)

    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    CT = "http://schemas.openxmlformats.org/package/2006/content-types"
    REL = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path, "r") as zin:
        items = {n: zin.read(n) for n in zin.namelist()}
    droot = etree.fromstring(items["word/document.xml"])
    tp = droot.findall(".//{%s}p" % W)[2]
    rs = OxmlElement("w:commentRangeStart")
    rs.set(qn("w:id"), "1")
    re_ = OxmlElement("w:commentRangeEnd")
    re_.set(qn("w:id"), "1")
    rr = OxmlElement("w:r")
    rf = OxmlElement("w:commentReference")
    rf.set(qn("w:id"), "1")
    rr.append(rf)
    tp.insert(1, rs)
    tp.append(re_)
    tp.append(rr)
    items["word/document.xml"] = etree.tostring(droot, xml_declaration=True, encoding="UTF-8", standalone=True)
    croot = etree.Element("{%s}comments" % W, nsmap={"w": W})
    cm = etree.SubElement(croot, "{%s}comment" % W)
    cm.set("{%s}id" % W, "1")
    cm.set("{%s}author" % W, "Редактор")
    cm.set("{%s}date" % W, "2026-12-30T16:00:00Z")
    cp = etree.SubElement(cm, "{%s}p" % W)
    cr = etree.SubElement(cp, "{%s}r" % W)
    ct = etree.SubElement(cr, "{%s}t" % W)
    ct.text = "Проверить абзац"
    items["word/comments.xml"] = etree.tostring(croot, xml_declaration=True, encoding="UTF-8", standalone=True)
    ct_root = etree.fromstring(items["[Content_Types].xml"])
    ov = etree.SubElement(ct_root, "{%s}Override" % CT)
    ov.set("PartName", "/word/comments.xml")
    ov.set("ContentType", "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml")
    items["[Content_Types].xml"] = etree.tostring(ct_root, xml_declaration=True, encoding="UTF-8", standalone=True)
    rel_root = etree.fromstring(items["word/_rels/document.xml.rels"])
    rel = etree.SubElement(rel_root, "{%s}Relationship" % REL)
    rel.set("Id", "rId99")
    rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments")
    rel.set("Target", "comments.xml")
    items["word/_rels/document.xml.rels"] = etree.tostring(rel_root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for n, b in items.items():
            zout.writestr(n, b)
    return path


def _build_rich_pptx():
    prs = Presentation()
    prs.slide_width = PInches(13.333)
    prs.slide_height = PInches(7.5)
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = PRGB(0x3A, 0x11, 0x1A)
    oval = s1.shapes.add_shape(MSO_SHAPE.OVAL, PInches(1.0), PInches(1.0), PInches(4.0), PInches(2.0))
    oval.fill.solid()
    oval.fill.fore_color.rgb = PRGB(0xD6, 0x34, 0x47)
    oval.line.color.rgb = PRGB(0xFF, 0xC9, 0x4A)
    oval.line.width = PPt(2)
    p = oval.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "Привет"
    r.font.bold = True
    r.font.italic = True
    r.font.color.rgb = PRGB(0xFF, 0xFF, 0xFF)
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), (20, 80, 120)).save(buf, format="PNG")
    buf.seek(0)
    s1.shapes.add_picture(buf, PInches(6.0), PInches(1.0), width=PInches(3.0), height=PInches(2.0))
    tbl = s1.shapes.add_table(2, 2, PInches(1.0), PInches(4.0), PInches(5.0), PInches(2.0)).table
    tbl.cell(0, 0).text = "A"
    tbl.cell(1, 1).text = "B"
    fd, path = tempfile.mkstemp(suffix=".pptx")
    os.close(fd)
    prs.save(path)
    return path


class RichDisplayAndViewModeTests(unittest.TestCase):
    def test_mobile_letter_rich_formatting_and_roundtrip(self):
        path = _build_rich_docx()
        try:
            res = json.loads(mobileapi.dispatch("open_file", json.dumps({"path": path})))
            self.assertTrue(res["ok"])
            data = res["data"]
            paras = data["paragraphs"]
            self.assertEqual(paras[0]["jc"], "center")
            self.assertEqual(paras[0]["runs"][0]["color"], "A62B2B")
            self.assertTrue(paras[0]["runs"][0]["bold"])
            self.assertIn("bottom", paras[1]["borders"])
            self.assertEqual(paras[1]["borders"]["bottom"]["color"], "B83B3B")
            self.assertEqual(paras[2]["shd"], "F7ECEC")
            self.assertIn("left", paras[2]["borders"])
            self.assertEqual(paras[2]["borders"]["left"]["color"], "C0392B")
            self.assertEqual(paras[2]["jc"], "both")
            self.assertTrue(paras[2]["runs"][0]["italic"])
            self.assertEqual(paras[2]["runs"][0]["color"], "6E1F1F")
            self.assertEqual(paras[2]["runs"][0]["highlight"], "FFFF00")
            self.assertEqual(len(data["comments"]), 1)
            self.assertEqual(data["comments"][0]["author"], "Редактор")
            self.assertIn("Проверить абзац", data["comments"][0]["text"])

            updated = [
                {"text": paras[0]["text"], "style": paras[0]["style"], "style_changed": False},
                {"text": paras[1]["text"], "style": paras[1]["style"], "style_changed": False},
                {"text": "Обновлённое выделение", "style": paras[2]["style"], "style_changed": False},
            ]
            sync_res = json.loads(mobileapi.dispatch("sync_letter", json.dumps({"paragraphs": updated})))
            self.assertTrue(sync_res["ok"])
            p2 = sync_res["data"]["paragraphs"][2]
            self.assertEqual(p2["text"], "Обновлённое выделение")
            self.assertEqual(p2["shd"], "F7ECEC")
            self.assertIn("left", p2["borders"])
            self.assertTrue(p2["runs"][0]["italic"])
            self.assertEqual(p2["runs"][0]["color"], "6E1F1F")
        finally:
            os.unlink(path)

    def test_mobile_and_desktop_deck_rich_rendering(self):
        path = _build_rich_pptx()
        try:
            res = json.loads(mobileapi.dispatch("open_file", json.dumps({"path": path})))
            self.assertTrue(res["ok"])
            slide = res["data"]["slides"][0]
            self.assertEqual(slide["bg"]["type"], "solid")
            self.assertEqual(slide["bg"]["color"], "3A111A")
            self.assertTrue(slide["bg"]["explicit"])
            kinds = [s["kind"] for s in slide["shapes"]]
            self.assertIn("shape", kinds)
            self.assertIn("picture", kinds)
            self.assertIn("table", kinds)
            oval = next(s for s in slide["shapes"] if s["kind"] == "shape")
            self.assertEqual(oval["geom"], "ellipse")
            self.assertEqual(oval["fill"], "D63447")
            self.assertEqual(oval["line"]["color"], "FFC94A")
            self.assertEqual(oval["text_frame"]["paragraphs"][0]["align"], "center")
            pic = next(s for s in slide["shapes"] if s["kind"] == "picture")
            self.assertTrue(pic["data_uri"].startswith("data:image/png;base64,"))
        finally:
            os.unlink(path)

    def test_desktop_left_border_and_view_mode(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QColor, QImage, QPainter
        from PyQt6.QtWidgets import QApplication
        from matryoshka_office import layout, slidepaint, ui
        from matryoshka_office.session import new, open_path

        app = QApplication.instance() or QApplication([])
        docx_path = _build_rich_docx()
        pptx_path = _build_rich_pptx()
        try:
            doc = Letter.from_bytes(open(docx_path, "rb").read())
            pages = layout.Engine(doc).run()
            segs = [it for it in pages[0].items if getattr(it, "kind", None) == "seg"]
            rects = [it for it in pages[0].items if getattr(it, "kind", None) == "rect" and it.fill == "F7ECEC"]
            self.assertTrue(any(s.color == "C0392B" and s.w == 0 and s.h > 0 for s in segs))
            self.assertTrue(len(rects) >= 1)

            deck = Deck.from_bytes(open(pptx_path, "rb").read())
            im = QImage(480, 270, QImage.Format.Format_ARGB32)
            im.fill(QColor("#FFFFFF"))
            p = QPainter(im)
            slidepaint.paint(p, deck, 0, QRectF(0, 0, 480, 270))
            p.end()
            self.assertEqual(im.pixelColor(4, 4).name().upper(), "#3A111A")

            for sess in (open_path(docx_path), new("book"), open_path(pptx_path)):
                w = ui.MainWindow(sess)
                w.set_view_mode(True)
                self.assertTrue(w.view_mode)
                self.assertFalse(w.ribbon_stack.isVisible())
                self.assertFalse(w.quick.isVisible())
                self.assertFalse(w.view_bar.isHidden())
                w.set_view_mode(False)
                self.assertFalse(w.view_mode)
                self.assertTrue(w.view_bar.isHidden())
                w.close()
        finally:
            os.unlink(docx_path)
            os.unlink(pptx_path)


if __name__ == "__main__":
    unittest.main()

class TestShapesAndCharts(unittest.TestCase):
    def test_preset_geometries_and_svg_conversion(self):
        from matryoshka_office import slidegeom
        presets = [
            "rect", "roundRect", "ellipse", "triangle", "rtTriangle", "diamond",
            "parallelogram", "trapezoid", "pentagon", "hexagon", "heptagon", "octagon",
            "star4", "star5", "star6", "star8", "star12", "chevron", "homePlate",
            "rightArrow", "leftArrow", "upArrow", "downArrow", "leftRightArrow",
            "upDownArrow", "notchedRightArrow", "wedgeRectCallout", "wedgeRoundRectCallout",
            "wedgeEllipseCallout", "cloudCallout", "cloud", "heart", "lightningBolt",
            "sun", "moon", "donut", "mathPlus", "mathMinus", "can", "cube",
            "foldedCorner", "flowChartDecision", "flowChartDocument", "bentConnector3",
        ]
        for prst in presets:
            cmds = slidegeom.preset_path(prst, 200.0, 120.0)
            self.assertIsNotNone(cmds, f"Missing preset: {prst}")
            self.assertTrue(len(cmds) >= 2, f"Too few commands for {prst}")
            d = slidegeom.commands_to_svg_d(cmds)
            self.assertTrue(d.startswith("M"), f"Invalid SVG path for {prst}: {d[:40]}")

    def test_custom_geometry_parsing(self):
        from lxml import etree
        from matryoshka_office import slidegeom
        A = "http://schemas.openxmlformats.org/drawingml/2006/main"
        xml = f'''
        <a:custGeom xmlns:a="{A}">
          <a:pathLst>
            <a:path w="100" h="100">
              <a:moveTo><a:pt x="0" y="0"/></a:moveTo>
              <a:lnTo><a:pt x="100" y="0"/></a:lnTo>
              <a:quadBezTo><a:pt x="100" y="100"/><a:pt x="0" y="100"/></a:quadBezTo>
              <a:close/>
            </a:path>
          </a:pathLst>
        </a:custGeom>
        '''
        el = etree.fromstring(xml)
        cmds = slidegeom.custom_path(el, 200.0, 100.0, A)
        self.assertIsNotNone(cmds)
        self.assertEqual(list(cmds[0]), ["M", 0.0, 0.0])
        self.assertEqual(list(cmds[1]), ["L", 200.0, 0.0])
        self.assertEqual(cmds[2][0], "Q")
        self.assertEqual(list(cmds[-1]), ["Z"])

    def test_pptx_shapes_and_charts_extract_and_paint(self):
        from pptx import Presentation
        from pptx.util import Inches
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from matryoshka_office import slideview, slidepaint, mobileapi

        prs = Presentation()
        s1 = prs.slides.add_slide(prs.slide_layouts[6])
        sh = s1.shapes.add_shape(MSO_SHAPE.STAR_5_POINT, Inches(1), Inches(1), Inches(2), Inches(2))
        sh.text = "Звезда"
        s2 = prs.slides.add_slide(prs.slide_layouts[6])
        cd = CategoryChartData()
        cd.categories = ["А", "Б", "В"]
        cd.add_series("Серия 1", (10, 20, 30))
        s2.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1), Inches(5), Inches(3), cd)
        s3 = prs.slides.add_slide(prs.slide_layouts[6])
        s3.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(1), Inches(1), Inches(4), Inches(3), cd)

        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "sc.pptx")
            prs.save(p)
            from matryoshka_office.deck import Deck
            with open(p, "rb") as fh:
                deck = Deck.from_bytes(fh.read())
            s0 = slideview.extract_slide(deck, 0, include_blobs=True)
            s1_d = slideview.extract_slide(deck, 1, include_blobs=True)
            s2_d = slideview.extract_slide(deck, 2, include_blobs=True)
            star_item = s0["shapes"][0]
            self.assertEqual(star_item["geom"], "star5")
            self.assertTrue(star_item["path_cmds"])
            self.assertTrue(star_item["svg_d"].startswith("M"))
            col_item = s1_d["shapes"][0]
            self.assertEqual(col_item["kind"], "chart")
            self.assertEqual(col_item["chart"]["type"], "col")
            self.assertEqual(col_item["chart"]["categories"], ["А", "Б", "В"])
            self.assertEqual(col_item["chart"]["series"][0]["values"], [10.0, 20.0, 30.0])
            doughnut_item = s2_d["shapes"][0]
            self.assertEqual(doughnut_item["chart"]["type"], "doughnut")

            mobile_res = json.loads(mobileapi.dispatch("open_file", json.dumps({"path": p})))
            self.assertTrue(mobile_res["ok"])
            self.assertEqual(mobile_res["data"]["slides"][1]["shapes"][0]["kind"], "chart")

            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([])
            for idx in range(3):
                img = slidepaint.thumbnail(deck, idx, width=640)
                self.assertGreaterEqual(img.width(), 640)
                self.assertGreater(img.height(), 200)

    def test_license_and_third_party_files_present(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertTrue(os.path.isfile(os.path.join(root, "THIRD-PARTY.md")))
        self.assertTrue(os.path.isfile(os.path.join(root, "windows", "LICENSE")))
        with open(os.path.join(root, "THIRD-PARTY.md"), encoding="utf-8") as f:
            txt = f.read()
        self.assertIn("GPL-3.0", txt)
        self.assertIn("Liberation", txt)
