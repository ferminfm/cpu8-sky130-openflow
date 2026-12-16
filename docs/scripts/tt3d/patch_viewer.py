#!/usr/bin/env python3
"""Expose the TinyTapeout GDS viewer's camera and scene to the screenshot script.

Applied to a throw-away clone of https://github.com/TinyTapeout/tinytapeout_gds_viewer (Apache-2.0).
It only adds hooks: geometry, materials, colours, lights and the sky130A layer stack stay upstream's.
"""
import pathlib
import sys

MARK = "// cpu8 render hook"
path = pathlib.Path(sys.argv[1]) / "src" / "viewer.js"
src = path.read_text()
if MARK in src:
    sys.exit(0)

ready = "initWindowEvents();\n"
assert src.count(ready) == 1, "viewer.js changed: ready point not found once"
src = src.replace(ready, ready + "    window.__ttReady = true;\n")
src += f"""
{MARK}
window.__tt = {{
  THREE,
  GDS,
  get camera() {{ return camera; }},
  get controls() {{ return cameraControls; }},
  get renderer() {{ return renderer; }},
  get scene() {{ return scene; }},
  get animating() {{ return cameraAnimmation.animate; }},
  get separation() {{ return experimental_separate_layers_level; }},
  setSeparation(v) {{ experimental_separate_layers_target = v; }},
}};
"""
path.write_text(src)
