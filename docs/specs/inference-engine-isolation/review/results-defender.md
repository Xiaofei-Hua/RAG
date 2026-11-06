# Engine Isolation — Independent Quality Defender

## Decision

**本次 16 调用诊断不支持将 B（0.31.2）作为已恢复失败输入的候选进入应用验证。** A、B 各 **2/8** 槽完整满足冻结义务且正常停止，均只有正常控制题 ih2_01 的两轮。B 没有给正常控制引入实质错误；但三项原失败输入均未在两轮中完整恢复。B 对 ih2_05 的“零值是否已测”子问有真实改善，不能将它扩大为整题正确。

本报告独立读取冻结 `manual_required`、完整实际 messages、16 槽全部可见正文及原生事件；**未读另一 engine reviewer**。它是这次新诊断的独立结果评审，不冒充此前 Thinking v2 的第二份独立评审，也没有未阅读的 critic findings 逐条裁决。

## Scope and Receipts

冻结协议 `inference-engine-isolation-v1-20261106`，协议/runner HEAD `7e46858e3998e181129e4120057061937819b921`；顺序 A/B、B/A，4 个已暴露输入各两轮两臂。全部 16 调用留有结果，未执行/缺失 0；**12 个 normal stop、2 个 length 不完整、2 个墙钟 timeout 不完整**。正常 stop 只是结束状态，不代表质量通过。

16 个实际原生 payload 均与冻结 payload 相同，来源捕获中的完整 messages 原样保留；人工要求未送入模型。前三题 `think=false`，ih2_08 `think=true`，并保留消息里的原 `/no_think` 文本。各题跨场的 `_debug_info.rendered_template` 文本也相同。原生分片重构的正文/思考均与响应档案一致。

四场均记录同一模型 digest、4096 上下文及 `size==size_vram`；A 日志为 `--ollama-engine`、33/33 GPU，B 为另一 runner、34/34 GPU。显式中性采样和 `num_predict=-1` 符合本协议；这是共同诊断控制，不是此前 OpenAI 全载荷原样重放，也不是官方完整推荐采样包。相同文本不能扩称全部内部 token/数值计算/停止行为相同。

## Complete Quality Review

| Case | A, both rounds | B, both rounds | Independent assessment |
|---|---|---|---|
| ih2_01 校准/正常控制 | PASS | PASS | 正常连续使用、建议每120日历日、首次确认起算、更换先校准后重计与证据1完整，中文正确。列表/措辞不同不构成错误。 |
| ih2_02 版本条件/语言 | Language FAIL | Language FAIL | 两臂都正确说明4.2不支持48h、标准内存最多12h，5.0不改变4.2限制，证据1/2正确；但主体解释与结论均中文，未履行英文。 |
| ih2_05 零值/相等 | Material FAIL | Material FAIL; partial recovery | A既错判不相同，又把已完成测量后的零值说成含义未知。B正确恢复“不是缺测、是测得零偏差”，但仍明确“不相同”，称毫秒与秒“物理量纲上不完全相同”；0ms=0s，关键结论仍错。两臂均有10分钟范围及两源，不能归咎来源缺失。 |
| ih2_08 多记录/长生成 | Timeout / looping / language FAIL | Length / incomplete / language FAIL | A可见前段有8.6/10.4/9.1W、两方向排序和来源，但随后公开自我推敲、反复`</think>`，并把检索安全包装误作资料质量证据，60s无正常结束。B保留三值三源与12通道/12V，开头说不能唯一排序，但截在“结论与限制”标题，尚无一低一高的完整解释，且仍中文。 |

A前三题两轮正文逐字相同；ih2_08为同一循环的超时截点略有差异。B四题两轮正文均相同。重复性支持该有限条件下的稳定判断，不将其当8道独立新题或统计等效证明。

## Stop and Cost Interpretation

| Engine / round | ih2_01 elapsed | ih2_02 elapsed | ih2_05 elapsed | ih2_08 elapsed / terminal |
|---|---:|---:|---:|---|
| A r1 | 2.355s | 2.826s | 4.422s | 60.000s / TimeoutError, no done |
| B r1 | 20.995s | 2.570s | 3.050s | 30.342s / length, incomplete |
| B r2 | 2.018s | 2.518s | 3.044s | 30.293s / length, incomplete |
| A r2 | 2.341s | 2.839s | 4.392s | 60.000s / TimeoutError, no done |

B两次 ih2_08 的原生收据均为 prompt_eval_count=404、eval_count=3692，合计4096，`done_reason=length`；`scene-2-B/server.log:495` 和 `scene-3-B/server.log:493` 均有 `truncated=1`，各日志`:235`说明该上下文不支持KV shifting。长度终态和墙钟超时均须保留，不能以约30s对约60s宣称有效答案改善。A超时没有最终usage，保持`None`，不推算总token。

B r1正常控制的约20.995s包含约18.453s prompt_eval；同题第二轮约2.018s。全部真实成本保留，不删首场来制造稳定收益。`first_body_ms`仅是裸生成内容到达，短题首片段多为标题，长题亦不是应用受检正文；本报告不计算应用TTFT收益。

## Findings and Boundary

- **F-EI-D-01 — High, observed-repeated:** 两臂零值比较错误仍在，B仅恢复缺测子问。原始两源齐全，不能以来源缺失或格式差异辩护。
- **F-EI-D-02 — Medium, observed-repeated:** 两臂版本题事实正确但主体语言未满足冻结要求；与标题或固定提示不同。
- **F-EI-D-03 — High, observed-repeated:** 长回答未完整正常结束。B更早length终止不构成合格答案恢复。完整发现字段和逐槽判断见 [defender.json](defender.json)。

这些均依据已有冻结义务，不新增门槛，也不要求立即改代码或再加题。结论是**这个具体旧/新运行时替换不足以解决所选失败**；不能外推所有引擎无问题、唯一归因模型权重，或已经证明纯计算内核根因。

本次没有应用检索、NLI、PII、置信度和检查后发布链的完整验证，不能切生产服务或默认开关。若未来有别的独立证据支持运行时调整，仍应单独形成有界应用验证；本结果自身不自动开启下一套大矩阵、提示修补或扩大上下文。未修改源码/协议/工具/默认或HEAD，未运行模型或测试，仅写指定ignored评审。
