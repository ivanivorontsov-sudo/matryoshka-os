# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Умная вставка таблиц: HTML, TSV, CSV; числа и даты распознаются, а не остаются текстом."""

import csv
import io
import re
from datetime import datetime
from html.parser import HTMLParser

from openpyxl.utils.cell import coordinate_from_string, column_index_from_string


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._table = None
        self._row = None
        self._cell = None
        self._parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = True
            self._parts = []
            self._colspan = 1
            for k, v in attrs:
                if k.lower() == "colspan":
                    try:
                        self._colspan = max(1, int(v))
                    except ValueError:
                        self._colspan = 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("td", "th") and self._cell and self._row is not None:
            text = re.sub(r"\s+", " ", "".join(self._parts)).strip()
            self._row.append(text)
            for _ in range(self._colspan - 1):
                self._row.append("")
            self._cell = False
            self._parts = []
        elif tag == "tr" and self._row is not None and self._table is not None:
            self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None

    def handle_data(self, data):
        if self._cell:
            self._parts.append(data)


def coerce(value):
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    text = value.strip()
    if text == "":
        return None
    low = text.casefold()
    if low in ("true", "истина", "да"):
        return True
    if low in ("false", "ложь", "нет"):
        return False
    compact = text.replace(" ", "")
    if re.fullmatch(r"[+-]?\d{1,3}(?: \d{3})+(?:,\d+)?", text) or re.fullmatch(r"[+-]?\d{1,3}(?: \d{3})+(?:\.\d+)?", text):
        compact = text.replace(" ", "")
    if re.fullmatch(r"[+-]?\d+", compact):
        try:
            return int(compact)
        except ValueError:
            pass
    num = compact
    if re.fullmatch(r"[+-]?\d+,\d+", num) and "." not in num:
        num = num.replace(",", ".")
    elif re.fullmatch(r"[+-]?\d+\.\d+", num):
        pass
    else:
        num = None
    if num is not None:
        try:
            v = float(num)
            return int(v) if v.is_integer() else v
        except ValueError:
            pass
    for fmt, size in (("%Y-%m-%d", 10), ("%d.%m.%Y", 10), ("%d/%m/%Y", 10), ("%Y.%m.%d", 10),
                      ("%d.%m.%y", 8), ("%Y-%m-%dT%H:%M:%S", 19)):
        try:
            return datetime.strptime(text[:size], fmt)
        except ValueError:
            continue
    return text


def parse(text):
    if text is None:
        return []
    raw = text if isinstance(text, str) else str(text)
    if "<table" in raw.casefold():
        parser = _TableParser()
        parser.feed(raw)
        parser.close()
        if parser.tables:
            best = max(parser.tables, key=lambda t: len(t) * max((len(r) for r in t), default=0))
            return [[coerce(c) for c in row] for row in _square(best)]
    if "\t" in raw:
        rows = [line.split("\t") for line in raw.splitlines() if line != ""]
        return [[coerce(c) for c in row] for row in _square(rows)]
    sample = raw.lstrip("\ufeff")
    try:
        dialect = csv.Sniffer().sniff(sample[:4000], delimiters=",;|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ";" if sample.count(";") > sample.count(",") else ","
    if delim in sample or "," in sample or ";" in sample:
        rows = list(csv.reader(io.StringIO(sample), delimiter=delim))
        rows = [r for r in rows if any(x.strip() for x in r)]
        if rows:
            return [[coerce(c) for c in row] for row in _square(rows)]
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    return [[coerce(ln)] for ln in lines]


def _square(rows):
    width = max((len(r) for r in rows), default=0)
    return [list(r) + [""] * (width - len(r)) for r in rows]


def paste(book, text, at="A1", sheet=None):
    rows = parse(text)
    if not rows:
        raise ValueError("в буфере нет таблицы или текста для вставки")
    col_letter, row = coordinate_from_string(at)
    c0 = column_index_from_string(col_letter)
    r0 = row
    ws = book.sheet(sheet)
    for i, rec in enumerate(rows):
        for j, value in enumerate(rec):
            ws.cell(r0 + i, c0 + j, value)
    book.dirty = True
    if hasattr(book, "cache"):
        book.cache.pop(ws.title, None)
    last = "%s%d" % (_col(c0 + len(rows[0]) - 1), r0 + len(rows) - 1)
    return "вставлено %d×%d в %s:%s" % (len(rows), len(rows[0]), at, last)


def _col(i):
    s = ""
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s
