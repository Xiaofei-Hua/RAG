# Defender Implementation Review — Fast Conversion Attribution

**Date**: 2026-10-29
**Scope**: 相对 `f231db7` 的 E8 生产/永久测试改动、冻结 E6 临时回放、36/168 协议与已落盘本地证据。
**Status**: 独立实施判断完成；完整矩阵/Ruff 最终证据和 critic 交叉待追加。

## Verdict

独立发现 0 Critical / 0 High / 0 Medium / 0 Low。实际实现符合已审设计，未发现需要修改生产代码的行为问题。待原流程完整矩阵/Ruff及交叉复核完成后，可冻结并执行既定 36 槽诊断；当前没有真实 E8 质量或性能结果，不能预授 168、留出、默认开启或第 3/4 步资格。

本次只读源码、差异、日志、冻结协议及历史输入，并进行离线文本/JSON 对照；未运行 pytest、模型、检索或业务函数，未改生产代码或 HEAD。

## 裁决表

| 发现 ID | 严重性 | 决策 | 依据 | 修订 |
|---|---|---|---|---|
| — | — | 无独立 finding；critic 实施交叉待追加 | 生产改动仅为已批准一句提示；有效红绿与实际输入回放覆盖直接行为。 | — |

## Production and Contract

`git diff f231db7` 的业务目录改动只有 `core/prompts/domain_profile.py:86`–`91`，把“换算值是计算结果，不是原文直引”替换为要求实际换算时在正文说明换算结果与原文数值/单位并保留引用。没有加入样本实体、0.9/3240 等答案常量，也没有改变比较式、工况限制或不可信数据规则。

`core/fast_mode.py:312`–`322`、`:371`–`387` 的控制流原样保留：原默认关闭因子满足后读取规则；同次 helper 非 None 才把规则与派生 JSON 追加到已有用户输入。数值辅助返回 None、抛错或未适用时仍回原输入，不伪造零值、计算或新的支持信号。Decimal、单位范围、归属/唯一性、source_number、record_value_relation、保留证据顺序均无改动；既有 compact 局部 fallback 仍在。无第二次生成、额外 judge、后处理补句、新状态或持久化。

这证明同一次请求能够携带新的明确要求，不证明模型一定按要求作答。同单位并无实际换算时，该条件句不要求虚构转换；真实结果仍按原 manual 核查每个值、单位、引用、条件及关系。

## Valid Red / Green Evidence

证据目录为 `data/eval/readiness-recovery-20261025/fast-conversion-local/`，失败历史全部保留。

| Evidence | Observed result | Interpretation |
|---|---|---|
| `red.log` | 6 failed / 5 passed | 五个 enabled 入口因旧输入缺少新要求而有效失败；其中 golden 的首次失败来自错误夹具说明字符串，不能算该 prompt 的有效红测。 |
| `green.log` | 1 failed / 98 passed | 新生产提示已到达请求，但 golden 仍为错误说明字符串；此文件不是最终绿证据。 |
| `corrected-golden-red.log` | 1 failed | 修正完整 golden 后，旧实现明确在旧句/新句差异处失败，构成有效 golden 红测。 |
| `green-final.log` | 99 passed / 1 warning，5.12s | 修正夹具后定向永久测试及当前临时 probe 全部通过；warning 为既有 jieba/pkg_resources。 |
| `full-matrix.log` | 审阅时仍运行，未有最终摘要 | 暂不计为已通过；待主线完成后按原流程补最终结果。 |

`tests/unit/test_numeric_comparison.py:43`–`49` 与 `tests/fixtures/numeric_conversion_prompt.json` 现在比较完整新规则；离线读源码字面量确认 golden 与实际新规则相同。五入口测试 `tests/e2e/test_numeric_comparison_api.py:16`–`18` 覆盖 sync / async / stream / JSON API / SSE API，每种含 enabled 与 disabled。它使用真实 ChatOpenAI 适配器加 MockTransport，`:138`–`154` 保留只出现一次 HTTP、真实 context/派生编号、必要提示开关、PII 处理与 grounding=None/judged=0/degraded 的断言，未由输出样例冒充真实语义成功。

原数值回归继续覆盖精度失败、歧义/归属、完整单位、缺项和无适用目标；`test_numeric_comparison.py:142`–`210` 保留请求交错、未适用逐字回旧输入及异常 fallback。此次没有改这些算法或放宽测试期望。

## Frozen Baseline and Protocol

临时 `run_thinking_qa_probe.py:68`–`74` 对 E6/E7 仅恢复 `e6-numeric-rule.txt`，保留当前 owner/how-long 行为；E8 沿生产新规则。E5 分支仍恢复旧 owner 的两个别名、旧语言规则和旧提示。静态读取确认 E6 冻结文本等于 `f231db7` 的旧 numeric 字面量；E8 文本等于当前生产字面量与 golden。

`test_qa_transport_probe.py:651`–`720` 用参数化 E5/E6 隔离 profile 与函数恢复，对旧真实 HTTP 输入逐对象比对。E6 六题经真实适配器产生六份完整相同请求；E5 四份完整请求仍相等，另外两题经原 workflow 保持 weak/零生成。主线确认本轮 99 项中显式包含当前临时 probe 的 31 项（原 30 加 E6 参数化一项）；本报告引用的是本轮 `green-final.log`，不是历史 E5 回放日志。

新 36 和后续 168 协议中的重复 E8 键已修正，说明字段单列 `E8_restore`。离线逐对象核对两协议无重复键，E6/E8 prompt 均等于对应实际冻结/生产字串；诊断六个完整 case 对象与原 pilot 相同，开发 42 个完整 case 对象与原正式协议相同，两份 57 条 corpus 均完整相同。36 为六场、6 次预热；168 为四场、4 次预热，顺序与计数相符。E6 compact=false、E8=true；其余 common/arm 因子由既有 options_for_entry 合并，未列 FLAGS 置 false。

新协议保留质量先行、每臂 18 个完整单次生成及全部测量可用后才计算四比值、线性 `(N-1)q`、不舍入裁决、None 不填零、不筛成功子集。168 的前提明确为诊断完整质量与性能通过，原 manual、英语要求、额外事实、工况与引用边界未降低。

## Limits

- Mock HTTP 与 golden 只验证提示及调用契约；真实 E8 是否保留换算归属、紧凑收益和其他五题质量仍未知。
- E6/E8 是修后紧凑组合对合格基线，不将全组性能差归因于单句独立贡献。旧 E7 的 15/18 及三次遗漏继续失败。
- 完整矩阵、Ruff、交叉复核未在本段记录为已完成；这是既有提交/首调用前流程，没有新增门禁或额外模型预检。

## Final Verification and Cross Review

2026-10-29 最终补充，更新以上待完成状态：已只读核对 `full-matrix.log`，2483 passed / 6 skipped / 3 warnings，270.96s；`ruff.log` 的生产提示与两份永久测试文件 check、format --check 均 exit=0，三文件格式已合规。`baseline-replay-explicit.log` 明确为 31 collected、28 deselected、3 selected passed，分别是 E5 回放、E6 回放及冻结 P1；不将本次补充命令记为执行 31 项。

独立判断后复读 `implementation-critic.md`，其 0 C/H/M/L finding 与本报告对提示范围、有效红绿、完整 payload 回放及协议边界的核对一致，无需额外修订或新增检查。实施验证和交叉裁决已齐，**可冻结代码/协议并进入既定 36 槽诊断**。该资格仅允许实验；真实 E8 换算归属、完整质量及成本仍待实测，旧 E7 失败不回写，未预授 168、留出、默认开启或第 3/4 步资格。本次补充未运行测试或模型，未改其他文件、生产代码或 HEAD。
