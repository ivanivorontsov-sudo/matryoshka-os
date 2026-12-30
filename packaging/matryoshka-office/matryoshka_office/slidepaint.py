import html
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QPolygonF, QTextDocument, QTextOption,
)

from . import slideview


def _qcolor(hex_str, alpha=1.0):
    c = QColor("#" + (hex_str or "000000"))
    if alpha is not None and alpha < 0.999:
        c.setAlphaF(max(0.0, min(1.0, float(alpha))))
    return c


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
        for stop in bg["stops"]:
            grad.setColorAt(max(0.0, min(1.0, stop[0] / 100.0)), _qcolor(stop[1], stop[2] if len(stop) > 2 else 1.0))
        painter.fillRect(r, grad)
        return
    painter.fillRect(r, _qcolor(bg.get("color") or theme.get("lt1", "FFFFFF")))


def _cmds_to_path(cmds, r, w_pt, h_pt):
    path = QPainterPath()
    sx = r.width() / max(1.0, float(w_pt))
    sy = r.height() / max(1.0, float(h_pt))
    ox, oy = r.x(), r.y()
    for c in cmds or []:
        op = c[0]
        if op == "M":
            path.moveTo(ox + c[1] * sx, oy + c[2] * sy)
        elif op == "L":
            path.lineTo(ox + c[1] * sx, oy + c[2] * sy)
        elif op == "C":
            path.cubicTo(ox + c[1] * sx, oy + c[2] * sy, ox + c[3] * sx, oy + c[4] * sy, ox + c[5] * sx, oy + c[6] * sy)
        elif op == "Q":
            path.quadTo(ox + c[1] * sx, oy + c[2] * sy, ox + c[3] * sx, oy + c[4] * sy)
        elif op == "Z":
            path.closeSubpath()
    return path


def _draw_arrowhead(painter, p_from, p_tip, info, color, width_px):
    if not info:
        return
    dx = p_tip.x() - p_from.x()
    dy = p_tip.y() - p_from.y()
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    size = max(5.0, width_px * 3.8)
    t = info.get("type")
    painter.save()
    if t == "oval":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(p_tip, size * 0.45, size * 0.45)
    elif t == "diamond":
        poly = QPolygonF([
            p_tip,
            QPointF(p_tip.x() - ux * size * 0.5 + px * size * 0.35, p_tip.y() - uy * size * 0.5 + py * size * 0.35),
            QPointF(p_tip.x() - ux * size, p_tip.y() - uy * size),
            QPointF(p_tip.x() - ux * size * 0.5 - px * size * 0.35, p_tip.y() - uy * size * 0.5 - py * size * 0.35),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(poly)
    elif t == "arrow":
        painter.setPen(QPen(color, max(1.0, width_px)))
        painter.drawLine(p_tip, QPointF(p_tip.x() - ux * size + px * size * 0.45, p_tip.y() - uy * size + py * size * 0.45))
        painter.drawLine(p_tip, QPointF(p_tip.x() - ux * size - px * size * 0.45, p_tip.y() - uy * size - py * size * 0.45))
    else:
        poly = QPolygonF([
            p_tip,
            QPointF(p_tip.x() - ux * size + px * size * 0.42, p_tip.y() - uy * size + py * size * 0.42),
            QPointF(p_tip.x() - ux * size - px * size * 0.42, p_tip.y() - uy * size - py * size * 0.42),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(poly)
    painter.restore()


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
    opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if tf.get("wrap", True) else QTextOption.WrapMode.NoWrap)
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
            painter.fillRect(cr, _qcolor(cell.get("fill") or "FFFFFF"))
            painter.setPen(QPen(QColor("#D8CFC8"), 0.8))
            painter.drawRect(cr)
            font = QFont("Liberation Sans")
            font.setPixelSize(font_px)
            font.setBold(bool(cell.get("bold")))
            painter.setFont(font)
            painter.setPen(_qcolor(cell.get("color") or "222222"))
            al = cell.get("align") or "left"
            af = Qt.AlignmentFlag.AlignCenter if al == "center" else (Qt.AlignmentFlag.AlignRight if al == "right" else Qt.AlignmentFlag.AlignLeft)
            painter.drawText(cr.adjusted(6, 2, -6, -2), int(Qt.AlignmentFlag.AlignVCenter | af | Qt.TextFlag.TextWordWrap), cell.get("text") or "")
            x += w
        y += h


def _fmt_num(v):
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return "%.1f" % v


def _paint_chart(painter, ch, r, theme):
    painter.save()
    painter.fillRect(r, QColor("#FFFFFF"))
    painter.setPen(QPen(QColor("#E2DDD8"), 1.0))
    painter.drawRoundedRect(r, 4, 4)
    if not ch or not ch.get("series"):
        painter.restore()
        return
    ink = _qcolor(theme.get("dk1", "2A0F14"))
    muted = QColor("#666666")
    grid_pen = QPen(QColor("#E5E7EB"), 0.8)
    axis_pen = QPen(QColor("#9CA3AF"), 1.0)
    top = r.y() + 8.0
    title = ch.get("title") or ""
    if title:
        tf = QFont("Liberation Sans")
        tf.setPixelSize(max(10, min(18, int(r.height() * 0.06))))
        tf.setBold(True)
        painter.setFont(tf)
        painter.setPen(ink)
        th = tf.pixelSize() + 8.0
        painter.drawText(QRectF(r.x() + 8, top, r.width() - 16, th), int(Qt.AlignmentFlag.AlignCenter), title)
        top += th + 2.0
    series = ch["series"]
    cats = ch.get("categories") or []
    ctype = ch.get("type") or "col"
    grouping = ch.get("grouping") or "clustered"
    pal = ch.get("palette") or ["E8384F", "FFC94A", "2B5B84", "4A7C59"]
    legend_h = 22.0 if ch.get("legend") else 4.0
    if ch.get("legend"):
        lf = QFont("Liberation Sans")
        lf.setPixelSize(max(8, min(12, int(r.height() * 0.042))))
        painter.setFont(lf)
        items = [(cats[i] if i < len(cats) else str(i + 1), series[0]["pt_colors"].get(i, pal[i % len(pal)])) for i in range(len(series[0]["values"]))] if ctype in ("pie", "doughnut") else [(s["name"], s["color"]) for s in series]
        lx = r.x() + 12.0
        ly = r.bottom() - legend_h + 4.0
        for name, col in items:
            if lx + 60 > r.right():
                break
            painter.fillRect(QRectF(lx, ly + 2, 10, 10), _qcolor(col))
            painter.setPen(ink)
            painter.drawText(QRectF(lx + 14, ly - 1, 90, 16), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), name[:18])
            lx += min(110.0, 26.0 + len(name[:18]) * (lf.pixelSize() * 0.62))
    af = QFont("Liberation Sans")
    af.setPixelSize(max(8, min(11, int(r.height() * 0.04))))
    painter.setFont(af)
    if ctype in ("pie", "doughnut"):
        pr = QRectF(r.x() + 16, top + 4, r.width() - 32, max(20.0, r.bottom() - legend_h - top - 8))
        side = min(pr.width(), pr.height())
        pie_r = QRectF(pr.center().x() - side * 0.44, pr.center().y() - side * 0.44, side * 0.88, side * 0.88)
        vals = [max(0.0, v) for v in series[0].get("values") or []]
        tot = sum(vals) or 1.0
        ang = 90.0 * 16.0
        for i, v in enumerate(vals):
            span = -(v / tot) * 360.0 * 16.0
            col = _qcolor(series[0]["pt_colors"].get(i, pal[i % len(pal)]))
            painter.setBrush(col)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
            painter.drawPie(pie_r, int(round(ang)), int(round(span)))
            mid_rad = math.radians((ang + span * 0.5) / 16.0)
            if series[0]["dlbls"]["val"] or series[0]["dlbls"]["percent"] or True:
                pct = "%d%%" % int(round(v / tot * 100)) if series[0]["dlbls"]["percent"] or not series[0]["dlbls"]["val"] else _fmt_num(v)
                lr = side * (0.33 if ctype == "doughnut" else 0.28)
                tx = pie_r.center().x() + lr * math.cos(mid_rad)
                ty = pie_r.center().y() - lr * math.sin(mid_rad)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(QRectF(tx - 22, ty - 8, 44, 16), int(Qt.AlignmentFlag.AlignCenter), pct)
            ang += span
        if ctype == "doughnut":
            hr = side * 0.44 * max(0.2, min(0.75, ch.get("hole", 50) / 100.0))
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(pie_r.center(), hr, hr)
        painter.restore()
        return
    left_pad = 44.0
    bot_pad = 24.0
    plot = QRectF(r.x() + left_pad, top + 6.0, max(20.0, r.width() - left_pad - 14.0), max(20.0, r.bottom() - legend_h - bot_pad - top - 6.0))
    if ctype == "scatter":
        xs = [x for s in series for x in (s.get("x") or [])] or [0.0, 1.0]
        ys = [y for s in series for y in (s.get("values") or [])] or [0.0, 1.0]
        x0, x1 = min(0.0, min(xs)), max(xs) or 1.0
        y0, y1 = min(0.0, min(ys)), max(ys) or 1.0
        if x1 <= x0:
            x1 = x0 + 1.0
        if y1 <= y0:
            y1 = y0 + 1.0
        for g in range(5):
            yy = plot.bottom() - plot.height() * g / 4.0
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), yy), QPointF(plot.right(), yy))
            painter.setPen(muted)
            painter.drawText(QRectF(r.x() + 2, yy - 7, left_pad - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), _fmt_num(y0 + (y1 - y0) * g / 4.0))
        painter.setPen(axis_pen)
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())
        painter.drawLine(plot.topLeft(), plot.bottomLeft())
        for s in series:
            col = _qcolor(s["color"])
            painter.setBrush(col)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
            for xv, yv in zip(s.get("x") or [], s.get("values") or []):
                px = plot.left() + (xv - x0) / (x1 - x0) * plot.width()
                py = plot.bottom() - (yv - y0) / (y1 - y0) * plot.height()
                painter.drawEllipse(QPointF(px, py), 4.0, 4.0)
        painter.restore()
        return
    ncat = max([len(cats)] + [len(s.get("values") or []) for s in series] + [1])
    stacked = "stacked" in grouping.lower()
    if stacked:
        max_v = max([sum(max(0.0, (s["values"][i] if i < len(s["values"]) else 0.0)) for s in series) for i in range(ncat)] + [1.0])
        min_v = 0.0
    else:
        all_v = [v for s in series for v in (s.get("values") or [])] or [0.0, 1.0]
        max_v = max(0.0, max(all_v)) or 1.0
        min_v = min(0.0, min(all_v))
    if max_v <= min_v:
        max_v = min_v + 1.0
    if ctype == "bar":
        for g in range(5):
            xx = plot.left() + plot.width() * g / 4.0
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(xx, plot.top()), QPointF(xx, plot.bottom()))
            painter.setPen(muted)
            painter.drawText(QRectF(xx - 20, plot.bottom() + 2, 40, 16), int(Qt.AlignmentFlag.AlignCenter), _fmt_num(min_v + (max_v - min_v) * g / 4.0))
        slot = plot.height() / ncat
        for ci in range(ncat):
            lbl = cats[ci] if ci < len(cats) else str(ci + 1)
            painter.setPen(muted)
            painter.drawText(QRectF(r.x() + 2, plot.top() + ci * slot, left_pad - 6, slot), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lbl[:10])
            acc = 0.0
            bh = slot * 0.72 / (1 if stacked else max(1, len(series)))
            for si, s in enumerate(series):
                v = s["values"][ci] if ci < len(s["values"]) else 0.0
                x_start = plot.left() + ((acc if stacked else 0.0) - min_v) / (max_v - min_v) * plot.width()
                bw = max(1.0, abs(v) / (max_v - min_v) * plot.width())
                by = plot.top() + ci * slot + slot * 0.14 + (0 if stacked else si * bh)
                painter.fillRect(QRectF(x_start, by, bw, max(2.0, bh - 1.0)), _qcolor(s["color"]))
                if stacked:
                    acc += max(0.0, v)
        painter.setPen(axis_pen)
        painter.drawLine(plot.topLeft(), plot.bottomLeft())
        painter.restore()
        return
    for g in range(5):
        yy = plot.bottom() - plot.height() * g / 4.0
        painter.setPen(grid_pen)
        painter.drawLine(QPointF(plot.left(), yy), QPointF(plot.right(), yy))
        painter.setPen(muted)
        painter.drawText(QRectF(r.x() + 2, yy - 7, left_pad - 6, 14), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), _fmt_num(min_v + (max_v - min_v) * g / 4.0))
    painter.setPen(axis_pen)
    painter.drawLine(plot.bottomLeft(), plot.bottomRight())
    painter.drawLine(plot.topLeft(), plot.bottomLeft())
    slot = plot.width() / ncat
    for ci in range(ncat):
        lbl = cats[ci] if ci < len(cats) else str(ci + 1)
        painter.setPen(muted)
        painter.drawText(QRectF(plot.left() + ci * slot, plot.bottom() + 2, slot, 18), int(Qt.AlignmentFlag.AlignCenter), lbl[:10])
    if ctype == "col":
        for ci in range(ncat):
            acc = 0.0
            bw = slot * 0.72 / (1 if stacked else max(1, len(series)))
            for si, s in enumerate(series):
                v = s["values"][ci] if ci < len(s["values"]) else 0.0
                y_base = plot.bottom() - ((acc if stacked else 0.0) - min_v) / (max_v - min_v) * plot.height()
                bh = max(1.0, abs(v) / (max_v - min_v) * plot.height())
                bx = plot.left() + ci * slot + slot * 0.14 + (0 if stacked else si * bw)
                by = y_base - bh if v >= 0 else y_base
                painter.fillRect(QRectF(bx, by, max(2.0, bw - 1.5), bh), _qcolor(s["color"]))
                if s["dlbls"]["val"]:
                    painter.setPen(ink)
                    painter.drawText(QRectF(bx - 4, by - 14, bw + 8, 14), int(Qt.AlignmentFlag.AlignCenter), _fmt_num(v))
                if stacked:
                    acc += max(0.0, v)
    elif ctype in ("line", "area"):
        for si, s in enumerate(series):
            col = _qcolor(s["color"])
            pts = []
            for ci in range(ncat):
                v = s["values"][ci] if ci < len(s["values"]) else 0.0
                px = plot.left() + (ci + 0.5) * slot
                py = plot.bottom() - (v - min_v) / (max_v - min_v) * plot.height()
                pts.append(QPointF(px, py))
            if ctype == "area" and pts:
                poly = QPolygonF([QPointF(pts[0].x(), plot.bottom())] + pts + [QPointF(pts[-1].x(), plot.bottom())])
                fill_c = _qcolor(s["color"], 0.35)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fill_c)
                painter.drawPolygon(poly)
            painter.setPen(QPen(col, 2.2))
            for i in range(len(pts) - 1):
                painter.drawLine(pts[i], pts[i + 1])
            painter.setBrush(col)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
            for ci, pt in enumerate(pts):
                painter.drawEllipse(pt, 3.5, 3.5)
                if s["dlbls"]["val"] and ci < len(s["values"]):
                    painter.setPen(ink)
                    painter.drawText(QRectF(pt.x() - 18, pt.y() - 16, 36, 14), int(Qt.AlignmentFlag.AlignCenter), _fmt_num(s["values"][ci]))
                    painter.setPen(QPen(QColor("#FFFFFF"), 1.0))
    painter.restore()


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
    if not bg.get("explicit"):
        bar_h = max(2.0, 5.0 * (sh * k / 540.0))
        painter.fillRect(QRectF(ox, oy + sh * k - bar_h, sw * k, bar_h), _qcolor(accent))
    for item in data["shapes"]:
        r = QRectF(ox + item["x"] * k, oy + item["y"] * k, item["w"] * k, item["h"] * k)
        rot = item.get("rotation") or 0.0
        fh = bool(item.get("flip_h"))
        fv = bool(item.get("flip_v"))
        painter.save()
        if abs(rot) > 0.01 or fh or fv:
            c = r.center()
            painter.translate(c)
            if abs(rot) > 0.01:
                painter.rotate(rot)
            if fh or fv:
                painter.scale(-1.0 if fh else 1.0, -1.0 if fv else 1.0)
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
            _paint_chart(painter, item.get("chart"), r, theme)
        else:
            cmds = item.get("path_cmds") or []
            path = _cmds_to_path(cmds, r, item.get("w_pt") or 100.0, item.get("h_pt") or 100.0)
            if (item.get("geom") or "").lower() != "donut":
                path.setFillRule(Qt.FillRule.WindingFill)
            if kind != "line":
                if item.get("fill_grad"):
                    ang = math.radians(item.get("fill_angle", 90.0))
                    cx, cy = r.center().x(), r.center().y()
                    dx = math.cos(ang) * r.width() * 0.5
                    dy = math.sin(ang) * r.height() * 0.5
                    grad = QLinearGradient(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
                    for stop in item["fill_grad"]:
                        grad.setColorAt(max(0.0, min(1.0, stop[0] / 100.0)), _qcolor(stop[1], stop[2] if len(stop) > 2 else 1.0))
                    painter.fillPath(path, grad)
                elif item.get("fill"):
                    painter.fillPath(path, _qcolor(item["fill"], item.get("fill_alpha", 1.0)))
            ln = item.get("line")
            if ln:
                lc = _qcolor(ln["color"], ln.get("alpha", 1.0))
                lw = max(0.8, ln["width_pt"] * 12700.0 * k)
                pen = QPen(lc, lw)
                dash = ln.get("dash") or "solid"
                if dash in ("dash", "sysDash", "lgDash"):
                    pen.setStyle(Qt.PenStyle.DashLine)
                elif dash in ("dot", "sysDot"):
                    pen.setStyle(Qt.PenStyle.DotLine)
                elif dash in ("dashDot", "lgDashDot"):
                    pen.setStyle(Qt.PenStyle.DashDotLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
                if kind == "line" and len(cmds) >= 2:
                    sx = r.width() / max(1.0, float(item.get("w_pt") or 100.0))
                    sy = r.height() / max(1.0, float(item.get("h_pt") or 100.0))
                    p0 = QPointF(r.x() + cmds[0][1] * sx, r.y() + cmds[0][2] * sy)
                    p1 = QPointF(r.x() + cmds[-1][-2] * sx, r.y() + cmds[-1][-1] * sy)
                    if ln.get("head"):
                        _draw_arrowhead(painter, p1, p0, ln["head"], lc, lw)
                    if ln.get("tail"):
                        _draw_arrowhead(painter, p0, p1, ln["tail"], lc, lw)
            if item.get("text_frame"):
                if fh or fv:
                    c = r.center()
                    painter.translate(c)
                    painter.scale(-1.0 if fh else 1.0, -1.0 if fv else 1.0)
                    painter.translate(-c)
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
