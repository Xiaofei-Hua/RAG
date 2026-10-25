# Readiness Status

## Decision

当前仍未达到第3步全局调度、第4步分段发布的实验准入条件，所有新优化默认关闭，默认模型仍为用户指定的qwen3.5:9b。继续推进的两条必要证据是精确组合的真实质量合格、以及恢复GPU后的有效性能测量；不能用单元测试或CPU回退耗时替代它们。

## Completed Evidence

| Area | Result | Implication |
|---|---|---|
| Fast正式360请求 | 9F严格114/180；CR4严格126/180，非比较仍有退步 | 两者不能获本轮默认资格；全文与独立逐项审阅已归档 |
| 实际上下文E1开发 | E1两遍44/60；基线另30槽因GPU崩溃准备失败未执行 | 条件/直流/版本恢复，但英文及明确比较关系仍有缺陷；未选择候选 |
| E2本地修订 | 明确“记录值关系/适用范围”两项，保守每请求语言提示；双独立评审，30/30基线消息复现 | 未增模型调用；同30实际输入的120槽已冻结，未运行 |
| judge关闭思考NLI | T 30/36正确、6 unknown；TJ 36/36标签正确、无unknown | 3条解释用词仍作诊断；不等于端到端QA通过。全局预算因子造成intent截断，仍关闭，改为judge用途隔离 |
| Thinking QA | 原36槽因WSL GPU失效中断，全部保存 | 不能与GPU历史作耗时或质量归因；恢复后整轮新目录重跑 |

正式Fast质量与成本见[fast-formal-v1-results.md](fast-formal-v1-results.md)、[审阅全文包](fast-formal-v1-audits.tar.gz)；E1原始证据见[开发结果](../../rag-evidence-led-answer/validation/development-v1-results.md)；judge与中断见[NLI结果](../../rag-judge-budget-policy/validation/nli-results.md)、[中断报告](../../rag-judge-budget-policy/validation/thinking-qa-v2-interruption.md)。

## Latency Attribution

只取实际发生生成的历史Fast样本，c1中生成阶段占首受检正文等待的逐请求比例中位数为9F 93.2%、CR4 92.0%；c4为97.4%、97.2%。这是生成调用的墙钟区间，含模型服务内部排队，不能叫纯计算或直接当排队比例。生成结束到首正文ready的中位间隔约0.3ms，说明本地末尾收尾不是当前主要等待。检索冷启动/并发尾部仍需单列，不用整体中位掩盖它。准确分母与分位数见[阶段测量](fast-formal-v1-stage-profile.json)。

这为3/4提供方向，不授予准入：第3步仍须混合Fast/Thinking实测明确排队/背压，并提出不改提示、证据、检查的公平可取消调度实验；第4步仍须真实完整段落的到达时序和逐段语义审核，证明后续限定/否定不会推翻已发布声明。临时stream到达观察器已准备，可复用下一轮调用，不额外调用模型或提前发布。

## Environment Block

Ollama日志在2026-10-25 19:56:12记录CUDA同步unknown error与runner退出；20:15后新runner为0/33层GPU、全部CPU。Windows GPU查询仍正常，但WSL NVML失败。已单独重启Ollama一次，未恢复。尚未重启Ubuntu实例，因该操作会停止该实例的其他进程，已向用户请求明确许可。

不要仅凭/api/ps仍显示size_vram判断已恢复；需WSL GPU正常及真实新加载CUDA层确认。旧失败和未执行槽保持None，不记0秒、不补成功样本。

## Local Validation and Next Execution

完整后端矩阵命令：PATH=/home/outsiderzz/.local/bin:$PATH uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ -q，2305 passed、6 skipped、4 warnings，480.98s。此后仅增加两行代码围栏语言回退及对应回归，相关语言/缓存提示70 passed。临时测量观察器11 passed。无前端或发布行为变更，无需本阶段Playwright。已有NVML/第三方弃用warning完整保留。

GPU恢复后先按[开发v2协议](../../rag-evidence-led-answer/validation/development-manifest-v2.json)完成E1/E2两遍120槽；E2全60严格通过且逐项不退步后，才由独立评审创建新12题留出并完成504正式请求。Thinking按原36槽协议新目录重跑。通过后再做混合负载与完整段落重放，分别裁决3/4；失败则继续修订并保持关闭，不把希望推进当作已达标。
