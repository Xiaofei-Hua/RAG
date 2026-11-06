# Preparation Failure

e890b97首场N1在真实QA之前停止。0.40.15启动及api/tags返回mkdir manifests-v2: read-only file system，原只读registry不能完成新版索引迁移；原16token预热返回HTTP500，模型未加载，8个QA槽全部未执行。outer require_valid_scene按设计停止，既有主服务不变。原observed/完整记录保留，不计作性能或质量失败，也不是成功调用。

最小环境修正：独立runtime/models内只复制原qwen3.5:9b的小manifest；blobs仍指向原只读挂载，给予该隔离服务索引迁移写权限，显式NOPRUNE避免试图清理共享blob。两臂相同准备，model/完整输入/8槽/标签/时序不变。没有已观察QA输出可供选择；另冻protocol-v2与新observed目录，从头完成原计划，不覆盖本次失败记录。

修正后的仅元数据预检（无推理）：api/version=0.40.15，api/tags只列qwen3.5:9b且digest仍6488c96fa5faab64bb65cbd30d4289e20e6130ef535a93ef9a49f42eda893ea7，api/ps为空。该服务随后退出。
