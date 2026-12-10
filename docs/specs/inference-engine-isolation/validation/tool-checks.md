# Tool Checks

- 执行环境：独立无模型测试 namespace rag-tests-20261106；uv run --frozen --no-sync。
- 命令：uv run --frozen --no-sync pytest tests/integration/test_engine_isolation_probe.py -q --tb=short
- 结果：6 passed in 1.54s。MockTransport 验证完整消息/思考模式、分片 UTF-8、stop/length/缺终态、墙钟截止和 None；全场模拟确认四次 debug 不会误生成，只有四次冻结生成。
- 初次工具验证因误用项目未安装的 pytest-asyncio 标记而失败，改用已有 anyio + asyncio backend 后通过；此为装置兼容修正，不宣称产品红绿时序。
- 已通过本地0.24 api/types.go与0.31.2二进制类型字段确认 _debug_render_only / _debug_info；未向真实模型发送错误调试字段。
- 实际 /api/ps 预载校验同digest、4096、非零size==size_vram；每场截取服务日志核实际后端与全GPU层数。
- 运行前原样归档 runner-v1.tar.gz；只保留为复现实验的记录，临时运行文件在 tests/integration，不进入业务代码。
- 本次无产品/前端改动，业务矩阵复用前一提交 scope fix 的 2696 passed/6 skipped；不把装置测试当模型质量证明。
