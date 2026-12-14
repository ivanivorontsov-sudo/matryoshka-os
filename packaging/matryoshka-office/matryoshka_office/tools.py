# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Инструменты нейросети. Каждый инструмент меняет модель документа, а не «дописывает абзац»."""

import json

from lxml import etree

from . import macros
from .ooxml import dump, parse

TOOLS = {
    "structure": "сводка документа: {}",
    "set_paragraph_text": "текст абзаца: {index, text}",
    "insert_paragraph": "вставить абзац: {index, text, style?}",
    "delete_paragraph": "удалить абзац: {index}",
    "set_style": "стиль абзаца: {index, style} — Heading1, Heading2, Title, Quote, Normal или по-русски",
    "set_font": "шрифт абзаца или фрагмента: {index, name?, size?, bold?, italic?, underline?, color?, run?}",
    "set_alignment": "выравнивание абзаца: {index, align}",
    "set_spacing": "интервал абзаца в твипах: {index, before?, after?, line?}",
    "insert_page_break": "разрыв страницы в конце абзаца: {index}",
    "insert_table": "таблица в тексте: {after, rows, cols, data?}",
    "set_cell_text": "текст ячейки таблицы документа: {table, row, col, text}",
    "merge_cells": "объединить ячейки таблицы: {table, r1, c1, r2, c2}",
    "set_table_borders": "границы таблицы: {table, color?, size?}",
    "set_cell_shading": "заливка ячейки: {table, row, col, color}",
    "set_cell_font": "шрифт ячейки таблицы: {table, row, col, name?, size?, bold?, color?}",
    "autofit_table": "разовый автоподбор ширины столбцов, потом ширины жёсткие: {table, mode?} — mode contents (по содержимому) или window (по окну)",
    "set_column_widths": "жёсткие ширины столбцов таблицы в мм: {table, widths_mm}",
    "set_section": "раздел: {index, orientation?, columns?, margin_mm?, width_mm?, height_mm?}",
    "split_section": "разрыв раздела после абзаца: {after}",
    "set_header": "верхний колонтитул: {text, section?}",
    "set_footer": "нижний колонтитул: {text, section?}",
    "insert_toc": "собрать оглавление по заголовкам: {}",
    "insert_footnote": "сноска: {paragraph, text}",
    "insert_endnote": "концевая сноска: {paragraph, text}",
    "insert_hyperlink": "гиперссылка: {paragraph, text, url}",
    "insert_bookmark": "закладка: {paragraph, name}",
    "insert_cross_reference": "перекрёстная ссылка: {paragraph, bookmark, text?}",
    "add_comment": "комментарий: {paragraph, text, author?}",
    "track_replace": "исправление с сохранением старого текста: {paragraph, old, new, author?}",
    "accept_changes": "принять все исправления: {}",
    "reject_changes": "отклонить все исправления: {}",
    "find_replace": "найти и заменить: {find, replace, match_case?}",
    "set_list": "список абзаца: {paragraph, kind} — bullet, decimal или none",
    "insert_image": "картинка в абзац: {paragraph, path, width_mm?}",
    "insert_equation": "формула (линейная запись как LaTeX: \\frac{a}{b}, x^{2}, \\sqrt{x}, \\sum_{i=1}^{n}): {paragraph, source, display?}",
    "set_equation": "заменить формулу номер index: {index, source}",
    "set_header_row": "повторять первую строку таблицы на каждой странице: {table, on?}",
    "set_row_cant_split": "не разрывать строку таблицы между страницами: {table, row, on?}",
    "document_statistics": "статистика: слова, знаки с пробелами и без, абзацы, слова со сносками: {selection?} — selection это текст для подсчёта отдельно",
    "remove_blank_pages": "убрать пустые страницы: лишние пустые абзацы и разрывы, абзац после таблицы в конце сжимается: {}",
    "set_page_numbers": "номера страниц: {section?, template?, align?, where?, start?, fmt?} — template вроде «Страница {PAGE} из {NUMPAGES}», where header/footer, fmt decimal/upperRoman/lowerRoman",
    "set_first_page_different": "особый колонтитул первой страницы: {section?, on?}",
    "set_section_break": "тип разрыва раздела: {section, kind} — nextPage, continuous, evenPage, oddPage, nextColumn",
    "float_image": "обтекание картинки текстом: {image_index?, wrap?, align?, width_mm?} — wrap square/tight/topAndBottom/behind/front",
    "format_text": "оформить часть абзаца по подстроке: {paragraph, find, bold?, italic?, underline?, strike?, color?, highlight?, size?, font?, vert?}",
    "set_indent": "отступы абзаца в пунктах: {paragraph, left?, right?, first_line?, hanging?}",
    "set_line_spacing": "межстрочный интервал: {paragraph, multiple?} или {paragraph, exact_pt?}",
    "insert_merge_field": "поле слияния в конец абзаца: {paragraph, name}",
    "mail_merge": "слияние с xlsx/csv: {data, output?, per_file?, name_field?} — без output возвращает число записей и поля",
    "set_sheet_cell": "ячейка листа: {addr, value, sheet?}",
    "set_formula": "формула .xlsx: {addr, formula, sheet?}",
    "set_range": "прямоугольник значений: {addr, rows, sheet?}",
    "format_cell": "формат ячейки: {addr, sheet?, name?, size?, bold?, italic?, color?, fill?, number_format?, align?, border?}",
    "merge_range": "объединить диапазон листа: {range, sheet?}",
    "add_sheet": "новый лист: {name}",
    "rename_sheet": "переименовать лист: {old, new}",
    "delete_sheet": "удалить лист: {name}",
    "set_column_width": "ширина столбца: {column, width, sheet?}",
    "set_row_height": "высота строки: {row, height, sheet?}",
    "freeze_panes": "закрепить области: {addr, sheet?}",
    "auto_filter": "автофильтр: {ref, sheet?, column?, values?}",
    "conditional_format": "условное форматирование: {ref, kind?, operator?, formula?, color?, sheet?}",
    "add_chart": "диаграмма: {kind?, data_ref?, cats_ref?, title?, anchor?, sheet?}",
    "create_pivot": "простая сводка формулами SUMIF/COUNTIF/AVERAGEIF (для настоящей сводной — pivot_table): {sheet, key_col, value_col, dest?, agg?}",
    "add_validation": "список допустимых значений: {ref, values, sheet?}",
    "evaluate": "пересчитать формулы: {}",
    "add_slide": "новый слайд: {layout?, title?, body?}",
    "set_slide_title": "заголовок слайда: {index, text}",
    "set_slide_body": "основной текст слайда: {index, text}",
    "set_notes": "заметки докладчика: {index, text}",
    "add_slide_shape": "фигура: {index, text?, shape?, left?, top?, width?, height?}",
    "set_shape_text": "текст фигуры: {index, shape, text}",
    "set_slide_font": "шрифт фигуры: {index, shape, name?, size?, bold?, color?}",
    "add_slide_table": "таблица на слайде: {index, rows, cols, data?}",
    "add_slide_picture": "картинка на слайде: {index, path, left?, top?, width?}",
    "set_transition": "переход: {index, kind} — выцветание, сдвиг, появление, нет",
    "add_animation": "анимация появления фигуры: {index, shape?, effect?}",
    "set_theme": "тема презентации: {name} — матрёшка, море, бумага, ночь",
    "delete_slide": "удалить слайд: {index}",
    "duplicate_slide": "копия слайда с картинками, диаграммами, анимацией и заметками: {index, to?}",
    "move_slide": "переставить слайд: {index, to}",
    "slide_table_rows": "строки таблицы на слайде: {index, at, count?, shape?, delete?} — объединения растягиваются/сжимаются",
    "slide_table_cols": "столбцы таблицы на слайде: {index, at, count?, shape?, delete?} — ширина таблицы сохраняется",
    "set_macro": "записать макрос Матрёшка-скрипта: {name, source}",
    "run_macro": "выполнить макрос: {name}",
    "translate_vba": "перевести текст VBA в Матрёшка-скрипт и записать: {source, name?}",
    "extract_vba": "извлечь текст VBA из сохранённого проекта: {}",
    "list_parts": "список частей пакета OOXML: {}",
    "read_part": "прочитать XML-часть (до 20000 знаков): {part}",
    "replace_in_part": "заменить уникальный фрагмент XML-части, кроме двоичных макросов: {part, find, replace}",
}

CONFIRM = {"run_macro", "delete_paragraph", "delete_sheet", "delete_slide", "replace_in_part", "accept_changes", "reject_changes"}


BOOK_TOOLS = {"set_sheet_cell", "set_formula", "set_range", "format_cell", "merge_range", "add_sheet", "rename_sheet",
              "delete_sheet", "set_column_width", "set_row_height", "freeze_panes", "auto_filter", "conditional_format",
              "add_chart", "create_pivot", "add_validation", "evaluate"}
DECK_TOOLS = {"add_slide", "set_slide_title", "set_slide_body", "set_notes", "add_slide_shape", "set_shape_text",
              "set_slide_font", "add_slide_table", "add_slide_picture", "set_transition", "add_animation", "set_theme",
              "delete_slide", "duplicate_slide", "move_slide", "slide_table_rows", "slide_table_cols"}
COMMON_TOOLS = {"structure", "set_macro", "run_macro", "translate_vba", "extract_vba", "list_parts", "read_part", "replace_in_part"}


def for_kind(kind=None):
    if kind is None:
        return dict(TOOLS)
    if kind == "book":
        keep = BOOK_TOOLS | COMMON_TOOLS
    elif kind == "deck":
        keep = DECK_TOOLS | COMMON_TOOLS
    else:
        keep = set(TOOLS) - BOOK_TOOLS - DECK_TOOLS
    return {k: v for k, v in TOOLS.items() if k in keep}


def catalog(kind=None):
    return "\n".join("- %s: %s" % item for item in for_kind(kind).items())


def apply(doc, tool, args):
    args = args or {}
    if tool not in TOOLS:
        raise ValueError("нет инструмента " + str(tool))
    fn = _DISPATCH.get(tool)
    if fn is None:
        raise ValueError("инструмент не подключён: " + tool)
    return fn(doc, args)


def _need(doc, kind):
    if doc.kind != kind:
        raise ValueError("инструмент относится к документу «%s», открыт «%s»" % (kind, doc.kind))


def _structure(doc, args):
    return json.dumps(doc.structure(), ensure_ascii=False, default=str)[:20000]


def _letter(name):
    def run(doc, args):
        _need(doc, "letter")
        return getattr(doc, name)(*_args(name, args))
    return run


def _args(name, args):
    return args


def _set_paragraph_text(doc, a):
    _need(doc, "letter")
    text = a.get("text", "")
    if _rich(text):
        from . import compose
        return "текст разобран на %d блоков" % compose.write_letter_at(doc, int(a["index"]), text)
    return doc.set_paragraph_text(int(a["index"]), text)


def _insert_paragraph(doc, a):
    _need(doc, "letter")
    text = a.get("text", "")
    index = int(a.get("index", 0))
    if _rich(text):
        from . import compose
        before = len(doc.paragraphs())
        doc.insert_paragraph(index, "", a.get("style"))
        at = index if index < before else before
        return "текст разобран на %d блоков" % compose.write_letter_at(doc, at, text)
    return doc.insert_paragraph(index, text, a.get("style"))


def _rich(text):
    raw = str(text or "")
    if "\n" not in raw and "\r" not in raw:
        return False
    from . import compose
    return compose.structured(raw) or raw.count("\n") >= 1


def _delete_paragraph(doc, a):
    _need(doc, "letter")
    return doc.delete_paragraph(int(a["index"]))


def _set_style(doc, a):
    _need(doc, "letter")
    return doc.set_style(int(a["index"]), a["style"])


def _set_font(doc, a):
    _need(doc, "letter")
    return doc.set_font(int(a["index"]), name=a.get("name"), size=a.get("size"), bold=a.get("bold"),
                        italic=a.get("italic"), underline=a.get("underline"), color=a.get("color"), run=a.get("run"))


def _set_alignment(doc, a):
    _need(doc, "letter")
    return doc.set_alignment(int(a["index"]), a.get("align", "left"))


def _set_spacing(doc, a):
    _need(doc, "letter")
    return doc.set_spacing(int(a["index"]), before=a.get("before"), after=a.get("after"), line=a.get("line"))


def _page_break(doc, a):
    _need(doc, "letter")
    return doc.insert_page_break(int(a["index"]))


def _insert_table(doc, a):
    _need(doc, "letter")
    return doc.insert_table(a.get("after", 0), a["rows"], a["cols"], a.get("data"))


def _set_cell_text(doc, a):
    _need(doc, "letter")
    return doc.set_cell(a["table"], a["row"], a["col"], a.get("text", ""))


def _merge_cells(doc, a):
    _need(doc, "letter")
    return doc.merge_cells(a["table"], a["r1"], a["c1"], a["r2"], a["c2"])


def _borders(doc, a):
    _need(doc, "letter")
    return doc.set_table_borders(a["table"], a.get("color", "4A1520"), a.get("size", "12"))


def _shading(doc, a):
    _need(doc, "letter")
    return doc.set_cell_shading(a["table"], a["row"], a["col"], a["color"])


def _cell_font(doc, a):
    _need(doc, "letter")
    return doc.set_cell_font(a["table"], a["row"], a["col"], name=a.get("name"), size=a.get("size"), bold=a.get("bold"), color=a.get("color"))


def _autofit(doc, a):
    _need(doc, "letter")
    return doc.autofit_table(a["table"], a.get("mode", "contents"))


def _section(doc, a):
    _need(doc, "letter")
    return doc.set_section(a.get("index", 0), orientation=a.get("orientation"), columns=a.get("columns"),
                           margin_mm=a.get("margin_mm"), width_mm=a.get("width_mm"), height_mm=a.get("height_mm"))


def _split(doc, a):
    _need(doc, "letter")
    return doc.split_section(a.get("after", a.get("index", 0)))


def _header(doc, a):
    _need(doc, "letter")
    return doc.set_header(a.get("text", ""), a.get("section", 0))


def _footer(doc, a):
    _need(doc, "letter")
    return doc.set_footer(a.get("text", ""), a.get("section", 0))


def _toc(doc, a):
    _need(doc, "letter")
    return doc.insert_toc()


def _footnote(doc, a):
    _need(doc, "letter")
    return doc.insert_footnote(a["paragraph"], a.get("text", ""))


def _endnote(doc, a):
    _need(doc, "letter")
    return doc.insert_endnote(a["paragraph"], a.get("text", ""))


def _link(doc, a):
    _need(doc, "letter")
    return doc.insert_hyperlink(a["paragraph"], a.get("text", a.get("url", "")), a["url"])


def _bookmark(doc, a):
    _need(doc, "letter")
    return doc.insert_bookmark(a["paragraph"], a["name"])


def _xref(doc, a):
    _need(doc, "letter")
    return doc.insert_cross_reference(a["paragraph"], a["bookmark"], a.get("text"))


def _comment(doc, a):
    _need(doc, "letter")
    return doc.add_comment(a["paragraph"], a.get("text", ""), a.get("author", "Иван"))


def _track(doc, a):
    _need(doc, "letter")
    return doc.track_replace(a["paragraph"], a["old"], a["new"], a.get("author", "Иван"))


def _accept(doc, a):
    _need(doc, "letter")
    return doc.accept_changes()


def _reject(doc, a):
    _need(doc, "letter")
    return doc.reject_changes()


def _find(doc, a):
    _need(doc, "letter")
    return doc.find_replace(a["find"], a.get("replace", ""), bool(a.get("match_case")))


def _list(doc, a):
    _need(doc, "letter")
    return doc.set_list(a["paragraph"], a.get("kind", "bullet"))


def _image(doc, a):
    _need(doc, "letter")
    return doc.insert_image(a["paragraph"], a["path"], a.get("width_mm", 40))


def _sheet_cell(doc, a):
    _need(doc, "book")
    return doc.set_cell(a["addr"], a.get("value", ""), a.get("sheet"))


def _formula(doc, a):
    _need(doc, "book")
    return doc.set_formula(a["addr"], a["formula"], a.get("sheet"))


def _range(doc, a):
    _need(doc, "book")
    return doc.set_range(a["addr"], a["rows"], a.get("sheet"))


def _format_cell(doc, a):
    _need(doc, "book")
    return doc.format_cell(a["addr"], sheet=a.get("sheet"), name=a.get("name"), size=a.get("size"), bold=a.get("bold"),
                           italic=a.get("italic"), color=a.get("color"), fill=a.get("fill"), number_format=a.get("number_format"),
                           align=a.get("align"), border=a.get("border"))


def _merge_range(doc, a):
    _need(doc, "book")
    return doc.merge(a.get("range") or a.get("ref"), a.get("sheet"))


def _add_sheet(doc, a):
    _need(doc, "book")
    return doc.add_sheet(a["name"])


def _rename_sheet(doc, a):
    _need(doc, "book")
    return doc.rename_sheet(a["old"], a["new"])


def _delete_sheet(doc, a):
    _need(doc, "book")
    return doc.delete_sheet(a["name"])


def _col_w(doc, a):
    _need(doc, "book")
    return doc.set_column_width(a["column"], a["width"], a.get("sheet"))


def _row_h(doc, a):
    _need(doc, "book")
    return doc.set_row_height(a["row"], a["height"], a.get("sheet"))


def _freeze(doc, a):
    _need(doc, "book")
    return doc.freeze(a["addr"], a.get("sheet"))


def _filter(doc, a):
    _need(doc, "book")
    return doc.auto_filter(a["ref"], a.get("sheet"), a.get("column"), a.get("values"))


def _cond(doc, a):
    _need(doc, "book")
    return doc.conditional(a["ref"], a.get("kind", "cell"), a.get("sheet"), a.get("operator", "greaterThan"), a.get("formula", "0"), a.get("color", "FFC94A"))


def _chart(doc, a):
    _need(doc, "book")
    return doc.add_chart(a.get("sheet"), a.get("kind", "bar"), a.get("data_ref", "B1:B5"), a.get("cats_ref"), a.get("title", "Диаграмма"), a.get("anchor", "E2"))


def _pivot(doc, a):
    _need(doc, "book")
    return doc.create_pivot(a.get("sheet") or doc.wb.active.title, a["key_col"], a["value_col"], a.get("dest"), a.get("agg", "SUM"))


def _valid(doc, a):
    _need(doc, "book")
    return doc.add_validation(a["ref"], a["values"], a.get("sheet"))


def _eval(doc, a):
    _need(doc, "book")
    got = doc.evaluate()
    brief = {sheet: {k: v for i, (k, v) in enumerate(cells.items()) if i < 30} for sheet, cells in got.items()}
    return json.dumps(brief, ensure_ascii=False, default=str)[:8000]


def _add_slide(doc, a):
    _need(doc, "deck")
    return doc.add_slide(a.get("layout", "заголовок и текст"), a.get("title", ""), a.get("body", ""))


def _slide_title(doc, a):
    _need(doc, "deck")
    return doc.set_title(a["index"], a.get("text", ""))


def _slide_body(doc, a):
    _need(doc, "deck")
    return doc.set_body(a["index"], a.get("text", ""))


def _notes(doc, a):
    _need(doc, "deck")
    return doc.set_notes(a["index"], a.get("text", ""))


def _shape(doc, a):
    _need(doc, "deck")
    return doc.add_shape(a["index"], a.get("text", ""), a.get("shape", "прямоугольник"), a.get("left", 1), a.get("top", 2), a.get("width", 4), a.get("height", 1.2))


def _shape_text(doc, a):
    _need(doc, "deck")
    return doc.set_shape_text(a["index"], a.get("shape", 0), a.get("text", ""))


def _slide_font(doc, a):
    _need(doc, "deck")
    return doc.set_font(a["index"], a.get("shape", 0), a.get("name"), a.get("size"), a.get("bold"), a.get("color"))


def _slide_table(doc, a):
    _need(doc, "deck")
    return doc.add_table(a["index"], a["rows"], a["cols"], a.get("data"))


def _slide_pic(doc, a):
    _need(doc, "deck")
    return doc.add_picture(a["index"], a["path"], a.get("left", 1), a.get("top", 1.5), a.get("width", 4))


def _transition(doc, a):
    _need(doc, "deck")
    return doc.set_transition(a["index"], a.get("kind", "выцветание"))


def _anim(doc, a):
    _need(doc, "deck")
    return doc.add_animation(a["index"], a.get("shape", 0), a.get("effect", "fade"))


def _theme(doc, a):
    _need(doc, "deck")
    return doc.set_theme(a.get("name", "матрёшка"))


def _del_slide(doc, a):
    _need(doc, "deck")
    return doc.delete_slide(a["index"])


def _dup_slide(doc, a):
    _need(doc, "deck")
    return doc.duplicate_slide(a["index"], a.get("to"))


def _move_slide(doc, a):
    _need(doc, "deck")
    return doc.move_slide(a["index"], a["to"])


def _slide_rows(doc, a):
    _need(doc, "deck")
    return doc.table_rows(a["index"], a["at"], a.get("count", 1), a.get("shape"), bool(a.get("delete")))


def _slide_cols(doc, a):
    _need(doc, "deck")
    return doc.table_cols(a["index"], a["at"], a.get("count", 1), a.get("shape"), bool(a.get("delete")))


def _set_macro(doc, a):
    return macros.set_script(doc, a["name"], a.get("source", ""))


def _run_macro(doc, a):
    source = macros.script_source(doc, a["name"])
    log = []
    macros.run_script(doc, source, log)
    return "макрос «%s» выполнен. %s" % (a["name"], " ".join(log))


def _translate(doc, a):
    script = macros.translate_vba(a.get("source", ""))
    name = a.get("name") or "ИзVBA"
    macros.set_script(doc, name, script)
    return "переведён макрос «%s»:\n%s" % (name, script)


def _extract(doc, a):
    found = macros.extract_vba(doc)
    return json.dumps(found, ensure_ascii=False)[:20000] or "в файле нет текста VBA"


def _parts(doc, a):
    if doc.kind == "letter":
        return "\n".join(doc.opc.order)
    import io
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(doc.save_bytes()))
    return "\n".join(z.namelist())


def _read_part(doc, a):
    part = a["part"]
    if part.lower().endswith(".bin") or "vbaProject" in part:
        raise ValueError("двоичный макрос не показывается как текст и не переписывается")
    if doc.kind == "letter":
        data = doc.opc.get(part)
    else:
        import io
        import zipfile
        z = zipfile.ZipFile(io.BytesIO(doc.save_bytes()))
        data = z.read(part) if part in z.namelist() else None
    if data is None:
        raise ValueError("нет части " + part)
    return data.decode("utf-8", "replace")[:20000]


def _replace_part(doc, a):
    part = a["part"]
    if not part.lower().endswith(".xml") or "vba" in part.lower():
        raise ValueError("править можно только XML-части, не проект VBA")
    find, replace = a["find"], a.get("replace", "")
    if doc.kind == "letter":
        tree = doc.xml(part)
        if tree is None:
            raise ValueError("нет части " + part)
        xml = dump(tree).decode("utf-8")
        if find not in xml:
            raise ValueError("фрагмент не найден")
        doc.trees[part] = parse(xml.replace(find, replace, 1).encode("utf-8"))
        doc.touch(part)
    else:
        import io
        import zipfile
        raw = doc.save_bytes()
        z = zipfile.ZipFile(io.BytesIO(raw))
        if part not in z.namelist():
            raise ValueError("нет части " + part)
        xml = z.read(part).decode("utf-8")
        if find not in xml:
            raise ValueError("фрагмент не найден")
        xml = xml.replace(find, replace, 1)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as out:
            for name in z.namelist():
                if name.endswith("/"):
                    continue
                out.writestr(name, xml.encode("utf-8") if name == part else z.read(name))
        doc.restore(buf.getvalue())
        doc.dirty = True
    return "часть %s изменена" % part


def _kw(name, *ints):
    def run(doc, a):
        _need(doc, "letter")
        kw = dict(a)
        for key in ints:
            if key in kw and kw[key] is not None:
                kw[key] = int(kw[key])
        return getattr(doc, name)(**kw)
    return run


def _para(doc, a):
    from . import wedit
    _need(doc, "letter")
    paras = doc.paragraphs()
    idx = int(a.get("paragraph", a.get("index", 0)))
    if not 0 <= idx < len(paras):
        raise ValueError("нет абзаца %d" % idx)
    return wedit, paras[idx]


def _format_text(doc, a):
    wedit, p = _para(doc, a)
    text = wedit.para_text(p)
    find = a.get("find") or text
    pos = text.find(find)
    if pos < 0:
        raise ValueError("в абзаце нет «%s»" % find)
    props = {k: a[k] for k in ("bold", "italic", "underline", "strike", "color", "highlight", "size", "vert") if k in a}
    if a.get("font") or a.get("name"):
        props["name"] = a.get("font") or a.get("name")
    wedit.format_range(p, pos, pos + len(find), **props)
    doc.touch("word/document.xml")
    return "оформлено «%s»" % find


def _indent(doc, a):
    wedit, p = _para(doc, a)
    first = a.get("first_line")
    if a.get("hanging") is not None:
        first = -float(a["hanging"])
    wedit.set_indent(p, left_pt=a.get("left"), first_pt=first, right_pt=a.get("right"))
    doc.touch("word/document.xml")
    return "отступы заданы"


def _line_spacing(doc, a):
    wedit, p = _para(doc, a)
    wedit.set_line_spacing(p, multiple=a.get("multiple"), exact_pt=a.get("exact_pt"))
    doc.touch("word/document.xml")
    return "интервал задан"


def _mail_merge(doc, a):
    from . import mailmerge
    _need(doc, "letter")
    recs = mailmerge.load_records(a["data"])
    if not a.get("output"):
        return "записей %d, поля: %s" % (len(recs), ", ".join(recs[0].keys()) if recs else "—")
    raw = doc.save_bytes()
    if a.get("per_file"):
        files = mailmerge.merge_files(raw, recs, a["output"], a.get("name_field"))
        return "создано файлов: %d" % len(files)
    out = mailmerge.merge_all(raw, recs)
    with open(a["output"], "wb") as fh:
        fh.write(out.save_bytes())
    return "письма для %d записей сохранены в %s" % (len(recs), a["output"])


_DISPATCH = {
    "insert_equation": _kw("insert_equation", "paragraph"),
    "set_equation": _kw("set_equation", "index"),
    "set_header_row": _kw("set_header_row", "table"),
    "set_row_cant_split": _kw("set_row_cant_split", "table", "row"),
    "set_page_numbers": _kw("set_page_numbers", "section", "start"),
    "document_statistics": lambda doc, a: (_need(doc, "letter"), json.dumps(doc.statistics(a.get("selection")), ensure_ascii=False))[1],
    "remove_blank_pages": lambda doc, a: (_need(doc, "letter"), doc.remove_blank_pages())[1],
    "set_first_page_different": _kw("set_first_page_different", "section"),
    "set_section_break": _kw("set_section_break", "section"),
    "float_image": _kw("float_image", "image_index"),
    "format_text": _format_text,
    "set_column_widths": _kw("set_column_widths", "table"),
    "set_indent": _indent,
    "set_line_spacing": _line_spacing,
    "insert_merge_field": _kw("insert_merge_field", "paragraph"),
    "mail_merge": _mail_merge,
    "structure": _structure,
    "set_paragraph_text": _set_paragraph_text,
    "insert_paragraph": _insert_paragraph,
    "delete_paragraph": _delete_paragraph,
    "set_style": _set_style,
    "set_font": _set_font,
    "set_alignment": _set_alignment,
    "set_spacing": _set_spacing,
    "insert_page_break": _page_break,
    "insert_table": _insert_table,
    "set_cell_text": _set_cell_text,
    "merge_cells": _merge_cells,
    "set_table_borders": _borders,
    "set_cell_shading": _shading,
    "set_cell_font": _cell_font,
    "autofit_table": _autofit,
    "set_section": _section,
    "split_section": _split,
    "set_header": _header,
    "set_footer": _footer,
    "insert_toc": _toc,
    "insert_footnote": _footnote,
    "insert_endnote": _endnote,
    "insert_hyperlink": _link,
    "insert_bookmark": _bookmark,
    "insert_cross_reference": _xref,
    "add_comment": _comment,
    "track_replace": _track,
    "accept_changes": _accept,
    "reject_changes": _reject,
    "find_replace": _find,
    "set_list": _list,
    "insert_image": _image,
    "set_sheet_cell": _sheet_cell,
    "set_formula": _formula,
    "set_range": _range,
    "format_cell": _format_cell,
    "merge_range": _merge_range,
    "add_sheet": _add_sheet,
    "rename_sheet": _rename_sheet,
    "delete_sheet": _delete_sheet,
    "set_column_width": _col_w,
    "set_row_height": _row_h,
    "freeze_panes": _freeze,
    "auto_filter": _filter,
    "conditional_format": _cond,
    "add_chart": _chart,
    "create_pivot": _pivot,
    "add_validation": _valid,
    "evaluate": _eval,
    "add_slide": _add_slide,
    "set_slide_title": _slide_title,
    "set_slide_body": _slide_body,
    "set_notes": _notes,
    "add_slide_shape": _shape,
    "set_shape_text": _shape_text,
    "set_slide_font": _slide_font,
    "add_slide_table": _slide_table,
    "add_slide_picture": _slide_pic,
    "set_transition": _transition,
    "add_animation": _anim,
    "set_theme": _theme,
    "delete_slide": _del_slide,
    "duplicate_slide": _dup_slide,
    "move_slide": _move_slide,
    "slide_table_rows": _slide_rows,
    "slide_table_cols": _slide_cols,
    "set_macro": _set_macro,
    "run_macro": _run_macro,
    "translate_vba": _translate,
    "extract_vba": _extract,
    "list_parts": _parts,
    "read_part": _read_part,
    "replace_in_part": _replace_part,
}



def _tab(fn_name, rename=None):
    """Инструмент над wtabedit: аргументы по именам, rename переводит короткие имена нейросети."""
    def run(doc, args):
        from . import wtabedit
        _need(doc, "letter")
        a = dict(args)
        for src, dst in (rename or {}).items():
            if src in a:
                a[dst] = a.pop(src)
        out = getattr(wtabedit, fn_name)(doc, **a)
        return json.dumps(out, ensure_ascii=False) if isinstance(out, (dict, list)) else out
    return run


_TABLE_TOOLS = {
    "table_insert_row": ("insert_row", None, "вставить строки: {table, row, where?, count?} — where below/above, объединения продолжаются"),
    "table_delete_row": ("delete_row", None, "удалить строки: {table, row, count?} — начало объединения переезжает вниз"),
    "table_insert_column": ("insert_column", None, "вставить столбцы: {table, col, where?, count?, width_mm?, keep_width?} — where right/left; ширина таблицы по умолчанию сохраняется"),
    "table_delete_column": ("delete_column", None, "удалить столбцы: {table, col, count?, keep_width?}"),
    "table_split_cell": ("split_cell", {"rows": "rows_n", "cols": "cols_n"}, "разбить ячейку: {table, row, col, rows?, cols?}"),
    "table_merge": ("merge", None, "объединить прямоугольник ячеек с переносом текста: {table, r1, c1, r2, c2}"),
    "table_unmerge": ("unmerge", None, "снять объединение ячейки: {table, row, col}"),
    "table_distribute_columns": ("distribute_columns", None, "выровнять ширину столбцов: {table, first?, last?}"),
    "table_distribute_rows": ("distribute_rows", None, "выровнять высоту строк: {table, height_mm?}"),
    "table_row_height": ("set_row_height", None, "высота строки: {table, row, height_mm, rule?} — rule atLeast/exact"),
    "table_formula": ("set_cell_formula", None, "формула ячейки (поле .docx, считается сразу): {table, row, col, formula, fmt?} — =SUM(ABOVE), =B2*C2, =AVERAGE(LEFT), =СУММ(B2:B9); fmt «# ##0,00», «0%»"),
    "table_update_formulas": ("update_formulas", None, "пересчитать формулы таблиц: {table?}"),
    "table_sort": ("sort_rows", None, "сортировать строки: {table, col, descending?, header?, kind?} — числа, даты и русский текст распознаются сами"),
    "text_to_table": ("text_to_table", None, "абзацы в таблицу: {first, last, sep?} — sep «\\t», «;», «,», «|»"),
    "table_to_text": ("table_to_text", None, "таблицу в текст: {table, sep?}"),
    "table_from_sheet": ("table_from_sheet", None, "вставить диапазон книги .xlsx таблицей: {after, path, ref?, sheet?, keep_formatting?}"),
    "table_cell_valign": ("set_cell_valign", None, "вертикальное выравнивание: {table, row, col, align, row2?, col2?} — top/center/bottom"),
    "table_cell_align": ("set_cell_align", None, "выравнивание текста ячеек: {table, row, col, align, row2?, col2?}"),
    "table_cell_borders": ("set_cell_borders", None, "границы ячеек: {table, r1, c1, r2?, c2?, edges?, style?, size?, color?} — edges outer/inner/all/none"),
    "table_cell_margins": ("set_cell_margins", None, "поля ячеек в мм: {table, top_mm?, left_mm?, bottom_mm?, right_mm?}"),
    "table_align": ("set_table_align", None, "положение таблицы: {table, align, indent_mm?}"),
    "table_style": ("style_table", None, "оформление: {table, preset?, header_rows?, banded?, first_col?, total_row?} — матрёшка, строгий, море, лес, бумага, сетка"),
    "table_delete": ("delete_table", None, "удалить таблицу: {table}"),
    "table_info": ("describe", None, "сетка таблицы: {table} — строки, столбцы, ширины, объединения, формулы, текст"),
}
for _name, (_fn, _ren, _desc) in _TABLE_TOOLS.items():
    TOOLS[_name] = _desc
    _DISPATCH[_name] = _tab(_fn, _ren)
CONFIRM |= {"table_delete"}



def _book(method):
    def run(doc, args):
        _need(doc, "book")
        out = getattr(doc, method)(**dict(args))
        return json.dumps(out, ensure_ascii=False) if isinstance(out, (list, dict)) else out
    return run


_BOOK_TOOLS = {
    "insert_rows": ("insert_rows", "вставить строки (формулы, объединения, условия, имена, диаграммы сдвигаются): {at, count?, sheet?}"),
    "delete_rows": ("delete_rows", "удалить строки, ссылки на них станут #REF!: {at, count?, sheet?}"),
    "insert_cols": ("insert_cols", "вставить столбцы: {at, count?, sheet?} — at буква или номер"),
    "delete_cols": ("delete_cols", "удалить столбцы: {at, count?, sheet?}"),
    "sort_range": ("sort_range", "сортировать диапазон: {ref, key, descending?, header?, sheet?, keys?} — keys [[\"B\", true], [\"A\", false, \"месяцы\"]]; третий элемент — порядок по списку: месяцы, дни, кварталы, приоритет или «а,б,в»"),
    "remove_duplicates": ("remove_duplicates", "удалить повторяющиеся строки, оставить первые: {ref, columns?, header?, sheet?, match_case?}"),
    "audit_formulas": ("audit", "проверка формул: ошибки и где они, битые ссылки, несуществующие листы, несогласованные формулы, медленные формулы: {sheet?}"),
    "analyze_data": ("analyze", "анализ данных на новый лист: {kind: описательная|корреляция|t-тест|anova|регрессия, refs: [\"B1:B20\", …], sheet?, dest?, paired?, equal_var?}; для регрессии первый ref — Y"),
    "pivot_table": ("pivot_table", "настоящая сводная таблица .xlsx: {source: \"A1:D100\", rows: \"Регион\", values: [\"Сумма\"] или [[\"Сумма\", \"среднее\"]], cols?, dest?, sheet?, agg?, filters?, group?, calc?}"),
    "refresh_pivots": ("refresh_pivots", "пересчитать сводные таблицы по источнику: {sheet?}"),
    "fill_series": ("fill_series", "продолжить ряд (числа, даты, месяцы, «Шаг 1», формулы): {ref, step?, sheet?}"),
    "paste_table": ("paste_table", "умная вставка таблицы из HTML/CSV/TSV: {text, at?, sheet?}"),
    "set_rich": ("set_rich", "разноцветный текст ячейки по фрагментам: {addr, parts: [[\"текст\", {\"bold\": true, \"color\": \"#C00000\"}]], sheet?}"),
    "find_cells": ("find", "найти ячейки с текстом: {text, sheet?, match_case?, whole?}"),
    "replace_cells": ("replace", "заменить текст в ячейках: {text, new, sheet?, match_case?, whole?}"),
}
for _name, (_m, _desc) in _BOOK_TOOLS.items():
    TOOLS[_name] = _desc
    _DISPATCH[_name] = _book(_m)
CONFIRM |= {"delete_rows", "delete_cols"}
