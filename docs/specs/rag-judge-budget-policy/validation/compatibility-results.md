# Compatibility Evidence

## Token Budget Boundary

固定非思考长计数请求，max_completion_tokens=8/32 均输出692 token，finish=stop；max_tokens=8/32分别输出8/32，finish=length。实际服务确实忽略前者而执行后者；这是协议行为证据，不是质量验收。

## Original Control Tasks

同原14个intent/grade输入，T为有效4096预算，全部一次HTTP调用。intent 6/8、grade 6/6；历史A分别7/8、6/6。comparison新增finish=length且正文为空，4096 token全用于推理；details也空（原A已失败）。因此全局有效预算开关不具备默认启用资格，不能因节省时间接受空答案。原始输出位于归档control-T。

## Semantic Roundtrip

A/T各新进程、隔离存储与相同16 token预热。真实calculator工具调用、工具实际执行和匹配ToolMessage后的最终回答均正确4736，均2次HTTP：1262.7/1225.3ms。八项长回答A/T均完整保留原值、单位、每运行120小时/每360小时和湿度建议性质，逐条来源名称一致，均1次HTTP：18742.2/17464.4ms、1738 completion tokens、finish=stop。该小样本仅验证正常工具与长回答未受影响，不抵消intent比较截断回归，也不替代多轮NLI/QA。

所有优化开关继续默认false。后续NLI可按冻结T/TJ实验隔离judge行为；即使通过也不能推出全局T合格。需根据实测结果另设计目的限定预算，或证明原控制节点在相同有效预算下不退步，才能考虑精确组合。
