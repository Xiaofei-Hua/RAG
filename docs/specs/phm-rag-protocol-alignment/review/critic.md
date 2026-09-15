# Critic Report — PHM RAG Protocol Alignment

**Review object**: `requirements.md`、`design.md`、`tasks.md`及其引用的实际 RAG/字段探针证据；当前模型工厂、Grade链、prompt来源和签名实现。  
**Review mode**: 完整critic；热路径协议设计与降级不变量复核。  
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 0；Medium: 0；Low: 0。
- **结论：可进入所列红→绿实现。** 两条修改均针对已有实发反例，范围足够小；当前无须追加其他生产重构。
- 这是设计准入，尚无修复实现或永久回归证据，不将任何代码修复/真实质量验收标为closed。新增真实对照须独立登记，旧九案、两超时和一个502保持原样。
- 已读回最终设计第9/10/22行补充：默认profile继承/显式覆盖边界、仅Chat Completions、stream与invoke/bind覆盖，以及HTTP真实选择Ollama子类均已明确。准入结论不变。

## Findings

当前设计没有未缓解的新增finding。以下是实施时应保持的已定义合同及验收条件，不是扩大范围的功能要求。

## Evidence and Feasibility

### General Grade Prompt

`core/prompts/domain_profile.py:61` 的general默认system要求裸yes/no，而 `agent/skills/grade/skill.py:64–74` 实际使用 `with_structured_output(Grade, method="json_mode")`。已捕获的relevance/result=yes会被Grade的extra=ignore丢弃，两个已知字段均空后False；字段不匹配是已复现事实。

在唯一默认来源写明JSON及binary_score，并正确转义花括号，可以消除这处提示/解析合同不一致；不需要放宽解析器或提取推理中的答案。`data/profiles/general.yaml`没有覆盖prompts，实际会继承该默认；其他缺失此字段的profile也会继承，文档需按这一默认继承范围表述。aviation_phm的grade_system已显式使用binary_score，必须验证其字节和渲染不变，不能修改该既有覆盖。

提示明确不保证模型必然遵守，因此标准yes/no、原始未知键、空对象仍须在真实结构化链上验证。general human中的问题/上下文变量保持原契约，golden应使用完整system+human渲染，确认只含预期变量、JSON花括号是字面量，不把测试expected拼入模型上下文。

### Explicit Ollama Budget Dialect

两个工厂当前都创建ChatOpenAI。锁定版本的ChatOpenAI在 `_default_params` 与 `_get_request_payload` 将max_tokens改名，而实际字段探针已证明本机0.24接口只按max_tokens执行所请求8/32上限。显式 `LLM_API_DIALECT=ollama` 的局部适配比猜URL/模型更可审核，默认openai保留原序列化亦符合兼容要求。

已核查锁定LangChain的同步 `_generate`、异步 `_agenerate`、`_stream`、`_astream`及json_mode分支均经过 `_get_request_payload`。在调用父方法后只移动最终预算键，可以复用父类对默认值、invoke/bind覆盖、messages、tools、reasoning_effort和response_format的处理；不需重写完整SDK请求或另塞一个固定extra_body预算。无预算时不添加，最终只留一个max_tokens，冲突按父类已经计算的规范值处理，均应落实为wire断言。

本范围是已复现的Chat Completions路径，不据此承诺Responses API或所有第三方端点；不改GenerateSkill直接SDK调用的独立max_generation_tokens和重试行为。PHM bundle显式选择Ollama符合其现有固定后端，旧实验bundle不应事后改写。非法dialect在配置构造时明确失败且不打印原值，不能等真实请求发出后再静默猜协议。

## Invariants and Regression Conditions

| Contract | Design assessment / implementation check |
|---|---|
| Unknown ≠ 0 | Grade未知键/空对象仍False；不将供应端异常改成质量0。HTTP错误、缺usage、超时按原契约保留。 |
| Existing exception branches | `_grade/_agrade`内部重试耗尽返回True；外层execute/aexecute异常PARTIAL/rewrite，重写上限generate。测试分别触发，不能用同一个mock笼统验证“所有失败都保守”。 |
| Shared state and concurrency | 不新增消息、shared_state键、持久化或请求共享状态；适配只改本次父payload。 |
| Prompt single source | general默认单点修改；现有profile覆盖保留。启动日志及prompt-status同一集合增加整体Grade两提示，原generate/intent/per-doc仍被签名覆盖。 |
| Wire regression | 使用实际选中的Ollama子类及MockTransport捕获最终HTTP JSON；两个工厂、同步/异步/流式、工具、json_mode、默认预算与调用覆写均验证。只patch旧ChatOpenAI构造器可能绕过新子类，不能作为充分证据。 |
| HTTP E2E | client fixture下密封检索和供应端，实际fast路径发8192且保留答案/来源；另验证Grade结构化链的解析与路由，不能只调用Grade类或只断言适配器私有字典。 |
| Security and rollback | 不增加端点、权限、密钥输出或外部组件修改；不改已有不可信检索文本边界。回滚为最小提交和新bundle字段，无数据迁移。 |

私有LangChain方法是本方案明确接受的依赖边界，锁定版本及永久wire测试是缓解。测试应保留默认openai负控，证明未选择适配时仍发原字段，避免把修复变成全供应商行为改变。

## FMEA Scope Check

本次只对协议路径作风险核对，不涉及真实维修判定规则。

| Component | Failure mode | Impact | Design control | S | O | D | RPN |
|---|---|---|---|---:|---:|---:|---:|
| Grade prompt/JSON parser | 字段说明与结构化对象不一致 | 错误进入rewrite、增加耗时 | 单一prompt明确binary_score；真实链正负控；未知语义不放宽 | 3 | 3 | 1 | 9 |
| Output budget serialization | 预算键被重命名或覆写失效 | 应用预算未执行、结果被误归因为模型 | 显式dialect、父payload最终边界、双工厂wire与HTTP回归 | 3 | 3 | 1 | 9 |
| Runtime prompt signature | 修改Grade却签名不变 | 无法区分实验/部署提示版本 | 启动与状态接口同时纳入Grade系统/用户提示并断言一致 | 2 | 3 | 1 | 6 |

这些已由设计覆盖的失效不代表修复已通过；若实现仍可复现旧wire或Grade合同问题，应在实施评审重新作为阻断处理。

## Admission Boundary

`praise (non-blocking)`：设计保留原失败和异常分支，选择字段规范化与prompt单点修改，没有借诊断扩大为评分放宽、自动重试或模型任务简化。

红绿、完整密封矩阵与独立实现复核通过后，新的真实对照仍须捕获实际max_tokens及后端输出、图路径、整案截止和shared身份。有限单样本只能证明本次行为；即使观察超过4096，也不能自动推出质量通过或180秒内交付。Grade提示和预算同时修复后的端到端改善也不能分别归因给某一处修改，除非另有实际单因素证据。

本轮仅静态读取设计、现有源码和已归档证据；未运行测试、模型、服务、构建或下载，未修改业务代码或原始数据。
