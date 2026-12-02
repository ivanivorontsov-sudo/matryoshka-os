# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Светлая и тёмная темы «Матрёшка». Контраст текста не ниже WCAG AA (4.5:1)."""

import json
import os

from PyQt6.QtGui import QColor, QPalette

CONF = os.path.join(os.path.expanduser("~"), ".config", "matryoshka", "office-ui.json")

DARK = {
    "name": "dark",
    "bg": "#2A0F14",
    "bg_alt": "#3A1820",
    "bg_bar": "#4A1520",
    "bg_desk": "#3A2A2E",
    "fg": "#FFF8E8",
    "fg_muted": "#F0C9A8",
    "gold": "#FFC94A",
    "red": "#E8384F",
    "paper": "#FFF8EE",
    "ink": "#2A1418",
    "input_bg": "#FFF8EE",
    "input_fg": "#2A1418",
    "border": "#D4A0A8",
    "sel_bg": "#B81D32",
    "sel_fg": "#FFF8E8",
    "tab_sel_bg": "#FFC94A",
    "tab_sel_fg": "#2A0F14",
    "grid": "#D9C6B8",
    "disabled": "#E0B8B0",
    "hover": "#C42A40",
    "link": "#1A4FA0",
    "tooltip_bg": "#FFF8EE",
    "tooltip_fg": "#2A1418",
    "log_tool": "#7A2030",
    "scroll": "#6A3038",
}

LIGHT = {
    "name": "light",
    "bg": "#F5EDE4",
    "bg_alt": "#FFF8EE",
    "bg_bar": "#F0E0D4",
    "bg_desk": "#D9CFC8",
    "fg": "#2A1418",
    "fg_muted": "#5A3038",
    "gold": "#C48A10",
    "red": "#B81D32",
    "paper": "#FFFCF7",
    "ink": "#2A1418",
    "input_bg": "#FFFFFF",
    "input_fg": "#2A1418",
    "border": "#8A5A58",
    "sel_bg": "#B81D32",
    "sel_fg": "#FFF8E8",
    "tab_sel_bg": "#C48A10",
    "tab_sel_fg": "#2A0F14",
    "grid": "#C4B0A4",
    "disabled": "#6A4038",
    "hover": "#E8384F",
    "link": "#0B3A8A",
    "tooltip_bg": "#2A1418",
    "tooltip_fg": "#FFF8E8",
    "log_tool": "#7A2030",
    "scroll": "#A07070",
}

_CURRENT = dict(DARK)


def current():
    return _CURRENT


def name():
    return _CURRENT.get("name") or "dark"


def load():
    choice = "dark"
    if os.path.exists(CONF):
        try:
            choice = json.load(open(CONF, encoding="utf-8")).get("theme") or "dark"
        except Exception:
            choice = "dark"
    apply(choice)
    return name()


def save(choice=None):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    fd = os.open(CONF, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"theme": choice or name()}, f, ensure_ascii=False)


def apply(choice):
    global _CURRENT
    _CURRENT = dict(LIGHT if choice == "light" else DARK)
    return _CURRENT


def text_pairs(colors=None):
    c = colors or _CURRENT
    return [
        (c["fg"], c["bg"]),
        (c["fg"], c["bg_alt"]),
        (c["fg"], c["bg_bar"]),
        (c["fg_muted"], c["bg"]),
        (c["fg_muted"], c["bg_alt"]),
        (c["fg_muted"], c["bg_bar"]),
        (c["input_fg"], c["input_bg"]),
        (c["ink"], c["paper"]),
        (c["sel_fg"], c["sel_bg"]),
        (c["tab_sel_fg"], c["tab_sel_bg"]),
        (c["disabled"], c["bg"]),
        (c["disabled"], c["bg_bar"]),
        (c["tooltip_fg"], c["tooltip_bg"]),
        (c["log_tool"], c["input_bg"]),
    ]


def _channel(v):
    v = v / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(color):
    h = color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a, b):
    x, y = luminance(a), luminance(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def palette(colors=None):
    c = colors or _CURRENT
    pal = QPalette()
    roles = {
        QPalette.ColorRole.Window: c["bg"],
        QPalette.ColorRole.WindowText: c["fg"],
        QPalette.ColorRole.Base: c["input_bg"],
        QPalette.ColorRole.AlternateBase: c["bg_alt"],
        QPalette.ColorRole.Text: c["input_fg"],
        QPalette.ColorRole.Button: c["bg_alt"],
        QPalette.ColorRole.ButtonText: c["fg"],
        QPalette.ColorRole.BrightText: c["gold"],
        QPalette.ColorRole.ToolTipBase: c["tooltip_bg"],
        QPalette.ColorRole.ToolTipText: c["tooltip_fg"],
        QPalette.ColorRole.Highlight: c["sel_bg"],
        QPalette.ColorRole.HighlightedText: c["sel_fg"],
        QPalette.ColorRole.PlaceholderText: c["fg_muted"] if c["name"] == "light" else c["fg_muted"],
        QPalette.ColorRole.Link: c["link"],
    }
    for role, hexcol in roles.items():
        pal.setColor(role, QColor(hexcol))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(c["disabled"]))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(c["disabled"]))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(c["disabled"]))
    return pal


def qss(colors=None):
    c = colors or _CURRENT
    return """
QWidget {{ background: {bg}; color: {fg}; }}
QMainWindow, QDialog, QDockWidget, QFrame, QStackedWidget, QSplitter {{ background: {bg}; color: {fg}; }}
QLabel, QCheckBox, QRadioButton, QGroupBox, QProgressBar {{ color: {fg}; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; }}
QMenuBar, QMenu, QToolBar, QStatusBar, QDockWidget::title {{ background: {bg_bar}; color: {fg}; }}
QMenuBar::item {{ color: {fg}; background: transparent; padding: 4px 8px; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {sel_bg}; color: {sel_fg}; }}
QMenu::item {{ color: {fg}; padding: 4px 18px; }}
QMenu::item:disabled {{ color: {disabled}; }}
QMenu::separator {{ height: 1px; background: {border}; margin: 4px 8px; }}
QToolBar QLabel {{ color: {fg}; background: transparent; }}
QToolButton, QPushButton {{ background: {bg_alt}; color: {fg}; border: 1px solid {border}; border-radius: 8px; padding: 6px 10px; }}
QPushButton:hover, QToolButton:hover {{ background: {hover}; color: {sel_fg}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {disabled}; border-color: {disabled}; }}
QLineEdit, QComboBox, QFontComboBox, QAbstractSpinBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit,
QTextBrowser, QListWidget, QTreeWidget, QListView, QTreeView, QAbstractItemView {{
  background: {input_bg}; color: {input_fg}; border: 1px solid {border}; border-radius: 6px; padding: 4px;
  selection-background-color: {sel_bg}; selection-color: {sel_fg};
}}
QComboBox QAbstractItemView, QFontComboBox QAbstractItemView {{
  background: {input_bg}; color: {input_fg}; selection-background-color: {sel_bg}; selection-color: {sel_fg};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QTabWidget::pane {{ border: 1px solid {border}; background: {bg}; }}
QTabBar::tab {{ background: {bg_bar}; color: {fg}; padding: 8px 14px; margin-right: 2px; }}
QTabBar::tab:selected {{ background: {tab_sel_bg}; color: {tab_sel_fg}; }}
QTabBar::tab:hover {{ background: {hover}; color: {sel_fg}; }}
QHeaderView::section {{ background: {tab_sel_bg}; color: {tab_sel_fg}; padding: 4px; border: none; }}
QTableWidget, QTableView {{ background: {paper}; color: {ink}; gridline-color: {grid};
  selection-background-color: #F6D98A; selection-color: {ink}; }}
QScrollBar:vertical, QScrollBar:horizontal {{ background: {bg}; border: none; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: {scroll}; min-height: 24px; min-width: 24px; border-radius: 5px; }}
QSlider::groove:horizontal {{ height: 6px; background: {border}; border-radius: 3px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0; background: {gold}; border-radius: 8px; }}
QToolTip {{ background: {tooltip_bg}; color: {tooltip_fg}; border: 1px solid {border}; padding: 4px; }}
QProgressBar {{ border: 1px solid {border}; border-radius: 6px; text-align: center; color: {fg}; background: {bg_alt}; }}
QProgressBar::chunk {{ background: {gold}; }}
QSplitter::handle {{ background: {border}; }}
QMessageBox, QInputDialog, QColorDialog, QFileDialog {{ background: {bg}; color: {fg}; }}
QInputDialog QLabel, QMessageBox QLabel {{ color: {fg}; background: transparent; }}
QStatusBar::item {{ border: none; }}
""".format(**c)


def ribbon_qss(which="top"):
    c = _CURRENT
    bg = c["bg_alt"] if which == "top" else c["bg"]
    return ("QToolBar { background: %s; color: %s; spacing: 4px; padding: 3px; }"
            " QToolButton { min-width: 26px; color: %s; background: %s; border: 1px solid %s; }"
            " QLabel, QCheckBox { color: %s; background: transparent; }") % (
        bg, c["fg"], c["fg"], bg, c["border"], c["fg"])


def apply_to(widget, choice=None):
    if choice:
        apply(choice)
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is not None:
        app.setPalette(palette())
        app.setStyleSheet(qss())
    if widget is not None:
        widget.setStyleSheet(qss())
    return name()
