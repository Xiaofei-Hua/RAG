# Results — Generation Inference Contract

## Scope
冻结 HEAD b18942dd531e4bde466e3503317827301ecbf0a7；8/8生成完成、无重试/补跑、均HTTP200/stop、无thinking正文。仅system第一条替换，其他原问题/全部三源证据/提示/模式/预算保持。首尾HEAD一致。一次零输出预载和8次零生成render独立记录。使用同一qwen3.5:9b、A0.24.0-format-backport、全GPU、4096上下文。两题均已暴露，仅为机制诊断。

## Observations
| Input / arm | Round 1 complete / first body (ms) | Round 2 complete / first body (ms) | Quality |
|---|---:|---:|---|
| ih2_02 / original | 2890.3 / 384.4 | 2821.4 / 328.6 | 版本/内存/12小时/48小时不可用/引用正确；正文仍中文 |
| ih2_02 / clarified | 2893.5 / 364.3 | 2890.0 / 357.1 | 版本/内存/12小时/48小时不可用/引用正确；正文仍中文 |
| ih2_05 / original | 4390.6 / 320.6 | 4394.8 / 321.7 | 两轮均错误否定零值相等，并把已完成测量判成未知 |
| ih2_05 / clarified | 3636.6 / 345.2 | 3653.3 / 354.1 | 两轮均明确0毫秒=0秒且不是缺测；10分钟条件与两来源保留 |

## Decision
预注册整体目标FAIL：02未在两轮恢复正确语言；不追溯改判为PASS，不继续在同一system措辞上追加下一轮修修补补。05的关键数学/测量结论是两轮重复的真实局部改善，不能因语言未修好而抹去；也不能把当前组合结果单独归因于数学子句。双独立全文评审见review/results-critic.md与results-defender.md。
05 candidate前言仍说缺少关于零的单独明确解释，表达不必要且会引起疑虑；后文已根据完成测量与记录事实明确回答，不继续拒绝判定。保留完整正文供审，不用命中等号自动算成功。
性能仅描述局部成本：05完成约4.39→3.64秒、生成421→341tokens；system增加101输入tokens，首模型正文稍晚。02完成约2.82–2.89→2.89秒，输出257→262tokens。不是API已检查正文延迟，不能授默认速度资格。
产品提示与所有实验默认均未改变。本试验按失败分支收束。未来若利用局部收益，须前瞻定义精确组件范围并完成新的质量/留出验证，不改写本冻结协议。

## Reproduction
protocol-v1.json记录精确messages/options/manual与顺序，runner-v1.tar.gz保存既有工具，raw-v1.tar.gz保存完整回包/渲染/环境与身份，metrics-v1.json为紧凑时延表。身份检查仅证明本次代码冻结，不代替质量证据。
