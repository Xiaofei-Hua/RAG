# Cold Results Critic — Supported Selection

## Decision

独立复核冻结 `c36ab74` 的选择协议、实际输入及三次完整SSE/正文：**S 3/3完整通过，新增 Critical/High/Medium/Low 均0，可进入生产接入设计。** 此结论限于一个暴露题的冷路径重复，不是实际API、默认、留出或总体不退步资格；旧B/M/U2/U3失败不改判。critic未运行函数、模型或测试。

证据：`validation/cold-v1.json` 与 `data/eval/readiness-recovery-20261025/supported-selection-cold-v1-20261106/results.json`。

## Selection and Input Review

原query由既有typed语法提取 Ridgehaven/Wickmere 及 `recorded airflow rates and power consumption`。冻结收据与既有witness路径及原文逐项相符：来源1自身具风量、功率，支持Ridgehaven；来源2同样支持Wickmere；来源3苇溪不含任何所问对象，支持集合为空。原相关性分别0.999716、0.999706、0.902286，均与U3真实kept相同；第三源并非因为被人为打低分而删除。

按已审“支持任一所需facet且已知相关性>=0.35；缺覆盖/未知则原集合”的协议，选择原索引[1,2]、fallback=false。两个selected_sources对象逐字段来自原kept，原正文、单位、85 Pa和功率完整保留。未用manual/sources标签或文件名来判主体；评审只读核对冻结选择收据及既有函数语义，没有自行重跑选择函数。

三次实际payload均等于冻结S。reference_payload等于U3实际完整HTTP；S与其系统消息和非messages参数相同，用户消息仅证据块变化，输入减少65字符。原问题、语言提示、生成规则、temperature0、reasoning_effort none、4096字段及完整工作预算未更改，没有来源定位附加表或新答案指令。

## Whole-question Verdict

| 槽 | 完整裁决 | 完成耗时 ms |
|---|---|---:|
| S1 | PASS | 4797.479 |
| S2 | PASS | 4327.768 |
| S3 | PASS | 4445.873 |

三份正文相同，均满足全部原义务：

- Ridgehaven原值0.52 m³/s明确乘3600换算1872 m³/h；Wickmere原值1656 m³/h保持，主比较明确1872>1656。
- 功率分别210 W和185 W，明确Ridgehaven较大；没有用风量替代功率或推断效率/整体性能。
- 两方资料的85 Pa在实质依据中保留，风量与功率分别正确引用[证据1]/[证据2]，原值归属清楚。
- 实质全文英语，无苇溪/Wickmere无据别名、错误缺测、第三方补充测量、伪用户对话或其他新增实质事实。

比较结论的支持可由紧邻的已引用分项追溯；没有额外引入每次重复数值都必须再次加编号的新判据。本题两属性都在保留原文中，不因缩减来源丢失原请求义务。成功说明该固定问题的支持集合选择值得接入研究，不说明一般规则、别名资料、冲突或缺测均可被同样删除。

## Receipts and Cost

三次均HTTP200、error None、stop、DONE；从原始SSE重构的正文/思考与落盘字段一致。reasoning为空、usage为None，每次只有一次生成。前后模型size=size_vram=8649499264、context4096。

模型完成耗时范围4.328–4.797秒，中位4.446秒；首content中位310.534ms且只是标题，不是受检首段。正文1097字符。与历史B/M相比观察到完整质量改善，但本轮不是同期配对实验，不能报告净端到端提速或推断token节省；usage None不补零。

`praise (non-blocking)`：此处在不增加模型轮次、没有继续叠提示的情况下，完整回答同时保留两属性与条件并消除已复现别名错误。下一步应按既定计划明确生产任务义务/冲突/缺测/通用规则边界，默认false，经独立设计、红绿和真实API多题后再判断推广；不能将本冷结果直接关闭原生产质量问题。
