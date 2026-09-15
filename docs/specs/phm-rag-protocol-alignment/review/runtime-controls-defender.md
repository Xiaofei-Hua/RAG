# Defender Report — Post-fix RAG Runtime Controls

**Review date**: 2026-09-15
**Scope**: 仅只读 `runtime-controls.md` 与 `rag-protocol-controls-v1/registration.json`，未审计其他历史文件、未运行测试/模型/服务。

## Decision

18案探索、评分期限与晚到终态观察方案可实施。初审指出的模型加载所有权缺口已补入设计及登记，当前剩余 **Critical/High设计阻断为0，可进入控制器实现与登记后的执行**。此为设计准入，不是运行结果或最终PHM验收通过。

## Independent Assessment

- 登记具有6个唯一条件、3个唯一case，乘积与 `case_count=18` 一致。T0下可比较none/high及4096/8192；high下可比较T0/T1。缺none/T1，不支持完整交互结论。固定顺序、已暴露问题、重复输入及运行差异限制因果解释，文档已明示；不与旧缺陷代码结果混作单因素实验。
- 每案180秒覆盖完整HTTP/SSE、内部调用与重试。超时原评分不变，随后最多900秒只用于原handler终态核查；必须有对应trace的应用终态及全部provider终态，取消/不完整/未知均停后续，晚到日志200不能补出未捕获body。该规则足以避免在未知后台仍生成时派发下一案。
- 条件独立进程、实际prompt签名与显式ollama配置、共享模型/检索就绪、前后身份与逐请求参数均有验证要求。工厂预算与Generate6144、judge覆写明确区分；实际请求的预算键、生成量、reasoning必须分别核验，短输出不证明预算无效。HTTP200不等于事实成功，来源编号和文件名分别保留。
- 停止后仍保留18案完整分母，未执行不填0；最终仍需独立原生45案与PHM九案留出。本报告未读取其历史门槛或确认将来候选通过。

## Ownership Adjudication

初版“随后只卸载本次同一模型”不足以证明加载归属；对应并行critic提出的runtime **F-01 High**。修订明确每条件在任何预热前取得严格 `models=[]` 原响应，再由本控制器加载；同alias非空或结构未知也停止，不接管、不先卸载。结束同时核对本轮load ownership与当前身份。登记的 `load_ownership` 逐项包含这些要求，并要求每条件重查，不能只复用一次preflight。本审查仅读设计与登记，未自行验证实际服务状态。

五步裁决：①相同alias/digest是模型身份，不是加载归属；②初始已驻留同模型时，仅匹配身份会允许误卸载；③空驻留门禁成本小于干扰外部使用者的影响；④属于本实验已声明的资源所有权范围；⑤采用“初始空→自有加载→当前身份一致→清理”的等价最小补充，无需改生产代码。接受该修订，设计阶段 `defended-with-alternative`，实现和运行证据仍待验证；不是声称发生过新的实机误卸载。

## Registration and Closure

初版设计SHA256为 `e969abd929ec2b8f4258f6a6d7908aacc2834bc42a8504aa352e042f65e3f727`，登记SHA256为 `7c952fda91f4dd4138fee397a0938bf330c3be5c62d4ad42be4c603c8779c8f2`。修订后独立重算设计SHA256为 `ce99fcef8afd59e12930abfe87dd9f74a8ac613acaad816c83f366e4d36d7de0`，与新登记一致；新登记SHA256为 `d3013870382fe5d82d20173092ee2a7a2601ce758e19055f9584e8a5599fbdc9`，其 `initial_registration_sha256` 保留原登记身份。条件、题目、期限和18案分母保持不变。

临时控制器、实际加载归属、18案实发与清理证据尚未验证；不提前标closed。本轮只写此报告。
