# Make the small GDS files the 3D shots need: windows cropped out of the chip, and single standard cells.
# klayout -zz -r prep_gds.py -rd chip=<top.gds> -rd lib=<sky130_fd_sc_hd.gds> -rd spec=shots.json -rd outdir=<dir>
#
# Cropping the polygons (instead of clipping in the viewer) keeps every cut shape a closed solid.
import json
import os

import pya

g = globals()
spec = json.load(open(g["spec"]))

src = pya.Layout()
src.read(g["chip"])
top = src.top_cell()
for name, (x0, y0, x1, y1) in spec["crops"].items():
    out = pya.Layout()
    out.dbu = src.dbu
    cell = out.create_cell(name)
    for index in src.layer_indexes():
        info = src.get_info(index)
        # Where volumes overlap in the sky130 stack (substrate, n-well, diffusion), let the inner one stick out
        # by a few nanometres so the cut face shows it instead of flickering between colours.
        lift = {(64, 20): 0.01, (65, 20): 0.02}.get((info.layer, info.datatype), 0.0)
        window = pya.Region(pya.DBox(x0, y0 - lift, x1, y1).to_itype(src.dbu))
        region = pya.Region(top.begin_shapes_rec(index)) & window
        if not region.is_empty():
            cell.shapes(out.layer(info)).insert(region.merged())
    out.write(os.path.join(g["outdir"], name + ".gds"))
    print("crop", name, x0, y0, x1, y1)

stdcells = pya.Layout()
stdcells.read(g["lib"])
for name in spec["cells"]:
    cell = stdcells.cell(name)
    assert cell is not None, "no such cell: " + name
    opt = pya.SaveLayoutOptions()
    opt.clear_cells()
    opt.add_cell(cell.cell_index())
    stdcells.write(os.path.join(g["outdir"], name.split("__")[-1] + ".gds"), opt)
    print("cell", name)
