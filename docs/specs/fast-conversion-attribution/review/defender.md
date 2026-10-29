# Defender 报告 — fast-conversion-attribution

**评审对象**: `requirements.md`、`design.md`、`tasks.md`；独立判断完成后交叉复核 `review/critic.md`。
**评审日期**: 2026-10-29
**阶段**: Design；尚未实施或授予真实质量/性能资格。

## Independent Assessment

设计可进入既定红绿实施，独立发现为 0 Critical / 0 High / 0 Medium / 0 Low。E8 把已有原文数值、单位与换算结果在正文中的关系说清楚，直接对应已复现的表达遗漏；没有扩大数值计算、主体识别、单位范围或模型调用。旧 E7 失败及其较短延迟继续保留，不能抵销质量失败。

本次读取三段式、defender 模板、相关规范、当前 numeric helper / Fast prompt 接入、旧 54 完整质量报告和冻结六题 manual；直接复读 r1-E6、r1-E7 的 Cobalt 完整回答、实际 kept 与完整生成输入。未把其他审阅者的汇总冒充本次重新实审全部 54 槽，未运行模型、测试或业务 helper。

## 裁决表

| 发现 ID | 严重性 | 决策 | 理由（file:line 证据 / 不可达证明 / 替代方案） | design.md 修订条目 |
|---------|--------|------|------------------------------------------------|---------------------|
| — | — | 无独立 finding；critic 交叉复核无新增 finding | 最小提示修订与真实缺口一致，调用、计算和旧质量标准不变。 | — |

## Evidence and Reasoning

### Reproduced Scope

`requirements.md:5`、`design.md:5` 所述事实成立。实际 r1-E7 回答先以 “The recorded airflow rates are” 列 Cobalt 3240.0 m³/h，后文只有 “The derived relation”，没有 0.9 m³/s 或等价换算归属说明。实际 kept 的 Cobalt 值为 0.9 cubic metres per second，140 Pa；Rowan 为 2880 cubic metres per hour，20 Pa。旧冻结 manual 第四项明确要求 present 3240 as a conversion，不能仅凭数值、比较方向、工况及 auto=true 判合格。

原 r1-E6 正文明确写 converted from 0.9 cubic metres per second；原 E6/E7 的生成输入均已有这些原文值、单位、3240.0 结果和来源编号。`core/retrieval/numeric_comparison.py:85`–`101` 已构造全部所需字段，`:113`–`116` 将记录值关系与编号绑定。本阶段修的是生成表达，不需要再计算、补数据或增加一次请求。完整旧 54 的三次 E7 遗漏及 15/18 结论由 `fast-record-answer/validation/pilot-results-20261029/quality-audit.md:19`–`25` 保留。

### Minimal Mechanism and Fallback

`design.md:11`–`15` 只将现有一句性质说明改为有条件的正文表达要求：实际发生换算才明确结果及原文值/单位，并保留引用。同单位无需虚构“换算”；原始值与转换值语义分别保持。引用仍指向实际原文测量，不能把派生数值伪称直接原文或从不同静压记录推出同条件性能优劣。

`core/fast_mode.py:318`–`322` 读取数值规则，`:375`–`383` 只在 helper 返回非 None 时将规则和同次派生数据加入现有输入。`numeric_comparison.py:121`–`127` 的不可用返回 None 保持。新句无需改变这些分支，未适用、无法精确计算、唯一性不足等仍沿原路径；没有生成后补写、额外 judge、重试或新 state。既有紧凑模板局部失败回旧 evidence-led 的行为亦未改。

默认关闭、回滚提示/原数值因子和成本说明已在 `design.md:15` 写明。新增说明可能增加输入及必要输出 token；现阶段不能保证速度改善，也不能用删去工况、原文属性或引用压低耗时。

### Proportionate Validation

`design.md:19`–`21` 与 `tasks.md:4`–`6` 保留 golden/真实适配器 HTTP/SSE 红绿、既有 None/同单位/不同单位/多实体/条件/单次调用回归，以及完整矩阵和实施评审。它们验证实际输入和路径，而非假定模型必定遵守提示。

E6 必须冻结旧 numeric 规则，compact=false；E8 为已审 E7 组合加这一句，不能使当前生产规则反向污染基线。六题完整对象、57 条语料及 manual 不变，六场共 36 个用户请求与另列的 6 次原生 16-token 预热；交叉次序已明确。两臂各 18 槽完整质量、实际单次生成、测量可用先成立，再使用全部 18 槽的 client ttft 与唯一 generate span 墙钟 P50/P95，线性 `(N-1)q`、未舍入四比值 ≤1.0。None 不写零，不筛成功子集，不混用 server_ready 与 client ttft。

这一规模用于判定修后紧凑组合能否保留 E6 完整质量并取得可用成本，适合当前窄修复。它不单独估计这一句提示的性能因果贡献；旧 E7 的具体失败和性能观察已经保存，无需为该判断再增加失败 E7 第三臂。诊断合格后仍按原 42 两轮 168、独立新留出及同轮 9F 正式性能标准推进，不能将已暴露六题或旧 42 宣称为新盲测。

## 范围外问题清单（转 backlog）

无新增范围外 finding。本报告不改 P4/QA36 的独立资格，也不新增泛化防御门禁。

## 诚实承认的有限边界

- 更明确的提示只是可验证假设，真实结果可能仍遗漏换算来源、引用或条件；须按原完整 manual 实审，不能用关键字出现替代。
- 提示只作用于现有可靠数值辅助可用的范围，不获得泛型单位解析、复杂表达式或其他计算能力。
- 旧 54 的 E7 仍为失败；新的 36 尚未执行，本报告只准入实施，不预授 168、独立留出、默认开启或第 3/4 步资格。
- 下一阶段需要冻结准确的 E6/E8 实际协议和基线；这落实已有任务，不是新增独立交付门槛。

## Cross Review

独立判断及本报告落盘后复读 `review/critic.md`。Critic 直接核对 E6/E7 各三轮 Cobalt 全文、输入与 kept，提出 0 findings。对其“数据已经齐全，遗漏在生成归属表达”“36 判断修后组合，不估计单句独立性能贡献”的论证，按实际数据和现有接入代码复核后同意；无须逐条裁决的 C/H/M/L 项。设计准入结论保持，真实资格仍依赖后续实施与实验结果。
