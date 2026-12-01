import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from abatement_budget import InputError, StateLimitError, load_measures, optimize, frontier, localize_error
from abatement_budget.exports import report_dict


ROOT = Path(__file__).resolve().parents[1]
CHINESE = re.compile(r"[\u3400-\u9fff]")


class EnglishUsTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "abatement_budget", "--lang", "en", *args],
                              capture_output=True, text=True, encoding="utf-8")

    def assert_english(self, text):
        self.assertIsNone(CHINESE.search(text), text)

    def test_english_help(self):
        run = self.run_cli("--help")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("metric tonnes", run.stdout)
        self.assertIn("upfront spending", run.stdout)
        self.assert_english(run.stdout)

    def test_english_validation_and_missing_file_errors(self):
        for args in [("budget", str(ROOT / "examples/us-fleet.csv"), "--budget", "-1"),
                     ("budget", str(ROOT / "examples/absent.csv"), "--budget", "1")]:
            with self.subTest(args=args):
                run = self.run_cli(*args)
                self.assertEqual(run.returncode, 1)
                self.assertIn("Error:", run.stderr)
                self.assert_english(run.stderr)

    def test_english_infeasibility_report(self):
        with tempfile.TemporaryDirectory() as temp:
            run = self.run_cli("target", str(ROOT / "examples/us-fleet.csv"), "--target", "1000",
                               "--budget", "150000", "--output-dir", temp)
            self.assertEqual(run.returncode, 2, run.stderr)
            data = json.loads(run.stdout)
            self.assertFalse(data["feasible"])
            self.assertEqual(data["max_achievable_abatement_t"], 75)
            self.assertIn("target exceeds", data["reason"])
            self.assert_english(run.stdout)

    def test_usd_whole_fleet_reports_and_four_powertrains(self):
        measures = load_measures(ROOT / "examples/us-fleet.csv")
        self.assertEqual({m.metadata["powertrain"] for m in measures}, {"ICE", "BEV", "HEV", "PHEV"})
        for budget, expected in [(50000, "us-ice"), (80000, "us-hev"), (110000, "us-phev"), (150000, "us-bev")]:
            self.assertEqual(optimize(measures, mode="budget", budget=budget)["best"].ids, (expected,))
        for mode, expected_id, expected_t, expected_cost in [("budget", "us-bev", 75, -3000),
                                                            ("target", "us-hev", 40, -12000)]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                command = [mode, str(ROOT / "examples/us-fleet.csv"), "--budget", "150000", "--output-dir", temp]
                if mode == "target":
                    command.extend(["--target", "40"])
                run = self.run_cli(*command)
                self.assertEqual(run.returncode, 0, run.stderr)
                data = json.loads(run.stdout)
                self.assertEqual(data["best"]["selected_ids"], [expected_id])
                self.assertEqual(data["best"]["abatement_t"], expected_t)
                self.assertEqual(data["best"]["net_cost"], expected_cost)
                self.assertEqual(data["currency"], "USD")
                self.assertEqual(data["currency_year"], "2024")
                self.assertEqual(data["best"]["selected_measures"][0]["vehicle_count"], "10")
                self.assertEqual(data["units"]["abatement"], "t CO2e")
                self.assertIn("1000 kg", " ".join(data["assumptions"]))
                self.assert_english(run.stdout)
                svg = (Path(temp) / "budget-curve.svg").read_text(encoding="utf-8")
                self.assertIn("metric tonnes", svg)
                self.assertIn("USD", svg)
                self.assert_english(svg)

    def test_mixed_currency_and_dollar_year_rejected_in_english(self):
        measures = load_measures(ROOT / "examples/us-fleet.csv")
        for key, changed in [("currency", "CNY"), ("currency_year", "2025")]:
            rows = copy.deepcopy(measures)
            rows[0].metadata[key] = changed
            with self.subTest(field=key), self.assertRaises(InputError) as caught:
                optimize(rows, mode="budget", budget=150000)
            message = caught.exception.localized("en")
            self.assertIn("same complete basis", message)
            self.assert_english(message)

    def test_api_error_and_report_localization(self):
        measures = load_measures(ROOT / "examples/us-fleet.csv")
        with self.assertRaises(InputError) as caught:
            optimize(measures, mode="budget", budget=-1)
        self.assertIn("must not be negative", localize_error(caught.exception, "en"))
        self.assertIn("不得", str(caught.exception))  # Default API stays compatible.
        with self.assertRaises(StateLimitError) as caught_limit:
            frontier(measures, max_states=1)
        self.assert_english(caught_limit.exception.localized("en"))
        result = optimize(measures, mode="target", budget=150000, target=1000)
        self.assert_english(json.dumps(report_dict(result, measures, language="en"), ensure_ascii=False))

    def test_english_and_default_preserve_numeric_schema(self):
        measures = load_measures(ROOT / "examples/us-fleet.csv")
        result = optimize(measures, mode="budget", budget=150000)
        zh = report_dict(result, measures)
        en = report_dict(result, measures, language="en")
        self.assertEqual(set(zh), set(en))
        for key in set(zh) - {"assumptions", "reason", "emissions_accounting"}:
            self.assertEqual(zh[key], en[key], key)
        self.assertEqual({k: v for k, v in zh["emissions_accounting"].items() if k != "label"},
                         {k: v for k, v in en["emissions_accounting"].items() if k != "label"})


if __name__ == "__main__":
    unittest.main()
