# Whole-life measures and comparable decision boundaries

[中文](lifecycle.md) · [English README](../README.en.md) · version 0.3.0

The optimizer compares **already assessed whole-measure abatement and costs**. It does not construct an inventory, manufacture missing values, certify an LCA, or calculate vehicle/battery prices. Use the vehicle tools upstream to assess emissions; retain their inventory JSON beside the fleet CSV.

## The five-field accounting contract

When any `emissions_basis`, `lifecycle_*`, or `lifetime_km` column is declared, every input row across all files must supply these five nonempty fields:

| Field | Accepted values / meaning |
|---|---|
| `emissions_basis` | `cradle_to_grave` or explicitly separate `operational` |
| `lifecycle_boundary_id` | Shared, nonempty inventory boundary identifier |
| `lifecycle_allocation_method` | `cutoff` or `avoided_burden` for cradle-to-grave; `not_applicable` for operational |
| `lifecycle_energy_factor_scope` | `well_to_wheel` or `split` |
| `lifecycle_coverage` | Exactly `complete` under the declared scope |

All five values must match across the combined list. Currency, currency year and evaluation years must also be supplied for every declared-lifecycle measure; an unknown common period or monetary basis cannot establish comparability. Different boundaries, recycling allocation methods, energy-factor scopes, operational-only measures and full-lifecycle measures cannot be mixed. `incomplete`, `truncated`, `observation_period`, blank columns and a partially populated accounting block are rejected. An observation period cannot be relabeled as a complete vehicle lifetime.

`well_to_wheel` means upstream energy and vehicle operation were counted once in the upstream assessment. `split` means those parts were supplied and combined explicitly upstream. This optimizer receives the resulting total; it must not add another fuel-cycle or operation term.

`lifetime_km` is optional positive provenance and is not an equality constraint: independent passenger and freight fleets can have different vehicle lifetimes. All measures still require the same evaluation period, currency and currency year when those fields are supplied. Within mutually exclusive alternatives, ensure the same transport service and fleet definition before exporting; the optimizer cannot infer functional equivalence or detect overlapping effects from totals alone.

Legacy files with **all lifecycle fields omitted** remain supported and are labeled **basis not declared**, not automatically promoted to cradle-to-grave accounting. Once any row declares the new contract, an unclassified legacy row cannot be merged into that run. Empty lifecycle columns count as a declaration, so omit the entire block for a legacy input.

## Sources and coverage in reports

`summary.json` adds an `emissions_accounting` object containing the common fields, declaration status, per-measure lifetime distances and `source_references`. Optional `lifecycle_source` or `source` text is retained; otherwise the scenario ID is shown as the upstream source link. Selected-measure JSON and CSV retain every metadata column. SVG charts show the basis, boundary, allocation, energy scope, coverage and source/scenario references in the requested language.

“Complete” is an input assertion **under the declared boundary and exclusions**, not an ISO verification claim. Preserve upstream exclusions and all material, assembly, battery, delivery, energy, maintenance, replacement and end-of-life inventory entries. A CSV label alone cannot establish that an inventory is scientifically complete.

## Whole-life cost is supplied once

`upfront_cost` is the entire measure's initial cash requirement. `net_cost` is its entire undiscounted incremental lifetime cost, **including upfront_cost**, in one currency year. A negative value means savings versus the common baseline. Neither the optimizer nor the lifecycle metadata adds upfront spending a second time. Future savings never increase the upfront budget.

The lifecycle examples disclose these optional audit columns:

| Column | Treatment in the example's supplied net cost |
|---|---|
| `cost_vehicle_acquisition` | Includes the vehicle purchase expense associated with production; do not add factory manufacturing cost again |
| `cost_distribution` | Initial delivery expense |
| `cost_charging_infrastructure` | Initial required charging equipment expense |
| `cost_energy_use` | Lifetime incremental fuel and purchased electricity expense; can be negative savings |
| `cost_maintenance` | Incremental maintenance expense |
| `cost_replacements` | Explicit battery/component replacement expense, counted once |
| `cost_end_of_life` | Monetary processing/disposal expense |
| `cost_residual_value_change` | Incremental monetary residual benefit, subtracted once |

The first three sum to upfront cost. Net cost equals their sum plus energy, maintenance, replacements and end-of-life expense, minus monetary residual benefit. The rows already contain the resulting `net_cost`; these audit columns are **not** used to fill a blank total. A missing or nonnumeric `net_cost` is rejected even when component columns are present. Component columns do not replace a documented whole-measure cost assessment.

Recycling carbon credit (`recycling_credit_kg` upstream) affects emissions. Monetary residual value affects cost. Do not convert a carbon credit into money or subtract resale value from emissions. Under `cutoff`, upstream carbon recycling credit must be explicitly zero; under `avoided_burden`, upstream credit is subtracted once at actual end of life. The budget tool verifies the allocation label, not the underlying inventory arithmetic. Do not also add replacement costs if a maintenance quote already includes them.

## China and US examples

`examples/lifecycle-us.csv` and `examples/lifecycle-cn.csv` each contain ICE, BEV, HEV and PHEV alternatives for the same 10-vehicle passenger fleet over 15 years, 300,000 km per vehicle. Every figure is an original **synthetic scenario assumption**, including zero entries; no row is a real quote, GREET model output, measured lifecycle fact or market-wide prediction. US costs are 2024 USD; China costs are independent 2025 CNY assumptions, not currency conversions.

```bash
python -m abatement_budget --lang en budget examples/lifecycle-us.csv --budget 150000 --output-dir results/lifecycle-us-budget
python -m abatement_budget --lang en target examples/lifecycle-us.csv --target 100 --budget 150000 --output-dir results/lifecycle-us-target
python -m abatement_budget --lang zh budget examples/lifecycle-cn.csv --budget 300000 --output-dir results/lifecycle-cn-budget
python -m abatement_budget --lang zh target examples/lifecycle-cn.csv --target 100 --budget 300000 --output-dir results/lifecycle-cn-target
```

| Run | Choice | Whole-fleet metric tonnes CO₂e | Whole-life net cost |
|---|---|---:|---:|
| US budget USD 150,000 | BEV | 180 | −10,000 USD |
| US target 100 tonnes, same cap | HEV | 100 | −20,000 USD |
| China budget CNY 300,000 | BEV | 180 | −10,000 CNY |
| China target 100 tonnes, same cap | HEV | 100 | −30,000 CNY |

Complete expected reports are in `examples/expected-lifecycle-{us,cn}-{budget,target}`. Carbon remains undiscounted and measured in metric tonnes (1 tonne = 1,000 kg), never US short tons. Different powertrains' batteries and replacements must be assessed separately upstream; the synthetic example cost components are explicit assumptions rather than an assumption of identical battery requirements.

## Actual upstream CSV integration fixture

`examples/imported-lifecycle-fleet.csv` is the unchanged fleet CSV generated by the v0.3 `vehicle-carbon-crossover` CLI from its [US lifecycle BEV scenario](https://github.com/robinlee0039-a11y/vehicle-carbon-crossover/blob/main/examples/lifecycle/us-ice-vs-bev.json). It records 19,650 kg net abatement per vehicle × 10 / 1,000 = **196.5 metric tonnes**, 15 years, USD/2024, 200,000 km, and all five lifecycle fields. The upstream example's supplied whole-measure costs are USD 10,000 upfront and −5,000 net; they remain synthetic user assumptions.

```bash
python -m abatement_budget --lang en budget examples/imported-lifecycle-fleet.csv --budget 10000 --output-dir results/imported-lifecycle
```

The loader/optimizer regression checks the actual exported field contract, whole-fleet units, source scene linkage, period, currency and full coverage without multiplying vehicle count again. This bundled fixture keeps the budget repository independently runnable; regenerating it requires the separate crossover project.
