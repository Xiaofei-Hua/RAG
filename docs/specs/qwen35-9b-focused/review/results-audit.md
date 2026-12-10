# Defender Results Audit — Qwen3.5 9B Focused Evaluation

**Date**: 2026-09-13。
**Scope**: 只读核查 `data/model_capacity/qwen35-9b-focused-v1/` 的正式 corpus、run、summary 与 shared-boundary-audit；使用独立标准库分析，不调用评分实现、不重跑测试/服务/模型、不修改原始分数或数据。

## Verdict

本轮结果与原始证据对齐，**新增 Critical/High 为 0**。75 案为 15 个基础场景各自的五档长度变体，不能当成 75 个独立业务场景。严格通过 **22/75**，失败 **53/75**，不可用 **0/75**；此处是原生 Ollama 模型调用与确定性 PHM DTO 工具仿真，不是新一轮 Java/算法全链 live 测试。旧 live、旧短工具与预生成 corpus-preflight 不并入本分母。

全部 case SHA 与 manifest 相符；每个 `(kind, seed)` 的五长度复用同一 expected、tool_plan、问题及 base_scenario SHA。completion 与冻结 schedule 顺序一致、无遗漏。独立核对全部 100 个请求的模型/选项/seed、原始流、响应、预算与逐步驻留，并重算 summary 的 36 个汇总组（含 25 个类别×长度单元格），均与原始 result 一致；oracle canary 未进入请求。

## Counts

事实列是冻结 knowledge_correct，引用列是原始 citation_correct；格式、事实、引用与完整严格通过分别计数。

| Kind (each n=15) | Strict | Knowledge | Citation | Schema | Tool protocol | Actual input range | Requests |
|---|---:|---:|---:|---:|---:|---:|---:|
| multi_hop | 0 | 15 | 0 | 15 | N/A | 6197–55349 | 15 |
| version_conflict | 5 | 14 | 6 | 14 | N/A | 6197–55349 | 15 |
| missing_evidence | 0 | 15 | 0 | 11 | N/A | 6197–55349 | 15 |
| tool_single | 13 | 13 | 13 | 14 | 13/15 | 6946–56201 | 28 |
| tool_chain | 4 | 4 | 4 | 4 | 4/15 | 6946–56098 | 27 |

| Target tokens (each n=15) | Strict | Knowledge | Citation | Schema | Tool protocol (n=6) | Actual input range | Requests |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8192 | 5 | 14 | 5 | 14 | 5/6 | 6197–7266 | 24 |
| 16384 | 6 | 13 | 6 | 13 | 5/6 | 14388–15458 | 24 |
| 32768 | 4 | 11 | 4 | 10 | 2/6 | 30771–31625 | 17 |
| 49152 | 5 | 12 | 6 | 12 | 3/6 | 47156–48009 | 18 |
| 57344 | 2 | 11 | 2 | 9 | 2/6 | 55348–56201 | 17 |

JSON 语法合法为 75/75，schema 为 58/75，事实为 61/75，原始引用为 23/75。summary 的 protocol 62/75 包含 45 个无需工具的问答案；真实工具题的流程成功为 **17/30**。实际输入来自每次响应的 prompt_eval_count，不能用名义长度替代。全部请求 context_length=65536、模型 digest 一致且 size=size_vram。

## Failure Attribution

三步工具的 **11 个失败均只有一次模型请求，tool_events 为空，原始流没有 tool_calls**：seed 202 五档全失败，seed 101/303 各在 32768、49152、57344 失败。四个成功案各含三次依赖调用与一次最终回答。失败表现为没有启动工具流程，不能描述为已经调用后传参失败。

两次单工具失败也都没有工具调用：

- `tool_single-s101-t32768` 原文为 `{"days": 13, "source": "PHM档案271"}`；真值为 30 天、`DOC-89c864434d57`。这是猜错周期并引用背景档案。
- `tool_single-s303-t57344` 原文是带换行的 `{"days": null, "source": null}`；真值为 40 天、`DOC-67e20bf831d2`。这是模型未调用工具而输出空答案。

这两案模型响应正常完成、资源与共享边界可核验，故主分为 0；答案字段 null 不能被混称为基础设施不可用。基础设施未知应保留主分 null 的契约没有因此放宽。

## Citation Diagnosis

独立重算全部 75 条 posthoc DOC ID 抽取记录，与保存结果一致：ID 集合正确 26/75、有序 ID 正确 24/75；其中问答 ID 集合正确为 9/45。它们不回写原始严格分或引用分。

相较原始引用仅新增三个 `multi_hop-s202` 案：8192 案额外含非 ID 引用；16384 案含额外非 ID 引用及重复 ID，集合对但顺序列表仍错；57344 案 sources 是含 doc_id/content 的对象列表。**因此不能统称“仅括号格式错误”**。该后处理忽略非 ID 项、集合比较去重并可从对象中提取编号，只能证明预期编号出现，不能证明来源精确性或原输出结构合约通过。主报告已按此边界修订。

## Shared Resources and Measurement Limits

逐案验证全部 75 对相邻边界：`shared-i.json` → 下一案 `shared-(i+1).json`，末案使用 `shared-after.json`；另核对 shared-before，共 77 份快照。全部 process/config 与 proof 一致，PID **341975**、start_ticks **981514**；Milvus connected/embedding_compatible 为 true，reranker loaded=true、device=cpu、degraded=false。proof 的 boot ID 为 `8f349603-9590-4e6b-adff-b5008eb3e7cd`。快照本身未重复 boot 字段；同 boot 的证据来自冻结 `focused_shared.py` 对 boot、完整进程身份及配置核验成功后才返回的路径，结合冻结 runner 的串行保存顺序，不能声称每份快照都独立记录了 boot。

原始 shared proof 的 SHA 与 run manifest 一致，复制后的 JSON 内容等价；所引用八份预热证据及三份源码 SHA 全部匹配。本次相邻边界全部成立，未发现需改为 unknown/null 的案。冻结运行器当时没有逐案写结果前的共享后置检查；本次后置审计弥补该批次的证据，不能把旧运行的 elapsed 当成后来新增回调版本的实测时间。通用失联回归由 critic/主任务独立闭环。

100 次请求共 1708 个已知 GPU 样本，全卡最大 **14011 MiB**、最小余量 **2292 MiB**。有四步 result.gpu_peak 比最终 samples 最大值低 3–5 MiB：single-s202/16384 第 1 步 13992→13997，multi_hop-s202/16384 第 0 步 13753→13758，missing-s303/16384 第 0 步 13951→13954，single-s303/16384 第 0 步 13954→13958（步骤从 0 起）。冻结 backend 在 finally 等采样线程结束前计算返回 peak，末样本可随后进入保存列表。本次全局最大、资源门槛及分数均不受影响；未改写原记录，不宣称每步摘要都等于完整样本最大值。

只读 cleanup 记录显示按本次 model alias/digest 卸载且卸载后 inventory 为空，RAG 停止对象与上述进程身份一致；本审计没有再次连接已停止服务。共享预热证明与整卡采样不等于并发业务吞吐压测。

## Evidence Anchors and Remaining Gate

| Artifact | SHA256 |
|---|---|
| corpus/manifest.json | c71aced1b95cdf2e667429751e30e23feab80ceb8f15b5684d1f9defb0f3f544 |
| summary.json | 21c1a012348cf7944eef57086c8c7ebe41af8fe4b3d5110a58aec24c0a6cfdb5 |
| shared-boundary-audit.json | 11b122ebfb1b7956ac31e6f5e256804e6bed760cc36281164d4402d7931f0ffe |

本轮只完成结果证据复核。主任务报告首轮完整矩阵为 1459 passed / 1 failed / 8 skipped，唯一失败涉及测试期间工作树 fingerprint 变化，原日志保留；最终冻结复测、提交与 tracking 尚待主任务据实际结果填写，本报告不提前声明这些门禁通过。完成本文件后，本 reviewer 停止文件写入。
