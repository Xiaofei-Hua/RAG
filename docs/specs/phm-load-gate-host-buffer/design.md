# Design

## Reproduction

`thinking-context-v1/backend-v034/execution-local-cache-v1/server.log`实际报告34/34层offload、CUDA0模型4717.38MiB、CUDA_Host模型545.62MiB、CUDA0 KV2048MiB，以及CUDA_Host计算320.07MiB。预热返回READY，但parse_load仅接受device以CPU开头的主机模型证据，抛出cpu_model_buffer_evidence_missing；正式0/15，原fatal/cleanup不修改。

## Change

只在主机model类别判断中增加精确设备名CUDA_Host。buffers仍保存CUDA_Host与545.62，不改名为CUDA0，不宣称全部物理权重驻GPU，physical_gpu_fraction仍为null。其余上下文、KV类型、GPU计算/模型/KV、GPU层数及进程/日志/权重身份判定不变。主机KV仍禁止。

## Verification and Rollback

从已保存真实日志抽取原始加载指标行作为永久fixture，保留其行号和完整原文SHA。新增一个单元回归：原CPU_Mapped假日志能通过，真实CUDA_Host日志也能通过并如实报告host缓冲区；先红后绿。既有进程内E2E和负控矩阵必须继续通过，缺host模型不可通过。只改一处表达式，不新增通用设备归类。修复前后无业务shared_state/热路径/公开接口变化，回滚该表达式即可恢复原门禁。

正式重启前保留原backend-registration，写独立amendment登记修复commit、fixture及新代码SHA；30案原题/顺序/采样/预算不变。失败预热不计作正式题重测。清理只操作经boot/PID/start_ticks/argv重新确认的自有daemon及load。
