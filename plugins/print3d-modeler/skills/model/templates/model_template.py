"""<model name> (<model-slug>)

Purpose:
  <what it is, where and how it is used; the object it holds or fits and that object's size>

Key decisions:
  - Parts and pieces: <how it is split, and why>
  - Print orientation: <which face goes down, and why>
  - Printer: <printer, nozzle, material assumed>

Reusable know-how:
  - <what to copy or watch out for when designing something similar: values that worked,
    a shape that avoided supports, a review finding and its fix, an option the user turned down and why>

Run: PYTHONPATH=<runtime> <python> model.py
Coordinates: up = +Z (Z=0 is the bed), front = -Y, right = +X, millimeters. Build the model as it is used.
Write the title, labels, descriptions, key_dims names and the comments in the user's language, and set lang to match.
Comments say WHY, not what (see "Design-intent comments in model.py" in modeling-conventions).
Basis tags: [measured] [user] [rule] [calibrated] [derived] [assumed]
"""
import json

from build123d import *  # noqa: F403
from p3d import LabeledModel  # the runtime is on PYTHONPATH (see "Run" above)

# ---- Parameters: value, reason, requirement ID, basis tag -----------------
# WIDTH = 80.0     # <why this value> R1 [measured]
EMBED = 1.0        # overlap between parts so they fuse into one solid when sliced [rule]

m = LabeledModel("<model-slug>", title="<model name>", lang="<en|ja>")

# ---- Filaments (multi-color only; leave out for one color) ---------------
# m.add_filament("body", color="#F2F2F2", material="PLA", label="Body (white)")
# m.add_filament("text", color="#1A1A1A", label="Letters (black)")   # material not decided yet

# ---- Parts ---------------------------------------------------------------
# <why this part is shaped this way; the alternative that was dropped, if any>
# part = Box(..., align=(Align.CENTER, Align.CENTER, Align.MIN))
# m.add_part("base", "Base", part, description="…", key_dims={"width": 80}, requirements=["R1"])
# multi-color: add filament="body" to each part; add colored details after the part they sit in (later parts win)

# ---- Location labels and cuts --------------------------------------------
# <why the cut is here and sized like this>
# m.add_cut(Pos(...) * Cylinder(...), parts=["base"])
# m.add_feature("screw_hole", "Screw hole", (x, y, z), description="Ø3.4 for M3")

# ---- Print orientation and print settings --------------------------------
# <why this face goes down; why each slicer setting>
m.set_print_orientation(rotation_deg=(0, 0, 0), bed_face="<which face goes down>")
m.print_note = ""

if __name__ == "__main__":
    print(json.dumps(m.build(__file__), ensure_ascii=False, indent=2))
