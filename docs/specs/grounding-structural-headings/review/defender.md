# Defender — Grounding Structural Headings

**Date**: 2026-10-29
**Scope**: 独立读取根、agent、tests 规范及 defender 模板，审阅三段式、实际在线 grounding / 原 split_claims 和本人已完成的曝光 QA 全文审计。未运行模型、测试或业务 helper，未读未揭留出，未改生产或 HEAD。

## Verdict

**独立 0 Critical / High / Medium / Low。可进入原定红绿实现。** 当前仅设计资格；默认 false，真实质量和成本须由后续冻结对照证明，不回写旧失败。

## Evidence and Decisions

- 已复现问题是 `### 回答` 的具体虚假理由，见旧 QA 两个 D1 场景原始 response 第 69 行。`design.md:13` 限独立 ATX/成对双星号壳及六个完整纯标签；`### 回答：压力为1.8MPa`、否定、条件、来源、未知主体标题均无法等于标签，保留原核验。不是见到 Markdown 就跳过。
- `agent/eval/judge.py:304` 原拆分已包含换行；先删除完整纯标签行，再交原 `split_claims`，可保持其余声明逐字与顺序。原 `### 晨星泵参数列表`、来源碎片、重复事实仍保留，未扩大为语义去重或新的原子提取。
- `grounding_guardrail.py:129` 的 `_unavailable` 与 `:139` 的 `_prepare` 都有原拆分入口；设计要求二者共用在线筛选，避免正常/不可用分母不一致。过滤异常回旧拆分、只剩标题沿 `:143` 的 None/degraded/no_verifiable_claims，结合 GroundingResult 的零 total 规则，不会制造满分或零分。现有 max_claims、批量、取消和 source mapping 边界继续适用。
- 旧 D1 六题的纯标签数量为 **2/2/2/1/2/2，共 11**；47 个模型判定预计保留 36 个。相同输出和其他调用不变时，物理总数只是 **71→60**，仍高于旧短答 37；这是条件估算，不是未来实测收益。保留正文和全部实际理由的整题质量仍须独立判定，不能由分母减少或 raw_score 上升替代。
- 原输出 golden、事实/否定/条件/来源标题负例、默认关闭、过滤异常、纯标题 None 及实际 API 断言，直接验证此次边界，规模合适。真实多轮协议在实施后冻结，使用原曝光题，未揭留出保持未读；无需增加模型预检或额外评测重写。
- 外部方法只支持选择事实作为计分对象与采用明确格式边界；其效果不能直接迁移为本地证明。[FActScore 论文](https://aclanthology.org/2023.emnlp-main.741/)及[作者实现](https://github.com/shmsw25/FActScore/blob/main/factscore/atomic_facts.py)包含模型抽取，本设计不引入该调用；[CommonMark](https://spec.commonmark.org/0.31.2/#atx-headings)不保证标题无事实，有限完整标签条件才是本方案边界。

## Cross Review and Limits

已正式复读 `review/critic.md`，其 0 findings、11 个原行标签与 36 个保留声明、None/成本边界均与本人独立核对一致，无需额外修订。认可 golden 按原声明顺序核对，而非并发 HTTP 完成顺序。没有范围外转单或新增门禁。有限标签故意不覆盖所有标题、引用残片或非命题引导语，不能声称已修复全部核验语义或整个串行调用成本。
