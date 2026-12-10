# Validation

## Scope

本阶段验证供应端预算字段、相关性提示和签名契约的最小修正。仅修改RAG；原实验bundle、其他PHM仓库、模型权重和原失败记录不变。实际新预算对照与最终留出尚未执行，因此本阶段通过不代表模型质量或最终方案验收通过。

## Red and Green

日志根目录为 `data/phm_system_eval/thinking-context-v1/protocol-alignment-v1/`。

| Evidence | Result | Meaning |
| --- | --- | --- |
| red.log | 59 failed / 10 passed | 含测试fixture问题；保留原记录，不全部归因于目标缺陷 |
| red-v2.log | 51 failed / 18 passed，4.29s | 修正fixture后、生产修正前的有效红证据 |
| green.log | 69 passed，4.26s | 最小实现转绿 |
| green-v2.log | 137 passed，4.34s | 补充profile继承、实际启动签名及既有回归 |
| full-matrix.log | 中断，exit143 | 首次完整矩阵缺少离线环境，不能列通过 |
| full-matrix-offline.log | 1724 passed / 9 skipped / 3 warnings，104.10s | 恢复既有离线运行配置后完整矩阵通过，exit0 |

四个mode、两个factory、五种预算来源的40组wire测试各自包含openai和ollama正负控。真实json_mode Grade链另测yes/no、未知字段、空对象和两种不同异常路径。HTTP E2E覆盖两个dialect与三个reasoning设置，真实选中适配子类、发送8192预算并检查答案及来源。未知/不可用结果没有改成0分。

## Full Matrix Command

从RAG工作区执行：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ -q
```

完整命令与环境覆盖保存于 `offline-matrix-registration.json`，控制器终态保存于 `offline-matrix-completion.json`（107.03s含启动开销）。跳过项仍保持原条件，三条warnings来自jieba/pkg_resources和SWIG；没有为本修复新增忽略规则。无前端改动，不适用Playwright。

## Interrupted Attempt

首次完整矩阵只设置PYTHON_DOTENV_DISABLED，运行到负反馈飞轮测试附近时观察到pytest持有BGE-M3 incomplete文件及真实模型/外部连接。飞轮会调用judge，judge可懒加载embedding；本次没有把日志中的部分进度当成功。SIGINT未终止后，验证boot、PID101633/start1190338、cwd和完整argv，再SIGTERM该自有pytest，session10661最终exit143。清理证据为 `matrix-interrupt-owner.json`、`matrix-terminate-owner.json`、`matrix-after-terminate.json`。原日志、部分下载及历史实验保留。

离线补跑沿用此前完整矩阵采用的离线模型设置与不可达loopback模型地址。它避免本次实际服务调用和下载，但不将此运行环境约束描述为已全面修复所有旧测试mock。`offline-matrix-after.json`确认补跑pytest退出、系统Ollama驻留为空。原系统服务未重启。

## Style and Signatures

10个改动Python文件通过现有缓存ruff 0.16.4的check；8个文件通过format-check。api/main.py与api/routers/chat.py存在基线格式差异，对HEAD旧版本的同工具检查同样exit1，证据为 `baseline-format-main.log` 与 `baseline-format-chat.log`；本阶段保留原格式，不宣称全文件format-check通过。git diff --check通过。

`prompt-signatures.json`记录按旧提交和新集合重算的结果。general聚合签名b5fc0bfa4d63→e09be439d61b；aviation_phm为8c6005f24656→07e89bc8be19。后者提示覆盖未变，签名变化来自把整体Grade system/human纳入集合。

## Remaining Gate

真实修复后对照须另行登记，使用明确LLM_API_DIALECT=ollama的新RAG进程，核实实际请求字段及后端输出，保留HTTP期限和原严格评分。原生45案与实际PHM九案留出仍未执行，原门槛不变。
