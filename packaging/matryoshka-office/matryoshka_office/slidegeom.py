import math


def _adj(av, name, default):
    if not av or name not in av:
        return default
    try:
        return float(av[name])
    except (TypeError, ValueError):
        return default


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _poly(pts, close=True):
    if not pts:
        return []
    cmds = [("M", pts[0][0], pts[0][1])]
    for x, y in pts[1:]:
        cmds.append(("L", x, y))
    if close:
        cmds.append(("Z",))
    return cmds


def _regular_poly(n, w, h, start_deg=-90.0):
    cx, cy = w * 0.5, h * 0.5
    rx, ry = w * 0.5, h * 0.5
    pts = []
    for i in range(n):
        a = math.radians(start_deg + 360.0 * i / n)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return _poly(pts)


def _star(n, w, h, inner_ratio=0.382):
    cx, cy = w * 0.5, h * 0.5
    rx, ry = w * 0.5, h * 0.5
    ir = _clamp(inner_ratio, 0.05, 0.95)
    pts = []
    for i in range(n * 2):
        a = math.radians(-90.0 + 180.0 * i / n)
        k = 1.0 if i % 2 == 0 else ir
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    return _poly(pts)


def _ellipse_cmds(cx, cy, rx, ry):
    kx = rx * 0.5522847498
    ky = ry * 0.5522847498
    return [
        ("M", cx + rx, cy),
        ("C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry),
        ("C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy),
        ("C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry),
        ("C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy),
        ("Z",),
    ]


def _arc_points(cx, cy, rx, ry, start_deg, sweep_deg, steps=24):
    n = max(4, int(abs(sweep_deg) / 360.0 * steps))
    pts = []
    for i in range(n + 1):
        a = math.radians(start_deg + sweep_deg * i / n)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def _round_rect(w, h, r_tl, r_tr, r_br, r_bl, s_tl=0.0, s_tr=0.0, s_br=0.0, s_bl=0.0):
    k = 0.5522847498
    cmds = []
    x0_t = max(r_tl, s_tl)
    x1_t = w - max(r_tr, s_tr)
    cmds.append(("M", x0_t, 0.0))
    cmds.append(("L", x1_t, 0.0))
    if r_tr > 0:
        cmds.append(("C", w - r_tr * (1 - k), 0.0, w, r_tr * (1 - k), w, r_tr))
    elif s_tr > 0:
        cmds.append(("L", w, s_tr))
    cmds.append(("L", w, h - max(r_br, s_br)))
    if r_br > 0:
        cmds.append(("C", w, h - r_br * (1 - k), w - r_br * (1 - k), h, w - r_br, h))
    elif s_br > 0:
        cmds.append(("L", w - s_br, h))
    cmds.append(("L", max(r_bl, s_bl), h))
    if r_bl > 0:
        cmds.append(("C", r_bl * (1 - k), h, 0.0, h - r_bl * (1 - k), 0.0, h - r_bl))
    elif s_bl > 0:
        cmds.append(("L", 0.0, h - s_bl))
    cmds.append(("L", 0.0, max(r_tl, s_tl)))
    if r_tl > 0:
        cmds.append(("C", 0.0, r_tl * (1 - k), r_tl * (1 - k), 0.0, r_tl, 0.0))
    elif s_tl > 0:
        cmds.append(("L", s_tl, 0.0))
    cmds.append(("Z",))
    return cmds


def _wedge_callout(base_pts, w, h, tx, ty):
    cx, cy = w * 0.5, h * 0.5
    best_i = 0
    best_d = 1e18
    for i, (px, py) in enumerate(base_pts):
        d = (px - tx) ** 2 + (py - ty) ** 2
        if d < best_d:
            best_d = d
            best_i = i
    n = len(base_pts)
    p_prev = base_pts[(best_i - 1) % n]
    p_curr = base_pts[best_i]
    p_next = base_pts[(best_i + 1) % n]
    a1 = (p_curr[0] * 0.7 + p_prev[0] * 0.3, p_curr[1] * 0.7 + p_prev[1] * 0.3)
    a2 = (p_curr[0] * 0.7 + p_next[0] * 0.3, p_curr[1] * 0.7 + p_next[1] * 0.3)
    out = list(base_pts[:best_i]) + [a1, (tx, ty), a2] + list(base_pts[best_i + 1:])
    return _poly(out)


def preset_path(prst, w, h, av=None):
    g = (prst or "rect").strip()
    gl = g.lower()
    ss = min(w, h)
    if gl in ("rect", "flowchartprocess", "rectangle"):
        return _poly([(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)])
    if gl in ("roundrect", "flowchartalternateprocess"):
        r = _clamp(_adj(av, "adj", 16667.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, r, r, r, r)
    if gl == "round1rect":
        r = _clamp(_adj(av, "adj", 16667.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, 0.0, r, 0.0, 0.0)
    if gl == "round2samerect":
        r1 = _clamp(_adj(av, "adj1", 16667.0) / 100000.0, 0.0, 0.5) * ss
        r2 = _clamp(_adj(av, "adj2", 0.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, r1, r1, r2, r2)
    if gl == "round2diagrect":
        r1 = _clamp(_adj(av, "adj1", 16667.0) / 100000.0, 0.0, 0.5) * ss
        r2 = _clamp(_adj(av, "adj2", 0.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, r1, r2, r1, r2)
    if gl == "snip1rect":
        s = _clamp(_adj(av, "adj", 16667.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, 0.0, 0.0, 0.0, 0.0, s_tr=s)
    if gl == "snip2samerect":
        s1 = _clamp(_adj(av, "adj1", 16667.0) / 100000.0, 0.0, 0.5) * ss
        s2 = _clamp(_adj(av, "adj2", 0.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, 0.0, 0.0, 0.0, 0.0, s_tl=s1, s_tr=s1, s_br=s2, s_bl=s2)
    if gl == "snip2diagrect":
        s1 = _clamp(_adj(av, "adj1", 16667.0) / 100000.0, 0.0, 0.5) * ss
        s2 = _clamp(_adj(av, "adj2", 0.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, 0.0, 0.0, 0.0, 0.0, s_tl=s1, s_tr=s2, s_br=s1, s_bl=s2)
    if gl == "sniproundrect":
        r = _clamp(_adj(av, "adj1", 16667.0) / 100000.0, 0.0, 0.5) * ss
        s = _clamp(_adj(av, "adj2", 16667.0) / 100000.0, 0.0, 0.5) * ss
        return _round_rect(w, h, r, 0.0, 0.0, 0.0, s_tr=s)
    if gl in ("ellipse", "oval", "flowchartconnector", "flowchartor", "flowchartsummingjunction"):
        return _ellipse_cmds(w * 0.5, h * 0.5, w * 0.5, h * 0.5)
    if gl in ("triangle", "flowchartextract"):
        a = _clamp(_adj(av, "adj", 50000.0) / 100000.0, 0.0, 1.0)
        return _poly([(w * a, 0.0), (w, h), (0.0, h)])
    if gl == "flowchartmerge":
        return _poly([(0.0, 0.0), (w, 0.0), (w * 0.5, h)])
    if gl == "rttriangle":
        return _poly([(0.0, 0.0), (w, h), (0.0, h)])
    if gl in ("diamond", "flowchartdecision", "flowchartsort"):
        return _poly([(w * 0.5, 0.0), (w, h * 0.5), (w * 0.5, h), (0.0, h * 0.5)])
    if gl in ("parallelogram", "flowchartinputoutput"):
        d = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.0, 0.9) * ss
        d = min(d, w * 0.45)
        return _poly([(d, 0.0), (w, 0.0), (w - d, h), (0.0, h)])
    if gl in ("trapezoid", "flowchartmanualoperation"):
        d = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.0, 0.5) * ss
        d = min(d, w * 0.45)
        if gl == "flowchartmanualoperation":
            return _poly([(0.0, 0.0), (w, 0.0), (w - d, h), (d, h)])
        return _poly([(d, 0.0), (w - d, 0.0), (w, h), (0.0, h)])
    if gl == "pentagon":
        return _regular_poly(5, w, h, -90.0)
    if gl in ("hexagon", "flowchartpreparation"):
        d = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.0, 0.5) * ss
        d = min(d, w * 0.45)
        return _poly([(d, 0.0), (w - d, 0.0), (w, h * 0.5), (w - d, h), (d, h), (0.0, h * 0.5)])
    if gl == "heptagon":
        return _regular_poly(7, w, h, -90.0)
    if gl == "octagon":
        d = _clamp(_adj(av, "adj", 29289.0) / 100000.0, 0.0, 0.5) * ss
        return _poly([(d, 0.0), (w - d, 0.0), (w, d), (w, h - d), (w - d, h), (d, h), (0.0, h - d), (0.0, d)])
    if gl == "decagon":
        return _regular_poly(10, w, h, -90.0)
    if gl == "dodecagon":
        return _regular_poly(12, w, h, -90.0)
    if gl.startswith("star"):
        try:
            n = int(gl[4:])
        except ValueError:
            n = 5
        default_ir = 0.25 if n == 4 else (0.382 if n == 5 else (0.5 if n == 6 else 0.375))
        ir = _adj(av, "adj", default_ir * 50000.0) / 50000.0
        return _star(max(4, min(32, n)), w, h, ir)
    if gl == "chevron":
        d = _clamp(_adj(av, "adj", 50000.0) / 100000.0, 0.0, 1.0) * ss
        d = min(d, w * 0.5)
        return _poly([(0.0, 0.0), (w - d, 0.0), (w, h * 0.5), (w - d, h), (0.0, h), (d, h * 0.5)])
    if gl == "homeplate":
        d = _clamp(_adj(av, "adj", 50000.0) / 100000.0, 0.0, 1.0) * ss
        d = min(d, w * 0.5)
        return _poly([(0.0, 0.0), (w - d, 0.0), (w, h * 0.5), (w - d, h), (0.0, h)])
    if gl == "rightarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hw = min(w, a2 * ss)
        sy = h * (1.0 - a1) * 0.5
        return _poly([(0.0, sy), (w - hw, sy), (w - hw, 0.0), (w, h * 0.5), (w - hw, h), (w - hw, h - sy), (0.0, h - sy)])
    if gl == "leftarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hw = min(w, a2 * ss)
        sy = h * (1.0 - a1) * 0.5
        return _poly([(w, sy), (hw, sy), (hw, 0.0), (0.0, h * 0.5), (hw, h), (hw, h - sy), (w, h - sy)])
    if gl == "uparrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hh = min(h, a2 * ss)
        sx = w * (1.0 - a1) * 0.5
        return _poly([(sx, h), (sx, hh), (0.0, hh), (w * 0.5, 0.0), (w, hh), (w - sx, hh), (w - sx, h)])
    if gl == "downarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hh = min(h, a2 * ss)
        sx = w * (1.0 - a1) * 0.5
        return _poly([(sx, 0.0), (w - sx, 0.0), (w - sx, h - hh), (w, h - hh), (w * 0.5, h), (0.0, h - hh), (sx, h - hh)])
    if gl == "leftrightarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hw = min(w * 0.45, a2 * ss)
        sy = h * (1.0 - a1) * 0.5
        return _poly([(0.0, h * 0.5), (hw, 0.0), (hw, sy), (w - hw, sy), (w - hw, 0.0), (w, h * 0.5), (w - hw, h), (w - hw, h - sy), (hw, h - sy), (hw, h)])
    if gl == "updownarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hh = min(h * 0.45, a2 * ss)
        sx = w * (1.0 - a1) * 0.5
        return _poly([(w * 0.5, 0.0), (w, hh), (w - sx, hh), (w - sx, h - hh), (w, h - hh), (w * 0.5, h), (0.0, h - hh), (sx, h - hh), (sx, hh), (0.0, hh)])
    if gl == "notchedrightarrow":
        a1 = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        a2 = _clamp(_adj(av, "adj2", 50000.0) / 100000.0, 0.0, 1.0)
        hw = min(w * 0.6, a2 * ss)
        sy = h * (1.0 - a1) * 0.5
        notch = min(w * 0.25, hw * 0.5)
        return _poly([(0.0, sy), (w - hw, sy), (w - hw, 0.0), (w, h * 0.5), (w - hw, h), (w - hw, h - sy), (0.0, h - sy), (notch, h * 0.5)])
    if gl in ("plus", "mathplus"):
        t = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.05, 0.48) * ss
        x1, x2 = (w - t) * 0.5, (w + t) * 0.5
        y1, y2 = (h - t) * 0.5, (h + t) * 0.5
        return _poly([(x1, 0.0), (x2, 0.0), (x2, y1), (w, y1), (w, y2), (x2, y2), (x2, h), (x1, h), (x1, y2), (0.0, y2), (0.0, y1), (x1, y1)])
    if gl == "mathminus":
        t = _clamp(_adj(av, "adj", 23520.0) / 100000.0, 0.05, 0.5) * h
        y1, y2 = (h - t) * 0.5, (h + t) * 0.5
        return _poly([(w * 0.1, y1), (w * 0.9, y1), (w * 0.9, y2), (w * 0.1, y2)])
    if gl == "heart":
        return [
            ("M", w * 0.5, h * 0.28),
            ("C", w * 0.5, h * 0.08, w * 0.25, 0.0, w * 0.12, h * 0.12),
            ("C", 0.0, h * 0.25, 0.0, h * 0.48, w * 0.18, h * 0.65),
            ("C", w * 0.32, h * 0.78, w * 0.46, h * 0.90, w * 0.5, h),
            ("C", w * 0.54, h * 0.90, w * 0.68, h * 0.78, w * 0.82, h * 0.65),
            ("C", w, h * 0.48, w, h * 0.25, w * 0.88, h * 0.12),
            ("C", w * 0.75, 0.0, w * 0.5, h * 0.08, w * 0.5, h * 0.28),
            ("Z",),
        ]
    if gl == "lightningbolt":
        return _poly([
            (w * 0.39, 0.0), (w * 0.78, 0.0), (w * 0.55, h * 0.38), (w * 0.78, h * 0.38),
            (w * 0.48, h * 0.68), (w * 0.72, h * 0.68), (w * 0.18, h), (w * 0.38, h * 0.68),
            (w * 0.18, h * 0.68), (w * 0.42, h * 0.38), (w * 0.22, h * 0.38),
        ])
    if gl in ("cloud", "cloudcallout"):
        return [
            ("M", w * 0.25, h * 0.85),
            ("C", w * 0.10, h * 0.85, w * 0.02, h * 0.72, w * 0.05, h * 0.58),
            ("C", w * 0.02, h * 0.42, w * 0.12, h * 0.28, w * 0.26, h * 0.30),
            ("C", w * 0.30, h * 0.12, w * 0.52, h * 0.05, w * 0.65, h * 0.18),
            ("C", w * 0.78, h * 0.12, w * 0.94, h * 0.25, w * 0.92, h * 0.44),
            ("C", w * 0.99, h * 0.55, w * 0.94, h * 0.82, w * 0.76, h * 0.85),
            ("Z",),
        ]
    if gl == "moon":
        a = _clamp(_adj(av, "adj", 50000.0) / 100000.0, 0.15, 0.85)
        outer = _arc_points(w * 0.5, h * 0.5, w * 0.5, h * 0.5, -90.0, -180.0, 28)
        inner = _arc_points(w * (0.5 + a * 0.55), h * 0.5, w * (0.5 - a * 0.18), h * 0.5, 90.0, 180.0, 28)
        return _poly(outer + inner)
    if gl == "sun":
        return _star(8, w, h, 0.62)
    if gl == "donut":
        t = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.05, 0.45)
        outer = _ellipse_cmds(w * 0.5, h * 0.5, w * 0.5, h * 0.5)
        rx2, ry2 = max(1.0, w * (0.5 - t)), max(1.0, h * (0.5 - t))
        cx, cy = w * 0.5, h * 0.5
        kx, ky = rx2 * 0.5522847498, ry2 * 0.5522847498
        inner = [
            ("M", cx + rx2, cy),
            ("C", cx + rx2, cy - ky, cx + kx, cy - ry2, cx, cy - ry2),
            ("C", cx - kx, cy - ry2, cx - rx2, cy - ky, cx - rx2, cy),
            ("C", cx - rx2, cy + ky, cx - kx, cy + ry2, cx, cy + ry2),
            ("C", cx + kx, cy + ry2, cx + rx2, cy + ky, cx + rx2, cy),
            ("Z",),
        ]
        return outer + inner
    if gl in ("can", "flowchartmagneticdisk"):
        ry = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.05, 0.35) * min(h, w * 0.5)
        top = _arc_points(w * 0.5, ry, w * 0.5, ry, 180.0, 180.0, 24)
        bot = _arc_points(w * 0.5, h - ry, w * 0.5, ry, 0.0, 180.0, 24)
        top_front = _arc_points(w * 0.5, ry, w * 0.5, ry, 0.0, 180.0, 24)
        cmds = _poly(top + bot)
        cmds.append(("M", top_front[0][0], top_front[0][1]))
        for px, py in top_front[1:]:
            cmds.append(("L", px, py))
        return cmds
    if gl == "cube":
        d = _clamp(_adj(av, "adj", 25000.0) / 100000.0, 0.05, 0.45) * ss
        return _poly([(0.0, d), (d, 0.0), (w, 0.0), (w, h - d), (w - d, h), (0.0, h)]) + [
            ("M", 0.0, d), ("L", w - d, d), ("L", w - d, h),
            ("M", w - d, d), ("L", w, 0.0),
        ]
    if gl == "foldedcorner":
        d = _clamp(_adj(av, "adj", 16667.0) / 100000.0, 0.05, 0.45) * ss
        return _poly([(0.0, 0.0), (w, 0.0), (w, h - d), (w - d, h), (0.0, h)]) + [
            ("M", w - d, h), ("L", w - d, h - d), ("L", w, h - d),
        ]
    if gl == "flowchartterminator":
        r = min(w * 0.5, h * 0.5)
        return _round_rect(w, h, r, r, r, r)
    if gl in ("flowchartdocument", "flowchartmultidocument"):
        return [
            ("M", 0.0, 0.0), ("L", w, 0.0), ("L", w, h * 0.82),
            ("C", w * 0.75, h * 0.68, w * 0.5, h * 1.04, w * 0.25, h * 0.96),
            ("C", w * 0.12, h * 0.92, 0.0, h * 0.88, 0.0, h * 0.86),
            ("Z",),
        ]
    if gl == "flowchartpredefinedprocess":
        dx = w * 0.12
        return _poly([(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]) + [
            ("M", dx, 0.0), ("L", dx, h), ("M", w - dx, 0.0), ("L", w - dx, h),
        ]
    if gl == "flowchartmanualinput":
        return _poly([(0.0, h * 0.2), (w, 0.0), (w, h), (0.0, h)])
    if gl == "flowchartdelay":
        r = min(w * 0.5, h * 0.5)
        return _round_rect(w, h, 0.0, r, r, 0.0)
    if gl == "flowchartoffpageconnector":
        return _poly([(0.0, 0.0), (w, 0.0), (w, h * 0.75), (w * 0.5, h), (0.0, h * 0.75)])
    if gl in ("wedgerectcallout", "wedgeroundrectcallout"):
        tx = w * (0.5 + _adj(av, "adj1", -20833.0) / 100000.0)
        ty = h * (0.5 + _adj(av, "adj2", 62500.0) / 100000.0)
        pts = [(0.0, 0.0), (w * 0.5, 0.0), (w, 0.0), (w, h * 0.5), (w, h), (w * 0.5, h), (0.0, h), (0.0, h * 0.5)]
        return _wedge_callout(pts, w, h, tx, ty)
    if gl == "wedgeellipsecallout":
        tx = w * (0.5 + _adj(av, "adj1", -20833.0) / 100000.0)
        ty = h * (0.5 + _adj(av, "adj2", 62500.0) / 100000.0)
        pts = _arc_points(w * 0.5, h * 0.5, w * 0.5, h * 0.5, 0.0, 360.0, 36)[:-1]
        return _wedge_callout(pts, w, h, tx, ty)
    if gl in ("line", "straightconnector1"):
        return [("M", 0.0, 0.0), ("L", w, h)]
    if gl == "lineinv":
        return [("M", 0.0, h), ("L", w, 0.0)]
    if gl == "bentconnector2":
        return [("M", 0.0, 0.0), ("L", w, 0.0), ("L", w, h)]
    if gl == "bentconnector3":
        a = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        return [("M", 0.0, 0.0), ("L", w * a, 0.0), ("L", w * a, h), ("L", w, h)]
    if gl == "curvedconnector3":
        a = _clamp(_adj(av, "adj1", 50000.0) / 100000.0, 0.0, 1.0)
        mx = w * a
        return [("M", 0.0, 0.0), ("C", mx, 0.0, mx, h, w, h)]
    return _poly([(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)])


def custom_path(cust_el, w, h, a_ns):
    def a(tag):
        return "{%s}%s" % (a_ns, tag)
    plst = cust_el.find(a("pathLst"))
    if plst is None:
        return []
    cmds = []
    for path_el in plst.findall(a("path")):
        pw = float(path_el.get("w") or 0)
        ph = float(path_el.get("h") or 0)
        sx = (w / pw) if pw > 0 else (1.0 / 12700.0)
        sy = (h / ph) if ph > 0 else (1.0 / 12700.0)
        cur_x, cur_y = 0.0, 0.0
        for el in path_el:
            tag = el.tag.split("}")[-1]
            if tag == "moveTo":
                pt = el.find(a("pt"))
                if pt is not None:
                    cur_x = float(pt.get("x") or 0) * sx
                    cur_y = float(pt.get("y") or 0) * sy
                    cmds.append(("M", cur_x, cur_y))
            elif tag == "lnTo":
                pt = el.find(a("pt"))
                if pt is not None:
                    cur_x = float(pt.get("x") or 0) * sx
                    cur_y = float(pt.get("y") or 0) * sy
                    cmds.append(("L", cur_x, cur_y))
            elif tag == "cubicBezTo":
                pts = el.findall(a("pt"))
                if len(pts) == 3:
                    x1, y1 = float(pts[0].get("x") or 0) * sx, float(pts[0].get("y") or 0) * sy
                    x2, y2 = float(pts[1].get("x") or 0) * sx, float(pts[1].get("y") or 0) * sy
                    cur_x, cur_y = float(pts[2].get("x") or 0) * sx, float(pts[2].get("y") or 0) * sy
                    cmds.append(("C", x1, y1, x2, y2, cur_x, cur_y))
            elif tag == "quadBezTo":
                pts = el.findall(a("pt"))
                if len(pts) == 2:
                    x1, y1 = float(pts[0].get("x") or 0) * sx, float(pts[0].get("y") or 0) * sy
                    cur_x, cur_y = float(pts[1].get("x") or 0) * sx, float(pts[1].get("y") or 0) * sy
                    cmds.append(("Q", x1, y1, cur_x, cur_y))
            elif tag == "arcTo":
                rx = float(el.get("wR") or 0) * sx
                ry = float(el.get("hR") or 0) * sy
                st = float(el.get("stAng") or 0) / 60000.0
                sw = float(el.get("swAng") or 0) / 60000.0
                st_rad = math.radians(st)
                cx = cur_x - rx * math.cos(st_rad)
                cy = cur_y - ry * math.sin(st_rad)
                pts = _arc_points(cx, cy, rx, ry, st, sw, 20)
                for px, py in pts[1:]:
                    cmds.append(("L", px, py))
                if pts:
                    cur_x, cur_y = pts[-1]
            elif tag == "close":
                cmds.append(("Z",))
    return cmds


def commands_to_svg_d(cmds):
    parts = []
    for c in cmds:
        op = c[0]
        if op in ("M", "L"):
            parts.append("%s%.2f %.2f" % (op, c[1], c[2]))
        elif op == "C":
            parts.append("C%.2f %.2f %.2f %.2f %.2f %.2f" % (c[1], c[2], c[3], c[4], c[5], c[6]))
        elif op == "Q":
            parts.append("Q%.2f %.2f %.2f %.2f" % (c[1], c[2], c[3], c[4]))
        elif op == "Z":
            parts.append("Z")
    return " ".join(parts)
