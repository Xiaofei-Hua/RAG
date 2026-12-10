# Release checks

原始交付要求为通过验证的 main。9ebc98da 的 GitHub Actions 暴露两处本地完整环境无法发现的依赖缺口，沿用已有的开发依赖隔离与 Web 锁更新范围。

- REQ-001 WHEN 干净的 dev 与 benchmark 环境运行现有 PHM 测试 THEN 测试 SHALL 能导入 tokenizers，且 API-only 与服务运行依赖保持原范围。
- REQ-002 WHEN CI 安装 Web 生产依赖 THEN 已有范围内的 DOMPurify 锁 SHALL 通过官方生产审计，保留现行清洗策略与恶意 HTML 行为测试。
- REQ-003 WHEN 补交主线 THEN 系统 SHALL 通过本地干净环境、浏览器及远端检查，不删除既有断言。
