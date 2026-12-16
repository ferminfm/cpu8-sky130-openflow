# SPDX-License-Identifier: Apache-2.0
# Top view of the chip with TinyTapeout's render settings and layer colours.
# Modified from scripts/render.py in https://github.com/TinyTapeout/tinytapeout-chip-renders
# Copyright (C) 2024 Tiny Tapeout LTD, author Uri Shaked. Changes: draws one GDS file, KLayout macro interface.
# klayout -zz -r render_2d.py -rd gds=<top.gds> -rd lyp=<their sky130A.lyp> -rd out=<png>
import pya

g = globals()
HIDE = {"areaid.standardc", "areaid.lowTapDensity"}
width = int(g.get("width", "2000"))

lv = pya.LayoutView()
lv.load_layout(g["gds"])
lv.max_hier()
lv.load_layer_props(g["lyp"])
lv.set_config("background-color", "#ffffff")
lv.set_config("grid-visible", "false")
lv.set_config("text-visible", "false")

bbox = None
for layer in lv.each_layer():
    name = layer.name.split("-")[0].strip() if "-" in layer.name else ""  # unnamed entries are the fill layers
    if name == "prBoundary.boundary":
        bbox = layer.bbox()
        layer.visible = True
    else:
        layer.visible = name != "" and name not in HIDE
lv.set_config("inst-visible", "false")
assert bbox is not None, "no prBoundary layer"
lv.zoom_box(bbox)
height = int(round(width * bbox.height() / bbox.width()))
lv.save_image_with_options(g["out"], width, height, 0, 2, 0, bbox, False)  # 0 = line width default, 2x oversampling
print("saved", g["out"], width, height)
