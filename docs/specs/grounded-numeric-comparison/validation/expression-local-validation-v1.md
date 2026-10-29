# Expression Local Validation

## Scope

E5在同次确定性计算中绑定主体、换算值、关系与证据编号，生成一条完整比较式；只改输入提示，不后处理模型正文，不增加模型调用。实验仍默认关闭。E4原始输入由历史实际HTTP payload回归固定。

## Evidence

- helper/golden新增4条先红；英文主体大小写夹具修正后，定向单元与进程内E2E共52 passed（3.40s）。
- 探针新契约2条先红，修正隔离旧E4规则及结果字段后19 passed（2.23s）。旧E4完整请求逐字等于历史实际payload，E5只增加新字段与对应提示。
- 全后端矩阵：2428 passed、6 skipped、3 warnings（288.11s）。执行为固定PATH下uv run --frozen --no-sync pytest tests/unit/ tests/e2e/ -q；既有测试的真实服务调用与正式模型实验分开，不算实验预热或质量证据。
- Ruff check与format --check检查core/retrieval/numeric_comparison.py、core/prompts/domain_profile.py、tests/unit/test_numeric_comparison.py，均通过。
- 原始红绿、全矩阵及临时探针见expression-local-validation-v1.tar.gz。

## Eligibility

独立设计/实施评审见review/critic-e5.md与defender-e5.md。上述验证仅允许冻结两题三轮实验，不能授予真实质量、留出或默认启用资格。
