# Local Validation

新validate_model_placement尚不存在时 test_engine_parallel_probe 收集ImportError（红）；最小参数化后与原mixed observer回归一起运行：`uv run --frozen --no-sync python -m pytest tests/integration/test_engine_parallel_probe.py tests/integration/test_mixed_load_probe.py -q` → 9 passed, 1.90s（绿），无模型监听的rag-tests namespace。
新测试验证两种真实槽/总context、每请求4096、不同但完整GPU驻留；错权重/降窗/部分GPU/无完整offload日志/实际槽数不符拒绝。旧native协议继续要求原精确驻留，原绝对到达/有效正文None/环境失效保留槽回归继续通过。Ruff format三个临时文件，check首轮一条import次序，经自动排序修复。业务源码与默认没有变更，不重复生产全矩阵。
外层服务工具仅拥有独立namespace当前进程组，结束卸载/关闭；实际全部观测走原API。工具源码及测试将首调用前归档。

实现复核指出API子进程另建进程组的回收缺口，已增加协作SIGTERM与直接子进程身份；新增取消回归，相关合计10 passed,1.79s。Ruff check最终通过。此问题来自实际复用进程结构，未增加泛化门禁。

单场环境错误向外层传播另做回归：新require_valid_scene不存在时1 failed（ImportError）、实现后相关11 passed,1.80s；明确区分scenarios.error与正常QA预算阻断，后者保留观察。
