---
name: help
description: >
  Use when the user asks how to use print3d-modeler: what it can do, which commands it has, how the workflow goes,
  or how to get started. Triggered by requests like "how do I use the 3D printing plugin", "what commands are there",
  "what can print3d-modeler do", "how do I start", or "/print3d-modeler:help". Answers only; it does not start modeling.
argument-hint: "[topic: a command name, 3D Builds, comments, workflow, printer, files]"
metadata:
  version: "1.0.0"
---

# Help

Topic (optional): $ARGUMENTS

Explain how to use print3d-modeler. This skill only answers questions: do not run `setup_env.sh`, write files or start a model.

## Language

These instructions are in English, but **answer in the user's language**: the language of the topic they typed or, if they typed none, of the conversation so far. If there is nothing to go on (the first message is only `/print3d-modeler:help`), answer in the response language configured for Claude if you know it, otherwise in English. Keep command names (`/print3d-modeler:model`), skill names and file names as they are; translate everything else, including the example requests below.

## What to answer

**No topic** → a short overview that fits on one screen, in this order:

1. **What it is** (1–2 sentences): designs a model for an FDM 3D printer through conversation in Claude 3D Builds, where you see it, try sizes and comment on it, checks it with automatic measurements and three independent reviews, and hands back print-ready 3MF / STL with the slicer settings it needs.
2. **Getting started**: just describe what to make ("I want to 3D print a phone stand", or `/print3d-modeler:model phone stand`). Mentioning the printer model and the size of the object it holds or fits saves questions. It needs Claude 3D Builds (in the Claude app and on claude.ai). The first run spends a few minutes installing Python packages for the print checks (Python 3.10+ and access to PyPI are needed once).
3. **Commands**: the table below.
4. **How a model is made**: the steps below, in one line each.
5. **Your models** (only if the check below finds anything).
6. **One next step**, matching the state: no models yet → "describe what you want to make"; an unfinished model → "say 'continue' or run `/print3d-modeler:resume <name>`".

**A topic** → answer only that topic, in more depth, and end with one next step. For details, read the matching file instead of relying on memory:

| Topic | Read |
|---|---|
| A command name (`model`, `resume`, `view`, `review`, `export`, `printer`, `calibrate`, `knowledge`) | `${CLAUDE_PLUGIN_ROOT}/skills/<name>/SKILL.md` |
| 3D Builds, how to point at parts and give changes (comments on the page) | `${CLAUDE_PLUGIN_ROOT}/skills/view/SKILL.md` (step 3) and "Comments on the page" in `${CLAUDE_PLUGIN_ROOT}/skills/modeling-conventions/SKILL.md` |
| The workflow, reviews, the 3-round fix limit | `${CLAUDE_PLUGIN_ROOT}/skills/model/SKILL.md` |
| Printer, build volume, nozzle, material, presets, several printers | `${CLAUDE_PLUGIN_ROOT}/skills/printer/SKILL.md` |
| Fit test, clearances, parts too loose or too tight | `${CLAUDE_PLUGIN_ROOT}/skills/calibrate/SKILL.md` |
| Saving or recalling printing tips and results | `${CLAUDE_PLUGIN_ROOT}/skills/knowledge/SKILL.md` |
| Positions, part names, what 3D Builds does and what the plugin adds, the working folder and its files | `${CLAUDE_PLUGIN_ROOT}/skills/modeling-conventions/SKILL.md` |
| What counts as printable, thresholds | `${CLAUDE_PLUGIN_ROOT}/skills/printability-rules/SKILL.md` |
| Multi-color printing (AMS), filament colors and materials | "Filaments" in `${CLAUDE_PLUGIN_ROOT}/skills/modeling-conventions/SKILL.md`, and `${CLAUDE_PLUGIN_ROOT}/skills/export/SKILL.md` |

If the topic is not about this plugin, say so in one line and answer the question normally.

Explain it for the user, not for Claude: leave out PY/RT, environment variables, JSON keys and internal steps unless they ask. Rephrase technical terms the first time (for example: "overhang (a part whose underside hangs in the air and needs support underneath)").

## Commands

| Command | Say it in words, for example | What it does |
|---|---|---|
| `/print3d-modeler:model [what to make]` | "I want to 3D print a phone stand" | Starts a new model and runs the whole flow, from questions to export |
| `/print3d-modeler:resume [model name]` | "Continue the model from earlier" | Picks up an unfinished model where it stopped |
| `/print3d-modeler:view [model name]` | "Show it in 3D" | Opens the model in 3D Builds again and points at what to look at |
| `/print3d-modeler:review [model name]` | "Check whether it can be printed" | Reruns only the three independent reviews |
| `/print3d-modeler:export [model name]` | "Give me the files to print" | Writes 3MF / STL laid out on your printer's bed with the slicer settings, plus print notes |
| `/print3d-modeler:printer [printer or X×Y×Z]` | "My printer is an A1 mini" | Sets and remembers your printers (build volume, nozzle size, material; several printers are fine); presets for the main Bambu Lab models and others |
| `/print3d-modeler:calibrate [printer or results]` | "Parts I print fit too loosely" | Makes a 30-minute fit test print, then turns your results into the clearances that printer really needs for parts that fit together |
| `/print3d-modeler:knowledge [tip or question]` | "Remember that PETG needs a brim on my A1" | Saves what you learn about printing (to Claude's memory, or a local file when there is none) and uses it in later models |
| `/print3d-modeler:help [topic]` | "How do I use this?" | This help |

Commands are optional: asking in plain words works the same. Without a model name, `view`, `review` and `export` use the most recently updated model.

## How a model is made

1. **Questions**: purpose, size, shape, how parts fit or move, and your printer. Answers become numbered requirements (R1, R2…).
2. **Design**: the model is split into named parts ("Base", "Backrest") with dimensions and the face each part prints on; you confirm the key points.
3. **Build**: Claude makes the model in Claude 3D Builds, with the print settings in it, and fixes obvious problems found by automatic measurements (wall thickness, overhangs, bed contact, build volume…).
4. **Review**: three independent reviewers check "will it print?", "does it meet the requirements?" and "do the print settings (supports, brim, walls, infill…) suit it?"; Claude fixes what they find, up to 3 rounds, before showing you.
5. **Your check**: open the design in 3D Builds. Turn it, drag sizes, and to ask for a change click the spot and leave a comment for Claude ("make this 10 mm taller"), or select a part and write in chat. Claude answers in the comment's thread. Steps 2–5 repeat until you are happy.
6. **Export**: 3MF / STL already laid out on your printer's bed, and print notes (supports, brim, settings). Build it on the 3D Builds page shows the same parts on the bed. The 3MF opens directly in Bambu Studio, PrusaSlicer, OrcaSlicer or Cura; with a Bambu Lab printer it already carries the settings and the bed type, and every 3MF is format-checked before it is handed over.

Good to know (mention when relevant, not all at once):

- No need to describe places in words: a comment on the page tells Claude the part, the spot and which way you are looking.
- Everything is saved in `print3d/<model name>/` in the folder you work in, so you can stop at any time and continue later.
- FDM printers only. Defaults: 220×220×250 mm build volume, 0.4 mm nozzle, PLA. Set your own with `printer`; it is remembered (several printers too), and pieces are laid out to fit your printer's bed (with a warning when they need more than one plate or do not fit at all).
- Parts that fit together use a generic 0.2–0.4 mm clearance until you print the fit test (`calibrate`); after that they use what your printer really needs, per printer, nozzle and material.

## Your models (light check)

Before answering the overview, look for existing work with Glob only (no Python, no setup): `print3d/*/spec.md` and `print3d/printer.json` under the folder the user picked (or the current working folder).

- For each model found (newest first, at most 4): the folder name and the title in `spec.md`, and how far it got. Read only the last `## vN … step X` line of `history.md` (the step it ends on) and whether `out/final/` exists. Say "finished" if `out/final/` exists, otherwise name the step in words. `history.md` uses the `model` skill's numbering, which differs from the six steps above: 1 questions, 2 design, 3 building it in 3D Builds, 4 print file and self-check, 5 review, 6 your check and comments, 7 export. Do not show the step number itself.
- Printer: the `preset` or `name` and build volume in `printer.json`, or, without that file, the printer you remember for the user (a remembered printer saved by `p3d.printer --save` may also apply) or "not set (defaults are used)".
- If nothing is found, skip this section without comment.
