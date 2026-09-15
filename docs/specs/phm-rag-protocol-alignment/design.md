# Design

## Evidence and Gate

原始证据为rag-budget-v1/grade-contract-replay.json、budget-wire-observation.json和research/rag-budget-wire固定版本源码。前者复现relevance/result=yes经Grade未知字段忽略后路由rewrite；后者捕获max_completion_tokens=8192仍按别名4096耗尽。原九案结束、transport-probe-v1四案取得终态和双独立设计审查后才改业务实现；不得在基线运行过程中改代码。诊断不能替代修复后的真实效果验证。

## Minimal Changes

1. 只改core/prompts/domain_profile.py的general默认grade_system，明确“只返回JSON对象，必须包含binary_score，相关用yes、不相关用no”，使用双花括号使ChatPromptTemplate渲染为字面JSON。aviation_phm已有正确字段约定；只验证其不变。缺省grade_system的其他profile继承general默认，因此同样获得字段约定；显式自定义覆盖不改写。不增加prompt副本。Grade与_parse_relevance不变。
2. 增加显式LLM_API_DIALECT配置（openai默认、ollama可选），不根据URL端口或模型名称猜供应商。模型工厂按配置选择一个局部ChatOpenAI适配子类：调用父_get_request_payload后，把max_completion_tokens键移为max_tokens，保留计算完成的预算值及其余字典。仅Ollama选择该类，两个工厂共享选择逻辑。本次只支持并验证Chat Completions路径，不宣称Responses API兼容。未知配置值在配置构造时给出不含原值的明确ValueError，避免静默选择错误协议。
3. 选择使用已锁定LangChain的单一序列化边界，永久wire测试覆盖其私有方法升级风险；不手写完整SDK payload，不在额外body中复制固定预算造成bind覆盖失效。原调用若没有预算，适配器不凭空添加。若父payload包含冲突字段，以父类最终max_completion_tokens为规范化来源，最终只发max_tokens。
4. 本仓库PHM bundle已显式部署Ollama，因此其rag.env.json设置LLM_API_DIALECT=ollama；OpenCode配置和其他组件不改变。其他使用默认openai的部署保持行为。补充环境变量说明与CHANGELOG新增兼容配置；无既有REST/shared_state/schema变更。

## Contracts and Degradation

未知Grade对象和空对象保持False；须区分内部_grade/_agrade重试耗尽后的既有True回退，与外层execute/aexecute捕获异常时的PARTIAL/rewrite（达到重写上限则generate）。本修复不调整这些异常分支，不声称所有异常均rewrite，不把不可用转换成评分0。技能不新增消息或shared_state键，无持久化/并发状态。模型适配仅改请求字段名，不修复/重写供应端答案，不重试失败输出。不增加网络端点、密钥或权限，配置错误提示不含环境原值。保持Pydantic Grade现有保守语义。

api/main.py目前聚合generate、intent和per_doc_grade签名，未包含整体grade_system；本修复在api/main.py启动日志及api/routers/chat.py的/api/chat/prompt-status两处签名集合同时加入GRADE_SYSTEM_PROMPT和GRADE_HUMAN_PROMPT，使真实修改可被追踪；两处算法保持一致，更新tests/unit/test_prompt_signature.py和签名文档表。不更改generate/intent提示正文。

## Validation and Rollback

单元先红：general渲染golden（yes/no JSON字面值、无额外template变量）、原始未知键Grade负控、标准yes/no正负控；factory实际MockTransport捕获openai/ollama、get/custom、同步/异步/stream和invoke/bind预算覆盖，确保只Ollama重命名且Thinking/工具字段未损；实际Grade chain的结构化输出解析/路由测试，分别覆盖内部重试耗尽回退和外层PARTIAL路径，均不伪造0评分。进程内HTTP使用client fixture、mock检索/供应端，必须真实选择Ollama适配子类并捕获实发（不能只替换旧ChatOpenAI构造器绕过适配器），覆盖真实fast路由的8192字段及答案/来源；prompt签名随grade变化，其他集合仍纳入。无前端修改，不跑Playwright。完整单元+E2E矩阵一次，禁止与正式推理并行。

真实修复后独立登记原已暴露三问、固定条件，捕获全部请求、后端实际输出数、HTTP结果/来源、图路径和资源；以是否真正突破4096及保守路由为证据，不用单样本宣称显著性，不暴露新的45/9案留出。若未达到效果则如实保留失败，不增加未经登记的重试。回滚可撤销最小提交及bundle字段，恢复旧prompt/默认适配；既有模型/数据库不需迁移。
