# Stage 6 Validation

## Scope and Evidence Rules

REQ-001/003/005/010/011：完成评测未知覆盖语义、真实验收工具、工作量与质量记录，并修复真机验证中复现的并发编码、比较尾句和 grade 输出契约问题。结果按完整计划分母报告；未完成、身份不可用和预算拒绝不填零、不计成功。

所有测试与真机测量使用隔离存储；不读取生产语料，不继承业务密钥，不卸载或停止共享 Ollama。正式计时期间不运行测试或改动源码。模型诊断、配对检索和 HTTP 验收串行执行。源代码身份包含未跟踪源码与测试，但排除 docs；真实权重身份单独记录，配置指纹不能替代权重摘要。

## Red and Green

| Boundary | Reproduction | Verification |
|---|---|---|
| Offline judge coverage / measurement contracts | 早期 contracts 19 failed | 51 passed；额外隔离契约 36 passed |
| Shared BGE native inference | v1 六个隔离 HTTP 服务在并发摄入期间退出，dmesg 对应 libcuda SIGSEGV；三个入口重入红 3 failed / 1 passed | 锁覆盖三入口；加入等待预算后红 6 failed / 1 passed，相关绿 85 passed |
| Comparison delivery tail / identity probe | v2 比较题因“并分别给出数值”产生伪方面；SPA 截获验收探针；红 4 failed | golden / workflow 正反例 / 探针优先级，相关绿 109 passed |
| Grade prompt and unknown verdict | 旧提示要求裸 yes/no，json_mode 没有字段指令；事后重建上下文的实际模型返回未知键，被旧 schema 丢弃后判 False | tri-state、provider 失败、指标不计零、HTTP 正判路径、golden；相关绿 115 passed |
| Grade alias conflict before schema | 实际 ChatOpenAI→JSON parser 链，三个别名的合法/冲突/非法值 × sync/async，红 18 failed | 保留原 JSON 后，组合回归 101 passed |
| Unknown grade bounded graph | JSON/SSE 接入真实 GradeSkill，连续未知保持 None/PARTIAL/degraded | 原 grade=2、rewrite=2、agent≤4 边界内结束，2 passed |

日志归档在 `validation/`。首次 grade 红中的 golden 用例误用空 `DomainProfile()`，该 KeyError 是测试夹具错误，不算业务缺陷复现；改用 `DomainProfile.general()` 后，以进程内仅恢复旧提示的方式得到真实 golden 断言失败（1 failed）。第一次循环用例复用同一 fake AIMessage 导致图替换旧消息，也按夹具错误单独保留，随后每次返回独立消息和 tool-call ID。

## Final Test Matrix

命令（仓库根）：

```bash
uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ tests/perf/ tests/integration/test_document_manifest_milvus.py -q -rs
```

`validation/final-python-matrix-v4.log`：**1842 passed / 6 skipped / 3 warnings，152.30s**。六项跳过均为显式 `OLLAMA_FULL_TESTS=1` opt-in：checkpoint 两项、skills 两项、real judge 两项，不计通过。三个 warning 来自第三方 SWIG/jieba，另有进程退出 SWIG warning；不称无警告。

误将手动脚本 `tests/api/` 和 `tests/integration/test_system.py` 纳入 pytest 的 v3 记录为 1 failed / 1834 passed / 6 skipped / 3 warnings / 7 setup errors，保留于 `validation/manual-scripts-miscollected.log`。它们通过 main 顺序传递 session/doc 参数并依赖 localhost:8000，不能当 fixture 化测试收集；测试范围按 `tests/AGENTS.md:13–17` 和 CI 配置纠正，不修改断言隐藏失败。真实 HTTP 覆盖由隔离验收工具完成，不声称这些手工脚本已通过。

85 个本任务变更的 Python 文件通过 Ruff 0.16.6 check 和 format --check，日志 `validation/final-lint-v3.log`。最终格式化的五个文件已逐文件验证 AST 不变；未改依赖和锁文件。前端复用 Stage 5 的构建、截图复核和 Playwright **32 passed / 1 skipped**（前缀部署场景另行构建），本阶段未改前端。

`ChatView.vue` 起始快照已混合 CRLF/LF，本轮保留其换行习惯；默认 `git diff --check` 将新行的 CR 识别为尾空白。只读执行 `git -c core.whitespace=cr-at-eol diff --check` 通过，文件没有真实尾随空格/tab，记录 `validation/whitespace-check.json`；未为消除该格式提示而改动冻结源码。

## Prompt Contract

通用默认提示明确唯一 `binary_score` JSON 字段；显式“资料未提供价格”仍与价格问题相关，不等同于凭空得到价格。grade 热路径保留原对象，五个已知字段须一致、值须合法；未知和 provider 失败保持 None，沿有限改写降级。公开 `Grade.is_relevant` 兼容属性不变。

启动和 `/api/chat/prompt-status` 的六提示聚合 SHA1 为 `f40c98f79a00`。golden 固定渲染后的 system/human 提示；签名覆盖两层评分、意图和生成。最终真实 JSON 解析链诊断四个相关样本均 True、无关植物材料为 False，五个原始输出和上下文保留在 `validation/grade-diagnostic-final.json`。这些上下文从之前结果来源重建，不能声称抓取了此前 v3 请求当时未记录的原始输出。

## Paired Retrieval

最终源码指纹 `6b3b55df8626124862a3`。`builtin_general` 八条固定 qrel，top-k=4、repeats=3，四次独立进程/存储按 AB/BA 运行。control 为旧检索路径，treatment 为共享 workflow；其他前沿通道与 candidate funnel 均关闭。这是当前代码的配置对照，不是历史提交与本次补丁的因果对照。

| Order | Variant | First query ms | Warm P50 ms | Warm P95 ms | Query encoding counter |
|---|---|---:|---:|---:|---:|
| AB | control | 2487.53 | 89.31 | 106.37 | 56 |
| AB | treatment | 2586.01 | 75.86 | 80.03 | 24 |
| BA | treatment | 2604.06 | 76.51 | 81.39 | 24 |
| BA | control | 2538.09 | 89.90 | 106.74 | 56 |

四组 hit/recall/MRR/nDCG 均 1.0，precision@4 为 0.25（每题只有一个 qrel，不能解读成质量退化）。质量指标 AB/BA 一致性与身份可比较门禁通过，不代表延迟通过统计独立性检验。受控样本的暖查询 P50 降低约 15%，已记录查询编码计数 56→24；这是应用编码入口计数，不冒充底层 GPU kernel 次数。`cold_ms` 实际是摄入完成后的首查询耗时，并非模型冷启动；首查询没有改善，不将暖收益外推到端到端。详细记录 `validation/paired-final.json`。

真实权重摘要：BGE-M3 `099b5bbe1fe38cb9102218d034bd1b890156f662d9134f88d3f99749f854b45c`；reranker `7eb464345a32424e41b1acde78e1e02c78e8373c5e40297c00b9d28377e46c9c`。Ollama Qwen3:14b digest 为 `bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8`。配置短指纹只用于辅助识别。

复现方式（仓库根、已有本地权重，输出目录每次必须全新；两个测量顺序运行）：

```bash
uv run --frozen --no-sync python - <<'PY'
import subprocess, sys
from pathlib import Path
from datetime import datetime
from scripts.acceptance_runtime import runtime_environment

repo = Path('/home/outsiderzz/Projects/RAG')
prefix = Path('/tmp') / ('rag-closure-replay-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
for kind in ('paired', 'acceptance'):
    root = prefix / kind
    env = runtime_environment(root, 'qwen3:14b', str(repo / 'models/local_models/bge-m3'),
                              str(repo / 'models/local_models/reranker/bge-reranker-v2-m3'))
    args = (['scripts/run_paired_benchmark.py', '--dataset', 'data/benchmark/builtin_general.yaml',
             '--top-k', '4', '--repeats', '3', '--output-dir', str(root)] if kind == 'paired'
            else ['scripts/run_acceptance.py', '--output', str(root)])
    subprocess.run([sys.executable, *args], cwd=repo, env=env, check=True)
PY
```

## End-to-End Acceptance

原题、原规则、原预算的最终 **48/48 请求成功且通过受控质量规则，unknown=0**；Fast 与 Thinking 各 24。四类问题（单事实、比较、资料不足、八参数）× 首轮/重复 × 并发 1/2/4 × 两模式，没有改题或扩大预算获得通过。完整记录 `validation/acceptance-final.json`；执行日志 `validation/acceptance-final.log`。六个服务均完成双文档并发摄入和原件校验，未再出现 v1 的 native crash；验收子服务已退出，共享 Ollama 保持运行。

代码与实际权重 before/after 一致，`identity_stable=true`、`comparison_eligible=true`，源码与配对检索均为 `6b3b55df8626124862a3`。环境为 WSL2 Ubuntu、Python 3.13.5、20 CPU、RTX 5070 Ti 16GB；Qwen3:14b 在测前已驻留，不能称 GPU 冷启动。

| Mode | Concurrency | First P50 / P95 s | Repeated P50 / P95 s | Rule passes |
|---|---:|---:|---:|---:|
| Fast | 1 | 3.94 / 6.22 | 3.79 / 6.17 | 8/8 |
| Fast | 2 | 7.07 / 9.75 | 6.96 / 9.43 | 8/8 |
| Fast | 4 | 9.87 / 19.21 | 9.43 / 16.45 | 8/8 |
| Thinking | 1 | 21.45 / 35.80 | 4.32 / 9.31 | 8/8 |
| Thinking | 2 | 38.29 / 61.22 | 7.63 / 29.14 | 8/8 |
| Thinking | 4 | 80.61 / 100.27 | 18.47 / 34.82 | 8/8 |

每格只有四个样本，P95 近似本组最大值；不能作为稳定线上 SLA。完整受检正文一次发布，客户端首正文时间与整体延迟接近；例如 Thinking c4 首轮首正文 P50/P95 为 80.59/100.18 秒。Fast 的本地发布检查与来源规则通过不代表执行了逐声明语义核验，receipt 仍显式标记 fast_mode 未核验。

此前 v3 的 48 个 SSE 协议成功不等于业务质量通过：Fast 24/24 通过，Thinking 16/24 通过、8 个因操作额度拒绝而未知。修复后 Thinking 为 24/24；不把此前八例全部归因于 grade 错键，也不统一称 deadline 超时。作为定位实例，单并发首轮八参数题从 21 次应用模型操作（包含 4 次 agent、2 次 grade、2 次 rewrite、11 次 judge）变为 13 次（agent/grade/generate/intent 各一次、judge 9 次），未再改写；其耗时从 96.51 秒变为 35.80 秒。这是前后观察，模型回答长度与缓存也会影响数值，不给出普适因果提速百分比。

## Memory Reuse

真实本地 embedding、独立记忆库六样本均通过（6/6，可评估 6、未知 0）：

| Memories | Cold vector cache ms | Warm vector cache ms | Cold / warm documents encoded | Query encodes per nonempty lookup |
|---:|---:|---:|---:|---:|
| 0 | 0.085 | 0.010 | 0 / 0 | 0 |
| 50 | 3998.43 | 22.77 | 50 / 0 | 1 |
| 500 | 597.87 | 35.15 | 500 / 0 | 1 |

50 条首次包含模型初始化，500 条在同一测量进程后续执行，不能拿两者解释随 N 扩大的纯复杂度。可确认的收益是暖查询不再重编码文档，只编码当前 query；非空结果均返回五条。未声称这六条测量证明大规模记忆库的召回质量。

## Limits

四类合成业务题和八条检索 qrel 是回归验收，不是人工业务盲测或顶尖系统排名。应用模型操作计数可能命中 LangChain 缓存，不等于物理 GPU 前向或 SDK 内部重试；客户端首正文与服务端正文就绪时间区分。共享 Ollama 的外部负载未知，小样本 P95 仅作描述。完整检查后发布正文的边界保留，不能以早发未核验 token 美化 TTFT。

本轮未创建提交或 PR；已有工作区改动保留。起始 658 文件快照无文件被删除，69 个既有文件被本任务修改；`pyproject.toml`、`uv.lock`、`package-lock.json` 与起始快照字节一致，详情 `validation/worktree-preservation.json`。独立评审的 implementation accepted 与需要修复 commit 的 closed 分开记账，tracking 不伪填 SHA。

当前仍有实测性能差距：Thinking 四并发首轮 P95 约 100 秒。逐声明核验与共享推理服务是后续定位重点，本次没有分离队列等待和模型执行时间，不能给出两者各自的耗时占比或确定因果。已修复错误评分导致的无效改写并建立有界调度，但该成绩不足以宣称高吞吐或行业领先。下一阶段若要求低延迟 SLA，需要针对代表性业务集验证更低调用成本的核验/调度方案；不能直接关闭核验或把未知计为成功。

## Final Independent Review

2026-10-23 最终归档：`review/critic.md:785–818` 与 `review/defender.md:655–688` 独立接受 REQ-001–011、F-TPC-01–23 及 D-04 的全部限定实现和验证证据，无剩余已知实现/实测门禁阻断。两方核对原题原规则、完整分母、模型/代码身份、原件与引用哈希、请求最终 closed 快照、服务退出和记忆缓存计数；`review/tracking.md` 的 24 项状态统一为实现及最终验证接受，open 仅保留尚缺修复提交的闭环事实。本轮目标按已确认修复范围完成，不等同于 PR 已合并或项目已达到行业领先。
