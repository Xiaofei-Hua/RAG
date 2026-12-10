# Critic Report — qwen35-9b-focused

**Review target**: `requirements.md`、`design.md`、`tasks.md`，以及拟复用的 `scripts/model_capacity/{backend,contracts,cases,runner}.py`。本文所称 v2 为 2026-09-13 已纳入 F-01–F-03 的修订设计。
**Review mode**: 独立完整 critic；实现是离线评测冷路径，不修改线上诊断、检索、生成或权限边界。
**Review date**: 2026-09-13
**Execution boundary**: 本轮仅阅读源码与设计并写本报告，没有运行测试、模型、服务或修改业务代码。

## Summary

- Critical: 0；High: 2；Medium: 1；Low: 0。
- 上述三项均已获得明确的设计修订；**当前未覆盖的 Critical/High 设计阻断为 0，可进入红→绿实现**。
- 这是设计准入，不是实现、模型或交付验收。各 finding 继续 `open`，待实现、永久回归、验证与修复提交填写后再按 tracking 协议关闭。

## Findings

### F-01 — Reused transport loses partial evidence and hides missing GPU samples

`issue (blocking, must-fix)`；v2 已采纳设计修订。

- **id**: F-01
- **severity**: High。依据 critic §2 High(a)：常见成功路径可用，但异常流和缺测路径不足以支持 REQ-004 的证据与 unknown 契约。本次只影响评测冷路径，不将其夸大为线上安全诊断 Critical。
- **location**: `scripts/model_capacity/backend.py:70–140`，尤其 78–79、98–102、130–137；`docs/specs/qwen35-9b-focused/design.md:27–31`。关联 REQ-001/004、AGENTS §0.3、§6/§10 持久化隔离和 §1.1 测试纪律。
- **symptom**: 原实现先按行读取再解析；非 2xx 在读取正文前抛出，坏 JSON 或半行未完成时没有原始字节归档，超时只抛 metrics。即使前面已收到回答，调用方也取不到完整失败证据。采样序列为“有效值、None、有效值”时，78–79 行直接丢弃 None，得到看似完整的资源观测。以上是源码可达反例，本轮未执行故障注入。
- **impact**: 超时、HTTP 错误和测量失败不能被完整复核；未知显存可能被误当成已验证的共享 GPU 运行，从而产生无依据的模型分数或继续施压。
- **root_cause**: 旧传输接口面向最终成功对象及峰值，没有原始响应与采样完整性契约。
- **recommendation**: 按 `design.md:29` 给 `OllamaBackend.chat` 增加可选 `trace_path`，排他创建归档，HTTP 解码后的 body 字节先保存再解析，覆盖非 2xx、坏 JSON、半行与 timeout；finally 保留所有 GPU 采样和完整性。focused 执行器以缺测/null 为终止条件，先保存原始请求，不覆盖旧证据。按 27/31 行只在初始无驻留且身份持续匹配时取得和清理本次 owner，不能接管原有同 alias 模型。
- **verification**: 永久单元与进程内 HTTP 流反例分别发送正常首段后永久不换行、坏 JSON、带 sentinel 的非 2xx body；断言已有字节留存、主分 null、无下一案派发。注入 `[known, None, known]`，断言未知未被峰值掩盖。原 trace 路径已存在时不得覆盖。旧调用不传 `trace_path` 的契约保持。初始同 alias 驻留、digest 改变、取消未确认的场景均不得误清理或继续施压。
- **status**: open。设计修订已核对；尚无本功能实现/红绿/提交证据，不标 closed。

### F-02 — Post-response counts cannot enforce the fixed 64K experiment

`issue (blocking, must-fix)`；v2 已采纳设计修订。

- **id**: F-02
- **severity**: High。依据 critic §2 High(a)：工具历史增长和运行窗口复用的边界会破坏本补测的核心自变量，不能只依赖成功请求后的检查。
- **location**: `scripts/model_capacity/contracts.py:24–32`；`docs/specs/qwen35-9b-focused/design.md:7–9`。关联 REQ-001/002/003/004。
- **symptom**: 只按初始正文长度或事后 `prompt_eval_count` 检查时，56 Ki 档追加 assistant tool_calls、工具返回及 schema 后可能已越界再被发现。旧 `allocation_evidence` 对 `context_length=131072, requested=65536` 仍返回 `window_applied=True`，不证明请求在固定 64K 上完成。
- **impact**: 输入可能已被截断或运行在更大的窗口，仍被报告为 64K 长文/工具能力；不同档位失去可比性。
- **root_cause**: 预派发预算、事后入模观测、实际分配上限属于不同证据，旧 helper 只证明分配不少于请求值。
- **recommendation**: 按 `design.md:7–9` 在每次 dispatch 前对完整 messages、tool_calls、工具结果和 tools 使用同一固定 tokenizer 与规范 JSON 计数，加 1024 模板余量，估算上限 57344；超限不派发，null 并停止。实际窗口必须精确等于 65536，精确 alias/digest 与 full_gpu 独立检查。实际输入继续留 `prompt_eval_count`，小于可见 content token 下界超过 32 才判 confirmed；匹配仅称 `none_observed`，不宣称证明所有模板/工具字段绝无截断。
- **verification**: 覆盖初始请求与第二/三轮工具返回导致预算越界，断言后者没有调用 backend。覆盖实际 32768、65536、131072、缺值，只有精确 65536 满足窗口条件。覆盖缺 usage、输入下界减 33、边界减 32，以及实际输入超过 57344。全案 180 秒剩余预算到期后也不得再次派发。冻结全部 75 案前用同一预算函数检查初始 payload；如需裁剪，仅在任何模型结果产生前裁背景 padding，保留事实/oracle 并记录实际输入和位置。
- **status**: open。设计修订已核对；实现与反例验收待完成。

### F-03 — Length comparisons and format diagnostics need an explicit denominator

`suggestion (blocking)`；v2 已补齐契约，可并行编码。

- **id**: F-03
- **severity**: Medium。依据 critic §2 Medium(a)：场景复用和评分字段语义欠定义；无需扩展新的评测平台即可补齐。
- **location**: `docs/specs/qwen35-9b-focused/design.md:13–23,37`；复用风险参照 `scripts/model_capacity/contracts.py:9–20`。关联 REQ-002/003/005。
- **symptom**: 若长度参数改变基础事实 RNG 的消费顺序，则同 seed 的五档可能同时改变问题难度，不能把差异归因于长度。仅报告“strict 失败/字段正确”也会混淆非法 JSON、数组、错误类型与事实错误；旧 `fact_hits` 使用 `answer.get(key)`，缺少一个预期 null 的字段也可能被计为命中。
- **impact**: 将 15 个基础场景的重复观测误称为 75 个独立场景，或把格式失败称为遗忘，会夸大推荐与模型能力边界；缺 key 的 null 命中还会虚增缺证据正确率。
- **root_cause**: 基础事实与 padding 未明确独立，严格协议与诊断分数的字段存在性未单列。
- **recommendation**: 按 `design.md:15,23` 固定 15 个 `(seed, kind)` 的事实、问题、oracle、工具 DTO，跨长度保存同一 `base_scenario_sha256`，独立 padding RNG 只增长背景并移动证据。分别记录原始语法、对象形状、键/类型、字段值及引用；缺失字段不得因预期 null 得分，宽容解析只作诊断。报告按 15×5 说明分母，不改写旧 native/live 分数。
- **verification**: 对同基础场景五档断言事实/问题/oracle/DTO hash 一致；验证目标证据没有在 padding 中泄露或改写，日期规则唯一有效，missing 场景确实缺所需事实。golden 覆盖合法错值、数组、单层代码块、不完整 JSON、缺 key、显式 null 与字符串 `"null"`。工具链覆盖同批猜未来参数、重复调用、先错后改、最终答案正确但过程错误，均不得变成完整工具成功。oracle 只在离线评分器可见，不回灌消息或工具隐藏字段。
- **status**: open。v2 已采纳定义；语料、评分 golden 与冻结后的实际 hash 待验证。

## Invariant and Scope Review

| Area | Design decision and verdict |
|---|---|
| Failure semantics | 主分 null 与模型回答错误分离；超时/身份/资源失败停止剩余案，保留已收证据与未执行分母。F-01/F-02 需负控落地。 |
| Tool dependency | 三段依赖使用更早轮真实工具返回；同批预测、重复和修正不会清除已发生协议失败。确定性 DTO 仿真不称新 Java/DM 执行。 |
| Truth isolation | 随机基础事实、三处证据、版本有效日期与缺证据题有独立 oracle；引用和事实分开，无 LLM judge、评分反馈或真实诊断结论。 |
| Shared state and hot paths | 无 graph/shared_state、线上检索/生成/权限变更；不以当前模型 temperature=1 误触发 judge temp=0 规则。 |
| Persistence and ownership | 模块级输出根、排他创建、旧档案不变；boot/PID/start/cwd/argv 与 alias/digest 归属明确，既有 Ollama 服务不归本次管理。 |
| Security | 本地固定模型与合成只读工具，没有新增外网请求、管理员权限、密钥打印或 sibling 源码修改。原始记录只能包含本次请求与响应。 |
| Test and release gate | tests 内单元、golden、进程内 E2E 先红后绿，独立实现评审后再运行 GPU；当前不预填测试或提交。 |

`praise (non-blocking)`：修订保留了 strict 与诊断的区别、以真实跨轮返回检验依赖，并将新仿真题与旧 OpenCode/live 证据明确分开。已有短工具 12/15 与原版 PHM 11/24 作为不同协议的历史限制保留，不由新 75 案覆盖。

## Admission Conditions

三项设计修订足以进入实现，不再增加 Critical/High 设计阻断。实现验收时按上述反例核验，任何未知不以已知样本补齐。全部初始 payload 必须在模型运行前完成预算检查与冻结；每轮的预算函数与冻结检查一致。

一项不阻断的文档收尾：`design.md:35` 的回滚除新增脚本外，也应包含撤回可选 backend 观测扩展；旧调用/旧原始证据保持不变。该扩展已明确属于本次范围，不需要另起平台或额外授权。
