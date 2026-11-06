# Independent Local CONTROL Release

## Delivered Scope
2026-11-06，独立critic/defender放行后，**本机已启用CONTROL_LLM_NO_THINK_ENABLED=true**，只关闭intent/grade思考；模型保持qwen3.5:9b。主Ollama使用已测0.24.0-format-backport，原0.24二进制保留。本地.env开关生效已由新进程实测；库通用默认仍false，其余生成/检索/judge/预算实验开关全部false。没有把0.31.2或U5组合设为默认。

原工作区已合入本任务截至811f625的已评审/测试提交；用户原18项未提交改动与两份原未跟踪冷路径评审内容保留。比较问题带额外属性/保修子问时保留完整原计划的修复已合入；相应实验路径仍按开关限定，不宣称自由生成所有比较已解决。

## Evidence and Benefit
旧CONTROL单因子36实际API：18配对发布正文、生成输入、逐claim检查相同；原共享优化生成配置首受检正文P50 25.595→8.372秒（-67.29%），P95-60.60%，控制等待-92.26%。另独立核fresh8题全部50实际控制收据，分类/相关性合理，置信差异未跨原路由阈值。旧探索/整体U5失败标签均保留，新的有限本地放行不追溯改判。

本次原定两条legacy预算边界C3各一次：控制四调用2.703秒，对应历史同输入45.224秒；agent/generate完整payload相同，judge原策略保持。两条最终仍是180秒安全限额通知，confidence/grounding=None、action=block、有效答案TTFT=None；未发布未经原核验的候选正文，不能称2/2问答成功或legacy整答提速。

释放预算后实际HTTP14→22（judge6→14），包含7次ReadTimeout、4次CancelledError及逻辑4个completion_unknown。额外尝试和未知usage保留；不声称调用总数、总token或GPU总成本减少。实际成本瓶颈仍是legacy核验。上述边界足以支持已评审的CONTROL独立交付，不把更多已失败生成因子一起开启。

## Deployment Confirmation
实际主服务四个原控制载荷完成200/正常stop，JSON均为正确rag_query/yes，无隐藏思考。耗时约1.095、.359、1.013、.344秒。新进程验证intent/grade绑定reasoning_effort=none；fast/generate/judge无该选项，全部其它候选flags关闭。模型digest相同，4096、全GPU8,649,499,264字节。

应用保持原localhost:11434/v1端点；原服务OLLAMA_HOST=0.0.0.0:11434，本次沿用原监听，现有服务环境/用户及模型文件保留，只新增独立二进制与ExecStart drop-in。两个准备检查曾在发送模型调用之前自动回滚：首次服务尚未监听，随后确认脚本误限定127.0.0.1而原配置是等价localhost。改为有界就绪轮询、保留已有本地别名后四次确认通过；这些不是额外模型质量试验或隐藏补跑。原二进制与配置回滚路径实际可用。

此主机没有正在运行的RAG应用systemd服务；配置对本仓库下一次正常应用启动生效，且新进程用途策略与实际主模型服务已确认。没有宣称已经替用户启动网页服务。

## Validation and Limits
scopefix完整后端矩阵2696 passed、6 skipped；合入用户工作区后，控制策略/查询规划/比较范围/选择/控制与JSON-SSE定向195 passed（1既有jieba warning）。没有业务或前端新增改动，不重复全量矩阵或声称执行Playwright。

C3原runner的comparison_eligible=false/identity_stable=false保留：运行中只有docs提交改变HEAD，业务代码和实际payload没有改变；本smoke不包装为新的正式速度资格。原协议描述字段prompt_arms沿用旧“evidence-led”措辞不准确，冻结文件不回写；实际flags与wire明确是legacy生成。

## Rollback
本地.env将CONTROL_LLM_NO_THINK_ENABLED设为false；移走本次专用/etc/systemd/system/ollama.service.d/20-rag-format-backport.conf后执行systemctl daemon-reload及restart ollama.service，即恢复原/usr/local/bin/ollama。原模型、override.conf和二进制均保留。完整原.env只在本机受限/home/outsiderzz/.local/state/rag-rollouts/20261106-control-no-think/保存，不提交或公开其内容。

## Remaining Work
快速正文引用/多属性比较的失败生成组合保持关闭；本次没有解决全部自由生成或核验问题。Step3并发需在合格精确范围下另做实际混合负载；Step4仅隐藏生成但保留整答检查的路线已有有限no-go，不冒称新的段落发布契约已经验证。当前长期goal仍未标完成。

## Evidence
- review/independent-release-final-critic.md / independent-release-final-defender.md：独立交付和部署范围裁决。
- validation/independent-local-release-20261106/legacy-smoke-and-rollout.tar.gz：所有实际调用、终态、原配置诊断、部署确认及回滚准备记录；不含.env备份。
- validation/control-only-legacy-smoke-v1.json：事前冻结两题；control-only-legacy-confidence-audit.md：条件权重更正。
- requalification-results-v2.md：原36单因子API；rag-final-qualification/validation/v2/results：原独立组合FAIL及50控制收据。
