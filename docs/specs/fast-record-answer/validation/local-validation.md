# Local Validation

2026-10-29: uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ -q: **2482 passed,6 skipped,3 warnings,273.10s**。已有Swig/jieba warnings完整记录，未隐藏或改warning规则。无前端改动。

Fast：初始8unit红＋4API弱终态红；仅放行字段产生4个版本负控红，完整版本守卫后定向197绿。P4：golden及HTTP/SSE断言9红/8绿，修改模板后judge/source/API集合161绿。实际模型质量尚待独立实验，不以mock替代。

临时观察器原P1尾部换行和旧context分隔两失败已修，30绿；逐字复放四个历史完整模型HTTP载荷，两旧weak仍无生成，旧owner及numeric静态别名均恢复。旧P1文本精确无额外LF。完整日志和临时探针源码在local-validation.tar.gz；临时文件最终不进入业务树或Git。
