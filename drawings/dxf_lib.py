"""Helper functions for the project drawings.

Drawings are made in model space at A3 paper size (420 x 297 mm) with 1 unit = 1 mm,
so what you see in a CAD viewer is what prints at 1:1 on A3.
"""
from __future__ import annotations

import math

import ezdxf
from ezdxf.enums import TextEntityAlignment as TA

# name: (ACI colour, lineweight in 1/100 mm, linetype)
LAYERS = {
    "BORDER": (7, 50, "Continuous"),
    "TITLE": (7, 25, "Continuous"),
    "TEXT": (7, 18, "Continuous"),
    "NOTE": (8, 18, "Continuous"),
    "POWER": (5, 35, "Continuous"),
    "CATENARY": (5, 50, "Continuous"),
    "BUS": (5, 70, "Continuous"),
    "SYMBOL": (7, 25, "Continuous"),
    "RAIL": (8, 35, "DASHED"),
    "FLOW": (30, 35, "Continuous"),
    "ALERT": (1, 35, "Continuous"),
    "DIM": (3, 18, "Continuous"),
    "GUIDE": (8, 13, "DASHED"),
}


LAYER_RGB = {"DIM": (0, 110, 60), "FLOW": (200, 95, 0), "POWER": (0, 40, 170),
             "CATENARY": (0, 40, 170), "BUS": (0, 40, 170)}


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$LTSCALE"] = 0.6
    for name, (aci, lw, lt) in LAYERS.items():
        doc.layers.add(name, color=aci, linetype=lt, lineweight=lw)
    # darker true colours where the standard AutoCAD index colour is hard to read on white
    for name, rgb in LAYER_RGB.items():
        doc.layers.get(name).rgb = rgb
    return doc, doc.modelspace()


# ----------------------------------------------------------------- basic items
def text(msp, s, x, y, h=3.0, align="LEFT", layer="TEXT", rot=0.0):
    e = msp.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer})
    e.set_placement((x, y), align=getattr(TA, align))
    return e


def text_block(msp, lines, x, y, h=2.8, gap=1.6, **kw):
    for i, s in enumerate(lines):
        text(msp, s, x, y - i * (h + gap), h, **kw)


def line(msp, p1, p2, layer="POWER"):
    return msp.add_line(p1, p2, dxfattribs={"layer": layer})


def poly(msp, pts, layer="SYMBOL", close=False):
    return msp.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})


def rect(msp, x0, y0, x1, y1, layer="SYMBOL"):
    return poly(msp, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, close=True)


def filled_poly(msp, pts, layer="POWER"):
    h = msp.add_hatch(color=256, dxfattribs={"layer": layer})
    h.paths.add_polyline_path(pts, is_closed=True)
    return h


def dot(msp, x, y, r=1.1, layer="POWER"):
    h = msp.add_hatch(color=256, dxfattribs={"layer": layer})
    h.paths.add_polyline_path([(x - r, y, 1), (x + r, y, 1)], is_closed=True)
    return h


def segments(msp, y, x_start, x_end, gaps=(), layer="CATENARY"):
    """Horizontal line at y from x_start to x_end, leaving gaps (x0, x1) open."""
    cur = x_start
    for g0, g1 in sorted(gaps):
        if g0 > cur:
            line(msp, (cur, y), (g0, y), layer)
        cur = g1
    if x_end > cur:
        line(msp, (cur, y), (x_end, y), layer)


def arrow_head(msp, tip, angle_deg, size=2.6, layer="FLOW"):
    a = math.radians(angle_deg)
    d = (math.cos(a), math.sin(a))
    n = (-d[1], d[0])
    base = (tip[0] - d[0] * size, tip[1] - d[1] * size)
    w = size * 0.32
    filled_poly(msp, [tip, (base[0] + n[0] * w, base[1] + n[1] * w),
                      (base[0] - n[0] * w, base[1] - n[1] * w)], layer)


def arrow(msp, p1, p2, layer="FLOW", both=False):
    line(msp, p1, p2, layer)
    ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
    arrow_head(msp, p2, ang, layer=layer)
    if both:
        arrow_head(msp, p1, ang + 180, layer=layer)


def dim_h(msp, x1, x2, y, label, h=2.8):
    arrow(msp, (x1, y), (x2, y), layer="DIM", both=True)
    line(msp, (x1, y - 2), (x1, y + 2), "DIM")
    line(msp, (x2, y - 2), (x2, y + 2), "DIM")
    text(msp, label, (x1 + x2) / 2, y + 1.4, h, "CENTER", "DIM")


# ----------------------------------------------------------------- symbols
def _tf(x, y, rot):
    r = math.radians(rot)
    c, s = math.cos(r), math.sin(r)
    return lambda dx, dy: (round(x + dx * c - dy * s, 4), round(y + dx * s + dy * c, 4))


def breaker(msp, x, y, rot=0):
    """Circuit breaker: box with a cross. Total length 12 mm along the current path."""
    p = _tf(x, y, rot)
    line(msp, p(0, -6), p(0, -3))
    line(msp, p(0, 3), p(0, 6))
    poly(msp, [p(-3, -3), p(3, -3), p(3, 3), p(-3, 3)], "SYMBOL", close=True)
    line(msp, p(-3, -3), p(3, 3), "SYMBOL")
    line(msp, p(-3, 3), p(3, -3), "SYMBOL")


def isolator(msp, x, y, rot=0):
    p = _tf(x, y, rot)
    line(msp, p(0, -6), p(0, -2))
    line(msp, p(0, -2), p(1.2, 3.0), "SYMBOL")
    line(msp, p(-1.8, 3.0), p(1.8, 3.0), "SYMBOL")
    line(msp, p(0, 3.0), p(0, 6))


def current_transformer(msp, x, y, rot=0):
    p = _tf(x, y, rot)
    msp.add_circle(p(0, 0), 2.4, dxfattribs={"layer": "SYMBOL"})


def transformer(msp, x, y, r=6.5, rot=0):
    """Two-winding transformer; returns the half height so leads can be joined."""
    p = _tf(x, y, rot)
    off = r * 0.55
    msp.add_circle(p(0, off), r, dxfattribs={"layer": "SYMBOL"})
    msp.add_circle(p(0, -off), r, dxfattribs={"layer": "SYMBOL"})
    return off + r


def arrester(msp, x, y, rot=0):
    """Surge arrester, 14 mm long (top lead to earth lead)."""
    p = _tf(x, y, rot)
    line(msp, p(0, 7), p(0, 4))
    poly(msp, [p(-1.8, -4), p(1.8, -4), p(1.8, 4), p(-1.8, 4)], "SYMBOL", close=True)
    filled_poly(msp, [p(-1.0, 1.6), p(1.0, 1.6), p(0, -1.6)], "SYMBOL")
    line(msp, p(0, -4), p(0, -7))


def earth(msp, x, y):
    line(msp, (x, y), (x, y - 2), "SYMBOL")
    line(msp, (x - 3, y - 2), (x + 3, y - 2), "SYMBOL")
    line(msp, (x - 2, y - 3.5), (x + 2, y - 3.5), "SYMBOL")
    line(msp, (x - 1, y - 5), (x + 1, y - 5), "SYMBOL")


def capacitor(msp, x, y, rot=0):
    p = _tf(x, y, rot)
    line(msp, p(0, 6), p(0, 1))
    line(msp, p(-3.5, 1), p(3.5, 1), "SYMBOL")
    line(msp, p(-3.5, -1), p(3.5, -1), "SYMBOL")
    line(msp, p(0, -1), p(0, -6))


def source(msp, x, y, r=5.0):
    msp.add_circle((x, y), r, dxfattribs={"layer": "SYMBOL"})
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((x - 3.4 + 6.8 * t, y + 1.7 * math.sin(2 * math.pi * t)))
    poly(msp, pts, "SYMBOL")


def sp_switch(msp, x, y, closed=True, half=12):
    """Sectioning post interrupter, shown closed or open."""
    line(msp, (x - half, y), (x - 5, y), "CATENARY")
    line(msp, (x + 5, y), (x + half, y), "CATENARY")
    dot(msp, x - 5, y, 1.2)
    dot(msp, x + 5, y, 1.2)
    if closed:
        line(msp, (x - 5, y), (x + 5, y), "CATENARY")
    else:
        line(msp, (x - 5, y), (x + 4, y + 5.5), "ALERT")


def train(msp, x, y_rail, y_wire, w=16, label=None):
    """Side view of a train: body on the rail, pantograph up to the wire."""
    roof = y_rail + 9
    rect(msp, x - w / 2, y_rail + 2.5, x + w / 2, roof, "SYMBOL")
    for dx in (-w / 2 + 3, w / 2 - 3):
        msp.add_circle((x + dx, y_rail + 1.2), 1.2, dxfattribs={"layer": "SYMBOL"})
    mid = (roof + y_wire) / 2
    poly(msp, [(x, roof), (x - 2.6, mid), (x, y_wire), (x + 2.6, mid)], "SYMBOL", close=True)
    dot(msp, x, y_wire, 1.0)
    if label:
        text_block(msp, label, x, y_wire + 7.5, h=2.5, gap=1.0, align="CENTER")


# ----------------------------------------------------------------- sheet
def frame(msp, title, number, sheet, total, date_str, drawn_by="SUVADEEP MALLIK",
          project="TRACTION LOAD FLOW & VOLTAGE DROP STUDY - 25 kV AC RAILWAY"):
    b = {"layer": "BORDER"}
    msp.add_lwpolyline([(5, 5), (415, 5), (415, 292), (5, 292)], close=True, dxfattribs=b)
    msp.add_lwpolyline([(10, 10), (410, 10), (410, 287), (10, 287)], close=True, dxfattribs=b)
    x0, x1 = 225.0, 410.0
    t = {"layer": "TITLE"}
    for y in (20, 30, 42, 54):
        msp.add_line((x0, y), (x1, y), dxfattribs=t)
    msp.add_line((x0, 10), (x0, 54), dxfattribs=t)
    w = (x1 - x0) / 3
    for k in (1, 2):
        msp.add_line((x0 + w * k, 10), (x0 + w * k, 30), dxfattribs=t)

    def cell(label, value, x, y_top, y_bot, vh):
        text(msp, label, x + 1.5, y_top - 3.0, 1.8, layer="NOTE")
        text(msp, value, x + 1.5, y_bot + 2.0, vh, layer="TITLE")

    cell("PROJECT", project, x0, 54, 42, 3.2)
    cell("DRAWING TITLE", title, x0, 42, 30, 3.8)
    cell("DRAWING NO.", number, x0, 30, 20, 3.2)
    cell("REVISION", "A", x0 + w, 30, 20, 3.2)
    cell("SHEET", f"{sheet} of {total}", x0 + 2 * w, 30, 20, 3.2)
    cell("SCALE", "NTS", x0, 20, 10, 3.2)
    cell("DATE", date_str, x0 + w, 20, 10, 3.2)
    cell("MADE BY", drawn_by, x0 + 2 * w, 20, 10, 3.2)
    text(msp, "STUDY DRAWING - NOT FOR CONSTRUCTION", x1, 56.5, 2.4, "RIGHT", "NOTE")
