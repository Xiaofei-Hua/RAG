# Defender — Bounded Deep Reasoning

**Date:** 2026-11-06  
**Decision:** **APPROVED_RESEARCH_AND_COLD_PROBE_PREPARATION**。研究主线与最小探针方向合理，无当前实质阻断；确切输入/阈值/执行协议仍须按原任务冻结，本报告不是立即推断、生产adapter或默认晋级的许可。  
**Scope:** 独立审阅四份文档并核关键原始来源；未读取critic，未运行模型/测试，未修改产品。没有新增Critical/High发现。

## Evidence and Architecture

将主要推理留在回答阶段、以判别模型替代逐句长文本生成，针对的是本机已测主要成本。当前H1的10次9B调用包含6次judge，故首阶段10→4的目标成立；最多2次属于后续控制路径变更，不能提前报成结果。37–39秒总体量级及16条暖态P95≤3秒均是待验证假设，不能从参数量直接推算保证。

关键外部依据支持“值得做有限验证”，没有证明本地质量：[MiniCheck论文](https://arxiv.org/html/2404.10774v1)明确English训练、缺少跨文档分散证据评估，也讨论拆分与脱离上下文的局限；[作者代码](https://raw.githubusercontent.com/Liyan06/MiniCheck/main/minicheck/minicheck.py)区分非LLM批量模型与默认7B实现。文档没有误把默认MiniCheck调用当0次大模型，也没有将English权重直接推广中文。

[mDeBERTa模型卡](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli)确认约0.3B、中文XNLI结果及entailment/neutral/contradiction三类示例；它仍是通用NLI，不能由中文基准分数推出本项目单位换算、负载条件、来源身份或多资料比较可靠。研究文档已正确限制这一外推。商业系统部分也明确只是公开API能力，不声称掌握其内部完整核验架构。

## Scope and Quality Boundaries

- 先固定完整证据/实际声明，离线不重生成答案；53个已暴露条目含manual-only与重叠语义，不伪装53个独立样本。24条新留出先冻结，开发阈值固定后才推断；三轮只测重复时延/稳定性，不扩大独立质量样本数，边界适当。
- 误放错误事实、误拒正确事实、语义neutral、运行不可用、覆盖与完整回答质量应分列。原9B判分错误不能当金标准，小判别器分数也不是答案正确率；manual-only无硬标签不等于输出Unknown自动合格。
- 本轮保持同完整context，不通过单文档最高蕴含分冒充跨资料推理；不能从一条数值命中跳过主体、版本、负载、否定和来源。不能解析的短“不能”仍须保留未知，不能为提高覆盖擅自删掉或补成含义更强的声明。
- 引用位置程序检查只证明可追溯；不替代支持性判断。保持原检查后发布、None/降级与实际覆盖，不以未知增多换取表面低错误率。未知不触发N次9B兜底，符合减少大模型反复调用的目标。
- 初步架构将adapter、控制调用合并、分段发布与调度留给后续独立改动，避免一次扩成大工程；本地结果出来前不应提前实施这些阶段。

## Minimal Protocol Notes

以下仅纳入已计划的冻结协议，无需另起实验或扩大门禁：

1. 固定revision之外，记录实际dtype、设备、label映射及阈值规则；模型卡的三类顺序须与加载配置一致，原始neutral类别与最终Unknown原因分别保存，不混成一个缺失值。
2. 完整premise+claim连同特殊token检查长度，超长保留Unknown。不要直接照抄模型卡示例的truncation=True；这会破坏当前明确禁止静默截断的边界。
3. 以原人工标签审误放/误拒，展示全部输入分母和有效覆盖；长证据、重复项、manual-only单列。最多16条的耗时含实际分批、加载/内存另报，不能将0次生成式调用写成0次模型前向。

当前结论是准入有界冷验证的准备工作，而非质量、时延或默认资格已通过；失败按既定范围收束，不调同一留出或增加提示循环。
