# Tracking

独立[critic设计](critic.md)、[defender设计](defender.md)、[critic实施](critic-implementation.md)、[defender实施](defender-implementation.md)及[结果审计](results-audit.md)均保留当时的状态。下表记录实际提交与最终验证；Critical为0，High均closed。

| ID | Severity | Decision | Fix commit | Verification | Permanent regression | Status |
|---|---|---|---|---|---|---|
| F-01 | High | accepted；保留原始字节、严格模型归属/未知结构，结果落盘前核验共享RAG，失败清为null | `2a79c3e`, `1cc57bb`, `70cb3f7` | shape/unknown/共享失联红→79定向绿；critic后置1绿；最终1460 passed；75案结束证据独立核对 | `tests/unit/test_model_capacity_trace.py`, `tests/unit/test_qwen35_focused_critic.py`, `tests/unit/test_qwen35_shared.py`, `tests/e2e/test_qwen35_focused_critic_e2e.py`（`d8160d9`） | closed |
| F-02 | High | accepted；每步完整输入预算、精确65536、派发及结束180秒、冻结options/tools/policy | `70cb3f7` | 两条时钟反例及三种协议更改均红→绿；最终1460 passed | `tests/e2e/test_qwen35_focused_e2e.py`, `tests/e2e/test_qwen35_focused_critic_e2e.py` | closed |
| F-03 | Medium | accepted；同设备旧架次干扰、严格JSON常量拒绝、同基础场景跨长度配对 | `8b2f65d` | defender初始6 failed/15 passed→独立21 passed；75案配对与全部计数复核 | `tests/unit/test_qwen35_focused_defender.py`, `tests/fixtures/qwen35_focused_answers.json`, `tests/e2e/test_qwen35_focused_defender_e2e.py`（`d8160d9`） | closed |

实测代码和最终收尾代码仅共享后置检查有差异，详见critic实施报告与原始归档中的`validation/post-measurement-diff.patch`。75案原始分数未重写，最终执行器的后置HTTP开销不能追溯加入旧测量。4步摘要peak与尾采样有3–5MiB差异，本次以完整采样验证全部资源门槛；全局峰值不变。

最终完整矩阵：1460 passed、8 skipped、3项既有warning，109.75秒；七个运行数据库物理SHA相同，Ollama前后无驻留。首次矩阵在报告编辑期间触发BM25工作树变化保护，1459 passed/1 failed的原日志和子进程结果均保留；没有修改保护逻辑。
