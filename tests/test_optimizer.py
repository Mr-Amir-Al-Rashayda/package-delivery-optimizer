"""Behavioral regression tests for the maintained edition (standard library only)."""
import contextlib
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from delivery_optimizer.model import Package, Problem, load_config, parse_config
from delivery_optimizer.solver import Evaluator, simulated_annealing, genetic_algorithm
from delivery_optimizer.view import render_html, render_svg
from delivery_optimizer.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
BASE = "GRID_SIZE_X: 100\nGRID_SIZE_Y: 100\nNUM_VEHICLES: 2\n10\n100\nNUM_PACKAGES: 2\n1 3 4 8 1\n2 6 8 30 5\n"


def quick(problem, algorithm, seed=42):
    if algorithm == "sa":
        return simulated_annealing(problem, seed=seed, cooling_rate=0.9, iterations_per_temperature=4)
    return genetic_algorithm(problem, seed=seed, population_size=10, generations=15)


def verify_independently(test, problem, result):
    packages = problem.by_id
    seen = []
    distance = 0
    inversions = 0
    test.assertEqual(len(result["routes"]), len(problem.capacities))
    for vehicle, route in enumerate(result["routes"]):
        ids = route["package_ids"]
        test.assertEqual(route["vehicle"], vehicle + 1)
        test.assertEqual(route["capacity_kg"], problem.capacities[vehicle])
        load = math.fsum(packages[pid].weight for pid in ids)
        test.assertLessEqual(load, problem.capacities[vehicle])
        test.assertAlmostEqual(load, route["load_kg"])
        coords = [(0, 0)] + [(packages[pid].x, packages[pid].y) for pid in ids] + [(0, 0)]
        length = sum(math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(coords, coords[1:]))
        test.assertAlmostEqual(route["distance_km"], length)
        distance += length
        inversions += sum(max(0, packages[a].priority - packages[b].priority)
                          for a, b in itertools.combinations(ids, 2))
        seen.extend(ids)
    test.assertEqual(len(seen), len(set(seen)))
    test.assertEqual(sorted(set(packages) - set(seen)), result["unassigned"])
    test.assertAlmostEqual(distance, result["distance_km"])
    test.assertEqual(inversions, result["priority_inversions"])
    test.assertAlmostEqual(distance + result["priority_weight"] * inversions, result["objective"])
    test.assertEqual(result["status"], "incomplete" if result["unassigned"] else "complete")
    test.assertGreaterEqual(result["duration_seconds"], 0)
    test.assertEqual(result["optimality"], "not_proven")


class ParsingTests(unittest.TestCase):
    def test_comments_optional_and_bom(self):
        self.assertEqual(parse_config(BASE), parse_config("\ufeff# comment\n" + BASE.replace("10\n100", "10 # first vehicle\n100")))

    def test_declared_counts_are_enforced(self):
        for text in (BASE.replace("NUM_PACKAGES: 2", "NUM_PACKAGES: 3"), BASE + "3 0 0 1 1\n", BASE.replace("NUM_VEHICLES: 2", "NUM_VEHICLES: 3")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_config(text)

    def test_invalid_records_have_line_context(self):
        with self.assertRaisesRegex(ValueError, "Line 8"):
            parse_config(BASE.replace("2 6 8 30 5", "2 6 8 30"))

    def test_finite_positive_capacities_and_weights(self):
        for value in ("0", "-1", "nan", "inf"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_config(BASE.replace("10\n100", value + "\n100"))
            with self.subTest(weight=value), self.assertRaises(ValueError):
                parse_config(BASE.replace("3 4 8 1", "3 4 " + value + " 1"))

    def test_invalid_ids_priorities_and_coordinates(self):
        for record in ("1 6 8 30 5", "0 6 8 30 5", "2 6 8 30 0", "2 6 8 30 6", "2 6 8 30 1.5", "2 101 8 30 5", "2 -1 8 30 5", "2 nan 8 30 5"):
            with self.subTest(record=record), self.assertRaises(ValueError):
                parse_config(BASE.replace("2 6 8 30 5", record))

    def test_empty_fleet_and_negative_package_count(self):
        for text in (BASE.replace("NUM_VEHICLES: 2", "NUM_VEHICLES: 0"), BASE.replace("NUM_PACKAGES: 2", "NUM_PACKAGES: -1")):
            with self.assertRaises(ValueError):
                parse_config(text)

    def test_missing_or_unknown_key_rejected(self):
        with self.assertRaisesRegex(ValueError, "expected GRID_SIZE_X"):
            parse_config(BASE.replace("GRID_SIZE_X", "GRID_X"))


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.problem = parse_config(BASE)
        self.ev = Evaluator(self.problem)

    def test_heterogeneous_vehicle_identity_includes_empty_routes(self):
        self.assertEqual(self.ev.evaluate([[], [1, 2]]).loads, (0, 38))
        with self.assertRaisesRegex(ValueError, "capacity"):
            self.ev.evaluate([[2], [1]])
        with self.assertRaisesRegex(ValueError, "route slot"):
            self.ev.evaluate([[1, 2]])

    def test_decimal_weights_can_fill_a_vehicle_exactly(self):
        config = BASE.replace("NUM_VEHICLES: 2\n10\n100", "NUM_VEHICLES: 1\n0.3")
        problem = parse_config(config.replace("3 4 8", "3 4 0.1").replace("6 8 30", "6 8 0.2"))
        self.assertEqual(problem.diagnostics(), [])
        self.assertEqual(Evaluator(problem).evaluate([[1, 2]]).loads, (0.3,))
        for algorithm in ("sa", "ga"):
            with self.subTest(algorithm=algorithm):
                result = quick(problem, algorithm)
                self.assertEqual(result["status"], "complete")
                self.assertEqual(result["routes"][0]["load_kg"], 0.3)

    def test_a_tiny_decimal_overload_remains_infeasible(self):
        problem = Problem(10, 10, (0.3,), (
            Package(1, 1, 0, 0.3, 1), Package(2, 2, 0, 1e-20, 5),
        ))
        self.assertIn("Total package weight exceeds total fleet capacity", problem.diagnostics()[0])
        evaluator = Evaluator(problem)
        with self.assertRaisesRegex(ValueError, "exceeds its capacity"):
            evaluator.evaluate([[1, 2]])
        self.assertFalse(evaluator.insert([[1]], 2))
        for algorithm in ("sa", "ga"):
            with self.subTest(algorithm=algorithm):
                self.assertEqual(quick(problem, algorithm)["status"], "incomplete")

    def test_priority_direction_is_correct_and_soft(self):
        good = self.ev.evaluate([[], [1, 2]])
        reverse = self.ev.evaluate([[], [2, 1]])
        self.assertEqual(good.unassigned, ())
        self.assertEqual(reverse.unassigned, ())
        self.assertEqual(good.priority_inversions, 0)
        self.assertEqual(reverse.priority_inversions, 4)
        self.assertAlmostEqual(reverse.objective - good.objective, 4)

    def test_all_pairs_counted_not_only_adjacent(self):
        p = Problem(10, 10, (10,), tuple(Package(i, i, 0, 1, priority) for i, priority in enumerate((5, 3, 1), 1)))
        self.assertEqual(Evaluator(p).evaluate([[1, 2, 3]]).priority_inversions, 8)

    def test_duplicate_and_unknown_assignments_rejected(self):
        for routes in ([[1], [1]], [[], [999]], [[], [True]]):
            with self.subTest(routes=routes), self.assertRaises(ValueError):
                self.ev.evaluate(routes)

    def test_missing_is_reported_not_hidden(self):
        value = self.ev.evaluate([[1], []])
        self.assertEqual(value.unassigned, (2,))
        self.assertEqual(value.missing_urgency, 1)

    def test_return_to_depot_and_empty_distance(self):
        self.assertEqual(self.ev.evaluate([[], [1]]).distance, 10)
        self.assertEqual(self.ev.evaluate([[], []]).distance, 0)

    def test_priority_weight_can_be_zero(self):
        ev = Evaluator(self.problem, 0)
        self.assertEqual(ev.evaluate([[], [1, 2]]).objective, ev.evaluate([[], [2, 1]]).objective)
        for weight in (-1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                Evaluator(self.problem, weight)

    def test_energy_respects_coverage_and_urgency_before_distance(self):
        full = self.ev.evaluate([[], [1, 2]])
        missing_low = self.ev.evaluate([[1], []])
        missing_high = self.ev.evaluate([[], [2]])
        self.assertLess(self.ev.energy(full), self.ev.energy(missing_low))
        self.assertLess(self.ev.energy(missing_low), self.ev.energy(missing_high))


class AlgorithmTests(unittest.TestCase):
    def test_all_supplied_configs_independent_validation(self):
        for path in sorted((ROOT / "examples").glob("*.txt")):
            problem = load_config(path)
            for algorithm in ("sa", "ga"):
                with self.subTest(config=path.name, algorithm=algorithm):
                    result = quick(problem, algorithm)
                    verify_independently(self, problem, result)
                    if problem.diagnostics():
                        self.assertEqual(result["status"], "incomplete")
                    else:
                        self.assertEqual(result["status"], "complete")

    def test_docx_four_package_basic_case(self):
        # The DOCX specifies weights but no coordinates: these are explicit synthetic coordinates.
        problem = Problem(100, 100, (100, 100), tuple(Package(i, i*10, i*5, w, 3) for i, w in enumerate((30,40,50,60), 1)))
        for algorithm in ("sa", "ga"):
            result = quick(problem, algorithm)
            verify_independently(self, problem, result)
            self.assertEqual(result["status"], "complete")

    def test_docx_priority_deferral_case(self):
        problem = Problem(10, 10, (100,), tuple(Package(i, i, 0, 50, i) for i in (1,2,3)))
        for algorithm in ("sa", "ga"):
            result = quick(problem, algorithm)
            self.assertEqual(result["unassigned"], [3])
            self.assertEqual(result["routes"][0]["package_ids"], [1,2])

    def test_empty_package_set_and_all_unfit(self):
        for problem in (Problem(10, 10, (5,10), ()), Problem(10, 10, (5,10), (Package(1, 1, 1, 20, 1),))):
            for algorithm in ("sa", "ga"):
                with self.subTest(problem=problem, algorithm=algorithm):
                    result = quick(problem, algorithm)
                    verify_independently(self, problem, result)
                    self.assertEqual(result["routes"][0]["package_ids"], [])

    def test_seed_reproduces_assignments_and_scores(self):
        p = load_config(ROOT / "examples/demo.txt")
        for algorithm in ("sa", "ga"):
            first, second = quick(p, algorithm), quick(p, algorithm)
            for key in ("routes", "distance_km", "objective", "unassigned", "evaluations"):
                self.assertEqual(first[key], second[key])

    def test_single_package_known_optimum(self):
        p = Problem(10, 10, (1,20), (Package(1,3,4,10,1),))
        for algorithm in ("sa", "ga"):
            result = quick(p, algorithm)
            self.assertEqual(result["distance_km"], 10)
            self.assertEqual(result["routes"][0]["package_ids"], [])
            self.assertEqual(result["routes"][1]["package_ids"], [1])

    def test_every_neighbor_preserves_physical_capacity_and_uniqueness(self):
        p = load_config(ROOT / "examples/demo.txt")
        ev = Evaluator(p)
        rng = random.Random(16)
        routes = ev.initial(rng)
        for _ in range(500):
            routes = ev.neighbor(routes, rng)
            ev.evaluate(routes)

    def test_algorithms_do_not_modify_input(self):
        p = parse_config(BASE)
        original = repr(p)
        for algorithm in ("sa", "ga"):
            quick(p, algorithm)
        self.assertEqual(repr(p), original)

    def test_bad_sa_parameters_fail_before_search(self):
        p = parse_config(BASE)
        for kwargs in ({"cooling_rate":1}, {"cooling_rate":0}, {"cooling_rate":math.nan}, {"initial_temperature":0}, {"stopping_temperature":1000}, {"iterations_per_temperature":0}, {"iterations_per_temperature":1.5}, {"cooling_rate":0.999999999}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                simulated_annealing(p, **kwargs)

    def test_bad_ga_parameters_fail_before_search(self):
        p = parse_config(BASE)
        for kwargs in ({"population_size":0}, {"population_size":1}, {"generations":0}, {"mutation_rate":-1}, {"mutation_rate":math.nan}, {"mutation_rate":1.1}, {"generations":6_000_000}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                genetic_algorithm(p, **kwargs)

    def test_seeded_100_package_capacity_check(self):
        rng = random.Random(2025)
        p = Problem(100, 100, (100,)*10, tuple(Package(i, rng.randrange(101), rng.randrange(101), rng.randint(1,10), rng.randint(1,5)) for i in range(1,101)))
        for algorithm in ("sa", "ga"):
            result = quick(p, algorithm)
            verify_independently(self, p, result)
            self.assertEqual(result["status"], "complete")


class OutputTests(unittest.TestCase):
    def test_cli_json_html_svg_and_return_codes(self):
        for config, code in (("demo.txt", 0), ("extra-04.txt", 2)):
            with self.subTest(config=config), tempfile.TemporaryDirectory() as folder:
                folder = Path(folder)
                out, html, svg = folder/"result.json", folder/"routes.html", folder/"routes.svg"
                command = [sys.executable, "-m", "delivery_optimizer", str(ROOT/"examples"/config), "--algorithm", "both", "--iterations-per-temperature", "2", "--population-size", "8", "--generations", "5", "--output", str(out), "--html", str(html), "--svg", str(svg)]
                run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
                self.assertEqual(run.returncode, code, run.stderr)
                data = json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(len(data["results"]), 2)
                for result in data["results"]:
                    verify_independently(self, load_config(ROOT/"examples"/config), result)
                ET.fromstring(svg.read_text(encoding="utf-8"))
                text = html.read_text(encoding="utf-8")
                self.assertIn('data-vehicle="1"', text)
                self.assertNotIn('src="http', text)
                self.assertIn("Depot", text)

    def test_invalid_config_is_nonzero_without_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder)/"broken.txt"
            config.write_text("BROKEN", encoding="utf-8")
            out = Path(folder)/"result.json"
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(config), "--output", str(out)]), 1)
            self.assertFalse(out.exists())

    def test_output_cannot_overwrite_input_or_each_other(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder)/"config.txt"
            config.write_text(BASE, encoding="utf-8")
            for outputs in (["--output",str(config)], ["--output",str(Path(folder)/"x"),"--html",str(Path(folder)/"x")]):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main([str(config)] + outputs), 1)
            self.assertEqual(config.read_text(encoding="utf-8"), BASE)

    def test_svg_is_valid_xml_and_html_escapes_diagnostics(self):
        p = parse_config(BASE)
        result = quick(p, "sa")
        ET.fromstring(render_svg(p, result))
        result["diagnostics"] = ['<script>alert("x")</script>']
        html = render_html(p, [result])
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('<script>alert("x")', html)

    def test_original_archive_checksums(self):
        manifest = json.loads((ROOT/"docs/original/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest), 6)
        for item in manifest:
            self.assertEqual(hashlib.sha256((ROOT/item["archived_path"]).read_bytes()).hexdigest(), item["sha256"])


if __name__ == "__main__":
    unittest.main()
