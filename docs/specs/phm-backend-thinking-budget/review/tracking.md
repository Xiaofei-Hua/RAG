# Tracking

设计critic/defender独立评审新增C/H为0。实验只增加每次输出预算，不改生产配置、题目、grader、工具计划或时间限制。

## Verification

- 红：`backend-budget-v1/red.log`，3 failed、58 passed，缺失P13导致单因素/冻结/续轮三条失败。
- 首次实现检查：`green.log`，1 failed、86 passed，原续轮测试预算期望仅列P12，未列P13；完整保留该失败。
- 修正测试显式预算期望：`green-v2.log`，87 passed，覆盖profile、防篡改、部署拒绝、Thinking续轮与加载门禁。P13/P7仅num_predict不同，旧分支无变化。
- ruff0.16.4 check及format-check均通过，三文件未发生格式重写。
- 完整矩阵`full-matrix.log`：1661 passed、9 skipped、3 warnings，104.67秒，exit0；双独立实现审查新增C/H为0，实现提交722e964；15案实际结果与身份清理另列，不提前关闭。

日志根目录：`data/phm_system_eval/thinking-context-v1/backend-budget-v1/`。定向命令 `uv run --frozen --no-sync pytest tests/unit/test_phm_optimization_profiles.py tests/unit/test_phm_backend_load_gate.py tests/e2e/test_qwen35_focused_defender_e2e.py -q`；禁dotenv及模型离线环境，完整矩阵另设loopback不可达OpenAI地址。
