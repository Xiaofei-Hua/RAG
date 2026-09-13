# Design

## Reproduction and Minimal Change

2026-09-13 首轮完整回归新增两条 correction memory，以及来源为该轮 pytest tmp small.md 的一条 parent 记录，发生在模型测量结束之后；因此不是仅由 WAL checkpoint 引起的物理差异。两个默认参数在模块 import 时绑定字符串，忽略 conftest 对模块级 DEFAULT_DB_PATH 的重定向。MemoryStore 已复现写入；EscalationManager 使用同一写法，必须先用独立反例确认后才能修。

仅把这两个构造函数的默认参数改为 None，并在值为 None 时读取当前模块属性；显式路径、schema、业务内容、锁、降级、shared_state 与生产默认地址均不变。不顺带改其他 store。Markdown 对应用例增加现有 tmp_data_dir fixture，不把全部 pytest 用例自动重定向。

## Validation

单元在独立 tmp cwd 将模块路径指到另一个绝对 tmp 路径，分别验证默认路径与显式路径；旧实现即使失败也只会写临时目录。进程内 E2E 使用 client fixture，另切 tmp caller cwd，实际 POST correction 与 GET pending escalations，断言 memory/feedback/escalation 同写 fixture 数据库且 caller/data 不存在。现有小文档解析用例继续验证不加载 embedding。

先红、独立 critic/defender 设计准入、最小修复、定向绿，再做第二轮完整 unit/e2e/perf。第一轮日志及污染事实保留，第二轮使用新文件名；追加逻辑 snapshot 与物理 SHA，禁止用 SQLite 只读连接产生的 checkpoint 差异冒称业务写入。原 runtime 数据保留，不删除无法还原的历史行。

## Scope and Rollback

新改动不在冻结模型任务/评分脚本内；正常部署未重定向 DEFAULT_DB_PATH，解析结果相同，不需要重跑已完成模型矩阵。仍注明模型测量在该构造修复前，工程验证在修复后。不改变模型推荐分数、提示、工具 schema 或超时。回滚仅撤销构造参数与该测试 fixture 改动；独立评审归档 review/。
