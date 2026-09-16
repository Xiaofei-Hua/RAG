# Defender Report — Final Native Holdout Results

**Review date**: 2026-09-16

**Scope**: `final-holdout-v1/native-execution-v2`、冻结题目/登记、首次零请求启动失败与已有critic结果报告。独立只读解析原始JSON/NDJSON、校验SHA并重放纯评分函数；没有运行测试、模型或服务，没有修改原始结果。

## Decision

新增 **Critical 0 / High 0**。本次结果证据可接受，但候选**未通过原生留出验收**：严格30/45低于冻结41/45门槛；工具18/18单项通过不能替代联合门槛。45案均有已知成绩与安全终态，没有null或未执行案被填成0分。

## Independent Evidence

- 45份case的冻结SHA、唯一ID、manifest顺序及completion逐项一致；15个基础场景各有三种长度，同组expected、tool_plan和base_scenario SHA不变。核对QA原文中的阈值/峰值、有效期/版本和缺证据来源与真值；工具初始请求未泄露未来来源编号。全部请求均无oracle canary。
- 从81条原始流重建content、thinking、tool_calls，末条done、usage和response一致；重算45份answer_grade、最终score及36个工具事件，均与原件相符。初始实际messages等于冻结policy加case内容，后续messages完整保留前轮assistant及合法工具DTO。所有实际options等于冻结P12加本case seed，Thinking开启。
- 81次生成均保留完整流集合、输入预算与已知usage；162份生成前后load记录全部对应本轮同一daemon/runner。3764个正式GPU样本无缺测，已有预算/资源拒绝条件均未触发；这不等于证明所有可能的截断均可检测。
- 当前执行登记14项引用哈希全部匹配，45份题目单独核验通过。selection SHA为 `e7fe2d247e62018e5a79502aedadc39a4abf95fbe593aeae404db6ae730a2325`，corpus manifest为 `d54f730c1e60eb241091510225a582694cdb7ede6be0587f7e219285a18bf8d6`，completion为 `62fe3c19e20760f34faa0e1bfb7dfcd677c55a9d9a47f35a9d48c27b533cefa0`。

## Scores and Failure Classes

| Target length | Strict | Tools | QA | Output limit | Actual input tokens |
|---|---:|---:|---:|---:|---:|
| 4K | 10/15 | 6/6 | 4/9 | 4 | 2273–3712 |
| 8K | 10/15 | 6/6 | 4/9 | 4 | 6369–7854 |
| 16K | 10/15 | 6/6 | 4/9 | 5 | 14562–15987 |
| Total | 30/45 | 18/18 | 12/27 | 13 | 2273–15987 |

题型严格成绩为multi_hop 8/9、version_conflict 2/9、missing_evidence 2/9、两个工具题型各9/9。13个output_limit全部由原流确认 `done_reason=length`、8192个输出token、非空thinking与空content；不能称为可见JSON截断、服务不可用或已证明事实遗忘。它们保留模型0分。

其余两次失败有明确stop终态：`missing_evidence-s4101-t4096`输出sufficient、48天及错误来源，事实和来源均错；`missing_evidence-s4303-t8192`的证据不足/null事实正确，但source字符串拼接两个DOC编号，违反唯一来源契约。后者JSON语法和schema均正确，不能写成JSON语法错误。全体JSON语法32/45、schema 31/45、非来源事实字段诊断31/45与严格30/45分开，诊断不更改成绩。

## Resources and Lifecycle

正式输出共181070 token，包含Thinking；45案elapsed合计2016.31秒，最长98.93秒，均在180秒以内。该合计不包含启动、预热或清理。正式采样峰值12322MiB，最小余量3981MiB；这是隔离模型场景的整卡观测，不是共享RAG显存验收。

历史owner为boot `fe1fb1bb-4a9e-4ccf-812a-71792a854a6d`、daemon PID 142716/start 1862125、runner PID 142810/start 1862226，argv含既定权重。逐生成与卸载前身份一致；卸载响应为done/unload，随后ps空，daemon exit0且端口关闭。支持本次自有资源安全收尾，不作为后续运行的当前身份凭据。

首轮 `native-execution` 的completed为空、45案全not_executed、无warmup或case请求文件。独立读回PID 141358的原owner与停止前进程身份一致、children及models均为空；停止后PID消失、端口关闭。此启动失败独立保留，不与第二轮择优合并，不计入质量分母，也不声称发生了模型卸载。

## Adjudication and Limits

独立核验后读回critic报告，未发现新增需裁决finding。既有F-05生命周期替代在本次正常终态路径具备流完整性、身份和收尾证据；F-06完整分母门禁有精确45案与冻结题目支持。两者此前问题真实且可触发，最小防护属于本轮范围，接受已有替代及本次证据；本次成功执行不冒充未知终态分支的实机故障注入，也不代填commit/tracking。

三个档位同分不能推出无长度效应：例如seed4303的multi_hop逐档为1/0/1，seed4101的missing_evidence为0/1/0。这里只覆盖15个基础场景、单次生成与既定顺序，未建立显著性或等效结论。65536是配置窗口，最大实际输入15987，不能外推为填满64K能力。请求presence_penalty仍保留旧0.24采样器未接入的已知边界。

18个工具案通过证明本套模拟PHM DTO上的工具选择与跨轮依赖执行，未调用真实RAG、Java、数据库或算法服务。真实PHM九案及共享资源验收仍独立，不能由本次原生成绩替代。
