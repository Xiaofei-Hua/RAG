# Design

## Hypothesis and Minimal Change

`core/intent/classifier.py::_keyword_classify` 的 chat_keywords 使用任意子串判断；默认 profile 的 `hi` 在 `Which`、`Chicago` 内成立。改为 ASCII 问候词使用 Unicode 单词边界；中文关键词保留现有子串语义。领域 RAG 关键词保持现状。关键词集合很小，复杂度仍为 O(K×Q)，新增正则开销远小于被正确触发的模型分类成本。

收益是消除错误的聊天捷径、使知识问题重新进入现有分类链；不承诺模型一定选择 RAG。正确检索可能比错误的普通聊天更慢，故质量与延迟分别报告。此修复不靠跳过核验提高性能。

## Experiment and Isolation

保留已启动的 48 题旧路由基线。先完成独立 batch 实验及留出评测，再应用此修复；随后只对受影响的公开开发问题做真实 HTTP 回归，复用相同模型和材料。批量实验已因未达预声明速度门槛而拒绝启用，后续路由回归固定 B=1。记录 route、sources、generation evidence、答案与耗时，不能把联合改动的指标宣传为单独批量收益。留出数据不参与本修复设计。

## Contracts and Tests

无状态或持久化变化，无新的失败路径；模型分类降级和请求预算照旧。单元 golden 固化 Which/Chicago/this/shipping 与独立 hi/hello/thanks/bye 的边界，以及中文回归。进程内 JSON/SSE 使用真实关键词分类和假模型确认英文实质问题不被快捷聊天截获。回滚为撤销此单文件修改。无前端及安全基线影响。
