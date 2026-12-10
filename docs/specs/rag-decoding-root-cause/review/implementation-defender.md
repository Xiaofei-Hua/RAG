# Implementation Defender — RAG Decoding Root Cause

**Date**: 2026-10-29
**Scope**: 只读临时 `run_decoding_root_probe.py`、`test_decoding_root_probe.py`、既有 raw observer 和本轮验证日志。未运行测试、模型或业务 helper，未修改生产、协议或 HEAD。

## Verdict

独立实施审查 **0 Critical / High / Medium / Low finding**。当前实现符合已冻结的单温度诊断，可按原隔离 namespace、串行执行及冻结安排运行 **24 生成＋6 预热**，不需要额外模型预检或重复生产矩阵。此结论只授实验资格，真实完整质量和收益仍待逐槽审阅。

| Contract | Direct review |
|---|---|
| 唯一因素与一次请求 | `run_decoding_root_probe.py:26` 深复制完整原 payload，仅 S 改 temperature；`:33` 直接一次 httpx stream，没有 SDK 或整槽重试。8 个 mode/case/arm 实际 MockTransport 请求断言完整 body 相等且原对象不变，manual 未进入发送内容。 |
| 60 秒 wall | `:90` 的 wait_for 包住发送、headers、完整流读取与关闭，使用协议 deadline；不是只约束无 chunk 的 read timeout。超时捕获为未完成，保存实际 elapsed 与已收 partial。 |
| 完整性与 None | `:94` 同时要求无错误、200、DONE、唯一 stop 和非空正文。空 stop 不通过；首正文与首 reasoning 分开，缺正文首到达和缺 usage 保持 None，reasoning 字符不当 token。UTF-8 分片由增量解码处理。 |
| 原始观测 | 复用 `qa_transport_probe.py:94` 的 AsyncTee，保留原字节文本、chunk 到达和取消/错误；旧 complete_body 含义不改，completion 另判。warmup 与生成分文件，原始记录可按串行顺序及完整 payload 对应槽位。 |
| 准备失败与计划 | `run_decoding_root_probe.py:104` 每场只发一次原 warmup；失败后四题全部写为 unexecuted_preparation_failure，elapsed、首正文、answer、complete 均 None，不生成重试。`:157` controller 逐场启动新进程并记录退出状态，六场顺序保留。 |

## Validation and Cross Review

已读 `data/eval/readiness-recovery-20261025/decoding-probe-local/`：`red.log` 为新模块未实现时 12 failed；`green.log` 为新 12＋旧 observer 31，共 **43 passed、1 既有 warning、3.51s**。`ruff-fix.log` 显示 1 import 项修正后无剩余问题，`ruff-format.log` 为两临时文件格式化。没有将旧生产矩阵冒称新探针验证。

新测试直接覆盖八个实际请求、分片 SSE、空 stop、超时无重试/partial 保留及准备失败四槽 None。无需为本次只读评审重复执行。设计 F-01 的完成率/全组可用分位口径不由此脚本自动裁决，后续全文审阅继续遵守已冻结规则；不能用 `complete=True` 替代语义通过。

本报告先完成独立判断；已将 0 finding 结论发给 critic 交叉。未增加门槛或扩大协议范围。
