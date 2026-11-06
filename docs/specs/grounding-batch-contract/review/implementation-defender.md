# Implementation Defender — Grounding Batch Contract

**Date**: 2026-11-06  
**Scope**: 设计 gate `63b79c6` 后的当前工作树；独立读取实现、测试与输入材料，未读取本次 critic，未运行模型或测试。

## Verdict

代码新增 findings **0**；支持按已冻结范围归档默认关闭实现并继续有限冷路径验证。此结论不表示 B4 质量或时延已经通过，也不授权默认启用。

## Evidence

- `agent/eval/judge.py:399–403`：开关默认 false，在构造时与实际模型端点一起固定；仅本地新批量契约启用。远端、关闭开关和单条尾批保留既有路径，SINGLE 与 BATCH 独立。
- `agent/eval/judge.py:684–723`：新分支读取 instruction-only `entail_single`，错误 profile 返回未知，不退回含未替换占位符的旧契约；旧分支文字由 `tests/fixtures/entail_batch_prompt.json` 的 legacy golden 固定。新提示保持资料与声明分隔、禁止其他声明充当证据。
- `agent/eval/judge.py:67–95,725–787`：新 schema 要求 id、严格布尔 supported 与字符串 rationale；按 id 回填，重复 id、非法类型、缺失/越界位置不冒充有效判定。缺失 rationale 保持 None，其余合法位置仍可用。同步/异步每批只调用既有 ask 一次，不增加逐条补判；既有 SDK 重试须在物理调用中照实计数。
- 新调用复用原 ask 的预算、失败与请求级绑定；未改共享 LLM、GroundingGuardrail 的 16 条上限、完整声明分母或发布链。异步取消不由新增分支吞掉；空/失败结果不转 false 或 0。
- 新单元测试覆盖本地/远端/关闭、构造后环境变化、同步/异步一次 HTTP、乱序/重复/非法 id、缺理由及 profile/绑定/HTTP/JSON 失败。进程内 JSON/SSE 用实际 judge/guardrail 回传完整与部分未知结果，检查后发布并保存同一正文。当前夹具已用实际换行提取声明列表。

## Validation Record

作者提供并保留：初始红 `9 failed / 10 passed`；实现单元 `90 passed`；组合 `174 passed / 4 failed` 的失败为新 E2E 夹具换行转义，修正后四项 JSON/SSE `4 passed`（3.04s）。本人静态确认该修正，不把失败日志改称通过。

只读全量日志 `/tmp/rag-batch-contract-matrix-20261106.log` 为 `2717 passed / 2 failed / 6 skipped / 3 warnings`（143.46s）。两失败测试隐含 CONTROL 关闭前提，却继承刚部署的 CONTROL=true；追加 diff 仅在这两项测试显式设置 `CONTROL_LLM_NO_THINK_ENABLED=false`，不改业务或预期断言，符合测试隔离。作者以外部 CONTROL=true 重跑完整 `test_control_call_policy.py`，报告 `43 passed`（2.17s）。保留原矩阵失败与该定向修复证据，不宣称原矩阵全绿。

## Input Labels — Separate Decision

独立核对 `judge-batch-input-review.json/md` 的全部 20 条文本和实际 context：原 8 条 hard true、零值错误关系 false 均成立；0 秒 = 0 毫秒，正确反向陈述来源是已有 rationale，不能伪称先前已受判通过。标题、纯引导语、断裂来源括注和无被否定事项的独立“不能”继续保留发送，manual-only 不等于 None/false。

**一处标签修正建议，主线已接受**：`legacy_ih2_06_c13` 应由 manual-only 改为 **false**。完整句前半“电池续航时长与负载功率直接相关”是可核查的因果断言；两份 context 只给特定负载的记录与其他负载未知，没有该一般关系。当前 `entail_single` 明确要求资料完整支持且不使用外部知识，因此整句不能判支持。理由应只指出这一缺依据部分，并承认后半无法判断同负载优劣正确；不删除或改写正文，也不误称电池物理关系本身为假。

修正后应为 **8 true / 2 false / 10 manual-only**。此为冷路径材料冻结前的有限标签裁决，不是代码缺陷或新增全优门槛，不阻挡本次实现修复。B1/B4 性能与事实误判仍须由尚未执行的同输入实验回答。
