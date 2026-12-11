"""Fit test (fit-test). Test piece that measures how tightly this printer fits printed parts together.

Purpose:
  Find the clearance per side that gives a press fit, a sliding fit and a free fit on this printer, nozzle and
  material, so later models with parts that fit together use the printer's real values instead of a generic range.
  Also gives caliper reference sizes for dimensional accuracy (plate 118 × 34 × 6 mm, pegs 8 mm across).

Key decisions:
  - Pieces: a hole plate and two pegs (round and square), three print_groups. One peg per shape is tried in all
    eight holes, so the only thing that changes from hole to hole is the drawn clearance.
  - Holes: numbered 1-8, wider than the peg by 0.00 / 0.05 / 0.10 / 0.15 / 0.20 / 0.25 / 0.30 / 0.40 mm per side
    (p3d.calibration.SERIES_MM). A round row tests pins and holes; a square row tests flat faces (tabs, slots, lids).
  - Print orientation: everything flat on the bed as drawn. Holes and pegs stand upright like most fits in real models,
    and the fit is judged across the layers, where printers are least accurate.
  - Printer: the printer this folder uses (printer.json), its usual nozzle and material, preset slicer settings.

Reusable know-how:
  - Every hole edge is chamfered 0.4 mm: the first layers spread a little (elephant foot) and would close the bottom of
    a hole; the chamfer keeps that from deciding the fit. Real models with fits should do the same on bed-side edges.
  - The square peg's upright edges are chamfered 0.5 mm because printed inside corners come out rounded; the fit is then
    decided by the flat faces.
  - Pegs stand on a 12 mm flange: it gives bed contact for a thin peg and stops the peg in the hole.
  - Hole numbers are engraved as 7-segment digits from boxes, so no font is needed.

Copy this file as is into the fit test folder and set LANG to the conversation language (labels below are in English
and Japanese; for another language, translate the LABELS entries). The sizes come from p3d.calibration so the test
piece and `p3d.calibration --record` always agree.
Basis tags: [rule] printability rule, [derived] computed, [assumed] not yet confirmed.
"""
import json
import math

from build123d import Align, Axis, Box, Cone, Cylinder, Pos, Rectangle, chamfer, extrude
from p3d import LabeledModel  # run as PYTHONPATH=<runtime> <python> model.py
from p3d.calibration import (CHAMFER_MM, DIGIT_Y_MM, FLANGE_MM, PEG_LEN_MM, PEG_MM, PITCH_MM, PLATE_MM, ROW_Y_MM,
                             SERIES_MM)

LANG = "en"   # "en" or "ja": the viewer language and the labels below

LABELS = {
    "en": {"title": "Fit test", "plate": "Hole plate", "peg_round": "Round peg", "peg_flat": "Square peg",
           "plate_desc": "Round holes in front, square holes behind; numbers 1-8 between the rows",
           "peg_round_desc": "Push the top end into each round hole from the numbered face",
           "peg_flat_desc": "Push the top end into each square hole from the numbered face",
           "hole": "Hole {n}: +{c:.2f} mm per side", "size": "size", "thickness": "thickness",
           "diameter": "diameter", "width": "width"},
    "ja": {"title": "はめあいテスト", "plate": "穴プレート", "peg_round": "丸ピン", "peg_flat": "角ピン",
           "plate_desc": "手前が丸穴、奥が角穴。列の間に番号 1〜8",
           "peg_round_desc": "上の端から、番号の面側で各丸穴に差し込む",
           "peg_flat_desc": "上の端から、番号の面側で各角穴に差し込む",
           "hole": "穴{n}: 片側 +{c:.2f} mm", "size": "大きさ", "thickness": "厚さ",
           "diameter": "直径", "width": "幅"},
}
L = LABELS[LANG]

# ---- Parameters: value, reason, basis tag ---------------------------------
PLATE_X, PLATE_Y, PLATE_T = PLATE_MM    # 118 × 34 × 6: room for 8 holes at 14 mm; 6 mm leaves 5.2 mm of fit
                                        # length between the chamfers, enough to feel play  [derived]
CH = CHAMFER_MM                         # 0.4: about two first layers of squish (elephant foot)  [rule]
CH_H = 0.5                              # chamfer height: 0.4 out over 0.5 up is 39° from upright, inside the 45°
                                        # overhang limit with room for the faceted cone  [rule]
TAPER = math.degrees(math.atan(CH / CH_H))   # the same slope for the square holes  [derived]
DIGIT_H, DIGIT_W, STROKE = 6.0, 3.6, 1.0   # stroke 2.5 lines with a 0.4 mm nozzle: readable, prints cleanly  [rule]
ENGRAVE = 0.6                           # 3 layers at 0.2 mm: deep enough to read, shallow enough not to weaken  [rule]
FLANGE_W, FLANGE_T = FLANGE_MM          # 12 × 2: bed contact > 100 mm² and a stop for the peg  [rule]
PEG_CH = 0.5                            # lead-in on the peg top and the square peg's upright edges  [rule]
FRONT = -PLATE_Y / 2                    # Y of the plate's front edge (front = -Y)  [derived]

MIN = (Align.CENTER, Align.CENTER, Align.MIN)

# 7-segment digits: (x, y, width, height) of each segment around the digit's center, digit height DIGIT_H.
_H, _W, _S = DIGIT_H, DIGIT_W, STROKE
SEGMENTS = {
    "a": (0, _H / 2 - _S / 2, _W, _S), "g": (0, 0, _W, _S), "d": (0, -_H / 2 + _S / 2, _W, _S),
    "f": (-_W / 2 + _S / 2, _H / 4, _S, _H / 2), "b": (_W / 2 - _S / 2, _H / 4, _S, _H / 2),
    "e": (-_W / 2 + _S / 2, -_H / 4, _S, _H / 2), "c": (_W / 2 - _S / 2, -_H / 4, _S, _H / 2),
}
DIGITS = {1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgecd", 7: "abc", 8: "abcdefg"}


def hole_x(i: int) -> float:
    return (i - (len(SERIES_MM) - 1) / 2) * PITCH_MM


def round_cutter(x: float, y: float, d: float):
    """Through hole of diameter d with chamfers CH wide and CH_H high on both faces."""
    r = d / 2
    hole = Pos(x, y, -1) * Cylinder(r, PLATE_T + 2, align=MIN)
    hole += Pos(x, y, -1) * Cone(r + CH * (1 + 1 / CH_H), r, CH_H + 1, align=MIN)
    hole += Pos(x, y, PLATE_T - CH_H) * Cone(r, r + CH * (1 + 1 / CH_H), CH_H + 1, align=MIN)
    return hole


def square_cutter(x: float, y: float, w: float):
    """Through square hole of width w with chamfers CH wide and CH_H high on both faces."""
    wide = w + 2 * CH * (1 + 1 / CH_H)          # the chamfer continued 1 mm past the face, so the cut is clean
    hole = Pos(x, y, -1) * Box(w, w, PLATE_T + 2, align=MIN)
    hole += Pos(x, y, -1) * extrude(Rectangle(wide, wide), amount=CH_H + 1, taper=TAPER)
    hole += Pos(x, y, PLATE_T + 1) * extrude(Rectangle(wide, wide), amount=-(CH_H + 1), taper=TAPER)
    return hole


def digit(n: int, x: float, y: float):
    """Engraving cutter for digit n, read from the front."""
    cut = None
    for s in DIGITS[n]:
        sx, sy, sw, sh = SEGMENTS[s]
        box = Pos(x + sx, y + sy, PLATE_T - ENGRAVE) * Box(sw, sh, ENGRAVE + 1, align=MIN)
        cut = box if cut is None else cut + box
    return cut


m = LabeledModel("fit-test", title=L["title"], lang=LANG)

# ---- Hole plate -------------------------------------------------------------
plate = Box(PLATE_X, PLATE_Y, PLATE_T, align=MIN)
m.add_part("plate", L["plate"], plate, description=L["plate_desc"], print_group="plate",
           key_dims={L["size"]: f"{PLATE_X:g} × {PLATE_Y:g}", L["thickness"]: PLATE_T})
for i, c in enumerate(SERIES_MM):
    x = hole_x(i)
    m.add_cut(round_cutter(x, FRONT + ROW_Y_MM["round"], PEG_MM + 2 * c), parts=["plate"])
    m.add_cut(square_cutter(x, FRONT + ROW_Y_MM["flat"], PEG_MM + 2 * c), parts=["plate"])
    m.add_cut(digit(i + 1, x, FRONT + DIGIT_Y_MM), parts=["plate"])
    m.add_feature(f"hole_{i + 1}", L["hole"].format(n=i + 1, c=c), (x, FRONT + DIGIT_Y_MM, PLATE_T))

# ---- Pegs -------------------------------------------------------------------
# Drawn exactly PEG_MM across: the holes carry all of the clearance, so a hole's number reads straight off as the
# clearance per side. Placed in front of the plate in the design pose; build() lays them out on the bed.
PEG_Y = FRONT - 20
shaft = Cylinder(PEG_MM / 2, PEG_LEN_MM, align=MIN)
shaft = chamfer(shaft.edges().group_by()[-1], PEG_CH)          # lead-in at the top end
peg_round = Pos(-15, PEG_Y, 0) * (Cylinder(FLANGE_W / 2, FLANGE_T, align=MIN)
                                  + Pos(0, 0, FLANGE_T - 0.01) * shaft)
m.add_part("peg_round", L["peg_round"], peg_round, description=L["peg_round_desc"], print_group="peg_round",
           key_dims={L["diameter"]: PEG_MM})

sq = Box(PEG_MM, PEG_MM, PEG_LEN_MM, align=MIN)
sq = chamfer(sq.edges().filter_by(Axis.Z), PEG_CH)   # upright edges
sq = chamfer(sq.edges().group_by()[-1], PEG_CH)                                     # lead-in at the top end
peg_flat = Pos(15, PEG_Y, 0) * (Box(FLANGE_W, FLANGE_W, FLANGE_T, align=MIN) + Pos(0, 0, FLANGE_T - 0.01) * sq)
m.add_part("peg_flat", L["peg_flat"], peg_flat, description=L["peg_flat_desc"], print_group="peg_flat",
           key_dims={L["width"]: PEG_MM})

# ---- Print orientation ------------------------------------------------------
# As drawn: the plate's numbered face up, pegs standing on their flanges, so holes and pegs are both upright.
for g in ("plate", "peg_round", "peg_flat"):
    m.set_object_label(g, L[g])
    m.set_print_orientation(rotation_deg=(0, 0, 0), bed_face="bottom", group=g)

if __name__ == "__main__":
    print(json.dumps(m.build(__file__), ensure_ascii=False, indent=2))
