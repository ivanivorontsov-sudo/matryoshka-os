# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Отрисовка слайда по фигурам: фон темы, текст, таблицы, рисунки — для холста и миниатюр."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QPixmap


def _theme(deck):
    from .deck import THEMES
    t = deck.theme
    if isinstance(t, dict):
        return t
    return THEMES.get(t or "", THEMES["матрёшка"])


def _rgb(font, default):
    try:
        if font.color is not None and font.color.type is not None and font.color.rgb is not None:
            return QColor("#" + str(font.color.rgb))
    except Exception:
        return default
    return default


def _kind(shape):
    try:
        if shape.is_placeholder:
            t = str(shape.placeholder_format.type)
            if "TITLE" in t:
                return "title"
            return "body"
    except Exception:
        return "shape"
    return "shape"


def paint(painter, deck, index, rect):
    prs = deck.prs
    sw, sh = float(prs.slide_width or 12192000), float(prs.slide_height or 6858000)
    k = min(rect.width() / sw, rect.height() / sh)
    ox = rect.x() + (rect.width() - sw * k) / 2
    oy = rect.y() + (rect.height() - sh * k) / 2
    th = _theme(deck)
    dark = QColor("#" + th["dk1"])
    light = QColor("#" + th["lt1"])
    accent = QColor("#" + th["accent1"])
    accent2 = QColor("#" + th.get("accent2", th["accent1"]))
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.fillRect(QRectF(ox, oy, sw * k, sh * k), light)
    painter.fillRect(QRectF(ox, oy + sh * k - 6 * (sh * k / 540), sw * k, 6 * (sh * k / 540)), accent)
    if not prs.slides or index >= len(prs.slides):
        painter.restore()
        return
    slide = deck._slide(index)
    for shape in slide.shapes:
        try:
            x, y, w, h = shape.left, shape.top, shape.width, shape.height
        except Exception:
            continue
        if None in (x, y, w, h):
            continue
        r = QRectF(ox + x * k, oy + y * k, w * k, h * k)
        try:
            _shape(painter, shape, r, k, dark, light, accent, accent2)
        except Exception:
            painter.setPen(QPen(QColor("#B0A0A0"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(r)
    painter.restore()


def _shape(painter, shape, r, k, dark, light, accent, accent2):
    if getattr(shape, "shape_type", None) is not None and "PICTURE" in str(shape.shape_type):
        img = QImage.fromData(shape.image.blob)
        if not img.isNull():
            painter.drawImage(r, img)
        return
    if getattr(shape, "has_table", False) and shape.has_table:
        _table(painter, shape.table, r, k, dark, light, accent)
        return
    if getattr(shape, "has_chart", False) and shape.has_chart:
        painter.setPen(QPen(accent, 1))
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 30))
        painter.drawRect(r)
        bars = 5
        for i in range(bars):
            bh = r.height() * (0.3 + 0.12 * ((i * 7) % 5))
            painter.fillRect(QRectF(r.x() + r.width() * (0.1 + i * 0.16), r.bottom() - bh - 4, r.width() * 0.1, bh), accent if i % 2 else accent2)
        return
    kind = _kind(shape)
    if kind == "shape":
        try:
            if shape.fill.type is not None and "SOLID" in str(shape.fill.type):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#" + str(shape.fill.fore_color.rgb)))
                painter.drawRoundedRect(r, 4, 4)
        except Exception:
            painter.setBrush(Qt.BrushStyle.NoBrush)
    if not getattr(shape, "has_text_frame", False) or not shape.has_text_frame:
        return
    y = r.y() + 4
    default_pt = 40 if kind == "title" else (20 if kind == "body" else 18)
    for para in shape.text_frame.paragraphs:
        text = "".join(run.text for run in para.runs) or para.text
        if not text.strip():
            y += default_pt * 12700 * k * 0.6
            continue
        size = default_pt
        bold = kind == "title"
        color = accent if kind == "title" else dark
        if para.runs:
            f = para.runs[0].font
            if f.size is not None:
                size = f.size.pt
            if f.bold is not None:
                bold = f.bold
            color = _rgb(f, color)
        px = max(4.0, size * 12700 * k)
        font = QFont("Liberation Sans")
        font.setPixelSize(int(round(px)))
        font.setBold(bold)
        painter.setFont(font)
        painter.setPen(color)
        indent = 0
        if kind == "body":
            bullet = QRectF(r.x() + 4, y, px, px * 1.3)
            painter.setPen(accent)
            painter.drawText(bullet, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop), "•")
            painter.setPen(color)
            indent = px * 0.9 + (para.level or 0) * px
        area = QRectF(r.x() + 4 + indent, y, max(10.0, r.width() - 8 - indent), r.bottom() - y + px * 4)
        flags = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        used = QFontMetricsF(font).boundingRect(area, flags, text)
        painter.drawText(area, flags, text)
        y += used.height() + px * 0.3


def _table(painter, table, r, k, dark, light, accent):
    cols = [c.width * k for c in table.columns]
    rows = [row.height * k for row in table.rows]
    total_w = sum(cols) or r.width()
    cols = [c * r.width() / total_w for c in cols]
    y = r.y()
    font = QFont("Liberation Sans")
    font.setPixelSize(max(4, int(min(rows) * 0.38)) if rows else 10)
    painter.setFont(font)
    band = QColor(accent.red(), accent.green(), accent.blue(), 28)
    for ri, row in enumerate(table.rows):
        x = r.x()
        for ci, cell in enumerate(row.cells):
            if ci >= len(cols):
                break
            cr = QRectF(x, y, cols[ci], rows[ri])
            painter.fillRect(cr, accent if ri == 0 else (band if ri % 2 == 0 else light))
            painter.setPen(QPen(QColor("#FFFFFF") if ri == 0 else dark.lighter(250), 0.6))
            painter.drawRect(cr)
            painter.setPen(light if ri == 0 else dark)
            painter.drawText(cr.adjusted(4, 0, -4, 0), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), cell.text)
            x += cols[ci]
        y += rows[ri]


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
