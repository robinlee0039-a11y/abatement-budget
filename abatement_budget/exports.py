"""Auditable CSV, JSON and portable SVG reports."""
from __future__ import annotations

import csv
import json
from decimal import Decimal
from html import escape
from pathlib import Path
import textwrap

from .core import Plan, rank_key
from .i18n import localize_error


def plain(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def measure_dict(item):
    return {"id": item.id, "group": item.group, "name": item.name,
            "upfront_cost": item.upfront_cost, "net_cost": item.net_cost,
            "abatement_t": item.abatement_t, **item.metadata}


def plan_dict(plan: Plan, measures, budget):
    lookup = {m.id: m for m in measures}
    return {"selected_ids": list(plan.ids),
            "selected_measures": [measure_dict(lookup[i]) for i in plan.ids],
            "upfront_cost": plan.upfront_cost,
            "budget_remaining": budget - plan.upfront_cost if budget is not None else None,
            "net_cost": plan.net_cost, "abatement_t": plan.abatement_t,
            "cost_per_t": plan.net_cost / plan.abatement_t if plan.abatement_t else None}


def report_dict(result, measures, alternatives=5, *, language="zh"):
    keys = ("mode", "budget", "target_t", "feasible", "reason", "currency", "currency_year",
            "evaluation_years", "max_achievable_abatement_t")
    report = plain({"schema_version": 1, **{k: result[k] for k in keys},
                  "units": {"abatement": "t CO2e", "cost": result["currency"],
                            "cost_per_t": f'{result["currency"]}/t CO2e'},
                  "method": "exact Decimal 3D Pareto dynamic programming",
                  "pareto_state_count": len(result["frontier"]),
                  "best": plan_dict(result["best"], measures, result["budget"]) if result["best"] else None,
                  "alternatives": [plan_dict(p, measures, result["budget"])
                                   for p in result["alternatives"][:alternatives]],
                  "assumptions": ["Across-group effects are additive; at most one measure per group.",
                                  "Net cost includes upfront cost. Future savings never offset upfront budget.",
                                  "Alternatives are non-dominated states, not every feasible subset.",
                                  "Amounts are undiscounted in one currency year; no automatic currency conversion."]})
    report["reason"] = localize_error(result["reason"], language)
    report["emissions_accounting"] = dict(result["emissions_accounting"])
    report["emissions_accounting"]["label"] = accounting_lines(result["emissions_accounting"], language)[0]
    if language == "en":
        report["assumptions"].append("t CO2e always means metric tonnes (1 t = 1000 kg), never US short tons.")
        report["assumptions"].append("Lifecycle completeness is an input declaration under its stated boundary, not independent inventory verification. Costs are supplied whole-measure totals; no missing vehicle or replacement costs are inferred.")
    else:
        report["assumptions"].append("生命周期完整性仅指输入声明范围，不代表独立盘查认证；整项成本由输入提供，不推算缺失车辆或更换成本。")
    return report


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _safe_text(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def selected_csv(path, plan, measures):
    rows = [measure_dict(m) for m in measures if plan is not None and m.id in plan.ids]
    base = ["id", "group", "name", "upfront_cost", "net_cost", "abatement_t",
            "scenario_id", "vehicle_count", "evaluation_years", "currency"]
    fields = base + sorted({key for row in rows for key in row} - set(base))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: value if isinstance(value, Decimal) else _safe_text(value)
                             for key, value in row.items()})


def budget_curve(plans, maximum):
    # Include every breakpoint: a sparse regular grid can hide a true optimum.
    budgets = sorted({Decimal(0), maximum, *(p.upfront_cost for p in plans if p.upfront_cost <= maximum)})
    result = []
    for budget in budgets:
        best = min((p for p in plans if p.upfront_cost <= budget), key=lambda p: rank_key(p, "budget"))
        result.append({"budget": budget, "max_abatement_t": best.abatement_t,
                       "upfront_cost": best.upfront_cost, "net_cost": best.net_cost,
                       "selected_ids": "|".join(best.ids)})
    return result


def write_curve_csv(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def accounting_lines(accounting, language="zh"):
    """Human labels for scope and source links, including unclassified legacy data."""
    english = language == "en"
    if not accounting or not accounting.get("declared"):
        first = "Emissions basis: not declared (legacy input); no full-lifecycle claim" if english else "排放口径：旧格式未声明；不据此声称完整生命周期减排"
        second = "Boundary / allocation / energy scope: not declared" if english else "边界 / 回收分配 / 能源因子范围：未声明"
    else:
        basis = accounting["emissions_basis"]
        basis_label = ("cradle-to-grave" if basis == "cradle_to_grave" else "operational") if english else ("从摇篮到坟墓" if basis == "cradle_to_grave" else "运行阶段")
        first = f"Emissions basis: {basis_label}; coverage complete under declared scope" if english else f"排放口径：{basis_label}；声明范围内完整"
        second = (("Boundary: " if english else "边界：") + accounting["lifecycle_boundary_id"]
                  + (" | Allocation: " if english else " | 回收分配：") + accounting["lifecycle_allocation_method"]
                  + (" | Energy: " if english else " | 能源范围：") + accounting["lifecycle_energy_factor_scope"])
    references = accounting.get("source_references", []) if accounting else []
    sources = list(dict.fromkeys(ref.get("source") or ref.get("scenario_id") or ref["measure_id"] for ref in references))
    third = ("Sources / scenario links: " if english else "来源 / 场景关联：") + ("; ".join(sources) or ("not provided" if english else "未提供"))
    return [first, second, third]


def write_curve_svg(path, rows, currency, period, *, language="zh", accounting=None):
    english = language == "en"
    title = "Find more abatement within your budget" if english else "同一笔预算，找到更多减排"
    alt = "Upfront spending cap and maximum cumulative abatement" if english else "预算上限与最大可达减排量阶梯图"
    subtitle = (f"Maximum cumulative abatement · {period or 'unspecified'}-year evaluation · {currency}"
                if english else f"最大累计减排 · {period or '未指定'} 年评价期 · 金额单位 {currency}")
    y_label = "Abatement / metric tonnes CO2e" if english else "累计减排 / t CO₂e"
    x_label = f"Upfront spending cap / {currency}" if english else "前期预算上限"
    footer = ("One option per group · Future savings do not offset upfront spending · 1 tonne = 1000 kg"
              if english else "输入措施清单 · 每个互斥组最多选一项 · 未来节省不抵扣前期预算")
    scope_lines = [line for paragraph in accounting_lines(accounting, language)
                   for line in textwrap.wrap(paragraph, width=105 if english else 70)]
    width, height, left, top, plot_w, plot_h = 1000, 630 + 22 * len(scope_lines), 96, 148, 820, 350
    xmax = max(float(r["budget"]) for r in rows) or 1
    ymax = max(float(r["max_abatement_t"]) for r in rows) * 1.15 or 1
    x = lambda v: left + float(v) / xmax * plot_w
    y = lambda v: top + plot_h - float(v) / ymax * plot_h
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(alt)}">',
             f'<rect width="1000" height="{height}" fill="#f4f7f5"/>',
             '<style>text{font-family:Arial,"Microsoft YaHei",sans-serif;fill:#173d32}.title{font-size:30px;font-weight:700}.label{font-size:15px}.small{font-size:13px}</style>',
             '<text x="96" y="57" class="small" fill="#34775f">ABATEMENT BUDGET / EXACT OPTIMIZATION</text>',
             f'<text x="96" y="101" class="title">{escape(title)}</text>',
             f'<text x="96" y="128" class="label">{escape(subtitle)}</text>']
    for i in range(6):
        val = ymax * i / 5
        yy = y(val)
        parts += [f'<path d="M {left} {yy:.2f} H {left+plot_w}" stroke="#d6e3dc"/>',
                  f'<text x="{left-15}" y="{yy+5:.2f}" text-anchor="end" class="small">{val:.1f}</text>']
        valx = xmax * i / 5
        parts.append(f'<text x="{x(valx):.2f}" y="{top+plot_h+26}" text-anchor="middle" class="small">{valx:,.0f}</text>')
    path_data = f'M {x(rows[0]["budget"]):.2f} {y(rows[0]["max_abatement_t"]):.2f}'
    for row in rows[1:]:
        path_data += f' H {x(row["budget"]):.2f} V {y(row["max_abatement_t"]):.2f}'
    parts.append(f'<path d="{path_data}" fill="none" stroke="#187459" stroke-width="4"/>')
    for row in rows:
        tooltip = (f'Budget {row["budget"]}; maximum abatement {row["max_abatement_t"]} metric tonnes CO2e; {row["selected_ids"]}'
                   if english else f'预算 {row["budget"]}；最大减排 {row["max_abatement_t"]} t CO2e；{row["selected_ids"]}')
        parts.append(f'<circle cx="{x(row["budget"]):.2f}" cy="{y(row["max_abatement_t"]):.2f}" r="4" fill="#187459"><title>{escape(tooltip)}</title></circle>')
    parts += [f'<text x="22" y="325" transform="rotate(-90 22 325)" text-anchor="middle" class="label">{escape(y_label)}</text>',
              f'<text x="506" y="554" text-anchor="middle" class="label">{escape(x_label)}</text>',
              f'<text x="96" y="588" class="small">{escape(footer)}</text>']
    for index, line in enumerate(scope_lines):
        parts.append(f'<text x="96" y="{626 + index * 22}" class="small">{escape(line)}</text>')
    parts.append('</svg>')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(parts), encoding="utf-8")
