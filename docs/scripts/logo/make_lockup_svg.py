#!/usr/bin/env python3
"""Build the single-colour stacked lockup used on the chip from two brand SVGs.

usage: make_lockup_svg.py MICRO_MONOCHROME_OUTLINED.svg HORIZONTAL_LOCKUP_OUTLINED.svg out.svg

Mark: the small-size "Micro" variant (bolder, no thin details). Name: the outlined text of the
horizontal lockup (Inter SemiBold, already converted to paths, so no font is needed), on two lines,
centred under the mark. Everything is filled black. The name is set large because the foundry's
minimum feature on the top metal is 1.6 um, so small letters would lose their counters.
"""
import re
import sys
import xml.etree.ElementTree as ET

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
q = lambda t: "{%s}%s" % (NS, t)

micro = ET.parse(sys.argv[1]).getroot()
lock = ET.parse(sys.argv[2]).getroot()

# the text groups and their ink boxes in the horizontal lockup (measured with inkscape --query-all)
TEXT_X, TEXT_W = 137.71, 170.258           # "Ensenada"
FLOW_W = 80.9556                           # "Flow"
ENS_Y, FLOW_Y, TEXT_H = 26.0811, 67.0811, 27.3345
MARK_H = 80.0                              # height of the mark in these units
GAP = 12.0                                 # space between mark and name

# mark geometry: bounding box of the micro mark after its own transform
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
cx = TEXT_X + TEXT_W / 2
mark_x = cx - k * (bx0 + bx1) / 2          # centre the mark over the name
mark_y = -k * by0                          # its top edge at y = 0

total_h = MARK_H + GAP + (FLOW_Y + TEXT_H - ENS_Y)
out = ET.Element(q("svg"), {"width": "%.3f" % TEXT_W, "height": "%.3f" % total_h,
                            "viewBox": "%.3f 0 %.3f %.3f" % (TEXT_X, TEXT_W, total_h)})
outer = ET.SubElement(out, q("g"), {"transform": "translate(%.4f %.4f) scale(%.5f)" % (mark_x, mark_y, k)})
inner = ET.SubElement(outer, q("g"), {"transform": mg.get("transform")})
for p in mg.iter(q("path")):
    ET.SubElement(inner, q("path"), {"d": p.get("d"), "fill": "#000000"})

dy_ens = MARK_H + GAP - ENS_Y
dy_flow = dy_ens                         # both lines keep their spacing
dx_flow = (TEXT_W - FLOW_W) / 2
for g in lock.iter(q("g")):
    label = g.get("aria-label") or ""
    if label.startswith("Ensenada"):
        w = ET.SubElement(out, q("g"), {"transform": "translate(0 %.4f)" % dy_ens})
    elif label.startswith("Flow"):
        w = ET.SubElement(out, q("g"), {"transform": "translate(%.4f %.4f)" % (dx_flow, dy_flow)})
    else:
        continue
    g.set("style", re.sub(r"fill:#[0-9a-fA-F]{6}", "fill:#000000", g.get("style") or ""))
    for p in g.iter(q("path")):
        p.attrib.pop("id", None)
        p.set("fill", "#000000")
    w.append(g)
ET.ElementTree(out).write(sys.argv[3], encoding="utf-8", xml_declaration=True)
