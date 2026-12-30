# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Состав ленты для «Письма», «Таблиц» и «Презентаций»: вкладки, группы и контекстные вкладки."""

from .ribbon import Ribbon, menu


def _common_view(r, w):
    page = r.add_tab("Экран")
    gv = page.group("Режим")
    gv.big("page", "Режим просмотра", w.toggle_view_mode, "Чистый просмотр документа без панелей правки (F9)")
    g = page.group("Оформление")
    g.big("dark", "Сменить тему", w.toggle_theme, "Светлая или тёмная тема, контраст WCAG AA")
    g.small("page", "Светлая", lambda: w.set_theme("light"))
    g.small("dark", "Тёмная", lambda: w.set_theme("dark"))
    g = page.group("Размер")
    g.big("zoomin", "100%", lambda: w.status_panel.slider.setValue(100), "Масштаб 100%")
    g.small("zoomin", "Крупнее", lambda: w.status_panel.slider.setValue(w.status_panel.slider.value() + 10))
    g.small("search", "Мельче", lambda: w.status_panel.slider.setValue(w.status_panel.slider.value() - 10))
    g = page.group("Панели")
    g.big("panel", "Помощник ИИ", w.toggle_assistant, "Показать или скрыть боковую панель помощника")
    g.big("search", "Команды", w._commands, "Найти любую команду по названию (Ctrl+K)")
    g.small("layout", "Свернуть ленту", r.toggle_collapsed)
    return page


def _assistant_group(page, w, actions):
    g = page.group("Помощник")
    g.big("ai", "Помощник", w.show_assistant, "Открыть панель помощника")
    for key, text, ic in actions[:3]:
        g.small(ic, text, lambda k=key: w.quick_ai(k))
    return g


def letter(w, view):
    from . import wedit
    from . import wtabedit as TE
    r = Ribbon()
    r.file_clicked.connect(w.show_start)
    canvas = view.canvas
    home = r.add_tab("Текст")
    g = home.group("Обмен")
    g.big("paste", "Вставить", lambda: view.clipboard("paste"), "Вставить из буфера (Ctrl+V)")
    g.small("cut", "Вырезать", lambda: view.clipboard("cut"))
    g.small("copy", "Копировать", lambda: view.clipboard("copy"))
    g = home.group("Начертание")
    g.line(view.font_box, view.size_box)
    g.line(g.glyph("Ж", "Полужирный (Ctrl+B)", lambda: canvas.toggle("bold"), bold=True),
           g.glyph("К", "Курсив (Ctrl+I)", lambda: canvas.toggle("italic"), italic=True),
           g.glyph("Ч", "Подчёркнутый (Ctrl+U)", lambda: canvas.toggle("underline"), underline=True),
           g.glyph("abc", "Зачёркнутый", lambda: canvas.toggle("strike")),
           g.glyph("x²", "Надстрочный", lambda: canvas.apply_format(vert="superscript")),
           g.glyph("x₂", "Подстрочный", lambda: canvas.apply_format(vert="subscript")))
    g.line(g.glyph("A", "Цвет текста", view._color),
           g.glyph("▮", "Выделение маркером", lambda: canvas.apply_format(highlight="yellow")))
    g = home.group("Строки и отступы")
    g.line(g.glyph("⯇", "По левому краю", lambda: view._para(lambda p: wedit.set_alignment(p, "left"))),
           g.glyph("≡", "По центру", lambda: view._para(lambda p: wedit.set_alignment(p, "center"))),
           g.glyph("⯈", "По правому краю", lambda: view._para(lambda p: wedit.set_alignment(p, "right"))),
           g.glyph("☰", "По ширине", lambda: view._para(lambda p: wedit.set_alignment(p, "both"))))
    g.line(g.glyph("•", "Маркированный список", lambda: view._list("bullet")),
           g.glyph("1.", "Нумерованный список", lambda: view._list("decimal")),
           g.glyph("→", "Увеличить отступ", lambda: view._indent(36)),
           g.glyph("←", "Уменьшить отступ", lambda: view._indent(-36)))
    g.line(g.glyph("1,0", "Одинарный интервал", lambda: view._para(lambda p: wedit.set_line_spacing(p, 1.0))),
           g.glyph("1,5", "Междустрочный 1,5", lambda: view._para(lambda p: wedit.set_line_spacing(p, 1.5))),
           g.glyph("2,0", "Двойной интервал", lambda: view._para(lambda p: wedit.set_line_spacing(p, 2.0))))
    g = home.group("Стиль абзаца")
    g.line(view.style_box)
    g.line(g.glyph("Заголовок 1", "Стиль «Заголовок 1»", lambda: view.quick_style("Heading1")),
           g.glyph("Обычный", "Стиль «Обычный»", lambda: view.quick_style("Normal")))
    g.line(g.glyph("Название", "Стиль «Название»", lambda: view.quick_style("Title")),
           g.glyph("Цитата", "Стиль «Цитата»", lambda: view.quick_style("Quote")))
    g = home.group("Поиск")
    g.big("find", "Найти и заменить", view.find_replace, "Найти и заменить текст во всём документе")
    from .assistant import ACTIONS
    _assistant_group(home, w, ACTIONS["letter"][:4])
    ins = r.add_tab("Добавить")
    g = ins.group("Разрывы")
    g.big("pagebreak", "Разрыв страницы", view._page_break)
    g.small("section", "Разрыв раздела", view._section_break)
    g.small("clean", "Убрать пустые", view._blank_pages, "Найти пустые страницы и убрать лишние абзацы и разрывы")
    g = ins.group("Таблица")
    g.big("table", "Таблица", view._table, "Вставить таблицу")
    g.small("maketable", "Текст в таблицу", view._table_menu)
    g.small("sheet", "Из книги .xlsx", view._table_from_book)
    g = ins.group("Картинки")
    g.big("image", "Рисунок", view._image)
    g.big("equation", "Формула", view._equation, "Редактор формул")
    g = ins.group("Ссылки и сноски")
    g.small("link", "Ссылка", w._link)
    g.small("footnote", "Сноска", view._footnote)
    g.small("toc", "Оглавление", view._toc)
    g = ins.group("Шапка и подвал")
    g.big("header", "Шапка и подвал", view._headers)
    g.small("pagenum", "Номера страниц", view._page_numbers)
    g = ins.group("Письма по списку")
    g.big("mail", "По списку", view._merge, "Слияние с таблицей xlsx или csv")
    lay = r.add_tab("Страница")
    g = lay.group("Лист бумаги")
    g.big("margins", "Поля", view._margins, "Поля и ориентация страницы")
    g.big("columns", "Колонки", view._columns, "Газетные колонки раздела")
    g.small("section", "Разрыв раздела", view._section_break)
    g = lay.group("Отступы")
    g.small("alignright", "Отступ больше", lambda: view._indent(36))
    g.small("alignleft", "Отступ меньше", lambda: view._indent(-36))
    g.small("draft", "Интервал 1,5", lambda: view._para(lambda p: wedit.set_line_spacing(p, 1.5)))
    rev = r.add_tab("Проверка")
    g = rev.group("Грамотность")
    g.big("fix", "Исправить ошибки", lambda: w.quick_ai("fix"), "Помощник исправит выделенный текст или абзац")
    g.big("stats", "Статистика", view._stats, "Слова, знаки, абзацы и страницы")
    g = rev.group("Заметки на полях")
    g.big("comment", "Примечание", view._comment)
    g = rev.group("Правка с историей")
    g.line(view.track)
    g.line(view.markup)
    g = rev.group("Решение по правкам")
    g.big("accept", "Принять все", lambda: view._doc_call(lambda d: d.accept_changes()))
    g.big("reject", "Отклонить все", lambda: view._doc_call(lambda d: d.reject_changes()))
    g = rev.group("Файл")
    g.big("compat", "Совместимость", w._compat, "Проверить, что откроется в других редакторах без потерь")
    vw = _common_view(r, w)
    g = vw.group("Как показывать")
    g.big("page", "Страницы", lambda: view.mode.setCurrentIndex(0))
    g.big("draft", "Черновик", lambda: view.mode.setCurrentIndex(1))
    g.big("web", "Без страниц", lambda: view.mode.setCurrentIndex(2))
    td = r.add_tab("Таблица: вид", context="table")
    g = td.group("Готовые виды")
    for name in list(TE.PRESETS)[:6]:
        g.small("design", name.capitalize(), lambda n=name: view.table_op(lambda d, t, *_a: TE.style_table(d, t, n)))
    g = td.group("Линии")
    for title, edges in (("Внешние", "outer"), ("Внутренние", "inner"), ("Все", "all"), ("Нет", "none")):
        g.small("borders", title, lambda e=edges: view.table_op(lambda d, t, r1, c1, r2, c2: TE.set_cell_borders(d, t, r1, c1, r2, c2, e)))
    g = td.group("Ширина")
    g.big("resize", "Автоподбор", view._table_width, "Разовый автоподбор ширины столбцов")
    tl = r.add_tab("Таблица: ячейки", context="table")
    g = tl.group("Добавить")
    g.big("rowabove", "Вставить сверху", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.insert_row(d, t, r1, "above")))
    g.big("rowbelow", "Вставить снизу", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.insert_row(d, t, r2, "below")))
    g.small("colleft", "Вставить слева", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.insert_column(d, t, c1, "left")))
    g.small("colright", "Вставить справа", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.insert_column(d, t, c2, "right")))
    g = tl.group("Убрать")
    g.big("delete", "Удалить", None, "Удалить строки, столбцы или таблицу", menu=menu(None, [
        ("Строки", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.delete_row(d, t, r1, r2 - r1 + 1), True)),
        ("Столбцы", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.delete_column(d, t, c1, c2 - c1 + 1), True)),
        ("Таблицу", lambda: view.table_op(lambda d, t, *_a: TE.delete_table(d, t), True))]))
    g = tl.group("Склеить ячейки")
    g.big("merge", "Объединить", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.merge(d, t, r1, c1, r2, c2)))
    g.small("split", "Разбить", lambda: view._cell_range() and view._split_dialog(*view._cell_range()[:3]))
    g.small("split", "Снять объединение", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.unmerge(d, t, r1, c1)))
    g = tl.group("Выровнять")
    g.small("cols", "Выровнять ширину", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.distribute_columns(d, t, c1 if c2 > c1 else None, c2 if c2 > c1 else None)))
    g.small("rows", "Выровнять высоту", lambda: view.table_op(lambda d, t, *_a: TE.distribute_rows(d, t)))
    g = tl.group("Текст в ячейке")
    for title, how in (("Сверху", "top"), ("По центру", "center"), ("Снизу", "bottom")):
        g.small("layout", title, lambda h=how: view.table_op(lambda d, t, r1, c1, r2, c2: TE.set_cell_valign(d, t, r1, c1, h, r2, c2)))
    g = tl.group("Порядок и расчёт")
    g.big("sortaz", "Сортировка", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.sort_rows(d, t, c1)), "По этому столбцу, А→Я и 0→9")
    g.small("sortza", "По убыванию", lambda: view.table_op(lambda d, t, r1, c1, r2, c2: TE.sort_rows(d, t, c1, True)))
    g.small("functions", "Формула", lambda: view._cell_range() and view._formula_dialog(*view._cell_range()[:3]))
    g.small("draft", "В текст", lambda: view.table_op(lambda d, t, *_a: TE.table_to_text(d, t), True))
    im = r.add_tab("Рисунок", context="image")
    g = im.group("Текст вокруг")
    g.big("wrap", "Вокруг рамки", lambda: view.image_wrap("square"))
    g.small("wrap", "Сверху и снизу", lambda: view.image_wrap("topAndBottom"))
    g.small("image", "За текстом", lambda: view.image_wrap("behind"))
    g.small("image", "Перед текстом", lambda: view.image_wrap("front"))
    g = im.group("Где стоит")
    g.big("alignleft", "Слева", lambda: view.image_wrap("square", "left"))
    g.big("alignright", "Справа", lambda: view.image_wrap("square", "right"))
    g = im.group("Ширина")
    for mm in (40, 80, 120, 160):
        g.small("resize", "Ширина %d мм" % mm, lambda m=mm: view.image_width(m))
    return r


def book(w, view):
    from .ui import target
    r = Ribbon()
    r.file_clicked.connect(w.show_start)
    doc = lambda: target(view.session.doc)
    home = r.add_tab("Ячейки")
    g = home.group("Правка")
    g.big("find", "Найти и заменить", view._find, "Поиск по всем листам и замена")
    g.big("fill", "Заполнить", view._fill, "Продолжить ряд: числа, даты, месяцы, формулы")
    g = home.group("Вид ячеек")
    g.small("heading", "Полужирный", lambda: view.format_selection(bold=True))
    g.small("design", "Заливка", lambda: view.format_selection(fill="F6D98A"))
    g.small("calc", "Денежный", lambda: view.format_selection(number_format="#,##0.00 ₽"))
    g.small("stats", "Процент", lambda: view.format_selection(number_format="0%"))
    g.small("alignleft", "Влево", lambda: view.format_selection(align="left"))
    g.small("alignright", "Вправо", lambda: view.format_selection(align="right"))
    g = home.group("Закрепление")
    g.big("freeze", "Закрепить", lambda: view.run(lambda: doc().freeze(view.current_addr() or "A2", sheet=view.current_sheet())), "Закрепить строки выше и столбцы левее текущей ячейки")
    from .assistant import ACTIONS
    _assistant_group(home, w, ACTIONS["book"][:3])
    ins = r.add_tab("Добавить")
    g = ins.group("Листы")
    g.big("sheet", "Новый лист", w._sheet)
    g = ins.group("Графики")
    g.big("chart", "Диаграмма", w._chart, "Диаграмма по данным листа")
    g = ins.group("Сводки")
    g.big("pivot", "Сводная", view._pivot_dialog, "Сводная таблица")
    g.small("paste", "Умная вставка", view._smart_paste)
    fo = r.add_tab("Расчёт")
    g = fo.group("Быстрые формулы")
    g.big("sum", "Сумма столбца", view.autosum, "СУММ под выделенным столбцом")
    g.big("functions", "Вставить функцию", lambda: (view.formula.setFocus(), view.formula.setText("=")), "Ввести формулу в строке формул")
    g = fo.group("Пересчёт")
    g.big("calc", "Пересчитать", w._calc)
    g.big("audit", "Проверка формул", view._audit, "Аудит: ошибки, циклы, ссылки на пустые ячейки")
    da = r.add_tab("Обработка")
    g = da.group("Отбор и порядок")
    g.big("filter", "Фильтр", w._filter)
    g.small("sortaz", "По месяцам", lambda: view._sort_custom("месяцы"))
    g.small("sortaz", "По дням", lambda: view._sort_custom("дни"))
    g.small("sortaz", "По кварталам", lambda: view._sort_custom("кварталы"))
    g = da.group("Чистка")
    g.big("dedupe", "Удалить дубликаты", view._dedupe)
    g.big("pivot", "Обновить сводные", lambda: view.run(lambda: doc().refresh_pivots()))
    g = da.group("Статистика")
    g.big("stats", "Анализ данных", None, "Статистика, корреляция, регрессия, t-тест, ANOVA", menu=menu(None, [
        ("Описательная статистика", lambda: view._analysis("описательная")), ("Корреляция", lambda: view._analysis("корреляция")),
        ("Регрессия (первый столбец — Y)", lambda: view._analysis("регрессия")), ("t-тест (два столбца)", lambda: view._analysis("t-тест")),
        ("Дисперсионный анализ (ANOVA)", lambda: view._analysis("anova"))]))
    g.widget(view.data_button)
    rev = r.add_tab("Проверка")
    g = rev.group("Файл")
    g.big("compat", "Совместимость", w._compat)
    g.big("audit", "Аудит формул", view._audit)
    _common_view(r, w)
    return r


def deck(w, view):
    from .ui import target
    from .deck import THEMES
    r = Ribbon()
    r.file_clicked.connect(w.show_start)
    doc = lambda: target(view.session.doc)
    home = r.add_tab("Слайды")
    g = home.group("Слайд")
    g.big("slide", "Новый слайд", w._slide, "Новый слайд с заголовком и текстом")
    g.big("page", "Слайд-шоу", view.start_slideshow, "Показ презентации на весь экран (F5)")
    g.small("duplicate", "Дублировать", lambda: view.run(lambda: doc().duplicate_slide(view.index), view.index + 1))
    g.small("delete", "Удалить", lambda: view.run(lambda: doc().delete_slide(view.index), max(0, view.index - 1)))
    g.small("layout", "Изменить текст", view.edit_text, "Заголовок и текст слайда")
    g = home.group("Порядок")
    g.small("rowabove", "Выше", lambda: view.index > 0 and view.run(lambda: doc().move_slide(view.index, view.index - 1), view.index - 1))
    g.small("rowbelow", "Ниже", lambda: view.index < len(doc().prs.slides) - 1 and view.run(lambda: doc().move_slide(view.index, view.index + 1), view.index + 1))
    from .assistant import ACTIONS
    _assistant_group(home, w, ACTIONS["deck"][:4])
    ins = r.add_tab("Добавить")
    g = ins.group("Слайды")
    g.big("slide", "Новый слайд", w._slide)
    g = ins.group("Таблица")
    g.big("table", "Таблица", lambda: view.run(lambda: doc().add_table(view.index, 3, 3, [["", "", ""], ["", "", ""], ["", "", ""]]), view.index))
    g = ins.group("Картинки")
    g.big("image", "Рисунок", view.add_picture)
    g.big("design", "Фигура", lambda: view.run(lambda: doc().add_shape(view.index, "Текст"), view.index))
    ds = r.add_tab("Оформление")
    g = ds.group("Цветовые темы")
    for name in THEMES:
        g.big("theme", name.capitalize(), lambda n=name: view.run(lambda: doc().set_theme(n), view.index), "Тема «%s»" % name)
    tr = r.add_tab("Смена слайдов")
    g = tr.group("Как появляется слайд")
    for name in ("выцветание", "сдвиг", "появление", "нет"):
        g.big("transition", name.capitalize(), lambda n=name: view.run(lambda: doc().set_transition(view.index, n), view.index))
    an = r.add_tab("Движение")
    g = an.group("Появление первой фигуры")
    for text, eff in (("Выцветание", "fade"), ("Вытеснение", "wipe"), ("Вылет", "fly")):
        g.big("animation", text, lambda e=eff: view.run(lambda: doc().add_animation(view.index, 0, e), view.index))
    sh = r.add_tab("Показ")
    g = sh.group("Выступление")
    g.big("show", "Показ с заметками", w._show)
    g.big("notes", "Заметки", lambda: view.notes.setFocus())
    _common_view(r, w)
    return r


def build(window, view):
    kind = view.session.doc.kind
    return {"letter": letter, "book": book, "deck": deck}[kind](window, view)
