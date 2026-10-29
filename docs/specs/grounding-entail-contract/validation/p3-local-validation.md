# P3 Local Validation

生产仅在可选entail_single末尾追加完整理由一句；旧默认/非本地/批量/其他指标不变。P2未实施。

- 先更新golden与临时真实payload/准备失败观测回归：4 failed。
- 单条核验、来源发布JSON/SSE及临时观测：154 passed，17.86s。
- 当前完整命令uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ -q（固定uv PATH）：2424 passed、6 skipped、3既有warnings，283.75s。
- Ruff check/format通过；原始红绿与完整矩阵和临时探针在p3-local-validation.tar.gz。
- 两个冻结历史payload由真实LLMJudge+HTTP mock逐字重放；P3只增加新句，schema/source/预算/none保持。
- F03临时包装直接覆盖原measure_scenario的native HTTP500准备失败分支，三槽None/legacy原0均保留；已开始失败的17.2ms正控保持。生产run_acceptance不改。

独立实施评审见review/critic-p3.md与defender-p3.md。仅准入原27三轮162实测，不授真实理由质量、QA、留出或默认资格。
