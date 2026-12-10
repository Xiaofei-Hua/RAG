# Ablation Implementation Defender Review

**Review date**: 2026-09-14  
**Scope**: P8–P12 的policy/options、`context_ablation.py`、对应unit/E2E/golden及已生成语料。依据 `design.md` 与 `padding-design.md` 独立审查；F-03后端门禁不在本轮范围。仅写本文件，未改业务、测试或结果；未运行pytest、模型、GPU或服务。实际tokenizer只用于只读重计数既有文本，未生成或覆盖语料。

## Verdict

当前有界实现没有新增 Critical/High 阻断。单因素profile、背景精确计数、真值隔离及完整工具分母均落实；本轮指出的“无法校准时拒绝”永久负控已由主Agent补齐。可继续首案前冻结准备，转换源码副本和四条件共同注册仍须在实际派发前归档。此结论不代表消融质量通过，也不替尚在独立审查的后端门禁背书。

## Configuration and Default Compatibility

`focused_eval.py:60–106` 的分支符合设计：P8/P9分别相对P5/P7只替换引用指导，P10/P11只追加通用工具阶段文字，P12相对P11只把num_predict从4096改8192。阶段提示没有给出正确工具名称、参数、来源ID或本案答案；P5/P6/P7旧引用文字和g2/g3既有文字保持原值。原 `focused_cases.py`、grader和工具schema无改动。

`tests/unit/test_phm_optimization_profiles.py:93–126` 固化上述差异与旧golden；`:129–167` 覆盖有效policy原文/SHA冻结、run拒绝篡改及部署CLI拒绝P8–P12。`configure_phm_component.py` 的部署allowlist保持原值。E2E `test_thinking_profile_preserves_reasoning_across_dependent_tool_rounds` 已包含P9/P11/P12，检查实际发给ScriptedBackend的policy、think、4096/8192及先前Thinking逐轮保留，不只是检查配置函数返回值。

## Background Transformation

- `context_ablation.py:42–64` 验证工具题类型、固定开头、唯一任务分隔符、三条标记顺序和源正文token数；从原全文前缀重新编码取得整数目标。`_fit:25–39` 有限校准并拒绝不可达目标；完整拼接后再次核对三前缀和全文，没有从浮点位置反算或放宽误差。
- `:65–72` 只在deepcopy上替换正文/变体ID/位置。完整任务后缀与标记原字节保留，expected/tool_plan/base_scenario_sha256/oracle_canary不变；没有从真值生成新提示。
- `derive:83–108` 核对声明维度、探索阶段、无selection、实际profile协议和tokenizer SHA；`:117–179` 拒绝重复ID、路径/文件名错配、源SHA不符、工具组合错配或声明工具集合缺项。它按源manifest声明的轴验证完整性，不硬编码18；本轮具体3×3×2的18案计划还须由共同注册锁定，不能事后改轴缩分母。
- `:137–171` 用相同实际policy对原/中性两臂重新计算完整预算，并在manifest保留两份结果，避免比较原case基于基础POLICY的旧估算与新实际policy估算。原背景按字节复制；新case仅更新设计允许的字段，保留父SHA。
- `:178–201` 在全部病例转换与完整性检查成功后才创建新目录，再写case与manifest；不会将校准失败子集当作完整可运行结果。派生manifest记录父manifest、转换源码和每案父SHA，保留原有效协议及探索属性。

## Independent Frozen Corpus Check

以固定Qwen tokenizer（SHA `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`）只读重算既有文件，未调用转换器或模型。结果全部一致：

1. `corpus-p8`至`corpus-p12`各15个唯一案，共75份case，与原P5中seed1101的对应病例逐字相同；实际manifest options、Thinking、policy原文及SHA与预定单因素关系一致。
2. `padding-p5/p7-original/neutral`四组各18案、各6个基础场景，共72份。逐份源/子文件SHA、父manifest/转换源码SHA均匹配；原背景与源文件字节相同，原与中性各自的P5/P7跨开关文件也逐字相同。
3. 72份均重新核对全文token、三个整数前缀位置及比例、完整任务、标记、真值、工具计划和oracle隔离；原/中性预算均按实际policy重新计算，全部与manifest一致。

此次核对的转换源码SHA为 `2b32b5bf018afd85ec6c7de9b78d044b0830963656c71df89c0832712966fbf1`，golden文件SHA为 `0235a5474e9469c0dab208d7cbbfe29859dc209a6db6880211859ed544f75d2e`。源码副本的额外归档仍按设计在首案前完成；哈希字段本身不等于已经保存了副本。

## Regression Evidence

只读核对持久日志：guidance为13 failed/41 passed，最终69 passed；中间 `guidance-green.log` 的1 failed/68 passed确为P12续轮测试仍硬编码4096，原日志保留，当前断言已按P12设8192。padding初版为15 failed/9 passed→24 passed；维度重复负控为2 failed/13 passed，随后组合51 passed。不同组合存在重叠，不把这些数字相加作为独立用例数。

初读时缺少不可校准目标的永久负控，现已补 `tests/unit/test_phm_context_ablation.py:139–153`：源文仍通过原计数，替代tokenizer让新增 ` x` 无法增加长度，要求命中具体校准失败异常且完全没有输出目录。这覆盖实际拒绝分支，不只是再验证一次可达的线性正控。主Agent提供的最新组合日志 `backend-gate-green-final.log` 结尾为104 passed；本reviewer只读日志并核对该测试源码，没有执行测试，也不据这个组合数字审定其中范围外门禁。

中性E2E正反例经真实execute_case路径运行：合法三步工具链可通过，直接给正确最终答案但漏调用仍为0；实际请求无oracle_canary。既有错误/重复调用与未来来源只能在后续合法回包后出现的用例保留，原grader没有通过文本修复替模型补分。

## Remaining Boundaries

72次观察是6个基础工具场景×3长度×2背景×2开关，均属暴露探索；原背景需要重新跑，不能借用旧成功子集。重复 ` x` 同时改变语义、语言/词汇分布和重复程度，即便成功也不证明所有自然长文改善。本地正文/前缀等token不等于完整provider模板或后续推理/工具历史长度相同，实际usage、资源门禁及null停止语义继续保留。P8–P12不能自动转述为可部署PHM优化，仍需选择、未暴露留出和真实共享链路证据。
