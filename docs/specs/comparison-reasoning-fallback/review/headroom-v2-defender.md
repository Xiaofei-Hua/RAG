# Headroom v2 Results — Independent Defender

## Decision

独立核对 `validation/headroom-native-v2.json` 与 `data/eval/readiness-integration-20261106/reasoning-headroom-native-v2/results.json`：预定三槽，**实际仅尝试一次，在180s预算内没有正文并超时；后两槽未执行、结果None**。不能写成三次质量失败，也没有三次完整协议通过或退路接入资格。停止当前窗口/思考退路方向，不追加引擎探索。

本次只读结果、完整NDJSON、准备收据与冻结请求；未运行模型、测试或修改源码。

## Resources and Input

执行记录HEAD为 `9370e71de29a3f87d72cbadf896f42ebe1e9b2af`，协议source_head为 `c36ab74685330b08eb1bc0961868193f678fa488`。最初看到的是上一轮残留的部分8k驻留；本轮先卸载，再完成零输出预载。实际调用前后均记录context8192、同模型digest，size=size_vram=8816927360，符合本次全GPU驻留条件，不能再用v1的32/33准备失败描述本次H1。准备记录中的初始GPU进程只有隔离 `/ollama`，没有记录前次外部任务混行。

H1实际payload精确等于冻结H：完整原三源/messages、qwen3.5:9b、think=true、stream=true；options仅temperature0、top_p1、num_ctx8192、num_predict=-1，其余继承模型配置。未应用S删文或M定位提示。两入口debug-render均200，完整渲染文本相同，长度1757字符，结尾为相同assistant/think前缀；没有通过模板或sampling变化引入另一题。

## Slot Outcomes

| Slot | Execution | User content | Timing / terminal receipt |
|---|---|---|---|
| H1 | 一次真实请求，HTTP200后持续原生thinking流 | 空；首模型正文时间None | 180000.535ms到超时，TimeoutError；done=false，无完成原因/终结usage |
| H2 | 未调用 | None | None |
| H3 | 未调用 | None | None |

H1的14456条原生NDJSON均含非空thinking而无content；重组后与保存的reasoning一致，共67674字符。最后一条仍在07:27:06.954Z流出，对应07:24:06.961Z开始的请求。没有终结done记录或eval_count，usage保持None，不能将字符数当token，不能把尝试耗时称模型正常完成时间。

一次预算内未交付是明确的运行结果；没有最终正文可作完整语义通过判断。后两槽None表示未测，不能当0分或追加两次失败。也不能删除未测槽，以剩余样本制造“完整三轮”统计。

## Closure Boundary

扩大到本轮全GPU8192后，已尝试的一槽仍未在原180s预算交付答案，因此当前退路不具备进入产品的证据。该结果不证明所有thinking或所有窗口配置无效，也不把超时归因为某个尚未证实的唯一引擎缺陷；不需要为本次交付继续扩窗口、换引擎或追加轮次。

原v1的三None/零生成与T三次完整失败分别保留。本轮不是与历史T/B的同期性能对照，不能计算净收益，不能称受检API首段或默认资格。维持当前默认并收口这条无效探索，继续既定的默认false证据选择实现、最终矩阵及新冻结真实API验证；事实质量门槛保持不变。
