# Critic review

2026-12-10，独立评审 v1 和具名全篇修订。检索、生成、降级及提示注入完整评审。3 条 High、0 条 Critical。以下为评审记录，位置指基线 `d7bfdb06`。

**praise (non-blocking)** 原问核对独立于早停，保留首次补检和一次完整生成，便于分开衡量收益。

## F-01 — Unobserved evidence

- id F-01，issue (blocking, must-fix)
- severity High，critic §2 High(a) 可答题误拒。
- location `agent/skills/retrieve/progress.py:66–94,119–128`、`agent/skills/grade/skill.py:103–118,155–168`、`documents/document_registry.py:255–275`。
- symptom 前两轮仅有相同租用原件，分数 0.833 → 0.911，两次核验否定。第三轮才命中同一文件另一块的续租上限 2 周。
- impact 过早结束将错过可答证据。
- root_cause 重复命中无法证明已覆盖全文，精确文件名也无法排除同主名不同扩展。分页列表遗漏后续记录。
- recommendation 原问完整标题匹配、已索引主名唯一且覆盖全部发布块才允许停止。异步查表，失败继续补检。
- verification 同一前缀分别模拟整份单块、未取全、同名扩展、注册表异常、核验未知。
- status 已纳入 v2，见 tracking。

## F-02 — Unsupported conditions

- id F-02，issue (blocking, must-fix)
- severity High，critic §2 High(a) 生成与发布。
- location `core/local_rag_generation.py:17–69,98–116,293–310,324–345`。
- symptom 结论未知，依据引用真实首句，条件仍生成归还手续会限制续租，所有来源均为 1。
- impact 虚构限制会随正文发布。
- root_cause 结构有效无法证明语义。缺失结束原因仍可能被接收。
- recommendation 保留完整 schema，限定首句、空条件、明确结论和来源，严格要求正常结束。非法结果走不可用终态。
- verification 原件和同义、错误依据、额外条件、错误来源、截断、无结束原因，覆盖同步与异步、SSE 和保存。
- status 已纳入 v2，见 tracking。

## F-03 — Rewrite trace

- id F-03，issue (blocking, must-fix)
- severity High，critic §2 High(a) 图状态与降级。
- location `agent/skills/retrieve/progress.py:105–113`、`agent/skills/retrieve/skill.py:748–775`、`agent/skills/rewrite/skill.py:111–155`、`agent/skills/generate/skill.py:120–135,430–454`。
- symptom 关闭早停或触顶没有标记。改写追加人类消息，真实工具回复可能无名称，最后一轮看不见此前的混合工具。
- impact 漏掉目标或混淆历史和原问。
- root_cause 可比进度、完整工具轨迹和消息身份生命周期不同。
- recommendation 生成独立核对每轮问题、调用及对应成功工具回复，保留实际改写计数。grade 只读。
- verification 两次改写、预算拒绝、关早停、前轮混用工具、无名回复、真实历史与请求边界。
- status 已纳入 v2，见 tracking。

## FMEA and STRIDE

| ID | S | O | D | RPN |
|---|---:|---:|---:|---:|
| F-01 | 3 | 3 | 4 | 36 |
| F-02 | 3 | 4 | 3 | 36 |
| F-03 | 3 | 3 | 4 | 36 |

冒用与篡改由原问、已发布块和工具配对约束。审计使用既有指标，信息披露沿用脱敏、证据定界和输出检查。拒绝服务风险由候选轮异步查表和原预算限制。无新增权限，禁止原样下发内部判词。
