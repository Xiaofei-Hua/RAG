# Final Qualification Design — Independent Defender

## Decision

评审日期：2026-11-06。对象为 `docs/specs/rag-final-qualification/{requirements,design,tasks}.md`、不含题目的 `validation/protocol-template.json`，以及相关实际执行源码；包含冻结前已修正的分臂 wire budget 描述。

独立结论：当前设计无新增 finding，无未处置阻断，可冻结并执行 144 个真实 API 请求。此结论只批准资格实验设计，不代表留出通过或可以默认启用。已阅读独立 critic 报告；其当前 findings 为 0，无待逐项裁决条目。

## Baseline and Benefit

P0 是合理的产品参照。`utils/env_utils.py:79` 确认当前源码默认模型为 qwen3.5:9b，默认关闭的实验策略与 U1 在同一源码、隔离运行时和题集比较，回答的是“完整组合相对当前仓库默认是否有净收益”。这不证明未知现网配置，也不等于对旧实验臂全面支配。设计第 9–11 行公开将未来默认决策的比较对象改为 P0，并保留旧 9F、正式 504 等原协议和原 FAIL/None；因此它是一项揭题前明确的方法修订，不能用于追溯改判。

旧 9F 的快速但未完整合格表现可以继续说明成本取舍；将它设为唯一必须无成本超越的产品基线，会把省略用户义务获得的速度混入必须达到的目标。当前任务不需要追加第三臂才能回答相对默认的收益问题。相应限制是：本轮不能宣称胜过所有旧臂、最优组合或单因素因果贡献；旧异题分位数不能代替同题实测。收益阈值、质量义务及两模式组合必须按设计第 14–16 行同时冻结，再首次揭题，不能根据 Fast 结果修改随后 Thinking 的组合。

## Configuration and Execution

- U1 必须在 Fast/Thinking 使用同一完整组合，设计已正确覆盖此点。`core/retrieval/planner.py:143` 的 typed comparison 会改变共享检索计划；不能将 Fast E11 与旧 C2 的独立通过简单相加。`models/llm_models.py:177` 只对限定用途绑定策略，agent/rewrite 不在该用途集合。
- `scripts/control_call_options.py:3` 的 19 项全部由模板显式固定，U1 启用项均有映射。`tests/integration/run_thinking_qa_probe.py:41` 合并 common/arm 后生成实际选项；模板其余 5 项由 `scripts/acceptance_runtime.py:91` 和 `scripts/run_acceptance.py:214` 固定为相同值。P0/U1 不命中 `configure_frozen_arm` 的旧 E5/E6 等提示覆盖。
- 最新预算描述符合源码：`agent/eval/judge.py:364` 仅在 scoped flag 开启时设兼容，`models/llm_models.py:118` 才将字段改为 max_tokens。因此 P0 保留 legacy max_completion_tokens，U1 仅 judge 映射 4096；这属于真实组合差异，不得宣称所有实际 HTTP 字段/有效预算相同。名义工厂上限来自 `utils/env_utils.py:81`，实际输出、停止原因和报告 usage 仍须按现场证据解释。
- 模板尚不是直接执行文件。按已写明的组装步骤，为两模式分别补入 `configuration.mode`、6 项 `schedule.sequence`、原样 cases/corpus，使用各自输出根后，现有 controller 可执行；这是模板到既有 runner 的必要展开，并非额外生产改动。`run_thinking_qa_probe.py:140` 不因单场 runner_exit=1 停止后续场次，`run_acceptance.py:274` 只将 query 发给 API，不发送 manual 标签。

## Quality, None and Attribution

原 manual 的事实、比较结论、条件、单位、否定和正文引用仍是用户质量义务。REQ-002 与设计第 19–22 行禁止候选新增实质退步及目标失败，同时要求说明核验错误对发布、警示和 confidence 的实际影响。这个分层边界合理：不要求每个内部措辞、未校准置信数和所有次级指标全面更优，也不把共有评价错误改称无影响。候选与基线的用户任务均须实际逐槽核对，不能只比较自动分数或最终数字。

12 题 × 3 轮 × 2 臂 × 2 模式 = 144 请求；每模式每臂 36 槽，12 场各一次原 native 预热。Fast P50 比值不高于 0.80、Thinking 不高于 0.75、P95 均不高于 1.05 已固定。全原始槽的线性 (N−1)q 替代既有成功样本/nearest-rank 摘要，失败及缺测保留，不完整不能取得完整资格。`run_acceptance.py:94` 的无关键词 None、旧 runner_exit 和 summary 都不能代替完整手工结论；未报告 usage 也不能推成零成本。12 个问题簇的重复只支持有限配置的描述性结论。

P0/U1 比较识别的是完整部署组合的净变化。共同 backport、设备、预热与检索环境使本轮两臂可比较；不能据此把提供方修复归因给提示策略。真实物理 HTTP、生成子集和零生成适用率应随总延迟一起披露，避免把少数窄场景的跳过生成扩称普遍收益。

## Critic Adjudication and Limits

已核对 `final-qualification-design-critic.md`：当前 Critical/High/Medium/Low 均为 0。其对基线、共享 typed、预算字段和执行映射的陈述与本次独立源码核对一致，无需接受未经验证的新增门禁或扩大修复范围。

留出通过仅进入另行冻结的 Fast/Thinking 混合并发 4、至少三轮验证；第 3 步排队/背压与第 4 步完整可核验段落仍分别按实测收益和安全契约判断。共享开关不得在某模式失败后机械拆分推广，实际部署须匹配已验证运行时并保留精确回滚。这些是设计第 31–33 行已有的后续条件，本评审不提前替代其证据。

本次只读无题设计、模板、执行源码与 critic 报告；未读取任何封存 case/corpus/heldout protocol 或组装后的含题协议，未读取 .env，未运行测试/模型，未修改源码、协议或 HEAD，未提交。既有矩阵和冷路径验证结果引用已归档事实，本轮未重跑。
