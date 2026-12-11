"""Phone stand (phone-stand). Sample model.py: how to write the model and its design-intent comments.

Purpose:
  Holds a phone (with case, up to 11 mm thick) on a desk, upright or in landscape, for video calls and watching videos.
  The charging cable must reach the phone while it stands.

Key decisions:
  - Parts: base / backrest / front lip / support rib, plus a cable slot as a location label. All in one print_group:
    a single piece is stiffer than a glued assembly and needs no assembly.
  - Print orientation: bottom of the base down, no rotation. The 80×72 mm base gives a large bed contact, and every other
    face is vertical or leans less than 45°, so it prints without supports.
  - Printer: any FDM printer with a 0.4 mm nozzle, PLA.

Reusable know-how:
  - Phone gap = phone thickness + 1 mm. The 20° backrest leans the phone back onto it, so no tighter fit is needed.
  - A backrest tilted 20° prints without supports (well under 45°). Over 45° would need supports or another orientation.
  - The base reaches 9 mm in front of the lip so the stand does not tip forward when the screen is tapped.
  - A triangular rib behind the backrest stops it flexing with a 6 mm plate; a thicker backrest alone uses more filament.
  - A slot cut through the front lip lets the cable pass without lifting the phone.

Labels and comments here are in English (lang="en"). For a Japanese-speaking user, write them in Japanese and set lang="ja".
Basis tags: [measured] measured by the user, [user] the user's choice, [rule] printability rule, [calibrated] from the
printer's fit test, [derived] computed, [assumed] not yet confirmed.
"""
import math

from build123d import Align, Box, Plane, Polygon, Pos, Rot, extrude
from p3d import LabeledModel  # run as PYTHONPATH=<runtime> <python> model.py

# ---- Parameters: value, reason, requirement ID, basis tag ----
BASE_W = 80.0      # wider than the backrest by 5 mm per side so it does not tip sideways      R1 [user]
BASE_D = 72.0      # deep enough to reach in front of the lip and behind the rib, against tipping  R1 [derived]
BASE_T = 6.0       # stiff enough not to flex under the phone; a thin wide plate is also more likely to warp  [rule]
BASE_FRONT = -22.0                           # Y of the base's front edge: 9 mm in front of the lip's front face (-13)  [derived]
BACK_W = 70.0      # a little narrower than a phone in landscape (~75 mm high) so the side buttons stay free  R2 [measured]
BACK_H = 100.0     # supports the phone up to about two thirds of its height in portrait  R2 [user]
BACK_T = 6.0       # 15 lines with a 0.4 mm nozzle; with the rib behind it, it does not flex  [rule]
BACK_TILT = 20.0   # comfortable viewing angle on a desk; also under 45°, so no supports  R3 [user]
BACK_Y = 5.0       # Y of the backrest's front face at its root; keeps the phone's weight over the base  [derived]
PHONE_GAP = 12.0   # phone with case 11 mm + 1 mm so it drops in easily  R4 [measured]
LIP_H = 14.0       # high enough to hold the phone's bottom edge, low enough not to cover the screen  R4 [user]
LIP_T = 6.0        # same as the walls; takes the push when the screen is tapped  [rule]
LIP_Y = BACK_Y - PHONE_GAP                   # Y of the lip's back face  [derived]
RIB_T = 8.0        # wider than the walls because it carries the backrest's load  [rule]
SLOT_W = 16.0      # USB-C plug overmold ~12 mm + room to guide the cable in  R5 [measured]
EMBED = 1.0        # parts overlap by this much so they fuse into one solid when sliced  [rule]

MIN = (Align.CENTER, Align.MIN, Align.MIN)

m = LabeledModel("phone-stand", title="Phone stand", lang="en")

base = Pos(0, BASE_FRONT, 0) * Box(BASE_W, BASE_D, BASE_T, align=MIN)
m.add_part("base", "Base", base, description="Plate that sits on the bed",
           key_dims={"width": BASE_W, "depth": BASE_D, "thickness": BASE_T}, requirements=["R1"])

# Backrest: a flat plate tilted back about its bottom edge. A curved back was considered but dropped:
# a flat plate prints cleaner and the phone rests on only two lines anyway.
back = Box(BACK_W, BACK_T, BACK_H + EMBED, align=MIN)
back = Pos(0, BACK_Y, BASE_T - EMBED) * Rot(-BACK_TILT, 0, 0) * back
m.add_part("backrest", "Backrest", back, description="Plate that supports the back of the phone",
           key_dims={"height": BACK_H, "tilt": f"{BACK_TILT:g}° backward"}, requirements=["R2", "R3"])

# Front lip: same width as the backrest so a landscape phone is held along its whole bottom edge.
lip = Pos(0, LIP_Y - LIP_T, BASE_T - EMBED) * Box(BACK_W, LIP_T, LIP_H + EMBED, align=MIN)
m.add_part("front_lip", "Front lip", lip, description="Stops the bottom edge of the phone from sliding",
           key_dims={"height": LIP_H, "gap to backrest": PHONE_GAP}, requirements=["R4"])

# Support rib: a triangle in the middle behind the backrest, 55 mm high. Its sloped edge faces up and its
# underside is the base, so it needs no support. Two side ribs would look neater but block the cable at the back.
t = math.tan(math.radians(BACK_TILT))
rear0 = BACK_Y + BACK_T / math.cos(math.radians(BACK_TILT))
tri = Polygon((rear0 - 2, BASE_T - EMBED), (BASE_FRONT + BASE_D - 2, BASE_T - EMBED),
              (rear0 - 2 + 55 * t, BASE_T + 55), align=None)
rib = extrude(Plane.YZ * tri, amount=RIB_T / 2, both=True)
m.add_part("rib", "Support rib", rib, description="Triangular brace behind the backrest")

# Cable slot: cut through the front lip only, starting 2 mm above the base so the lip still holds the phone's
# corners on both sides. Open at the top, so there is no bridge to print.
m.add_cut(Pos(0, LIP_Y - LIP_T / 2, BASE_T + 2) * Box(SLOT_W, LIP_T + 2, LIP_H + 2,
                                                       align=(Align.CENTER, Align.CENTER, Align.MIN)),
          parts=["front_lip"])
m.add_feature("cable_slot", "Cable slot", (0, LIP_Y - LIP_T / 2, BASE_T + 2),
              description=f"{SLOT_W:g} mm wide slot", requirements=["R5"])

# Print orientation: as used. Lying it on its back would make the backrest stronger along the layers, but the lip
# and rib would then need supports; the load here is small, so as used wins.
# No set_print_settings: the slicer's default walls and infill are enough for a phone's weight.
m.set_print_orientation(rotation_deg=(0, 0, 0), bed_face="bottom of the base")
m.print_note = "Print with the bottom of the base down. The back of the backrest is under 45°, so no support is expected"

if __name__ == "__main__":
    import json
    print(json.dumps(m.build(__file__), ensure_ascii=False, indent=2))
