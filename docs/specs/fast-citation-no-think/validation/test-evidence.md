# Test Evidence

## Implementation Gate

实现提交`db47353`，规格和独立设计许可先于实现，规格提交`ddd75b2`。所有命令在`/home/outsiderzz/Projects/RAG`执行，使用Python 3.13.5和冻结依赖；`PATH=/home/outsiderzz/.local/bin:$PATH`供测试子进程找到uv。模型实测与测试串行，无GPU争用。

```bash
uv run --frozen --no-sync pytest tests/unit/test_fast_citation_prompt.py \
  tests/e2e/test_control_policy_e2e.py tests/unit/test_control_experiment.py -q
```

`citation-red.log`：29 failed / 4 passed，涵盖缺少新规则/入口、旧合法引用误报及独立测量参数。第一版green为33 passed；修复越界编号不得回退匹配同名文件后，`citation-green-v2.log`为34 passed。原先既有文件名检查在未声明编号序列时保持不变。

```bash
uv run --frozen --no-sync pytest \
  tests/unit/test_fast_citation_prompt.py::test_out_of_range_index_cannot_match_a_filename -q
uv run --frozen --no-sync pytest tests/unit/test_fast_citation_prompt.py -k unusable -q
uv run --frozen --no-sync pytest tests/unit/test_fast_citation_prompt.py -k all_generation_entries -q
```

追加红证据分别为`index-boundary-red.log`的1 failed；`template-red.log`的1 failed/5 passed（格式说明符在真实渲染时失败）；`sync-scope-red-v2.log`的同步1 failed、async/stream 2 passed（独立评审发现scope装饰器移位）。`sync-scope-red.log`另含测试误用不存在的.closed属性，未当成有效业务失败证据；修正为公开snapshot()后才产生v2红结果。

```bash
uv run --frozen --no-sync pytest tests/unit/test_fast_citation_prompt.py \
  tests/unit/test_request_budget.py tests/e2e/test_control_policy_e2e.py \
  tests/unit/test_control_experiment.py -q
```

最终定向`citation-green-v3.log`：**53 passed，3.51s，exit 0**。包括同步/异步/SSE预算存在及退出关闭、首受检正文和单次生成成本、合法/越界/书名号/命名引用、模板回退、实际HTTP参数、PII与None/degraded。

## Full Backend Matrix

```bash
PATH=/home/outsiderzz/.local/bin:$PATH uv run --frozen --no-sync \
  pytest tests/unit/ tests/e2e/ tests/perf/ -q
```

首次`full-matrix.log`：1 failed、2076 passed、6 skipped、3 warnings；唯一失败是上述同步scope移位导致成本为None，不隐去失败。修复后`full-matrix-fixed.log`：**2077 passed，6 skipped，3 warnings，152.29s，exit 0**。warnings为SwigPyPacked、SwigPyObject与jieba/pkg_resources，退出时另有swigvarlink弃用提示；不称无告警。

本轮未改前端，不执行Playwright。Ruff使用本地缓存固定0.12.12，对改动Python文件执行format与check通过；`git diff --cached --check`通过。格式/规则提示golden在`tests/fixtures/fast_citation_prompt.json`，没有参考答案进入实际模型请求。

## Remaining Conditional Gate

以上证明实现与现有回归通过，不证明真实模型总能遵从引用规则。真实四臂/配对、独立质量审阅及默认提升后的测试将在实际完成后另行记录；当前两个Fast开关仍默认false。

## Development Prompt Revision

首版真实F虽恢复引用，但遗漏运行小时限定，按协议使用唯一一次通用提示修订。v4已获独立许可后，更新golden先产生`prompt-v2-red.log`的1 failed；只修改Fast专用规则末句，再运行`tests/unit/test_fast_citation_prompt.py tests/unit/test_domain_profile.py tests/e2e/test_control_policy_e2e.py -q`，`prompt-v2-green.log`为**64 passed，14.64s**。该定向结果不加到此前全量矩阵计数，最终默认裁决后再完成最终矩阵。
