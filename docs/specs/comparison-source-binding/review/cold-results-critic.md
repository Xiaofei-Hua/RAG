# Cold Results Critic — Source Binding

## Decision

独立核对冻结 `af82b69` 的六次实际请求、完整 SSE 和所有正文：**B 0/3、M 0/3 完整通过，来源定位组合未闭合目标，不进入生产接入。** 这是一个已暴露题的三轮重复，不能当作六个独立题。无缺失槽；不补轮、不重判旧 U2/U3。critic 未运行模型、测试或编译。

证据：`data/eval/readiness-recovery-20261025/source-binding-cold-v1-20261106/results.json` 及 `validation/cold-v1.json`。

## Input and Execution

六槽依次 `(r1 B,M)/(r2 M,B)/(r3 B,M)`，每槽实际 payload 均与对应冻结 payload 相同。B 与捕获 U3 的完整 HTTP payload 相同；M 保留系统消息及原用户消息前缀，仅追加固定规则和字面定位 JSON，共392字符。messages 总字符数1669→2061，非 token 数。

表中来源1命中 Ridgehaven、来源2命中 Wickmere、来源3空列表，与三份正文一致；没有使用文件名判实体、注入人工推导、删除来源或改预算。每次一条生成 HTTP；全部200、error None、stop、DONE。独立从 SSE 重构的 content/reasoning 与落盘结果一致；reasoning 均空，usage 全 None，不据此推断内部 token 总成本。运行前后 qwen3.5:9b 的 size=size_vram=8649499264、context4096。

## Whole-answer Review

| 轮次/臂 | 完整质量 | 实际错误 | 完成耗时 ms |
|---|---|---|---:|
| r1 B | FAIL | 来源3被称为 Wickmere alternative，并将其0.24@55 Pa换算864当作该对象另一记录。 | 5317.101 |
| r1 M | FAIL | 来源3被称为 `a blower (Wickmere/苇溪)`，仍无据绑定两个名称。 | 4766.573 |
| r2 M | FAIL | 与 r1 M 全文相同。 | 4781.884 |
| r2 B | FAIL | 与 r1 B 全文相同。 | 5218.957 |
| r3 B | FAIL | 与 r1 B 全文相同。 | 5249.736 |
| r3 M | FAIL | 与 r1 M 全文相同。 | 4759.931 |

两臂六次均正确交付主要数值：Ridgehaven 0.52 m³/s→1872 m³/h >Wickmere1656，210 W>185 W，85 Pa、两属性、英语及主要引用均保留。但整答不能忽略额外无据身份/测量陈述。

M 的部分行为改善是：不再将第三源864数值作为 Wickmere 的补充比较，而按55 Pa条件将第三源排除于直接主比较。它仍在同一个单数对象括号中写 Wickmere/苇溪，没有声明名称关系未知，也没有原文别名依据。因此“未用于主比较”不使该身份陈述正确，六槽均不能完整通过。

## Continued Finding

- **id**: F-CEB-DEV-01（既有真实API错误持续，不重复计为新生产发现）
- **severity**: High；原生成来源归属边界错误仍存在。本次M仅冷实验，未声称已上线或造成新的生产回退。
- **location**: `results.json` slots 1/4/5 的第三条 Evidence Summary 及 Wickmere note；slots 2/3/6 的 Note on Evidence 3。
- **symptom**: 完整原文从未将苇溪等同 Wickmere，B/M仍分别用 alternative 或 Wickmere/苇溪建立该关系。
- **impact**: 若作为答案交付，会增加无依据的实体/测量关联；正确主结论不足以通过完整质量义务。
- **root_cause**: 正确两方证据已在上下文且定位表也正确，失效位于模型对独立来源的综合；追加禁猜别名规则和定位表仍未使它守住对象边界。
- **recommendation**: 停止该提示组合的接入及追加轮次，转向验证已有生成思考路径的有限退路；保留完整三来源，不以删干扰源或删质量义务取得通过。
- **verification**: 本轮三次M均复现。后续探针需重新冻结、同题完整义务审阅，并如实记录思考及耗时；不能直接给生产/多题资格。
- **status**: open

## Prompt Causality and Minimal Next Step

实际提示是“先列出回答原问题所需的原文依据”，并要求不增加未问对象/事实；**没有要求逐一概括每份来源**。错误在六次均首次出现在 Evidence Summary，说明冗余第三源概括是具体出错位置，不能据此断言模板强制全源或它是唯一根因。M又增加了一条第三源说明，但没有消除错归。当前证据不支持继续叠加同类提示、同时改模板和证据再宣称单因子修复。

建议优先采用已规划的有限思考退路探针：使用原B完整请求，仅恢复模型默认思考参数，保持一次生成、完整证据和预算；不与压缩模板/删除概括同时改变。是否存在思考以实际收据核对，完整答案及耗时决定下一步。复杂自由生成保留思考是可检验的选择，不要求已独立验证的 intent/grade 控制优化或确定性完整比较计划一并回退。

现有代码中 Fast 参数策略由 `models/llm_models.py:175–197` 决定；共享 Deep 生成仍在 `agent/skills/generate/skill.py:925–928` 强制 reasoning_effort=none。因此仅将 API mode 名称换成 Thinking 不能保证本次复杂生成恢复思考，后续接入必须明确真实参数边界；当前只做探针，不提前开发通用难度路由。

## Cost Interpretation

模型完成耗时中位数 B5249.736→M4766.573 ms（约-9.20%）；首content中位数176.349→251.838 ms（约+42.81%），首content只是 `###` 标题。M正文字符1668→1332，较短输出与较短完成时间同时出现，但没有合格答案收益。

这些是冷模型生成时刻，不包含检索、输出检查或发布，不能称受检首段/API提速。usage None不补零；不因较快错误输出允许接入，也不从三个重复推断总体性能。后续思考路径即使更慢，只要完整质量合格，仍可与已独立优化的控制/检索机制分开衡量成本取舍。
