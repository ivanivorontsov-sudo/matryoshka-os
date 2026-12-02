# Copyright (c) 2026 Иван Воронцов. SPDX-License-Identifier: GPL-3.0-only
"""Объединение PDF: pdfunite, если есть, иначе свой склейщик."""

import os
import re
import shutil
import subprocess


class PdfError(ValueError):
    pass


def merge(paths, dest):
    files = [os.path.abspath(p) for p in paths]
    if len(files) < 2:
        raise PdfError("нужны хотя бы два файла")
    for path in files:
        if not os.path.isfile(path):
            raise PdfError("нет файла: %s" % path)
        with open(path, "rb") as f:
            head = f.read(8)
        if not head.startswith(b"%PDF-"):
            raise PdfError("не PDF: %s" % path)
    dest = os.path.abspath(dest)
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    exe = shutil.which("pdfunite")
    if exe:
        try:
            subprocess.check_output([exe] + files + [dest], stderr=subprocess.STDOUT, timeout=120)
            return dest
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            detail = getattr(exc, "output", b"") or b""
            raise PdfError("pdfunite не смог склеить файлы: %s" % detail.decode("utf-8", "replace")[:300])
    return _merge_py(files, dest)


def _merge_py(paths, dest):
    pages_all = []
    objects = {}
    next_id = 1
    for path in paths:
        data = open(path, "rb").read()
        if b"/Encrypt" in data.split(b"trailer")[-1] if b"trailer" in data else data[:2000]:
            if b"/Encrypt" in data:
                raise PdfError("зашифрованный PDF сам не склеиваю: %s" % path)
        objs, root, _info = _parse(data)
        kids = _page_ids(objs, root)
        remap = {}
        for oid in objs:
            remap[oid] = next_id
            next_id += 1
        for oid, body in objs.items():
            objects[remap[oid]] = _remap_refs(body, remap)
        pages_all.extend(remap[k] for k in kids)
    catalog_id, pages_id = next_id, next_id + 1
    next_id += 2
    objects[pages_id] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (
        len(pages_all),
        b" ".join(b"%d 0 R" % k for k in pages_all),
    )
    objects[catalog_id] = b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id
    for oid, body in list(objects.items()):
        if b"/Type /Page" in body and b"/Type /Pages" not in body:
            objects[oid] = _set_parent(body, pages_id)
    out = bytearray(b"%PDF-1.4\n")
    offsets = {0: 0}
    for oid in sorted(objects):
        offsets[oid] = len(out)
        out.extend(b"%d 0 obj\n" % oid)
        out.extend(objects[oid])
        if not objects[oid].endswith(b"\n"):
            out.extend(b"\n")
        out.extend(b"endobj\n")
    start = len(out)
    max_id = max(objects)
    out.extend(b"xref\n0 %d\n" % (max_id + 1))
    out.extend(b"0000000000 65535 f \n")
    for oid in range(1, max_id + 1):
        if oid in offsets:
            out.extend(b"%010d 00000 n \n" % offsets[oid])
        else:
            out.extend(b"0000000000 65535 f \n")
    out.extend(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (max_id + 1, catalog_id, start))
    with open(dest, "wb") as f:
        f.write(out)
    return dest


def _parse(data):
    bodies = {}
    for m in re.finditer(rb"(?m)^(\d+) 0 obj\b", data):
        oid = int(m.group(1))
        start = m.end()
        end = data.find(b"endobj", start)
        if end < 0:
            continue
        bodies[oid] = data[start:end].strip()
    root = None
    trail = data.rfind(b"trailer")
    if trail >= 0:
        chunk = data[trail:trail + 800]
        m = re.search(rb"/Root\s+(\d+)\s+0\s+R", chunk)
        if m:
            root = int(m.group(1))
    if root is None:
        for oid, body in bodies.items():
            if b"/Type /Catalog" in body:
                root = oid
                break
    if root is None:
        raise PdfError("не нашёл каталог PDF")
    return bodies, root, None


def _page_ids(objs, root):
    catalog = objs.get(root) or b""
    m = re.search(rb"/Pages\s+(\d+)\s+0\s+R", catalog)
    if not m:
        raise PdfError("в каталоге нет страниц")
    out = []

    def walk(oid, depth=0):
        if depth > 40:
            return
        body = objs.get(oid) or b""
        if b"/Type /Pages" in body or (b"/Kids" in body and b"/Type /Page" not in body):
            km = re.search(rb"/Kids\s*\[(.*?)\]", body, re.S)
            if not km:
                return
            for child in re.findall(rb"(\d+)\s+0\s+R", km.group(1)):
                walk(int(child), depth + 1)
        else:
            out.append(oid)

    walk(int(m.group(1)))
    if not out:
        raise PdfError("в файле нет страниц")
    return out


def _remap_refs(body, remap):
    def repl(m):
        oid = int(m.group(1))
        if oid in remap:
            return b"%d 0 R" % remap[oid]
        return m.group(0)
    return re.sub(rb"\b(\d+)\s+0\s+R\b", repl, body)


def _set_parent(body, pages_id):
    if b"/Parent" in body:
        return re.sub(rb"/Parent\s+\d+\s+0\s+R", b"/Parent %d 0 R" % pages_id, body, count=1)
    if body.startswith(b"<<"):
        return b"<< /Parent %d 0 R " % pages_id + body[2:]
    return body
