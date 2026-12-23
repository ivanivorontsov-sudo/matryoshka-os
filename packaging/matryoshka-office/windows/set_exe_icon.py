import os
import struct
import sys


def _align(value, alignment):
    return (value + alignment - 1) & ~(alignment - 1)


def _rva_to_off(sections, rva):
    for va, vsize, rptr, rsize in sections:
        if va <= rva < va + max(vsize, rsize):
            return rptr + (rva - va)
    raise ValueError("RVA not in sections: %s" % hex(rva))


def _read_rsrc(data, sections, rsrc_rva):
    base = _rva_to_off(sections, rsrc_rva)
    entries = []

    def walk(off, path):
        named, ids = struct.unpack_from("<HH", data, off + 12)
        pos = off + 16
        for _ in range(named + ids):
            name_or_id, sub = struct.unpack_from("<II", data, pos)
            pos += 8
            if name_or_id & 0x80000000:
                str_off = base + (name_or_id & 0x7FFFFFFF)
                slen = struct.unpack_from("<H", data, str_off)[0]
                key = data[str_off + 2:str_off + 2 + slen * 2].decode("utf-16le")
            else:
                key = name_or_id
            if sub & 0x80000000:
                walk(base + (sub & 0x7FFFFFFF), path + (key,))
            else:
                leaf = base + sub
                data_rva, size, codepage, _ = struct.unpack_from("<IIII", data, leaf)
                raw_off = _rva_to_off(sections, data_rva)
                entries.append((path + (key,), data[raw_off:raw_off + size], codepage))

    walk(base, ())
    return entries


def _parse_ico(ico_bytes):
    _, typ, count = struct.unpack_from("<HHH", ico_bytes, 0)
    if typ != 1 or count < 1:
        raise ValueError("invalid ICO")
    images = []
    grp = bytearray(struct.pack("<HHH", 0, 1, count))
    for i in range(count):
        w, h, cols, res, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", ico_bytes, 6 + i * 16)
        img = ico_bytes[off:off + size]
        icon_id = i + 1
        images.append((icon_id, img))
        grp.extend(struct.pack("<BBBBHHIH", w, h, cols, res, planes or 1, bpp or 32, size, icon_id))
    return images, bytes(grp)


def _sort_key(k):
    return (0, k) if isinstance(k, str) else (1, k)


def _build_rsrc(entries, rsrc_rva):
    tree = {}
    for (t, n, l), payload, cp in entries:
        tree.setdefault(t, {}).setdefault(n, {})[l] = (payload, cp)

    dirs = []
    strings = {}
    leaves = []

    def add_str(s):
        if s not in strings:
            strings[s] = None

    def collect(node, level):
        idx = len(dirs)
        keys = sorted(node.keys(), key=_sort_key)
        named = [k for k in keys if isinstance(k, str)]
        ids = [k for k in keys if not isinstance(k, str)]
        for k in named:
            add_str(k)
        dirs.append((named, ids, []))
        children = dirs[idx][2]
        for k in named + ids:
            val = node[k]
            if level < 2:
                child_idx = collect(val, level + 1)
                children.append((k, True, child_idx))
            else:
                leaf_idx = len(leaves)
                leaves.append(val)
                children.append((k, False, leaf_idx))
        return idx

    collect(tree, 0)

    dir_offsets = []
    pos = 0
    for named, ids, _ in dirs:
        dir_offsets.append(pos)
        pos += 16 + 8 * (len(named) + len(ids))

    leaf_offsets = []
    for _ in leaves:
        leaf_offsets.append(pos)
        pos += 16

    str_offsets = {}
    for s in sorted(strings.keys()):
        str_offsets[s] = pos
        pos += 2 + len(s) * 2
    pos = _align(pos, 4)

    data_offsets = []
    for payload, _ in leaves:
        data_offsets.append(pos)
        pos = _align(pos + len(payload), 4)

    out = bytearray(pos)
    for idx, (named, ids, children) in enumerate(dirs):
        off = dir_offsets[idx]
        struct.pack_into("<IIHHHH", out, off, 0, 0, 0, 0, len(named), len(ids))
        epos = off + 16
        for k, is_dir, target in children:
            name_field = (0x80000000 | str_offsets[k]) if isinstance(k, str) else k
            sub_field = (0x80000000 | dir_offsets[target]) if is_dir else leaf_offsets[target]
            struct.pack_into("<II", out, epos, name_field, sub_field)
            epos += 8

    for idx, (payload, cp) in enumerate(leaves):
        off = leaf_offsets[idx]
        doff = data_offsets[idx]
        struct.pack_into("<IIII", out, off, rsrc_rva + doff, len(payload), cp, 0)
        out[doff:doff + len(payload)] = payload

    for s, off in str_offsets.items():
        enc = s.encode("utf-16le")
        struct.pack_into("<H", out, off, len(s))
        out[off + 2:off + 2 + len(enc)] = enc

    return bytes(out)


def patch_exe(exe_path, ico_path):
    data = open(exe_path, "rb").read()
    ico_bytes = open(ico_path, "rb").read()
    if data[:2] != b"MZ":
        raise ValueError("not a PE file: %s" % exe_path)
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\x00\x00":
        raise ValueError("invalid PE header: %s" % exe_path)
    num_sec = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    sec_align, file_align = struct.unpack_from("<II", data, opt_off + 32)
    size_of_headers = struct.unpack_from("<I", data, opt_off + 60)[0]
    dd_off = opt_off + (112 if magic == 0x20B else 96)
    old_rsrc_rva, _ = struct.unpack_from("<II", data, dd_off + 16)

    sec_off = opt_off + opt_size
    if sec_off + (num_sec + 1) * 40 > size_of_headers:
        raise ValueError("no space for new section header in %s" % exe_path)

    sections = []
    max_raw_end = 0
    max_va_end = 0
    for i in range(num_sec):
        s = sec_off + i * 40
        vsize, va, rsize, rptr = struct.unpack_from("<IIII", data, s + 8)
        sections.append((va, vsize, rptr, rsize))
        max_raw_end = max(max_raw_end, rptr + rsize)
        max_va_end = max(max_va_end, va + _align(max(vsize, rsize), sec_align))

    pe_part = bytearray(data[:max_raw_end])
    tail = data[max_raw_end:]

    kept = []
    if old_rsrc_rva:
        for path, payload, cp in _read_rsrc(data, sections, old_rsrc_rva):
            if path and path[0] not in (3, 14):
                kept.append((path, payload, cp))

    images, grp = _parse_ico(ico_bytes)
    for icon_id, img in images:
        kept.append(((3, icon_id, 1033), img, 0))
    kept.append(((14, 1, 1033), grp, 0))

    new_va = _align(max_va_end, sec_align)
    new_raw_off = _align(len(pe_part), file_align)
    if new_raw_off > len(pe_part):
        pe_part.extend(b"\x00" * (new_raw_off - len(pe_part)))

    new_rsrc = _build_rsrc(kept, new_va)
    new_vsize = len(new_rsrc)
    new_rsize = _align(new_vsize, file_align)
    pe_part.extend(new_rsrc)
    if new_rsize > new_vsize:
        pe_part.extend(b"\x00" * (new_rsize - new_vsize))

    new_sec_hdr = struct.pack(
        "<8sIIIIIIHHI",
        b".rsrc2\x00\x00",
        new_vsize,
        new_va,
        new_rsize,
        new_raw_off,
        0,
        0,
        0,
        0,
        0x40000040,
    )
    hdr_pos = sec_off + num_sec * 40
    pe_part[hdr_pos:hdr_pos + 40] = new_sec_hdr

    struct.pack_into("<H", pe_part, pe_off + 6, num_sec + 1)
    struct.pack_into("<I", pe_part, opt_off + 56, _align(new_va + new_vsize, sec_align))
    struct.pack_into("<I", pe_part, opt_off + 64, 0)
    struct.pack_into("<II", pe_part, dd_off + 16, new_va, new_vsize)

    tmp = exe_path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(pe_part)
        fh.write(tail)
    os.replace(tmp, exe_path)


if __name__ == "__main__":
    ico = sys.argv[1]
    for target in sys.argv[2:]:
        patch_exe(target, ico)
