#!/usr/bin/env python3
"""Build the small badge that is drawn on the chip's top metal.

usage: make_badge_svg.py MICRO_MONOCHROME_OUTLINED.svg out.svg

One column: the Ensenada Flow "Micro" mark (the brand's small-size, single-colour mark) centred over
the name, which is set in a pixel font on two lines (ENSENADA / FLOW).

All units are micrometres on the chip (viewBox 0 0 W H, y down), so add_logo.py is run with
width_um = W. Everything is black.

Why a pixel font: the top metal of sky130 (met5) needs every line and every gap to be at least
1.6 um wide. Smooth letters such as the brand's Inter need a text height of about 20 um to keep their
counters open, which is too big for a badge, so the name is set in a 3 x 5 pixel font with 1.8 um
pixels (stroke 1.8 um, gap 1.8 um). The letters sit on the same 0.2 um grid that add_logo.py draws on, so no edge is moved. Capitals only; N is drawn as a block (no diagonals, so no two
pixels touch at a corner only).
"""
import re
import sys
import xml.etree.ElementTree as ET

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
q = lambda t: "{%s}%s" % (NS, t)

P = 1.8                         # pixel of the font, micrometres
MARK_H = 28.0                   # height of the Ensenada Flow mark
MARK_GAP = 6.0                  # mark to first line of text
LINE_GAP = 2 * P                # between the two lines of the name

FONT = {
    "E": ["XXX", "X..", "XXX", "X..", "XXX"],
    "F": ["XXX", "X..", "XXX", "X..", "X.."],
    "L": ["X..", "X..", "X..", "X..", "XXX"],
    "O": ["XXX", "X.X", "X.X", "X.X", "XXX"],
    "U": ["X.X", "X.X", "X.X", "X.X", "XXX"],
    "A": ["XXX", "X.X", "XXX", "X.X", "X.X"],
    "S": ["XXX", "X..", "XXX", "..X", "XXX"],
    "C": ["XXX", "X..", "X..", "X..", "XXX"],
    "N": ["XXX", "X.X", "X.X", "X.X", "X.X"],
    "B": ["XXX", "X.X", "XXX", "X.X", "XXX"],
    "D": ["XXX.", "X.XX", "X..X", "X.XX", "XXX."],
    "W": ["X...X", "X...X", "X.X.X", "X.X.X", "XXXXX"],
}


def text_width(txt):
    return sum(len(FONT[c][0]) for c in txt) * P + (len(txt) - 1) * P


def text_rects(txt, x0, y0):
    """rectangles (x, y, w, h) of a line of text whose top-left corner is (x0, y0); runs are merged per row"""
    rects = []
    x = x0
    for c in txt:
        g = FONT[c]
        for r, row in enumerate(g):
            for m in re.finditer(r"X+", row):
                rects.append((x + m.start() * P, y0 + r * P, (m.end() - m.start()) * P, P))
        x += (len(g[0]) + 1) * P
    return rects


def rect_path(x, y, w, h):
    return "M%.3f %.3f L%.3f %.3f L%.3f %.3f L%.3f %.3f Z" % (x, y, x + w, y, x + w, y + h, x, y + h)


# ---------------------------------------------------------------- layout
TEXT_H = 5 * P
w_ens, w_flow = text_width("ENSENADA"), text_width("FLOW")
left_w = w_ens
y_ens = MARK_H + MARK_GAP
y_flow = y_ens + TEXT_H + LINE_GAP
total_h = y_flow + TEXT_H
total_w = left_w

# ---------------------------------------------------------------- the mark (from the brand's Micro SVG)
micro = ET.parse(sys.argv[1]).getroot()
mg = [g for g in micro.iter(q("g"))][0]
t = re.search(r"translate\(([-\d.]+)[ ,]+([-\d.]+)\) scale\(([-\d.]+)\)", mg.get("transform"))
tx, ty, sc = float(t.group(1)), float(t.group(2)), float(t.group(3))
xs, ys = [], []
for p in mg.iter(q("path")):
    nums = [float(v) for v in re.findall(r"-?\d*\.?\d+", p.get("d"))]
    xs += nums[0::2]
    ys += nums[1::2]
bx0, bx1 = min(xs) * sc + tx, max(xs) * sc + tx
by0, by1 = min(ys) * sc + ty, max(ys) * sc + ty
k = MARK_H / (by1 - by0)
mark_x = left_w / 2.0 - k * (bx0 + bx1) / 2.0     # centred over the name
mark_y = -k * by0                                 # top edge at y = 0

# ---------------------------------------------------------------- compose
out = ET.Element(q("svg"), {"width": "%.3f" % total_w, "height": "%.3f" % total_h, "viewBox": "0 0 %.3f %.3f" % (total_w, total_h)})

outer_g = ET.SubElement(out, q("g"), {"id": "mark", "transform": "translate(%.4f %.4f) scale(%.5f)" % (mark_x, mark_y, k)})
inner_g = ET.SubElement(outer_g, q("g"), {"transform": mg.get("transform")})
POLE_W_UM = 2.0                                   # the pole is 1.4 um at this size: draw it 2.0 um wide
for n, p in enumerate(mg.iter(q("path"))):
    d = p.get("d")
    if n == 0:                                    # first path of the Micro mark = the pole, M9.7 130 L16.3 130 L16.3 8 L9.7 8 Z
        m = re.fullmatch(r"M([\d.]+) ([\d.]+) L([\d.]+) [\d.]+ L[\d.]+ ([\d.]+) L[\d.]+ [\d.]+ Z", d.strip())
        assert m, "unexpected pole path " + d
        x0, y0, x1, y1 = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4))
        cx_, half = (x0 + x1) / 2, POLE_W_UM / (k * sc) / 2
        d = "M%.3f %.3f L%.3f %.3f L%.3f %.3f L%.3f %.3f Z" % (cx_ - half, y0, cx_ + half, y0, cx_ + half, y1, cx_ - half, y1)
    ET.SubElement(inner_g, q("path"), {"d": d, "fill": "#000000"})

# pixel text: group labels starting with "Pixel" are kept exactly as drawn by add_logo.py
for label, txt, x0, y0 in (("PixelEnsenada", "ENSENADA", 0.0, y_ens),
                           ("PixelFlow", "FLOW", round((left_w - w_flow) / 2.0 / 0.2) * 0.2, y_flow)):
    g = ET.SubElement(out, q("g"), {"aria-label": label})
    for r in text_rects(txt, x0, y0):
        ET.SubElement(g, q("path"), {"d": rect_path(*r), "fill": "#000000"})

ET.ElementTree(out).write(sys.argv[2], encoding="utf-8", xml_declaration=True)
print("badge %.1f x %.1f um; mark %.1f um high" % (total_w, total_h, MARK_H))
