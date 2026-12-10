# Requirements

## Intent and Scope

用户要求在现有功能与性能上继续深化研究优化，已授权选择核心方向。沿用质量不退化、减少无效计算的推荐取舍。本轮以真实本地 CrossEncoder 的分数契约与精确评分复用为边界，保持候选数量、证据内容和现有拒答阈值，不引入额外模型或训练。先修复已归一化分数被再次 sigmoid 的实测偏差，再对相同问题/模型/实际输入片段复用评分；自适应裁剪与多跳补证作为后续研究门禁，不直接改变默认策略。

## EARS Requirements

- REQ-RQP-001: WHEN Reranker 加载本地 CrossEncoder，系统 SHALL 显式使用恒等输出激活，使 rerank_score 为有限原始 logit；下游 SHALL 只转换一次。支持依赖下限 v3 与当前构造参数名。
- REQ-RQP-002: WHEN 输出数量不等于输入数量、分数非有限或模型不可用，系统 SHALL 保留输入排序安全降级，不静默丢失候选、不伪造有效零分，不缓存失败批次。
- REQ-RQP-003: WHEN 相同模型代际、query 和实际模型输入文本再次出现，系统 SHALL 能复用有限标量分数；输出 SHALL 使用本次 Document 的内容和元数据，并保留原顺序的稳定 tie-break。只减少重复计算，不改变候选集合。
- REQ-RQP-004: WHEN 模型实例替换、输入文本/上下文 index_text 变化或显式清空缓存，系统 SHALL 使旧评分不可命中；并发旧批次 SHALL 不污染新代际。缓存 SHALL 有容量上界且不保存原始问题、正文或 Document。
- REQ-RQP-005: WHEN 缓存关闭或缓存组件异常，系统 SHALL 可按原模型计算；缓存写失败 SHALL 不使已有效计算的分数失效。sync/async 接口 SHALL 保持排序、分数和降级一致。
- REQ-RQP-006: WHEN 报告优化收益，系统 SHALL 记录真实模型/数据/环境身份、cold/warm 分层、实际预测 pair 数、排序一致性、质量指标与耗时；SHALL 不把纯缓存 warm 提升描述为全链路或 GPU 提升。

## Non-goals

不更换默认检索框架、模型权重、相关性阈值、数据持久化模型或前端协议；不下载模型、不调用付费远程接口、不使用用户正在占满的 GPU，不宣称 CPU 局部实验代表生产端到端收益。
