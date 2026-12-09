# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Проверка, откроется ли файл в других офисных программах и что в нём мы ещё не правим."""

import io
import re
import zipfile

from .strict import is_strict


class Issue(dict):
    def __init__(self, level, code, message, where=None):
        super().__init__(level=level, code=code, message=message, where=where or "")


def inspect(doc):
    kind = getattr(doc, "kind", None)
    raw = None
    if hasattr(doc, "save_bytes"):
        try:
            raw = doc.save_bytes()
        except Exception:
            raw = getattr(doc, "source", None) or getattr(doc, "raw", None)
    else:
        raw = doc
        kind = kind or _kind_of(raw)
    if not raw:
        return [Issue("error", "empty", "файл пустой или не читается")]
    if kind == "book":
        return _book(raw)
    if kind == "letter":
        return _letter(raw)
    if kind == "deck":
        return _deck(raw)
    return [Issue("warning", "kind", "неизвестный тип документа, проверяю как пакет OOXML")] + _ooxml(raw)


def report(issues):
    if not issues:
        return "Замечаний нет: файл в пределах того, что открывают другие офисные программы, и того, что умеет «Матрёшка»."
    lines = ["Проверка совместимости: %d замечани%s." % (len(issues), "е" if len(issues) == 1 else "я" if 2 <= len(issues) <= 4 else "й")]
    marks = {"error": "ошибка", "warning": "внимание", "info": "справка"}
    for item in issues:
        where = (" · " + item["where"]) if item.get("where") else ""
        lines.append("— %s: %s%s" % (marks.get(item.get("level"), item.get("level")), item.get("message"), where))
    return "\n".join(lines)


def _kind_of(raw):
    if not raw:
        return None
    if raw[:2] == b"PK":
        try:
            names = zipfile.ZipFile(io.BytesIO(raw)).namelist()
        except zipfile.BadZipFile:
            return None
        if any(n.startswith("xl/") for n in names):
            return "book"
        if any(n.startswith("word/") for n in names):
            return "letter"
        if any(n.startswith("ppt/") for n in names):
            return "deck"
    return None


def _ooxml(raw):
    issues = []
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        return [Issue("error", "zip", "это не пакет OOXML (повреждённый zip)")]
    names = z.namelist()
    if "[Content_Types].xml" not in names:
        issues.append(Issue("error", "ctypes", "нет [Content_Types].xml — другие офисные программы могут отказаться открывать файл"))
    return issues, z, names


def _book(raw):
    base, z, names = _ooxml(raw)
    if z is None:
        return base
    issues = list(base)
    if is_strict(raw):
        issues.append(Issue("info", "strict", "книга в Strict OOXML: табличный редактор откроет, старые программы иногда нет; при сохранении мы переводим в transitional"))
    xlfn = set()
    for name in names:
        if not name.endswith(".xml"):
            continue
        data = z.read(name)
        xlfn.update(re.findall(br"_xlfn\.([A-Z][A-Z0-9.]*)", data))
        if name.startswith("xl/slicer") or b"slicerCache" in data or b"slicerRef" in data:
            issues.append(Issue("warning", "slicer", "есть срезы сводных (slicers): табличный редактор их покажет, «Матрёшка» пока не правит", name))
        if b"x14:conditionalFormatting" in data or b"extLst" in data and b"sparkline" in data:
            if b"sparkline" in data:
                issues.append(Issue("warning", "sparkline", "есть спарклайны: в других программах видны, здесь пока не рисуются", name))
    if xlfn:
        names_fn = ", ".join(sorted(x.decode("ascii") for x in xlfn)[:12])
        issues.append(Issue("info", "xlfn", "функции .xlsx с префиксом _xlfn (_xlws): %s. Мы сохраняем префикс, чтобы табличный редактор их считал; наш пересчёт умеет не все" % names_fn))
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        issues.append(Issue("info", "vba", "в книге есть макросы VBA: табличный редактор с поддержкой макросов их сохранит, здесь они не исполняются"))
    if any("xl/externalLinks/" in n for n in names):
        issues.append(Issue("warning", "links", "есть внешние ссылки на другие книги: в других программах спросят обновление, значения могли устареть"))
    if any(n.startswith("xl/pivotTables/") for n in names):
        tags = []
        for n in names:
            if n.startswith("xl/pivotTables/") and n.endswith(".xml"):
                tags.append(z.read(n))
        if tags and not any(b'tag="matryoshka' in t for t in tags):
            issues.append(Issue("info", "pivot", "сводные таблицы из другой программы: мы не перестраиваем их макет, только помечаем «обновить при открытии»"))
    if any(n.startswith("xl/activeX/") or "ctrlProp" in n for n in names):
        issues.append(Issue("warning", "activex", "есть элементы ActiveX: табличный редактор на Windows их покажет, здесь они не работают"))
    return _unique(issues)


def _letter(raw):
    base, z, names = _ooxml(raw)
    if z is None:
        return base
    issues = list(base)
    if any(n.startswith("word/media/") for n in names) is False and b"w:drawing" in z.read("word/document.xml") if "word/document.xml" in names else False:
        issues.append(Issue("warning", "drawing", "в документе есть рисунки, но media-части не найдены"))
    if "word/document.xml" in names:
        data = z.read("word/document.xml")
        if b"v:imagedata" in data or b"urn:schemas-microsoft-com:vml" in data:
            issues.append(Issue("info", "vml", "есть объекты VML (старый формат рисунков): новые редакторы ещё открывают, лучше держать рисунки в DrawingML"))
        if b"w:customXml" in data:
            issues.append(Issue("info", "customxml", "есть custom XML: редактор сохранит, содержимое мы не показываем"))
    if any("vbaProject" in n or n.endswith(".bin") and "macros" in n.lower() for n in names):
        issues.append(Issue("info", "vba", "в документе есть макросы: редактор их сохранит, здесь они не исполняются"))
    if any(n.startswith("word/fontTable") for n in names):
        pass
    missing = []
    if "word/document.xml" in names:
        rels = z.read("word/_rels/document.xml.rels") if "word/_rels/document.xml.rels" in names else b""
        for m in re.findall(br'Target="([^"]+)"', rels):
            t = m.decode("utf-8", "replace")
            if t.startswith("http") or t.startswith("mailto:"):
                continue
            path = "word/" + t.lstrip("/")
            if path not in names and t not in names:
                missing.append(t)
        if missing:
            custom = [m for m in missing if "customXml" in m]
            other = [m for m in missing if "customXml" not in m]
            if custom:
                issues.append(Issue("info", "customxml-rel", "нет части custom XML, на которую есть связь: %s" % ", ".join(custom[:4])))
            if other:
                issues.append(Issue("error", "rels", "битые связи документа: %s" % ", ".join(other[:6])))
    return _unique(issues)


def _deck(raw):
    base, z, names = _ooxml(raw)
    if z is None:
        return base
    issues = list(base)
    if any("vbaProject" in n for n in names):
        issues.append(Issue("info", "vba", "в презентации есть макросы: редактор презентаций их сохранит, здесь они не исполняются"))
    if any(n.startswith("ppt/media/") for n in names) is False:
        pass
    if "ppt/presentation.xml" in names:
        data = z.read("ppt/presentation.xml")
        if b"p:sldId" not in data and b"sldId" not in data:
            issues.append(Issue("warning", "slides", "в presentation.xml нет списка слайдов"))
    return _unique(issues)


def _unique(issues):
    seen = set()
    out = []
    for item in issues:
        key = (item.get("code"), item.get("message"), item.get("where"))
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out
