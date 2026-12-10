# Defender Report — Comparison Plan Delivery

**Review date**: 2026-10-29  
**Review target**: requirements/design/tasks、现有 numeric/comparison、Fast 三入口、evidence 准备、coverage、profile 和输出检查；随后交叉裁决 critic 的 F-01/F-02。先独立读审，未运行模型、测试或业务 helper，未修改生产或 HEAD。

## Independent Judgment

v2 可进入红绿实现：**0 Critical，2 High 均为 defended-with-alternative（设计层），无剩余设计阻断**。尚无实现、修复 commit 和永久回归结果，不能标为 closed，也不授真实质量、默认开启或第 3/4 步资格。

方案把已确定的数值、换算性质和关系直接用于整份交付，适用题省去一次生成，能够切断此前模型反复遗漏已给定事实的控制路径。这里的收益假设是“完整覆盖的一小类任务不再需要模型复述”，不是温度诊断失败便证明新方案成功。未覆盖整问、任一相关记录未完整解析或条件不明，都回到原路径，不能只凭旧 numeric 非 None 接管。

当前范围足够小：两实体、单流量属性、精确单位、有限整问与全记录语法；不执行生成代码，不追加自由解释或 judge。与 [Program of Thoughts](https://arxiv.org/abs/2211.12588) 的联系仅在计算与语言职责分离，本方案的有限解析和确定性渲染质量仍须独立验证。

## Adjudication

| Finding | Severity | Decision | Evidence / alternative | Design revision |
|---|---|---|---|---|
| F-01 | High | defended-with-alternative | 默认 YAML 的 refusal/chat_keywords 与 builtin 确有差异，全 profile 相等会排除正常默认运行。改为 general 名称、空 section、全部 prompts 等于 builtin，约束实际绕过的生成规则；其他路由/终态/PII/免责声明保留原处理。 | `design.md:15`、`:42`、v2 |
| F-02 | High | defended-with-alternative | 现有 evidence 转换裁到 4000 字符并丢失顶层 degraded，单看 kept 文本不能证明原记录未被裁断。新辅助接收本次原 documents，仅在数量和逐项完整正文都与 kept 相等时尝试计划，事实仍只取 kept。 | `design.md:20`、`:35`、`:42`、v2 |

### F-01

1. **事实**：`data/profiles/general.yaml:23`、`:56` 与 `core/prompts/domain_profile.py:190`、`:221` 不同；`DomainProfile.general()` 使用 builtin，而实际默认加载 YAML。因此全 dataclass 相等不是正常 general 的可靠资格。
2. **触发**：启用新开关且使用仓库正常 general 时，即使问题/两条记录完全受支持，也会回原模型；零生成机制无法在该默认路径产生收益。属于热路径边界的可达性问题，采用 High。
3. **成本与影响**：只需将资格限定到被跳过的约束，无需改默认配置或让 YAML 自己与自己比较。
4. **范围**：是本阶段接管判断直接涉及的接口，须在实施前明确。
5. **替代**：v2 要求 name=general、section_template 为空、完整 prompts 等于 builtin；任何定制 prompt/结构仍回模型。终态先于新分支，PII/免责声明继续 finalize，因此不必让无关路由文案决定成功分支资格。已列真实 `load_domain_profile` 正控和定制 prompt/结构负控；待永久红绿证明，未 closed。

### F-02

1. **事实**：`core/retrieval/evidence.py:129`、`:131` 将长正文裁到 4000 字符并置顶层 degraded；`:152` 的 evidence_to_document 不传该标记；`core/fast_mode.py:167` 只返回 context/kept/publication。
2. **触发**：静态可达反例为一份合法 A 测量句，随后空白补到 4000 字符，再接条件/版本附言；B 为短完整记录。准备后 A 仅剩可匹配句与空白。typed facet 未开启或没有 facet diagnostics 时，`_coverage_terminal` 不普遍排除它。若只审 kept，就可能把裁掉条件的片段当全记录；本次未实际执行业务 helper。
3. **成本与影响**：这直接影响新零生成答案的条件完整性，按热路径边界 High；无须为此改变通用裁剪或 metadata schema。
4. **范围**：用户要求的全相关记录证明所必需，不是泛化完整性对账任务。
5. **替代**：v2 比较本请求原/kept 数量及逐项完整 page_content；缺原输入、裁断、丢块或正文替换都只关闭新分支，绝不从未保留文本补事实。该方案可能保守地降低适用率，但保持旧生成行为，且无需新 shared_state、哈希或额外调用。真实准备链裁剪反例、child/丢块测试已列入设计；待红绿和修复 commit，未 closed。

## Implementation and Validation Boundaries

现有 `_prepare_documents` 和 `_coverage_terminal` 先完成证据发布/覆盖检查，之后且在 `get_llm` 前接新辅助，接入点可行。新计划只存请求内数据，编号沿 kept 原顺序；同文多主体、第三相关记录、剩余条件或额外追问返回 None。静压相同只能支持该记录静压下的关系，不能证明全部工况相同；不同静压仍须给记录值关系及不能据此推出同压优劣的限定。明确缺测与未知缺项不能互换。

三入口应共用同一计划和 renderer，经原 `_finalize_answer` 后才发布 sanitized 正文及一致 done/JSON 内容。预算耗尽走原安全正文，不能落入 builder 的普通异常回退再调模型；取消保持原传播。适用分支不取得生成模型、不添加 judge；Fast grounding 仍为 None、judged=0。generation_time_ms 可记录本地构造/检查，模型 span 不存在时 model_latency=None，不能用 0 冒充一次极速模型调用。

设计中的永久测试与本地矩阵计划覆盖本次必要行为，尚未执行，无需另加泛化门禁。首个 6 题对照实际主要检验 Cobalt 接管及其余题不退步，不能由它声称全部中文/英文比较已覆盖；离线 CN/EN golden 与后续已曝光 42 题、独立新留出仍承担广度验证。适用率、0/1 次生成和全 18 槽客户端受检正文耗时须分账，维持完整质量优先；原 E8 失败不降低新候选标准。

## Scope and Final Design Clearance

无新增范围外 finding。通用 evidence 行为、旧 numeric、检索策略、Thinking 解码及调度均保持独立。v2 的两项替代已落设计且有明确回归安排，足以进入实现；实验前仍按原任务完成红绿、实施复核和冻结协议。新开关默认 false，原温度 24 槽及历史失败不回写。

## Frozen Diagnostic Protocol Follow-up

已只读核对 `validation/diagnostic-protocol-v1.json`：六个完整 case/manual 与 57 项 corpus 和原 E8 诊断逐对象相同；两臂除新 plan flag 外相同，顺序 E8/E10、E10/E8、E8/E10，共 36 API 与 6 原短预热。预期 E8 18 次生成、E10 15 次生成加三次 Cobalt 零生成，与 v2 一致；这是预期，实际调用/重试必须照录，不能预填 33 次实际成功。

候选 18/18 全文、无配对退步、全 18 槽线性 P50/P95≤1.10、缺测 None 以及零生成适用题收益均保留；旧 baseline 失败不降低候选标准。首调用仍待原红绿/矩阵/Ruff/独立实施复核及冻结，没有新增协议 finding。已正式复读 critic 报告，F-01/F-02 的替代裁决与上述独立分析一致，仍未 closed。

## Manual-only Adapter Review — 2026-11-06

独立冷路径评审见[报告](manual-labels-defender.md)，无新增finding，允许最小缺标签返回None修复及定向验证。原产品评审结论保持。
