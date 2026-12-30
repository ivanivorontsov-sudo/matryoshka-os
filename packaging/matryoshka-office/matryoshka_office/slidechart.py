from lxml import etree

from . import ooxml

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A = ooxml.A

PALETTE = ["E8384F", "FFC94A", "2B5B84", "4A7C59", "8C3A4A", "9C5221", "3D85C6", "6AA84F"]


def _c(tag):
    return "{%s}%s" % (C, tag)


def _a(tag):
    return "{%s}%s" % (A, tag)


def _text_of(el):
    if el is None:
        return ""
    parts = [t.text or "" for t in el.iter(_a("t"))]
    if parts:
        return "".join(parts).strip()
    v = el.find(".//" + _c("v"))
    return (v.text or "").strip() if v is not None else ""


def _str_cache(parent):
    if parent is None:
        return []
    cache = parent.find(".//" + _c("strCache"))
    if cache is None:
        cache = parent.find(".//" + _c("numCache"))
    if cache is None:
        cache = parent.find(".//" + _c("strLit"))
    if cache is None:
        cache = parent.find(".//" + _c("numLit"))
    if cache is None:
        return []
    pts = {}
    for pt in cache.findall(_c("pt")):
        idx = int(pt.get("idx") or len(pts))
        v = pt.find(_c("v"))
        pts[idx] = (v.text or "").strip() if v is not None else ""
    if not pts:
        return []
    n = max(pts.keys()) + 1
    return [pts.get(i, "") for i in range(n)]


def _num_cache(parent):
    raw = _str_cache(parent)
    out = []
    for s in raw:
        try:
            out.append(float(s))
        except (TypeError, ValueError):
            out.append(0.0)
    return out


def _sp_color(el, theme, resolve_color):
    if el is None:
        return None
    sppr = el.find(_c("spPr"))
    if sppr is None:
        return None
    sf = sppr.find(_a("solidFill"))
    if sf is not None:
        c = resolve_color(sf, theme)
        if c:
            return c
    ln = sppr.find(_a("ln"))
    if ln is not None:
        lsf = ln.find(_a("solidFill"))
        if lsf is not None:
            c = resolve_color(lsf, theme)
            if c:
                return c
    return None


def _theme_palette(theme):
    out = []
    for k in ("accent1", "accent2", "accent3", "accent4", "accent5", "accent6"):
        if theme.get(k):
            out.append(theme[k])
    for c in PALETTE:
        if c not in out:
            out.append(c)
    return out


def _dlbls_flags(parent):
    out = {"val": False, "percent": False, "cat": False}
    if parent is None:
        return out
    dl = parent.find(_c("dLbls"))
    if dl is None:
        return out
    for key, tag in (("val", "showVal"), ("percent", "showPercent"), ("cat", "showCatName")):
        el = dl.find(_c(tag))
        if el is not None and el.get("val", "1") not in ("0", "false"):
            out[key] = True
    return out


def extract_chart(chart_blob, theme, resolve_color):
    root = etree.fromstring(chart_blob)
    chart = root.find(_c("chart"))
    if chart is None:
        return None
    plot = chart.find(_c("plotArea"))
    if plot is None:
        return None
    title = _text_of(chart.find(_c("title")))
    legend_el = chart.find(_c("legend"))
    legend_pos = "b"
    show_legend = legend_el is not None
    if legend_el is not None:
        lp = legend_el.find(_c("legendPos"))
        if lp is not None and lp.get("val"):
            legend_pos = lp.get("val")
    cat_title = ""
    val_title = ""
    gridlines = True
    for ax in plot.findall(_c("catAx")):
        t = _text_of(ax.find(_c("title")))
        if t:
            cat_title = t
    for ax in plot.findall(_c("valAx")):
        t = _text_of(ax.find(_c("title")))
        if t:
            val_title = t
        if ax.find(_c("majorGridlines")) is None:
            gridlines = True
    chart_type = None
    chart_el = None
    for tag, kind in (
        ("barChart", "col"), ("bar3DChart", "col"),
        ("lineChart", "line"), ("line3DChart", "line"),
        ("areaChart", "area"), ("area3DChart", "area"),
        ("pieChart", "pie"), ("pie3DChart", "pie"),
        ("doughnutChart", "doughnut"),
        ("scatterChart", "scatter"),
    ):
        el = plot.find(_c(tag))
        if el is not None:
            chart_type = kind
            chart_el = el
            break
    if chart_el is None:
        return None
    if chart_type == "col":
        bd = chart_el.find(_c("barDir"))
        if bd is not None and bd.get("val") == "bar":
            chart_type = "bar"
    grouping = "clustered"
    grp = chart_el.find(_c("grouping"))
    if grp is not None and grp.get("val"):
        grouping = grp.get("val")
    hole = 50
    hs = chart_el.find(_c("holeSize"))
    if hs is not None and hs.get("val"):
        try:
            hole = int(hs.get("val"))
        except ValueError:
            pass
    chart_dlbls = _dlbls_flags(chart_el)
    pal = _theme_palette(theme)
    series = []
    categories = []
    for idx, ser in enumerate(chart_el.findall(_c("ser"))):
        name = _text_of(ser.find(_c("tx"))) or ("Ряд %d" % (idx + 1))
        color = _sp_color(ser, theme, resolve_color) or pal[idx % len(pal)]
        s_dlbls = _dlbls_flags(ser)
        dlbls = {
            "val": s_dlbls["val"] or chart_dlbls["val"],
            "percent": s_dlbls["percent"] or chart_dlbls["percent"],
            "cat": s_dlbls["cat"] or chart_dlbls["cat"],
        }
        pt_colors = {}
        for dpt in ser.findall(_c("dPt")):
            i_el = dpt.find(_c("idx"))
            if i_el is not None and i_el.get("val") is not None:
                c = _sp_color(dpt, theme, resolve_color)
                if c:
                    pt_colors[int(i_el.get("val"))] = c
        if chart_type == "scatter":
            xs = _num_cache(ser.find(_c("xVal")))
            ys = _num_cache(ser.find(_c("yVal")))
            series.append({
                "name": name, "color": color, "x": xs, "values": ys,
                "pt_colors": pt_colors, "dlbls": dlbls,
            })
        else:
            cats = _str_cache(ser.find(_c("cat")))
            if cats and not categories:
                categories = cats
            vals = _num_cache(ser.find(_c("val")))
            series.append({
                "name": name, "color": color, "values": vals,
                "pt_colors": pt_colors, "dlbls": dlbls,
            })
    return {
        "type": chart_type,
        "grouping": grouping,
        "title": title,
        "legend": show_legend,
        "legend_pos": legend_pos,
        "cat_title": cat_title,
        "val_title": val_title,
        "gridlines": gridlines,
        "hole": hole,
        "categories": categories,
        "series": series,
        "palette": pal,
    }
