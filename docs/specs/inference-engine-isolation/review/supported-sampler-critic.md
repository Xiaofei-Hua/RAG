# Supported Sampler Design Critic

## Decision

**通过；Critical / High / Medium / Low findings 均为 0。** 可按现有 8 槽完成临时工具扩展、MockTransport 验证及首调用前冻结，然后执行。无需新增参数矩阵或消融才能开始本次诊断。

只读独立审查 REQ-005/006、design/tasks 新节、supported-sampler-v1.json、B 参数传递源码及官方模型卡；未读取 defender，未运行模型或测试，未修改工具或协议。

## Evidence

- **机制确有未覆盖部分**：旧 native T-only 与刚完成的 T0/presence=0 对照，不能代表 B 上 presence=1.5 的 general 采样包已测。固定 B 源码 `llama_server_v0312.go:1358–1361,1523–1526` 将 repeat/frequency/presence 字段序列化并从 Options 传入 llama-server。这是值得测试的实际链路区别，尚不等于证明其质量收益。
- **参数与模式对应**：非思考 general 为 T=.7、top_p=.8；思考 general 为 T=1、top_p=.95；其余 k20、min_p0、presence1.5、repetition1 与当前官方 general 建议一致。repeat=1 与 frequency=0 仍为中性，本次新增的历史惩罚来自 presence。来源：[Qwen3.5-9B Best Practices](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)。
- **输入和规模明确**：逐槽比较原 protocol，8 槽 source_payload、manual、model、messages、think、stream 均保持；4096 与 num_predict=-1 保持。顺序为原四题 seed17，再同四题 seed29，仅 B，一次预载、60 秒、无补跑。采样覆盖字段与冻结 payload 一致。
- **判定没有放松事实要求**：至少一个原故障在两 seed 均完整恢复、正常控制无新增实质错误，才支持继续调查该组合；仍核事实、比较、条件、引用、语言和正常结束。其他题退步完整保留；本次不替代独立留出或真实应用资格。
- **实施范围合适**：已有临时工具仅增显式 sampling_overrides 白名单；实际 wire、8 生成/8 零生成 render、旧协议兼容及 None/终态沿既定 MockTransport 计划验证。无需产品或默认修改。

## Interpretation Boundaries

本次同时改变 temperature、top_p、presence，因此结果归于**固定 general 采样包在 B、4096 上下文及 60 秒约束下的表现**，不单因归于 presence，也不代表完整官方部署预算已复现。若失败，“收束该具体机制”应仅表示停止这套已测配置的追试，不外推所有支持惩罚的组合都无效。

B 已观察到的不支持 KV cache shifting 与 length 截断边界继续存在；按设计保留真实停止原因，截断不能算恢复或提速。旧 B 中性结果可作历史质量参照，不作正式配对时延比。两个 seed 只能给有限稳定性线索；不把它们当大样本，不据局部恢复切换默认。
