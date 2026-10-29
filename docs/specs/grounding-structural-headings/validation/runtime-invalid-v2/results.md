# Runtime Invalid v2

冻结源e7eec4b、原36槽全部保留，本轮不作质量/延迟合格判定。矩阵期间隔离Ollama按默认5分钟卸载；随后先完成embedding/rerank导入，native预热重新加载时只offload23/33层，output层CPU。实际size_vram=4,586,816,256/modelsize=9,298,552,736，runner CPU约1606%。首个意图任务3次ReadTimeout及2次取消共5实际HTTP，无响应头；另1次native预热。无D2结果，不能把环境无效当作新机制质量失败。

停止已核对PID的控制器340598，正常清理场景进程，退出130。全部原始收据和两个独立审计保留，不与下一轮拼接。

## Recovery
仅隔离服务：空prompt、keep_alive=0卸载23/33旧runner，再在应用模型加载前空prompt预载qwen3.5:9b、keep_alive=1h。无生成tokens、无题干；请求单独记账。api/ps显示size=size_vram=8,649,499,264，native日志33/33全GPU，原权重/运行时/温度/预算未改。不是WSL GPU连接再次断开，也无需重启用户实例或主服务。

## Next
v3保持相同三轮36QA+6原短预热，只明确在第一场景前全GPU预载，并观察场景前后GPU驻留。若降为partial不授结果。冷启动/预载耗时单列，不算首正文优化收益。代码测试无需重跑，生产行为没有改动；默认仍false。
