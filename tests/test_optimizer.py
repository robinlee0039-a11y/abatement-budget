import csv
from contextlib import redirect_stderr, redirect_stdout
import io
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal as D

from abatement_budget import InputError, StateLimitError, Measure, Plan, load_measures, frontier, optimize
from abatement_budget.core import rank_key
from abatement_budget.exports import budget_curve, report_dict
from abatement_budget.exports import selected_csv


ROOT = Path(__file__).resolve().parents[1]


def m(ident, group, upfront, net, reduction, **metadata):
    return Measure.from_row({"id": ident, "name": ident, "group": group,
                             "upfront_cost": upfront, "net_cost": net,
                             "abatement_t": reduction, **metadata})


def brute(measures, mode, budget=None, target=None):
    groups = {}
    for item in measures:
        groups.setdefault(item.group, [None]).append(item)
    feasible = []
    for choices in itertools.product(*groups.values()):
        plan = Plan()
        for item in choices:
            if item is not None:
                plan = plan.add(item)
        if budget is not None and plan.upfront_cost > D(str(budget)):
            continue
        if mode == "target" and plan.abatement_t < D(str(target)):
            continue
        feasible.append(plan)
    return min(feasible, key=lambda p: rank_key(p, mode)) if feasible else None


def business_metrics(plan, mode):
    if plan is None:
        return None
    # ID tuples represent one retained choice, not a global business objective.
    return ((-plan.abatement_t, plan.upfront_cost, plan.net_cost) if mode == "budget"
            else (plan.net_cost, plan.upfront_cost, -plan.abatement_t))


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.measures = load_measures(ROOT / "examples/measures.csv")

    def test_budget_acceptance(self):
        result = optimize(self.measures, mode="budget", budget=12000)
        p = result["best"]
        self.assertEqual(p.ids, ("lightweight", "routes"))
        self.assertEqual((p.upfront_cost, p.net_cost, p.abatement_t), (D(12000), D(1600), D(23)))
        data = report_dict(result, self.measures)
        self.assertAlmostEqual(data["best"]["cost_per_t"], 69.5652173913)
        self.assertEqual(data["best"]["budget_remaining"], 0)

    def test_target_is_distinct_optimization(self):
        result = optimize(self.measures, mode="target", target=22, budget=12000)
        p = result["best"]
        self.assertEqual(p.ids, ("routes", "tires", "tuning"))
        self.assertEqual((p.upfront_cost, p.net_cost, p.abatement_t), (D(12000), D(-900), D(22)))

    def test_infeasible_reports_maximum(self):
        result = optimize(self.measures, mode="target", target=24, budget=12000)
        self.assertFalse(result["feasible"])
        self.assertIsNone(result["best"])
        self.assertEqual(result["max_achievable_abatement_t"], 23)
        self.assertIn("最大可达", result["reason"])

    def test_budget_curve_includes_all_breakpoints(self):
        plans = frontier(self.measures, budget=12000)
        rows = budget_curve(plans, D(12000))
        self.assertEqual(rows[0]["budget"], 0)
        self.assertEqual(rows[-1]["max_abatement_t"], 23)
        self.assertTrue(all(a["max_abatement_t"] <= b["max_abatement_t"] for a, b in zip(rows, rows[1:])))
        for row in rows:
            self.assertEqual(row["max_abatement_t"], brute(self.measures, "budget", row["budget"]).abatement_t)


class CorrectnessTests(unittest.TestCase):
    def test_150_random_instances_against_independent_exhaustive_enumeration(self):
        rng = random.Random(20261201)
        for case in range(150):
            measures = [m(f"{g}-{i}", str(g), rng.randrange(0, 20), rng.randrange(-15, 25), rng.randrange(0, 20))
                        for g in range(rng.randrange(1, 6)) for i in range(rng.randrange(1, 4))]
            budget = rng.randrange(0, 65)
            goal = rng.randrange(0, 65)
            with self.subTest(case=case, mode="budget"):
                self.assertEqual(business_metrics(optimize(measures, mode="budget", budget=budget)["best"], "budget"), business_metrics(brute(measures, "budget", budget), "budget"))
            with self.subTest(case=case, mode="target-capped"):
                self.assertEqual(business_metrics(optimize(measures, mode="target", budget=budget, target=goal)["best"], "target"), business_metrics(brute(measures, "target", budget, goal), "target"))
            with self.subTest(case=case, mode="target-uncapped"):
                self.assertEqual(business_metrics(optimize(measures, mode="target", target=goal)["best"], "target"), business_metrics(brute(measures, "target", target=goal), "target"))

    def test_neutral_actions_not_added_for_global_id_tie(self):
        rows = [m("a", "neutral", 0, 0, 0), m("z", "useful", 1, 1, 1)]
        for mode, kwargs in [("budget", {"budget": 1}), ("target", {"target": 1})]:
            self.assertEqual(optimize(rows, mode=mode, **kwargs)["best"].ids, ("z",))
            self.assertEqual(optimize(list(reversed(rows)), mode=mode, **kwargs)["best"].ids, ("z",))

    def test_ties_respect_upfront_then_net_and_determinism(self):
        rows = [m("a", "g", 10, 8, 5), m("b", "g", 9, 9, 5), m("c", "g", 9, 7, 5)]
        self.assertEqual(optimize(rows, mode="budget", budget=10)["best"].ids, ("c",))
        rows = [m("a", "g", 10, -2, 5), m("b", "g", 9, -2, 5)]
        self.assertEqual(optimize(rows, mode="target", target=4)["best"].ids, ("b",))
        self.assertEqual(optimize(list(reversed(rows)), mode="target", target=4)["best"].ids, ("b",))

    def test_decimal_costs_are_not_rounded_to_a_grid(self):
        rows = [m("a", "a", ".1", ".01", ".1"), m("b", "b", ".2", ".02", ".2")]
        self.assertEqual(optimize(rows, mode="budget", budget=".3")["best"].abatement_t, D(".3"))
        self.assertEqual(optimize(rows, mode="budget", budget=".29999999")["best"].ids, ("b",))

    def test_future_savings_do_not_offset_upfront_budget(self):
        rows = [m("a", "a", 100, -1000, 10)]
        self.assertEqual(optimize(rows, mode="budget", budget=1)["best"].ids, ())

    def test_skip_zero_budget_negative_net_and_zero_target(self):
        rows = [m("a", "a", 0, -3, 0), m("b", "b", 0, 2, 1)]
        self.assertEqual(optimize(rows, mode="target", target=0, budget=0)["best"].ids, ("a",))
        self.assertEqual(optimize(rows, mode="budget", budget=0)["best"].ids, ("a", "b"))
        self.assertIsNone(report_dict(optimize(rows, mode="target", target=0, budget=0), rows)["best"]["cost_per_t"])

    def test_group_exclusivity(self):
        rows = [m("a", "g", 1, 0, 3), m("b", "g", 1, 0, 4)]
        self.assertEqual(optimize(rows, mode="budget", budget=100)["best"].abatement_t, 4)

    def test_state_and_expansion_limits_raise_without_approximation(self):
        rows = [m("a", "g", 1, 1, 1), m("b", "g", 2, 2, 2)]
        with self.assertRaises(StateLimitError):
            frontier(rows, max_states=1)
        with self.assertRaises(StateLimitError):
            frontier(rows, max_expansions=1)


class ValidationAndCliTests(unittest.TestCase):
    def test_embedded_cli_preserves_stringio_stream_support(self):
        from abatement_budget.cli import main
        with tempfile.TemporaryDirectory() as temp:
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                code = main(["budget", str(ROOT / "examples/measures.csv"),
                             "--budget", "12000", "--output-dir", temp])
            self.assertEqual(code, 0, errors.getvalue())
            self.assertEqual(json.loads(output.getvalue())["best"]["abatement_t"], 23)

    def test_cli_uses_utf8_even_with_legacy_windows_stream_encoding(self):
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        with tempfile.TemporaryDirectory() as temp:
            command = [sys.executable, "-m", "abatement_budget", "budget",
                       str(ROOT / "examples/measures.csv"), "--output-dir", temp]
            success = subprocess.run([*command, "--budget", "12000"], capture_output=True, env=env)
            self.assertEqual(success.returncode, 0, success.stderr.decode("utf-8"))
            data = json.loads(success.stdout.decode("utf-8"))
            self.assertEqual(data["best"]["selected_measures"][0]["name"], "轻量化改造")
            failure = subprocess.run([*command, "--budget", "-1"], capture_output=True, env=env)
            self.assertEqual(failure.returncode, 1)
            self.assertIn("错误", failure.stderr.decode("utf-8"))

    def test_invalid_values_and_duplicates(self):
        for values in [("NaN", 0, 1), (1, "Infinity", 1), (-1, 0, 1), (1, 0, -1)]:
            with self.subTest(values=values), self.assertRaises(InputError):
                m("a", "g", *values)
        with self.assertRaises(InputError):
            frontier([m("a", "g", 1, 1, 1), m("a", "h", 1, 1, 1)])

    def test_currency_period_missing_or_mixed_rejected(self):
        for metadata in [{"currency": "USD", "evaluation_years": "5"},
                         {"currency": "CNY", "evaluation_years": "6"}, {}]:
            with self.subTest(metadata=metadata), self.assertRaises(InputError):
                frontier([m("a", "g", 1, 1, 1, currency="CNY", evaluation_years="5"), m("b", "h", 1, 1, 1, **metadata)])

    def test_metadata_survives_reporting(self):
        rows = [m("a", "g", 1, -1, 1, scenario_id="scenario-1", vehicle_count="50", source_id="s1")]
        data = report_dict(optimize(rows, mode="budget", budget=1), rows)
        self.assertEqual(data["best"]["selected_measures"][0]["source_id"], "s1")

    def test_bad_csv_has_context(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "bad.csv"
            p.write_text("id,group,name,upfront_cost,net_cost,abatement_t\na,g,a,nope,0,1\n", encoding="utf-8")
            with self.assertRaisesRegex(InputError, r"bad.csv:2.upfront_cost"):
                load_measures(p)

    def test_cli_writes_outputs_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as temp:
            for mode, extra, expected_exit in [("budget", [], 0), ("target", ["--target", "999"], 2)]:
                run = subprocess.run([sys.executable, "-m", "abatement_budget", mode, str(ROOT / "examples/measures.csv"), "--budget", "12000", *extra, "--output-dir", temp], capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, expected_exit, run.stderr)
                result = json.loads((Path(temp) / "summary.json").read_text(encoding="utf-8"))
                self.assertEqual(result["feasible"], expected_exit == 0)
                self.assertTrue((Path(temp) / "budget-curve.svg").read_text(encoding="utf-8").startswith("<svg"))
                with (Path(temp) / "selected.csv").open(encoding="utf-8-sig") as f:
                    self.assertIn("abatement_t", next(csv.reader(f)))


class PowertrainExamplesTests(unittest.TestCase):
    def setUp(self):
        self.measures = load_measures(ROOT / "examples/powertrains.csv")

    def test_all_powertrains_explicit_and_mutually_exclusive(self):
        self.assertEqual({m.metadata["powertrain"] for m in self.measures}, {"ICE", "BEV", "HEV", "PHEV"})
        for budget, expected in [(100000, "ice-efficient"), (180000, "hev-update"),
                                 (240000, "phev-update"), (300000, "bev-update")]:
            with self.subTest(budget=budget):
                result = optimize(self.measures, mode="budget", budget=budget)
                self.assertEqual(result["best"].ids, (expected,))

    def test_powertrain_objectives_differ_deterministically(self):
        budget = optimize(self.measures, mode="budget", budget=300000)["best"]
        target = optimize(self.measures, mode="target", target=45, budget=300000)["best"]
        self.assertEqual((budget.ids, budget.abatement_t, budget.net_cost), (("bev-update",), D(85), D(-5000)))
        self.assertEqual((target.ids, target.abatement_t, target.net_cost), (("hev-update",), D(45), D(-20000)))
        self.assertEqual(optimize(list(reversed(self.measures)), mode="target", target=45, budget=300000)["best"], target)

    def test_powertrain_and_baseline_provenance_exported(self):
        result = optimize(self.measures, mode="budget", budget=300000)
        data = report_dict(result, self.measures)
        row = data["best"]["selected_measures"][0]
        self.assertEqual(row["powertrain"], "BEV")
        self.assertEqual(row["baseline_powertrain"], "ICE")
        self.assertEqual(row["vehicle_count"], "10")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "selected.csv"
            selected_csv(path, result["best"], self.measures)
            with path.open(encoding="utf-8-sig", newline="") as handle:
                row = next(csv.DictReader(handle))
            self.assertEqual(row["powertrain"], "BEV")
            self.assertEqual(row["energy_boundary"], "manufacturing+use-phase")


if __name__ == "__main__":
    unittest.main()
