# Resumed Run Observation

原thinking-qa-protocol-v2.json及其已中断36槽保持原样。GPU恢复后使用新输出目录重跑完整原36槽，不能覆盖或补齐原中断目录；问题、语料、模型参数、顺序、warmup次数、并发、调用/质量门槛均不改变。正式执行前在新目录落冻结manifest与当时准确配置。

新增的唯一测量字段为原stream chunk到达elapsed_ms、byte_length、end_byte_offset；临时观察器红绿与独立评审见design.md末尾及review。它不改变请求/响应字节、模型调用和发布检查。完整SSE事件最后字节的观察时间只是消费端到达上界；取消/缺失保持unknown，不能推定provider排队或段落语义安全。

原中断与NLI/预算对照全文见[controls-and-interruption-raw.tar.gz](controls-and-interruption-raw.tar.gz)。包中的probe-snapshot-current为归档时源码快照，新增到达字段尚未用于旧运行，绝不回填旧实录时序。
