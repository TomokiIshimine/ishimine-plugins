# print3d-modeler test fixtures

Print files written by Claude 3D Builds, used by `.github/scripts/smoke_print3d.sh`. CI cannot run 3D Builds, so the
smoke test reads these files the way the plugin reads `out/builds/print*.3mf` in a model folder.

| File | Design | What it covers |
|---|---|---|
| `phone-stand.3mf` | `plugins/print3d-modeler/skills/model/examples/phone_stand.part.txt` | one piece, walls and infill from `made by print` |
| `box-with-lid.3mf` | `plugins/print3d-modeler/skills/model/examples/box_with_lid/` | two pieces, each on its own `print_bed` face |
| `multicolor-plate-1.3mf`, `multicolor-plate-2-pla.3mf` | `multicolor/` | multi-color piece; 3D Builds writes one file per plastic (PLA and PLA Matte) |
| `settings.3mf` | `settings/` | per-piece walls, infill, layer height and supports |
| `inlay.3mf` | `inlay/` | a small part set into a bigger one: 3D Builds lists the bigger part first, so the inlay keeps its color |
| `layers.3mf` | `layers/` | a 0.5 mm color layer at the printer's layer height |
| `layers-0.3.3mf` | `layers/` with `layer: 0.3` added to `made by print` in both parts | the same layer at 0.3 mm (under 2 layers) |
| `fit-test.3mf` | the design `python -m p3d.calibration --partdown DIR --lang en` writes | the fit test piece |

`sources.json` holds the SHA-256 of every design file each print file was made from. The smoke test fails when a design
changes without its print file being made again.

## Making a print file again

1. Open the design folder as a 3D Builds project (for `fit-test.3mf`, first write it with
   `python -m p3d.calibration --partdown DIR --lang en` from `plugins/print3d-modeler/runtime`).
2. Export the print file: `sh <3D Builds CLI> <project folder> --3mf <name>.3mf`. With several plastics 3D Builds adds
   `-plate-N[-plastic]` to the name; keep those names.
3. Copy the file here and update the hashes in `sources.json` for that file.
