---
name: view
description: >
  Use when showing a 3D printing model that is in progress or finished again: opening its Claude 3D Builds design and
  pointing at what to look at. Triggered by requests like "show me the model again", "I want to check it in 3D",
  "show the model", "where was that warning?", or "/print3d-modeler:view".
argument-hint: "[model name]"
metadata:
  version: "1.0.0"
---

# Show the model

Target: $ARGUMENTS (defaults to the most recently updated model)

The model lives in Claude 3D Builds; this plugin has no viewer of its own.

1. Find the working folder `print3d/<model name>/` (same as step 1 of the `resume` skill) and read `build.json`. If it
   has none, the model was made before version 1.0: see step 6 of the `resume` skill.
2. Give the link to the 3D Builds design. Where it helps, point with the 3D Builds cursor (its instructions say how): a
   part, a spot, a side, or a part with its `bed` for how it prints. For review findings use the part and the spot in
   `reviews/` or `analysis.json` (positions there are piece coordinates: as the piece lies on the bed).
3. Add short notes in the user's language:
   - Turn, zoom and select parts on the page; drag a size to try it; compare versions.
   - To ask for a change, click the spot and leave a comment for Claude, or select a part and write in chat. The
     comment carries the part, the spot and the direction they are looking from, so "make this 5 mm taller" is enough.
   - Build it shows the printed parts on their printer's bed, with the settings and the print file.
