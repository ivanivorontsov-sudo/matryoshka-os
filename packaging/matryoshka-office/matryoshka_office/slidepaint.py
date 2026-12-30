import html
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QPolygonF, QTextDocument, QTextOption,
)

from . import slideview


def _paint_bg(painter, bg, r, theme):
    kind = bg.get("type")
    if kind == "image" and bg.get("blob"):
        img = QImage.fromData(bg["blob"])
        if not img.isNull():
            painter.drawImage(r, img)
            return
    if kind == "gradient" and bg.get("stops"):
        angle = math.radians(bg.get("angle", 90.0))
        cx, cy = r.center().x(), r.center().y()
        dx = math.cos(angle) * r.width() * 0.5
        dy = math.sin(angle) * r.height() * 0.5
        grad = QLinearGradient(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
        for pos, col in bg["stops"]:
            grad.setColorAt(max(0.0, min(1.0, pos / 100.0)), QColor("#" + col))
        painter.fillRect(r, grad)
        return
    painter.fillRect(r, QColor("#" + (bg.get("color") or theme.get("lt1", "FFFFFF"))))


def _shape_path(geom, r):
    path = QPainterPath()
    g = (geom or "rect").lower()
    if g in ("ellipse", "oval"):
        path.addEllipse(r)
    elif "roundrect" in g:
        rad = min(r.width(), r.height()) * 0.12
        path.addRoundedRect(r, rad, rad)
    elif g == "triangle":
        poly = QPolygonF([
            QPointF(r.center().x(), r.top()),
            QPointF(r.right(), r.bottom()),
            QPointF(r.left(), r.bottom()),
        ])
        path.addPolygon(poly)
        path.closeSubpath()
    elif g == "diamond":
        poly = QPolygonF([
            QPointF(r.center().x(), r.top()),
            QPointF(r.right(), r.center().y()),
            QPointF(r.center().x(), r.bottom()),
            QPointF(r.left(), r.center().y()),
        ])
        path.addPolygon(poly)
        path.closeSubpath()
    else:
        path.addRect(r)
    return path


def _paint_text(painter, tf, r, k, accent):
    pad = tf.get("pad") or {"l": 7.2, "r": 7.2, "t": 3.6, "b": 3.6}
    pl = pad["l"] * 12700.0 * k
    pr = pad["r"] * 12700.0 * k
    pt = pad["t"] * 12700.0 * k
    pb = pad["b"] * 12700.0 * k
    inner = QRectF(r.x() + pl, r.y() + pt, max(8.0, r.width() - pl - pr), max(8.0, r.height() - pt - pb))
    doc = QTextDocument()
    doc.setDocumentMargin(0.0)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    doc.setDefaultTextOption(opt)
    parts = []
    for para in tf.get("paragraphs") or []:
        align = para.get("align") or "left"
        lvl = para.get("level") or 0
        indent_px = lvl * 18.0 * 12700.0 * k
        runs = para.get("runs") or []
        if not runs:
            parts.append('<p style="margin:0 0 2px 0;text-align:%s;">&nbsp;</p>' % align)
            continue
        spans = []
        if para.get("bullet"):
            bsize = max(5.0, runs[0]["size"] * 12700.0 * k)
            spans.append('<span style="color:#%s;font-size:%.2fpx;">• </span>' % (accent, bsize))
        for run in runs:
            px = max(4.0, run["size"] * 12700.0 * k)
            style = [
                "font-family:'%s','Liberation Sans',sans-serif" % html.escape(run.get("font") or "Liberation Sans"),
                "font-size:%.2fpx" % px,
                "color:#%s" % (run.get("color") or "222222"),
                "font-weight:%s" % ("700" if run.get("bold") else "400"),
                "font-style:%s" % ("italic" if run.get("italic") else "normal"),
            ]
            if run.get("underline"):
                style.append("text-decoration:underline")
            txt = html.escape(run.get("text") or "").replace("\n", "<br/>")
            spans.append('<span style="%s">%s</span>' % (";".join(style), txt))
        pstyle = "margin:0 0 4px %.2fpx;text-align:%s;line-height:118%%;" % (indent_px, align)
        parts.append('<p style="%s">%s</p>' % (pstyle, "".join(spans)))
    doc.setHtml("".join(parts))
    doc.setTextWidth(inner.width())
    doc_h = doc.size().height()
    dy = 0.0
    va = tf.get("v_align") or "top"
    if va == "middle":
        dy = max(0.0, (inner.height() - doc_h) * 0.5)
    elif va == "bottom":
        dy = max(0.0, inner.height() - doc_h)
    painter.save()
    painter.setClipRect(r)
    painter.translate(inner.x(), inner.y() + dy)
    doc.drawContents(painter)
    painter.restore()


def _paint_table(painter, table, r, k):
    col_ratios = table.get("col_ratios") or []
    row_ratios = table.get("row_ratios") or []
    rows = table.get("rows") or []
    if not rows or not col_ratios:
        return
    cols = [r.width() * c for c in col_ratios]
    rh = [r.height() * h for h in row_ratios]
    font_px = max(6, min(22, int(min(rh) * 0.24))) if rh else 11
    y = r.y()
    for ri, row in enumerate(rows):
        h = rh[ri] if ri < len(rh) else (r.height() / len(rows))
        x = r.x()
        for ci, cell in enumerate(row):
            if ci >= len(cols):
                break
            w = cols[ci]
            cr = QRectF(x, y, w, h)
            painter.fillRect(cr, QColor("#" + (cell.get("fill") or "FFFFFF")))
            painter.setPen(QPen(QColor("#D8CFC8"), 0.8))
            painter.drawRect(cr)
            font = QFont("Liberation Sans")
            font.setPixelSize(font_px)
            font.setBold(bool(cell.get("bold")))
            painter.setFont(font)
            painter.setPen(QColor("#" + (cell.get("color") or "222222")))
            al = cell.get("align") or "left"
            af = Qt.AlignmentFlag.AlignCenter if al == "center" else (Qt.AlignmentFlag.AlignRight if al == "right" else Qt.AlignmentFlag.AlignLeft)
            painter.drawText(cr.adjusted(6, 2, -6, -2), int(Qt.AlignmentFlag.AlignVCenter | af | Qt.TextFlag.TextWordWrap), cell.get("text") or "")
            x += w
        y += h


def paint(painter, deck, index, rect):
    prs = deck.prs
    sw = float(prs.slide_width or 12192000)
    sh = float(prs.slide_height or 6858000)
    k = min(rect.width() / sw, rect.height() / sh)
    ox = rect.x() + (rect.width() - sw * k) / 2.0
    oy = rect.y() + (rect.height() - sh * k) / 2.0
    slide_rect = QRectF(ox, oy, sw * k, sh * k)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    if not prs.slides or index >= len(prs.slides):
        painter.fillRect(slide_rect, QColor("#FFF8EE"))
        painter.restore()
        return
    data = slideview.extract_slide(deck, index, include_blobs=True, include_data_uri=False)
    theme = data["theme"]
    bg = data["bg"]
    painter.setClipRect(slide_rect)
    _paint_bg(painter, bg, slide_rect, theme)
    accent = theme.get("accent1", "E8384F")
    accent2 = theme.get("accent2", "FFC94A")
    if not bg.get("explicit"):
        bar_h = max(2.0, 5.0 * (sh * k / 540.0))
        painter.fillRect(QRectF(ox, oy + sh * k - bar_h, sw * k, bar_h), QColor("#" + accent))
    for item in data["shapes"]:
        r = QRectF(ox + item["x"] * k, oy + item["y"] * k, item["w"] * k, item["h"] * k)
        rot = item.get("rotation") or 0.0
        painter.save()
        if abs(rot) > 0.01:
            c = r.center()
            painter.translate(c)
            painter.rotate(rot)
            painter.translate(-c)
        kind = item.get("kind")
        if kind == "picture":
            blob = item.get("blob")
            if blob:
                img = QImage.fromData(blob)
                if not img.isNull():
                    painter.drawImage(r, img)
        elif kind == "table":
            _paint_table(painter, item["table"], r, k)
        elif kind == "chart":
            ac = QColor("#" + accent)
            ac2 = QColor("#" + accent2)
            painter.setPen(QPen(ac, 1.0))
            painter.setBrush(QColor(ac.red(), ac.green(), ac.blue(), 26))
            painter.drawRoundedRect(r, 4, 4)
            for i in range(5):
                bh = r.height() * (0.28 + 0.13 * ((i * 7) % 5))
                painter.fillRect(QRectF(r.x() + r.width() * (0.1 + i * 0.16), r.bottom() - bh - 6, r.width() * 0.1, bh), ac if i % 2 else ac2)
        else:
            geom = (item.get("geom") or "rect").lower()
            if "line" in geom or "connector" in geom:
                ln = item.get("line")
                if ln:
                    pen = QPen(QColor("#" + ln["color"]), max(1.0, ln["width_pt"] * 12700.0 * k))
                    painter.setPen(pen)
                    painter.drawLine(r.topLeft(), r.bottomRight())
            else:
                path = _shape_path(geom, r)
                if item.get("fill_grad"):
                    grad = QLinearGradient(r.topLeft(), r.bottomLeft())
                    for pos, col in item["fill_grad"]:
                        grad.setColorAt(max(0.0, min(1.0, pos / 100.0)), QColor("#" + col))
                    painter.fillPath(path, grad)
                elif item.get("fill"):
                    painter.fillPath(path, QColor("#" + item["fill"]))
                ln = item.get("line")
                if ln:
                    pen = QPen(QColor("#" + ln["color"]), max(0.8, ln["width_pt"] * 12700.0 * k))
                    if ln.get("dash") in ("dash", "sysDash", "lgDash"):
                        pen.setStyle(Qt.PenStyle.DashLine)
                    elif ln.get("dash") in ("dot", "sysDot"):
                        pen.setStyle(Qt.PenStyle.DotLine)
                    painter.setPen(pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(path)
            if item.get("text_frame"):
                _paint_text(painter, item["text_frame"], r, k, accent)
        painter.restore()
    painter.restore()


def thumbnail(deck, index, width=176):
    prs = deck.prs
    ratio = float(prs.slide_height or 6858000) / float(prs.slide_width or 12192000)
    h = int(width * ratio)
    pm = QPixmap(width * 2, h * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(QColor("#FFFFFF"))
    p = QPainter(pm)
    paint(p, deck, index, QRectF(0, 0, width, h))
    p.end()
    return pm
