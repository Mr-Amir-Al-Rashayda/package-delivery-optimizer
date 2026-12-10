import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest
from delivery_optimizer.comparison import summarize

ROOT = Path(__file__).resolve().parents[1]


def record(seed, distance, missing=()):
    return {"algorithm":"sa", "seed":seed, "status":"incomplete" if missing else "complete",
            "distance_km":distance, "objective":distance+2, "unassigned":list(missing)}


class ComparisonTests(unittest.TestCase):
    def test_partial_distance_cannot_win_or_bias_complete_summary(self):
        summary=summarize([record(1,100),record(2,1,(7,)),record(3,200)])[0]
        self.assertEqual(summary["complete_distance_km"],{"min":100,"median":150,"max":200})
        self.assertEqual(summary["complete_objective"]["median"],152)
        self.assertEqual(summary["complete_runs"],2)
        self.assertEqual(summary["incomplete_runs"],1)
        self.assertAlmostEqual(summary["completion_rate"],2/3)
        self.assertEqual(summary["unassigned_counts"],[0,1,0])

    def test_all_partial_and_no_results_have_explicit_empty_statistics(self):
        value=summarize([record(1,3,(1,2)),record(2,5,(2,))])[0]
        self.assertEqual(value["completion_rate"],0)
        self.assertIsNone(value["complete_distance_km"])
        self.assertIsNone(value["complete_objective"])
        self.assertEqual(summarize([]),[])

    def test_algorithms_are_grouped_separately(self):
        ga=record(1,50);ga["algorithm"]="ga"
        summaries=summarize([record(1,100),ga,record(2,120)])
        self.assertEqual([r["runs"] for r in summaries],[2,1])
        self.assertEqual(summaries[1]["complete_distance_km"]["median"],50)

    def run_cli(self, folder, config="demo.txt", seeds=(1,2,3), extra=()):
        command=[sys.executable,"-m","delivery_optimizer",str(ROOT/"examples"/config),
                 "--algorithm","both","--seeds",*map(str,seeds),"--iterations-per-temperature","2",
                 "--population-size","8","--generations","5","--output",str(Path(folder)/"result.json"),
                 "--html",str(Path(folder)/"routes.html"),*extra]
        return subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=60)

    def test_cli_all_seeds_and_complete_only_statistics(self):
        with tempfile.TemporaryDirectory() as folder:
            run=self.run_cli(folder)
            self.assertEqual(run.returncode,0,run.stderr)
            data=json.loads((Path(folder)/"result.json").read_text(encoding="utf-8"))
            self.assertEqual([(r["algorithm"],r["seed"]) for r in data["results"]],
                             [(a,s) for s in (1,2,3) for a in ("sa","ga")])
            for summary in data["comparison"]:
                values=[r["distance_km"] for r in data["results"] if r["algorithm"]==summary["algorithm"]]
                self.assertEqual(summary["complete_distance_km"]["median"],statistics.median(values))
                self.assertEqual(summary["complete_runs"],3)
            first=[r["routes"] for r in data["results"]]
            repeat=self.run_cli(folder)
            self.assertEqual(repeat.returncode,0,repeat.stderr)
            second=json.loads((Path(folder)/"result.json").read_text(encoding="utf-8"))
            self.assertEqual(first,[r["routes"] for r in second["results"]])
            text=(Path(folder)/"routes.html").read_text(encoding="utf-8")
            self.assertIn('id="comparison"',text)
            self.assertIn('seed 3',text)
            self.assertEqual(text.count('id="result-'),6)

    def test_incomplete_sweeps_export_all_runs_and_return_two(self):
        with tempfile.TemporaryDirectory() as folder:
            run=self.run_cli(folder,"extra-04.txt",seeds=(2,4))
            self.assertEqual(run.returncode,2,run.stderr)
            data=json.loads((Path(folder)/"result.json").read_text(encoding="utf-8"))
            self.assertEqual(len(data["results"]),4)
            self.assertTrue(all(r["complete_distance_km"] is None for r in data["comparison"]))
            self.assertIn('N/A: no complete runs',(Path(folder)/"routes.html").read_text(encoding="utf-8"))

    def test_duplicate_excess_and_conflicting_seed_arguments_fail_before_outputs(self):
        for seeds,extra in (((1,1),()),(tuple(range(21)),()),((1,2),("--seed","42"))):
            with self.subTest(seeds=seeds),tempfile.TemporaryDirectory() as folder:
                run=self.run_cli(folder,seeds=seeds,extra=extra)
                self.assertNotEqual(run.returncode,0)
                self.assertFalse((Path(folder)/"result.json").exists())


if __name__=="__main__":unittest.main()
