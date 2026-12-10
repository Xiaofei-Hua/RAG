# Review Tracking

| Finding | Severity | Decision | Resolution | Verification | Status |
|---|---|---|---|---|---|
| F-01 | Medium | defended-with-alternative | 最终采用仅lo专用netns，原127端点/configure(True)不变；候选健康/worker同空间 | 旧两端健康0.24.0仅记失败；新服务版本待启动核验 | design resolved |
| F-02 | Medium | accepted | release/models两处ro bind，ollama身份、NOPRUNE；不改旧树权限 | 首次home不可遍历及宿主端口冲突均保留，未推理 | design resolved |
| Preparation amendment | Medium | defended-with-alternative | 宿主*:11434真实占用→专用netns；不回宿主，进程先于namespace回滚 | 两位独立评审补充意见已接受 | design resolved |

无Critical/High设计遗留。新版本真实162尚未执行，不能据此宣称质量合格、进入QA或默认迁移。

## Runtime Results and Backport

0.31.2的162槽完整执行及双独立全文审阅已完成，P1虽81/81格式正确，事实仅69/78并有逐槽退步，不获QA资格。原结果完整保留。

F-03（Medium）已澄清：回移重编同源原生runner，不是保留原发行binary。critic-backport/defender-backport独立设计与实施评审已归档；上游两Qwen格式红→单行路由回移后绿，构建成功且隔离健康版本正确。实际GPU层加载与真实质量待首正式槽/162验证，不提前closed质量项。只获既定实验资格，默认关闭。
