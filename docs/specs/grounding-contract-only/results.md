# Results — Single Contract with Thinking Retained

## Decision
固定K0/K1/K1/K0的16逻辑核验全部完成观察，两轮候选K1均不可用，保持JUDGE_SINGLE_CONTRACT_ENABLED=false。本精确因子没有恢复核验，也不能进入新题/默认资格；按预先失败分支收束，不追加同类提示参数组合。它与关闭思考、batch、新版引擎并发保持独立身份。

| Arm | Logical calls | Usable verdicts | Unknown | Physical attempts | ReadTimeout | Completed empty content | Total logical wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| K0 old contract | 8 | 2 | 6 | 14 | 11 | 1 | 785.794 |
| K1 single contract | 8 | 0 | 8 | 13 | 9 | 4 | 761.072 |

减少一条物理尝试和略早终止不是有效核验提速；无法用失败/空正文算成功分母。合计27次物理尝试（16逻辑+11次SDK重试），零实验补跑。已完成HTTP的可观测completion tokens为K0 11745、K1 21018；超时尝试没有完整usage，不能把缺失token算0或称这就是全部计算消耗。

## Quality and Root Cause
K0两轮电池事实分别28.466s/34.138s返回合法supported=true，理由只确认资料中的8 W/9 h，没有声称文件名映射已提供。该整句按首次调用前独立认可的离线人工分项规则评审；未映射filename不是这两次理由中的新增捏造。K1相同声明两轮都120秒左右超时，属于可用性退步，不是把true改判false。
K1两个零值硬标签均没有有效判定；两轮正确/错误零值都不能算通过，也不把None记数学错误。纯引导语manual-only只表示不强设真假，不表示运行时空输出合格。
K1四槽HTTP200/finish=stop但content为空，只有3789/5704/5826/5699个completion tokens的长reasoning；其余槽双60秒超时。原字段矛盾消除后仍反复自检/思考且没有JSON正文，直接否定“只修字段冲突就足够解除长核验”的假设。此结果不能分辨全部退化来自模型、采样还是native执行；也不据此否定历史9B对14B总体能力比较。

## Runtime and Reproduction
四场同HEAD f834a7e0234d509c61fb10b5bca7386dd4ae8aa7，A0.24.0-format-backport、原qwen3.5:9b digest、4096上下文、8649499264字节全GPU；各场独立进程/cache，4次零输出预载，每场末卸载。实际wire保留思考和旧max_completion_tokens4096（该engine不保证它有效封顶），B1、T0、60s/重试1、单组180s预算不变；仅single契约开关不同。
validation/protocol-v1.json与fixed-inputs-v1.json是首调用前冻结输入/标签；runner-v1.tar.gz保留工具/回归，metrics-v1.json及raw-v1.tar.gz保留所有请求/回包、未知、首尾环境和成本。双独立结果复核见review/results-{critic,defender}.md。按失败分支不运行留出/完整API晋级，不能说这两项验证已经通过。

## Next Independent Step
共享引擎竞争已有真实混合负载证据；engine-parallel-capacity继续同新版1/2槽独立实验。此失败不阻止已验证CONTROL交付，也不强迫先解决所有生成语言/数学问题才研究并发；新默认仍须相应真实质量与留出依据。
