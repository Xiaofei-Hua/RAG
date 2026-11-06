# Cold Results — Independent Defender

## Decision

冻结 `c36ab74685330b08eb1bc0961868193f678fa488` 的 S1/S2/S3 **3/3正文语义通过，语义未定0；完整协议条件未满足**。实际输出保留原题两属性、原值换算、双方85Pa、对应引用和英语，未再出现苇溪/Wickmere别名或第三方测量错归。该结果仍支持继续有界生产接入设计与开发，但不是完整协议PASS、实际API、多题/新留出、混合负载或默认资格。

## Environment Addendum — 2026-11-06

已核对 `data/eval/readiness-integration-20261106/resource-conflict.txt`：另一chat的pytest于15:05:28启动、主Ollama runner于15:05:55启动，与S的15:07测量重叠。冻结payload与模型权重未改变，三份完整输出的语义判断保留为开发线索；资源非独占使耗时不再具备干净性能证据或完整协议资格。此限制不扩大为停止设计/开发的新门槛；后续资格须在资源空闲后执行新的冻结真实API对照。本次补充仅在 `RAG-readiness` 隔离工作区进行，未修改原工作区业务源或干预另一chat进程。

独立读取冻结 `validation/cold-v1.json`、实际 `data/eval/readiness-recovery-20261025/supported-selection-cold-v1-20261106/results.json` 的三次完整输出/请求，并重组原始SSE。未运行选择函数、测试或模型，未修改生产代码。

## Selection and Input Control

选择记录的 anchors 来自原问题两对象，attribute 为 `recorded airflow rates and power consumption`。既有源内witness及实际相关性结果为：

| Original source | Known score | Supported object | Selected |
|---|---:|---|---|
| 1 Ridgehaven blower | 0.999715953 | Ridgehaven blower，两属性 | Yes |
| 2 Wickmere blower | 0.999705917 | Wickmere blower，两属性 | Yes |
| 3 苇溪风机记录二 | 0.902285988 | 无当前所问对象witness | No |

这些判断与实际原文、现有typed解析及多属性源内归属路径一致。第三源并非因分数低于阈值而被删；它的分数已知且很高，但没有本题对象属性支持。两方所需facet均已有可用支持，fallback=false。实际选中文档完整等于原kept的第1、2项，原始字段/单位/85Pa/210W/185W均保留，未按manual标签或文件名提供答案。这一题只有两个合格候选，不能据此把策略泛化为“永远只留两份”。

三槽实际payload均等于冻结S。reference payload完全等于此前B；system、原问题、两次问题重读、所有生成规则和非messages参数保持一致。唯一user消息diff是删除原证据3的完整块；没有增加来源绑定表、指令或期望换算值。上下文中的证据1/2编号与真实选中文档对应。user输入1235→1170字符，减少65字符。

## Whole-answer Review

三次完整正文逐字相同，但仍逐槽核对原manual与附加事实：

- 证据摘要分别给出 Ridgehaven 0.52m³/s、85Pa、210W与Wickmere1656m³/h、85Pa、185W，并紧邻正确[证据1]/[证据2]。
- 明确写出0.52m³/s×3600s/h=1872m³/h，保留Wickmere原1656m³/h，不隐藏原单位或混用功率。
- 明确回答1872>1656、210W>185W，两属性均为Ridgehaven更大；没有外推效率或整体优劣。
- 标题和实质正文为英语；85Pa已在对应事实块清楚保留，无需每条结论机械重复条件/引用才算通过。
- 没有别名、额外第三对象事实、伪对话、空答或截断片段。通过依据是完整用户义务与事实归属，不是仅命中关键词或所有内部字段更优。

## Execution and Cost

三次均status200、error=None、finish_reason=stop、[DONE]齐全；重组SSE与保存answer逐字一致，每次一次generate。reasoning为空，usage仍None，不报告推理/输出token节省。前后记录均为同模型digest、context4096与约8.65GB显存驻留。

| Slot | First model content ms | Completion ms |
|---|---:|---:|
| S1 | 606.004 | 4797.479 |
| S2 | 230.779 | 4327.768 |
| S3 | 310.534 | 4445.873 |
| Median | 310.534 | 4445.873 |

实际首内容均为 `###`，不能称实质首段或受检发布。正文每次1097字符。以上仅保留共享资源环境中的原始耗时观测，不作为干净性能或净收益证据，且未经过检索/API检查链；不把历史B时间计算成新的同期净提速。单题三次重复不能当三道独立问题。

## Eligibility Boundary

当前完整支持集合在三次原预算/无思考调用中交付了合格答案，为有界选择策略提供了正面开发证据；U2/U3、B/M/T旧失败继续保留，不追溯改判。来源提示或思考分支没有因此获得资格。

同意下一步先明确生产scope：无法解释的尾部义务退回原路径；保留支持同一对象的重复/冲突记录及明确缺测；所需覆盖或相关性未知/异常沿原降级。当前题的单位表达与逐属性结论已覆盖，不代表typed天然涵盖任意规则、别名说明等额外要求。既定独立评审、单元/进程内E2E、真实API及新留出再验证这些边界即可，不要求形式化证明任意删文安全，也不降低事实门槛。
