# Critic Report — PHM RAG Protocol Alignment Implementation

**Review object**: 当前工作树git diff、新增untracked测试/golden及 `protocol-alignment-v1` 红绿与矩阵中断证据。

**Review mode**: 完整critic的有界静态实施审查；独立读取源码和日志，不重跑测试。

**Review date**: 2026-09-15

## Summary

- 当前所审实现新增 Critical: 0；High: 0；Medium: 0；Low: 0。
- 协议适配、general提示和签名修改符合已批准设计；已有定向证据为69 passed，补覆盖后137 passed。
- **完整矩阵未通过，尚不能交付。** 首轮执行出现实际外部I/O并被按身份终止，session10661的exit143由主任务报告；原stdout没有完整成功摘要。离线矩阵、后续真实对照及commit/tracking仍待闭环，静态C/H为0不能替代这些门禁。

## Findings

本次静态差异和已读定向证据中，未发现新的可触发阻断缺陷。矩阵中断作为明确未完成的验证门禁记录，不推定为本协议适配引入，也不以部分进度冒充通过。

## Implementation Assessment

### Serialized Budget

`utils/env_utils.py`仅增加默认openai的LLM_API_DIALECT。`LLMConfig`通过default_factory读取该配置，构造时只接受openai/ollama，非法值错误不打印原值。两个工厂都实际使用 `_chat_model_class`；默认仍为原ChatOpenAI，Ollama选择局部子类。

`_OllamaChatOpenAI._get_request_payload`只在父方法完成后将max_completion_tokens移为max_tokens。默认值、bind/invoke和双键冲突先沿用父类既有优先级，因此没有另塞固定8192或覆盖调用方最后预算；缺预算不添加。Thinking、工具、messages和结构化输出仍由父类生成。未修改GenerateSkill直接SDK调用、重试、解析、缓存策略或响应内容。本结论限于设计约定的Chat Completions路径。

`tests/unit/test_llm_transport_contract.py`的40组合覆盖2工厂×4调用模式×5预算来源，每组合实际执行openai/ollama两请求并移除预算键后比较整个payload；断言工具及high参数保留。MockTransport安装在真实类的HTTP客户端，Ollama子类被选中，没有仅mock旧构造器而绕开适配器。无预算、冲突优先级及非法dialect/新bundle启用均有永久断言。HTTP E2E另有2dialect×3reasoning设置，经真实fast route及factory发8192，并检查答案和来源；不是只断言工厂构造参数。

### Grade and Degradation

general唯一默认grade_system明确JSON、binary_score和yes/no，并正确使用双花括号。human模板未被改写；没有把expected或已知答案拼进生产prompt。general YAML缺省继承，aviation显式覆盖保持原字节。

新增两份golden与源码按相同context/question渲染一致；模板变量仍只有context/question。`test_real_grade_chain_routes_schema_results`经真实Ollama适配器、json_mode、Pydantic Grade和同步/异步Skill执行，分别覆盖yes/no、relevance/result未知键及空对象。路由与metadata符合原语义，且不生成messages/state_updates。

异常测试独立区分内部调用耗尽→generate，与外层输入提取异常→PARTIAL/rewrite，并断言不产生score；Grade实现自身未修改。它们没有把原始未知对象False与内部异常True混称为相同降级，也没有加入自动重试恢复或放宽质量评分。

### Signatures and Deployment

启动日志和prompt-status按同一顺序，在原四字段后追加整体Grade system/human。所有原字段的漂移回归保留，新测试还同时变更两处Grade绑定并核对启动日志与endpoint签名。

独立只读解析旧提交 `e71d06eb0ee2d8e0530b0efd8598316030cb9549`、当前默认常量与YAML，重算签名与 `prompt-signatures.json` 完全一致：

| Profile | Previous aggregate | Current aggregate | Prompt text |
|---|---|---|---|
| general | b5fc0bfa4d63 | e09be439d61b | 仅grade_system改变 |
| aviation_phm | 8c6005f24656 | 07e89bc8be19 | grade覆盖未改变，签名变化来自集合扩大 |

PHM新bundle仅增加显式ollama字段；部署说明要求修改实际读取配置并重启，不回写旧实验bundle。`.env.example`、CHANGELOG与部署文档均区分字段名、Thinking、上下文窗口和HTTP期限。额外缓存复用说明属于文档变化，不引入生产下载或服务行为。

## Validation Evidence

以下均为独立只读核对主任务保存的stdout，未由本critic再次运行：

| Evidence | Observed result | Interpretation |
|---|---|---|
| red.log | 59 failed / 10 passed | 含工具strict与SSE fixture问题，保留但不能全部算作目标缺陷红证据 |
| red-v2.log | 51 failed / 18 passed / 4.29s | 修正fixture后，预算、prompt、签名及HTTP Ollama路径的真实红证据 |
| green.log | 69 passed / 4.26s | 对应实现转绿 |
| green-v2.log | 137 passed / 4.34s | 补充覆盖及旧定向回归转绿 |
| full-matrix.log | 停在87%后的部分进度，无完整成功摘要 | 被终止的完整矩阵，不计通过 |

`matrix-terminate-owner.json`保存当前boot、PID101633/start1190338、正确RAG cwd与 `python -m pytest tests/unit/ tests/e2e/ -q` argv，并说明SIGINT无效后为停止非预期下载而SIGTERM。`matrix-after-terminate.json`确认该pytest不存在、11434驻留为空。主任务报告的下载FD和外部连接是此次中断原因；这两份清理文件证明收尾，不证明未完成的测试均通过。

## Reviewed Bytes and Pending Closure

关键实现SHA256：

- `models/llm_models.py`: `3e763dbc470e5f611f6a82ff0975237dbe5e25687b98886f196854d1c317a6cc`
- `core/prompts/domain_profile.py`: `96b77406553ba4302d8283987703148a52568bdaf5730f391f35fb6abc3c22ea`
- `tests/unit/test_llm_transport_contract.py`: `693708c666829580a2e84511a8c1bc4045e905e74854ab03891be60ba793b07f`
- `tests/unit/test_grade_prompt_contract.py`: `9b693d3a9a7a9d1e71a51596130cdf49b31e9f36dfd8249f8e632307ed0296bb`

`praise (non-blocking)`：修复集中于已实证的字段和prompt单点；实际wire、结构化链及HTTP层互相补充，默认openai负控与旧原始失败均保留。

后续只需在本报告追加实际闭环：定位并密封矩阵外部I/O，保留此次中断，再记录离线完整矩阵终态；若代码/测试变化，复核相应diff。之后按独立登记验证真实预算与RAG效果，不能由MockTransport成功推出模型会按字段回答或在180秒内交付。提交哈希、tracking与真实实验结果尚未填写，不提前closed。

本轮未执行pytest、模型、服务、构建或下载；只读差异、测试、原有日志，并对prompt常量/golden/签名作轻量纯数据核对。仅写本报告，原始数据和业务代码均未修改。

## Offline Matrix Completion — 2026-09-15

本节更新前文“离线完整矩阵待完成”的状态；首轮exit143仍是独立保留的历史中断，不能改写成同一轮通过。

已独立读回 `offline-matrix-registration.json`：命令为 `uv run --frozen --no-sync python -m pytest tests/unit/ tests/e2e/ -q`，明确覆盖 `PYTHON_DOTENV_DISABLED=1`、`HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`、`OPENAI_BASE_URL=http://127.0.0.1:9/v1`。这次恢复既定离线环境，没有为该轮新增实现修改；前文列出的两个实现和两个新增测试SHA均与当前字节一致。

`full-matrix-offline.log` 已达100%并显示 **1724 passed、9 skipped、3 warnings，104.10s**。`offline-matrix-completion.json` 明确exit_code=0、控制器耗时107.03s；后者含进程控制开销，不能替换pytest自身的104.10s。日志SHA256为 `cba00b00a506086d480971f63d36702f8e3398f9e2849d44e3daa70fe3bf2457`，completion SHA为 `497a400b117e562de03950a5a6ca56a07f1a6b208c725d398748a6858376d1a7`。原中断及其清理证据继续由 `verification-before-offline-retry.json` 单列。

**Current disposition**: 静态新增C/H仍为0，定向137项与此次离线完整矩阵均通过，工程测试门禁已补齐。修复后的真实模型/RAG新对照仍未执行；不能据密封测试推出模型质量、有效8192长生成或整案180秒通过。commit/tracking及真实效果验证仍由后续独立证据闭环，本节不称已完成交付。

本次追加仅核对已有日志、登记和文件SHA，没有运行测试、模型或服务。
