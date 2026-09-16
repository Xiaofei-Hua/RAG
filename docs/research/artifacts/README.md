# PHM Evaluation Evidence

本目录保存2026-09-12–13 RTX5070Ti实测附件，包含单模型、共享RAG、短OpenCode组件基线、早期 PHM 合成契约回放和后续原版业务链实测。早期 Java/算法回放档案保持原有标记与分数；后续 live 证据独立保存，具体范围见 [live comparison](../phm-live-context-results.md)。

模型范围、所有主要测试集、配置结果和最终推荐的统一入口见[完整模型与测试总报告](../phm-model-test-complete-report.md)。该报告只汇总已归档证据，不把仅调研候选写成本机成绩。

导出 CSV、JSON、日志与历史补丁按原始字节保存；本目录的 `.gitattributes` 禁止其换行归一化，并保留日志/补丁中的空白，不以格式化改写证据。业务代码和文档继续执行常规空白检查。

| Artifact | Contents |
|---|---|
| [native-model-baseline.tar.gz](native-model-baseline.tar.gz) | 325条原始JSONL观察及对应manifest；解压根为model_capacity/ |
| [opencode-component-baseline.tar.gz](opencode-component-baseline.tar.gz) | 真实session、result、validator、diff、effective config及修改后文件；不含.git或用户凭据 |
| [native-model-baseline.csv](native-model-baseline.csv) | 原始指标与派生排除字段，可直接筛选模型/窗口/阶段 |
| [archive-manifest.json](archive-manifest.json) | 每个归档文件的SHA256和字节数、压缩包SHA256 |
| [corrections.json](corrections.json) | 旧工具失败、旧权限路径核验、无效共享thinking试跑的明确更正；原始文件未改写 |
| [component-proof/](component-proof/) | 正控、health前后检索、RAG真实问答、测试隔离哈希、CPU配置评分、官方tokenizer来源与registry模型清单 |
| [web-adapter-superseded.patch](web-adapter-superseded.patch) | 用户要求仅改RAG后撤出关联仓库的历史Web补丁，不应自动应用 |
| [phm-context-corpus-v3.tar.gz](phm-context-corpus-v3.tar.gz) | 8K–128K、每档3个seed，共24份语料；公开工作区、隔离真值、场景与输入哈希 |
| [phm-context-corpus-v3.manifest.json](phm-context-corpus-v3.manifest.json) | 240个语料文件及压缩包SHA256 |
| [phm-system-9b-canonical.tar.gz](phm-system-9b-canonical.tar.gz) | 9B的24案、72轮探针、真实provider/业务HTTP、会话与报告、pilot更正、实际配置、运行器快照及权限负控 |
| [phm-system-9b-canonical.manifest.json](phm-system-9b-canonical.manifest.json) | 9B系统测试归档逐文件及压缩包SHA256 |
| [phm-system-9b-summary.csv](phm-system-9b-summary.csv) | 正式梯度汇总；失败、超时、事实、文件、显存分别列出 |
| [phm-system-9b-cases.json](phm-system-9b-cases.json) | 逐探针输入归属、原文存在、禁用工具、事实契约和使用量 |
| [phm-system-4b-canonical.tar.gz](phm-system-4b-canonical.tar.gz) | 4B 同条件的 12 案、实际配置、HTTP/会话/报告与预热记录 |
| [phm-system-4b-canonical.manifest.json](phm-system-4b-canonical.manifest.json) | 4B 归档逐文件及压缩包SHA256 |
| [phm-system-4b-summary.csv](phm-system-4b-summary.csv) | 8K/16K/32K/48K 对照汇总；其他PHM档位未测 |
| [validation/](validation/) | 红绿证据、独立评审、真实浏览器/权限与后端矩阵日志 |

## Original-Component Live Evidence

以下六个新归档共4502文件，全部从压缩包读取后核对逐文件SHA。原始会话、评分、失败、超时及中断文件保留原字节。正式分母是9B/64K的24案、4B/64K恢复系列12案和4B/128K的15案；旧4B部分系列不与恢复系列合并。

| Artifact | Contents |
|---|---|
| [phm-live-archive-manifest.json](phm-live-archive-manifest.json) | 六个压缩包及其逐文件manifest的SHA、大小、文件数和直接导出校验；不覆盖旧manifest |
| [phm-live-delivery-audit.json](phm-live-delivery-audit.json) | 压缩字节再验证、10个直接导出、五个旧包未改、51案原始分数及9个实际代码/规格提交 |
| [phm-live-corpus.tar.gz](phm-live-corpus.tar.gz) / [manifest](phm-live-corpus.manifest.json) | 480文件；v1 pilot与v2 canonical各24份8K–128K语料，含隔离oracle；可见字节相同，派生manifest版本分别保留 |
| [phm-live-9b-64k.tar.gz](phm-live-9b-64k.tar.gz) / [manifest](phm-live-9b-64k.manifest.json) | 1815文件；24正式案、独立pilot、provider/HTTP/session、冻结代码、实际配置、完成审计与模型切出 |
| [phm-live-4b-64k-partial.tar.gz](phm-live-4b-64k-partial.tar.gz) / [manifest](phm-live-4b-64k-partial.manifest.json) | 227文件；重启前两案完成、第三案部分会话、九案未启动；不补写缺失result |
| [phm-live-4b-64k-recovery.tar.gz](phm-live-4b-64k-recovery.tar.gz) / [manifest](phm-live-4b-64k-recovery.manifest.json) | 841文件；事先冻结的完整12案恢复系列，全部失败保留 |
| [phm-live-4b-128k.tar.gz](phm-live-4b-128k.tar.gz) / [manifest](phm-live-4b-128k.manifest.json) | 986文件；完整15案、模型创建/实际配置、预热、代码、HTTP与会话、截断、完成审计及模型切出 |
| [phm-live-runtime-evidence.tar.gz](phm-live-runtime-evidence.tar.gz) / [manifest](phm-live-runtime-evidence.manifest.json) | 153文件；原版源码hash、镜像与资源归属、数据库绑定、实际重启恢复、补充诊断配方、最终清理及后端/浏览器/lint验证 |
| [9B summary](phm-live-9b-64k-summary.csv) / [cases](phm-live-9b-64k-cases.json) | 9B正式梯度及逐探针归属/事实/输入 |
| [4B/64K summary](phm-live-4b-64k-recovery-summary.csv) / [cases](phm-live-4b-64k-recovery-cases.json) | 4B完整恢复系列梯度及逐案分析 |
| [4B/128K summary](phm-live-4b-128k-summary.csv) / [cases](phm-live-4b-128k-cases.json) | 4B大窗口梯度及逐案分析 |
| [Common gradients](phm-live-diagnostic-common-gradients.json) | 同历史档位对照，保留全部seed；不把不同全系列的百分比直接排序 |
| [9B diagnostics](phm-live-diagnostic-run-9b.json)、[4B/64K](phm-live-diagnostic-run-4b-64k-recovery.json)、[4B/128K](phm-live-diagnostic-run-4b-128k.json) | 对象/数组、值出现、版本前缀与漏工具的只读补充诊断，含输入及配方SHA；不修改主分数 |

runtime archive 的 `recovery-20260913/temporary-log-loss-ledger.json` 及 addendum 记录11个因重启遗失的具名旧stdout，不伪造历史日志。`validation/backend-full.log` 保留首次断言通过但写入运行库的事实；`backend-full-v2.log` 与配套JSON记录修复后1403 passed及物理/可读SQL逻辑对照。Milvus仅验证物理SHA。`final-cleanup/` 保留Web空argv的拒绝/重新核验和DM最终exit137/OOMKilled=false；不把清理退出解释为模型OOM。

部署凭据、物理数据库卷、模型权重、下载镜像、构建缓存和case的.git均不归档。关联原码按固定SHA重新clone；source-snapshot保存逐文件hash。新包解压根为 `phm_system_eval/`，9B包另含 `phm_component/phm-live-9b-64k/` 配置。解压到新目录审计，重新生成适合新绝对路径的bundle后按 [live guide](../../deployment/PHM_LIVE_EVALUATION.md) 复测。

## Focused Qwen3.5 9B / 64K

2026-09-13新增[中文结果报告](../qwen35-9b-64k-focused.md)，75案=15基础场景×5长度、100次正式生成，原生Ollama协议与仿真PHM工具，共享预热RAG。严格22/75，单工具13/15、三步链4/15；长问答事实44/45、完整答案5/45。与此前实际PHM业务链分开统计。

- [Evidence archive](qwen35-9b-focused-evidence.tar.gz)：873文件、3,138,169 bytes；SHA256 `2e84a7543dd6e033d7fc1cf020c9f20d0e3f574c0bb88f2a43d7e0cbb49bf967`。
- [File manifest](qwen35-9b-focused-manifest.json)：逐文件大小/SHA，已解包读回核对全部873文件。

解压根为`qwen35-9b-focused-v1/`：`corpus/`正式冻结语料，`corpus-preflight/`仅模型运行前校准；`run/`含原始请求/流/响应/逐步预算和采样；`shared-rag/`为本次实际检索与进程证明；`summary.json`、`shared-boundary-audit.json`和`complete-sampling-audit.json`分别为统计、相邻个案资源审计及完整显存采样复核。全部53失败保留，没有不可用案或未执行案。

`validation/`保留全部新红绿日志及完整回归。首轮1459通过/1失败源于报告编辑触发工作树保护；冻结后1460通过/8跳过/3项既有warning，七个运行库SHA不变。测量后共享后置检查的43行差异单独保存，复现历史测量使用`run/code-snapshot/`，不将新HTTP检查计入旧elapsed。其他11个已有tar归档SHA保持一致。

## Interpretation

`score=null`表示缺失/不可用/不适用；0仅表示已经得到可评的错误答案。allocation本身没有任务质量分数。`gpu_peak_mib`是整卡0.5秒采样峰值，包含桌面；`placement`由实际Ollama驻留信息推导。`fully_exercised`同时要求填充输入和保留输出预算，输入量匹配只能称none_observed truncation。

所有文件保留原始基线代码SHA/manifest哈希。早期flat tool events没有新版step标记，不能用旧结果倒推跨轮依赖；最终runner的红绿回归覆盖此边界。`corrections.json`与CSV的effective字段用于更正，不覆写raw分数。9B thinking无效共享试跑的21/30仅有诊断价值，不能用于完整共享场景结论。

OpenCode code_fix/rag_update各5次是相同prompt和初始文件的重复，不是5个仓库，也不是服务端固定随机seed。真实OpenCode短任务约4K输入，与native填充64K是两类独立证据。

## Reproduction

生成与运行命令见[deployment guide](../../deployment/PHM_COMPONENT_DEPLOYMENT.md)，评分契约在scripts/model_capacity/。先解压到新目录，按archive-manifest.json校验原始文件SHA。真实模型weights和tokenizer大文件不打包；按component-proof/*-source.json的官方repo/revision与manifest中的SHA准备。所有资料均为合成测试，不是维护建议或生产知识。

PHM 长会话复测使用 [system guide](../../deployment/PHM_SYSTEM_EVALUATION.md)。`canonical` 是冻结后的正式系列；pilot 原始观察与 corrections 同时归档。结构化键值契约不等同于自由文本语义记忆，格式错误、事实错误、截断和超时应结合原始响应区分。
