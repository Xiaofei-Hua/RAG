# Requirements

## Intent and Authorization

用户追加要求说明 Qwen3.5 9B / 64K 的实际边界，并测试工具调用和长上下文问答。延续已确认的 REQ-008/010：只修改 RAG，单用户共享 GPU；已有组件和 live 证据不重写。表面需求是窗口/通过率，本质需求是区分长文抽取、跨证据推理与可靠工具执行。此为已授权评测的深化，不修改生产业务契约。

- **REQ-001** WHEN 开始补测，THE SYSTEM SHALL 固定本机 Qwen3.5-9B Q4_K_M / 65536、实际 alias/digest、think=false、温度1/top_p0.95/top_k20/presence_penalty1.5，保留 BGE-M3 GPU 与 CPU reranker 实际驻留证据。
- **REQ-002** WHEN 生成数据，THE SYSTEM SHALL 在8/16/32/48/56 Ki输入目标、三个新seed下生成 PHM 合成的跨段问答、版本冲突、缺证据、单工具及三段依赖工具五类，共75案；冻结提示、真值、工具协议和顺序后才能调用模型。
- **REQ-003** WHEN 评估结果，THE SYSTEM SHALL 分开报告严格JSON、字段语义、证据引用、参数合法性、工具选择、跨轮依赖、最终答案、实际输入、截断、时延和显存；不能把格式失败一概称为遗忘，也不能把模拟工具称为原版PHM新业务实测。
- **REQ-004** IF 请求不可用、超时、用量/资源/身份不可验证，THEN THE SYSTEM SHALL 保留原始请求与已有响应，主分为null；停止继续施压，核验并只回收自有服务/模型，保留未执行案状态。
- **REQ-005** WHEN 交付，THE SYSTEM SHALL 提供可复现代码/语料/原始记录、中文边界表、单元与进程内E2E、独立critic/defender及提交；结合既有原版PHM24案解释应用层限制，不能由75个自建案外推通用可靠性。
