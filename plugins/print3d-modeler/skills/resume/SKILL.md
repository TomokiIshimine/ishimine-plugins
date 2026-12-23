---
name: resume
description: >
  Use when resuming work on an unfinished 3D printing model from the step where it stopped.
  Triggered by requests like "continue the model from earlier", "I want to fix the phone stand I made before",
  or "/print3d-modeler:resume".
argument-hint: "[model name]"
metadata:
  version: "1.0.0"
---

# Resume work

Target: $ARGUMENTS

Talk to the user in their language. If the conversation language differs from the one in spec.md, follow the user (see "Language" in the `model` skill).

1. Find the working folder. Glob for `print3d/*/spec.md` under the folder the user picked (or the output folder if none).
   - If there is an argument, narrow down by model name (folder name) or the title in spec.md.
   - If several candidates remain, let the user choose from up to 4, newest first, with AskUserQuestion.
   - If none is found, suggest creating a new one (the `model` skill).
2. Python environment: run `bash "${CLAUDE_PLUGIN_ROOT}/runtime/setup_env.sh"` and use `python` (PY) and `runtime` (RT) from the JSON on the last line (if the variable is not expanded, use `find / -name setup_env.sh -path "*print3d-modeler*" 2>/dev/null | head -1`).
3. Read the state: print knowledge for this user (your persistent memory, and `print3d/print-knowledge.md` if it exists; see the `knowledge` skill), `spec.md`, `design.md`, `history.md` (the last `## vN … step X` line), `build.json`, the latest round in `reviews/`, and whether `out/final/` exists.
   - If `build.json` exists, open the 3D Builds design (its link) and read its files as the type's instructions describe: the user may have edited it by hand since. The notes at the top of the main file and the `// why:` lines hold the reasons behind the current dimensions, so keep them when you change it.
   - Read the design's open comment threads too. Each one sent to Claude that has no reply from you yet is feedback still to handle (step 6 of the `model` skill).
4. Decide where to resume.
   | State | Resume at |
   |---|---|
   | Only spec.md | Step 2 (design) |
   | Up to design.md, no build.json | Step 3 (build in 3D Builds) |
   | The design exists but `out/builds/print.3mf`, parts.json or `design/` is missing, or the design changed since `design/` was copied | Step 4 (print file and self-check) |
   | No review for the latest version, or FAILs remain | Step 5 (review; continue the round numbering; the 3-round limit is not reset per version) |
   | Comments sent to Claude are still open | Step 6 (handle them) |
   | Reviews PASS, waiting for the user check | Step 6 (give the link again and ask what is left) |
   | out/final exists | Done. Ask whether to make more changes or export again. If the user reports how the print came out, save what it teaches as print knowledge (the `knowledge` skill) before changing the design |

   Export updates only the design's comments, just before it writes `out/final/`. So when `out/final/` is newer than the last design change, treat parts.json as current.
5. Tell the user in 2–3 lines how far it got and what comes next, then continue with the matching step of the `model` skill (`${CLAUDE_PLUGIN_ROOT}/skills/model/SKILL.md` and `references/workflow.md`).
6. Models made with print3d-modeler before 1.0 have a `model.py` (build123d) and no 3D Builds design. This version cannot run them. Offer to rebuild the model in 3D Builds from `spec.md`, `design.md` and the comments in `model.py` (its dimensions and reasons carry over); the requirement and feedback IDs stay.
