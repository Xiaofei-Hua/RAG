# Review Tracking

| Finding | Severity | Decision | Resolution | Verification | Status |
|---|---|---|---|---|---|
| F-01 | Medium | defended-with-alternative | 最终采用仅lo专用netns，原127端点/configure(True)不变；候选健康/worker同空间 | 旧两端健康0.24.0仅记失败；新服务版本待启动核验 | design resolved |
| F-02 | Medium | accepted | release/models两处ro bind，ollama身份、NOPRUNE；不改旧树权限 | 首次home不可遍历及宿主端口冲突均保留，未推理 | design resolved |
| Preparation amendment | Medium | defended-with-alternative | 宿主*:11434真实占用→专用netns；不回宿主，进程先于namespace回滚 | 两位独立评审补充意见已接受 | design resolved |

无Critical/High设计遗留。新版本真实162尚未执行，不能据此宣称质量合格、进入QA或默认迁移。
