"""Model folder layout and file helpers shared by every p3d module.

    <model folder>/
      build.json            the 3D Builds design (artifact URL and slug, project folder); written by Claude
      print-settings.json   slicer settings 3D Builds cannot hold (optional; see p3d.builds)
      parts.json            the printed parts and pieces (written by p3d.builds from the 3D Builds print file)
      analysis.json         automatic printability measurements (written by p3d.analyze)
      out/builds/print.3mf  the print file written by the 3D Builds command (--3mf; print-plate-N*.3mf for several plastics)
      out/builds/checks.txt what the 3D Builds checks said (min_wall, overhangs, gap, fit); written by Claude
      out/parts/<id>.stl    mesh per part, piece coordinates
      out/print/<group>.stl one piece as placed on its plate
      out/print/<group>.<filament>.stl  multi-color models: that piece's volume printed with one filament
      out/final/            print files (written by p3d.export)
"""
from __future__ import annotations

import json
from pathlib import Path

import trimesh

PARTS_JSON = "parts.json"
ANALYSIS_JSON = "analysis.json"


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data, **kwargs) -> None:
    """Write UTF-8 JSON with non-ASCII text kept readable. kwargs go to json.dumps (such as default=)."""
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, **kwargs), encoding="utf-8")


def part_stl(d: Path, part_id: str) -> Path:
    return Path(d) / "out" / "parts" / f"{part_id}.stl"


def print_stl(d: Path, group: str) -> Path:
    return Path(d) / "out" / "print" / f"{group}.stl"


def print_filament_stl(d: Path, group: str, filament: str) -> Path:
    return Path(d) / "out" / "print" / f"{group}.{filament}.stl"


def load_mesh(path: Path) -> trimesh.Trimesh:
    return trimesh.load_mesh(path, process=True)


def load_dir(d: str | Path) -> tuple[dict, dict[str, trimesh.Trimesh]]:
    """parts.json and the mesh of every part (piece coordinates), keyed by part id (in parts.json order)."""
    d = Path(d)
    pj = read_json(d / PARTS_JSON)
    return pj, {p["id"]: load_mesh(part_stl(d, p["id"])) for p in pj["parts"]}
