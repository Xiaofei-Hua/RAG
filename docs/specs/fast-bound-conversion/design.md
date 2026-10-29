# Design

## Evidence and Research
完整 E8 36 的初审结果：E6 18/18、E8 15/18；三次 Cobalt 输出省略转换来源，尽管实际 payload 均包含新增完整指令。实际源字段 original_value=0.9/original_unit=cubic metres per second 和目标3240已存在，但要求单独抄写的 record_value_relation 只有转换后数值。这与先前 E4 “孤立 relation 符号被忽略”、E5 “完整绑定比较式成功”相似，下一假设是模型复制关系时连同来源转换一起保留，而非继续堆叠指令。

按规范重新追踪 [Wenhu Chen主页](https://wenhuchen.github.io/)→[Program of Thoughts论文](https://arxiv.org/abs/2211.12588)→[作者单样本实现](https://github.com/TIGER-AI-Lab/Program-of-Thoughts/blob/main/run_gsm8k_zs.py)。借鉴把可确定计算从自然语言中分离，并保留问题变量与执行结果的关联。此项目继续用现有纯函数，不执行模型代码、不加推理轮次；论文不直接证明转换注释有效，绑定格式是根据本地失败提出的实验假设。限制是当前保守两实体、单属性、流量单位支持范围，仍需全文实审。

## Minimal Change
E9=已审 E8 的 compact/owner/language/prompt + 对现有 record_value_relation 每一侧的格式扩充。若原已解析 source_unit != target，仅把该侧格式改为：
Entity: converted_value target (= original_value original_unit) [证据N]
例如 Cobalt blower: 3240.0 m³/h (= 0.9 cubic metres per second) [证据2] > Rowan blower: 2880 m³/h [证据1]。

比较式主项仍是统一单位的converted_value，括号只是同一条有来源原值的等价关系，不添第三来源。所有字符串和符号来自现有同次已校验记录；原值的负号规范化、Decimal精确性、source编号、records字段、大小关系、范围/歧义/多值拒绝保持。只在原已执行换算的分支做绑定；不以数字是否变化判断转换，0的单位变化也须绑定。大小写/单位解析沿原算法，不借此扩展单位识别或归属规则。可在解析时建立候选表达式并与唯一候选一同选取，或从同一record按既有单位归一函数决定格式；禁止按caseID、实体名或文件名硬编码。

不改 E8 prompt、数据定界、完整上下文、question、预算、最终检查/PII/发布时间。不修改数字计算，不追加模型调用、缓存、状态或新flag；numeric不可用仍None回旧有据生成。现有实验开关均false，回滚绑定格式或关闭numeric均可。额外输入/必要输出约一个原值单位短语，实际成本计入，不假定免费。

## Frozen Baseline and Experiments
E6 helper 冻结为 f7c038c 下的完整 numeric_comparison.py；E6 prompt 仍为已冻 e6-numeric-rule.txt，compact=false。在每场旧臂 configure 完成后恢复旧 helper，不能让旧臂偷用新绑定格式。已有 E5 回放仍保留；测试 monkeypatch 还原函数，避免跨样本残留。首调前用上一批六题实际完整 HTTP payload 回放 E6，确保旧行为含 helper 原字符串一致。
E9 为生产新 helper/E8 prompt/compact=true，其余 flags 相同；这是组合选择，不把全部速度改善归因于括号文本。

新36完整沿原6题/57语料，3轮 E6/E9、E9/E6、E6/E9，共6原16token预热。原manual逐字、三次旧E8失败及其全部耗时保留。两臂18/18全质量、18完整单生成和测量可用后，全部18 client ttft/唯一generate区间的线性P50/P95四比值 E9/E6 <=1.0 才入选。不能用成功子集或额外样本改变结果。通过才执行原42两轮168，全部84候选完整且逐项不退步，再独立新12和9F正式全API/c1/c4/三轮；原9F延迟+10%门槛保持。

## Tests and Review
本三段式+独立并行critic/defender设计审查后才能改生产。红绿复用完整numeric golden和五入口实际HTTP测试：原中英换算/反序来源、反向单位、0/负/相等，期望绑定原值正确且主比较仍统一单位；同单位表达式逐字不变，None/非有限换算/模糊资料回退不变。现有记录对象不改新字段，golden只改record_value_relation；更改的期望需列明。E2E断言绑定确实入唯一原请求，kept原文/编号和PII/最终发布不变。随后完整unit+E2E、Ruff与独立实施审查。无前端变更。

## Readiness
只处理已复现转换来源遗漏；P4 Thinking QA 与此路径独立，本次真测期间不改任何已冻结文件或HEAD。默认和第3/4步不因小样本成功而启用；沿原精确组合质量/性能、混合排队证据与后置限定段落重放要求。

## Status After Root-Cause Review
用户指出长期局部修补未推进后，本字符串绑定方案保留为已审草案，未实施、未运行36/168。主线转向有效解码单因素及由代码持有完整ComparisonPlan的交付契约；不继续依赖模型自愿复制更多文本。此方案不授任何默认/3/4资格。
