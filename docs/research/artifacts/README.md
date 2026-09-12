# PHM Evaluation Evidence

本目录保存2026-09-12 RTX5070Ti实测附件，包含单模型、共享RAG、短OpenCode组件基线，以及真实 Agent/部分真实组件的 PHM 长历史测试。Java/DM/IoTDB 和算法计算采用显式合成契约回放，完整 PHM 实机仍待验证。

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

## Interpretation

`score=null`表示缺失/不可用/不适用；0仅表示已经得到可评的错误答案。allocation本身没有任务质量分数。`gpu_peak_mib`是整卡0.5秒采样峰值，包含桌面；`placement`由实际Ollama驻留信息推导。`fully_exercised`同时要求填充输入和保留输出预算，输入量匹配只能称none_observed truncation。

所有文件保留原始基线代码SHA/manifest哈希。早期flat tool events没有新版step标记，不能用旧结果倒推跨轮依赖；最终runner的红绿回归覆盖此边界。`corrections.json`与CSV的effective字段用于更正，不覆写raw分数。9B thinking无效共享试跑的21/30仅有诊断价值，不能用于完整共享场景结论。

OpenCode code_fix/rag_update各5次是相同prompt和初始文件的重复，不是5个仓库，也不是服务端固定随机seed。真实OpenCode短任务约4K输入，与native填充64K是两类独立证据。

## Reproduction

生成与运行命令见[deployment guide](../../deployment/PHM_COMPONENT_DEPLOYMENT.md)，评分契约在scripts/model_capacity/。先解压到新目录，按archive-manifest.json校验原始文件SHA。真实模型weights和tokenizer大文件不打包；按component-proof/*-source.json的官方repo/revision与manifest中的SHA准备。所有资料均为合成测试，不是维护建议或生产知识。

PHM 长会话复测使用 [system guide](../../deployment/PHM_SYSTEM_EVALUATION.md)。`canonical` 是冻结后的正式系列；pilot 原始观察与 corrections 同时归档。结构化键值契约不等同于自由文本语义记忆，格式错误、事实错误、截断和超时应结合原始响应区分。
