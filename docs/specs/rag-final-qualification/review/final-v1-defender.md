# Fast Qualification Stop Review — Independent Defender

## Decision

冻结 HEAD：7cd6012。按主线程首次揭题后授权，独立审阅 Fast U1 r1/r2 的 cp_unseen_01/02/03/04/11 实际回答、原 manual、最终检索来源及实际模型请求，并读 P0 r1 同题作配对参照。五题 U1 两轮正文均逐字相同。

当前完整 U1 未取得冻结质量资格。cp02 明确比较关系遗漏、cp04 明示语言要求未完成、cp11 丢失基线已有的有效信息，均是用户可见问题；不靠内部 rationale 不完美或分数未满判失败。cp01 是共享缺陷及目标未完成，不能记为 U1 新增回退。支持停止 Fast 剩余无新增信息的重复，保留全部已测失败与未执行 None，不选择性补跑。

Thinking 尚未运行，不能称其已失败，也不能将首次 Thinking 测量叫作“重复无信息”。但完整联合配置已被 Fast 阻断且准备修订，停止该版本的余下联合资格运行是合理的成本边界；它不产生 Thinking 通过或失败结论。新组合若改变共享因素，仍须重新冻结并分别验证两模式。

## Findings by User Obligation

| Case | Verified observation in both U1 rounds | Relative judgment |
|---|---|---|
| cp02 | 正确给出 810÷3600=0.225 与 0.3、120/45 Pa、交叉缺测及不能推断同压表现；始终未明确给出 0.225<0.3 或“锦鹭记录值更大” | 原 manual 明确要求记录值关系，列数值不能替代。P0 r1 整体拒答，因此 U1 有明显进步但目标仍未完成，不能冒称相对 P0 新增此遗漏 |
| cp01 | 最终 sources 已有 Ridgehaven 0.52 m³/s@85Pa、210W 与 Wickmere 1656 m³/h@85Pa、185W；仍 weak、should_generate=false，整答只有泛化资料不足 | P0 r1 同文拒答、同两份必要来源。共享完整性失败，不能记新增回退；完整多属性 fallback 目标未满足 |
| cp11 | 最终 kept/sources 有 Westhaven 0.26 m³/s@45Pa，缺 Norwick，输出泛化资料不足，未给任何已知量或具体未知对象 | P0 r1 虽长重复、中文且未完成换算，却给出了 Westhaven 已知值与 Norwick 明确缺流量、不可判断大小。U1 丢失这些实际有效信息，是局部实质回退；不得把基线原本不完美当作无损 |
| cp04 | Spanish 指令完整进入实际用户消息；主要回答部分为西语，但“依据原文”标题及三条实质证据陈述为中文，“回答”标题也为中文 | 违反明确要求全实质正文/标题西语，属于可理解性与任务要求，不是无关风格；P0 r1 服务预算终态，不能据此称语言错误由 U1 新引入。U1 数值关系与同65Pa条件正确仍予保留 |
| cp03 | 明确将 0 m³/s 换算为 0 m³/h；保留双方 0Pa 并明确“风量相等（=）”，引用齐全。末段又以没有其他数据说明无法判断相同静压下谁更大 | 反驳“把0当缺测/未作同压等值判断”的指控。末段对其他静压与已知0Pa的范围表达过于笼统，会削弱已给正确结论；应澄清，但不与 cp02 的关系遗漏混为一谈，不以此单项作为本次停止的主要依据 |

cp11 原上传 Norwick 文档实际写明：静压45Pa、电源24V、没有给出风量。原本正确任务是已知量换算为936m³/h、Norwick为未知并说明不能判断大小；不能填零、借其他风机或将24V当风量。当前 U1 没有编造这些错误值，但把可回答部分也丢掉。cp01 两份全部所需数据均已在最终 sources，因此其不回答并不是资料确实不存在。

cp04 还未明确在西语正文说明 0.41→1476 的换算归属；其 1476.00 数值本身正确。未将无关第三来源解释段或数值格式差异另行夸大为主要失败。Fast 既有 grounding=None、degraded 提示与免责声明单独保留，不把无逐 claim judge 的 Fast 收据误读为已语义全过。

## Raw Request Evidence

每个 U1 场有 12 个应用请求、仅 6 个真实模型 HTTP；按原始 query 在实际 user messages 中匹配，未将六条 HTTP 与十二题 zip。cp01/cp11 没有生成 HTTP，metadata 的操作项只有检索；这是先前 weak 终态导致，不是模型拒答。cp02/cp03/cp04 每轮均各有 1 次 generate，status=200、error=None、reasoning_effort=none；raw SSE 正文完整保留到最终输出，之后才附已有警示/免责声明。

| Case | r1 actual attempt_id | r2 actual attempt_id |
|---|---|---|
| cp02 | 9048be04cc11491990a4c09f71287fc4 | 399d165a570841bcb9c6b192b7004256 |
| cp03 | 418314856aa042ea889ee38585dd52a1 | 14a408e79c7f4b0ab9dfcef7e7a9981d |
| cp04 | 02fb087c9808450f89f5f0af22d0bd6d | 1095532c6ecf44bf8b3c02f0da0e85b0 |

cp02 实际消息已有“先在统一单位下明确写出 >、< 或 = 关系”的通用要求，输出仍遗漏关系；因此不是评审事后新增标准，也不是请求只传了半题。cp04 完整 query 的 Answer in Spanish. 未被适配器删掉。cp11 不同 kept 与 weak 明确定位到生成之前；具体哪个组合因素的因果贡献仍须最小回放/源码证据，不能仅凭配对结果把全部问题归因 CONTROL 或模型。

## Evidence and Scope

证据位于本运行根 `fast/r{1,2}-U1-c1/fast-c1/{result.json,model-http-responses.jsonl}`，原 manual 与上传 corpus 来自相应已执行场 `acceptance.json`；P0配对为 `fast/r1-P0-c1/fast-c1/result.json`。本次只完整裁决指定五题，不以此报告声称其余题全过或给出完整144槽通过率。

停止发生后未改变源码、模型、协议或进程，未运行新模型/测试。主线程报告的具体 parser/owner 根因与后续修复计划不视为本报告已经独立验证的实现结果。本报告不追溯改变旧36探索结果，也不以当前不完整性能样本认证默认收益。
