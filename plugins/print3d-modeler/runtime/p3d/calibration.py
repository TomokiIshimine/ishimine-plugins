"""Fit test: measure how tightly the user's printer fits printed parts together, and remember it per printer.

    python -m p3d.calibration --series
        the test piece's hole series and nominal sizes (JSON)
    python -m p3d.calibration --partdown PROJECT_DIR [--lang en|ja]
        write the test piece as a Claude 3D Builds design (plate.part.txt, peg_round.part.txt, peg_flat.part.txt,
        main.asm.txt) into PROJECT_DIR, the project/ folder of a new 3D Builds design
    python -m p3d.calibration --pin TEST_DIR [--profile ID] [--material M] [--nozzle N]
        fix the printer, nozzle and material the test is printed with: writes TEST_DIR/printer.json with the
        printer's latest saved settings (printers.json) plus the given changes. The printer is --profile, else the
        one already pinned there, else the one that applies to TEST_DIR ({"profile": "<id>"} there picks one)
    python -m p3d.calibration --record TEST_DIR --round CLASSES --flat CLASSES
                              [--measured plate_x=118.1,plate_y=33.9,plate_z=6.02,peg_round=7.96,peg_flat=7.98]
                              [--date YYYY-MM-DD]
        turn the user's report into fit clearances and save them with the printer (printers.json)

The test piece (written by --partdown from the constants below, so the holes printed and the series --record reads
cannot drift apart) is a plate with a row of
round holes and a row of square holes, numbered 1-8, each wider than the pegs by SERIES_MM per side, plus one round
and one square peg drawn exactly PEG_MM across. Holes and pegs print standing up, like most fits in real models, and
their bed-side edges are chamfered so the first-layer squish does not decide the result.

CLASSES lists one word per hole, holes 1-8 in order, for pushing the peg in from the numbered (top) face:
  none   the peg does not go in
  tight  goes in only with force (a press fit)
  snug   goes in by hand and sits without play (a sliding fit)
  loose  goes in freely and wobbles (a free fit)

The fit clearances per side (separately for round and flat fits) are the smallest hole clearance where the peg is at
least tight (`press`), at least snug (`slide`) and loose (`free`); with no snug hole, `slide` is estimated between the
last tight and the first loose hole (or the first loose one) and a warning says so, always keeping press <= slide <=
free. `clearance_mm` [press, free] becomes the range that gaps measured in 3D Builds are checked against.

The printer is the one pinned in TEST_DIR/printer.json by `--pin` when the test was made, so switching printers or
materials before the results come back cannot file them under the wrong setup. The result goes into printers.json in
TEST_DIR's parent (print3d/) and in the plugin data folder, under that printer's profile id, and into
TEST_DIR/calibration.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

from .files import read_json, write_json
from .printer import DEFAULT, PRINTER_JSON, check_profile_id, find_printer_cfg, load_library, load_printer, \
    profile_id, resolve, save_calibration

TEST_ID = "fit-test-1"
SERIES_MM = (0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40)   # hole clearance per side, holes 1-8
PEG_MM = 8.0                                                   # peg diameter / square peg width
PITCH_MM = 14.0                                                # hole spacing along X
PLATE_MM = (len(SERIES_MM) * PITCH_MM + 6.0, 34.0, 6.0)        # plate X × Y × Z (118 × 34 × 6)
ROW_Y_MM = {"round": 8.0, "flat": 26.0}                        # hole row centers from the plate's front edge
DIGIT_Y_MM = 17.0                                              # hole numbers between the rows
CHAMFER_MM = 0.4                                               # chamfer on hole edges (both faces), out
CHAMFER_H_MM = 0.5                                             # and up: 39° from upright
PEG_LEN_MM = 10.0                                              # peg shaft length (above its flange)
FLANGE_MM = (12.0, 2.0)                                        # peg flange width / height (stop and bed contact)

CLASSES = ("none", "tight", "snug", "loose")
ALIASES = {"no": "none", "x": "none", "-": "none", "force": "tight", "press": "tight", "ok": "snug",
           "slide": "snug", "free": "loose", "wobble": "loose", "play": "loose"}
SHAPES = ("round", "flat")
MEASURED_KEYS = ("plate_x", "plate_y", "plate_z", "peg_round", "peg_flat")


def series() -> dict:
    return {"test": TEST_ID, "series_mm": list(SERIES_MM), "peg_mm": PEG_MM, "plate_mm": list(PLATE_MM),
            "holes": [{"number": i + 1, "clearance_mm": c, "round_hole_mm": round(PEG_MM + 2 * c, 2),
                       "flat_hole_mm": round(PEG_MM + 2 * c, 2)} for i, c in enumerate(SERIES_MM)],
            "classes": list(CLASSES)}


# --------------------------------------------------------------------- the test piece as a 3D Builds design
PARTDOWN_LABELS = {
    "en": {"title": "Fit test", "plate": "Hole plate", "peg_round": "Round peg", "peg_flat": "Square peg",
           "why_holes": "hole n is wider than the peg by the series value per side (p3d.calibration.SERIES_MM)",
           "why_chamfer": "0.4 mm chamfers on both faces (39° from upright), so the first-layer squish does not decide the fit"},
    "ja": {"title": "はめあいテスト", "plate": "穴プレート", "peg_round": "丸ピン", "peg_flat": "角ピン",
           "why_holes": "穴 n はピンより片側 SERIES_MM の値だけ広い（p3d.calibration.SERIES_MM）",
           "why_chamfer": "両面に 0.4 mm の面取り（垂直から 39°）。1 層目のつぶれではめあいが決まらないように"},
}


def _n(v: float) -> str:
    return f"{round(v, 3):g}"


def partdown_files(lang: str = "en") -> dict[str, str]:
    """The fit test as Partdown files for a 3D Builds project: {file name: text}. Sizes come from the constants above.

    The plate lies flat with the numbered face up; each peg stands on its flange. Holes and pegs are upright, like
    most fits in real models, so the fit is judged across the layers, where printers are least accurate."""
    L = PARTDOWN_LABELS.get(lang, PARTDOWN_LABELS["en"])
    px, py, pt = PLATE_MM
    front = -py / 2
    xs = [(i - (len(SERIES_MM) - 1) / 2) * PITCH_MM for i in range(len(SERIES_MM))]
    yr, yf, yd = front + ROW_Y_MM["round"], front + ROW_Y_MM["flat"], front + DIGIT_Y_MM
    ch = CHAMFER_MM
    # the chamfer's cone: CHAMFER_MM out over CHAMFER_H_MM up, 39° from upright, inside the 45° overhang limit on the bed
    cs_angle = 2 * math.degrees(math.atan(ch / CHAMFER_H_MM))
    lines = [
        "partdown 2",
        f'part "{L["plate"]}" {{',
        '  material "PLA"',
        '  color "#e9e4d8"',
        "  made by print",
        f"  // why: {L['why_holes']}",
        f"  // why: {L['why_chamfer']}",
        f"  sketch plan on xy {{ outline = rect({_n(px)}, {_n(py)}) }}",
        f"  plate = extrude(plan, {_n(pt)})",
    ]
    for i, (x, c) in enumerate(zip(xs, SERIES_MM)):
        d = PEG_MM + 2 * c
        k = i + 1
        lines += [
            f"  // hole {k}: +{c:.2f} mm per side",
            f"  round_{k} = hole(plate.end, at: [{_n(x)}, {_n(yr)}], d: {_n(d)}, countersink_d: {_n(d + 2 * ch)}, "
            f"countersink_angle: {_n(cs_angle)} deg)",
            f"  round_{k}_bed = hole(plate.start, at: [{_n(x)}, {_n(-yr)}], d: {_n(d)}, countersink_d: {_n(d + 2 * ch)}, "
            f"countersink_angle: {_n(cs_angle)} deg)",
            f"  sketch square_{k}_plan on plate.end {{ outline = rect({_n(d)}, {_n(d)}, center: [{_n(x)}, {_n(yf)}]) }}",
            f"  square_{k} = cut(square_{k}_plan)",
            f"  square_{k}_top = chamfer(edges(square_{k}.walls, plate.end), [{_n(ch)}, {_n(CHAMFER_H_MM)}], along: plate.end)",
            f"  square_{k}_bed = chamfer(edges(square_{k}.walls, plate.start), [{_n(ch)}, {_n(CHAMFER_H_MM)}], "
            "along: plate.start)",
            f"  sketch digit_{k}_plan on plate.end {{ label = text(\"{k}\", height: 6, font: sans, at: [{_n(x)}, {_n(yd)}], "
            "align: center) }",
            f"  digit_{k} = cut(digit_{k}_plan, depth: 0.6)",
        ]
    lines += [
        f"  frame peg_round_spot = place(origin: [-15, {_n(front - 20)}, 0], z: [0, 0, 1])",
        f"  frame peg_flat_spot = place(origin: [15, {_n(front - 20)}, 0], z: [0, 0, 1])",
        "  frame print_bed = place(plate.start, at: [0, 0])",
        "}",
    ]
    fw, ft = FLANGE_MM
    peg = {}
    for key, outline_flange, outline_shaft in (
            ("peg_round", f"circle(d: {_n(fw)})", f"circle(d: {_n(PEG_MM)})"),
            ("peg_flat", f"rect({_n(fw)}, {_n(fw)})", f"rect({_n(PEG_MM)}, {_n(PEG_MM)})")):
        body = [
            "partdown 2",
            f'part "{L[key]}" {{',
            '  material "PLA"',
            '  color "#d97757"',
            "  made by print",
            "  // why: drawn exactly the peg size; the holes carry all of the clearance",
            f"  sketch flange_plan on xy {{ outline = {outline_flange} }}",
            f"  flange = extrude(flange_plan, {_n(ft)})",
            f"  sketch shaft_plan on flange.end {{ outline = {outline_shaft} }}",
            f"  shaft = extrude(shaft_plan, {_n(PEG_LEN_MM)})",
        ]
        if key == "peg_flat":
            body.append("  // why: printed inside corners come out round, so the flat faces decide the fit")
            body.append("  corners = chamfer(edges(shaft, vertical), 0.5)")
        body += [
            "  lead_in = chamfer(edges(shaft.end), 0.5)",
            "  frame foot = place(flange.start, at: [0, 0])",
            "  frame print_bed = place(flange.start, at: [0, 0])",
            "}",
        ]
        peg[key] = "\n".join(body) + "\n"
    asm = "\n".join([
        "partdown 2",
        f'assembly "{L["title"]}" {{',
        '  use plate = part("plate.part")',
        '  use peg_round = part("peg_round.part")',
        '  use peg_flat = part("peg_flat.part")',
        "  joint round_spot = fixed(plate.peg_round_spot, peg_round.foot)",
        "  joint flat_spot = fixed(plate.peg_flat_spot, peg_flat.foot)",
        "}",
    ]) + "\n"
    return {"plate.part.txt": "\n".join(lines) + "\n", "peg_round.part.txt": peg["peg_round"],
            "peg_flat.part.txt": peg["peg_flat"], "main.asm.txt": asm}


def write_partdown(project: Path, lang: str = "en") -> dict:
    project = Path(project)
    project.mkdir(parents=True, exist_ok=True)
    files = partdown_files(lang)
    for name, text in files.items():
        (project / name).write_text(text, encoding="utf-8")
    return {"project": str(project), "files": sorted(files), **series()}


def parse_classes(text: str) -> list[str]:
    words = [w.strip().lower() for w in text.replace(";", ",").replace(" ", ",").split(",") if w.strip()]
    out = [ALIASES.get(w, w) for w in words]
    bad = [w for w in out if w not in CLASSES]
    if bad:
        raise ValueError(f"unknown result {bad[0]!r}: use one of {', '.join(CLASSES)} for each hole")
    if len(out) != len(SERIES_MM):
        raise ValueError(f"give one result per hole ({len(SERIES_MM)} holes, holes 1-{len(SERIES_MM)} in order), "
                         f"got {len(out)}")
    return out


def parse_measured(text: str | None) -> dict:
    if not text:
        return {}
    out = {}
    for item in text.split(","):
        if not item.strip():
            continue
        key, _, val = item.partition("=")
        key = key.strip()
        if key not in MEASURED_KEYS:
            raise ValueError(f"unknown measurement {key!r}: use {', '.join(MEASURED_KEYS)}")
        out[key] = float(val)
    return out


def fit_from_classes(classes: list[str], shape: str) -> tuple[dict, list[str]]:
    """Press / slide / free clearance per side from the results of holes 1-8 (one shape)."""
    rank = [CLASSES.index(c) for c in classes]
    warnings = []
    mono = []
    for i, r in enumerate(rank):
        if mono and r < mono[-1]:
            warnings.append(f"{shape}: hole {i + 1} ({classes[i]}) is tighter than a smaller hole before it; "
                            f"read as {CLASSES[mono[-1]]} (recheck that hole if the values look off)")
        mono.append(max(r, mono[-1]) if mono else r)

    def first(level: int):
        for c, r in zip(SERIES_MM, mono):
            if r >= level:
                return c
        return None

    press, free = first(1), first(3)
    slide = first(2)
    if slide is not None and slide == free:     # no snug hole: the sliding fit lies between tight and loose
        i = SERIES_MM.index(free)
        if i > 0 and mono[i - 1] == 1:
            slide = round((SERIES_MM[i - 1] + free) / 2, 3)   # halfway between the last tight hole and the first loose
            how = f"halfway between hole {i} (tight) and hole {i + 1} (loose)"
        else:
            how = f"the first loose hole (hole {i + 1}), since no hole before it took the peg"
        warnings.append(f"{shape}: no hole was snug, so the sliding fit {slide:.3f} mm is estimated as {how}, not "
                        f"measured")
    if slide is None and press is not None:
        warnings.append(f"{shape}: no hole was snug or loose, so the sliding fit needs more than "
                        f"{SERIES_MM[-1]:.2f} mm per side")
    if press is None:
        warnings.append(f"{shape}: the peg went into no hole, so this printer needs more than "
                        f"{SERIES_MM[-1]:.2f} mm per side; check the slicer's flow and XY compensation first")
    elif mono[0] >= 2:
        warnings.append(f"{shape}: even hole 1 (0.00 mm) was {classes[0]}: the printer makes holes bigger or pegs "
                        f"smaller than drawn, so the real limit is below 0.00 mm (a press fit needs interference)")
    if press is not None and free is None:
        warnings.append(f"{shape}: no hole was loose, so a free fit needs more than {SERIES_MM[-1]:.2f} mm per side")
    known = [v for v in (press, slide, free) if v is not None]
    assert known == sorted(known), (press, slide, free)
    return {"press": press, "slide": slide, "free": free}, warnings


def dimensions(measured: dict) -> tuple[dict | None, list[str]]:
    if not measured:
        return None, []
    nominal = {"plate_x": PLATE_MM[0], "plate_y": PLATE_MM[1], "plate_z": PLATE_MM[2],
               "peg_round": PEG_MM, "peg_flat": PEG_MM}
    scale = {ax: round((measured[f"plate_{ax}"] / nominal[f"plate_{ax}"] - 1) * 100, 2)
             for ax in "xyz" if f"plate_{ax}" in measured}
    offset = {s: round((measured[f"peg_{s}"] - PEG_MM) / 2, 3) for s in SHAPES if f"peg_{s}" in measured}
    warnings = [f"plate {ax.upper()} is {v:+.2f} % off the drawn size" for ax, v in scale.items() if abs(v) > 0.5]
    warnings += [f"{s} peg surface sits {v:+.2f} mm per side off the drawn size" for s, v in offset.items()
                 if abs(v) > 0.1]
    return {"nominal_mm": {k: nominal[k] for k in measured}, "measured_mm": measured, "scale_pct": scale,
            "outer_offset_mm": offset}, warnings


def make_test(results: dict, measured: dict, printer: dict, date: str) -> dict:
    fit, warnings = {}, []
    for shape in SHAPES:
        fit[shape], w = fit_from_classes(results[shape], shape)
        warnings += w
    presses = [f["press"] for f in fit.values() if f["press"] is not None]
    frees = [f["free"] for f in fit.values() if f["free"] is not None]
    lo = min(presses) if presses else DEFAULT["clearance_mm"][0]
    hi = max(frees) if frees else max(DEFAULT["clearance_mm"][1], lo)
    dims, w = dimensions(measured)
    warnings += w
    return {"test": TEST_ID, "date": date, "recorded_at": dt.datetime.now().isoformat(timespec="seconds"),
            "material": printer.get("material"), "nozzle_mm": printer.get("nozzle_mm"),
            "layer_height_mm": printer.get("layer_height_mm"), "series_mm": list(SERIES_MM),
            "results": results, "fit_mm": fit, "clearance_mm": [lo, max(hi, lo)], "dimensions": dims,
            "warnings": warnings}


def pin(test_dir: Path, profile: str | None = None, material: str | None = None,
        nozzle: float | None = None) -> dict:
    """Write TEST_DIR/printer.json with the full settings (profile, nozzle, material...) the test is printed with.

    Pinning again (after the user changed the printer's material or nozzle, or with --material / --nozzle) takes
    the printer's latest saved settings, so an old pin never outlives an explicit change."""
    test_dir = Path(test_dir)
    own_path = test_dir / PRINTER_JSON
    own = read_json(own_path) if own_path.is_file() else None
    lib = load_library(test_dir)
    pid = profile or profile_id(own)
    if pid is None:
        shared, _ = find_printer_cfg(test_dir, lib)
        if shared is None:
            raise ValueError("no printer is set for this folder: save the printer first "
                             "(p3d.printer --save print3d ...)")
        pid = profile_id(shared)
    pid = check_profile_id(pid)
    saved = (lib.get(pid) or {}).get("settings")
    if saved:
        cfg = dict(saved)
    elif own and (own.get("preset") or own.get("name")) and profile_id(own) == pid:
        cfg = {k: v for k, v in own.items() if k != "profile"}
    else:
        shared, _ = find_printer_cfg(test_dir.parent / "_", lib)
        if shared is None or profile_id(shared) != pid:
            raise ValueError(f"printer profile {pid!r} is not saved (see p3d.printer --printers)")
        cfg = {k: v for k, v in shared.items() if k != "profile"}
    if material:
        cfg["material"] = material
    if nozzle:
        cfg["nozzle_mm"] = nozzle
    pinned = {"profile": pid, **{k: v for k, v in cfg.items() if k != "profile"}}
    resolve(pinned)
    test_dir.mkdir(parents=True, exist_ok=True)
    write_json(own_path, pinned)
    p = load_printer(test_dir)
    return {"pinned": str(own_path), "profile": pid, **{k: p.get(k) for k in ("name", "nozzle_mm", "material")}}


def record(test_dir: Path, results: dict, measured: dict, date: str | None = None) -> dict:
    test_dir = Path(test_dir)
    own = test_dir / PRINTER_JSON
    if not own.is_file() or not profile_id(read_json(own)) or len(read_json(own)) < 2:
        raise ValueError(f"{own} does not pin the printer the test was printed with: run "
                         f"p3d.calibration --pin {test_dir} with that printer, nozzle and material set first")
    cfg, source = find_printer_cfg(test_dir)
    before = load_printer(test_dir)
    pid = check_profile_id(before["profile"])
    test = make_test(results, measured, resolve(cfg), date or dt.date.today().isoformat())
    settings = {k: v for k, v in cfg.items() if k != "profile"}
    write_json(test_dir / "calibration.json", {"profile": pid, **test})
    saved = save_calibration(test_dir.parent, pid, settings, test)
    after = load_printer(test_dir)
    return {"profile": pid, "printer": after["name"], "printer_source": str(source), "test": test,
            "previous": before.get("calibration"), "applied": {k: after.get(k) for k in ("fit_mm", "clearance_mm")},
            "saved": saved + [str(test_dir / "calibration.json")], "library": sorted(load_library(test_dir))}


def main(argv) -> int:
    ap = argparse.ArgumentParser(prog="python -m p3d.calibration", description=__doc__.split("\n\n")[0])
    ap.add_argument("--series", action="store_true", help="print the test piece's holes and sizes")
    ap.add_argument("--partdown", metavar="PROJECT_DIR", help="write the test piece as a 3D Builds design")
    ap.add_argument("--lang", default="en", help="with --partdown: language of the part names (en or ja)")
    ap.add_argument("--pin", metavar="TEST_DIR", help="fix the printer, nozzle and material of the fit test in TEST_DIR")
    ap.add_argument("--record", metavar="TEST_DIR", help="record the user's results for the fit test in TEST_DIR")
    ap.add_argument("--round", help="results for the round holes 1-8 (none/tight/snug/loose, comma separated)")
    ap.add_argument("--flat", help="results for the square holes 1-8 (none/tight/snug/loose, comma separated)")
    ap.add_argument("--measured", help="caliper measurements in mm: plate_x,plate_y,plate_z,peg_round,peg_flat")
    ap.add_argument("--date", help="date the test was printed (YYYY-MM-DD, default today)")
    ap.add_argument("--profile", help="with --pin: the saved printer the test is printed on")
    ap.add_argument("--material", help="with --pin: the material the test is printed in")
    ap.add_argument("--nozzle", type=float, help="with --pin: the nozzle size the test is printed with (mm)")
    a = ap.parse_args(argv)
    try:
        if a.series:
            print(json.dumps(series(), ensure_ascii=False, indent=2))
            return 0
        if a.partdown:
            print(json.dumps(write_partdown(Path(a.partdown), a.lang), ensure_ascii=False, indent=2))
            return 0
        if a.pin:
            out = pin(Path(a.pin), a.profile, a.material, a.nozzle)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0
        if a.record:
            if not (a.round and a.flat):
                ap.error("--record needs --round and --flat")
            results = {"round": parse_classes(a.round), "flat": parse_classes(a.flat)}
            if a.date:
                dt.date.fromisoformat(a.date)
            out = record(Path(a.record), results, parse_measured(a.measured), a.date)
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0
        ap.print_help()
        return 1
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
