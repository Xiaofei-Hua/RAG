# Thinking rewrite validation

2026-12-10，基线 `d7bfdb06`，实现 `0d6a124f`。WSL2 Ubuntu 24.04，Python 3.13，单张 RTX 5070 Ti 16 GB，Ollama 0.24.0-format-backport，Qwen3.5:9b，BGE-M3 双路检索和 bge-reranker-v2-m3。实库测量每次新建隔离进程与 Milvus Lite，预热后走 HTTP/SSE 到请求结束。分位数按最近秩取整。自动通过数、逐题复核及固定证据的局部成本分开记录。

后续[改写额度与双语验收](../thinking-budget-and-acceptance/validation.md)复查正式集中的两项自动误判。下面保留当时服务与评分器的原始结果。

## Failure and scope

[原文与重排实测值](../../../tests/fixtures/rewrite_attribute.json)里只有租用期限 6 周，归还手续和办理地点都没有规定续租上限。用户问最长续租期限，应明确缺项。首轮相似度 0.833，补检后升至 0.911，第三次仍是相同原件和 0.911。原逻辑看见分数改善会继续改写。第三次相关性核验没有预算，常规生成仍会尝试作答，既可能把 6 周移作续租上限，也可能在结论正确时补出无依据的条件。

[设计](design.md)把两个判断分开。生成阶段用原问题、完整工具轨迹和实际入包的短原件核对量值所属的属性。只有单一来源、同一对象与单位、属性尾词相同但限定不同、独立重排有效，才在原有一次生成内核对。原问经过真实改写、多个工具、真实历史、截断、降级或另有数值时保留常规路径。早停另要求原问具名、首次补检仅同段重排实测分上升、核验明确否定，并通过一次本地发布清单查询证实文件主名唯一且全部已发布块均已取回。未取全、另有同名文件、核验未知或读取失败时，保留下一轮机会。

## Ablation

[实库逐阶段记录](stages.jsonl)中，`before` 为本轮旧版，`synthesis` 只改变两次改写后的属性核对，`rc` 再启用完整覆盖判断。后两者为首批实现，随后将依据首句加入生成约束。首次补检和模型预算始终保留。

| Stage | Full answer | Calls | Searches | Rewrites | Denied grades | First / full ms |
|---|---|---:|---:|---:|---:|---:|
| Before | 虚构归还流程对续租的限制 | 10 | 3 | 2 | 1 | 5645 / 5652 |
| Synthesis | 指出缺项并引用原件 | 10 | 3 | 2 | 1 | 5291 / 5299 |
| With stop | 指出缺项并引用原件 | 7 | 2 | 1 | 0 | 4161 / 4169 |

[出借组换序复测](crossover.jsonl)按旧、新、新、旧依次跑 4 个独立服务，每次 7 题。新版本加入首句约束。两次续租请求分别从 5366、5398 ms 降到 4059、4054 ms。每题省去一次改写、一次工具决策和一次检索，模型操作合计减少 3 次。两次旧版这次也回答未知，符合采样波动，自动评分因核验预算拒绝为未知。其余 12 个请求的调用、补检及来源均不变。

| Subset | Calls | Searches | Rewrites | First P50 / P95 ms | Full P50 / P95 ms |
|---|---:|---:|---:|---:|---:|
| All 14 | 74 → 68 | 48 → 46 | 10 → 8 | 3681 / 5390 → 3664 / 4599 | 3688 / 5398 → 3677 / 4604 |
| Other 12 | 54 → 54 | 42 → 42 | 6 → 6 | 3507 / 4654 → 3409 / 4599 | 3515 / 4662 → 3416 / 4604 |

## Replayed synthesis

从旧服务的两次改写检查点恢复 `SkillContext`，在两个版本执行 `GenerateSkill._generate_steps`，取得交给本机模型的实际请求。保持相同问题、语料、结束检查和来源。两版都用完整 `GroundedAnswer`。旧版温度 0.7，上限 2048 token。新版温度 0，上限 256 token。每版先预热一次，对种子 0 至 11 交替交换先后，计时从发送模型请求到响应，关闭回答缓存。固定种子仅用于复现，12 次使用同一问题，不能外推为独立问题的正确率。

[种子对照](seed-pairs.jsonl)中旧版 0、5、11 将租用期限答成续租上限。种子 4 的结论正确，附加条件却把租用类型和办理地点说成限制。故结论正确 9/12，完整回答正确 8/12。新版本 12/12 均只说明所问期限无法确认，引用出借须知并保留未知置信度。单次生成 P50/P95 从 1370/1976 ms 降到 595/608 ms，12 对均更快。输出从 1453 减到 432 token，每次 36 token。表中 `before_compact` 保留引入紧凑格式前的 960 token 结果。

## Controlled transfer

[固定短句](transfer-cases.json)含 6 个同义问法和 6 个近似属性。两边把相同短句作为已通过检索的唯一证据，在改写计数 2 下直接执行真实合成与渲染，逐题交换先后。此处绕过检索与轨迹检查，只测潜在命中的成本和质量。11 题满足属性语法。`申请` 中的“请”触发现有排除规则，办结与受理时限一题两版均走常规合成。旧版曾将 9 天寄存期直接答成免费寄存期。

首版核对在借阅期限一题将 `21天` 抄作 ` 21 天`，触发严格检查导致该可答题不可用。改为只允许依据选择已知首句，仍逐字检查依据、每段引用、空条件与正常结束。此后 6 道同义全部能答，6 道缺项都说明无法确认。[分组明细](controlled.jsonl)中，加入原文首句约束后，同义组 P50 从 1230 增至 1344 ms。只要求单行的提示未能稳定消除缩进，6 道同义仍输出 76 至 111 token。改用单行 JSON 示例，保留相同响应结构和完整校验，最后复测结果如下。这里的 `previous_base` 和 `before_compact` 保存前一批对照。

| Group | Reviewed | Generation P50 ms | Generation P95 ms |
|---|---|---:|---:|
| Synonyms | 6/6 → 6/6 | 1110 → 576 | 1213 → 600 |
| Distinct attributes | 5/6 → 6/6 | 1217 → 588 | 1454 → 1376 |
| All | 11/12 → 12/12 | 1175 → 580 | 1454 → 1376 |

## Service transfer

[相同的 25 道迁移题](../thinking-attribute-support/holdout.json)按组建库，并发 1。[首批对照](transfer.jsonl)保留原始自动评分，正文略去统一页脚。按题目核实主体、字段、限定、数值及来源。缺项须明确说明，正文任何一段虚构限制都判失败。来源内容逐条位于相应原件。数值旁空格导致部分有答案的题自动判错。被预算拒绝的核验使自动结果保留未知。

| Set | Automatic | Reviewed | Calls / searches / rewrites | First P50 / P95 ms | Full P50 / P95 ms |
|---|---|---|---|---|---|
| Rental + venue | 9/12 → 11/12 | 11/12 → 12/12 | 58 / 35 / 7 → 55 / 34 / 6 | 3428 / 6561 → 3488 / 6553 | 3435 / 6567 → 3507 / 6559 |
| Other | 10/13 → 10/13 | 13/13 → 13/13 | 53 / 21 / 4 → 53 / 21 / 4 | 3564 / 6107 → 3476 / 6764 | 3572 / 6116 → 3484 / 6770 |

附加组 P95 高 654 ms。13 题的最近秩 P95 即最大值，最长为儿童票价，两版都是 10 次模型操作、3 次检索、2 次改写。[明确给值的对照库](explicit-renewal.json)同时列出租用 6 周及最长续租 2 周。[两版均分别答对](given.jsonl)，每题 3 次模型调用、1 次检索，无改写。

收紧格式后又做了[最终实库对照](final-service.jsonl)。依次运行新出借、新票务、旧票务、旧出借。两版 11 题逐题复核均正确，自动通过 7/11 → 9/11。模型调用 60 → 57，检索 31 → 30，改写 8 → 7。续租上限从 5728 ms 降至 3475 ms，下降 39.3%，这是一对完整请求。儿童票价从 6240 ms 到 6081 ms，该题不触发属性核对。票务中位数仍有波动。

| Group | First P50 / P95 ms | Full P50 / P95 ms |
|---|---:|---:|
| Rental | 3706 / 5719 → 3469 / 4532 | 3713 / 5728 → 3475 / 4538 |
| Ticket | 4151 / 6216 → 4309 / 6075 | 4158 / 6240 → 4315 / 6081 |
| All 11 | 3792 / 6216 → 3639 / 6075 | 3801 / 6240 → 3647 / 6081 |

## Full service

[正式集](../rag-readiness-foundations/validation/formal-corpus-v1.json)共 38 份原件，30 问，并发 4。[逐题记录](formal.jsonl)中的 `base`、`initial`、`candidate`、`base_repeat` 分别对应旧版、首批实现、加入首句约束后复测和紧邻复跑的旧版。全批运行早于紧凑格式迭代，随后用最终代码回放，确认这 30 题均未命中该分支。

四次均完成 30/30。每题的自动结果、模型调用、检索和改写次数以及来源顺序相同。每批共 92 次模型调用、48 次检索和 4 次改写。52 段引用均可在原件中找到。26 道可答题未误拒，4 道不可答题均未捏造所问值。自动通过 28/30。岚桥防护等级题有一次核验被预算拒绝，自动记未知。Harbor 保修题的英文缺项措辞未匹配中文规则。保留两项自动结果，不把复核计入自动通过数。复测中一条英文比较题用中文正确给出两台记录仪的存储容量与大小关系，语言存在采样波动。

| Run | First P50 / P95 ms | Full P50 / P95 ms | Batch wall ms |
|---|---:|---:|---:|
| Baseline | 12085 / 20400 | 12091 / 20407 | 106104 |
| Initial | 12242 / 21125 | 12249 / 21131 | 108519 |
| Candidate | 11914 / 20848 | 11923 / 20855 | 105379 |
| Baseline repeat | 12582 / 21882 | 12590 / 21888 | 109214 |

复测完整 P95 比首批旧版高 448 ms，比紧邻旧版低 1033 ms。整批耗时比两次旧版均短。不同服务进程、共享设备与模型采样均可能影响延迟，不能据此承诺每次运行都更快。

最终版回放基线 57 个真实生成前状态，每个库恢复自己的发布信息，对比两版调用模型前的实际请求或直接终态。只有续租上限一题的生成请求改变。正式集 27 次模型输入、2 个直接回答和 1 个直接终态均未变化。迁移集其余 19 次模型输入、5 个终态以及明确给值组 2 次模型输入也未变化。在基线保存的 5 个改写后单证据生成状态上单独计量资格判断，7 批、每批各 500 遍，每题平均耗时的批次中位数为 10.9 微秒。该值不含检索、模型或清单读取。正式集可以检验非目标路径与并发波动，不能据此推断新路径线上提速比例。

## Regression and reproduction

- [评审闭环](review/tracking.md)覆盖被遗漏的第三轮证据、虚构条件及历史工具轨迹。最初单测夹具缺少必要字段，修正后旧版单元 10 项失败、12 项通过。进程内旧版 10 项失败、4 项通过。补充整份原件边界后早停测试 6 项失败。独立评分同时下降的 2 项反例阻止放宽其它支持信号。首句约束再现 4 项失败。紧凑示例补充 4 个失败用例。兼容性测试发现重构误删首轮 `fields` 参数，已保留原入口。修复后定向 243 项全部通过。
- 进程内 HTTP 与 SSE 分别检查完整单块、早停关闭、同名不同扩展、同文件另一块、读取异常、核验未知和输出检查失败。需要第三轮时保留补检，可取出真正的 2 周上限。流式正文与会话保存一致，内部判词和进展状态不发布。错误来源、条件、截断或无结束原因时保留不可用语义，不填零分，不增加一次模型调用。
- 离线矩阵（含真实 Milvus Lite 发布清单）4028 项通过，另跑 6 项真实 Ollama 测试全部通过。计入分支的覆盖率为 87%。9 个改动的 Python 文件通过 Ruff 检查和格式检查，`git diff --check` 通过。未改前端。

按[验收环境与脚本](../thinking-retrieval-progress/validation.md#reproduction)准备本地依赖与模型。在两个版本执行其中的 `bench.measure_scenario`，保持 `ARM=true`，每次设置不同的输出目录和隔离存储。正式集并发 4。按组替换 `dataset` 为上面的迁移题分组或明确续租文件，使用并发 1。测量中未改候选数、模型、统一评分器或生产数据。固定证据的复测从候选版执行以下命令，先按[本地模型设置](../thinking-attribute-support/validation.md#reproduction)导出相应变量。

```bash
uv run --frozen --no-sync python - <<'PY'
import json
from pathlib import Path
from core.local_rag_generation import attribute_pair, bounded_inputs, generation_chain, complete_draft
from core.retrieval.evidence import document_to_evidence, render_untrusted_evidence
from langchain_core.documents import Document
from models.llm_models import get_llm, LLMConfig

model = get_llm(LLMConfig())
model.cache = False
chain = generation_chain(model)
spec = Path("docs/specs/thinking-rewrite-support")
for i, row in enumerate(json.loads((spec / "transfer-cases.json").read_text())):
    doc = Document(page_content=row["text"], metadata=dict(
        source=row["source"], rerank_applied=True, rerank_score=2.3222270011901855))
    ev = [document_to_evidence(doc)]
    info = dict(state="accept", should_generate=True, degraded=False, document_count=1)
    v = bounded_inputs(row["question"], render_untrusted_evidence(ev), ev, 2,
                       diagnostics=info, original_text=row["text"])
    pair = attribute_pair(model, v, rewritten=True)
    for enabled in ([False, True] if i % 2 == 0 else [True, False]):
        inputs = dict(v, attribute_pair=pair if enabled else None)
        print(i + 1, enabled, complete_draft(chain.invoke(inputs), inputs)[0])
PY
uv run --frozen --no-sync python -m pytest -q -m requires_ollama \
  tests/unit/test_checkpoint_serde_compat.py tests/unit/test_skills.py tests/e2e/test_flywheel_real_judge.py
```

新 shell 中执行离线测试。

```bash
export PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 EMBEDDING_PROVIDER=api MILVUS_SPARSE_INDEX=false
uv run --frozen --no-sync python -m pytest -q tests/unit/test_rewrite_support.py tests/e2e/test_rewrite_support_api.py tests/unit/test_thinking_attribute.py tests/unit/test_thinking_progress.py tests/unit/test_bounded_local_rag.py tests/unit/test_document_publication.py tests/unit/test_local_rag_policy.py tests/e2e/test_bounded_local_rag_api.py tests/e2e/test_thinking_progress_e2e.py
uv run --frozen --no-sync coverage run --branch -m pytest -q --tb=line \
  tests/unit tests/perf tests/e2e tests/integration/test_document_manifest_milvus.py \
  -m "not requires_ollama and not requires_backend"
uv run --frozen --no-sync coverage report --fail-under=60
```

## Rollback

两项现有开关独立。将 `THINKING_RETRIEVAL_EARLY_STOP_ENABLED=false` 后重启可恢复完整补检机会，改写后仍可核对属性。将 `LOCAL_RAG_SINGLE_PASSAGE=false` 后重启，会同时停用单句选择、首轮和改写后的属性核对及具名全文早停。普通证据无进展时的停止条件仍由前一开关控制。无需迁移数据库、重建索引或修改调用方。详见[本地部署说明](../../deployment/BOUNDED_LOCAL_RAG.md)。
