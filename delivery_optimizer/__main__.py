"""Command-line entry point. Exit 2 means a search returned an incomplete assignment."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__
from .model import load_config
from .solver import simulated_annealing, genetic_algorithm
from .view import render_html, render_svg
from .comparison import summarize


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Optimize capacity-limited deliveries using SA or GA.")
    parser.add_argument("config", type=Path, help="Legacy text configuration (see examples/demo.txt)")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--algorithm", choices=("sa", "ga", "both"), default="both")
    seed_options = parser.add_mutually_exclusive_group()
    seed_options.add_argument("--seed", type=int, help="One reproducible seed (default: 42)")
    seed_options.add_argument("--seeds", nargs="+", type=int, help="Compare 1-20 distinct seeds with identical algorithm settings")
    parser.add_argument("--priority-weight", type=float, default=1.0, help="km-equivalent penalty per weighted priority inversion")
    parser.add_argument("--cooling-rate", type=float, default=0.95)
    parser.add_argument("--iterations-per-temperature", type=int, default=100)
    parser.add_argument("--population-size", type=int, default=60)
    parser.add_argument("--generations", type=int, default=500)
    parser.add_argument("--mutation-rate", type=float, default=0.05)
    parser.add_argument("--output", type=Path, default=Path("results/solution.json"))
    parser.add_argument("--html", type=Path, default=Path("results/routes.html"))
    parser.add_argument("--svg", type=Path, help="Optional SVG of the best result; JSON retains both runs")
    args = parser.parse_args(argv)
    try:
        outputs = [args.output.resolve(), args.html.resolve()]
        if args.svg:
            outputs.append(args.svg.resolve())
        if len(set(outputs)) != len(outputs) or args.config.resolve() in outputs:
            raise ValueError("Input and all output paths must be different")
        seeds = args.seeds if args.seeds is not None else [42 if args.seed is None else args.seed]
        if not 1 <= len(seeds) <= 20 or len(set(seeds)) != len(seeds):
            raise ValueError("Supply 1-20 distinct seeds")
        problem = load_config(args.config)
        results = []
        for seed in seeds:
            common = dict(seed=seed, priority_weight=args.priority_weight)
            if args.algorithm in ("sa", "both"):
                results.append(simulated_annealing(problem, **common, cooling_rate=args.cooling_rate,
                               iterations_per_temperature=args.iterations_per_temperature))
            if args.algorithm in ("ga", "both"):
                results.append(genetic_algorithm(problem, **common, population_size=args.population_size,
                               generations=args.generations, mutation_rate=args.mutation_rate))
        data = {"schema_version": 1, "software_version": __version__,
                "config": args.config.name, "depot": [0, 0],
                "grid_km": [problem.width, problem.height],
                "packages": [vars(p) for p in problem.packages], "results": results}
        comparison = summarize(results) if args.seeds is not None else None
        if comparison is not None:
            data["comparison"] = comparison
            data["comparison_policy"] = "Distance/objective summaries include complete runs only; partial schedules are separate."
        for path in (args.output, args.html, args.svg):
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        args.html.write_text(render_html(problem, results, comparison=comparison), encoding="utf-8")
        if args.svg:
            best = min(results, key=lambda r: (len(r["unassigned"]),
                       sum(6 - problem.by_id[pid].priority for pid in r["unassigned"]), r["objective"]))
            args.svg.write_text(render_svg(problem, best), encoding="utf-8")
        for result in results:
            print(f"{result['algorithm'].upper()} seed={result['seed']}: {result['status']}; "
                  f"{result['distance_km']:.2f} km; {len(result['unassigned'])} unassigned; "
                  f"{result['duration_seconds']:.3f}s")
        if comparison is not None:
            for summary in comparison:
                print(f"{summary['algorithm'].upper()} completion: {summary['complete_runs']}/{summary['runs']}; "
                      f"complete distance km: {summary['complete_distance_km']}")
        print(f"JSON: {args.output}\nViewer: {args.html}")
        return 2 if any(r["status"] == "incomplete" for r in results) else 0
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
