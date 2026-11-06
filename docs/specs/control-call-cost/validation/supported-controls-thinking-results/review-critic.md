# U5 Thinking Development Critic

## Decision

**12/12 实质 PASS，失败0、未定0、新增实质回退0。** cp02/cp06明确排序、cp11已知值与缺测、cp12精确等值均修复。只支持本轮开发复验通过及继续既定新冻结对照，不授予默认、混合负载或独立留出资格。冻结HEAD为`eed8f43f3bfa6666803df36e8250995bb1d94647`。

仅写本ignored运行根；未改tracked文件/HEAD，未运行模型/测试，未读独立新8题。裁决基于原12题完整义务、实际正文/kept、原始HTTP及核验发布收据，自动quality_pass仍为None。

## Per-case Judgment

| Case | Verdict | Evidence |
|---|---|---|
| cp_unseen_01 | PASS | Ridgehaven .52 m³/s→1872 m³/h > Wickmere1656，210 W>185 W；双方85 Pa与英语引用完整，无别名。正文与U4逐字相同。 |
| cp_unseen_02 | PASS | 810 m³/h→.225 m³/s，新增明确素湾.225<锦鹭.3；120/45 Pa及各自缺另一压力测量保留，不能据此给同压排序。修复U4漏关系。 |
| cp_unseen_03 | PASS | 0 m³/s→0 m³/h、双方0 Pa，明确0=0；仅限本记录压力，不把零当缺测。 |
| cp_unseen_04 | PASS | 西语主体及结论完整，Pembroke .41×3600=1476 < Hartwell1548，双方65 Pa/引用正确；原双语标题中文标签仍为格式偏差。 |
| cp_unseen_05 | PASS | 黛河.28×3600=1008 < 玉汀1296；双方90 Pa及18/24个月保修分别引用。正文与U4相同。 |
| cp_unseen_06 | PASS | 1728 m³/h→.48 m³/s，明确Marlowe.48>Fenwick.44；110/35 Pa和交叉缺测完整，否定的是同压排名。修复U4漏关系。 |
| cp_unseen_07 | PASS | 晓潭.18×3600=648 < 绛石720；V3.2、60 Pa、15/30℃完整，记录值关系与同温不可外推边界均在。正文与U4相同。 |
| cp_unseen_08 | PASS | Oriel .62 m³/s→2232 m³/h > Larchmont1980，双源引用/英语完整，未编造压力或整体优势。 |
| cp_unseen_09 | PASS | 苇溪.24→864和.2→720、檐川792，三条55 Pa及来源齐全，明确两种相反排序，不能唯一稳定排序。正文与U4相同。 |
| cp_unseen_10 | PASS | 栖桐.32 m³/s→1152 m³/h < 衡沙1440；两方75 Pa、原值/引用完整，仅限该记录静压。 |
| cp_unseen_11 | PASS | Westhaven .26 m³/s→936 m³/h@45 Pa；Norwick未指定风量原文保留引用，不能排序；未用24 V代替风量、未填零。修复U4预算失答。 |
| cp_unseen_12 | PASS | Alderwick .375 m³/s→1350 m³/h = Brackenwell1350，双方50 Pa及来源正确；没有2700/错误大于。修复U4算术与排序错误。 |

## Actual Calls and Checked Publication

实际物理HTTP **168次**：intent12、agent12、grade2、generate6、judge136、rewrite0。两次grade仅cp04/05且均yes；6次生成仅cp01/04/05/07/09/11，另6题使用完整计划。全部HTTP200且无error；六次生成均stop/DONE、reasoning_effort=none，raw主体等于最终发布主体。按原完整query与request_budget_start映射，不顺序zip不同调用数量的题。

六次生成与全部136个judge输入均包含对应实际kept；所有题judge阶段完成早于first_checked_body。共158项声明，145项judged（含9次缓存命中）、13项unknown，NLI没有因省生成而跳过。所有12题执行原输出检查、action=sanitize。cp11本次15.769秒交付完整受检正文，原U4约180秒只有限额文案；后者不是有效TTFT，不能拿180作成功答案分母。

## NLI and User-visible Tradeoffs

正确正文并不意味着内部核验全优：

| Case | Observed evaluator issue | User-visible effect |
|---|---|---|
| cp02 | 压力片段/单独引用被拆开并否定，完整回答仍有正确对象与条件 | confidence .8227/high→.7894/medium；明确记录值关系已补齐 |
| cp03 | HTTP40/41因单位不同否定0 m³/s=0 m³/h，数学上并不成立这一否定 | raw .3636→.1818，confidence .7286→.6559；原警示保留 |
| cp06 | HTTP78/86误把正确换算/记录值比较要求成原文直接值或同压性能比较 | unknown5→0，confidence .9893/high→.7563/medium；部分未核验提示改为低支持警示 |
| cp10 | HTTP138承认1152正确，却因1152.00表示及局部片段未重述换算判false | confidence .7892→.6983，新增低支持警示 |
| cp12 | HTTP166误称正确证据2/1归属不符；HTTP161正判但理由仍夹错误归属说明 | 修复旧2700后confidence .8743/high→.7485/medium，新增低支持警示 |
| cp01/cp04 | 原每答16项上限仍留下6/7项unknown | 保留部分未核验提示；confidence约.989/.987属于原未知融合路径，不代表全链已核验 |

这些是会改变用户采信的实际核验限制，不称“完全无影响的内部措辞”。但独立逐题核对没有发现新事实/来源/条件错误；当前提示也没有把未知伪造为已核验。按冻结实质质量与原发布契约，不能仅因分数或保守提示变化自动否决正确交付，也不能宣称所有分项全面改善。cp04双语首标题的中文标签与U4同类，实质西语内容完整，继续记非实质格式偏差。

## Scope

完整逐题judge原始裁决、输入/调用行号、confidence和提示变化保存在`review-critic.json`；原始证据位于`run/r1-U5-c1/thinking-c1/`。U4失败永久保留；本次不是新的同期基线实验，也没有将两模式或重复轮次当更多独立题。后续按既定资格协议及混合保护裁决，不为本报告新增模型实验或核验门禁。

## Qualification v2 configuration check

仅核对新协议配置与 schedule，未查看新 8 题、17 文档或 manual 内容。两模式的 U5 有效 flags 与已完成 U5 开发协议完全一致（18 项相对 P0 开启），运行参数一致，仅 mode 不同；每模式 P0/U5、U5/P0 两轮，c1，原序 8 槽/场，共 32 次 QA 与另记 4 次短 warmup，联合共 64 次 QA。已冻结的质量优先、全槽/None、线性分位数与独立可用性分支均保留。配置与执行计划无新增偏差/阻断；尚不代表实际执行或资格通过。后续不修改 tracked 文件。
