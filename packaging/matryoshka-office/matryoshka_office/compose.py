# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Сборка настоящего документа из ответа нейросети.

Бесплатные модели часто отдают весь текст одним куском: заголовки, пункты и
абзацы склеены переводами строк внутри одного w:t. Word такой перевод строки
не показывает, и в файле всё слипается. Здесь текст разбирается на абзацы,
заголовки, списки и таблицы и записывается так, как это сделал бы редактор.
"""

import re

from . import ooxml

_HEAD = re.compile(r"^(#{1,6})\s*(.+)$")
_BULLET = re.compile(r"^(\s*)(?:[-*•–—]|\d{1,2}[.)])\s+(.+)$")
_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
_KV = re.compile(r"^(.{1,40}?)\s*[:—–]\s+(\S.*)$")


def separate(text):
    """Чуть разнимает то, что модель написала без пробела: «конец.Начало», «#Заголовок»."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?m)^(#{1,6})([^\s#])", r"\1 \2", text)
    text = re.sub(r"([.!?…])([А-ЯA-ZЁ«\"])", r"\1 \2", text)
    return text.strip()


def parse(text):
    """Блоки: heading, para, bullet, table."""
    lines = separate(text).split("\n")
    blocks = []
    i = 0
    para = []

    def flush():
        if para:
            blocks.append({"type": "para", "text": " ".join(para).strip()})
            para.clear()

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        if i + 1 < len(lines) and _is_table_row(line) and _RULE.match(lines[i + 1].strip()):
            flush()
            rows, i = _read_table(lines, i)
            if rows:
                blocks.append({"type": "table", "rows": rows})
            continue
        if _is_table_row(line) and line.count("|") >= 2 and i + 1 < len(lines) and _is_table_row(lines[i + 1]):
            flush()
            rows, i = _read_table(lines, i)
            if rows:
                blocks.append({"type": "table", "rows": rows})
            continue
        head = _HEAD.match(line.strip())
        if head:
            flush()
            blocks.append({"type": "heading", "level": min(len(head.group(1)), 3), "text": head.group(2).strip()})
            i += 1
            continue
        if i + 1 < len(lines) and line.strip() and set(lines[i + 1].strip()) <= set("=-") and len(lines[i + 1].strip()) >= 3:
            flush()
            level = 1 if lines[i + 1].strip().startswith("=") else 2
            blocks.append({"type": "heading", "level": level, "text": line.strip()})
            i += 2
            continue
        bullet = _BULLET.match(line)
        if bullet:
            flush()
            kind = "number" if bullet.group(0).lstrip()[:1].isdigit() else "bullet"
            level = len(bullet.group(1).replace("\t", "  ")) // 2
            blocks.append({"type": kind, "level": level, "text": bullet.group(2).strip()})
            i += 1
            continue
        stripped = line.strip()
        if para and (para[-1][-1:] in ".!?…" or stripped[:1].isupper() or len(stripped) < 48):
            flush()
        para.append(stripped)
        i += 1
    flush()
    return [b for b in blocks if b.get("text") or b.get("rows")]


def structured(text):
    blocks = parse(text)
    if any(b["type"] in ("heading", "table") for b in blocks):
        return True
    bullets = [b for b in blocks if b["type"] in ("bullet", "number")]
    if len(bullets) >= 2:
        return True
    return len(blocks) >= 3


def _is_table_row(line):
    raw = line.strip()
    if raw.count("|") >= 2:
        return True
    if raw.count(";") >= 1 and not raw.startswith("#"):
        return False
    return False


def _cells(line):
    raw = line.strip()
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|"):
        raw = raw[:-1]
    return [c.strip() for c in raw.split("|")]


def _read_table(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip():
        if _RULE.match(lines[i].strip()):
            i += 1
            continue
        if not _is_table_row(lines[i]):
            break
        rows.append(_cells(lines[i]))
        i += 1
    width = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return rows, i


def _style_for(block):
    if block["type"] == "heading":
        return {1: "Heading1", 2: "Heading2"}.get(block["level"], "Heading3")
    return None


def _spacing_for(block):
    if block["type"] == "heading":
        return {1: (280, 120), 2: (200, 80)}.get(block["level"], (160, 60))
    if block["type"] in ("bullet", "number"):
        return (40, 60)
    return (0, 160)


def write_letter(doc, text, replace=False):
    """Пишет письмо: заголовок отдельно от текста, списки и таблица с шапкой."""
    blocks = parse(text)
    if not blocks:
        return 0
    if replace:
        body = doc.body()
        for child in list(body):
            if child.tag != ooxml.w("sectPr"):
                body.remove(child)
    made = 0
    for block in blocks:
        if block["type"] == "table":
            if not doc.paragraphs():
                doc.insert_paragraph(0, "")
            doc.insert_table(len(doc.paragraphs()) - 1, len(block["rows"]), len(block["rows"][0]), block["rows"])
            from .wtabedit import style_table
            style_table(doc, len(doc.tables()) - 1, "матрёшка")
            made += 1
            continue
        idx = len(doc.paragraphs())
        doc.insert_paragraph(idx, block["text"], _style_for(block))
        if _style_for(block):
            doc.set_style(idx, _style_for(block))
        before, after = _spacing_for(block)
        doc.set_spacing(idx, before=before, after=after)
        if block["type"] == "bullet":
            doc.set_list(idx, "bullet")
        elif block["type"] == "number":
            doc.set_list(idx, "decimal")
        made += 1
    if not doc.paragraphs():
        doc.insert_paragraph(0, "")
    return made


def letter_is_blank(doc):
    from . import wedit
    text = " ".join(wedit.para_text(p).strip() for p in doc.paragraphs())
    return len(text) < 40 and not doc.tables()


def write_letter_at(doc, index, text):
    """Заменяет абзац index разбором текста. Следующие абзацы сдвигаются вниз."""
    blocks = [b for b in parse(text) if b["type"] != "table"]
    tables = [b for b in parse(text) if b["type"] == "table"]
    if not blocks and not tables:
        doc.set_paragraph_text(index, text)
        return 1
    if not blocks:
        blocks = [{"type": "para", "text": ""}]
    doc.set_paragraph_text(index, blocks[0]["text"])
    style = _style_for(blocks[0])
    if style:
        doc.set_style(index, style)
    before, after = _spacing_for(blocks[0])
    doc.set_spacing(index, before=before, after=after)
    if blocks[0]["type"] == "bullet":
        doc.set_list(index, "bullet")
    elif blocks[0]["type"] == "number":
        doc.set_list(index, "decimal")
    at = index + 1
    for block in blocks[1:]:
        doc.insert_paragraph(at, block["text"], _style_for(block))
        if _style_for(block):
            doc.set_style(at, _style_for(block))
        before, after = _spacing_for(block)
        doc.set_spacing(at, before=before, after=after)
        if block["type"] == "bullet":
            doc.set_list(at, "bullet")
        elif block["type"] == "number":
            doc.set_list(at, "decimal")
        at += 1
    for block in tables:
        doc.insert_table(at - 1, len(block["rows"]), len(block["rows"][0]), block["rows"])
        from .wtabedit import style_table
        style_table(doc, len(doc.tables()) - 1, "матрёшка")
    return len(blocks) + len(tables)


def slides_from(text):
    """Слайды: каждый заголовок — новый слайд, пункты — строки тела, таблица — слайд с таблицей."""
    blocks = parse(text)
    slides = []
    current = None

    def open_slide(title):
        nonlocal current
        current = {"title": title[:180], "lines": [], "table": None}
        slides.append(current)

    for block in blocks:
        if block["type"] == "heading":
            open_slide(block["text"])
            continue
        if current is None:
            open_slide(block["text"] if block["type"] == "para" else "Презентация")
            if block["type"] == "para":
                continue
        if block["type"] == "table":
            if current["lines"]:
                open_slide("Таблица")
            current["table"] = block["rows"]
            current = None
            continue
        indent = "  " * int(block.get("level") or 0)
        current["lines"].append(indent + block["text"])
    if not slides:
        slides = [{"title": "Презентация", "lines": [], "table": None}]
    return slides


def write_deck(deck, text, replace=False):
    slides = slides_from(text)
    if replace:
        while deck.prs.slides:
            deck.delete_slide(len(deck.prs.slides) - 1)
    for slide in slides:
        body = "\n".join(slide["lines"])
        layout = "только заголовок" if slide["table"] and not body else "заголовок и текст"
        if not body and not slide["table"]:
            layout = "заголовок"
        deck.add_slide(layout, slide["title"], body)
        if slide["table"]:
            rows = slide["table"]
            deck.add_table(len(deck.prs.slides) - 1, len(rows), len(rows[0]), rows)
    deck.dirty = True
    return len(slides)


def _rows_from_text(text):
    blocks = parse(text)
    tables = [b["rows"] for b in blocks if b["type"] == "table"]
    if tables:
        return max(tables, key=len)
    kvs = []
    for block in blocks:
        if block["type"] != "para":
            continue
        m = _KV.match(block["text"])
        if m:
            kvs.append([m.group(1).strip(), m.group(2).strip()])
    if len(kvs) >= 2:
        return [["Показатель", "Значение"]] + kvs
    lines = []
    for block in blocks:
        if block["type"] in ("heading", "para", "bullet", "number") and block.get("text"):
            lines.append([block["text"]])
    if len(lines) >= 2:
        return [["Текст"]] + lines
    return []


def sheet_is_blank(book):
    ws = book.sheet()
    for row in ws.iter_rows(max_row=min(ws.max_row or 1, 30), max_col=min(ws.max_column or 1, 12)):
        for cell in row:
            if cell.value not in (None, ""):
                return False
    return True


def write_book(book, text, replace=False):
    """Лист с шапкой, фильтром, закреплением и шириной столбцов — не одна склеенная ячейка."""
    rows = _rows_from_text(text)
    if not rows:
        return 0
    ws = book.sheet()
    start = 1
    if not replace and not sheet_is_blank(book):
        start = (ws.max_row or 1) + 2
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    book.set_range("%s%d" % (get_column_letter(1), start), rows)
    width = max(len(r) for r in rows)
    thin = Border(
        left=Side(style="thin", color="4A1520"),
        right=Side(style="thin", color="4A1520"),
        top=Side(style="thin", color="4A1520"),
        bottom=Side(style="thin", color="4A1520"),
    )
    head_fill = PatternFill("solid", fgColor="8B1E2D")
    band = PatternFill("solid", fgColor="F8EDE6")
    for r, row in enumerate(rows):
        for c in range(width):
            cell = ws.cell(start + r, 1 + c)
            cell.border = thin
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if r == 0:
                cell.font = Font(name="Liberation Sans", bold=True, color="FFFFFF", size=12)
                cell.fill = head_fill
            else:
                cell.font = Font(name="Liberation Sans", size=11, color="2A1418")
                if r % 2 == 0:
                    cell.fill = band
                if isinstance(cell.value, float):
                    cell.number_format = "#,##0.00"
                elif isinstance(cell.value, int):
                    cell.number_format = "#,##0"
    for c in range(width):
        longest = 0
        for row in rows:
            if c < len(row) and row[c] is not None:
                longest = max(longest, len(str(row[c])))
        ws.column_dimensions[get_column_letter(c + 1)].width = min(42, max(12, longest + 3))
    ws.row_dimensions[start].height = 22
    if start == 1:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = "%s%d:%s%d" % (get_column_letter(1), start, get_column_letter(width), start + len(rows) - 1)
    book.dirty = True
    return len(rows)
