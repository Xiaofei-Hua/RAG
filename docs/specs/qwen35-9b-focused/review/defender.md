# Defender Review — Qwen3.5 9B Focused Evaluation

**Date**: 2026-09-13。
**Target**: 三段式规格、已纳入修订的 design v2、`review/critic.md` 与拟复用的 `scripts/model_capacity/{backend,contracts,runner,cases}.py`。
**Mode**: 独立只读设计评审，先核对源码再对照 critic；未执行测试、模型或服务，未修改实现或其他组件，仅写本报告。

## Decision

**设计准入通过，未覆盖的 Critical/High 设计阻断为 0，可以进入先红后绿实现。** 两项 High 和一项 Medium 的事实及触发边界成立，v2 已采纳可实施的修订。当前只是设计准入，三项均保持 **open**，等待实现、永久负控、验证和 commit/tracking；不将准入当作 GPU 实测或交付验收通过。

现有用户授权覆盖这次 RAG 内补测，无需再次确认。新 75 案是原生 Ollama 模型调用与 PHM DTO 仿真工具，不能称为新一轮原版 PHM 全链测试；既有 live 24 案及旧短工具分数保持独立。

## Verdict Table

| Finding | Severity | Decision | Independent evidence | Accepted design |
|---|---|---|---|---|
| F-01 | High | accepted | `backend.py:78` 丢弃缺失 GPU 样本；`:98`–`:102` 在原始正文留存前抛 HTTP/JSON 错误；`:130`–`:137` 超时仅带指标 | `design.md:27`–`:31`：可选原始流观测、完整采样、空驻留与本次 owner、失败停止 |
| F-02 | High | accepted | `contracts.py:29` 的 `>=` 能接受 128K 驻留；旧执行器追加工具历史后没有新设计要求的逐次输入预算 | `design.md:7`–`:9`：派发前完整预算、明确截断阈值、精确 65536 |
| F-03 | Medium | accepted | `contracts.py:19` 用 `get` 会将缺 key 与显式 null 混同；长度归因需固定业务场景 | `design.md:15`、`:23`：15 基础场景×5 长度及独立格式/值/引用诊断 |

## Five-step Decisions

### F-01 — Observable Failure and Ownership

1. **Fact**：旧 `OllamaBackend.chat` 只将成功终态对象和聚合指标返回调用者。`message` 是局部变量，超时异常没有部分文本或原始 body；有效/None/有效的 GPU 序列也只留下两个有效值。现有 `tests/unit/test_model_capacity_deadline.py:11` 的反例仅断言取消与部分指标，不能充当本次原始字节留存证明。
2. **Reachability**：首段正常后卡在无换行半行、带正文的 HTTP 500、坏 JSON，以及采样中途缺失，均会进入这些源码分支。这是静态可达性核验，本轮没有执行注入。启动前已驻留的同 alias/digest 也不等于本次加载，不能据模型名接管清理。
3. **Cost**：给冷路径后端增加可选 `trace_path`，先保存 HTTP 解码后的原始 body，再解析，成本可控；finally 保留全部采样与缺测标记即可避免虚构完整观测。High 影响大于该修复成本，接受。
4. **Scope**：属于 REQ-001/004 的证据和共享资源边界，不需改旧 runner 的评分、线上 RAG 或其他组件。未启用 trace 的旧调用行为保持。
5. **Alternative**：从聚合 JSON 重建流、丢弃 None 后只报峰值、失败后继续跑下一案，都不等价。接受 v2；先确认空驻留，再记录本次 owner，身份不符不清理，取消未确认不继续派发，原系统 Ollama 服务保留。

**Verdict**：accepted，open 待实现验证。

### F-02 — Budget and Exact Context

1. **Fact**：旧 `allocation_evidence` 只证明分配不少于请求值。事后 `prompt_eval_count` 也不能撤销已经发出的超预算请求；工具 schema、assistant tool_calls 和工具返回均会增加后续输入。
2. **Reachability**：56 Ki 档增加第二/三轮工具结果后可越过 57344；实际 resident 为 131072 时旧 helper 仍给 window_applied=true。两者会破坏“固定 64K”这一自变量。
3. **Cost**：新执行器统一使用一个派发前计数函数及精确窗口门槛即可解决，成本低，不需重构旧评测平台。
4. **Scope**：属于 REQ-001–004。v2 使用固定 tokenizer 对完整 messages/tools 规范 JSON 计数，加 1024 模板余量；估算或实际输入超界、缺 usage、身份不可验证都留 null，不能填模型零分。
5. **Alternative**：只对初始正文计数、事后看分配或增加超时不能替代此门槛。接受每次派发前检查与实际 context_length==65536。实收比 content 计数少 33 才落入 confirmed，少 32 仍不确认；匹配仅为 none_observed，不宣称证明所有模板/工具字段绝无截断。

**Verdict**：accepted，open 待实现验证。180 秒为全案预算，不是六次生成各获 180 秒；三次依赖工具调用和最终回答均使用同一剩余预算。

### F-03 — Controlled Scenarios and Scoring

1. **Fact**：若长度影响基础事实 RNG 的消费顺序，会同时改变问题与背景。旧 `fact_hits` 对缺失 key 调用 `get` 得到 None，可与预期 None 相等；这不能直接用于新缺证据诊断。
2. **Reachability**：`{"status":"insufficient_evidence"}` 漏掉要求的 null 字段时，旧诊断仍可能算该字段命中；合法 JSON 的错值与数组/不完整 JSON 也属于不同失败。
3. **Cost**：分开基础场景与 padding RNG，保存 base_scenario SHA，评分显式验证 key 存在、类型与值，改动集中且成本低。
4. **Scope**：属于 REQ-002/003/005。新评分器可以满足新契约，无需改写旧结果或将历史诊断重新计分。
5. **Alternative**：合并宽容解析与主分会抬高协议成功率。接受 v2 的严格主分与独立诊断；75 案报告为 15 个基础场景的五档重复观测，不说成 75 个独立场景。

**Verdict**：accepted，open 待语料与 golden 验证。

## Required Implementation Evidence

- 原始流反例覆盖 HTTP 错误、坏 JSON、半行/超时、已有 trace 路径及 GPU `[known, None, known]`；断言留存已收字节、null、无下一案派发、连接/采样线程退出。排他创建与模块级输出路径须密封到 tests 临时目录。
- 冻结前用同一预算函数核验全部 75 个初始 payload；56 Ki 配八个工具时若需调整，只在模型结果产生前裁背景 padding，保留事实/oracle并记录真实正文量和位置。另测跨轮工具增长、过期预算、32/64/128K 实际分配与缺 usage；不按结果放宽窗口或重试。
- 同 `(seed, kind)` 五档的事实、问题、oracle 与工具 DTO 哈希一致。版本题有唯一有效版本，缺证据题确实缺目标事实；oracle 专属标记不进入请求、schema 或工具结果。生成的 seed 可复现性不等于向模型公布推导公式。
- 三段依赖须来自更早 assistant 之后的工具返回；同批猜未来参数、重复、遗漏、先错后改，以及最终答案正确但流程错误均不算工具成功。显式 null、缺 key、字符串 `"null"`、合法错值、数组、代码块和不完整 JSON 分开验证。
- 实机前再核验空驻留、本次 RAG 的 boot/PID/start/cwd/argv、真实检索预热、BGE-M3 GPU/CPU reranker、3 GiB RAM 与 768 MiB 整卡余量。当前设计报告不代替这些尚未取得的运行证据；失败不得误关现有资源或覆盖旧档案。

## Scope and Limits

无新范围外问题，无需转 backlog。回滚应同时撤回新增 focused 脚本与本次可选 backend 观测扩展，旧调用和原始证据保持；这是已明确范围内的收尾，不需额外授权。

新原生问答/仿真工具、旧短工具 12/15、原版 live 业务 11/24 的工具协议、任务与时间预算不同，只能分列解释；不能拼接成总成功率，不能由新成绩倒改旧 live 分数。运行顺序已冻结，但共享桌面负载、有限采样与每类仅三个基础 seed 仍限制统计外推。当前方案能回答这些自建任务的有界表现，不保证通用可靠性、无人值守维护或完整 PHM 诊断能力。
