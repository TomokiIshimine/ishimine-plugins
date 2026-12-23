"""Bring a Claude 3D Builds design's print file into a model folder.

    python -m p3d.builds <model folder> [--project DIR] [--title TITLE]

Input:  <model folder>/out/builds/print.3mf, written by the 3D Builds command from the design's files:
            $cad <root>/project --3mf <model folder>/out/builds/print.3mf
        (3D Builds puts different plastics on plates of their own and then writes print-plate-1.3mf,
        print-plate-2-<material>.3mf, ... instead; those are read in plate order. Whichever set is newer wins.)
        --project: the design's project/ folder (read for each part's color and material: multi-color print files
        carry the filament slots but not their colors)
        <model folder>/print-settings.json (optional): slicer settings that 3D Builds cannot hold (see below)
        printer settings (p3d.printer)
Output: parts.json, out/parts/<id>.stl, out/print/<group>.stl (and out/print/<group>.<filament>.stl for multi-color
        pieces), analysis.json (p3d.analyze); prints a JSON summary on stdout.

What 3D Builds decides, and this keeps:
  - which parts are printed, how each lies on the bed (its print_bed face) and which print together as one object
  - per object: walls, infill, layer height and supports from `made by print(walls:, infill:, layer:, supports:)`
  - multi-color objects (`multicolor: true`): one part per color, each on its filament slot
What the plugin adds from print-settings.json, in plain words (p3d.print_settings):
  {"model": {...}, "pieces": {"<object name or group id>": {...}}, "reason": "why, in the user's language"}
  keys: top_layers, bottom_layers, infill_pattern, supports ("normal" or "tree": the kind, for objects 3D Builds
  gives supports), supports_from_bed_only, brim, brim_width. Walls, infill, layer height and whether there are
  supports are set in 3D Builds only, so the design, Try it and the print file agree.

Groups (print pieces) are the 3MF's objects, one per build item, in file order. Each piece keeps the pose 3D Builds
gave it, moved so its footprint is centered on (0, 0) with its lowest point at Z = 0: the "piece coordinates" that
analysis.json reports in. p3d.layout then places the pieces on the user's printer's plates.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import trimesh

from . import print_settings as ps
from .filament import hidden_parts, normalize_color, normalize_material, resolve_overlaps
from .files import PARTS_JSON, part_stl, print_filament_stl, print_stl, read_json, write_json
from .layout import arrange, bed_exclude, placement_matrix
from .meshutil import fuse, place_on_bed, round_list, transformed

BUILDS_3MF = Path("out") / "builds" / "print.3mf"
PLATE_FILE = re.compile(r"^print-plate-(\d+)(?:-.*)?\.3mf$")
PRINT_SETTINGS_JSON = "print-settings.json"
CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
# settings 3D Builds owns: a print-settings.json that names them is refused
BUILDS_KEYS = ("walls", "infill", "layer_height")
EXTRA_KEYS = ("top_layers", "bottom_layers", "infill_pattern", "supports", "supports_from_bed_only", "brim",
              "brim_width")
FALLBACK_COLORS = ["#E8E4DA", "#1A1A1A", "#D97757", "#4E79A7", "#59A14F", "#EDC948", "#B07AA1", "#9C755F"]


class BuildsError(ValueError):
    """The 3D Builds file or print-settings.json cannot be used; the message says what to change."""


# --------------------------------------------------------------------- reading the 3MF
def _slug(text: str, taken: set) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    if s and not s[0].isalpha():
        s = "p_" + s
    if not s:   # a name in another script (such as Japanese): number it
        s, k = "piece_1", 2
        while s in taken:
            s, k = f"piece_{k}", k + 1
    base, k = s, 2
    while s in taken:
        s, k = f"{base}_{k}", k + 1
    taken.add(s)
    return s


def _matrix(attr: str | None) -> np.ndarray:
    """3MF transform "m00 m01 m02 m10 ... m32" (row vectors) -> 4x4 column-vector matrix."""
    M = np.eye(4)
    if attr:
        v = [float(x) for x in attr.split()]
        if len(v) != 12:
            raise BuildsError(f"unreadable 3MF transform {attr!r}")
        M[:3, :3] = np.array(v[:9]).reshape(3, 3).T
        M[:3, 3] = v[9:]
    return M


def _mesh(obj: ET.Element) -> trimesh.Trimesh | None:
    mesh = obj.find(f"{CORE}mesh")
    if mesh is None:
        return None
    verts = np.array([[float(v.get(k)) for k in "xyz"] for v in mesh.iter(f"{CORE}vertex")], dtype=float)
    faces = np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in mesh.iter(f"{CORE}triangle")], dtype=int)
    if not len(verts) or not len(faces):
        return None
    return trimesh.Trimesh(vertices=verts, faces=faces, process=True)


def _settings_config(z: zipfile.ZipFile) -> dict[str, dict]:
    """Metadata/model_settings.config: {object id: {"meta": {...}, "parts": {part id: {...}}}}."""
    if "Metadata/model_settings.config" not in z.namelist():
        return {}
    root = ET.fromstring(z.read("Metadata/model_settings.config"))
    out = {}
    for o in root.iter("object"):
        meta = {m.get("key"): m.get("value") for m in o.findall("metadata")}
        parts = {p.get("id"): {m.get("key"): m.get("value") for m in p.findall("metadata")} for p in o.findall("part")}
        out[o.get("id")] = {"meta": meta, "parts": parts}
    return out


def read_builds_3mf(path: str | Path) -> list[dict]:
    """Pieces of a 3D Builds print file, in build order.

    Each piece: {"name", "settings" (plain words), "parts": [{"name", "mesh" (bed coordinates), "slot" (1-based
    filament slot or None), "color"}]}."""
    path = Path(path)
    if not path.is_file():
        raise BuildsError(f"{path} not found: write it with the 3D Builds command "
                          f"($cad <root>/project --3mf {path})")
    with zipfile.ZipFile(path) as z:
        try:
            root = ET.fromstring(z.read("3D/3dmodel.model"))
        except KeyError:
            raise BuildsError(f"{path} has no 3D/3dmodel.model: not a 3MF file") from None
        cfg = _settings_config(z)
    res = root.find(f"{CORE}resources")
    build = root.find(f"{CORE}build")
    if res is None or build is None:
        raise BuildsError(f"{path}: the 3MF model has no resources or build")
    colors = {b.get("id"): [c.get("displaycolor") for c in b] for b in res if b.tag.endswith("basematerials")}
    objects = {o.get("id"): o for o in res.findall(f"{CORE}object")}

    def color_of(o):
        pid, pindex = o.get("pid"), o.get("pindex")
        if pid in colors and pindex is not None and int(pindex) < len(colors[pid]):
            return normalize_color(colors[pid][int(pindex)][:7])
        return None

    pieces = []
    for item in build.findall(f"{CORE}item"):
        oid = item.get("objectid")
        o = objects.get(oid)
        if o is None:
            raise BuildsError(f"{path}: build item names object {oid}, which the file does not have")
        T = _matrix(item.get("transform"))
        ocfg = cfg.get(oid, {"meta": {}, "parts": {}})
        name = ocfg["meta"].get("name") or o.get("name") or f"Object {oid}"
        parts = []
        comps = o.find(f"{CORE}components")
        if comps is not None:
            for c in comps.findall(f"{CORE}component"):
                co = objects.get(c.get("objectid"))
                m = _mesh(co) if co is not None else None
                if m is None:
                    raise BuildsError(f"{path}: object {name!r} has a component without a mesh")
                pmeta = ocfg["parts"].get(c.get("objectid"), {})
                parts.append({"name": pmeta.get("name") or co.get("name") or name,
                              "mesh": transformed(m, T @ _matrix(c.get("transform"))),
                              "slot": int(pmeta["extruder"]) if pmeta.get("extruder") else None,
                              "color": color_of(co)})
        else:
            m = _mesh(o)
            if m is None:
                raise BuildsError(f"{path}: object {name!r} has no mesh")
            slot = ocfg["meta"].get("extruder")
            parts.append({"name": name, "mesh": transformed(m, T), "slot": int(slot) if slot else None,
                          "color": color_of(o)})
        pieces.append({"name": name, "settings": _plain_settings(ocfg["meta"], name), "parts": parts})
    if not pieces:
        raise BuildsError(f"{path} has no printed parts: give the parts to print `made by print` in 3D Builds")
    return pieces


def _plain_settings(meta: dict, name: str) -> dict:
    """Bambu Studio keys 3D Builds writes on an object -> plain-word settings (p3d.print_settings)."""
    out = {}
    try:
        if meta.get("wall_loops"):
            out["walls"] = int(meta["wall_loops"])
        if meta.get("sparse_infill_density"):
            out["infill"] = float(meta["sparse_infill_density"].rstrip("%"))
            out["infill"] = int(out["infill"]) if out["infill"] == int(out["infill"]) else out["infill"]
        if meta.get("layer_height"):
            out["layer_height"] = float(meta["layer_height"])
    except ValueError as e:
        raise BuildsError(f"object {name!r}: unreadable setting in the 3D Builds file ({e})") from None
    if meta.get("enable_support") == "1":
        out["supports"] = "normal"
    return out


# --------------------------------------------------------------------- the design's files
_PART_RE = re.compile(r'^\s*part\s+"((?:[^"\\]|\\.)*)"\s*\{(.*?)^\}', re.S | re.M)


def read_project_parts(project: str | Path | None) -> dict[str, dict]:
    """{part title: {"color", "material"}} from the design's *.part.txt files (first color / material line)."""
    out = {}
    if not project:
        return out
    for f in sorted(Path(project).glob("*.part.txt")):
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in _PART_RE.finditer(text):
            body = m.group(2)
            col = re.search(r'^\s*color\s+"(#[0-9A-Fa-f]{6})"', body, re.M)
            mat = re.search(r'^\s*material\s+"([^"]+)"', body, re.M)
            out.setdefault(m.group(1), {"color": col.group(1) if col else None,
                                        "material": mat.group(1) if mat else None})
    return out


def load_extra_settings(d: Path, pieces: dict[str, str]) -> tuple[dict, dict, str]:
    """print-settings.json -> (model settings, {group id: settings}, reason). pieces: {object name or id: group id}."""
    f = d / PRINT_SETTINGS_JSON
    if not f.is_file():
        return {}, {}, ""
    try:
        raw = read_json(f)
    except json.JSONDecodeError as e:
        raise BuildsError(f"{f.name} is not valid JSON ({e})") from None
    unknown = sorted(set(raw) - {"model", "pieces", "reason"})
    if unknown:
        raise BuildsError(f"{f.name}: unknown keys {unknown} (use model, pieces, reason)")

    def check(s: dict, where: str, whole: bool) -> dict:
        owned = [k for k in s if k in BUILDS_KEYS]
        if owned:
            raise BuildsError(f"{f.name} {where}: {', '.join(owned)} belong in 3D Builds, in the part's "
                              "`made by print(walls:, infill:, layer:)`, not here")
        bad = [k for k in s if k not in EXTRA_KEYS]
        if bad:
            raise BuildsError(f"{f.name} {where}: unknown settings {bad} (choices: {', '.join(EXTRA_KEYS)})")
        if s.get("supports") in ("none", False):
            raise BuildsError(f"{f.name} {where}: turn supports off in 3D Builds (`supports: false` in the part's "
                              "`made by print(...)`); here only their kind, \"normal\" or \"tree\"")
        try:
            return ps.normalize(s, whole_model=whole)
        except ValueError as e:
            raise BuildsError(f"{f.name} {where}: {e}") from None

    model = check(raw.get("model") or {}, "model", True)
    groups = {}
    for key, s in (raw.get("pieces") or {}).items():
        if key not in pieces:
            raise BuildsError(f"{f.name}: piece {key!r} is not in the 3D Builds print file "
                              f"(pieces: {', '.join(sorted(pieces))})")
        groups[pieces[key]] = check(s, f"piece {key!r}", False)
    return model, groups, str(raw.get("reason") or "")


# --------------------------------------------------------------------- writing the model folder
def _merge(builds: dict, extra: dict, where: str) -> dict:
    out = dict(builds)
    for k, v in extra.items():
        if k == "supports":
            if builds.get("supports") is None:
                raise BuildsError(f"print-settings.json gives {where} {v} supports, but 3D Builds prints it without "
                                  "supports: add `supports: true` to its `made by print(...)` first")
        out[k] = v
    return out


def builds_files(d: Path) -> tuple[list[Path], list[str]]:
    """The print file(s) 3D Builds wrote into out/builds/: print.3mf, or print-plate-N[-material].3mf in plate order.

    Returns (files, notes). When both kinds are there, the newer set wins and a note names the older one."""
    folder = d / BUILDS_3MF.parent
    single = [folder / BUILDS_3MF.name] if (folder / BUILDS_3MF.name).is_file() else []
    plates = sorted((f for f in folder.glob("print-plate-*.3mf") if PLATE_FILE.match(f.name)),
                    key=lambda f: int(PLATE_FILE.match(f.name).group(1)))
    if not single and not plates:
        raise BuildsError(f"{folder / BUILDS_3MF.name} not found: write it with the 3D Builds command "
                          f"($cad <root>/project --3mf {folder / BUILDS_3MF.name})")
    if single and plates:
        newer_plates = max(f.stat().st_mtime for f in plates) > single[0].stat().st_mtime
        used, old = (plates, single) if newer_plates else (single, plates)
        return used, [f"Read {', '.join(f.name for f in used)}; ignored the older {', '.join(f.name for f in old)} "
                      "(delete out/builds/print*.3mf before writing the print file again)"]
    return single or plates, []


def import_dir(d: str | Path, project: str | Path | None = None, title: str | None = None) -> dict:
    """Read the 3D Builds print file(s) in out/builds/ and write parts.json, out/parts/, out/print/ and analysis.json.
    Returns a summary."""
    from .printer import load_printer   # imported here so `python -m p3d.printer` stays warning-free
    d = Path(d).resolve()
    files, file_notes = builds_files(d)
    pieces = []
    for i, f in enumerate(files):
        for p in read_builds_3mf(f):
            for pt in p["parts"]:
                pt["file"] = i
            pieces.append(p)
    proj = read_project_parts(project)

    taken: set = set()
    gids = [_slug(p["name"], taken) for p in pieces]
    names = {**{p["name"]: g for p, g in zip(pieces, gids)}, **{g: g for g in gids}}
    extra_model, extra_groups, reason = load_extra_settings(d, names)

    # layer height: one for the whole model (every piece on a plate shares its layers)
    layers = {p["settings"].get("layer_height") for p in pieces}
    if len(layers) > 1:
        raise BuildsError("the printed parts have different layer heights in 3D Builds "
                          f"({', '.join(sorted(str(x or 'default') for x in layers))}): give them all the same "
                          "`layer:` in `made by print(...)`")
    model_settings = dict(extra_model)
    # the kind of supports for the whole model reaches only the pieces 3D Builds gives supports; the others keep none
    support_kind = model_settings.pop("supports", None)
    if support_kind and not any(p["settings"].get("supports") for p in pieces):
        raise BuildsError(f"print-settings.json gives the model {support_kind} supports, but 3D Builds prints every "
                          "piece without supports: add `supports: true` to a part's `made by print(...)` first")
    if layers and next(iter(layers)) is not None:
        model_settings["layer_height"] = next(iter(layers))

    # filaments: only multi-color files (a slot above 1) take the multi-color path; one-color models keep none.
    # Slots are per file, and 3D Builds puts each plastic in a file of its own, so across files the filaments are
    # told apart by color and material (the slots of one file always stay apart).
    all_parts = [pt for p in pieces for pt in p["parts"]]
    multicolor = any(pt["slot"] and pt["slot"] >= 2 for pt in all_parts)
    filaments, fil_of = [], {}
    if multicolor:
        by_key: dict = {}     # (color, material) -> (filament id, file it was first used in)
        for i in range(len(files)):
            here = [pt for pt in all_parts if pt["file"] == i]
            for s in sorted({pt["slot"] or 1 for pt in here}):
                users = [pt for pt in here if (pt["slot"] or 1) == s]
                info = next((proj[pt["name"]] for pt in users if pt["name"] in proj), {})
                color = info.get("color") or next((pt["color"] for pt in users if pt["color"]), None)
                material = normalize_material(info.get("material"))
                key = (normalize_color(color), material) if color else ("unknown", i, s)
                if key in by_key and by_key[key][1] == i:
                    key = key + (i, s)      # two slots of one file with the same color and material stay apart
                if key not in by_key:
                    n = len(filaments) + 1
                    by_key[key] = (f"slot{n}", i)
                    filaments.append({"id": f"slot{n}", "label": f"Filament {n}",
                                      "color": normalize_color(color or FALLBACK_COLORS[(n - 1) % len(FALLBACK_COLORS)]),
                                      "material": material, "color_known": bool(color)})
                fil_of[(i, s)] = by_key[key][0]

    out = d / "out"
    for sub in ("parts", "print"):
        if (out / sub).exists():
            shutil.rmtree(out / sub)
        (out / sub).mkdir(parents=True, exist_ok=True)

    parts_out, group_meshes, group_parts = [], {}, {}
    part_taken: set = set()
    for p, g in zip(pieces, gids):
        fused = fuse([pt["mesh"] for pt in p["parts"]])
        _, C = place_on_bed(fused, (0, 0, 0))   # piece coordinates: footprint centered on (0, 0), bottom at Z = 0
        ids = []
        for pt in p["parts"]:
            pid = g if len(p["parts"]) == 1 else _slug(f"{g}_{pt['name']}", part_taken | set(gids))
            part_taken.add(pid)
            m = transformed(pt["mesh"], C)
            m.export(part_stl(d, pid))
            lo, hi = m.bounds
            info = proj.get(pt["name"], {})
            parts_out.append({
                "id": pid, "label": pt["name"], "color": normalize_color(info.get("color") or pt["color"] or "#E8E4DA"),
                "print_group": g, "filament": fil_of[(pt["file"], pt["slot"] or 1)] if multicolor else None,
                "material": info.get("material"),
                "bbox_mm": {"min": round_list(lo), "max": round_list(hi), "size": round_list(hi - lo)},
                "volume_mm3": round(float(m.volume), 1), "watertight": bool(m.is_watertight),
            })
            ids.append(pid)
            group_meshes.setdefault(g, []).append(m)
        group_parts[g] = ids

    printer = load_printer(d)
    notes = list(file_notes)
    if len(files) > 1 and not multicolor:
        notes.append(f"3D Builds wrote {len(files)} print files ({', '.join(f.name for f in files)}) because the parts use "
                     "different plastics. The plugin lays every piece out together and writes them with one material: "
                     "print each plastic's pieces on their own (export one model per plastic), or give them one material")
    ptxt = Path(project) / "printer.txt" if project else None
    if ptxt is not None and ptxt.is_file():
        try:
            bp = json.loads(ptxt.read_text(encoding="utf-8"))
            bed = [float(v) for v in bp.get("bed", [])]
        except (ValueError, TypeError, AttributeError):
            bp, bed = {}, []
        mine = [float(v) for v in printer["build_volume_mm"]]
        if bed and sorted(bed[:2]) != sorted(mine[:2]):
            notes.append(f"3D Builds lays the parts out for {bp.get('name', 'another printer')} "
                         f"({'×'.join(f'{v:g}' for v in bed)} mm), not for {printer['name']} "
                         f"({'×'.join(f'{v:g}' for v in mine)} mm): set project/printer.txt to the user's printer so "
                         "Build it shows the same bed")
    posed = {g: fuse(ms) for g, ms in group_meshes.items()}
    lay = arrange(posed, printer["build_volume_mm"], printer["part_spacing_mm"], bed_exclude(printer))
    meshes = {pp["id"]: pp for pp in parts_out}
    group_info = {}
    for p, g in zip(pieces, gids):
        piece = lay["pieces"][g]
        M = placement_matrix(posed[g], piece, lay["plate_pitch_mm"])
        pm = transformed(posed[g], M)
        pm.export(print_stl(d, g))
        group_info[g] = {"rotation_deg": [0.0, 0.0, 0.0], "bed_face": "print_bed in 3D Builds",
                         "matrix": [round_list(r, 6) for r in M], "parts": group_parts[g],
                         "size_mm": round_list(pm.extents, 2), "plate": piece["plate"],
                         "bed_turn_deg": piece["turn_deg"], "bed_fit": piece["fit"]}
        if multicolor:
            fids = [meshes[pid]["filament"] for pid in group_parts[g]]
            if len(set(fids)) == 1:
                regions = {fids[0]: None}
            else:
                pms = group_meshes[g]
                regions = resolve_overlaps(pms, fids)
                for fid, rm in regions.items():
                    transformed(rm, M).export(print_filament_stl(d, g, fid))
                group_info[g]["hidden_parts"] = [group_parts[g][i] for i in hidden_parts(pms, fids)]
            group_info[g]["filaments"] = list(regions)

    from_builds = {g: p["settings"] for p, g in zip(pieces, gids) if p["settings"]}
    groups_settings = {}
    for p, g in zip(pieces, gids):
        s = {k: v for k, v in p["settings"].items() if k != "layer_height"}
        if support_kind and s.get("supports"):
            s["supports"] = support_kind
        s = _merge(s, extra_groups.get(g, {}), f"piece {p['name']!r}")
        if s:
            groups_settings[g] = s
    for g in extra_groups:
        if g not in groups_settings and extra_groups[g]:
            groups_settings[g] = extra_groups[g]

    if (d / PARTS_JSON).exists():
        shutil.copy2(d / PARTS_JSON, out / "parts.prev.json")
    pj = {
        "model": d.name,
        "title": title or (pieces[0]["name"] if len(pieces) == 1 else d.name),
        "units": "mm",
        "source": {"kind": "3d-builds", **({"file": files[0].relative_to(d).as_posix()} if len(files) == 1 else {}),
                   "files": [f.relative_to(d).as_posix() for f in files]},
        "print_orientation": {"groups": group_info},
        "print_layout": {"printer": printer["name"], "bed_mm": lay["bed_mm"], "spacing_mm": lay["spacing_mm"],
                         "edge_margin_mm": lay["edge_margin_mm"], "exclude_mm": lay["exclude_mm"],
                         "plates": lay["plates"], "plate_pitch_mm": lay["plate_pitch_mm"]},
        "objects": {g: p["name"] for p, g in zip(pieces, gids)},
        "filaments": [{k: f[k] for k in ("id", "label", "color", "material")} for f in filaments],
        "print_settings": {"model": model_settings, "groups": groups_settings, "reason": reason,
                           "from_3d_builds": from_builds,
                           "from_file": {"model": extra_model, "groups": extra_groups} if (extra_model or extra_groups)
                           else {}},
        "parts": parts_out,
    }
    write_json(d / PARTS_JSON, pj)

    from .analyze import BLOCKING, analyze_dir
    analysis = analyze_dir(d)
    findings = analysis["findings"]
    return {
        "model_dir": str(d),
        "pieces": {g: p["name"] for p, g in zip(pieces, gids)},
        "plates": lay["plates"],
        "size_mm": analysis["summary"]["size_mm"],
        "auto_check": analysis["summary"]["verdict_hint"],
        "critical_or_major": [f"{f['severity']}: {f['issue']}" for f in findings if f["severity"] in BLOCKING],
        "warnings": [f["issue"] for f in findings if f["severity"] == "warning"],
        "filament_colors_unknown": [f["id"] for f in filaments if not f["color_known"]],
        "notes": notes,
    }


def main(argv) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m p3d.builds", description=__doc__.split("\n\n")[0])
    ap.add_argument("dir", help="model folder (print3d/<model>)")
    ap.add_argument("--project", help="the 3D Builds design's project/ folder (colors and materials of the parts)")
    ap.add_argument("--title", help="title of the model (default: the printed part's name, or the folder name)")
    a = ap.parse_args(argv)
    try:
        res = import_dir(a.dir, project=a.project, title=a.title)
    except BuildsError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
