# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Векторные значки ленты: рисуются QPainter по сетке 24×24, без растровых файлов."""

import os
import sys

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

A = "accent"

SHAPES = {
    "new": [("poly", [(6, 2), (15, 2), (19, 6), (19, 22), (6, 22)]), ("line", 15, 2, 15, 6), ("line", 15, 6, 19, 6), ("line", 9, 13, 16, 13, A), ("line", 12.5, 9.5, 12.5, 16.5, A)],
    "open": [("poly", [(2, 6), (9, 6), (11, 8), (21, 8), (21, 20), (2, 20)]), ("poly", [(2, 20), (5, 11), (23, 11), (21, 20)], A)],
    "save": [("rrect", 3, 3, 18, 18), ("rect", 7, 3, 9, 6, A), ("rect", 7, 13, 10, 8)],
    "saveas": [("rrect", 3, 3, 15, 15), ("rect", 6, 3, 7, 5), ("line", 15, 21, 22, 14, A), ("line", 13, 22, 15, 21, A)],
    "pdf": [("poly", [(5, 2), (14, 2), (19, 7), (19, 22), (5, 22)]), ("text", 12, 16, "PDF", 6.5, A)],
    "print": [("rect", 6, 2, 12, 6), ("rrect", 2, 8, 20, 9), ("rect", 6, 14, 12, 8, A), ("line", 8, 17, 16, 17), ("line", 8, 19.5, 14, 19.5)],
    "undo": [("arc", 5, 6, 15, 13, 90, 180), ("poly_open", [(9, 2), (5, 6), (9, 10)], A), ("line", 12.5, 19, 7, 19)],
    "redo": [("arc", 4, 6, 15, 13, 90, -180), ("poly_open", [(15, 2), (19, 6), (15, 10)], A), ("line", 11.5, 19, 17, 19)],
    "search": [("ellipse", 3, 3, 13, 13), ("line", 14, 14, 21, 21, A)],
    "paste": [("rrect", 4, 4, 14, 18), ("rect", 8, 2, 6, 4, A), ("rect", 10, 10, 11, 12)],
    "copy": [("rect", 4, 4, 12, 14), ("rect", 8, 8, 12, 14, A)],
    "cut": [("ellipse", 3, 15, 6, 6, A), ("ellipse", 15, 15, 6, 6, A), ("line", 8, 16, 18, 3), ("line", 16, 16, 6, 3)],
    "table": [("rect", 2, 4, 20, 16), ("rect", 2, 4, 20, 4, A), ("line", 2, 12, 22, 12), ("line", 2, 16, 22, 16), ("line", 9, 4, 9, 20), ("line", 15, 4, 15, 20)],
    "image": [("rrect", 2, 4, 20, 16), ("ellipse", 6, 7, 4, 4, A), ("poly", [(3, 19), (10, 12), (14, 16), (17, 13), (21, 17), (21, 19)], A)],
    "equation": [("text", 12, 17, "∑", 16, None), ("text", 19, 9, "x", 7, A)],
    "pagebreak": [("rect", 5, 2, 14, 7), ("rect", 5, 15, 14, 7), ("dash", 2, 12, 22, 12, A)],
    "section": [("rect", 4, 2, 16, 20), ("line", 4, 11, 20, 11, A), ("text", 12, 8.5, "§", 7, None)],
    "columns": [("rect", 3, 3, 18, 18), ("line", 6, 7, 10.5, 7), ("line", 6, 11, 10.5, 11), ("line", 6, 15, 10.5, 15), ("line", 13.5, 7, 18, 7, A), ("line", 13.5, 11, 18, 11, A), ("line", 13.5, 15, 18, 15, A)],
    "margins": [("rect", 3, 2, 18, 20), ("dash", 7, 2, 7, 22, A), ("dash", 17, 2, 17, 22, A), ("dash", 3, 6, 21, 6, A), ("dash", 3, 18, 21, 18, A)],
    "header": [("rect", 4, 2, 16, 20), ("rect", 4, 2, 16, 5, A), ("rect", 4, 17, 16, 5, A)],
    "pagenum": [("rect", 4, 2, 16, 20), ("text", 12, 19, "#", 7, A)],
    "footnote": [("line", 5, 6, 19, 6), ("line", 5, 10, 19, 10), ("line", 5, 17, 12, 17, A), ("text", 16, 20, "1", 7, A)],
    "comment": [("poly", [(3, 4), (21, 4), (21, 16), (10, 16), (5, 20), (6, 16), (3, 16)]), ("line", 7, 8.5, 17, 8.5, A), ("line", 7, 12, 14, 12, A)],
    "toc": [("line", 4, 5, 20, 5, A), ("line", 6, 10, 20, 10), ("line", 6, 14, 20, 14), ("line", 6, 18, 20, 18), ("dot", 4, 10), ("dot", 4, 14), ("dot", 4, 18)],
    "mail": [("rect", 2, 5, 20, 14), ("poly_open", [(2, 5), (12, 13), (22, 5)], A)],
    "stats": [("rect", 4, 13, 4, 8, A), ("rect", 10, 8, 4, 13), ("rect", 16, 4, 4, 17, A)],
    "clean": [("line", 15, 3, 9, 13), ("poly", [(5, 13), (13, 13), (15, 21), (3, 21)], A)],
    "track": [("line", 4, 19, 16, 7), ("line", 16, 7, 19, 10), ("line", 19, 10, 7, 22), ("line", 13, 21, 21, 21, A)],
    "accept": [("poly_open", [(4, 12), (10, 18), (20, 6)], A)],
    "reject": [("line", 5, 5, 19, 19, A), ("line", 19, 5, 5, 19, A)],
    "markup": [("rect", 3, 3, 12, 18), ("rect", 17, 5, 5, 6, A), ("line", 15, 8, 17, 8, A)],
    "page": [("poly", [(5, 2), (15, 2), (19, 6), (19, 22), (5, 22)]), ("line", 8, 9, 16, 9, A), ("line", 8, 13, 16, 13), ("line", 8, 17, 14, 17)],
    "draft": [("line", 3, 6, 21, 6), ("line", 3, 10, 21, 10, A), ("line", 3, 14, 21, 14), ("line", 3, 18, 15, 18)],
    "web": [("ellipse", 3, 3, 18, 18), ("line", 3, 12, 21, 12, A), ("arc", 8, 3, 8, 18, 0, 360, A)],
    "sheet": [("rect", 3, 3, 18, 18), ("line", 3, 9, 21, 9), ("line", 3, 15, 21, 15), ("line", 9, 3, 9, 21), ("line", 15, 3, 15, 21), ("rect", 9, 9, 6, 6, A)],
    "chart": [("line", 3, 21, 21, 21), ("line", 3, 21, 3, 3), ("rect", 6, 12, 3, 9, A), ("rect", 11, 7, 3, 14), ("rect", 16, 10, 3, 11, A)],
    "filter": [("poly", [(3, 4), (21, 4), (14, 12), (14, 20), (10, 22), (10, 12)], A)],
    "pivot": [("rect", 3, 3, 18, 18), ("rect", 3, 3, 18, 5, A), ("rect", 3, 3, 5, 18, A)],
    "calc": [("rrect", 4, 2, 16, 20), ("rect", 7, 5, 10, 4, A), ("dot", 8.5, 13), ("dot", 12, 13), ("dot", 15.5, 13), ("dot", 8.5, 17), ("dot", 12, 17), ("dot", 15.5, 17)],
    "sortaz": [("text", 8, 10, "А", 7.5, None), ("text", 8, 20, "Я", 7.5, A), ("line", 17, 3, 17, 20), ("poly_open", [(14, 17), (17, 21), (20, 17)], A)],
    "sortza": [("text", 8, 10, "Я", 7.5, A), ("text", 8, 20, "А", 7.5, None), ("line", 17, 3, 17, 20), ("poly_open", [(14, 17), (17, 21), (20, 17)], A)],
    "fill": [("rect", 4, 3, 7, 5), ("rect", 4, 10, 7, 5, A), ("rect", 4, 17, 7, 5, A), ("line", 17, 4, 17, 19), ("poly_open", [(14, 16), (17, 20), (20, 16)], A)],
    "find": [("ellipse", 3, 3, 12, 12), ("line", 13, 13, 20, 20, A), ("text", 9, 12, "ab", 5.5, A)],
    "data": [("ellipse", 4, 2, 16, 6), ("line", 4, 5, 4, 19), ("line", 20, 5, 20, 19), ("arc", 4, 15, 16, 6, 180, 180, A), ("arc", 4, 9, 16, 6, 180, 180)],
    "freeze": [("rect", 3, 3, 18, 18), ("rect", 3, 3, 18, 5, A), ("line", 3, 13, 21, 13), ("line", 11, 8, 11, 21)],
    "slide": [("rrect", 2, 4, 20, 14), ("line", 6, 9, 18, 9, A), ("line", 6, 13, 14, 13), ("line", 12, 18, 12, 22)],
    "transition": [("rect", 2, 5, 10, 12), ("rect", 12, 7, 10, 12, A), ("poly_open", [(15, 2), (19, 4), (15, 6)])],
    "theme": [("ellipse", 3, 3, 18, 18), ("ellipse", 7, 6, 4, 4, A), ("ellipse", 13, 6, 4, 4), ("ellipse", 6, 12, 4, 4), ("ellipse", 14, 13, 4, 4, A)],
    "show": [("rrect", 2, 3, 20, 14), ("poly", [(10, 6), (16, 10), (10, 14)], A), ("line", 12, 17, 12, 21), ("line", 7, 21, 17, 21)],
    "notes": [("rect", 4, 2, 16, 20), ("line", 7, 7, 17, 7, A), ("line", 7, 11, 17, 11), ("line", 7, 15, 14, 15)],
    "ai": [("star", 12, 12, 9, A), ("star", 19, 5, 3.5)],
    "check": [("ellipse", 3, 3, 18, 18), ("poly_open", [(7.5, 12.5), (10.5, 15.5), (16.5, 8.5)], A)],
    "rewrite": [("line", 4, 20, 15, 9), ("line", 15, 9, 18, 12), ("line", 18, 12, 7, 23), ("star", 18, 5, 4, A)],
    "shorten": [("line", 3, 6, 21, 6), ("line", 3, 11, 15, 11, A), ("line", 3, 16, 10, 16, A)],
    "translate": [("text", 8, 11, "A", 9, None), ("text", 16, 20, "Я", 9, A), ("line", 13, 4, 20, 4)],
    "fix": [("text", 9, 12, "ab", 8, None), ("poly_open", [(10, 17), (13, 20), (20, 12)], A)],
    "makeslides": [("rect", 2, 3, 12, 9), ("rect", 10, 12, 12, 9, A), ("line", 15, 6, 19, 6), ("poly_open", [(17, 4), (19, 6), (17, 8)])],
    "maketable": [("rect", 3, 5, 18, 14), ("line", 3, 10, 21, 10, A), ("line", 3, 15, 21, 15), ("line", 10, 5, 10, 19), ("star", 19, 4, 3.5, A)],
    "keys": [("ellipse", 3, 8, 8, 8), ("line", 11, 12, 21, 12, A), ("line", 18, 12, 18, 16, A), ("line", 21, 12, 21, 15, A)],
    "rowabove": [("rect", 3, 11, 18, 10), ("line", 3, 16, 21, 16), ("line", 12, 2, 12, 8, A), ("line", 9, 5, 15, 5, A)],
    "rowbelow": [("rect", 3, 3, 18, 10), ("line", 3, 8, 21, 8), ("line", 12, 16, 12, 22, A), ("line", 9, 19, 15, 19, A)],
    "colleft": [("rect", 11, 3, 10, 18), ("line", 16, 3, 16, 21), ("line", 2, 12, 8, 12, A), ("line", 5, 9, 5, 15, A)],
    "colright": [("rect", 3, 3, 10, 18), ("line", 8, 3, 8, 21), ("line", 16, 12, 22, 12, A), ("line", 19, 9, 19, 15, A)],
    "delete": [("rect", 6, 7, 12, 15), ("line", 4, 5, 20, 5, A), ("line", 10, 2, 14, 2, A), ("line", 10, 10, 10, 19), ("line", 14, 10, 14, 19)],
    "merge": [("rect", 2, 6, 20, 12), ("poly_open", [(5, 9), (9, 12), (5, 15)], A), ("poly_open", [(19, 9), (15, 12), (19, 15)], A)],
    "split": [("rect", 2, 6, 20, 12), ("line", 12, 6, 12, 18, A)],
    "borders": [("dash", 3, 3, 21, 3), ("dash", 3, 21, 21, 21), ("rect", 3, 3, 18, 18, A), ("dash", 12, 3, 12, 21)],
    "design": [("rect", 3, 3, 18, 18), ("rect", 3, 3, 18, 6, A), ("rect", 3, 15, 18, 6, A)],
    "wrap": [("rect", 9, 7, 7, 8, A), ("line", 3, 4, 21, 4), ("line", 3, 8, 7, 8), ("line", 3, 12, 7, 12), ("line", 18, 8, 21, 8), ("line", 18, 12, 21, 12), ("line", 3, 18, 21, 18)],
    "alignleft": [("rect", 3, 6, 8, 8, A), ("line", 13, 7, 21, 7), ("line", 13, 11, 21, 11), ("line", 3, 18, 21, 18)],
    "alignright": [("rect", 13, 6, 8, 8, A), ("line", 3, 7, 11, 7), ("line", 3, 11, 11, 11), ("line", 3, 18, 21, 18)],
    "resize": [("rect", 3, 9, 12, 12), ("line", 12, 12, 21, 3, A), ("poly_open", [(15, 3), (21, 3), (21, 9)], A)],
    "link": [("rrect", 2, 9, 11, 6), ("rrect", 11, 9, 11, 6, A)],
    "heading": [("text", 9, 18, "H", 15, None), ("text", 19, 19, "1", 8, A)],
    "home": [("poly", [(3, 11), (12, 3), (21, 11), (19, 11), (19, 21), (5, 21), (5, 11)]), ("rect", 10, 14, 4, 7, A)],
    "recover": [("arc", 4, 4, 16, 16, 90, 270), ("poly_open", [(12, 1), (12, 4), (9, 6)], A), ("line", 12, 8, 12, 12, A), ("line", 12, 12, 15, 14, A)],
    "compat": [("rect", 2, 4, 9, 12), ("rect", 13, 8, 9, 12, A), ("line", 8, 18, 16, 6)],
    "settings": [("ellipse", 7, 7, 10, 10, A), ("line", 12, 2, 12, 6), ("line", 12, 18, 12, 22), ("line", 2, 12, 6, 12), ("line", 18, 12, 22, 12)],
    "dark": [("arc", 3, 3, 18, 18, 60, 250, A), ("arc", 9, 1, 14, 16, 240, -150)],
    "panel": [("rect", 2, 3, 20, 18), ("rect", 14, 3, 8, 18, A)],
    "zoomin": [("ellipse", 3, 3, 13, 13), ("line", 14, 14, 21, 21), ("line", 6, 9.5, 13, 9.5, A), ("line", 9.5, 6, 9.5, 13, A)],
    "functions": [("text", 12, 18, "fx", 13, A)],
    "sum": [("text", 12, 19, "Σ", 17, A)],
    "rows": [("rect", 3, 3, 18, 18), ("line", 3, 9, 21, 9, A), ("line", 3, 15, 21, 15, A)],
    "cols": [("rect", 3, 3, 18, 18), ("line", 9, 3, 9, 21, A), ("line", 15, 3, 15, 21, A)],
    "dedupe": [("rect", 3, 3, 12, 8), ("rect", 3, 13, 12, 8, A), ("line", 17, 14, 22, 19, A), ("line", 22, 14, 17, 19, A)],
    "validate": [("rect", 3, 3, 18, 18), ("poly_open", [(7, 12), (10, 15), (17, 8)], A)],
    "audit": [("ellipse", 3, 3, 8, 8), ("ellipse", 13, 13, 8, 8, A), ("line", 10, 10, 14, 14)],
    "layout": [("rect", 3, 3, 18, 18), ("rect", 3, 3, 18, 5, A), ("line", 12, 8, 12, 21)],
    "duplicate": [("rect", 3, 3, 13, 10), ("rect", 8, 10, 13, 10, A)],
    "animation": [("ellipse", 13, 9, 8, 8, A), ("line", 3, 9, 10, 9), ("line", 5, 13, 11, 13), ("line", 3, 17, 10, 17)],
    "close": [("line", 6, 6, 18, 18), ("line", 18, 6, 6, 18)],
}


def _color(name, colors):
    if name == A:
        return QColor(colors.get("accent") or colors.get("gold") or "#E8384F")
    return QColor(colors.get("icon") or colors.get("fg") or "#000000")


def paint(painter, key, rect, colors):
    items = SHAPES.get(key) or SHAPES["new"]
    s = min(rect.width(), rect.height()) / 24.0
    ox = rect.x() + (rect.width() - 24 * s) / 2
    oy = rect.y() + (rect.height() - 24 * s) / 2
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(ox, oy)
    painter.scale(s, s)
    for item in items:
        kind = item[0]
        accent = item[-1] if isinstance(item[-1], str) or item[-1] is None else None
        col = _color(accent, colors)
        pen = QPen(col, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "line":
            painter.drawLine(QPointF(item[1], item[2]), QPointF(item[3], item[4]))
        elif kind == "dash":
            p = QPen(pen)
            p.setStyle(Qt.PenStyle.DashLine)
            p.setWidthF(1.2)
            painter.setPen(p)
            painter.drawLine(QPointF(item[1], item[2]), QPointF(item[3], item[4]))
        elif kind in ("rect", "rrect"):
            r = QRectF(item[1], item[2], item[3], item[4])
            if accent == A and kind == "rect":
                fill = QColor(col)
                fill.setAlpha(90)
                painter.setBrush(fill)
            if kind == "rrect":
                painter.drawRoundedRect(r, 2.2, 2.2)
            else:
                painter.drawRect(r)
        elif kind == "ellipse":
            if accent == A:
                fill = QColor(col)
                fill.setAlpha(90)
                painter.setBrush(fill)
            painter.drawEllipse(QRectF(item[1], item[2], item[3], item[4]))
        elif kind == "dot":
            painter.setBrush(col)
            painter.drawEllipse(QPointF(item[1], item[2]), 1.1, 1.1)
        elif kind in ("poly", "poly_open"):
            path = QPainterPath(QPointF(*item[1][0]))
            for pt in item[1][1:]:
                path.lineTo(QPointF(*pt))
            if kind == "poly":
                path.closeSubpath()
                if accent == A:
                    fill = QColor(col)
                    fill.setAlpha(110)
                    painter.setBrush(fill)
            painter.drawPath(path)
        elif kind == "arc":
            painter.drawArc(QRectF(item[1], item[2], item[3], item[4]), int(item[5] * 16), int(item[6] * 16))
        elif kind == "star":
            cx, cy, r = item[1], item[2], item[3]
            path = QPainterPath(QPointF(cx, cy - r))
            for px, py in ((cx + r * 0.22, cy - r * 0.22), (cx + r, cy), (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
                           (cx - r * 0.22, cy + r * 0.22), (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)):
                path.lineTo(QPointF(px, py))
            path.closeSubpath()
            fill = QColor(col)
            fill.setAlpha(150 if accent == A else 60)
            painter.setBrush(fill)
            painter.drawPath(path)
        elif kind == "text":
            f = QFont()
            f.setPointSizeF(item[4])
            f.setBold(True)
            painter.setFont(f)
            painter.drawText(QRectF(item[1] - 12, item[2] - 14, 24, 18), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom), item[3])
    painter.restore()


def pixmap(key, size, colors, ratio=1.0):
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint(p, key, QRectF(0, 0, size, size), colors)
    p.end()
    return pm


def icon(key, colors, size=32):
    ic = QIcon()
    for s in (16, 20, 24, 32, 48):
        ic.addPixmap(pixmap(key, s, colors, 2.0))
    return ic


def app_icon_path():
    pkg = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(pkg)
    grand = os.path.dirname(parent)
    roots = []
    for item in (
        os.environ.get("MATRYOSHKA_OFFICE_ROOT"),
        grand,
        parent,
        os.path.dirname(os.path.dirname(os.path.abspath(sys.executable))),
        os.path.dirname(os.path.abspath(sys.executable)),
    ):
        if item and item not in roots:
            roots.append(item)
    ico = []
    svg = []
    for base in roots:
        ico.append(os.path.join(base, "matryoshka-office.ico"))
        ico.append(os.path.join(base, "windows", "matryoshka-office.ico"))
        svg.append(os.path.join(base, "share", "matryoshka-office.svg"))
    svg.append("/usr/share/icons/hicolor/scalable/apps/matryoshka-office.svg")
    order = (ico + svg) if sys.platform == "win32" else (svg + ico)
    for path in order:
        if os.path.isfile(path):
            return path
    return None


def app_icon():
    path = app_icon_path()
    if not path:
        return QIcon()
    ic = QIcon(path)
    if not ic.isNull():
        return ic
    return QIcon()
