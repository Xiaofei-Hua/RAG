# Reasoning Fallback Results

## T at 4096
三次完整HTTP200/stop/DONE，均实际思考；全题0/3，T1/T3遗漏85Pa且续写伪对话，T2正文为空、首正文时间None。完成时间38.824/84.926/38.843s。退路未合格，默认不改。

T2的6823个非空纯思考SSE事件与采样flush源码支持越4096窗口的token下界；T1/T3无精确输入token数，不能等同归因。旧max_completion_tokens并非native实际4096输出硬上限。完整raw/metadata在validation/cold-results/raw.tar.gz。后续S选择与H容量为不同假说，不追溯改判此失败。

## H Preparation
原生与OAI debug渲染相同，但8k预载只32/33 GPU，size8933014464/vram6445453312。按协议未执行任何生成，三槽None，不是质量FAIL。同期另一任务占用GPU，不能据此断言本机独占时8k放不下。保留原实验目录；未来在空闲环境必须另建冻结运行，不覆盖本次缺测。

## H2 Native 8192 — Closed as Unavailable Fallback

冻结协议 `validation/headroom-native-v2.json`；实际结果为 `data/eval/readiness-integration-20261106/reasoning-headroom-native-v2/results.json`，运行 HEAD `9370e71de29a3f87d72cbadf896f42ebe1e9b2af`。本次已重新预载；生成前后均为 context_length=8192、size=size_vram=8816927360，不能再用 H1 的部分 GPU 驻留解释本次结果。实际 payload 与冻结 H 完全一致，native/OpenAI 只读模板渲染相同。

首槽 HTTP200，实际 think=true，但持续思考至 180000.535 ms 后 TimeoutError，正文为空、首正文时间 None、done=false、finish_reason/usage=None。原始 NDJSON 的 14456 条均有 thinking、无非空 content，无终结 done 或原生 token usage；流重构与落盘正文/思考一致。该事件数和字符数不冒充 provider token 计数，也不据此增加引擎故障归因。后两槽 result=None，表示停止后未测；结论是 **1 次尝试在预算内未交付，2 槽未测**，不是三次质量失败或三次完成。

**8k 思考在本题完整三来源、当前模型/参数及 180 秒预算下不是可用回退。** 与原 4k 的 0/3 完整失败一起，收束这条 4k/8k 思考回退实验方向，不追加轮次、不启用 Thinking 默认。此结论不外推所有模型、任务或更大上下文，也不是端到端 API/留出/性能对照。S/生产证据选择仍作为独立机制验证，不因本次失败改判其结果。独立复核见 `review/headroom-v2-critic.md`。
