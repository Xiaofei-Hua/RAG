# Critic Report — Ablation Implementation

**Review target**: 当前 `scripts/model_capacity/focused_eval.py` 的P8–P12增量、`context_ablation.py`、相关profile/golden/unit/E2E及已生成四组padding语料；对照已审主设计和padding设计。
**Review date**: 2026-09-14。
**Method**: 独立静态审查及已冻结数据的只读SHA/JSON核验；使用本地实际Qwen tokenizer重新编码已存在文本，不执行转换函数，不创建语料。没有运行pytest、模型、GPU、服务、构建或下载，没有修改业务/测试/结果，仅写本报告。未完成的F-03后端门禁明确不在本轮范围。

## Summary

- 新增Critical/High: **0**。
- 未发现P8–P12暗改采样/工具/grader、背景转换改变业务真值或缩小本次计划分母的实现缺陷。
- 已生成的四条件均完整18案；独立实际tokenizer核验全部通过，原/中性各18对跨P5/P7的case字节也一致。
- 两项验证/归档补充已通知主Agent：永久测试尚未覆盖“合法源但无法精确校准”的失败分支；当前数据目录未见承诺的转换源码副本。应按下文补齐，不需要扩大生产改造，也不据此改写原始Phase A成绩。

## Profile Factors and Freeze

**praise (non-blocking)**: P8/P9与P5/P7保持options及Thinking一致，只改为既有g2/g3通用引用说明；P10/P11只追加工具阶段说明；P12与P11保持policy和Thinking一致，仅将每次num_predict从4096改为8192。六次生成/全案180秒、工具schema、execute_tool与grade_answer都没有在这份增量中改变。

阶段说明仅提醒需要当前证据的任务先实际调用工具，最终字段约束适用于最后答案，不指定正确工具、参数、来源或真值。policy函数不读取case/oracle，不强制tool_choice，不修改模型输出。P8–P12仍是原生诊断profile，实际部署白名单和render函数均拒绝，不会把未下发给OpenCode的提示冒称部署收益。

AST常量与当前golden逐项一致；git diff确认旧P5/P6及g2/g3后缀字节未变，只新增p10/p11后缀。prepare保存有效policy原文、policy SHA、options/Thinking、工具schema和tokenizer SHA；run原有核验未弱化，新profile的篡改拒绝测试覆盖到P12。传入payload和每轮input_budget仍使用同一profile policy。

## Transformation and Full Source Set

`derive`先验证source的schema、exploration/selection、唯一有效seed/length维度、options/Thinking、完整policy与tokenizer/schema SHA；遍历源schedule，检查唯一ID、安全文件名、case原SHA及内部ID一致。QA可以留在原45案中但不被选为工具替补；工具项必须与声明seed×length×两种工具题的完整集合一致。缺项、重复、协议不符或预算超限会在创建输出目录前拒绝。

`neutralize`从原content重新计算三个marker前缀的整数token数，未从evidence_positions浮点反推；要求header、三个唯一且顺序正确的说明行、唯一题尾及原正文token计数。替换只使用重复` x`，保留marker和question原文。完成后重算最终三个前缀及总token数，不通过就拒绝。deepcopy只更新设计允许字段，expected、tool_plan、base_scenario_sha256与oracle_canary保持。

变换在内存中准备全部候选后才创建新目录，最后写manifest；不会因某一case准备失败而落下一个可运行的部分manifest。原背景逐字复制；中性初始预算由实际profile policy+相同tools重新计算，附父case SHA。manifest保存父manifest SHA、转换源码SHA、逐case父ID/SHA、前缀位置及前后预算；不能用case后缀把它们计成新增基础业务场景。

## Independent Read-back of Prepared Corpora

核对路径为 `data/phm_system_eval/thinking-context-v1/padding-{p5,p7}-{original,neutral}/`。每组manifest中的父manifest、转换源码、实际tokenizer SHA均匹配；每个schedule文件SHA及父case SHA匹配。有效协议字段与各自Phase A source一致，所选集合恰为3seed×3长度×2工具题，无重复或缺项，base_scenarios=6。

| Conditions | Cases per condition | 4K actual content tokens | 8K actual content tokens | 16K actual content tokens |
| --- | ---: | --- | --- | --- |
| P5 original / neutral | 18 / 18 | 1,988–1,989 | 6,085 | 14,276–14,277 |
| P7 original / neutral | 18 / 18 | 1,988–1,989 | 6,085 | 14,276–14,277 |

以上由本reviewer读取实际Qwen tokenizer并独立重新编码得到，非复用变换函数返回的计数。所有原/中性配对的三个整数前缀位置、完整正文token数、marker字节和题尾逐项一致；私有字段没有非法变化，oracle canary没有进入content。metadata的位置和derived_budget与独立计算一致。原背景文件与source逐字一致；中性P5/P7也全部18文件逐字一致。

该证明限于定义的正文和前缀控制；实际供应端完整模板的prompt usage仍需运行后单列。重复ASCII与原中文业务背景的语义、词汇和重复性不同，不能把此数据控制称作所有计算条件或“干扰强度”都精确相同，也不从它直接推出真实PHM收益。

## Tests and Read-only Log Evidence

| Existing evidence | Result and boundary |
| --- | --- |
| `guidance-red.log` | 13 failed、41 passed，4.23秒；包含新增profile及续轮尚未支持的红。 |
| `guidance-green-final.log` | 69 passed，4.39秒；profile单因素、旧golden、冻结篡改、部署拒绝及Thinking续轮。 |
| `padding-red.log` | 15 failed、9 passed，4.25秒；初始模块/变换尚未实现，不能把这些全称为已在运行实现上复现的边界缺陷。 |
| `padding-dimensions-red.log` | 2 failed、13 passed，2.01秒；真实复现重复声明seed/length未拒绝。 |
| `padding-green-final.log` | 51 passed，2.53秒；含当前源完整性、协议/身份和中性链执行覆盖。 |

这些是主Agent已执行的持久日志，本reviewer只读核验，没有重跑。相关unit覆盖原文不变、真值/question/位置、未知结构、源SHA/tokenizer/policy篡改、缺项/重复ID及重复维度。新的进程内E2E走实际execute_case与密封client/ScriptedBackend，中性工具链漏调用即使给出正确最终答案仍score0，完整依赖链才通过，oracle不进入request。P9/P11/P12的历史thinking原样保留及4096/8192实际payload也有覆盖。

### Remaining Verification and Archive Items

1. 当前新增unit没有直接命中 `_fit` 无法在有界搜索中找到精确token数的拒绝路径。补一条有效源结构、合法源token计数但中性不可对齐的确定性负控，并经derive断言整组无可运行manifest；不要仅通过删marker或改坏content_tokens在更早的结构检查失败。现有实际18对成功证明不能替代这一失败分支回归。
2. 当前manifest只有transform_sha256，数据目录中未见转换源码副本。按设计在消融首案前归档与该SHA相符的 `context_ablation.py` 精确字节，以及四manifest的完整冻结清单/顺序。可以由本次编排流程保存，不必让生产运行器增加职责；如果源码后来变化，不要把新文件冒充原转换版本。

两项均已即时通知主Agent。补充测试/副本不得修改已冻结case、父原文或评分；若将来转换代码确需修改，重新冻结完整四条件并保留旧版本，不能只替换生成失败的个案。

## Final Position

本轮未发现C/H实现阻断，已准备语料满足声明的精确配对和真值隔离。原生72次观察仍只涉及6个基础工具场景、三个长度、两个背景与两个Thinking条件；实际质量尚待测量，密封测试通过不能代替模型效果。按上述验证/归档补项完成阶段收尾，F-03后端门禁及新留出/真实PHM另行审查，不在本报告提前关闭。

## Final Read-back

主Agent已补永久负控 `test_uncalibratable_neutral_background_leaves_no_partial_corpus`。本reviewer独立读到该测试保留合法源结构与源token计数，仅使中性填充无法增加token，实际进入精确校准失败分支；经完整derive断言抛出对应错误且输出目录不存在。因此上述第1项验证补充已满足。持久组合日志 `data/phm_system_eval/thinking-context-v1/backend-gate-green-final.log` 为104 passed、4.68秒；此处只读取执行证据，没有重跑，也不由组合日志推定F-03实现已获审查。

第2项由主Agent明确安排在消融首案前注册转换源码副本及冻结清单。本报告尚未将承诺当作已完成归档；执行前须核对副本SHA与四manifest中的transform_sha256一致。当前新增C/H仍为0，可继续完成该运行前归档。F-03实现另用独立报告裁决。
