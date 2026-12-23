---
name: modeling-conventions
description: >
  Shared conventions for print3d-modeler: how a model is made in Claude 3D Builds, what the plugin adds, the working
  folder layout, design-intent comments, print settings, and the p3d runtime commands. Refer to it when designing,
  implementing or reviewing a model for 3D printing, or when reading a 3D Builds design's files, print file or
  comments.
user-invocable: false
metadata:
  version: "1.0.0"
---

# Modeling conventions

Rules that let the main agent, the reviewers and the user work on the same model. Do not change anything written here.

## Claude 3D Builds makes the shape; the plugin adds printing

Every model is a **Claude 3D Builds** design: an artifact made from the 3D Builds type (type id
`8cb0ad20-41d2-4cbc-a6e0-5db7842d7614`). Its own instructions (the type's `SKILL.md`, read with your artifact tools:
`describe_type`, or `read_file` of `SKILL.md` on the design) are the rule book for everything about the design: the
Partdown language, the command that builds and checks it (`$cad` below), saving, the cursor, the page's tabs and
comments, and its scope rules. Follow them; this plugin does not repeat them.

| Who | What |
|---|---|
| 3D Builds | the shape (Partdown parts and assembly), showing it, the user's comments and hand edits, measuring, the way each part lies on the bed (`frame print_bed`), walls / infill / layer height / supports (`made by print(...)`), colors (`multicolor: true`), the exact checks (`--check 'min_wall >= …'`, `--overhangs`, `--gap`, `--fit`), Try it, stress tests, Build it |
| print3d-modeler | hearing and requirements (spec.md), the user's printers and fit tests, print knowledge, its own printability checks (`p3d.analyze`, with the plugin's stricter thresholds), three independent reviews, slicer settings 3D Builds cannot hold (print-settings.json), the Bambu Studio project and the print notes |

If no 3D Builds artifact type is available (no artifact tools, or the type cannot be read), stop and tell the user that
print3d-modeler needs Claude 3D Builds: open the conversation in the Claude app or claude.ai, where it is available.
There is no older way to make the shape.

### Positions and directions

Directions are not named in words. The user points at the model on the 3D Builds page (a click, a selection, a
comment), and you show places with the 3D Builds cursor. Write places as **part name + position in mm**:

- In Partdown and in the user's comments: the design's own axes (mm, Z up), as 3D Builds gives them. A comment brings
  its part, the point in that part's axes, and the direction the user was looking from (see "Comments" below).
- In parts.json and analysis.json: **piece coordinates**, the piece as it lies on the bed in 3D Builds (its
  `print_bed` face down), footprint centered on (0, 0), lowest point at Z = 0. A finding's `location` is in these.
  To show it, use the cursor with the part and its `bed` (3D Builds lays the part on a bed for print checks), or
  turn it into the part's own axes from its `print_bed` frame.

### Comments on the page

The user gives feedback by commenting on the 3D Builds page: they click the spot, write, and send it to Claude. A
comment reaches you with its text, the part (`anchor.label`), the file, the point in that part's axes, the user's
right-hand direction on screen and the direction pointing at them (their view). Read words like "right", "higher" or
"this side" in that view. Read the thread with your artifact comment tools; act only on threads the user sent to
Claude, and only tell the user about others.

## Working folder (one folder per model)

```
print3d/
├── printer.json             printer settings (shared by all models; one in a model folder takes priority;
│                            without either, the remembered printer saved by `p3d.printer --save` applies)
├── printers.json            the user's saved printers by profile id, with their fit tests (also kept in the plugin
│                            data folder; written by `p3d.printer --save` and `p3d.calibration --record`)
├── print-knowledge.md       print knowledge, only when Claude has no persistent memory (`knowledge` skill)
├── fit-test-<profile>/      the printer's fit test (`calibrate` skill; calibration.json holds the result)
└── <model-slug>/
    ├── spec.md              requirements (R1…), print environment, user feedback (F1…)  … written by the main agent
    ├── design.md            parts, dimensions, which face goes on the bed and why        … written by the main agent
    ├── build.json           the 3D Builds design: {"url", "slug", "project": "<work>/<slug>/project"} … main agent
    ├── print-settings.json  slicer settings 3D Builds cannot hold (optional, see below) … written by the main agent
    ├── history.md           changes per version (used by resume)                       … written by the main agent
    ├── print-notes.md       print notes                                                … written by the main agent (step 7)
    ├── design/              copy of the design's project/ files (*.part.txt, main.asm.txt, printer.txt) for the reviewers
    ├── parts.json           printed parts and pieces, settings, layout                 … generated by p3d.builds
    ├── analysis.json        automatic printability measurements                       … generated by p3d.builds / p3d.analyze
    ├── reviews/iter-N-{printability,requirements,print-settings}.json                 … review results saved by the main agent
    └── out/
        ├── builds/print.3mf                    the print file written by the 3D Builds command (`--3mf`; print-plate-N….3mf when the parts use different plastics)
        ├── builds/checks.txt                   what the 3D Builds checks said (min_wall, overhangs, gap, fit) … main agent
        ├── parts/<id>.stl                      per printed part (piece coordinates)
        ├── print/<group>.stl                   per piece, placed on the printer's plates
        ├── print/<group>.<filament>.stl        multi-color only: that piece's volume printed with one filament
        ├── parts.prev.json                     the previous parts.json (requirements-reviewer uses it to spot unintended changes)
        └── final/<model>.3mf, <model>_<group>.stl  final output (export)
```

The design itself lives in the 3D Builds artifact; `design/` is only a copy taken after each change, so the reviewers
read exactly what was printed. `parts.json` is generated, never edited by hand: change the design, write the print
file again and run `p3d.builds`.

## Parts, pieces and filaments

- A **part** is a Partdown part (`part "Base" { … }`), named in the user's language. Make the parts the user will want
  to point at and change separately; small holes and grooves are features of a part.
- A **piece** (print group) is what prints as one object: one part on its `print_bed` face, or several parts that
  3D Builds joins (`multicolor: true`, `piece: "lid"`, `in_place: true`). p3d.builds names each piece after its object
  in the print file (`groups`, `objects` in parts.json; ids are slugs of the name, `piece_1`… for names in other scripts).
- **Multi-color** only when the user wants more than one color: each color is a part with `multicolor: true` and its
  own `color` and `material`. The print file numbers the filaments; p3d.builds takes each filament's color and
  material from the part files (`--project`). With one color, every output stays as for a one-color model. Where
  colors overlap, the later part in the print file wins; 3D Builds lists a piece's parts largest first, so a small
  part set into a bigger one (an inlay) prints in its own color. Filaments are named by color and material, never by AMS slot;
  `p3d.export DIR --material slot2=PETG` decides a material at export.

## Print settings

| Setting | Where | Notes |
|---|---|---|
| walls, infill, layer height, supports on or off | the part's `made by print(walls: 3, infill: 25, layer: 0.16, supports: true)` in 3D Builds | 3D Builds writes them into its print file, and Try it and stress tests use them. `layer` must be the same for every printed part. 3D Builds turns supports on where its own check needs them; add `supports: true` where the plugin's stricter check (`p3d.analyze`) needs them too |
| top_layers, bottom_layers, infill_pattern, the kind of supports (`normal` / `tree`), supports_from_bed_only, brim, brim_width | `print-settings.json` in the model folder | `{"model": {...}, "pieces": {"<piece name or group id>": {...}}, "reason": "why, in the user's language"}`. Naming walls, infill or layer height there is refused |
| bed type | printer.json `bed_type` | `textured_pei` `smooth_pei` `cool` `engineering` `supertack`; Bambu Lab printers default to `textured_pei` |

Values: walls 1–20, top/bottom layers 0–30, infill 0–100 %, infill_pattern `grid` `gyroid` `cubic` `honeycomb`
`triangles` `lightning` `crosshatch` `zig-zag` `line` `concentric` `adaptivecubic` `tri-hexagon`, brim `auto` `none`
`outer` `ears`, brim_width 0–20 mm. How to choose them: "Print settings" in `printability-rules`. With a Bambu Lab
printer, `p3d.export` writes the whole-model settings as changes to the process preset, each piece's own settings on
its object, and the bed type into the project; other printers get the 3D Builds print file (one-color, one plate) or
a plain 3MF, and the rest in the print notes.

## Design-intent comments in the design

The Partdown files are also the design record. Their comments say **why** each choice was made, not what a line does,
so a later design (another stand, another box with a lid) can reuse them. 3D Builds already asks for `// why:` above a
line an edit might wrongly undo and `// rough:` above a guessed size; this plugin adds:

1. **Design notes at the top of the main file** (`main.asm.txt`, or the part file when there is one part), as `//`
   lines under three headings in the user's language: *Purpose* (what it is, how it is used, the object it holds or
   fits and that object's size), *Key decisions* (how it is split into parts and pieces, which face goes on the bed,
   the assumed printer, nozzle and material, each with its reason), *Reusable know-how* (values that worked, a shape
   that avoided supports, a review finding and its fix, an option the user turned down and why).
2. **Each `param` and dimension** gets its reason, its requirement ID and one basis tag, in a `// why:` line above it:
   - `[measured]` measured by the user or taken from a datasheet
   - `[user]` the user's preference or decision
   - `[rule]` a printability rule or a printer setting (`printability-rules`, printer.json)
   - `[calibrated]` measured on the user's printer by its fit test (`fit_mm` in `p3d.printer` output, `calibrate`
     skill); say which fit (for example "round slide 0.10")
   - `[derived]` computed from other values
   - `[assumed]` a guess not yet confirmed (say what would confirm it; 3D Builds' `// rough:` is fine for these)

   The tag tells a later reader whether the value carries over: a phone's thickness does not, a 0.3 mm fit clearance
   does, and a `[calibrated]` one does while the printer, nozzle and material stay the same.
3. **Shape choices**: before each feature whose reason is not obvious (chamfer, rib, teardrop hole, cut), one or two
   lines on why, and the alternative that was dropped.
4. **Print choices**: why this face is `print_bed`, and why each `made by print(...)` value. print-settings.json's
   `reason` carries the rest for the print notes.

Keep them current: when a value changes, rewrite its comment with the new reason and the old value, for example
`// why: 120 (was 100; raised in v3 because the tablet tipped forward) R2 [user]`. Write them in the user's language,
keeping identifiers, requirement IDs and tags in English. The files are visible to everyone who can open the design,
so put no personal details or conversation in them. See `skills/model/examples/` for the style.

## Language

- Talk to the user in the language they use. Part titles, comments in the design, `design.json`'s title and the
  user-facing files (spec.md, design.md, print-notes.md, print-settings.json `reason`) use that language too.
- Identifiers stay in English: Partdown names, file names, JSON keys, requirement IDs (R1…, F1…), severities, and the
  `## vN … step X` lines in history.md. Runtime output is in English; translate it when you relay it.

## p3d runtime (runtime directory)

`$cad` is the 3D Builds command as the type's instructions set it up; `<root>` is the design's work folder there.

| Command | Purpose |
|---|---|
| `$cad <root>/project --3mf DIR/out/builds/print.3mf` | the print file, exactly as the page's Build it gives it |
| `$cad <root>/project --only <part>.part.txt --check 'min_wall >= 0.8 mm'`, `--overhangs <side> --body <part>`, `--gap <part>:<other>`, `--fit <part>,<other> --way=+z [--grow G]` | 3D Builds' exact checks; save what they say to `out/builds/checks.txt` |
| `cd RT && PY -m p3d.builds DIR --project <root>/project [--title T]` | read the print file → parts.json, out/parts, out/print, analysis.json; prints a summary (`auto_check`, `critical_or_major`, `warnings`, `notes`) |
| `p3d.analyze DIR [--stdout]` | automatic printability checks again (watertight, body count, build volume, overhangs and bridges at the plugin's thresholds, bed contact and center of mass, other ways up, layout on the plates, filaments) |
| `p3d.print_settings DIR` | the slicer settings from 3D Builds and print-settings.json, what each piece ends up with, the analysis facts behind them, the bed type, and warnings |
| `p3d.export DIR [--material <filament>=<material> …]` | the final 3MF / STL and the facts for the print notes as JSON; every 3MF goes through `p3d.check3mf` (`format_check`) |
| `p3d.check3mf FILE…` | check a 3MF's package, meshes and Bambu Studio project files (exit 1 on errors) |
| `p3d.printer DIR` / `--presets` / `--find NAME` | the printer settings in use (and their `source`) / list presets / match a printer name to presets |
| `p3d.printer --save DIR --preset KEY` (or `--name N --volume XxYxZ`) `[--profile ID --nozzle --material --nozzle-mode --bed-type --folder-only]` | write DIR/printer.json, remember the user's printer and keep it in printers.json under its profile id (`printer` skill) |
| `p3d.printer --printers [DIR]` / `p3d.printer --save DIR --profile ID` | list the user's saved printers and their fit tests / switch DIR to a saved printer |
| `p3d.calibration --series` / `--partdown PROJECT_DIR [--lang en\|ja]` / `--pin TEST_DIR [--material --nozzle --profile]` / `--record TEST_DIR --round … --flat … [--measured …]` | the fit test's holes and sizes / write the test piece as a 3D Builds design / fix the printer, nozzle and material the test is printed with / record the user's results (`calibrate` skill) |

See `references/parts-schema.json` for the parts.json fields.
