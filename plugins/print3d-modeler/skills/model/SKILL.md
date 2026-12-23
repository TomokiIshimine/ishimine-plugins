---
name: model
description: >
  Use when designing and creating a new model to print on an FDM 3D printer, working through it with the user.
  Triggered by requests like "I want to 3D print a ...", "make a phone stand model", "make an STL for 3D printing",
  "design a part I can print", or "/print3d-modeler:model". Runs the whole flow: hearing → design → modeling in
  Claude 3D Builds → three independent reviews → user check and comments on the 3D Builds page → print-ready 3MF/STL
  export with the slicer settings it needs.
argument-hint: "[what to make]"
metadata:
  version: "1.0.0"
---

# Create a model for 3D printing (entry point)

Turn the user's "I want to make something like this" into files they can print as is on an FDM 3D printer.
The shape is made, shown and changed in **Claude 3D Builds**. You (the main agent) do the conversation, the design,
the 3D Builds work and the export yourself. Only the reviews go to three independent subagents.

What to make (argument): $ARGUMENTS

## Read first

- The `modeling-conventions` skill: what 3D Builds does and what this plugin adds, positions and comments, the folder
  layout, print settings, design-intent comments, the commands.
- The 3D Builds type's own instructions (its `SKILL.md`, through your artifact tools; type id in `modeling-conventions`).
  They govern the design itself: Partdown, the `$cad` command, saving, the cursor, the page. Read them before the
  first design and follow them.
- Detailed steps for each stage: `${CLAUDE_PLUGIN_ROOT}/skills/model/references/workflow.md`
- Sample hearing questions: `${CLAUDE_PLUGIN_ROOT}/skills/model/references/hearing.md`

If you have no artifact tools or cannot read the 3D Builds type, stop and tell the user that this plugin needs
Claude 3D Builds (available in the Claude app and on claude.ai).

## Language

These instructions are in English, but **talk to the user in the language they write in** (if they switch, switch
with them). Use that language for everything the user sees: your messages and questions, part titles and comments in
the design, `spec.md`, `design.md`, `print-notes.md`, print-settings.json `reason`, and your replies in comment threads.
Keep identifiers in English (file names, JSON keys, requirement IDs R1…/F1…, the `## vN … step X` lines in
`history.md`). Runtime output is in English; translate it when you relay it.

## Setup (once, in parallel with the hearing)

1. Prepare the Python environment. The first run spends a few minutes installing dependencies, so run Bash in the
   background and start the hearing without waiting.

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/runtime/setup_env.sh"
   ```

   If `${CLAUDE_PLUGIN_ROOT}` is not expanded, find it with `find / -name setup_env.sh -path "*print3d-modeler*" 2>/dev/null | head -1`.
   Use `python` (PY below) and `runtime` (RT below) from the JSON on the last line in every later command.
2. Choose the working folder. Create `print3d/<model-name>/` directly under the folder the user picked (connected),
   or under the output folder if there is none. The model name is a lowercase slug (for example `phone-stand`).

## Steps and when they are done

| Step | What to do | Done when |
|---|---|---|
| 1. Hearing | Ask about purpose, size, shape, movement/assembly, and printing setup | `spec.md` (requirements R1, R2…) and `print3d/printer.json` exist |
| 2. Design | Decide the parts, dimensions and which face goes on the bed; confirm the key points | `design.md` and a confirmed part list |
| 3. Build in 3D Builds | Make the 3D Builds design: Partdown parts with `made by print(...)`, `print_bed`, materials, colors, the user's printer in `printer.txt`, design-intent comments | The design is saved and opens; `build.json` points at it |
| 4. Print file and self-check | Write the print file (`$cad … --3mf`), run 3D Builds' checks and `p3d.builds`, fix obvious failures | `out/builds/print.3mf`, `out/builds/checks.txt`, `parts.json`, `analysis.json`, `design/` |
| 5. Review | Launch the three reviewers in parallel → fix FAILs and review again (up to 3 rounds) | `reviews/iter-N-*.json` |
| 6. User check | The user looks at the design on the 3D Builds page and comments on it | Feedback added to `spec.md` (→ back to step 2 or 3) / the user says OK |
| 7. Export | Bambu Studio project (or 3MF) and STL with the slicer settings, and the print notes | `out/final/*.3mf` `*.stl` `print-notes.md` |

At the end of each step, record 1–3 lines in `history.md` (`resume` uses it to decide where to pick up).

## Rules

- **Do not do the review yourself.** Never go to the user check (step 6) or the final export (step 7) without passing step 5.
- Do not give the reviewers a summary of the conversation. Pass only absolute paths (model folder, PY, RT) and the
  round number. Keep every piece of evidence in `spec.md` and the files.
- Ask the user 1–3 topics at a time, with options (AskUserQuestion where you have it). Rephrase technical terms (for
  example: "overhang (a part whose underside hangs in the air and needs support material underneath)").
- When printability and the user's wishes conflict (for example, the wall they want is too thin), do not decide
  alone. Lay out alternatives and let the user choose.
- **Instructions come from the page.** The user comments on the spot they mean and sends it to you, or selects a part
  and writes in chat. Take the part, the point and their view from the comment (see "Comments on the page" in
  `modeling-conventions`), add it to `spec.md` as feedback, and make the change. Ask back in the same thread when it
  can be read two ways. Do not ask the user to describe places or directions in words.
- Multi-color printing only when the user wants it: do not ask about colors otherwise, so one-color models go exactly
  as before. Name filaments by color and material (never AMS slots); the material may stay undecided until export.
- Slicer settings: choose them yourself from the requirements and the measurements, following "Print settings" in
  `printability-rules`, and give the reason. Walls, infill, layer height and supports go into the part's
  `made by print(...)` in 3D Builds; brim, top/bottom layers, infill pattern and the kind of supports into
  `print-settings.json`. Do not quiz the user on slicer settings; ask only when a choice changes what they get (support
  marks on a visible face, a slower finer print). The bed type is in `printer.json` (`bed_type`).
- **The design records why.** Write design-intent comments in the Partdown files as you build, following
  "Design-intent comments in the design" in `modeling-conventions`, and rewrite them whenever a review fix or the
  user's feedback changes the design.
- After every change to the design: write the print file again, run `p3d.builds`, copy the project files to
  `design/`, and only then review or export, so the files the reviewers read are the ones that print.

## Launching the reviews (step 5)

Launch all three with the Agent tool **in parallel, in the same message**.

- `print3d-modeler:printability-reviewer` … can it be printed?
- `print3d-modeler:requirements-reviewer` … does it meet the requirements?
- `print3d-modeler:print-settings-reviewer` … do the slicer settings (supports, brim, walls, infill, layer height, bed type) suit it, and do they reach the slicer?

The prompt contains only this (example):

```
model_dir: /abs/path/print3d/phone-stand
python: /abs/path/venv/bin/python
runtime: /abs/path/print3d-modeler/runtime
iteration: 1
```

Save the returned JSON as is to `reviews/iter-<N>-printability.json`, `reviews/iter-<N>-requirements.json` and
`reviews/iter-<N>-print-settings.json`. If all three PASS, go to step 6. If anything FAILs, fix it, write the print
file again, run `p3d.builds` and review again (N+1). Anything still open after 3 rounds: summarize the finding, cause
and options, and ask the user to decide. Ask the `questions_for_user` from `requirements-reviewer` (requirements it
could not judge) in step 6.

## User check (step 6)

1. Give the link to the 3D Builds design and say in 2–3 lines how to give feedback: click the spot and leave a comment
   for Claude, or select a part and write in chat; drag a size to try it; Build it shows the parts on their printer's
   bed. Show the findings worth seeing (a support area, a thin spot) with the 3D Builds cursor rather than in words.
2. Ask the points to confirm (`questions_for_user`, choices you were unsure about) in the same message.
3. Each comment or answer goes into `spec.md` as feedback (F1, F2…) with its part and point; then back to step 2 or 3.
   When the change is made and reviewed, reply in the comment's thread with what changed, and point at it with the
   cursor. If the user says OK, go to step 7.

## Export (step 7)

Follow the `export` skill (`cd RT && PY -m p3d.export <model_dir>` → write `print-notes.md` → share links to the 3MF/STL
and print notes).
