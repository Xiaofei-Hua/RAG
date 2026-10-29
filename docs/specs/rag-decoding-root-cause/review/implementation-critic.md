# Implementation Critic — Decoding Diagnostic Probe

**Date**: 2026-10-29
**Scope**: 临时`tests/integration/run_decoding_root_probe.py`、`test_decoding_root_probe.py`及复用observer；只读实施和日志，不执行模型、测试或预检。

## Verdict

**0 Critical / 0 High / 0 Medium / 0 Low；无实际实施阻断，可冻结后执行既定24生成及6预热。** 这只是探针实施准入，真实质量和路线选择仍须按已修订设计逐槽审阅。

**praise (non-blocking)**：观察器将传输完成、正文存在与人工质量分开，真实wall timeout覆盖完整请求；没有把HTTP 200或空stop误记为有效答案，也未通过重试替换失败。

## Verified Behavior

| Boundary | Read-only verification |
|---|---|
| Unique temperature change | `payload_for:26–30`深复制仅`actual_payload`，S只替换temperature；manual/expected_tools不进入请求，原case不被修改。8个case/arm实际MockTransport请求断言完整对象相等及恰好1次。 |
| Real wall deadline / no retry | `measure:73–92`以`asyncio.wait_for`包住打开HTTP、状态检查和整个流消费；不是靠每个chunk重置的read timeout。`async with`在超时退出时关闭流；调用链没有SDK或重试循环。Event挂起测试验证TimeoutError、已收到reasoning保留、实际耗时>0且只有1个请求。 |
| UTF-8 and SSE | 增量UTF-8 decoder跨字节块解码，换行缓存完整事件；reasoning/content分开，首正文只由非空content产生。逐字节中文SSE回归覆盖分片边界，raw observer先保留字节再统一解码，partial原始体没有丢掉。 |
| Completion | `measure:94–100`同时要求无error、200、DONE、唯一stop及非空正文。空正文即使stop/DONE也complete=false、first_body_ms=None；finish缺失或截断不通过。usage缺失保持None，字符数不冒充token。 |
| Preparation failure | warmup单独记录。其HTTP/超时失败后不发任何该场题目请求，四个原case均落盘为unexecuted_preparation_failure，elapsed/first_body/answer/complete保持None；已有mock验证只出现native warmup请求。 |
| Schedule and receipts | controller顺序等待每个新Python进程；六场均按冻结case顺序，24逻辑槽及6预热不变。warmup和生成HTTP分文件，逐槽即时保存结果，manual_quality始终留给实审，不由complete布尔推定。原observer complete_body保留原值。 |

现协议固定60秒，worker生成读取该值，warmup亦为60秒；使用`trust_env=False`避免既有代理混入。所有调用仍在主线已安排的同隔离namespace执行，模型正文时间没有被命名为应用受检正文。完整原始响应、失败、模式及轮次保留，足以按设计的全6槽/同题3槽口径裁决，未增加新准入条件。

## Evidence

证据目录：`data/eval/readiness-recovery-20261025/decoding-probe-local/`。

- `red.log`：12 failed，均为新探针模块尚未实现；未声称它们是旧生产模型的语义反证。
- `green.log`：43 passed、1既有jieba warning、3.51s，包含新12项及原observer31项。
- `ruff-fix.log`：1项已修、0 remaining；`ruff-format.log`：2个临时文件格式化完成。独立复读最终文件未见与通过测试契约冲突的功能变化。

本次未重跑任何检查。下一步直接按冻结24槽执行并实审全部正文；6/6质量、逐题不退步、完成率与缺测分位边界仍沿设计，不预授默认、留出或第3/4步。
