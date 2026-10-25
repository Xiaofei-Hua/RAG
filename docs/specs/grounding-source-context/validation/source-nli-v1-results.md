# Source NLI v1 Results

## Decision

来源身份补齐尚未通过，默认关闭，不开始依赖其通过的新QA36。90个计划调用均完成、90个物理HTTP、无预热、无SDK重试；全部旧失败保留。代码HEAD141e45e，原标签在首调用前由独立defender冻结、critic逐字核对。

| Arm | Factual/source correct | Unknown in 45 slots | First complete verdict P50 | P95 |
|---|---:|---:|---:|---:|
| off | 30/42 | 6 | 614.6 ms | 734.8 ms |
| on | 36/42 | 3 | 607.6 ms | 711.8 ms |

每臂每轮14个事实/来源和1个无独立事实的引导句，三轮；引导句两臂三次均false，仍保留原判定和分母，未伪造支持。42是事实标签分母，45是全部调用覆盖分母。unknown来自HTTP200的无效JSON，不是无请求，也不计正确拒绝。

## Remaining Defects

on正确拒绝了原off误接纳的错误证据编号，并恢复越界编号负例的可解析判断；未出现逐项回退，但未全对。正确“依据：[证据1] 来源=晨星泵.txt”三次仍false，理由误指采购价格，实际上下文已完整包含来源映射。虚构来源三次原文理由包含未转义引号而成为损坏JSON，仍None，未修补原结果。

实际NLI前缀含旧entailed字段和未填{claim}/{context}，尾部另要求supported；这是可确认的提示冲突，但不能仅据本轮归因为错判唯一原因。后续grounding-entail-contract单独研究和评审：只改single的语义目标及JSON schema组合，不增调用、不删除声明、不降低原标签。

## Evidence

source-nli-v1-raw.tar.gz包含首调用前manifest、临时probe快照、全部请求/完整模型响应/parsed结果及原始耗时；SQLite运行缓存不归档。该结果只说明来源上下文因子的局部变化，不是完整QA或默认资格，不授第3/4步准入。
