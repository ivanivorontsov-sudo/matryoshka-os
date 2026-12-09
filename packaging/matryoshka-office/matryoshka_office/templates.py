# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Шаблоны начального экрана: готовые документы, книги и презентации."""

import datetime

from .session import Session, new


def _letter(blocks):
    s = new("letter")
    doc = s.doc
    first = True
    for style, text in blocks:
        if first:
            doc.set_paragraph_text(0, text)
            if style:
                doc.set_style(0, style)
            first = False
            continue
        doc.insert_paragraph(len(doc.paragraphs()), text, style)
    doc._ensure_named_styles()
    s.undo_stack.clear()
    return s


def business_letter():
    today = datetime.date.today().strftime("%d.%m.%Y")
    return _letter([
        ("Normal", "ООО «Матрёшка» · ул. Светланская, 1 · Владивосток"),
        ("Normal", today),
        ("Normal", "Кому: Иванову Ивану Ивановичу"),
        ("Title", "Деловое письмо"),
        ("Normal", "Уважаемый Иван Иванович!"),
        ("Normal", "Пишем вам по поводу… Здесь основной текст письма: суть вопроса, предложение и сроки."),
        ("Normal", "Будем рады ответу до …"),
        ("Normal", "С уважением,"),
        ("Normal", "Иван Воронцов"),
    ])


def report():
    return _letter([
        ("Title", "Отчёт о работе"),
        ("Normal", "Период: …   Автор: …"),
        ("Heading1", "1. Итоги"),
        ("Normal", "Коротко о главном: что сделано, цифры, выводы."),
        ("Heading1", "2. Подробности"),
        ("Heading2", "2.1. Что получилось"),
        ("Normal", "…"),
        ("Heading2", "2.2. Что не получилось"),
        ("Normal", "…"),
        ("Heading1", "3. Планы"),
        ("Normal", "…"),
    ])


def resume():
    return _letter([
        ("Title", "Иван Воронцов"),
        ("Normal", "Владивосток · телефон · почта"),
        ("Heading1", "Цель"),
        ("Normal", "Кем хочу работать и чем буду полезен."),
        ("Heading1", "Опыт работы"),
        ("Heading2", "Компания, должность · 2022 — сейчас"),
        ("Normal", "Достижения в цифрах."),
        ("Heading1", "Образование"),
        ("Normal", "Вуз, специальность, год."),
        ("Heading1", "Навыки"),
        ("Normal", "…"),
    ])


def budget():
    s = new("book")
    b = s.doc
    rows = [["Статья", "План", "Факт", "Разница"],
            ["Жильё", 30000, 30000], ["Продукты", 20000, 22450], ["Транспорт", 5000, 4300],
            ["Связь", 1500, 1500], ["Развлечения", 6000, 7900], ["Накопления", 15000, 12000]]
    b.set_range("A1", rows)
    for r in range(2, len(rows) + 1):
        b.set_formula("D%d" % r, "=B%d-C%d" % (r, r))
    end = len(rows)
    b.set_cell("A%d" % (end + 1), "Итого")
    for col in "BCD":
        b.set_formula("%s%d" % (col, end + 1), "=SUM(%s2:%s%d)" % (col, col, end))
    for col in "ABCD":
        b.format_cell("%s1" % col, bold=True, fill="F3DCD4")
        b.format_cell("%s%d" % (col, end + 1), bold=True)
    for r in range(2, end + 2):
        for col in "BCD":
            b.format_cell("%s%d" % (col, r), number_format="#,##0 ₽")
    b.set_column_width("A", 22)
    for col in "BCD":
        b.set_column_width(col, 14)
    b.freeze("A2")
    b.add_chart(kind="bar", data_ref="B1:C%d" % end, cats_ref="A2:A%d" % end, title="План и факт", anchor="F2")
    s.undo_stack.clear()
    return s


def invoice():
    s = new("book")
    b = s.doc
    b.set_range("A1", [["Счёт на оплату №", "1"], ["Дата", datetime.date.today().strftime("%d.%m.%Y")], ["Покупатель", "…"], []])
    b.set_range("A5", [["Наименование", "Кол-во", "Цена", "Сумма"], ["Услуга", 1, 10000], ["Товар", 3, 2500]])
    for r in (6, 7):
        b.set_formula("D%d" % r, "=B%d*C%d" % (r, r))
    b.set_cell("C9", "Итого")
    b.set_formula("D9", "=SUM(D6:D8)")
    for col in "ABCD":
        b.format_cell("%s5" % col, bold=True, fill="F3DCD4")
    b.format_cell("A1", bold=True, size=14)
    b.format_cell("C9", bold=True)
    b.format_cell("D9", bold=True, number_format="#,##0.00 ₽")
    b.set_column_width("A", 28)
    s.undo_stack.clear()
    return s


def pitch():
    s = new("deck")
    d = s.doc
    d.add_slide("заголовок", "Название проекта", "Кто мы и что предлагаем")
    for title, body in (("Проблема", "Какую боль решаем\nДля кого"),
                        ("Решение", "Как работает продукт\nЧем лучше остальных"),
                        ("Рынок", "Размер рынка\nКлиенты и каналы"),
                        ("План", "Этапы\nСроки\nЧто нужно от вас")):
        d.add_slide("заголовок и текст", title, body)
    s.undo_stack.clear()
    return s


def lesson():
    s = new("deck")
    d = s.doc
    d.add_slide("заголовок", "Тема урока", "Класс · дата")
    for title, body in (("Цели", "Что узнаем\nЧто научимся делать"),
                        ("Главное", "Определение\nПример"),
                        ("Задание", "Решите задачи 1–3"),
                        ("Итоги", "Что запомнить\nДомашнее задание")):
        d.add_slide("заголовок и текст", title, body)
    s.undo_stack.clear()
    return s


TEMPLATES = (
    ("letter", "blank", "Новый документ", "page", lambda: new("letter")),
    ("letter", "letter", "Деловое письмо", "mail", business_letter),
    ("letter", "report", "Отчёт", "toc", report),
    ("letter", "resume", "Резюме", "heading", resume),
    ("book", "blank", "Новая книга", "sheet", lambda: new("book")),
    ("book", "budget", "Бюджет на месяц", "chart", budget),
    ("book", "invoice", "Счёт на оплату", "calc", invoice),
    ("deck", "blank", "Новая презентация", "slide", lambda: new("deck")),
    ("deck", "pitch", "О проекте", "show", pitch),
    ("deck", "lesson", "Урок", "notes", lesson),
)


def make(kind, key):
    for k, name, _title, _icon, fn in TEMPLATES:
        if k == kind and name == key:
            sess = fn()
            if not isinstance(sess, Session):
                raise TypeError("шаблон вернул не сессию")
            return sess
    raise KeyError("нет шаблона %s/%s" % (kind, key))
