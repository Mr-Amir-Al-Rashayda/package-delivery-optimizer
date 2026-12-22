"""Two seeded metaheuristics sharing capacity-safe route operators.

A route's position is its vehicle identity, including empty routes.
No optimality claim is made. Incomplete assignments are explicitly reported.
"""
from dataclasses import dataclass
import math
import random
import time
from .model import Problem, number

Routes = list[list[int]]


@dataclass(frozen=True)
class Evaluation:
    distance: float
    priority_inversions: int
    unassigned: tuple[int, ...]
    missing_urgency: int
    objective: float
    loads: tuple[float, ...]

    @property
    def key(self) -> tuple[int, int, float]:
        return len(self.unassigned), self.missing_urgency, self.objective


class Evaluator:
    def __init__(self, problem: Problem, priority_weight: float = 1.0):
        number(priority_weight, "Priority weight", allow_zero=True)
        self.problem = problem
        self.packages = problem.by_id
        self.capacities, self.weights, self.weight_unit = problem.weight_units
        self.priority_weight = priority_weight
        points = {0: (0.0, 0.0), **{p.id: (p.x, p.y) for p in problem.packages}}
        self.distances = {(a, b): math.dist(pa, pb)
                          for a, pa in points.items() for b, pb in points.items()}
        n = len(problem.packages)
        self.objective_bound = (2 * n * math.hypot(problem.width, problem.height)
                                + priority_weight * 4 * n * max(0, n - 1) / 2)
        if not math.isfinite(self.objective_bound):
            raise ValueError("Problem scale produces a non-finite objective bound")

    def route_cost(self, route: list[int]) -> tuple[float, int]:
        distance = 0.0
        previous = 0
        seen_priorities = [0] * 6
        inversions = 0
        for pid in route:
            p = self.packages[pid]
            distance += self.distances[previous, pid]
            # A larger number before a smaller number delays higher priority.
            inversions += sum(seen_priorities[q] * (q - p.priority)
                              for q in range(p.priority + 1, 6))
            seen_priorities[p.priority] += 1
            previous = pid
        return distance + self.distances[previous, 0], inversions

    def _route_weight(self, route: list[int]) -> int:
        return sum(self.weights[pid] for pid in route)

    def evaluate(self, routes: Routes) -> Evaluation:
        if len(routes) != len(self.problem.capacities):
            raise ValueError("Exactly one route slot per vehicle is required, including empty slots")
        seen = set()
        loads = []
        total_distance = 0.0
        total_inversions = 0
        for i, route in enumerate(routes):
            for pid in route:
                if type(pid) is not int or pid not in self.packages:
                    raise ValueError(f"Unknown package ID: {pid}")
                if pid in seen:
                    raise ValueError(f"Duplicate package ID: {pid}")
                seen.add(pid)
            load = self._route_weight(route)
            if load > self.capacities[i]:
                raise ValueError(f"Vehicle {i + 1} exceeds its capacity")
            loads.append(load / self.weight_unit)
            distance, inversions = self.route_cost(route)
            total_distance += distance
            total_inversions += inversions
        missing = tuple(sorted(set(self.packages) - seen))
        return Evaluation(total_distance, total_inversions, missing,
                          sum(6 - self.packages[pid].priority for pid in missing),
                          total_distance + self.priority_weight * total_inversions, tuple(loads))

    def energy(self, value: Evaluation) -> float:
        # Bounded objective makes missing-count / missing-urgency lexicographic.
        n = len(self.packages)
        return ((len(value.unassigned) * (5 * n + 1) + value.missing_urgency)
                * (self.objective_bound + 1) + value.objective)

    def insert(self, routes: Routes, pid: int) -> bool:
        best = None
        weight = self.weights[pid]
        for i, route in enumerate(routes):
            if self._route_weight(route) + weight > self.capacities[i]:
                continue
            distance, inv = self.route_cost(route)
            old = distance + self.priority_weight * inv
            for pos in range(len(route) + 1):
                candidate = route[:pos] + [pid] + route[pos:]
                distance, inv = self.route_cost(candidate)
                choice = (distance + self.priority_weight * inv - old, i, pos)
                if best is None or choice < best:
                    best = choice
        if best is None:
            return False
        _, i, pos = best
        routes[i].insert(pos, pid)
        return True

    def repair(self, routes: Routes, order: list[int]) -> Routes:
        seen = {pid for route in routes for pid in route}
        for pid in order:
            if pid not in seen and self.insert(routes, pid):
                seen.add(pid)
        return routes

    def initial(self, rng: random.Random, strategy: int = 0) -> Routes:
        order = list(self.packages)
        rng.shuffle(order)
        if strategy % 3 == 0:
            order.sort(key=lambda pid: (-self.packages[pid].weight, self.packages[pid].priority))
        elif strategy % 3 == 1:
            order.sort(key=lambda pid: self.packages[pid].priority)
        return self.repair([[] for _ in self.problem.capacities], order)

    def neighbor(self, original: Routes, rng: random.Random) -> Routes:
        routes = [r[:] for r in original]
        occupied = [(i, j) for i, r in enumerate(routes) for j in range(len(r))]
        if not occupied:
            return self.repair(routes, sorted(self.packages))
        action = rng.randrange(4)
        i, j = rng.choice(occupied)
        if action == 0:  # Relocate, including unused physical vehicles.
            pid = routes[i].pop(j)
            target = rng.randrange(len(routes))
            if self._route_weight(routes[target]) + self.weights[pid] <= self.capacities[target]:
                routes[target].insert(rng.randrange(len(routes[target]) + 1), pid)
            else:
                routes = [r[:] for r in original]
        elif action == 1:  # Swap; same-vehicle swaps cannot change load.
            k, m = rng.choice(occupied)
            routes[i][j], routes[k][m] = routes[k][m], routes[i][j]
            if any(self._route_weight(r) > self.capacities[v]
                   for v, r in enumerate(routes)):
                routes = [r[:] for r in original]
        elif action == 2:
            a, b = sorted((rng.randrange(len(routes[i])), rng.randrange(len(routes[i]))))
            routes[i][a:b + 1] = reversed(routes[i][a:b + 1])
        else:  # Eject one package, then repair; can exchange missing deliveries.
            routes[i].pop(j)
        missing = sorted(set(self.packages) - {pid for r in routes for pid in r})
        rng.shuffle(missing)
        missing.sort(key=lambda pid: self.packages[pid].priority)
        return self.repair(routes, missing)


def positive_int(value: int, name: str, minimum: int = 1) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def finish(ev: Evaluator, routes: Routes, algorithm: str, seed: int,
           parameters: dict, started: float, evaluations: int) -> dict:
    value = ev.evaluate(routes)
    return {
        "algorithm": algorithm, "seed": seed, "parameters": parameters,
        "status": "complete" if not value.unassigned else "incomplete",
        "optimality": "not_proven", "distance_km": value.distance,
        "priority_inversions": value.priority_inversions,
        "priority_weight": ev.priority_weight, "objective": value.objective,
        "unassigned": list(value.unassigned), "diagnostics": ev.problem.diagnostics(),
        "duration_seconds": time.perf_counter() - started, "evaluations": evaluations,
        "vehicles_used": sum(bool(r) for r in routes),
        "routes": [{"vehicle": i + 1, "capacity_kg": ev.problem.capacities[i],
                    "load_kg": value.loads[i], "package_ids": route[:],
                    "distance_km": ev.route_cost(route)[0]}
                   for i, route in enumerate(routes)],
    }


def simulated_annealing(problem: Problem, *, seed: int = 42, priority_weight: float = 1.0,
                        initial_temperature: float = 1000, cooling_rate: float = 0.95,
                        stopping_temperature: float = 1, iterations_per_temperature: int = 100) -> dict:
    number(initial_temperature, "Initial temperature")
    number(stopping_temperature, "Stopping temperature")
    if stopping_temperature >= initial_temperature:
        raise ValueError("Stopping temperature must be below initial temperature")
    if not math.isfinite(cooling_rate) or not 0 < cooling_rate < 1:
        raise ValueError("Cooling rate must be strictly between 0 and 1")
    positive_int(iterations_per_temperature, "Iterations per temperature")
    levels = math.ceil((math.log(stopping_temperature) - math.log(initial_temperature)) / math.log(cooling_rate))
    if levels * iterations_per_temperature > 5_000_000:
        raise ValueError("Annealing schedule exceeds the 5,000,000-neighbor safety limit")
    started = time.perf_counter()
    rng = random.Random(seed)
    ev = Evaluator(problem, priority_weight)
    candidates = [ev.initial(rng, i) for i in range(8)]
    current = min(candidates, key=lambda r: ev.evaluate(r).key)
    value = ev.evaluate(current)
    best, best_value = [r[:] for r in current], value
    count = 8
    temperature = initial_temperature
    for _ in range(levels):
        for _ in range(iterations_per_temperature):
            neighbor = ev.neighbor(current, rng)
            candidate = ev.evaluate(neighbor)
            count += 1
            delta = ev.energy(candidate) - ev.energy(value)
            if delta <= 0 or rng.random() < math.exp(-delta / temperature):
                current, value = neighbor, candidate
            if candidate.key < best_value.key:
                best, best_value = [r[:] for r in neighbor], candidate
        temperature *= cooling_rate
    return finish(ev, best, "sa", seed, {
        "initial_temperature": initial_temperature, "cooling_rate": cooling_rate,
        "stopping_temperature": stopping_temperature,
        "iterations_per_temperature": iterations_per_temperature,
    }, started, count)


def genetic_algorithm(problem: Problem, *, seed: int = 42, priority_weight: float = 1.0,
                      population_size: int = 60, generations: int = 500,
                      mutation_rate: float = 0.05) -> dict:
    positive_int(population_size, "Population size", 2)
    positive_int(generations, "Generations")
    if not math.isfinite(mutation_rate) or not 0 <= mutation_rate <= 1:
        raise ValueError("Mutation rate must be between 0 and 1")
    if population_size * generations > 5_000_000:
        raise ValueError("GA schedule exceeds the 5,000,000-individual safety limit")
    started = time.perf_counter()
    rng = random.Random(seed)
    ev = Evaluator(problem, priority_weight)
    population = [ev.initial(rng, i) for i in range(population_size)]
    count = 0
    best = population[0]
    best_value = ev.evaluate(best)
    for generation in range(generations):
        ranked = sorted((ev.evaluate(r).key, i) for i, r in enumerate(population))
        count += len(population)
        leader = population[ranked[0][1]]
        value = ev.evaluate(leader)
        if value.key < best_value.key:
            best, best_value = [r[:] for r in leader], value
        if generation == generations - 1:
            break
        # Preserve the best physical vehicle assignment in every generation.
        next_population = [[r[:] for r in leader]]
        def select():
            return population[min(rng.sample(ranked, min(3, len(ranked))))[1]]
        while len(next_population) < population_size:
            parent_a, parent_b = select(), select()
            child = [r[:] if rng.random() < 0.5 else [] for r in parent_a]
            inherited = {pid for r in child for pid in r}
            order = [pid for r in parent_b for pid in r if pid not in inherited]
            order += [pid for pid in sorted(ev.packages) if pid not in inherited and pid not in order]
            ev.repair(child, order)
            if rng.random() < mutation_rate:
                child = ev.neighbor(child, rng)
            next_population.append(child)
        population = next_population
    return finish(ev, best, "ga", seed, {"population_size": population_size,
                  "generations": generations, "mutation_rate": mutation_rate}, started, count)
