# QA v2 Infrastructure Interruption

36计划槽完整保留。r1/Tj/c1三题实际180秒预算终态，没有质量答案；r1/TjJ/c1进行中由主Agent在确认GPU不可用后中止，其已发出的HTTP尝试/实际耗时保留。后续槽未执行为None，不补0或判通过。原请求/响应采样、服务日志和独立ledger保留；未重新命名失败为成功。

Ollama日志19:51为CUDA0、33/33层；19:56:12 CUDA unknown error导致runner exit2，对应E开发r2/CR预热HTTP500。20:15:56加载报CUDA初始化失败，实际0/33层、模型/KV/计算图均在CPU。Windows nvidia-smi仍能读取5070Ti，WSL NVML报Generic operating system error。因此该QA不能用于判断judge策略质量/速度，原非judge字段虽正确也不能把CPU超时归因于代码。

先停止本任务隔离测量、记录现场，尝试仅重启Ollama服务；若需更广环境重启另记录。恢复后另命名完整重跑同一冻结36槽，两臂共同环境，不把原CPU失败删出历史。没有改变模型权重、业务默认开关或Qwen默认选择。
