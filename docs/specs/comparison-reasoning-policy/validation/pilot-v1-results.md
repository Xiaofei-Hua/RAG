# Pilot v1 Results

## Decision

拒绝该Fast选择性思考路线。12槽全部完成、12物理生成HTTP、0额外预热；E3T六槽中两个没有受检正文，已违反预先冻结的质量条件。不能用隐藏思考中出现的数值关系补正文，也不能把剩余成功槽单独取中位并判成本通过。

E3六次均有正文，首受检正文范围3722–8789ms；E3T四个有正文槽为25621–54193ms，另外两个first_checked_body_ms仍None，真实已等待的elapsed保留。逐题每臂完整三个受检正文条件不满足，因此预定2倍中位成本裁决均为indeterminate；未偷偷降低分母。候选质量拒绝与成本不可判是不同结论。

原英语E3仍漏记录值关系。E3T首轮英语约180秒HTTP200，原流含69156字符reasoning而无content，finish_reason=stop；两模式实际差异记录在完整流与reasoning字段，不以臂名或/no_think字符串推定。其余完整内容也保留，但两次无正文足以按原准则拒绝，无需用成功子集宣称整轮质量改善。

## Evidence and Next Action

代码HEAD339f9fe，实际E3载荷由此前r1-E3冻结，临时mock14项验证两臂仅reasoning_effort差异、0warmup及缺失成本不可判；完整请求/流响应/到达时序、每槽结果、metrics与执行manifest在pilot-v1-raw.tar.gz。首个E3中文槽较慢也原样保留，不事后改称warmup。

继续grounded-numeric-comparison设计：不增调用，为明确有归属的标量提供可追溯数值关系，原模型仍解释工况并完成检查。默认全关闭；不更改原60/60、全新12题、504正式及第3/4步门槛。
