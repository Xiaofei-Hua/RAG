# Critic Review

## Decision

2026-10-29，独立完整模式设计评审。当前 0 Critical、1 High（`defended-with-alternative`）、0 Medium、0 Low；无剩余设计阻断，可以进入红绿实现。此结论只授实现资格，不授默认开启、真实全链路质量或性能资格。

已审 requirements/design/tasks，以及 `core/fast_mode.py` 提示构造、`agent/skills/generate/skill.py` 同步 SDK/异步流/异常降级、`models/llm_models.py` 用途绑定。未运行模型、测试或业务 helper，未改生产代码。G2 的 6/6 与 E11 的 42/42 是已有实验依据，不替代本组合后续验收。

## Findings

### F-01 — SDK 已拒绝 none 后，原共享 fallback 会再次携带该参数

- **id:** F-01
- **severity:** High
- **location:** 原设计 SDK 参数兼容段；`agent/skills/generate/skill.py:876–952`、`models/llm_models.py:218–219`。最终替代见 `design.md:15`。
- **symptom:** 原方案在候选 SDK 的 BadRequest 后先去参数重试；若该重试失败，再进入绑定了 generate none 的共享 `self.chain`，会向已明确拒绝该参数的服务再次发送 none。原长度重生成也可能丢失这次拒绝信息。
- **impact:** 热路径增加已知无效的实际请求，消耗请求预算并拖延或阻止原有降级；与一次正常生成、沿用原失败边界的目标冲突。
- **root_cause:** 兼容决定只作用于中间 SDK 重试，没有约束随后使用共享缓存链的 fallback。
- **recommendation:** 接受更小替代：取消新增 SDK 中间重试。候选 SDK BadRequest 直接进入原有 LangChain fallback，仅本次构造同一完整提示、`no_think=False` 的局部链；长度分支同处理。普通异常保持原链，不写共享链、模型或全局开关。保留 SDK 6144 和原 LangChain 预算各自语义，仍经 `work.run` 执行。
- **verification:** 已直接复读最终 `design.md:11,15,18,23`：实际 endpoint/实际使用模板资格、builder 成功与 none 耦合、局部无参数 fallback 和原预算均已明确。实施时用实际 HTTP mock 固化 400→fallback 成功/失败、none 仅出现在被拒绝尝试、原缓存链不变及取消不继续调用；修复提交、验证与永久回归仍待实现。
- **status:** `defended-with-alternative`。主线接受，独立 defender 同意；设计替代已落实，未冒称 `closed`。

**Conventional Comment:** issue (blocking, resolved by design alternative): 已知参数拒绝必须留在本次调用的降级决定中；撤掉新增中间重试，直接使用原边界的局部链足够。

## Remaining Assessment

- Fast 采用机械提取与兼容包装，提示仍以 DomainProfile 为单一来源；保留原规则选择、输入与失败行为，实际载荷回归可验证这一边界。
- Deep 候选只作用于最终生成。同步资格读取实际 SDK endpoint，chain 资格读取实际 LLM endpoint；所用模板须为 builtin general，builder 失败同时撤回候选提示与 none，避免仅关闭旧提示的思考。
- 三入口使用同一选择与渲染逻辑，保留各自原预算、正常一次生成、请求取消及原异常边界。无新增自由解释、数值解析或模型补写。
- generation evidence、核验、置信度、PII、受检发布及不可用 None 保持；完整规则可能增加声明和 judge 成本，设计已要求全链路分项实测。
- 六道已曝光题的多轮全质量及受检首正文目标仍为下一阶段证据；当前两个原始生成题的速度不能外推为默认资格，新留出尚未揭开。

## Cross Review

已收到 defender 独立裁决，与本报告 F-01 替代一致。不存在以设计通过替代实施四列闭环的结论。
