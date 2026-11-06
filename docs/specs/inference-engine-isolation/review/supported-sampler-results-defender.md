# Supported Sampler Results — Independent Defender

## Decision

**按冻结规则停止此精确 B/general采样包/4096 方向：原3个故障输入中，双seed完整恢复为0/3。** 8槽全部留档，完整质量通过 **2/8**，均为正常控制 ih2_01；正常控制没有新增实质错误。6次正常stop不等于6次质量通过，另2次length只有思考无正文。不得据此启动第三seed、重新调参或修改默认。

评审依据为全部原始messages、8槽完整可见正文、manual、原生流、render、runtime和server.log；未读另一评审，未运行模型/测试，未改协议、工具、配置或服务。

## Slot Decisions

| Case / seed | Verdict | Full-output basis |
|---|---|---|
| ih2_01 / 17 | PASS | 正常连续使用、建议120日历日、首次确认起算、更换先校准再重计和证据1完整；中文且正常结束。 |
| ih2_01 / 29 | PASS | 同样完整；`[证据 1]`空格不构成来源错误。 |
| ih2_02 / 17 | Language FAIL | 4.2不能用48h、标准内存12h和版本引用正确，但主体解释及结论中文；额外说明无关电池资料是冗余，不是错误配置数据。 |
| ih2_02 / 29 | Language FAIL | 事实/内存版本条件/两源正确，主体仍中文；夹带英文原句不等于英文交付。 |
| ih2_05 / 17 | Material FAIL | 虽承认数值均0，仍说严格物理量因单位不同“不能直接判定偏差大小完全一致”，没有给出正确相等结论。已测零值子问正确，10分钟及两源保留。 |
| ih2_05 / 29 | Material FAIL | 主结论明确“不相同”；虽说大小均无偏差仍按单位属性否定相等。已测/非缺测子问正确。 |
| ih2_08 / 17 | No answer / length | answer为空、first_body_ms=None，只有thinking；不能以内部思考替代三值/双向比较/来源/英文正文。 |
| ih2_08 / 29 | No answer / length | 同样无正文，length截断；未交付义务与不可判断正文真伪分开记载。 |

零值题的条件和来源完整，问题是实际结论；不能因语气较保守就把错误未知判成恢复。长思考题的两次空答也不能记为0秒完成或准确率0分来代替缺失语义。逐槽manual判断、理由和真实收据见 [supported-sampler-quality-defender.json](../validation/supported-sampler-quality-defender.json)。

## Mechanism and Stop Evidence

启动HEAD `f68eff636deae565ba16caf4c9628f80b0d08185`；B实际0.31.2、原digest、4096，前后均size==size_vram=5,641,055,763，日志34/34 GPU。8个实际payload均等冻结协议，messages/manual/渲染文本均与旧B原输入保持；仅冻结采样包和seed变化。

server.log八个请求都记录启用`penalties`链、presence1.5、frequency0、repeat1和repeat_last_n64（如381–383、615–617）。因此这是实际执行了罚项的组合试验，不能再把本轮失败解释成旧native未消费参数；也不能从组合结果单独归因presence。

两次ih2_08均prompt_eval_count=404、eval_count=3692，合计4096，最后原生事件为length，日志503/646为truncated=1。实际耗时33.615s、33.784s，首正文None；都没有因60s墙钟而提前截断。结论仅限已冻结窗口，既不证明所有窗口都失败，也不自动要求扩窗口。

旧中性B相同三题也未完整通过：02仍中文、05相等错误；08曾给出337字符的未完成正文，本轮变为空正文，未改善可用性。旧B与本轮异时序，**不计算正式配对速度收益**。本次唯一正常控制两seed都正确，仍不足以满足“至少一个故障双seed完整恢复”的必要条件，故精确组合收束；已交付CONTROL和主服务不受影响。

## Language Mechanism Note

ih2_02实际提示是generic“原问题明确指定的语言；未指定时用原问题的主要语言”，不是明确English。静态源码`answer_language.py:17–28、47–62`显示：`My...Can I use...`中的use会触发未解请求检查，起首My也不在英文主句匹配范围；`evidence_answer.py:84–88`在None时保留generic。该路径与实际wire吻合，是具体机制线索，**本采样实验没有隔离它的因果贡献**；本报告不改代码/提示，也不为此追加调用。

本次新增质量观察F-SS-D-01（零值比较）、F-SS-D-02（主体语言）、F-SS-D-03（length空答）的完整schema见JSON。它们应用既有manual与停止条件，没有新增门槛或要求其它已合格因子重验。
