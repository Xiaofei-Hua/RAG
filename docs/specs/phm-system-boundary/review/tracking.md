# Review Tracking

v2 设计已获独立 critic/defender 准入。下列为实现关闭记录；原始评审保留当时状态。9B 24 案、4B 12 案已结束；完整 PHM live 仍缺真实 Java/数据库/算法环境。关闭工程发现不等于模型或全系统验收通过。

| Finding | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01：来源/身份与失败归因 | High | accepted | `84e9fec`, `23f443f`, `7de63bd` | bridge+Entity 独立 22 passed；真实 Web→Entity/RAG 正控；36 个正式会话及原始证据已归档 | `test_phm_bridge_defender_boundaries.py`、`test_phm_corpus_contracts.py`、`test_phm_session_critic_boundaries.py` | closed |
| F-02：实际输入/超时/指标 | High | accepted | `2b9979f`, `0a27418`, `727b9b0` | recorder/corpus 独立 16 passed，origin 1 passed；session/runner 独立 20 passed | `test_phm_recorder_boundaries.py`、`test_phm_recorder_origin.py`、`test_phm_session_critic_transport.py`、`test_phm_runner_critic_availability.py` | closed |
| F-03：历史保留与重新取证分开 | High | accepted | `23f443f`, `727b9b0`, `0a27418` | 键值配对、unknown三值与真值隔离回归通过；真实provider请求已落盘，梯度完成；时间归属/重复 seed 独立 7 passed；原始与派生结果分档保存 | `test_phm_system_corpus.py`、`test_phm_session_critic_boundaries.py`、`test_phm_system_analysis.py` | closed |
| F-04：关联 Web/Entity 只读 | High | accepted | `703ef1f` | 真实Vite浏览器11路由/POST/SSE，184追踪文件hash不变；Entity相对SQLite实际argv回归通过 | `test_phm_web_adapter.py`、`test_phm_entity_runtime.py`、`phm_web_adapter.mjs` | closed |

日志统一归档至 `docs/research/artifacts/validation/`。上述每行均包含实际修复提交、验证和永久回归。最终后端 1315 passed / 8 skipped，浏览器11路由/POST/SSE与Vite资产构建通过，上游184个追踪文件未变；上游4项既有TypeScript错误单列，不在关联仓库修复。

## Pilot Corrections

保留 `data/phm_system_eval/system-v1/corrections.json`，不修改原始请求/结果。首个pilot使用绝对report权限路径，实际OpenCode以worktree相对路径匹配；随后小档位pilot揭示合法write工具未计为报告更新，且“来源”字段需明确source_id与表名/文件名区别。这些pilot不进入正式canonical业务成功率；有效的原始历史回答、工具调用和资源观察仍可审计。对应新增永久报告权限/写入回归均有红绿日志。

## Final Evidence

9B [archive](../../../research/artifacts/phm-system-9b-canonical.tar.gz) / [summary](../../../research/artifacts/phm-system-9b-summary.csv)；4B [archive](../../../research/artifacts/phm-system-4b-canonical.tar.gz) / [summary](../../../research/artifacts/phm-system-4b-summary.csv)。真实 oracle 负控确认允许报告 read、拒绝外部真值 read 且未泄漏。测试前后运行 registry 哈希相同，未加载模型；长会话结束后自有服务与模型均已清理，既有 Ollama daemon 未重启。
