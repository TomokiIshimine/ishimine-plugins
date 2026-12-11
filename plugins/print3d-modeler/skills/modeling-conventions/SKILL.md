---
name: modeling-conventions
description: >
  Shared conventions for print3d-modeler: coordinate system, direction vocabulary, part naming, working folder layout,
  and how to use model.py and the p3d runtime. Refer to it when designing, implementing or reviewing a model for 3D printing,
  and when interpreting part labels or directions such as "up", "front" or "right".
user-invocable: false
metadata:
  version: "0.1.0"
---

# Modeling conventions

Rules that let the main agent, the reviewers, the viewer and the user speak the same language. Do not change anything written here.

## Coordinate system and directions (fixed)

| Direction | Axis | Meaning |
|---|---|---|
| up / down | +Z / −Z | Z=0 is the bed. Up points away from the bed |
| front / back | −Y / +Y | The front is the side the user sees when using it |
| right / left | +X / −X | Left and right as seen from the front |

- Millimeters, right-handed.
- Build the model **as it is used (design pose)**. When the user says "extend it up", "up" always means +Z in the design pose, whatever language they say it in.
- Keep the print orientation separately, as angles (degrees) that rotate the design pose about X, then Y, then Z (`set_print_orientation`). It is applied only to the final STL/3MF.
- After that rotation, `build()` lays the pieces out on the printer's bed (`p3d.layout`): it may turn a piece further about Z (`bed_turn_deg`, which changes nothing about supports or bed contact) and moves it to its spot on plate 1, 2…. The result is the `matrix` of each group in parts.json; the design pose is never changed.
- Write `direction` in findings and reviews as `"up (+Z)"` or `"+Z"`. Translate the word when you show it to the user.

## Parts

- A part = a unit the user points at. One part = one solid.
- `id`: lowercase slug (`base`, `handle_left`). Used in code, reviews and file names. Always English.
- `label`: the name shown to the user, in the user's language ("Base", "Left handle"). The viewer also adds short numbers P1, P2… in display order.
- Name shapeless locations such as holes, grooves and cutouts with `add_feature` (location labels).
- `key_dims`: the main dimensions the user cares about (e.g. `{"height": 100, "tilt": "20° backward"}`). Shown in the viewer and the reviews; write the names in the user's language.
- `requirements`: requirement IDs (R numbers in spec.md) the part must satisfy.
- Parts in the same `print_group` are fused into one piece for printing. Use separate groups for pieces printed separately and assembled.
- One `print_group` = one object. The viewer's part list nests object > part; name objects with `set_object_label(group, label)` (defaults to the group name).

## Filaments (multi-color)

Only when the user wants more than one color. A model without filaments (or with one) prints exactly as before.

- Define each filament by **color and material**, never by AMS slot: `m.add_filament("body", color="#F2F2F2", material="PLA", label="Body (white)")`. The slicer maps them to whatever is loaded in the AMS when the job is sent (Bambu Studio matches type and nearest color), so the user's AMS contents do not matter.
- `material` may be left out (None) when the user has not decided: checks and the 3MF then assume the printer's material (PLA unless printer.json says otherwise), and the user decides later in the slicer or at export (`p3d.export DIR --material body=PETG`). Materials: PLA, PLA Matte, PLA Silk, PETG, ABS, ASA, TPU.
- Give each part its filament with `add_part(..., filament="body")`; a part without one uses the first filament. Filament 1, 2… in the slicer follow the order of `add_filament` (counting only filaments some part uses).
- A model is **multi-color** when its parts use two or more filaments. Parts of one `print_group` stay one printed piece; in the 3MF the piece becomes one object with one part per filament.
- Where parts of different filaments overlap, **the part added later wins**: its filament prints the shared volume. So add the body first and the colored details (letters, stripes, inlays) after it, overlapping or sunk into it.
- Part colors (`color`) stay as they are for telling parts apart; the viewer has a "part colors / filament colors" switch for multi-color models.

## Language

- Talk to the user in the language they use. The title, labels, descriptions, `key_dims` names and object labels in model.py, and the user-facing files (spec.md, design.md, print-notes.md), use that language too.
- `LabeledModel(..., lang=...)` sets the viewer UI language: `"ja"` (Japanese) or `"en"` (English; also use it for other languages). If omitted, it is Japanese when the labels contain Japanese and English otherwise.
- Identifiers stay in English: ids, file names, JSON keys, requirement IDs, and the `## vN … step X` lines in history.md.

## Design-intent comments in model.py

model.py is also the design record. Its comments say **why** each choice was made, not what the code does, so the file
can be read later, on its own, as a reference when designing something similar (another stand, another box with a lid).
Write them in the user's language, like spec.md. Keep identifiers, requirement IDs and the basis tags below in English
so notes can be searched across models.

1. **Module docstring: design notes.** Under the title, three short sections (translate the headings):
   - *Purpose*: what it is, where and how it is used, the object it holds or fits and that object's size.
   - *Key decisions*: how it is split into parts and pieces, the print orientation, the assumed printer, nozzle and
     material, each with its reason.
   - *Reusable know-how*: what someone designing a similar thing should copy or watch out for: values that worked, a
     shape that avoided supports, a review finding and how it was fixed, an option the user turned down and why.
2. **Parameters.** Each dimension constant gets the reason for its value: what it comes from (the mating size plus a
   clearance, a printability threshold, strength, looks), its requirement ID, and one basis tag:
   - `[measured]` measured by the user or taken from a datasheet
   - `[user]` the user's preference or decision
   - `[rule]` a printability rule or a printer setting (`printability-rules`, printer.json)
   - `[calibrated]` measured on the user's printer by its fit test (`fit_mm` in `p3d.printer` output, `calibrate`
     skill); say which fit (for example "round slide 0.10")
   - `[derived]` computed from other values
   - `[assumed]` a guess not yet confirmed (say what would confirm it)

   The tag tells a later reader whether the value carries over to a new design: a phone's thickness does not, a 0.3 mm
   fit clearance does, and a `[calibrated]` clearance does while the printer, nozzle and material stay the same (on
   another printer, take that printer's `fit_mm` instead).
3. **Shape choices.** Before each part and each operation whose reason is not obvious (chamfer, rib, teardrop hole,
   cut, overlap), one or two lines on why it is shaped that way, and the alternative that was dropped if one was weighed.
4. **Print orientation and print settings.** Why this face goes down and why each `set_print_settings` value (the
   `reason=` text is for the print notes; the comment can say more).

Keep them current. When a value changes, rewrite its comment with the new reason and the old value, for example
`# 120 (was 100; raised in v3 because the tablet tipped forward) R2 [user]`; the full log stays in history.md. A comment
that no longer matches the code misleads the next design, which is worse than no comment.

Do not restate the code ("make a box"), paste the conversation, or write personal details the design does not need,
because the file may be shared. Do not point to spec.md or design.md for a reason: model.py may be copied on its own.
See `skills/model/examples/phone_stand_model.py` for the style.

## Working folder (one folder per model)

```
print3d/
├── printer.json             printer settings (shared by all models; one in a model folder takes priority;
│                            without either, the remembered printer saved by `p3d.printer --save` applies)
├── printers.json            the user's saved printers by profile id, with their fit tests (also kept in the plugin
│                            data folder; written by `p3d.printer --save` and `p3d.calibration --record`)
├── print-knowledge.md       print knowledge, only when Claude has no persistent memory (`knowledge` skill)
├── fit-test-<profile>/      the printer's fit test piece (`calibrate` skill; calibration.json holds the result)
└── <model-slug>/
    ├── spec.md              requirements (R1…), print environment, user feedback history  … written by the main agent
    ├── design.md            part breakdown, dimensions, reasons for the print orientation … written by the main agent
    ├── model.py             model code with comments on why it is designed that way … written by the main agent
    ├── history.md           changes per version (used by resume)                    … written by the main agent
    ├── print-notes.md       print notes                                             … written by the main agent (step 7)
    ├── parts.json           part definitions (id/label/anchor/key_dims/size/print orientation/lang) … generated by model.py
    ├── analysis.json        automatic printability measurements                    … generated by model.py
    ├── viewer.html          3D viewer for checking (opens offline)                 … generated by model.py / p3d.viewer
    ├── reviews/iter-N-{printability,requirements,print-settings}.json              … review results saved by the main agent
    └── out/
        ├── model.glb, model.stl, model.step   design pose (GLB has one node per part, Z-up, extras.label)
        ├── parts/<id>.stl                      per part (design pose)
        ├── print/<group>.stl                   print pose (fused per group, laid out on the printer's plates)
        ├── print/<group>.<filament>.stl        multi-color only: that piece's volume printed with one filament
        ├── parts.prev.json                     previous part definitions (requirements-reviewer uses it to spot unintended changes)
        └── final/<model>.3mf, <model>_<group>.stl  final output (export; Bambu Lab printers: one Bambu Studio project with every plate; others: <model>_plate<N>.3mf when it needs several plates)
                                                    multi-color pieces also get <model>_<group>_<filament>.stl
```

`parts.json` is generated from model.py, so never edit it by hand. To change part names or dimensions, fix model.py and run it again.

## p3d runtime (runtime directory)

| Command (`cd RT && PY -m …`) | Purpose |
|---|---|
| `PYTHONPATH=RT PY model.py` (run in DIR) | Build the model → writes parts.json / out / analysis.json / viewer.html at once |
| `p3d.analyze DIR [--stdout]` | Automatic printability checks (watertight, body count, build volume, wall thickness, overhangs, bridges, bed contact and center of mass, clearance, alternative orientations, layout on the plates, and filaments for multi-color models) |
| `p3d.measure DIR [--part id / --section z=30 / --distance a b / --ray x,y,z dx,dy,dz]` | Measure dimensions |
| `p3d.viewer DIR [--lang en\|ja]` | Rebuild only the viewer (does not rebuild the model) |
| `p3d.export DIR [--material <filament>=<material> …]` | Write the final STL/3MF and print facts for the print notes as JSON (`--material` decides or changes a filament's material without rebuilding). Every 3MF it writes goes through `p3d.check3mf` (`format_check`) |
| `p3d.print_settings DIR` | Show the slicer settings from `set_print_settings`, what each piece ends up with, the analysis facts behind them, the bed type, and warnings |
| `p3d.check3mf FILE…` | Check a 3MF's package, meshes and Bambu Studio project files (exit 1 on errors) |
| `p3d.printer DIR` / `p3d.printer --presets` / `p3d.printer --find NAME` | Show the printer settings in use (and their `source`) / list presets / match a printer name to presets |
| `p3d.printer --save DIR --preset KEY` (or `--name N --volume XxYxZ`) `[--profile ID --nozzle --material --nozzle-mode --bed-type --folder-only]` | Write DIR/printer.json, remember the user's printer and keep it in printers.json under its profile id (see the `printer` skill) |
| `p3d.printer --printers [DIR]` / `p3d.printer --save DIR --profile ID` | List the user's saved printers and their fit tests / switch DIR to a saved printer |
| `p3d.calibration --series` / `--pin TEST_DIR [--material --nozzle --profile]` / `--record TEST_DIR --round … --flat … [--measured …]` | The fit test's holes and sizes / fix the printer, nozzle and material the test is printed with / record the user's results with that printer (see the `calibrate` skill) |

model.py imports `p3d` from `PYTHONPATH`. A model.py made before version 0.5.3 has an extra `sys.path.insert(…)` line just above its imports: delete that line, then run it as above.

## LabeledModel API

```python
m = LabeledModel("pen-stand", title="Pen stand", lang="en")
m.add_part(id, label, shape, color=None, description="", key_dims=None,
           requirements=None, anchor=None, print_group="main", filament=None)
m.add_filament(id, color="#RRGGBB", material=None, label=None)   # multi-color only (see "Filaments")
m.add_feature(id, label, (x, y, z), description="", requirements=None)
m.add_cut(shape, parts=None)            # subtract from every part (or only the listed parts)
m.set_print_orientation(rotation_deg=(rx, ry, rz), bed_face="…", group=None)
m.set_object_label(group, label)        # display name of an object (print_group)
m.set_print_settings(group=None, reason="…", walls=3, infill=25, supports="tree", …)   # slicer settings (see below)
m.print_note = "…"
result = m.build(__file__)              # returns a summary JSON
```

`shape` can be a build123d Part/Solid/Compound, a manifold3d.Manifold or a trimesh.Trimesh (prefer build123d).
If `anchor` is omitted, the label stands on the upper surface of the part (part labels are off by default in the viewer; set it if the position is hard to read when turned on).

### Print settings

`set_print_settings` names the slicer settings the model needs, in plain words; anything not named stays as the
slicer's preset has it. Without `group` they apply to the whole model, with `group="<print_group>"` to that piece only
(its values win). `reason` (user's language) goes into the print notes. How to choose them: "Print settings" in
`printability-rules`.

| Setting | Values | Bambu Studio key |
|---|---|---|
| `layer_height` | mm, whole model only (25–75 % of the nozzle) | `layer_height` |
| `walls` | 1–20 | `wall_loops` |
| `top_layers` / `bottom_layers` | 0–30 | `top_shell_layers` / `bottom_shell_layers` |
| `infill` | percent 0–100 | `sparse_infill_density` |
| `infill_pattern` | `grid` `gyroid` `cubic` `honeycomb` `triangles` `lightning` `crosshatch` `zig-zag` `line` `concentric` `adaptivecubic` `tri-hexagon` | `sparse_infill_pattern` |
| `supports` | `none` `normal` `tree` | `enable_support` + `support_type` |
| `supports_from_bed_only` | True / False | `support_on_build_plate_only` |
| `brim` | `auto` `none` `outer` `ears` | `brim_type` |
| `brim_width` | mm 0–20 | `brim_width` |

The bed type is a printer setting: `bed_type` in printer.json (`textured_pei`, `smooth_pei`, `cool`, `engineering`,
`supertack`; Bambu Lab printers default to `textured_pei`). With a Bambu Lab printer, `p3d.export` writes the
whole-model settings as changes to the selected process preset, each piece's own settings on its object, and the bed
type into the project; other printers get them in the print notes only.

See `references/build123d-cheatsheet.md` for build123d essentials and `references/parts-schema.json` for the parts.json fields.
