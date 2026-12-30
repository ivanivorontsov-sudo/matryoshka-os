import base64
from lxml import etree
from pptx.enum.shapes import MSO_SHAPE_TYPE

from . import ooxml, slidechart, slidegeom, wstyles

A = ooxml.A
P = ooxml.P
R = ooxml.R
DSP = "http://schemas.microsoft.com/office/drawing/2008/diagram"
DGM = "http://schemas.openxmlformats.org/drawingml/2006/diagram"


def _a(tag):
    return "{%s}%s" % (A, tag)


def _p(tag):
    return "{%s}%s" % (P, tag)


def _r(tag):
    return "{%s}%s" % (R, tag)


def _hex(val):
    if not val:
        return None
    s = str(val).strip().lstrip("#").upper()
    if len(s) == 6:
        try:
            int(s, 16)
            return s
        except ValueError:
            return None
    return None


def _apply_mods(hex_color, el):
    if not hex_color or el is None:
        return hex_color
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    lum_mod = el.find(_a("lumMod"))
    lum_off = el.find(_a("lumOff"))
    tint = el.find(_a("tint"))
    shade = el.find(_a("shade"))
    if tint is not None and tint.get("val"):
        t = int(tint.get("val")) / 100000.0
        r = int(round(r * t + 255 * (1.0 - t)))
        g = int(round(g * t + 255 * (1.0 - t)))
        b = int(round(b * t + 255 * (1.0 - t)))
    if shade is not None and shade.get("val"):
        s = int(shade.get("val")) / 100000.0
        r = int(round(r * s))
        g = int(round(g * s))
        b = int(round(b * s))
    if lum_mod is not None and lum_mod.get("val"):
        m = int(lum_mod.get("val")) / 100000.0
        r = int(round(r * m))
        g = int(round(g * m))
        b = int(round(b * m))
    if lum_off is not None and lum_off.get("val"):
        o = int(lum_off.get("val")) / 100000.0 * 255.0
        r = int(round(r + o))
        g = int(round(g + o))
        b = int(round(b + o))
    r = max(0, min(255, r))
    g = max(0, min(255, g))
    b = max(0, min(255, b))
    return "%02X%02X%02X" % (r, g, b)


def _alpha_of(el):
    if el is None:
        return 1.0
    al = el.find(_a("alpha"))
    if al is not None and al.get("val"):
        try:
            return max(0.0, min(1.0, int(al.get("val")) / 100000.0))
        except ValueError:
            return 1.0
    return 1.0


def _theme_colors(deck):
    from .deck import THEMES
    t = deck.theme
    base = dict(t) if isinstance(t, dict) else dict(THEMES.get(t or "", THEMES["матрёшка"]))
    out = {
        "dk1": base.get("dk1", "2A0F14"),
        "lt1": base.get("lt1", "FFF8EE"),
        "dk2": base.get("dk2", "4A1520"),
        "lt2": base.get("lt2", "F3E6D4"),
        "accent1": base.get("accent1", "E8384F"),
        "accent2": base.get("accent2", "FFC94A"),
        "accent3": base.get("accent3", "8C3A4A"),
        "accent4": "4A7C59",
        "accent5": "2B5B84",
        "accent6": "9C5221",
        "tx1": base.get("dk1", "2A0F14"),
        "tx2": base.get("dk2", "4A1520"),
        "bg1": base.get("lt1", "FFF8EE"),
        "bg2": base.get("lt2", "F3E6D4"),
    }
    try:
        master = deck.prs.slide_masters[0]
        for rel in master.part.rels.values():
            if "theme" in str(rel.reltype):
                root = rel.target_part._element if hasattr(rel.target_part, "_element") else etree.fromstring(rel.target_part.blob)
                scheme = root.find(".//" + _a("clrScheme"))
                if scheme is not None:
                    for child in scheme:
                        tag = child.tag.split("}")[-1]
                        srgb = child.find(_a("srgbClr"))
                        sys_c = child.find(_a("sysClr"))
                        val = None
                        if srgb is not None:
                            val = _hex(srgb.get("val"))
                        elif sys_c is not None:
                            val = _hex(sys_c.get("lastClr"))
                        if val:
                            out[tag] = val
                    out["tx1"] = out.get("dk1", out["tx1"])
                    out["tx2"] = out.get("dk2", out["tx2"])
                    out["bg1"] = out.get("lt1", out["bg1"])
                    out["bg2"] = out.get("lt2", out["bg2"])
                break
    except Exception:
        pass
    return out


def _resolve_color_with_alpha(parent, theme):
    if parent is None:
        return None, 1.0
    srgb = parent.find(_a("srgbClr"))
    if srgb is not None:
        return _apply_mods(_hex(srgb.get("val")), srgb), _alpha_of(srgb)
    sch = parent.find(_a("schemeClr"))
    if sch is not None:
        return _apply_mods(theme.get(sch.get("val")), sch), _alpha_of(sch)
    prst = parent.find(_a("prstClr"))
    if prst is not None:
        presets = {
            "black": "000000", "white": "FFFFFF", "red": "FF0000",
            "green": "008000", "blue": "0000FF", "yellow": "FFFF00",
            "gray": "808080", "ltGray": "D3D3D3", "dkGray": "404040",
        }
        return _apply_mods(presets.get(prst.get("val")), prst), _alpha_of(prst)
    return None, 1.0


def _resolve_color_el(parent, theme):
    c, _a_val = _resolve_color_with_alpha(parent, theme)
    return c


def _is_dark(hex_color):
    c = _hex(hex_color)
    if not c:
        return False
    r = int(c[0:2], 16)
    g = int(c[2:4], 16)
    b = int(c[4:6], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) < 135


def _extract_bg(slide, theme, include_blobs=False, include_data_uri=False):
    sources = [(slide._element, slide.part, True)]
    try:
        sources.append((slide.slide_layout._element, slide.slide_layout.part, False))
    except Exception:
        pass
    try:
        sources.append((slide.slide_master._element, slide.slide_master.part, False))
    except Exception:
        pass
    for el, part, is_slide in sources:
        csld = el.find(_p("cSld"))
        if csld is None:
            continue
        bg = csld.find(_p("bg"))
        if bg is None:
            continue
        bgpr = bg.find(_p("bgPr"))
        if bgpr is not None:
            sf = bgpr.find(_a("solidFill"))
            if sf is not None:
                c = _resolve_color_el(sf, theme)
                if c:
                    return {"type": "solid", "color": c, "explicit": is_slide}
            gf = bgpr.find(_a("gradFill"))
            if gf is not None:
                stops = []
                gsl = gf.find(_a("gsLst"))
                if gsl is not None:
                    for gs in gsl.findall(_a("gs")):
                        c = _resolve_color_el(gs, theme)
                        if c:
                            stops.append((int(gs.get("pos") or 0) / 1000.0, c))
                if stops:
                    lin = gf.find(_a("lin"))
                    angle = (int(lin.get("ang")) / 60000.0) if (lin is not None and lin.get("ang")) else 90.0
                    return {"type": "gradient", "color": stops[0][1], "stops": stops, "angle": angle, "explicit": is_slide}
            bf = bgpr.find(_a("blipFill"))
            if bf is not None:
                blip = bf.find(_a("blip"))
                if blip is not None:
                    rid = blip.get(_r("embed"))
                    if rid and rid in part.rels:
                        img_part = part.rels[rid].target_part
                        blob = img_part.blob
                        ct = getattr(img_part, "content_type", "image/png") or "image/png"
                        out = {"type": "image", "color": theme["lt1"], "explicit": is_slide}
                        if include_blobs:
                            out["blob"] = blob
                        if include_data_uri:
                            out["data_uri"] = "data:%s;base64,%s" % (ct, base64.b64encode(blob).decode("ascii"))
                        return out
        bgref = bg.find(_p("bgRef"))
        if bgref is not None:
            c = _resolve_color_el(bgref, theme)
            if c:
                return {"type": "solid", "color": c, "explicit": is_slide}
    return {"type": "solid", "color": theme["lt1"], "explicit": False}


def _placeholder_kind_el(el):
    nv = el.find(_p("nvSpPr"))
    if nv is not None:
        nvpr = nv.find(_p("nvPr"))
        if nvpr is not None:
            ph = nvpr.find(_p("ph"))
            if ph is not None:
                t = (ph.get("type") or "body").lower()
                if "sub" in t:
                    return "subtitle"
                if "title" in t:
                    return "title"
                return "body"
    return "shape"


def _xfrm_of(sppr):
    if sppr is None:
        return None
    xf = sppr.find(_a("xfrm"))
    if xf is None:
        return None
    off = xf.find(_a("off"))
    ext = xf.find(_a("ext"))
    if off is None or ext is None:
        return None
    x = float(off.get("x") or 0)
    y = float(off.get("y") or 0)
    w = float(ext.get("cx") or 0)
    h = float(ext.get("cy") or 0)
    rot = float(xf.get("rot") or 0) / 60000.0
    flip_h = xf.get("flipH") in ("1", "true")
    flip_v = xf.get("flipV") in ("1", "true")
    return x, y, w, h, rot, flip_h, flip_v


def _map_rect(x, y, w, h, xform):
    if xform is None:
        return x, y, w, h
    ox, oy, sx, sy = xform
    return ox + x * sx, oy + y * sy, w * sx, h * sy


def _arrow_info(el):
    if el is None:
        return None
    t = el.get("type")
    if not t or t == "none":
        return None
    return {"type": t, "w": el.get("w") or "med", "len": el.get("len") or "med"}


def _sp_style_geom(el, theme, w_pt, h_pt):
    sppr = el.find(_p("spPr"))
    if sppr is None:
        sppr = el.find("{%s}spPr" % DSP)
    if sppr is None:
        sppr = el.find(_a("spPr"))
    fill = None
    fill_alpha = 1.0
    fill_grad = None
    fill_angle = 90.0
    line = None
    geom = "rect"
    av = {}
    cust_el = None
    if sppr is not None:
        prst = sppr.find(_a("prstGeom"))
        if prst is not None and prst.get("prst"):
            geom = prst.get("prst")
            avlst = prst.find(_a("avLst"))
            if avlst is not None:
                for gd in avlst.findall(_a("gd")):
                    name = gd.get("name")
                    fmla = gd.get("fmla") or ""
                    if name and fmla.startswith("val "):
                        try:
                            av[name] = float(fmla[4:].strip())
                        except ValueError:
                            pass
        cust_el = sppr.find(_a("custGeom"))
        if sppr.find(_a("noFill")) is None:
            sf = sppr.find(_a("solidFill"))
            if sf is not None:
                fill, fill_alpha = _resolve_color_with_alpha(sf, theme)
            else:
                gf = sppr.find(_a("gradFill"))
                if gf is not None:
                    stops = []
                    gsl = gf.find(_a("gsLst"))
                    if gsl is not None:
                        for gs in gsl.findall(_a("gs")):
                            c, al = _resolve_color_with_alpha(gs, theme)
                            if c:
                                stops.append((int(gs.get("pos") or 0) / 1000.0, c, al))
                    if stops:
                        fill = stops[0][1]
                        fill_alpha = stops[0][2]
                        fill_grad = stops
                        lin = gf.find(_a("lin"))
                        if lin is not None and lin.get("ang"):
                            fill_angle = int(lin.get("ang")) / 60000.0
        ln = sppr.find(_a("ln"))
        if ln is not None and ln.find(_a("noFill")) is None:
            lsf = ln.find(_a("solidFill"))
            lc, la = _resolve_color_with_alpha(lsf, theme) if lsf is not None else (None, 1.0)
            if lc:
                w_emu = int(ln.get("w") or 12700)
                dash_el = ln.find(_a("prstDash"))
                line = {
                    "color": lc,
                    "alpha": la,
                    "width_pt": max(0.5, w_emu / 12700.0),
                    "dash": dash_el.get("val") if dash_el is not None else "solid",
                    "head": _arrow_info(ln.find(_a("headEnd"))),
                    "tail": _arrow_info(ln.find(_a("tailEnd"))),
                }
    if fill is None and sppr is not None and sppr.find(_a("noFill")) is None:
        style = el.find(_p("style"))
        if style is None:
            style = el.find("{%s}style" % DSP)
        if style is not None:
            fref = style.find(_a("fillRef"))
            if fref is not None and fref.get("idx") not in (None, "0"):
                fill, fill_alpha = _resolve_color_with_alpha(fref, theme)
    if line is None and sppr is not None:
        ln = sppr.find(_a("ln"))
        if ln is None or ln.find(_a("noFill")) is None:
            style = el.find(_p("style"))
            if style is None:
                style = el.find("{%s}style" % DSP)
            if style is not None:
                lref = style.find(_a("lnRef"))
                if lref is not None and lref.get("idx") not in (None, "0"):
                    lc, la = _resolve_color_with_alpha(lref, theme)
                    if lc:
                        line = {
                            "color": lc, "alpha": la, "width_pt": 1.0, "dash": "solid",
                            "head": _arrow_info(ln.find(_a("headEnd"))) if ln is not None else None,
                            "tail": _arrow_info(ln.find(_a("tailEnd"))) if ln is not None else None,
                        }
    if cust_el is not None:
        cmds = slidegeom.custom_path(cust_el, max(1.0, w_pt), max(1.0, h_pt), A)
    else:
        cmds = slidegeom.preset_path(geom, max(1.0, w_pt), max(1.0, h_pt), av)
    return geom, fill, fill_alpha, fill_grad, fill_angle, line, cmds


def _align_str(val):
    if not val:
        return "left"
    s = str(val).lower()
    if "ctr" in s or "center" in s:
        return "center"
    if s == "r" or "right" in s:
        return "right"
    if "just" in s or "dist" in s:
        return "justify"
    return "left"


def _extract_txbody(txbody, kind, theme, surface_bg):
    bodypr = txbody.find(_a("bodyPr"))
    v_align = "top"
    wrap = True
    font_scale = 1.0
    pad = {"l": 7.2, "r": 7.2, "t": 3.6, "b": 3.6}
    if bodypr is not None:
        anc = bodypr.get("anchor")
        if anc == "ctr":
            v_align = "middle"
        elif anc == "b":
            v_align = "bottom"
        if bodypr.get("wrap") == "none":
            wrap = False
        naf = bodypr.find(_a("normAutofit"))
        if naf is not None and naf.get("fontScale"):
            try:
                font_scale = max(0.3, min(1.0, int(naf.get("fontScale")) / 100000.0))
            except ValueError:
                pass
        for k, attr in (("l", "lIns"), ("r", "rIns"), ("t", "tIns"), ("b", "bIns")):
            if bodypr.get(attr) is not None:
                try:
                    pad[k] = max(0.0, int(bodypr.get(attr)) / 12700.0)
                except ValueError:
                    pass
    default_pt = 36.0 if kind == "title" else (22.0 if kind == "subtitle" else (18.0 if kind == "body" else 16.0))
    dark_surface = _is_dark(surface_bg)
    default_color = "FFFFFF" if dark_surface else (theme["accent1"] if kind == "title" else theme["dk1"])
    paragraphs = []
    full_lines = []
    for pel in txbody.findall(_a("p")):
        ppr = pel.find(_a("pPr"))
        align = _align_str(ppr.get("algn")) if (ppr is not None and ppr.get("algn")) else "left"
        level = int(ppr.get("lvl") or 0) if ppr is not None else 0
        plain = "".join(t.text or "" for t in pel.iter(_a("t")))
        bullet = False
        if ppr is not None:
            if ppr.find(_a("buNone")) is not None:
                bullet = False
            elif ppr.find(_a("buChar")) is not None or ppr.find(_a("buAutoNum")) is not None:
                bullet = True
            elif kind == "body" and plain.strip():
                bullet = True
        elif kind == "body" and plain.strip():
            bullet = True
        def_rpr = ppr.find(_a("defRPr")) if ppr is not None else None
        runs = []
        for r_el in pel:
            if r_el.tag == _a("br"):
                runs.append({"text": "\n", "font": "Liberation Sans", "size": default_pt * font_scale, "bold": False, "italic": False, "underline": False, "color": default_color})
                continue
            if r_el.tag not in (_a("r"), _a("fld")):
                continue
            t_el = r_el.find(_a("t"))
            txt = t_el.text if (t_el is not None and t_el.text) else ""
            if not txt:
                continue
            rpr = r_el.find(_a("rPr"))
            size = default_pt
            bold = kind == "title"
            italic = False
            underline = False
            font_name = "Liberation Sans"
            color = default_color
            for src in (def_rpr, rpr):
                if src is None:
                    continue
                if src.get("sz"):
                    try:
                        size = int(src.get("sz")) / 100.0
                    except ValueError:
                        pass
                if src.get("b") is not None:
                    bold = src.get("b") not in ("0", "false")
                if src.get("i") is not None:
                    italic = src.get("i") not in ("0", "false")
                if src.get("u") is not None:
                    underline = src.get("u") not in ("none", "0", "false")
                lat = src.find(_a("latin"))
                if lat is not None and lat.get("typeface") and not lat.get("typeface").startswith("+"):
                    font_name = wstyles.real_family(lat.get("typeface"))
                sf = src.find(_a("solidFill"))
                if sf is not None:
                    c = _resolve_color_el(sf, theme)
                    if c:
                        color = c
            runs.append({
                "text": txt,
                "font": font_name,
                "size": round(size * font_scale, 2),
                "bold": bold,
                "italic": italic,
                "underline": underline,
                "color": color,
            })
        p_txt = "".join(r["text"] for r in runs)
        full_lines.append(p_txt)
        paragraphs.append({"align": align, "level": level, "bullet": bullet, "runs": runs, "text": p_txt})
    return {"v_align": v_align, "wrap": wrap, "pad": pad, "paragraphs": paragraphs}, "\n".join(full_lines)


def _extract_table_el(tbl_el, theme):
    grid_el = tbl_el.find(_a("tblGrid"))
    cols = [max(1, int(c.get("w") or 1)) for c in (grid_el.findall(_a("gridCol")) if grid_el is not None else [])]
    tr_els = tbl_el.findall(_a("tr"))
    rows_h = [max(1, int(r.get("h") or 1)) for r in tr_els]
    tot_c = float(sum(cols) or 1)
    tot_r = float(sum(rows_h) or 1)
    grid = []
    for ri, tr in enumerate(tr_els):
        line = []
        for ci, tc in enumerate(tr.findall(_a("tc"))):
            tcpr = tc.find(_a("tcPr"))
            fill = None
            if tcpr is not None:
                sf = tcpr.find(_a("solidFill"))
                if sf is not None:
                    fill = _resolve_color_el(sf, theme)
            if fill is None:
                fill = theme["accent1"] if ri == 0 else ("F4ECE8" if ri % 2 == 0 else "FFFFFF")
            color = "FFFFFF" if _is_dark(fill) else theme["dk1"]
            bold = ri == 0
            align = "left"
            txb = tc.find(_a("txBody"))
            text = ""
            if txb is not None:
                p0 = txb.find(_a("p"))
                if p0 is not None:
                    ppr = p0.find(_a("pPr"))
                    if ppr is not None and ppr.get("algn"):
                        align = _align_str(ppr.get("algn"))
                    r0 = p0.find(_a("r"))
                    if r0 is not None:
                        rpr = r0.find(_a("rPr"))
                        if rpr is not None:
                            sf = rpr.find(_a("solidFill"))
                            if sf is not None:
                                rc = _resolve_color_el(sf, theme)
                                if rc:
                                    color = rc
                            if rpr.get("b") is not None:
                                bold = rpr.get("b") not in ("0", "false")
                text = "\n".join("".join(t.text or "" for t in p.iter(_a("t"))) for p in txb.findall(_a("p")))
            line.append({"text": text, "fill": fill, "color": color, "bold": bold, "align": align})
        grid.append(line)
    return {
        "col_ratios": [c / tot_c for c in cols] if cols else [1.0 / max(1, len(grid[0]))] * len(grid[0]) if grid else [],
        "row_ratios": [h / tot_r for h in rows_h],
        "rows": grid,
    }


def _placeholder_xfrm(child, slide):
    if slide is None:
        return None
    try:
        for sh in slide.shapes:
            if sh._element is child:
                if sh.left is not None and sh.top is not None and sh.width is not None and sh.height is not None:
                    return (float(sh.left), float(sh.top), float(sh.width), float(sh.height), 0.0, False, False)
                break
    except Exception:
        pass
    return None

def _collect_tree(tree_el, part, sw, sh, theme, slide_bg_color, include_blobs, include_data_uri, out, xform=None, slide=None):
    for child in tree_el:
        tag = child.tag.split("}")[-1]
        if tag == "grpSp":
            grp_sppr = child.find(_p("grpSpPr"))
            if grp_sppr is None:
                grp_sppr = child.find("{%s}grpSpPr" % DSP)
            sub_xform = xform
            if grp_sppr is not None:
                xf = grp_sppr.find(_a("xfrm"))
                if xf is not None:
                    off = xf.find(_a("off"))
                    ext = xf.find(_a("ext"))
                    choff = xf.find(_a("chOff"))
                    chext = xf.find(_a("chExt"))
                    if None not in (off, ext, choff, chext):
                        gx, gy = float(off.get("x") or 0), float(off.get("y") or 0)
                        gw, gh = float(ext.get("cx") or 1), float(ext.get("cy") or 1)
                        cx, cy = float(choff.get("x") or 0), float(choff.get("y") or 0)
                        cw, ch = float(chext.get("cx") or 1) or 1.0, float(chext.get("cy") or 1) or 1.0
                        gx, gy, gw, gh = _map_rect(gx, gy, gw, gh, xform)
                        sx, sy = gw / cw, gh / ch
                        sub_xform = (gx - cx * sx, gy - cy * sy, sx, sy)
            _collect_tree(child, part, sw, sh, theme, slide_bg_color, include_blobs, include_data_uri, out, sub_xform)
            continue
        if tag == "pic":
            sppr = child.find(_p("spPr"))
            xf = _xfrm_of(sppr)
            if xf is None:
                xf = _placeholder_xfrm(child, slide)
            if xf is None:
                continue
            x, y, w, h, rot, fh, fv = xf
            x, y, w, h = _map_rect(x, y, w, h, xform)
            blip = child.find(".//" + _a("blip"))
            rid = blip.get(_r("embed")) if blip is not None else None
            item = {
                "kind": "picture", "x": x, "y": y, "w": w, "h": h,
                "xp": x / sw * 100.0, "yp": y / sh * 100.0, "wp": w / sw * 100.0, "hp": h / sh * 100.0,
                "rotation": rot, "flip_h": fh, "flip_v": fv, "text": "",
            }
            if rid and rid in part.rels:
                img_part = part.rels[rid].target_part
                blob = img_part.blob
                ct = getattr(img_part, "content_type", "image/png") or "image/png"
                if include_blobs:
                    item["blob"] = blob
                if include_data_uri:
                    item["data_uri"] = "data:%s;base64,%s" % (ct, base64.b64encode(blob).decode("ascii"))
            out.append(item)
            continue
        if tag == "graphicFrame":
            xf_el = child.find(_p("xfrm"))
            if xf_el is None:
                xf_el = child.find(_a("xfrm"))
            if xf_el is None:
                continue
            off = xf_el.find(_a("off"))
            ext = xf_el.find(_a("ext"))
            if off is None or ext is None:
                continue
            x, y = float(off.get("x") or 0), float(off.get("y") or 0)
            w, h = float(ext.get("cx") or 0), float(ext.get("cy") or 0)
            x, y, w, h = _map_rect(x, y, w, h, xform)
            base_item = {
                "x": x, "y": y, "w": w, "h": h,
                "xp": x / sw * 100.0, "yp": y / sh * 100.0, "wp": w / sw * 100.0, "hp": h / sh * 100.0,
                "rotation": 0.0, "flip_h": False, "flip_v": False, "text": "",
            }
            tbl_el = child.find(".//" + _a("tbl"))
            if tbl_el is not None:
                base_item["kind"] = "table"
                base_item["table"] = _extract_table_el(tbl_el, theme)
                out.append(base_item)
                continue
            ch_el = child.find(".//{%s}chart" % slidechart.C)
            if ch_el is not None:
                rid = ch_el.get(_r("id"))
                chart_data = None
                if rid and rid in part.rels:
                    try:
                        chart_data = slidechart.extract_chart(part.rels[rid].target_part.blob, theme, _resolve_color_el)
                    except Exception:
                        chart_data = None
                base_item["kind"] = "chart"
                base_item["chart"] = chart_data
                out.append(base_item)
                continue
            dgm_el = child.find(".//{%s}relIds" % DGM)
            if dgm_el is not None:
                for rel in part.rels.values():
                    if "diagramDrawing" in str(rel.reltype):
                        try:
                            droot = etree.fromstring(rel.target_part.blob)
                            stree = droot.find("{%s}spTree" % DSP)
                            if stree is not None:
                                _collect_tree(stree, rel.target_part, sw, sh, theme, slide_bg_color, include_blobs, include_data_uri, out, (x, y, 1.0, 1.0))
                        except Exception:
                            pass
                        break
                continue
            continue
        if tag in ("sp", "cxnSp"):
            sppr = child.find(_p("spPr"))
            if sppr is None:
                sppr = child.find("{%s}spPr" % DSP)
            xf = _xfrm_of(sppr)
            if xf is None:
                xf = _placeholder_xfrm(child, slide)
            if xf is None:
                continue
            x, y, w, h, rot, fh, fv = xf
            x, y, w, h = _map_rect(x, y, w, h, xform)
            w_pt = max(1.0, w / 12700.0)
            h_pt = max(1.0, h / 12700.0)
            pkind = _placeholder_kind_el(child)
            geom, fill, fill_alpha, fill_grad, fill_angle, line, cmds = _sp_style_geom(child, theme, w_pt, h_pt)
            is_line = tag == "cxnSp" or "line" in geom.lower() or "connector" in geom.lower()
            item = {
                "kind": "line" if is_line else ("shape" if (fill or line or geom.lower() != "rect") else "textbox"),
                "pkind": pkind,
                "x": x, "y": y, "w": w, "h": h,
                "w_pt": round(w_pt, 2), "h_pt": round(h_pt, 2),
                "xp": x / sw * 100.0, "yp": y / sh * 100.0, "wp": w / sw * 100.0, "hp": h / sh * 100.0,
                "rotation": rot, "flip_h": fh, "flip_v": fv,
                "geom": geom,
                "fill": fill,
                "fill_alpha": round(fill_alpha, 3),
                "fill_angle": round(fill_angle, 1),
                "line": line,
                "svg_d": slidegeom.commands_to_svg_d(cmds),
                "text": "",
            }
            if include_blobs:
                item["path_cmds"] = cmds
            if fill_grad:
                item["fill_grad"] = fill_grad
            txb = child.find(_p("txBody"))
            if txb is None:
                txb = child.find("{%s}txBody" % DSP)
            if txb is not None:
                tf_data, plain = _extract_txbody(txb, pkind, theme, fill or slide_bg_color)
                item["text_frame"] = tf_data
                item["text"] = plain
            out.append(item)


def extract_slide(deck, index, include_blobs=False, include_data_uri=False):
    prs = deck.prs
    sw = float(prs.slide_width or 12192000)
    sh = float(prs.slide_height or 6858000)
    theme = _theme_colors(deck)
    slide = deck._slide(index)
    bg = _extract_bg(slide, theme, include_blobs=include_blobs, include_data_uri=include_data_uri)
    shapes = []
    csld = slide._element.find(_p("cSld"))
    stree = csld.find(_p("spTree")) if csld is not None else None
    if stree is not None:
        _collect_tree(stree, slide.part, sw, sh, theme, bg.get("color") or theme["lt1"], include_blobs, include_data_uri, shapes, slide=slide)
    return {
        "index": index,
        "width": sw,
        "height": sh,
        "width_pt": round(sw / 12700.0, 2),
        "height_pt": round(sh / 12700.0, 2),
        "theme": theme,
        "bg": bg,
        "shapes": shapes,
    }
