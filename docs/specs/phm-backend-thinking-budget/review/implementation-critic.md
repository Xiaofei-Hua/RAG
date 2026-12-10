# Critic Report — P13 Implementation

**Review object**: `scripts/model_capacity/focused_eval.py` 当前 diff，`tests/unit/test_phm_optimization_profiles.py` 与 `tests/e2e/test_qwen35_focused_defender_e2e.py` 增量，持久红绿/矩阵日志与已 prepare 的 15 案。  
**Review mode**: 独立冷路径静态实现审查、只读数据核对。  
**Review date**: 2026-09-15

## Summary

- Critical: 0；High: 0；Medium: 0；Low: 0。
- 结论：P13 最小实现符合已批准协议，可完成 commit / 代码与运行身份冻结后执行 15 案。测试通过不证明 8192 输出能够改善问答；真实运行及结果裁决仍待执行。

## Implementation Review

`praise (non-blocking)`：实现仅在 profile 注册、P7 原 policy 分支、T=.7 / top_p=.8 分支、8192 输出分支及 Thinking=true 分支加入 P13。所有旧 profile 的成员判定与 policy 原字节保持；P13 的完整配置等于 P7，仅 `num_predict` 改成 8192。没有误用含额外提示的 P12，也没有修改正文、工具 DTO、grader、期限、输入预算、LoadGate 或 cleanup。

现有 `input_budget` 仍为 57344，每案 180 秒与最多六次生成保持。execute_case 从同一 profile 构造真实请求，prepare 保存 options / Thinking / policy 原文和 SHA，run 仍先核冻结配置；P13 不在部署生成器的允许列表。因此新 profile 没有给未知证据绕过 null / 停止逻辑的独立路径，也没有变成生产模型配置。

永久单元完整比较 P13 与 P7 的 options、Thinking 与 policy，而非只检查一个常量。P13 已纳入 prepare / policy 篡改拒绝及部署 CLI 拒绝参数化。进程内 E2E 用实际 execute_case 构造依赖工具续轮，逐请求断言 Thinking、8192 输出、policy、历史 assistant thinking 原文与 oracle canary 不泄露；现有门禁回归仍覆盖每次生成失效与身份清理。

## Read-only Evidence

日志位于 `data/phm_system_eval/thinking-context-v1/backend-budget-v1/`：

| Log | Observed result | Meaning |
|---|---|---|
| `red.log` | 3 failed / 58 passed，3.38 秒 | P13 尚未实现，单因素、冻结及续轮三处失败 |
| `green.log` | 1 failed / 86 passed，2.25 秒 | 旧 E2E 只给 P12 预期 8192，P13 请求正确但断言仍期望 4096；失败原文保留 |
| `green-v2.log` | 87 passed，2.27 秒 | 将预期显式限定 P12/P13 后通过；没有放宽其他 profile 或跳过断言 |
| `full-matrix.log` | 1661 passed / 9 skipped / 3 warnings，104.67 秒 | 主线程完整单元/E2E/perf 矩阵终态；exit0 由主线程回报，本 reviewer 未重跑 |

另独立只读核对 `backend-budget-v1/corpus-p13` 与原 `backend-corpus-p7`：15 份 case 的实际 SHA 与 schedule 相符、逐字节相同，执行顺序相同；policy 原文及 SHA 相同；options 只差 8192 输出；Thinking 均 true。phase=exploration，seed1101，三长度 4096/8192/16384，未增删案或改为新留出。

## Reviewed Bytes and Remaining Boundary

| File | SHA256 |
|---|---|
| `focused_eval.py` | `bfb138c3dba99b0fe5e9692aab37498e7afaf542db606fab07280179b7aa7be4` |
| `test_phm_optimization_profiles.py` | `d179d293b261f9338275369d016fadebb3a10b4ad3383f462187bea93dcb4748` |
| `test_qwen35_focused_defender_e2e.py` | `7b3180ef0509344af3a3d74351b4b956a033070ddcaf099dca294efa90d811a8` |

运行前仍应冻结上述代码/提交、比较 P7 目录、权重与二进制，重新获取自有 daemon / load 的当前身份及预热证明。旧后端成绩、旧共享 PHM 证据和原始失败记录不修改。15 案完整分母、救回/退化、超时 null、实际 tokens 与资源证据按设计归档；本审查不提前填写任何模型验收分。

本轮未执行 pytest、模型、服务、构建或下载，未修改实现、测试或原始证据。
