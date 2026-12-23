# print3d-modeler

English | [日本語](README.ja.md)

Tell Claude what you want to make with your 3D printer, and it designs the model with you through conversation.
**No Blender or other modeling software needed**, and nothing new to learn: you just describe what you want.
Claude asks about size and shape and builds the model in **Claude 3D Builds**, where you turn it, try sizes and comment on the very spot you want changed. Three independent reviewers check that it will print, that it is what you asked for, and that the slicer settings suit it.
When you are happy with it, you get **3MF / STL files laid out on your printer's bed with the settings they need**. Open them in your slicer and print them on a printer such as the Bambu Lab A1 mini.

Built for Cowork in the Claude app (desktop and phone). It also works in Claude Code. It needs Claude 3D Builds, and does not support the chat screen on claude.ai (see [Where it works](#where-it-works)).

## What it does

- **Asks before it builds.** Claude asks multiple-choice questions about purpose, size, shape, how parts fit together and your printer, and writes the answers down as numbered requirements (R1, R2…).
- **Builds it in Claude 3D Builds.** The model is made of named parts such as "Base", "Backrest" or "Lid", with the main sizes as sliders you can drag. 3D Builds shows it, measures it exactly and lays the printed parts out on your printer's bed.
- **Takes your changes where you point.** Click the spot on the model and leave a comment for Claude ("make this 5 mm taller", "round this edge"): the comment tells Claude the part, the point and which way you are looking, so you never have to describe places in words. Claude makes the change and answers in the comment's thread.
- **Checks printability with real measurements.** Watertightness, wall thickness, overhangs, bridges, bed contact, build volume and the fit between parts are checked after every change, by 3D Builds on the exact shape and by the plugin with stricter limits for FDM printing.
- **Gets a second opinion.** Three read-only subagents review the model in parallel: one checks whether it will print, one whether it meets your requirements, and one whether the print settings (supports, brim, walls, infill, layer height) suit it. Claude fixes what they find, up to 3 rounds, before showing you anything.
- **Writes down why.** The design's comments explain why each part, dimension and print setting was chosen and where each value came from, so you (or Claude) can reuse the reasoning when designing something similar later. Claude also looks at your earlier models for know-how that carries over.
- **Exports print-ready files.** 3MF / STL laid out on your printer's bed, plus print notes with the settings and whether supports are needed. With a Bambu Lab printer the 3MF is a Bambu Studio project with every setting and the build plate already in it. See [Print settings](#print-settings).
- **Learns how your printer really fits parts.** Print a small fit test once, tell Claude which holes the pegs go into, and parts that fit together (lids, pins, slots) use the clearance your printer really needs instead of a generic 0.2–0.4 mm. Kept per printer, so several printers are fine. See [Fit test](#fit-test).
- **Remembers what you learn about printing.** Tell Claude how a print came out or a setting that worked, and it is saved (in Claude's memory, or a local file when there is none) and used in later models.
- **Prints in several colors when you want it.** Say which parts get which color (for example "white body, black letters") and the 3MF opens with the colors already assigned. One-color models work exactly as before. See [Multi-color printing](#multi-color-printing).

## Install

You can install it from the screens of the Claude desktop app (official help: [Use plugins in Claude](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)).

1. In the left sidebar, open **Customize** and go to the **Plugins** tab.
   In Cowork, open the **Cowork** tab first, then open **Customize**.
2. Choose **Add**, then **Add marketplace**.
3. Choose **Add from a repository** and enter `TomokiIshimine/ishimine-plugins`.
4. Pick print3d-modeler from the marketplace's list and add it.

To install it in Claude Code, run these two lines:

```
/plugin marketplace add TomokiIshimine/ishimine-plugins
/plugin install print3d-modeler@ishimine-plugins
```

Then just ask in your own words. See [Examples](#examples) for ideas.

## Where it works

| App | Supported | Notes |
|---|---|---|
| Cowork (Claude desktop app, Claude app on your phone) | Yes | The main target. Runs in an environment in Claude's cloud. Besides the desktop app, you can use it from Cowork in the Claude app on your phone (modeling from your phone works too) |
| Claude Code | Yes | The desktop app's Code tab (recommended). The terminal and IDE extensions work too |
| Chat on claude.ai (the chat screen on web, desktop, mobile) | No | The chat screen does not load plugin subagents, so the review step cannot run |

Wherever you use it, Claude must be able to make **Claude 3D Builds** designs there (artifacts). If it cannot, Claude tells you and stops: version 1.0 has no viewer or modeling library of its own.

## Examples

Start a conversation with a request like one of these. Claude asks follow-up questions before it builds anything.

- "I want to 3D print a phone stand that holds my phone in landscape at a comfortable angle for watching videos."
- "Make a headphone stand for my desk. It should print without supports on a Bambu Lab A1 mini."
- "Design a set of three nesting boxes with lids for small parts, the largest about 100 mm wide."
- "Make a small box with a lid for SD cards. The lid should come off by hand but not rattle."
- After the first version: click the backrest on the page and comment "20 mm taller", or select the cable hole and say "move this to the left".

## How a model is made

| Step | What happens | What you do |
|---|---|---|
| 1. Hearing | Claude asks about purpose, size, shape, fit and your printer | Pick from the options, or answer in your own words |
| 2. Design | The model is split into named parts, and dimensions and the face each part prints on are decided | Confirm the key points |
| 3. Build | Claude makes the design in 3D Builds with its print settings, writes the print file and fixes obvious failures using the automatic measurements | Nothing |
| 4. Review | Three independent reviewers check printability, requirements and print settings (up to 3 rounds of fixes) | Nothing |
| 5. Your check | Claude gives you the link to the design in 3D Builds | Look around, drag sizes, and comment on the spots you want changed |
| 6. Export | 3MF / STL laid out on your printer's bed and print notes are written | Slice and print |

Steps 2 to 5 repeat until you say it is good. Everything is saved to a working folder, so you can stop at any point and continue later with `resume`.

## Checking and changing the model in 3D Builds

Claude gives you the link to the design in Claude 3D Builds. There you can:

- **Look at any detail.** Turn and zoom the model, select a part to see it on its own, and compare versions.
- **Try sizes.** The main dimensions are sliders (the backrest's angle, the box's height); drag one and the model updates. Claude reads the design again before its next change, so your edits stay.
- **Point at what to change.** Click the spot and leave a comment for Claude, or select a part and write in chat. The comment carries the part, the point and the direction you are looking from, so "make this 5 mm taller" or "move this to the right" is enough. Claude writes each comment into the requirements as feedback (F1, F2…), asks back in the same thread if it can be read two ways, and answers there once the change is made and reviewed. You resolve the thread when you are happy.
- **See how it prints.** Build it shows the printed parts on your printer's bed, with their settings and the print file. Claude can point at a part or a spot with the 3D Builds cursor when it wants you to look at something, such as where supports will go.

## Skills

| Example request | Skill | What it does |
|---|---|---|
| "I want to 3D print a phone stand" / `/print3d-modeler:model phone stand` | model | Entry point for a new model. Runs everything from hearing to export |
| "Continue the model from earlier" / `/print3d-modeler:resume` | resume | Resumes an unfinished model from the step where it stopped |
| "Show it in 3D" / `/print3d-modeler:view` | view | Opens the model in 3D Builds again and points at what to look at |
| "Review it again" / `/print3d-modeler:review` | review | Reruns only the printability, requirements and print-settings reviews |
| "Export the STL" / `/print3d-modeler:export` | export | Writes 3MF / STL laid out on your printer's bed plus print notes |
| "My printer is an A1 mini" / `/print3d-modeler:printer` | printer | Sets and remembers your printers (build volume, nozzle size, material; several printers are fine) |
| "Parts I print fit too loosely" / `/print3d-modeler:calibrate` | calibrate | Makes the fit test print and records its results for that printer |
| "Remember that PETG needs a brim on my A1" / `/print3d-modeler:knowledge` | knowledge | Saves and recalls what you learn about printing on your printers |
| "How do I use this?" / `/print3d-modeler:help` | help | Explains the commands, the workflow and how to get started, and lists your models in progress |

## Printer settings

- FDM printers only.
- Default thresholds assume a 0.4 mm nozzle: walls at least 0.8 mm, overhangs up to 45°, bridges up to 10 mm, fit clearance 0.2–0.4 mm. These are stricter than 3D Builds' own (60°, 50 mm bridges), so the plugin flags slopes that 3D Builds would let pass.
- The build volume defaults to 220×220×250 mm. Presets cover the main Bambu Lab printers (A1 mini, A1, P1P, P1S, P2S, X1 Carbon, X1E, X2D, H2S, H2D, H2D Pro, H2C, H3C; volumes from Bambu Lab's spec pages) and other popular printers (Prusa MK4 / CORE One / MINI+, Creality Ender-3 V3 / K1, and others). Any value can be overridden.
- Tell Claude your printer once: it is saved in `print3d/printer.json` and remembered for your next models (in the plugin's data folder, and in Claude's memory where the app has one). The 3D Builds design gets it too, so Build it shows the same bed.
- Several printers: each printer you tell Claude about is kept (in `printers.json`, with its fit test) and the last one is used. Say "print this one on the X1C" to switch, for all models or just one.
- Pieces are laid out on your printer's bed for printing: each keeps the face 3D Builds puts down and is turned about Z at any angle (5° steps), and their real outlines are packed (the whole piece seen from above, not just the face on the bed, so parts that overhang never run into each other), so L shapes nest into each other and small pieces fill the gaps, onto as few plates as possible. The pieces are gathered in the middle of the bed, big ones in the center, and keep 15 mm away from the edges (where the bed runs cooler and a brim has no room); only when that would take an extra plate does the margin shrink to 10, 5 or 0 mm. On the Bambu Lab X1 and P1 series, the front-left corner the printer keeps free is never used. If they need more than one plate, Claude tells you; with a Bambu Lab printer the 3MF is a Bambu Studio project that holds every plate (open it in Bambu Studio or OrcaSlicer and each piece is on its plate, with your printer selected), and with other printers you get one 3MF per plate; if a piece does not fit your printer at all, Claude warns you and suggests splitting or scaling it.

## Fit test

Printed parts come out a little bigger or smaller than drawn, so parts that fit together need a gap (clearance). The generic 0.2–0.4 mm per side is safe but often loose on a well-tuned printer. The fit test measures your printer instead.

- **The test piece.** Made in 3D Builds like any model: a 118 × 34 × 6 mm plate with eight round and eight square holes, numbered 1–8, each wider than the peg by 0.00 to 0.40 mm per side, plus a round and a square peg 8 mm across. About 30 minutes and 10 g of filament. Print it with your usual material and settings.
- **Your report.** For each row, say where the peg stops going in, needs force, goes in by hand without play, and starts to wobble ("round: 1 no, 2 force, 3–4 snug, 5 on loose"). Caliper measurements of the plate and pegs are optional and show the printer's size accuracy.
- **What changes.** Claude works out the press fit (stays put), sliding fit (comes apart by hand) and free fit (moves freely) for round and flat fits, saves them with that printer, nozzle and material, and uses them in every later model; the clearance check follows them too. The design's comments mark these values `[calibrated]`.
- **Per printer.** Each printer keeps its own results; another nozzle or material falls back to the generic range until it is tested.

## Print settings

Claude chooses the slicer settings the model needs from your requirements and the measurements, and an independent reviewer checks them. Anything not chosen stays as your slicer's preset has it.

- **What is set.** Walls, infill, layer height and supports are set on each part in 3D Builds, so the design, its stress tests and the print file agree. The plugin adds what 3D Builds cannot hold: brim, top and bottom layers, infill pattern, tree or normal supports, supports from the bed only. For the whole model, or for one piece only (for example tree supports and 4 walls on the hook, nothing on the base).
- **Already in the 3MF on Bambu Lab printers.** Opening it selects the usual process preset marked as modified, with these values; pieces with their own settings show them on the object. The build plate is set too: the textured PEI plate unless you tell Claude you use another one (without it, Bambu Studio would open the project on the cool plate).
- **Other printers.** You get 3D Builds' own print file (walls, infill, layer height and supports in it, which PrusaSlicer and OrcaSlicer read); the rest is in the print notes for you to set.
- **Checked file format.** Every 3MF is checked before it is handed over: package structure, meshes, and for Bambu Studio projects the presets, plates, filaments and every setting value, so a broken file is caught instead of opening wrong. CI runs the same check on sample models.

## Multi-color printing

For printers with an AMS (or another multi-material unit). Only when you ask for colors: one-color models are made and exported exactly as before.

- **Colors by color and material, not AMS slot.** You say "white PLA for the body, black for the letters"; nothing depends on what is loaded in your AMS today. When you send the job, Bambu Studio maps each filament to a loaded one by type and color, and you can change the mapping on that screen.
- **Material can wait.** Leave it undecided and choose it in the slicer, or tell Claude at export ("make the black PETG") and only the 3MF is written again.
- **Opens with the colors assigned.** Each color is its own part in 3D Builds, and each printed piece is one object made of one part per color. With a Bambu Lab printer the 3MF is a Bambu Studio project with the filaments' colors and presets set; with other printers the 3MF carries the colors as 3MF base materials, and an STL per color is written too.
- **Checked like the rest.** More colors than the AMS holds (4 on the A1 / A1 mini AMS lite), a color hidden inside another part, letters too thin or too shallow to show their color, and mixed materials in one piece are flagged; the print notes list each filament with its weight and a rough count of filament changes.
- Where two colored parts overlap, the one added later wins, so letters or inlays sunk into a body print in their own color.

## Working folder

Claude creates `print3d/<model-name>/` under the folder you choose and keeps everything there:

```
print3d/
├── printer.json         printer settings shared by all models (your remembered printer applies if it is missing)
├── printers.json        your printers and their fit test results
├── print-knowledge.md   printing tips and results, only when Claude has no memory to keep them in
├── fit-test-<printer>/  the fit test piece for a printer
└── phone-stand/
    ├── spec.md          requirements (R1, R2…) and your feedback (F1, F2…)
    ├── design.md        parts, dimensions, the face each part prints on
    ├── build.json       the link to the design in 3D Builds
    ├── design/          a copy of the design's files, with comments on why it is designed that way
    ├── print-settings.json  slicer settings 3D Builds cannot hold (brim, top layers…)
    ├── reviews/         results of each review round
    ├── history.md       progress log, used by resume
    ├── print-notes.md   print settings and support advice
    └── out/             builds/ (3D Builds' print file and checks), final/ (3MF / STL to print)
```

## Language

The plugin itself (skills, agents, templates, runtime messages) is written in English, but Claude talks to you in the language you write in.
Part names, the comments in the design, Claude's replies to your comments, the print notes and other files you read are written in that language too.

## Requirements

- Just the Claude app (Cowork or Claude Code), where Claude can make Claude 3D Builds designs. Python is already installed in the environments in Claude's cloud, so **you do not need to set up Python on your computer** (if you run Claude Code on your own computer, see the note below).

Also:

- If you run Claude Code on your own computer (the terminal, IDE extensions, or the desktop app's Code tab with a local environment), it uses Python 3.10 or later on that computer. If none is found you see "Python 3.10 or later was not found"; only then do you need to install it (see [Troubleshooting](#troubleshooting)).
- On first run only, it installs trimesh, manifold3d and others from PyPI into a virtual environment (in the plugin's data folder that Claude Code provides, or `~/.print3d-modeler/venv`). This takes a few minutes and needs network access to PyPI.

## Layout

```
print3d-modeler/
├── .claude-plugin/plugin.json
├── skills/            model, resume, view, review, export, printer, calibrate, knowledge, help (user-facing)
│                      printability-rules, modeling-conventions (internal rules and conventions)
│                      model/examples/ (3D Builds examples: a phone stand, a box with a lid)
├── agents/            printability-reviewer, requirements-reviewer, print-settings-reviewer (read-only reviewers)
└── runtime/           setup_env.sh, requirements.txt, p3d/ (Python library: print checks, layout, slicer projects)
```

## Privacy and network

print3d-modeler has no server, account, API key or telemetry. It does not collect or send any data about you or your conversations. The full policy is in [PRIVACY.md](PRIVACY.md).

- **What it downloads.** On first run, and again only when `runtime/requirements.txt` changes, `runtime/setup_env.sh` runs `pip` to download trimesh, manifold3d and their dependencies from PyPI (pypi.org and files.pythonhosted.org). Nothing else is fetched from the network.
- **What it runs.** `setup_env.sh` (creates the virtual environment and installs the packages), the plugin's own Python modules (`python -m p3d.…`), and the Claude 3D Builds command that 3D Builds itself provides. All of them run in the environment where Claude runs commands: in Cowork, an environment in Claude's cloud; in Claude Code on your own computer, that computer.
- **Where it writes.** Your models go in `print3d/` under the folder you choose. The Python environment goes in the same environment, in the plugin's data folder that Claude Code provides, or `~/.print3d-modeler/` when there is none. Nothing is written anywhere else.
- **The 3D Builds design.** The design (its shape, part names and comments) is an artifact in your Claude account, private to you unless you share it, like any other artifact. The plugin itself sends it nowhere.

## Troubleshooting

| Problem | What to do |
|---|---|
| "Python 3.10 or later was not found" (when using Claude Code on your own computer) | Install Python 3.10 or later on that computer (python.org, Homebrew, or your package manager) and start a new session. This does not normally happen in Cowork or in a cloud environment |
| The first run fails while installing packages | Check that pypi.org is reachable (a proxy or firewall may block it), then ask Claude to run the setup again. If it keeps failing, delete the virtual environment (below) and retry |
| Packages are broken after an update | Delete the `venv` folder in the plugin's data folder (or `~/.print3d-modeler/venv`). It is recreated on the next run |
| Claude says 3D Builds is not available | Use print3d-modeler in an app where Claude can make artifacts and 3D Builds designs. Version 1.0 has no viewer of its own |
| A model made with an older version (it has a `model.py`) | Ask Claude to continue it: it offers to rebuild it in 3D Builds from the saved requirements and the comments in `model.py` |
| The model does not fit your printer | Tell Claude your printer model or build volume (`/print3d-modeler:printer`), then ask it to check the model again |
| Parts that fit together come out too loose or too tight | Print the fit test (`/print3d-modeler:calibrate`) and report the results; later models use your printer's clearances |
| You want to continue an earlier model | Ask "continue the model from earlier" or run `/print3d-modeler:resume` |

## Support

- Questions, bug reports and feature requests: [GitHub Issues](https://github.com/TomokiIshimine/ishimine-plugins/issues).
- Security problems: report them privately with **Report a vulnerability** on the repository's [Security tab](https://github.com/TomokiIshimine/ishimine-plugins/security), not in a public issue.

## License

MIT License (see [LICENSE](LICENSE)).
