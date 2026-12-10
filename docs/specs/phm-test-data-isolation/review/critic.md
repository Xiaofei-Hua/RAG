# Critic Review — PHM Test Data Isolation

**Date**: 2026-09-13。
**Target**: `requirements.md` / `design.md` / `tasks.md`；对应两个 store 构造函数、既有 `tmp_data_dir` 与小文档用例。
**Mode**: 有界完整 critic，持久化与测试密封性；不改变检索/反馈业务语义。

## Decision

**F-01/F-02 的当前实现与验证通过，没有剩余 Critical/High 代码阻断。** 两个构造默认路径和父文档测试路径都有先红后绿证据，第二轮完整矩阵的两个目标数据库物理/逻辑对照也通过。提交哈希与 tracking 尚待回填，因此不提前标 closed。此前设计准入及其条件保留在下文，实施裁决见 Implementation Verification。

本 reviewer 在设计与最终复核两轮都只读源码、规格、永久回归和持久验证记录，未运行测试/模型/服务，未打开运行数据库，也未修改业务或测试代码；只写本报告。所有红绿执行由主 Agent 完成并保存，本 reviewer 独立核对文件内容与记录哈希。首轮 1398 passed 后的两条 correction 和 small.md parent 行来自主 Agent 的污染取证，本 reviewer 未重演该写入。

## Findings

### F-01 — Resolve Redirected Store Paths at Construction

- **id**: F-01
- **label**: issue (blocking, must-fix; implemented and verification evidence accepted)
- **severity**: High，依据 critic 模板 §2 High(a) 与持久化/测试不变量：常规部署地址正确，但测试重定向被忽略，写入真实运行目录。这里审查的是路径解析边界，不改变记忆检索、置信度或反馈降级。
- **location**: `agent/memory/store.py:19`、`agent/feedback/escalation.py:18`；`tests/conftest.py:139`–`:150` / `:196`–`:212`；AGENTS §6/§10、tests/AGENTS §2；REQ-001/003/004。
- **symptom**: 两个 `__init__(db_path=DEFAULT_DB_PATH)` 在函数定义时绑定原相对路径。conftest 后续重定向模块属性并重置单例，getter 新建对象仍使用旧默认值。反馈 correction 路由因此可能把 feedback 写到 fixture 数据库、memory 写到 cwd/data；pending escalations 也可能在原路径初始化表。
- **impact**: 测试通过但运行数据库被新增测试内容，破坏环境复用与验证可信度；多个声称共享数据库的 store 实际分流到不同文件。
- **root_cause**: 模块级属性虽可重定向，函数默认实参却保留 import-time 字符串。
- **recommendation**: 仅将这两个默认参数改为 `str | None = None`，在构造开头以 `if db_path is None` 读取当前 `DEFAULT_DB_PATH`。之后 `_db_path`、建目录、连接、锁、schema 和所有业务逻辑不变；已有对象不随模块属性变化而迁移。不要用 `db_path or DEFAULT_DB_PATH` 扩展显式空路径语义，也不修改其他 store。
- **verification**: `tests/unit/test_store_default_paths.py` 已为两个类分别参数化默认/显式路径；module import 后切到独立 tmp caller，再将模块默认值指到另一绝对 tmp 路径，旧代码失败也只能写临时 caller。默认路径各自先红，显式路径为兼容正控，连接 finally close。`tests/e2e/test_store_path_sealing.py` 使用真实 client correction POST 与 pending GET，核对三种 store 的实际路径、fixture 库中的 feedback/memory 行与 escalations 表，并断言 caller/data 不存在。不能仅断言 HTTP 200，因为 feedback 路由会记录并吞掉 memory 写失败。
- **status**: verified-by-test-test_store_resolves_current_default_without_overriding_explicit_path / test_feedback_and_escalation_use_the_redirected_shared_database；已独立读取实现和红绿/完整矩阵证据，提交与 tracking 待回填，不标 closed。

### F-02 — Seal the Small Markdown Test's Parent Persistence

- **id**: F-02
- **label**: issue (blocking, must-fix; implemented and verification evidence accepted)
- **severity**: High，依据模板 §2 High(a) 与测试密封性：用例测试 embedding 懒加载时仍走真实持久化分支，输入在 tmp_path 不能约束数据库输出路径。
- **location**: `tests/unit/test_rag_core_correctness.py:37`；`documents/markdown_parser.py:926`–`:944`；`documents/parent_store.py:50`；`tests/conftest.py:151`–`:154` / `:213`–`:215`；REQ-002/004。
- **symptom**: small.md 虽在 tmp_path，`parse_markdown_to_documents` 仍通过 `get_parent_store()` 保存父文档。该用例没有请求 tmp_data_dir，因此写入默认 parent_store.db；embedding 断言仍可通过。
- **impact**: 一次原本用于懒加载验证的测试污染实际父文档索引，与模型结果持久化目录混杂。
- **root_cause**: 输入文件临时化未覆盖解析器的父文档持久化副作用。
- **recommendation**: 只给该既有用例增加 `tmp_data_dir` fixture。ParentStore 已在构造时动态解析模块路径，fixture 也已重定向并关闭/重置其单例；不需改 parser、ParentStore 或全局 autouse。
- **verification**: 保持原有“不调用本地 embedding、解析结果正确”的断言；修复后定向运行该用例并核验 parent 写入 fixture 库。全量复测前后的运行 parent_store 字节与逻辑快照不得出现新 pytest 来源行；保留首轮实际污染记录，不能删除历史行来制造相等。
- **status**: verified-by-test-test_small_document_does_not_initialize_embeddings；原 embedding/解析断言与新增 parent 路径断言均保留，定向及全量验证通过，提交与 tracking 待回填，不标 closed。

## Admission Conditions

1. 两个构造函数分别取得隔离 cwd 下的红证据后再修；显式路径正控保持。新 HTTP 回归保留真实 store 与 SQLite 表检查，只 mock 本来就应隔离的昂贵组件。
2. 新测试自己也应显式关闭 SQLite 校验连接。已读 E2E 中的 `with sqlite3.connect(expected)` 仅管理事务，建议使用 `contextlib.closing` 或 finally close，避免 Python 3.13 的未关闭连接警告；这是测试资源收尾，不扩大业务修复范围。
3. 定向绿后按计划完成新一轮 unit/e2e/perf，使用新的持久日志名；同时保存运行 DB 字节与逻辑变化、WAL/SHM 状态。区分 checkpoint 物理变化与实际新行，不以检查工具自己的落盘副作用冒称业务污染或修复。任何新发现按具体证据处理，不预防性扩改兄弟 store。
4. 首轮 1398 passed 只能称断言通过，不能继续称测试密封性通过；保留两条 correction/parent 写入事实及修复前后验证。模型测量早于本次测试写入，且这次修复不改冻结评分/任务脚本，所以不重跑或重评分原模型矩阵；交付注明模型与最终工程验证的代码阶段差异。

## Red Evidence Follow-up

归档前只读核对了主 Agent 新保存的日志：`data/phm_system_eval/live-v1/validation/store-path-red.log` 为 **3 failed / 2 passed，4.18s**，分别是两个默认路径与真实 HTTP 共享路径失败，两个显式路径通过；`parent-path-red-v2.log` 为 **1 failed / 2 warnings，6.44s**，失败用例是小文档的实际 parent 路径断言。`parent-path-red.log` 选错类名、没有运行测试，不计入红证据。新 HTTP 校验连接已经改用 `closing`。这些是对主 Agent 持久证据与测试源码的读取，本 reviewer 没有执行测试；两个业务构造在此次读取时仍未修改。先红条件已具备，可进入上述最小实现。

## Implementation Verification

2026-09-13 最终只读复核确认，两个构造改动均严格限于 `db_path: str | None = None` 与 `if db_path is None: db_path = DEFAULT_DB_PATH`；其后连接、schema、锁与业务逻辑未改。Markdown 既有用例增加 tmp_data_dir 和实际 parent 路径位于 tmp_path 的断言，原 embedding 禁加载与输出断言保留。

四个参数化单元仍分别检验两类的动态默认与显式路径，finally 关闭连接；HTTP E2E 保留真实 feedback/correction 写入、pending 查询和三表计数，使用 closing 关闭检查连接。未用全局 autouse 遮蔽问题，未改模型/评分脚本。

| Persistent evidence under `data/phm_system_eval/live-v1/validation/` | Observed result | Critic disposition |
|---|---|---|
| `store-path-red.log` | 3 failed / 2 passed，4.18s | 两个默认路径和 HTTP 共享库分别先红，显式路径兼容正控先绿 |
| `parent-path-red-v2.log` | 1 failed / 2 warnings，6.44s | 真实执行小文档路径断言的红；v1 collection error 不算红 |
| `store-parent-path-green.log` | **6 passed / 2 warnings，7.49s** | 四单元 + 一 HTTP + 一既有 Markdown，未弱化原断言 |
| `backend-full-v2.log` | **1403 passed / 8 skipped / 3 warnings，107.67s** | unit/e2e/perf 全量 exit 0；保留 jieba/pkg_resources 与 SWIG 警告，日志末尾另有 swigvarlink 退出警告，不称零警告 |
| `backend-v2-result.json` | 7 个记录文件 physical before=after；logical before=after；Ollama before/after `models=[]` | 两个目标库均有实际逻辑行数及哈希，支持此次修复的密封性闭合 |

独立重新计算当前五个补丁/测试文件 SHA、uv.lock SHA 和完整日志 SHA，均等于 backend-v2-result 的冻结记录。完整日志 SHA256 为 `4dd82a99082a057eae2052646e7e0b218a57884312c75bbd1580738b0ca642da`；这将当前复核源码关联到已保存的运行证据。验证执行时间为 2026-09-13 06:36:20–06:38:10 UTC；本 reviewer 没有为重复计数重跑矩阵。

两个目标库的对照具体为：agent_memory 表保持 8 行、escalations 保持 0 行，parents 保持 19 行；各自逻辑 SHA 与文件物理 SHA 前后一致。首轮已污染行未删除，因此“第二轮未再写入”不等于“首轮从未污染”。首轮物理差异及新增行元数据仍保存在 `persistence-fix/first-test-write-audit.json`。

**Evidence limit**：`milvus_data.db` 的逻辑快照前后都是 `OperationalError` / null；总 `logical_unchanged=true` 包含这两个相同的不可用结果，不能解释为 Milvus 逻辑指纹已成功验证。它的已记录物理 SHA 前后一致；本修复的 memory/parent 逻辑指纹则均可用且一致。此限制不阻止当前两个 SQLite 路径缺陷闭合，也不据此外扩 Milvus 修复。

实际矩阵命令为 `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ tests/perf/ -q -o faulthandler_timeout=45`；记录中的环境禁用 dotenv、Hugging Face 联网并将 OpenAI base 指向本地不可用端口。软件版本与原有 skip/warning 的范围按日志如实保留，不把本机运行称为额外 Python 版本或真实模型验证。

**Remaining bookkeeping**：审核时该 spec 的 `review/tracking.md` 尚未创建。主 Agent 须建立 F-01/F-02 的需求→defender 决策→修复 commit→永久测试关联，并回填实际提交哈希后再标 closed。无剩余本修复范围的实现或验证阻断；本 reviewer 不代填未知提交。

## Invariants and Scope

- **praise (non-blocking)**：现有 tmp_data_dir 已覆盖三个共享 store 及其单例生命周期，动态默认值可直接恢复既定契约，无需全局新夹具或改变生产配置。
- **praise (non-blocking)**：红用例另切 tmp cwd，能暴露原相对路径绑定而不再次写运行数据，符合最小复现纪律。
- 不修改 shared_state、schema、锁、反馈内容、记忆排序、降级或不可用分数；没有新的安全入口或授权变更。
- 回滚仅撤销两个构造默认值与该测试 fixture；运行数据与原始测评记录保留。准入不代替合并前测试和 tracking 的提交/回归闭环。
