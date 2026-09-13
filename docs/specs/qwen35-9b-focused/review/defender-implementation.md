# Defender Implementation Review — Qwen3.5 9B Focused Evaluation

**Date**: 2026-09-13。
**Scope**: `focused_cases.py` / `focused_eval.py` 的基础场景配对、真值隔离、评分与工具依赖；对照设计 F-01–F-03。仅新增两个指定 defender 测试文件并写本报告。
**Execution**: 单元及进程内 E2E 使用字符 tokenizer、模拟 GPU/资源/模型响应及已有 `client` 密封 fixture；没有启动实际模型、服务或运行真实 GPU 测量。

## Current Verdict

**本轮负责的场景、评分与工具依赖范围通过实现复核，余留 Critical/High/Medium 代码阻断为 0。** F-03 两处已复现缺口均由最小修复切断，独立重跑本侧永久回归为 **21 passed，2.32s**。三 seed 的五档配对与原先通过的协议/隔离控制仍绿，严格评分没有被放宽。

F-03 保持 **accepted，implemented and verified，open 待 commit/tracking**。F-01/F-02 的最终结论由独立 critic 自行复核归档；本报告不冒称重跑其全部用例。主 Agent 的合并矩阵日志为 72 passed（本侧只读核对），也不能代替尚未进行的共享驻留与真实 tokenizer/GPU 准入证据。

## Initial Verdict (Historical)

本轮独立范围没有新增 Critical/High，但 **F-03 两处 Medium 实施缺口已复现**：非 JSON 数值常量被记为语法合法、版本冲突语料没有设计要求的目标设备另一架次。两处修复已由主 Agent 接受，待下方负控转绿。

F-01/F-02 的流/未知结构、owner、全案时限与冻结协议由独立 critic 并行验证，其 `critic-implementation.md` 已记载尚未转绿的 High；本报告不以本侧通过用例抵消这些阻断，也不提前称整体实现已可运行 GPU。

## Independent Red Evidence

执行工作区为 `/home/outsiderzz/Projects/PHM-integration/RAG`，命令：

```bash
PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES='' OPENAI_BASE_URL=http://127.0.0.1:9/v1 uv run --frozen --no-sync python -m pytest tests/unit/test_qwen35_focused_defender.py tests/e2e/test_qwen35_focused_defender_e2e.py -q
```

stdout/stderr 保存至 `data/model_capacity/qwen35-9b-focused-v1/validation/defender-initial-red.log`：**6 failed、15 passed，4.08s**。日志 SHA256 为 `efc382673d6a42b2f4b43a3be07bdc982327cfdbedac263d0c00cd7607568072`。三个非标准常量与三个语料 seed 分别独立失败；不是导入/收集错误。

`uv run --frozen --no-sync ruff format/check` 无法启动，因为当前环境没有 ruff 可执行文件。未安装依赖，未把 lint 记为通过；只手工整理新增测试的长行。

## F-03 — Format and Scenario Contract

### Non-JSON Numeric Constants

- **Fact**：首版 `focused_cases.py:230`–`:239` 直接调用默认 `json.loads`。对 `NaN`、`Infinity`、`-Infinity`，三项永久负控均读到 `json_valid=True`，与严格 JSON 语法字段的含义不符。
- **Reachability**：模型可在数字字段输出这些字面量；即便最终 strict_correct 已是 false，格式诊断仍把它归为合法 JSON，混淆格式与事实失败。
- **Cost**：使用拒绝非标准常量的解析路径即可；相同规则覆盖原始文本与代码块诊断，成本低。
- **Scope**：属于 F-03/REQ-003，不要求扩大评测类别、改变预期数字或重评分旧报告。
- **Alternative / verdict**：不能只靠 strict 失败掩盖独立 json_valid 的错误；accepted，实施 Medium，永久回归 `test_non_json_numeric_constants_are_format_errors`。该首轮红反例已在末节转绿，提交待补。

### Same Asset, Different Flight

- **Fact**：首版版本题只在第一条证据中出现目标 asset 的当前 flight；两条其他证据都是型号手册。设计明确要求同设备不同架次并存，而随机背景使用其他设备，不能替代这一干扰。
- **Reachability**：对 seed 101/202/303 分别生成版本题，从用户问题提取目标设备，再读取全部可见证据；每案只有一个目标架次，三项断言均红。
- **Cost**：在同一基础场景加入明确不同的旧架次及旧观测日期即可，必须在模型运行前生成并冻结，不修改已测结果。
- **Scope**：属于 F-03/REQ-002，落实已经接受的语料契约，不新增业务任务或扩大测评范围。
- **Alternative / verdict**：仅有型号旧手册不能等价覆盖同设备另一架次干扰；accepted，实施 Medium，永久回归 `test_version_conflict_contains_distinct_flights_for_the_target_asset`。该首轮红反例已在末节转绿，提交待补。

## Independently Passing Controls

首轮通过的 15 项测试具体支持：

| Control | Observed result | Limit |
|---|---|---|
| 五类×三个 seed×五长度的场景生成 | 每个基础场景的 base SHA、expected、tool DTO、问题一致；长度增长且初始估算不超限，三个 seed 的基础 SHA 不同 | 使用字符 tokenizer，不能当作真实 tokenizer 或实际 prompt_eval_count 证明 |
| Oracle and tool visibility | 真实执行器保存的每步 request 与派发内容一致；每条随机来源只在对应工具返回之后进入下一请求，oracle_canary 不进入任何请求 | 模型响应由测试脚本提供，不是模型能力分数 |
| Citation diagnostics | 来源重排或重复时集合诊断可真，但有序 strict 与来源字段命中仍假 | 符合“集合诊断不回写严格分数” |
| Tool parameter types | top_k 为 float/bool/string/null 均被拒绝；错误响应只含 error，不泄露未来 DTO 来源 | 仅断言当前 schema 约束，不引入额外参数 |
| Missing evidence | 显式 null 可通过，缺 key 或字符串 `"null"` 不能命中 | 基础设施主分 null 与答案字段 null 分开 |
| Permanent protocol failure | 首次错调后改正、重复调用、完全漏调，即使最终答案严格正确，tool_protocol_correct 仍 false、主分 0 | 这是模型完成但协议错误，允许继续；不可用应由独立异常门槛保留 null |

上述正控覆盖 15 个基础场景的 75 份长度变体，没有把它们统计为 75 个独立业务场景。工具结果仍是确定性 DTO 仿真；与旧原版 live 24 案、旧短工具 12/15 的分母分开。

## Original Admission Plan

本轮只等待已复现两项的最小修复与回归，不追加评测范围。整个功能进入 GPU 前仍需 F-01/F-02 负控闭环、真实 tokenizer 对全部初始 payload 的冻结检查，以及本次共享 RAG 的进程身份、实际检索预热、BGE-M3 GPU/CPU reranker 放置和资源门槛证据。后者由主 Agent 外层运行流程取得，本侧字符 tokenizer 和 fake 资源不替代这些证据。

修复后在新 `defender-*.log` 记录同一组回归结果，保留本次红日志；提交哈希与 tracking 由实际提交回填，不提前标 closed。

## Fix Verification

独立读取当前 `focused_cases.py:230`–`:242`：新增 `reject_constant` 并在原始 JSON 与单层代码块诊断的解析处都传入 `parse_constant`，非标准 NaN/Infinity 不再通过语法判定。键存在性、类型、值、有序来源字段与集合诊断仍分别检查。

当前 `focused_cases.py:84`–`:92` 在版本题的旧手册记录中加入同一目标设备、独立随机历史架次及 2026-05-10 观测日期；原当前架次、9 月查询、有效版本和期望答案未被替换。该附加记录属于基础场景，五长度得到相同内容及 base hash。本轮只验证这组固定日历/合成版本契约，没有宣称覆盖所有日期边界或真实设备维护规则。

使用上文同一 pytest 命令独立重跑，输出到 `data/model_capacity/qwen35-9b-focused-v1/validation/defender-fixed-green.log`：**21 passed，2.32s，exit 0**。此前 6 红全部转绿，原先 15 项控制仍绿；没有通过删除用例、降低断言或增加实际服务取得通过。

| Artifact | SHA256 at verification |
|---|---|
| `defender-fixed-green.log` | `2b4ae6ed0bd7b987992cc7d2537722f53892197bbd5ed2d00c887279598b83ff` |
| `scripts/model_capacity/focused_cases.py` | `5f51e494a1fc993fc024ed95a19a04371e454cf30c1d8a7e12a7711701d30206` |
| `scripts/model_capacity/focused_eval.py` | `e2e99e68b8d68438c2995fe51a60066224fa767b36f77896030c3c2bca14b158` |
| `tests/unit/test_qwen35_focused_defender.py` | `5ef74d58a00edc0b013692ff9e27313b7e936726a3142dbb0a71db1c94289fa0` |
| `tests/e2e/test_qwen35_focused_defender_e2e.py` | `3717fbfe0a208dcedf0939ae6127a3b5096c3704c9be4a1dc9989b5f16acee25` |

主 Agent 提供固定工具入口后，本侧另实际执行 `uv run --frozen --with ruff==0.6.9 ruff format` 与同版本 `ruff check`，目标仅上述两个新增测试文件；一文件格式整理、一文件不变，check 为 **All checks passed**。初次无 ruff 的失败事实仍保留，未改依赖文件或声称最初就通过。

只读核对 `validation/green-review-v1.log` 为 **72 passed，4.28s**，这是主 Agent 执行的合并矩阵，不计成本 reviewer 再执行一次。没有新增测试或评测范围；真实 tokenizer 对 75 初始 payload、正式冻结语料目录及本次 RAG 共享驻留证据仍由主 Agent 完成并与运行目录关联。旧 corpus-preflight 的 superseded 状态与新正式目录必须区分，不能在取得模型成绩后覆盖或替换失败案。

本轮实现复核工作已完成，无本侧遗留代码阻断；提交/追踪状态及后续模型测量按实际证据闭环。
