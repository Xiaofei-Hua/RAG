# Defender Report — Deep Shared Final Generation

**Date**: 2026-10-29  
**Scope**: REQ-001–005、修订后 design/tasks；当前 Fast 构造器、GenerateSkill 同步 SDK/异步流式/降级、用途策略及 grounding 状态。先独立读代码与设计，再交叉 critic F-01。未运行模型、测试或业务 helper，未读未揭留出，未改生产或 HEAD。

## Verdict

可进入既定红绿实施。**Critical 0；High 1，已 `defended-with-alternative`；无剩余设计阻断。** High 仅在设计层面解开，尚无修复 commit/永久回归证据，不标 closed。正常一次最终生成、默认 false、完整核验后发布和原预算保持。

G2 的独立审计确为两臂各 6/6，组合具备进入正式接入设计的依据；这不是复杂题、实际 SDK/async/降级或用户受检正文已经通过。E11 的完整广题结果支持继续保留 full，不能代替本次 Deep 全链路验收。

## Adjudication

| Finding | Severity | Decision | Evidence / design revision |
|---|---|---|---|
| F-01 SDK 参数拒绝后降级链再次绑定已拒参数 | High | defended-with-alternative | 原 `agent/skills/generate/skill.py:943–952` 会进入 self.chain；新用途绑定会在该链重新附加 none。修订 `design.md:15` 删除额外 SDK 去参数重试，直接沿既有 SDK→LC 边界使用本次局部完整提示＋no_think=False 链；`:23` 已列成功/失败和取消回归。 |

### F-01 Decision Tree

1. **事实**：独立读 SDK 主调用 `skill.py:876–887`、长度分支 `:897–914`、异常降级 `:943–952` 和 `models/llm_models.py:218–219`。初版拟新增 SDK 去 none 重试，若该重试失败，外层 catch 会落入已绑定 generate none 的 self.chain，事实成立。
2. **触发**：本地服务明确拒绝 none（400），SDK 无新参数的重试又失败；随后 LC 将再次发送已知拒绝的参数，再进行自己的兼容降级。它在一次 SDK→LC 边界内引入多余尝试、消耗生成预算，属于热路径兼容分支未闭合，High 合理。
3. **成本与影响**：无需新增持久化能力缓存或扩大错误分类；消除新中间重试、选择本次局部 legacy 参数即可，成本低于维护多层兼容状态。
4. **范围**：直接属于 REQ-003 的新参数兼容，不是另一个系统性重试项目。保留现有外层失败重试、长度重生成及其预算；“正常一次”不能被报告成所有异常路径最多一次。
5. **替代**：已复读 `design.md:15`。BadRequest 直接沿原一次 LC fallback，用同一 builder 完整消息和不附 none 的局部链；不修改 self._chain、共享 LLM/profile 或环境。SDK 的 6144 与原 LC 的预算字段各自保留，长度分支若拒绝也沿该路径。普通异常继续原候选链；每次 fallback 仍经 work.run，取消/预算失效不继续模型调用。该方案更少一层，关闭原发现；实施测试及四列证据待后续闭环。

## Independent Assessment

| Boundary | Assessment |
|---|---|
| 共享构造器 | `core/fast_mode.py:299–433` 现有规则拼接、语言/比较选择和可选 numeric 可以机械提取；Fast 包装仍按自身原 flags 和 fallback 调用，不由 Deep 改 FAST 环境或公共 profile。原 Fast golden/实际 HTTP 等价已列为验证，不能以代码搬运代替它。 |
| 候选资格 | 初版“config==active”不能排除 active general 本身改过生成模板。已补 `design.md:11`：只比较本分支实际使用的生成/引用/重读/evidence/comparison 规则与 builtin，并要求 skill 模板对应；不拿无关 refusal 等整份 profile 作限制。SDK 以实际 SDK endpoint 判断，chain 以实际 self.llm endpoint 判断，避免注入模型与全局 SDK 地址不同时误判外部调用。 |
| 提示与参数共同选择 | 只有 builder 成功才允许 none；默认关闭、定制相关模板、外部 provider、缺规则时，新提示与新参数一起撤回。不能在模板回退之后又凭全局 flag 自动关闭思考。这直接防止重现已失败的旧提示＋none 组合。 |
| 消息与预算 | G2 两题无 numeric 派生，因此 Deep 选择 full/citation/reread/comparison、关闭 compact/contract/numeric 可以复用已验完整消息。SDK 原 `max_generation_tokens=6144` 与温度/模型/timeout 保留；异步使用原 LLM 的 legacy 字段，包括当前 4096 行为，不顺带启用预算兼容。相同提示不等于跨入口预算相同。 |
| 用途隔离 | 新 generate policy 仅用于最终生成，不能全局替换模型；agent/intent/grade/judge 策略保留。模型选项应绑定到实际模型 runnable，再与共享 prompt/解析器组合；已列各入口实际 HTTP 回归可验证该契约，而非只断言配置对象。 |
| 请求局部与取消 | prompt render 使用当前 question/context，既有 chain 按启动配置缓存；新开关切换须重建实例。BadRequest 的降级选择是调用局部变量，不写共享链。work.run/stream_run 保留请求状态和预算边界，正常成功一次生成，失败和原长度重生成实际调用另记。 |
| 来源与 unknown | 当前 `skill.py:733–737` 传实际 kept generation_evidence，`:767–803` 完成 grounding 后返回；`_effective_grounding` 在 degraded/unknown 时返回 None。新方案不改这些路径、来源映射或输出检查，不把未核验值填零或满分。共享提示不替代 NLI。 |
| 发布与有效收益 | 现有异步只写固定 status，完整收集正文、核验后交给后续检查，不发布草稿。full 可能增加重复事实和核验调用，需真实 QA 将生成、核验及客户端受检首正文分列；G2 原始首正文收益不能直接替代目标 P50 降25%/P95不恶化5%。 |

## Verification and Limits

三段式已包含真实 SDK/async/LC MockTransport、G2 golden、默认/定制/缺规则回退、取消、并发及实际 Thinking API 检查后发布、PII 和 unknown。F-01 的 red→green 应覆盖候选 SDK 拒绝后局部 fallback 成功与失败：该既有降级边界不能重新加 none；不要求增加模型预检。Fast 原行为、参数、逐字消息和既有降级一起验，定向后执行规定矩阵。

随后原六题、两臂三轮 c1 全链路需重新审全部回答和核验理由；P4 历史通过不豁免新的错误声明。精确 flags/顺序/物理调用/缺测口径仍在首调用协议冻结，不把本报告视作已审不存在的实验结果。新留出保持未揭，最终默认及第 3/4 步仍待相应精确组合资格。

没有新增需转单的范围外 finding。已正式复读 `review/critic.md`，其 F-01 High、已落实替代及 0 剩余设计阻断与本人独立判断一致。当前只授红绿实现资格；修复提交、验证与永久回归待实施，F-01 不标 closed。
