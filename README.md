# Abatement Budget · 减碳措施预算优化器

[English / US examples](README.en.md) · 中文 · 版本 0.3.0

把一张车队措施清单变成可审查的投资组合。预算模式回答“这笔前期预算最多减多少碳”；目标模式回答“减够这些碳，最低需要多少全周期净成本”。两种模式分别精确求解。

Python 3.11+，运行仅使用标准库，安装完成后演示、计算、CSV/JSON 报告和 SVG 图均可离线运行。MIT 许可证。

![由随仓合成示例生成的预算与减排阶梯图](examples/expected-budget/budget-curve.svg)

## 立即运行

无需安装依赖，在仓库根目录执行：

```bash
python -m abatement_budget budget examples/measures.csv --budget 12000 --output-dir results/budget
python -m abatement_budget target examples/measures.csv --target 22 --budget 12000 --output-dir results/target
python -m unittest discover -s tests -v
```

英文帮助、错误提示、不可行原因及图表可使用 `--lang en`；默认保持中文。美国示例 `examples/us-fleet.csv` 覆盖燃油、纯电、HEV 和 PHEV，使用 USD、2024 币值年及整队公吨减排。`t CO2e` 恒为 1,000 kg 的公吨，不是美国短吨；不自动进行汇率或通胀换算。完整说明见 [英文 README](README.en.md) 与 [英文字段规范](docs/fields.en.md)。

也可安装命令行入口：

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install .
abatement-budget budget examples/measures.csv --budget 12000
```

安装构建工具 setuptools 时可能需要网络；直接 `python -m abatement_budget` 完全不需要网络。项目不调用在线服务，不申请密钥。

## 可手算的验收结果

随仓五项措施均为**合成示例**，金额为 2025 年人民币，同为 5 年评价期，成本及减排均为整项措施合计。

| 查询 | 选中的措施 | 前期投入 / 元 | 全周期净成本 / 元 | 减排 / t CO₂e |
|---|---|---:|---:|---:|
| 预算 12,000 元 | 轻量化改造 + 路线优化 | 12,000 | 1,600 | 23 |
| 至少 22 吨且预算 12,000 元 | 低滚阻轮胎 + 路线优化 + 维护调校 | 12,000 | −900 | 22 |

预算最优的平均每吨成本为 69.5652 元；两种最优结果相差 1 吨和 2,500 元。预期完整报告保存在 [examples/expected-budget](examples/expected-budget) 和 [examples/expected-target](examples/expected-target)。

目标不可行时，结果仍会输出 `feasible: false`、原因及给定预算下的最大可达减排量，进程退出码为 `2`：

```bash
python -m abatement_budget target examples/measures.csv --target 24 --budget 12000
```

## 燃油车、电车和混动车更新示例

[examples/powertrains.csv](examples/powertrains.csv) 另附一组**合成示例**，明确包含燃油车 ICE、纯电动车 BEV、非插电混动车 HEV、插电混动车 PHEV 四种整队更新方案。保留现有燃油车为共同基准（不选任何方案），每项均为 10 辆车、5 年、每辆 100,000 公里、2025 年人民币的增量成本及减排。

| 整队方案 | 动力 | 前期投入 / 元 | 全周期净成本 / 元 | 整队减排 / t CO₂e |
|---|---|---:|---:|---:|
| 高效汽油车更新 | ICE | 100,000 | −10,000 | 20 |
| 非插电混合动力更新 | HEV | 180,000 | −20,000 | 45 |
| 插电混合动力更新 | PHEV | 240,000 | −15,000 | 60 |
| 纯电动车更新 | BEV | 300,000 | −5,000 | 85 |

四项属于同一互斥组，最多选择一个整队更新方案。前期投入已包含相应车辆更新和充电配套等初始增量；全周期净成本包含这些投入以及能源、维护和残值增量；减排包含制造阶段增量和使用阶段变化。充电设施不会另列一个可叠加减排措施，避免重复计算。这些数值演示决策逻辑，不代表实车报价或真实车队收益。

```bash
python -m abatement_budget budget examples/powertrains.csv --budget 300000 --output-dir results/powertrains-budget
python -m abatement_budget target examples/powertrains.csv --target 45 --budget 300000 --output-dir results/powertrains-target
```

第一条选择 BEV，整队减排 85 吨、前期投入 300,000 元、全周期节省 5,000 元；第二条选择 HEV，整队减排 45 吨、前期投入 180,000 元、全周期节省 20,000 元。完整预期输出位于 [examples/expected-powertrains-budget](examples/expected-powertrains-budget) 和 [examples/expected-powertrains-target](examples/expected-powertrains-target)。改变前期预算到 100,000、180,000、240,000、300,000 元，预算模式依次选择 ICE、HEV、PHEV、BEV。

`powertrain`、`baseline_powertrain`、`cost_scope` 和核算边界随选中措施一起导出，便于追溯每项方案。PHEV 使用阶段应由上游分别核算燃油和用电，混合动力的节能收益不能再作为另一组独立叠加。不要将这张“整队更新”示例与另一张已含同一车辆更新收益的清单直接相加。

## 口径与互斥组

### 全生命周期输入（v0.3）

新增 [完整生命周期契约与成本说明](docs/lifecycle.md)。CSV 声明任何生命周期字段后，所有行的排放基础、边界、回收分配、能源因子范围和完整性必须全部填写且一致；运行阶段不能混入完整生命周期，缺项或截短寿命会被拒绝。旧输入所有字段均省略时仍支持，但图表明确标注口径未声明。

![全生命周期中国车队合成示例](examples/expected-lifecycle-cn-budget/budget-curve.svg)

`examples/lifecycle-cn.csv` 和 `examples/lifecycle-us.csv` 分别提供 CNY/USD 的燃油、纯电、HEV、PHEV 合成方案，显式包括与生产对应的购车、配送、充电、使用、维护、更换、报废费用及货币残值。净成本已经包含这些项目，只计一次；预算优化不推算缺失购车或电池价格。碳回收抵扣与货币残值分别核算。

```bash
python -m abatement_budget budget examples/lifecycle-cn.csv --budget 300000 --output-dir results/lifecycle-cn-budget
python -m abatement_budget target examples/lifecycle-cn.csv --target 100 --budget 300000 --output-dir results/lifecycle-cn-target
```

预算模式选 BEV，180 吨、净节省 10,000 元；100 吨目标模式选 HEV，100 吨、净节省 30,000 元。示例为 15 年、10 辆车、每辆 300,000 km 的自定义完整边界假设，不是实车报价或认证 LCA。

每组可以不选，最多选一项。跨组减排及成本必须可相加；存在重叠影响时，先评估组合方案，并将其作为同一互斥组中的一个备选项。软件无法从一张 CSV 判断真实措施是否相互独立。

- 预算模式按“累计减排最高 → 前期投入最低 → 全周期净成本最低”选择。
- 目标模式按“全周期净成本最低 → 前期投入最低”选择；完全同价时再优先减排更多。
- 数值目标完全相同的状态会保留一个确定性代表；固定输入内容下，打乱行顺序不改变结果。ID 排序只用于保留状态的稳定选择，不保证所有等价组合中字典序最小，也不会为了附加零成本零减排措施而追求更小 ID。
- 前期投入不得为负，未来节省不能拿来抵扣初始预算。
- 全周期净成本**已经包含前期投入**；负数代表全周期节省。报告不会再次加上前期投入。
- 减排量输入单位是 `t CO2e`，不是千克；为同一评价期的整项增量，不是单车年值。
- 金额是同一币值年、同一币种的未折现金额；如需折现，应先在上游算好可比净成本。

## 输入与输出

必需 CSV 表头：

```csv
id,group,name,upfront_cost,net_cost,abatement_t
```

推荐同时提供 `scenario_id,vehicle_count,evaluation_years,currency,currency_year`。关联来源及假设可追加任意列，选中结果会原样保留。详见 [字段说明](docs/fields.md)。

一个查询可合并多个文件，措施 ID 必须全局唯一，口径必须一致：

```bash
python -m abatement_budget budget my-measures.csv crossover-measure.csv --budget 50000
```

每次生成以下文件：

| 文件 | 内容 |
|---|---|
| `summary.json` | 最优组合、选中措施及来源、剩余预算、平均每吨成本、不可行诊断、备选组合 |
| `selected.csv` | 选中措施与原始关联字段，可继续审计和复算 |
| `budget-curve.csv` | 所有非支配最优解预算拐点，而非粗略采样 |
| `budget-curve.svg` | 可直接在浏览器打开的最大减排阶梯图 |

目标模式报告中的曲线仍回答“预算变化下最大能减多少碳”，与目标模式的最低净成本结果分别展示。设置预算上限时，曲线仅绘制至该上限；不设上限时绘制到各组最高前期投入的和。

`--alternatives 5` 控制输出备选数量。备选是非支配可行方案，未枚举每一个劣势组合；没有备选时列表为空。零减排方案的每吨成本为 `null`，避免除以零。CSV 文本字段以公式字符开头时加上单引号，避免电子表格将其当作公式；金额列保持数字。

## 精确算法与规模

使用 Decimal 十进制运算，不把金额或减排量取整到网格。按互斥组动态规划，在“前期投入、全周期净成本、减排量”三维保留 Pareto 前沿。前沿更新使用排序和 Fenwick 前缀最大值，避免逐一两两比较。

多选背包问题的最坏情况仍有指数规模。默认限制为 50,000 个保留状态、2,000,000 次累计候选扩展。触发上限会明确失败，**不会静默返回近似解**；可用 `--max-states` 和 `--max-expansions` 调整。每个输入数绝对值小于 10¹⁵、最多 8 位小数；计算使用 60 位十进制上下文，JSON 用普通数字展示。

## 与其他项目连接

1. [china-vehicle-benchmark](https://github.com/robinlee0039-a11y/china-vehicle-benchmark) 导出同一配置的基准与轻量化场景 JSON。
2. [vehicle-carbon-crossover](https://github.com/robinlee0039-a11y/vehicle-carbon-crossover) 计算期末单车净减排，并按 `单车 kg CO2e ÷ 1000 × 车辆数` 导出整项措施 CSV。
3. 本项目直接读取该 CSV；成本必须是同一批车的**整项**前期投入和全周期净成本。

这三个仓库共享上述 CSV 字段，保留场景 ID、车辆数、评价年数和币种。请统一币值年和评价年数后再合并，不要把单车成本与整项减排混用。

## 测试与维护

```bash
python -m unittest discover -s tests -v
```

测试包含两项手算验收、目标不可行、预算和净成本并列、小数金额、负净成本、零预算、互斥组、CSV 追溯字段及命令行导出，以及 ICE / BEV / HEV / PHEV 方案选择与动力元数据导出。另以固定随机种子生成 150 个小规模实例，将预算模式、带预算目标模式和无预算目标模式分别与独立穷举交叉核对，共 450 次最优解对照。

GitHub Actions 在 Windows / Ubuntu、Python 3.11 / 3.13 上安装、运行测试及两个演示。新增算法优化时，请保留穷举对照。代码和随仓合成数据按 [MIT](LICENSE) 开放。
