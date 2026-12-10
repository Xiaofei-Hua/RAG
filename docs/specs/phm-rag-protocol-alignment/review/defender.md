# Defender Report — RAG Protocol Alignment

**Review date**: 2026-09-15  
**Scope**: requirements/design/tasks、现有 Grade 链、双模型工厂、锁定 LangChain 序列化、PHM bundle、提示签名及既有测试。先独立静态核验；未编写业务代码、执行测试或启动服务/模型。

## Admission

当前设计新增 Critical / High 阻断均为 **0**，可进入已规划的红→绿实现。两处修复直接对应已捕获的协议失配；显式方言选择与 general 默认提示修改是合适的最小边界。实现、永久回归、完整矩阵、新实机结果及 commit 均未提前验收。

## Independent Assessment

### Grade Contract

`core/prompts/domain_profile.py:61` 的默认 system 只要求裸 yes/no，而 `agent/skills/grade/skill.py:66` 实际使用 Grade 的 json_mode。锁定 LangChain 最终绑定 json_object 并调用 PydanticOutputParser；`agent/context/state.py:113` 忽略未知字段，空字段结果为 False。此前三份原输出及日志已经验证 relevance/result=yes 被丢弃后进入 rewrite，本轮无需推断新缺陷。

只将默认 system 对齐为 binary_score 的 yes/no JSON，配合双花括号和渲染 golden，能修复表达契约；无需扩展接受字段、修改 Grade 或重写次数。`data/profiles/general.yaml` 继承该默认；缺少该字段的自定义 profile 也会继承新默认，当前设计修订已明确说明。`aviation_phm.yaml:68` 已显式要求 binary_score，验证其原字节及渲染不变即可。

当前 human 尾句询问 yes/no 值并不要求“只能返回裸字符串”，保留它与更明确的 system JSON 约定兼容。必须保留未知对象/空对象 False、内部调用或解析异常重试耗尽 True，以及外层异常的现有 PARTIAL 路由，不能用一条统一“异常都 rewrite”测试替代真实分支。

### Explicit Provider Serialization

`models/llm_models.py:137` / `:225` 分别构造 singleton 和 custom ChatOpenAI。锁定 1.1.13 的 `base.py:3151` / `:3166` 将 max_tokens 转为 max_completion_tokens；同步、异步和流式聊天路径均调用 `_get_request_payload`（`:1453`、`:1713`、`:1384`、`:1643`）。因此选中局部子类、先调用父序列化、再将最终有效键改回 max_tokens，可以覆盖本次真实 Chat Completions 路径，并保留 invoke/bind 已合并的值。

父类 `:1527` 合并默认参数与调用 kwargs，子类无需复写消息、工具或 SDK 请求体。没有预算时不添加；存在冲突时按父类最终 max_completion_tokens 归一化且只保留一个预算键，这一规则可测试且不会固定死 4096/8192。显式 LLM_API_DIALECT=ollama 比猜测 URL/别名更稳妥；默认 openai 保留原序列化，非法值不含原值的配置错误符合既定边界。

本轮已审的是 Chat Completions，包括实际 json_mode 与普通函数工具；不能将该单键适配表述成新增 Responses API 支持。当前工厂和本案工具不要求扩展该接口。私有方法升级风险应由实际 wire 回归发现，不在本步更换依赖或另写通用供应商框架。

### Deployment and Signature

PHM 生成器在 `scripts/configure_phm_component.py:103` 已明确使用 Ollama origin/模型，因此只对新生成 rag.env.json 显式加入方言配置有依据；其他默认 OpenAI 部署不变。既有冻结 bundle/原实验不应原地更新或重算。GenerateSkill 的独立直接 SDK 预算不属于此次 LC 字段改名范围，不能用该分支冒充真实 HTTP 异步链测试。

`api/main.py:189` 和 `api/routers/chat.py:616` 当前签名均漏掉整体 Grade 的 system/human。两处同时加入同一顺序的 GRADE_SYSTEM_PROMPT/GRADE_HUMAN_PROMPT，保留其余原项，符合本次提示变更可追溯要求；不需要修改 REST 返回字段或 generate/intent 提示正文。模块配置、模型及链存在缓存，部署生效证明应来自新进程的环境/签名/实发请求，不能只编辑环境文件便声称当前实例已切换。

## Implementation Evidence Required

- 新 wire 测试必须实际选中 Ollama 子类并通过 MockTransport 捕获 SDK 请求；仅 patch 旧 ChatOpenAI 构造器或断言子类名不足。现有 `test_llm_reasoning_config.py` / `test_rag_reasoning_config.py` 的构造替换需注意这一点，使用隔离客户端与缓存状态，避免测试绕过适配器。
- 双工厂覆盖默认 openai / 显式 ollama、配置预算、invoke/bind 覆写、无预算及冲突规范化；同步、异步、流式、工具/结构化链应保留 Thinking、messages、tools、response_format，最终只改预算键。以完整非预算字段对照支撑“未改其他契约”。
- Grade golden 验证字面 JSON 和仅 context/question 两个模板变量；实际链验证标准 yes/no 路由，保留原未知键/空对象和异常回退。进程内 client E2E 应执行真实 fast→工厂→异步 SDK 路径，检索及供应端密封，保留答案/来源断言。
- 签名测试既核 Grade 变动可被两处观测，也保留原 generate/intent/per-doc 覆盖。记录 red/green、完整既定矩阵、升级风险及新的实发证据；无前端变化，不需要借本步扩大浏览器范围。

修复后的实机比较只能另立登记、使用已暴露题目，保留原九案 6×200 / 1×502 / 2×timeout。有效字段正控、是否生成超过4096、最终可见答案及图期限是不同证据：自然短答不等于上限未生效，也不能据一次成功推断完整 PHM 验收。资源/身份/未知终态停止条件继续沿用，未来45/9案留出不受本轮诊断调参污染。

## Decision-tree Record

独立五步结论：①两条问题有原字节与真实日志，事实成立；②实际 general Grade 和 LC 工厂路径可触发；③局部提示与单键适配成本低于重构供应端/模型选择；④均在新 REQ-001–005 范围；⑤当前方案已采用更小替代，保留解析、重试、默认协议和旧实验。故接受设计边界，没有依据提出额外 C/H 或扩大未复现修复范围。

独立核验后已读回正式 `review/critic.md`：无新增 finding ID，其准入结论及各项验收条件均 **accepted**，无需虚构逐项编号。也已读回 design 的默认继承、仅 Chat Completions、同步/异步/流式及 invoke/bind、E2E 实际选择适配子类四处修订。当前可编码；实现、测试、实机效果与 commit 仍待后续证据，不标 closed。
