# Defender Report — RAG Budget and Grade Diagnostics

**Review date**: 2026-09-15  
**Scope**: 两份诊断记录、原请求/响应、锁定依赖与官方源码、报告两个 Observed 段、四字段探针登记；完成独立核验后读取 `diagnostics-critic.md`。仅写本文件，未运行测试、模型、服务、构建或下载。

## Decision

本次诊断及探针设计新增 Critical / High 均为 **0**。两项协议问题的事实依据成立；报告可以保留当前有限结论，四字段直接 HTTP 探针具备实施依据。这不表示生产缺陷已修复，也不替代后续修复的 spec、红绿或真实 HTTP 验证。

| Critic observation | Decision | Independent evidence |
|---|---|---|
| Budget Transport Evidence | accepted | 实发 8192 的键、4096 耗尽响应、锁定 LangChain 改名及两版 Ollama 映射互相吻合；不能把这批 RAG B8192 当作有效预算对照。 |
| Grade Contract Evidence | accepted | 原三份响应按原 Grade 类纯解析，结果与归档逐字段一致，实际日志三次 False → rewrite。 |
| Four-field Probe Admission | accepted | 四份冻结 payload 除预算键/值外相同；直接发送避免再次被 LangChain 改名，判据允许不确定，保留未知终态停止条件。 |

五步裁决：①事实由下列源码、原始字节及 SHA 支持；②预算与 Grade 路径均已有实际触发，探针条件可达；③修正文案和单独字段诊断成本小，足以避免把兼容接口缺陷误判成模型预算效果；④本轮范围是诊断及实验准入；⑤采用“保留原九案与 null、区分请求值和生效值、另立最小修复”即可满足本轮目标，无须现在修改生产链。critic 未新增正式 finding ID，本报告不另造编号或提前关闭历史问题。

## Budget Evidence

独立核对 `t0-b8192/provider/58789cd702fd4142a41cdac7ee5e1d1f`：请求只有 `max_completion_tokens=8192`，没有 `max_tokens`；T0、reasoning_effort=high。响应为 length、completion_tokens=4096、content 为空、reasoning 非空。请求与响应 SHA 均匹配 `budget-wire-observation.json`；该记录的模型参数仍为 num_predict=4096。

本机锁定且实际安装的 `langchain-openai==1.1.13` 与 `uv.lock:2187` 一致。`models/llm_models.py:137` 将配置传给 ChatOpenAI 的 max_tokens；锁定 `chat_models/base.py:3151`、`:3166` 在默认参数和最终 payload 中改名为 max_completion_tokens，文件 SHA 与登记的 `949781ab…be68f3` 一致。保存的 Ollama 0.24.0 / 0.34.0 `openai.go` 文件长度及 SHA 全部匹配 source manifest；ChatCompletionRequest 在 `:103` / `:115` 仅声明 max_tokens，FromChatRequest 在 `:584` / `:669` 将其映射到 num_predict。

因此“应用要求 8192”不能转述为“后端已经采用 8192”。本机 0.24 的观测不等同于已实际测试 0.34 的该接口；两版已检源码只能说明升级本身没有解决字段差异的依据。原生 P12/P13 的 num_predict 实验不受此字段诊断影响，原 RAG 结果不重算。

## Grade Evidence

独立核验三个 provider ID：`60cc577477994eafabf59b839c8a80c2`、`d8ca424fc0df45f8b149acb5967663c0`、`6da2686541b046a48837ddfd206775b7`。各 request/response SHA 均与原 record 及诊断一致；请求同时要求裸 yes/no 和 json_object，实际 messages 没有 binary_score/answer 字段说明。

`GradeSkill.chain`（`agent/skills/grade/skill.py:66`）选择 json_mode；锁定 LangChain `base.py:2251` 绑定 json_object 并使用 PydanticOutputParser，后者在 `langchain_core/output_parsers/pydantic.py:28` 调用 model_validate。`agent/context/state.py:113` 的 Grade 忽略未知字段，两个 nullable 字段均空时 `:138` 返回 False。

本轮仅 AST 抽取原 Grade 类和 `_parse_relevance`，使用锁定 Pydantic 2.13.1 对已捕获内容做纯解析，没有导入应用或调用 LLM：

| Original content | Parsed fields | Structured verdict | Direct dict verdict |
|---|---|---|---|
| `{"relevance":"yes"}` | binary_score=null、answer=null | False | True |
| `{"result":"yes"}` | binary_score=null、answer=null | False | False |
| `{}` | binary_score=null、answer=null | False | False |

三条归档和 binary_score=yes / no / 空对象三条控制均逐项一致；四份应用源码 SHA 也全部匹配。原 `t1-b4096/rag.log:160`、`:177`、`:194` 分别记录 False → rewrite。直接把字典交给 helper 并不能同时解决两个非契约字段；模型表达 yes 也不是检索真值本身。

已指出并回读报告的异常措辞修订：未知字段/空对象成功解析为 False，和 `_grade` / `_agrade` 内部异常重试耗尽后 return True（`skill.py:254`）是不同路径；外层异常另有 PARTIAL 路由。提示匹配既有字段是后续最小设计方向，本轮不批准调整异常降级、不从 reasoning 提取答案，也不把该缺陷说成全部耗时或全部模型失败的唯一原因。

## Probe Boundary and Evidence Identity

冻结四请求为 max_tokens=8/32 与 max_completion_tokens=8/32，每份只含一个预算字段，其余 payload 完全相同。应直接发送冻结 JSON，保留实际预算键、响应原文、finish_reason 和 usage；legacy 两档各以 length 达到指定 token 数才构成此次上限正控，自然提前结束或缺 usage 不构成通过，超过上限则证明该次调用未执行所请求上限。它不覆盖双字段优先级，也不替代 high/8192 的 RAG 验证。

原九案及后台终态、已核验所有权的清理完成后，才重新检查固定 0.24 / 同 digest / 初始空驻留并串行运行；保留 180 秒和未知终态停止规则。本轮只裁决登记及既有诊断，未把随后完成的四案探针结果、最后 T1-B8192 成绩或清理作为已独立审过的结果。

| Evidence | Independently checked SHA-256 |
|---|---|
| grade-contract-replay.json | `2e088b866387345e06f9b5b3784f2403c80f767c260c6572b754c5e9fad4900e` |
| budget-wire-observation.json | `1858d459cd84ac59fbe5f7fa9b7c23fe9d6427a8eb8c02d1e38e04ae5a0080a6` |
| transport-probe-v1/registration.json | `5a97d04278b5937a27a03be5b4feaf7a229da348273fe2b67c9830584f10d286` |

登记引用的两份 source SHA 均匹配。以上是已捕获数据的独立读取与解析证据，不是新增测试成绩、运行时重演或生产修复验收。
