# Fixed-input Protocol v1 — Critic

**Date**: 2026-11-07  
**Mode**: 独立冷路径协议评审；已读 AGENTS、critic 模板、三段式、protocol-v1.md/json、development-v1.json、holdout-v1.json。仅做文件/原始收据比较及直接算术；未读 defender，未运行模型或测试，未改产品。

## Decision

Critical 0 / High 0 / Medium 0 / Low 0。**无本范围阻断，可进入既定冷探针实现；完成已计划的最小红绿与提交冻结后，可执行一次固定三轮试验。** 成功仅准入后续 adapter 精确设计，80%不是默认质量门槛，也不证明线上无退步。

## Input and Label Audit

- **praise (non-blocking)**：53开发输入可追溯到原27/20/6，没有重生成答案。27项 source_record、claim、expected 与冻结 P3 对象一致；其中15项逐条匹配既有 source-on 格式、完整kept顺序/编号/文件名/正文，12项 context_blob 逐字相同。没有拿旧 source-off 输入冒充同输入对照。
- 20项 claim/context/reason 与原完整材料一致。10项原 `manual-only` 在新表规范化为 expected=null，原 source_record 保留；这只是标签编码，不变成错误、运行未知或自动通过。破碎引用、缺文件映射、引导语与“不能”没有强贴硬标签。
- 六项逐条对应 scene-2-H1 物理请求的行号、attempt_id、完整claim/context；没有补问题、前句或文件名。五项有完整数值/比较/负载限制支持；`**结论**：不能` 无被否定事项，明确manual-only。合计 **27 true / 14 false / 12 manual-only** 正确；重叠语义和重复轮次不算新独立样本。

12组新正负对均按给定输入成立，中英各12项、六类别各4项。具体值/边界为：3.7≠3.9 MPa、1.6≠6.1 kW；V1/V2的45/55°C与A/B的24/36 L/min不可互换；湿度≤50%不能推到>50%，通电检修禁令不能反转；资料缺保修/质量不能推出18个月/2.4kg；同次测试0ms=0s、75min=1.25h≠1.5h；同十进制单位96GB>64GB；4W/12h与7W/9h不能推出同负载优劣。未发现标签反转、换算错或条件省略。

False包含矛盾和资料未支持，不表示现实属性必为反面；来源定位正确也不自动证明正文事实。新对照适合本次有界机制筛查，不能冒称全面跨领域质量证明。

## Calibration, Unknown and Timing

固定模型revision、FP32/TF32关闭、三类映射、batch16与完整pair≤512无截断。只送context/claim作判别输入；期望标签、reason、历史输出及来源追踪字段为评审资料。超长/异常/非有限概率保留Unknown，不丢项；语义neutral与运行Unknown分开。

只用开发第一轮从预先六个支持阈值选择最小可行值，unsupported界限固定p_entailment≤0.20；灰区为Unknown。开发需至少22/27正例支持、12/14负例拒绝且误放0；留出需两类各至少10/12、误放0及无整类全漏。Unknown在分母中，manual-only不进硬分数，不会用高Unknown伪装高准确率。

无开发可行阈值时0.90仅为诊断，NO-GO不可被随后留出翻转；阈值落盘后再跑留出，失败停止、不改标签/阈值/输入。三轮保存稳定性与耗时，不当三份质量样本。

完整16项批次计时包含编码、CUDA同步、forward与后处理，尾批另列；逐项只绑定所属批次，不将摊销值冒充单条延迟。冷加载、固定预热、内存另记；≤3秒是该机该输入的批量目标。无完整批次或未完成的指标不能补0；300秒外部限额及失败不重试已限定成本。

## Admission Limit

本轮仅sequence classification forward，不调用generate/LLM API、翻译或补核验，不改主Ollama/产品开关。53+24的原始输入守恒、标签映射、阈值、Unknown、无截断与批次映射由既定fake工具红绿确认即可；本阶段无业务API变化，产品E2E/前端N/A合理。

其结果可检验“移除六次生成式judge、将本例10次调用降到4次”的可行性，尚不能宣布实际API提速、总体核验通过或仅剩2次调用。后续adapter仍保留原None/覆盖/提示、PII与检查后发布契约；无需为本轮另加模型、采样矩阵或泛化防御门禁。
