# Implementation Critic — Stage A

**Review target**: `agent/feedback/corrections.py`、`api/routers/corrections.py` 与 `api/routers/feedback.py` 的纠错桥接变化。
**Review date**: 2026-10-15
**Mode**: 完整 critic + STRIDE；不评审尚在开发的 Stage B/C，也不将其未实现视为缺陷。

## Summary

- 当前未解决 Critical: 0
- 当前未解决 High: 0（历史累计4项，均已通过永久回归验证）
- Medium: 0
- Low: 0
- 当前结论：Stage A本轮实现评审通过；历史发现与各轮复核按下文保留，最终复核表为当前状态依据。Stage B/C不在本报告批准范围内。
- 父Agent报告新增单元/E2E 11条已绿；本轮没有把这些结果冒充独立重跑。本轮独立运行了临时SQLite对抗复现，未修改实现代码。

## Findings

### I-01 — Legacy correction persists unvalidated and unredacted text before bridging

- **id**: I-01
- **severity**: High；critic §2 High(a)：本期明确支持的兼容入口存在验证/失败路径缺口，REQ-011要求的所有纠错文本脱敏不覆盖该路径。原collector行为早已存在，此处报告的是本期桥接仍未满足新增契约，而不是宣称新增了旧缺陷。
- **location**: `api/routers/feedback.py:49-77,86-89`；REQ-009/011，根 `AGENTS.md` §8 PII。
- **symptom**: issue (blocking, must-fix)：POST旧CORRECTION，corrected_answer包含邮箱或长度超过6000，先将原始内容交给collector.record_once持久化；随后新CorrectionStore才执行脱敏/长度验证。后一步422/503时，前一步原文已经留下。评测飞轮也继续接收原始corrected_answer。
- **impact**: 用户得到拒绝/失败响应，但包含PII或被拒的超长正文已进入历史feedback；新corrections表干净并不代表“纠错保存已脱敏”。content还可经原反馈读取接口显示。
- **root_cause**: 新纠错验证与脱敏只放在后置桥接store，legacy写入与评测仍消费原请求。
- **recommendation**: 在旧CORRECTION分支构造FeedbackEntry之前执行同一长度/PII规范化，collector与飞轮均使用清理结果；保持缺问题时needs_question语义，校验失败不能先写入。关联校验也应在旧写入前完成，避免无效关联留下成功副作用。不要改变无关点赞/点踩行为。
- **verification**: 旧接口提交邮箱后，feedback表与corrections/history/飞轮捕获参数均无原始邮箱；超限或关联不符返回4xx且两个表均无新增；独立纠错写失败仍503且不虚报active。
- **status**: open

### I-02 — Trailing exclamation removal merges factorial with plain numeric identity

- **id**: I-02
- **severity**: High；critic §2 High(a)：精确身份边界错误，且影响core §3共享检索安全终态，因此不低于High。
- **location**: `agent/feedback/corrections.py:27-28,218-225`（normalize_question/select_corrections）；REQ-004/005，design v2语义符号保留。
- **symptom**: issue (blocking, must-fix)：normalize_question('5!')与normalize_question('5')均为'5'；发布适用问题'5!'答案'120'后，查询'5'将被视为exact。同样'计算5!'与'计算5'会折叠。
- **impact**: Stage A返回错误exact类型，后续经批准的standalone规则可将错误数学答案作为空库独立依据。不能靠数字anchors修复，因为该处检查的是已经丢失'!'的文本。
- **root_cause**: rstrip把ASCII感叹号统一视作问句结束标点，而该符号有领域无关的数学语义。
- **recommendation**: normalize_question保留ASCII '!'，仅删除确有问句/排版语义的结尾问号与中文终止标点；近似anchors也保留阶乘等语义符号，避免exact修复后立即退回similar误用。把算法定义同步回design。
- **verification**: 单元断言'5!'≠'5'，select不得把阶乘纠错作为普通数值exact；'计算5!'与'计算5'至少不能因忽略阶乘成为可用近似参考；后续Stage B补空库不解除empty。
- **status**: open

### I-03 — Exact lookup still shares candidate cap with inapplicable versions

- **id**: I-03
- **severity**: High；critic §2 High(a)：匹配数据量/版本边界未闭合，涉及默认热路径，不低于High。
- **location**: `agent/feedback/corrections.py:180-186,210-217`（candidates/select_corrections）；design Matching and Evidence的“精确查找独立于候选上限”、REQ-004/005。
- **symptom**: issue (blocking, must-fix)：同profile/scope/normalized可有不同version的active记录。先发布一条无version的适用exact，再发布503条同match_question但version分别v0..v502的记录；查询原问题时最新503条因版本不出现而被拒，适用的无version行已被LIMIT503丢弃，最终选择0条。临时库独立复现active_rows=504、chosen=0。
- **impact**: 合法精确纠错在数据增长后失效；空库将重新无法回答，违背精确匹配不受近似候选预算影响的设计保证。
- **root_cause**: SQL ORDER BY normalized优先不等于独立exact查询；版本适用性在统一LIMIT后才过滤。
- **recommendation**: 分离精确键检索与最多500条near候选，在精确集合中先完成版本适用性再选最多3条；若需要总计算预算，明确索引化version过滤或可解释的精确版本选择规则，不能静默丢弃适用exact。
- **verification**: 固化504条同normalized不同version案例，旧的无version或指定适用version仍可选中；near候选仍有界，profile/scope不同的行继续不可见，结果最多3条。
- **status**: open

## Independent Reproduction

使用`uv run --frozen python -c`与TemporaryDirectory，显式CorrectionStore临时路径，创建504条记录再调用select_corrections，结果：

```text
active_rows 504 chosen 0 factorial_collides True
```

未写真实data，关闭store并删除临时目录。首次直接调用uv的WSL非login PATH找不到uv；改用已存在的绝对路径`/home/outsiderzz/.local/bin/uv`后复现成功。

## STRIDE and Positive Findings

| Category | Result |
|---|---|
| Spoofing / Elevation | praise (non-blocking)：publish/list/update/history均require_admin，公开模型extra=forbid且active由服务端固定false |
| Tampering | praise (non-blocking)：BEGIN IMMEDIATE、SQL绑定、唯一active索引、CAS、原子supersede/history与profile限定正确 |
| Repudiation | praise (non-blocking)：完整payload版本历史及状态动作可追溯；共享admin key的个体归属限制属于既有模型 |
| Info disclosure | 新接口清理文本、不回显异常，PII适用问题不匹配；legacy缺口见I-01 |
| DoS | 新模型有长度与分页上限，SQL timeout=2且异步API工作进入线程；legacy限制前置见I-01 |
| Matching safety | profile/scope SQL隔离、复杂filter fail-closed、数字/标识符/否定词约束方向正确；剩余身份及候选边界见I-02/03 |

## Follow-up Verification

以上均保持open，不以设计修订或代码阅读代替测试。修复后应记录回归测试名、定向运行结果与永久保留路径；Stage B/C本轮不评。

## Re-review — Stage A Fixes

独立运行：`uv run --frozen pytest tests/unit/test_feedback_corrections.py tests/e2e/test_feedback_correction_api.py -q`，结果 **14 passed in 5.47s**。

| Finding | Fix review | Evidence | Current disposition |
|---|---|---|---|
| I-01 | legacy已前置resolve关联、正文PII脱敏、请求Field长度；collector/飞轮使用清理文本 | test_legacy_correction_sanitized_before_persistence通过 | 部分修复；resolved canonical内容长度边界仍open，见下段 |
| I-02 | 保留ASCII !，anchors包含! | test_exact_normalization_preserves_semantics新增5!参数通过；实现检查确认near也保护! | verified-by-test-test_exact_normalization_preserves_semantics |
| I-03 | exact与near独立查询，SQL先版本过滤后LIMIT3 | test_exact_not_starved_by_newer_inapplicable_versions通过 | 原504条版本饿死问题已验证；新版本边界回归另列I-04 |

I-01剩余边界：`resolve_origin`可用持久化inference中的query/answer覆盖已经通过Pydantic校验的输入，随后`request.model_copy(update=...)`不重新验证长度。若inference.answer为6001字符（长回答在系统中并非非法），请求体本身完全合法，collector仍先保存6001字符canonical正文，后置CorrectionStore._clean才422。需在collector之前对resolved/清理结果重新执行模型验证或共享长度校验；增加“请求体短、关联inference答案超限”的E2E，确认失败不新增feedback/correction。正常PII路径已修正，不应把此剩余长度问题误写成PII仍未修。

### I-04 — Exact SQL version prefilter removes the boundaries it needs

- **id**: I-04
- **severity**: High；critic §2 High(a)：常见英文问题的显式版本exact回归，影响共享检索默认热路径。
- **location**: `agent/feedback/corrections.py:31-35,187-193,select_corrections`（_version_matches与candidates）；REQ-004/005。
- **symptom**: issue (blocking, must-fix)：发布question='settings v1'、version='v1'，同样query='settings v1'，_version_matches原query为True；但candidates把去空白的normalized='settingsv1'作为SQL版本谓词query，v1之前的's'不满足token边界，exact行被排除。near又排除了normalized相等，最终选择0条。独立临时SQLite已复现raw_version_matches=True、selected=0。此外version='2024 Q4'与包含原样'2024 Q4'的query也因只对version去空白而不匹配。
- **impact**: 英文问题中常见的空白分隔版本无法使用精确纠错；多词显式版本也失效，空库回到empty。
- **root_cause**: 版本token边界检查使用不同层次的规范化，SQL输入删除了原始query空白边界。
- **recommendation**: candidates显式接收raw_query供版本谓词，normalized只用于索引匹配；_version_matches对version/query采用一致的NFKC/casefold与空白处理，同时保留token边界，不能通过无条件去空白重新引入v1→v10误用。version中的空格应在query中以归一空白匹配。
- **verification**: 固化'settings v1' exact可用、v10仍不适用、'2024 Q4'原样及合理空白差异可匹配；同时保留504条版本饿死回归。
- **status**: open

修复后的复核结论：I-02与I-03原始复现已验证消除；I-01长度边界及I-04仍需处理。未新增代码改动，未把无commit的本地修复写成合并门禁closed。

## Final Re-review — Verified

再次检查实现：legacy在collector构造之前完成resolve、PII清理及`FeedbackRequest.model_validate`；candidates使用单独`raw_query`进行SQL版本匹配，版本正则按空白分词保留token边界。未发现本轮Stage A范围内新增的可复现阻塞项。

独立执行密封验证：

```text
uv run --frozen pytest tests/unit/test_feedback_corrections.py tests/e2e/test_feedback_correction_api.py -q
17 passed in 5.57s
```

测试隔离经检查：新增autouse `_isolated_corrections`将纠错路径重定向至每用例tmp_path并reset；store单元测试显式使用tmp_path；API测试使用client/tmp_data_dir重定向。此次未访问真实业务数据。

| Finding | Permanent regression | Final implementation status |
|---|---|---|
| I-01 | `test_legacy_correction_sanitized_before_persistence`、`test_legacy_canonical_origin_limits_checked_before_writing` | verified-by-test-test_legacy_canonical_origin_limits_checked_before_writing |
| I-02 | `test_exact_normalization_preserves_semantics`的5!参数 | verified-by-test-test_exact_normalization_preserves_semantics |
| I-03 | `test_exact_not_starved_by_newer_inapplicable_versions` | verified-by-test-test_exact_not_starved_by_newer_inapplicable_versions |
| I-04 | `test_english_and_multiword_version_boundaries`的英文与多词参数，既有v10拒绝断言保留 | verified-by-test-test_english_and_multiword_version_boundaries |

最终结论：**Stage A可继续进入后续集成阶段；本评审当前无未解决Critical/High。** 上表为实现验证状态，尚未提供修复commit，不代替tracking的正式合并closed四列门禁，也不宣称完整后端/浏览器测试矩阵已经通过。

## Incremental Re-review — Feedback Flywheel Compatibility

仅审查本次增量：CorrectionStore.create_once的created返回值、新API首次提交的反馈/飞轮副作用、collector.record_once的纠错与普通投票独立去重，以及相应永久回归。

结论：**未发现本次增量中的可复现阻塞问题。** created在同一事务中返回，重复提交不重复触发副作用；副作用发生在纠错commit后，失败不虚假回滚或丢失pending/active记录；反馈正文取已脱敏record，后台候选沿既有人工审核路径，不自动发布golden；纠错不占用普通投票通道。新API使用record ID直接record，使多个内容不同的纠错可以各自保留反馈记录；legacy入口仍按其原消息幂等语义工作。

独立密封运行：

```text
uv run --frozen pytest tests/unit/test_feedback_corrections.py tests/unit/test_feedback_idempotency.py tests/e2e/test_feedback_correction_api.py -q
23 passed in 6.11s
```

新增`test_new_correction_preserves_feedback_flywheel_once`、`test_auxiliary_feedback_failure_does_not_lose_saved_correction`、`test_correction_does_not_consume_the_vote_channel`全部通过，同时运行了既有collector跨连接原子幂等回归。沿用pytest临时路径fixtures，本次未访问真实业务数据。该副作用采用已明确的best-effort语义；不将它表述为持久化outbox或失败自动重试保证。
