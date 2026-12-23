# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Окна «Письма», «Таблиц» и «Презентаций». Тёмная вишня и золото — как тема «Матрёшка»."""

import json
import os
import sys

from PyQt6.QtCore import QRectF, QSize, Qt, QObject, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QColor, QFont, QKeySequence, QPen, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFileDialog, QFormLayout, QFrame,
    QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QRadioButton, QScrollArea,
    QSplitter, QSpinBox, QStackedWidget, QStatusBar, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QTextEdit, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from . import ai
from .session import Session, new, open_path
from .assistant import AiDock

from . import theme as T

BG = T.DARK["bg"]
PAPER = T.DARK["paper"]
INK = T.DARK["ink"]
GOLD = T.DARK["gold"]
RED = T.DARK["red"]


def QSS():
    return T.qss()


def colors():
    return T.current()


def font():
    from . import fonts as F
    F.register_qt_fonts()
    available = QFont().family()
    for name in ("Liberation Sans", "PT Sans", "DejaVu Sans"):
        if QFont(name).exactMatch() or name:
            return QFont(name, 11)
    return QFont(available, 11)


def target(doc):
    inner = getattr(doc, "inner", doc)
    return inner


class Bound:
    @property
    def session(self):
        return getattr(self, "own_session", None) or self.window.session


class ChatWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)
    switched = pyqtSignal(str)

    def __init__(self, session, prompt, prov, cancel, timeout=45, settings=None):
        super().__init__()
        self._session = session
        self._prompt = prompt
        self._prov = prov
        self._cancel = cancel
        self._timeout = timeout
        self._settings = settings

    def run(self):
        try:
            reply = self._session.complete(self._prompt, prov=self._prov, cancel=self._cancel, timeout=self._timeout,
                                           settings=self._settings,
                                           on_switch=lambda item: self.switched.emit(item.get("name") or item.get("id")))
            self.finished.emit(reply)
        except ai.Cancelled:
            self.failed.emit("запрос отменён")
        except ai.AiError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(ai.explain(getattr(exc, "cause", None) or exc, self._prov))


class CheckWorker(QObject):
    done = pyqtSignal(str)

    def __init__(self, settings, prov_id):
        super().__init__()
        self._settings = settings
        self._prov_id = prov_id

    def run(self):
        try:
            self.done.emit(ai.check_report(ai.check(self._settings, self._prov_id)))
        except Exception as exc:
            self.done.emit("Проверка не удалась: %s" % ai.explain(exc))


class LetterView(Bound, QScrollArea):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.loading = False
        self.setWidgetResizable(True)
        self.setStyleSheet("QScrollArea { background: #1A0A0E; border: none; }")
        self.page = QWidget()
        self.page.setStyleSheet("background: %s; color: %s;" % (PAPER, INK))
        self.box = QVBoxLayout(self.page)
        self.box.setContentsMargins(48, 28, 48, 36)
        self.setWidget(self.page)
        self.reload()

    def reload(self):
        self.loading = True
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        doc = target(self.session.doc)
        info = doc.structure()
        if info["headers"] and info["headers"][0]:
            band = QLabel(info["headers"][0])
            band.setStyleSheet("color:#8A4050; border-bottom: 1px solid #E4D3C4; padding-bottom: 6px;")
            self.box.addWidget(band)
        sections = info["sections"]
        if len(sections) > 1 or (sections and sections[-1]["columns"] > 1):
            bits = []
            for section in sections:
                orient = "альбомная" if section["orientation"] == "landscape" else "книжная"
                bits.append("раздел %d: %s, колонок %d" % (section["index"] + 1, orient, section["columns"]))
            self.box.addWidget(QLabel(" · ".join(bits)))
        links = {item["paragraph"]: item for item in info["hyperlinks"]}
        for kind, index in doc.iter_blocks():
            if kind == "p":
                self._paragraph(index, info["paragraphs"][index], links.get(index))
            else:
                self._table(index, info["tables"][index])
        if info["footnotes"]:
            line = QFrame()
            line.setFrameShape(QFrame.Shape.HLine)
            self.box.addWidget(line)
            for note in info["footnotes"]:
                self.box.addWidget(QLabel("%s. %s" % (note["id"], note["text"])))
        if info["footers"] and any(info["footers"]):
            foot = QLabel(next(x for x in info["footers"] if x))
            foot.setStyleSheet("color:#8A4050; border-top: 1px solid #E4D3C4; padding-top: 6px;")
            self.box.addWidget(foot)
        self.box.addStretch(1)
        self.loading = False

    def _paragraph(self, index, para, link):
        edit = QTextEdit()
        edit.setPlainText(para["text"])
        size = 22 if str(para.get("style") or "").startswith("Heading") or para.get("style") == "Title" else 12
        weight = QFont.Weight.Bold if para.get("fonts") and para["fonts"][0].get("bold") else QFont.Weight.Normal
        from .wstyles import real_family
        family = real_family((para.get("fonts") or [{}])[0].get("name") or "Liberation Serif")
        edit.setFont(QFont(family, size, weight))
        edit.setStyleSheet("QTextEdit { background: transparent; border: none; color: %s; }" % ("#0563C1" if link else INK))
        edit.setFixedHeight(int(max(36, size + 28 + para["text"].count("\n") * (size + 6))))
        edit.textChanged.connect(lambda i=index, w=edit: self._typed(i, w))
        self.box.addWidget(edit)
        if link and link.get("url"):
            cap = QLabel(link["url"])
            cap.setStyleSheet("color:#0563C1;")
            self.box.addWidget(cap)

    def _typed(self, index, widget):
        if self.loading:
            return
        doc = target(self.session.doc)
        if doc.paragraph_text(index) == widget.toPlainText():
            return
        doc.set_paragraph_text(index, widget.toPlainText())

    def _table(self, index, table):
        rows = table["rows"] or [[""]]
        grid = QTableWidget(len(rows), len(rows[0]))
        grid.setStyleSheet("QTableWidget { border: 2px solid #4A1520; background: white; }")
        covered = set()
        for merge in table["merges"]:
            grid.setSpan(merge["r1"], merge["c1"], merge["r2"] - merge["r1"] + 1, merge["c2"] - merge["c1"] + 1)
            for r in range(merge["r1"], merge["r2"] + 1):
                for c in range(merge["c1"], merge["c2"] + 1):
                    if (r, c) != (merge["r1"], merge["c1"]):
                        covered.add((r, c))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                if (r, c) in covered:
                    continue
                item = QTableWidgetItem(value)
                if r == 0:
                    item.setBackground(QBrush(QColor(GOLD)))
                grid.setItem(r, c, item)
        grid.resizeRowsToContents()
        grid.setMinimumHeight(min(280, 36 + 32 * len(rows)))
        grid.itemChanged.connect(lambda item, t=index: self._cell(t, item))
        self.box.addWidget(grid)

    def _cell(self, table, item):
        if self.loading:
            return
        target(self.session.doc).set_cell(table, item.row(), item.column(), item.text())


class BookView(Bound, QWidget):
    """Книга: строка формул, диаграммы своим движком, листы на SheetGrid (без потолка в 40 строк)."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.loading = False
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.addr = QLabel("A1")
        self.addr.setMinimumWidth(56)
        self.addr.setStyleSheet("color: #FFC94A; font-weight: bold;")
        bar.addWidget(self.addr)
        fx = QLabel("Формула")
        fx.setStyleSheet("color: #FFF4E0;")
        bar.addWidget(fx)
        self.formula = QLineEdit()
        self.formula.returnPressed.connect(self._apply_formula)
        bar.addWidget(self.formula, 1)
        self.data_button = QToolButton()
        self.data_button.setText("Ещё")
        self.data_button.setToolTip("Сводные, дубликаты, сортировка по списку, аудит, анализ данных")
        self.data_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.data_button.setObjectName("Big")
        self.data_button.setMenu(self._data_menu())
        self.data_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        from . import icons
        self.data_button.setIcon(icons.icon("data", T.current()))
        self.data_button.setIconSize(QSize(32, 32))
        self.data_button._icon_key = "data"
        layout.addLayout(bar)
        self.chart_host = QHBoxLayout()
        layout.addLayout(self.chart_host)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.grids = {}
        self.reload()
        self.tabs.currentChanged.connect(self._tab)
        self.retint()

    def retint(self):
        c = colors()
        self.addr.setStyleSheet("color: %s; font-weight: bold;" % c["ctx_fg"])
        for child in self.findChildren(QLabel):
            if child is self.addr:
                continue
            if child.text() == "Формула":
                child.setStyleSheet("color: %s;" % c["fg"])

    def _tab(self, index):
        if index < 0 or self.loading:
            return
        self._show_chart(target(self.session.doc), self.tabs.tabText(index))

    def reload(self):
        from .sheetview import SheetGrid
        self.loading = True
        current = self.tabs.currentIndex()
        self.tabs.clear()
        self.grids = {}
        doc = target(self.session.doc)
        try:
            doc.evaluate()
        except Exception:
            pass
        for name in doc.wb.sheetnames:
            ws = doc.wb[name]
            if not hasattr(ws, "iter_rows"):
                self.tabs.addTab(QLabel("Лист-диаграмма «%s»" % name), name)
                continue
            grid = SheetGrid(self, doc, name)
            grid.selectionModel().currentChanged.connect(lambda cur, _prev, sheet=name: self._focus(sheet, cur.row(), cur.column()))
            grid.selectionModel().selectionChanged.connect(lambda *_a: self._report())
            self.grids[name] = grid
            self.tabs.addTab(grid, name)
        if 0 <= current < self.tabs.count():
            self.tabs.setCurrentIndex(current)
        self._show_chart(doc, self.tabs.tabText(max(0, self.tabs.currentIndex())))
        self.loading = False

    def run(self, fn):
        """Правка книги из меню: шаг отмены, пересчёт, перерисовка, итог в строке состояния."""
        try:
            self.session.snapshot()
            msg = fn()
        except (ValueError, KeyError, IndexError, RuntimeError) as exc:
            QMessageBox.warning(self, "Таблицы", str(exc))
            return
        self.reload()
        note = getattr(self.window, "note_edit", None)
        if note is not None:
            note()
        if self.window.statusBar() and msg:
            self.window.statusBar().showMessage(str(msg), 6000)

    def _show_chart(self, doc, name):
        from .sheetview import chart_images
        from PyQt6.QtGui import QPixmap
        while self.chart_host.count():
            item = self.chart_host.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if name not in doc.wb.sheetnames:
            return
        for img, w, h in chart_images(doc, name)[:4]:
            lab = QLabel()
            lab.setPixmap(QPixmap.fromImage(img))
            lab.setFixedSize(int(w), int(h))
            self.chart_host.addWidget(lab)
        if self.chart_host.count():
            self.chart_host.addStretch(1)

    def _report(self):
        counters = getattr(self.window, "set_counters", None)
        if counters is not None:
            counters(self, self.selection_stats())

    def _focus(self, sheet, row, col):
        self._report()
        if row < 0:
            return
        addr = "%s%d" % (_col(col + 1), row + 1)
        self.addr.setText(addr)
        cell = target(self.session.doc).wb[sheet]._cells.get((row + 1, col + 1))
        value = cell.value if cell is not None else None
        from .sheetplus import strip_prefixes
        self.formula.setText("" if value is None else strip_prefixes(str(value)))

    def current_sheet(self):
        return self._current()[1]

    def current_addr(self):
        grid, _sheet = self._current()
        if grid is None or not grid.currentIndex().isValid():
            return None
        cur = grid.currentIndex()
        return "%s%d" % (_col(cur.column() + 1), cur.row() + 1)

    def selected_cells(self):
        grid, sheet = self._current()
        if grid is None:
            return sheet, []
        idx = [i for i in grid.selectionModel().selectedIndexes() if i.isValid()] or ([grid.currentIndex()] if grid.currentIndex().isValid() else [])
        return sheet, sorted({(i.row() + 1, i.column() + 1) for i in idx})

    def format_selection(self, **fmt):
        sheet, cells = self.selected_cells()
        if not cells:
            return None
        doc = target(self.session.doc)

        def go():
            for r, c in cells[:20000]:
                doc.format_cell("%s%d" % (_col(c), r), sheet=sheet, **fmt)
            return "оформлено ячеек: %d" % len(cells)
        return self.run(go)

    def autosum(self):
        sheet, cells = self.selected_cells()
        if not cells:
            return None
        cols = sorted({c for _r, c in cells})
        last = max(r for r, _c in cells)
        first = min(r for r, _c in cells)
        doc = target(self.session.doc)
        if len(cells) == 1:
            r, c = cells[0]
            ws = doc.wb[sheet]
            top = r - 1
            while top >= 1 and isinstance(ws.cell(top, c).value, (int, float)):
                top -= 1
            if top == r - 1:
                return None
            ref = "%s%d" % (_col(c), r)
            return self.run(lambda: doc.set_formula(ref, "=SUM(%s%d:%s%d)" % (_col(c), top + 1, _col(c), r - 1), sheet=sheet))

        def go():
            for c in cols:
                doc.set_formula("%s%d" % (_col(c), last + 1), "=SUM(%s%d:%s%d)" % (_col(c), first, _col(c), last), sheet=sheet)
            return "итоги под %d столбц." % len(cols)
        return self.run(go)

    def selection_stats(self):
        sheet, cells = self.selected_cells()
        if not cells or sheet is None:
            return ""
        ws = target(self.session.doc).wb[sheet]
        nums = []
        count = 0
        for r, c in cells[:200000]:
            cell = ws._cells.get((r, c))
            v = cell.value if cell is not None else None
            if v is None or v == "":
                continue
            count += 1
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                nums.append(v)
        if len(cells) < 2 or not count:
            return "Лист «%s» · %s" % (sheet, self.current_addr() or "")
        text = "Количество: %d" % count
        if nums:
            text = "Среднее: %s · %s · Сумма: %s" % (_num(sum(nums) / len(nums)), text, _num(sum(nums)))
        return text

    def zoom_percent(self):
        return getattr(self, "_zoom", 100)

    def set_zoom_percent(self, value):
        self._zoom = value
        for grid in self.grids.values():
            f = grid.font()
            f.setPointSizeF(max(5.0, 10.0 * value / 100.0))
            grid.setFont(f)
            grid.verticalHeader().setDefaultSectionSize(max(12, int(22 * value / 100.0)))

    def _current(self):
        grid = self.tabs.currentWidget()
        sheet = self.tabs.tabText(self.tabs.currentIndex())
        return (grid, sheet) if sheet in self.grids else (None, None)

    def _apply_formula(self):
        grid, sheet = self._current()
        if grid is None:
            return
        idx = grid.currentIndex()
        if not idx.isValid():
            return
        addr = "%s%d" % (_col(idx.column() + 1), idx.row() + 1)
        self.run(lambda: target(self.session.doc).set_cell(addr, self.formula.text(), sheet))

    def _data_menu(self):
        menu = QMenu(self)
        menu.addAction("Сводная таблица…", self._pivot_dialog)
        menu.addAction("Обновить сводные", lambda: self.run(lambda: target(self.session.doc).refresh_pivots()))
        menu.addSeparator()
        menu.addAction("Удалить дубликаты", self._dedupe)
        sort = menu.addMenu("Сортировать по списку")
        for name in ("месяцы", "дни", "кварталы", "приоритет"):
            sort.addAction(name.capitalize(), lambda n=name: self._sort_custom(n))
        menu.addSeparator()
        menu.addAction("Проверка формул (аудит)", self._audit)
        menu.addAction("Проверка совместимости…", lambda: self.window._compat())
        menu.addAction("Умная вставка таблицы", self._smart_paste)
        stats = menu.addMenu("Анализ данных")
        for text, kind in (("Описательная статистика", "описательная"), ("Корреляция", "корреляция"),
                           ("Регрессия (первый столбец — Y)", "регрессия"), ("t-тест (два столбца)", "t-тест"),
                           ("Дисперсионный анализ (ANOVA)", "anova")):
            stats.addAction(text, lambda k=kind: self._analysis(k))
        menu.addSeparator()
        hl = menu.addAction("Подсвечивать строку и столбец")
        hl.setCheckable(True)
        hl.setChecked(True)
        hl.toggled.connect(self._highlight)
        self.highlight_action = hl
        return menu

    def _highlight(self, on):
        for grid in self.grids.values():
            grid.highlight = on
            grid.viewport().update()

    def _selection(self):
        grid, sheet = self._current()
        if grid is None:
            return None, None, None
        idx = [i for i in grid.selectionModel().selectedIndexes() if i.isValid()]
        if len(idx) > 1:
            r1, r2 = min(i.row() for i in idx) + 1, max(i.row() for i in idx) + 1
            c1, c2 = min(i.column() for i in idx) + 1, max(i.column() for i in idx) + 1
            return sheet, (c1, r1, c2, r2), grid
        ws = target(self.session.doc).wb[sheet]
        cur = grid.currentIndex()
        r, c = (cur.row() + 1, cur.column() + 1) if cur.isValid() else (1, 1)
        return sheet, _region(ws, r, c), grid

    def _ref(self, box):
        c1, r1, c2, r2 = box
        return "%s%d:%s%d" % (_col(c1), r1, _col(c2), r2)

    def _dedupe(self):
        sheet, box, _g = self._selection()
        if box is None:
            return
        self.run(lambda: target(self.session.doc).remove_duplicates(self._ref(box), sheet=sheet))

    def _sort_custom(self, name):
        sheet, box, grid = self._selection()
        if box is None:
            return
        col = grid.currentIndex().column() + 1 if grid.currentIndex().isValid() else box[0]
        col = min(max(col, box[0]), box[2])
        self.run(lambda: target(self.session.doc).sort_range(self._ref(box), col, sheet=sheet, keys=[(col, False, name)]))

    def _analysis(self, kind):
        sheet, box, _g = self._selection()
        if box is None:
            return
        c1, r1, c2, r2 = box
        refs = ["%s%d:%s%d" % (_col(c), r1, _col(c), r2) for c in range(c1, c2 + 1)]
        self.run(lambda: target(self.session.doc).analyze(kind, refs, sheet))

    def _smart_paste(self):
        grid, sheet = self._current()
        if grid is None:
            return
        grid.paste_clipboard()

    def _audit(self):
        doc = target(self.session.doc)
        got = doc.audit()
        dlg = QDialog(self)
        dlg.setWindowTitle("Проверка формул")
        box = QVBoxLayout(dlg)
        issues = got["issues"]
        box.addWidget(QLabel("Найдено замечаний: %d. Двойной щелчок — перейти к ячейке." % len(issues) if issues else "Замечаний нет."))
        lst = QListWidget()
        for it in issues:
            lst.addItem("%s!%s — %s: %s" % (it["sheet"], it["cell"], it["kind"], it["text"]))
        if got["heaviest"]:
            lst.addItem("— самые тяжёлые формулы —")
            for h in got["heaviest"]:
                lst.addItem("%s — %d ячеек: %s" % (h["cell"], h["cells"], h["formula"]))
        lst.itemDoubleClicked.connect(lambda item: (self._goto(item.text().split(" ")[0]), dlg.accept()))
        box.addWidget(lst)
        dlg.resize(720, 420)
        self.audit_dialog = dlg
        dlg.show()
        return got

    def _goto(self, ref):
        if "!" not in ref:
            return
        from openpyxl.utils.cell import column_index_from_string, coordinate_from_string
        sheet, addr = ref.rsplit("!", 1)
        try:
            col, row = coordinate_from_string(addr)
        except Exception:
            return
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == sheet:
                self.tabs.setCurrentIndex(i)
                grid = self.grids.get(sheet)
                if grid is not None:
                    grid.setCurrentIndex(grid.model().index(row - 1, column_index_from_string(col) - 1))

    def _pivot_dialog(self, accept=None):
        from . import pivot
        sheet, box, _g = self._selection()
        if box is None:
            return None
        doc = target(self.session.doc)
        ref = self._ref(box)
        try:
            _ws, _ref, headers, _rows = pivot.read_source(doc, ref, sheet)
        except Exception as exc:
            QMessageBox.warning(self, "Сводная таблица", str(exc))
            return None
        dlg = QDialog(self)
        dlg.setWindowTitle("Сводная таблица из %s!%s" % (sheet, ref))
        form = QFormLayout(dlg)
        rows, cols, vals, agg = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        rows.addItems(headers)
        cols.addItems(["(нет)"] + headers)
        vals.addItems(headers)
        vals.setCurrentIndex(len(headers) - 1)
        agg.addItems(["сумма", "количество", "среднее", "максимум", "минимум"])
        form.addRow("Строки", rows)
        form.addRow("Столбцы", cols)
        form.addRow("Значения", vals)
        form.addRow("Итог", agg)
        ok = QPushButton("Создать")
        ok.clicked.connect(dlg.accept)
        form.addRow(ok)
        self.pivot_form = (rows, cols, vals, agg)
        if accept is not None:
            accept(self.pivot_form)
            result = QDialog.DialogCode.Accepted
        else:
            result = dlg.exec()
        if result != QDialog.DialogCode.Accepted:
            return None
        col = None if cols.currentIndex() == 0 else cols.currentText()
        self.run(lambda: doc.pivot_table(ref, rows.currentText(), [(vals.currentText(), agg.currentText())], col, sheet=sheet))
        return True

    def _fill(self):
        grid, sheet = self._current()
        if grid is None:
            return
        idx = grid.selectionModel().selectedIndexes()
        if len(idx) < 2:
            QMessageBox.information(self, "Заполнить ряд", "Выделите начало ряда и ячейки, которые нужно заполнить.")
            return
        r1, r2 = min(i.row() for i in idx) + 1, max(i.row() for i in idx) + 1
        c1, c2 = min(i.column() for i in idx) + 1, max(i.column() for i in idx) + 1
        ref = "%s%d:%s%d" % (_col(c1), r1, _col(c2), r2)
        self.run(lambda: target(self.session.doc).fill_series(ref, sheet=sheet))

    def _find(self):
        doc = target(self.session.doc)
        text, ok = QInputDialog.getText(self, "Найти", "Что найти:")
        if not ok or not text:
            return
        hits = doc.find(text)
        if not hits:
            QMessageBox.information(self, "Найти", "Ничего не найдено.")
            return
        new, ok = QInputDialog.getText(self, "Заменить", "Найдено ячеек: %d (%s%s).\nЗаменить на (пусто — только перейти к первой):"
                                       % (len(hits), ", ".join(hits[:5]), "…" if len(hits) > 5 else ""))
        if ok and new:
            self.run(lambda: doc.replace(text, new))
            return
        sheet, addr = hits[0].split("!")
        from openpyxl.utils.cell import coordinate_from_string, column_index_from_string
        col, row = coordinate_from_string(addr)
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == sheet:
                self.tabs.setCurrentIndex(i)
                grid = self.grids.get(sheet)
                if grid is not None:
                    grid.setCurrentIndex(grid.model().index(row - 1, column_index_from_string(col) - 1))


def _num(v):
    if abs(v - round(v)) < 1e-9:
        return "{:,}".format(int(round(v))).replace(",", " ")
    return ("{:,.2f}".format(v)).replace(",", " ").replace(".", ",")


def _region(ws, r, c):
    def filled(rr, cc):
        cell = ws._cells.get((rr, cc))
        return cell is not None and cell.value not in (None, "")
    if not filled(r, c):
        return (1, 1, max(1, ws.max_column or 1), max(1, ws.max_row or 1))
    r1 = r2 = r
    c1 = c2 = c
    changed = True
    while changed:
        changed = False
        if r1 > 1 and any(filled(r1 - 1, x) for x in range(c1, c2 + 1)):
            r1 -= 1
            changed = True
        if any(filled(r2 + 1, x) for x in range(c1, c2 + 1)):
            r2 += 1
            changed = True
        if c1 > 1 and any(filled(y, c1 - 1) for y in range(r1, r2 + 1)):
            c1 -= 1
            changed = True
        if any(filled(y, c2 + 1) for y in range(r1, r2 + 1)):
            c2 += 1
            changed = True
    return (c1, r1, c2, r2)


class SlideStage(QWidget):
    def __init__(self, deck_view):
        super().__init__()
        self.deck_view = deck_view
        self.zoom = 1.0
        self.setMinimumSize(320, 200)

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter
        from . import slidepaint
        p = QPainter(self)
        c = colors()
        p.fillRect(self.rect(), QColor(c["bg_desk"]))
        doc = target(self.deck_view.session.doc)
        prs = doc.prs
        ratio = float(prs.slide_height or 6858000) / float(prs.slide_width or 12192000)
        w = (self.width() - 48) * self.zoom
        h = w * ratio
        if h > (self.height() - 48) * self.zoom:
            h = (self.height() - 48) * self.zoom
            w = h / ratio
        r = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        p.fillRect(r.translated(3, 4), QColor(0, 0, 0, 60))
        if prs.slides:
            slidepaint.paint(p, doc, self.deck_view.index, r)
        else:
            p.fillRect(r, QColor("#FFFFFF"))
            p.setPen(QColor("#5A3038"))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), "Слайдов пока нет. Нажмите «Создать слайд».")
        p.end()

    def mouseDoubleClickEvent(self, event):
        self.deck_view.edit_text()


class DeckView(Bound, QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.index = 0
        split = QSplitter()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)
        self.list = QListWidget()
        self.list.setIconSize(QSize(168, 95))
        self.list.setSpacing(4)
        self.list.setMinimumWidth(200)
        self.list.currentRowChanged.connect(self._go)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._slide_menu)
        self.stage = SlideStage(self)
        side = QWidget()
        side_box = QVBoxLayout(side)
        side_box.addWidget(QLabel("Заметки докладчика"))
        self.notes = QTextEdit()
        self.notes.setPlaceholderText("Текст, который видит только докладчик")
        side_box.addWidget(self.notes, 1)
        self.notes.textChanged.connect(self._notes)
        split.addWidget(self.list)
        split.addWidget(self.stage)
        split.addWidget(side)
        split.setSizes([230, 900, 260])
        self.loading = False
        self.reload()

    def reload(self):
        from PyQt6.QtGui import QIcon
        from . import slidepaint
        self.loading = True
        doc = target(self.session.doc)
        self.list.clear()
        info = doc.structure()
        for slide in info["slides"]:
            title = next((s["text"] for s in slide["shapes"] if s["text"]), "Слайд %d" % (slide["index"] + 1))
            extra = ""
            if slide.get("transition"):
                extra += " · переход"
            if slide.get("animation"):
                extra += " · анимация"
            item = QListWidgetItem("%d. %s%s" % (slide["index"] + 1, title.split("\n")[0][:28], extra))
            try:
                item.setIcon(QIcon(slidepaint.thumbnail(doc, slide["index"], 168)))
            except Exception:
                pass
            self.list.addItem(item)
        if self.list.count() and self.index < self.list.count():
            self.list.setCurrentRow(self.index)
        elif self.list.count():
            self.index = 0
            self.list.setCurrentRow(0)
        self.loading = False
        self._paint()

    def zoom_percent(self):
        return int(round(self.stage.zoom * 100))

    def set_zoom_percent(self, value):
        self.stage.zoom = max(0.25, min(3.0, value / 100.0))
        self.stage.update()

    def edit_text(self):
        doc = target(self.session.doc)
        if not doc.prs.slides:
            return None
        slide = doc._slide(self.index)
        title = slide.shapes.title.text_frame.text if slide.shapes.title is not None else ""
        tid = slide.shapes.title.shape_id if slide.shapes.title is not None else None
        body = next((s.text_frame.text for s in slide.placeholders if s.has_text_frame and s.shape_id != tid), "")
        dlg = QDialog(self)
        dlg.setWindowTitle("Текст слайда %d" % (self.index + 1))
        form = QFormLayout(dlg)
        t_edit = QLineEdit(title)
        b_edit = QTextEdit()
        b_edit.setPlainText(body)
        form.addRow("Заголовок", t_edit)
        form.addRow("Текст", b_edit)
        ok = QPushButton("Готово")
        ok.clicked.connect(dlg.accept)
        form.addRow(ok)
        dlg.resize(560, 360)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None

        def go():
            if slide.shapes.title is not None:
                doc.set_title(self.index, t_edit.text())
            doc.set_body(self.index, b_edit.toPlainText())
            return "текст слайда изменён"
        return self.run(go, self.index)

    def add_picture(self):
        path, _ = QFileDialog.getOpenFileName(self, "Рисунок", "", "Рисунки (*.png *.jpg *.jpeg *.gif)")
        if path:
            self.run(lambda: target(self.session.doc).add_picture(self.index, path), self.index)

    def run(self, fn, index=None):
        """Правка колоды из меню: шаг отмены, перерисовка, итог в строке состояния."""
        try:
            self.session.snapshot()
            msg = fn()
        except (ValueError, KeyError, IndexError, RuntimeError) as exc:
            QMessageBox.warning(self, "Презентации", str(exc))
            return
        if index is not None:
            self.index = index
        self.reload()
        note = getattr(self.window, "note_edit", None)
        if note is not None:
            note()
        if self.window.statusBar() and msg:
            self.window.statusBar().showMessage(str(msg), 6000)

    def _slide_menu(self, pos):
        from . import slideops
        doc = target(self.session.doc)
        row = self.list.indexAt(pos).row()
        if row < 0:
            row = self.list.currentRow()
        if row < 0:
            return
        self.index = row
        last = len(doc.prs.slides) - 1
        menu = QMenu(self)
        menu.addAction("Дублировать слайд", lambda: self.run(lambda: doc.duplicate_slide(row), row + 1))
        up = menu.addAction("Переместить выше", lambda: self.run(lambda: doc.move_slide(row, row - 1), row - 1))
        up.setEnabled(row > 0)
        down = menu.addAction("Переместить ниже", lambda: self.run(lambda: doc.move_slide(row, row + 1), row + 1))
        down.setEnabled(row < last)
        if slideops.tables(doc._slide(row)):
            sub = menu.addMenu("Таблица на слайде")
            for text, fn in (("Добавить строку в конец", lambda: doc.table_rows(row, 10 ** 6)),
                             ("Удалить последнюю строку", lambda: doc.table_rows(row, 10 ** 6, delete=True)),
                             ("Добавить столбец справа", lambda: doc.table_cols(row, 10 ** 6)),
                             ("Удалить последний столбец", lambda: doc.table_cols(row, 10 ** 6, delete=True))):
                sub.addAction(text, lambda f=fn: self.run(f, row))
        menu.addSeparator()
        menu.addAction("Удалить слайд", lambda: self.run(lambda: doc.delete_slide(row), max(0, row - 1)))
        menu.exec(self.list.viewport().mapToGlobal(pos))
        return menu

    def _go(self, row):
        if row < 0 or self.loading:
            return
        self.index = row
        self._paint()

    def _paint(self):
        doc = target(self.session.doc)
        self.stage.update()
        counters = getattr(self.window, "set_counters", None)
        if counters is not None:
            counters(self, "Слайд %d из %d" % (self.index + 1 if doc.prs.slides else 0, len(doc.prs.slides)))
        if not doc.prs.slides:
            return
        self.loading = True
        self.notes.setPlainText(doc.notes(self.index))
        self.loading = False

    def _notes(self):
        if self.loading or not target(self.session.doc).prs.slides:
            return
        target(self.session.doc).set_notes(self.index, self.notes.toPlainText())
        note = getattr(self.window, "note_edit", None)
        if note is not None:
            note()


class AutosaveDialog(QDialog):
    def __init__(self, parent, settings):
        super().__init__(parent)
        from . import autosave
        self.setWindowTitle("Автосохранение")
        self.setModal(True)
        self.resize(460, 280)
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Как сохранять документ во время работы"))
        self.group = QButtonGroup(self)
        self.change = QRadioButton("При изменении документа")
        self.interval = QRadioButton("Каждые")
        self.off = QRadioButton("Выключено")
        self.group.addButton(self.change)
        self.group.addButton(self.interval)
        self.group.addButton(self.off)
        box.addWidget(self.change)
        row = QHBoxLayout()
        row.addWidget(self.interval)
        self.seconds = QSpinBox()
        self.seconds.setRange(autosave.MIN_INTERVAL, autosave.MAX_INTERVAL)
        self.seconds.setSuffix(" с")
        self.seconds.setValue(int(settings.get("interval") or autosave.DEFAULT_INTERVAL))
        row.addWidget(self.seconds)
        row.addStretch(1)
        box.addLayout(row)
        box.addWidget(self.off)
        hint = QLabel("В режиме «При изменении» документ сохраняется примерно через полторы секунды после последней правки. Интервал можно задать от 5 до 3600 секунд.")
        hint.setWordWrap(True)
        box.addWidget(hint)
        note = QLabel("Новый документ без файла пишется в черновик. Диалог «Сохранить как» сам не открывается.")
        note.setWordWrap(True)
        box.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Готово")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)
        mode = settings.get("mode") or "change"
        {"change": self.change, "interval": self.interval, "off": self.off}.get(mode, self.change).setChecked(True)
        self.interval.toggled.connect(self.seconds.setEnabled)
        self.seconds.setEnabled(self.interval.isChecked())

    def values(self):
        if self.off.isChecked():
            mode = "off"
        elif self.interval.isChecked():
            mode = "interval"
        else:
            mode = "change"
        return {"mode": mode, "interval": self.seconds.value()}


class MainWindow(QMainWindow):
    def __init__(self, session, start=False):
        super().__init__()
        T.load()
        self.session = session
        self.view = None
        self._kind_bar = None
        self._ribbons = {}
        titles = {"letter": "Письмо", "book": "Таблицы", "deck": "Презентации"}
        self.setWindowTitle("%s — Матрёшка Офис" % titles[session.doc.kind])
        from . import icons
        ic = icons.app_icon()
        if not ic.isNull():
            self.setWindowIcon(ic)
        self.resize(1440, 900)
        T.apply_to(self)
        from .ribbon import QuickBar, StatusPanel
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.setTabsClosable(True)
        self._tabs.currentChanged.connect(self._switched)
        self._tabs.tabCloseRequested.connect(self._close_tab)
        self._menu()
        self.menuBar().hide()
        self.quick = QuickBar(self)
        self.ribbon_stack = QStackedWidget()
        work = QWidget()
        box = QVBoxLayout(work)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.ribbon_stack)
        box.addWidget(self._tabs, 1)
        self.workspace = work
        self.pages = QStackedWidget()
        self.pages.addWidget(work)
        self.start = None
        shell = QWidget()
        outer = QVBoxLayout(shell)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.quick)
        outer.addWidget(self.pages, 1)
        self.setCentralWidget(shell)
        self.dock = AiDock(self)
        self.dock.setMinimumWidth(300)
        self.dock.setMaximumWidth(380)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.setStatusBar(QStatusBar())
        self.status_panel = StatusPanel()
        self.statusBar().addPermanentWidget(self.status_panel)
        self.status_panel.zoom_changed.connect(self._zoom)
        self.status_panel.save_state.clicked.connect(self._autosave_menu)
        self.statusBar().showMessage("Без телеметрии · файл никуда не отправляется, пока вы сами не спросите помощника", 8000)
        self._add_tab(session, path=session.path)
        from .commands import bind
        bind(self)
        from . import autosave
        self._autosave_settings = autosave.load()
        self._save_state = "clean"
        self._save_error = None
        self._seen_dirty = set()
        self._recover_timer = QTimer(self)
        self._recover_timer.timeout.connect(self._recover_snapshot)
        self._recover_timer.start(30000)
        self._change_timer = QTimer(self)
        self._change_timer.setSingleShot(True)
        self._change_timer.timeout.connect(self._run_autosave)
        self._interval_timer = QTimer(self)
        self._interval_timer.timeout.connect(self._run_autosave)
        self._watch_timer = QTimer(self)
        self._watch_timer.timeout.connect(self._watch_dirty)
        self._watch_timer.start(700)
        self._apply_autosave_settings(self._autosave_settings, persist=False)
        QTimer.singleShot(0, self._offer_recover)
        if start:
            self.show_start()

    def _menu(self):
        file_menu = self.menuBar().addMenu("Файл")
        items = (
            ("Начальный экран", self.show_start),
            ("Новый документ", self._new_letter),
            ("Новая книга", self._new_book),
            ("Новая презентация", self._new_deck),
            ("Открыть…", self._open),
            ("Сохранить", self.save),
            ("Сохранить как…", self.save_as),
            ("Автосохранение…", self.open_autosave_settings),
            ("Экспорт PDF…", self.pdf),
            ("Печать…", self._print_any),
            ("Объединить PDF…", self._merge_pdf),
            ("Проверка совместимости…", self._compat),
            ("Восстановить после сбоя…", self._recover_dialog),
            ("Закрыть вкладку", self._close_current),
            ("Выход", self.close),
        )
        for text, slot in items:
            if text == "Выход":
                file_menu.addSeparator()
            act = QAction(text, self, triggered=slot)
            if text == "Сохранить":
                act.setShortcut(QKeySequence("Ctrl+S"))
                self.addAction(act)
            if text == "Открыть…":
                act.setShortcut(QKeySequence("Ctrl+O"))
                self.addAction(act)
            if text == "Новый документ":
                act.setShortcut(QKeySequence("Ctrl+N"))
                self.addAction(act)
            file_menu.addAction(act)
        edit = self.menuBar().addMenu("Правка")
        edit.addAction(QAction("Отменить", self, triggered=self.undo))
        edit.addAction(QAction("Повторить", self, triggered=self.redo))
        view = self.menuBar().addMenu("Вид")
        view.addAction(QAction("Тёмная тема", self, triggered=lambda: self.set_theme("dark")))
        view.addAction(QAction("Светлая тема", self, triggered=lambda: self.set_theme("light")))
        view.addAction(QAction("Помощник ИИ", self, triggered=self.toggle_assistant))
        find = QAction("Команды…", self, triggered=self._commands)
        view.addAction(find)
        ai_menu = self.menuBar().addMenu("Помощник")
        ai_menu.addAction(QAction("Проверить подключение к ИИ", self, triggered=self.check_ai))
        for key, text in (("rewrite", "Переписать"), ("shorten", "Сократить"), ("fix", "Исправить ошибки"), ("translate", "Перевести на английский")):
            ai_menu.addAction(QAction("Помощник: " + text, self, triggered=lambda _c=False, k=key: self.quick_ai(k)))

    def _tools(self):
        view = self.view
        if view is None:
            return
        rib = self._ribbons.get(id(view))
        if rib is None:
            from .ribbons import build
            rib = build(self, view)
            self._ribbons[id(view)] = rib
            self.ribbon_stack.addWidget(rib)
        self.ribbon_stack.setCurrentWidget(rib)
        self.ribbon = rib
        self.sync_context(view)
        self.report_counters(view)
        if hasattr(view, "zoom_percent"):
            self.status_panel.set_zoom(view.zoom_percent())
        self.dock.set_kind(self.session.doc.kind)

    def sync_context(self, view):
        rib = self._ribbons.get(id(view))
        if rib is None or not hasattr(view, "contexts"):
            return
        for key, on in view.contexts().items():
            rib.set_context(key, on)

    def report_counters(self, view):
        try:
            if hasattr(view, "_status_line"):
                view._status_line()
            elif hasattr(view, "_report"):
                view._report()
            elif hasattr(view, "_paint"):
                view._paint()
        except Exception:
            pass

    def set_counters(self, view, text):
        if view is self.view:
            self.status_panel.set_counters(text)

    def _zoom(self, value):
        if self.view is not None and hasattr(self.view, "set_zoom_percent"):
            self.view.set_zoom_percent(value)

    def has_document(self):
        return self._tabs.count() > 0

    def show_start(self):
        from .start import StartScreen
        if self.start is None:
            self.start = StartScreen(self)
            self.pages.addWidget(self.start)
        self.start.refresh()
        if self.pages.currentWidget() is not self.start:
            self._dock_was = self.dock.isVisible()
        self.dock.hide()
        self.pages.setCurrentWidget(self.start)

    def close_start(self):
        if self.pages.currentWidget() is self.start and getattr(self, "_dock_was", True):
            self.dock.show()
        self.pages.setCurrentWidget(self.workspace)

    def open_template(self, kind, key):
        from . import templates
        self._add_tab(templates.make(kind, key))
        self.close_start()

    def open_file(self, path):
        try:
            sess = open_path(path)
        except Exception as exc:
            QMessageBox.warning(self, "Открыть", "Не удалось открыть %s: %s" % (path, exc))
            return None
        self._add_tab(sess, path=path)
        from . import recent
        recent.add(path)
        self.close_start()
        return sess

    def undo(self):
        self._edit(self.session.undo)

    def redo(self):
        self._edit(self.session.redo)

    def _print_any(self):
        if self.session.doc.kind == "letter":
            return self._print()
        self.statusBar().showMessage("Печать таблиц и презентаций — через «Экспорт PDF»", 6000)
        return self.pdf()

    def toggle_theme(self):
        self.set_theme("light" if T.name() == "dark" else "dark")

    def toggle_assistant(self):
        self.dock.setVisible(not self.dock.isVisible())

    def show_assistant(self):
        self.dock.show()
        self.dock.raise_()
        self.dock.input.setFocus()

    def quick_ai(self, action):
        self.dock.show()
        return self.dock.quick(action)

    def check_ai(self):
        self.close_start()
        self.dock.show()
        self.dock.check()

    def _tab_title(self, session, path=None):
        titles = {"letter": "Новый документ", "book": "Новая книга", "deck": "Новая презентация"}
        return os.path.basename(path or session.path or "") or titles[session.doc.kind]

    def _sync_title(self):
        titles = {"letter": "Письмо", "book": "Таблицы", "deck": "Презентации"}
        name = self._tabs.tabText(self._tabs.currentIndex()) if self._tabs.count() else titles[self.session.doc.kind]
        self.setWindowTitle("%s — Матрёшка Офис" % name)
        if hasattr(self, "quick"):
            self.quick.title.setText("%s · %s" % (name, titles[self.session.doc.kind]))

    def _bind_session(self, view, session):
        view.own_session = session
        if hasattr(view, "pages"):
            view.pages.own_session = session
        if getattr(view, "canvas", None) is not None:
            view.canvas.own_session = session
        if getattr(view, "draft", None) is not None:
            view.draft.own_session = session

    def _add_tab(self, session, path=None):
        self.session = session
        kind = session.doc.kind
        if kind == "letter":
            from .letterui import LetterArea
            view = LetterArea(self)
        else:
            view = {"book": BookView, "deck": DeckView}[kind](self)
        self._bind_session(view, session)
        self.view = view
        idx = self._tabs.addTab(view, self._tab_title(session, path))
        self._tabs.setCurrentIndex(idx)
        self.view = view
        self.session = session
        self._sync_title()
        self._tools()
        return view

    def _switched(self, index):
        if index < 0 or not self._tabs.count():
            return
        view = self._tabs.widget(index)
        if view is None:
            return
        self.view = view
        self.session = getattr(view, "own_session", None) or self.session
        self._sync_title()
        if hasattr(self, "ribbon_stack"):
            self._tools()

    def _close_tab(self, index):
        view = self._tabs.widget(index)
        rib = self._ribbons.pop(id(view), None)
        if self._tabs.count() <= 1:
            kind = self.session.doc.kind if self.session else "letter"
            self._tabs.removeTab(index)
            self._drop_ribbon(rib)
            self._add_tab(new(kind))
            return
        self._tabs.removeTab(index)
        self._drop_ribbon(rib)

    def _drop_ribbon(self, rib):
        if rib is not None:
            self.ribbon_stack.removeWidget(rib)
            rib.deleteLater()

    def _close_current(self):
        self._close_tab(self._tabs.currentIndex())

    def _new_letter(self):
        self._add_tab(new("letter"))

    def _new_book(self):
        self._add_tab(new("book"))

    def _new_deck(self):
        self._add_tab(new("deck"))

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть", "",
            "Документы (*.docx *.docm *.doc *.odt *.rtf *.xlsx *.xlsm *.xls *.ods *.csv *.pptx *.pptm *.ppt *.odp);;Все файлы (*)")
        if path:
            self.open_file(path)

    def set_theme(self, name):
        T.apply_to(self, name)
        T.save(name)
        for i in range(self._tabs.count()):
            view = self._tabs.widget(i)
            if hasattr(view, "retint"):
                view.retint()
        for rib in self._ribbons.values():
            rib.retint()
        self.quick.retint()
        self.dock.retint()
        if self.start is not None:
            self.start.retint()
        if self.view is not None and hasattr(self.view, "stage"):
            self.view.reload()
        self.statusBar().showMessage("Тема: %s" % ("светлая" if name == "light" else "тёмная"))

    def _commands(self, text=""):
        from .commands import Palette
        pal = Palette(self)
        if text:
            pal.search.setText(text)
        pal.exec()
        if hasattr(self, "quick"):
            self.quick.search.clear()

    def _compat(self):
        from . import compat
        try:
            issues = compat.inspect(target(self.session.doc))
            text = compat.report(issues)
        except Exception as exc:
            QMessageBox.warning(self, "Проверка совместимости", str(exc))
            return
        QMessageBox.information(self, "Проверка совместимости", text)

    def _recover_snapshot(self):
        try:
            from . import recover
            for sess in self._sessions():
                recover.save(sess)
        except Exception:
            pass

    def _sessions(self):
        seen = []
        for i in range(self._tabs.count()):
            view = self._tabs.widget(i)
            sess = getattr(view, "own_session", None)
            if sess is not None and sess not in seen:
                seen.append(sess)
        if self.session is not None and self.session not in seen:
            seen.append(self.session)
        return seen

    def note_edit(self):
        self._save_error = None
        if self._autosave_settings.get("mode") == "off":
            self._show_save_state("dirty")
            return
        self._show_save_state("dirty")
        if self._autosave_settings.get("mode") == "change":
            pause = int(os.environ.get("MATRYOSHKA_AUTOSAVE_DEBOUNCE_MS") or 1500)
            self._change_timer.start(max(50, pause))

    def _watch_dirty(self):
        from . import recover
        dirty = any(recover.is_dirty(sess) for sess in self._sessions())
        if not dirty:
            if self._save_state not in ("saving", "error"):
                if self.session and self.session.path:
                    self._show_save_state("saved" if self._save_state == "saved" else "clean")
                elif self._save_state == "draft":
                    self._show_save_state("draft")
                else:
                    self._show_save_state("clean")
            self._seen_dirty = set()
            return
        fresh = [sess for sess in self._sessions() if recover.is_dirty(sess) and id(sess) not in self._seen_dirty]
        if fresh:
            self._seen_dirty.update(id(sess) for sess in fresh)
            self.note_edit()

    def _apply_autosave_settings(self, settings, persist=True):
        from . import autosave
        self._autosave_settings = autosave.save_settings(settings) if persist else autosave.normalize(settings)
        mode = self._autosave_settings["mode"]
        self._interval_timer.stop()
        self._change_timer.stop()
        if mode == "interval":
            self._interval_timer.start(self._autosave_settings["interval"] * 1000)
        self._show_save_state(self._save_state if self._save_state in ("saved", "draft", "error") else "clean")

    def _show_save_state(self, state, error=None):
        from . import autosave
        self._save_state = state
        self._save_error = error
        text = autosave.status_text(state if state != "dirty" else "clean", self._autosave_settings, error=error)
        if state == "dirty" and not error:
            if self._autosave_settings.get("mode") == "off":
                text = "Есть несохранённые правки"
            else:
                text = "Есть правки · " + autosave.mode_caption(self._autosave_settings)
        if hasattr(self, "status_panel"):
            self.status_panel.set_save_state(text)
            self.status_panel.save_state.setToolTip(text + ". Нажмите, чтобы сменить режим автосохранения")

    def _autosave_menu(self):
        from . import autosave
        menu = QMenu(self)
        current = self._autosave_settings
        for mode, label in (("change", "При изменении"), ("interval", "Каждые %d с" % current["interval"]), ("off", "Выключено")):
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(current["mode"] == mode)
            act.triggered.connect(lambda _c=False, m=mode: self._apply_autosave_settings({"mode": m, "interval": current["interval"]}))
        menu.addSeparator()
        menu.addAction("Настроить автосохранение…", self.open_autosave_settings)
        menu.exec(self.status_panel.save_state.mapToGlobal(self.status_panel.save_state.rect().bottomLeft()))

    def open_autosave_settings(self):
        dlg = AutosaveDialog(self, self._autosave_settings)
        if "--screenshot-autosave" in sys.argv:
            dlg.show()
            return dlg
        if dlg.exec() == QDialog.DialogCode.Accepted:
            from . import autosave
            self._apply_autosave_settings(dlg.values())
            self.statusBar().showMessage("Автосохранение: " + autosave.mode_caption(self._autosave_settings), 5000)
        return dlg

    def _run_autosave(self):
        from . import autosave, recover
        if self._autosave_settings.get("mode") == "off":
            return
        dirty = [sess for sess in self._sessions() if recover.is_dirty(sess)]
        if not dirty:
            return
        self._show_save_state("saving")
        QApplication.processEvents()
        last = None
        try:
            for sess in dirty:
                last = autosave.run(sess, self._autosave_settings)
        except Exception as exc:
            self._show_save_state("error", error=str(exc))
            self.statusBar().showMessage("Ошибка сохранения: %s" % exc, 8000)
            return
        if last and last.get("draft"):
            self._show_save_state("draft")
            self.statusBar().showMessage("Черновик сохранён. Чтобы выбрать файл, нажмите «Сохранить».", 5000)
        else:
            self._show_save_state("saved")
            if last and last.get("path"):
                self.statusBar().showMessage("Сохранено: " + last["path"], 4000)

    def _offer_recover(self):
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen" and os.environ.get("MATRYOSHKA_RECOVER_PROMPT") != "1":
            return
        self._recover_dialog(auto=True)

    def _recover_dialog(self, auto=False):
        from . import recover
        items = recover.pending()
        if not items:
            if not auto:
                QMessageBox.information(self, "Восстановление", "Черновиков после сбоя нет.")
            return
        names = []
        for it in items:
            title = it.get("path") or ("несохранённый " + {"letter": "документ", "book": "книга", "deck": "презентация"}.get(it.get("kind"), "файл"))
            names.append("%s (%s)" % (title, it.get("saved", "")))
        if auto:
            msg = "Найден%s черновик%s после сбоя. Открыть?\n\n%s" % (
                "" if len(items) == 1 else "о %d" % len(items),
                "" if len(items) == 1 else "а",
                "\n".join(names[:8]))
        else:
            msg = "Выберите черновик для восстановления:\n\n%s" % "\n".join(names)
        box = QMessageBox(self)
        box.setWindowTitle("Восстановление после сбоя")
        box.setText(msg)
        box.setStandardButtons(QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        box.button(QMessageBox.StandardButton.Open).setText("Открыть")
        box.button(QMessageBox.StandardButton.Discard).setText("Удалить черновики")
        box.button(QMessageBox.StandardButton.Cancel).setText("Позже")
        got = box.exec()
        if got == QMessageBox.StandardButton.Discard:
            for it in items:
                recover.clear(entry_id=it["id"])
            return
        if got != QMessageBox.StandardButton.Open:
            return
        from .session import Session
        from .book import Book
        from .letter import Letter
        from .deck import Deck
        cls = {"book": Book, "letter": Letter, "deck": Deck}
        for it in items:
            raw, meta = recover.load_bytes(it["id"])
            kind = meta.get("kind") or "letter"
            sess = Session(cls[kind].from_bytes(raw), meta.get("path"))
            self._add_tab(sess, path=meta.get("path"))

    def _merge_pdf(self):
        from .pdftools import merge, PdfError
        paths, _ = QFileDialog.getOpenFileNames(self, "Объединить PDF", "", "PDF (*.pdf)")
        if len(paths) < 2:
            if paths:
                self.statusBar().showMessage("Нужны хотя бы два PDF")
            return
        dest, _ = QFileDialog.getSaveFileName(self, "Сохранить объединённый PDF", "объединённый.pdf", "PDF (*.pdf)")
        if not dest:
            return
        try:
            merge(paths, dest)
        except PdfError as exc:
            QMessageBox.warning(self, "Объединение PDF", str(exc))
            return
        self.statusBar().showMessage("PDF: " + dest)

    def refresh(self):
        self.view.reload()

    def _edit(self, fn):
        self.statusBar().showMessage(fn())
        self.refresh()
        self.note_edit()

    def save(self):
        if not self.session.path:
            return self.save_as()
        try:
            self._show_save_state("saving")
            self.session.save()
        except Exception as exc:
            self._show_save_state("error", error=str(exc))
            QMessageBox.warning(self, "Сохранить", "Не удалось сохранить: %s" % exc)
            return
        self._show_save_state("saved")
        self.statusBar().showMessage("Сохранено: " + self.session.path)

    def save_as(self):
        kind = self.session.doc.kind
        filt = {"letter": "Документ (*.docx)", "book": "Книга (*.xlsx)", "deck": "Презентация (*.pptx)"}[kind]
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить", self.session.path or "", filt)
        if path:
            try:
                self._show_save_state("saving")
                self.session.save(path)
            except Exception as exc:
                self._show_save_state("error", error=str(exc))
                QMessageBox.warning(self, "Сохранить", "Не удалось сохранить: %s" % exc)
                return
            from . import recent
            recent.add(path)
            self._tabs.setTabText(self._tabs.currentIndex(), self._tab_title(self.session, path))
            self._sync_title()
            self._show_save_state("saved")
            self.statusBar().showMessage("Сохранено: " + path)

    def pdf(self):
        from .exchange import export_pdf
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт PDF", "", "PDF (*.pdf)")
        if path:
            export_pdf(target(self.session.doc), path)
            self.statusBar().showMessage("PDF: " + path)

    def _print(self):
        try:
            from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
        except ImportError:
            self.statusBar().showMessage("Модуль печати Qt не установлен")
            return
        from . import layout, render
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if QPrintDialog(printer, self).exec() != QDialog.DialogCode.Accepted:
            return
        pages, engine = layout.layout(target(self.session.doc), show_markup=False)
        from PyQt6.QtGui import QPainter
        painter = QPainter(printer)
        for k, page in enumerate(pages):
            if k:
                printer.newPage()
            rect = printer.pageRect(QPrinter.Unit.DevicePixel)
            scale = min(rect.width() / page.width, rect.height() / page.height)
            painter.save()
            painter.scale(scale, scale)
            render.paint_page(painter, page, render.Options(markup=False), engine)
            painter.restore()
        painter.end()

    def _heading(self):
        doc = target(self.session.doc)
        self.session.snapshot()
        doc.set_style(0, "Heading1")
        doc.set_font(0, name="Liberation Serif", size=28, bold=True, color="E8384F")
        self.refresh()

    def _table(self):
        doc = target(self.session.doc)
        self.session.snapshot()
        doc.insert_table(max(0, len(doc.paragraphs()) - 1), 3, 3, [["", "", ""], ["", "", ""], ["", "", ""]])
        self.refresh()

    def _merge(self):
        doc = target(self.session.doc)
        if not doc.tables():
            return
        self.session.snapshot()
        doc.merge_cells(0, 0, 0, 0, min(2, len(doc.table_matrix(0)[0][0]) - 1))
        self.refresh()

    def _header(self):
        self.session.snapshot()
        target(self.session.doc).set_header("Матрёшка Офис")
        self.refresh()

    def _toc(self):
        self.session.snapshot()
        target(self.session.doc).insert_toc()
        self.refresh()

    def _link(self):
        self.session.snapshot()
        target(self.session.doc).insert_hyperlink(0, "ссылка", "https://example.com")
        self.refresh()

    def _sheet(self):
        self.session.snapshot()
        target(self.session.doc).add_sheet("Лист%d" % (len(target(self.session.doc).wb.sheetnames) + 1))
        self.refresh()

    def _chart(self):
        self.session.snapshot()
        target(self.session.doc).add_chart(title="Диаграмма")
        self.refresh()

    def _filter(self):
        self.session.snapshot()
        ws = target(self.session.doc).wb.active
        ref = "A1:%s%d" % (_col(max(1, ws.max_column or 1)), max(1, ws.max_row or 1))
        target(self.session.doc).auto_filter(ref)
        self.refresh()

    def _pivot(self):
        self.view._pivot_dialog()

    def _calc(self):
        target(self.session.doc).evaluate()
        self.refresh()

    def _slide(self):
        self.session.snapshot()
        target(self.session.doc).add_slide("заголовок и текст", "Новый слайд", "")
        self.refresh()

    def _transition(self):
        self.session.snapshot()
        doc = target(self.session.doc)
        if doc.prs.slides:
            doc.set_transition(self.view.index, "выцветание")
        self.refresh()

    def _theme(self):
        self.session.snapshot()
        target(self.session.doc).set_theme("матрёшка")
        self.refresh()

    def _show(self):
        doc = target(self.session.doc)
        if not doc.prs.slides:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Показ с заметками")
        dlg.resize(900, 640)
        box = QVBoxLayout(dlg)
        title = next((s.text_frame.text for s in doc._slide(self.view.index).shapes if s.has_text_frame and s.text_frame.text), "")
        box.addWidget(QLabel("<h2>%s</h2>" % title))
        box.addWidget(QLabel("Заметки: " + doc.notes(self.view.index)))
        nxt = self.view.index + 1
        if nxt < len(doc.prs.slides):
            nxt_title = next((s.text_frame.text for s in doc._slide(nxt).shapes if s.has_text_frame and s.text_frame.text), "следующий слайд")
            box.addWidget(QLabel("Дальше: " + nxt_title))
        box.addWidget(QLabel("Переход: %s" % (doc.structure()["slides"][self.view.index].get("transition") or "нет")))
        dlg.exec()


def _col(n):
    letters = ""
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _set_windows_app_id(app_id="su.matryoshka.office"):
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        return True
    except Exception:
        return False


def launch(argv=None):
    argv = list(argv or sys.argv)
    if "--check-ai" in argv:
        report = ai.check_report(ai.check())
        if sys.stdout is None:
            return 0
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
        print(report)
        return 0
    _set_windows_app_id()
    if QApplication.instance() is None:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    app = QApplication.instance() or QApplication(argv)
    app.setFont(font())
    app.setApplicationName("Матрёшка Офис")
    from . import icons
    ic = icons.app_icon()
    if not ic.isNull():
        app.setWindowIcon(ic)
    kind = "letter"
    base = os.path.basename(argv[0])
    if sys.platform != "win32":
        desktop = base if base in ("matryoshka-pismo", "matryoshka-tablitsy", "matryoshka-prezentacii", "matryoshka-office") else "matryoshka-office"
        app.setDesktopFileName(desktop)
    if "tabl" in base:
        kind = "book"
    elif "prez" in base or "deck" in base:
        kind = "deck"
    if "--kind" in argv:
        kind = {"pismo": "letter", "letter": "letter", "tablitsy": "book", "book": "book", "prezentacii": "deck", "deck": "deck"}[argv[argv.index("--kind") + 1]]
    path = next((a for a in argv[1:] if not a.startswith("-") and os.path.exists(a)), None)
    start = "--start" in argv or (path is None and "--kind" not in argv and "office" in base and "pismo" not in base and "tabl" not in base and "prez" not in base)
    session = open_path(path) if path else new(kind)
    if path:
        from . import recent
        recent.add(path)
    if "--apply" in argv:
        reply = open(argv[argv.index("--apply") + 1], encoding="utf-8").read()
        session.apply_reply(reply, confirm=lambda *a: True)
    if "--theme" in argv:
        T.apply(argv[argv.index("--theme") + 1])
        T.save(argv[argv.index("--theme") + 1])
    window = MainWindow(session, start=start)
    if "--say" in argv:
        user = argv[argv.index("--user") + 1] if "--user" in argv else "Поправь документ"
        window.dock.show_turn(user, argv[argv.index("--say") + 1], [{"tool": t, "result": r} for t, _a, r in session.log])
    window.show()
    shot = None
    if "--screenshot-autosave" in argv:
        shot = argv[argv.index("--screenshot-autosave") + 1]
        window.resize(1100, 720)
        dlg = window.open_autosave_settings()

        def grab_settings():
            pix = dlg.grab()
            pix.save(shot)
            app.quit()

        QTimer.singleShot(400, grab_settings)
        return app.exec()
    if "--screenshot" in argv:
        shot = argv[argv.index("--screenshot") + 1]

        window.setFixedSize(1440, 900)
        if "--page" in argv and hasattr(window.view, "canvas"):
            QTimer.singleShot(300, lambda: window.view.pages.verticalScrollBar().setValue(
                int(window.view.canvas.rects[min(int(argv[argv.index("--page") + 1]), len(window.view.canvas.rects) - 1)].top()) - 10
                if window.view.canvas.rects else 0))
        if "--zoom" in argv and hasattr(window.view, "canvas"):
            window.view.canvas.set_zoom(float(argv[argv.index("--zoom") + 1]))

        def grab():
            window.grab().save(shot)
            app.quit()

        QTimer.singleShot(700, grab)
    return app.exec()


def main():
    sys.exit(launch())
