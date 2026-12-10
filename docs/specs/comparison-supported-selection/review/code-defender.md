# Code Defender — Comparison Supported Selection

## Decision

在 `RAG-readiness` 独立只读复核当前 `comparison_selection.py`、workflow四处diff、单元/12题fixture/FastAPI E2E和已有红绿日志。新增 findings 0，当前未修复实质阻断0；F-CSS-01实现与回归已落地，验证状态见下文。尚无新的真实API/留出或默认资格，最终矩阵与fix commit由主线程补齐。未运行测试、模型或生产函数，未改原工作区。

## Implementation Facts

- helper第70行默认false，关闭直接返回原documents；第73–78行要求typed解析与当前plan一致，再检查整题语法。英语逐个完整匹配逗号尾句，中文完整匹配；表达单位的FIELD必须在所问attribute中构成完整词组。额外解释、未知单位/字段、未支持的语句不被当作已覆盖义务。
- 第79–93行先检查原集合结构化版本冲突，再使用既有 `evidence_relevance` 和源内完整属性witness。score未知返回原集合；既有scoring会将非有限值识别为不可用，没有新写入0分。
- 第94–109行在充分覆盖之后保留当前入参中所有含任一对象名称的记录，顺序、对象及metadata不改；因此部分字段、已知低分的冲突补充和明确缺测不会因“不构成完整witness”被丢掉。明确跨源引用返回原集合。ASCII边界避免把设备名的前缀当同一设备；此能力不等于识别任意隐含别名/规则。
- 第110–112行异常记录类型后原样返回；不新增模型、检索、状态接口或持久化。只在原final_k范围扫描文本，没有为筛选引入在线修订调用。

workflow四处均在authority排序后、evaluate前调用同一helper；纠正轮传retry_plan，初轮传plan。可选通道和人工纠错位置维持设计边界，原证据评价、生成/核验/发布链未绕过。没有把新筛选推广到没有typed anchors的plan，也没有按实体名/数字设置样例白名单。

## F-CSS-01 Verification

`comparison_selection.py:79–81` 对helper原输入复用 `structured_version_conflict`，为真立即原样返回。`test_original_metadata_conflict_is_preserved` 用无目标对象名、但同family/applicability/authority且active不同revision的第三片段，经过实际workflow断言仍为CONFLICT、不生成且三份原文保留。它直接覆盖此前“删除无名称片段掩盖metadata冲突”的路径。

裁决：**verified-by-test-test_original_metadata_conflict_is_preserved**；当前代码修复符合已接受设计。fix commit及最终追踪证据仍待主线程归档，不提前标closed。不要求新增通用前后状态对账。

## Validation Evidence and Limits

只读核对 `data/eval/readiness-integration-20261106/supported-selection-code`：单元red为2失败/3通过，JSON/SSE API red为2失败；green-first为15通过，green-expanded为88通过、1条既有jieba/pkg_resources warning。没有自行重复运行。

单元覆盖关闭/无typed/异常返回原集合、None/NaN保留、缺属性不裁、跨源引用、部分字段低分冲突、明确缺测及同步/异步纠正轮。12题已暴露选择golden保留原scope：cp04显式额外语言要求与cp05额外保修义务均不裁；cp09同对象两条不同记录全部保留；cp11负证据继续进入集合。golden是开发行为契约，不冒充盲测或真实生成质量通过。

FastAPI JSON/SSE E2E走实际共享workflow、真实生成adapter配合MockTransport：开关启用时无关第三源从模型上下文和公开sources一起移除，关闭时仍为三源；两份原文完整、语言提示和no-think参数保持，检索仍两次、生成仍一次，最终返回保持grounding None边界。它验证接入和调用成本契约，不证明真实模型答案已合格。

可以继续既定最终矩阵与新冻结真实API验证准备。S的3/3语义观察仍只是开发线索；资源非独占记录不转成干净性能收益，不改变新候选需真实对照/留出后才能决定默认的边界。
