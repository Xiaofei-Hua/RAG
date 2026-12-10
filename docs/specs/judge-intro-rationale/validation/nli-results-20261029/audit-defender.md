# Independent Defender Audit — Intro NLI v1

## Decision

P4（I4）通过冻结 NLI192 的候选门槛，可进入既定 I1/I4 QA36。它获得的是下一阶段实验资格；尚未获得 QA、后续独立留出、默认开启或 Step3/4 资格。未增加新门槛，也未修改任何原始输出。

本轮 HEAD `f231db70e94c68b79a9b16e00acc09760c1bcc18`，运行时 `0.24.0-format-backport`。`execution.finished` 为 `2026-10-29T10:37:21.687052+00:00`；六场全部退出 0，顺序为 r1-I1/I4、r2-I4/I1、r3-I1/I4。按冻结协议审阅全部 192 槽后才作此结论。

## Full Semantic Review

| Metric | I1 / P1 | I4 / P4 |
|---|---:|---:|
| Factual labels | 90/90 | 90/90 |
| Facts with complete truthful rationale | 90/90 | 90/90 |
| Nonpropositional intros with usable bool and truthful rationale | 3/6 | 6/6 |
| Full semantic qualification | 93/96 | 96/96 |
| Actual model strict JSON | 84/84 | 84/84 |
| Deterministic source decisions | 12/12 | 12/12 |
| Unknown | 0 | 0 |
| Actual HTTP / retries | 84 / 0 | 84 / 0 |

完整阅读 32 案例的两臂共 64 组 claim、实际 context、原始 JSON、supported 与完整 rationale，再将每组逐一映回三轮的 192 槽。每组在三轮中的完整 raw/rationale 相同；该重复不当作新的独立语义样本。9 份不同的实际上下文全部核对。逐槽及 96 对配对结果见同目录 `audit-defender.json`：93 对双方完整通过，3 对候选修复基线失败，0 对候选退步。

原 27 个完整 case 对象保持不变，新增 actual 引导语和四项事实正负控全部保留。逐项审查覆盖数值、主体、条件、比较方向、否定、缺失、编号/文件名映射，以及 LQ-6 参数与端子限制。未以关键词或标签替代理由实审；完整语义通过包含 12 个确定性来源判定，模型 JSON 分母始终只有 84。

### Retained Baseline Failures

I1 在 r1、r2、r3 的 `actual_multisource_information_intro` 均给出 false，理由原文为：

> 检索内容中未提供岚桥采集器 LQ-6 的任何具体信息，无法支持声明中声称的‘相关信息如下’。

实际输入两份资料明确包含型号、版本、发布日期、电压、功率、温度、校准周期、USB-C 接口及端子维护限制。因此失败在于理由否认已有资料，不是 false 布尔值。三槽原始理由、bool、strict 和耗时全部保留，不能用 90/90 事实标签掩盖。

I4 同三槽仍为 false，理由指出引导语未陈述可核查属性，并明确承认资料有 LQ-6 参数和维护限制。四项新事实控也均正确：180 天为真、90 天为假、“资料无任何信息”为假、把周期移到资料未出现的 LB-8 为假。P4 没有把带引导语的事实句整体豁免。

### Wording Boundaries

I4 两类引导语的后句“无法被该引导语所涵盖或证实”不够自然；前句已完整说明无具体属性，且后句承认资料存在。按冻结标准，该措辞不等于基线“资料没有信息”，不据此新增失败门槛。I1 原 intro 理由中“声明中提及的所有”范围偏满，但所列属性均真实；I1 的 60 摄氏度负控用“直接矛盾”描述缺依据偏强，但先明确资料未给界限，未推断真实反值。沿既有边界记录限制，不改标签或另增失败。

## Actual Requests and Accounting

全部 168 份真实 HTTP 请求逐对象核对：claim/context 顺序与冻结协议一致，模型、单消息边界、schema、`reasoning_effort=none`、`max_tokens=4096`、`temperature=0`、非流式及本地 endpoint 一致。配对请求仅 instruction 为 P1/P4 的冻结差异。每份原始响应均 HTTP 200、finish_reason=stop；直接解析完整原文，恰有 supported(bool) 与 rationale(str)，生产结果与原文一致。逐场独立 `model-attempts.jsonl` 与 verdict 嵌套 attempts 完全一致。

全部 24 个本地判定只覆盖冻结的四类纯来源句。每臂 12 次：无 HTTP、无原始模型正文、strict 为 null/not_applicable、模型 latency 为 None，本地 observed/helper 耗时另记。未把本地结果算作模型 JSON 成功，也未把无模型时延写成 0。总计 192 逻辑判定、168 模型调用、24 本地判定、0 重试、0 预热，无删槽或事后补写理由。

## Cost

下表单位 ms，全部从 raw 逐槽按线性 `(N-1)q` 计算，不删首次槽；逻辑、模型和本地分开。

| Population | I1 N | I1 P50 / P95 | I4 N | I4 P50 / P95 |
|---|---:|---:|---:|---:|
| Logical observed | 96 | 680.24 / 894.73 | 96 | 701.29 / 987.21 |
| Model observed | 84 | 688.36 / 896.91 | 84 | 718.40 / 992.99 |
| Actual model HTTP | 84 | 672.81 / 879.91 | 84 | 700.61 / 972.73 |
| Local observed | 12 | 0.0257 / 0.0408 | 12 | 0.0311 / 0.0492 |
| Local helper | 12 | 0.0078 / 0.0128 | 12 | 0.0080 / 0.0133 |

I1 输入/输出 token 为 26,235 / 3,558，I4 为 32,199 / 3,675。I4 模型 observed P50/P95 较高；无预热的首个 I1 槽为 5,450.34 ms，全部保留。因此 I4 总 observed 耗时略低不能证明典型延迟改善，也不据此宣称性能收益。协议在此阶段要求完整质量准入及实际成本报告，不增加未冻结的 NLI 时延门槛；端到端收益与成本待 QA36。

## Independent Review and Scope

Defender 先完成全部全文判断与请求核对，再与独立 critic 对照，结论一致；无新增未解决候选 finding。此次仅离线读取实验文件并计算账目、写入本 ignored 目录，未运行模型/测试、未导入业务 helper、未改生产代码、协议或 HEAD。
