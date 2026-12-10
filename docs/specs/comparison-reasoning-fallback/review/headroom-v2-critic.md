# Headroom v2 Critic

**Date**: 2026-11-06  
**Scope**: 冻结 `validation/headroom-native-v2.json` 与实际 H2 `results.json`/原始 NDJSON。只读核对并归档；未运行模型、测试、编译或业务函数，未改生产代码。

## Decision

**8k 思考不是本题在当前 180 秒预算内的可用回退。** 已执行首槽超时且无正文；后两槽停止未测，None 原样保留。原 4k 与本 8k 分支据此收束，不追加同向探针、不恢复 Thinking 默认。新增生产代码 findings 为 0；这里是实验候选不准入，不能把关闭实验误记为旧质量 finding 已修复。

## Direct Evidence

结果：`data/eval/readiness-integration-20261106/reasoning-headroom-native-v2/results.json`，运行 HEAD `9370e71de29a3f87d72cbadf896f42ebe1e9b2af`。

| Item | Independent observation |
|---|---|
| 输入 | 实际 payload 等于冻结 H；完整原题、三来源及 messages 不变，think=true、temperature=0、top_p=1、num_ctx=8192、num_predict=-1。native/OpenAI 的只读 rendered_template 相同。 |
| 驻留 | 重新预载后、生成前后 context_length 均为 8192，size 与 size_vram 均为 8816927360。开始时旧的部分 GPU 模型已卸载，不能与本次生成前状态混淆。 |
| H2-1 | HTTP200；180000.535 ms 时 TimeoutError；answer 为空、first_model_content_ms=None、done=false、finish_reason=None、usage=None。 |
| 原始流 | 14456 条 NDJSON 均为非空 thinking，无非空 content，无 done=true，也无 prompt_eval_count/eval_count；重构与结果文本相同。最后收到时间约 179993.067 ms，符合持续流直到总预算耗尽，不能称模型正常 stop 完成。 |
| H2-2 / H2-3 | result=None；未执行，不打 0 分，不称两个额外质量失败。 |

## Interpretation

全 GPU 的 8192 运行条件已达到，仍没有预算内可发布的正文，因此本题退路不成立；无需等待更多重复确认。没有终结 token 收据，不把流事件数或思考字符数冒充精确 token usage，也不新增 EOS、滑窗或引擎原因推断。

本轮是同一已暴露题的冷路径绝对可用性检验。它没有经过完整产品 API 发布核验，没有同期 B 配对，且 num_predict=-1 的派生上限随上下文变化；不声称性能净收益或新留出资格，也不外推所有思考模型/任务。原 4k 的既有 0/3 保持，原 H1 的 0 生成/3 None 保持。独立控制优化及证据选择的效果须由各自实测裁决。
