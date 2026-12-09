# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Устойчивый разбор ответа нейросети: JSON из любого места, синонимы инструментов и аргументов."""

import ast
import json
import re

SAY_KEYS = ("say", "message", "reply", "answer", "response", "text", "comment", "content", "summary")
ACT_KEYS = ("actions", "action", "tools", "tool_calls", "calls", "commands", "steps", "operations", "edits", "changes")
TOOL_KEYS = ("tool", "name", "tool_name", "function", "action", "type", "command", "op", "operation")
ARG_KEYS = ("args", "arguments", "params", "parameters", "input", "kwargs", "options", "data")

TOOL_SYNONYMS = {
    "*": {
        "replace": "find_replace", "find_and_replace": "find_replace", "replace_text": "find_replace", "search_replace": "find_replace",
        "findreplace": "find_replace", "replace_all": "find_replace",
    },
    "letter": {
        "set_text": "set_paragraph_text", "replace_paragraph": "set_paragraph_text", "edit_paragraph": "set_paragraph_text",
        "update_paragraph": "set_paragraph_text", "rewrite_paragraph": "set_paragraph_text", "set_paragraph": "set_paragraph_text",
        "paragraph_text": "set_paragraph_text", "change_paragraph": "set_paragraph_text", "modify_paragraph": "set_paragraph_text",
        "add_paragraph": "insert_paragraph", "append_paragraph": "insert_paragraph", "new_paragraph": "insert_paragraph",
        "insert_text": "insert_paragraph", "add_text": "insert_paragraph", "remove_paragraph": "delete_paragraph",
        "bold": "set_font", "set_bold": "set_font", "make_bold": "set_font", "font": "set_font", "set_color": "set_font",
        "set_font_color": "set_font", "set_font_size": "set_font", "format_paragraph": "set_font",
        "align": "set_alignment", "set_align": "set_alignment", "alignment": "set_alignment",
        "style": "set_style", "set_heading": "set_style", "apply_style": "set_style",
        "add_table": "insert_table", "create_table": "insert_table", "table": "insert_table", "insert_table_after": "insert_table",
        "set_cell": "set_cell_text", "set_table_cell": "set_cell_text", "cell_text": "set_cell_text",
        "header": "set_header", "footer": "set_footer", "toc": "insert_toc", "add_toc": "insert_toc",
        "footnote": "insert_footnote", "add_footnote": "insert_footnote", "comment": "add_comment", "insert_comment": "add_comment",
        "link": "insert_hyperlink", "add_link": "insert_hyperlink", "hyperlink": "insert_hyperlink",
        "list": "set_list", "make_list": "set_list", "bullet_list": "set_list", "numbered_list": "set_list",
        "format_run": "format_text", "highlight": "format_text", "highlight_text": "format_text",
        "page_break": "insert_page_break", "add_page_break": "insert_page_break", "indent": "set_indent",
        "line_spacing": "set_line_spacing", "spacing": "set_spacing",
    },
    "book": {
        "set_cell": "set_sheet_cell", "set_value": "set_sheet_cell", "set_cell_value": "set_sheet_cell", "write_cell": "set_sheet_cell",
        "cell": "set_sheet_cell", "update_cell": "set_sheet_cell", "set_cells": "set_range", "write_range": "set_range",
        "fill_range": "set_range", "set_values": "set_range", "formula": "set_formula", "add_formula": "set_formula",
        "format": "format_cell", "format_range": "format_cell", "set_fill": "format_cell", "fill": "format_cell",
        "highlight": "format_cell", "highlight_cell": "format_cell", "set_format": "format_cell", "bold": "format_cell",
        "merge": "merge_range", "merge_cells": "merge_range", "chart": "add_chart", "create_chart": "add_chart",
        "insert_chart": "add_chart", "new_sheet": "add_sheet", "create_sheet": "add_sheet", "freeze": "freeze_panes",
        "filter": "auto_filter", "recalc": "evaluate", "recalculate": "evaluate", "calculate": "evaluate",
        "column_width": "set_column_width", "row_height": "set_row_height", "pivot": "create_pivot",
    },
    "deck": {
        "set_title": "set_slide_title", "slide_title": "set_slide_title", "update_title": "set_slide_title",
        "set_body": "set_slide_body", "slide_body": "set_slide_body", "set_slide_text": "set_slide_body", "set_content": "set_slide_body",
        "new_slide": "add_slide", "insert_slide": "add_slide", "create_slide": "add_slide", "append_slide": "add_slide",
        "add_table": "add_slide_table", "insert_table": "add_slide_table", "create_table": "add_slide_table",
        "add_picture": "add_slide_picture", "add_image": "add_slide_picture", "add_shape": "add_slide_shape",
        "notes": "set_notes", "speaker_notes": "set_notes", "theme": "set_theme", "remove_slide": "delete_slide",
        "copy_slide": "duplicate_slide", "transition": "set_transition", "animation": "add_animation",
        "set_font": "set_slide_font",
    },
}

ARG_GROUPS = (
    ("index", "paragraph", "para", "paragraph_index", "para_index", "idx", "i", "slide", "slide_index", "position", "after", "n", "number"),
    ("text", "new_text", "content", "value", "body", "string", "replacement_text", "new"),
    ("addr", "cell", "address", "ref", "range", "location", "target"),
    ("find", "old", "search", "from", "old_text", "pattern", "original"),
    ("replace", "to", "replacement", "with", "new_value"),
    ("color", "colour", "font_color", "text_color", "fg"),
    ("fill", "background", "bg", "background_color", "fill_color", "highlight"),
    ("size", "font_size", "pt", "points"),
    ("name", "font", "font_name", "family", "sheet_name"),
    ("align", "alignment", "justify", "jc"),
    ("style", "style_name", "style_id", "heading"),
    ("rows", "data", "values", "matrix", "table"),
    ("formula", "expression", "expr"),
    ("bold", "strong", "b"),
    ("italic", "i_", "em"),
    ("kind", "list_type", "type"),
)

COLORS = {
    "red": "FF0000", "красный": "FF0000", "green": "00A000", "зелёный": "00A000", "зеленый": "00A000", "blue": "0050C8",
    "синий": "0050C8", "yellow": "FFFF00", "жёлтый": "FFFF00", "желтый": "FFFF00", "black": "000000", "чёрный": "000000",
    "черный": "000000", "white": "FFFFFF", "белый": "FFFFFF", "orange": "FF8C00", "оранжевый": "FF8C00", "gray": "808080",
    "grey": "808080", "серый": "808080", "purple": "800080", "фиолетовый": "800080", "pink": "FF69B4", "розовый": "FF69B4",
}

ALIGN = {"center": "center", "centre": "center", "по центру": "center", "центр": "center", "middle": "center",
         "left": "left", "влево": "left", "по левому краю": "left", "right": "right", "вправо": "right",
         "по правому краю": "right", "justify": "both", "justified": "both", "both": "both", "по ширине": "both"}

STYLES = {"заголовок 1": "Heading1", "заголовок1": "Heading1", "heading 1": "Heading1", "h1": "Heading1",
          "заголовок 2": "Heading2", "heading 2": "Heading2", "h2": "Heading2", "заголовок 3": "Heading3", "h3": "Heading3",
          "заголовок": "Heading1", "heading": "Heading1", "название": "Title", "title": "Title", "цитата": "Quote",
          "quote": "Quote", "обычный": "Normal", "normal": "Normal", "body": "Normal"}


class NoJson(ValueError):
    pass


def clean(text):
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    text = str(text or "").replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def _repair(chunk):
    s = chunk
    s = re.sub(r",\s*([}\]])", r"\1", s)
    s = re.sub(r"(?<![\w\"'])(True|False|None)(?![\w\"'])", lambda m: {"True": "true", "False": "false", "None": "null"}[m.group(1)], s)
    try:
        return json.loads(s)
    except ValueError:
        pass
    py = re.sub(r"(?<![\w\"'])(true|false|null)(?![\w\"'])", lambda m: {"true": "True", "false": "False", "null": "None"}[m.group(1)], chunk)
    py = re.sub(r",\s*([}\]])", r"\1", py)
    try:
        val = ast.literal_eval(py)
        if isinstance(val, (dict, list)):
            return val
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        pass
    s2 = re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', s)
    try:
        return json.loads(s2)
    except ValueError:
        return None


def _balanced(text, start):
    open_ch = text[start]
    close_ch = "}" if open_ch == "{" else "]"
    depth = 0
    quote = None
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0:
                return text[start:i + 1] if ch == close_ch else None
    return None


def candidates(text):
    text = clean(text)
    found = []
    for m in re.finditer(r"```(?:json|JSON|javascript|js)?\s*\n?(.*?)```", text, re.S):
        found.extend(_scan(m.group(1)))
    found.extend(_scan(text))
    return found


def _scan(text):
    out = []
    dec = json.JSONDecoder()
    i = 0
    while i < len(text):
        ch = text[i]
        if ch not in "{[":
            i += 1
            continue
        try:
            val, end = dec.raw_decode(text, i)
            out.append(val)
            i = end
            continue
        except ValueError:
            pass
        chunk = _balanced(text, i)
        if chunk:
            val = _repair(chunk)
            if val is not None:
                out.append(val)
                i += len(chunk)
                continue
        i += 1
    return out


def _unwrap(val, depth=0):
    if depth > 4:
        return val
    if isinstance(val, str):
        s = val.strip()
        if s[:1] in "{[":
            got = candidates(s)
            if got:
                return _unwrap(got[0], depth + 1)
        return val
    return val


def _score(val):
    if isinstance(val, dict):
        keys = set(val)
        if keys & set(ACT_KEYS) or "say" in keys:
            return 3
        if keys & set(TOOL_KEYS) and keys & (set(ARG_KEYS) | {"index", "text", "addr"}):
            return 2
        if keys & set(SAY_KEYS):
            return 1
        return 0
    if isinstance(val, list) and val and all(isinstance(x, dict) for x in val):
        return 2 if any(set(x) & set(TOOL_KEYS) for x in val) else 0
    return 0


def pick(text):
    s = clean(text)
    if s[:1] == '"':
        try:
            inner = json.loads(s)
        except ValueError:
            inner = None
        if isinstance(inner, str):
            return pick(inner)
    best = None
    best_score = 0
    for val in candidates(text):
        val = _unwrap(val)
        score = _score(val)
        if score > best_score:
            best, best_score = val, score
            if score == 3:
                break
    return best


def _as_actions(raw):
    raw = _unwrap(raw)
    if raw is None:
        return []
    if isinstance(raw, dict):
        if set(raw) & set(TOOL_KEYS):
            return [raw]
        for key in ACT_KEYS:
            if key in raw:
                return _as_actions(raw[key])
        return []
    if isinstance(raw, list):
        out = []
        for item in raw:
            out.extend(_as_actions(item) if not (isinstance(item, dict) and set(item) & set(TOOL_KEYS)) else [item])
        return out
    return []


def tool_name(name, kind=None, known=None):
    if isinstance(name, dict):
        name = name.get("name") or name.get("tool")
    s = str(name or "").strip().lower()
    s = re.sub(r"^(functions?|tools?)[.:/]", "", s)
    s = re.sub(r"[\s\-./]+", "_", s)
    s = re.sub(r"[^a-z0-9_]", "", s)
    if known is not None and s in known:
        return s
    for scope in (kind, "*"):
        table = TOOL_SYNONYMS.get(scope or "", {})
        if s in table:
            return table[s]
    return s


def _arg_args(action):
    fn = action.get("function")
    if isinstance(fn, dict):
        args = fn.get("arguments") or fn.get("args") or {}
    else:
        args = None
        for key in ARG_KEYS:
            if key in action and (isinstance(action[key], (dict, str)) or key in ("args", "arguments", "params", "parameters")):
                args = action[key]
                break
        if args is None:
            args = {k: v for k, v in action.items() if k not in TOOL_KEYS}
    if isinstance(args, str):
        got = pick(args) if args.strip()[:1] in "{[" else None
        args = got if isinstance(got, dict) else {}
    return dict(args) if isinstance(args, dict) else {}


def expected_args(desc):
    m = re.search(r"\{([^}]*)\}", desc or "")
    if not m:
        return set()
    return {a.strip().rstrip("?") for a in m.group(1).split(",") if a.strip()}


def _hex(v):
    s = str(v).strip().lower()
    if s in COLORS:
        return COLORS[s]
    s = s.lstrip("#")
    if re.fullmatch(r"[0-9a-f]{3}", s):
        s = "".join(c * 2 for c in s)
    m = re.fullmatch(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", s)
    if m:
        return "%02X%02X%02X" % tuple(min(255, int(x)) for x in m.groups())
    return s.upper() if re.fullmatch(r"[0-9a-f]{6}", s) else str(v)


def _value(key, v):
    if isinstance(v, str):
        low = v.strip().lower()
        if low in ("true", "да", "yes"):
            return True
        if low in ("false", "нет", "no"):
            return False
    if key in ("index", "paragraph", "table", "row", "col", "slide", "after", "section", "image_index", "shape", "to", "at", "rows", "cols", "count") and isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
        return int(v.strip())
    if key in ("color", "fill") and isinstance(v, str):
        return _hex(v)
    if key == "align" and isinstance(v, str):
        return ALIGN.get(v.strip().lower(), v)
    if key == "style" and isinstance(v, str):
        return STYLES.get(v.strip().lower(), v)
    if key in ("size", "width", "height") and isinstance(v, str):
        m = re.match(r"\s*(\d+(?:[.,]\d+)?)", v)
        if m:
            return float(m.group(1).replace(",", "."))
    return v


def fix_args(tool, args, desc):
    want = expected_args(desc)
    out = {}
    for k, v in args.items():
        key = str(k).strip()
        if want and key not in want:
            low = key.lower()
            for group in ARG_GROUPS:
                if low in group or low == group[0]:
                    target = next((g for g in group if g in want and g not in args and g not in out), None)
                    if target:
                        key = target
                        break
        out[key] = v
    for k in list(out):
        out[k] = _value(k, out[k])
    if tool in ("set_slide_body", "add_slide") and isinstance(out.get("body", out.get("text")), list):
        key = "body" if "body" in out else "text"
        out[key] = "\n".join(str(x) for x in out[key])
    if tool == "set_range" and isinstance(out.get("rows"), list) and out["rows"] and not isinstance(out["rows"][0], list):
        out["rows"] = [[x] for x in out["rows"]]
    if tool == "set_range" and isinstance(out.get("addr"), str) and ":" in out["addr"]:
        out["addr"] = out["addr"].split(":")[0]
    if tool == "set_font" and out.get("bold") is None and "weight" in out:
        out["bold"] = str(out.pop("weight")).lower() in ("bold", "700", "true")
    if tool == "set_list" and isinstance(out.get("kind"), str):
        out["kind"] = {"bulleted": "bullet", "bullets": "bullet", "маркированный": "bullet", "numbered": "decimal",
                       "number": "decimal", "нумерованный": "decimal", "ordered": "decimal", "unordered": "bullet"}.get(out["kind"].lower(), out["kind"])
    return out


def _say(data):
    if not isinstance(data, dict):
        return ""
    for key in SAY_KEYS:
        v = data.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            inner = _say(v)
            if inner:
                return inner
    return ""


def normalize(text, tools, kind=None, strict=False):
    """Разбирает ответ. Возвращает {say, actions, skipped, plain}. Без JSON — plain=True и say=весь текст."""
    raw = clean(text)
    data = pick(raw)
    if data is None:
        if strict:
            raise NoJson("в ответе нет JSON")
        return {"say": raw, "actions": [], "skipped": [], "plain": True}
    if isinstance(data, list):
        data = {"actions": data}
    actions_raw = _as_actions(data)
    if not actions_raw:
        for key in SAY_KEYS:
            if isinstance(data.get(key), (dict, list)):
                actions_raw = _as_actions(data[key])
                if actions_raw:
                    break
            elif isinstance(data.get(key), str) and data[key].strip()[:1] in "{[":
                actions_raw = _as_actions(pick(data[key]))
                if actions_raw:
                    break
    say = _say(data)
    if say.strip()[:1] in "{[" and actions_raw:
        say = ""
    actions, skipped = [], []
    for item in actions_raw:
        name_raw = next((item[k] for k in TOOL_KEYS if k in item and isinstance(item[k], (str, dict))), None)
        if isinstance(name_raw, dict) and "name" not in name_raw:
            name_raw = None
        name = tool_name(name_raw, kind, tools)
        if name not in tools:
            skipped.append({"tool": str(name_raw), "reason": "неизвестный инструмент «%s»" % name_raw})
            continue
        args = fix_args(name, _arg_args(item), tools[name])
        actions.append({"tool": name, "args": args})
    return {"say": say, "actions": actions, "skipped": skipped, "plain": False}
