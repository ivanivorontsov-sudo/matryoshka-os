# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Автосохранение документа: режимы, настройки, атомарная запись."""

import json
import os
import stat
import tempfile

from . import recover

MODES = ("change", "interval", "off")
DEFAULT_MODE = "change"
DEFAULT_INTERVAL = 30
MIN_INTERVAL = 5
MAX_INTERVAL = 3600
CHANGE_PAUSE_MS = 1500
LAST_WRITTEN = None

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


def _target_path(path):
    path = os.path.abspath(path)
    if os.path.islink(path):
        path = os.path.realpath(path)
    return path


def _target_mode(path):
    try:
        return stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        mask = os.umask(0)
        os.umask(mask)
        return 0o666 & ~mask


def atomic_write(path, data):
    path = _target_path(path)
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    if os.path.exists(path) and not os.access(path, os.W_OK):
        raise PermissionError("файл доступен только для чтения: %s" % path)
    mode = _target_mode(path)
    fd, tmp = tempfile.mkstemp(prefix=".matryoshka-save-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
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
    target = _target_path(path)
    if os.path.exists(target) and not os.access(target, os.W_OK):
        raise PermissionError("файл доступен только для чтения: %s" % path)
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
        recover.clear(entry_id=recover.snapshot_id(session))
        recover.clear(entry_id=unsaved_id(session))
    except Exception:
        pass
    drop_draft(session)
    return path


def unsaved_id(session):
    import hashlib
    kind = session.doc.kind
    key = "unsaved:" + kind + ":" + str(id(session))
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def draft_name(session):
    kind = session.doc.kind
    ext = recover.KIND_EXT.get(kind, ".bin")
    return recover.snapshot_id(session) + ext


def drop_draft(session):
    ext = recover.KIND_EXT.get(session.doc.kind, ".bin")
    for entry in {recover.snapshot_id(session), unsaved_id(session)}:
        try:
            os.remove(os.path.join(draft_dir(), entry + ext))
        except OSError:
            pass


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
