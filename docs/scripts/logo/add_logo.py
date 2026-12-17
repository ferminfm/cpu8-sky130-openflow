# Draw the Ensenada Flow lockup on met5 of a finished GDS. Run inside KLayout (batch mode):
#   klayout -b -r add_logo.py -rd src=in.gds -rd svg=lockup.svg -rd out=out.gds \
#           -rd width_um=145 -rd cx_um=92.7 -rd cy_um=105.7 -rd report=report.json
# (add_logo.sh does this.)
#
# The logo is plain met5 with no via4 under it, so it is connected to nothing: ornament only.
# The drawing is taken from the SVG outlines, then turned into 0.4 um pixels (see below).
# Sky130 met5 rules (sky130A_mr.drc): m5.1 width >= 1.6 um, m5.2 space >= 1.6 um, m5.4 area >= 4 um2,
# m5.7 hole area >= 0.14 um2, vertices on the 0.005 um grid, no corners sharper than 45 degrees.
# The check that counts is the sky130A DRC deck of the PDK, run afterwards.
import json
import math
import re
import sys
import time
import xml.etree.ElementTree as ET

import pya

UM = 1000                       # database units per micrometre (1 dbu = 1 nm, as in the GDS)
MET5 = (72, 20)
MET4 = (71, 20)
CHECK = 1605                    # check a little above the 1.6 um rules
STRAP_GAP = 3 * UM              # keep at least this far from the power straps
t0 = time.time()


def log(msg):
    print("[%5.1fs] %s" % (time.time() - t0, msg), file=sys.stderr, flush=True)


# ---------------------------------------------------------------- SVG outlines -> polygons
def flatten_path(d, steps=24):
    """Return a list of closed sub-paths (lists of (x, y)) from path data using M L H V C Z (any case)."""
    toks = re.findall(r"[MmLlHhVvCcZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    i = 0
    subs, cur = [], []
    x = y = sx = sy = 0.0
    cmd = None

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        if re.match(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if cur:
                    subs.append(cur)
                cur = []
                x, y = sx, sy
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            if cur:
                subs.append(cur)
            cur = [(x, y)]
            sx, sy = x, y
            cmd = "l" if rel else "L"          # further pairs are line-to
        elif c == "L":
            nx, ny = num(), num()
            x, y = (x + nx, y + ny) if rel else (nx, ny)
            cur.append((x, y))
        elif c == "H":
            nx = num()
            x = x + nx if rel else nx
            cur.append((x, y))
        elif c == "V":
            ny = num()
            y = y + ny if rel else ny
            cur.append((x, y))
        elif c == "C":
            p = [num() for _ in range(6)]
            if rel:
                p = [p[0] + x, p[1] + y, p[2] + x, p[3] + y, p[4] + x, p[5] + y]
            for k in range(1, steps + 1):
                t = k / steps
                a, b, cc, dd = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
                cur.append((a * x + b * p[0] + cc * p[2] + dd * p[4], a * y + b * p[1] + cc * p[3] + dd * p[5]))
            x, y = p[4], p[5]
        else:
            raise SystemExit("unsupported path command " + cmd)
    if cur:
        subs.append(cur)
    return subs


def tf(transform):
    """'translate(a b) scale(s)' -> function on (x, y)."""
    if not transform:
        return lambda p: p
    tx = ty = 0.0
    sc = 1.0
    m = re.search(r"translate\(([-\d.]+)[ ,]+([-\d.]+)\)", transform)
    if m:
        tx, ty = float(m.group(1)), float(m.group(2))
    m = re.search(r"scale\(([-\d.]+)\)", transform)
    if m:
        sc = float(m.group(1))
    return lambda p: (p[0] * sc + tx, p[1] * sc + ty)


root = ET.parse(svg).getroot()                  # noqa: F821  (set with -rd)
NS = "{http://www.w3.org/2000/svg}"
vb = [float(v) for v in root.get("viewBox").split()]
unit_um = float(width_um) / vb[2]               # noqa: F821  micrometres per SVG unit

mark_subs, text_subs = [], []                   # lists of point lists, in SVG units


def walk(el, fns):
    fns = fns + [tf(el.get("transform"))] if el.tag == NS + "g" else fns
    if el.tag == NS + "path":
        for sp in flatten_path(el.get("d")):
            for f in reversed(fns):
                sp = [f(p) for p in sp]
            (text_subs if in_text[0] else mark_subs).append(sp)
    for ch in el:
        if ch.tag == NS + "g" and (ch.get("aria-label") or "").startswith(("Ensenada", "Flow")):
            in_text[0] = True
            walk(ch, fns)
            in_text[0] = False
        else:
            walk(ch, fns)


in_text = [False]
walk(root, [])
log("outlines: %d mark sub-paths, %d letter sub-paths" % (len(mark_subs), len(text_subs)))


def to_dbu(subs):
    # SVG y points down, layout y points up
    return [[pya.Point(int(round(px * unit_um * UM)), int(round(-py * unit_um * UM))) for px, py in sp] for sp in subs]


def region_evenodd(subs):
    reg = pya.Region()
    for pts in to_dbu(subs):
        if len(pts) >= 3:
            reg ^= pya.Region(pya.Polygon(pts))
    reg.merge()
    return reg


mark = pya.Region()
for pts in to_dbu(mark_subs):
    mark += pya.Region(pya.Polygon(pts))
mark.merge()
text = region_evenodd(text_subs)

# ---------------------------------------------------------------- checks
def small_holes(reg, max_area):
    # Region.with_area(0, x) does not filter the way it reads, so filter in Python
    out = pya.Region()
    for h in reg.holes().each():
        if h.area() < max_area:
            out.insert(h)
    return out


def markers(reg):
    return reg.width_check(CHECK).count(), reg.space_check(CHECK).count()


log("as drawn: letters %d width and %d space markers; mark %d width and %d space markers" % (markers(text) + markers(mark)))

# letters closer than 2.1 um (the font kerns 'o' and 'w' to 1.1 um) are moved apart; the rest of the line follows
MIN_LETTER_GAP = 2100
glyphs = sorted(text.each(), key=lambda g: g.bbox().left)
shift = 0
prev_right = None
spaced = pya.Region()
for g in glyphs:
    b = g.bbox()
    if prev_right is not None and b.left + shift - prev_right < MIN_LETTER_GAP and b.left >= prev_right - shift:
        shift += MIN_LETTER_GAP - (b.left + shift - prev_right)
    spaced.insert(g.moved(shift, 0))
    prev_right = b.right + shift
text = spaced
log("letters moved apart by %.2f um in total" % (shift / UM))

# ---------------------------------------------------------------- pixelate and clean
# Curved outlines cannot be made to pass the foundry's Euclidean width and spacing checks by rounding
# alone (two corners facing each other across a gap slip through), so the logo is drawn as a pixel
# grid: each pixel is 0.4 um, every part and every gap is made at least 4 pixels = 1.6 um wide, and
# all edges run along x or y. For such shapes the rules hold by construction.
PIX = 400
full = mark + text
full.merge()
bb0 = full.bbox()
x0 = bb0.left - bb0.left % PIX
y0 = bb0.bottom - bb0.bottom % PIX
pix = []
ny = (bb0.top - y0) // PIX + 1
for k in range(ny):
    yc = y0 + k * PIX + PIX // 2
    for pg in (full & pya.Region(pya.Box(bb0.left - PIX, yc, bb0.right + PIX, yc + 1))).each():
        b = pg.bbox()
        i0 = -((x0 - b.left) // PIX) if False else int(math.ceil((b.left - x0) / PIX - 0.5))
        i1 = int(math.floor((b.right - x0) / PIX - 0.5))
        if i1 >= i0:
            pix.append(pya.Box(x0 + i0 * PIX, y0 + k * PIX, x0 + (i1 + 1) * PIX, y0 + (k + 1) * PIX))
r = pya.Region(pix)
r.merge()
log("pixelated: %d polygons, %d holes" % (r.count(), r.holes().count()))
half = 2 * PIX                  # 0.8 um: squares of 1.6 um
for i in range(10):
    r = r.sized(half, 2).sized(-half, 2)            # closing with a 1.6 um square: gaps and notches
    r = r.sized(-half, 2).sized(half, 2)            # opening with a 1.6 um square: thin parts and tips
    r = r.with_area(4 * UM * UM + 1, 10 ** 18)
    r = r + small_holes(r, 2 * UM * UM)
    r.merge()
    nw, ns = markers(r)
    log("round %d: %d polygons, %d holes, %d width and %d space markers" % (i, r.count(), r.holes().count(), nw, ns))
    if nw == 0 and ns == 0:
        break
    # remaining pairs are corners that face each other diagonally: fill the square around each pair
    bad = (r.width_check(CHECK).polygons(0) + r.space_check(CHECK).polygons(0)).merged()
    patch = pya.Region()
    for pg in bad.each():
        bx = pg.bbox().enlarged(PIX, PIX)
        patch.insert(pya.Box(bx.left - bx.left % PIX, bx.bottom - bx.bottom % PIX,
                             bx.right + (-bx.right) % PIX, bx.top + (-bx.top) % PIX))
    r = r + patch
    r.merge()
else:
    raise SystemExit("could not clean the drawing in 10 rounds")

# ---------------------------------------------------------------- combine, snap, check
r = r.snapped(5, 5)
r.merge()
r = r.with_area(4 * UM * UM + 1, 10 ** 18)
bad_w, bad_s = r.width_check(1600), r.space_check(1600)
holes_small = small_holes(r, 140000).count()
log("final: %d polygons, %d width, %d space, %d tiny holes" % (r.count(), bad_w.count(), bad_s.count(), holes_small))
for ep in list(bad_w.each())[:8] + list(bad_s.each())[:8]:
    log("  marker %s" % ep.to_s())
if bad_w.count() or bad_s.count() or holes_small:
    raise SystemExit("the drawing breaks a met5 rule; see the markers above")

# ---------------------------------------------------------------- place it: centre the ink on (cx, cy)
bb = r.bbox()
dx = int(round(float(cx_um) * UM - (bb.left + bb.right) / 2.0))    # noqa: F821
dy = int(round(float(cy_um) * UM - (bb.bottom + bb.top) / 2.0))    # noqa: F821
dx -= dx % 5
dy -= dy % 5
r = r.transformed(pya.ICplxTrans(1.0, 0, False, dx, dy))

layout = pya.Layout()
layout.read(src)                # noqa: F821
top = layout.top_cell()
assert abs(layout.dbu - 0.001) < 1e-9, "the script assumes a 1 nm database unit"
m5_old = pya.Region(top.begin_shapes_rec(layout.layer(*MET5))).merged()
m4 = pya.Region(top.begin_shapes_rec(layout.layer(*MET4))).merged()
assert r.sized(STRAP_GAP).interacting(m5_old).is_empty(), "logo is too close to a met5 strap"
core = pya.Box(5520, 10880, 179860, 184960)
bb = r.bbox()
assert core.contains(bb.p1) and core.contains(bb.p2), "logo leaves the core area"

for p in r.each():
    top.shapes(layout.layer(*MET5)).insert(p)
layout.write(out)               # noqa: F821

rep = {
    "bbox_um": [bb.left / UM, bb.bottom / UM, bb.right / UM, bb.top / UM],
    "polygons": r.count(),
    "area_um2": r.area() / UM / UM,
    "met4_um2_under_logo": (r & m4).area() / UM / UM,
    "met4_shapes_under_logo": m4.interacting(r).count(),
}
print(json.dumps(rep))
if report:                      # noqa: F821
    json.dump(rep, open(report, "w"), indent=1)
