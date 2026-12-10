# Defender Report — Final Holdout Selection

**Review date**: 2026-09-15
**Scope**: final-holdout.md、selection.json及P12/selection辅助函数的有限源码核对。仅只读与SHA计算，未运行测试、模型、服务或生成题目；只写本报告。

## Decision

当前修订设计 **Critical 0 / High 0，可进入原生控制器实施与冻结审查**。选择P12作为需要被检验的候选合理；已暴露探索严格9/15并不预示它能达到41/45，允许完整保留不达标结果。临时控制器与真实执行尚未验证，本报告不提前授予结果通过结论。

## Selection and Scope

P12源码实际使用Thinking开启、温度0.7/top_p0.8、每生成8192，保留明确source/sources类型、DOC编号及等待工具证据的通用政策；与设计相符。旧0.24的presence_penalty仅作为请求参数记录，不称已生效。选择理由区分P12与同总分P13的提示差异，没有新增oracle指导、修复答案或改评分。

selection声明的三个新seed与六个已暴露seed不相交，3×3×5为45案，工具固定18案；阈值保留严格≥41/45且工具18/18。4096/8192/16384为输入目标，65536为总窗口，8192是每次输出上限；六次生成仍共用原180秒预算，不把六个8192或单请求期限当成整案放宽。资源未知、未执行与模型答错分开，null不填0，失败不移出原分母。

PHM另有9案/27末轮事实，采用OpenCode high/T1/8192与RAG none/T0/4096的独立服务组合，明确不注入P12政策、不增加自动路由。它不是原生P12的同构部署，也未被本轮短题探索整体验证。report≥8/9、链9/9、末轮事实≥25/27、余量768MiB及严格JSON另列的边界保留；实际PHM操作还须独立登记，不能把原生分数替代PHM验收。

## Execution Clarifications and Five-step Decisions

1. **Selection gate**：独立源码核实既有 `selection_evidence`只验证phase/profile、exposed类型及seed不相交，并不保证CLI等于fresh_seeds/lengths。错误CLI可通过该辅助检查，影响固定比较依据；补充首次加载前的完整manifest核对成本小且属于本任务范围。已读回设计要求45唯一schedule精确等于登记笛卡尔积，并校验18工具案、backend/model/profile/options/thinking/policy/tools/tokenizer、case/代码/selection SHA。接受此最小外层门禁，不要求改生产辅助函数。
2. **Unknown terminal ownership**：直接调用旧run入口会受其finally清理行为影响，不能只靠外层等待规则保证未知任务不被卸载。主任务已将执行细化为调用原 `execute_case`及现有load_check接口，保留原评分/参数，由临时控制器负责生命周期；每生成前后验证daemon/runner，unsafe即保留服务并列出剩余案。该替代切断不明任务被finally清理的路径，范围限实验控制器，接受设计修订，待实际代码复核。

以上依事实、可触发性、影响成本、既定范围和等价替代五步裁决。独立daemon使用原二进制及已迁移缓存，启动前验证系统空驻留/目标端口空闲；仅所有评测与流式调用明确终态、卸载后ps为空，才停止身份一致的自有daemon。未知、等待超时和清理成功均不能替代任务完成，不重启/重发未判定工作。

## Frozen Evidence and Pending Verification

selection SHA256独立重算为 `e7fe2d247e62018e5a79502aedadc39a4abf95fbe593aeae404db6ae730a2325`，与设计引用一致；四份选择依据文件的SHA均与登记匹配。本审查核对了登记中的暴露列表，不将它夸大为对整个历史库的独立穷尽搜索。

临时原生控制器的完整门禁、进程归属及终态实现，准备产物与实际45案，后续PHM9案及最终提交/审计仍待相应证据。固定模板、有限seed、模型采样和两种不同部署范围必须在结果中保留；不因失败更换候选后继续称同一留出，也不把失败当成需要隐去的实验事故。
