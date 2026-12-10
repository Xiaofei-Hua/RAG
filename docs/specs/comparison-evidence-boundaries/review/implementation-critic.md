# Implementation Critic — Comparison Evidence Boundaries

## Decision

独立静态复核当前五个生产文件、新增单元/既有E2E扩展、prompt golden 及两模式开发协议。历史发现 High 1，其余 0；F-CEB-01 已按最小范围修正并有直接红绿证据，当前未修复的实质阻断为 0。fix commit 与最终矩阵待执行方补齐，不提前标记流程 closed。其余已审实现与获审范围一致；本报告未运行测试或模型。

## Finding

### F-CEB-01 — 字符级“和”切分破坏单属性语义
- **id**: F-CEB-01
- **severity**: High；critic §2 的热路径属性/来源支持边界被放宽，导致未提供的属性被判有支持。
- **location**: `core/retrieval/comparison.py:84`（新增 attribute split 与 continuation_terms）；既有“不同字段不能拼成一个属性”的 witness 不变量。
- **symptom**: 属性“饱和温度”会被拆为“饱”与“温度”。对 `甲设备规格。饱和压力为9 MPa。温度为30摄氏度。`，两组词分别可在同一owner的不同字段命中，新 `all(any(...))` 会把原文未给的饱和温度判支持。旧单属性要求属性词在同一归属句内齐全，不接受这种拼接。初审来自静态路径推演；执行方随后用直接回归实证为 True（见 review-red.log），critic 未自行执行回放。
- **impact**: 对单属性查询可能把未知变成“覆盖”，属于新增语义放宽；这与已有满载功率/轻载效率不得拼成满载效率是同一边界，不是要求泛化语言理解。
- **root_cause**: `re.split(...|和|与|、)` 将汉字当无条件连词，没有区分属性词内部字符。
- **recommendation**: 仅拆词级明确连词或收窄到已复现英文 `and` 及无歧义分隔；不要拆开“饱和温度”等单属性。保留当前英文双属性修复，不改 numeric 单属性推导。
- **verification**: 已加入 `test_chinese_attribute_name_is_not_split_on_a_character`；`review-red.log` 为 1 failed，`review-green.log` 为 81 passed，包含该回归及既有相关路径。critic 只读核对源码/日志，未执行测试。
- **status**: verified-by-test-test_chinese_attribute_name_is_not_split_on_a_character

## Other Checks

- 精确标题跳过只匹配当前anchor+风量记录，其他标量解析失败仍返回None；numeric 不传 continuation_terms/include_absence，完整记录、唯一来源/编号和条件检查未删除。
- 多属性每项归属、仅明确缺项省略recorded、保留rated/nominal、未知分数None的实现与红绿覆盖相符；新增直接英文字段全匹配不会允许引用或第三方字段任意续接。
- Spanish 显式hint与DomainProfile单一来源规则/golden同步；共享生成读取同一规则，未新增模型、重试、发布绕行或shared_state。原weak题0→1正常生成的成本仍须报告。
- 开发 fast/thinking 协议配置一致，均为U2完整开关集合、既有运行时/预算、旧暴露12题与25文档、各一场c1；schedule与cases原序相同，既有runner可直接执行。Fast全12审后才决定Thinking，无新盲测/默认资格宣称，无新增数值验收门槛。

## Validation Evidence

已读取 `comparison-evidence-boundaries-20261106/red.log`（6 failed / 8 passed）和 `green.log`（203 passed）。最终矩阵仍由执行方完成，当前日志未结束且已有失败标记，本报告不提前宣称全量通过。上述发现处置后仅需按既定范围更新验证与最终归档，未追加不相关门禁。


## Fix Review — 2026-11-06

已核对当前源码，属性仅以带空白边界的英文 `and` 切分；“饱和温度”继续作为单属性，既有中文词义不再被按字拆开，英文双属性修复保留。新增 static pressure setting / supply voltage 的续接受 `include_absence` 限制，仅 witness 开启；numeric/condition guidance 默认未开启，因此没有借此扩大严格数值推导。

已核对 `tests/fixtures/deep_shared_generation.json`：只追加与 DomainProfile/Fast golden 相同的目标语言复述及原值换算规则，既有证据、用户问题和提示文字保留。第一版全量矩阵的 PATH 与过期 golden 失败按执行方记录保留；当前 `matrix-v2.log` 尚在运行，本次不宣称最终矩阵通过。F-CEB-01 的源码修复和直接回归已确认，修复 commit 与最终验证结果仍待归档；没有新增实质发现或新门禁。
