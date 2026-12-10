# Defender review

2026-12-11，独立核对源码、原例和反例。三项均属本轮范围，采用 [v2](../design.md#review-decisions)。

| ID | Severity | Decision | Evidence and mitigation |
|---|---|---|---|
| F-01 | High | accepted | `agent/skills/rewrite/skill.py:114–156` 失败回用也加轮数。最近改写文本和请求内账本可局部判断。无须增加新状态或缩短第二次补检。 |
| F-02 | High | accepted | `api/routers/chat.py:143–158,676–681` 保留来源顺序并展开完成状态。引用可为文件名或编号。仅靠 refused 不足，Wren 缺项正文也无需重复原件标题。 |
| F-03 | High | accepted | `formal-corpus-v1.json:9,38,208–215,481–491` 中明示与隐式缺项不同，直接引语可核对原文。限定为所引原件的局部对照，不调用额外模型。 |

现有 `max_rewrites=2` 或 mock 掉整个核验的测试无法复现第三次拒绝，需按默认图上限和真实预算测 JSON/SSE。零额度保留原拒绝。无题干通用安全拒答继续满足 `tests/unit/test_acceptance_contracts.py:227–242`。词法验收无法覆盖任意释义，不具备判定依据时不自动通过。
