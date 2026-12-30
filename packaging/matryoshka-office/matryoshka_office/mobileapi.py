# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Редактор для телефона. Без PyQt: экран Android — страница, а этот модуль
держит документ и отдаёт абзацы, ячейки и слайды.

Приложение вызывает dispatch из WebView. Если модуля нет, «Письмо», «Таблицы»
и «Презентации» не открываются: кнопка падает до показа редактора.
"""

import base64
import json
import os
import posixpath
import tempfile

from . import ooxml, slideview, wedit, wstyles, wtools

_DOC = None
_KIND = None
_NAME = ""
_SHEET = None
_UNDO = []
_REDO = []
_PATH = None
_DIRTY = False

_NAMES = {"letter": "Письмо.docx", "book": "Таблица.xlsx", "deck": "Презентация.pptx"}
_KINDS = {
    "letter": "letter", "письмо": "letter", "pismo": "letter",
    "book": "book", "table": "book", "таблица": "book", "таблицы": "book",
    "deck": "deck", "slides": "deck", "презентация": "deck", "презентации": "deck",
}
_MUTABLE = {
    "set_paragraph", "insert_paragraph", "delete_paragraph", "sync_letter", "run_tool", "set_table_cell",
    "set_cell", "add_sheet", "set_slide", "add_slide", "delete_slide", "find_replace",
}


def dispatch(method, payload="{}"):
    """Один вход для Android. Всегда JSON: {ok, data|error}."""
    global _DOC, _DIRTY
    try:
        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8")
        args = json.loads(payload or "{}")
        if not isinstance(args, dict):
            args = {}
        fn = _HANDLERS.get(method)
        if fn is None:
            raise KeyError("нет действия %s" % method)
        pre = _bytes() if method in _MUTABLE and _DOC is not None else None
        data = fn(args)
        if pre is not None:
            _DIRTY = True
            _UNDO.append(pre)
            _REDO.clear()
            if len(_UNDO) > 40:
                _UNDO.pop(0)
        if isinstance(data, dict) and "kind" not in data and _DOC is not None and method not in ("write_temp", "default_name", "autosave_settings", "set_autosave_settings", "autosave", "mark_saved", "mark_dirty", "save_state", "ai_sites", "ai_prompt", "ai_apply"):
            data = _view(data.get("message", ""))
        return json.dumps({"ok": True, "data": data}, ensure_ascii=False, default=str)
    except Exception as exc:
        return json.dumps({"ok": False, "error": "%s" % exc}, ensure_ascii=False)


def _kind_of(name):
    key = str(name or "letter").strip().lower()
    if key not in _KINDS:
        raise KeyError("неизвестный вид «%s»" % name)
    return _KINDS[key]


def _new(kind):
    if kind == "book":
        from .book import Book
        return Book.new()
    if kind == "deck":
        from .deck import Deck
        doc = Deck.new()
        doc.add_slide("заголовок и текст", "", "")
        return doc
    from .letter import Letter
    return Letter.new()


def _open_bytes(raw, kind):
    if kind == "book":
        from .book import Book
        return Book.from_bytes(raw)
    if kind == "deck":
        from .deck import Deck
        return Deck.from_bytes(raw)
    from .letter import Letter
    return Letter.from_bytes(raw)


def _bytes():
    return _DOC.save_bytes()


def _restore(raw):
    global _DOC
    _DOC = _open_bytes(raw, _KIND)


def _use(doc, kind, name, path=None):
    global _DOC, _KIND, _NAME, _SHEET, _UNDO, _REDO, _PATH, _DIRTY
    _DOC = doc
    _KIND = kind
    _NAME = name
    _SHEET = None
    _UNDO = []
    _REDO = []
    _PATH = path
    _DIRTY = False


def _style(p):
    ppr = p.find(ooxml.w("pPr"))
    if ppr is None:
        return ""
    node = ppr.find(ooxml.w("pStyle"))
    if node is None:
        return ""
    return node.get(ooxml.w("val")) or ""


def _doc_comments():
    out = {}
    root = _DOC.xml("word/comments.xml")
    if root is None:
        return out
    for cm in root.findall(ooxml.w("comment")):
        cid = cm.get(ooxml.w("id"))
        if cid is None:
            continue
        txt = "".join(t.text or "" for t in cm.iter(ooxml.w("t"))).strip()
        out[str(cid)] = {
            "id": str(cid),
            "author": cm.get(ooxml.w("author")) or "Автор",
            "date": (cm.get(ooxml.w("date")) or "")[:10],
            "text": txt,
        }
    return out


def _doc_rels():
    out = {}
    root = _DOC.xml("word/_rels/document.xml.rels")
    if root is None:
        return out
    for rel in root:
        rid = rel.get("Id")
        tgt = rel.get("Target")
        if rid and tgt and rel.get("TargetMode") != "External":
            part = tgt.lstrip("/") if tgt.startswith("/") else posixpath.normpath(posixpath.join("word", tgt))
            out[rid] = part
    return out


def _para_runs_and_media(p, p_style, styles, rels):
    runs = []
    images = []
    w_r = ooxml.w("r")
    w_t = ooxml.w("t")
    w_br = ooxml.w("br")
    w_tab = ooxml.w("tab")
    w_rpr = ooxml.w("rPr")
    w_hl = ooxml.w("hyperlink")
    w_ins = ooxml.w("ins")
    a_blip = "{%s}blip" % ooxml.A
    r_embed = "{%s}embed" % ooxml.R
    def collect_r(r_el):
        rprops = styles.run_props(p_style, r_el.find(w_rpr))
        buf = []
        for ch in r_el:
            if ch.tag == w_t:
                buf.append(ch.text or "")
            elif ch.tag == w_tab:
                buf.append("\t")
            elif ch.tag == w_br:
                buf.append("\n")
        for blip in r_el.iter(a_blip):
            rid = blip.get(r_embed)
            part = rels.get(rid) if rid else None
            if part and part in _DOC.parts:
                raw = _DOC.parts[part]
                ext = os.path.splitext(part)[1].lower().lstrip(".")
                mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}.get(ext, "image/png")
                images.append("data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii")))
        txt = "".join(buf)
        if txt and not rprops.get("hidden"):
            runs.append({
                "text": txt,
                "family": rprops.get("family") or "Liberation Serif",
                "size": round(float(rprops.get("size") or 11.0), 2),
                "bold": bool(rprops.get("bold")),
                "italic": bool(rprops.get("italic")),
                "underline": bool(rprops.get("underline")),
                "strike": bool(rprops.get("strike") or rprops.get("dstrike")),
                "color": rprops.get("color"),
                "highlight": rprops.get("highlight"),
                "shd": rprops.get("shd"),
                "vert": rprops.get("vert"),
                "caps": bool(rprops.get("caps")),
            })
    for ch in p:
        if ch.tag == w_r:
            collect_r(ch)
        elif ch.tag in (w_hl, w_ins):
            for sub in ch:
                if sub.tag == w_r:
                    collect_r(sub)
    return runs, images


def _letter_view(message):
    styles = wstyles.Styles(_DOC)
    comment_map = _doc_comments()
    rels = _doc_rels()
    paragraphs = []
    comments_out = []
    seen_cids = set()
    w_crs = ooxml.w("commentRangeStart")
    w_cref = ooxml.w("commentReference")
    w_id = ooxml.w("id")
    for i, p in enumerate(_DOC.paragraphs()):
        pprops = styles.para_props(p)
        style_id = _style(p) or pprops.get("style") or ""
        runs, images = _para_runs_and_media(p, pprops.get("style"), styles, rels)
        cids = []
        for el in p.iter(w_crs, w_cref):
            cid = el.get(w_id)
            if cid is not None and str(cid) in comment_map and str(cid) not in cids:
                cids.append(str(cid))
                if str(cid) not in seen_cids:
                    seen_cids.add(str(cid))
                    cm = dict(comment_map[str(cid)])
                    cm["para_index"] = i
                    comments_out.append(cm)
        borders = {}
        for side, bd in (pprops.get("borders") or {}).items():
            if bd:
                borders[side] = {
                    "color": bd.get("color") or "000000",
                    "width": round(float(bd.get("width") or 0.75), 2),
                    "space": round(float(bd.get("space") or 0.0), 2),
                    "style": bd.get("style") or "single",
                }
        paragraphs.append({
            "index": i,
            "text": wedit.para_text(p),
            "style": style_id,
            "jc": pprops.get("jc") or "left",
            "ind_left": round(float(pprops.get("ind_left") or 0.0), 2),
            "ind_right": round(float(pprops.get("ind_right") or 0.0), 2),
            "ind_first": round(float(pprops.get("ind_first") or 0.0), 2),
            "before": round(float(pprops.get("before") or 0.0), 2),
            "after": round(float(pprops.get("after") or 0.0), 2),
            "line": round(float(pprops.get("line") or 1.15), 2),
            "shd": pprops.get("shd"),
            "borders": borders,
            "outline": pprops.get("outline"),
            "runs": runs,
            "images": images,
            "comment_ids": cids,
        })
    for cid, cm in comment_map.items():
        if cid not in seen_cids:
            entry = dict(cm)
            entry["para_index"] = -1
            comments_out.append(entry)
    tables = []
    for i in range(len(_DOC.tables())):
        grid, _merges = _DOC.table_matrix(i)
        tables.append({"index": i, "cells": grid})
    text = "\n".join(item["text"] for item in paragraphs)
    return {
        "kind": "letter", "name": _NAME, "message": message,
        "paragraphs": paragraphs, "tables": tables, "comments": comments_out,
        "statistics": wtools.count_text(text),
    }


def _book_view(message):
    global _SHEET
    names = list(_DOC.wb.sheetnames)
    if not _SHEET or _SHEET not in names:
        _SHEET = names[0] if names else None
    ws = _DOC.sheet(_SHEET)
    rows = min(max(ws.max_row or 1, 16), 40)
    cols = min(max(ws.max_column or 1, 6), 12)
    grid = []
    for r in range(1, rows + 1):
        line = []
        for c in range(1, cols + 1):
            cell = ws.cell(r, c)
            value = cell.value
            line.append({
                "addr": cell.coordinate,
                "value": "" if value is None else value,
                "display": "" if value is None else str(value),
            })
        grid.append(line)
    return {
        "kind": "book", "name": _NAME, "message": message,
        "grid": {"sheet": _SHEET, "sheets": names, "rows": rows, "cols": cols, "grid": grid},
    }


def _deck_view(message):
    slides = []
    for i in range(len(_DOC.prs.slides)):
        slides.append(slideview.extract_slide(_DOC, i, include_blobs=False, include_data_uri=True))
    return {"kind": "deck", "name": _NAME, "message": message, "slides": slides}


def _view(message=""):
    if _KIND == "book":
        return _book_view(message)
    if _KIND == "deck":
        return _deck_view(message)
    return _letter_view(message)


def _need():
    if _DOC is None:
        raise RuntimeError("документ не открыт")
    return _DOC


def new_doc(args):
    kind = _kind_of(args.get("kind"))
    _use(_new(kind), kind, _NAMES[kind])
    return _view("новый документ")


def open_file(args):
    path = args.get("path") or ""
    if not path or not os.path.isfile(path):
        raise FileNotFoundError("файл не найден")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm", ".xls", ".ods", ".csv"):
        kind = "book"
    elif ext in (".pptx", ".pptm", ".ppt", ".odp"):
        kind = "deck"
    else:
        kind = "letter"
    with open(path, "rb") as fh:
        raw = fh.read()
    _use(_open_bytes(raw, kind), kind, os.path.basename(path), path=path)
    return _view("открыто")


def default_name(_args):
    return {"name": _NAME or "документ.docx"}


def write_temp(args):
    doc = _need()
    suffix = args.get("suffix") or _NAME or "документ.bin"
    ext = os.path.splitext(suffix)[1] or os.path.splitext(_NAME)[1] or ".bin"
    from . import autosave
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    handle.close()
    data = doc.save_bytes()
    autosave.atomic_write(handle.name, data)
    autosave.LAST_WRITTEN = data
    return {"path": handle.name, "name": os.path.basename(suffix) or _NAME}


def autosave_settings(_args):
    from . import autosave
    return autosave.load()


def set_autosave_settings(args):
    from . import autosave
    return autosave.save_settings(args or {})


def doc_changed_since_write():
    from . import autosave
    written = autosave.LAST_WRITTEN
    if written is None or _DOC is None:
        return False
    try:
        return _DOC.save_bytes() != written
    except Exception:
        return False


def mark_saved(args):
    global _PATH, _DIRTY, _NAME
    path = args.get("path") or _PATH
    if path:
        _PATH = path
        _NAME = os.path.basename(path) or _NAME
    if _DIRTY and doc_changed_since_write():
        return {"path": _PATH, "name": _NAME, "dirty": True}
    _DIRTY = False
    inner = _DOC
    if inner is not None:
        from . import autosave
        try:
            autosave.mark_clean(inner, inner.save_bytes())
        except Exception:
            pass
    return {"path": _PATH, "name": _NAME, "dirty": False}


def autosave_now(_args):
    global _DIRTY
    from . import autosave
    settings = autosave.load()
    if settings["mode"] == "off":
        return {"state": "off", "saved": False, "dirty": _DIRTY, "path": _PATH}
    doc = _need()
    if not _DIRTY:
        return {"state": "clean", "saved": False, "dirty": False, "path": _PATH}
    data = doc.save_bytes()
    if _PATH:
        autosave.atomic_write(_PATH, data)
        autosave.LAST_WRITTEN = data
        autosave.mark_clean(doc, data)
        _DIRTY = False
        return {"state": "saved", "saved": True, "draft": False, "path": _PATH, "name": os.path.basename(_PATH), "dirty": False}
    folder = autosave.draft_dir()
    os.makedirs(folder, exist_ok=True)
    ext = { "letter": ".docx", "book": ".xlsx", "deck": ".pptx" }.get(_KIND, ".bin")
    draft = os.path.join(folder, "mobile-" + (_KIND or "letter") + ext)
    autosave.atomic_write(draft, data)
    return {"state": "draft", "saved": True, "draft": True, "path": draft, "name": _NAME, "dirty": True}


def mark_dirty(_args):
    global _DIRTY
    _DIRTY = True
    return {"dirty": True, "path": _PATH}


def save_state(_args):
    from . import autosave
    settings = autosave.load()
    return {
        "settings": settings,
        "dirty": _DIRTY,
        "path": _PATH,
        "name": _NAME,
        "caption": autosave.mode_caption(settings),
        "status": autosave.status_text("clean" if not _DIRTY else "saving", settings) if _DIRTY else autosave.status_text("saved" if _PATH else "clean", settings),
    }


def ai_sites(_args):
    from . import webchat
    return {"sites": webchat.SITES, "capture_js": webchat.CAPTURE_JS}


def ai_prompt(args):
    from . import webchat
    from .session import Session
    doc = _need()
    sess = Session(doc, _PATH)
    prompt = webchat.build_prompt(
        sess,
        args.get("prompt") or "",
        step=int(args.get("step") or 0),
        history=args.get("history") or [],
    )
    return {"prompt": prompt, "kind": _KIND}


def ai_apply(args):
    global _DIRTY
    from . import tools, webchat
    doc = _need()
    step = webchat.parse_step(args.get("reply") or "", kind=_KIND)
    actions = step.get("actions") or []
    pre = _bytes() if actions else None
    results = []
    applied = 0
    for act in actions:
        tool, tool_args = act.get("tool"), act.get("args") or {}
        try:
            res = tools.apply(doc, tool, tool_args)
            results.append({"tool": tool, "ok": True, "result": str(res)})
            applied += 1
        except Exception as exc:
            results.append({"tool": tool, "ok": False, "result": "ошибка: %s" % exc})
    if pre is not None and applied:
        _UNDO.append(pre)
        _REDO.clear()
        if len(_UNDO) > 40:
            _UNDO.pop(0)
        _DIRTY = True
    return {
        "say": step.get("say") or "",
        "done": bool(step.get("done", True)),
        "applied": applied,
        "results": results,
        "view": _view(step.get("say") or ("применено правок: %d" % applied)),
    }


def undo(_args):
    global _DIRTY
    if not _UNDO:
        raise RuntimeError("отменять нечего")
    _REDO.append(_bytes())
    _restore(_UNDO.pop())
    _DIRTY = True
    return _view("отменено")


def redo(_args):
    global _DIRTY
    if not _REDO:
        raise RuntimeError("повторять нечего")
    _UNDO.append(_bytes())
    _restore(_REDO.pop())
    _DIRTY = True
    return _view("повторено")


def sync_letter(args):
    doc = _need()
    if _KIND != "letter":
        raise ValueError("открыт не текстовый документ")
    items = args.get("paragraphs")
    if not isinstance(items, list):
        raw = str(args.get("text") or "")
        items = [{"text": line, "style": ""} for line in raw.split("\n")]
    if not items:
        items = [{"text": "", "style": ""}]
    existing = doc.paragraphs()
    while len(existing) > len(items):
        doc.delete_paragraph(len(existing) - 1)
        existing = doc.paragraphs()
    for i, item in enumerate(items):
        if isinstance(item, dict):
            text = str(item.get("text") or "")
            style = str(item.get("style") or "")
        else:
            text = str(item or "")
            style = ""
        if i < len(existing):
            if wedit.para_text(existing[i]) != text:
                doc.set_paragraph_text(i, text)
            orig_style = _style(existing[i])
            if style and style != orig_style and item.get("style_changed"):
                doc.set_style(i, style)
        else:
            doc.insert_paragraph(i, text, style=style or None)
            existing = doc.paragraphs()
    return {"message": ""}


def run_tool(args):
    from . import tools
    doc = _need()
    name = str(args.get("tool") or "").strip()
    if not name:
        raise ValueError("не указан инструмент")
    targs = args.get("args")
    if not isinstance(targs, dict):
        targs = {}
    res = tools.apply(doc, name, targs)
    return {"message": str(res) if res is not None else ""}


def set_paragraph(args):
    doc = _need()
    doc.set_paragraph_text(int(args.get("index", 0)), args.get("text", ""))
    return _view()


def insert_paragraph(args):
    doc = _need()
    index = args.get("index")
    if index is None:
        index = len(doc.paragraphs())
    doc.insert_paragraph(int(index), args.get("text", ""), args.get("style"))
    return _view("абзац добавлен")


def delete_paragraph(args):
    _need().delete_paragraph(int(args.get("index", 0)))
    return _view()


def set_table_cell(args):
    _need().set_cell(int(args.get("table", 0)), int(args.get("row", 0)), int(args.get("column", args.get("col", 0))), args.get("text", ""))
    return _view()


def set_cell(args):
    _need().set_cell(args.get("addr") or "A1", args.get("value", ""), sheet=args.get("sheet") or _SHEET)
    return _view()


def book_grid(args):
    global _SHEET
    _need()
    if args.get("sheet"):
        _SHEET = args.get("sheet")
    return _view()


def add_sheet(_args):
    doc = _need()
    title = "Лист%d" % (len(doc.wb.sheetnames) + 1)
    doc.wb.create_sheet(title)
    doc.dirty = True
    global _SHEET
    _SHEET = title
    return _view("лист добавлен")


def evaluate(_args):
    doc = _need()
    message = "пересчитано"
    try:
        doc.evaluate()
    except Exception as exc:
        message = "числа на месте, формулы не пересчитаны: %s" % exc
    return _view(message)


def set_slide(args):
    doc = _need()
    index = int(args.get("index", 0))
    if args.get("title") is not None:
        doc.set_title(index, args.get("title") or "")
    if args.get("body") is not None:
        doc.set_body(index, args.get("body") or "")
    return _view()


def add_slide(_args):
    _need().add_slide("заголовок и текст", "", "")
    return _view("слайд добавлен")


def delete_slide(args):
    _need().delete_slide(int(args.get("index", 0)))
    return _view()


def find_replace(args):
    doc = _need()
    find = args.get("find") or ""
    repl = args.get("replace") or ""
    if not find:
        raise ValueError("введите текст поиска")
    count = 0
    if _KIND == "letter":
        for i, p in enumerate(list(doc.paragraphs())):
            text = wedit.para_text(p)
            if find in text:
                count += text.count(find)
                doc.set_paragraph_text(i, text.replace(find, repl))
    elif _KIND == "book":
        for ws in doc.wb.worksheets:
            for cell in list(ws._cells.values()):
                if isinstance(cell.value, str) and find in cell.value:
                    count += cell.value.count(find)
                    cell.value = cell.value.replace(find, repl)
                    doc.dirty = True
    else:
        for i, slide in enumerate(doc.prs.slides):
            title = slide.shapes.title.text if slide.shapes.title is not None else ""
            if find in title:
                count += title.count(find)
                doc.set_title(i, title.replace(find, repl))
            body = _body_text(slide)
            if find in body:
                count += body.count(find)
                doc.set_body(i, body.replace(find, repl))
    return _view("заменено: %d" % count)


def _body_text(slide):
    title_id = slide.shapes.title.shape_id if slide.shapes.title is not None else None
    for shape in slide.placeholders:
        if shape.has_text_frame and shape.shape_id != title_id:
            return shape.text_frame.text or ""
    return ""


_HANDLERS = {
    "new_doc": new_doc,
    "open_file": open_file,
    "default_name": default_name,
    "write_temp": write_temp,
    "undo": undo,
    "redo": redo,
    "set_paragraph": set_paragraph,
    "sync_letter": sync_letter,
    "run_tool": run_tool,
    "insert_paragraph": insert_paragraph,
    "delete_paragraph": delete_paragraph,
    "set_table_cell": set_table_cell,
    "set_cell": set_cell,
    "book_grid": book_grid,
    "add_sheet": add_sheet,
    "evaluate": evaluate,
    "set_slide": set_slide,
    "add_slide": add_slide,
    "delete_slide": delete_slide,
    "find_replace": find_replace,
    "autosave_settings": autosave_settings,
    "set_autosave_settings": set_autosave_settings,
    "autosave": autosave_now,
    "mark_saved": mark_saved,
    "mark_dirty": mark_dirty,
    "save_state": save_state,
    "ai_sites": ai_sites,
    "ai_prompt": ai_prompt,
    "ai_apply": ai_apply,
}
