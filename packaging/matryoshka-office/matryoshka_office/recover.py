# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Автосохранение на случай сбоя: черновики в каталоге восстановления, предложение открыть после перезапуска."""

import hashlib
import json
import os
import time
from datetime import datetime, timezone, timedelta

KIND_EXT = {"letter": ".docx", "book": ".xlsx", "deck": ".pptx"}


def recover_dir():
    path = os.environ.get("MATRYOSHKA_RECOVER_DIR")
    if path:
        return path
    return os.path.join(os.path.expanduser("~"), ".cache", "matryoshka", "office-recover")


def _ensure():
    path = recover_dir()
    os.makedirs(path, exist_ok=True)
    return path


def _meta_path(entry_id):
    return os.path.join(recover_dir(), entry_id + ".json")


def _payload_path(entry_id, kind):
    return os.path.join(recover_dir(), entry_id + KIND_EXT.get(kind, ".bin"))


def snapshot_id(session):
    path = getattr(session, "path", None) or ""
    kind = session.doc.kind
    key = (os.path.abspath(path) if path else "") or ("unsaved:" + kind + ":" + str(id(session)))
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def is_dirty(session):
    doc = session.doc
    inner = getattr(doc, "inner", doc)
    if getattr(inner, "dirty", False) or getattr(doc, "dirty", False):
        return True
    trees = getattr(inner, "dirty_trees", None) or getattr(doc, "dirty_trees", None)
    return bool(trees)


def save(session, force=False):
    if not force and not is_dirty(session):
        return None
    raw = session.doc.save_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    entry = snapshot_id(session)
    meta_path = os.path.join(_ensure(), entry + ".json")
    if not force and os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as fh:
                old = json.loads(fh.read())
            if old.get("sha256") == digest:
                return entry
        except (OSError, ValueError):
            pass
    kind = session.doc.kind
    payload = _payload_path(entry, kind)
    tmp = payload + ".tmp"
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, payload)
    meta = {
        "id": entry,
        "kind": kind,
        "path": getattr(session, "path", None),
        "saved": datetime.now(timezone(timedelta(hours=10))).isoformat(),
        "sha256": digest,
        "size": len(raw),
        "file": os.path.basename(payload),
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return entry


def pending():
    root = recover_dir()
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(root, name)
        try:
            with open(path, encoding="utf-8") as fh:
                meta = json.loads(fh.read())
        except (OSError, ValueError):
            continue
        payload = os.path.join(root, meta.get("file") or (meta["id"] + KIND_EXT.get(meta.get("kind"), ".bin")))
        if not os.path.isfile(payload):
            continue
        meta["payload"] = payload
        out.append(meta)
    return out


def load_bytes(entry_id):
    for item in pending():
        if item["id"] == entry_id:
            with open(item["payload"], "rb") as f:
                return f.read(), item
    raise FileNotFoundError("нет черновика %s" % entry_id)


def clear(entry_id=None, path=None):
    removed = 0
    for item in pending():
        if entry_id and item["id"] != entry_id:
            continue
        if path and os.path.abspath(item.get("path") or "") != os.path.abspath(path):
            continue
        for p in (item.get("payload"), _meta_path(item["id"])):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                    removed += 1
                except OSError:
                    pass
        if entry_id or path:
            break
    return removed
