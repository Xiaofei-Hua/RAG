# Critic Report — Phase B Evidence

**Review target**: `docs/research/artifacts/phm-thinking-context-phase-b.json`、`phm-thinking-context-background-p5.json`、九组冻结corpus/run原始文件及 `docs/research/phm-thinking-context.md` 的Phase B结果段。
**Review mode**: 独立冷路径评测数据审查。
**Review date**: 2026-09-14。
**Method**: 只读JSON、SHA、NDJSON、配置与原始评分；用独立计算核对汇总，并用冻结的实际HF tokenizer重编码背景正文及前缀。未调用生成器、评分器或测试命令，未启动模型、GPU、服务、构建或下载；未修改代码/语料/结果/主报告，只写本文件。

## Summary

- 新增Critical: **0**；High: **0**。本轮未发现遗漏失败、缩减分母、单因素实发不符或将无效工具执行判为成功的问题。
- 九条件147案全部取得终态：130个status=completed、17个output_limit；没有unknown、timeout或未执行案。completed并非全成功，其中29案仍为严格质量失败；17个输出耗尽也原样保留为0分。
- P11→P12只改输出额度，严格成功从8/15到9/15；P5背景九个恢复均有模型实际发出的有效工具调用。P7原/中性均18/18，不能说中性背景又提高了该组成功率。
- **Admission**: 当前证据可以支撑有界探索结论，不能视为新留出、真实PHM或64K容量验收。实际共享与新后端结论仍待各自测量。

## Integrity and Denominators

Phase B artifact的2,025条文件SHA全部匹配，所读字节合计35,711,909；P5背景artifact的501条也全部匹配，它们是重叠来源，不能相加为2,526个独立证据文件。九份corpus manifest与事前registration中的SHA一致，run内嵌manifest与对应corpus一致，全部case文件SHA、唯一ID、预定schedule与completion逐项匹配，未发现额外或缺失的result。

`phase-b-registration.json`时间为13:46:58.850 UTC，首条件开始于13:46:59.323 UTC；九组依注册顺序执行，每组下一次开始均晚于前组已记录的卸载。P11记录7个output_limit，满足事前P12触发条件。所有组preflight均为0.24.0和空驻留，cleanup均为owned、unload_confirmed=True、after=[]。

注册的10份源码/设计/golden副本SHA匹配；九个run的六份代码快照均与注册相符。背景转换源码副本现已位于 `phase-b-code-snapshot/scripts/model_capacity/context_ablation.py`，与四背景manifest的transform_sha256一致，补齐此前实现评审的归档项。

147次观察来自九个基础场景SHA：seed1101五题型，加另两种子的四个工具场景；长度、profile和背景重复观察同一场景。不能把147当作147个独立业务场景或合并成一个候选的总体准确率。

| Condition | Planned | Strict passed | Tools | QA | Output limit | Zero-call tools |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P8 | 15 | 7 | 3/6 | 4/9 | 0 | 3 |
| P9 | 15 | 8 | 6/6 | 2/9 | 7 | 0 |
| P10 | 15 | 6 | 4/6 | 2/9 | 0 | 2 |
| P11 | 15 | 8 | 6/6 | 2/9 | 7 | 0 |
| P12 | 15 | 9 | 6/6 | 3/9 | 3 | 0 |
| P5 original | 18 | 9 | 9/18 | 不适用 | 0 | 9 |
| P5 neutral | 18 | 18 | 18/18 | 不适用 | 0 | 0 |
| P7 original | 18 | 18 | 18/18 | 不适用 | 0 | 0 |
| P7 neutral | 18 | 18 | 18/18 | 不适用 | 0 | 0 |

## Actual Requests and Tool Execution

**praise (non-blocking)**: 独立逐案核对了317次生成、170个实际raw tool_calls。NDJSON拼接出的content/thinking/tool_calls与response一致，终帧done_reason、eval_count和prompt_eval_count与result.steps一致。全部tool_events的步骤、名称、参数都可回连实际模型输出；有效调用与冻结tool_plan匹配，链步骤严格递增，对应工具结果进入下一请求。317个请求的历史assistant消息也逐字保留先前响应，包括Thinking，没有手写成功轨迹或丢弃推理续轮。

这里“实际调用”指真实Ollama输出了调用，随后由既定模拟PHM工具执行并返回冻结DTO。它不是Java、数据库、算法实例或RAG的实际业务链；所有row的native/simulated证据标签必须继续保留。

所有请求options/seed、think、system policy和首个user正文都与各自冻结配置/case匹配；oracle canary没有进入任何请求。独立解析最终JSON并按键、值及类型重算严格结果和核心事实诊断，全部与原评分一致；未从Thinking中提取候选答案补分。

以下各有15对首请求，逐字段差异恰为声明因子：P5→P8、P7→P9只变system policy；P8→P10、P9→P11只变system policy；P8/P9及P10/P11只变think；P11/P12只变options.num_predict。后续请求会包含各自模型产生的不同历史，不能把“初始受控单因素”扩写为所有后续消息也完全相同。

## Output Budget Findings

P11/P12每案初始输入和其余请求参数一致，输出额度4096→8192，六次/180秒案预算不变。所有本轮output_limit均有done_reason=length且最后一次eval_count恰好达到该profile上限，不是HTTP超时、缺usage或截断被误写为0。额度包含Thinking，不代表最终答案可用字数。

P12三个多跳题均严格通过；只有8K多跳从P11的0变1，生成5,525 tokens。三个版本冲突题仍各耗尽8,192 tokens，最终content为空，不能从内部推理补算事实成功。三个缺证据题分别生成7,209、7,143、7,908 tokens后停止，status/days事实正确，最终source却将两个DOC编号拼接成一个字符串。这三份是语法有效、字段类型有效但来源值错误的JSON，不能称为只欠JSON格式或算严格成功。

因此输出耗尽7/9→3/9，严格QA仅2/9→3/9，总严格8/15→9/15。P11/P12案耗时合计441.6447/696.8239秒，约增加58%；对应QA中位耗时与artifact、当前主报告一致。它是不同输出量/成功率下的预算比较，不是同质吞吐或统一启用长Thinking的充分依据。

## Background Pairing and Recovery

四背景条件每组完整18案；原背景重跑结果与Phase A对应18案逐案评分相同。P5原→中性首请求均只改变user正文，私有真值、问题、工具计划、采样、Thinking和policy未变。九个原失败全部是没有实际调用；中性组相应变为三条单工具调用或六条完整三步链，共恢复九案。原失败答案中未见本次检查的工具调用控制标记，不能把这些已停止的答案描述为“工具其实执行了，只是评分没看到”。

| Input target | P5 original | P5 neutral | P7 original | P7 neutral |
| --- | ---: | ---: | ---: | ---: |
| 4K | 6/6 | 6/6 | 6/6 | 6/6 |
| 8K | 2/6 | 6/6 | 6/6 | 6/6 |
| 16K | 1/6 | 6/6 | 6/6 | 6/6 |

本reviewer重新用实际冻结HF tokenizer编码：全部原/中性正文token数、三个marker的整数前缀token数、marker字节及完整题尾都精确一致。供应端却不是全部等长：P5和P7各只有15/18对初始prompt_eval_count相同，seed2202的三个tool_single中性请求各少1 token。P5九个恢复中八个的实际供应端初始输入数相等；剩余一案是16K的seed2202单工具题。P5派生artifact的18条逐对记录也与原始数据一致。

这支持在本配置下观察背景敏感性，并反对仅凭输入长度宣布不可跨越的8K界限。重复ASCII同时改变语义、词汇、重复性和潜在缓存行为；供应端证据位置未被证明与HF位置完全等价。固定seed、顺序运行和单次配对也不是位级确定性或普适因果证明。不能据此归因某一注意力机制，或承诺任意真实PHM背景可靠；不应观察结果后修改这三对语料来制造供应端等长。

## Resource and Reporting Limits

九组所有已记录步骤均为同model/digest、context_length=65536，实际最高续轮prompt为16,031。Phase B各长度的初始prompt范围为：4K目标2,210–3,025，8K目标6,307–7,121，16K目标14,498–15,313。目标档位不是实际正文或完整供应端输入的保证值，也没有测试接近64K时的能力。

独立核对4,335个GPU采样（含预热，正式case部分4,230），均非None且余量超过768MiB；完整采样峰值12,613MiB，最低余量3,690MiB，与artifact一致。两个P5原背景步骤的result峰值比最终samples峰值分别低5和1MiB；完整samples作为派生资源事实来源，这不改变任何门槛或本轮全局峰值，不回写旧row。以上均为隔离模型/桌面在场的全卡观测，未预热RAG，不能移用为16GB共享PHM容量证据。

本review结束时，主报告已更新为完整Phase B Results，九条件表、P11/P12结论及四背景表与原始数据一致；旧checkpoint被明确保留为早期子集。主报告中的模型研究、工程总矩阵和正在恢复的新后端下载不是本次数据审查的独立验证范围。后续须继续分开原生模拟工具、真实PHM辅助流程、独立留出和后端栈效果，不把工程测试通过当模型质量通过。

## Final Position

本轮新增C/H为0，无需修改原始成绩或冻结语料。当前结果支持“Thinking有利于这组工具执行、长Thinking的QA仍受输出结束与引用契约限制、P5长输入漏调用对背景构成敏感”的有界判断；不支持通用代理达标或默认部署推荐。后续新后端与真实PHM仍按各自已冻结协议验收。
