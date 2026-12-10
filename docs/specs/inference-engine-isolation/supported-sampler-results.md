# Supported Sampler Results

## Decision
固定8槽全部执行，独立双评审完整质量仅2/8（正常控制两seed），三个故障均未在两seed完整恢复。停止这套B0.31.2 general preset追试，不开启更多采样矩阵，不更改主服务或默认。此前中性A/B16次未恢复的结论保持；本轮也不否定所有推理引擎/上下文配置。

## Observed Results
| Input | Seed 17 / 29 | Outcome |
|---|---|---|
| 正常校准事实 | 2.524 / 2.347s，均stop | 条件、起算、建议性质与引用齐全，无新增实质退步 |
| 英文固件条件问题 | 2.501 / 2.808s，均stop | 主体仍中文；seed29另外有不严谨额外解释，完整义务失败 |
| 0毫秒与0秒 | 2.624 / 5.296s，均stop | 前者拒绝确认物理量相同，后者明确不相同；两者均正确保留“已测量”，但该子项旧中性B已正确 |
| 长思考冲突功率 | 33.615 / 33.784s，均length | 404 prompt + 3692 generated达到4096；全部为思考，正文为空，first_body=None |

以上是此次实际墙钟，不是同时间配对提速率；旧B仅历史诊断背景，不能把截断或空正文记成更快回答。2/8来自4个已暴露输入各2seed，不能当通用准确率或新独立留出。

## Runtime and Tool Evidence
首调用冻结commit f68eff636deae565ba16caf4c9628f80b0d08185，结束HEAD相同。B0.31.2、同qwen3.5:9b digest、4096、全GPU；一次零输出预载、8次零生成render、8次实际生成，无重试或补跑。server.log显示penalties链实际presence1.5、repeat_last_n64，非思考T.7/p.8与思考T1/p.95均送入实际sampler。完整messages/模式与原4输入保持。主服务未加载模型竞争，实验结束卸载并停止自有B服务。

工具红6失败/6通过→绿12通过，mock覆盖实际wire与旧协议兼容，runner/测试首调用前归档。原始完整SSE、正文/思考、usage、runtime和server日志归档validation/supported-sampler-raw-v1.tar.gz。

## Root-cause Implications
运行时确实改变输出与结束行为，但“升级到已安装B+官方general采样”没有闭合当前故障。零值数学关系和语言错误不是这次参数未传造成；不能继续仅靠升级/调温解释。
当前英文输入的语言提示仍为generic fallback（My...Can I不在原窄选择器），而system与任务规则主要中文，这是直接可定位的交付提示机制。资料封闭约束与必要单位推导之间是否冲突是后续假设，尚未通过受控改动证明，不能冒称根因已证。
另一独立瓶颈是逐条核验长思考：既有CONTROL-only两题14 judge HTTP仅2有效判定。下一行动针对已复现single/batch核验契约错位与实际核验时延，不将失败生成组合重跑成新的大资格矩阵。

## Independent Review
- review/supported-sampler-results-critic.md及validation/supported-sampler-quality-critic.json
- review/supported-sampler-results-defender.md及validation/supported-sampler-quality-defender.json

默认与已交付CONTROL保持不变。此结果只收束本实验，不代表长期goal或第3/4步已完成。
