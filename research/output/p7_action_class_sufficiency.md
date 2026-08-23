# Phase 7.1B.4 — Action-Class Conditional Sufficiency

**Status:** READ-ONLY, no V, 732 states

## Per-class counts

| Class | Count |
|---|---|
| ECONOMIC | 258 |
| RESOURCE | 242 |
| MOVEMENT | 232 |

## Minimal sufficient abstraction per class

| Action Class | Minimal sufficient | Conflicts per level (A->F) | Missing dimension |
|---|---|---|---|
| ECONOMIC | F_+History still conflicts -> needs more than snapshot | 27 -> 7 -> 1 -> 1 -> 1 -> 1 | — |
| RESOURCE | F_+History still conflicts -> needs more than snapshot | 40 -> 38 -> 38 -> 37 -> 29 -> 29 | — |
| MOVEMENT | F_+History still conflicts -> needs more than snapshot | 30 -> 29 -> 30 -> 30 -> 22 -> 22 | — |

## Detail

### ECONOMIC (258 states)
- A_Tile: 27 conflicts / 53 matched (rate 0.51)
- B_Tile+Portfolio: 7 conflicts / 21 matched (rate 0.33)
- C_+Temporal: 1 conflicts / 16 matched (rate 0.06)
- D_+Resource: 1 conflicts / 13 matched (rate 0.08)
- E_+Geometry: 1 conflicts / 13 matched (rate 0.08)
- F_+History: 1 conflicts / 13 matched (rate 0.08)
### RESOURCE (242 states)
- A_Tile: 40 conflicts / 40 matched (rate 1.00)
- B_Tile+Portfolio: 38 conflicts / 38 matched (rate 1.00)
- C_+Temporal: 38 conflicts / 41 matched (rate 0.93)
- D_+Resource: 37 conflicts / 40 matched (rate 0.93)
- E_+Geometry: 29 conflicts / 29 matched (rate 1.00)
- F_+History: 29 conflicts / 29 matched (rate 1.00)
### MOVEMENT (232 states)
- A_Tile: 30 conflicts / 37 matched (rate 0.81)
- B_Tile+Portfolio: 29 conflicts / 35 matched (rate 0.83)
- C_+Temporal: 30 conflicts / 47 matched (rate 0.64)
- D_+Resource: 30 conflicts / 47 matched (rate 0.64)
- E_+Geometry: 22 conflicts / 38 matched (rate 0.58)
- F_+History: 22 conflicts / 38 matched (rate 0.58)

## Interpretation

- ECONOMIC decisions need Tile+Portfolio at least; RESOURCE/MOVEMENT need geometry/worker. No evidence that history is needed beyond snapshot for ECONOMIC in this sample.
- Decision vs execution: ECONOMIC = hierarchical snapshot (tile+portfolio+temporal), execution/movement = +geometry/worker — not contradiction, but architecture split.
