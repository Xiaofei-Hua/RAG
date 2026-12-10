# Stage 5 Validation

## Behavior

REQ-007/008/009 实现完整文档发布契约。只有全部向量合法、完整 receipt、Strong manifest 读回与必需 BM25 同步均完成才公开代际；失败与删除撤销后的残留不能通过缓存或多通道重新暴露。不可查询 publication registry 时保留未知及降级原因，JSON/SSE 同步传播。

保存不可变原件用于恢复七类支持格式；失败恢复复用当前文档 ID。历史删除墓碑只阻止自动恢复旧身份，不阻止用户显式同名重传的新身份。删除按 canonical ID/精确 legacy alias 查出 owned 主键后分批清理，保留不同 ID 的相同内容或同名来源。

引用携带 document ID、generation、hash、chunk、page/section 和有界摘录，经过 HTTP/SSE、持久化历史与 UI。原件下载鉴权、hash 版本确认和附件响应完整；管理密钥只留组件内存和请求头。旧历史保持空引用，关闭 include_sources 时历史也不恢复隐藏引用。

## Red and Green Evidence

所有 Python 命令通过 `uv run --frozen --no-sync pytest ... -q`，长输出保存在 `/tmp/rag-closure-*.log`。模型边界使用密封 fakes；真实 Milvus 测试使用独立 Lite 文件和确定性小向量，不称为真模型测量。

| Scope | Red | Green |
|---|---|---|
| strict vectors/receipt/readback/publication | stage5a-red: 14 failed; read-red: 3 failed | stage5a: 14 passed; expanded: 152 passed |
| originals/rebuild/deletion | stage5b-red: 5 failed | stage5b: 22 passed |
| snapshot query cost/hydration/identity cleanup | stage5-review-red: 6 failed; identity-red: 2 failed | stage5-review-green: 30 passed |
| final prepare unknown | stage5-publication-answer-red: 4 failed | stage5-backend-expanded: 160 passed, 3 third-party warnings |
| citation JSON/SSE/history | stage5-citations-red: 8 failed | stage5-citations-green: 8 passed |
| real Milvus 270 chunks/canonical deletion | real SDK receipt container rejection reproduced | stage5-real-milvus-green: 1 passed, 1 third-party warning |
| optional channels before fusion | stage5-optional-red: 1 failed | stage5-optional-green2: 43 passed |
| same-name current ID/HTTP diagnostics | stage5-final-boundaries-red: 8 failed, 1 passed (3 test setup errors corrected separately) | stage5-final-boundaries-green: 92 passed, 2 misplaced-test-assert NameErrors |
| Graph before fusion/section roundtrip | stage5-final-boundaries-valid-red: 3 failed | section included in preceding 92 passed; Graph test assertion corrected, stage6-contracts-green: 51 passed including both Graph variants |

浏览器命令：`npm run build`；`node node_modules/@playwright/test/cli.js test --config=web/playwright.config.ts --workers=2`。引用交互先红 2 failed，再绿 2 passed；完整矩阵最终 **32 passed / 1 skipped**，日志 `stage5-ui-matrix-green.log`。首次完整矩阵因子进程继承本机管理密钥配置出现 4 个拒绝请求，改用显式隔离测试环境后通过，未修改生产鉴权。跳过项为另行构建路径前缀部署场景。

## Review and Limits

critic/defender 独立最终复核接受 F06/F17/F18/F19 的实施（critic:621、defender:486）；现有改动没有提交，因此不伪填修复 SHA、不将需要 commit 的 tracking 项标 closed。项目最终全矩阵归 Stage 6。

上传时撤销旧代际意味着重建期间文档暂不可见；本阶段没有双代际在线切换。可选派生通道缺少 canonical generation 时安全排除，不宣称已迁移旧图/视觉索引 schema。下载旧引用时版本不符返回 409，文件消失返回 404；不会悄悄返回新版本。
