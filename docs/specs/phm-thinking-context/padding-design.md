# Padding Ablation v1

## Purpose and Frozen Comparison

本补充对应 REQ-002/REQ-003。在 Phase A 完成后，对 P5 与 P7 分别构造原背景与中性背景的配对探索，每条件3种子×3长度×2工具题=18案，总72案；原背景重新执行，不从旧结果择优。所有四个 corpus 在该消融首案之前冻结。若 Phase A 有 unsafe 未恢复，不能绕过门禁执行此阶段。

本实验改变背景语义与词汇分布，不声称仅改变“干扰强度”的抽象标量。中性重复也可能带来重复风险，因此单次改善不证明所有自然长文都会改善。Thinking 开关与背景因子形成2×2比较，保持采样、工具、问题、真值、位置和输入正文token数。

## Transformation

新增独立冷路径 `scripts/model_capacity/context_ablation.py`，只负责从已经冻结的 focused corpus 派生两工具题语料，不改变运行器或评分器。

1. 读取源 manifest，逐条核验所有被选工具 case 的SHA、唯一ID、seed/length、kind。拒绝重复或缺失的计划工具题；源计划必须满足所声明 seeds×lengths×两工具题，不悄悄缩分母。校验 tokenizer SHA 与源manifest一致。
2. 原背景条件复制原 case 字节，继承原 profile、options、policy、tool schema 等全部协议字段。中性背景条件仅变更 content、content_tokens、evidence_positions 与 initial_input_estimate，并增加 variant/parent_case_sha256 字段；id增加 `-neutral-v1` 后缀。expected/tool_plan/base_scenario_sha256/oracle_canary 保持深等同。
3. 对工具题仅定位三个固定格式 `归档说明0/1/2：...` 行；每行必须唯一、顺序正确，并保留原字节。保留最前面的合成档案说明和最后的 `\n任务：` 及完整 question。其他背景区域替换为无业务事实的重复 ASCII ` x`，不引入来源ID或正确工具/参数。
4. 按原记录各自的绝对 tokenizer 前缀长度（重新encode原文前缀得到整数，不从evidence_positions浮点反推，也不是字符索引）选择前方 ` x` 重复数。使用实际 tokenizer 编码校准：初值取目标长度与当前prefix长度差，最多8轮以误差调整，必要时在最终重复数±4作有限搜索；必须使每条记录前缀 token 数精确等于原值。最终尾部同样校准，使完整 content 的 token 数精确等于原 content_tokens。最终全文拼接后重新核验三个前缀和全文计数。不能满足则拒绝生成，不静默放宽误差；18案必须全部通过才能派发该条件，禁止挑选可校准子集。
5. 新 initial_input_estimate 使用该 profile 的实际 policy+content+相同 TOOLS，通过 focused_eval.input_budget 得到；实际模型 usage 仍另列。token前缀/正文等长不保证不同文本的运行时缓存和每步计算完全相同，不借此推算耗时因果。
6. 衍生manifest保留全部有效协议与选择字段，更新schedule/cases/base_scenarios，并增加ablation对象：variant、parent manifest路径/SHA、转换源码SHA、逐案父SHA/正文tokens/证据token前缀位置。新ID是配对标识变化，不新造基础场景。创建新目录，拒绝覆盖。

## Testing and Evidence

先红后绿：永久unit覆盖精确正文/位置计数、真值与问题保留、非工具/重复标记/无法校准拒绝、源SHA或tokenizer不符拒绝、缺案和重复ID拒绝、原背景字节不变；不能仅测试拼接函数自身。用小型确定性tokenizer做密封单元，另用实际Qwen tokenizer在全部18对case生成时验证精确计数。进程内E2E复用client+ScriptedBackend，验证中性工具链仍需全部真实顺序事件，漏调用即便答案正确仍失败，oracle不进入请求。

本工具只在正式实测前生成语料。执行仍用现有 focused_eval.run，manifest及case原字节冻结；转换模块SHA与源码副本额外归档，不在推理过程中做文本变换。每案raw记录及原背景所有失败都保留。最终用parent_case_sha256或原ID移除variant后配对，不得把72案视作72独立业务场景。

## Invariants

不增加业务工具、权限、网络访问或shared_state；不自动强制tool_choice、不解析/修复模型答案。基础设施/资源不可用仍null。该消融不能代替真实RAG/PHM运行，对PHM建议仍需后阶段的独立迁移证据。
