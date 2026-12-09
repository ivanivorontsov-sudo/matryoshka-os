# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Готовые действия помощника без JSON: нейросеть возвращает только новый текст, Офис сам заменяет выделение."""

import re

from . import replyfix

EDIT_ACTIONS = ("rewrite", "shorten", "translate", "fix")

ASK = {
    "rewrite": "Перепиши текст понятнее и живее, без канцелярита. Смысл, факты и язык оригинала сохрани.",
    "shorten": "Сократи текст примерно вдвое, оставь главное. Язык оригинала сохрани.",
    "translate": "Переведи текст на %s язык.",
    "fix": "Исправь орфографию, пунктуацию и опечатки. Больше ничего не меняй.",
}

SYSTEM = ("Ты — редактор текста. Верни ТОЛЬКО готовый текст результата: без кавычек, без пояснений, "
          "без заголовков вроде «Вот текст», без markdown и без JSON. Сохрани деление на абзацы.")

EDIT_WORDS = ("перепиш", "сократ", "короче", "перевед", "переведи", "исправ", "перефраз", "улучш", "rewrite", "translate",
              "shorten", "fix", "proofread", "отредактир", "упрост")

LEADS = re.compile(r"^\s*(вот|конечно|готово|исправленный|переписанный|сокращённый|сокращенный|переведённый|переведенный|"
                   r"here is|here's|sure|result|результат|ответ|текст)[^\n]{0,80}:\s*\n", re.I)


def messages(action, text, lang="английский"):
    ask = ASK[action] % lang if action == "translate" else ASK[action]
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "%s\n\nТекст:\n<<<\n%s\n>>>" % (ask, text)}]


def is_edit_request(prompt):
    low = (prompt or "").lower()
    return any(w in low for w in EDIT_WORDS)


def clean_text(reply):
    s = replyfix.clean(reply)
    m = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", s, re.S)
    if m:
        s = m.group(1).strip()
    if s[:1] in "{[":
        data = replyfix.pick(s)
        if isinstance(data, dict):
            for key in ("text", "result", "content", "say", "answer", "reply", "output"):
                if isinstance(data.get(key), str) and data[key].strip():
                    s = data[key].strip()
                    break
            else:
                acts = replyfix._as_actions(data)
                texts = [a.get("args", {}).get("text") for a in acts if isinstance(a.get("args"), dict)]
                texts = [t for t in texts if isinstance(t, str) and t.strip()]
                if texts:
                    s = "\n".join(texts)
    s = s.replace("<<<", "").replace(">>>", "").strip()
    s = LEADS.sub("", s, count=1).strip()
    for a, b in (("«", "»"), ('"', '"'), ("“", "”"), ("'", "'")):
        if len(s) > 1 and s.startswith(a) and s.endswith(b) and s.count(a) == 1 and s.count(b) in (1, 2):
            s = s[len(a):-len(b)].strip()
    return s


def replace_in_letter(canvas, text):
    """Заменяет выделение (или абзац под курсором) текстом. Возвращает число вставленных знаков."""
    from . import wedit
    if canvas.caret is None:
        raise ValueError("Поставьте курсор в абзац или выделите текст.")
    if canvas.selection() is None:
        para, part, _off = canvas.caret
        canvas.anchor = (para, part, 0)
        canvas.caret = (para, part, wedit.length(para))
    canvas.paste(text)
    return len(text)


def source_text(view):
    canvas = getattr(view, "canvas", None)
    if canvas is not None:
        from . import wedit
        if canvas.selection() is not None:
            return canvas.selected_text()
        if canvas.caret is not None:
            return wedit.para_text(canvas.caret[0])
        return ""
    return ""
