# Abatement Budget

[中文](README.md) · English · version 0.3.0

An exact, offline fleet investment optimizer. Maximize cumulative carbon abatement within an upfront spending cap, or minimize whole-life net cost while meeting an abatement target. The two objectives are solved separately.

Python 3.11+, no runtime dependencies, MIT licensed. Supports US dollar and other single-currency datasets without automatic exchange-rate or inflation conversion.

![Budget and maximum abatement from the US synthetic fleet example](examples/expected-us-budget/budget-curve.svg)

## Run an English US example

From a source checkout, no installation or network access is needed:

```bash
python -m abatement_budget --lang en budget examples/us-fleet.csv --budget 150000 --output-dir results/us-budget
python -m abatement_budget --lang en target examples/us-fleet.csv --target 40 --budget 150000 --output-dir results/us-target
python -m abatement_budget --lang en --help
python -m unittest discover -s tests -v
```

For an installed command:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install .
abatement-budget --lang en budget examples/us-fleet.csv --budget 150000
```

Building may need network access to obtain setuptools. Calculations, examples and exports run offline after installation. `--lang zh` remains the default. Language controls help, diagnostics, infeasibility text and chart labels. Canonical CSV/JSON field names and numeric results stay the same; user-entered names and provenance are preserved as entered.

## US fleet assumptions and expected results

The US example is **synthetic**, not a price quotation, measured operating dataset, or prediction about current US vehicles. Each row is an alternative replacement of the same 10-vehicle gasoline fleet over five years, measured against keeping the current fleet. All amounts are incremental, undiscounted **2024 USD**. The alternatives are mutually exclusive.

| Alternative | Powertrain | Upfront USD | Whole-life net cost USD | Fleet abatement, metric tonnes CO₂e |
|---|---|---:|---:|---:|
| Efficient gasoline replacement | ICE | 50,000 | −5,000 | 20 |
| Non-plug-in hybrid replacement | HEV | 80,000 | −12,000 | 40 |
| Plug-in hybrid replacement | PHEV | 110,000 | −10,000 | 55 |
| Battery electric replacement, including charging | BEV | 150,000 | −3,000 | 75 |

The upfront amount includes the incremental vehicle purchase and any required charging equipment. Net cost already includes that upfront amount, plus five-year fuel/electricity, maintenance and resale changes. A negative net cost means savings. The abatement input includes manufacturing differences and use-phase changes, already aggregated across the fleet. No separate charging measure or hybrid efficiency measure should be added again.

- A **USD 150,000 budget** selects BEV: **75 metric tonnes**, USD 150,000 upfront, and USD 3,000 whole-life savings.
- A **40-metric-tonne target** with the same cap selects HEV: **40 metric tonnes**, USD 80,000 upfront, and USD 12,000 whole-life savings.
- Budget limits of USD 50,000 / 80,000 / 110,000 / 150,000 select ICE / HEV / PHEV / BEV respectively.

Full expected outputs are in [expected-us-budget](examples/expected-us-budget) and [expected-us-target](examples/expected-us-target). These figures are independent scenario assumptions, not conversions of the CNY example. They do not assume eligibility for tax credits, grants or particular electricity tariffs. Replace them with documented fleet-specific values before making a decision.

**`t CO2e` always means a metric tonne: 1 t = 1,000 kg. It never means a US short ton.** Feed vehicle emissions in metric tonnes after any upstream US-unit conversion. The optimizer does not accept mpg or gallons directly; US gallons, miles and kWh are handled in the upstream vehicle calculation. HEV has no externally purchased electricity; PHEV must include both externally purchased fuel and electricity upstream.

## Decision rules and comparability

### Complete lifecycle measures (v0.3)

[The lifecycle contract and cost reference](docs/lifecycle.en.md) defines five accounting fields that become mandatory and identical across all rows once any lifecycle field is declared. Operational-only and cradle-to-grave savings cannot be mixed; incomplete or shortened-lifetime declarations are rejected. Legacy files with every lifecycle field omitted still run and are labeled as unclassified.

![US complete-lifecycle synthetic fleet example](examples/expected-lifecycle-us-budget/budget-curve.svg)

`examples/lifecycle-us.csv` and `examples/lifecycle-cn.csv` disclose whole-life ICE, BEV, HEV and PHEV assumptions, including vehicle acquisition associated with production, distribution, charging, use, maintenance, replacements, disposal and monetary residual changes. Totals already include these costs once. Missing vehicle/battery prices are never inferred. Carbon recycling credits and monetary residual values remain separate.

```bash
python -m abatement_budget --lang en budget examples/lifecycle-us.csv --budget 150000 --output-dir results/lifecycle-us-budget
python -m abatement_budget --lang en target examples/lifecycle-us.csv --target 100 --budget 150000 --output-dir results/lifecycle-us-target
```

The budget optimum is BEV, 180 metric tonnes with USD 10,000 net savings. The 100-tonne target selects HEV, 100 metric tonnes with USD 20,000 net savings. Both use a synthetic 15-year, 10-vehicle, 300,000-km-per-vehicle common service basis; none is a real quotation or certified LCA.

Each group permits at most one option, including the option to skip the entire group. Effects and costs across groups must be additive. If measures overlap, assess a combined option and place it in the same group instead of adding their individual savings.

Budget mode ranks by maximum abatement, then lower upfront spending, then lower net cost. Target mode ranks by lower net cost, then lower upfront spending; equal-cost ties prefer higher abatement. Numerically identical states keep a deterministic representative. Input row order does not affect the result; the tool does not promise a globally smallest ID tuple or add neutral actions merely to change IDs.

Future savings never offset the upfront cap. Net cost must **already include** upfront spending; it is not added again. Currency, currency year and evaluation years must be consistent and complete across all rows when supplied. USD/CNY, different dollar years, and partly missing metadata are rejected. There is no automatic foreign-exchange, inflation or discounting calculation.

## Inputs and reports

Required UTF-8 CSV columns:

```csv
id,group,name,upfront_cost,net_cost,abatement_t
```

Recommended provenance columns are `scenario_id,vehicle_count,evaluation_years,currency,currency_year,powertrain,baseline_powertrain,energy_boundary,cost_scope`. All additional columns are preserved. See [English field reference](docs/fields.en.md).

Multiple comparable files can be combined:

```bash
python -m abatement_budget --lang en budget fleet-measure.csv independent-measures.csv --budget 150000
```

Each run writes:

| File | Contents |
|---|---|
| `summary.json` | Optimal plan, provenance, remaining budget, net cost per tonne, alternatives and infeasibility diagnosis |
| `selected.csv` | Selected measures and original provenance columns |
| `budget-curve.csv` | Every Pareto-frontier budget breakpoint |
| `budget-curve.svg` | Portable English or Chinese maximum-abatement step chart |

The chart always answers maximum abatement as the budget varies, including when the main query uses target mode. With a cap, the chart stops at that cap. Alternatives are non-dominated feasible plans, not every possible subset. `--alternatives 5` controls the number shown. Cost per tonne is `null` for zero abatement. Text starting with spreadsheet formula characters receives a leading apostrophe in CSV exports; numeric costs remain numeric.

An infeasible target returns exit code `2`, still writes reports, and states the maximum achievable abatement under the cap. Input errors or exact-search resource limits return `1`; success returns `0`.

## Exact algorithm and API

Decimal-valued dynamic programming keeps a three-dimensional Pareto frontier over upfront cost, net cost and abatement. Sorting and a Fenwick prefix maximum accelerate dominance tests. No integer-grid rounding or silent approximation is used. Worst-case state growth is exponential; default hard limits are 50,000 retained states and 2,000,000 cumulative candidate expansions. Exceeding them raises an explicit error. Adjust `--max-states` or `--max-expansions` deliberately.

Inputs have absolute value below 10¹⁵ and at most eight decimal places. Search additions use a 60-digit Decimal context; JSON displays ordinary numbers. Computational units remain metric regardless of language.

```python
from abatement_budget import InputError, load_measures, optimize, localize_error
from abatement_budget.exports import report_dict

try:
    measures = load_measures("examples/us-fleet.csv")
    result = optimize(measures, mode="target", target=40, budget=150000)
    english_report = report_dict(result, measures, language="en")
except InputError as exc:
    print(exc.localized("en"))  # localize_error(exc, "en") also works
```

## Three-project workflow

[china-vehicle-benchmark](https://github.com/robinlee0039-a11y/china-vehicle-benchmark) supplies a vehicle scenario. [vehicle-carbon-crossover](https://github.com/robinlee0039-a11y/vehicle-carbon-crossover) compares manufacturing and use-phase emissions, then exports **per-vehicle kg ÷ 1,000 × vehicle count** as whole-measure metric tonnes. This optimizer imports that CSV without multiplying the fleet size again.

Preserve scene IDs, vehicle count, evaluation years, currency and currency year. A US pipeline should use USD and one dollar year consistently; it must not merge the supplied CNY examples unchanged. Keep the upstream JSON source record with the exported CSV so scenario IDs remain traceable.

## Validation and contribution

Tests include hand-calculated acceptance cases, 150 seeded random instances compared with independent exhaustive enumeration in three modes, infeasibility, decimals, negative net costs, zero budgets, mutually exclusive powertrains, metadata, English output and legacy Windows encoding. GitHub Actions covers Windows and Ubuntu on Python 3.11 and 3.13.

Original Chinese acceptance fixtures remain available in `examples/measures.csv`. Code and bundled synthetic examples are released under [MIT](LICENSE).
