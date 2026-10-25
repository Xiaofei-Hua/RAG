# Test Evidence

## Scope and Environment

2026-10-25，WSL Ubuntu 24.04，Python 3.13.5，仓库`/home/outsiderzz/Projects/RAG`。业务与测量修订截至`62b4bca`；后续`b9c7ad6`只增加默认关闭和Fast测量范围测试。测试使用仓库fixture和MockTransport，不依赖真实Ollama/Milvus服务；真实模型实验独立运行，未与测试争用资源。无前端改动，不触发Playwright矩阵。

本文件记录实际运行结果；日志位于同目录，按`.gitignore`保留在本地。日志里的初次失败、夹具问题与环境问题没有被删除或改成成功。

## Red to Green

| Change | Red evidence | Green evidence | Implementation |
|---|---|---|---|
| 用途参数、实际HTTP、结构化链与回退 | `policy-red.log`：31 failed，缺少新helper | `policy-green-v2.log`：33 passed | `d437de8`；早期`policy-green.log`仍有14 failed/17 passed，原因是SSE夹具metadata/末尾空chunk，不当作green |
| 查询规划、原问题、请求状态和降级 | `planning-red.log`：24 failed/16 passed | `planning-green.log`：40 passed | `d437de8`，含golden、单元和进程内JSON/SSE |
| 完整五字段提示、请求尝试捕获与全尝试统计 | `refinement-red.log`：2 failed；另一次延迟统计红测试1 failed，工具输出保留于任务历史 | `refinement-green.log`：46 passed | `62b4bca`，格式修订不含题目答案/特例 |

测试后续扩展取消、额度到期、legacy也失败的路径。定向整合记录`final-targeted.log`为108 passed，随后执行完整矩阵。新增默认关闭门禁直接固化真实实验的发布决定，不修改业务逻辑。

## Final Matrix

以下命令从仓库根执行；`PATH`加入uv目录，使测试里的uv子进程能找到同一工具。

```bash
PATH=/home/outsiderzz/.local/bin:$PATH uv run --frozen --no-sync \
  pytest tests/unit/ tests/e2e/ tests/perf/ -q
```

结果：**2046 passed，6 skipped，3 warnings，127.81s，exit 0**，见`full-matrix-final.log`。warnings为第三方SwigPyPacked、SwigPyObject和jieba/pkg_resources；进程退出时另有swigvarlink弃用提示。没有将结果称为无告警。

首次完整运行`full-matrix.log`为2036 passed、7 failed、6 skipped、3 warnings；7条均在`test_ci_dependency_routing.py`的子进程找不到uv。补运行环境PATH后完整重跑通过，没有为此修改业务代码。

最后新增默认关闭门禁后的定向验证：

```bash
uv run --frozen --no-sync pytest \
  tests/unit/test_control_call_policy.py tests/unit/test_query_planning.py -q
```

结果：**64 passed，2.09s，exit 0**，见`default-gates.log`。测试明确删除新策略环境变量后，intent/grade/Fast保留原模型，联合规划仍走原Agent。

最后新增Fast测量范围门禁后的定向验证：

```bash
uv run --frozen --no-sync pytest tests/unit/test_control_experiment.py -q
```

结果：**5 passed，1.76s，exit 0**，见`measurement-gates.log`。在服务启动前拦截，验证独立acceptance runtime、candidate funnel关闭、F开启且T关闭；不启动实际服务。这两次定向结果不累加成一次完整矩阵数量。此后没有业务或测试逻辑修改。

## Lint and Formatting

使用已缓存固定Ruff 0.12.12，不改依赖或lock文件。对本任务全部19个Python文件执行：

```bash
uv run --frozen --no-sync --offline --with ruff==0.12.12 ruff check <changed-python-files>
uv run --frozen --no-sync --offline --with ruff==0.12.12 ruff format --check <changed-python-files>
git diff --check
```

`lint-final.log`保存展开后的完整文件清单与命令：All checks passed；19 files already formatted；三项exit 0。先前review Markdown行尾空格已清理，未改评审结论。

## Permanent Contracts and Real Evidence

- `tests/unit/test_control_call_policy.py`：真实ChatOpenAI序列化、四种调用方式的参数与400回退、用途/提供方/预算隔离、取消不回退、分类/grade不可用不为0、默认关闭。
- `tests/unit/test_query_planning.py`：改写查询和原问题分离、严格资格与旧捷径优先级、并发/新轮状态、五字段golden、分类失败降级、默认关闭。
- `tests/e2e/test_direct_retrieval_e2e.py`：进程内JSON/SSE规划贯通。
- `tests/e2e/test_control_policy_e2e.py`：进程内Fast JSON/SSE实际参数、检查与PII；Thinking参数和grade/grounding边界。
- `tests/unit/test_control_experiment.py`：独立因子、SSE首受检正文和收据会话、无响应/非JSON尝试、缺正文/失败统计、Fast测量范围。
- 真实模型结果、质量判定与未通过候选的停测决定见[results](../results.md)和[compact measurements](summary.json)。模拟HTTP异常回归不冒称真实服务已经出现过这些异常；在线judge与逐题语义审阅分别记录。
