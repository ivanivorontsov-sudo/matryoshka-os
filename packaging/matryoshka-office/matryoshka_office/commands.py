# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Поиск команд по названию (Ctrl+K), как палитра в современных редакторах."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout


def bind(window):
    shortcut = QShortcut(QKeySequence("Ctrl+K"), window)
    shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
    shortcut.activated.connect(lambda: Palette(window).exec())
    alt = QShortcut(QKeySequence("Ctrl+Shift+P"), window)
    alt.setContext(Qt.ShortcutContext.ApplicationShortcut)
    alt.activated.connect(lambda: Palette(window).exec())
    window._command_shortcuts = (shortcut, alt)
    return shortcut


def collect(window):
    items = []
    seen = set()
    bar = window.menuBar()
    for top in bar.actions():
        menu = top.menu()
        if menu is None:
            continue
        group = top.text().replace("&", "")
        for act in menu.actions():
            text = act.text().replace("&", "").strip()
            if not text or act.isSeparator() or text in seen:
                continue
            seen.add(text)
            items.append((text, group, act))
    return items


class Palette(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Команды")
        self.resize(520, 380)
        box = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Найти команду…")
        box.addWidget(self.search)
        self.list = QListWidget()
        box.addWidget(self.list, 1)
        self.items = collect(window)
        self.search.textChanged.connect(self._filter)
        self.list.itemActivated.connect(self._run)
        self._filter("")
        self.search.setFocus()

    def _filter(self, text):
        self.list.clear()
        needle = (text or "").casefold()
        for name, group, act in self.items:
            hay = (name + " " + group).casefold()
            if needle and needle not in hay:
                continue
            item = QListWidgetItem("%s  ·  %s" % (name, group))
            item.setData(Qt.ItemDataRole.UserRole, act)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.search.hasFocus():
            self.list.setFocus()
            self.list.keyPressEvent(event)
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._run(self.list.currentItem())
            return
        super().keyPressEvent(event)

    def _run(self, item):
        if item is None:
            return
        act = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if act is not None and act.isEnabled():
            act.trigger()
