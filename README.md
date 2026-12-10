# Package Delivery Optimizer

**Which vehicle should carry each package, and in what order should it visit the stops?**

A Python implementation of simulated annealing and a genetic algorithm for local package delivery: mixed vehicle capacities, Euclidean routes, and a soft preference for urgent deliveries. Built from the **ENCS3340 Artificial Intelligence** project by **Amir Al-Rashayda and Mahmoud Zabade**, with a maintained edition that corrects constraint handling and adds reproducible runs, automated checks, and an offline route explorer.

[![Tests](https://github.com/Mr-Amir-Al-Rashayda/package-delivery-optimizer/actions/workflows/tests.yml/badge.svg)](https://github.com/Mr-Amir-Al-Rashayda/package-delivery-optimizer/actions/workflows/tests.yml)

![Actual routes from the included ten-package scenario](docs/images/demo.svg)

*Generated from `examples/demo.txt`, seed 42. Routes return to the depot. Numbers identify packages; colors identify vehicles. This is a heuristic result, not a proven optimum.*

## Run it

**Python 3.10 or newer. No third-party runtime dependencies.**

```bash
git clone https://github.com/Mr-Amir-Al-Rashayda/package-delivery-optimizer.git
cd package-delivery-optimizer
python -m delivery_optimizer examples/demo.txt --algorithm both --seed 42
```

Open **`results/routes.html`** in a browser. It works offline: inspect stops, toggle vehicles, compare both algorithms, and print the view. Machine-readable routes and metrics are saved to **`results/solution.json`**. A generated example is included as [docs/demo.html](docs/demo.html); download/open that file locally because GitHub displays HTML as source.

An installable command is also available:

```bash
python -m pip install .
delivery-optimizer examples/demo.txt --algorithm sa --cooling-rate 0.97
```

Choose or compare algorithms and tune their parameters:

```bash
python -m delivery_optimizer examples/demo.txt --algorithm ga --population-size 80 --mutation-rate 0.08 --generations 500
python -m delivery_optimizer examples/demo.txt --algorithm both --priority-weight 0 --svg results/routes.svg
python -m delivery_optimizer --help
```

| Setting | Default | Meaning |
| --- | --- | --- |
| SA temperature / stopping temperature | 1000 / 1 | Assignment defaults; configurable through the Python API |
| SA cooling rate | 0.95 | Multiplicative cooling; assignment range 0.90–0.99 |
| SA iterations per temperature | 100 | Assignment default |
| GA population / generations | 60 / 500 | Assignment population range 50–100 |
| GA mutation rate | 0.05 | Assignment range 0.01–0.10 |
| Priority weight | 1.0 | km-equivalent penalty per weighted priority inversion; use 0 for distance alone |
| Seed | 42 | Separate local random generator for each algorithm |

Smaller iteration/population values are useful for tests and smoke checks; they deviate from the assignment's experimental settings. Both solvers reject invalid schedules and cap requested search work at 5,000,000 candidate attempts/individuals.

## Compare seeds, not just one lucky run

```bash
python -m delivery_optimizer examples/demo.txt --algorithm both --seeds 1 2 3 4 5 --output results/comparison.json --html results/comparison.html
```

This runs both algorithms for each requested seed using identical settings. The JSON and offline HTML show completion rate and min/median/max distance and objective **for complete assignments only**, plus separate incomplete-run and missing-package counts. Every individual route, seed, setting and elapsed time is retained. A partial delivery's short route is never treated as a competitive full-delivery result. If no run completes, aggregate distance/objective are `null` (shown as N/A in HTML).

Use 1–20 distinct seeds; `--seeds` and `--seed` are mutually exclusive. Runtime grows with the number of seeds. The same exit-code policy applies: exit 2 if any run is incomplete, with results still saved. Seed comparisons describe the chosen scenario and settings; they do not prove optimality or broad algorithm superiority.

## What the solver guarantees

- Vehicle identities stay fixed even when a vehicle is unused. Each route is checked against **that vehicle's capacity**.
- Assigned package IDs are known and unique. Routes include travel from and back to the depot at `(0, 0)`.
- A smaller priority number means greater urgency. Priority order is **soft**, so an inversion does not make an otherwise valid full delivery infeasible.
- Every missing package is listed. **`complete` means every package was assigned within capacity; `incomplete` means a partial schedule. Neither status proves optimality.**
- Impossible demand is identified when total weight exceeds fleet capacity or an individual package exceeds every capacity. Other incomplete assignments may reflect a search limitation rather than mathematical infeasibility.

Candidates are ranked by **fewest unassigned packages**, then **least urgency left unassigned**, then **distance + priority penalty**. There is no default vehicle-count penalty. The two algorithms use this same objective; their reported distances are separately available. See [the formulation](docs/FORMULATION.md) for the exact definitions and modeling limits.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | All requested searches produced complete assignments |
| `1` | Invalid input/parameters or an I/O error |
| `2` | At least one search returned an incomplete assignment; JSON and HTML are still saved |

## Supply a scenario

The original text format is supported, with or without comments. Capacities and package records follow their declared counts; the depot is fixed at `(0, 0)`.

```text
GRID_SIZE_X: 100
GRID_SIZE_Y: 100
NUM_VEHICLES: 2
40
80
NUM_PACKAGES: 3
# ID  X   Y   WEIGHT  PRIORITY
1     10  20  25      1
2     30  40  35      3
3     60  70  45      2
```

IDs must be unique positive integers; weights/capacities finite and positive; coordinates inside the declared nonnegative grid; priorities integers 1–5. Package count may be zero. Missing records, extra records, unknown keys, and non-finite numbers are errors. See [all nine runnable scenarios and their feasibility notes](examples/README.md).

## Validation

```bash
python -m unittest discover -s tests -v
```

The suite checks both algorithms using every supplied configuration, independently recomputes loads, distances, coverage, and priority inversions, and exercises heterogeneous fleets, empty/all-unfit inputs, parameter errors, deterministic seeds, a seeded 100-package case, CLI exit codes, JSON/HTML/SVG output, and unchanged source-file checksums.

GitHub Actions runs the suite and installed CLI on **Windows and Linux, Python 3.10, 3.12, and 3.13**. [Checked-in sample results](docs/demo-results.json) are actual local runs, not results copied from the historical report. Timings are machine-specific and are not a scalability benchmark.

## Project layout

```text
delivery_optimizer/   Validated model, SA/GA solvers, CLI, offline viewer
examples/             Original demo plus eight extracted scenarios
tests/                Regression and independent output-validation tests
docs/                 Formulation, corrections, generated demo and provenance
  original/           Unmodified assignment, report, code and test sources
.github/workflows/    Cross-platform CI
```

## Original work and maintained edition

The original academic project is credited to **Amir Al-Rashayda (1222596)** and **Mahmoud Zabade (1222936)**. Its report, source, assignment, and test documents are preserved byte-for-byte under [docs/original](docs/original/README.md), with SHA-256 provenance. The maintained implementation lives in `delivery_optimizer/`; the archived script is not imported by it. [The correction log](docs/CORRECTIONS.md) explains material behavioral changes.

The historical report describes the original penalty-based implementation. Its screenshots, timings, claims, and formulation are **not validation of this maintained edition**, and its PDF has not been rewritten. The separate supplied `problem solving.c` implements a domino problem and is unrelated to package delivery; it is intentionally excluded.

This project models one trip per vehicle, straight-line distances, and static demand. It does not model roads, traffic, delivery windows, unloading times, repeated trips, or cross-vehicle priority timing. It is an educational optimization prototype.

### Rights

No open-source license has been assigned to the joint work. Publication preserves attribution and does not grant a new reuse license. Obtain the authors' permission before reusing or redistributing it.
