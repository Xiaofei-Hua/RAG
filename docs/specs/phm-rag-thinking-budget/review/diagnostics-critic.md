# Critic Report — RAG Budget and Grade Diagnostics

**Review object**: `grade-contract-replay.json`、`budget-wire-observation.json`、已保存的官方/锁定依赖源码、报告两个 Observed 段及 `rag-budget-v1/transport-probe-v1/registration.json`。  
**Review mode**: 有界只读诊断审查；不批准生产实现修改。  
**Review date**: 2026-09-15

## Summary

- 新增诊断/探针设计 Critical: 0；High: 0。
- 两项诊断的事实链及报告当前限定结论成立。四字段探针已按登记完成，实发 JSON、原始响应及 SHA 独立核对一致；结果只验证所测兼容接口的参数行为，不计质量或留出成绩。
- 原始九案、超时/null、已归档原生 P12/P13 结果不重算；生产修复仍须独立最小 spec、红绿及实机复核，本报告不提前审定修复效果。

## Budget Transport Evidence

独立核验 `t0-b8192/provider/58789cd702fd4142a41cdac7ee5e1d1f`：请求实际只有 `max_completion_tokens=8192`，不含 `max_tokens`；模型为既定 P2 别名，T0、reasoning_effort=high。原响应 `finish_reason=length`、completion_tokens=4096、最终 content 为空，reasoning 非空。请求/响应 SHA 与 observation 一致；其保存的别名参数仍为 `num_predict=4096`。

锁定 `langchain-openai` 版本为 **1.1.13**，`chat_models/base.py` 的实际 SHA 与记录的 `949781ab2cc8394e42b95061a2bae134bb8f632dd5cb791341b7760209be68f3` 相符。`ChatOpenAI._default_params`（约3150行）及 `_get_request_payload`（约3164行）都会把 `max_tokens` 改成 `max_completion_tokens`；RAG 工厂传入 `max_tokens` 因此不等于最终线上仍使用该键。

保存的 Ollama v0.24.0 / v0.34.0 `openai.go` 字节数与 source manifest SHA 均匹配。两份 `ChatCompletionRequest` 分别在103/115行声明 `MaxTokens json:"max_tokens"`，`FromChatRequest` 分别在584/669行由它映射 `num_predict`；两份文件均未声明 `max_completion_tokens`。

这些证据足以否定“本次 RAG B8192 已取得有效8192预算”的假设，支持后续直接字段探针。它们不证明所有兼容服务/版本都忽略该字段，也不能用本次0.24观测代替0.34实发测试；对0.34的结论限于已检源码不提供自动解决该字段差异的依据。报告不能据这批 B8192 的结果否定更大有效输出预算。原生 P12/P13 使用实际 `num_predict` 并有超过4096及达到8192的生成记录，不受本兼容接口字段问题影响。

## Grade Contract Evidence

三份原 Grade 请求均同时包含“只返回 'yes' 或 'no'”的 system prompt 和 `response_format={"type":"json_object"}`。`GradeSkill.chain` 使用 `with_structured_output(Grade, method="json_mode")`；锁定 LangChain 的该分支绑定 JSON mode 后接 `PydanticOutputParser`，后者调用 `Grade.model_validate`，不是先把原字典直接交给 `_parse_relevance`。

Grade 的 `extra="ignore"`，仅定义 nullable `binary_score` / `answer`，`is_relevant` 在二者均空时返回 False。独立按原 Grade 类对三份已捕获 content 作纯解析重放，字段与派生记录完全一致：

| Actual content | Parsed fields | Relevance |
|---|---|---|
| `{"relevance":"yes"}` | binary_score=null、answer=null | False |
| `{"result":"yes"}` | binary_score=null、answer=null | False |
| `{}` | binary_score=null、answer=null | False |

原响应 SHA 和四份 RAG source SHA 均匹配；`binary_score=yes` 正控为 True，no 和空对象负控均 False。直接字典 helper 虽能识别 `relevance`，该字段在实际链中已被 Grade 丢弃；`result` 连该字典 helper 也不识别，不能声称仅把原字典传下去便可修好两案。

原日志对应三次 Grade relevant=False → rewrite，支持“模型输出的 yes 没有穿过实际字段契约”的具体诊断。模型说 yes 不是检索真值本身，也不是整个图成功的证据。该路径解释已观察到的重写触发，不能证明它是全部199秒耗时、原生长文工具失败或所有质量问题的唯一原因。提示明确匹配既有 JSON 字段是可另行设计的最小修复方向；本轮不得放宽未知键或从推理中提取答案，原超时不改分。

已读回主报告的异常分支勘误，并与原源码核对：本次未知键/空对象是成功解析后得到 False；内部 `_grade` / `_agrade` 调用或解析异常重试耗尽则返回 True；外层异常才走 PARTIAL/rewrite，并在重写上限处转 generate。因此不能把所有异常统称为保守 False/rewrite，本诊断不提议改变这些不同路径。

## Four-field Probe Admission

登记 SHA 为 `5a97d04278b5937a27a03be5b4feaf7a229da348273fe2b67c9830584f10d286`。四 payload 除预算键/值外完全相同：`max_tokens=8/32`、`max_completion_tokens=8/32`，各只含一个预算键；T0、none、非流式及顺序输出100个整数的输入固定。登记引用的两个 source SHA 均匹配。

执行与判读应保持以下边界：

- 直接向固定0.24的 `/v1/chat/completions` 发送冻结 JSON，可经现有透明 recorder；不能通过会再次改名的 ChatOpenAI 构造这四请求。保存最终实发键与原始响应。
- `completion_tokens` 超过请求值，证明该次调用没有按该字段执行所请求上限；不能泛化为所有服务均不支持。legacy 8/32 均以 length 且相应 token 数结束，可作为本次字段生效正控；自然提前 stop、缺 usage 或未知终态均不得被算作预算约束通过。
- 两字段同时存在时的优先级不在本探针范围。none/短生成字段正控也不等于已完成 RAG 的 high/8192质量及流程验证。
- 等原九案及后台请求完全结束并清理后，重新核0.24版本、同digest、空初始驻留和本次ownership；沿用180秒期限及未知终态停派发，不与当前正式模型任务并行，不重跑被诊断的原案。

`praise (non-blocking)`：登记预先区分字段传输、上限生效和模型质量，允许“不确定”，没有将自然短回答当成字段生效证明。当前报告也保留了原始失败，没有中途改变生产提示或评分。

## Completed Probe Results

四份 `request.json` 与登记 payload 完全一致；各自请求/原始 `response.body` 的 SHA、响应 content、usage 及 finish_reason 与 `result.json` 一致，均为 HTTP 200：

| Actual field | Requested limit | Completion tokens | Finish reason |
|---|---:|---:|---|
| max_tokens | 8 | 8 | length |
| max_tokens | 32 | 32 | length |
| max_completion_tokens | 8 | 292 | stop |
| max_completion_tokens | 32 | 292 | stop |

两个后者的 content SHA 相同，但整个响应包含不同 id/时间，原始响应字节及 SHA 各自保留。该对照表明本机所测0.24接口按 `max_tokens` 约束生成，而这两次 `max_completion_tokens` 请求没有按其值约束上限。它与已检源码及 RAG 实发记录互相支持；仍不等于完成 high/8192 的 RAG 质量验证、不检验双键优先级、不推定全部失败只有此一原因。

登记时间05:24:28早于执行 owner05:29:26及四次请求05:29:31–38。owner 引用登记 SHA、此前清理 SHA、0.24.0和空初始驻留；各次驻留均为冻结 digest `306e7440…7890b0f`、context_length=65536。此次保存了明确 `done_reason=unload` 回执，随后05:29:39的驻留观察为空；这次显式卸载证据不能回填为早前超时收尾曾执行过卸载。四个单次 GPU 观察只支持本次字段探针的资源记录，不作为完整性能曲线。

**Final disposition**: 新增 Critical/High 为0；诊断与这四个字段探针结果可按上述范围接受。生产修复及后续 RAG 对照另行评审。

本轮只读源码、JSON/响应与 SHA，并对已捕获 Grade content 做纯解析核对；未运行 pytest、模型、服务、构建或下载，未修改业务代码或原始数据。
