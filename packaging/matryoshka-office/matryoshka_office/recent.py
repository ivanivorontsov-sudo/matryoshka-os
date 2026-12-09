# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Список недавних файлов для начального экрана."""

import json
import os
import time

CONF = os.path.join(os.path.expanduser("~"), ".config", "matryoshka", "office-recent.json")
LIMIT = 30

KINDS = {".docx": "letter", ".docm": "letter", ".doc": "letter", ".odt": "letter", ".rtf": "letter",
         ".xlsx": "book", ".xlsm": "book", ".xls": "book", ".ods": "book", ".csv": "book",
         ".pptx": "deck", ".pptm": "deck", ".ppt": "deck", ".odp": "deck"}


def _path():
    return os.environ.get("MATRYOSHKA_RECENT_FILE") or CONF


def items(existing_only=True):
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for it in data if isinstance(data, list) else []:
        p = it.get("path") if isinstance(it, dict) else None
        if not p:
            continue
        if existing_only and not os.path.exists(p):
            continue
        out.append(it)
    return out


def add(path):
    if not path:
        return
    path = os.path.abspath(path)
    kind = KINDS.get(os.path.splitext(path)[1].lower(), "letter")
    rest = [it for it in items(existing_only=False) if it.get("path") != path]
    data = [{"path": path, "kind": kind, "opened": time.strftime("%Y-%m-%d %H:%M")}] + rest
    target = _path()
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = target + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data[:LIMIT], f, ensure_ascii=False, indent=1)
    os.replace(tmp, target)


def forget(path):
    data = [it for it in items(existing_only=False) if it.get("path") != path]
    target = _path()
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
