# Defender Report — P13 Implementation

**Review date**: 2026-09-15  
**Review object**: `focused_eval.py`、两份 profile/续轮测试、持久日志与 P13 冻结语料；独立静态核验后读回 `implementation-critic.md`。  
**Scope**: 实现与准备证据；未执行 pytest、模型、服务、下载或构建，不审正在进行的模型成绩。

## Decision

新增 Critical / High 为 **0 / 0**，实现符合已批准的最小边界。可按冻结协议执行完整 15 案；实现通过不表示 8192 能改善问答。已观察提交为 `722e9649046c13387fa7b67167a904004da1bacb`。

## Independent Verification

相对完成的 0.34 P7 代码副本，`focused_eval.py` 只在五处加入 P13：profile 注册、P7 原 policy 分支、T=.7/top_p=.8 分支、8192 分支及 Thinking=true 分支。抽取纯 profile 函数作轻量比较，原 **18 个 profile** 的 policy/options/Thinking 均不变；P13 完整配置等于 P7，仅 `num_predict=8192`。未改 case、工具、grader、输入门禁、180 秒/六次生成、LoadGate 或 cleanup。

`execute_case` 继续使用 `profile_policy/profile_options` 构造真实请求，prepare 保存有效 policy 原文/SHA，run 先核冻结配置。`configure_phm_component.py:65` 的独立部署白名单及 `:422` 的 CLI choices 均未加入 P13，不能把评测专用提示当部署能力。

永久单元 `test_p13_changes_only_p7_output_budget` 完整比较配置，并将 P13 纳入 policy 篡改拒绝和部署 CLI 拒绝。进程内 E2E 使用真实 `execute_case`、client `/live` 与密封 GPU/HTTP 替身，逐续轮检查 policy、Thinking、8192、原 assistant thinking 及 oracle canary 不泄露。修订将 8192 预期精确限定为 P12/P13，没有放宽其他 profile 或移除断言。

## Evidence Read-back

以下结果为主 Agent 留存日志的只读核验，非本 reviewer 重新执行：

| File under `backend-budget-v1/` | Result | Interpretation |
| --- | --- | --- |
| `red.log` | 3 failed / 58 passed，3.38 秒 | P13 尚未实现时，配置、冻结、续轮失败 |
| `green.log` | 1 failed / 86 passed，2.25 秒 | 旧 E2E 仅预期 P12 为 8192，P13 实发正确但断言仍期望 4096；原失败保留 |
| `green-v2.log` | 87 passed，2.27 秒 | P12/P13 精确预期更新后通过 |
| `full-matrix.log` | 1661 passed / 9 skipped / 3 warnings，104.67 秒 | 主 Agent 回报 exit0；警告与原 stdout 保留 |

完整矩阵日志 SHA：`ef6b7898c05d25b79856b5a46d158bc5eeb5749aa64f73af213c0428f5470ec7`。登记 `registration.json` SHA 为 `0e68b800db393a4c21e3ecf726d2221c16ea2d0a6abc39a3711c22fbbfb46a33`；其中 **37 项证据 SHA、20 份冻结源副本 SHA** 均独立匹配，当前登记的代码/测试也匹配。

P13 的 **15 份 case**与 `backend-corpus-p7` 逐字节相同，schedule 同序；policy 原文/SHA、Thinking、三个 body target 相同，options 只差输出上限。比较目录已在登记中固定为完成的新后端 P7；phase 为 exploration，seed1101 未冒充留出。

| Reviewed file | SHA256 |
| --- | --- |
| `scripts/model_capacity/focused_eval.py` | `bfb138c3dba99b0fe5e9692aab37498e7afaf542db606fab07280179b7aa7be4` |
| `tests/unit/test_phm_optimization_profiles.py` | `d179d293b261f9338275369d016fadebb3a10b4ad3383f462187bea93dcb4748` |
| `tests/e2e/test_qwen35_focused_defender_e2e.py` | `7b3180ef0509344af3a3d74351b4b956a033070ddcaf099dca294efa90d811a8` |

## Critic Adjudication and Limits

critic 无新增正式 finding。按五步树：配置/冻结事实与实际源码相符；误用 P12、未贯通实际请求、丢续轮或部署越界的可达风险由上述完整比较和永久回归覆盖；成本为最小 profile 扩展；范围属于获批冷路径；无需其他执行器或评分替代。接受其当前无 C/H 的实施结论，不提前关闭尚未完成的模型结果验收。

后续固定 15 案必须完整保留成功、失败、null/未执行及救回/退化；输出包含 thinking，整案时间不扩展，实际 usage 与完整 GPU 样本独立核验。应取得本次新 owner/load 的预热、每轮与清理证据，不能复用上一运行的当前身份。已有单种子探索、非位级确定性及未验证共享 RAG/真实 PHM 的限制均保留。
