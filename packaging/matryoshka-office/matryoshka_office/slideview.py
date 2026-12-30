import base64
from pptx.enum.shapes import MSO_SHAPE_TYPE

from . import ooxml, wstyles

A = ooxml.A
P = ooxml.P
R = ooxml.R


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
                root = rel.target_part._element if hasattr(rel.target_part, "_element") else None
                if root is None:
                    from lxml import etree
                    root = etree.fromstring(rel.target_part.blob)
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


def _resolve_color_el(parent, theme):
    if parent is None:
        return None
    srgb = parent.find(_a("srgbClr"))
    if srgb is not None:
        return _apply_mods(_hex(srgb.get("val")), srgb)
    sch = parent.find(_a("schemeClr"))
    if sch is not None:
        key = sch.get("val")
        base = theme.get(key)
        return _apply_mods(base, sch)
    prst = parent.find(_a("prstClr"))
    if prst is not None:
        presets = {
            "black": "000000", "white": "FFFFFF", "red": "FF0000",
            "green": "008000", "blue": "0000FF", "yellow": "FFFF00",
            "gray": "808080", "ltGray": "D3D3D3", "dkGray": "404040",
        }
        return _apply_mods(presets.get(prst.get("val")), prst)
    return None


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


def _placeholder_kind(shape):
    try:
        if shape.is_placeholder:
            t = str(shape.placeholder_format.type)
            if "SUBTITLE" in t:
                return "subtitle"
            if "TITLE" in t:
                return "title"
            return "body"
    except Exception:
        return "shape"
    return "shape"


def _shape_fill_line(shape, theme):
    el = shape._element
    sppr = el.find(_p("spPr"))
    if sppr is None:
        sppr = el.find(_a("spPr"))
    fill = None
    fill_grad = None
    line = None
    geom = "rect"
    if sppr is not None:
        prst = sppr.find(_a("prstGeom"))
        if prst is not None and prst.get("prst"):
            geom = prst.get("prst")
        if sppr.find(_a("noFill")) is None:
            sf = sppr.find(_a("solidFill"))
            if sf is not None:
                fill = _resolve_color_el(sf, theme)
            else:
                gf = sppr.find(_a("gradFill"))
                if gf is not None:
                    stops = []
                    gsl = gf.find(_a("gsLst"))
                    if gsl is not None:
                        for gs in gsl.findall(_a("gs")):
                            c = _resolve_color_el(gs, theme)
                            if c:
                                stops.append((int(gs.get("pos") or 0) / 1000.0, c))
                    if stops:
                        fill = stops[0][1]
                        fill_grad = stops
        ln = sppr.find(_a("ln"))
        if ln is not None and ln.find(_a("noFill")) is None:
            lsf = ln.find(_a("solidFill"))
            lc = _resolve_color_el(lsf, theme) if lsf is not None else None
            if lc:
                w_emu = int(ln.get("w") or 12700)
                dash_el = ln.find(_a("prstDash"))
                line = {
                    "color": lc,
                    "width_pt": max(0.5, w_emu / 12700.0),
                    "dash": dash_el.get("val") if dash_el is not None else "solid",
                }
    if fill is None and sppr is not None and sppr.find(_a("noFill")) is None:
        style = el.find(_p("style"))
        if style is not None:
            fref = style.find(_a("fillRef"))
            if fref is not None and fref.get("idx") not in (None, "0"):
                fill = _resolve_color_el(fref, theme)
    if line is None and sppr is not None:
        ln = sppr.find(_a("ln"))
        if ln is None or ln.find(_a("noFill")) is None:
            style = el.find(_p("style"))
            if style is not None:
                lref = style.find(_a("lnRef"))
                if lref is not None and lref.get("idx") not in (None, "0"):
                    lc = _resolve_color_el(lref, theme)
                    if lc:
                        line = {"color": lc, "width_pt": 1.0, "dash": "solid"}
    return geom, fill, fill_grad, line


def _align_str(val):
    if not val:
        return "left"
    s = str(val).lower()
    if "ctr" in s or "center" in s:
        return "center"
    if "r" == s or "right" in s:
        return "right"
    if "just" in s or "dist" in s:
        return "justify"
    return "left"


def _extract_text(shape, kind, theme, surface_bg):
    tf = shape.text_frame
    txbody = tf._txBody
    bodypr = txbody.find(_a("bodyPr")) if txbody is not None else None
    v_align = "top"
    pad = {"l": 7.2, "r": 7.2, "t": 3.6, "b": 3.6}
    if bodypr is not None:
        anc = bodypr.get("anchor")
        if anc == "ctr":
            v_align = "middle"
        elif anc == "b":
            v_align = "bottom"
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
    for para in tf.paragraphs:
        pel = para._p
        ppr = pel.find(_a("pPr"))
        align = "left"
        if ppr is not None and ppr.get("algn"):
            align = _align_str(ppr.get("algn"))
        elif para.alignment is not None:
            align = _align_str(para.alignment)
        level = para.level or 0
        bullet = False
        if ppr is not None:
            if ppr.find(_a("buNone")) is not None:
                bullet = False
            elif ppr.find(_a("buChar")) is not None or ppr.find(_a("buAutoNum")) is not None:
                bullet = True
            elif kind == "body" and (para.text or "").strip():
                bullet = True
        elif kind == "body" and (para.text or "").strip():
            bullet = True
        def_rpr = ppr.find(_a("defRPr")) if ppr is not None else None
        runs = []
        r_els = [c for c in pel if c.tag in (_a("r"), _a("fld"), _a("br"))]
        if r_els:
            for r_el in r_els:
                if r_el.tag == _a("br"):
                    runs.append({"text": "\n", "font": "Liberation Sans", "size": default_pt, "bold": False, "italic": False, "underline": False, "color": default_color})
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
                    "size": size,
                    "bold": bold,
                    "italic": italic,
                    "underline": underline,
                    "color": color,
                })
        elif para.text:
            runs.append({
                "text": para.text,
                "font": "Liberation Sans",
                "size": default_pt,
                "bold": kind == "title",
                "italic": False,
                "underline": False,
                "color": default_color,
            })
        paragraphs.append({
            "align": align,
            "level": level,
            "bullet": bullet,
            "runs": runs,
            "text": "".join(r["text"] for r in runs),
        })
    return {"v_align": v_align, "pad": pad, "paragraphs": paragraphs}


def _extract_table(shape, theme):
    tbl = shape.table
    cols = [max(1, int(c.width or 1)) for c in tbl.columns]
    rows_h = [max(1, int(r.height or 1)) for r in tbl.rows]
    tot_c = float(sum(cols) or 1)
    tot_r = float(sum(rows_h) or 1)
    grid = []
    for ri, row in enumerate(tbl.rows):
        line = []
        for ci, cell in enumerate(row.cells):
            tc = cell._tc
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
            if cell.text_frame and cell.text_frame.paragraphs:
                p0 = cell.text_frame.paragraphs[0]
                if p0.alignment is not None:
                    align = _align_str(p0.alignment)
                if p0.runs:
                    rpr = p0.runs[0]._r.find(_a("rPr"))
                    if rpr is not None:
                        sf = rpr.find(_a("solidFill"))
                        if sf is not None:
                            rc = _resolve_color_el(sf, theme)
                            if rc:
                                color = rc
                        if rpr.get("b") is not None:
                            bold = rpr.get("b") not in ("0", "false")
            line.append({"text": cell.text or "", "fill": fill, "color": color, "bold": bold, "align": align})
        grid.append(line)
    return {
        "col_ratios": [c / tot_c for c in cols],
        "row_ratios": [h / tot_r for h in rows_h],
        "rows": grid,
    }


def _collect_shapes(shapes, sw, sh, theme, slide_bg_color, include_blobs, include_data_uri, out):
    for shape in shapes:
        if getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.GROUP:
            try:
                _collect_shapes(shape.shapes, sw, sh, theme, slide_bg_color, include_blobs, include_data_uri, out)
            except Exception:
                pass
            continue
        try:
            x, y, w, h = shape.left, shape.top, shape.width, shape.height
        except Exception:
            continue
        if None in (x, y, w, h):
            continue
        item = {
            "x": float(x), "y": float(y), "w": float(w), "h": float(h),
            "xp": float(x) / sw * 100.0,
            "yp": float(y) / sh * 100.0,
            "wp": float(w) / sw * 100.0,
            "hp": float(h) / sh * 100.0,
            "rotation": float(getattr(shape, "rotation", 0.0) or 0.0),
            "text": "",
        }
        st = getattr(shape, "shape_type", None)
        if st == MSO_SHAPE_TYPE.PICTURE or (st is not None and "PICTURE" in str(st)):
            item["kind"] = "picture"
            try:
                blob = shape.image.blob
                ct = shape.image.content_type or "image/png"
                if include_blobs:
                    item["blob"] = blob
                if include_data_uri:
                    item["data_uri"] = "data:%s;base64,%s" % (ct, base64.b64encode(blob).decode("ascii"))
            except Exception:
                pass
            out.append(item)
            continue
        if getattr(shape, "has_table", False) and shape.has_table:
            item["kind"] = "table"
            item["table"] = _extract_table(shape, theme)
            out.append(item)
            continue
        if getattr(shape, "has_chart", False) and shape.has_chart:
            item["kind"] = "chart"
            out.append(item)
            continue
        pkind = _placeholder_kind(shape)
        geom, fill, fill_grad, line = _shape_fill_line(shape, theme)
        item["kind"] = "shape" if (fill or line or geom not in ("rect",)) else "textbox"
        item["pkind"] = pkind
        item["geom"] = geom
        item["fill"] = fill
        if fill_grad:
            item["fill_grad"] = fill_grad
        item["line"] = line
        if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            tf_data = _extract_text(shape, pkind, theme, fill or slide_bg_color)
            item["text_frame"] = tf_data
            item["text"] = shape.text_frame.text or ""
        out.append(item)


def extract_slide(deck, index, include_blobs=False, include_data_uri=False):
    prs = deck.prs
    sw = float(prs.slide_width or 12192000)
    sh = float(prs.slide_height or 6858000)
    theme = _theme_colors(deck)
    slide = deck._slide(index)
    bg = _extract_bg(slide, theme, include_blobs=include_blobs, include_data_uri=include_data_uri)
    shapes = []
    _collect_shapes(slide.shapes, sw, sh, theme, bg.get("color") or theme["lt1"], include_blobs, include_data_uri, shapes)
    return {
        "index": index,
        "width": sw,
        "height": sh,
        "width_pt": sw / 12700.0,
        "height_pt": sh / 12700.0,
        "theme": theme,
        "bg": bg,
        "shapes": shapes,
    }
