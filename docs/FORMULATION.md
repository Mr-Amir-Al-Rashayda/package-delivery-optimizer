# Model and search behavior

## Routes and hard constraints

A package has a unique positive ID, a 2D destination in km, weight in kg, and integer priority 1–5 (1 is most urgent). A fleet contains indexed vehicles with potentially different capacities. Each vehicle makes at most one trip from the depot `(0, 0)` and back.

A solution is a list with exactly one route slot per physical vehicle. Slot `i` always uses capacity `i`, including when the slot is empty. Assigned IDs must exist and occur at most once across the fleet. Total weight on each route must not exceed that vehicle's capacity. Capacity checks and feasibility diagnostics sum the decimal representations of the parsed weights in exact integer units, so 0.1 kg plus 0.2 kg fits a 0.3 kg vehicle while a genuine overload is rejected. Route loads are reported as numeric kilograms. The constraints are enforced by search operators and independently rechecked by the evaluator; invalid route structures raise an error rather than receiving a finite penalty.

Every package must be assigned for a **complete** result. The solvers can return partial schedules, explicitly labeled **incomplete**, when demand is impossible or their heuristic search fails to find a full assignment. Missing assignments are a coverage failure, not a soft substitute for a complete delivery.

## Distance and soft priority

Route distance is the sum of Euclidean legs:

`depot → first package → ... → last package → depot`.

The fleet's total distance `D` is the sum of all route distances; unused routes contribute zero. Vehicle count is reported but not penalized by default.

For every pair of stops `a` before `b` on the same route, add `max(0, priority[a] - priority[b])`. Sum over all pairs and routes to obtain weighted inversion count `I`. Thus `[priority 1, priority 5]` adds zero, while `[priority 5, priority 1]` adds four. Equal priorities add zero. The efficient evaluator counts preceding priority frequencies; tests recompute inversions by enumerating all pairs independently.

The routing objective is `D + w * I`, with configurable nonnegative `w` (default 1 km-equivalent per unit). Set `w = 0` for distance-only optimization. Priority order remains a soft preference: changing `w` changes the tradeoff, not feasibility. This preference is only within each route; no assumptions about relative arrival times across different vehicles are made.

## Partial schedules

Candidate comparison is lexicographic:

1. Number of missing packages, ascending.
2. Sum of `6 - priority` for missing packages, ascending.
3. Routing objective, ascending.

Coverage therefore wins over distance. If coverage ties, deferring a priority-1 package is worse than deferring a priority-5 package. This is an explicit maintained-edition policy for partial schedules, not an assertion of an exact knapsack optimum or a requirement that priorities be hard constraints. The DOCX's A/B/C deferral scenario is tested with explicit synthetic coordinates because that document provides no destinations.

SA uses a scalar encoding of this ordering. For `n` packages and declared grid dimensions `X,Y`, a conservative routing bound is `B = 2*n*hypot(X,Y) + w*4*n*(n-1)/2`. Energy is `(missing_count*(5*n+1) + missing_urgency)*(B+1) + objective`. The bound makes a coverage tier dominate all routing costs. Non-finite bounds are rejected. Metropolis acceptance can explore worse candidates, but the returned best candidate is tracked using the lexicographic key.

## Algorithms

**Simulated annealing:** choose the best of eight greedy initial solutions using weight-first, priority-first, and shuffled package orders. Greedy insertion considers every feasible vehicle/position and chooses the smallest objective increase. Neighborhoods relocate a package, swap stops, reverse a route segment, or eject/reinsert a package. Missing packages are reconsidered after each move. A move is accepted if energy decreases or with probability `exp(-delta / temperature)`. Temperature starts at 1000, multiplies by the configured cooling rate after each level, and stops below 1. Defaults use 100 neighbors per level.

**Genetic algorithm:** initialize a population with the same diversified greedy strategies. Tournament selection chooses parents. Route-based crossover retains selected routes at their original vehicle indices, then inserts remaining IDs from the other parent and repairs missing assignments. Capacity-safe neighborhood mutation is applied probabilistically. One elite survives each generation. Defaults: 60 individuals, 500 evaluated generations, mutation probability 0.05.

Both algorithms use a dedicated `random.Random(seed)` and deterministic ID ordering. The same seed, input, settings, software version, and Python environment reproduce assignments and scores; elapsed times vary. Different runtime versions/platforms may introduce floating-point tie differences.

## Limits

These are heuristics, not exact solvers. They do not prove optimality or general infeasibility. Total-demand and individual-capacity diagnostics are sufficient impossibility checks; their absence does not prove that a packing exists. The initializer's greedy insertion and repair can miss feasible packings. High priority weight can trade substantial extra distance for ordering preference. Tuning on one small scenario does not establish broad performance.

The assignment defaults are preserved, while API/CLI overrides permit smaller test runs and other experiments. The 5,000,000 work cap bounds requested neighbor/individual counts, not wall-clock time, memory, or input size. Distance precomputation uses quadratic memory in package count; very large instances require a different implementation. There is no multi-trip, road-network, time-window, fleet-speed, or live-delivery model.
