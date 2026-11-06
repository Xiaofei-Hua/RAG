# Tool Validation

## Red and Green
临时probe新增支持冻结sampling_overrides，严格限制为八个采样字段；完整messages/think/4096/无输出截断保持。
红：定向pytest 6 failed / 6 passed（新协议payload不匹配与缺少case_payload）。
绿：相同测试12 passed in 1.62s；ruff check及format通过。
命令：uv run --frozen --no-sync pytest tests/integration/test_engine_isolation_probe.py -q --tb=short
在无模型listener的rag-tests-20261106隔离网络中执行。MockTransport覆盖旧16槽协议、新8槽协议实际wire/零生成render次数，分片、timeout与None。
runner及测试归档supported-sampler-runner-v1.tar.gz；无产品变更。协议及工具提交后才开始真实8槽，无自动重试。
