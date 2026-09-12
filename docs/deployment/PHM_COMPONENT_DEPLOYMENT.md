# PHM Component Deployment

本指南对应 2026-09-12 的隔离集成工作区，单用户本机开发模式。模型选择与实测边界见 [evaluation report](../research/phm-16gb-model-selection.md)。所有路径均可按实际 clone 位置替换；不要覆盖已有工作区或模型服务配置。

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

创建 alias，并确认模型 tag/digest。下面 `OLLAMA_HOST` 只作用于单条客户端命令，不修改系统服务：

```bash
OLLAMA_HOST=127.0.0.1:11434 ollama pull qwen3.5:9b
OLLAMA_HOST=127.0.0.1:11434 ollama create phm-qwen3-5-9b:ctx65536 \
  -f /home/outsiderzz/Projects/PHM-integration/RAG/data/phm_component/local-64k/Modelfile
```

若需要受控的新 Ollama daemon，另生成默认端口 11435 的 bundle，在独立终端运行 `run ollama --bundle ...`，然后对 11435 下载模型。该进程实际读取 `ollama.env.json`：单并发、最多一个已加载模型、f16 KV、Flash Attention、独立 cache、loopback bind。不要让空 cache 冒充已安装系统权重，不要为复用 cache 放宽系统目录权限。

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
