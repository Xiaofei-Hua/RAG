# Design

## Direct Evidence and Prior Work
mixed-load-diagnosis固定真实负载中，r1 isolated第5条judge用5918 completion tokens/59.501s，却没有content；reasoning反复纠结旧前缀entailed与尾部supported格式冲突。第7条普通事实也用2414tokens/24.086s才正确返回。核验占唯一执行位并使后到Fast两轮约多等一分钟，Deep四次180s无有效答案。
独立范围复核validation/scope-review.md未找到“只启用single契约而保留思考/旧预算”的既有真实单因素；旧P1等共用了none/compat/source。不能让关闭思考后错判零值的结果，替代对纯契约修复的判断。本轮复用已审实现，不再增加一套system规则。
研究沿既有ALCE作者与实现对齐证据/声明；再从[Abhilasha Ravichander主页](https://lasharavichander.github.io/publications.html)追踪[EQUATE](https://arxiv.org/abs/1901.03735)与[作者实现](https://github.com/AbhilashaRavichander/EQUATE)：一般NLI能力不保证数值蕴含，符号数量推理也有语言覆盖取舍。因此保留已暴露的正负零值硬事实对，不以合法JSON替代语义质量；不迁入论文效果数字或新符号执行器。

## Exact Intervention
K0关闭、K1开启现有JUDGE_SINGLE_CONTRACT_ENABLED。它是现行instruction-only entail_single + supported/rationale schema的完整契约因子；不能分别归因prompt或grammar。现行profile文字不改，off原输入逐字保留。
两臂JUDGE_LLM_NO_THINK_ENABLED=false、JUDGE_TOKEN_LIMIT_COMPAT_ENABLED=false、OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED=false、batch/source/mapping/headings均false，B1。保留原wire max_completion_tokens4096及原engine默认思考；该字段在当前引擎不保证有效4096封顶（已有5918实录），不能把本诊断写成已解决token预算兼容。模型qwen3.5:9b、A0.24.0-format-backport、4096上下文、全GPU、T0、60秒SDK超时、1次SDK重试不变。
四个单声明group：本次实际legacy引导句和9小时事实，另加既有错误/正确零值原声明；每条原完整context保留，标签/来源追溯只离线。引导句只观察解析和理由，不强设true/false。没有从答案中删引导句或把False/None混合。

## Bounded Execution and Metrics
r1 K0→K1、r2 K1→K0；每场独立进程/cache，固定4个单声明group按原序串行，16逻辑槽。只使用group_result(batch_size=1)→现行aentail_many单条委托→aentail，复用真实LLMJudge与HTTP观察器。每组180秒现有请求预算，SDK重试实计；零实验级补跑/修复调用/改种子/追加样本。每场一次零输出预载，无题目预热；卸载及版本/完整GPU记录沿用已测冷探针做法。无效环境保留未执行None并停止。
主目标是有效核验的完成与耗时：逐槽解析supported/rationale、未知、实际HTTP/token/think/完成墙钟。基线超时/空正文留分母，不从成功子集宣称提速。候选须两轮两个零值整句硬标签都正确且可用，8 W/9 h事实不得被否定；电池整句包含context未映射的文件名，因此整句只作人工分项评审，因该映射缺失而保守拒绝记录为caller证据边界，不误记数学退步，也不得谎称映射已提供。解析与rationale不得新增实质失真；引导句理由可说明无可核查属性，不能因此假称资料缺少已给出的事实。候选没有义务修好所有RAG生成/语言缺陷。
只有候选满足这些边界、恢复原不可用或减少完成耗时，才进入另冻的新题及完整API独立验证；不把16槽当默认资格。若候选新语义错判或仍不可用，则本精确因子保持off并收束，其他独立CONTROL/引擎实验不被串联阻止。

## Engineering and Review
无业务代码/接口/shared_state/前端/默认变更；新冷启动器仅在tests/integration复用现有group_result、capture和隔离环境，原探针不改。先并行独立设计评审；最小单测红绿证明only-single因子、完整claim/context和None/无补跑，其他生产代码已完成unit/API/全矩阵，不重复全量。
停止并卸载自有模型即回原状态。官方0.40.15仅下载解压，未启动/替换，不混入此同引擎单因素。冷原始数据/协议/工具首调用前冻结，结果再双独立审阅；严格保留思考与禁思考候选的不同身份。

## Pre-execution Label Correction
首次K0/K1调用前，双独立复核确认电池整句含不可核查的文件名映射，原整句true过度绑定来源与事实；仅离线整句改manual-only、8 W/9 h事实单列true。原claim/context/payload/顺序/16槽均不变，两个零值真假标签不变。真实API的来源正确性仍是另行资格要求，本诊断不授默认。见review/critic.md与defender.md的冻结前补充。
