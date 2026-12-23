# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Начальный экран «Файл»: шаблоны, недавние файлы и команды файла."""

import os

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSizePolicy, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import icons, recent, templates
from . import theme as T

KIND_COLOR = {"letter": "#2B5BA8", "book": "#1E7A46", "deck": "#C2462B"}
KIND_NAME = {"letter": "Документ", "book": "Книга", "deck": "Презентация"}


def thumb(kind, key, icon_key, w=150, h=110):
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    page = QRectF(18, 6, w - 36, h - 12) if kind != "deck" else QRectF(6, 16, w - 12, h - 32)
    p.setPen(QPen(QColor("#B9A9A0"), 1))
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(page, 4, 4)
    col = QColor(KIND_COLOR[kind])
    p.setBrush(col)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(QRectF(page.x(), page.y(), page.width(), 6))
    p.setBrush(QColor("#D8CCC6"))
    if key != "blank":
        y = page.y() + 16
        while y < page.bottom() - 30:
            p.drawRoundedRect(QRectF(page.x() + 10, y, page.width() * (0.75 if int(y) % 3 else 0.55), 4), 2, 2)
            y += 10
    colors = {"icon": "#3A1F24", "accent": KIND_COLOR[kind]}
    s = 30
    icons.paint(p, icon_key, QRectF(page.right() - s - 8, page.bottom() - s - 6, s, s), colors)
    p.end()
    return pm


class StartScreen(QWidget):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("StartScreen")
        self.window = window
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        nav = QWidget()
        nav.setObjectName("StartNav")
        nav.setFixedWidth(220)
        nb = QVBoxLayout(nav)
        nb.setContentsMargins(0, 12, 0, 12)
        nb.setSpacing(0)
        self.back = self._nav(nb, "undo", "Назад к документу", window.close_start)
        nb.addSpacing(8)
        self.nav_buttons = {}
        for key, ic, text, slot in (
            ("home", "home", "Главная", None),
            ("open", "open", "Открыть…", window._open),
            (None, None, None, None),
            ("save", "save", "Сохранить", window.save),
            ("saveas", "saveas", "Сохранить как…", window.save_as),
            ("autosave", "settings", "Автосохранение…", window.open_autosave_settings),
            ("pdf", "pdf", "Экспорт в PDF…", window.pdf),
            ("print", "print", "Печать…", window._print_any),
            (None, None, None, None),
            ("recover", "recover", "Восстановление", window._recover_dialog),
            ("compat", "compat", "Совместимость", window._compat),
            ("theme", "dark", "Сменить тему", window.toggle_theme),
            ("aicheck", "check", "Проверить ИИ", window.check_ai),
        ):
            if key is None:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                nb.addWidget(line)
                continue
            self.nav_buttons[key] = self._nav(nb, ic, text, slot or (lambda: None))
        nb.addStretch(1)
        brand = QLabel("Матрёшка Офис")
        brand.setObjectName("Hint")
        brand.setContentsMargins(18, 0, 0, 0)
        nb.addWidget(brand)
        row.addWidget(nav)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        main = QVBoxLayout(body)
        main.setContentsMargins(40, 28, 40, 24)
        main.setSpacing(14)
        title = QLabel("Добро пожаловать в Матрёшка Офис")
        title.setObjectName("StartTitle")
        main.addWidget(title)
        new_label = QLabel("Создать")
        new_label.setObjectName("Section")
        main.addWidget(new_label)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.cards = []
        for n, (kind, key, text, ic, _fn) in enumerate(templates.TEMPLATES):
            card = QToolButton()
            card.setObjectName("Card")
            card.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            card.setIcon(QIcon(thumb(kind, key, ic)))
            card.setIconSize(QSize(150, 110))
            card.setText("%s\n%s" % (text, KIND_NAME[kind]))
            card.setFixedSize(176, 170)
            card.setToolTip("%s — %s" % (text, KIND_NAME[kind].lower()))
            card.clicked.connect(lambda _c=False, k=kind, t=key: window.open_template(k, t))
            grid.addWidget(card, n // 5, n % 5)
            self.cards.append(card)
        grid.setColumnStretch(5, 1)
        main.addLayout(grid)
        head = QHBoxLayout()
        rec = QLabel("Недавние")
        rec.setObjectName("Section")
        head.addWidget(rec)
        head.addStretch(1)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Поиск по недавним")
        self.filter.setClearButtonEnabled(True)
        self.filter.setMaximumWidth(320)
        self.filter.textChanged.connect(self.refresh)
        head.addWidget(self.filter)
        main.addLayout(head)
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["Имя", "Папка", "Открыт"])
        self.list.setRootIsDecorated(False)
        self.list.setColumnWidth(0, 320)
        self.list.setColumnWidth(1, 460)
        self.list.setMinimumHeight(200)
        self.list.itemActivated.connect(self._activate)
        self.list.itemDoubleClicked.connect(self._activate)
        main.addWidget(self.list, 1)
        self.empty = QLabel("Здесь появятся файлы, которые вы откроете или сохраните.")
        self.empty.setObjectName("Hint")
        main.addWidget(self.empty)
        scroll.setWidget(body)
        row.addWidget(scroll, 1)
        self.refresh()

    def _nav(self, box, ic, text, slot):
        b = QToolButton()
        b.setText(text)
        b.setIcon(icons.icon(ic, T.current()))
        b.setIconSize(QSize(20, 20))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        b.setMinimumWidth(220)
        b._icon_key = ic
        b.clicked.connect(lambda _c=False: slot())
        box.addWidget(b)
        return b

    def refresh(self, *_):
        needle = (self.filter.text() or "").casefold()
        self.list.clear()
        shown = 0
        for it in recent.items():
            path = it["path"]
            name = os.path.basename(path)
            if needle and needle not in path.casefold():
                continue
            item = QTreeWidgetItem([name, os.path.dirname(path), it.get("opened", "")])
            kind = it.get("kind") or "letter"
            item.setIcon(0, icons.icon({"letter": "page", "book": "sheet", "deck": "slide"}[kind],
                                       {"icon": T.current()["icon"], "accent": KIND_COLOR[kind]}))
            item.setData(0, Qt.ItemDataRole.UserRole, path)
            self.list.addTopLevelItem(item)
            shown += 1
        self.empty.setVisible(shown == 0)
        self.back.setVisible(self.window.has_document())

    def _activate(self, item, *_):
        path = item.data(0, Qt.ItemDataRole.UserRole)
        if path:
            self.window.open_file(path)

    def retint(self):
        for b in self.findChildren(QToolButton):
            key = getattr(b, "_icon_key", None)
            if key:
                b.setIcon(icons.icon(key, T.current()))
        self.refresh()
