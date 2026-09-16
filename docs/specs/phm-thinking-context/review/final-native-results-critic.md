# Critic Report — Final Native Holdout Results

**Review object**: `data/phm_system_eval/thinking-context-v1/final-holdout-v1/native-execution-v2`，冻结selection、语料、源码与启动恢复记录。

**Review mode**: 冷路径结果证据评审；只读JSON、原始流及日志，独立纯函数重算，不运行测试、模型或服务。

**Review date**: 2026-09-16。

## Disposition

- 新增Critical/High/Medium/Low均为0，未发现本轮原始评分、分母或终态归属错误。
- 结果可接受为本次固定协议的原生留出证据。严格30/45，未通过冻结的至少41/45门槛；工具18/18单项通过不能替代联合门槛，不能宣称整体原生验收通过。
- `praise (non-blocking)`：全部45案及失败原文保留，输出耗尽有明确服务端终态；没有将未执行、超时或资源未知填成模型0分，也没有把原生模拟工具成绩写成真实PHM成绩。

## Independent Verification

1. 45份冻结case SHA匹配，ID与完成顺序对应manifest；`completion.json`列45个completed、零not_executed及`safe_terminal=true`。首轮启动错误的45个未派发记录独立保留，不加入本轮质量分母。
2. 从冻结`focused_cases.py`仅提取纯`grade_answer`和`execute_tool`，重算45份`answer_grade`全部字段、最终score及36个工具事件，均与落盘一致。没有导入或执行模型后端。
3. 81次正式生成的完整流文件集合、末记录`done=true`、content/thinking/tool_calls拼接、usage与done_reason均对应response和result。工具续轮的实际messages逐轮对应上轮assistant原文及合法DTO；全部请求使用冻结P12 policy、options加case seed，Thinking开启，oracle canary未出现在请求中。
4. 162份逐生成前后load记录均等于本轮初始load owner；每次驻留记录均为同一模型digest、context_length=65536。输入预算记录与steps一致，实际usage未触发已冻结的输入下界/上界拒绝条件。此结论不等于证明所有潜在截断均可检测。
5. 13份源码快照、当前执行登记所引用文件和启动恢复登记SHA核对无差异。服务日志的82次`POST /api/chat`与81次正式生成加1次预热相符；另有一次show和一次generate卸载，没有把预热计为第46案。

## Scores and Failure Classes

| Target content tokens | Strict | Tools | QA | Output limit | Actual input range |
|---|---:|---:|---:|---:|---:|
| 4096 | 10/15 | 6/6 | 4/9 | 4 | 2273–3712 |
| 8192 | 10/15 | 6/6 | 4/9 | 4 | 6369–7854 |
| 16384 | 10/15 | 6/6 | 4/9 | 5 | 14562–15987 |
| Total | 30/45 | 18/18 | 12/27 | 13 | 2273–15987 |

题型严格通过分别为multi_hop 8/9、version_conflict 2/9、missing_evidence 2/9、tool_single 9/9、tool_chain 9/9。

13个`output_limit`全部是服务端`done=true`、`done_reason=length`、`eval_count=8192`且最终content为空；不是HTTP超时、缺失usage或可见JSON截断。只能说本次预算内没有最终答案，不能把它们统称为已证实的事实遗忘。

另外两案为明确`stop`的0分：

- `missing_evidence-s4101-t4096`输出`sufficient`及48天，预期为证据不足、days=null，来源也不符；这是事实和来源错误，虽可解析为JSON仍失败。
- `missing_evidence-s4303-t8192`的status和days正确，但把两个DOC编号拼入单个source字符串，未等于要求的唯一来源。类型与JSON语法通过，来源契约失败；不得称为事实错误或JSON语法失败。

因此JSON语法32/45、schema 31/45、非来源字段诊断31/45与严格30/45应分别呈现。诊断不回写或放宽主评分。

## Resources and Terminal Ownership

正式生成有3764份非空、无None的GPU样本，峰值12322MiB、最小余量3981MiB；81次usage已知。输出合计181070 token，包含Thinking生成，不是最终答案字符数。2016.313852秒是45案`elapsed_s`之和，生成调用计时之和为2013.137812秒；两者均不应称为含启动、预热和清理的完整运行墙钟。最长一案98.931638秒，45案均safe，无超时/不可用/null结果。

历史boot为`fe1fb1bb-4a9e-4ccf-812a-71792a854a6d`，daemon PID 142716/start 1862125，唯一模型runner PID 142810/start 1862226；argv绑定既定权重digest。`before-unload.json`与全部逐生成身份相同；卸载回应为done/unload，随后ps观察从同模型驻留到空；`daemon-stopped.json`记录exit0、端口关闭。

后续主机重启不改写上述落盘终态，也不使旧boot/PID成为新PHM阶段的当前所有权证明。`startup-recovery.json`里的“running”是当时恢复登记，最终状态由本次completion及清理记录补充，不要求改写历史登记。

## Interpretation Limits

- 45案来自15个基础场景跨三种长度的配对，不是45个独立业务情境。三个档位同为10/15并不代表能力相同：4K到8K有两案转好、两案转坏，8K到16K也有一好一坏；本次单次顺序实验未给出统计显著或等效结论。
- 65536是配置窗口，最大实收输入15987。没有实际填满64K，不能据此评价32K/56K问答或整体系统长历史边界。
- 工具18/18证明本套模拟DTO、工具选择及跨轮依赖协议通过。这里无实际RAG、Java、数据库或算法服务，且是隔离模型显存场景；不替代后续真实PHM九案及共享显存验收。
- 保留旧0.24后端参数实际生效边界：请求presence_penalty=1.5不代表旧采样器执行该参数；不能据本轮成绩单独归因于该参数或Thinking。

关键原件SHA：selection `e7fe2d247e62018e5a79502aedadc39a4abf95fbe593aeae404db6ae730a2325`；corpus manifest `d54f730c1e60eb241091510225a582694cdb7ede6be0587f7e219285a18bf8d6`；completion `62fe3c19e20760f34faa0e1bfb7dfcd677c55a9d9a47f35a9d48c27b533cefa0`；daemon-stopped `f3fba96726860575b159ac8c18fca250f9563faf8bbd7d9d591eb44ba52db485`。

本轮仅新增本报告，未修改原始结果、评分、执行器或其他组件。没有新增finding需要修复，后续主报告应保持上述失败与范围限制。
