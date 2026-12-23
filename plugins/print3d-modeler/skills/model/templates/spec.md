# Requirements: <model name> (<model-slug>)

<!-- Write this file in the user's language (translate the headings too). Keep requirement IDs (R1, R2…) as they are. -->

- Created: YYYY-MM-DD / Last updated: YYYY-MM-DD
- Purpose: <what it is, where and how it is used>

## Print environment
- Printer: <model name> (build volume X×Y×Z mm) <say so if provisional>
- Nozzle: 0.4 mm / Material: PLA
- Colors: one color / multi-color (<filaments: color and material, "not decided" allowed>)
- Process: FDM
- Fit clearance per side: <fit test of YYYY-MM-DD: round slide 0.10 / flat slide 0.15 mm, or "generic 0.2–0.4 mm (no fit test)"; only if pieces fit together>
- Print knowledge applied: <lines from print knowledge for this printer and material that shape this design, or none>

## Requirements
<!-- One per line. Never renumber IDs. Strike cancelled requirements through with ~~strikethrough~~ and give the reason. -->
<!-- Type: dimension / shape / function / look / printing -->

| ID | Type | Requirement | How to verify |
|---|---|---|---|
| R1 | dimension | Overall size about 80 W × 90 D × 100 H mm (±5 mm) | Size in parts.json / 3D Builds measure |
| R2 | function | Holds a 12 mm thick phone (with case) upright | Gap between backrest and front lip ≥ 14 mm |
| R3 | printing | Prints without supports | Overhang area in analysis |

## User feedback history
<!-- Record each comment on the 3D Builds page or chat instruction: the user's own words + the part and point (mm, in that part's axes) it came with + the requirement it changed -->
| ID | Version | Feedback (user's words) | Part / point (mm) | Requirement updated |
|---|---|---|---|---|
