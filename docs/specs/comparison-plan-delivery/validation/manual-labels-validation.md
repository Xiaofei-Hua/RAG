# Manual-only Adapter Validation

## Red and Green
合成manual-only样本未含keywords，新增永久回归首先在原代码明确失败：KeyError('keywords')，1 failed。随后仅在原失败/降级/unanswerable分支之后加入缺键返回None的两行，保留其他诊断规则。
定向命令：uv run --frozen --no-sync pytest tests/unit/test_acceptance_contracts.py tests/unit/test_control_experiment.py tests/e2e/test_control_policy_e2e.py -q --tb=short
结果：90 passed，1项既有jieba/pkg_resources warning，14.59s，exit0。包含原带标签、正确拒答/降级、未知非通过和真实进程内JSON/SSE发布路径；不依赖真实模型。新增回归保留成功计数、原回答/12ms时延并将质量诊断记None/unknown。
Ruff check及format --check：scripts/run_acceptance.py、tests/unit/test_acceptance_contracts.py均通过。

## Scope and Review
critic/defender独立设计与实现复核均0 finding。没有改在线RAG、题目、manual、模型配置或默认。原已完成36槽实验不受本次后续工具改动影响。无前端改动；完整2587矩阵属于之前未改的生产源码，不因本两行冷路径工具兼容重复。
原始红/绿/Ruff日志见manual-labels-validation.tar.gz。
