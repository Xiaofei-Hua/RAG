<!-- RAG_LLM_PR -->

# Delivery Stages

Qwen3.5 9B在64K可分配窗口下可能跳过工具、错用过期手册或错误引用。本变更新增配对长输入与实际Ollama工具协议测试，分别保存事实、引用、流程和资源证据；本机75案表明单次检索较强，三步自主链尚未通过验收。代码、语料、报告与运行证据均在RAG；无前端或其他组件源码改动。

Issue：未创建远端issue；本次用户确认需求为实施来源。Spec：[requirements](requirements.md)、[design](design.md)、[tasks](tasks.md)、[tracking](review/tracking.md)。无生产HTTP/shared_state/prompt公共契约破坏性变更，无新增依赖。

## Local Commit Series

以下stage顺序依赖；每个代码stage非机械变更不超过800行、实现文件不超过500行。没有创建远端PR或推送。

| Stage | Commit | Scope / changed lines |
|---|---|---|
| 配对语料/评分 | `8b2f65d` | 267行实现、golden与单元，共467行 |
| 原始流/未知结构 | `2a79c3e` | 后端与永久负控，151新增/7删除 |
| 共享RAG证明 | `1cc57bb` | 32行实现与负控，共75行 |
| 冻结执行器 | `70cb3f7` | 473行实现与进程内E2E，共600行 |
| 独立生命周期/工具回归 | `d8160d9` | 480行永久测试 |
| 文档与原始证据 | 后续docs提交 | 本spec、独立评审、中文报告、逐文件SHA及机械归档 |

## Validation

工作目录：`/home/outsiderzz/Projects/PHM-integration/RAG`。最终Python 3.11环境与现有frozen锁文件：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
OPENAI_BASE_URL=http://127.0.0.1:9/v1 \
PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH \
uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ \
  -q -o faulthandler_timeout=45
# 1460 passed, 8 skipped, 3 existing warnings; 109.75 s

uv run --frozen --with ruff==0.6.9 ruff check \
  scripts/model_capacity/backend.py scripts/model_capacity/focused*.py \
  tests/unit/test_qwen35_*.py tests/unit/test_model_capacity_trace.py \
  tests/e2e/test_qwen35_*.py
uv run --frozen --with ruff==0.6.9 ruff format --check \
  scripts/model_capacity/backend.py scripts/model_capacity/focused*.py \
  tests/unit/test_qwen35_*.py tests/unit/test_model_capacity_trace.py \
  tests/e2e/test_qwen35_*.py
# Both passed; 12 files formatted
```

完整模型复跑命令及参数见[中文结果报告](../../research/qwen35-9b-64k-focused.md)。79条定向回归、critic/defender各轮红绿和最终完整矩阵日志均保存在[evidence archive](../../research/artifacts/qwen35-9b-focused-evidence.tar.gz)的`qwen35-9b-focused-v1/validation/`。第一次全矩阵1459通过/1失败因运行期报告编辑触发既有工作树保护；冻结后重跑全绿，两次日志都保留。七个主数据库物理SHA前后相同。

新功能首次红为缺模块collection error；真实断言红另包括raw trace三个失败、critic时钟/未知状态/协议冻结/共享失联、defender严格JSON与旧架次六个失败。初版同名单元/E2E引发的collection mismatch单独保留，不冒充业务断言红。没有前端改动，故本轮无需重新运行Playwright。

## Spec Gate

- [x] 三段式REQ及任务回指已完成。
- [x] 单元、进程内E2E、golden、红绿与最终完整矩阵齐备。
- [x] 冷路径不可用维持null，身份/预算失效停止后续派发；无业务热路径或shared_state变化。
- [x] 独立critic/defender与实际提交/回归tracking闭环，Critical/High无剩余阻断。
- [x] 75案全部保留，模拟工具与既有PHM live证据分开；不以格式诊断放宽主分数。
- [x] 自有模型/RAG清理已验证，系统Ollama及原始工作区保留；其他组件clean。

回滚可撤回本系列冷路径脚本与文档，无数据迁移。逐步共享后置检查属于测量后收尾补丁，原始快照和差异随归档保留；最终源码的额外检查耗时没有套用到旧成绩。
