# 全生命周期措施与可比口径

[English](lifecycle.en.md) · [中文 README](../README.md) · 版本 0.3.0

优化器接收**已在上游评估的整项减排量与成本**，不构建车辆盘查，不补造缺失排放或电池报价，也不认证 LCA。请在车型及单车工具中计算排放，并将原始盘查 JSON 与措施 CSV 一起保留。

## 五项口径契约

任何一行声明 `emissions_basis`、`lifecycle_*` 或 `lifetime_km` 列后，所有输入文件的每一行都必须完整提供：

| 字段 | 规则 |
|---|---|
| `emissions_basis` | `cradle_to_grave`（从摇篮到坟墓），或单独使用的 `operational`（运行阶段） |
| `lifecycle_boundary_id` | 非空且共同的盘查边界 ID |
| `lifecycle_allocation_method` | 全生命周期为 `cutoff` 或 `avoided_burden`；运行阶段为 `not_applicable` |
| `lifecycle_energy_factor_scope` | `well_to_wheel` 或 `split` |
| `lifecycle_coverage` | 必须是声明范围内的 `complete` |

五项值必须逐项相同。声明生命周期的每项还必须提供币种、币值年及评价年数，未知期间或货币基准不能确立可比性。不同排放边界、回收分配、能源因子范围，以及运行阶段与全生命周期减排，不能混合优化。缺列、空列、部分填写、`incomplete`、`truncated`、`observation_period` 都会被拒绝。截短观察期不能贴上完整车辆寿命的标签。

`well_to_wheel` 表示上游能源与车辆运行已在因子中合计一次；`split` 表示上游分别提供后合计。优化器只接收最终减排总量，不能再加一遍能源上游或运行排放。

`lifetime_km` 可选，必须为正数，仅用于追溯。独立客运、货运车队的车辆寿命里程可不同，不作为跨组相等约束；评价年数、币种和币值年仍须一致。同一互斥组中的备选方案，应先在上游统一车队定义及运输服务量。软件无法仅凭合计值判断功能是否等价或效果是否重叠。

所有生命周期字段均省略的旧文件继续可用，报告明确标注“口径未声明”，不会自动升格为全生命周期。任何一项新口径出现后，不能合并未分类旧行；空生命周期表头也算声明，旧文件应整块省略。

## 报告与来源

`summary.json` 的 `emissions_accounting` 包含共同口径、声明状态、各措施寿命里程和 `source_references`。可选 `lifecycle_source` 或 `source` 保存来源文字，否则显示原始场景 ID。选中措施 JSON 与 CSV 保留全部元数据。中英文 SVG 显示口径、边界、回收分配、能源范围、完整性以及来源或场景关联。

“完整”仅代表输入对**声明边界及排除项**的完整性主张，不是 ISO 认证。上游应保留原材料、装配、初始电池、配送、能源、维护、更换、报废和回收记录及排除项。一个 CSV 标签不能证明科学盘查已完整。

## 全周期成本只计一次

`upfront_cost` 是整项初始现金需求。`net_cost` 是同一币值年内、相对共同基准的整项未折现全周期净成本，**已经包含前期投入**；负数代表节省。优化器不再加一遍前期成本，也不把未来节省拿来抵扣前期预算。

两组生命周期示例额外披露以下审计列：

| 成本列 | 已包含在输入净成本中的内容 |
|---|---|
| `cost_vehicle_acquisition` | 与车辆生产对应的购车费用；不能再额外叠加一次工厂制造成本 |
| `cost_distribution` | 初始配送费用 |
| `cost_charging_infrastructure` | 初始必需充电设施费用 |
| `cost_energy_use` | 全寿命燃油及外购电力增量，可为节省负值 |
| `cost_maintenance` | 维护增量费用 |
| `cost_replacements` | 明确的电池及部件更换费用，只计一次 |
| `cost_end_of_life` | 货币报废处理费用 |
| `cost_residual_value_change` | 货币期末残值增益，减去一次 |

前三项合计为前期投入；它们加能源、维护、更换和报废，减货币残值，等于输入 `net_cost`。这些列用于审计，**不能用来填补空白的净成本**。即使有部件成本，`net_cost` 缺失或非数字仍拒绝运行。若维护报价已含更换费用，不应另加同一次更换。

上游 `recycling_credit_kg` 是碳回收抵扣，影响排放；货币残值影响成本。不能把碳抵扣直接当成货币收入，也不能从排放中减售车残值。`cutoff` 的上游回收抵扣须明确为零；`avoided_burden` 在实际寿命终点抵扣一次。预算工具校验分配标签，不重新计算原始盘查。

## 中国与美国的四动力示例

`examples/lifecycle-cn.csv` 和 `examples/lifecycle-us.csv` 各含燃油、BEV、HEV、PHEV，均为同一 10 辆客运车队、15 年、每辆 300,000 公里的备选方案。所有减排和费用均是**原创合成假设**，包括显式零值；不是实车报价、GREET 输出、实测生命周期值或市场估计。中国费用为独立的 2025 年人民币假设，美国为 2024 年美元假设，两者没有汇率换算关系。

```bash
python -m abatement_budget --lang zh budget examples/lifecycle-cn.csv --budget 300000 --output-dir results/lifecycle-cn-budget
python -m abatement_budget --lang zh target examples/lifecycle-cn.csv --target 100 --budget 300000 --output-dir results/lifecycle-cn-target
python -m abatement_budget --lang en budget examples/lifecycle-us.csv --budget 150000 --output-dir results/lifecycle-us-budget
python -m abatement_budget --lang en target examples/lifecycle-us.csv --target 100 --budget 150000 --output-dir results/lifecycle-us-target
```

| 运行 | 选择 | 整队减排 / t CO₂e | 全周期净成本 |
|---|---|---:|---:|
| 中国预算 300,000 元 | BEV | 180 | −10,000 元 |
| 中国目标 100 吨，同预算 | HEV | 100 | −30,000 元 |
| 美国预算 150,000 美元 | BEV | 180 | −10,000 美元 |
| 美国目标 100 吨，同预算 | HEV | 100 | −20,000 美元 |

完整预期输出在 `examples/expected-lifecycle-{cn,us}-{budget,target}`。碳不进行财务折现，吨恒为 1,000 kg 公吨，不是美国短吨。不同动力电池及更换应在上游分别评估；示例成本分项是明确假设，不意味着各动力电池需求相同。

## 上游真实导出格式集成

`examples/imported-lifecycle-fleet.csv` 原样复制自 v0.3 单车工具根据[美国生命周期 BEV 场景](https://github.com/robinlee0039-a11y/vehicle-carbon-crossover/blob/main/examples/lifecycle/us-ice-vs-bev.json)实际命令行生成的车队 CSV。单车净减排 19,650 kg，10 辆换算 **196.5 公吨**；同时带 15 年、USD/2024、200,000 km 和完整五项生命周期口径。上游输入的整项前期成本 10,000 美元及净成本 −5,000 美元均是合成用户假设。

```bash
python -m abatement_budget --lang en budget examples/imported-lifecycle-fleet.csv --budget 10000 --output-dir results/imported-lifecycle
```

回归测试核对实际导出字段、整队公吨、场景关联、期间、币种及完整性，验证没有重复乘车辆数。随仓保留 CSV 让预算项目独立运行；重新生成它需要另行安装单车项目。
