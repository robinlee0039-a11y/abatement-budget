# CSV and result reference

[中文](fields.md) · [English README](../README.en.md)

Use UTF-8 CSV; a byte-order mark is accepted. One header row, one measure per row. Numeric fields cannot contain currency symbols, thousands separators, NaN or Infinity. Every measure represents **whole-fleet incremental totals over one common evaluation period**.

In v0.3, declaring `emissions_basis`, any `lifecycle_*` field or `lifetime_km` requires all five common fields: `emissions_basis`, `lifecycle_boundary_id`, `lifecycle_allocation_method`, `lifecycle_energy_factor_scope`, `lifecycle_coverage`. Complete lifecycle requires `cradle_to_grave` / `complete`, allocation `cutoff` or `avoided_burden`, and energy scope `well_to_wheel` or `split`. An explicitly separate `operational` basis uses `not_applicable` allocation. Mixing them, missing fields and truncated/incomplete coverage are rejected. Optional positive `lifetime_km` is provenance and may differ across independent fleets. See the [lifecycle contract and cost reference](lifecycle.en.md).

| Field | Unit / type | Requirement |
|---|---|---|
| `id` | Text | Required; globally unique across all input files |
| `group` | Text | Required; at most one selected option per group; skipping is allowed |
| `name` | Text | Required display name; preserved without translation |
| `upfront_cost` | Currency units | Required; entire measure's upfront spending, ≥ 0 |
| `net_cost` | Currency units | Required; whole-life net cost, **including upfront spending**; negative means savings |
| `abatement_t` | Metric tonnes CO₂e / whole measure / evaluation period | Required; ≥ 0; **1 t = 1,000 kg**, never a US short ton |
| `scenario_id` | Text | Recommended upstream scenario linkage |
| `vehicle_count` | Positive integer, vehicles | Recommended audit metadata; never multiplied again by this optimizer |
| `evaluation_years` | Positive years | Recommended; all rows must provide the same value if used |
| `currency` | Such as USD or CNY | Recommended; all rows must provide the same value if used; omitted means unspecified |
| `currency_year` | Positive year | Recommended; all rows must provide the same value if used; no inflation conversion |
| `data_status` | Such as Synthetic example or User input | Recommended provenance label |
| `powertrain` | ICE / BEV / HEV / PHEV | Optional scenario powertrain metadata |
| `baseline_powertrain` | Such as ICE | Optional common-baseline metadata |
| `energy_boundary` | Such as manufacturing+use-phase | Recommended; harmonize boundaries upstream |
| `cost_scope` | Text | Recommended list of included vehicle, charging, energy, maintenance and resale costs |
| Other columns | Text | Preserved in selected JSON records and CSV output |

Inputs must already share an emissions boundary, evaluation period and monetary basis. Negative abatement measures are outside this optimizer's decision domain. No automatic US-unit conversion, exchange rate, inflation adjustment, discounting, tax-credit eligibility check or overlap detection is performed. Use a combined mutually exclusive alternative when measures interact.

## Command line

```bash
python -m abatement_budget --lang en budget examples/us-fleet.csv --budget 150000
python -m abatement_budget --lang en target examples/us-fleet.csv --target 40 --budget 150000
```

| Argument | Meaning |
|---|---|
| `mode` | `budget` or `target` |
| `inputs` | One or more comparable CSV paths |
| `--lang` | `en` or `zh`; default `zh`; affects presentation, not calculations |
| `--budget` | Upfront cap in input currency, ≥ 0; required for budget mode, optional for target mode |
| `--target` | Cumulative metric tonnes CO₂e, ≥ 0; required for target mode |
| `--output-dir` | Destination, default `results` |
| `--alternatives` | Maximum non-dominated alternative plans, default 5 |
| `--max-states` | Exact-frontier hard limit, default 50000 |
| `--max-expansions` | Cumulative candidate-expansion hard limit, default 2000000 |

`summary.json` keeps `schema_version: 1` in both languages. `best` contains `selected_ids`, `selected_measures`, `upfront_cost`, `budget_remaining`, `net_cost`, `abatement_t` and `cost_per_t`. Without a cap, remaining budget is `null`. Zero abatement gives `cost_per_t: null`. Infeasibility gives `best: null` and a usable `max_achievable_abatement_t`.

The canonical unit strings are `t CO2e`, the input currency, and e.g. `USD/t CO2e`. They always refer to metric tonnes. Language changes human-facing reason and chart text; identifiers, field names, user names and source metadata are preserved.

Exit codes: `0` exact optimum found, `1` invalid input/file error/resource limit, `2` valid input but infeasible target. Errors retain CSV path, row and field context. API errors can be translated with `exception.localized("en")` or `localize_error(exception, "en")`.
