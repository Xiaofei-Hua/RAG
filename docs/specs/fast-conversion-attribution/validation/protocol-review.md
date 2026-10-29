# Protocol Review

## Verdict

PASS（2026-10-29，E8 首调前独立静态审阅）。diagnostic-protocol-v1.json 和 development-protocol-v1.json 与本 feature 的 design.md 一致，无剩余协议阻断。诊断通过只允许进入已暴露原 42 题开发回归；不能据此默认启用、宣告独立留出通过或推进第 3/4 步。

Reviewer: /root/holdout_reviewer。只读设计、两协议、原协议/历史实际输入、冻结提示文件与相关加载代码；模型、检索、测试调用均为 0，未改业务、协议或 HEAD，仅写本报告。本报告不替代实施独立评审、红绿、完整矩阵、Ruff 和原 E6 完整 payload 复放前置。

## Dataset and Schedule

| Item | Diagnostic | Development |
|---|---|---|
| Full corpus | 57 份完整对象与原 fast-record-answer pilot 完全相等 | 57 份完整对象与原 grounded-numeric-comparison formal 完全相等 |
| Cases/manual | 原 6 个完整 case 对象逐项相等，包含 query/manual/sources/diagnostic keywords | 原 42 个完整 case 对象逐项相等，未改原人工事实和缺信息边界 |
| QA | 6×2×3=36，各臂18 | 42×2×2=168，各臂84 |
| Native warmup | 每独立场景一次原16token请求，共6 | 每独立场景一次同请求，共4 |
| Order | E6/E8、E8/E6、E6/E8；每场同6题原顺序 | E6/E8、E8/E6；每场同42题原顺序 |
| Preparation failure | 原6计划槽均保留，测量None | 原42计划槽均保留，测量None |

两协议全部场景 c1、独立进程/存储，先完整摄入57份资料及原barrier，再预热和测量；预热不算QA。原54及E7三轮换算呈现失败完整保留，旧 quality-audit 仍是 E7 15/18。这些题已经暴露，后续独立新12必须另行冻结，不得将本次重新命名为盲测。

## Baseline and Candidate

两协议 configuration 完全相等。E6的numeric_prompt逐字等于冻结 e6-numeric-rule.txt（去除末尾文件换行），且该完整规则实际存在于旧 r1-E6-c1 的 Cobalt HTTP输入中，保留“不要输出内部字段名或数据定界符”及旧换算句，未退回更早E5提示。

只读 configure_frozen_arm 确认：原 configure 后为E6恢复该numeric规则；E6保留当前已审owner/语言修复，compact通过原policy_environment明确false。没有用E5旧owner或新E8规则冒充E6。最终复读两份协议的 numeric_prompt.E8：均已保存完整候选文本，逐字等于AST读取的production字符串；说明另存E8_restore，没有以“production new numeric rule”的描述冒充冻结全文。该完整E8字符串恰为E6旧规则仅将指定一句替换为设计中的明确换算要求，其余数值关系、工况、引用、不可信数据边界不变，compact=true。

E6/E8是组合方案比较：compact和换算表达共同不同，不将观测到的全部速度变化因果归于新增一句。两臂相同qwen3.5:9b、backport/权重、T0、max_completion_tokens4096 legacy行为、reasoning_effort=none、60秒、SDK retry1、客户端240秒；其余控制/判定因素按policy_environment为false。没有增加生成、judge调用、泛型单位解析或缺失分数替代。

## Gates and Scope

诊断要求E6/E8各18/18完整质量，事实/主体/版本/数值/单位/换算来源性质、比较关系、工况、否定/建议、语言、正文引用与所有额外声明全部核对实际kept和原manual；逐case/round不得退步。不能用自动keywords掩盖缺失说明，Sable旧中文拒答词局限仅诊断，固定免责声明不计正文语言失败。

只有两臂各18全部真实完成单次生成、client ttft和唯一generate operation_span均可测，才计算全18槽的E8/E6首正文P50/P95与生成区间P50/P95。线性(N−1)q，四比值均未舍入≤1.0；None意味着不确定，不能补0或选成功子集。此门槛与原E7诊断一致，没有通过改题、改标签或使用失败E7基线来获得资格。

development.prerequisites 明确要求诊断36完整质量与性能通过后才可首调。开发 quality_gate 规定E6/E8各84完整质量、无逐题逐轮回退；metrics明确E8 84/84及全部168保留，不能解释成只需成功子集。全84/臂首正文、生成区间、实际调用/失败和None按相同口径报告。不得用新轮次替换旧失败，或以安全weak/unknown/未执行作为完整回答成功。

全部来源/引用须支持实际声明，sources元数据不替代正文引用；只沿原受检最终正文发布，原护栏/PII保留。当前两协议没有新真实输出可审；后续仍需保留全槽原始答案、实际kept、请求/响应、operation测量、重试和预热，按协议独立全文核验，不能预先视为合格。

开发合格才授权独立新12及原同轮9F完整API c1/c4三轮正式验证，原全流程P50/P95≤+10%不变。第3/4步还需精确组合的完整质量/正式性能及混合排队/段落后置证据，本次协议审批不解除这些条件。

## Findings

首次协议生成的重复E8键曾使numeric全文被说明覆盖；最终首调前版本已经修正为完整E8文本，并将说明移至E8_restore。本reviewer复读两份最终协议，均逐字等于production及设计要求的唯一句替换。该协议问题已消除；不把受其影响的首次golden失败当有效红证据，修正后的红绿仍由实施审阅与原日志证明。\n\n最终未发现剩余样本、分母、顺序、旧提示冻结或阈值冲突。完整E6 payload mock、当前实施评审和测试矩阵属于协议列出的首调前置，须由主线按现存证据确认；本 reviewer 未运行或假定它们通过。
