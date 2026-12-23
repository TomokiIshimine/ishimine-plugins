---
name: calibrate
description: >
  Use when measuring how accurately the user's 3D printer prints fits and sizes, so later models use the printer's
  real fit clearances: making the fit test print, or recording its results. Triggered by requests like "measure my
  printer's tolerances", "parts I print fit too loosely", "make a clearance test print", "calibrate my printer for fits",
  "I printed the fit test, here are the results", or "/print3d-modeler:calibrate".
argument-hint: "[printer, or the fit test results]"
metadata:
  version: "1.0.0"
---

# Fit test (printer calibration)

Requested: $ARGUMENTS

Talk to the user in their language. Models with parts that fit together use a clearance per side between them. Without
a test the plugin uses a generic 0.2–0.4 mm range, which is often looser than a well-tuned printer needs. This skill
prints a small test piece once per printer (and per nozzle and base material), turns the user's report into fit
clearances, and keeps them with that printer so every later model uses them (`fit_mm` and `clearance_mm` in
`p3d.printer` output).

The test piece: a 118 × 34 × 6 mm plate with eight round holes in front and eight square holes behind, numbered 1–8
between the rows, plus one round and one square peg 8 mm across standing on a flange. Hole N is wider than the peg by
0.00 / 0.05 / 0.10 / 0.15 / 0.20 / 0.25 / 0.30 / 0.40 mm per side (`p3d.calibration --series`). About 30 minutes and
10 g of filament.

## A. Make the test print

1. Python environment: run `bash "${CLAUDE_PLUGIN_ROOT}/runtime/setup_env.sh"` and use `python` (PY) and `runtime` (RT)
   from the JSON on the last line (if the variable is not expanded, use
   `find / -name setup_env.sh -path "*print3d-modeler*" 2>/dev/null | head -1`).
2. Which printer: `cd RT && PY -m p3d.printer print3d` (the `print3d/` folder under the user's working folder) and
   `cd RT && PY -m p3d.printer --printers print3d` (the user's saved printers and their fit tests).
   - `"source": "default"` (no printer saved): set the printer first as the `printer` skill describes, then come back.
   - Several saved printers and the user did not say which: ask with AskUserQuestion (one option per saved printer).
   - The printer must be the one, with the nozzle and material, the user will print real models with. A test is kept
     per nozzle and base material (PLA, PETG…); if they plan another material, save it first (`p3d.printer --save print3d
     --profile <id> --material PETG`).
3. Test folder: `print3d/fit-test-<profile>/` (DIR; profile id from step 2). If the printer to test is not the one
   `print3d/printer.json` uses, first write `DIR/printer.json` with the Write tool: `{"profile": "<profile>"}`. Then pin
   the printer, nozzle and material the test is printed with, so the results are filed under them even if the user
   switches printers or materials before reporting back:
   ```bash
   cd RT && PY -m p3d.calibration --pin DIR      # writes DIR/printer.json with the full settings; check name/material
   ```
4. Make it in Claude 3D Builds (the type's instructions say how to create a design and set up `$cad`). Write the test
   piece into the new design's project folder, check it, save it, and write `DIR/build.json` as for a model:
   ```bash
   cd RT && PY -m p3d.calibration --partdown <root>/project --lang <en|ja>   # part names in the user's language
   ```
   If the new design came with a starter `main.part.txt`, delete it (the test's main file is `main.asm.txt`). Also
   save the printer as `<root>/project/printer.txt` (`{"name": …, "bed": […]}` from step 2). Change nothing in
   the parts: the sizes come from `p3d.calibration` so the recorded results match the piece.
5. Write the print file and export (no review round is needed: this piece is fixed and checked by the plugin's tests):
   ```bash
   rm -f DIR/out/builds/print*.3mf
   $cad <root>/project --3mf DIR/out/builds/print.3mf
   cd RT && PY -m p3d.builds DIR --project <root>/project      # auto_check must be PASS
   cd RT && PY -m p3d.export DIR                              # out/final/fit-test-….3mf (and STLs)
   ```
   If `auto_check` is not PASS or `format_check.ok` is false, report it as a plugin problem instead of changing the piece.
6. Give the user the link to the 3D Builds design and to the 3MF (in Cowork `computer://<absolute path>`; the page's
   Build it gives 3D Builds' own file too), and these instructions, in their words:
   - Print it with their usual material and slicer preset. No scaling, and do not change flow or XY compensation
     settings now (the test measures the printer as it normally prints). Do not sand or file anything.
   - Let it cool, remove any brim, and clean the hole edges only of loose strings.
   - Hold the plate numbers up. Push the **round peg, top end first** (the end away from its flange) into each round hole
     from the numbered face, and the **square peg** into each square hole the same way. Do not force it past the point
     where it would damage the piece.
   - For each hole, which of four: **does not go in** / **goes in only with force** / **goes in by hand with no play** /
     **goes in and wobbles**. Holes get looser with the number, so it is enough to tell where each change happens
     ("round: 1 does not go in, 2 needs force, 3–4 snug, 5 on wobbles").
   - Optional, with calipers: plate length (X, about 118), depth (Y, about 34), thickness (about 6), and each peg across
     (about 8) at mid-height. They show the printer's size accuracy.
7. Record "fit test made for <printer>" in your memory or the knowledge file (see the `knowledge` skill) so that a
   later conversation recognizes the results when the user comes back with them.

## B. Record the results

The user may come back days later ("the fit test came out like this"). Find the test folder (`print3d/fit-test-*/`
with a `printer.json`; if there are several, ask which printer it was printed on). Its `printer.json` holds the
printer, nozzle and material pinned when it was made; if the user says they printed it with another material or
nozzle, pin again with it before recording: `cd RT && PY -m p3d.calibration --pin DIR --material PETG` (or
`--nozzle 0.6`; `--profile <id>` if it was another saved printer). Pinning again takes the printer's latest saved
settings plus these changes. If the folder is gone (restoring from
your memory), create it, set the printer as it was, and run `--pin` before step 2.

1. Turn the report into one word per hole, holes 1–8 in order, for each shape: `none` (does not go in), `tight` (only
   with force), `snug` (by hand, no play), `loose` (wobbles). If the report leaves holes out, fill them from the
   changes they described (a hole between two of the same kind is that kind); ask only if a shape is missing entirely.
2. Record:
   ```bash
   cd RT && PY -m p3d.calibration --record DIR --round none,tight,snug,snug,loose,loose,loose,loose \
       --flat none,none,tight,snug,snug,loose,loose,loose [--measured plate_x=117.9,plate_y=34.0,plate_z=6.02,peg_round=7.96,peg_flat=7.97]
   ```
   This saves the test with the printer (`printers.json` in `print3d/` and in the plugin data folder, and
   `DIR/calibration.json`) and prints the result. From now on `p3d.printer` reports for this printer, nozzle and
   material: `fit_mm` = press / slide / free clearance per side for round and flat fits, and `clearance_mm` = the range
   the automatic checks use.
3. Tell the user in a few lines, in plain words: for round fits (pins, holes) and for flat fits (tabs, slots, lids),
   the clearance per side for a press fit (stays put), a sliding fit (comes apart by hand, no play) and a free fit
   (moves or turns freely), and how that compares with the generic 0.2–0.4 mm. Relay `warnings` (an uneven result, a
   series that did not reach the limit, a size more than 0.5 % off) with what to do; a size error is usually fixed in the
   slicer's calibration, not in models.
4. Save one line in your persistent memory if you have one (as the `printer` skill does), with the raw results so the
   test can be recorded again if the plugin data folder and `print3d/` are lost (rerun step 2 with these words and
   `--date`), for example: "3D printer bambu-a1-mini fit test 2026-12-11, PLA 0.4 mm: round
   none,tight,snug,snug,loose,loose,loose,loose / flat none,none,tight,snug,snug,loose,loose,loose → round slide 0.10,
   flat slide 0.15 mm per side". Also save the outcome as print knowledge (see the `knowledge` skill).
5. If a model with fitting parts is in progress, offer to update its clearances: change those params in its 3D Builds
   design with the `[calibrated]` tag, and go through the print file, self-check and review again (the `model` workflow
   from step 3).

## Notes

- A new test for the same printer, nozzle and material replaces the old one (the latest wins; older ones stay in the
  file). Changing to another material or nozzle falls back to the generic range until that combination is tested;
  `p3d.printer` lists the tests for other combinations under `calibration_other`.
- An explicit `clearance_mm` in a printer.json still wins over the test's range for the automatic checks.
- The test measures upright fits (hole axis vertical while printing), which most fits are. Sideways holes print less
  round (a teardrop or flattened top), so treat the values as a starting point for them.
