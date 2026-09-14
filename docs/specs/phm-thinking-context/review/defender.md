# Defender Report — phm-thinking-context

**Review date**: 2026-09-14  
**Scope**: requirements/design/tasks、现有 focused_eval/focused_cases、验收函数及相关永久测试。先独立读设计和源码，再对正式 critic findings 裁决。本轮仅静态审查并写本文件；未运行测试、模型、服务或安装依赖。

## Design Admission

当前修订没有剩余 Critical/High 设计阻断，Phase A 可进入 P7 的最小红→绿实现。此结论是设计准入，不代表实现或实验通过；测试、冻结语料、90 案完整记录、最终验收与 commit/tracking 仍待完成。主 Agent 已报告 P7 新增测试为 2 failed / 23 passed，本审查未独立执行或核验该日志，不以其代替代码事实判断。

## Independent Verification

| Boundary | Evidence and decision |
|---|---|
| 单因素配置 | `scripts/model_capacity/focused_eval.py:41–78` 将 policy、采样与 Thinking 分别选择。P7 必须同时进入 P5 原提示与 T=.7/top_p=.8 的分支，再令 think=true；直接复制 P6 会同时改变采样。设计已准确限定 P5/P7，其余请求字段和旧 golden 不变，改动范围合理。 |
| 真值与配对 | `focused_cases.py:64` 按 seed/kind 生成业务真值，`:139` 将 records/question/expected/tool_plan 组成基础场景，`:190` 留存其 SHA；profile 不参与造题。同案两组应验证完整 case 文件 SHA，跨长度另验证基础场景 SHA。`focused_eval.py:192–193` 仅把有效 policy 与 content 放入初始 messages；不得把 expected/tool_plan/oracle_canary 附给模型。 |
| 随机性 | `focused_eval.py:217` 每次实际请求显式发送 case.seed。相同请求 seed 不构成 GPU 位级确定证据。设计已同时披露固定 P5→P7 次序和非确定性，结果可作配对观察，不能把一次翻转当成机制证明。 |
| 输入和输出长度 | `focused_cases.py:147–187` 的 content 留有开销，输入目标不同于完整 provider 输入；`focused_eval.py:118–125` 重新计算含 messages/tools 的预算。设计将 4K/8K/16K 称目标、64K 称总窗口，4096/8192 称每次生成含 Thinking 的上限，与现有 `:205–234` 六次生成共用180秒机制一致。实际 usage 与 unknown 必须另列。 |
| 原生任务范围 | `focused_cases.py:138` 已给出设备→时序→手册的业务阶段。该题检验工具选择、参数与依赖执行，不能扩大成无约束自主规划。原生 DTO 仿真与实际 PHM 服务证据须分别归档。 |
| PHM 可迁移范围 | 设计使用可部署的 P0/P2 做同采样开关比较，并明确 P8–P12 提示收益不自动属于 P0/P2。真实 RAG 驻留、工具原始 HTTP、当前进程身份和完整链证明均需新取得；选定链成功不代表其他算法或业务流程全部验证。 |
| 后续验收适配 | `scripts/phm_system_eval/acceptance.py:36–58` 当前固定十二案、三十六事实。新九案/二十七事实阶段必须显式采用冻结新分母及8报告、9链、25事实门槛，同时保留旧默认与回归；不能直接复用旧函数或只报成功子集。本项属于该阶段实现验收，不阻塞初始仅增加 P7。 |

## Conditions for Later Phases

P8/P9 应以已冻结 g2/g3 的明确引用指导替换旧 P5 的引用增量，不能叠加相互歧义的两段提示；有效原文、SHA 和实际 request 均须核对。阶段提示只能要求取得真实回包，不能泄露正确工具、参数或答案。部署生成器继续拒绝这些诊断 profile。背景变体的等长算法、证据位置误差与配对生成仍需按设计单独冻结补审，当前准入不覆盖未定义的变换。

报告应优先给配对成功/失败转移及 seed、题型、长度分层。三 seed 共享模板，若提供配对精确检验，须说明可交换单位及多重比较处理；45 行不能自然视作45次独立随机抽样。完整计划分母不意味着忽略资源安全停止：中断及未派发案保留，资源/协议不可用为 null，不能记成质量0或删除。

## Critic Adjudication

独立轮落盘后读取 `review/critic.md`，按正式编号裁决。两项均在设计层接受；状态仍需等待实现、相应回归及 commit/tracking，不标 closed。

| Finding | Severity | Decision | Evidence and revision |
|---|---|---|---|
| F-01 | Medium | accepted | 冻结45案不足以定义通过；`strict_acceptance` 本身不检查工具子集。`design.md:18` 已明确至少41/45严格通过且工具18/18。后续实现应联合检查完整 ID、可观测性及工具案例严格分数，不能用仅协议正确替代整案通过。 |
| F-02 | Low | accepted | `focused_eval.py:217` 明确发送 seed；`design.md:7`、`:30` 已修正为相同请求 seed 但未证明 GPU 位级确定。保持原请求，不引入额外采样改动。 |

### F-01 Decision Tree

1. **Fact**: 真。`acceptance.py:6–32` 可验证完整集合和总分门槛，但不认识工具类型；仅使用它无法落实工具18/18。
2. **Trigger**: 45案完整且安全，总分41，同时某一工具案失败，单一总分函数仍可通过。当前设计补入的联合条件能够排除该情形，实施时仍须固化负控。
3. **Cost**: 小。显式冻结阈值、工具 ID 子集及联合统计即可，不需要更换 grader 或重构评测平台；避免事后改变通过定义值得接受。
4. **Scope**: 属于本轮选择与留出契约。PHM 九案的适配也应独立保留旧十二案默认，避免历史语义改变。
5. **Alternative**: 单报总率或工具过程诊断不等价；接受当前设计的联合门槛。至少覆盖“41总通过但一个工具失败”、null、缺案、重复、unsafe，以及新9案/27事实正负控和旧12案回归。

### F-02 Decision Tree

1. **Fact**: 真。实际 payload 有 `options.seed=case.seed`，不能写成没有请求生成 seed。
2. **Trigger**: 直接读取冻结 request 即会看到已发送 seed，与初稿表述冲突；本轮无需运行模型即可核验配置事实。
3. **Cost**: 仅修正文档，并在 P5/P7 请求配对中校验 seed 一致，成本低。
4. **Scope**: 属于本轮可复现性和采样解释，不涉及另一个模型问题。
5. **Alternative**: 删除非确定性说明也不等价；接受“已请求相同 seed，但未证明位级确定”的现有修订，不承诺输出逐字一致或单因素总体因果结论。

## Final Admission and Limits

正式裁决与独立结论一致：剩余 C/H 设计阻断为0，允许 P7 最小实现；没有需要转单的范围外缺陷。Phase A 是15个基础场景×3长度×2开关的90次观察；Phase B 的15案只与 Phase A 相同 seed=1101 的15案配对，不能拿条件15案率与基线45案率直接比较。未知/未执行保留完整计划分母，模型未达阈值本身是有效结果。后续背景变体补审、PHM 实态证据与新分母验收条件仍有效，本报告不提前认可其尚未发生的结果。
