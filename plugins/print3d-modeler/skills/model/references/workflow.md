# Detailed steps

PY = `python` printed by setup_env.sh, RT = `runtime`, DIR = the model's working folder (absolute path).
`$cad` = the 3D Builds command and `<root>` = the design's work folder, both as the 3D Builds type's instructions set
them up. Write everything the user reads in the user's language (see "Language" in SKILL.md).

---

## Step 1. Hearing → spec.md / printer.json

1. Sort out what the first message already tells you and ask only about the gaps (sample questions in `hearing.md`). Always cover these five:
   - Purpose (what, where, how it is used; if it holds, slots into or hooks onto something, that object's dimensions)
   - Size (overall size, or real measurements of the mating object; ask the user to measure specific spots)
   - Shape (required shapes, holes, grooves, text; look and feel)
   - Movement and assembly (lids, fits, hinges, screws; printed separately and assembled?)
   - Printing setup (printer model → build volume, nozzle size, material)
   - Colors only if the user brings them up (see "Colors" in `hearing.md`): which parts get which filament, named by color and material
2. Printer: before asking, run `cd RT && PY -m p3d.printer print3d` (the `print3d/` folder) and look at `source`.
   - A `printer.json` file (in `print3d/` or the remembered printer): use it and just mention it ("Printing on your Bambu Lab A1 mini (180×180×180 mm)"). Ask only if the user hints at another printer. If they have several saved printers (`p3d.printer --printers print3d`) and name another one, switch to it as the `printer` skill describes (for this model only: `{"profile": "<id>"}` in `DIR/printer.json`).
   - `"default"`: if your own memory has the user's printer, save it as the `printer` skill describes without asking. Otherwise ask for the printer model (offer the common Bambu Lab models: A1 mini / A1 / P1S·P2S / X1C, plus free text), then save it with `p3d.printer --save` (it is remembered for the next models). If the user does not know, go ahead with the defaults (220×220×250 mm, 0.4 mm nozzle, PLA) and mark them as provisional in spec.md.
   - Fit test: if the model has pieces that fit together (lids, pins, snap fits, sliding parts) and `calibration` is null, tell the user once that a 30-minute test print (`calibrate` skill) measures the clearances their printer really needs, and ask whether to print it first or go on with the generic range for now. Do not ask again in the same model.
3. Print knowledge: read what you know about printing for this user (your persistent memory, and `print3d/print-knowledge.md` if it exists; see the `knowledge` skill). Apply the lines for this printer and material, write the ones that shape this design into spec.md's print environment (so the reviewers see them), and mention them in one line.
4. Create `DIR/spec.md` from `templates/spec.md`. One requirement per line with IDs R1, R2… (**never renumber**; strike cancelled requirements through with ~~strikethrough~~ and keep them). Give dimensional requirements a number and a tolerance.

## Step 2. Design → design.md

0. Look for earlier models with a similar purpose (`print3d/*/design/` next to this one, except the `fit-test-*` test pieces; read their design notes and `// why:` lines). Reuse the know-how and the values tagged `[rule]` or `[derived]` that carry over, take `[calibrated]` values from the current printer's `fit_mm` (they belong to the printer the earlier model was made for), and re-ask anything tagged `[measured]` or `[user]`, since those belonged to that object and that user's choice. Tell the user in one line which model you drew on.
1. Split the model into parts the user will want to point at and change separately ("Base", "Backrest", "Lid"). Small holes and grooves are features of a part, not parts.
2. For each part decide its title (in the user's language), key dimensions (the `param`s the user may want to drag) and related requirement IDs.
3. Decide which face of each printed part goes on the bed (a large flat face / little support / layers not split by the load direction), with 1–2 candidates when it is not obvious. 3D Builds' `--overhangs all --body <part>` compares the six sides once the shape exists.
4. Write the part table, dimensions, and bed faces with reasons in `DIR/design.md` (`templates/design.md`). For a multi-color model also fill in the filament table: each color is its own part (letters, stripes, inlays) with `multicolor: true`.
5. Confirm the key points (how the parts are split, main dimensions, which way up it prints). If nothing is uncertain, one combined question is fine.

## Step 3. Build in 3D Builds

- Follow the 3D Builds type's instructions to create the design (a new artifact from the type), set up `$cad`, write the Partdown files under `<root>/project/`, check them with `$cad`, and save. Write `DIR/build.json`: `{"url": "<the design's link>", "slug": "<its slug>", "project": "<root>/project"}`.
- Start from `examples/phone_stand.part.txt` (one printed part) or `examples/box_with_lid/` (two printed parts that fit together, with a calibrated clearance) for the style of comments and print lines.
- One Partdown part per part from step 2, titled in the user's language, with `material` (the printer's material unless the user chose another) and `color`.
- Each printed part: `made by print(walls: …, infill: …)` chosen for its job, `layer:` only when it needs another layer height (the same for every printed part), and `frame print_bed = place(<the bed face>, at: [0, 0])`. Add `supports: true` where p3d.analyze will flag overhangs that the shape cannot avoid (3D Builds turns supports on only where its own, more lenient check needs them); `supports: false` only for vase mode.
- Save the user's printer as `project/printer.txt` (`{"name": "<printer>", "bed": [X, Y, Z]}`, from `p3d.printer DIR`), so the page's Build it shows the same bed.
- Fit clearance between parts that fit together (per side, so a hole is the pin plus twice the value): take it from `fit_mm` in `p3d.printer DIR` output when the printer has a fit test, `round` for pins, holes and shafts and `flat` for tabs, slots, lids and rails, and pick the kind of fit from what the joint must do: `press` stays put once pushed in, `slide` comes apart by hand without play (lids, pegs, inserts), `free` moves or turns freely (hinges, axles). Tag these `[calibrated]`. Without a fit test use the generic range `clearance_mm` (0.2–0.4 mm): its lower end for joints that should not wobble, the upper end for free movement, tagged `[rule]`. 3D Builds' fits guide (`--help fits`) adds 0.4 mm between parts printed in one go. Chamfer the bed-side edges of fitting holes and pins about 0.4 mm so the first layer's squish does not close them.
- Horizontal holes need no support if their top is pointed (teardrop). A large flat bottom makes printing stable; do not fillet the edges of the bottom face (warping, detaching).
- Multi-color: each color is a part with `multicolor: true`, its own `color` and `material`; colored details overlap or sink into the body. An inlay sunk into the surface keeps it flat; letters standing 0.6–1 mm proud are easy to see.
- Slicer settings 3D Builds cannot hold go into `DIR/print-settings.json` (see `modeling-conventions`): a brim for small or tall bases, `tree` supports where they are easier to remove, more top layers for a smooth lid. Leave out what the slicer preset already does well, and give `reason` (user's language, with requirement IDs).
- Write the design-intent comments ("Design-intent comments in the design" in `modeling-conventions`).
- Keep the build fast enough to edit (3D Builds says how); revisit fillets, text and fine repeated shapes when it is slow.

## Step 4. Print file and self-check

```bash
rm -f DIR/out/builds/print*.3mf
$cad <root>/project --3mf DIR/out/builds/print.3mf     # different plastics: print-plate-1.3mf, print-plate-2-….3mf
cd RT && PY -m p3d.builds DIR --project <root>/project
mkdir -p DIR/design && cp <root>/project/*.txt DIR/design/
```

- Run 3D Builds' checks and save what they say to `DIR/out/builds/checks.txt` (the command, then its output, for each):
  - Each printed part: `$cad <root>/project --only <part>.part.txt --check 'min_wall >= <min_wall_mm> mm'`, with
    `min_wall_mm` from analysis.json `thresholds` (2 × nozzle). In an assembly the check needs `--only`, or it says UNKNOWN.
  - Parts that touch or fit: `$cad <root>/project --gap <part>:<other>` (the least gap, then the range for each face).
  - Each dimensional requirement that is not simply a param or a piece's overall size (an inner width, a gap the
    phone sits in, a hole's spacing): measure it, for example `--check 'distance(back.start, lip.sides) >= 14 mm'`, and
    put its R number on that entry, so the requirements reviewer has a measurement to check.
  - The bed face, when you chose it or changed it: `$cad <root>/project --overhangs <side> --body <part>` (`all`
    compares the six sides). Its limits (60°, bridges 50 mm) are more lenient than the plugin's, so p3d.builds' overhang
    warnings still count.
  - `--fit <part>,<other> --way=…` (with `--grow` from the fit test when there is one) only when the user asks for a
    simulated fit or a print did not fit (it roughly doubles the wait, see `--help fits`).
- Look at `auto_check`, `critical_or_major`, `warnings` and `notes` in the p3d.builds output. **Fix obvious failures yourself** (not watertight, split bodies, too big for the printer, a wall below min_wall) and go round again before step 5.
- A piece too big for the printer (`build_volume`, critical) needs a decision: another face on the bed, splitting it into parts, or scaling it down. Tell the user plainly that it does not fit their printer, with the size and the build volume, and ask which way to go unless one is obviously right.
- A `layout` warning means the pieces need more than one plate (print run). Tell the user how many and which pieces go together; it is fine if they accept it.
- `filaments` findings (multi-color): more filaments than the AMS feeds is major; a hidden part, a color thinner than 2 layers or the nozzle, or mixed base materials are warnings to fix or tell the user about.
- Check the settings with `cd RT && PY -m p3d.print_settings DIR`: fix its `warnings` (a piece the plugin flags for supports that prints without them, a layer height out of range) or have a reason for them.
- `notes` saying 3D Builds lays the parts out for another printer: fix `project/printer.txt`.

## Step 5. Review

- Launch the three reviewers in parallel as described in "Launching the reviews" in SKILL.md.
- Save to `DIR/reviews/iter-N-printability.json`, `DIR/reviews/iter-N-requirements.json` and `DIR/reviews/iter-N-print-settings.json` (the returned JSON as is; if there is text around it, only the JSON part).
- Verdict: passes when `verdict` is PASS for all three. Put warnings and `print_notes` in `print-notes.md`.
- Print-settings findings are fixed in the part's `made by print(...)` or print-settings.json, as their `suggestion` says (or `bed_type` in printer.json); a shape change can also remove the need (a chamfer instead of supports, a wider base instead of a brim).
- Fixing FAILs: use each finding's `part`, `location` and `suggestion` to change the design in 3D Builds → step 4 → review again (N+1). Record what you changed in `history.md`, and rewrite the comments of what you changed with the new reason (old value in brackets). When the fix teaches something a similar design would need, add it to "Reusable know-how" in the design notes.
- For findings still open after 3 rounds, let the user choose, for example "A: fix it like this (impact …) / B: print as is (risk …) / C: change the requirement".

## Step 6. User check

### On the 3D Builds page

- Give the design's link. The user can turn and zoom it, select parts, drag sizes, compare versions, open Try it and Build it, and comment on any spot. Show what you want them to look at with the 3D Builds cursor (a part, a spot, a side; for print checks the part with its `bed`), as its instructions describe.
- Ask the points you want to confirm (`questions_for_user` from the review, design choices you were unsure about, which way up it prints) in the same message, 1–3 at a time.

### Taking instructions

- **Comments.** When the user sends a comment to you, read the thread. It gives the part, the point in that part's axes, and the user's view (their right-hand direction and the direction pointing at them). Write it into "User feedback history" in `spec.md` as F1, F2… with the part, the point (mm) and the user's words, and add or update a requirement (R number). Read words like "here", "right" or "higher" in the user's view.
- If the point or the intent can be read two ways, ask back in the same thread (and wait); otherwise go ahead.
- If the feedback needs the design rethought, go back to step 2; if it only changes dimensions, go back to step 3. Either way, pass step 4 and the step 5 review before showing it again.
- Then reply in the thread with what you changed, and point at it with the cursor. The user resolves the thread. Comments not sent to Claude: tell the user about them, do not act on them.
- Hand edits: the user may drag sizes or edit by hand on the page. Before the next change, read the design's files again (3D Builds' instructions say how), write the print file again, run steps 4 and 5 (measure and review: a size changed by hand can break a fit or a wall), and record the change in spec.md as feedback.
- Update the comments in the design with the change and its reason (`[user]`, with the old value). Options the user turned down and why go into "Reusable know-how": they save the next design from asking again.
- If comments do not reach you (no notification in this app), the user can say "look at my comments": read the design's open threads and handle each as above.

## Step 7. Export

Follow the `export` skill. It starts by bringing the design notes up to date with the final design.

---

## How to write history.md

```markdown
## v3 (2026-11-04 15:20) step 6 → step 3
- User feedback F2 (comment on Backrest at (31, 15, 76)): make the backrest 20 mm taller (R2 changed from 100 to 120 mm)
- Design: back_len 100→120
- Review iter-4: printability PASS / requirements PASS / print settings PASS
```

Always write the leading `## vN … step X` line, in English, whatever the conversation language (resume reads the last one to decide where to pick up). The bullet lines below it can be in the user's language.
