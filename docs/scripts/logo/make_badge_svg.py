#!/usr/bin/env python3
"""Build the small badge that is drawn on the chip's top metal.

usage: make_badge_svg.py MICRO_MONOCHROME_OUTLINED.svg out.svg

Left column : the Ensenada Flow "Micro" mark (the brand's small-size, single-colour mark) with the
              name under it in a pixel font.
Right column: a very low-resolution black-and-white pictogram of the UABC shield (ring and a figure
              with raised arms) with the letters UABC under it. It is a simplified drawing made here
              from plain polygons, not a copy of the official emblem.

All units are micrometres on the chip (viewBox 0 0 W H, y down), so add_logo.py is run with
width_um = W. Everything is black.

Why a pixel font: the top metal of sky130 (met5) needs every line and every gap to be at least
1.6 um wide. Smooth letters such as the brand's Inter need a text height of about 20 um to keep their
counters open, which is too big for a badge, so the name is set in a 3 x 5 pixel font with 1.8 um
pixels (stroke 1.8 um, gap 1.8 um). The letters sit on the same 0.2 um grid that add_logo.py draws on, so no edge is moved. Capitals only; N is drawn as a block (no diagonals, so no two
pixels touch at a corner only).
"""
import math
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
COL_GAP = 14.0                  # between the two columns
EMB_TEXT_GAP = 6.0              # pictogram to "UABC"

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
w_ens, w_flow, w_uabc = text_width("ENSENADA"), text_width("FLOW"), text_width("UABC")
left_w = w_ens
y_ens = MARK_H + MARK_GAP
y_flow = y_ens + TEXT_H + LINE_GAP
total_h = y_flow + TEXT_H
col_x = left_w + COL_GAP
right_w = w_uabc
total_w = col_x + right_w
y_uabc = total_h - TEXT_H
emb_h = y_uabc - EMB_TEXT_GAP
emb_w = right_w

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

# ---------------------------------------------------------------- the pictogram (polygons, y down)
T = 3.0                                           # ring thickness
TOP = 3.0                                         # bar across the top
R = emb_w / 2.0
cy_arc = emb_h - R                                # centre of the rounded bottom
outer = [(R - R * math.cos(math.radians(a)), cy_arc + R * math.sin(math.radians(a))) for a in range(0, 181, 5)]
inner = [(R - (R - T) * math.cos(math.radians(a)), cy_arc + (R - T) * math.sin(math.radians(a))) for a in range(0, 181, 5)]
polys = [[(0, 0)] + outer + [(emb_w, 0), (emb_w - T, 0)] + inner[::-1] + [(T, 0)],
         [(0, 0), (emb_w, 0), (emb_w, TOP), (0, TOP)]]


def stroke(p0, p1, w):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return [(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)]


mid = emb_w / 2.0
head_r = 2.6
y_head = TOP + 4.8
y_sh = y_head + 11.0                              # shoulders
y_hip = y_sh + 10.0
y_feet = cy_arc + (R - T) - 1.8 - 0.4             # clear of the inside of the ring
tip_dx, tip_dy = 6.7, 10.0                        # raised hands, clear of the ring and of the head
polys.append([(mid + head_r * math.cos(math.radians(a)), y_head + head_r * math.sin(math.radians(a))) for a in range(0, 360, 15)])
polys.append(stroke((mid, y_sh), (mid - tip_dx, y_sh - tip_dy), 2.6))            # left arm
polys.append(stroke((mid, y_sh), (mid + tip_dx, y_sh - tip_dy), 2.6))            # right arm
polys.append([(mid - 2.3, y_sh - 1.2), (mid + 2.3, y_sh - 1.2), (mid + 1.7, y_hip), (mid - 1.7, y_hip)])   # torso
polys.append([(mid - 1.7, y_hip - 0.5), (mid + 1.7, y_hip - 0.5), (mid + 2.2, y_feet), (mid - 2.2, y_feet)])   # legs together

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

emb = ET.SubElement(out, q("g"), {"aria-label": "PixelPictogram", "transform": "translate(%.4f 0)" % col_x})
for pg in polys:
    ET.SubElement(emb, q("path"), {"d": "M" + " L".join("%.3f %.3f" % p for p in pg) + " Z", "fill": "#000000"})

# pixel text: group labels starting with "Pixel" are kept exactly as drawn by add_logo.py
for label, txt, x0, y0 in (("PixelEnsenada", "ENSENADA", 0.0, y_ens),
                           ("PixelFlow", "FLOW", round((left_w - w_flow) / 2.0 / 0.2) * 0.2, y_flow),
                           ("PixelUABC", "UABC", col_x, y_uabc)):
    g = ET.SubElement(out, q("g"), {"aria-label": label})
    for r in text_rects(txt, x0, y0):
        ET.SubElement(g, q("path"), {"d": rect_path(*r), "fill": "#000000"})

ET.ElementTree(out).write(sys.argv[2], encoding="utf-8", xml_declaration=True)
print("badge %.1f x %.1f um; mark %.1f um high, pictogram %.1f x %.1f um" % (total_w, total_h, MARK_H, emb_w, emb_h))
