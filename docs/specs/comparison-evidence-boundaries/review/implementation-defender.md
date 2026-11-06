# Implementation Defender — Comparison Evidence Boundaries

**Date**: 2026-11-06  
**Scope**: 五个生产文件 diff、相关单元/E2E/golden、已落盘验证日志与 U2 两模式开发协议。未运行模型、测试或编译，未改源码。

## Decision and Adjudication

接受 critic 的 F-CEB-01，已独立确认最小修复与红绿证据；当前未修复实质阻断为0。最终全量矩阵与修复 commit 仍待执行方补齐，不提前标 closed。其他已审修改符合原设计；不要求通用语言理解或追加无关门禁。

| Finding | Severity | Decision | Evidence / action |
|---|---|---|---|
| F-CEB-01 | High | accepted / verified-by-test，待 commit 闭环 | 初版字符级切分把“饱和温度”拆为“饱”与“温度”，同 owner 的饱和压力与普通温度可跨字段误拼。现 `comparison.py:84` 只拆带词边界的英文 and，中文单属性保留同句完整匹配；直接回归已由1 failed转为81项定向通过 |

初版事实和触发均可从新增分支直接确定，独立审查与 critic 一致；影响是把未提供的单属性判为已覆盖，违反既有同句属性语义。采用仅英文 and 的最小收窄并固化该反例，保留当前真实英文双属性需求，不通过放宽 witness、numeric 或完整计划门槛规避。

另有已采纳并核实落地的范围收窄：新增 static pressure setting / supply voltage 续接现受 include_absence 门控，仅 witness 传 true；numeric/condition guidance 保持默认 false。此项是精确范围控制，不记无实据 Critical。recorded 否定词放宽与 continuation_terms 也仅由 witness 传入；rated/nominal 未删除。

## Other Implementation Checks

精确 anchor+风量记录整串跳过只让标量可达，其他无法解析属性句仍 None；完整 `_record`、唯一记录、原始值/单位、压力/交叉缺测和实际 kept 编号检查未变。MULTI_CONSTRAINT 新入口仍受 typed 明确两对象解析控制，优先路由与预算未增。Spanish 显式映射及 DomainProfile 单源提示保留原问题、引用/条件、冲突指令 None；不新增调用轮次、API/shared_state/持久化或默认开关。恢复错误 weak 可由0次变1次正常生成，须按实际成本记录。

E2E 扩展通过真实 RetrievalWorkflow 与实际 ChatOpenAI adapter 的 mock HTTP 覆盖多属性/负证据的一次生成；标题计划覆盖既有入口零生成及检查后发布。它们验证代码契约，不能代替真实模型语言与答案质量。

## Validation and Development Entry

已读取 red.log：6 failed/8 passed；green.log：203 passed。首轮 matrix.log 以18 failed/750 passed/2 skipped 后 KeyboardInterrupt 结束，不能写为全量通过。其中7项为子进程 PATH 缺 uv，11项为共享生成消息与 `tests/fixtures/deep_shared_generation.json` 不一致。随后 review-red.log 真实复现新属性回退1 failed，review-green.log 已81 passed；全量v2仍待完成。

两条 Deep golden 的每个 user message 均仅追加同一目标语言/原值换算规则；静态移除这一新增文字后与旧 message 完全一致，其他字段未变。它与共享 DomainProfile 提示同步，未借更新 golden 删除原问题、证据或其他断言。

development-fast/thinking-v1 均是同一 U2 完整组合，各12应用请求/1场c1/1次原预热；案例、manual、25份语料与原已暴露 U1 完全相同。mode/sequence/FLAGS 可由现有 runner 执行，U2 不命中旧提示覆盖，预算不缩，Fast全12审后再启动 Thinking，同一源码跨模式固定。没有新盲测/默认资格或数值通过门槛；失败/缺测保留。复制的 both arms、existing6 warmups、首次揭题等文案已核实清理，明确仅原 query 发送模型、先提交精确源码/双模式协议再调用。

本报告已确认修订及定向验证，F-CEB-01 的修复 commit 与最终矩阵留待闭环记录。尚未编写新留出题。
