# Critic Review — English Intent Boundaries

**Review target**: `requirements.md`, `design.md`, `tasks.md`
**Review date**: 2026-10-24
**Review mode**: 完整 critic；已复现路由缺陷的最小算法修复

## Summary

- Critical: 0
- High: 0
- Medium: 0
- Low: 0
- **Design gate: 可进入编码。** 执行时仍遵守设计顺序：先完成批量核验单变量对照，再应用本修复并做单独真实回归。

## Findings

无阻断发现。不存在必须借本次修改扩大为整体意图策略、改变领域词优先级或强制所有问题进入 RAG 的理由。

## Evidence and Scope

只读检查 `core/intent/classifier.py:120-137,200-211` 与本功能三段式规格。`_keyword_classify` 的确以 `kw in text` 判断聊天词，`aclassify` 在命中后直接返回，因而默认 `hi` 可以截获 `Which` / `Chicago` / `this` / `shipping`。修复为 ASCII 问候词的 Unicode 单词边界匹配会切断已定位路径，并让这些请求继续现有模型分类。无需调用真实模型即可确认该确定性根因。

同步 `classify` 当前直接走模型链；本方案只修已有关键词路径，不顺带给同步入口新增快捷逻辑。匹配关键词应当按普通字符串处理，使用转义后的字面量，保持现有 `query.lower()` 语义；没有新增关键词、prompt 或分类优先级。

## Accepted Decisions

- praise (non-blocking): 修复直接对应实际公开题暴露的子串误判，单文件边界足够，不增加路由框架或额外模型调用阶段。
- praise (non-blocking): 独立 `hi` / `hello` / `thanks` / `bye` 和中文问候保留；领域 RAG 词仍先于聊天词。这避免把一个英文词边界问题扩成全局问候策略变更。
- praise (non-blocking): 不承诺修复后模型必定选择 RAG；验收先证明错误快捷路由消失，再记录真实最终路由与证据。
- praise (non-blocking): 明确正确分类/检索可能比错误聊天更慢，收益按路由正确性、答案与证据衡量，延迟成本另报。
- praise (non-blocking): 保留旧路由批量 A/B 的完整实验边界，本修复在之后执行，不把联合变化的收益归因于批处理；留出题不参与规则构造。

## Required Verification Already in Design

| Contract | Verification |
|---|---|
| 英文词内部不触发问候 | Which / Chicago / this / shipping golden；进入模型分类而非直接 general_chat |
| 独立问候保留 | 大小写与标点边界、hi / hello / thanks / bye；中文既有案例 |
| HTTP 两种出口一致 | JSON / SSE 使用真实关键词判断和假模型，核对模型被调用及 route |
| 热路径降级不变 | 原模型分类/请求预算不变，复用对应回归；不把词边界未命中当分数 0 |
| 收益独立归因 | 同题同资料记录修复前后 route / sources / generation evidence / 答案 / 耗时 |
| Rollback | 撤销单文件实现修改；无状态或数据迁移 |

本次仅为设计批准，未修改实现、未跑模型或变更运行环境；实际缺陷关闭仍需永久回归、真实定向结果和提交记录。
