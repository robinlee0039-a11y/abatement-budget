"""Command-line entry point."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import InputError, StateLimitError, load_measures, number, optimize
from .exports import report_dict, selected_csv, write_json, budget_curve, write_curve_csv, write_curve_svg
from .i18n import localize_error


def main(argv=None):
    # Redirected Windows streams may otherwise inherit a legacy code page,
    # making Chinese JSON and diagnostics fail before callers can read them.
    # Embedded callers may replace streams with StringIO, which has no
    # reconfigure method; leave those in-memory streams alone.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    language_parser = argparse.ArgumentParser(add_help=False)
    language_parser.add_argument("--lang", choices=["zh", "en"], default="zh")
    language = language_parser.parse_known_args(argv)[0].lang
    english = language == "en"
    parser = argparse.ArgumentParser(description="Exact offline fleet carbon-abatement optimizer" if english else "车队减碳预算优化器（精确求解、离线运行）")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="Help, diagnostics and chart language (default: zh)" if english else "帮助、提示及图表语言，默认 zh")
    parser.add_argument("mode", choices=["budget", "target"], help="maximize abatement under budget / minimize net cost to meet a target" if english else "预算最大减排 / 达标最低净成本")
    parser.add_argument("inputs", nargs="+", help="one or more comparable UTF-8 CSVs; globally unique IDs" if english else "一个或多个同口径 UTF-8 CSV；ID 必须全局唯一")
    parser.add_argument("--budget", help="upfront spending cap in input currency; required in budget mode" if english else "前期预算上限；预算模式必填")
    parser.add_argument("--target", help="cumulative abatement target in metric tonnes CO2e; required in target mode" if english else "累计减排目标 t CO2e；目标模式必填")
    parser.add_argument("--output-dir", default="results", help="output directory (default: results)" if english else "结果目录，默认 results")
    parser.add_argument("--alternatives", type=int, default=5, help="maximum number of non-dominated alternative plans" if english else "输出的非支配备选方案数量")
    parser.add_argument("--max-states", type=int, default=50000)
    parser.add_argument("--max-expansions", type=int, default=2000000)
    args = parser.parse_args(argv)
    try:
        if args.alternatives < 0:
            raise InputError("alternatives 不得为负数")
        measures = load_measures(args.inputs)
        result = optimize(measures, mode=args.mode, budget=args.budget, target=args.target,
                          max_states=args.max_states, max_expansions=args.max_expansions)
        data = report_dict(result, measures, args.alternatives, language=language)
        out = Path(args.output_dir)
        write_json(out / "summary.json", data)
        selected_csv(out / "selected.csv", result["best"], measures)
        max_budget = result["budget"]
        if max_budget is None:
            groups = {}
            for measure in measures:
                groups[measure.group] = max(groups.get(measure.group, 0), measure.upfront_cost)
            max_budget = sum(groups.values())
        curve = budget_curve(result["frontier"], max_budget)
        write_curve_csv(out / "budget-curve.csv", curve)
        write_curve_svg(out / "budget-curve.svg", curve, result["currency"], result["evaluation_years"], language=language,
                        accounting=result["emissions_accounting"])
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if result["feasible"] else 2
    except (InputError, StateLimitError, OSError, UnicodeError) as exc:
        print(f"{'Error' if english else '错误'}: {localize_error(exc, language)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
