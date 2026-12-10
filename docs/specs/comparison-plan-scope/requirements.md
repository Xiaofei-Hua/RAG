# Requirements

## Need and Scope
表面问题是比较后的保修子问没有被回答；本次修复的本质是防止局部比较解析结果覆盖整个用户请求。独立 v2 留出 ih2_07 已复现：开启 typed comparison 后，原四个检索方面被替换为两个速度方面，保修义务消失。该题基线也未完整取得保修条款；本修复不声称一并修好原有召回或所有自然语言规划问题。

- REQ-001: WHEN typed comparison 不能确认覆盖完整原问题，planner SHALL 保留原 query_type、facets 和预算，不用局部对象/属性覆盖整题。
- REQ-002: WHEN 原问题完全属于既有明确双对象比较及其受支持表达要求，planner SHALL 保留已有 typed plan、双对象覆盖和缺失信号语义，不增加模型调用。
- REQ-003: WHEN 新资格检查不可用，系统 SHALL 沿既有安全降级，不将未知当作 0 分；本修复 SHALL NOT 启用任何默认关闭候选。
- REQ-004: WHEN 验证修复，测试 SHALL 包含真实失效的中英文附加子问、原已支持 golden 及进程内 API 路径；v2 失败记录 SHALL 保持原判。
