---
name: knowledge
description: >
  Use when saving or recalling what the user has learned about 3D printing on their own printers: how prints came out,
  settings that worked or failed, material and bed quirks, fit results. Triggered by requests like "remember this for
  next time", "save this printing tip", "the lid came out too loose", "PETG strings on my printer", "what do you know
  about printing on my A1?", or "/print3d-modeler:knowledge".
argument-hint: "[what to remember, or a question]"
metadata:
  version: "1.0.0"
---

# Print knowledge

Requested: $ARGUMENTS

Talk to the user in their language. Print knowledge is what this user's printers, materials and habits have taught:
things a later model should get right the first time without asking again. It is kept in your persistent memory, or,
when you have none, in a local file.

## What counts

Save a fact that will change a later design or print, with the printer and material it applies to:

- How a print came out: "the snap-fit lid on the A1 mini in PLA was too loose at 0.2 mm", "a 12 mm bridge sagged".
- Settings that worked or failed: "PETG on the textured plate needs 5 mm brim on tall parts", "tree supports peel
  cleanly, normal ones scar the face".
- Material and bed quirks, the user's standing preferences for prints ("prefers no supports even if it costs a little
  strength", "prints in matte black most of the time").
- Fit test results (the `calibrate` skill saves them).

Do not save what belongs to one model only (its dimensions, its requirements: they live in its spec.md and its 3D Builds design),
what the plugin already enforces (the printability rules), or personal details unrelated to printing.

## Where it goes

1. **Your persistent memory** if you have one: a memory tool, memory files (such as Claude Code's auto memory or
   CLAUDE.md-style notes you are allowed to write), or project memory. Keep it in one place for the subject, for
   example a document or section named "3D printing knowledge", one line per fact.
2. **Otherwise the local file** `print3d/print-knowledge.md` in the user's working folder (the folder that holds the
   `print3d/` models; create it if needed) with the Write / Edit tools, in this shape:

   ```markdown
   # Print knowledge

   - 2026-12-11 · bambu-a1-mini · PLA · fit: round pins slide at 0.10 mm per side, flat tabs at 0.15 (fit test)
   - 2026-12-12 · bambu-a1-mini · PETG · adhesion: tall thin parts need a 5 mm brim on the textured plate
   - 2026-12-12 · all printers · preference: avoid supports on visible faces, even at a small strength cost
   ```

   One line per fact: date, printer profile id (`p3d.printer` reports `profile`; "all printers" if it does not depend on
   the printer), material (or "any"), a short topic word (fit, adhesion, supports, overhang, bridge, strength, surface,
   material, settings, preference), then the fact in the user's language. Tell the user the file's path the first time.

Write the line, then tell the user in one line what you saved and where. Saving needs no confirmation. When a new
fact contradicts an old one for the same printer and material, replace the old line (keep its date in the new one:
"was 0.2 until 2026-12-11").

## Recalling it

- When the user asks what you know, read both places (your memory and `print3d/print-knowledge.md` if it exists) and
  answer for the printer and material they mean.
- The `model` workflow reads them at the start of every model (step 1) and applies the lines for the printer and
  material in use; the facts that shape the design go into spec.md's print environment so the reviewers see them.

## When the user reports a print

When the user tells you how a printed model came out (too loose, too tight, warped, a face was rough):

1. Save what it teaches as above.
2. If it is about a fit and the printer has no fit test yet (`p3d.printer` shows `"calibration": null`), offer the
   `calibrate` skill's fit test once: it measures all fits at once instead of one model at a time.
3. If the user wants that model fixed, continue it with the `resume` skill.
