# Validation Results

## Decision

2026-10-25，默认模型名称迁移已实施；快速模式候选的性能门槛通过，冻结质量门槛未通过。新模型在中文比较、正文引用和限定条件上有改善，但英文比较仍只列数值，另有6次来源范围表述退步。不能宣布比较完整性已解决，也不能默认推广实验。

代码和本机.env的LLM_MODEL现为qwen3.5:9b；没有下载/替换权重。query planning、control no-think、Fast no-think、Fast citation prompt、token-limit compatibility仍默认false。9B全关闭配置在开发集有失败，不获运行验收；9F的表现不能为9A授予资格。8000端口检查时无后端监听，本轮没有启动/重启生产后端。第3/4步未实施。

## Historical Evidence

用户提醒后，在另一本地工作区找到早期分析与原始结果：`/home/outsiderzz/Projects/PHM-integration/RAG`，分支`feat/phm-component-16gb`，HEAD `98526e9`。先前只查当前分支遗漏了这些材料；现有选型证据没有失效。

| Source | Finding and boundary |
|---|---|
| `docs/research/phm-model-test-complete-report.md` §7/16/17 | 9B/64K strict+CPU reranker为27/30，14B/32K baseline为14/30；提示和资源配置不同，不能当纯模型能力对比。9B被选作16GB共享环境的主Agent候选。 |
| `docs/research/phm-thinking-context.md` §RAG Post-fix Runtime Controls / Final Recommendation | 真实短RAG在none/T0/有效4096下约3–6秒；high约19–62秒并有预算耗尽。建议RAG关闭思考，多步工具才high/8192；只获受控单用户部署资格，非生产自主代理全面通过。 |
| 同文§Observed Output Budget Transport Mismatch / RAG Protocol Implementation Validation | 旧分支已有`f78fead`方言预算映射与Grade契约修复。本分支本轮请求仍只有max_completion_tokens=4096、没有max_tokens，实际cap未证，未完整复现历史有效预算配置。 |
| `data/model_capacity/qwen35-9b-focused-v1`；`data/phm_system_eval/{optimization-v2,thinking-context-v1,live-v1}` | 原始产物仍存在；相关历史提交包括d0986f4、b7fcdad、5a4a3ae。没有改写或合并另一工作区。 |

旧结论支持继续选择9B及按任务分配思考；不能据此推断当前所有调用链、预算传输和提示已自动适配。尤其不能把当前9A失败全归因于模型权重。

## Protocol and Attribution

冻结协议见[protocol.json](protocol.json)、[paired-corpus.json](paired-corpus.json)及[设计v3/v4](../design.md)。正式实验18题（6开发、12留出）、3对AF/FA/AF、每臂单/四并发，共216次应用请求。每场景fresh runtime/storage/index/session，pass=1，同样16-token短预热；各模型实验顺序运行，没有同时运行测试或其他本任务GPU实验。

A14=qwen3:14b原提示、全部实验关闭；F9=qwen3.5:9b+现有引用v2+API none，其他实验关闭。这是部署组合迁移对照，不能将改善全部归给模型、引用提示或无思考中的一个因素。C/R/CR因9F开发6题全通过而按设计跳过，未新增提示代码。

Ollama 0.24.0、RTX5070Ti 16GB、Python3.13.5，本地BGE-M3及BGE-reranker-v2-m3，原温度0。stock9B为Q4_K_M；本轮运行context4096，不是历史64K别名。9B观察到GPU完整驻留，未见CPU offload。请求输出预算4096的字段未验证为有效cap；不推算隐藏token节省。

正式6根目录均comparison_eligible=true；这是既有运行身份检查，不是质量通过。应用缓存首轮，模型/GPU冷态未受控，共享Ollama外部利用未知；18道合成题及小样本P95不能代表业务盲评或服务SLO。

## Development and Compatibility

| Development arm | Complete/cited | Observed result |
|---|---:|---|
| 14A | 6/6 | 首正文P50 4.866秒、P95 6.411秒。 |
| 14F | 5/6 | 引用6/6，但比较只列数值，缺明确关系。 |
| 9A | 4/6有效答案 | 一题180秒预算终态，一题HTTP200但流内sse_error/无正文；有效失败全部保留。 |
| 9F | 6/6 | 首正文P50 1.466秒、P95 3.391秒；比较与八项参数由两位评审复核。 |

独立兼容不混入216次：intent7/8、grade6/6。intent/details的HTTP200/stop含14025字符reasoning但content空，应用保留confidence=None/force_rag=true，未计成功。新增sync/async永久回归复现该响应形状。

Thinking单题走完agent→tools(rag_retrieve)→retrieve→grade→generate，正文1.8MPa及来源正确，但首次正文160.289秒。7次物理HTTP为intent1、agent1、grade1、generate1、judge3；两个逻辑judge并行，分别从39.78秒至58.53/160.28秒，后一项含重试后失败。最终grounding judged1/unknown1/coverage0.5/degraded，不能称全部依据核验通过。单题仅用于路径兼容和瓶颈诊断，不是深度模式延迟分布。

同题9A/F原始响应重放各1次HTTP、均200/stop且事实正确：A 18.107秒、5024字符reasoning；F 0.534秒、无reasoning字段。结论仅限本机响应形态与关闭请求相符，不证明所有隐藏计算为零，也不作为主试验效应估计。

## Preparation Failure and Repair

首次`main-p1-A14`两个场景在19文档并发入库时出现closed-channel/connection-not-exist错误；0正式模型问答、0预热，36条unmeasured占位不是36次模型失败或0分。原结果与日志完整保留。

经独立v4评审，修复仅在隔离评测runtime：全同步_process_document含finally由局部锁串行；每份上传后等待indexed、原件检查及同锁identity屏障，再上传下一份。最后一份清理后才预热。覆盖上传入口重复检查在后台锁外的边界；不加线上锁，不改变正式c1/c4查询并发。准备13.84–14.76秒/场景，单独记录、不计问答耗时。此为隔离准备规避，不宣称生产Milvus连接所有权缺陷已修复。

## Main Performance

首正文指通过既有发布前处理后第一个正文事件，包含weak安全终态；不等于原始模型token，也不代表grounding全通过。完成耗时为请求至流结束。分位数沿用既有runner定义；每格54次，三轮全部成功传输、无缺正文。

| Concurrency | Arm | First body P50 / P95 (s) | Completion P50 / P95 (s) |
|---|---|---:|---:|
| 1 | A14 | 4.509 / 6.103 | 4.520 / 6.149 |
| 1 | F9 | 1.455 / 3.251 | 1.464 / 3.258 |
| 4 | A14 | 18.060 / 20.727 | 18.107 / 20.738 |
| 4 | F9 | 5.172 / 7.670 | 5.178 / 7.676 |

首正文P50分别减少67.7%/71.4%；三对每种并发方向都改善，P95通过≤基线105%的冻结门槛。只统计实际生成的48条/格时，P50为4.911→1.478秒、18.209→5.491秒，提速不只来自weak终态。

| Pair | A14 c1 P50 / P95 | F9 c1 P50 / P95 | A14 c4 P50 / P95 | F9 c4 P50 / P95 |
|---|---:|---:|---:|---:|
| 1 (A/F) | 4.469 / 6.103 | 1.455 / 4.398 | 18.209 / 21.700 | 5.200 / 7.870 |
| 2 (F/A) | 4.482 / 6.148 | 1.309 / 3.083 | 18.053 / 21.837 | 4.880 / 7.670 |
| 3 (A/F) | 4.509 / 6.184 | 1.373 / 3.522 | 17.770 / 20.727 | 5.194 / 7.678 |

108个对应题对中有3个反向耗时，未声称每题更快：p1/c1缺一方weak为0.595→0.612秒；p1/c4采购价格拒答6.599→7.870秒；p2/c1条件不同weak为0.828→0.845秒。其中两条weak诊断不与模型生成能力混计。

正式物理生成HTTP共192次（每臂96），其余24次应用请求进入weak终态、0次生成；有生成的请求均一次HTTP，没有新增规划/修复/评分调用。以上不含预热、开发或兼容探针。

## Independent Quality Audit

critic逐条审84个比较答卷，defender逐条审132个其他答卷，主Agent核对所有独特正文/来源组合及争议原始请求。原关键词规则每组都是13/18，无法识别关系遗漏，且误判正确英文缺资料答复；它们原样保留，不能代替下面语义结果。

| Scope | A14 strict pass | F9 strict pass |
|---|---:|---:|
| Non-comparison | 58/66 | 66/66 |
| Comparison | 6/42 | 12/42 |
| All | 64/108 | 78/108 |
| Development subset | 34/36 | 36/36 |
| Holdout subset | 30/72 | 42/72 |

严格通过要求原任务完整、数值/限定/否定正确、正文引用有支持；端到端观察到未完成可判不通过，但未运行的生成能力/忠实度保持null，不填0。未以正确拒答替代原本可答的任务完成。

- 中文开发比较两臂各6/6；反向除湿比较A14缺关系0/6，F9关系及共同温湿度完整6/6。
- 英文容量比较两臂都6次遗漏明确larger/smaller，虽64/96GB及两个引用正确，仍不通过。
- 相同采样频率与负温度比较实际kept都缺第二来源；安全部分答复没有补猜，但原任务未完成，不能算提示成功。部分facet_coverage元数据称充分，与实际证据不符，未据此放宽评分。
- 条件不同的风机题实际两来源齐全，足以换算并说明不可比，却进入weak；缺一方电源题同样weak且未回答可答的91%。这两类共24次不生成，与生成提示缺陷分开记录。
- F9负温度6次称“仅检索到”夜航、青岚，实际输入还含暮云来源。夜航-25℃与缺石湾的事实仍有支持，但来源范围排他声明不准确，是相对A14新增退步；作为已有6个失败样本的附加原因，不重复增加失败分母。
- A14的6次隐含缺资料回答无正文证据定位，另2次八项参数遗漏“运行120小时”的运行限定；F9在这些项目通过。

F9总体提升不能替代预登记“全部候选通过且无新增实质退步”的门槛。留出已经暴露；后续针对英文/范围表述或检索调整必须另建独立留出，不能把重跑本批数据称作新的盲验。

## Verification

工作目录`/home/outsiderzz/Projects/RAG`，工具均`uv run --frozen --no-sync`，未更新依赖。

| Check | Command / evidence | Result |
|---|---|---|
| Model red | `python -m pytest tests/unit/test_model_config.py::test_unconfigured_model_defaults_to_qwen35 -q` | 1 failed，旧默认14B；首次隔离配置错误不算红，修正后此断言失败才是有效证据。 |
| Model green | `python -m pytest tests/unit/test_model_config.py tests/unit/test_control_call_policy.py tests/e2e/test_control_policy_e2e.py -q` | 62 passed / 9.19s。 |
| Setup red | `python -m pytest tests/unit/test_acceptance_contracts.py -q -k 'fixture_ingestion_waits or setup_lock_includes'` | 4 failed：过早第二次上传及缺完整调用锁。 |
| Setup/control green | `python -m pytest tests/unit/test_acceptance_contracts.py tests/unit/test_control_call_policy.py tests/unit/test_control_experiment.py tests/e2e/test_control_policy_e2e.py -q` | 100 passed / 9.72s。 |
| Full backend | `python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q` | 2094 passed, 6 skipped, 3 warnings / 302.94s，exit0。 |
| Ruff | `uv run --frozen --no-sync --offline --with ruff==0.12.12 ruff check <11 changed Python files>`；`ruff format --check <same files>` | 首次仅发现imports排序，自动整理后check全通过，11 files already formatted；完整命令见归档verification/ruff.log。 |

全矩阵后只调整stdlib导入排序及文档/产物，未改变运行行为，未重复全量。3个pytest告警为SWIG类型和jieba/pkg_resources依赖告警，另有退出时SWIG告警；不写成零告警。无前端改动，不需Playwright。未新增prompt候选，现有golden继续通过，没有golden内容改写。

真实执行参数完整保存于[run-commands.json](run-commands.json)，主顺序固定；独立control探针使用`python -m scripts.run_control_call_probe --model qwen3.5:9b --variants A`。复现时使用新输出目录，不能覆盖原始失败。

## Step 3 and Step 4 Entry Conditions

第3步全局调度继续暂缓。先得到质量合格的精确运行组合，再在混合Fast/Thinking负载分开测排队、模型服务与核验耗时；排队占首正文P95至少20%或有明确利用率/背压瓶颈时才进入设计。当前c4/c1差异只是线索，单题Thinking约120.5秒尾部核验包含重试失败，不能声称全局调度能解决。保持请求deadline、取消、公平性和会话顺序，三轮混合负载验证整体P95至少降20%或吞吐升20%，两模式各自P95恶化不超过5%、不可用不增加，提示/证据/检查不变。

第4步分段发布继续暂缓。只有完整生成等待被证明主导首正文，且每段有独立成立的引用、PII与grounding检查，后续段的否定、条件或冲突不能推翻已发布声明，才讨论改变“整段检查后发布”的现有不变量。不得暗增逐段模型核验；需独立设计评审、后端和Playwright取消/跨段用例及真实留出，目标首受检段P50降30%，最终质量与总耗时不退步。上述是进入目标，不是本轮取得的收益。

下一轮更直接的研究对象是：单次生成中英文关系完成及来源范围表达；比较证据漏选/weak路由；沿用历史预算协议经验处理深度核验耗时。它们仍须独立比较，不能与3/4一起默认开启。

## Artifacts and Review

- [main-metrics.json](main-metrics.json)：未四舍五入的分位数、反向题、调用数和最终门槛状态。
- [quality-summary.json](quality-summary.json)：逐题计数及质量裁决，不用关键词分代替。
- [evidence-20261025.tar.gz](evidence-20261025.tar.gz)：开发24次、主216次、原始模型请求、兼容响应、最初准备失败、两位独立逐样本评审和红绿/完整测试/Ruff日志。仅归档受控题集的相关产物，未打包业务数据库、模型权重或.env。
- 独立[critic](../review/critic.md)、[defender](../review/defender.md)、[tracking](../review/tracking.md)保留设计修订历史与最终处置。全部优化默认关闭是失败后的裁决，不是质量缺陷已经修复的声明。
