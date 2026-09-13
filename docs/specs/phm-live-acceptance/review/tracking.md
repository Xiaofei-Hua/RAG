# Tracking

## Gate

设计、实施、恢复与最终证据分别进行了独立 critic/defender 评审。完整测试矩阵、以下实际提交和最终实机归档已经齐备，无剩余 Critical/High。单个 pilot 或密封用例不代替长上下文整体成绩。

| ID | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | accepted；直接新推理、原始HTTP、实际路由、完整身份、持久隔离 | `fcfc10b`、`5e52ff2`、`c59b329`、`c1543ea` | routing 红 3→绿；取消/重启/错源码/回放/未知JSON/失败响应；真实3实例有效源码和实际路由正控；最终全量1403 passed | tests/e2e/test_phm_live_inference.py；test_phm_live_critic_routing.py；test_phm_live_critic_lifecycle.py；test_phm_live_defender_boundaries.py | closed |
| F-02 | High | accepted；原版 GET 关联、完整 canonical 数据，时序先于算法 | `ce59e16`、`873085d`、`c1543ea` | mapping 空/错/重复红绿；每 seed Java 实际读回256行，完整绑定和SHA一致；multipart日志失败回归；最终全量1403 passed | tests/unit/test_phm_live_contracts.py；tests/e2e/test_phm_live_database.py；test_phm_live_seeding.py；test_phm_live_defender_boundaries.py | closed |
| F-03 | High | accepted；由设计 Medium 升级，实际边界必须独立核验 | `4af83b7` | 实际 Ports/NetworkIDs 7红→绿；资源/owner校验；Docker仅internal发布失效后用自有frontend网络正控；最终全量1403 passed | tests/unit/test_phm_live_resources.py；test_phm_live_defender_resources.py | closed |

full gate 额外覆盖错误/未知完成状态、隔离、缺回执、旧算法、错误数据hash、缺当前手册及 oracle 泄漏。其新反例在修复后添加，只报告绿色补强，不编造红阶段。报告错误且过程完整仍保留 full=true/score=0，两种维度不得合并。

## Evidence

以下三个定向测试计数来自重启前的实际执行和独立评审。原 stdout 当时位于 `/tmp/rag-phm-research`，环境重启后遗失，不能把列出的文件名当成现存可下载证据；遗失清单与独立评审保留，最终完整绿色验证另行归档。不重造历史红绿日志。

- 独立 critic 最终 live 矩阵：82 passed / 2.45s，`phm-live-critic-final-green.log`。
- 独立 defender 最终自有反例：26 passed / 1.96s，`phm-live-defender-final-green.log`。
- 本地 live + runner 定向：84 passed / 2.27s，`phm-live-prepilot-green.log`。
- 9B pilot：三个业务轮全部 completed，报告十字段正确、末轮事实3/3、full=true、显存峰值13279 MiB、余量3024 MiB；此单案不替代 canonical 长度矩阵。
- Maven 前两次依赖传输失败留档，v3 `BUILD SUCCESS` / exit0；未修改上游源码或POM。
- 三个关联仓库 main 和 Web dev 远端 HEAD 再查与冻结 SHA 相同；关联 clone 的 tracked/untracked status 均 clean。

## Final Acceptance

- [x] 后端 1403 passed / 8 skipped / 3 existing warnings；浏览器11路由+POST+SSE，Web 184个文件不变；Ruff通过。
- [x] 冻结三个配置的51案，失败/超时/null全部保留；旧4B两完成一中断系列单列。
- [x] 六个归档4502文件逐SHA验证，源码/配置、部署命令、中文比较和最终独立评审齐备。
- [x] 代码按每stage最多442行拆分提交，以上fix commits均存在。
- [x] 自有资源停止且保留既有Ollama；DM清理exit137/OOMKilled=false单独披露。

最终独立审计见 [critic-final](critic-final.md) / [defender-final](defender-final.md)。新发现的测试默认路径问题经另一个小 spec 红绿闭环，见 [isolation tracking](../../phm-test-data-isolation/review/tracking.md)。六个压缩包与逐文件 manifest 见 [evidence index](../../../research/artifacts/README.md)。旧 stdout 遗失共11个具名文件，两份 ledger 分别保留；最终绿色日志位于 runtime archive 的 validation 中。
