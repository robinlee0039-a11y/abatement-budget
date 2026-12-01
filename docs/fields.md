# CSV 和结果字段

[English](fields.en.md) · 中文。`--lang en` 切换帮助、提示及图表；JSON/CSV 字段名不变。`abatement_t` 始终使用公吨（1000 kg），不是美国短吨；美元数据可填 `currency=USD`，并统一 `currency_year`。

编码为 UTF-8（接受 BOM），第一行为表头，每行一项措施。金额和减排量用十进制数字，不能带千位逗号、货币符号、NaN 或 Infinity。

v0.3 声明 `emissions_basis`、任何 `lifecycle_*` 或 `lifetime_km` 列后，所有行必须完整一致提供 `emissions_basis`、`lifecycle_boundary_id`、`lifecycle_allocation_method`、`lifecycle_energy_factor_scope`、`lifecycle_coverage`。完整生命周期仅接受 `cradle_to_grave` / `complete`，分配为 `cutoff` 或 `avoided_burden`，能源范围为 `well_to_wheel` 或 `split`；明确的 `operational` 使用 `not_applicable` 分配，不能与生命周期混合。`lifetime_km` 为可选正数追溯字段，独立车队可不同。规则、来源及成本分项见 [生命周期说明](lifecycle.md)。

| 字段 | 单位 / 类型 | 规则 |
|---|---|---|
| `id` | 文本 | 必填且全局唯一；用于确定性复算 |
| `group` | 文本 | 必填；同组最多选一项，各组可跳过 |
| `name` | 文本 | 必填；显示名称 |
| `upfront_cost` | 同一币种的金额 | 必填；整项前期投入，≥ 0 |
| `net_cost` | 同一币种的金额 | 必填；整项全周期净成本，已含前期投入；可为负 |
| `abatement_t` | t CO₂e / 整项 / 评价期 | 必填；≥ 0，不能直接填 kg、单车或年度值 |
| `scenario_id` | 文本 | 推荐；关联上游车型、场景与假设 |
| `vehicle_count` | 辆 / 正整数 | 推荐；仅追溯，优化器不会再次乘车辆数 |
| `evaluation_years` | 年 / 正数 | 推荐；一旦提供，所有行须完整且数值一致 |
| `currency` | 如 CNY | 推荐；一旦提供，所有行须完整且相同；未提供时结果标记 unspecified |
| `currency_year` | 年 / 正数 | 推荐；一旦提供，所有行须完整且一致 |
| `data_status` | 合成示例 / 用户输入 / 公开实值 | 推荐；不会改变计算 |
| `powertrain` | ICE / BEV / HEV / PHEV 等 | 推荐；方案动力类型，原样追溯到导出 |
| `baseline_powertrain` | ICE 等 | 推荐；共同基准车队动力类型 |
| `energy_boundary` | 如 manufacturing+use-phase | 推荐；减排核算范围；跨措施需要在上游统一 |
| `cost_scope` | 文本 | 推荐；说明车辆更新、充电配套、能源、维护、残值是否已包含 |
| 其他列 | 文本 | 保留到 JSON 的选中措施和选中 CSV，用于来源 URL、原始配置 ID、假设等 |

成本与减排必须已经在上游统一期间和核算边界。负减排措施不在本工具的决策域内；若一个叠加方案净增排，请先作为上游评估结果保留，不要输入为减排措施。

CLI 参数：

| 参数 | 说明 |
|---|---|
| `mode` | `budget` 或 `target` |
| `inputs` | 一个或多个 CSV 路径 |
| `--budget` | 前期预算上限，≥ 0；budget 模式必填，target 模式可选 |
| `--target` | 评价期累计减排目标 / t CO₂e，≥ 0；target 模式必填 |
| `--output-dir` | 输出目录，默认 `results` |
| `--alternatives` | 最多输出的非支配备选组合数，默认 5 |
| `--max-states` | 前沿状态硬上限，默认 50000 |
| `--max-expansions` | 累计候选扩展硬上限，默认 2000000 |

`summary.json` 的 `schema_version` 为 `1`。`best` 含 `selected_ids`、`selected_measures`、`upfront_cost`、`budget_remaining`、`net_cost`、`abatement_t`、`cost_per_t`。未设预算时余额为 `null`，零减排时每吨成本为 `null`。不可行时 `best` 为 `null`，`max_achievable_abatement_t` 仍可用。

退出码 `0` 表示找到精确最优结果，`1` 表示输入错误、文件错误或精确搜索规模超限，`2` 表示通过校验但目标不可行。输入错误会定位到文件、行号与字段。目标不可行不是算法错误。
