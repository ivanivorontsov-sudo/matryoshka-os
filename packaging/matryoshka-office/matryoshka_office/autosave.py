# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Автосохранение документа: режимы, настройки, атомарная запись."""

import json
import os
import tempfile

from . import recover

MODES = ("change", "interval", "off")
DEFAULT_MODE = "change"
DEFAULT_INTERVAL = 30
MIN_INTERVAL = 5
MAX_INTERVAL = 3600
CHANGE_PAUSE_MS = 1500

MODE_LABELS = {
    "change": "При изменении",
    "interval": "Каждые несколько секунд",
    "off": "Выключено",
}


def settings_path():
    path = os.environ.get("MATRYOSHKA_AUTOSAVE_FILE")
    if path:
        return path
    return os.path.join(os.path.expanduser("~"), ".config", "matryoshka", "office-autosave.json")


def draft_dir():
    path = os.environ.get("MATRYOSHKA_AUTOSAVE_DRAFT_DIR")
    if path:
        return path
    return os.path.join(os.path.expanduser("~"), ".cache", "matryoshka", "office-drafts")


def clamp_interval(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = DEFAULT_INTERVAL
    return max(MIN_INTERVAL, min(MAX_INTERVAL, number))


def normalize(data):
    data = data if isinstance(data, dict) else {}
    mode = data.get("mode") or DEFAULT_MODE
    if mode not in MODES:
        mode = DEFAULT_MODE
    return {"mode": mode, "interval": clamp_interval(data.get("interval", DEFAULT_INTERVAL))}


def load():
    path = settings_path()
    try:
        with open(path, encoding="utf-8") as fh:
            return normalize(json.loads(fh.read()))
    except (OSError, ValueError):
        return normalize({})


def save_settings(data):
    settings = normalize(data)
    path = settings_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    raw = json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8")
    atomic_write(path, raw)
    return settings


def atomic_write(path, data):
    path = os.path.abspath(path)
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".matryoshka-save-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        tmp = None
        try:
            dirfd = os.open(folder, os.O_RDONLY)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        except OSError:
            pass
    except Exception:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise
    return path


def mark_clean(doc, data):
    inner = getattr(doc, "inner", doc)
    kind = getattr(doc, "kind", None) or getattr(inner, "kind", None)
    if kind == "letter":
        opc = getattr(inner, "opc", None)
        if opc is not None:
            opc.raw = data
            opc.dirty.clear()
        trees = getattr(inner, "dirty_trees", None)
        if trees is not None:
            trees.clear()
        if inner is not doc:
            doc.raw = data
            doc.dirty = False
        return
    inner.raw = data
    inner.dirty = False
    if hasattr(inner, "source"):
        inner.source = data
    if inner is not doc:
        doc.raw = data
        doc.dirty = False


def persist(session, keep_live=True):
    path = session.path
    if not path:
        raise ValueError("не указано имя файла")
    data = session.doc.save_bytes()
    atomic_write(path, data)
    from .legacy import LegacyFile
    if isinstance(session.doc, LegacyFile) and data != session.doc.raw:
        session.doc = session.doc.inner
    if keep_live:
        mark_clean(session.doc, data)
    elif session.doc.kind == "letter":
        session.doc.restore(data)
    else:
        session.doc.raw = data
        session.doc.dirty = False
        if hasattr(session.doc, "source"):
            session.doc.source = data
    try:
        recover.clear(path=path)
    except Exception:
        pass
    return path


def draft_name(session):
    kind = session.doc.kind
    ext = recover.KIND_EXT.get(kind, ".bin")
    return recover.snapshot_id(session) + ext


def save_draft(session):
    os.makedirs(draft_dir(), exist_ok=True)
    path = os.path.join(draft_dir(), draft_name(session))
    data = session.doc.save_bytes()
    atomic_write(path, data)
    recover.save(session, force=True)
    return path


def run(session, settings=None):
    settings = normalize(settings or load())
    if settings["mode"] == "off":
        return {"state": "off", "saved": False}
    if not recover.is_dirty(session):
        return {"state": "clean", "saved": False, "path": session.path}
    if session.path:
        persist(session, keep_live=True)
        return {"state": "saved", "saved": True, "path": session.path, "draft": False}
    draft = save_draft(session)
    return {"state": "draft", "saved": True, "path": draft, "draft": True}


def status_text(state, settings=None, error=None):
    settings = normalize(settings or load())
    mode = settings["mode"]
    if error:
        return "Ошибка сохранения"
    if state == "saving":
        return "Сохраняется…"
    if state == "draft":
        return "Черновик сохранён"
    if state == "saved":
        return "Сохранено"
    if mode == "off":
        return "Автосохранение выкл."
    if mode == "interval":
        return "Автосохранение: каждые %d с" % settings["interval"]
    return "Автосохранение: при изменении"


def mode_caption(settings=None):
    settings = normalize(settings or load())
    if settings["mode"] == "interval":
        return "каждые %d с" % settings["interval"]
    if settings["mode"] == "off":
        return "выкл."
    return "при изменении"
