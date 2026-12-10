# Defender review

2026-12-10，独立核验 [Design](../design.md) 和 [Critic review](critic.md)。位置以 `9ebc98da` 为准。未发现阻塞项，无 F 编号待裁决。

## Decisions

| Requirement | Decision | Evidence and action |
|---|---|---|
| REQ-001 | accepted | `tests/unit/test_phm_context_ablation.py:27` 直接导入 tokenizers。`scripts/sync_locked_deps.sh:17–21,100–115` 对开发安装启用 dev 和 benchmark 两个 extra，API-only 使用 `--no-dev`。通过 `uv add --optional dev` 更新 `pyproject.toml:55–68` 对应项。`uv.lock:6395–6400` 已锁定 0.22.2，直接依赖仅有 huggingface-hub。复核两个配置的冻结导出和干净环境。 |
| REQ-002 | accepted | `web/package.json:16` 的 `^3.3.2` 容纳 3.5.1。`package-lock.json:1811–1819` 原锁为 3.4.17。由 npm 更新工作区锁并排除无关漂移，保持 `.github/workflows/e2e-ui.yml:68–76` 的官方生产审计与 `tests/e2e_ui/chat.spec.ts:86` 起的恶意 HTML、异常转义回归。 |
| REQ-003 | accepted | 两个问题均依赖实际安装环境。保留原有门禁，以干净安装后的本地矩阵与远端检查结果验收。 |

## Limits

无范围外转单。本评审只核对设计和依赖边界。锁版本本身无法证明审计或浏览器行为通过，结果由发布验证记录。
