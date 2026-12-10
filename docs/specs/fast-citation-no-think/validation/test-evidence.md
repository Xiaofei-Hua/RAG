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

## Conditional Gate Outcome

以上单元回归不证明模型总能遵从提示。两版四臂开发初测与三轮开发集诊断已经完成；真实质量门槛未通过，两个Fast开关继续默认false，未实施条件性默认值改动。12题留出推广验证未启动，详情见[results](results.md)。

## Development Prompt Revision

首版真实F虽恢复引用，但遗漏运行小时限定，按协议使用唯一一次通用提示修订。v4已获独立许可后，更新golden先产生`prompt-v2-red.log`的1 failed；只修改Fast专用规则末句，再运行`tests/unit/test_fast_citation_prompt.py tests/unit/test_domain_profile.py tests/e2e/test_control_policy_e2e.py -q`，`prompt-v2-green.log`为**64 passed，14.64s**。该定向结果不加到此前全量矩阵计数，最终默认裁决后再完成最终矩阵。

## Final Matrix and Formatting

在全部真实计时结束后，按上面的完整后端命令重新执行最终代码：`full-matrix-final.log`为**2077 passed、6 skipped、3 warnings、152.38s、exit 0**。告警类别与前次相同，另有退出时swigvarlink弃用提示；不重复叠加通过数量。本轮仍无前端改动，无Playwright适用项。

对相对`0df4d53`的8个改动Python文件执行`uv run --frozen --no-sync --offline --with ruff==0.12.12 ruff check <files>`及`ruff format --check <files>`，`ruff-final.log`记录**All checks passed / 8 files already formatted**。模型质量未通过与软件测试通过分别报告，不用测试数量替代效果验收。

## Real Model Evidence

两版四臂各24次，加3对AF/FA/AF在单/四并发的72次开发集诊断，总120次实际HTTP生成。均完成、有受检正文、每请求1次模型生成；P/C/T关闭、Fast两个因子独立传递。F诊断引用36/36正确，比较完整性6次失败，整体完整性30/36；默认保持关闭。关键词对6次正确拒答给false，完整性遗漏却给true，原判定未改写。真实原文和统计已归档，不调用未用的6条留出题。详见[results](results.md)与两份独立结果评审。
