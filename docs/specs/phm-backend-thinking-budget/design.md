# Design

## Evidence

0.34 P7已完成seed1101三长度15案：工具6/6、QA1/9，其中8案4096输出耗尽且无最终答案。原始目录thinking-context-v1/backend-v034/execution-host-buffer-v2/native-p7。对应0.24同题也是7/15严格与8案耗尽；不能说后端已提升整体质量。

## Contract

仅在scripts/model_capacity/focused_eval.py已有profile表/分支加入p13：policy完全等于p7；options除num_predict=8192外完全等于p7；thinking=true。P12含另外的提示改变，不能替代此单因素实验。P13属于评测专用，部署CLI仍拒绝。现有prepare/run冻结与防篡改、LoadGate、预算/清理逻辑均复用，不更改评分和真值。

先prepare固定seed1101、lengths4096/8192/16384、五题型共15案；验证所有case字节与同后端P7原case一致并冻结manifest、代码、tokenizer、binary和权重SHA。执行前记录原P7比较路径，不允许看P13后挑选基线。保留同一顺序、每案180秒及最多6次生成；8192使总预算更紧，这也是要报告的代价，不扩大时间上限救案。现有输入门禁上限57344保持不变，已预留8192输出空间；实际题目与首请求除num_predict外不变，真实usage独立记录。初始服务、GPU空闲和端口核验后才开独立11435，使用原本地模型目录；不并行推理/下载/构建/重测试。

## Tests and Invariants

永久单元先红后绿：p13/p7只差num_predict、policy/Thinking相同；prepare冻结case与policy，篡改拒绝；部署CLI拒绝评测profile。复用进程内E2E tests/e2e/test_qwen35_focused_defender_e2e.py及加载门禁回归；最后跑既定完整单元/E2E/perf矩阵一次。无前端/生产热路径/shared_state/密钥接口变更，null不得归0。独立critic/defender在编码前评审并归档，C/H解决后执行。

## Interpretation and Rollback

比较15案固定分母的严格/工具/QA事实与引用，空答案和输出耗尽分别保留，记录真实输入/输出、整案耗时与GPU完整采样。救回定义原P7失败且P13严格成功，同时列退化；不以推理文本出现真值算成功，不自动修复答案。小样本探索不证明显著；最后候选及新45案/PHM9案门槛均不改变。

复用新后端LoadGate每轮前后身份与实际65536、f16、N/N层加载证据，保留CUDA_Host原标签和physical_gpu_fraction=null。运行结束按现有身份核验卸载并停止自有daemon，保留旧0.24及全部原始失败记录；回滚为不选择p13，无需修改生产配置。
