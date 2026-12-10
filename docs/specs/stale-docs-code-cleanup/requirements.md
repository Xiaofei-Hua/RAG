# Requirements

## Problem

表面需求是清理过时文档与代码；本质需求是让开发者按当前说明运行、测试和维护系统，
减少错误入口、旧架构说明与无效代码造成的排障成本。本批不改变检索/生成算法或默认实验策略。
用户于 2026-11-06 明确确认：修正文档与实现不一致之处、修复旧调用，仅删除确认无用途的残留，
保留历史实验记录及已有未提交改动。

## Scope

当前根/测试规范、README、技能说明及其过时 docstring、工具安装说明、CI 后端测试调用；核实后清理
`tests/unit/test_skills.py` 无效的 marker 探测与未使用 import、已被忽略的 `core/.DS_Store`。
保留兼容入口、feature flag 回滚、热路径降级和历史 spec/benchmark 原始记录。
依赖版本、锁文件、数据模型、接口、提示词正文、评分和模型调用预算不在本批改动范围。

## Acceptance

- **REQ-001**: WHEN 开发者阅读当前操作与工程文档，THE SYSTEM SHALL 提供与源码、项目配置和 CI 一致的模型默认值、工具状态、命令及触发方式，并区分现状和目标。
- **REQ-002**: WHEN 后端 CI 已完成显式依赖安装，THE SYSTEM SHALL 以 frozen/no-sync 方式执行其测试和启动命令，复用已准备的依赖环境。
- **REQ-003**: WHEN 清理旧代码与说明，THE SYSTEM SHALL 仅移除无执行作用的片段或无业务用途的产物，保留兼容/降级路径及公开调用契约。
- **REQ-004**: WHEN 交付清理结果，THE SYSTEM SHALL 提供独立 critic/defender 评审、针对旧 CI 调用的红绿证据和单元/进程内 E2E 测试结果，并保留其他工作中的修改。
