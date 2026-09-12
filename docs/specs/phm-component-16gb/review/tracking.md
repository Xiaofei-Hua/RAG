# Review Tracking

## Design Gate

v2 已逐项修订 F-01–F-09，独立 critic 复核允许进入编码。以下原表记录设计准入时状态；当前实现裁决见下一节，包含后续 F-10–F-14。

| Finding | Severity | Requirements | Decision | Design | Commit | Verification | Regression | Status |
|---|---|---|---|---|---|---|---|---|
| F-01 | Critical | REQ-003 | accepted | v2 Routing | pending | pending | analysis pipeline routing | design-addressed |
| F-02 | High | REQ-002/005 | accepted | v2 Consumption | pending | pending | generated launcher env/argv | design-addressed |
| F-03 | High | REQ-007/009 | accepted | v2 Ownership | pending | pending | external resident contamination | design-addressed |
| F-04 | High | REQ-007/008/009 | accepted | v2 Integrity | pending | pending | fill/truncation/golden | design-addressed |
| F-05 | High | REQ-008/011 | accepted | v2 Attribution | pending | pending | isolated OpenCode env | design-addressed |
| F-06 | High | REQ-002/003 | accepted | v2 Listeners | pending | pending | loopback launch/proxy | design-addressed |
| F-07 | High | REQ-004/009 | accepted | v2 HTTP semantics | pending | pending | empty retrieval E2E | design-addressed |
| F-08 | Medium | REQ-008/011 | accepted | v2 Attribution | pending | pending | trace/artifact verification | design-addressed |
| F-09 | Medium | REQ-010 | accepted | v2 Thresholds | pending | pending | frozen selection thresholds | design-addressed |

## Implementation Closure

独立 critic 的 F-12 Final Null Boundary Recheck 与 Delivery Evidence Audit 已确认 native 实现无剩余 Critical/High 阻断。真实模型未达标的样本保留为评估发现，不改变验收线。这里关闭的是已复现工程缺陷，不代表模型或完整 PHM 通过。

| Finding | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | Critical | accepted | `703ef1f` | 真实Vite浏览器11路由/POST/SSE，184追踪文件不变 | `tests/e2e_ui/phm_web_adapter.mjs`、`tests/unit/test_phm_web_adapter.py` | closed |
| F-02 | High | accepted | `d284716` | 配置真实消费与headless契约；完整矩阵1247 passed | `test_phm_component.py`、`test_phm_component_e2e.py` | closed |
| F-03 | High | accepted | `fe4417d` | ownership/资源污染永久正负控；实际ps/context记录 | `test_model_capacity_e2e.py`、`test_model_capacity.py` | closed |
| F-04 | High | accepted | `fe4417d` | 原始tokenizer、usage、截断与输出预留记录 | `test_model_capacity.py`、`tests/fixtures/model_capacity_answers.json` | closed |
| F-05 | High | accepted | `d284716`, `f164e25` | XDG/配置/.env隔离与真实OpenCode权限探针 | `test_component_dotenv_isolation.py`、`test_opencode_capacity_e2e.py` | closed |
| F-06 | High | accepted | `d284716` | loopback argv与真实socket；Web strictPort/外置代理验证 | `test_phm_component.py`、`phm_web_adapter.mjs` | closed |
| F-07 | High | accepted | `d284716` | HTTP200空结果保留unknown，真实RAG非空正控 | `test_phm_component_e2e.py`、`test_phm_tool_execution.py` | closed |
| F-08 | Medium | accepted | `f164e25` | 真实session/model/tool/artifact归因，AST独立判定 | `test_opencode_evidence.py`、`test_opencode_capacity_e2e.py` | closed |
| F-09 | Medium | accepted | `fe4417d` | 冻结门槛与资源/时延/样本缺失回归 | `test_model_capacity.py` | closed |
| F-10 | High | accepted | `fe4417d` | 原digest不被后续身份变化接管，外来模型不卸载 | `test_model_capacity_e2e.py` | closed |
| F-11 | High | accepted | `fe4417d` | 实际input+预留output超窗判为未完整测量 | `test_model_capacity.py` | closed |
| F-12 | High | accepted | `fe4417d` | nullable资源/时延不算pass；完整样本中的单项unknown保留 | `test_model_capacity.py` | closed |
| F-13 | High | accepted | `fe4417d` | generation step区分依赖调用先后；同轮/重复/逆序拒绝 | `test_model_capacity.py`、`test_model_capacity_e2e.py` | closed |
| F-14 | High | accepted | `fe4417d` | 响应头/无换行半包均在整体deadline终止 | `test_model_capacity_deadline.py` | closed |

测试命令与中间红绿证据保留在 critic/defender 原报告；组件阶段矩阵 `backend-full-final.log` 为 **1247 passed, 8 skipped**；扩展后的最终矩阵 `backend-full-phm-final.log` 为 **1315 passed, 8 skipped**。归档位置 `docs/research/artifacts/validation/`；native 325 条原始记录和真实 OpenCode 会话另归档为压缩包。新版整体 PHM 评测使用独立 spec/tracking，不把组件成绩冒称其结果。
