import copy
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal as D

from abatement_budget import InputError, load_measures, optimize
from abatement_budget.core import emissions_accounting
from abatement_budget.exports import report_dict, selected_csv


ROOT = Path(__file__).resolve().parents[1]


class LifecycleScopeTests(unittest.TestCase):
    def setUp(self):
        self.us = load_measures(ROOT / "examples/lifecycle-us.csv")

    def test_complete_us_and_cn_four_powertrain_objectives(self):
        for market, cap, target_cost in [("us", 150000, -20000), ("cn", 300000, -30000)]:
            rows = load_measures(ROOT / f"examples/lifecycle-{market}.csv")
            self.assertEqual({r.metadata["powertrain"] for r in rows}, {"ICE", "BEV", "HEV", "PHEV"})
            budget = optimize(rows, mode="budget", budget=cap)
            target = optimize(rows, mode="target", target=100, budget=cap)
            self.assertEqual(budget["best"].ids, (f"life-{market}-bev",))
            self.assertEqual(budget["best"].abatement_t, 180)
            self.assertEqual(target["best"].ids, (f"life-{market}-hev",))
            self.assertEqual(target["best"].net_cost, target_cost)

    def test_actual_crossover_lifecycle_export_contract(self):
        rows = load_measures(ROOT / "examples/imported-lifecycle-fleet.csv")
        self.assertEqual(len(rows), 1)
        imported = rows[0]
        self.assertEqual(imported.abatement_t, D("196.5"))
        self.assertEqual(imported.metadata["scenario_id"], "us-lifecycle-ice-vs-bev")
        self.assertEqual(imported.metadata["vehicle_count"], "10")
        self.assertEqual(imported.metadata["evaluation_years"], "15")
        self.assertEqual(imported.metadata["currency"], "USD")
        self.assertEqual(imported.metadata["currency_year"], "2024")
        self.assertEqual(imported.metadata["lifetime_km"], "200000")
        result = optimize(rows, mode="budget", budget=10000)
        self.assertEqual(result["best"].abatement_t, D("196.5"))
        self.assertEqual(result["best"].net_cost, -5000)
        self.assertEqual(result["emissions_accounting"]["lifecycle_coverage"], "complete")

    def test_lifecycle_cost_breakdowns_are_already_in_net_cost(self):
        for market in ("us", "cn"):
            for row in load_measures(ROOT / f"examples/lifecycle-{market}.csv"):
                md = row.metadata
                upfront = sum(D(md[k]) for k in ("cost_vehicle_acquisition", "cost_distribution", "cost_charging_infrastructure"))
                total = upfront + sum(D(md[k]) for k in ("cost_energy_use", "cost_maintenance", "cost_replacements", "cost_end_of_life")) - D(md["cost_residual_value_change"])
                self.assertEqual(upfront, row.upfront_cost)
                self.assertEqual(total, row.net_cost)

    def test_partial_or_empty_scope_rejected(self):
        for field in ("emissions_basis", "lifecycle_boundary_id", "lifecycle_allocation_method",
                      "lifecycle_energy_factor_scope", "lifecycle_coverage"):
            for missing in (False, True):
                rows = copy.deepcopy(self.us)
                if missing:
                    del rows[0].metadata[field]
                else:
                    rows[0].metadata[field] = ""
                with self.subTest(field=field, missing=missing), self.assertRaises(InputError) as caught:
                    optimize(rows, mode="budget", budget=150000)
                self.assertIn(field, str(caught.exception))

    def test_lifecycle_without_common_monetary_or_period_basis_is_rejected(self):
        for field in ("currency", "currency_year", "evaluation_years"):
            rows = copy.deepcopy(self.us)
            for row in rows:
                del row.metadata[field]
            with self.subTest(field=field), self.assertRaises(InputError) as caught:
                optimize(rows, mode="budget", budget=150000)
            self.assertIn(field, str(caught.exception))

    def test_mixed_boundary_allocation_energy_scope_or_basis_rejected(self):
        cases = {"lifecycle_boundary_id": "another-scope", "lifecycle_allocation_method": "avoided_burden",
                 "lifecycle_energy_factor_scope": "split", "emissions_basis": "operational"}
        for field, changed in cases.items():
            rows = copy.deepcopy(self.us)
            rows[0].metadata[field] = changed
            if field == "emissions_basis":
                rows[0].metadata["lifecycle_allocation_method"] = "not_applicable"
            with self.subTest(field=field), self.assertRaises(InputError) as caught:
                optimize(rows, mode="budget", budget=150000)
            self.assertIn(field, str(caught.exception))

    def test_incomplete_or_truncated_inventory_cannot_claim_full_lifecycle(self):
        for coverage in ("incomplete", "truncated", "observation_period"):
            rows = copy.deepcopy(self.us)
            for row in rows:
                row.metadata["lifecycle_coverage"] = coverage
            with self.subTest(coverage=coverage), self.assertRaises(InputError) as caught:
                optimize(rows, mode="budget", budget=150000)
            self.assertIn("truncated", caught.exception.localized("en"))
        rows = copy.deepcopy(self.us)
        for row in rows:
            row.metadata["emissions_basis"] = "observation_period"
        with self.assertRaises(InputError):
            optimize(rows, mode="budget", budget=150000)

    def test_invalid_scope_enums_and_lifetime_rejected(self):
        for key, value in [("lifecycle_allocation_method", "unknown"), ("lifecycle_energy_factor_scope", "tailpipe"),
                           ("lifetime_km", "0"), ("lifetime_km", "NaN")]:
            rows = copy.deepcopy(self.us)
            rows[0].metadata[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(InputError):
                optimize(rows, mode="budget", budget=150000)

    def test_independent_fleet_lifetimes_may_differ_period_and_currency_must_match(self):
        rows = copy.deepcopy(self.us[:2])
        rows[0].metadata["lifetime_km"] = "150000"
        rows[0] = type(rows[0])(rows[0].id, "another-fleet", rows[0].name, rows[0].upfront_cost,
                               rows[0].net_cost, rows[0].abatement_t, rows[0].metadata)
        self.assertEqual(optimize(rows, mode="budget", budget=150000)["best"].abatement_t, 150)
        for field, value in (("evaluation_years", "5"), ("currency", "CNY")):
            changed = copy.deepcopy(rows)
            changed[0].metadata[field] = value
            with self.subTest(field=field), self.assertRaises(InputError):
                optimize(changed, mode="budget", budget=150000)

    def test_legacy_omitted_fields_supported_but_mixing_with_declared_rejected(self):
        legacy = load_measures(ROOT / "examples/us-fleet.csv")
        self.assertFalse(optimize(legacy, mode="budget", budget=150000)["emissions_accounting"]["declared"])
        # Same period/currency isolates the actual lifecycle metadata rejection.
        rows = copy.deepcopy(self.us[:1])
        extra = copy.deepcopy(legacy[0])
        extra.metadata["evaluation_years"] = "15"
        with self.assertRaisesRegex(InputError, "emissions_basis"):
            optimize([*rows, extra], mode="budget", budget=150000)
        extra = copy.deepcopy(legacy[0])
        extra.metadata["lifecycle_coverage"] = ""
        with self.assertRaisesRegex(InputError, "emissions_basis"):
            optimize([extra], mode="budget", budget=150000)

    def test_declared_operational_scope_remains_separate_and_explicit(self):
        rows = copy.deepcopy(self.us)
        for row in rows:
            row.metadata.update(emissions_basis="operational", lifecycle_boundary_id="use-phase-wtw-v1",
                                lifecycle_allocation_method="not_applicable")
        self.assertEqual(emissions_accounting(rows)["emissions_basis"], "operational")

    def test_json_csv_and_bilingual_chart_include_scope_and_source(self):
        result = optimize(self.us, mode="budget", budget=150000)
        report = report_dict(result, self.us, language="en")
        accounting = report["emissions_accounting"]
        self.assertTrue(accounting["declared"])
        self.assertEqual(accounting["lifecycle_boundary_id"], "vehicle-fuel-cradle-to-grave-v1")
        self.assertIn("cradle-to-grave", accounting["label"])
        self.assertTrue(accounting["source_references"][0]["source"])
        for language in ("zh", "en"):
            with tempfile.TemporaryDirectory() as temp:
                run = subprocess.run([sys.executable, "-m", "abatement_budget", "--lang", language, "budget",
                                      str(ROOT / "examples/lifecycle-us.csv"), "--budget", "150000", "--output-dir", temp],
                                     capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, 0, run.stderr)
                svg = (Path(temp) / "budget-curve.svg").read_text(encoding="utf-8")
                self.assertIn("vehicle-fuel-cradle-to-grave-v1", svg)
                self.assertIn("Original synthetic whole-life fleet assumptions", svg)
                self.assertIn("cutoff", svg)
                with (Path(temp) / "selected.csv").open(encoding="utf-8-sig", newline="") as handle:
                    selected = next(csv.DictReader(handle))
                self.assertEqual(selected["emissions_basis"], "cradle_to_grave")
                self.assertEqual(selected["lifecycle_coverage"], "complete")
                self.assertEqual(selected["cost_replacements"], "25000")

    def test_missing_whole_measure_cost_is_not_inferred_from_components(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "missing.csv"
            text = (ROOT / "examples/lifecycle-us.csv").read_text(encoding="utf-8")
            path.write_text(text.replace("50000,-5000,50", "50000,,50"), encoding="utf-8")
            with self.assertRaisesRegex(InputError, "net_cost"):
                load_measures(path)


if __name__ == "__main__":
    unittest.main()
