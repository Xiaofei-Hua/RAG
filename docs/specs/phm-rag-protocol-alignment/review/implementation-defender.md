# Defender Report — PHM RAG Protocol Alignment Implementation

**Review date**: 2026-09-15

**Scope**: 当前实现差异、永久测试/golden、已有红绿与离线矩阵证据。独立源码核验在读取 implementation-critic.md 前完成；本轮未运行测试、模型、服务或下载，仅写本报告。

## Decision

当前有界实现 **Critical 0 / High 0**，符合已批准设计。定向137项及后续离线完整矩阵均通过；首次矩阵中断单独保留。真实模型/RAG新对照、提交及tracking仍待闭环，不能把协议测试通过当成真实效果已经验证。

## Independent Assessment

- 显式 `LLM_API_DIALECT=ollama` 才选择 `_OllamaChatOpenAI`；缺省openai保留旧类，非法配置报错不回显原值。两个工厂均真实选择该类。适配只在父方法合并后将 `max_completion_tokens` 移为 `max_tokens`，保留调用覆写/冲突优先级；无预算不添加。范围限Chat Completions，未改直接SDK、流式、重试或reasoning策略。
- 40组合覆盖双工厂、sync/async/stream/astream和五种预算来源，每组捕获openai/ollama两份实际HTTP payload，移除预算键后全量比较。另6项HTTP E2E经真实工厂、适配子类和fast route，断言答案、来源、reasoning及预算。MockTransport安装在真实客户端，未绕开新类。
- general仅修改 `grade_system`，明确JSON对象的 `binary_score` yes/no；human与显式aviation覆盖保持原字节。实际结构化Grade链的10项同步/异步回归覆盖yes/no、未知字段及空对象，golden保留context/question变量。Grade与Generate实现未改；内部异常耗尽仍为原generate路径，外层异常为PARTIAL/rewrite，不能混称为同一种降级或自动空输出恢复。
- 启动日志与状态API以同一顺序加入整体Grade双字段。独立用AST常量/YAML重建golden及签名：general `b5fc0bfa4d63 → e09be439d61b`；aviation `8c6005f24656 → 07e89bc8be19`，后者来自签名覆盖扩大。新bundle实际启动环境显式选择ollama，旧冻结bundle不回写，部署说明要求重启。

## Five-step Adjudication

implementation-critic.md 无新增正式finding，不另造编号。对其实现结论逐步裁决如下：

1. **Fact**：双工厂、父payload后的单键转换、Grade提示及签名差异均有源码和实际序列化测试支持。
2. **Reachability**：invoke/bind及HTTP入口实际经过适配器；默认openai与缺预算负控仍在。
3. **Cost / impact**：局部类和默认提示修复覆盖已复现契约问题，未扩大解析、重试、图状态或评分行为。
4. **Scope**：符合批准的Chat Completions预算与general Grade契约边界；真实质量改善不在密封测试结论内。
5. **Equivalent alternative**：现实现已是局部等价方案，无需另造传输层或改Grade解析器。接受critic的静态C/H=0结论；完成状态按下方实际证据分别记录。

## Validation Evidence

日志均位于 `data/phm_system_eval/thinking-context-v1/protocol-alignment-v1/`；以下为只读核对，并非本defender重跑。

| Evidence | Result | Boundary |
|---|---|---|
| red.log | 59 failed / 10 passed | 包含strict工具与SSE fixture错误，不能全算目标缺陷红证据 |
| red-v2.log | 51 failed / 18 passed / 4.29s | fixture修正后的契约红证据 |
| green.log → green-v2.log | 69 passed → 137 passed / 4.34s | 实现及补充旧回归通过 |
| full-matrix.log | 中断，主任务记录exit143 | 非预期外部I/O后按身份终止，不能算通过 |
| full-matrix-offline.log | 1724 passed / 9 skipped / 3 warnings / 104.10s | 新独立离线完整执行通过 |

`offline-matrix-registration.json`登记命令 `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ -q`，四个显式覆盖为 `PYTHON_DOTENV_DISABLED=1`、`HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`、`OPENAI_BASE_URL=http://127.0.0.1:9/v1`。completion记录exit_code=0、控制器107.03s；不将其替代pytest的104.10s。离线日志SHA256：`cba00b00a506086d480971f63d36702f8e3398f9e2849d44e3daa70fe3bf2457`。

原 `matrix-terminate-owner.json`核对PID101633、start_ticks1190338、boot/cwd/pytest argv并记录SIGTERM；`matrix-after-terminate.json`确认该pytest退出、Ollama空驻留。这是中断收尾证据，不证明原未执行部分通过。离线重跑未改137项通过后的实现，不覆盖原中断记录。

## Follow-up Verification

工程测试门禁现已补齐。后续真实新对照须独立登记并保留实际请求预算字段、响应、整案期限及共享资源证据；本审查不宣称有效8192生成、质量改善或180秒成功。提交哈希与tracking由主任务回填，不提前将真实验证标为closed。
