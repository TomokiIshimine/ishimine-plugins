"""Printer settings (build volume, nozzle size, material and so on), the user's printers and their fit tests.

    python -m p3d.printer DIR                         show the settings that apply to DIR (a model folder or print3d/)
    python -m p3d.printer --presets                   list the built-in presets
    python -m p3d.printer --find "A1 mini"            match a printer name to a preset key
    python -m p3d.printer --printers [DIR]            list the user's saved printers and their fit tests
    python -m p3d.printer --save DIR --preset bambu-a1 [--profile ID] [--nozzle 0.6] [--material PETG]
                          [--nozzle-mode dual] [--bed-type cool]
    python -m p3d.printer --save DIR --name "My printer" --volume 200x200x180 [--nozzle 0.4] [--material PLA]
    python -m p3d.printer --save DIR --profile ID     switch DIR to a saved printer

Lookup order (the first file found wins):
  1. <model folder>/printer.json
  2. <parent of the model folder (print3d/)>/printer.json
  3. The remembered printer: printer.json next to the runtime's virtual environment (the plugin data folder),
     written by `--save` so that the user's printer is known in every folder
  4. Defaults (220×220×250 mm, 0.4 mm nozzle, PLA)

`--save DIR` writes DIR/printer.json and also the remembered printer (add `--folder-only` to skip that).

The user's printers (several printers are fine) are kept by profile id in printers.json, in DIR (print3d/) and in the
plugin data folder; `--save` adds or updates the printer there. A profile id is the `profile` in printer.json, else the
preset key, else a slug of the name. The library also holds each printer's fit tests (`p3d.calibration --record`):
the latest test for the same nozzle and base material (first word: PLA, PETG...) sets `fit_mm` (press / slide / free
clearance per side, for round and flat fits) and `clearance_mm` (unless printer.json sets clearance_mm itself), and is
reported as `calibration`.

printer.json examples:
  {"preset": "bambu-a1-mini"}                         # use a preset as is
  {"preset": "bambu-h2d", "nozzle_mode": "dual"}      # dual-nozzle printing area of a two-nozzle printer
  {"preset": "ender3-v3-se", "nozzle_mm": 0.6}        # preset with some overrides
  {"preset": "bambu-a1", "bed_type": "cool"}          # build plate in use (Bambu Lab printers default to textured_pei)
  {"name": "My custom printer", "build_volume_mm": [200, 200, 180], "nozzle_mm": 0.4}
  {"profile": "x1c"}                                  # a printer saved in printers.json, by its profile id
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .files import read_json, write_json
from .print_settings import BED_TYPES, bed_type

PRINTER_JSON = "printer.json"
PRINTERS_JSON = "printers.json"   # the user's printers by profile id, with their fit tests
VENV_STAMP = ".p3d-requirements"   # written into the venv by setup_env.sh

DEFAULT = {
    "name": "Generic FDM (default)",
    "build_volume_mm": [220, 220, 250],
    "nozzle_mm": 0.4,
    "layer_height_mm": 0.2,
    "material": "PLA",
    "overhang_limit_deg": 45,
    "max_bridge_mm": 10,
    "clearance_mm": [0.2, 0.4],
    "min_bed_contact_mm2": 50,
    "part_spacing_mm": 6,
}

OVERRIDABLE = ("build_volume_mm", "nozzle_mm", "layer_height_mm", "material", "overhang_limit_deg",
               "max_bridge_mm", "clearance_mm", "min_bed_contact_mm2", "part_spacing_mm", "nozzle_mode", "bed_type",
               "bed_exclude_mm")
PROFILE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")

# build_volume_mm is [X (left-right), Y (front-back), Z (height)] in mm.
# Bambu Lab figures were checked against bambulab.com spec pages in November 2026. For two-nozzle printers,
# build_volume_mm is the single-nozzle printing area (the left nozzle on the H2C) and dual_nozzle_volume_mm the
# area both nozzles reach (used with "nozzle_mode": "dual"). bed_exclude_mm lists the areas the printer keeps free
# ([x0, y0, x1, y1] mm from the front-left corner), from bed_exclude_area in the printer profiles of
# BambuStudio resources/profiles/BBL; the layout never puts a piece there. Other brands are approximate
# manufacturer figures.
PRESETS = {
    "generic-220": {"name": "Generic FDM 220×220×250", "brand": "Generic", "build_volume_mm": [220, 220, 250]},
    "bambu-a1-mini": {"name": "Bambu Lab A1 mini", "brand": "Bambu Lab", "build_volume_mm": [180, 180, 180]},
    "bambu-a1": {"name": "Bambu Lab A1", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256]},
    "bambu-p1p": {"name": "Bambu Lab P1P", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256],
                  "bed_exclude_mm": [[0, 0, 18, 28]]},
    "bambu-p1s": {"name": "Bambu Lab P1S", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256],
                  "bed_exclude_mm": [[0, 0, 18, 28]]},
    "bambu-p2s": {"name": "Bambu Lab P2S", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256]},
    "bambu-x1c": {"name": "Bambu Lab X1 Carbon", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256],
                  "bed_exclude_mm": [[0, 0, 18, 28]], "aliases": ["X1C", "X1", "X1 Carbon"]},
    "bambu-x1e": {"name": "Bambu Lab X1E", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 256],
                  "bed_exclude_mm": [[0, 0, 18, 28]]},
    "bambu-x2d": {"name": "Bambu Lab X2D", "brand": "Bambu Lab", "build_volume_mm": [256, 256, 260],
                  "dual_nozzle_volume_mm": [235.5, 256, 256]},
    "bambu-h2s": {"name": "Bambu Lab H2S", "brand": "Bambu Lab", "build_volume_mm": [340, 320, 340]},
    "bambu-h2d": {"name": "Bambu Lab H2D", "brand": "Bambu Lab", "build_volume_mm": [325, 320, 325],
                  "dual_nozzle_volume_mm": [300, 320, 325]},
    "bambu-h2d-pro": {"name": "Bambu Lab H2D Pro", "brand": "Bambu Lab", "build_volume_mm": [325, 320, 325],
                      "dual_nozzle_volume_mm": [300, 320, 325], "aliases": ["H2DP"]},
    "bambu-h2c": {"name": "Bambu Lab H2C", "brand": "Bambu Lab", "build_volume_mm": [325, 320, 320],
                  "dual_nozzle_volume_mm": [300, 320, 320]},
    "bambu-h3c": {"name": "Bambu Lab H3C", "brand": "Bambu Lab", "build_volume_mm": [330, 320, 325]},
    "prusa-mk4": {"name": "Prusa MK4 / MK4S", "brand": "Prusa", "build_volume_mm": [250, 210, 220]},
    "prusa-core-one": {"name": "Prusa CORE One", "brand": "Prusa", "build_volume_mm": [250, 220, 270]},
    "prusa-mini": {"name": "Prusa MINI+", "brand": "Prusa", "build_volume_mm": [180, 180, 180]},
    "ender3-v3-se": {"name": "Creality Ender-3 V3 SE", "brand": "Creality", "build_volume_mm": [220, 220, 250]},
    "ender3-v3-ke": {"name": "Creality Ender-3 V3 KE", "brand": "Creality", "build_volume_mm": [220, 220, 240]},
    "creality-k1": {"name": "Creality K1 / K1C", "brand": "Creality", "build_volume_mm": [220, 220, 250]},
    "creality-k1-max": {"name": "Creality K1 Max", "brand": "Creality", "build_volume_mm": [300, 300, 300]},
    "elegoo-neptune4-pro": {"name": "ELEGOO Neptune 4 Pro", "brand": "ELEGOO", "build_volume_mm": [225, 225, 265]},
    "anycubic-kobra3": {"name": "Anycubic Kobra 3", "brand": "Anycubic", "build_volume_mm": [250, 250, 260]},
}
PRESET_ONLY_KEYS = ("brand", "aliases", "dual_nozzle_volume_mm")


def _read(path: Path) -> dict | None:
    return read_json(path) if path.is_file() else None


def user_data_dir() -> Path | None:
    """The plugin data folder (the parent of the venv setup_env.sh made), or None outside that venv."""
    venv = Path(sys.prefix)
    if (venv / VENV_STAMP).is_file():
        return venv.parent
    return None


def user_printer_path() -> Path | None:
    """printer.json in the plugin data folder, or None outside the runtime's venv."""
    data = user_data_dir()
    return data / PRINTER_JSON if data is not None else None


def user_library_path() -> Path | None:
    """printers.json in the plugin data folder, or None outside the runtime's venv."""
    data = user_data_dir()
    return data / PRINTERS_JSON if data is not None else None


def resolve(cfg: dict | None) -> dict:
    out = dict(DEFAULT)
    if not cfg:
        out["source"] = "default"
        return out
    preset = cfg.get("preset")
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"Unknown preset: {preset} (choices: {', '.join(PRESETS)})")
        out.update({k: v for k, v in PRESETS[preset].items() if k not in ("brand", "aliases")})
    out.update({k: v for k, v in cfg.items() if k != "preset"})
    out["preset"] = preset
    mode = out.get("nozzle_mode", "single")
    if mode not in ("single", "dual"):
        raise ValueError(f"nozzle_mode must be single or dual, not {mode}")
    if mode == "dual" and "build_volume_mm" not in cfg:
        if not out.get("dual_nozzle_volume_mm"):
            raise ValueError(f"{out['name']} has no dual-nozzle printing area (nozzle_mode: dual)")
        out["build_volume_mm"] = list(out["dual_nozzle_volume_mm"])
    bed = bed_type(out)   # raises on an unknown bed type
    if bed is not None:
        out["bed_type"] = bed
    return out


def load_printer(model_dir: str | Path) -> dict:
    model_dir = Path(model_dir)
    lib = load_library(model_dir)
    cfg, source = find_printer_cfg(model_dir, lib)
    if cfg is None:
        return resolve(None)
    p = resolve(cfg)
    p["source"] = str(source)
    p["remembered"] = source == user_printer_path()
    attach_calibration(p, cfg, lib)
    return p


def find_printer_cfg(model_dir: Path, lib: dict | None = None) -> tuple[dict | None, Path | None]:
    """The printer.json that applies to model_dir (profile references filled in from printers.json) and its path."""
    lib = load_library(model_dir) if lib is None else lib
    cands = [model_dir / PRINTER_JSON, model_dir.parent / PRINTER_JSON]
    remembered = user_printer_path()
    if remembered is not None:
        cands.append(remembered)
    for cand in cands:
        cfg = _read(cand)
        if cfg is not None:
            return expand_profile(cfg, lib), cand
    return None, None


# --------------------------------------------------------------------- the user's printers (printers.json)
def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def profile_id(cfg: dict | None) -> str | None:
    """Profile id of a printer.json: its `profile`, else the preset key, else a slug of its name."""
    if not cfg:
        return None
    pid = cfg.get("profile") or cfg.get("preset") or (_slug(cfg["name"]) if cfg.get("name") else None)
    return pid or None


def check_profile_id(pid: str) -> str:
    if not PROFILE_RE.match(pid):
        raise ValueError(f"profile id must be lowercase letters, digits and hyphens (e.g. a1-mini), not {pid!r}")
    return pid


def library_paths(d: Path) -> list[Path]:
    """printers.json files that apply to d, nearest first: d, its parent (print3d/ for a model folder), data folder."""
    d = Path(d)
    out = [d / PRINTERS_JSON, d.parent / PRINTERS_JSON]
    lib = user_library_path()
    if lib is not None:
        out.append(lib)
    seen, uniq = set(), []
    for p in out:
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def load_library(d: Path) -> dict:
    """{profile id: {"settings": printer.json values, "calibration": [fit tests, oldest first], "found_in": [...]}}.

    Settings come from the nearest printers.json that has the printer; fit tests from every printers.json are merged
    (the same test recorded in two places counts once)."""
    out: dict = {}
    for path in library_paths(d):
        data = _read(path)
        if not data:
            continue
        for pid, entry in (data.get("printers") or {}).items():
            cur = out.setdefault(pid, {"settings": None, "calibration": [], "found_in": []})
            if cur["settings"] is None and entry.get("settings"):
                cur["settings"] = dict(entry["settings"])
            for test in entry.get("calibration") or []:
                if test not in cur["calibration"]:
                    cur["calibration"].append(test)
            cur["found_in"].append(str(path))
    for cur in out.values():
        cur["calibration"].sort(key=lambda t: (str(t.get("date", "")), str(t.get("recorded_at", ""))))
    return out


def expand_profile(cfg: dict, lib: dict) -> dict:
    """A printer.json that names only a profile ({"profile": "x1c"}) gets that printer's saved settings."""
    if cfg.get("preset") or cfg.get("name") or not cfg.get("profile"):
        return cfg
    entry = lib.get(cfg["profile"])
    if not entry or not entry.get("settings"):
        raise ValueError(f"printer profile {cfg['profile']!r} is not in any printers.json "
                         f"(save it first with p3d.printer --save DIR --preset ... --profile {cfg['profile']})")
    return {**entry["settings"], **cfg}


def _base_material(material) -> str:
    return str(material or "PLA").strip().split()[0].upper() if str(material or "").strip() else "PLA"


def _same_setup(test: dict, p: dict) -> bool:
    return (_base_material(test.get("material")) == _base_material(p.get("material"))
            and abs(float(test.get("nozzle_mm", 0)) - float(p.get("nozzle_mm", 0))) < 0.01)


def _test_summary(test: dict) -> dict:
    return {k: test.get(k) for k in ("date", "material", "nozzle_mm", "fit_mm", "clearance_mm", "dimensions",
                                      "warnings", "test")}


def attach_calibration(p: dict, cfg: dict, lib: dict) -> None:
    """Add profile, calibration (latest fit test for this nozzle and base material), fit_mm and calibrated
    clearance_mm to resolved settings p. Fit tests for another nozzle or material are listed in calibration_other."""
    pid = profile_id(cfg)
    p["profile"] = pid
    tests = (lib.get(pid) or {}).get("calibration", []) if pid else []
    match = [t for t in tests if _same_setup(t, p)]
    p["calibration"] = _test_summary(match[-1]) if match else None
    other = [t for t in tests if t not in match]
    if other:
        p["calibration_other"] = [{k: t.get(k) for k in ("date", "material", "nozzle_mm")} for t in other]
    if match:
        test = match[-1]
        p["fit_mm"] = test.get("fit_mm")
        if "clearance_mm" not in cfg and test.get("clearance_mm"):
            p["clearance_mm"] = list(test["clearance_mm"])
            p["clearance_source"] = "calibration"


def _update_library(path: Path, pid: str, settings: dict | None = None, test: dict | None = None) -> None:
    data = _read(path) or {}
    printers = data.setdefault("printers", {})
    entry = printers.setdefault(pid, {})
    if settings is not None:
        entry["settings"] = {k: v for k, v in settings.items() if k != "profile"}
    if test is not None:
        tests = entry.setdefault("calibration", [])
        if test not in tests:
            tests.append(test)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, data)


def save_calibration(d: Path, pid: str, settings: dict, test: dict) -> list[str]:
    """Add a fit test to printer pid in d/printers.json (d = print3d/) and in the data folder's printers.json.
    The printer's settings are stored too if that library does not have them yet."""
    written = []
    for path in [Path(d) / PRINTERS_JSON] + ([user_library_path()] if user_library_path() is not None else []):
        if path.resolve() in {Path(w).resolve() for w in written}:
            continue
        has = ((_read(path) or {}).get("printers") or {}).get(pid, {}).get("settings")
        _update_library(path, pid, settings=None if has else settings, test=test)
        written.append(str(path))
    return written


# --------------------------------------------------------------------- name matching
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("bambu lab", "").replace("bambulab", ""))


def find_preset(text: str) -> list[str]:
    """Preset keys whose name, key or aliases match text ("a1 mini", "P1S", "X1 Carbon"), best first."""
    q = _norm(text)
    if not q:
        return []
    exact, partial = [], []
    for key, v in PRESETS.items():
        names = [key, key.split("-", 1)[-1], v["name"], *v.get("aliases", []), *v["name"].split(" / ")]
        normed = {_norm(n) for n in names}
        if q in normed:
            exact.append(key)
        elif any(q in n for n in normed if n):
            partial.append(key)
    return exact or partial


# --------------------------------------------------------------------- CLI
def _volume(text: str) -> list[float]:
    vals = [float(v) for v in re.split(r"[x×*, ]+", text.strip()) if v]
    if len(vals) != 3:
        raise argparse.ArgumentTypeError("give the build volume as X×Y×Z in mm, e.g. 256x256x256")
    return vals


def save(target_dir: Path, cfg: dict, folder_only: bool = False) -> dict:
    """Write target_dir/printer.json (and the remembered printer unless folder_only), and add or update the printer
    in printers.json (target_dir and the data folder) under its profile id."""
    resolve(cfg)   # fail before writing anything if the settings are invalid
    pid = check_profile_id(profile_id(cfg) or "printer")
    cfg = {"profile": pid, **{k: v for k, v in cfg.items() if k != "profile"}}
    target_dir.mkdir(parents=True, exist_ok=True)
    written = [target_dir / PRINTER_JSON]
    remembered = None if folder_only else user_printer_path()
    if remembered is not None:
        written.append(remembered)
    for path in written:
        write_json(path, cfg)
    libs = [target_dir / PRINTERS_JSON] + ([user_library_path()] if user_library_path() is not None else [])
    for path in libs:
        _update_library(path, pid, settings=cfg)
    return {"saved": [str(p) for p in written], "libraries": [str(p) for p in libs], "remembered": remembered is not None,
            "profile": pid, "settings": load_printer(target_dir / "_")}


def list_printers(d: Path) -> dict:
    """The user's saved printers (printers.json) with their fit tests, and which one applies to d."""
    d = Path(d)
    lib = load_library(d)
    try:
        active = load_printer(d).get("profile")
    except ValueError:
        active = None
    out = []
    for pid, entry in sorted(lib.items()):
        st = entry.get("settings") or {}
        try:
            r = resolve(st) if st else {}
        except ValueError as e:
            r = {"error": str(e)}
        out.append({"profile": pid, "active": pid == active, "name": r.get("name"), "preset": st.get("preset"),
                    "build_volume_mm": r.get("build_volume_mm"), "nozzle_mm": r.get("nozzle_mm"),
                    "material": r.get("material"), "error": r.get("error"),
                    "fit_tests": [{k: t.get(k) for k in ("date", "material", "nozzle_mm", "fit_mm")}
                                  for t in entry.get("calibration", [])],
                    "found_in": entry.get("found_in")})
    return {"active": active, "printers": out}


def _list_presets() -> None:
    brand = None
    for k, v in PRESETS.items():
        if v["brand"] != brand:
            brand = v["brand"]
            print(f"# {brand}")
        dual = v.get("dual_nozzle_volume_mm")
        extra = f"   (dual-nozzle printing: {' × '.join(map(str, dual))} mm)" if dual else ""
        print(f"{k:22s} {v['name']:28s} {' × '.join(map(str, v['build_volume_mm']))} mm{extra}")


def main(argv):
    ap = argparse.ArgumentParser(prog="python -m p3d.printer", description=__doc__.split("\n\n")[0])
    ap.add_argument("dir", nargs="?", default=".", help="model folder or print3d/ folder")
    ap.add_argument("--presets", action="store_true", help="list the presets")
    ap.add_argument("--find", metavar="NAME", help="match a printer name to preset keys")
    ap.add_argument("--printers", action="store_true", help="list the user's saved printers (printers.json)")
    ap.add_argument("--save", metavar="DIR", help="write DIR/printer.json and remember it as the user's printer")
    ap.add_argument("--folder-only", action="store_true", help="with --save: do not change the remembered printer")
    ap.add_argument("--preset")
    ap.add_argument("--profile", help="profile id of the printer (lowercase slug); alone with --save: switch to it")
    ap.add_argument("--name")
    ap.add_argument("--volume", type=_volume, metavar="XxYxZ")
    ap.add_argument("--nozzle", type=float)
    ap.add_argument("--material")
    ap.add_argument("--nozzle-mode", choices=["single", "dual"])
    ap.add_argument("--bed-type", choices=list(BED_TYPES), help="build plate in use (Bambu Lab: textured_pei by default)")
    a = ap.parse_args(argv)
    try:
        return _run(ap, a)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def _run(ap: argparse.ArgumentParser, a: argparse.Namespace) -> int:

    if a.presets:
        _list_presets()
        return 0
    if a.find:
        keys = find_preset(a.find)
        print(json.dumps([{"preset": k, **{f: PRESETS[k][f] for f in ("name", "build_volume_mm")}} for k in keys],
                         ensure_ascii=False, indent=2))
        return 0 if keys else 1
    if a.printers:
        print(json.dumps(list_printers(Path(a.dir)), ensure_ascii=False, indent=2))
        return 0
    if a.save:
        if a.preset or a.name:
            if not (a.preset or a.volume):
                ap.error("--save with --name needs --volume")
            cfg = {"preset": a.preset} if a.preset else {"name": a.name}
            if a.profile:
                cfg["profile"] = check_profile_id(a.profile)
        elif a.profile:
            entry = load_library(Path(a.save)).get(a.profile)
            if not entry or not entry.get("settings"):
                ap.error(f"no saved printer with profile {a.profile!r} (see --printers)")
            cfg = {"profile": a.profile, **{k: v for k, v in entry["settings"].items() if k != "profile"}}
        else:
            ap.error("--save needs --preset, --name together with --volume, or --profile of a saved printer")
        for key, val in (("name", a.name if a.preset else None), ("build_volume_mm", a.volume),
                         ("nozzle_mm", a.nozzle), ("material", a.material), ("nozzle_mode", a.nozzle_mode),
                         ("bed_type", a.bed_type)):
            if val is not None:
                cfg[key] = val
        print(json.dumps(save(Path(a.save), cfg, a.folder_only), ensure_ascii=False, indent=2))
        return 0
    p = load_printer(a.dir)
    p["remembered_printer_file"] = str(user_printer_path() or "")
    print(json.dumps(p, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
