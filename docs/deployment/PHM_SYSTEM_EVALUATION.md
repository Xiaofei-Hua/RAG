# PHM System Context Evaluation

本流程把真实 Web、OpenCode、Ollama、RAG 和 PHM_entity 串联起来，评测“设备→架次→时序→算法结果→维修依据→报告”。以下第 1–3 节保留早期合成 HTTP 契约回放的复现方式，`full_system_verified=false`。后续已在 RAG 自有目录启动原版 Java、DM/IoTDB 与算法实例，真实链路入口及严格取证规则见 [live evaluation](PHM_LIVE_EVALUATION.md)。两批原始数据和统计分开。

全部新增代码、语料、运行数据及外置 Web 配置位于 RAG。关联仓库保持 [component guide](PHM_COMPONENT_DEPLOYMENT.md) 指定的上游 SHA。以下命令从独立 RAG 工作区执行，使用专用的新 bundle、collection 与结果目录；服务分别在独立终端启动。

## 1. Prepare the Corpus

依赖、权重、OpenCode 与 Node 使用 component guide 的固定版本。Tokenizer 使用 Qwen 官方固定 revision；可复用本次已下载文件，首次准备示例如下：

```bash
cd /home/outsiderzz/Projects/PHM-integration/RAG
mkdir -p data/model_capacity/tokenizers
curl --fail --location 'https://huggingface.co/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/tokenizer.json' \
  --output data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json
uv run --frozen --no-sync python - <<'PY'
import hashlib
import json
from pathlib import Path
root = Path('data/model_capacity/tokenizers')
assert hashlib.sha256((root / 'Qwen3.5-9B-tokenizer.json').read_bytes()).hexdigest() == '5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42'
(root / 'Qwen3.5-9B-source.json').write_text(json.dumps({
    'repo': 'Qwen/Qwen3.5-9B',
    'revision': 'c202236235762e1c871ad0ccb60c8ee5ba337b9a',
}) + '\n')
PY
uv run --frozen --no-sync python -m scripts.phm_system_eval.corpus \
  --output data/phm_system_eval/repeat-corpus \
  --tokens 8192 16384 32768 49152 57344 65536 98304 131072 --seeds 1 2 3 \
  --tokenizer data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json \
  --source-json data/model_capacity/tokenizers/Qwen3.5-9B-source.json
```

每个档位三个独立 seed；相同 seed 跨档位保持设备、业务和真值一致，只增加无关历史。目标 tokens 是三段历史合计，系统提示、工具定义、工具结果和输出另外占用总窗口。每份数据包含合成的近似机号、其他架次、时间窗口、单位、旧手册与随机干扰；不可将它们用于真实维修。

`workspace/` 是模型任务目录，`oracle/` 与 `scenario.json` 在目录外。每轮先询问此前未问过的事实，工具全部禁用；再允许当轮业务工具。最后一轮每 seed 检查首、中、尾各一个事实，所以每档最终独立事实分母为 9，不能把此前六次回答都当成最大历史下的成功。每轮两个 prompt 共用 180 秒，不向模型反馈评分或答案。

## 2. Prepare a Dedicated Bundle

先按 component guide 生成新的 `data/phm_component/repeat-system`，选择 `qwen3.5:9b`、`65536`、现有 Ollama `11434` 与 CPU reranker，并创建对应模型 alias。将 provider 指向 RAG 自有 recorder，Java/算法代理指向 RAG 自有回放 bridge，注册四个固定业务工具：

```bash
uv run --frozen --no-sync python - <<'PY'
import json
from pathlib import Path
from scripts.phm_system_eval.bridge import render_tools
bundle = Path('data/phm_component/repeat-system').resolve()
def change(path, update):
    value = json.loads(path.read_text())
    update(value)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    path.chmod(0o600)
change(bundle / 'opencode/opencode.json', lambda v: v['provider']['phm-local']['options'].update(baseURL='http://127.0.0.1:11436/v1'))
change(bundle / 'web.env.json', lambda v: v.update(VITE_PHM_PROXY_TARGET='http://127.0.0.1:11437'))
change(bundle / 'rag.env.json', lambda v: v.update(COLLECTION_NAME='phm_synthetic_repeat_v1'))
render_tools(bundle, 'http://127.0.0.1:11437')
root = Path('data/phm_system_eval/repeat-system').resolve()
root.mkdir(parents=True, exist_ok=False, mode=0o700)
(root / 'registry.json').write_text('{}\n')
(root / 'registry.json').chmod(0o600)
PY
```

固定端口 recorder 11436、bridge 11437；当前 runner 按这两个端口工作。不要在同一实例并发跑模型矩阵。`phm_device`、`phm_task`、`phm_timeseries`、`phm_algorithm` 的参数只能是预期业务 ID；工具不能自由选择 URL、SQL、文件路径或 shell。真正发出的请求仍经过 Web 同源代理，并保存 HTTP 原始响应、来源标记与哈希。

启动 recorder 和 bridge：

```bash
uv run --frozen --no-sync python -m scripts.phm_system_eval.recorder \
  --output data/phm_system_eval/repeat-system/provider --upstream http://127.0.0.1:11434 \
  --model phm-qwen3-5-9b:ctx65536 --port 11436 \
  --tokenizer data/model_capacity/tokenizers/Qwen3.5-9B-tokenizer.json
```

```bash
uv run --frozen --no-sync python -m scripts.phm_system_eval.bridge serve \
  --registry data/phm_system_eval/repeat-system/registry.json \
  --output data/phm_system_eval/repeat-system/bridge --web-origin http://127.0.0.1:5173 --port 11437
```

随后按 component guide 从同一个新 bundle 分别启动 RAG、Entity、OpenCode 与 Web。Entity 的数据库、任务工作目录及自动生成的任务说明全部在 RAG 内；本评测会向该专用 Entity 创建 synthetic 任务。业务工具通过 Web 读取真实 Entity 任务，Java 和算法响应才使用回放。实际 RAG 检索使用真实索引与 reranker。

## 3. Seed and Run

先上传当前/过期合成手册并等待真实索引完成，再运行串行矩阵：

```bash
uv run --frozen --no-sync python -m scripts.phm_system_eval.runner \
  --corpus data/phm_system_eval/repeat-corpus --bundle data/phm_component/repeat-system \
  --run-root data/phm_system_eval/repeat-system --seed-documents --seeds 1 2 3
uv run --frozen --no-sync python -u -m scripts.phm_system_eval.runner \
  --corpus data/phm_system_eval/repeat-corpus --bundle data/phm_component/repeat-system \
  --run-root data/phm_system_eval/repeat-system --series canonical \
  --tokens 8192 16384 32768 49152 57344 65536 98304 131072 --seeds 1 2 3
```

评测器先验证 RAG 正控和每个业务端点。开始时 RAM 不足 3 GiB、出现其他模型驻留、端点不可用、HTTP/会话超时等均单列，未知分数保留 null。每 0.5 秒记录整卡显存；缺少采样不能自动通过 768 MiB 余量门槛。只终止本次 session，若 abort 未确认则停止后续矩阵。

完成后生成独立派生结果，不覆盖原始观察：

```bash
uv run --frozen --no-sync python -m scripts.phm_system_eval.analyze \
  --run-root data/phm_system_eval/repeat-system --corpus data/phm_system_eval/repeat-corpus \
  --series canonical --output data/phm_system_eval/repeat-system/analysis-final
```

`cases.json` 保留各轮探针的实际 provider input、原历史是否仍在请求中、工具禁用、事实命中和 summary/compaction。归属依据为自有 session、当前 user→assistant 时间窗及最后 user 原文完全一致，后续摘要引用旧 prompt 不计为此前探针。`summary.csv` 区分业务成功/失败/不可用、文件正确、事实已评分/未知、缺少 seed、重复 seed、显存和耗时。业务计数是原始观察数，独立事实按每个已知 seed 首条记录统计；重复 seed 不能填补缺失样本。

报告正确与流程完整分别计分。完整流程必须实际成功调用四个 PHM 工具、RAG、报告 read 与 edit/write，模型归属正确，最终十个字段与隔离真值一致。模型仅声称成功、跳过算法或引用错误来源都不能通过。Provider 原始流的 usage 优先于 OpenCode 导出值；缺 usage 保留未知，不当成零 tokens。首响应字节延迟也不等于首 token 延迟。

## 4. Full Live Acceptance

CLI 默认仍是上述固定 replay 场景。新增 `--mode live` 必须与专用 live bridge、真实绑定、原版新推理和实际容器/路由身份同时使用；它不会把旧 replay 分数改名为 live。仅修改 registry 的 mode 或读到已有 state 不能证明完整系统。

完成实机验收还需要专用测试 gateway、DM/IoTDB、可核验的合成设备/架次/时序，以及可以执行的算法实例。需要核验此次输入数据哈希、算法版本和新执行结果的关联，再重跑同一历史梯度；模型读不到真值。真实接口的 code=200 还要检查内部 source 状态、非空数据、时间/单位/身份关联。若缺任一必需服务，保留 `full_system_verified=false` 和 live 分数 null，不自动改成回放后报通过。

服务变更仅通过新 bundle 和 RAG 适配完成，不在关联组件开发新接口或迁移用户数据库。原版组件启动、固定 synthetic CSV 的真实 DM 回读、独立业务关联及本次算法执行，都在 [live evaluation](PHM_LIVE_EVALUATION.md) 单独记录；早期 replay 结果的边界保持原样。
