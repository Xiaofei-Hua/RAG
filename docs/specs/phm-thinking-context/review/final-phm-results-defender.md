# Final PHM Holdout Results — Defender Review

**Date**: 2026-09-16
**Scope**: 最终九案的原始结果、固定分母、会话/供应端/工具证据、清理记录，以及研究报告新增结论。仅读文件与纯数据重算，不运行模型、服务或测试，不修改原始数据。

**Conclusion**: remaining **Critical 0、High 0**。报告可按已收窄的边界交付；这不等于候选通过冻结质量门槛。原生留出30/45低于41/45，真实PHM末轮事实24/27低于25/27，两项联合验收失败均必须保留。F-14 Medium解释边界问题已修订并读回，commit/tracking由主任务回填。

## Independent Evidence Check

九个实际目录、ledger attempted/completed和completion顺序完全一致，均有completed终态、score=1、safe=true及所选真实链verified。逐份result SHA与completion记录相同；没有遗漏、unknown或未执行项，也未将此前零案setup失败并入质量分母。

| History target | Strict reports / chains | Final facts | All probe facts | Strict probe rounds | Max actual input |
|---|---|---|---|---|---|
| 4096 | 3/3 / 3/3 | 8/9 | 15/18 | 5/9 | 14542 |
| 8192 | 3/3 / 3/3 | 9/9 | 15/18 | 2/9 | 20709 |
| 16384 | 3/3 / 3/3 | 7/9 | 13/18 | 2/9 | 29143 |
| Total | 9/9 / 9/9 | 24/27 | 43/54 | 9/27 | 29143 |

以上由九份实际report文件、冻结oracle和27份probe原文独立重算，与result、固定分母和派生artifact一致。三个末轮错误为：seed63/4096的handover_ticket_3返回null；seed41/16384的handover_ticket_3及calibration_batch_2返回null。它们是完成的模型回答中的错误值，不是设施不可用产生的unknown，因此保留事实未命中；不能把业务报告成功补算为历史事实成功。Markdown围栏可供事实诊断解析，但严格裸JSON仍失败，未放宽原评分。

106份provider记录各自关联正确会话和模型，全部HTTP200、completed、stream_done及usage可用；逐份request/response SHA重算匹配，引用集合与磁盘完整集合相同。106请求实际均为high、T=1、top_p=.95、max_tokens=8192。记录的各案最大输入与派生表一致，检查请求未见各案oracle canary。

九会话中的36份选定业务工具输出与公共回执逐字相同，私有raw SHA和工作区/参数/身份字段匹配。九次所选算法证据都有本轮直接POST /infer成功；算法消费行SHA与同案Java/DM时序行SHA一致，当前手册来源确实出现在RAG工具返回中。这里的full=true仅指所选真实业务链：DM承担CSV数据，IoTDB为部署/健康旁路；不能扩成所有PHM模块、IoTDB业务吞吐或真实设备诊断认证。

资源两套记录分别核验：runner共1121样本，峰14113MiB、最低余量2190MiB；控制器共1131样本，峰14088MiB、最低余量2215MiB。控制器各案首尾覆盖、线程正常停止、无采样错误且最大间隔不超过2秒；两套均满足768MiB门槛，不混合样本数。进程显存的[N/A]仍保留为null，Ollama size_vram是服务报告，不作独立物理驻留比例结论。

清理记录中八服务owner均与原登记一致、端口关闭；三实例/模板及进程退出有后验，三基础容器保留原ID后停止。卸载前固定runner身份一致，结束模型为空、临时alias不再存在；未将系统Ollama daemon或原模型缓存列为已删除。

## Key Conclusions — Five-step Decisions

| Claim | Fact | Reachability / misleading reading | Cost and impact | Scope | Decision / alternative |
|---|---|---|---|---|---|
| 9/9与24/27可并存 | report十字段与历史随机事实是不同契约；两者原文已核 | 若只引用9/9会掩盖冻结联合失败 | 误判可影响部署；保留两个分母成本低 | 本轮最终验收 | 接受分别报告；overall_pass=false，不能给生产自治通过标签 |
| 本组8K并不差 | 8K报告/链3/3、末轮9/9；原生三档均10/15但存在成对升降 | 每档仅三个PHM种子、固定顺序且共享模板，不能推出最佳长度或等效能力 | 低成本收窄统计语言 | 原生与PHM结论需分开 | 接受“未支持硬8K上限”；不排除长度、背景、采样和协议交互 |
| Thinking按任务分配 | 工具与短RAG的既有对照表现不同；本轮OpenCode实际请求均high | 本九案RAG工具是检索HTTP，不能把106条high请求说成已验证自动动态路由 | 静态分角色配置成本合理；普适质量宣称不成立 | 部署建议，不是新增路由实现 | 接受OpenCode high/8192、短RAG none/4096的受限配置建议；自动选择和任意任务收益未测 |
| 16GB可作受控串行部署 | 已归属共享服务及两套整卡采样过门槛，9条任务链完成 | 不涵盖并发、GPU reranker、新模型或其他硬件 | 复用当前配置合理；容量外推需另测 | 当前机器和任务协议 | 接受受控、可人工核验的部署建议；8K日常限制是保守操作策略，不是统计最优点 |
| 64K窗口不等于64K已测输入 | 原生最高15987、PHM最高29143实际输入；配置65536 | 将服务窗口当满容量验证会夸大边界 | 明确实际输入范围成本低 | 最终容量结论 | 接受“16K业务历史、约29.1K实际输入已测”；满64K及新压缩行为未验证 |

## F-14 — Explanation Boundaries Exceeded the Original Evidence

- **id**: F-14，与critic协调采用同一编号。
- **severity**: Medium；冷路径报告解释超出记录，未发现原始分数或Critical/High执行安全缺陷。
- **location**: `docs/research/phm-thinking-context.md:303,314,320–324`；`docs/research/artifacts/phm-thinking-context-final-phm.json` 的interpretation。现有`result.json.live_chain.scope`及`oracle/truth.json.probes`提供直接反证。
- **symptom**: 初稿将IoTDB列入本轮实际数据链，将历史事实探针称作检索/引用契约，并把RAG预算/Grade缺陷合并为旧原生8K漏工具的成因，使用“直接排除容量归因”的过强措辞。
- **impact**: 容易把旁路服务或不同实验路径的修复当作整链实证，误读为已排除所有长度影响，从而扩大推荐范围。
- **root_cause**: 汇总多阶段证据时未保持数据链、探针契约与因果路径的边界。
- **recommendation**: IoTDB限定为旁路；probe明确为历史字段/值和裸JSON；原生漏调用与RAG应用协议故障分别解释；只拒绝“8K必然不能调用”的硬上限说法。补明合成业务、固定工具、compact DTO及分阶段提示的工作流辅助范围。
- **verification**: 主任务已仅修正文和派生解释，本defender读回确认。原始九案、24/27事实和所有评分未改；两套GPU采样也已分别标明。
- **status**: **accepted-by-defender，修订已验证**；正式提交与tracking尚待主任务归档，不伪称closed。

F-14五步：事实成立，原文与同案scope/probes直接冲突；面向读者实际可触发误读；修正文案成本低且影响结果解释；属于本次交付范围；最小替代是分路径陈述并保留原成绩，已落实，故接受修订。没有理由改分、删失败或重跑以获得更好成绩。

## Provenance and Remaining Limits

artifact引用的七个来源SHA均已独立匹配；九result SHA、106对供应端字节SHA和36私有raw引用另行核验。本轮对既有原生45案核对当前摘要、失败分类及已归档结论，没有重新推理或重新审计全部历史实验。

| Read-back object | SHA-256 |
|---|---|
| Final PHM artifact | `41d9642ad0017d8f15d71dc1f0c6c6727101d6717fbd488660f9dc02fff48678` |
| Research report | `05ba65496768fc4de84fe149d9c2a937e6cc42a00ff859e4ed7d3bd4e2cff457` |
| completion.json | `5944b5e225625b0156edfbe9d4160244fa5b68fdd66f24cf344c3f1525d74dbf` |
| fixed-denominator-summary.json | `b9db9a3bb442b0a82c48fc8b63416fb251effc705c97a1f66822918cc7e9af30` |
| attempt-ledger.json | `123aafaa12103414d54a7f84525f4d040ac965028507fc2040b63138944236dc` |

九案分母完整不等于九个独立任务家族；固定顺序、共享题型和单次生成仍限制泛化。报告关于4B/更大模型的内容沿用先前有界证据，不构成同期同协议模型排名。所有真实业务数据均为合成测试输入，所获结论是原版真实服务上的受控工作流能力；不支持开放式自治或真实维护决策认证。本defender仅写本报告，现停止读写。
