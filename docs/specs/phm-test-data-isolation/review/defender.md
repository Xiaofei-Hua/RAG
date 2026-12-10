# Defender Review — PHM Test Data Isolation

**Date**: 2026-09-13。
**Target**: 本功能三段式规格、`review/critic.md`、两个构造函数、既有路径 fixture、小文档用例及持久化红绿/完整矩阵证据。
**Mode**: 独立只读设计及实现闭环评审；未执行测试、模型或服务，未打开运行 SQLite，未修改业务或测试代码。仅解析已存 JSON、读取源码/日志并计算所选文件 SHA，只写本报告。

## Decision

**最小修复的有界实现复核通过，余留 Critical/High 代码阻断为 0。** F-01/F-02 均已落实接受的方案，永久回归已有定向绿和第二轮完整矩阵证据。当前五个修复/回归文件的 SHA 均匹配第二轮执行记录，全量 stdout SHA 也与结果记录一致。

状态为 **accepted，修复与验证已核对，open 待 fix commit/tracking 回填**；本 reviewer 不提前以 closed 代替提交闭环。第二轮 1403 passed、8 skipped、3 个既有 warnings；七个主库物理 SHA 相同，可读取 SQL 表的逻辑摘要相同。Milvus 的逻辑摘要为 unavailable，仅接受物理一致证据，详见末节。无需重跑模型的结论保持。

## Design Admission (Historical)

以下为实施前已归档的五步裁决及证据，保留红绿时序；其中“等待修复/验证”的状态由末节实施复核更新。

**设计准入通过，剩余设计 Critical/High 阻断为 0。** F-01/F-02 的事实与触发路径均成立，当前设计已给出足够小且可验证的修复。两个构造函数已有各自红反例，满足不能只凭相似代码扩修的要求；可以实施 `None` 默认参数、构造时 `is None` 解析模块属性，以及小文档测试增加现有 `tmp_data_dir`。

这不是实现或合并验收。两项 High 均保持 **open**，等待修复、定向绿、完整矩阵的数据密封对照、永久回归与 commit/tracking。无需为现有授权重新确认，也无需在这个最小修复范围内重跑模型矩阵。

## Verdict Table

| Finding | Severity | Decision | Independent basis | Accepted design |
|---|---|---|---|---|
| F-01 | High | accepted | `agent/memory/store.py:19`、`agent/feedback/escalation.py:18` 的函数默认值在定义时绑定；`tests/conftest.py:139` 的后续模块属性重定向无法改变它。两个默认路径及真实 HTTP 共享路径均有隔离红证据。 | `design.md:7`、`:11`、`:13` |
| F-02 | High | accepted | `tests/unit/test_rag_core_correctness.py:37` 没有 `tmp_data_dir`；`documents/markdown_parser.py:926` 仍创建并写父存储，输入 tmp_path 不能约束输出库。 | `design.md:7`、`:11`、`:13` |

## F-01 — Dynamic Default Path

1. **Fact**：两个默认实参都是原始 `DEFAULT_DB_PATH` 字符串。`tests/conftest.py:139`–`:150` 重定向三个共享 store 的模块属性，`:204`–`:212` 关闭并清空单例，但新建 MemoryStore/EscalationManager 仍收到原默认值。FeedbackCollector 已使用动态默认解析，见 `agent/feedback/collector.py:18`–`:23`，因此三个声称共享存储的对象可分流。
2. **Reachability**：`api/routers/feedback.py:57` 先写 collector，`:60`–`:69` 再写 correction memory，失败也可只记录 warning；HTTP 200 不能证明两个表同库。pending 路由 `:99`–`:105` 会真正初始化 EscalationManager。新 E2E 保留真实 store，检查三个对象路径和实际表行数；红日志验证该分流实际可达。单元两个默认路径分别失败，显式路径两个正控通过。
3. **Cost and impact**：两处很小的构造修正恢复已有持久化契约，成本低于测试污染运行数据的影响，接受修复。首轮“断言通过但新增 correction”已说明只看测试计数不足。
4. **Scope**：直接属于 REQ-001/003/004，不触及 schema、锁、业务记忆、反馈内容、shared_state、评分或降级语义。既有对象也不应因模块属性后来改变而迁移。
5. **Alternative**：全局 autouse 重定向、替换真实 store 为 fake 或直接 patch 实例 `_db_path` 都不能等价修复构造路径，还会隐藏真实 HTTP 边界。接受现有 `if db_path is None` 方案；不用 `db_path or DEFAULT_DB_PATH` 改变显式空值语义，不顺带修改 collector 或兄弟 store。

**Verdict**：accepted；设计已采纳，状态 open。新 E2E 的 SQLite 验证连接已改用 `contextlib.closing`，并核对 feedback=1、agent_memory=1、escalations=0，资源收尾与共享库验证均在测试范围内。

## F-02 — Parent Store Fixture

1. **Fact**：小文档用例只临时化 small.md 和禁止 embedding 加载。解析器在分流大小文档前获取真实 parent store，并通过 `documents/markdown_parser.py:930`–`:944` 保存带来源的父文档。
2. **Reachability**：`parent-path-red-v2.log` 在独立临时 cwd 下运行原用例，解析与 embedding 断言通过，新增路径断言失败：实际库落在 `/tmp/rag-phm-parent-red-…/data/parent_store.db`，而非用例 tmp_path。首轮污染审计还保留对应 pytest small.md 来源行。这不是仅凭数据库 SHA 不同推断业务写入。
3. **Cost and impact**：增加一个既有 fixture 即可阻止测试内容混入父索引，修复成本极低，接受 High 问题。
4. **Scope**：属于 REQ-002/004。`documents/parent_store.py:50`–`:53` 已动态读取默认路径；`tests/conftest.py:151`–`:154` 和 `:213`–`:215` 已负责重定向与单例清理，业务实现无须更改。
5. **Alternative**：mock 掉 parent store 会降低真实解析路径的覆盖；全局重定向扩大影响。现有 fixture 是足够小的方案，保留原解析结果、embedding 未加载和实际父存储路径断言。

**Verdict**：accepted；状态 open，等待 fixture 修正后的绿与全量数据对照。

## Observed Evidence

以下为读取主 Agent 已持久化的日志与 JSON，不是本 reviewer 重新执行的结果。路径前缀均为 `data/phm_system_eval/live-v1/validation/`。

| Artifact | Independently read result | Interpretation |
|---|---|---|
| `backend-full.log` / `backend-result.json` | 1398 passed、8 skipped、3 warnings；exit 0；运行库未保持相等 | 第一轮断言通过，测试密封性失败，必须保留该事实 |
| `store-path-red.log` | 3 failed、2 passed，4.18s | Memory/Escalation 默认路径与真实 HTTP 共享路径各红；显式路径正控各绿 |
| `parent-path-red-v2.log` | 1 failed、2 warnings，6.44s | 实际父存储路径断言失败；红失败原因不是 warning |
| `parent-path-red.log` | 选错测试类，未运行用例 | 不计入红证据，不替换或伪造 |
| `persistence-fix/first-test-write-audit.json` | 一条 parent 来源元数据、两条 correction 的 ID/时间及前后 SHA、修复前源码 SHA | 保留已发生写入；不删除历史行制造相等 |

两个 store 红测试各自切到临时 caller cwd，模块属性另指一个绝对临时路径；旧构造即使失败也只写临时 caller。父存储红日志的实际路径同样在独立临时 cwd。没有以再次污染运行库为代价复现。

审计时 SHA256：

- `store-path-red.log`：`da6903f2fb37c4361f2204dcf675464800f13d18509aebc08d7aecd77812bf81`。
- `parent-path-red-v2.log`：`dee175f1e845695126bc7facad8e372bb54daf03235031900ca4cbb7d61a55a8`。
- `first-test-write-audit.json`：`62b75dc2855f8f1785b0a7818de58f15601854da5862349fd25fb552fe095cc4`。

## Model Measurement Boundary

最后一组 `run-4b-128k/completion-audit.json` 记录模型矩阵完成于 **06:10:23.648931 UTC**；首轮后端测试开始于 **06:18:02.127182 UTC**，结束于 **06:20:04.701137 UTC**。污染审计的三条新行时间落在该测试阶段。该时序支持“本轮写入发生在模型测量之后”，不能倒推原先数据库从未有过任何历史内容。

拟议改动只改变构造时读取默认路径的时点，未重定向模块属性的正常运行仍解析到同一 `./data/agent_memory.db`；父存储仅修测试 fixture。冻结任务、提示、评分脚本、工具 schema、deadline 和原始 provider/session/bridge 记录不变，因此 **无需重跑或重评分既有模型矩阵**。交付须明确：模型测量采用修复前构造代码，最终工程验证采用修复后代码；不能宣称两阶段整个工作树逐字相同。

## Original Verification Plan

定向绿后完成新的 unit/e2e/perf 矩阵，并使用新持久日志名保存命令、退出状态和运行数据前后物理 SHA、逻辑快照及 WAL/SHM 状态。逻辑检查也须避免将检查工具自身的 checkpoint 影响混为业务新增行。第二轮应从保留首轮写入的现状建立基线，不清除已记录的三行。若发现其他具体写入，再按其反例处理，不预防性扩展本补丁。

设计准入阶段无范围外新问题，无需转 backlog。当时尚未验证绿矩阵、数据不变、最终归档或提交；以下按实际后续证据更新，不能因设计准入而标 closed。

## Implementation Verification — 2026-09-13

### Minimal Diff and Permanent Regression

独立读取当前 diff：`agent/memory/store.py:19`–`:21` 与 `agent/feedback/escalation.py:18`–`:20` 都仅将默认实参改为 `str | None = None`，随后在 `db_path is None` 时读取当前 `DEFAULT_DB_PATH`。非 None 实参原样进入 `_db_path`/连接；没有用 truthiness 覆盖显式空值，也没有改后续 schema、锁或业务逻辑。

`tests/unit/test_rag_core_correctness.py:37`–`:56` 仅给既有小文档用例补 `tmp_data_dir` 和真实父存储路径断言，原“不加载 embedding”和解析结果断言仍在。没有更改 ParentStore、MarkdownParser 或增加全局 autouse。

`tests/unit/test_store_default_paths.py` 的两类默认路径及显式路径四项永久回归仍在，构造连接都 finally close。`tests/e2e/test_store_path_sealing.py` 仍使用实际 correction POST、pending GET、三个真实 store 的共享路径以及 SQLite 行数检查；校验连接使用 `closing`，没有用 mock 路径掩盖原分流。当前两处业务文件及三个测试文件，共五项 SHA 全部与 `backend-v2-result.json.persistence_fix_sha256` 相同。

### Red to Green

修复前 `store-path-red.log` 的 3 failed / 2 passed 与 `parent-path-red-v2.log` 的 1 failed 已在上文核验；选错类的 v1 日志仍不计为红。修复后 `store-parent-path-green.log` 为 **6 passed / 2 warnings，7.49s**：四个构造用例、真实 HTTP 共享库用例及既有小文档用例全部通过。五个新增用例与完整矩阵从 1398 到 1403 的增量一致。

`backend-v2-invocation.json`/`backend-v2-result.json` 保存的完整矩阵命令为：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=45
```

执行工作区为 `/home/outsiderzz/Projects/PHM-integration/RAG`。运行时间 **06:36:20.102136–06:38:10.875749 UTC**，exit 0；`backend-full-v2.log` 为 **1403 passed、8 skipped、3 warnings，107.67s**，外层计时 110.712s。三个 warning 与首轮同类，涉及 jieba 的 pkg_resources 和两个 SWIG 类型；日志尾另保留 swigvarlink 的解释器退出提醒，没有把它删除或声称零警告。

本 reviewer 未执行上述命令，仅读取持久记录并独立重算日志 SHA。`backend-full-v2.log` 的 SHA256 为 `4dd82a99082a057eae2052646e7e0b218a57884312c75bbd1580738b0ca642da`，与结果字段一致；`store-parent-path-green.log` 为 `cecc714ce2d13ee8d2fbdd4947c97af0594d5266124347829586058cd2d6f76f`；本次读取的 `backend-v2-result.json` 为 `c53f0b0bf63865f286e82029a286bac4bddf601e2466bf1a33664d2a8a592e78`。

### Data Isolation Coverage

独立比较结果文件的 before/after 映射，没有仅相信两个布尔值：

| Evidence scope | Recorded comparison | Accepted conclusion |
|---|---|---|
| 7 个主库文件：sessions、embedding_registry、agent_memory、documents、parent_store、checkpoints、milvus_data | 七组物理 SHA 逐项相同 | 所列主库文件前后字节一致 |
| sessions 的 2 表、embedding_registry 的 1 表、agent_memory/escalations 的 2 表、documents 的 1 表、parents 的 1 表 | 五个库、七张可读表的行数和摘要逐项相同 | 这些可读 SQL 表在记录的快照前后逻辑一致 |
| checkpoints | 空表摘要 `{}`，主文件为零字节文件 SHA，前后相同 | 不把空摘要称为业务检查点记录验证 |
| milvus_data | 前后均为 `logical_fingerprint=null`、`OperationalError`，物理 SHA 相同 | 逻辑摘要不可用；两个相同错误不能证明 SQL 内容已验证，物理验证单列 |
| Ollama | before/after 均 `models=[]` | 这两次记录均无驻留模型；未在本轮访问服务 |

`logical_unchanged=true` 在该 JSON 中也包含两个相同的 Milvus 不可用结构，不能泛化为“所有数据库均通过 SQL 逻辑核验”。此外记录明确列的是主数据库文件，没有逐项 WAL/SHM 的独立 SHA 字段；本报告不扩大到“所有 sidecar 字节均已核验”。这是证据范围说明，不影响已复现两个 SQLite 写入问题的闭环判断。

agent_memory 的第二轮 before/after 均为 **8 条 memory、0 条 escalations**；parents 均为 **19 条**。两个库的第二轮物理基线还与首轮 after 相同，符合保留首轮已记录写入、从现状验证“不再新增”的方案，没有通过清空历史数据制造相等。

### Updated Finding Status

| Finding | Implementation verdict | Permanent verification | Remaining closure |
|---|---|---|---|
| F-01 | accepted；两类构造的原失败路径已修复，显式路径兼容 | 默认/显式路径四项 + 真实 HTTP 同库 E2E；定向绿与 1403 项矩阵、目标库物理/逻辑不变 | fix commit 与 tracking 回填前保持 open |
| F-02 | accepted；既有 fixture 修复父存储输出隔离 | 小文档真实路径/embedding 断言；定向绿与完整矩阵、parents 19 条及摘要不变 | fix commit 与 tracking 回填前保持 open |

没有新增 C/H、没有额外模型重跑要求。本次实现与数据密封验证已具备；最终提交/追踪和可分发归档仍由主 Agent按实际产物完成，本报告不冒称已经提交。
