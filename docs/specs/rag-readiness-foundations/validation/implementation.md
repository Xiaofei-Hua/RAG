# Implementation Validation

## Scope

A/B默认关闭实现，真实提示候选与盲留出尚未运行，未授予默认启用或3/4阶段资格。

## Red and Green

- typed初始23 failed/8 passed → 69 passed；提示33 failed/22 passed → 55 passed。
- 上传→混合检索、普通/SSE接口与三入口组合：129 passed。
- 完整unit/e2e/perf：2136 passed、6 skipped；7个依赖工具测试因子进程PATH缺uv失败。补齐PATH只重跑对应文件，16 passed。不是代码失败，也不隐藏初始结果。
- 独立实施评审v4：远山完整缺项文档、测试另一实体、未知所有格、最长已知主体、避免跨属性拼词，7项红失败→相关84 passed。
- legacy返回上界红1→typed 42 passed；自身所有格回归红2→相关76 passed。
- Ruff对当时12个改动文件通过；最后提交前复查。

## Real Retrieval

固定旧18题与19份原文经真实上传/本地BGE-M3+reranker/mixed retrieval。off与原on/v4-on独立进程/存储，全部原候选和支持信息归档。

原off：单位条件题8次检索仍weak；单方缺项题6次仍weak；等值与负值题虽然标记齐全，实际缺少另一方。
原on：已找回两方，17/18可进入生成；远山明确缺项原文被中间轻载字段阻断。保留该失败。
v4-on：18/18可进入生成，7道比较均2次检索，等值/负值/缺项所需来源均保留。检索可用不等于答案质量通过；英文原1次变2次的成本需在正式对照中计入。

本文件不把重测的旧题称为盲留出。真实提示文字与选臂协议保持冻结。
