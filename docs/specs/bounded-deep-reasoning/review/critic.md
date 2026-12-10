# Bounded Deep Reasoning — Critic

**Date**: 2026-11-06  
**Mode**: 研究架构/冷探针设计的独立轻量 critic；已读 research、requirements、design、tasks 及关键原始引用，未读 defender。没有运行模型、测试、下载权重或修改产品。

## Decision

Critical 0 / High 0 / Medium 0 / Low 0。**研究方向可继续，未发现本范围实质阻断。** 只准入冷探针的输入与协议准备；现文档不是可直接执行的冻结协议，更不是生产 adapter、默认或总体质量准入。

## Evidence and Scope

- **praise (non-blocking)**：方案对准已实测的逐声明长解码瓶颈，保留一次主答案推理，先替换六次生成式 judge；最新曝光题的10→4调用是待验证目标，后续最多2次另改路由，未冒报为已实现。小模型前向/分批本身仍有成本。
- 官方公开的同请求推理、effort、工具状态与减少请求建议支持机制借鉴；这些资料没有证明商业聊天产品的所有内部检查次数。研究明确该边界，也未把单次API等同一次前向。[OpenAI reasoning](https://developers.openai.com/api/docs/guides/reasoning)、[OpenAI latency](https://developers.openai.com/api/docs/guides/latency-optimization)、[Claude thinking](https://platform.claude.com/docs/en/build-with-claude/thinking)、[Gemini thinking](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking)、[DeepSeek thinking](https://api-docs.deepseek.com/guides/thinking_mode/)。
- Anthropic 公开建议先用简单检索增强调用，研究型多代理的15倍token是其特定观察，不能直接外推本机常规问答。研究的分场景迁移合理。[Effective agents](https://www.anthropic.com/research/building-effective-agents)、[Research system](https://www.anthropic.com/research/multi-agent-research-system)。
- MiniCheck 论文并未证明细拆一定更好，且明确跨分散多文档推理的评测限制；指定 DeBERTa 权重标注 English。作者库默认7B与小判别模型分支不同，研究没有混淆。[原论文 §7/Limitations](https://arxiv.org/html/2404.10774v1)、[模型卡](https://huggingface.co/lytang/MiniCheck-DeBERTa-v3-Large)、[实际代码](https://raw.githubusercontent.com/Liyan06/MiniCheck/main/minicheck/minicheck.py)。
- mDeBERTa 模型卡确有约0.3B、中文XNLI指标及 entailment/neutral/contradiction 三类示例；这些不是本项目单位算术、条件、多来源支持判定的合格证明，设计恰当保留为单候选假设。示例中的自动截断也不能直接照搬，设计已要求超长保留Unknown。[原模型卡](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli)。
- 来源定位与语义支持分开正确；官方 citation 保证指向有效文档并不保证所述命题蕴含。程序算术也不得跨主体、版本、工况、否定外推。[Claude citations](https://platform.claude.com/docs/en/build-with-claude/citations)。

## Cold Probe Boundary

已核原 entail 协议27项（14 true / 12 false / 1 manual-only）；batch材料20项（8 true / 2 false / 10 manual-only）；加本轮六项为53个输入，不能称53个独立硬标签样本。已有batch记录40→14调用而硬标签匹配18/20→16/20，也支持停止把“少调用”直接当质量通过。

53项与24条新中英文配对留出只作为下一次固定输入冷探针材料；保留完整context、原始文本/来源与manual-only，不补写原片段的隐含对象。例如本轮独立judge输入“结论：不能”应按实际输入边界审标签，不能从完整答案正确反推它必为硬true。

首轮推断前仍需完成设计已列的冻结：revision、精确输入及标签边界、三类/阈值/灰区映射、批量与完整输入长度、加载/内存/逐批墙钟和三轮时序。neutral语义结果、运行失败Unknown、人工manual-only必须各自保留；留出在开发阈值确定后才使用，重复三轮不增加独立质量样本数。这里重申既定任务，未新增矩阵或门禁。

错误误放、正确误拒、未知覆盖和真实成本分开，允许修复旧评测器误判而不要求内部全面更优；P95≤3秒只为待测小样本工程目标。Stage A通过后仍需另写adapter/API配对设计；失败按既定范围收束，不再堆提示/采样或重调同一留出。

## Preserved Contracts

未改产品/默认；None不变0或支持，未加载/超长/失败不触发逐条大模型补核验；保留完整性、引用、条件、PII、预算及整答检查后发布。未来分段必须另定义可独立成立的完整块，不能将进度/未核验文字当首答。上述边界足以继续有界研究，无需在本轮扩展实施或模型选型。
