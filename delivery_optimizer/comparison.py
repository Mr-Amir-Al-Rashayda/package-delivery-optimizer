"""Completion-aware summaries; partial-route distances never compete with full routes."""
from statistics import median


def summarize(results: list[dict]) -> list[dict]:
    summaries = []
    for algorithm in dict.fromkeys(r["algorithm"] for r in results):
        runs = [r for r in results if r["algorithm"] == algorithm]
        complete = [r for r in runs if r["status"] == "complete" and not r["unassigned"]]
        def spread(field):
            values = [r[field] for r in complete]
            return {"min": min(values), "median": median(values), "max": max(values)} if values else None
        summaries.append({"algorithm": algorithm, "runs": len(runs),
                          "seeds": [r["seed"] for r in runs], "complete_runs": len(complete),
                          "incomplete_runs": len(runs) - len(complete),
                          "completion_rate": len(complete) / len(runs),
                          "complete_distance_km": spread("distance_km"),
                          "complete_objective": spread("objective"),
                          "unassigned_counts": [len(r["unassigned"]) for r in runs]})
    return summaries
