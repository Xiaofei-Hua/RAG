# Bounded Local RAG

## Scope
默认问答模型为`qwen3.5:9b`。本机16GB显卡的合格组合为Q4_K_M、4096 context、原生Ollama 0.24.0同源构建加格式修复、BGE-M3及reranker。有界策略保留结论、条件和正文引用要求；最终作答一次，意图/工具/相关性控制为短调用，不在线逐句调用模型核验。来源编号与结构检查不能代替语义事实核验，grounding保持None、confidence_degraded=true。

`LOCAL_RAG_POLICY=auto`只对本地loopback:11434/v1、精确9B/general profile及实际`/api/version=0.24.0-format-backport`启用有界策略。其他版本/模型/profile维持legacy。服务身份按端点在进程内缓存，版本读取失败保持legacy直到应用重启；不会以模型请求探测。`legacy`明确回滚；`bounded`用于已验证运行时的显式试验，不能据此声称其他版本通过。

## Single-passage answers

`LOCAL_RAG_SINGLE_PASSAGE=true` 默认启用。必须同时满足上面的本地策略，以及未修改的通用配置中启用个人自适应合成。个人策略的自动选择还要求本地 Ollama、指定 9B 与 BGE-M3。`RAG_ARCHITECTURE=configured` 按单项设置生效，`personal` 在匹配环境中采用个人组合。不设置架构时尊重已有单项。普通远程模型不进入本路径。

单段选择只处理一个中文量值问题，要求原始和最终证据都只有一段。共享检索内部纠正重试、已注入的对话历史、混合工具、纠错、降级或截断均保留原处理路径。Fast 不额外读取会话。

- 原有短句选择要求短句完整、重排概率至少 0.9，所问字段及原单位可定位。
- Thinking 的首轮属性核对要求原问无改写、无历史、独立重排分已知，且原文中同一对象的单个值与问题单位相同。若所问和记录的属性尾词相同但修饰语有别，模型在原生成调用内判断完整含义和条件能否互换。明确同义时引用数值原句。若证据扩展到父段，只有实际评分子段与最终文本和来源一致、版本和独立分无变化才允许核对。后文有另一数值、涉及目标或补充限定关系时保留完整生成。原相关性核验仍可进入改写和补检。

这两条路径都只接收正常结束的严格布尔判词。[首轮验证](../specs/thinking-attribute-support/validation.md)

Thinking 改写后若每轮都保留原问且只调用一次检索工具，工具查询只去掉出处和问号或保持原问，可用同一属性规则复核。仍执行一次完整结构化生成，温度为 0，上限 256 token。依据必须逐字引用原文首句，条件为空，结论只承载是否同义，来源必须准确。只发布原句或缺项说明，内部判词不下发。原文另有相关数值、改写改变问题、历史或混合工具等情况继续常规生成。

上述选择明确否定时记录 `refused=true`、`reason=unsupported_passage` 和未知置信度，保留原件引用。格式错误或未正常结束使用不可用终态。两种模式都先完成输出检查再发送正文。[改写后验证](../specs/thinking-rewrite-support/validation.md)

单独设 `LOCAL_RAG_SINGLE_PASSAGE=false` 并重启可恢复完整结构化回答。流程选择由 `LOCAL_RAG_SEGMENTED` 控制。API 缺评分判别另由 `RETRIEVAL_SUPPORT_GRADE_ENABLED` 控制，默认关闭。[实测与复现](../specs/main-integration/validation.md)

## Thinking retries

`THINKING_RETRIEVAL_EARLY_STOP_ENABLED=true` 默认保留首次补检。只有两轮都执行单次普通混合检索、范围和计划相同、结果完整且未满额时，才逐段比较正文、来源、版本和独立评分。材料相同且支持未改善时，按原问核验。明确否定会结束改写，仍用当前证据进入原有生成或拒答流程。无评分、降级、分面、混合工具、历史上下文或新增材料均保留原流程。

首次补检若只有重排分上升，且核验明确否定，另检查用户是否指定唯一文件、原文是否完整。只对符合上面属性核对条件、同范围、原问不变、唯一证据的请求读取一次本地发布清单。文件主名相同而扩展名不同、仍有块未取回、版本变化或读取失败时保留下一次检索。该检查只控制是否继续改写，最终回答仍需独立核对。

设 `THINKING_RETRIEVAL_EARLY_STOP_ENABLED=false` 并重启可恢复原补检策略，保留生成阶段的属性核对。关闭 `LOCAL_RAG_SINGLE_PASSAGE` 会一并关闭具名完整原件的额外早停条件，原有无进展早停仍独立生效。无需重建索引。该开关不改变 Fast、共享检索内部的一次纠正预算或 API-only 缺分判别。[对照实验](../specs/thinking-retrieval-progress/validation.md)

无论是否开启提前停止，实际改写额度仍由请求预算控制。默认正常完成两次核验和两次有效改写后，第三轮检索结果直接交给原有生成或拒答流程。核验失败、改写为空或重试占额时保留预算保护。无需调高额度。排查 `grade.denied` 时请结合各操作的 `started`、`completed` 和 `timed_out`，真实被拒的请求在离线验收中仍为未知。[验证和回滚](../specs/thinking-budget-and-acceptance/validation.md)

## Local retrieval cost

`RETRIEVAL_MMR_BATCH_CACHE_ENABLED=true` 默认允许本地 BGE-M3 在 MMR 阶段复用完全相同的有序批次向量。每个模型实例最多 32 批，每批 2 到 16 段，1024 维 float32 的向量净载荷至多 2 MiB。只保存正文摘要、编码身份与向量。索引版本或模型变化后重新计算。始终重新计算当前问题的相关性与多样性。没有重复批次时无法节省前向计算。设为 `false` 可停用，不影响现有 MMR 免算规则。缓存不落盘，不作用于远程 embedding。

## Runtime Fix
官方0.24.0对Qwen3.5的think=false会清空format；修复来自[上游#15901](https://github.com/ollama/ollama/pull/15901)。本仓库的[补丁](../../deploy/patches/ollama-0.24.0-thinking-format.patch)仅回移该条件，不切换到新版推理后端。上游项目采用MIT许可。完整构建/红绿日志见性能规格中的归档。

在已有官方0.24.0 GPU库的Linux/WSL部署中，用固定Go1.26.0及C/C++工具构建独立程序。以下命令从RAG仓库根执行，source/release目录需为新建的专用构建目录；不覆盖官方ollama二进制。

```bash
RAG_REPO="$PWD"
BUILD_DIR="$HOME/.local/src/ollama-rag-0.24.0"
git clone --branch v0.24.0 --depth 1 https://github.com/ollama/ollama.git "$BUILD_DIR"
cd "$BUILD_DIR"
git apply "$RAG_REPO/deploy/patches/ollama-0.24.0-thinking-format.patch"
go version  # 本次合格构建使用go1.26.0；CGO需要C/C++编译器
CGO_ENABLED=1 go build -ldflags '-X github.com/ollama/ollama/version.Version=0.24.0-format-backport' -o ollama-rag-format-backport .
sudo install -m 0755 ollama-rag-format-backport /usr/local/bin/ollama-rag-format-backport
```

保持官方0.24.0的`/usr/local/lib/ollama`与CUDA库，不混入0.31库。构建原生GPU库的完整方法见[对应版本构建指南](https://github.com/ollama/ollama/blob/v0.24.0/docs/development.md)。程序路径相对于库目录符合官方Linux布局，native runner由同一程序启动。

## Service Selection
为现有ollama.service添加专用drop-in（先保存现有service/drop-in列表，已有同名文件先备份），保留现有端口、模型目录和用户，不替换原unit：

```ini
# /etc/systemd/system/ollama.service.d/20-rag-format-backport.conf
[Service]
ExecStart=
ExecStart=/usr/local/bin/ollama-rag-format-backport serve
```

用`systemctl daemon-reload`与`systemctl restart ollama`应用。重启会中断当前模型请求，应在空闲时执行。`curl --noproxy '*' http://127.0.0.1:11434/api/version`必须返回`0.24.0-format-backport`，不能用CLI版本代替正在服务的版本。应用配置设置`LLM_MODEL=qwen3.5:9b`和`LOCAL_RAG_POLICY=auto`，然后重启应用。

建议保持`OLLAMA_CONTEXT_LENGTH=4096`、`OLLAMA_NUM_PARALLEL=1`、`OLLAMA_MAX_LOADED_MODELS=1`；加大并发前按实际显存与排队测量，不默认多模型驻留或CPU溢出。16GB不是扩大隐藏思考和逐句judge预算的依据。

## Rollback
设置`LOCAL_RAG_POLICY=legacy`并重启应用即可恢复原策略。若回滚引擎，仅恢复/移除本次专用drop-in、daemon-reload并重启ollama；官方二进制和模型权重未覆盖。再次切换模型/服务版本后也重启应用，刷新身份缓存。

本方案的实验问题规模有限；保留原始失败与拒答，结果报告区分回答质量、覆盖率、超时和有效首段时间。不宣称所有通用推理任务或其他引擎版本均已验证。

## Scheduling and Publication

本地已合格的Qwen3.5:9b/general运行时使用有界RAG：最终作答最多一次模型调用，意图/工具/相关性控制每次256 tokens，最终生成2048 tokens；两种产品模式都关闭模型隐藏思考，深度模式的区别是检索编排。线上不逐句重复调用模型核验，缺失grounding分数为`None/degraded`，来源、结构、PII检查保留。

`LOCAL_LLM_SCHEDULER=fair`开启单进程共享模型槽：1个运行、最多8个等待、等待上限30秒；短控制调用有界优先并防止长生成饥饿。队列满/超时立即返回可重试忙碌终态，不继续模型重试。16GB部署使用一个应用worker、Ollama parallel=1；这不提供跨进程全局调度。

`LOCAL_RAG_SEGMENTED`默认true，仅作用于合格本地9B/general的中文明确流程、非比较且未改写的问题：一次为完整原文条款分类，程序把主要规则和范围置前，并保留相关步骤、记录用途和所问未知的原文引用。完整输出通过既有引用/PII检查后整体发布，不增加模型核验调用。英文、比较、非流程、跨语或资料资格不足仍使用原完整生成。第3步调度默认fair；设置off/false并重启可独立回滚，已有显式false继续生效。

历史流程实验的三道题、两模式各三轮共18答的关键事实、步骤、记录用途与引用均完整；首节顺序12/18满足要求，余下6答的许可仍在第二节，作为已接受的展示限制保留。快速/深度正文等待中位数分别由10.71/13.78秒降至9.75/10.07秒；有限样本与完整结果见[实验报告](../specs/procedure-relevance-order/results.md)。

中文相关性与首节修复的[实验结果](../specs/procedure-relevance-order/results.md)保留全部失败、英文未合格边界和样本限制；原调度/取消实验见[第3、4步记录](../specs/local-scheduling-streaming/results.md)。流程选择temperature=0，其他完整生成=.7；共同保持top_p=.8、none、2048预算。仅在同语种有已测概率≥.9且全部异语均≤.01时排除低相关异语候选，来源同步到实际保留集合；未知分数不会当0。
