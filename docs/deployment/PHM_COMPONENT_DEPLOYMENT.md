# PHM Component Deployment

本地复验时，在 `PATH` 中提供固定版 OpenCode 1.18.30 与 ripgrep。临时隔离目录首次执行时需要准备工具依赖，本机冷启动约 83 秒。测试仅对首次 grep 正对照允许 180 秒，随后的权限检查仍限 30 秒，服务运行时未改变。可运行 `uv run --frozen --no-sync python -m pytest tests/e2e/test_component_dotenv_isolation.py -q` 复验。

本指南对应 2026-09-12 的隔离集成工作区，单用户本机开发模式。模型选择与实测边界见 [evaluation report](../research/phm-16gb-model-selection.md)。所有路径均可按实际 clone 位置替换；不要覆盖已有工作区或模型服务配置。

2026-09-13 的 Thinking、输入长度和工具回包对照见 [optimization report](../research/phm-model-optimization.md)。容量通过、严格问答通过与真实工具链通过是三项不同结论。

## Reasoning Configuration

`LLM_API_DIALECT=ollama` 让RAG的LangChain Chat Completions请求使用Ollama支持的
`max_tokens`预算字段；默认`openai`继续使用`max_completion_tokens`。新PHM bundle显式设置
`ollama`。已有运行配置需在实际读取的`rag.env.json`加入该键并重启RAG，随后捕获请求核验，
不要改写已冻结的实验bundle。非法值在模型配置构造时明确报错，不根据URL或模型名猜测。
此配置不改变上下文窗口、Thinking开关或HTTP期限，也不改变GenerateSkill直接SDK路径的
独立`max_generation_tokens`。Ollama 0.24的四字段实测及旧预算失效证据见
[protocol diagnostics](../research/phm-thinking-context.md#observed-output-budget-transport-mismatch)。

`LLM_REASONING_EFFORT=none|low|medium|high` 仅控制 RAG 发给兼容 OpenAI 的供应端参数。未配置时省略该字段，保持原行为；非法值省略并告警，不打印配置值。供应端如何解释等级须实际验证。界面的 `mode=fast|thinking` 选择工作流，两者都使用模型配置；它不是这个模型开关。

生成新 bundle 时可追加 `--rag-reasoning-effort none`；它独立于 `--profile p0|p1|p2|p3|p4|g0|g1`。例如 `--profile p2 --rag-reasoning-effort none` 会为 OpenCode 开启 Thinking，而 RAG 明确关闭。修改 env 后重启本次 RAG；不要仅修改未被启动器读取的文件。

Profile 是实验配置，不能代替验收：p0/p2 使用同一 1/.95/top_k20/presence1.5 采样，只切 Thinking；p1 采用 Qwen 非 Thinking 建议采样；p3 为精确推理采样；p4 把输出预算增到 8192。g0/g1 使用 Gemma 的 1/.95/top_k64 采样、实验约束 presence=0/输出4096，只切 Thinking。所有这些 profile 固定 65536 总窗口，创建各自 alias，并在 Modelfile、OpenCode provider 与 agent 参数中记录配置。p5/p6 含原生诊断提示词，只在 `focused_eval` 中使用，部署生成器拒绝它们，以免误称部署了未发送的提示词。

上述值描述请求配置。本机 Qwen 的 Ollama 0.24 `--ollama-engine` 对应源码未接入 presence/repeat/frequency penalty；本次双请求诊断也未观察到输出变化，详见 optimization report 的 sampler audit。不要把更改这些配置项当作已经改变模型行为；换后端须重新核对参数与工具协议。

OpenCode Thinking 还需要 `reasoning=true` 和 `interleaved.field=reasoning`；配置生成器一并写入。实际请求和工具续轮必须再核验，不能只读 JSON。本次 Ollama 的字段为 `reasoning`，不同供应端须重新验证。该配置没有增加“思考耗尽自动关闭”的机制；既有重试边界保持原样。

PHM Entity 的 workspace 指引使用工具名 `knowledge_retrieval`。对接时可显式追加 `--knowledge-retrieval-alias`，保留 `rag_search` 并生成同内容别名，权限只增加该名称。两个名字均消费 RAG 的 HTTP `/api/retrieval`，不等同于内部 MCP 工作流。未启用时文件、权限、manifest 均保持原默认。本轮已生成 `data/phm_component/recommended-qwen35-phm/`，采用 p0、RAG none 和此别名；合成评测的业务工具不默认加入部署包，更换业务工具集仍需验收。

在相同目录布局下，可用以下命令复现这个配置到新目录，再创建对应模型 alias。这里复现的是配置，12案成绩还依赖报告中明确列出的工作流辅助和真实业务证据适配。

```bash
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python /home/outsiderzz/Projects/PHM-integration/RAG/scripts/configure_phm_component.py render \
  --output /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-phm-p0 \
  --model qwen3.5:9b --context 65536 --ollama-port 11434 --reranker-device cpu \
  --profile p0 --rag-reasoning-effort none --knowledge-retrieval-alias \
  --models-dir /home/outsiderzz/Projects/RAG/models/local_models \
  --opencode-bin /home/outsiderzz/.local/rag-phm-tools/opencode-v1.18.30/opencode
OLLAMA_HOST=127.0.0.1:11434 ollama create phm-qwen3-5-9b-p0:ctx65536 \
  -f /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-phm-p0/Modelfile
```

## 1. Prepare Dependencies

RAG 使用独立 Python 环境和已锁定依赖。没有 `local-models` extra 时可能解析为 API embedding，因此本机推理必须显式安装：

```bash
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG sync --frozen --extra dev --extra local-models --extra benchmark
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python -c "import torch; print(torch.__version__, torch.cuda.get_device_capability(), torch.cuda.get_arch_list())"
```

RTX 5070 Ti 需要包含 `sm_120` 的 torch wheel；以本次 `uv.lock` 和上面的实际输出为准。部署预检可复用原脚本，但 PHM 已提供统一 Web，因此跳过 RAG 自带前端：

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
./deploy.sh --dry-run --skip-frontend --skip-model --skip-embedding --skip-reranker
```

本次已安装的 pinned 工具：OpenCode 1.18.30 位于 `/home/outsiderzz/.local/rag-phm-tools/opencode-v1.18.30/opencode`；Web 的 Node 24.21.0 位于 `/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin`。原部署脚本自身另检查 Node/uv 版本，不能假定当前 shell 已满足；具体预检日志随交付保存。

Web 安装依赖：

```bash
export PATH=/home/outsiderzz/.local/rag-phm-tools/node-v24.21.0-linux-x64/bin:$PATH
npm --prefix /home/outsiderzz/Projects/PHM-integration/PHM_frontend ci
```

关联 Web 保持上游 dev `e9e2ca6c478a00f1104f5d1375abfb741d92fb05` 原样。其现有 TypeScript 检查有 4 项错误，已记录为上游限制；这里不修改它来制造构建通过。实际开发/浏览器代理验证使用下节生成的 RAG 外置 Vite 配置。该配置将 d.ts、Vite cache 和构建产物均重定向至 RAG bundle，避免修改关联仓库。

PHM_entity 使用同一 uv 环境启动已核验入口；其源码通过 `--app-dir` 导入，当前目录固定到 RAG bundle 的 `entity-runtime`，SQLite、画布与分析资产随之写在 RAG 内。Java data_module 使用达梦 DM 与 IoTDB，完整 PHM gateway、数据库与算法实例仍需真实测试环境；这里不隐式迁移数据或开发其他组件。

## 2. Render a New Bundle

生成器要求目标目录不存在；可创建父目录，但不会覆盖已有 bundle。以下明确使用已存在的 11434 Ollama。它的系统级资源设置不会因为生成了新 env 而改变。

```bash
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python /home/outsiderzz/Projects/PHM-integration/RAG/scripts/configure_phm_component.py render \
  --output /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-64k \
  --model qwen3.5:9b --context 65536 --ollama-port 11434 --reranker-device cpu \
  --models-dir /home/outsiderzz/Projects/RAG/models/local_models \
  --frontend-dir /home/outsiderzz/Projects/PHM-integration/PHM_frontend \
  --entity-dir /home/outsiderzz/Projects/PHM-integration/PHM_entity \
  --opencode-bin /home/outsiderzz/.local/rag-phm-tools/opencode-v1.18.30/opencode
```

本机权重目录只读取 BGE-M3 与 reranker，不迁移原业务数据。新工作区的 `data/`、Milvus Lite 数据库和会话库均独立。若修改 `rag.env.json` 的 `RERANKER_DEVICE` 等资源选项，须重启本次 RAG 进程并重新预热后测量；不能把不同设备配置的结果混在一组。

先检查已有模型，再创建alias并确认tag/digest；已有权重不需要重新下载。只有检查确认模型
缺失时才单独执行`ollama pull`。下面`OLLAMA_HOST`只作用于单条命令，不修改系统服务：

```bash
OLLAMA_HOST=127.0.0.1:11434 ollama show qwen3.5:9b
OLLAMA_HOST=127.0.0.1:11434 ollama create phm-qwen3-5-9b:ctx65536 \
  -f /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-64k/Modelfile
```

若需要受控的新Ollama daemon，另生成默认端口11435的bundle，在独立终端运行
`run ollama --bundle ...`。独立cache需先检查是否能复用已有模型；本机已通过正常模型迁移
接口完成相同SHA权重复用，见[cache reuse](../research/phm-thinking-context.md#local-model-cache-reuse)。
只有本地没有所需权重时才下载。该进程实际读取`ollama.env.json`：单并发、最多一个已加载
模型、f16 KV、Flash Attention和loopback bind。空cache不代表系统没有权重，也不应通过
放宽原系统目录权限复用模型。

## 3. Start Components

每个服务在独立终端运行，先前台观察错误。示例使用 shell 变量 `PHM_BUNDLE` 指定新配置，所有服务都通过同一个生成器加载，而非手工猜测 `.env` 的读取路径：

```bash
export PHM_BUNDLE=/home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-64k
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python /home/outsiderzz/Projects/PHM-integration/RAG/scripts/configure_phm_component.py run rag --bundle "$PHM_BUNDLE"
```

另外三个终端，将上面命令中的 `run rag` 分别换成 `run entity`、`run opencode`、`run web`。Web 终端要先设置上一节的 Node PATH。默认端口为 RAG 8000、entity 8002、OpenCode 4096、Web 5173。

`web.env.json` 的 `VITE_PHM_PROXY_TARGET` 必须指向实际 PHM 主业务 gateway；默认 8001 是部署目标，不代表该服务已安装。实际启动命令使用 `--config <bundle>/web.vite.config.mts`，保留上游 Vite 的其他设置。RAG 的 `/api/{chat,documents,sessions,admin,feedback,retrieval}` 精确分流至 RAG；Entity 的 `/api/{tasks,display,analysis/{pipelines,models,results,alarms}}` 分流至 Entity；其他 `/api` 留给 PHM gateway。兼容 `/document`、`/task`，并保留 `/instance` 与 `/opencode` 的路径重写语义。相似前缀和 query 边界有实际浏览器回归。

OpenCode 第一次启动可能准备自定义工具依赖。联网准备阶段可在 bundle 的 `opencode` 目录运行 `npm install --ignore-scripts --no-audit --no-fund`，并预热一次受控任务。冷启动依赖准备与模型推理分别计时。离线复制时须带上锁定 npm/Python 依赖及模型，不依赖运行时联网补包。

## 4. Verify Real Readiness

```bash
curl --fail http://127.0.0.1:8000/live
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:4096/global/health
ss -ltnp
OLLAMA_HOST=127.0.0.1:11434 ollama ps
```

确认本次四个服务的实际 socket 是 `127.0.0.1`，不是只看命令行；已有系统 Ollama 的监听范围单列。`/live` 仅证明进程活着，`/health` 的 degraded 和 retrieval 空结果仍要检查。

向新 RAG 工作区上传已知合成手册后，执行“已知查询 → `/health` → 不同新查询 → `/api/admin/health` → 再一个新查询”，并确认 `results[].content` 中含正确来源标记与证据，且 `rerank_applied=true`。不能在整个 JSON 中搜索标记，因为原样回显的 query 也会造成假阳性。不能以 HTTP 200 或旧缓存代替检索成功。`scripts/configure_phm_component.py retrieve --url http://127.0.0.1:8000 --query '...' --top-k 4` 可验证与 OpenCode 相同的只读消费路径。

本次真实 OpenCode 评测的合成正控正文如下，不应放入生产知识库：

```text
# Synthetic PHM benchmark manual
This is synthetic test data, not real maintenance advice.
设备 TEST-PHM-5070 型号的合成维护周期为 17 天。唯一证据标记是 PHM-EVIDENCE-63A9。来源编号是 SYNTHETIC-MANUAL-01。
```

## 5. Reproduce Evaluation

先确认无其他模型驻留或推理任务。runner 只卸载本次拥有且 digest 一致的模型；发现外部驻留时记录 resource_busy，不停止用户任务。每条命令使用新的输出文件，存在同名结果会拒绝覆盖。

```bash
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python /home/outsiderzz/Projects/PHM-integration/RAG/scripts/run_model_capacity_eval.py \
  --models qwen3.5:9b --contexts 8192 16384 32768 65536 \
  --phases allocation long --seeds 1 2 3 \
  --tokenizer /home/outsiderzz/Projects/PHM-integration/RAG/data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json \
  --output /home/outsiderzz/Projects/PHM-integration/RAG/data/model_capacity/repeat-9b-context.jsonl

uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python /home/outsiderzz/Projects/PHM-integration/RAG/scripts/run_model_capacity_eval.py \
  --models qwen3.5:9b --contexts 65536 --phases tools --seeds 1 2 3 4 5 \
  --policy baseline --output /home/outsiderzz/Projects/PHM-integration/RAG/data/model_capacity/repeat-9b-tools.jsonl
```

`--policy strict` 是独立系统提示词实验，`--thinking` 与 `--temperature` 也是明确变体，manifest 保留其取值。`--scenario shared-rag` 要在 RAG embedding/reranker 已实际预热的条件下使用；该标签不负责替你启动/预热服务。未提供可信 tokenizer 时只证明分配，不给长输入质量结论。报告附 tokenizer 来源和校验值；换机器需从官方仓库准备相同 revision 的文件。

真实 OpenCode 测试在新建临时 Git 样本内进行，限定读写文件、保留 session 和独立验证器结果：

```bash
uv --directory /home/outsiderzz/Projects/PHM-integration/RAG run --frozen --no-sync python -m scripts.model_capacity.opencode_eval run \
  --bundle /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-64k \
  --case code_fix --seed 1 \
  --output /home/outsiderzz/Projects/PHM-integration/RAG/data/opencode_capacity/repeat-code-1
```

另测 `rag_update`（先备好上述正控）与 `permission_probe`。`code_fix`/`rag_update` 的五次运行是同类任务的重复，不是五个不同真实仓库；不能据此估计任意工程的自主修复成功率。

跨 PHM 业务链的长历史数据、实际会话梯度与 provider 采集见 [system evaluation guide](PHM_SYSTEM_EVALUATION.md)。该流程区分历史记忆、重新取证、最终报告与完整实机验收。

## 6. Rollback and Production Boundary

停止本次前台服务或核对 PID 后发送 SIGTERM；恢复原入口即可，不修改原仓库数据、系统 Ollama 或全局 OpenCode 配置。新 bundle 可归档，模型 alias 可在确认未使用后删除；不要删除被其他 tag 共享的 blobs。

本配置明确为 `DEPLOYMENT_ENV=development`。部署为多人生产服务时，继续使用仓库已有生产文档与真实管理员密钥、显式 origins、Trusted Host、网络与身份边界。这里不把 CORS 当作隔离机制，也不把本地无密钥 OpenCode server 开放到公网。
