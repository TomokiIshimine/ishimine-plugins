#!/usr/bin/env bash
# End-to-end smoke test for print3d-modeler: bring Claude 3D Builds print files into model folders with the plugin
# runtime and run every CLI the skills use (builds / analyze / printer / print_settings / export / check3mf /
# calibration).
#
#   .github/scripts/smoke_print3d.sh <python> <work dir>
#
# <python> is the interpreter printed by runtime/setup_env.sh. The print files are real 3D Builds output kept in
# .github/fixtures/print3d/ (CI cannot run 3D Builds); the first step checks that they still match their designs.
# The model folders end up in <work dir> (kept so CI can upload them).
set -euo pipefail

PY="$1"
WORK="$2"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PLUGIN="${REPO}/plugins/print3d-modeler"
RT="${PLUGIN}/runtime"
FX="${REPO}/.github/fixtures/print3d"
EX="${PLUGIN}/skills/model/examples"
mkdir -p "$WORK"

step() { echo; echo "::group::$*"; }
end() { echo "::endgroup::"; }
# model <dir> <print file>...: a fresh model folder with those 3D Builds print files in out/builds/
model() {
  local d="$1"; shift
  rm -rf "$d" && mkdir -p "${d}/out/builds"
  if [ "$#" -eq 1 ]; then cp "$1" "${d}/out/builds/print.3mf"; return; fi
  local n=1
  for f in "$@"; do cp "$f" "${d}/out/builds/print-plate-${n}${f##*plate-[0-9]}"; n=$((n + 1)); done
}

cd "$RT"

step "fixtures match their designs (rebuild them with 3D Builds when this fails; see .github/fixtures/print3d/README.md)"
"$PY" -m p3d.calibration --partdown "${WORK}/fit-test-design" --lang en > /dev/null
"$PY" - "$FX" "$EX" "${WORK}/fit-test-design" <<'PY'
import hashlib, json, sys
from pathlib import Path
fx, ex, fit = (Path(a) for a in sys.argv[1:4])
roots = {"examples": ex, "fixtures": fx, "fit-test": fit}
want = json.loads((fx / "sources.json").read_text(encoding="utf-8"))
bad = []
for out, sources in want.items():
    assert (fx / out).is_file(), f"missing fixture {out}"
    for src, digest in sources.items():
        root, _, rel = src.partition(":")
        got = hashlib.sha256((roots[root] / rel).read_bytes()).hexdigest()
        if got != digest:
            bad.append(f"{out}: {src} changed since the fixture was made")
assert not bad, "\n".join(bad)
print("fixtures current:", len(want))
PY
end

step "p3d.builds (phone stand example: one piece, walls and infill from 3D Builds)"
M="${WORK}/phone-stand"
model "$M" "${FX}/phone-stand.3mf"
"$PY" -m p3d.builds "$M" --project "$EX" | tee "${WORK}/builds.json"
end
"$PY" - "$M" "${WORK}/builds.json" "${PLUGIN}/skills/modeling-conventions/references/parts-schema.json" <<'PY'
import json, sys
from pathlib import Path
m = Path(sys.argv[1])
r = json.load(open(sys.argv[2]))
assert r["auto_check"] == "PASS" and not r["critical_or_major"], f"the example should pass the automatic check: {r}"
assert r["pieces"] == {"phone_stand": "Phone stand"} and r["plates"] == 1, r
pj = json.loads((m / "parts.json").read_text(encoding="utf-8"))
schema = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
assert set(pj) == set(schema) - {"$comment"}, (sorted(pj), sorted(schema))
assert pj["source"] == {"kind": "3d-builds", "file": "out/builds/print.3mf", "files": ["out/builds/print.3mf"]}, pj
g = pj["print_orientation"]["groups"]["phone_stand"]
assert g["plate"] == 1 and g["bed_fit"] == "fits" and g["bed_face"] == "print_bed in 3D Builds", g
assert pj["print_settings"]["from_3d_builds"] == {"phone_stand": {"walls": 3, "infill": 25}}, pj["print_settings"]
assert pj["filaments"] == [] and pj["parts"][0]["filament"] is None and pj["parts"][0]["color"] == "#E9E4D8", pj["parts"]
for f in ("analysis.json", "out/parts/phone_stand.stl", "out/print/phone_stand.stl"):
    assert (m / f).stat().st_size > 0, f
a = json.loads((m / "analysis.json").read_text(encoding="utf-8"))
assert a["measured_in_3d_builds"]["wall_thickness"]["min_wall_mm"] == 0.8, a["measured_in_3d_builds"]
assert all("direction" not in f for f in a["findings"]), "findings name places by part and point, not direction words"
lo = a["groups"][0]
assert lo["size_mm"][2] > 90 and lo["bed_contact_area_mm2"] > 1000, lo
print("phone stand ok")
PY

step "no viewer, modeling library or direction vocabulary left in the runtime"
if grep -rnwE --include="*.py" --include="*.txt" "build123d|viewer|DIRECTION_LABELS|LabeledModel" "${RT}/p3d" "${RT}/requirements.txt" "${RT}/check_env.py"; then
  echo "::error::the runtime still refers to the removed viewer or modeling library"; exit 1
fi
end

step "p3d.analyze"
"$PY" -m p3d.analyze "$M" > /dev/null
"$PY" -m p3d.analyze "$M" --stdout | "$PY" -c "import json, sys; assert json.load(sys.stdin)['groups']"
end

step "p3d.printer"
"$PY" -m p3d.printer "$M" > /dev/null
"$PY" -m p3d.printer --presets > /dev/null
grep -q '"bambu-a1-mini"' <<< "$("$PY" -m p3d.printer --find "A1 mini")"
"$PY" -m p3d.printer --save "${WORK}/printer-check" --preset bambu-h2d --nozzle-mode dual --folder-only > /dev/null
grep -q '"nozzle_mode": "dual"' <<< "$("$PY" -m p3d.printer "${WORK}/printer-check/model")"
end

step "p3d.export (generic printer: 3D Builds' own print file for one color on one plate)"
"$PY" -m p3d.export "$M" | tee "${WORK}/export.json"
"$PY" - "$M" "${WORK}/export.json" "${FX}/phone-stand.3mf" <<'PY'
import filecmp, json, sys
from pathlib import Path
m = Path(sys.argv[1])
r = json.load(open(sys.argv[2]))
assert r["format_check"]["ok"] and r["layout"]["from_3d_builds"], r["layout"]
assert r["files"]["3mf"] == ["out/final/phone-stand.3mf"] and r["files"]["stl"] == ["out/final/phone-stand_phone_stand.stl"], r
assert filecmp.cmp(m / "out/final/phone-stand.3mf", sys.argv[3], shallow=False), "should be 3D Builds' file as is"
assert r["print_settings"]["pieces"]["phone_stand"]["settings"] == {"walls": 3, "infill": 25}, r["print_settings"]
print("generic export ok")
PY
end

step "p3d.layout (concave pieces nest on one plate)"
"$PY" - <<'PY'
import itertools
import trimesh
from shapely.geometry import Polygon
from p3d.layout import arrange, outline_xy, placement_matrix

# two L shapes of 200 x 200 mm (arms 40 mm wide): side by side they need two 256 mm plates, nested they fit one
L = Polygon([(0, 0), (200, 0), (200, 40), (40, 40), (40, 200), (0, 200)])
pieces = {"l1": trimesh.creation.extrude_polygon(L, 5), "l2": trimesh.creation.extrude_polygon(L, 5)}
r = arrange(pieces, (256, 256, 256), 6.0)
assert r["plates"] == 1, r
placed = []
for g, m in pieces.items():
    m = m.copy()
    m.apply_transform(placement_matrix(m, r["pieces"][g], r["plate_pitch_mm"]))
    lo, hi = m.bounds
    assert lo[0] >= -128.01 and lo[1] >= -128.01 and hi[0] <= 128.01 and hi[1] <= 128.01, (g, m.bounds)
    placed.append(outline_xy(m))
gap = min(a.distance(b) for a, b in itertools.combinations(placed, 2))
assert gap >= 6.0 - 1e-6, f"pieces closer than part_spacing_mm: {gap}"
# a pin lying on its side: its outline from above is the full 24 x 4 mm rectangle, not slivers
pin = trimesh.creation.cylinder(radius=2, height=24, sections=32)
pin.apply_transform(trimesh.transformations.rotation_matrix(1.5708, (1, 0, 0)))
assert abs(outline_xy(pin).area - 96) < 2, outline_xy(pin).area
# overhangs: a 10 x 10 mm stem under a 60 x 60 mm cap is packed by the cap, not by the face on the bed
stem = trimesh.creation.box((10, 10, 20)); stem.apply_translation((0, 0, 10))
cap = trimesh.creation.box((60, 60, 5)); cap.apply_translation((0, 0, 22.5))
mush = trimesh.boolean.union([stem, cap])
assert abs(outline_xy(mush).area - 3600) < 5, outline_xy(mush).area
caps = {f"m{i}": mush.copy() for i in range(4)}
r2 = arrange(caps, (180, 180, 180), 6.0)
tops = []
for g, m in caps.items():
    m = m.copy()
    m.apply_transform(placement_matrix(m, r2["pieces"][g], r2["plate_pitch_mm"]))
    tops.append(outline_xy(m))
gap2 = min(a.distance(b) for a, b in itertools.combinations(tops, 2))
assert gap2 >= 6.0 - 1e-6, f"overhanging caps closer than part_spacing_mm: {gap2}"
print("nesting ok", {g: p["turn_deg"] for g, p in r["pieces"].items()}, "gap", round(gap, 2))
PY
end

step "p3d.layout (edge margin, big pieces in the middle, excluded areas)"
"$PY" - <<'PY'
import itertools
import trimesh
from shapely.geometry import box as rect
from p3d.layout import arrange, bed_exclude, is_current, outline_xy, placement_matrix
from p3d.printer import resolve


def placed(pieces, r, plate=1):
    out = {}
    for g, m in pieces.items():
        if r["pieces"][g]["plate"] != plate:
            continue
        m = m.copy()
        m.apply_transform(placement_matrix(m, r["pieces"][g], r["plate_pitch_mm"]))
        out[g] = m
    return out


def edge_gap(ms, bed):
    return min(min(m.bounds[0][0] + bed / 2, m.bounds[0][1] + bed / 2, bed / 2 - m.bounds[1][0], bed / 2 - m.bounds[1][1])
               for m in ms.values())


# a few pieces: 15 mm from the edges, and the big one near the middle of the bed
pieces = {"big": trimesh.creation.box((100, 100, 5))}
pieces.update({f"s{i}": trimesh.creation.box((15, 15, 5)) for i in range(6)})
r = arrange(pieces, (256, 256, 256), 6.0)
assert r["plates"] == 1 and r["edge_margin_mm"] == 15.0, r
ms = placed(pieces, r)
assert edge_gap(ms, 256) >= 14.0, edge_gap(ms, 256)
c = ms["big"].bounds.mean(axis=0)
assert abs(c[0]) < 30 and abs(c[1]) < 30, f"big piece far from the middle: {c}"
# a crowded plate: the widest margin that still fits one plate, and never over the excluded corner
crowd = {f"b{i}": trimesh.creation.box((70, 70, 5)) for i in range(9)}
ex = [[0, 0, 18, 28]]
r = arrange(crowd, (256, 256, 256), 6.0, ex)
assert r["plates"] == 1 and 0 < r["edge_margin_mm"] < 15, r
ms = placed(crowd, r)
corner = rect(-128, -128, -128 + 18, -128 + 28)
outlines = {g: outline_xy(m) for g, m in ms.items()}
assert all(o.distance(corner) >= 3.0 - 1e-6 for o in outlines.values()), {g: o.distance(corner) for g, o in outlines.items()}
assert min(a.distance(b) for a, b in itertools.combinations(outlines.values(), 2)) >= 6.0 - 1e-6
assert edge_gap(ms, 256) >= r["edge_margin_mm"] - 1.0, (edge_gap(ms, 256), r["edge_margin_mm"])
# one big piece: the margin narrows until it fits, and a piece that only fits over the excluded corner is blocked
r = arrange({"p": trimesh.creation.box((240, 240, 5))}, (256, 256, 256), 6.0)
assert r["edge_margin_mm"] == 5.0 and r["pieces"]["p"]["fit"] == "fits", r
r = arrange({"p": trimesh.creation.box((200, 200, 5))}, (256, 256, 256), 6.0, ex)
assert r["edge_margin_mm"] == 15.0 and r["pieces"]["p"]["fit"] == "fits", r
r = arrange({"p": trimesh.creation.box((250, 250, 5))}, (256, 256, 256), 6.0, ex)
assert r["edge_margin_mm"] == 0.0 and r["pieces"]["p"]["fit"] == "blocked", r
# too tight for the grid but clear of the corner when moved back: placed there, not blocked
wide = {"p": trimesh.creation.box((255, 220, 5))}
r = arrange(wide, (256, 256, 256), 6.0, ex)
assert r["pieces"]["p"]["fit"] == "fits", r
o = outline_xy(placed(wide, r)["p"])
assert o.intersection(corner).area < 1e-6 and o.bounds[0] >= -128.01 and o.bounds[3] <= 128.01, (o.bounds, r)
# clear of the corner only when turned a quarter: turned, not blocked
deep = {"p": trimesh.creation.box((255, 230, 5))}
r = arrange(deep, (256, 256, 256), 6.0, ex)
assert r["pieces"]["p"]["fit"] == "fits" and r["pieces"]["p"]["turn_deg"] % 180 == 90, r
o = outline_xy(placed(deep, r)["p"])
assert o.intersection(corner).area < 1e-6 and max(abs(v) for v in o.bounds) <= 128.01, (o.bounds, r)
# printers: X1C keeps its front-left corner free; layouts made before that are stale for it, still current on the A1
x1c, a1 = resolve({"preset": "bambu-x1c"}), resolve({"preset": "bambu-a1"})
assert bed_exclude(x1c) == [[0.0, 0.0, 18.0, 28.0]] and bed_exclude(a1) == [], (bed_exclude(x1c), bed_exclude(a1))
old = {"bed_mm": [256, 256, 256], "spacing_mm": 6}
assert not is_current(old, x1c) and is_current(old, a1)
h2d = resolve({"preset": "bambu-h2d", "nozzle_mode": "dual", "bed_exclude_mm": [[140, 150, 160, 170]]})
assert bed_exclude(h2d) == [[140.0, 150.0, 160.0, 170.0]], bed_exclude(h2d)
print("edge margin ok", r["edge_margin_mm"])
PY
end

step "p3d.export (two objects with the same label on one plate)"
D="${WORK}/same-label"
"$PY" - "${FX}/box-with-lid.3mf" "${WORK}/same-label.3mf" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as zi, zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as zo:
    for f in zi.namelist():
        zo.writestr(f, zi.read(f).decode().replace('"Box"', '"Block"').replace('"Lid"', '"Block"'))
PY
model "$D" "${WORK}/same-label.3mf"
echo '{"preset": "bambu-a1"}' > "${D}/printer.json"
"$PY" -m p3d.builds "$D" > /dev/null
"$PY" -m p3d.export "$D" > /dev/null
"$PY" - "$D" <<'PY'
import json, sys
from pathlib import Path
import trimesh
d = Path(sys.argv[1])
pj = json.loads((d / "parts.json").read_text(encoding="utf-8"))
assert sorted(pj["objects"]) == ["block", "block_2"] and set(pj["objects"].values()) == {"Block"}, pj["objects"]
s = trimesh.load(d / "out/final/same-label.3mf")
assert len(s.graph.nodes_geometry) == 2, f"a piece went missing: {s.graph.nodes_geometry}"
PY
echo "same-label ok"
end

step "p3d.export (Bambu Lab printer: Bambu Studio project with plates)"
echo '{"preset": "bambu-a1"}' > "${M}/printer.json"
"$PY" -m p3d.builds "$M" --project "$EX" > /dev/null
"$PY" -m p3d.export "$M" > "${WORK}/export-bambu.json"
"$PY" - "${M}/out/final/phone-stand.3mf" "${WORK}/export-bambu.json" <<'PY'
import json, re, sys, zipfile
import trimesh
from p3d.bambu import plate_origin, project_for, write_project

z = zipfile.ZipFile(sys.argv[1])
names = set(z.namelist())
for f in ("3D/3dmodel.model", "3D/_rels/3dmodel.model.rels", "Metadata/model_settings.config", "Metadata/project_settings.config"):
    assert f in names, f"missing {f}: {sorted(names)}"
root = z.read("3D/3dmodel.model").decode()
assert '<metadata name="Application">BambuStudio-' in root, "Bambu Studio reads plates only from its own projects"
ps = json.loads(z.read("Metadata/project_settings.config"))
assert ps["printer_settings_id"] == "Bambu Lab A1 0.4 nozzle" and ps["print_settings_id"] == "0.20mm Standard @BBL A1", ps
cfg = z.read("Metadata/model_settings.config").decode()
assert cfg.count("<plate>") == 1
# walls and infill set on the part in 3D Builds reach the piece's object in the project
assert '<metadata key="wall_loops" value="3"/>' in cfg and '<metadata key="sparse_infill_density" value="25%"/>' in cfg, cfg
r = json.load(open(sys.argv[2]))
assert r["files"]["3mf"] == ["out/final/phone-stand.3mf"] and r["slicer_project"] and not r["layout"]["from_3d_builds"], r

# two plates of an A1 (256 mm bed): Bambu Studio draws plate 2 at x = 256 * 1.2, plate 3 below plate 1 (2 columns)
assert plate_origin(1, 2, (256, 256)) == (307.2, 0.0) and plate_origin(2, 4, (256, 256)) == (0.0, -307.2)
box = trimesh.creation.box((40, 30, 10))
box.apply_translation((128, 128, 5))
out = sys.argv[1].replace(".3mf", "_two.3mf")
write_project(out, [[("a", box)], [("b", box.copy())]], project_for({"preset": "bambu-a1", "nozzle_mm": 0.4}))
z = zipfile.ZipFile(out)
items = re.findall(r'<item [^>]*transform="1 0 0 0 1 0 0 0 1 ([-\d.]+) ([-\d.]+) ', z.read("3D/3dmodel.model").decode())
assert [tuple(map(float, i)) for i in items] == [(128.0, 128.0), (435.2, 128.0)], items
cfg = z.read("Metadata/model_settings.config").decode()
assert cfg.count("<plate>") == 2 and '<metadata key="plater_id" value="2"/>' in cfg
# labels need not be unique: two pieces with the same name stay two objects
placed = write_project(out, [[("a", box), ("a", box.copy())]], project_for({"preset": "bambu-a1", "nozzle_mm": 0.4}))
assert len(placed) == 2 and zipfile.ZipFile(out).read("3D/3dmodel.model").decode().count("<item ") == 2, placed
print("Bambu Studio project ok")
PY
end

step "box with lid example (two pieces, each on its own print_bed face)"
B="${WORK}/box-with-lid"
model "$B" "${FX}/box-with-lid.3mf"
echo '{"preset": "bambu-a1-mini"}' > "${B}/printer.json"
"$PY" -m p3d.builds "$B" --project "${EX}/box_with_lid" > "${WORK}/builds-box.json"
"$PY" -m p3d.export "$B" > "${WORK}/export-box.json"
"$PY" - "$B" "${WORK}/builds-box.json" "${WORK}/export-box.json" <<'PY'
import json, sys
from pathlib import Path
b = Path(sys.argv[1])
r, e = json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
assert r["auto_check"] == "PASS" and r["pieces"] == {"box": "Box", "lid": "Lid"} and r["plates"] == 1, r
pj = json.loads((b / "parts.json").read_text(encoding="utf-8"))
sizes = {g: v["size_mm"] for g, v in pj["print_orientation"]["groups"].items()}
assert sizes["box"][2] == 30 and sizes["lid"][2] == 6, sizes     # the lid lies on its top, lip up
assert {p["id"]: p["color"] for p in pj["parts"]} == {"box": "#E9E4D8", "lid": "#D97757"}, pj["parts"]
assert e["format_check"]["ok"] and e["slicer_project"]["printer_preset"] == "Bambu Lab A1 mini 0.4 nozzle", e
print("box with lid ok")
PY
end

step "multi-color (3D Builds' print files per plastic, filaments by color and material, later parts win)"
C="${WORK}/multicolor"
model "$C" "${FX}/multicolor-plate-1.3mf" "${FX}/multicolor-plate-2-pla.3mf"
echo '{"preset": "bambu-a1"}' > "${C}/printer.json"
"$PY" -m p3d.builds "$C" --project "${FX}/multicolor" > /dev/null
"$PY" -m p3d.export "$C" --material slot3=PETG > "${WORK}/export-multicolor.json"
"$PY" - "$C" "${WORK}/export-multicolor.json" <<'PY'
import json, re, sys, zipfile
from pathlib import Path
import trimesh

d = Path(sys.argv[1])
pj = json.loads((d / "parts.json").read_text(encoding="utf-8"))
assert pj["source"]["files"] == ["out/builds/print-plate-1.3mf", "out/builds/print-plate-2-pla.3mf"], pj["source"]
fl = pj["filaments"]
assert [(f["id"], f["color"], f["material"]) for f in fl] == [
    ("slot1", "#F2F2F2", "PLA"), ("slot2", "#1A1A1A", None), ("slot3", "#D62828", "PLA Matte")], fl
groups = pj["print_orientation"]["groups"]
assert groups["tag"]["filaments"] == ["slot1", "slot2"] and groups["dot"]["filaments"] == ["slot3"], groups
assert groups["tag"]["hidden_parts"] == [] and "hidden_parts" not in groups["dot"], groups
whole = trimesh.load(d / "out/print/tag.stl")
body, stripe = (trimesh.load(d / f"out/print/tag.{f}.stl") for f in ("slot1", "slot2"))
assert abs(stripe.volume - 40 * 6 * 2) < 1 and abs(body.volume + stripe.volume - whole.volume) < 1, \
    (body.volume, stripe.volume, whole.volume)
assert not (d / "out/print/dot.slot3.stl").exists()
a = json.loads((d / "analysis.json").read_text(encoding="utf-8"))
assert a["filaments"]["count"] == 3 and a["filaments"]["max_filaments"] == 4, a["filaments"]
assert a["filaments"]["estimated_changes"] > 0, a["filaments"]

r = json.load(open(sys.argv[2]))
assert r["multicolor"] and [f["filament"] for f in r["filaments"]] == [1, 2, 3], r["filaments"]
st, dot = r["filaments"][1], r["filaments"][2]
assert not st["material_decided"] and st["material"] == "PLA", st
assert dot["material"] == "PETG" and dot["material_decided"] and dot["slicer_preset"] == "Bambu PETG HF @BBL A1", dot
assert any("--material slot2=" in w for w in r["layout"]["warnings"]), r["layout"]["warnings"]
assert r["slicer_project"]["filament_presets"] == ["Bambu PLA Basic @BBL A1"] * 2 + ["Bambu PETG HF @BBL A1"]
assert sorted(r["files"]["filament_stl"]) == ["out/final/multicolor_tag_slot1.stl", "out/final/multicolor_tag_slot2.stl"]

z = zipfile.ZipFile(d / "out/final/multicolor.3mf")
ps = json.loads(z.read("Metadata/project_settings.config"))
assert ps["filament_colour"] == ["#F2F2F2", "#1A1A1A", "#D62828"], ps
assert len(ps["filament_settings_id"]) == 3 and len(ps["inherits_group"]) == 5 == len(ps["different_settings_to_system"])
cfg = z.read("Metadata/model_settings.config").decode()
objs = re.findall(r'<object id="\d+">(.*?)</object>', cfg, re.S)
assert len(objs) == 2, cfg
parts = re.findall(r'<part id="(\d+)"(.*?)</part>', objs[0], re.S)
assert [re.search(r'key="extruder" value="(\d)"', p).group(1) for _, p in parts] == ["1", "2"], objs[0]
assert '<metadata key="extruder" value="3"/>' in objs[1] and objs[1].count("<part ") == 1, objs[1]
root = z.read("3D/3dmodel.model").decode()
assert root.count("<component ") == 3, root
print("multi-color Bambu project ok")
PY
# the same model for a printer without a Bambu Studio project: a plain 3MF with the colors as base materials
echo '{"preset": "prusa-mk4"}' > "${C}/printer.json"
"$PY" -m p3d.builds "$C" --project "${FX}/multicolor" > /dev/null
"$PY" -m p3d.export "$C" > "${WORK}/export-multicolor-plain.json"
"$PY" - "${C}/out/final/multicolor.3mf" "${WORK}/export-multicolor-plain.json" <<'PY'
import json, sys, zipfile
import trimesh
m = zipfile.ZipFile(sys.argv[1]).read("3D/3dmodel.model").decode()
assert m.count("<base ") == 3 and 'displaycolor="#1A1A1AFF"' in m and m.count('pid="1"') == 3, m[:800]
s = trimesh.load(sys.argv[1])
assert len(s.geometry) == 3, s.geometry
assert not json.load(open(sys.argv[2]))["layout"]["from_3d_builds"], "multi-color is written by the plugin"
print("multi-color plain 3MF ok")
PY
"$PY" - <<'PY'
import trimesh
from p3d.filament import resolve_overlaps
a = trimesh.creation.box((10, 10, 10))
b = trimesh.creation.box((10, 10, 10)); b.apply_translation((5, 0, 0))
r = resolve_overlaps([a, b], ["x", "y"])
assert abs(r["x"].volume - 500) < 1e-6 and abs(r["y"].volume - 1000) < 1e-6, {k: v.volume for k, v in r.items()}
r = resolve_overlaps([a, b, a.copy()], ["x", "y", "x"])    # a later part of the first filament wins back its volume
assert abs(r["x"].volume - 1000) < 1e-6 and abs(r["y"].volume - 500) < 1e-6, {k: v.volume for k, v in r.items()}
from p3d.filament import hidden_parts
c = trimesh.creation.box((4, 4, 4)); c.apply_translation((20, 0, 0))
# two parts of filament x, the second (c) entirely inside a later part of y: c is hidden although x still prints
big = trimesh.creation.box((6, 6, 6)); big.apply_translation((20, 0, 0))
assert hidden_parts([a, c, big], ["x", "x", "y"]) == [1]
assert hidden_parts([a, b], ["x", "y"]) == [] and hidden_parts([c, big], ["x", "x"]) == []
print("later parts win ok")
PY
# an inlay: 3D Builds lists a piece's parts largest first, so the mark inside the black cover keeps its color
H="${WORK}/inlay"
model "$H" "${FX}/inlay.3mf"
echo '{"preset": "bambu-a1"}' > "${H}/printer.json"
"$PY" -m p3d.builds "$H" --project "${FX}/inlay" > /dev/null
"$PY" - "$H" <<'PY'
import json, sys
from pathlib import Path
import trimesh
d = Path(sys.argv[1])
pj = json.loads((d / "parts.json").read_text(encoding="utf-8"))
assert [p["label"] for p in pj["parts"]] == ["Plate", "Cover", "Mark"], pj["parts"]
g = pj["print_orientation"]["groups"]["plate"]
assert g["filaments"] == ["slot1", "slot2"] and g["hidden_parts"] == [], g
black = trimesh.load(d / "out/print/plate.slot2.stl")
assert abs(black.volume - (8 * 8 * 6 - 4 * 4 * 2)) < 1, black.volume     # the cover gives way to the mark
a = json.loads((d / "analysis.json").read_text(encoding="utf-8"))
assert not [x for x in a["findings"] if "completely covered" in x["issue"]], a["findings"]
print("inlay ok")
PY
end

step "print settings (3D Builds' made by print, print-settings.json, bed type, Bambu Studio project)"
S="${WORK}/settings"
model "$S" "${FX}/settings.3mf"
echo '{"preset": "bambu-a1", "bed_type": "smooth_pei"}' > "${S}/printer.json"
cat > "${S}/print-settings.json" <<'JSON'
{"model": {"top_layers": 5},
 "pieces": {"Hook": {"infill_pattern": "gyroid", "brim": "ears", "brim_width": 4}},
 "reason": "sturdy enough to hang a bag"}
JSON
"$PY" -m p3d.builds "$S" --project "${FX}/settings" > /dev/null
"$PY" -m p3d.print_settings "$S" > "${WORK}/print-settings.json"
"$PY" - "${WORK}/print-settings.json" "$S" <<'PY'
import json, sys
from pathlib import Path
r = json.load(open(sys.argv[1]))
assert r["model"] == {"layer_height": 0.16, "top_layers": 5} and r["reason"] == "sturdy enough to hang a bag", r
assert r["pieces"]["hook"]["settings"] == {"walls": 5, "infill": 60, "layer_height": 0.16, "top_layers": 5,
                                            "infill_pattern": "gyroid", "brim": "ears", "brim_width": 4}, r["pieces"]["hook"]
assert r["pieces"]["base"]["settings"] == {"walls": 3, "infill": 20, "layer_height": 0.16, "top_layers": 5}, r["pieces"]
assert r["pieces"]["base"]["support_findings"] == 0 and r["pieces"]["hook"]["support_findings"] > 0, r["pieces"]
assert any("Piece hook" in w and "without supports" in w for w in r["warnings"]), r["warnings"]
assert r["bed_type"] == "smooth_pei" and r["bed_type_name"] == "High Temp Plate" and r["in_3mf"], r
pj = json.loads((Path(sys.argv[2]) / "parts.json").read_text(encoding="utf-8"))
ps = pj["print_settings"]
assert ps["from_3d_builds"]["hook"] == {"walls": 5, "infill": 60, "layer_height": 0.16}, ps
assert ps["from_file"]["groups"] == {"hook": {"infill_pattern": "gyroid", "brim": "ears", "brim_width": 4}}, ps
PY
"$PY" -m p3d.export "$S" > "${WORK}/export-settings.json"
"$PY" - "${S}/out/final/settings.3mf" "${WORK}/export-settings.json" <<'PY'
import json, re, sys, zipfile
r = json.load(open(sys.argv[2]))
assert r["format_check"]["ok"], r["format_check"]
assert r["print_settings"]["bed_type_name"] == "High Temp Plate", r["print_settings"]
assert any("without supports" in w for w in r["layout"]["warnings"]), r["layout"]["warnings"]
z = zipfile.ZipFile(sys.argv[1])
ps = json.loads(z.read("Metadata/project_settings.config"))
assert ps["curr_bed_type"] == "High Temp Plate", ps["curr_bed_type"]
assert (ps["layer_height"], ps["top_shell_layers"]) == ("0.16", "5"), ps
# Bambu Studio keeps a project value only when its key is listed as changed from the system process preset
assert sorted(ps["different_settings_to_system"][0].split(";")) == ["layer_height", "top_shell_layers"], ps
assert ps["different_settings_to_system"][1:] == ["", ""], ps["different_settings_to_system"]
cfg = z.read("Metadata/model_settings.config").decode()
objs = dict(re.findall(r'<object id="\d+">\s*<metadata key="name" value="([^"]+)"/>(.*?)</object>', cfg, re.S))
assert set(objs) == {"Base", "Hook"}, objs
hook = objs["Hook"]
for k, v in (("wall_loops", "5"), ("sparse_infill_density", "60%"), ("sparse_infill_pattern", "gyroid"),
             ("brim_type", "brim_ears"), ("brim_width", "4")):
    assert f'<metadata key="{k}" value="{v}"/>' in hook, (k, hook)
assert 'key="layer_height"' not in cfg, "layer height stays model-wide"
for k, v in (("wall_loops", "3"), ("sparse_infill_density", "20%")):
    assert f'<metadata key="{k}" value="{v}"/>' in objs["Base"], (k, objs["Base"])
print("print settings in the Bambu Studio project ok")
PY
"$PY" - "$S" <<'PY'
import json, sys
from pathlib import Path
a = json.loads((Path(sys.argv[1]) / "analysis.json").read_text(encoding="utf-8"))
assert a["printer"]["layer_height_mm"] == 0.16, "the analysis counts the model's own layer height"
PY
# a 0.5 mm color layer is 2 layers at the printer's 0.2 mm but not at 0.3 mm (layer: 0.3 in 3D Builds)
L="${WORK}/layers"
for f in layers layers-0.3; do
    model "$L" "${FX}/${f}.3mf"
    echo '{"preset": "bambu-a1"}' > "${L}/printer.json"
    "$PY" -m p3d.builds "$L" --project "${FX}/layers" > /dev/null
    "$PY" - "$L" "$f" <<'PY'
import json, sys
from pathlib import Path
a = json.loads((Path(sys.argv[1]) / "analysis.json").read_text(encoding="utf-8"))
thin = [x for x in a["findings"] if x["check"] == "filaments" and "under 2 layers" in x["issue"]]
assert bool(thin) == sys.argv[2].endswith("0.3"), (sys.argv[2], thin)
PY
done
echo "layer height from 3D Builds in the analysis ok"
# the same settings for a printer without a Bambu Studio project: nothing in the 3MF, listed for the print notes
echo '{"preset": "prusa-mk4"}' > "${S}/printer.json"
"$PY" -m p3d.builds "$S" --project "${FX}/settings" > /dev/null
"$PY" -m p3d.export "$S" > "${WORK}/export-settings-plain.json"
"$PY" - "${WORK}/export-settings-plain.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["format_check"]["ok"] and not r["print_settings"]["in_3mf"] and r["print_settings"]["bed_type"] is None, r
assert r["print_settings"]["pieces"]["base"]["settings"]["walls"] == 3, r["print_settings"]
PY
# print-settings.json may not hold what 3D Builds sets, and names only pieces the print file has
for bad in '{"model": {"walls": 3}}' '{"pieces": {"Hook": {"supports": "none"}}}' '{"pieces": {"Nope": {"brim": "outer"}}}' \
           '{"model": {"layer_height": 0.2}}'; do
    echo "$bad" > "${S}/print-settings.json"
    if "$PY" -m p3d.builds "$S" > /dev/null 2>&1; then
      echo "::error::p3d.builds accepted print-settings.json ${bad}"; exit 1
    fi
done
rm "${S}/print-settings.json"
# the kind of supports for the whole model reaches only the pieces 3D Builds prints with supports
"$PY" - "${FX}/settings.3mf" "${S}/out/builds/print.3mf" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as zi, zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as zo:
    for f in zi.namelist():
        t = zi.read(f).decode()
        if f == "Metadata/model_settings.config":     # as 3D Builds writes `supports: true` on the hook
            t = t.replace('<metadata key="name" value="Hook"/>',
                          '<metadata key="name" value="Hook"/><metadata key="enable_support" value="1"/>', 1)
        zo.writestr(f, t)
PY
echo '{"model": {"supports": "tree"}}' > "${S}/print-settings.json"
echo '{"preset": "bambu-a1"}' > "${S}/printer.json"
"$PY" -m p3d.builds "$S" --project "${FX}/settings" > /dev/null
"$PY" -m p3d.export "$S" > "${WORK}/export-supports.json"
"$PY" - "${WORK}/export-supports.json" "${S}/out/final/settings.3mf" <<'PY'
import json, re, sys, zipfile
r = json.load(open(sys.argv[1]))
pcs = r["print_settings"]["pieces"]
assert pcs["hook"]["settings"]["supports"] == "tree" and "supports" not in pcs["base"]["settings"], pcs
assert "supports" not in r["print_settings"]["model"], r["print_settings"]["model"]
cfg = zipfile.ZipFile(sys.argv[2]).read("Metadata/model_settings.config").decode()
objs = dict(re.findall(r'<object id="\d+">\s*<metadata key="name" value="([^"]+)"/>(.*?)</object>', cfg, re.S))
assert '<metadata key="enable_support" value="1"/>' in objs["Hook"] and "enable_support" not in objs["Base"], objs
ps = json.loads(zipfile.ZipFile(sys.argv[2]).read("Metadata/project_settings.config"))
assert "enable_support" not in ps["different_settings_to_system"][0], ps["different_settings_to_system"]
print("model-wide kind of supports ok")
PY
cp "${FX}/settings.3mf" "${S}/out/builds/print.3mf"
if "$PY" -m p3d.builds "$S" > /dev/null 2>&1; then
  echo "::error::p3d.builds gave tree supports to a model 3D Builds prints without supports"; exit 1
fi
rm "${S}/print-settings.json"
"$PY" - <<'PY'
from p3d.print_settings import bed_type, check_layer_height, normalize
for bad, whole, words in (({"wals": 3}, True, "unknown print setting"), ({"layer_height": 0.2}, False, "whole model only"),
                          ({"walls": 2.5}, True, "whole number"), ({"supports": "yes"}, True, "must be one of"),
                          ({"infill": 120}, True, "number from 0 to 100")):
    try:
        normalize(bad, whole_model=whole)
    except ValueError as e:
        assert words in str(e), (bad, e)
    else:
        raise AssertionError(f"accepted {bad}")
assert normalize({"supports": False, "brim": False, "infill": 15.0}) == {"supports": "none", "brim": "none", "infill": 15}
assert bed_type({"preset": "bambu-a1-mini"}) == "textured_pei" and bed_type({"preset": "prusa-mk4"}) is None
assert check_layer_height({"layer_height": 0.28}, 0.4) is None and "outside" in check_layer_height({"layer_height": 0.32}, 0.4)
print("print setting checks ok")
PY
"$PY" -m p3d.printer --save "${WORK}/printer-bed" --preset bambu-p1s --bed-type cool --folder-only > /dev/null
grep -q '"bed_type": "cool"' <<< "$("$PY" -m p3d.printer "${WORK}/printer-bed/model")"
end

step "p3d.check3mf (3D Builds' files and every 3MF written above pass; one broken file per rule family fails)"
"$PY" -m p3d.check3mf "${FX}"/*.3mf > /dev/null
"$PY" -m p3d.check3mf "${M}/out/final/phone-stand.3mf" "${M}/out/final/phone-stand_two.3mf" \
    "${C}/out/final/multicolor.3mf" "${D}/out/final/same-label.3mf" "${S}/out/final/settings.3mf" \
    "${B}/out/final/box-with-lid.3mf" > /dev/null
"$PY" - "${M}/out/final/phone-stand.3mf" "${C}/out/final/multicolor.3mf" "${WORK}/broken" <<'PY'
import json, re, sys, zipfile
from pathlib import Path
from p3d.check3mf import check_file

bambu, plain, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(exist_ok=True)
assert check_file(bambu)["kind"] == "bambu_project" and check_file(plain)["kind"] == "3mf"

def broken(src, name, change):
    """A copy of src with change(filename, text) -> text | None (None drops the file)."""
    dst = out / f"{name}.3mf"
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        for f in zi.namelist():
            t = zi.read(f).decode("utf-8")
            t = change(f, t)
            if t is not None:
                zo.writestr(f, t)
    return check_file(dst)

def edit_ps(fn):
    def change(f, t):
        if f != "Metadata/project_settings.config":
            return t
        ps = json.loads(t); fn(ps); return json.dumps(ps)
    return change

def only(f0, fn):
    return lambda f, t: fn(t) if f == f0 else t

MODEL, CFG = "3D/3dmodel.model", "Metadata/model_settings.config"
cases = {
    "no-project-settings": (bambu, lambda f, t: None if f == "Metadata/project_settings.config" else t,
                            "missing Metadata/project_settings.config"),
    "unlisted-key": (bambu, edit_ps(lambda ps: ps.update(wall_loops="4")), "without listing it"),
    "listed-without-value": (bambu, edit_ps(lambda ps: ps["different_settings_to_system"].__setitem__(0, "wall_loops")),
                             "has no value for it"),
    "bad-value": (bambu, edit_ps(lambda ps: ps.update(sparse_infill_density="lots", different_settings_to_system=
                                                      ["sparse_infill_density"] + ps["different_settings_to_system"][1:])),
                  "sparse_infill_density"),
    "non-string-value": (bambu, edit_ps(lambda ps: ps.update(nozzle_diameter=[0.4])), "string"),
    "bad-bed-type": (bambu, edit_ps(lambda ps: ps.update(curr_bed_type="Glass Plate")), "is not a bed type"),
    "no-bed-type": (bambu, edit_ps(lambda ps: ps.pop("curr_bed_type")), "has no curr_bed_type"),
    "wrong-array-length": (bambu, edit_ps(lambda ps: ps["inherits_group"].append("")), "entries, not"),
    "empty-colour": (bambu, edit_ps(lambda ps: ps.update(filament_colour=[])), "filament_colour is empty"),
    "bad-extruder": (bambu, only(CFG, lambda t: t.replace('key="extruder" value="1"', 'key="extruder" value="7"', 1)),
                     "is not one of"),
    "unknown-object-key": (bambu, only(CFG, lambda t: t.replace('<metadata key="extruder"',
                                                                 '<metadata key="layer_height" value="0.1"/><metadata key="extruder"', 1)),
                           "unknown per-object setting"),
    "bad-object-value": (bambu, only(CFG, lambda t: t.replace('<metadata key="extruder"',
                                                               '<metadata key="brim_type" value="huge"/><metadata key="extruder"', 1)),
                         "brim_type"),
    "object-off-plate": (bambu, only(CFG, lambda t: re.sub(r"<model_instance>.*?</model_instance>", "", t, count=1, flags=re.S)),
                         "plates, not one"),
    "missing-object": (bambu, only(MODEL, lambda t: re.sub(r'(<item objectid=")\d+', r"\g<1>999", t, count=1)),
                       "does not exist"),
    "bad-triangle": (plain, lambda f, t: re.sub(r'v1="\d+"', 'v1="999999"', t, count=1) if f.endswith(".model") else t,
                     "past its"),
    "empty-build": (plain, only(MODEL, lambda t: re.sub(r"<item [^>]*/>", "", t)), "the build has no items"),
    "bad-unit": (plain, only(MODEL, lambda t: t.replace('unit="millimeter"', 'unit="inch"', 1)), "not millimeter"),
}
for name, (src, change, words) in cases.items():
    r = broken(src, name, change)
    assert not r["ok"] and any(words in e for e in r["errors"]), (name, r)
print(f"check3mf ok: {len(cases)} broken files caught")
PY
if "$PY" -m p3d.check3mf "${WORK}/broken/bad-value.3mf" > /dev/null; then
    echo "::error::check3mf exited 0 on a broken file"; exit 1
fi
end

step "several printers and the fit test (p3d.printer profiles, p3d.calibration, the test piece from 3D Builds)"
C="${WORK}/calib/print3d"
rm -rf "${WORK}/calib"
"$PY" -m p3d.printer --save "$C" --preset bambu-a1-mini --folder-only > /dev/null
"$PY" -m p3d.printer --save "$C" --preset bambu-x1c --profile smoke-x1c --material PETG --folder-only > /dev/null
"$PY" -m p3d.printer --save "$C" --profile bambu-a1-mini --folder-only > /dev/null    # switch back to a saved printer
T="${C}/fit-test-bambu-a1-mini"
model "$T" "${FX}/fit-test.3mf"
if "$PY" -m p3d.calibration --record "$T" --round none,tight,snug,snug,loose,loose,loose,loose \
    --flat none,none,tight,snug,snug,loose,loose,loose > /dev/null 2>&1; then
  echo "::error::p3d.calibration recorded results for a test folder whose printer was never pinned"; exit 1
fi
"$PY" -m p3d.calibration --pin "$T" > /dev/null
# switching the shared printer after the test was made must not change where its results go
"$PY" -m p3d.printer --save "$C" --profile smoke-x1c --folder-only > /dev/null
"$PY" -m p3d.builds "$T" --project "${WORK}/fit-test-design" > "${WORK}/fit-build.json"
"$PY" -m p3d.export "$T" > "${WORK}/fit-export.json"
"$PY" -m p3d.calibration --series > /dev/null
"$PY" -m p3d.calibration --record "$T" --round none,tight,snug,snug,loose,loose,loose,loose \
    --flat none,none,tight,snug,snug,loose,loose,loose --measured plate_x=117.8,peg_round=7.94 --date 2026-12-01 > /dev/null
"$PY" -m p3d.analyze "$T" > /dev/null
"$PY" -m p3d.printer --save "$C" --profile bambu-a1-mini --folder-only > /dev/null
"$PY" -m p3d.printer "$C" > "${WORK}/printer-a1.json"
T2="${C}/fit-test-smoke-x1c"
mkdir -p "$T2"
echo '{"profile": "smoke-x1c"}' > "${T2}/printer.json"
"$PY" -m p3d.calibration --pin "$T2" > /dev/null
"$PY" -m p3d.calibration --record "$T2" --round tight,snug,snug,loose,loose,loose,loose,loose \
    --flat tight,tight,snug,loose,loose,loose,loose,loose > /dev/null
"$PY" -m p3d.printer "$T2" > "${WORK}/printer-x1c.json"
"$PY" -m p3d.printer --printers "$C" > "${WORK}/printers.json"
"$PY" -m p3d.printer --save "$C" --profile bambu-a1-mini --material PETG --folder-only > /dev/null
"$PY" -m p3d.printer "$C" > "${WORK}/printer-a1-petg.json"
"$PY" -m p3d.calibration --pin "$T" > "${WORK}/repin-saved.json"    # pinning again follows the printer's saved change
"$PY" -m p3d.calibration --pin "$T" --material PLA --nozzle 0.6 > "${WORK}/repin-flags.json"
if "$PY" -m p3d.calibration --record "$T" --round none,tight --flat none,tight 2> /dev/null; then
  echo "::error::p3d.calibration accepted results for 2 of 8 holes"; exit 1
fi
mkdir -p "${C}/missing-profile" && echo '{"profile": "nope"}' > "${C}/missing-profile/printer.json"
if "$PY" -m p3d.printer "${C}/missing-profile" > /dev/null 2>&1; then
  echo "::error::p3d.printer accepted a printer.json naming an unknown profile"; exit 1
fi
"$PY" - "$WORK" "$T" <<'PY'
import json, sys
from pathlib import Path
import trimesh
from p3d.calibration import PEG_MM, PLATE_MM, SERIES_MM
w, t = Path(sys.argv[1]), Path(sys.argv[2])
load = lambda n: json.load(open(w / n, encoding="utf-8"))
b = load("fit-build.json")
assert b["auto_check"] == "PASS" and not b["critical_or_major"] and not b["warnings"], b
pj = json.load(open(t / "parts.json", encoding="utf-8"))
assert len(pj["print_orientation"]["groups"]) == 3, pj["print_orientation"]
assert pj["print_layout"]["plates"] == 1, pj["print_layout"]
assert sorted(pj["print_orientation"]["groups"]) == ["hole_plate", "round_peg", "square_peg"], pj["print_orientation"]
# the holes printed are the series p3d.calibration reads: at mid-height, peg + 2 × clearance, round and square
plate_id = max(pj["parts"], key=lambda p: p["bbox_mm"]["size"][0])["id"]
plate = trimesh.load(t / "out" / "parts" / f"{plate_id}.stl")
assert abs(plate.bounds[1][2] - PLATE_MM[2]) < 1e-6, plate.bounds
poly = max(plate.section(plane_origin=[0, 0, PLATE_MM[2] / 2], plane_normal=[0, 0, 1]).to_2D()[0].polygons_full,
           key=lambda q: q.area)
widths = sorted(h.bounds[2] - h.bounds[0] for h in poly.interiors)
want = sorted([PEG_MM + 2 * c for c in SERIES_MM] * 2)
# round holes are faceted, so their width across is a little under the diameter
assert len(widths) == len(want) and all(abs(w - x) < 0.02 for w, x in zip(widths, want)), (widths, want)
for p in pj["parts"]:
    assert p["watertight"], p["id"]
e = load("fit-export.json")
assert e["format_check"]["ok"], e["format_check"]
a1 = load("printer-a1.json")
assert a1["profile"] == "bambu-a1-mini" and a1["calibration"]["date"] == "2026-12-01", a1
assert a1["fit_mm"] == {"round": {"press": 0.05, "slide": 0.1, "free": 0.2},
                        "flat": {"press": 0.1, "slide": 0.15, "free": 0.25}}, a1["fit_mm"]
assert a1["clearance_mm"] == [0.05, 0.25] and a1["clearance_source"] == "calibration", a1
an = json.load(open(t / "analysis.json", encoding="utf-8"))
assert an["thresholds"]["clearance_mm"] == [0.05, 0.25], an["thresholds"]
assert an["measured_in_3d_builds"]["clearance"]["clearance_mm"] == [0.05, 0.25], an["measured_in_3d_builds"]
x1 = load("printer-x1c.json")
assert x1["profile"] == "smoke-x1c" and x1["material"] == "PETG" and x1["name"] == "Bambu Lab X1 Carbon", x1
assert x1["fit_mm"]["round"] == {"press": 0.0, "slide": 0.05, "free": 0.15}, x1["fit_mm"]
lib = load("printers.json")
mine = {p["profile"]: p for p in lib["printers"] if p["profile"] in ("bambu-a1-mini", "smoke-x1c")}
assert lib["active"] == "bambu-a1-mini" and sorted(mine) == ["bambu-a1-mini", "smoke-x1c"], lib
assert all(p["fit_tests"] for p in mine.values()), lib
petg = load("printer-a1-petg.json")   # another material: the PLA test no longer applies
assert petg["calibration"] is None and "fit_mm" not in petg and petg["clearance_mm"] == [0.2, 0.4], petg
assert petg["calibration_other"][0]["material"] == "PLA", petg
assert json.load(open(t / "calibration.json", encoding="utf-8"))["profile"] == "bambu-a1-mini"
r = load("repin-saved.json")
assert (r["profile"], r["material"], r["nozzle_mm"]) == ("bambu-a1-mini", "PETG", 0.4), r
r = load("repin-flags.json")
assert (r["profile"], r["material"], r["nozzle_mm"]) == ("bambu-a1-mini", "PLA", 0.6), r
from p3d.calibration import fit_from_classes
# no snug hole: the sliding fit is estimated, flagged, and never below the press fit (the clearance lower bound)
fit, warn = fit_from_classes(["none", "none"] + ["loose"] * 6, "round")
assert fit == {"press": 0.1, "slide": 0.1, "free": 0.1} and any("estimated" in x for x in warn), (fit, warn)
fit, warn = fit_from_classes(["none", "tight"] + ["loose"] * 6, "round")
assert fit == {"press": 0.05, "slide": 0.075, "free": 0.1} and any("estimated" in x for x in warn), (fit, warn)
print("printer profiles and fit test ok")
PY
end

echo
echo "print3d-modeler smoke test passed"
