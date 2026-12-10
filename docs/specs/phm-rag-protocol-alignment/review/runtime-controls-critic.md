# Critic Report — Post-fix RAG Runtime Controls

**Review object**: `runtime-controls.md`及 `rag-protocol-controls-v1/registration.json`，包括本轮设计修订。
**Review mode**: 有界执行设计审查；仅阅读这两份文件。
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 1（F-01已由设计修订采纳）；剩余阻断Critical/High: 0。
- **可按修订后的冻结协议实现控制器并执行。** 该结论不是模型结果准入，也不证明尚未编写的控制器已正确执行180/900秒及归属门禁。
- 当前文档SHA256为 `ce99fcef8afd59e12930abfe87dd9f74a8ac613acaad816c83f366e4d36d7de0`，与登记引用一致；登记自身SHA256为 `d3013870382fe5d82d20173092ee2a7a2601ce758e19055f9584e8a5599fbdc9`。没有延伸审计登记引用的历史文件或真实preflight状态。

## Findings

### F-01 — Same-alias residency must not be adopted as this run's load

`issue (blocking, must-fix)`；初版缺口，当前设计已修订，不再阻止准入。

- **id**: F-01。
- **severity**: High；按critic §2，常见路径可行但资源归属边界未闭合。此处风险是运行控制器卸载不属于本次取得的模型加载，不是已发生的实机误卸载。
- **location**: 初版 `runtime-controls.md:24` 的预热后单模型/digest检查及第30行末尾卸载；登记初版缺少load_ownership前置合同。涉及运行身份和不得干扰原服务的边界。
- **symptom**: 初始系统daemon已经驻留同alias、同digest和65536模型时，初版“预热后匹配”仍可通过，末尾控制器也会按“同一模型”卸载；匹配模型身份本身没有证明本控制器取得了加载归属。
- **impact**: 接管已有加载并误卸载，且无法把本组预热/资源状态与其他使用者区分。
- **root_cause**: 只有加载后的身份检查，没有加载前严格空态和本控制器主动加载的前置证明。
- **recommendation**: 每条件任何预热/加载前保存并严格核验 `/api/ps` 的models为空列表；非空（包括同alias）或结构未知均停止，不先卸载、不adopt。只有本控制器随后发起该组加载、并在清理前仍匹配当前身份时才允许卸载。
- **verification**: 控制器实现需对“同alias已驻留”和“缺models/null/未知shape”断言停止且无load/unload调用；空态正控需保存初始原响应、实际加载后身份和末尾核验。当前只核对了设计及登记已明确这些门禁，未运行反例或真实加载。
- **status**: accepted-by-defender（修订已独立读回；defender接受设计替代，准入通过。控制器实现/执行证据及tracking尚未闭环，不标closed）。

## Revision Disposition

当前文档新增每条件加载前严格空态、不接管/不预先卸载，以及清理前双重归属条件。登记新增 `required_preload_models=[]`、非空/未知时 `stop_without_load_or_unload`、本控制器发起加载、末尾身份检查及每条件重查；还引用初版登记SHA和preflight SHA。首次preflight为空不能替代后续每条件的实时重查，该点已写入。

因此F-01设计缺口已覆盖。当前登记的六条件顺序、三份请求/expected、18案分母、代码提交、模型/digest/窗口、180秒及900秒参数均未因本修订改变。

## Comparison and Stop Boundaries

- 六条件×三案共18案明确；T0下可比较none/high和4096/8192，high下可比较T0/T1。缺少none/T1，因此不能推断完整三因素交互。固定顺序、同问题在fast/thinking重复及检索/缓存差异只支持探索解释，不是18个独立问题或统计显著性证据。
- 所有条件使用修复后同实现和同Grade提示；与旧代码结果比较同时包含协议/prompt差异，文档没有误称为纯参数单因素。原题expected应留在评分侧，实际发送仅使用登记request对象；本18案不替代新的原生45/PHM9留出。
- 工厂预算、同步Generate的独立6144和judge覆盖已区分；逐provider核对实际字段、预算与reasoning，不能按组名断言每次调用相同。短回答不证明8192上限无效；超过4096的证据也须对应实际8192请求，不能从其他内部调用借计数。
- 外层180秒覆盖完整HTTP/SSE及内部重试。超时立即停止后续派发，随后900秒只观察原请求终态；即使晚到200，原180秒超时/未知body和事实仍不改判。继续条件是对应trace的handler终态与全部provider终态同时成立，不能沿用截止时尚未完整的ID快照而漏掉晚发请求。
- provider取消/不完整/超时、身份漂移、资源证据缺失或900秒耗尽均停止，不根据health、GPU空闲、等待时长或模型驻留推定后台结束。18分母保留，未执行不记0；同一系统daemon的使用仍需遵守登记的无并发运行条件。
- 清理先验证自有进程组、退出与端口，再在F-01加载归属成立时卸载并观察空态。900秒不能被解释为额外质量预算，也不是到期强制清理未知请求的授权。

`praise (non-blocking)`：设计明确分开评分截止、后台终态观察和候选验收；把旧失败、未知usage和真实共享资源证明保留，没有用延长观察窗口美化成功率。

本轮仅阅读指定两文件并核对文档/登记SHA；未运行测试、模型或服务，未检查其他历史数据，只写本评审。
