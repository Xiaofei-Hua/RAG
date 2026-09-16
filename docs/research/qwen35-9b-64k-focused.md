# Qwen3.5 9B — 64K Tool and Long-Context Evaluation

**Evaluation date:** 2026-09-13 · **Hardware:** RTX 5070 Ti，16303 MiB · **Scope:** 单用户，GPU BGE-M3 与 CPU reranker 已预热。

**2026-09-16 follow-up:** 本文是关闭Thinking的模型隔离基线。后续经Thinking、提示背景、输出预算、RAG协议及真实PHM整链优化，冻结候选在整体PHM九案取得9/9严格报告与9/9完整链，但末轮事实24/27未达25/27门槛。最终建议按任务分配Thinking：OpenCode多步工具使用high/8192，RAG问答使用none/T0/4096；不把64K配置窗口解释为64K可靠业务输入。见[最终报告](phm-thinking-context.md#final-recommendation)。

## Result and Operating Boundary

**64K在这张16GB卡上能装下；本轮配置适合受控的事实读取和单次检索，多步自主工具链没有达到可靠使用要求。** 本轮75案完成、22严格通过、53严格失败、0不可用，未观察到OOM或输入截断。模型固定Q4_K_M、关闭thinking；不能外推为BF16、开启thinking或所有提示方案的上限。

非工具长问答的数值/版本/拒答字段为 **44/45**，但带完整引用的严格答案仅 **5/45**。单工具任务 **13/15**，三步依赖 **4/15**。三步链在两个短档各2/3，从实际约31.5K开始的三个长档合计0/9；短档也有失败，因此本轮没有测得可承诺的自主多步任务安全窗口。

| Target (Ki tokens) | Actual input tokens, all steps | QA facts / abstention | Single tool | Three-step chain |
|---:|---:|---:|---:|---:|
| 8 | 6,197–7,266 | 9/9 | 3/3 | 2/3 |
| 16 | 14,388–15,458 | 8/9 | 3/3 | 2/3 |
| 32 | 30,771–31,625 | 9/9 | 2/3 | 0/3 |
| 48 | 47,156–48,009 | 9/9 | 3/3 | 0/3 |
| 56 | 55,348–56,201 | 9/9 | 2/3 | 0/3 |

QA列只计非引用字段；工具列要求实际调用、依赖和最终答案全部正确。每个长度的每类仅3案，长度变化不等于独立样本增加，单工具也没有单调的失败阈值。

| Task | Facts / abstention fields correct | Strict answer and process |
|---|---:|---:|
| 三处记录关联、比较阈值 | 15/15 | 0/15 |
| 当前/过期版本选择 | 14/15 | 5/15 |
| 缺证据时不猜测 | 15/15 | 0/15 |
| 八个工具中选手册检索 | 13/15 | 13/15 |
| 设备→时序→手册 | 4/15 | 4/15 |

全部75个最终回答都能被JSON解析，58/75满足字段与类型契约；完整引用集合正确23/75。非工具题引用集合为6/45，其中一案顺序不符合约定，完整严格答案5/45。事后仅抽取引用里的DOC编号，忽略包装、非ID项、重复与对象结构，预期ID集合可恢复到9/45；新增的3案仍有多余引用、重复或结构错误。其余36/45连预期ID集合也不匹配。该诊断仅说明编号出现，不改变冻结主分数。

## Failure Examples

- `multi_hop-s101-t8192`正确给出峰值90、阈值84、anomaly，却把三条来源写成泛称“PHM档案”、设备来源和观测来源，遗漏阈值来源。数值会用，证据归属仍错。
- `version_conflict-s202-t16384`选择已过期的OLD-99和148天；当前有效手册应为28天。错误发生在实际14,389输入tokens，缩短窗口不能替代版本核验。
- `tool_single-s101-t32768`没有调用任何工具，从无关“PHM档案271”填入13天；实际工具真值为30天。
- 三步链的11个失败案没有实际调用工具，最终把所需值填为null；不能仅因JSON语法正确而称工具功能可用。

本轮提示已明确规定每一步顺序和参数依赖，因此这些结果也不能解释为已测得开放式规划能力。仿真工具返回紧凑且不产生真实网络业务耗时，现实PHM多组件链可能更难。

## Resources and PHM Use

100次正式生成均核验实际65,536窗口和全GPU驻留；实际输入6,197–56,201 tokens。整卡采样峰值 **14,011 MiB（约13.68 GiB）**，最少余量 **2,292 MiB**。最长单案23.72秒；最高TTFT22.48秒。56Ki目标档的单案中位数22.18秒。显存数值复核自最终完整samples：4步聚合响应的peak因末尾采样比完整样本低3–5 MiB，全局峰值与余量结论不变。该负载可运行；任意并发或64K纯文档加任意输出的容量并未验证。

性能是该顺序运行的描述性观察：Ollama存在前缀缓存；工具成功案和漏调用案的生成次数不同。07:49:18–21 UTC及07:49:54–56 UTC运行过两组无GPU的密封回归，存在短暂CPU活动重叠，原日志保留，因此不作严格隔离的速度对比。没有其他模型或编译负载。

建议保留64K作为服务总容量，用RAG筛选较短证据、由程序核验来源ID和手册有效期，明确编排有依赖的工具步骤。若需要模型自主完成整条PHM任务链，本轮9B非thinking配置应视为未通过验收；即使限制到本轮约6K–15K输入，三步链也只有4/6。

此前原版PHM业务链在9B/64K为 **11通过、10失败、3超时，共24案**，详见[完整PHM实测](phm-live-context-results.md)。该链包含实际Web/OpenCode/Java数据库/新算法/RAG/报告，本轮则定位模型本身的长输入与工具协议能力，二者分别统计。更大的窗口、开启thinking、更强模型、强制工具选择或显式JSON schema均可能改变表现，本轮没有相应新对照，不能声称已验证改善。

## Protocol

本轮新增75案，固定为15个(seed,kind)基础场景×5长度，事实、问题和工具返回在同一基础场景的五个长度间不变。三个seed为101/202/303，同时传给Ollama采样器。它们不是75个独立业务场景，也不与前序未固定模型采样seed的PHM实测组成配对实验。

| Item | Frozen value |
|---|---|
| Model | `phm-qwen3-5-9b:ctx65536`，Qwen3.5 9B，Q4_K_M |
| Digest | `b7b9afeaf023a549a9e6fc7960694f3c32fc490d415bbdf1751e2f390cf4ae48` |
| Backend | Ollama 0.24.0；现有daemon，未重启或修改其配置 |
| Context | 实际驻留精确65536；逐步核验全GPU与digest |
| Generation | `think=false`，temperature=1，top_p=.95，top_k=20，presence_penalty=1.5 |
| Budget | 每次生成最多1024；每案180秒、最多6次生成；输入上限57344，预留8192用于输出及工具历史增长 |
| Corpus | 8/16/32/48/56 Ki目标档，正文为目标减2048；首/中/尾证据约1%/50%/99% |
| Tokenizer | 官方9B tokenizer，SHA256 `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42` |
| Corpus manifest | `c71aced1b95cdf2e667429751e30e23feab80ceb8f15b5684d1f9defb0f3f544` |

实际输入以每一步`prompt_eval_count`为准，目标档不能当成模型实际收到的token数。完整messages、工具schema、assistant tool_calls与工具返回每次都重算预算，并额外预留1024模板误差。正文token下界与服务端计数吻合只表示未观察到截断。

五类题分别是三处证据关联与数值比较、当前/过期手册与旧架次干扰、缺证据拒答、八选一手册工具、设备→时序→手册三步依赖。三步的随机架次/型号/参数必须来自此前实际工具返回，不能同批猜测。工具返回是确定性PHM DTO仿真；本轮调用实际Ollama工具协议，但没有重新运行Java/DM或算法业务链。整体PHM结论另依据[原版业务链实测](phm-live-context-results.md)。

严格通过要求全部字段值、类型、引用顺序与工具过程正确。事实/拒答字段、原始JSON格式、引用集合、工具序列另列，格式容忍诊断不回写严格分数。超时、资源缺测和身份不明为null，停止后续派发，不能当成模型0分。

## Reproduction

运行目录为`/home/outsiderzz/Projects/PHM-integration/RAG`，代码与工具仅在RAG仓库。准备官方tokenizer与已安装alias后，用新的输出目录：

```bash
uv run --frozen --no-sync python -m scripts.model_capacity.focused_eval prepare \
  --tokenizer data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json \
  --output data/model_capacity/qwen35-9b-focused-repeat/corpus

uv run --frozen --no-sync python -m scripts.model_capacity.focused_eval run \
  --tokenizer data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json \
  --corpus data/model_capacity/qwen35-9b-focused-repeat/corpus \
  --output data/model_capacity/qwen35-9b-focused-repeat/run \
  --shared-proof data/model_capacity/qwen35-9b-focused-repeat/shared-rag/proof.json
```

共享复测先按[组件部署指南](../deployment/PHM_COMPONENT_DEPLOYMENT.md)启动本次自有RAG，设置`BGE_M3_DEVICE=cuda`、`RERANKER_DEVICE=cpu`并执行正控检索。proof必须使用本次boot_id、实际uvicorn的PID/start_ticks/cwd/argv、上述两项实际进程环境，以及检索原始响应、health、配置的逐文件SHA；不可复用本报告已退出的PID。其schema与原始实例随实测归档提供，`focused_shared.verify_shared`负责核验。省略`--shared-proof`只记录isolated_model，不能用于本报告的共享显存对照。

每次输出排他创建；模型已被其他请求加载（即使同alias）时拒绝接管。初始校准`corpus-preflight`在任何模型答题前被正式`corpus`替代，原因是补齐设计中的旧架次干扰及policy hash；两套文件都保留，前者没有模型成绩。正式运行后没有缩短失败案、更换真值或调参复测。

## Validation and Evidence

原始请求、流响应、每步usage/显存采样、工具事件、语料与真值、共享RAG检索/进程证据和源码快照见[原始归档](artifacts/qwen35-9b-focused-evidence.tar.gz)，逐文件SHA见[归档清单](artifacts/qwen35-9b-focused-manifest.json)。结果经[独立结果审计](../specs/qwen35-9b-focused/review/results-audit.md)复核，完整设计及红绿门禁见[spec](../specs/qwen35-9b-focused/requirements.md)与[tracking](../specs/qwen35-9b-focused/review/tracking.md)。

实测后只补了共享RAG在案中退出时的收尾检查：最终执行器在result写入前检查，失联置null。实测版本以相邻个案前检查及末案shared-after作结束证据，75案均同一boot/PID/start_ticks且就绪；逐案绑定见shared-boundary-audit.json。归档保留实际测量代码与43行收尾差异，原始elapsed不含新后置HTTP检查，数据与评分函数未变。

模型测量结束后，定向单元/进程内E2E为79 passed；独立评审的超时、坏流、未知模型清单、冻结不一致、嵌套工具结构、共享失联等反例均由红转绿。第一次全矩阵为1459 passed、1 failed、8 skipped：同时编辑报告触发既有BM25测试的工作树变化保护；七个数据库物理SHA仍相同。此失败及子进程输出保留，停止文件写入后重新跑最终矩阵。

最终冻结矩阵为 **1460 passed、8 skipped、3项既有warning，109.75秒**；七个运行数据库物理SHA前后相同，Ollama前后无驻留模型，Ruff检查及12个Python文件格式检查通过。完整命令与分阶段提交见[交付记录](../specs/qwen35-9b-focused/pr-stages.md)。

本轮没有前端改动。自有模型已核对卸载、RAG实际进程与launcher已退出、8000端口释放；现有Ollama服务仍运行。原始RAG未提交改动保留，其他组件clone无源码变更。
