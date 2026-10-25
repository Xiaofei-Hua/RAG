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

## Authorized Recovery and Resumed Development

用户明确允许重启Ubuntu-24.04后，已只终止并重新启动该实例。重启后监控工具仍报NVML错误，但直接CUDA初始化成功；PyTorch真实GPU矩阵运算结果正确（设备5070 Ti、sm_120支持），Ollama日志确认33/33层、KV与图计算在CUDA0，短native请求HTTP200。因而修正前述仅凭NVML判断失联的结论：当前计算链路已恢复，监控接口异常单列，不能把nvidia-smi作为唯一模型可用性门槛。

[NVIDIA官方WSL指南](https://docs.nvidia.com/cuda/wsl-user-guide/)说明WSL使用Windows投射驱动、NVML功能有边界；本次可用性结论来自本机实际CUDA/Ollama调用，不用该一般说明替代实测，也未安装或升级驱动。

WSL重启清空了/tmp，先前原始实验已在仓库归档。恢复诊断的第一次native响应因输出目录尚未重建未保存body，保留一次已发请求/响应未知记录；第二次原样16token健康调用完整保存，HTTP200、elapsed约291ms。两个健康调用均不作为冻结开发样本或其4次warmup。新的120开发输出使用data/eval/readiness-recovery-20261025持久目录，环境/HEAD/顺序在首次开发请求前保存execution-manifest.json；每臂仍独立进程及原16token warmup。无质量门槛、调用预算或默认开关改变。

## Recovered Experiments and Next Candidate

恢复GPU后E1/E2真实120已全部完成，独立实审均44/60；E2英语恢复但新增事实和范围错误，正文P50/P95从1522/3747ms增加到2385/5073ms。详见../../rag-evidence-led-answer/validation/development-v2-results.md，原始记录已归档；E2不启用，不开启新留出。

Thinking恢复run前三场9请求已完成，第四场中断，余下全部保留None。运行输出改放持久目录后，现有验收指纹将其未忽略JSON也计作代码，导致前三场comparison_eligible=false；源代码/测试/HEAD未改。独立critic核实后按冻结协议保留旧run并中止，精确运行根加入本机git info/exclude，不改业务或指纹算法。旧false不改判、不与新run拼接；完整36另命名重跑。已有正文可作诊断，不能当正式合格对照。记录在../../rag-judge-budget-policy/validation/qa-recovered-interrupted-raw.tar.gz。

v3按原问题选择比较提示的设计正在独立评审，第3/4步仍未取得推进资格。

## Current v3 Result

恢复后的E2/E3同输入120生成全部完成，独立逐项实审44/60→58/60，无逐项退步；唯一未过为英语单位/不同工况题遗漏记录值大小关系，两轮均遗漏。P50/P95为2337/5123→1567/3692ms，但这是相对E2的生成对照，非正式9F或系统整体延迟。新留出仍关闭。详见../../rag-evidence-led-answer/validation/development-v3-results.md。

Thinking来源核验已定位实际数据缺口：生成有[证据N]/文件名，但核验仅拿裸正文，导致真实来源行假阴性。新增仅补实际kept身份的可选修复，默认false；双独立评审及120项相关回归、9项含实际同步/交错入口回归完成。接下来冻结15条来源NLI×2×3，再按其结果执行新命名QA36。非事实引导句的原false和分母保留，未降低事实/引用质量标准。第3/4步尚未获准入，继续处理上述两条质量链路。
