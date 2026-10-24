# Public QA Performance Evaluation

本地小语料 RAG 评测集，冻结日期 2026-10-24，随机种子 20261024。64 题中 48 题用于开发、16 题留出；留出分组在模型实验前确定。每个文章组只取一题，HotpotQA 全部 context 标题也不复用。不是官方 leaderboard、全 Wikipedia 检索或生产业务准确率；不保证模型预训练未见公开开发题。

## Sources and Attribution

| Dataset | Authors | Source | Cases | Held out | License |
|---|---|---|---|---|---|
| CMRC2018 dev | Yiming Cui et al. | https://github.com/ymcui/cmrc2018 | 24 | 6 | CC BY-SA 4.0 |
| HotpotQA distractor dev | Zhilin Yang, Peng Qi et al. | https://hotpotqa.github.io/ | 24 (12 bridge / 12 comparison) | 6 | CC BY-SA 4.0 |
| SQuAD2 dev | Pranav Rajpurkar, Robin Jia et al. | https://rajpurkar.github.io/SQuAD-explorer/ | 16 (8 answerable / 8 unanswerable) | 4 | CC BY-SA 4.0 |

这些文本、问题、参考答案和本文档中的改编数据按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 提供，归属原作者与原 Wikipedia 文本贡献者。改编仅包含固定抽样、字段转换、分组和文件名；不改写问题/答案，不截断证据。HotpotQA 保留原 supporting_facts 句子索引，paragraph 文本以空格连接原句。

CMRC 原件来自仓库 `data/cmrc2018_dev.json`。SQuAD2 原件来自主页 `dataset/dev-v2.0.json`。Hotpot 官方 CMU 下载端点在本次连接失败，使用作者命名空间 [hotpotqa/hotpot_qa](https://huggingface.co/datasets/hotpotqa/hotpot_qa) 的 `distractor/validation-00000-of-00001.parquet` 分发版本。原件仅缓存到被 Git 忽略的 `data/performance-cache/official/`。

## Scope and Metrics

SQuAD2 无答案标签仅对原 paragraph 成立，评测 runtime 为这组问题限定该原文档；它衡量在指定材料中拒答的能力。CMRC/Hotpot 在样本混合语料中检索。上传正文加原文标题作为段落标题，保留完整正文。评测 wrapper 仅注入已有 filter 及读取 generation evidence，不改变生产 Chat API。

答案使用原始多 gold，CMRC 复用官方中文字符/英文 NLTK 分词及最长连续共同片段定义；Hotpot 使用官方 yes/no/noanswer 特例；SQuAD2 使用英文 token F1/EM 及空答案语义。自由长答案带来源、说明和中文翻译会受到 EM/F1 惩罚，另报答案包含率。仅正常终态的 `metadata.refused=true` 映射为空答案；正文提及“没有某信息”不会改写整答。未被系统标记的自然语言拒答保守计为非拒答。原始回答保留，基础设施错误和预算终止为 unknown，不计正确拒答。SQuAD2 未进入 harness 或最终 route 不是 rag 时记 `scope_not_applied`，不当作合格范围评测。

生成证据和用户最终引用分别按文档计 recall/precision，不是 HotpotQA 官方句子 supporting-fact 分数。无 gold 证据时 recall 为 None。所有失败保留在计划样本分母，缺失分数不冒充 0；报告可评分数量及 unknown。

补充答案包含率采用短语字面量匹配，英文词内不匹配，但允许与中文汉字或标点相邻；如 `Paris在法国` 会计入，`Parisian` 不计入。v3 修复了旧空格边界对中英混合回答的漏计，官方 EM/F1 定义不变。所有已存回答统一离线重算后再比较；包含答案名称（包括未能回答的解释中）并不等于答案正确。

评分定义来源：[CMRC evaluator](https://github.com/ymcui/cmrc2018/blob/master/baseline/cmrc2018_evaluate.py)、[Hotpot evaluator](https://github.com/hotpotqa/hotpot/blob/master/hotpot_evaluate_v1.py)、[SQuAD2 evaluator](https://github.com/rajpurkar/SQuAD-explorer/blob/master/evaluate-v2.0.py)。

## Reproduction

```bash
cd /home/outsiderzz/Projects/RAG
uv run --frozen --no-sync python scripts/prepare_public_qa.py --output data/benchmark/public_qa/bundle.json
```

原件先按上列来源下载到 cache 目录。CMRC 英文片段评分需要 NLTK `punkt_tab` 数据；可一次性下载到 `data/performance-cache/nltk`，评测时通过 `NLTK_DATA` 指定，不在运行时隐式联网。模型仅连接本地 Ollama。
