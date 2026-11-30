# Maintained-edition correction log

The historical submission is retained unchanged. The current package replaces its interactive monolith with a separately tested implementation. These are corrections and explicit design changes, not a claim that the old report has been retroactively validated.

| Finding in the supplied source/material | Maintained behavior | Regression coverage |
| --- | --- | --- |
| Removing empty routes changes vehicle indices when capacities differ | Fixed physical route slots throughout initialization, neighbors, crossover and output | Heterogeneous-capacity test, known one-package optimum, 500-neighbor checks |
| Priority penalty tests increasing priority numbers, penalizing urgent-before-less-urgent order | Penalize larger priority numbers before smaller ones, across all pairs | Direction and non-adjacent inversion tests |
| Any priority penalty contributes to the invalid flag despite priority being soft | Feasibility is distinct from priority objective | Both route orders remain complete in priority regression |
| Sets used for coverage cannot detect repeated IDs; unknown IDs may fail later | Explicit duplicate/unknown checks before distance/weight evaluation | Duplicate, boolean-ID and unknown-ID tests |
| Configuration sections depend on particular comment phrases | Counts and documented keys define records; comments are optional | Comment-free/BOM input and count mismatch tests |
| Missing domain checks and unchecked schedules can crash or fail to terminate | Validate finite values, positive capacities/weights, grid bounds, IDs, priorities and schedule limits | Invalid-input and invalid-parameter tests |
| Empty or wholly undeliverable populations can break crossover | Empty route slots are valid and all-unfit results are explicit partial schedules | Zero-package and all-unfit tests for both algorithms |
| Incomplete results can be described as a successful final solution | Missing IDs, diagnostics, completion status and CLI exit 2 | Supplied infeasible scenarios and CLI integration |
| Vehicle-count weight of 10,000 dominates the assignment's distance objective | No default vehicle-count penalty; distance and configurable soft priority are reported separately | Independent recomputation of reported objective |
| Global randomness and interactive plotting complicate repeatable/headless runs | Local seeded RNG, parameterized CLI/API, offline HTML/SVG plus JSON | Determinism, CLI and XML/HTML tests |
| “Basic feasibility” extra scenario demands 330 kg from a 200 kg fleet | Preserve input; correct its classification in scenario notes | All-scenario validation and capacity diagnostics |
| Extra scenario 7 notes only IDs 18–20 as individually unfit | Extracted `extra-08` identifies IDs 13–20 (95–130 kg, fleet max 90 kg) | Original scenario coverage plus diagnostics |

Both student authors are credited consistently with the submitted report. No new empirical claims are taken from the historical screenshots or conclusion.

The DOCX describes some tests without full coordinates, thresholds or generated input. New unit fixtures document synthetic coordinates where used; they are not represented as exact historical experiments. The original eight extra configuration blocks are preserved, including the unnumbered 30-package case between cases 6 and 7.

The separately supplied `problem solving.c` is a domino-string routine, not part of this delivery program. It was neither modified nor included in the repository.
