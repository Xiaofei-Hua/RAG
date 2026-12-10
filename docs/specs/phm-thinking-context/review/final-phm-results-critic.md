# Critic Report — Final Full PHM Holdout Results

**Review date**: 2026-09-16
**Review mode**: 独立冷路径结果审计，按完整 finding schema 与 FMEA 归档。
**Scope**: `final-holdout-v1/phm-execution` 的九案原件、`phm-thinking-context-final-phm.json`，以及主报告的 Final Native / Final Full PHM / Why Earlier 8K / Final Recommendation。仅只读解析、哈希和既有评分函数的纯数据重算；未运行测试、模型或服务，未修改原件或实现。

## Decision

- Remaining Critical: **0**。
- Remaining High: **0**。
- Medium: **1**（F-14，报告解释边界；当前文案修订已核验）。
- 九案结果可作为本轮受控工作流的有效留出证据归档。**质量联合验收失败**：报告 9/9、完整链 9/9，末轮事实 24/27，低于冻结的 25/27。不能将评审无 C/H 改写成模型质量验收通过。
- 本轮没有发现必须重跑模型、修改阈值或更换分母的证据问题。提交和 tracking 状态由主任务补齐，本报告不提前标记 closed。

## Verified Evidence

### Denominator and Scores

`attempt-ledger.json`、`completion.json` 和 `fixed-denominator-summary.json` 一致：seed 41/52/63 × 4096/8192/16384，精确九个唯一 case，attempted 与 completed 相同，not_executed 为空，safe_terminal 为 true。九份 `result.json` 与 completion 登记 SHA 相符，没有用 setup 失败替换或挑选正式成绩。

| History target | Strict reports | Full chains | Final facts | All probe facts | Strict probe rounds | Max actual input | Provider requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4096 | 3/3 | 3/3 | 8/9 | 15/18 | 5/9 | 14542 | 34 |
| 8192 | 3/3 | 3/3 | 9/9 | 15/18 | 2/9 | 20709 | 34 |
| 16384 | 3/3 | 3/3 | 7/9 | 13/18 | 2/9 | 29143 | 38 |
| Total | 9/9 | 9/9 | 24/27 | 43/54 | 9/27 | 29143 | 106 |

九份实际报告与各自冻结 oracle 的 report 全字段相等。以既有 `grade_probe` 的纯函数逻辑，逐条重算 27 份原始 probe 文本，strict 和各 fact_hits 均与原结果一致。27 轮中有 12 轮带 Markdown fence；17 轮全部事实正确，但只有 9 轮同时满足裸 JSON 和完整字段/值契约。格式诊断没有放宽主评分。

末轮三个错误保留在两个 case：seed63/4096 的 `handover_ticket_3=null`；seed41/16384 的 `handover_ticket_3=null`、`calibration_batch_2=null`。这些是已完成回答中的事实错误，不是不可用被改成 0。九案均有完整观测，unknown 为 0。冻结门槛仍为报告至少 8/9、链 9/9、末轮事实至少 25/27，不能用全部轮次的 43/54 或报告 9/9 替代末轮分母。

原生留出在本轮只作已归档结果对账：P12 的 30/45 严格通过、工具 18/18、问答 12/27，仍不满足 41/45 与 18/18 的联合门槛。三档同为 10/15 不代表能力等效；原生模拟工具成绩与真实 PHM 九案分别报告。

### Requests, Real Chain and Resources

106 个唯一 provider record 的 session_id、终态、usage 可用状态以及 request/response 原字节 SHA 与各案引用相符，SSE 结束标志存在。九个 session 各有三轮业务与三轮 probe 完成，结果没有缺测评分。最大实际输入来自 provider usage，不能用 4K/8K/16K 的历史目标长度代替；本轮最高 29143，没有测满 65536。

36 个选定业务回执的 public → private raw SHA 全部匹配；九个算法回执有各自不同的 execution_id、直接 POST 200 和 fresh_execution_verified。报告中的链是合成业务数据在原版 Web/OpenCode/Java/DM/算法/RAG/报告流程中的实际执行。原始 `live_chain.scope` 明确 CSV 存于 DM、IoTDB 是旁路服务，不能扩写成 IoTDB 数据路径或全部平台功能验收。

独立重算两套 GPU 原件，均无 None 样本，口径不得相加：

| Sampler | Samples | Peak used MiB | Min reserve MiB | Verification |
| --- | ---: | ---: | ---: | --- |
| Runner | 1121 | 14113 | 2190 | 每案 complete=true，样本数与 result 一致 |
| Controller | 1131 | 14088 | 2215 | 无 error，线程已停；覆盖各案派发首尾，相邻间隔不超过 2 秒 |

九案 elapsed_s 合计为 591.497 秒；这是案内耗时之和，不是含部署、索引、预热和清理的端到端墙钟时间。RAG GPU 归属与 Ollama 服务报告的显存/窗口证据沿冻结协议使用；不能把 `placement=full_gpu` 或正 size_vram 解释成独立测得的全层物理驻留比例。报告的余量结论限于本次单用户串行配置。

八个 cleanup 服务 owner 与启动原件一致，八端口均关闭；三个算法实例 before_cleanup.owner 与相应 seed owner 相同，instance_absent/template_absent/process_gone/port_closed 均为 true。卸载前绑定 daemon/runner，删除 alias 前同一 daemon 且 models=[]，结束后模型仍为空、临时 P4 alias 不在 tags 中。三个专用容器均已停止，系统 Ollama daemon 和原有缓存保留。没有把本轮受控停止的 SIGTERM 返回码误列为模型失败。

**praise (non-blocking)**：固定九案与 27 事实分母、严格格式与诊断事实分开、联合失败保留、两套资源采样分开以及带 owner 的终态清理，使任务成功和能力边界能够同时被复核。

## Findings

### F-14 — Cross-experiment Attribution and Verified Scope Must Remain Separate

- **id**: F-14。
- **severity**: Medium，`suggestion (blocking until wording correction)`。按 critic §2，属于结果契约/解释范围欠定义；仅冷路径文档，不改热路径、评分或原始证据，因此不套用热路径最低 High。
- **location**: `docs/research/phm-thinking-context.md:303`、`:314`、`:318` 及 `docs/research/artifacts/phm-thinking-context-final-phm.json` 的 interpretation；关联 AGENTS 的证据准确性与 `None≠0` 不变量。
- **symptom**: 初稿把 IoTDB 写进实际 CSV 数据链；用另一条 RAG 路径上的预算/Grade 缺陷解释旧原生 8K 漏工具，并使用排除硬容量原因的过强措辞；将无 source 字段的历史 probe 称为检索/引用测试。对照原始 live_chain.scope、probe oracle 和实验路径即可复现这三个解释偏差。
- **impact**: 读者可能把工作流辅助的受控结果推广为完整平台、自主规划、引用能力或已经确定的长度失效根因；原始九案分数本身不受影响。
- **root_cause**: 将不同执行路径、不同评分对象及旁路健康证据合并成同一能力与因果结论。
- **recommendation**: IoTDB 明示旁路；原生 Thinking/背景配对与 RAG 预算/Grade 缺陷分别归因；只说证据不支持“到 8K 就必然不能调工具”；probe 明示历史裸 JSON 字段和值。真实 PHM 范围同时注明合成数据、固定工具说明、compact DTO 和分阶段提示。
- **verification**: 已读回当前主报告三处及 artifact interpretation，逐项与 scope、27 份原文/真值及既有配对结果对账。当前均已按建议收窄；7 个 artifact 来源 SHA 和 9 个 result SHA 仍与原件相同，不改变成绩。该文档修订无需重新运行模型或测试。
- **status**: open（当前修订已由 critic 只读核验；待 defender 裁决及提交/tracking 归档，不伪称已有修复 commit）。

## FMEA

| Component | Failure mode | Impact | Cause | Control | S | O | D | RPN | Decision |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Research interpretation | 跨路径归因、旁路当数据链、probe 当引用测试 | 部署范围被夸大 | 实验对象混并 | F-14 的原件对账与限定措辞 | 2 | 3 | 2 | 12 | 当前文案修订已验证，无剩余 C/H |

## Boundaries and Evidence Binding

每档只有三个 seed，同一批 seed 跨长度配对，不能当作九个互不相关的业务模板；单次串行观察不证明统计显著、长度等效或 8K 最优。9/9 多轮报告和 9/27 严格 probe 测的是不同任务与契约，二者的差距只作描述，不能单独证明某种架构或多轮推理普遍更强。

“没有截断、压缩、裁剪、泄漏”以记录器、会话和 canary 门禁的可观测范围为准，不是模型内部状态的证明。推荐 8K 日常历史、16K 需复核档属于当前有限证据下的保守运行建议；没有并发、填满 64K、更大模型或真实设备安全诊断认证。本轮结果不支持解除人工复核或把未通过的联合门槛改称生产自主代理验收。

本次读回的派生 artifact SHA256：`41d9642ad0017d8f15d71dc1f0c6c6727101d6717fbd488660f9dc02fff48678`。其 7 个来源哈希独立匹配；关键原件为：

- completion: `5944b5e225625b0156edfbe9d4160244fa5b68fdd66f24cf344c3f1525d74dbf`
- fixed denominator: `b9db9a3bb442b0a82c48fc8b63416fb251effc705c97a1f66822918cc7e9af30`
- attempt ledger: `123aafaa12103414d54a7f84525f4d040ac965028507fc2040b63138944236dc`

本评审仅写本文件；没有回写原件、评分、分母或主报告。
