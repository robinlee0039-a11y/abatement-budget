"""Decimal-valued multiple-choice knapsack with an exact 3D Pareto frontier.

Dominance is conservative for both objectives: no larger upfront cost,
no larger net cost, and no smaller abatement. No input is rounded to an
integer grid. State limits raise an error rather than returning an approximation.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Iterable

from .i18n import localize_error

D = Decimal
ZERO = D(0)
LIFECYCLE_FIELDS = ("emissions_basis", "lifecycle_boundary_id", "lifecycle_allocation_method",
                    "lifecycle_energy_factor_scope", "lifecycle_coverage")


class InputError(ValueError):
    """A contextual validation error in a measure or query."""

    def localized(self, language="zh"):
        return localize_error(self, language)


class StateLimitError(RuntimeError):
    """Exact search exceeded a caller-specified resource limit."""

    def localized(self, language="zh"):
        return localize_error(self, language)


def number(value, label: str, *, nonnegative=False, positive=False) -> Decimal:
    try:
        result = D(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise InputError(f"{label}: 必须是有限数字") from None
    if not result.is_finite():
        raise InputError(f"{label}: 必须是有限数字")
    if nonnegative and result < 0:
        raise InputError(f"{label}: 不得为负数")
    if positive and result <= 0:
        raise InputError(f"{label}: 必须大于零")
    # Search uses a wider local decimal context when it adds these values.
    if abs(result) >= D("1e15") or result.as_tuple().exponent < -8:
        raise InputError(f"{label}: 绝对值需小于 10^15，最多 8 位小数")
    return result


@dataclass(frozen=True)
class Measure:
    id: str
    group: str
    name: str
    upfront_cost: Decimal
    net_cost: Decimal
    abatement_t: Decimal
    metadata: dict[str, str] = field(default_factory=dict, compare=False, hash=False)

    @classmethod
    def from_row(cls, row: dict, label: str = "measure") -> "Measure":
        strings = {}
        for key in ("id", "group", "name"):
            value = str(row.get(key) or "").strip()
            if not value:
                raise InputError(f"{label}.{key}: 不得为空")
            strings[key] = value
        metadata = {str(k): str(v).strip() for k, v in row.items()
                    if k not in {"id", "group", "name", "upfront_cost", "net_cost", "abatement_t"}
                    and k is not None and v is not None}
        if metadata.get("evaluation_years"):
            number(metadata["evaluation_years"], f"{label}.evaluation_years", positive=True)
        if metadata.get("vehicle_count"):
            count = number(metadata["vehicle_count"], f"{label}.vehicle_count", positive=True)
            if count != count.to_integral_value():
                raise InputError(f"{label}.vehicle_count: 必须为正整数")
        return cls(**strings,
                   upfront_cost=number(row.get("upfront_cost"), f"{label}.upfront_cost", nonnegative=True),
                   net_cost=number(row.get("net_cost"), f"{label}.net_cost"),
                   abatement_t=number(row.get("abatement_t"), f"{label}.abatement_t", nonnegative=True),
                   metadata=metadata)


def emissions_accounting(measures: Iterable[Measure]) -> dict:
    """Validate declared accounting metadata without reconstructing an LCA.

    Legacy measures with every lifecycle field omitted remain unclassified.
    Once a lifecycle/basis header is declared, every row must supply all five
    compatibility keys. Lifetime distances are provenance, not a grouping key.
    """
    items = list(measures)
    declared = any(key == "emissions_basis" or key == "lifetime_km" or key.startswith("lifecycle_")
                   for item in items for key in item.metadata)
    references = [{"measure_id": item.id, "scenario_id": item.metadata.get("scenario_id") or item.id,
                   "source": item.metadata.get("lifecycle_source") or item.metadata.get("source") or None}
                  for item in items]
    result = {"declared": declared, **{key: None for key in LIFECYCLE_FIELDS},
              "source_references": references,
              "lifetime_km_by_measure": {item.id: item.metadata["lifetime_km"] for item in items
                                          if item.metadata.get("lifetime_km")}}
    if not declared:
        return result
    for item in items:
        for key in LIFECYCLE_FIELDS:
            value = item.metadata.get(key)
            if not isinstance(value, str) or not value.strip():
                raise InputError(f"{item.id}.{key}: 声明生命周期口径后，所有行必须完整填写五项口径字段")
        for key in ("currency", "currency_year", "evaluation_years"):
            if not item.metadata.get(key):
                raise InputError(f"{item.id}.{key}: 声明生命周期口径后必须提供币种、币值年和评价年数")
        basis = item.metadata["emissions_basis"]
        if basis not in {"operational", "cradle_to_grave"}:
            raise InputError(f"{item.id}.emissions_basis: 仅接受 operational 或 cradle_to_grave；不接受观察期作为完整生命周期")
        if item.metadata["lifecycle_coverage"] != "complete":
            raise InputError(f"{item.id}.lifecycle_coverage: 必须为 complete；不接受缺项或截短观察期")
        if item.metadata["lifecycle_energy_factor_scope"] not in {"well_to_wheel", "split"}:
            raise InputError(f"{item.id}.lifecycle_energy_factor_scope: 仅接受 well_to_wheel 或 split")
        allowed_allocation = {"cutoff", "avoided_burden"} if basis == "cradle_to_grave" else {"not_applicable"}
        if item.metadata["lifecycle_allocation_method"] not in allowed_allocation:
            raise InputError(f"{item.id}.lifecycle_allocation_method: 生命周期接受 cutoff 或 avoided_burden；operational 使用 not_applicable")
        if "lifetime_km" in item.metadata:
            number(item.metadata["lifetime_km"], f"{item.id}.lifetime_km", positive=True)
    for key in LIFECYCLE_FIELDS:
        if len({item.metadata[key] for item in items}) != 1:
            raise InputError(f"{key}: 所有措施须使用相同且完整的口径（不可混用或部分缺失）")
        result[key] = items[0].metadata[key]
    return result


def validate_measures(measures: Iterable[Measure]) -> list[Measure]:
    items = list(measures)
    if not items:
        raise InputError("措施清单为空")
    ids = set()
    for item in items:
        if item.id in ids:
            raise InputError(f"重复措施 ID: {item.id}")
        ids.add(item.id)
        for key, nonnegative in (("upfront_cost", True), ("net_cost", False), ("abatement_t", True)):
            number(getattr(item, key), f"{item.id}.{key}", nonnegative=nonnegative)
    # Missing metadata cannot establish comparability: either all omit a field,
    # or every row supplies the same currency and evaluation period.
    for key in ("currency", "evaluation_years", "currency_year"):
        raw = [item.metadata.get(key, "") for item in items]
        normalized = [str(number(v, key, positive=True)) if key != "currency" and v else v for v in raw]
        if key != "currency":
            normalized = [D(v) if v else "" for v in normalized]
        if len(set(normalized)) > 1:
            raise InputError(f"{key}: 所有措施须使用相同且完整的口径（不可混用或部分缺失）")
    emissions_accounting(items)
    return items


def load_measures(paths: str | Path | Iterable[str | Path]) -> list[Measure]:
    if isinstance(paths, (str, Path)):
        paths = [paths]
    result = []
    required = {"id", "group", "name", "upfront_cost", "net_cost", "abatement_t"}
    for path in paths:
        try:
            with Path(path).open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames or not required <= set(reader.fieldnames):
                    raise InputError(f"{path}: 缺少列 {', '.join(sorted(required - set(reader.fieldnames or [])))}")
                if len(reader.fieldnames) != len(set(reader.fieldnames)):
                    raise InputError(f"{path}: 表头列名重复")
                for line, row in enumerate(reader, 2):
                    if None in row or any(v is None for v in row.values()):
                        raise InputError(f"{path}:{line}: 列数与表头不一致")
                    result.append(Measure.from_row(row, f"{path}:{line}"))
        except OSError as exc:
            raise InputError(f"无法读取 {path}: {exc}") from exc
    return validate_measures(result)


@dataclass(frozen=True)
class Plan:
    ids: tuple[str, ...] = ()
    upfront_cost: Decimal = ZERO
    net_cost: Decimal = ZERO
    abatement_t: Decimal = ZERO

    def add(self, measure: Measure) -> "Plan":
        return Plan(tuple(sorted((*self.ids, measure.id))),
                    self.upfront_cost + measure.upfront_cost,
                    self.net_cost + measure.net_cost,
                    self.abatement_t + measure.abatement_t)


def _pareto(candidates: list[Plan], max_states: int) -> list[Plan]:
    # Sorting by upfront, net, -abatement ensures a dominated state never
    # dominates an earlier state. Only earlier accepted states need inspection.
    ordered = sorted(candidates, key=lambda p: (p.upfront_cost, p.net_cost, -p.abatement_t, p.ids))
    # Fenwick prefix maxima answer dominance queries in O(log n), instead of
    # scanning the entire frontier. Sorted upfront costs handle dimension one.
    net_index = {value: i + 1 for i, value in enumerate(sorted({p.net_cost for p in ordered}))}
    tree = [None] * (len(net_index) + 1)
    kept = []
    for plan in ordered:
        pos = net_index[plan.net_cost]
        best = None
        while pos:
            if tree[pos] is not None:
                best = tree[pos] if best is None else max(best, tree[pos])
            pos -= pos & -pos
        if best is not None and best >= plan.abatement_t:
            continue
        kept.append(plan)
        if len(kept) > max_states:
            raise StateLimitError(f"精确 Pareto 状态超过 {max_states}；请减少互斥组或明确提高 --max-states")
        pos = net_index[plan.net_cost]
        while pos < len(tree):
            tree[pos] = plan.abatement_t if tree[pos] is None else max(tree[pos], plan.abatement_t)
            pos += pos & -pos
    return kept


def frontier(measures: Iterable[Measure], *, budget=None, max_states: int = 50000,
             max_expansions: int = 2000000) -> list[Plan]:
    items = validate_measures(measures)
    if max_states < 1 or max_expansions < 1:
        raise InputError("状态及扩展上限必须为正整数")
    cap = number(budget, "budget", nonnegative=True) if budget is not None else None
    groups: dict[str, list[Measure]] = {}
    for item in sorted(items, key=lambda m: (m.group, m.id)):
        groups.setdefault(item.group, []).append(item)
    states = [Plan()]
    expanded = 0
    with localcontext() as context:
        context.prec = 60
        for group, choices in groups.items():
            expanded += len(states) * (len(choices) + 1)
            if expanded > max_expansions:
                raise StateLimitError(f"精确搜索在组 {group} 超过扩展上限 {max_expansions}；请减少输入规模或提高 --max-expansions")
            candidates = list(states)  # Skipping a group is always legal.
            for state in states:
                for item in choices:
                    if cap is None or state.upfront_cost + item.upfront_cost <= cap:
                        candidates.append(state.add(item))
            states = _pareto(candidates, max_states)
    return states


def rank_key(plan: Plan, mode: str):
    """Rank retained frontier representatives; ID order is not a global tie rule.

    Metric-equivalent states can have been merged at an earlier group. This
    avoids adding neutral measures solely to obtain a smaller ID tuple.
    """
    if mode == "budget":
        return (-plan.abatement_t, plan.upfront_cost, plan.net_cost, plan.ids)
    if mode == "target":
        return (plan.net_cost, plan.upfront_cost, -plan.abatement_t, plan.ids)
    raise InputError("mode 须为 budget 或 target")


def optimize(measures: Iterable[Measure], *, mode: str, budget=None, target=None,
             max_states=50000, max_expansions=2000000) -> dict:
    items = validate_measures(measures)
    if mode not in {"budget", "target"}:
        raise InputError("mode 须为 budget 或 target")
    if mode == "budget" and budget is None:
        raise InputError("预算模式必须指定 budget")
    cap = number(budget, "budget", nonnegative=True) if budget is not None else None
    goal = number(target, "target", nonnegative=True) if target is not None else None
    if mode == "target" and goal is None:
        raise InputError("目标模式必须指定 target")
    plans = frontier(items, budget=cap, max_states=max_states, max_expansions=max_expansions)
    feasible = [p for p in plans if mode == "budget" or p.abatement_t >= goal]
    feasible.sort(key=lambda p: rank_key(p, mode))
    max_abatement = max(p.abatement_t for p in plans)
    return {"mode": mode, "budget": cap, "target_t": goal,
            "feasible": bool(feasible), "best": feasible[0] if feasible else None,
            "alternatives": feasible[1:], "frontier": plans,
            "max_achievable_abatement_t": max_abatement,
            "reason": None if feasible else "在给定前期预算及互斥约束下，最大可达减排量低于目标",
            "currency": items[0].metadata.get("currency") or "unspecified",
            "evaluation_years": items[0].metadata.get("evaluation_years") or None,
            "currency_year": items[0].metadata.get("currency_year") or None,
            "emissions_accounting": emissions_accounting(items)}
