# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Лента с вкладками и группами, панель быстрого доступа и строка состояния со счётчиками и масштабом."""

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy, QSlider, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget,
)

from . import icons
from . import theme as T


def _tool(key, text, tip="", big=False):
    b = QToolButton()
    b.setObjectName("Big" if big else "Small")
    b.setText(text)
    b.setToolTip(tip or text)
    b.setAutoRaise(True)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    b._icon_key = key
    if big:
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setIconSize(QSize(32, 32))
        b.setMinimumWidth(52)
        b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
    else:
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon if text else Qt.ToolButtonStyle.ToolButtonIconOnly)
        b.setIconSize(QSize(16, 16))
        b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
    if key:
        b.setIcon(icons.icon(key, T.current()))
    return b


class Group(QFrame):
    def __init__(self, ribbon, page, title):
        super().__init__()
        self.setObjectName("RibbonGroup")
        self.ribbon = ribbon
        self.page = page
        self.title = title
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 2, 4, 0)
        outer.setSpacing(0)
        self.row = QHBoxLayout()
        self.row.setSpacing(2)
        outer.addLayout(self.row, 1)
        caption = QLabel(title)
        caption.setObjectName("GroupTitle")
        caption.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(caption)
        self._column = None
        self._slots = 0

    def _register(self, button, text, slot, shortcut=None):
        act = QAction(text, button)
        if slot is not None:
            act.triggered.connect(lambda _c=False: slot())
            button.clicked.connect(lambda _c=False: slot())
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        self.ribbon.actions.append((text, "%s · %s" % (self.page.title, self.title), act))
        return button

    def big(self, key, text, slot=None, tip="", menu=None):
        b = _tool(key, text.replace(" ", "\n", 1) if len(text) > 11 and " " in text else text, tip or text, big=True)
        if menu is not None:
            b.setMenu(menu)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.row.addWidget(b)
        self._column = None
        return self._register(b, text, slot)

    def _col(self):
        if self._column is None or self._slots >= 3:
            box = QVBoxLayout()
            box.setSpacing(1)
            box.setContentsMargins(0, 0, 0, 0)
            self.row.addLayout(box)
            self._column = box
            self._slots = 0
        return self._column

    def small(self, key, text, slot=None, tip="", menu=None, label=True):
        b = _tool(key, text if label else "", tip or text)
        if menu is not None:
            b.setMenu(menu)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._col().addWidget(b)
        self._slots += 1
        return self._register(b, text, slot)

    def glyph(self, text, tip, slot, bold=False, italic=False, underline=False):
        b = QToolButton()
        b.setObjectName("Glyph")
        b.setText(text)
        b.setToolTip(tip)
        b.setAutoRaise(True)
        f = b.font()
        f.setBold(bold)
        f.setItalic(italic)
        f.setUnderline(underline)
        b.setFont(f)
        b._icon_key = None
        return self._register(b, tip, slot)

    def line(self, *widgets):
        row = QHBoxLayout()
        row.setSpacing(2)
        row.setContentsMargins(0, 0, 0, 0)
        for w in widgets:
            row.addWidget(w)
        row.addStretch(1)
        self._col().addLayout(row)
        self._slots += 1
        return row

    def widget(self, w):
        self.row.addWidget(w)
        self._column = None
        return w


class Page(QWidget):
    def __init__(self, ribbon, title, context=None):
        super().__init__()
        self.ribbon = ribbon
        self.title = title
        self.context = context
        self.box = QHBoxLayout(self)
        self.box.setContentsMargins(6, 4, 6, 2)
        self.box.setSpacing(0)
        self.box.addStretch(1)
        self.groups = []

    def group(self, title):
        g = Group(self.ribbon, self, title)
        if self.groups:
            sep = QFrame()
            sep.setObjectName("GroupSep")
            sep.setFrameShape(QFrame.Shape.VLine)
            self.box.insertWidget(self.box.count() - 1, sep)
        self.box.insertWidget(self.box.count() - 1, g)
        self.groups.append(g)
        return g


class Ribbon(QWidget):
    file_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Ribbon")
        self.actions = []
        self.pages = []
        self.tab_buttons = []
        self.contexts = {}
        self.collapsed = False
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("RibbonTabs")
        self.tabs_box = QHBoxLayout(bar)
        self.tabs_box.setContentsMargins(6, 0, 6, 0)
        self.tabs_box.setSpacing(2)
        self.file_btn = QToolButton()
        self.file_btn.setObjectName("FileButton")
        self.file_btn.setText("Начало")
        self.file_btn.setToolTip("Начальный экран: создать, открыть, недавние, сохранить, экспорт")
        self.file_btn.clicked.connect(self.file_clicked.emit)
        self.tabs_box.addWidget(self.file_btn)
        self.tabs_box.addStretch(1)
        box.addWidget(bar)
        self.stack = QStackedWidget()
        self.stack.setObjectName("RibbonPanel")
        self.scroll = QScrollArea()
        self.scroll.setObjectName("RibbonPanel")
        self.scroll.setWidget(self.stack)
        self.scroll.setWidgetResizable(False)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setFixedHeight(120)
        box.addWidget(self.scroll)

    def add_tab(self, title, context=None):
        page = Page(self, title, context)
        self.pages.append(page)
        self.stack.addWidget(page)
        b = QToolButton()
        b.setObjectName("CtxTab" if context else "RibbonTab")
        b.setText(title)
        b.setCheckable(True)
        b.setAutoRaise(True)
        idx = len(self.pages) - 1
        b.clicked.connect(lambda _c=False, i=idx: self.select(i))
        b.mouseDoubleClickEvent = lambda _e: self.toggle_collapsed()
        self.tabs_box.insertWidget(self.tabs_box.count() - 1, b)
        self.tab_buttons.append(b)
        if context:
            self.contexts.setdefault(context, []).append(idx)
            b.hide()
        if len(self.pages) == 1:
            self.select(0)
        return page

    def _fit(self):
        page = self.stack.currentWidget()
        if page is None:
            return
        view = self.scroll.viewport()
        need = page.sizeHint().width()
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if need > self.scroll.width() else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stack.setFixedSize(max(self.scroll.width(), need), max(80, view.height()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def showEvent(self, event):
        super().showEvent(event)
        self._fit()

    def select(self, index):
        if not (0 <= index < len(self.pages)):
            return
        self.stack.setCurrentIndex(index)
        self._fit()
        for i, b in enumerate(self.tab_buttons):
            b.setChecked(i == index)
        if self.collapsed:
            self.toggle_collapsed()

    def current_title(self):
        return self.pages[self.stack.currentIndex()].title if self.pages else ""

    def tab_titles(self, visible_only=True):
        return [p.title for p, b in zip(self.pages, self.tab_buttons) if not visible_only or not b.isHidden()]

    def set_context(self, key, on):
        changed = False
        for idx in self.contexts.get(key, []):
            b = self.tab_buttons[idx]
            if b.isHidden() == bool(on):
                changed = True
            b.setVisible(bool(on))
            if not on and self.stack.currentIndex() == idx:
                self.select(0)
        return changed

    def context_on(self, key):
        return any(not self.tab_buttons[i].isHidden() for i in self.contexts.get(key, []))

    def toggle_collapsed(self):
        self.collapsed = not self.collapsed
        self.scroll.setVisible(not self.collapsed)

    def retint(self):
        c = T.current()
        for b in self.findChildren(QToolButton):
            key = getattr(b, "_icon_key", None)
            if key:
                b.setIcon(icons.icon(key, c))


class QuickBar(QWidget):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("QuickBar")
        self.window = window
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 3, 8, 3)
        row.setSpacing(2)
        self.buttons = {}
        for key, tip, slot in (("save", "Сохранить (Ctrl+S)", window.save),
                               ("undo", "Отменить (Ctrl+Z)", window.undo),
                               ("redo", "Повторить (Ctrl+Y)", window.redo),
                               ("print", "Печать", window._print_any),
                               ("pdf", "Экспорт PDF", window.pdf)):
            b = _tool(key, "", tip)
            b.setObjectName("Quick")
            b.clicked.connect(lambda _c=False, s=slot: s())
            row.addWidget(b)
            self.buttons[key] = b
        self.title = QLabel("")
        self.title.setObjectName("DocTitle")
        row.addSpacing(12)
        row.addWidget(self.title)
        row.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("CommandSearch")
        self.search.setPlaceholderText("Поиск команд и действий  (Ctrl+K)")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(320)
        self.search.setMaximumWidth(460)
        self.search.returnPressed.connect(lambda: window._commands(self.search.text()))
        self.search.mousePressEvent = lambda _e: window._commands(self.search.text())
        row.addWidget(self.search)
        row.addStretch(1)
        self.view_btn = QToolButton()
        self.view_btn.setObjectName("Quick")
        self.view_btn.setText("Просмотр")
        self.view_btn.setToolTip("Режим просмотра без панелей правки (F9)")
        self.view_btn.clicked.connect(window.toggle_view_mode)
        row.addWidget(self.view_btn)
        for key, tip, slot in (("dark", "Сменить тему: светлая / тёмная", window.toggle_theme),
                               ("panel", "Показать или скрыть помощника ИИ", window.toggle_assistant)):
            b = _tool(key, "", tip)
            b.setObjectName("Quick")
            b.clicked.connect(lambda _c=False, s=slot: s())
            row.addWidget(b)
            self.buttons[key] = b

    def retint(self):
        for b in self.buttons.values():
            b.setIcon(icons.icon(b._icon_key, T.current()))


class StatusPanel(QWidget):
    zoom_changed = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("StatusPanel")
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(6)
        self.counters = QLabel("")
        self.counters.setObjectName("Counters")
        row.addWidget(self.counters)
        self.save_state = QToolButton()
        self.save_state.setObjectName("SaveState")
        self.save_state.setAutoRaise(True)
        self.save_state.setToolTip("Автосохранение: нажмите, чтобы сменить режим")
        self.save_state.setText("Автосохранение")
        row.addWidget(self.save_state)
        row.addSpacing(16)
        self.minus = QToolButton()
        self.minus.setText("−")
        self.minus.setAutoRaise(True)
        self.minus.setToolTip("Уменьшить масштаб")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(25, 300)
        self.slider.setValue(100)
        self.slider.setFixedWidth(140)
        self.slider.setToolTip("Масштаб")
        self.plus = QToolButton()
        self.plus.setText("+")
        self.plus.setAutoRaise(True)
        self.plus.setToolTip("Увеличить масштаб")
        self.percent = QToolButton()
        self.percent.setText("100%")
        self.percent.setAutoRaise(True)
        self.percent.setToolTip("Сбросить масштаб до 100%")
        self.percent.setMinimumWidth(52)
        for w in (self.minus, self.slider, self.plus, self.percent):
            row.addWidget(w)
        self.minus.clicked.connect(lambda: self.slider.setValue(self.slider.value() - 10))
        self.plus.clicked.connect(lambda: self.slider.setValue(self.slider.value() + 10))
        self.percent.clicked.connect(lambda: self.slider.setValue(100))
        self.slider.valueChanged.connect(self._moved)

    def _moved(self, v):
        self.percent.setText("%d%%" % v)
        self.zoom_changed.emit(v)

    def set_zoom(self, percent):
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(percent)))
        self.slider.blockSignals(False)
        self.percent.setText("%d%%" % int(round(percent)))

    def set_counters(self, text):
        self.counters.setText(text)

    def set_save_state(self, text):
        self.save_state.setText(text)


def menu(parent, items):
    m = QMenu(parent)
    for item in items:
        if item is None:
            m.addSeparator()
            continue
        text, slot = item
        if isinstance(slot, list):
            sub = menu(m, slot)
            sub.setTitle(text)
            m.addMenu(sub)
        else:
            m.addAction(text, slot)
    return m
