# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Боковая панель помощника ИИ: готовые действия, переписка, проверка подключения."""

import html
import threading

from PyQt6.QtCore import QObject, QSize, Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDockWidget, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QProgressBar, QPushButton, QSizePolicy, QTextBrowser, QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from . import ai, icons, quickedit, webchat
from . import theme as T

LANGS = ("английский", "русский", "китайский", "немецкий", "французский", "испанский", "японский", "корейский")

ACTIONS = {
    "letter": (
        ("rewrite", "Переписать", "rewrite"), ("shorten", "Сократить", "shorten"), ("translate", "Перевести", "translate"),
        ("fix", "Исправить", "fix"), ("table", "Сделать таблицу", "maketable"), ("slides", "Сделать слайды", "makeslides"),
    ),
    "book": (
        ("explain", "Объяснить", "stats"), ("table", "Оформить", "maketable"), ("totals", "Итоги", "sum"),
        ("chart", "Диаграмма", "chart"), ("fix", "Исправить", "fix"), ("translate", "Перевести", "translate"),
    ),
    "deck": (
        ("rewrite", "Переписать", "rewrite"), ("shorten", "Сократить", "shorten"), ("translate", "Перевести", "translate"),
        ("fix", "Исправить", "fix"), ("table", "Сделать таблицу", "maketable"), ("slides", "Сделать слайды", "makeslides"),
    ),
}


def selected_text(window):
    view = getattr(window, "view", None)
    canvas = getattr(view, "canvas", None)
    try:
        if canvas is not None and canvas.selection() is not None:
            return canvas.selected_text() or ""
    except Exception:
        return ""
    return ""


def prompt_for(action, kind, selection="", lang="английский"):
    scope = "выделенный фрагмент «%s»" % selection[:4000] if selection else "весь документ"
    if kind == "deck":
        scope = "текст текущей презентации"
    if kind == "book" and action not in ("translate", "fix"):
        scope = "данные активного листа"
    texts = {
        "rewrite": "Перепиши %s: понятнее, живее, без канцелярита, смысл сохрани. Замени текст в документе." % scope,
        "shorten": "Сократи %s примерно вдвое, оставь главное. Замени текст в документе." % scope,
        "translate": "Переведи %s на %s язык. Замени текст в документе переводом, оформление сохрани." % (scope, lang),
        "fix": "Исправь орфографию, пунктуацию и опечатки: %s. Смысл и стиль не меняй." % scope,
        "table": {"letter": "Преврати %s в аккуратную таблицу с заголовками столбцов и вставь её в документ." % scope,
                  "book": "Оформи %s как таблицу: жирная шапка, заливка шапки, ширина столбцов, формат чисел, закрепи первую строку." % scope,
                  "deck": "Добавь слайд с таблицей, которая подводит итог презентации."}[kind],
        "slides": "Сделай 5 слайдов на тему: ",
        "explain": "Объясни %s: что в них главное, тренды, выбросы. Ничего не меняй, только ответь." % scope,
        "totals": "Добавь к %s строку итогов с формулами СУММ и СРЗНАЧ для числовых столбцов." % scope,
        "chart": "Построй по %s подходящую диаграмму с заголовком и подписями осей." % scope,
    }
    return texts[action]


def letter_to_deck(letter):
    from .deck import Deck
    from . import wedit
    deck = Deck.new()
    slides = []
    current = None
    for p in letter.paragraphs():
        text = wedit.para_text(p).strip()
        if not text:
            continue
        ppr = p.find(wedit.w("pPr"))
        sid = ""
        if ppr is not None and ppr.find(wedit.w("pStyle")) is not None:
            sid = ppr.find(wedit.w("pStyle")).get(wedit.w("val")) or ""
        if sid in ("Title", "Heading1", "Heading2") or current is None:
            current = [text[:120], []]
            slides.append(current)
            if sid in ("Title", "Heading1", "Heading2"):
                continue
        if len(current[1]) >= 6:
            current = [current[0] + " (продолжение)", []]
            slides.append(current)
        current[1].append(text if len(text) <= 160 else text[:157].rstrip() + "…")
    if not slides:
        slides = [["Новая презентация", []]]
    for n, (title, bullets) in enumerate(slides):
        deck.add_slide("заголовок" if n == 0 and not bullets else "заголовок и текст", title, "\n".join(bullets))
    return deck, len(slides)


class TextWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, messages, prov, settings, cancel, timeout=60):
        super().__init__()
        self._messages = messages
        self._prov = prov
        self._settings = settings
        self._cancel = cancel
        self._timeout = timeout
        self.used = prov

    def run(self):
        try:
            reply, self.used = ai.chat_any(self._messages, self._prov, settings=self._settings, timeout=self._timeout, cancel=self._cancel)
            self.finished.emit(reply)
        except ai.Cancelled:
            self.failed.emit("запрос отменён")
        except ai.AiError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(ai.explain(getattr(exc, "cause", None) or exc, self._prov))


class AiDock(QDockWidget):
    def __init__(self, window):
        super().__init__("Помощник ИИ", window)
        self.setObjectName("Assistant")
        self.window = window
        self.settings = ai.load_settings()
        self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        body = QWidget()
        body.setObjectName("AssistantBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)
        head = QHBoxLayout()
        title = QLabel("Помощник")
        title.setObjectName("AssistantTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.state = QLabel("")
        self.state.setObjectName("Hint")
        head.addWidget(self.state)
        layout.addLayout(head)
        row = QHBoxLayout()
        self.prov = QComboBox()
        for item in self.settings["providers"]:
            self.prov.addItem(item["name"], item["id"])
        index = self.prov.findData(self.settings.get("prov") or "pollinations")
        self.prov.setCurrentIndex(max(0, index))
        self.prov.currentIndexChanged.connect(self._remember)
        self.prov.setToolTip("Какая нейросеть отвечает. Если бесплатная не ответит, Офис сам попробует другую бесплатную.")
        row.addWidget(self.prov, 1)
        gear = QToolButton()
        gear.setIcon(icons.icon("keys", T.current()))
        gear._icon_key = "keys"
        gear.setToolTip("Ключи, адрес API и веб-чат")
        gear.clicked.connect(self._keys)
        row.addWidget(gear)
        layout.addLayout(row)
        self.web_row = QWidget()
        wrow = QHBoxLayout(self.web_row)
        wrow.setContentsMargins(0, 0, 0, 0)
        wrow.setSpacing(6)
        self.web_site = QComboBox()
        for site in webchat.SITES:
            self.web_site.addItem(site["name"], site["id"])
        widx = self.web_site.findData(self.settings.get("site") or webchat.DEFAULT_SITE)
        self.web_site.setCurrentIndex(max(0, widx))
        self.web_site.currentIndexChanged.connect(self._remember_site)
        wrow.addWidget(self.web_site, 1)
        self.web_open_btn = QPushButton("Веб-чат")
        self.web_open_btn.setToolTip("Открыть встроенный браузер веб-чата (Google Gemini, DeepSeek, ChatGPT и др.)")
        self.web_open_btn.clicked.connect(lambda: self.open_webchat())
        wrow.addWidget(self.web_open_btn)
        layout.addWidget(self.web_row)
        self.chips = QGridLayout()
        self.chips.setHorizontalSpacing(6)
        self.chips.setVerticalSpacing(6)
        layout.addLayout(self.chips)
        self.chip_buttons = {}
        self._kind = None
        self.set_kind(getattr(getattr(window, "session", None), "doc", None) and window.session.doc.kind or "letter")
        self.log = QTextBrowser()
        self.log.setObjectName("Chat")
        self.log.setOpenExternalLinks(False)
        layout.addWidget(self.log, 1)
        self.input = QTextEdit()
        self.input.setObjectName("Prompt")
        self.input.setPlaceholderText("Попросите что-нибудь: «сделай заголовок крупнее и объедини шапку таблицы». Ctrl+Enter — отправить.")
        self.input.setFixedHeight(86)
        layout.addWidget(self.input)
        send_key = QShortcut(QKeySequence("Ctrl+Return"), self.input)
        send_key.activated.connect(self.send)
        buttons = QHBoxLayout()
        self.send_btn = QPushButton("Выполнить")
        self.send_btn.setDefault(True)
        self.send_btn.clicked.connect(self.send)
        self.cancel_btn = QPushButton("Стоп")
        self.cancel_btn.setToolTip("Отменить запрос к нейросети")
        self.cancel_btn.clicked.connect(self.cancel_ask)
        self.cancel_btn.setEnabled(False)
        undo = QPushButton("Отменить правку")
        undo.clicked.connect(lambda: self._note("Офис", window.session.undo()) or window.refresh())
        buttons.addWidget(self.send_btn, 1)
        buttons.addWidget(self.cancel_btn)
        buttons.addWidget(undo)
        layout.addLayout(buttons)
        self.insert_btn = QPushButton("Вставить ответ в документ")
        self.insert_btn.setToolTip("Вставить текст ответа на место выделения или абзаца под курсором")
        self.insert_btn.clicked.connect(self.insert_pending)
        self.insert_btn.hide()
        layout.addWidget(self.insert_btn)
        self._pending_text = ""
        self._target = None
        self._last_prompt = ""
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.hide()
        layout.addWidget(self.bar)
        self.status = QLabel("")
        self.status.setObjectName("Hint")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.check_btn = QPushButton("Проверить подключение к ИИ")
        self.check_btn.setIcon(icons.icon("check", T.current()))
        self.check_btn._icon_key = "check"
        self.check_btn.setToolTip("Короткий тестовый запрос к выбранной и запасным нейросетям. Текст документа не отправляется.")
        self.check_btn.clicked.connect(self.check)
        layout.addWidget(self.check_btn)
        note = QLabel("Без телеметрии. Текст уходит только выбранной нейросети и только по вашей команде. Ответ веб-чата в формате JSON можно вставить в поле.")
        note.setObjectName("Hint")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.setWidget(body)
        self._thread = None
        self._worker = None
        self._cancel = None
        self._busy_flag = False
        self._check_thread = None
        self._check_worker = None
        self._webchat_win = None
        self._web_step = 0
        self._web_history = []
        self._web_task = ""
        self._web_stopped = False
        self._sync_web_row()
        self._greet()

    @property
    def session(self):
        return self.window.session

    def _greet(self):
        self._bubble("ai", "Здравствуйте! Выделите текст и нажмите готовое действие выше или напишите, что сделать с документом.")

    def set_kind(self, kind):
        if kind == self._kind:
            return
        self._kind = kind
        while self.chips.count():
            item = self.chips.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.chip_buttons = {}
        for n, (key, text, ic) in enumerate(ACTIONS.get(kind, ACTIONS["letter"])):
            b = QToolButton()
            b.setObjectName("Chip")
            b.setText(text)
            b.setIcon(icons.icon(ic, T.current()))
            b._icon_key = ic
            b.setIconSize(QSize(16, 16))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if key == "translate":
                from .ribbon import menu
                b.setMenu(menu(b, [(lang.capitalize(), lambda _c=False, l=lang: self.quick("translate", l)) for lang in LANGS]))
                b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            else:
                b.clicked.connect(lambda _c=False, k=key: self.quick(k))
            self.chips.addWidget(b, n // 2, n % 2)
            self.chip_buttons[key] = b

    def quick(self, action, lang="английский"):
        kind = self.session.doc.kind
        if action == "slides" and kind == "letter":
            return self.make_slides()
        if action == "slides":
            self.input.setPlainText(prompt_for("slides", kind))
            self.input.setFocus()
            cur = self.input.textCursor()
            cur.movePosition(cur.MoveOperation.End)
            self.input.setTextCursor(cur)
            self.status.setText("Допишите тему и нажмите «Выполнить».")
            return None
        prov = ai.provider(self.settings, self.prov.currentData())
        if action in quickedit.EDIT_ACTIONS and prov.get("type") != "webchat":
            return self.quick_text(action, lang)
        text = prompt_for(action, kind, selected_text(self.window), lang)
        self.input.setPlainText(text)
        return self.send()

    def capture_target(self):
        view = getattr(self.window, "view", None)
        kind = self.session.doc.kind
        target = {"kind": kind, "session": self.session, "view": view}
        canvas = getattr(view, "canvas", None)
        if kind == "letter" and canvas is not None:
            target["anchor"], target["caret"] = canvas.anchor, canvas.caret
            target["text"] = quickedit.source_text(view)
        elif kind == "deck":
            from .ui import target as unwrap
            doc = unwrap(self.session.doc)
            idx = getattr(view, "index", 0)
            target["slide"] = idx
            body = ""
            if doc.prs.slides:
                slide = doc._slide(idx)
                tid = slide.shapes.title.shape_id if slide.shapes.title is not None else None
                body = next((s.text_frame.text for s in slide.placeholders if s.has_text_frame and s.shape_id != tid and s.text_frame.text), "")
            target["text"] = body
        elif kind == "book":
            grid, sheet = view._current() if hasattr(view, "_current") else (None, None)
            if grid is not None:
                idx = grid.currentIndex()
                from openpyxl.utils import get_column_letter
                addr = "%s%d" % (get_column_letter(max(0, idx.column()) + 1), max(0, idx.row()) + 1)
                from .ui import target as unwrap
                value = unwrap(self.session.doc).wb[sheet][addr].value
                target.update({"sheet": sheet, "addr": addr, "text": "" if value is None else str(value)})
        return target

    def apply_text(self, text, target=None):
        target = target or self.capture_target()
        kind = target["kind"]
        from .ui import target as unwrap
        if kind == "letter":
            from . import compose
            doc = unwrap(target["session"].doc)
            canvas = getattr(target.get("view"), "canvas", None)
            if compose.structured(text) or (text or "").count("\n") >= 1:
                target["session"].snapshot()
                if compose.letter_is_blank(doc):
                    compose.write_letter(doc, text, replace=True)
                else:
                    paras = doc.paragraphs()
                    caret = target.get("caret")
                    idx = paras.index(caret[0]) if caret is not None and caret[0] in paras else len(paras)
                    if idx >= len(paras):
                        doc.insert_paragraph(len(paras), "")
                        idx = len(doc.paragraphs()) - 1
                    compose.write_letter_at(doc, idx, text)
            elif canvas is None:
                raise ValueError("Документ не открыт.")
            elif target.get("caret") is not None:
                canvas.anchor, canvas.caret = target.get("anchor"), target.get("caret")
                quickedit.replace_in_letter(canvas, text)
            else:
                target["session"].snapshot()
                doc.insert_paragraph(len(doc.paragraphs()), text)
        elif kind == "deck":
            from . import compose
            doc = unwrap(target["session"].doc)
            target["session"].snapshot()
            if compose.structured(text):
                compose.write_deck(doc, text, replace=not doc.prs.slides)
            elif not doc.prs.slides:
                doc.add_slide("заголовок и текст", "", text)
            else:
                doc.set_body(target.get("slide", 0), text)
        elif kind == "book":
            from . import compose
            doc = unwrap(target["session"].doc)
            if compose.structured(text) or (text or "").count("\n") >= 1:
                target["session"].snapshot()
                compose.write_book(doc, text, replace=compose.sheet_is_blank(doc))
            else:
                if not target.get("addr"):
                    raise ValueError("Выберите ячейку.")
                target["session"].snapshot()
                doc.set_cell(target["addr"], text, sheet=target.get("sheet"))
        self.window.refresh()
        note = getattr(self.window, "note_edit", None)
        if note is not None:
            note()
        return True

    def quick_text(self, action, lang="английский"):
        if self._busy_flag:
            return None
        target = self.capture_target()
        src = (target.get("text") or "").strip()
        if not src:
            self._bubble("ai", "Выделите текст (или поставьте курсор в абзац, выберите слайд или ячейку) и нажмите действие ещё раз.")
            return None
        self._target = target
        self._quick_action = action
        title = dict((k, t) for k, t, _i in ACTIONS["letter"] + ACTIONS["book"]).get(action, action)
        self._bubble("user", "%s: «%s»" % (title if action != "translate" else "Перевести на %s" % lang, src[:300] + ("…" if len(src) > 300 else "")))
        prov = ai.provider(self.settings, self.prov.currentData())
        self._cancel = threading.Event()
        self._busy(True, "Спрашиваю «%s»… Можно остановить." % (prov.get("name") or prov.get("id")))
        self._thread = QThread(self)
        self._worker = TextWorker(quickedit.messages(action, src[:12000], lang), prov, self.settings, self._cancel)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._got_text)
        self._worker.failed.connect(self._fail)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.start()
        return True

    def _got_text(self, reply):
        used = getattr(self._worker, "used", None) or {}
        text = quickedit.clean_text(reply)
        self._busy(False, "Ответила «%s»." % used.get("name", "нейросеть"))
        if not text:
            self._bubble("ai", "Нейросеть вернула пустой ответ. Попробуйте ещё раз.")
            return
        try:
            self.apply_text(text, self._target)
        except Exception as exc:
            self._offer_insert(text, "не удалось заменить текст: %s" % exc)
            return
        self._bubble("ai", "Готово, текст заменён. Отменить — «Отменить правку» или Ctrl+Z.\n\n" + text[:1500], used.get("name", ""))

    def _offer_insert(self, text, reason):
        self._pending_text = text
        self.insert_btn.setVisible(bool(text))
        self._bubble("ai", "Действия не применены: %s" % reason)

    def insert_pending(self):
        if not self._pending_text:
            return
        try:
            self.apply_text(self._pending_text, self._target if self._target and self._target.get("session") is self.session else None)
        except Exception as exc:
            self._bubble("ai", "Не получилось вставить: %s" % exc)
            return
        self._bubble("ai", "Ответ вставлен в документ.")
        self._pending_text = ""
        self.insert_btn.hide()

    def make_slides(self):
        from .session import Session
        from .ui import target
        deck, n = letter_to_deck(target(self.session.doc))
        self.window._add_tab(Session(deck))
        self._bubble("ai", "Готово: презентация из %d слайд%s по заголовкам документа открыта в новой вкладке." % (n, "а" if 1 < n % 10 < 5 and n // 10 != 1 else ("" if n % 10 == 1 and n != 11 else "ов")))
        return n

    def _sync_web_row(self):
        prov = ai.provider(self.settings, self.prov.currentData())
        self.web_row.setVisible(prov.get("type") == "webchat")

    def _remember(self):
        self.settings["prov"] = self.prov.currentData()
        ai.save_settings(self.settings)
        self._sync_web_row()

    def _remember_site(self):
        self.settings["site"] = self.web_site.currentData()
        ai.save_settings(self.settings)
        if self._webchat_win is not None and self._webchat_win.isVisible():
            self._webchat_win.switch_site(self.settings["site"], custom_url=self.settings.get("custom_site_url") or "")

    def open_webchat(self, site_id=None):
        sid = site_id or self.web_site.currentData() or self.settings.get("site") or webchat.DEFAULT_SITE
        if self._webchat_win is None:
            self._webchat_win = webchat.create_window(self.window, sid, self.settings.get("custom_site_url") or "")
            if self._webchat_win is None:
                self._bubble("ai", "Встроенный браузер (PyQt6-WebEngine) не установлен. Открываю сайт в системном браузере.")
                self.open_site(sid)
                return None
            self._webchat_win.reply_ready.connect(self._on_webchat_reply)
            self._webchat_win.status_changed.connect(lambda msg: self.status.setText(msg))
            self._webchat_win.failed.connect(self._on_webchat_failed)
        else:
            self._webchat_win.switch_site(sid, custom_url=self.settings.get("custom_site_url") or "")
        self._webchat_win.show()
        self._webchat_win.raise_()
        return self._webchat_win

    def _start_webchat_task(self, prompt):
        sid = self.web_site.currentData() or self.settings.get("site") or webchat.DEFAULT_SITE
        win = self.open_webchat(sid)
        if win is None:
            return None
        self._web_step = 0
        self._web_history = []
        self._web_task = prompt
        self._web_stopped = False
        site = webchat.site_by_id(sid)
        self._busy(True, "Веб-чат %s: отправляю запрос… Можно остановить." % site["name"])
        full = webchat.build_prompt(self.session, prompt, step=0)
        win.ask_webchat(full, site_id=sid, custom_url=self.settings.get("custom_site_url") or "")
        return True

    def _on_webchat_reply(self, reply, site_name):
        kind = getattr(self.session.doc, "kind", None)
        step_info = webchat.parse_step(reply, kind=kind)
        self.handle_reply(reply, site_name)
        info = getattr(self.session, "last_apply", {}) or {}
        if (
            self._busy_flag
            and not self._web_stopped
            and not step_info.get("done", True)
            and self._web_step + 1 < webchat.MAX_STEPS
            and info.get("asked", 0) > 0
            and self._webchat_win is not None
        ):
            self._web_step += 1
            summary = "применено: %d" % info.get("applied", 0)
            if info.get("problems"):
                summary += "; ошибки: " + "; ".join(info["problems"][:4])
            self._web_history.append("Шаг %d: %s" % (self._web_step, summary))
            self.status.setText("Веб-чат %s: шаг %d…" % (site_name, self._web_step + 1))
            nxt = webchat.build_prompt(self.session, self._web_task, step=self._web_step, history=self._web_history)
            self._webchat_win.ask_webchat(nxt, site_id=self.web_site.currentData())
            return
        self._busy(False, "Ответ получен из «%s»." % site_name)

    def _on_webchat_failed(self, message):
        self._busy(False, message)
        self._bubble("ai", message)

    def _keys(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Нейросеть: ключи и адрес")
        form = QFormLayout(dlg)
        prov = ai.provider(self.settings, self.prov.currentData())
        base = QLineEdit(prov.get("base") or "")
        model = QLineEdit(prov.get("model") or "")
        key = QLineEdit(prov.get("key") or "")
        key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Адрес API", base)
        form.addRow("Модель", model)
        form.addRow("Ключ", key)
        sites = QComboBox()
        for site in ai.SITES:
            sites.addItem(site["name"], site["id"])
        idx = sites.findData(self.settings.get("site"))
        sites.setCurrentIndex(max(0, idx))
        form.addRow("Веб-чат", sites)
        ok = QPushButton("Сохранить")
        form.addRow(ok)

        def save():
            for item in self.settings["providers"]:
                if item["id"] == prov["id"]:
                    item["base"] = base.text().strip()
                    item["model"] = model.text().strip()
                    item["key"] = key.text()
            self.settings["site"] = sites.currentData()
            ai.save_settings(self.settings)
            dlg.accept()

        ok.clicked.connect(save)
        web = QPushButton("Открыть встроенный веб-чат")
        web.clicked.connect(lambda: self.open_webchat(sites.currentData()))
        form.addRow(web)
        ext = QPushButton("Открыть веб-чат в системном браузере")
        ext.clicked.connect(lambda: self.open_site(sites.currentData()))
        form.addRow(ext)
        dlg.resize(520, 280)
        dlg.exec()

    def open_site(self, site_id):
        url = next((s["url"] for s in ai.SITES if s["id"] == site_id), None)
        if url:
            return QDesktopServices.openUrl(QUrl(url))
        return False

    def _bubble(self, who, text, extra=""):
        c = T.current()
        safe = html.escape(str(text)).replace("\n", "<br>")
        if who == "user":
            self.log.append("<table width='100%%' cellspacing='0' cellpadding='0'><tr><td width='15%%'></td>"
                            "<td bgcolor='%s' style='padding:8px; color:%s'><b>Вы</b><br>%s</td></tr></table>" % (c["bubble_user"], c["fg"], safe))
        elif who == "tool":
            self.log.append("<p style='color:%s; margin:2px 0'>⚙ %s</p>" % (c["fg_muted"], safe))
        else:
            name = html.escape(extra or "Помощник")
            self.log.append("<table width='100%%' cellspacing='0' cellpadding='0'><tr>"
                            "<td bgcolor='%s' style='padding:8px; color:%s'><b>%s</b><br>%s</td><td width='15%%'></td></tr></table>" % (
                                c["bubble_ai"], c["fg"], name, safe))

    def _note(self, who, text):
        if who == "Вы":
            self._bubble("user", text)
        else:
            self._bubble("ai", text, "Офис" if who == "Офис" else "Помощник")

    def show_turn(self, user, say, results):
        self._bubble("user", user)
        self._bubble("ai", say or "Готово.")
        for item in results:
            self._bubble("tool", "%s → %s" % (item["tool"], str(item["result"])[:500].replace("\n", " ")))

    def _busy(self, on, text=""):
        self._busy_flag = on
        self.send_btn.setEnabled(not on)
        self.cancel_btn.setEnabled(on)
        self.input.setReadOnly(on)
        self.prov.setEnabled(not on)
        for b in self.chip_buttons.values():
            b.setEnabled(not on)
        if on:
            self.bar.show()
            self.status.setText(text or "Запрос к модели…")
        else:
            self.bar.hide()
            self.status.setText(text)

    def send(self):
        from .ui import ChatWorker
        text = self.input.toPlainText().strip()
        if not text or self._busy_flag:
            return None
        self.input.clear()
        self.insert_btn.hide()
        self._pending_text = ""
        self._last_prompt = text
        self._target = self.capture_target()
        self._bubble("user", text)
        if text.startswith("{") or text.startswith("```"):
            self.handle_reply(text, "Вставленный ответ")
            return None
        prov = ai.provider(self.settings, self.prov.currentData())
        if prov.get("type") == "webchat":
            return self._start_webchat_task(text)
        self._cancel = threading.Event()
        self._busy(True, "Спрашиваю «%s»… Можно остановить." % (prov.get("name") or prov.get("id")))
        self._thread = QThread(self)
        self._worker = ChatWorker(self.session, text, prov, self._cancel, 45, settings=self.settings)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._got)
        self._worker.failed.connect(self._fail)
        self._worker.switched.connect(lambda name: self.status.setText("Первая нейросеть не ответила, спрашиваю «%s»…" % name))
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.start()
        return True

    def cancel_ask(self):
        self._web_stopped = True
        if self._webchat_win is not None:
            self._webchat_win.stop_task()
        if self._cancel is not None:
            self._cancel.set()
        self.status.setText("Останавливаю запрос…")

    def _got(self, reply):
        used = getattr(self.session, "answered_by", None) or {}
        self._busy(False, "Ответила «%s»." % used.get("name", "нейросеть") if used else "")
        self.handle_reply(reply, used.get("name") if used else "")

    def handle_reply(self, reply, who=""):
        try:
            say, results = self.session.apply_reply(reply, confirm=self._confirm)
        except Exception as exc:
            self._offer_insert(quickedit.clean_text(reply), "не разобрала ответ (%s)" % exc)
            return
        info = getattr(self.session, "last_apply", {}) or {}
        for item in results:
            self._bubble("tool", "%s %s → %s" % ("✓" if item.get("ok") else "✗", item["tool"], str(item["result"])[:500]))
        if info.get("applied"):
            self._bubble("ai", say or "Готово.", who)
            self.window.refresh()
            note = getattr(self.window, "note_edit", None)
            if note is not None:
                note()
            return
        target = self._target or {}
        text = quickedit.clean_text(say or reply)
        if info.get("plain") and text and quickedit.is_edit_request(self._last_prompt) and target.get("text"):
            try:
                self.apply_text(text, target)
                self._bubble("ai", "Нейросеть ответила текстом без команд — заменила им выделенный фрагмент. Отменить — «Отменить правку».\n\n" + text[:1500], who)
                return
            except Exception as exc:
                self._offer_insert(text, "не удалось заменить текст: %s" % exc)
                return
        if info.get("asked"):
            reason = "; ".join(info.get("problems") or []) or "команды не подошли к документу"
            self._bubble("ai", say or "", who) if say else None
            self._offer_insert(text if info.get("plain") else "", reason)
            self.window.refresh()
            note = getattr(self.window, "note_edit", None)
            if note is not None:
                note()
            return
        if info.get("plain"):
            self._bubble("ai", text, who)
            self._offer_insert(text, "нейросеть ответила текстом без команд. Его можно вставить в документ кнопкой ниже")
            return
        self._bubble("ai", (say or "Нейросеть ничего не стала менять.") + "\n\nДействия не применены: нейросеть не предложила правок.", who)

    def _fail(self, message):
        text = message or "неизвестная ошибка"
        if "отменён" in text:
            self._busy(False)
            self._bubble("ai", "Запрос отменён.")
            return
        self._busy(False, "Не получилось. Нажмите «Проверить подключение к ИИ», чтобы узнать подробности.")
        self._bubble("ai", text + "\n\nМожно открыть веб-чат (кнопка с ключом) и вставить его ответ JSON в поле.")

    def check(self):
        prov = ai.provider(self.settings, self.prov.currentData())
        if prov.get("type") == "webchat":
            ok = webchat.webengine_available()
            msg = "✓ Встроенный веб-чат доступен (Google Gemini и др.)." if ok else "✗ PyQt6-WebEngine не установлен — доступно открытие в системном браузере."
            self.state.setText("● Веб-чат готов" if ok else "● системный браузер")
            self._bubble("ai", msg, "Проверка")
            return
        if self._check_thread is not None and self._check_thread.isRunning():
            return
        from .ui import CheckWorker
        self.check_btn.setEnabled(False)
        self.state.setText("проверяю…")
        self._bubble("ai", "Проверяю подключение: короткий тестовый запрос, без текста документа…", "Проверка")
        self._check_thread = QThread(self)
        self._check_worker = CheckWorker(self.settings, self.prov.currentData())
        self._check_worker.moveToThread(self._check_thread)
        self._check_thread.started.connect(self._check_worker.run)
        self._check_worker.done.connect(self._checked)
        self._check_worker.done.connect(self._check_thread.quit)
        self._check_thread.start()

    def _checked(self, report):
        self.check_btn.setEnabled(True)
        ok = "✓" in report
        self.state.setText("● ИИ доступен" if ok else "● нет связи с ИИ")
        self._bubble("ai", report, "Проверка")

    def _confirm(self, tool, args):
        answer = QMessageBox.question(self, "Подтвердите", "Нейросеть хочет выполнить %s.\nРазрешить?" % tool)
        return answer == QMessageBox.StandardButton.Yes

    def retint(self):
        for b in self.findChildren(QToolButton) + self.findChildren(QPushButton):
            key = getattr(b, "_icon_key", None)
            if key:
                b.setIcon(icons.icon(key, T.current()))
