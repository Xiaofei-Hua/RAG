# Supported Sampler — Independent Defender

## Decision

**同意按现有设计完成临时工具适配、冻结后执行8次诊断。新增实质 findings：0；无 Critical/High 阻断。** 未读取本次 critic；本报告依据三段式、8槽协议、B源码及既有运行日志独立判断，不预判采样效果，也不要求额外矩阵。

## Evidence and Executability

- 机制有实际区别：本地 `engine-research/llama_server_v0312.go:1358–1361、1523–1526` 将presence/frequency/repeat及窗口参数传给llama-server；既有B `scene-2-B/server.log:373–375`也记录对应sampler链及原presence=0。旧native T-only未消费罚项，最近16调用又明确使用T0/presence0，均未覆盖这次非零presence采样包。此处不是声称已证明惩罚有效改善质量。
- 已独立核[Qwen官方general配置](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)：协议对非思考使用T=.7/p=.8，对思考使用T=1/p=.95，均presence1.5、top_k20、min_p0、repeat1；与所选general分支一致。这里实际改变的是温度/top_p/presence组合，repeat_penalty仍为1；结果只能归于该组合，不能声称单独证明presence或repeat机制的因果贡献。模型卡建议不等于本地效果证明。
- 8槽逐项与旧协议核对：原4题完整messages、model、think、manual、4096和num_predict=-1均保持；仅允许的sampling options改变，先seed17四题再seed29四题。前三题无思考、末题有思考，原`/no_think`文字也未改。没有送入答案或删除证据。
- 现有probe的`native_payload`仍固定中性参数，设计已明确需要增加受限`sampling_overrides`，因此应按既定tasks完成该小改及MockTransport验证后再执行，不能直接拿当前旧runner运行新协议。8次生成/8次零生成render、原None/timeout/length规则已有明确验证范围，无需另扩产品代码或测试矩阵。

## Decision Boundary

四题是已暴露诊断，两个seed不等于8个独立问题。旧B仅作历史描述参照，不算同期配对性能对照；60s/4096下的length、timeout及缺失继续保留，不能将更短截断当速度收益。固定4096是本轮控制条件，若思考仍截断，结论仅限这个窗口；不由此宣判所有上下文下采样组合无效，也不自动要求增大窗口。

“正常控制不新增实质错误，至少一个原故障在两个seed均完整恢复”足以决定是否继续调查相应改善，**不足以授予整组合、应用或默认资格**。其他题的错误、语言混杂或随机退步必须同时报告；若没有重复恢复，则按已有停止规则收束，不进入自动参数搜索。输入/预算与主服务边界清楚，已启用CONTROL不受此实验影响。

本次只读审查并写本报告，未运行模型/测试，未修改协议、工具、产品或默认配置。无需新增门槛。
