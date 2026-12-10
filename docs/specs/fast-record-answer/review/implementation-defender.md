# Implementation Defender — Fast Record Answer

**Date**: 2026-10-29  
**Scope**: 当前 E6/E7 生产 diff、永久单元/API 测试、定向红绿日志、冻结 E5 探针及 54 槽协议。  
**Independent verdict**: 未发现新增生产 Critical/High。实现符合已审范围；F-02 替代已落实并有永久红绿，提交闭环尚待补齐，保留 `defended-with-alternative`，不先标 `closed`。真实 54/168 质量与压缩收益均尚未取得。

## Implementation Assessment

`core/retrieval/comparison.py:121` 只在已有 owner 等于 anchor、固件字段开头且 anchor 有唯一明确 V 版本时检查赋值。字段使用完整匹配，大小写已由原文本归一处理；不同版本、复合值或未知值清 owner 后 continue，不转移到 peer。V5.2/V5.20 使用字符串身份，不作浮点归一。随后三个新字段仍受原赋值前缀约束；完整主体建立、peer/陌生主体及所问属性检查不变。该实施能阻断 F-02 的完整反例，同时恢复实际同版本记录及明确缺项的原证据路径。

永久测试 `tests/unit/test_typed_comparison.py:288` 同时断言 witness 和 `mark_facet` 信号：四个错误/不确定版本不会产出支持，score 保持 None；同版本、无显式版本主体及既有启动字段行为保留。未把待机输入功率当输出值，也未修改相关性阈值或缺值语义。适用范围仍是已审的有限字段与显式 V 数字版本，不是通用版本/归属解析器。

`core/prompts/answer_language.py:23` 仅将 how long 加入原疑问词后接助动词的规则。显式语言优先、French 不确定、引句屏蔽与 According to 前缀均沿原控制流；新增永久正负控覆盖这些实际边界。数值规则仅补不公开数据定界符，计算、关系、条件及来源没有改变。

`core/fast_mode.py:280` 的紧凑规则选择位于原 evidence-led 启用之后，并要求独立默认关闭 flag。非字符串/空规则不替换，格式错误在局部捕获，保留原 evidence-led；不因新规则失败走整体无引用基线。规则仍放在原 `fast_evidence_led_rules` 键下，原比较 guidance、语言渲染、numeric 追加、question reread 和引用系统提示继续生效。`.env.example` 与 `control_call_options.FLAGS` 已登记默认关闭及实验开关。

紧凑规则合写事实、直接答复和引用，保留条件、版本、单位、否定、建议性质及缺口范围；没有响应后补结论或缩短输出上限。模板测试对合法选择、无 evidence-led、None、空串、未知变量及非法格式均验证原 system/完整回退；没有用 mocked 正确答案代替真实质量验证。

## Evidence Read

| Evidence | Observed result |
|---|---|
| `fast-record-answer-local/unit-red.log` | 8 failed、103 passed：实际字段失联、how long、紧凑规则及内部标记约束未实现时失败。 |
| `fast-record-answer-local/api-red.log` | JSON/SSE 与两类原资料共 4 failed，记录旧 weak 路径。 |
| `fast-record-answer-local/f02-red.log` | 仅放行字段时 4 个冲突/不确定版本负例失败，5 正例通过；证明守卫修复的是新分支直接引入的归属错误。 |
| `fast-record-answer-local/targeted-green-final.log` | 197 passed，1 个既有依赖 warning；含当前永久测试。 |
| `fast-record-answer-local/targeted-green.log` | 初次绿仍有 4 个断言未计入固定应用提示的失败；日志保留，最终测试检查生成正文前缀并保留原提示。 |
| `fast-record-answer-local/frozen-probe-first.log` → `frozen-probe-green.log` | 临时实际输入回归 2 failed → 30 passed；保留最初 context 分隔及 P1 换行问题。 |
| `record-intro-full-matrix.log` | 最终 2482 passed、6 skipped、3 warnings，273.10s；退出阶段另有 swigvarlink warning，原日志保留。 |

上述日志均位于 `data/eval/readiness-recovery-20261025/`。本 reviewer 未重复执行测试。

新 `tests/e2e/test_fast_record_answer.py` 确实恢复真实 Fast 入口，使用真实 RetrievalWorkflow、ChatOpenAI adapter 和 MockTransport。两类记录在 JSON/SSE 路径各完成两次 facet 检索、一次生成，actual wire 带 none、紧凑规则和全部原证据；发布收据仍保留未知 grounding raw_score=None。它证明调用/发布契约，不证明真实模型会按 mock 文本正确答复。

## Baseline and Protocol Review

已只读比较冻结 archive 中 comparison/answer_language 全文与当前 HEAD 的旧文件，二者相同。临时 `configure_frozen_arm` 同时恢复旧 owner 函数及 numeric 静态别名、旧语言 regex 和原三条规则，作用于独立实验进程。新增回归用四条历史实际 HTTP 完整 payload 对照，并让两个原 weak 案例经真实 workflow 保持不生成；E5 不偷用 E6 的修复。

独立审阅发现的 54 协议继承文字已修正：9 次预热、每 scenario 6 个计划槽、E6/E7 各 18 完整质量及三臂原额度，与 schedule/metrics 一致。准备失败仍保留 None；原 E5 的零生成与新增回答成本单列。已独立核对六个完整 case 对象与原正式 42 中对应对象相同，完整 57 文档语料也整体相同；这些用于已暴露诊断，不称新留出。

## Adjudication and Readiness

| Item | Decision | Remaining boundary |
|---|---|---|
| F-02 High | `defended-with-alternative` 已实施并由 4 红负例、永久 witness/coverage 回归及定向绿验证 | 修复提交与最终四列记录未填前不标 closed。 |
| F-01 诊断口径 | 实施协议保留全 18 槽质量/测量、线性 P50/P95 与四个比值要求 | 不能以真实结果未产生就声称不恶化。 |
| 继承协议计数 | 已复读修订，无剩余冲突 | 不新增真实模型臂或门槛。 |

已交叉复读 `review/implementation-critic.md` 全文，其新增未解决 finding 为 0；关于 F-02 实施、真实 adapter、None、旧 E5 恢复与临时转义修正的事实均与本次独立复核一致，无需新增替代。F-02 的提交列待补，不因双方认可工作树实现而提前 closed。

当前实施无剩余阻断；最终提交/Ruff 记录及首调用冻结由主线完成后，可进入原 54 诊断。不能越过其质量/成本选择直接宣称 168 或正式验证合格；默认及第3/4步保持关闭。P4 属另一份实施报告。

本次只读代码、保存的测试证据与协议，并写本报告；未运行模型、检索、测试或生产 helper，未修改生产代码、原始结果或 HEAD。
