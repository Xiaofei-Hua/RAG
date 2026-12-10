# Critic review

独立复核 v1，2026-12-11。完整评审覆盖编排、降级、调用成本和离线验收。0 Critical，3 High。praise (non-blocking) 两版交叉评分可以分开识别运行时预算与离线规则的影响。下列位置基于 `ba9fde99`。

## F-01 — Abnormal consumption

- id F-01，issue (blocking, must-fix)
- severity High，§2(a) 热路径异常耗尽。
- location `core/request_budget.py:111–134,212–229`、`agent/skills/rewrite/skill.py:114–156`、`core/model_steps.py:11–35`。
- symptom 模型只返回思考标签时，账本和图均加一。若 grade 重试消耗三次、两次改写成功，仅看改写数会掩盖异常。
- impact 异常被报告为正常结束。
- root_cause 成功发起、有效输出、逻辑轮次的含义不同。
- recommendation 仅绑定预算、正额度和两种操作正常完成，最近改写均有文本时采用新终点。
- verification 零额度、两次改写、首轮或末轮空白、两种重试、未绑定与真实拒绝。
- status accepted，见 tracking。

## F-02 — Evidence location

- id F-02，issue (blocking, must-fix)
- severity High，§2(a) 误报通过。
- location `scripts/run_acceptance.py:72–97`、`docs/specs/rag-readiness-foundations/validation/formal-corpus-v1.json:136–143,208–215`。
- symptom 泛化接受 refused 或任一处否定词，可让无来源通用拒绝和其他段落的正确引用掩盖目标错引。
- impact 检索失效、实体错配也能得分。
- root_cause 传输、拒答、属性及引文缺少关联。
- recommendation 在请求可评后检查正文和同段引用，区分需要定位原件的题与普通无证据终态。
- verification 明确要求引用时无来源、错引、错属性、真实无证据和编号引用。
- status accepted，见 tracking。

## F-03 — Quoted claims

- id F-03，issue (blocking, must-fix)
- severity High，§2(a) 引语真实性。
- location 正式语料 `formal-corpus-v1.json:9,208–215,481–491`。
- symptom 用正确文件名引用一段原件中不存在的“未说明”原话。
- impact 隐式缺项被误作明示证据。
- root_cause 只查文件身份与结论，未检查标为直接引用的陈述。
- recommendation 规范化后在自身引用的证据片段内核对直接引语，保留无引号意译。
- verification 准确原话、伪引、他处相同原句及未列字段的有限结论。
- status accepted，见 tracking。

## FMEA

| ID | S | O | D | RPN |
|---|---:|---:|---:|---:|
| F-01 | 3 | 3 | 3 | 27 |
| F-02 | 3 | 4 | 4 | 48 |
| F-03 | 3 | 3 | 4 | 36 |

grade 仍为只读条件边，无新增跨请求状态或权限。原输出检查和发布保留。无新 judge、网络访问或用户数据留存。
