# Local Validation

G临时覆盖分支先红后绿：旧分支2 G失败、2 A通过，新增G后51通过（3.10s）；v2仅冻结输入修订，实际HTTP完整请求回归同时覆盖v1/v2，**55 passed in3.40s**。一个既有jieba第三方弃用warning如实保留。Ruff两文件通过。命令：uv run --frozen --no-sync pytest tests/integration/test_decoding_root_probe.py tests/integration/test_qa_transport_probe.py -q --tb=short。确切脚本、测试及红绿/ruff日志见probe-local.tar.gz。没有生产逻辑改变，不重复全矩阵；生产ComparisonPlan矩阵已有独立归档。

v1 compact协议在任何实际模型调用前撤回：0生成、0预热。v2使用既有full规则，仅两类声明字段差异；55测试不是实际模型质量结论。等待两份独立v2修订复核后冻结HEAD执行12+6。
